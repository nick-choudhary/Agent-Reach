# -*- coding: utf-8 -*-
"""WeChat (微信公众号) fetcher — uses miku_ai package (Sogou search)."""

import asyncio

from ..models import SearchResult

PLATFORM = "wechat"
PLATFORM_NAME = "微信公众号"


def fetch(query: str, limit: int = 10) -> list[SearchResult]:
    try:
        from miku_ai import get_wexin_article  # type: ignore
    except ImportError:
        raise RuntimeError("miku_ai not installed — run: pip install miku_ai")

    articles = asyncio.run(get_wexin_article(query, limit))

    results: list[SearchResult] = []
    for art in articles:
        if not isinstance(art, dict):
            continue
        results.append(
            SearchResult(
                platform=PLATFORM,
                platform_name=PLATFORM_NAME,
                content_type="article",
                title=art.get("title", ""),
                description=art.get("digest") or art.get("summary", ""),
                url=art.get("url", ""),
                images=[art["cover"]] if art.get("cover") else [],
                author=art.get("account") or art.get("source", ""),
                timestamp=art.get("publish_time"),
                engagement={},
            )
        )
    return results
