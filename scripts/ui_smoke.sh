#!/bin/sh
# Starts a throwaway backend (own data folder, own keys), runs scripts/ui_smoke.py against it, and stops it again.
# Needs the dependencies from requirements.txt, `pip install playwright`, and a built frontend (npm run build).
set -eu
cd "$(dirname "$0")/.."
PORT="${PORT:-8208}"
WORK="$(mktemp -d)"
export DATA_DIR="$WORK/data" APP_URL="http://127.0.0.1:$PORT" DEMEL_TEST_URL="http://127.0.0.1:$PORT" DEMEL_TEST_PASSWORD="smoke-test-password"
export ENCRYPTION_KEY="$(python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
export APP_PASSWORD_HASH="$(python -c 'from backend.main import password_hash; print(password_hash("smoke-test-password"))')"
python -m uvicorn backend.main:app --host 127.0.0.1 --port "$PORT" --no-access-log >"$WORK/server.log" 2>&1 &
SERVER=$!
trap 'kill $SERVER 2>/dev/null || true; rm -rf "$WORK"' EXIT
for _ in $(seq 1 30); do curl -sf "$APP_URL/api/health" >/dev/null && break; sleep 1; done
curl -sf "$APP_URL/api/health" >/dev/null || { cat "$WORK/server.log"; exit 1; }
python scripts/ui_smoke.py
