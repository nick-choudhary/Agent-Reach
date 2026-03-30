#!/usr/bin/env bash
# backend/start.sh — Railway startup script
# Configures platform tools, then starts the FastAPI server.
set -e

echo "==> Configuring mcporter for Weibo..."
# This is idempotent — safe to run on every deploy.
# mcporter stores config at ~/.mcporter/config.json
mcporter config add weibo --command 'mcp-server-weibo' 2>/dev/null \
    && echo "    Weibo MCP configured." \
    || echo "    Weibo MCP already configured or mcporter unavailable — skipping."

# XiaoHongShu (XHS) requires Docker-in-Docker which Railway does not support.
# XHS calls will return status: "error" gracefully — other platforms still work.
echo "==> Note: XiaoHongShu (XHS) requires Docker and is DISABLED on Railway."
echo "    Bilibili, Weibo, and WeChat will be active."

echo "==> Starting API server on port ${PORT:-8000}..."
exec uvicorn backend.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers 2
