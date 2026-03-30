# -*- coding: utf-8 -*-
"""Shared Pydantic models for the unified trip-advisor backend."""

from typing import Any
from pydantic import BaseModel


class SearchResult(BaseModel):
    platform: str           # machine-readable: "xhs", "weibo", "bilibili", "wechat"
    platform_name: str      # display name: "小红书", "微博", etc.
    content_type: str       # "post", "video", "article"
    title: str
    description: str
    url: str
    images: list[str] = []
    author: str = ""
    timestamp: int | None = None
    engagement: dict[str, Any] = {}   # likes, comments, shares, etc.


class PlatformStatus(BaseModel):
    status: str             # "ok", "error", "skipped"
    count: int = 0
    error: str | None = None


class SearchResponse(BaseModel):
    query: str
    results: list[SearchResult]
    total: int
    platforms: dict[str, PlatformStatus]
