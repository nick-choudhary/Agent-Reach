# -*- coding: utf-8 -*-
"""Weibo (微博) fetcher — uses mcporter CLI to call mcp-server-weibo."""

import json
import shutil
import subprocess

from ..models import SearchResult

PLATFORM = "weibo"
PLATFORM_NAME = "微博"
TIMEOUT = 20


def _sanitize(query: str) -> str:
    return query.replace('"', "").replace("'", "").replace("`", "").replace("\\", "")


def fetch(query: str, limit: int = 10) -> list[SearchResult]:
    mcporter = shutil.which("mcporter")
    if not mcporter:
        raise RuntimeError("mcporter not installed")

    safe_query = _sanitize(query)
    call_expr = f'weibo.search_content(keyword: "{safe_query}", limit: {limit})'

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

    # mcp-server-weibo returns a list of posts directly, or wrapped in {"data": [...]}
    posts = raw if isinstance(raw, list) else raw.get("data", raw.get("statuses", []))

    results: list[SearchResult] = []
    for post in posts:
        if not isinstance(post, dict):
            continue
        user = post.get("user") or {}
        mid = post.get("id") or post.get("mid", "")
        url = f"https://weibo.com/{user.get('id', '')}/{mid}" if mid else ""
        results.append(
            SearchResult(
                platform=PLATFORM,
                platform_name=PLATFORM_NAME,
                content_type="post",
                title=post.get("text", "")[:80],           # Weibo has no title
                description=post.get("text", ""),
                url=url,
                images=[
                    pic.get("large", {}).get("url", "")
                    for pic in post.get("pic_infos", {}).values()
                    if isinstance(pic, dict)
                ],
                author=user.get("screen_name", ""),
                timestamp=post.get("created_at"),
                engagement={
                    "likes": post.get("attitudes_count"),
                    "comments": post.get("comments_count"),
                    "reposts": post.get("reposts_count"),
                },
            )
        )
    return results
