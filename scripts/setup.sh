#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
if [ ! -f .env ]; then
  cp .env.example .env
  password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')
  sed -i '' "s/replace-with-a-random-local-password/$password/" .env
  chmod 600 .env
fi
mkdir -p .runtime
docker compose build dashboard
docker compose up -d --wait --no-build --pull never
docker compose exec -T dashboard python -m generator.cli init
