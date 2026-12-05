#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
source_dir=${1:?Usage: sh scripts/restore-demo.sh SNAPSHOT_DIRECTORY --yes}
if [ "${2:-}" != --yes ]; then
  echo 'Restore replaces only afg_fraud_demo data. Pass --yes after checking the snapshot path.' >&2
  exit 2
fi
source_dir=$(cd "$source_dir" && pwd)
test -s "$source_dir/data.tar.gz"
test -s "$source_dir/.env"
(cd "$source_dir" && shasum -a 256 -c SHA256SUMS)
docker run --rm --pull=never --platform linux/arm64 --entrypoint /bin/sh \
  -v "$source_dir:/backup:ro" clickhouse/clickhouse-server:26.10.6 \
  -c 'test -s /backup/data.tar.gz'
docker compose --env-file "$source_dir/.env" --profile stream down
if docker volume inspect afg_fraud_demo_clickhouse_data >/dev/null 2>&1; then
  docker volume rm afg_fraud_demo_clickhouse_data
fi
mkdir -p .runtime
docker compose --env-file "$source_dir/.env" create --no-build --pull never
docker run --rm --pull=never --platform linux/arm64 --entrypoint /bin/sh \
  -v afg_fraud_demo_clickhouse_data:/data \
  -v "$source_dir:/backup:ro" clickhouse/clickhouse-server:26.10.6 \
  -c 'tar -C /data -xzf /backup/data.tar.gz'
cp "$source_dir/.env" .env
chmod 600 .env
rm -f .runtime/ingestion.json
docker compose up -d --wait --no-build --pull never
docker compose exec -T dashboard python -m scripts.smoke_test
docker compose exec -T dashboard python -m scripts.verify_phase2
