#!/bin/sh
set -eu
bundle=${1:?Usage: sh scripts/import-offline.sh BUNDLE_DIRECTORY}
bundle=$(cd "$bundle" && pwd)
(cd "$bundle" && shasum -a 256 -c SHA256SUMS)
docker load -i "$bundle/images.tar"
sh scripts/restore-demo.sh "$bundle" --yes
