#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
case "${1:-}" in
  profile)
    profile=${2:-}
    case "$profile" in
      light) ch_mem=3g; ch_cpu=2.0; app_mem=1g ;;
      full) ch_mem=5g; ch_cpu=4.0; app_mem=2g ;;
      *) echo 'Use light or full' >&2; exit 2 ;;
    esac
    test -f .env || { echo 'Run scripts/setup.sh first.' >&2; exit 2; }
    for item in "CH_MEMORY_LIMIT=$ch_mem" "CH_CPU_LIMIT=$ch_cpu" "APP_MEMORY_LIMIT=$app_mem"; do
      key=${item%%=*}
      if grep -q "^$key=" .env; then
        sed -i '' "s/^$key=.*/$item/" .env
      else
        printf '%s\n' "$item" >> .env
      fi
    done
    docker compose up -d --wait --no-build --pull never
    echo "$profile resource profile active"
    ;;
  start)
    mkdir -p .runtime
    docker compose up -d --wait --no-build --pull never
    docker compose exec -T dashboard python -m generator.cli init
    snapshot=$(sed -n 's/^DEMO_BASELINE_SNAPSHOT=//p' .env | tail -n 1)
    sh scripts/ui-control-worker.sh start "$snapshot"
    ;;
  stop)
    sh scripts/ui-control-worker.sh stop
    docker compose --profile stream stop
    ;;
  stream)
    docker compose --profile stream up -d --no-build --pull never generator
    ;;
  pause)
    docker compose --profile stream stop generator
    ;;
  seed)
    profile=${2:-light}
    case "$profile" in light|full) ;; *) echo 'Use light or full' >&2; exit 2;; esac
    docker compose exec -T dashboard python -m generator.cli seed --rows 1000000
    docker compose exec -T dashboard python -m scripts.setup_phase2
    if [ "$profile" = full ]; then
      docker compose exec -T dashboard python -m scripts.extend_history
    fi
    ;;
  inject|investigate)
    docker compose exec -T dashboard python -m generator.cli "$1"
    ;;
  smoke)
    docker compose exec -T dashboard python -m scripts.smoke_test
    docker compose exec -T dashboard python -m scripts.verify_phase2
    ;;
  benchmark)
    docker compose exec -T dashboard python -m scripts.benchmark_phase2 --rate 10000 --batch-size 5000 --duration 30 --samples 20
    ;;
  *)
    echo 'Usage: sh scripts/demo.sh {profile [light|full]|start|stop|stream|pause|seed [light|full]|inject|investigate|smoke|benchmark}' >&2
    exit 2
    ;;
esac
