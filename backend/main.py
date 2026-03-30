# -*- coding: utf-8 -*-
"""
Agent-Reach Unified Trip-Advisor Backend
=========================================
Single FastAPI service that fans out search queries to all Chinese platforms
in parallel and returns a normalized, aggregated response.

Start:
    uvicorn backend.main:app --reload --port 8000

Endpoints:
    GET /search?q=成都美食&limit=10&platforms=xhs,weibo,bilibili,wechat
    GET /health
    GET /platforms
"""

from __future__ import annotations

import asyncio
import logging
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from .models import PlatformStatus, SearchResponse, SearchResult
from .fetchers import xiaohongshu, weibo, bilibili, wechat

# XHS is enabled when:
#   - mcporter CLI is installed, AND
#   - XHS_MCP_URL env var is set (points to the xiaohongshu-mcp Docker container)
#     OR we're on a local/VPS machine where localhost:18060 is the default.
#
# Railway:  set XHS_MCP_URL=http://xiaohongshu-mcp.railway.internal:18060/mcp
# Contabo:  set XHS_MCP_URL=http://localhost:18060/mcp  (or just run Docker locally)
_XHS_MCP_URL = os.environ.get("XHS_MCP_URL", "")
_XHS_AVAILABLE = bool(shutil.which("mcporter")) and bool(_XHS_MCP_URL)
_XHS_DISABLED_REASON = (
    None if _XHS_AVAILABLE
    else "mcporter not installed" if not shutil.which("mcporter")
    else "XHS_MCP_URL env var not set — point it to your xiaohongshu-mcp container"
)

logger = logging.getLogger("agent_reach.backend")

app = FastAPI(
    title="Agent-Reach Trip Advisor API",
    description="Unified search across Chinese platforms (小红书, 微博, B站, 微信公众号)",
    version="1.0.0",
)

# Allow all origins during development — tighten for production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Platform registry
# Each entry: (platform_id, fetch_fn)
# ---------------------------------------------------------------------------
_BASE_REGISTRY: dict[str, Callable] = {
    "weibo": weibo.fetch,
    "bilibili": bilibili.fetch,
    "wechat": wechat.fetch,
}
# XHS only registered when mcporter is present (not available on Railway)
if _XHS_AVAILABLE:
    _BASE_REGISTRY["xhs"] = xiaohongshu.fetch

PLATFORM_REGISTRY: dict[str, Callable] = _BASE_REGISTRY

PLATFORM_DISPLAY = {
    "xhs": "小红书",
    "weibo": "微博",
    "bilibili": "B站",
    "wechat": "微信公众号",
}

PLATFORM_NOTES = {
    "xhs": None if _XHS_AVAILABLE else _XHS_DISABLED_REASON,
    "weibo": None,
    "bilibili": None,
    "wechat": None,
}

# Per-platform timeout in seconds
PLATFORM_TIMEOUT = {
    "xhs": 25,       # Docker + mcporter can be slow
    "weibo": 20,
    "bilibili": 10,  # Direct HTTP — fast
    "wechat": 15,
}

_executor = ThreadPoolExecutor(max_workers=8)


# ---------------------------------------------------------------------------
# Core: parallel fan-out
# ---------------------------------------------------------------------------

async def _fetch_platform(
    platform_id: str,
    fetch_fn: Callable,
    query: str,
    limit: int,
) -> tuple[str, list[SearchResult], PlatformStatus]:
    """Run a blocking fetch_fn in a thread, return (platform_id, results, status)."""
    loop = asyncio.get_event_loop()
    timeout = PLATFORM_TIMEOUT.get(platform_id, 15)
    try:
        results: list[SearchResult] = await asyncio.wait_for(
            loop.run_in_executor(_executor, fetch_fn, query, limit),
            timeout=timeout,
        )
        return platform_id, results, PlatformStatus(status="ok", count=len(results))
    except asyncio.TimeoutError:
        logger.warning("Platform %s timed out after %ss", platform_id, timeout)
        return platform_id, [], PlatformStatus(
            status="error", error=f"Timed out after {timeout}s"
        )
    except Exception as exc:
        logger.warning("Platform %s failed: %s", platform_id, exc)
        return platform_id, [], PlatformStatus(status="error", error=str(exc))


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.get("/search", response_model=SearchResponse)
async def search(
    q: str = Query(..., min_length=1, max_length=200, description="Search query"),
    limit: int = Query(10, ge=1, le=50, description="Max results per platform"),
    platforms: str = Query(
        "xhs,weibo,bilibili,wechat",
        description="Comma-separated list of platforms to query",
    ),
):
    """
    Search all Chinese platforms in parallel and return aggregated results.

    - **q**: Your search term (e.g. `成都美食`, `巴黎景点`, `东京住宿`)
    - **limit**: Max results per platform (default 10, max 50)
    - **platforms**: Which platforms to include (default: all four)
    """
    requested = {p.strip().lower() for p in platforms.split(",") if p.strip()}
    active = {pid: fn for pid, fn in PLATFORM_REGISTRY.items() if pid in requested}

    if not active:
        return SearchResponse(
            query=q,
            results=[],
            total=0,
            platforms={pid: PlatformStatus(status="skipped") for pid in PLATFORM_REGISTRY},
        )

    # Fan out all platforms concurrently
    tasks = [
        _fetch_platform(pid, fn, q, limit)
        for pid, fn in active.items()
    ]
    outcomes = await asyncio.gather(*tasks)

    all_results: list[SearchResult] = []
    platform_statuses: dict[str, PlatformStatus] = {}

    for pid, results, status in outcomes:
        all_results.extend(results)
        platform_statuses[pid] = status

    # Mark platforms that were not requested as skipped
    for pid in PLATFORM_REGISTRY:
        if pid not in platform_statuses:
            platform_statuses[pid] = PlatformStatus(status="skipped")

    # Sort: put results with images first, then by platform order
    platform_order = list(PLATFORM_REGISTRY.keys())
    all_results.sort(
        key=lambda r: (0 if r.images else 1, platform_order.index(r.platform))
    )

    return SearchResponse(
        query=q,
        results=all_results,
        total=len(all_results),
        platforms=platform_statuses,
    )


@app.get("/health")
async def health():
    """Quick liveness check."""
    return {"status": "ok", "active_platforms": list(PLATFORM_REGISTRY.keys())}


@app.get("/platforms")
async def list_platforms():
    """List all supported platforms, their display names, and availability."""
    all_platforms = ["xhs", "weibo", "bilibili", "wechat"]
    return {
        pid: {
            "name": PLATFORM_DISPLAY[pid],
            "timeout": PLATFORM_TIMEOUT.get(pid, 15),
            "available": pid in PLATFORM_REGISTRY,
            "note": PLATFORM_NOTES.get(pid),
        }
        for pid in all_platforms
    }
