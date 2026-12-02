#!/usr/bin/env bash
set -euo pipefail

PORT="${1:-8765}"

if command -v lsof >/dev/null 2>&1; then
  PIDS="$(lsof -ti "tcp:${PORT}" || true)"
  if [ -n "$PIDS" ]; then
    kill $PIDS 2>/dev/null || true
    echo "Stopped Antigravity Live Monitor on port ${PORT}."
  fi
elif command -v fuser >/dev/null 2>&1; then
  fuser -k "${PORT}/tcp" >/dev/null 2>&1 || true
  echo "Stopped Antigravity Live Monitor on port ${PORT}."
else
  pkill -f "server.py --port ${PORT}" 2>/dev/null || true
fi
