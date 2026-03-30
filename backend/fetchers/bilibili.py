# -*- coding: utf-8 -*-
"""Bilibili (B站) fetcher — uses the public search API directly (no auth needed)."""

import json
import urllib.error
import urllib.parse
import urllib.request

from ..models import SearchResult

PLATFORM = "bilibili"
PLATFORM_NAME = "B站"
TIMEOUT = 10
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
_SEARCH_URL = "https://api.bilibili.com/x/web-interface/search/all/v2"


def fetch(query: str, limit: int = 10) -> list[SearchResult]:
    params = urllib.parse.urlencode({"keyword": query, "page": 1})
    req = urllib.request.Request(
        f"{_SEARCH_URL}?{params}",
        headers={"User-Agent": _UA, "Referer": "https://www.bilibili.com"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Bilibili API HTTP {e.code}")

    if raw.get("code") != 0:
        raise RuntimeError(f"Bilibili API error code {raw.get('code')}: {raw.get('message')}")

    # Results are under data.result — a list of type-buckets (video, live, article, etc.)
    result_buckets = raw.get("data", {}).get("result", [])

    results: list[SearchResult] = []
    for bucket in result_buckets:
        # We only care about "video" type results for trip-advisor use
        if bucket.get("result_type") != "video":
            continue
        for item in bucket.get("data", [])[:limit]:
            bvid = item.get("bvid", "")
            url = f"https://www.bilibili.com/video/{bvid}" if bvid else item.get("arcurl", "")
            # Strip HTML tags from title/description (Bilibili wraps matches in <em>)
            title = _strip_html(item.get("title", ""))
            desc = _strip_html(item.get("description", ""))
            pic = item.get("pic", "")
            if pic and not pic.startswith("http"):
                pic = "https:" + pic
            results.append(
                SearchResult(
                    platform=PLATFORM,
                    platform_name=PLATFORM_NAME,
                    content_type="video",
                    title=title,
                    description=desc,
                    url=url,
                    images=[pic] if pic else [],
                    author=item.get("author", ""),
                    timestamp=item.get("pubdate"),
                    engagement={
                        "play": item.get("play"),
                        "danmaku": item.get("video_review"),
                        "favorites": item.get("favorites"),
                        "likes": item.get("like"),
                    },
                )
            )
        if len(results) >= limit:
            break

    return results[:limit]


def _strip_html(text: str) -> str:
    """Remove HTML tags (Bilibili wraps search matches in <em> tags)."""
    import re
    return re.sub(r"<[^>]+>", "", text)
