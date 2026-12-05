#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dest=${1:?Usage: sh scripts/prepare-offline.sh DESTINATION_DIRECTORY}
case "$(cd "$(dirname "$dest")" && pwd)/$(basename "$dest")" in
  "$(pwd)"/*) echo 'Place the offline bundle outside the project directory.' >&2; exit 2;;
esac
if [ -e "$dest" ]; then
  echo 'Destination already exists; choose a new directory.' >&2
  exit 2
fi
sh scripts/backup-demo.sh "$dest"
dest=$(cd "$dest" && pwd)
docker save -o "$dest/images.tar" clickhouse/clickhouse-server:26.10.6 afg-fraud-app:phase4
tar -czf "$dest/source.tar.gz" \
  --exclude='./.git' --exclude='./.env' --exclude='./.venv' \
  --exclude='./.runtime' --exclude='./offline-bundles' \
  --exclude='./__pycache__' --exclude='./benchmark-results' .
(cd "$dest" && shasum -a 256 data.tar.gz .env images.tar source.tar.gz > SHA256SUMS)
echo "Offline bundle ready: $dest"
