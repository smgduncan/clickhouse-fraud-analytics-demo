#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dest=${1:?Usage: sh scripts/backup-demo.sh DESTINATION_DIRECTORY}
if [ -e "$dest" ]; then
  echo 'Destination already exists; choose a new directory.' >&2
  exit 2
fi
mkdir -m 700 "$dest"
dest=$(cd "$dest" && pwd)
docker run --rm --pull=never --platform linux/arm64 --entrypoint /bin/sh \
  -v "$dest:/backup" clickhouse/clickhouse-server:26.10.6 \
  -c 'echo shared > /backup/.mount-probe'
if [ ! -f "$dest/.mount-probe" ]; then
  echo 'Docker cannot share this folder. Choose a path under the shared project workspace.' >&2
  rmdir "$dest"
  exit 2
fi
rm "$dest/.mount-probe"
trap 'docker compose up -d --wait --no-build --pull never' EXIT
docker compose --profile stream stop
docker run --rm --pull=never --platform linux/arm64 --entrypoint /bin/sh \
  -v afg_fraud_demo_clickhouse_data:/data:ro \
  -v "$dest:/backup" clickhouse/clickhouse-server:26.10.6 \
  -c 'tar -C /data -czf /backup/data.tar.gz .'
cp .env "$dest/.env"
chmod 600 "$dest/.env"
(cd "$dest" && shasum -a 256 data.tar.gz .env > SHA256SUMS)
docker compose up -d --wait --no-build --pull never
trap - EXIT
echo "Snapshot ready: $dest"
