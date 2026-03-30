#!/usr/bin/env bash
# backend/start.sh — startup script for Railway or any Linux server
# Configures platform tools then starts the FastAPI server.
set -e

# ---------------------------------------------------------------------------
# Weibo
# ---------------------------------------------------------------------------
echo "==> Configuring mcporter for Weibo..."
mcporter config add weibo --command 'mcp-server-weibo' 2>/dev/null \
    && echo "    Weibo MCP configured." \
    || echo "    Weibo MCP already configured or unavailable — skipping."

# ---------------------------------------------------------------------------
# XiaoHongShu (XHS)
# ---------------------------------------------------------------------------
# XHS_MCP_URL tells us where the xiaohongshu-mcp Docker container is running.
#
#   Railway:  set XHS_MCP_URL=http://xiaohongshu-mcp.railway.internal:18060/mcp
#             in your FastAPI service's environment variables.
#             (xiaohongshu-mcp runs as a SEPARATE Railway service in the same project)
#
#   Contabo / any VPS:  set XHS_MCP_URL=http://localhost:18060/mcp
#             (Docker container runs on the same machine)
#
# If XHS_MCP_URL is not set, XHS is disabled and returns status: "error" gracefully.

if [ -n "${XHS_MCP_URL}" ]; then
    echo "==> Configuring mcporter for XiaoHongShu at ${XHS_MCP_URL}..."
    mcporter config add xiaohongshu "${XHS_MCP_URL}" 2>/dev/null \
        && echo "    XiaoHongShu MCP configured." \
        || echo "    XiaoHongShu MCP already configured — skipping."
else
    echo "==> XHS_MCP_URL not set — XiaoHongShu disabled."
    echo "    Set XHS_MCP_URL to enable it (see deployment guide)."
fi

# ---------------------------------------------------------------------------
# Start server
# ---------------------------------------------------------------------------
echo "==> Starting API server on port ${PORT:-8000}..."
exec uvicorn backend.main:app \
    --host 0.0.0.0 \
    --port "${PORT:-8000}" \
    --workers 2
