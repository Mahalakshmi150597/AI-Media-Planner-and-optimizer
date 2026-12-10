#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
export APP_MODE=local-demo
export PYTHONPATH=.
python -m scripts.seed
echo "Open CH031 flight cockpit: http://127.0.0.1:${PORT:-8000}/dv360.html"
exec uvicorn backend.api:app --host 127.0.0.1 --port "${PORT:-8000}" --no-proxy-headers
