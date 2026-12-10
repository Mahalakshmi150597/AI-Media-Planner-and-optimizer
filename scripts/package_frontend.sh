#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p dist/frontend
cp frontend/index.html dist/frontend/index.html
cp -r frontend/assets dist/frontend/
echo 'Created dist/frontend. Add config.json with scripts/make_aws_frontend_config.py before uploading.'
