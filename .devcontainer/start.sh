#!/usr/bin/env bash
# Runs every time the codespace starts: launch the Python API (port 8000) and the website (port 3000).
# Logs: /tmp/campuscompass-api.log and /tmp/campuscompass-web.log. Restart both with: bash .devcontainer/start.sh
cd "$(dirname "$0")/.."
ROOT="$PWD"
pkill -f "uvicorn main:app" 2>/dev/null || true
pkill -f "next dev" 2>/dev/null || true
if [ -n "${GEMINI_API_KEY:-}" ]; then echo "GEMINI_API_KEY found: AI mode on."; else echo "No GEMINI_API_KEY: free source-backed mode."; fi
cd "$ROOT/python-api" && setsid nohup python -m uvicorn main:app --host 0.0.0.0 --port 8000 > /tmp/campuscompass-api.log 2>&1 < /dev/null &
cd "$ROOT/campuscompass-nextjs" && PYTHON_API_URL=http://127.0.0.1:8000 setsid nohup npm run dev -- --port 3000 > /tmp/campuscompass-web.log 2>&1 < /dev/null &
echo "Starting... the website opens on port 3000 in about 20 seconds (see the PORTS tab)."
