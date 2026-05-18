#!/usr/bin/env bash
# Convenience launcher (macOS/Linux). Runs backend + frontend together.
set -e
cd "$(dirname "$0")"

echo "▶ Setting up backend…"
cd backend
python3 -m venv .venv 2>/dev/null || true
source .venv/bin/activate
pip install -q -r requirements.txt
uvicorn main:app --port 8000 &
BACK=$!
cd ..

echo "▶ Setting up frontend…"
cd frontend
npm install
npm run dev &
FRONT=$!
cd ..

echo "✅ Backend :8000  Frontend :3000  (Ctrl+C to stop)"
trap "kill $BACK $FRONT 2>/dev/null" EXIT
wait
