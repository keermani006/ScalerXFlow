#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LAN_IP="$(ipconfig getifaddr en0 2>/dev/null || ipconfig getifaddr en1 2>/dev/null || echo "localhost")"

echo "Building QueueMitra frontend..."
cd "$ROOT_DIR/frontend"
npm run build

echo ""
echo "Starting QueueMitra unified server on your Mac..."
echo "  Local:   http://localhost:8000"
echo "  Network: http://${LAN_IP}:8000"
echo ""

cd "$ROOT_DIR/backend"
exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --log-level info

