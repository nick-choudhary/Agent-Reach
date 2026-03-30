# -*- coding: utf-8 -*-
"""XiaoHongShu (小红书) fetcher — uses mcporter CLI to call xiaohongshu-mcp."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

# Re-use the existing formatter from agent_reach
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from agent_reach.channels.xiaohongshu import format_xhs_result

from ..models import SearchResult

PLATFORM = "xhs"
PLATFORM_NAME = "小红书"
TIMEOUT = 20  # mcporter + Docker can be slow on first call


def _sanitize(query: str) -> str:
    """Strip characters that could break the mcporter call string."""
    return query.replace('"', "").replace("'", "").replace("`", "").replace("\\", "")


def fetch(query: str, limit: int = 10) -> list[SearchResult]:
    mcporter = shutil.which("mcporter")
    if not mcporter:
        raise RuntimeError("mcporter not installed")

    safe_query = _sanitize(query)
    call_expr = f'xiaohongshu.search_feeds(keyword: "{safe_query}", count: {limit})'

    proc = subprocess.run(
        [mcporter, "call", call_expr],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"mcporter exited {proc.returncode}: {proc.stderr.strip()[:200]}")

    raw = json.loads(proc.stdout)
    notes = format_xhs_result(raw)

    results: list[SearchResult] = []
    for note in notes:
        if not isinstance(note, dict):
            continue
        user = note.get("user") or {}
        author = user.get("nickname") or user.get("nick_name", "")
        note_id = note.get("note_id") or note.get("id", "")
        url = f"https://www.xiaohongshu.com/explore/{note_id}" if note_id else ""
        results.append(
            SearchResult(
                platform=PLATFORM,
                platform_name=PLATFORM_NAME,
                content_type="post",
                title=note.get("title", ""),
                description=note.get("desc") or note.get("content", ""),
                url=url,
                images=note.get("images", []),
                author=author,
                timestamp=note.get("time"),
                engagement={
                    "likes": note.get("liked_count"),
                    "comments": note.get("comment_count"),
                    "shares": note.get("share_count"),
                    "collects": note.get("collected_count"),
                },
            )
        )
    return results
