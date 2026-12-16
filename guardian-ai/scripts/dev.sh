#!/usr/bin/env bash
set -euo pipefail
if [ ! -f ".env" ]; then
  echo ".env not found. Run: cp .env.example .env"
  exit 1
fi
uvicorn api.app:app --host 0.0.0.0 --port 8000 &
API_PID=$!
trap "kill $API_PID 2>/dev/null || true" EXIT
python -m bot.main
