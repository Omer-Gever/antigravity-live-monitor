#!/usr/bin/env bash
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${1:-8765}"
URL="http://127.0.0.1:${PORT}"

open_url() {
  if command -v open >/dev/null 2>&1; then
    open "$URL" >/dev/null 2>&1 || true
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 || true
  else
    echo "Open in browser: $URL"
  fi
}

if python3 -c "import socket,sys; s=socket.socket(); s.settimeout(0.3); rc=s.connect_ex(('127.0.0.1', ${PORT})); s.close(); sys.exit(0 if rc==0 else 1)" >/dev/null 2>&1; then
  open_url
  exit 0
fi

nohup python3 "${DIR}/server.py" --port "${PORT}" >/dev/null 2>&1 &

python3 -c "import socket,time; [time.sleep(0.15) for _ in range(80) if (lambda s: (s.settimeout(0.2), r:=s.connect_ex(('127.0.0.1', ${PORT})), s.close(), r!=0)[-1])(socket.socket())]" >/dev/null 2>&1 || true

open_url
echo "Antigravity Live Monitor running at ${URL}"
