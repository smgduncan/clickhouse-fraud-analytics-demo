#!/bin/sh
set -eu

# By default, control the Compose project in this checkout. Set AFG_DEMO_DIR
# when the prepared data and .env live in another copy of the project.
script_dir=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
demo_dir=${AFG_DEMO_DIR:-$(CDPATH= cd "$script_dir/.." && pwd -P)}
action=${1:-}

case "$action" in
  ready|live|pause|stop|status) ;;
  *)
    echo 'Usage: sh scripts/presentation-control.sh {ready|live|pause|stop|status}' >&2
    exit 2
    ;;
esac

if [ ! -f "$demo_dir/docker-compose.yml" ] || [ ! -f "$demo_dir/scripts/demo.sh" ]; then
  echo "Demo project not found: $demo_dir" >&2
  echo 'Set AFG_DEMO_DIR to the prepared project directory.' >&2
  exit 2
fi

if ! grep -Eq '^name:[[:space:]]*afg_fraud_demo[[:space:]]*$' "$demo_dir/docker-compose.yml"; then
  echo 'Refusing to control a different Docker Compose project.' >&2
  exit 2
fi

if [ ! -f "$demo_dir/.env" ]; then
  echo "Missing demo configuration in $demo_dir. Complete first-time setup before presenting." >&2
  exit 2
fi

if ! command -v docker >/dev/null 2>&1; then
  echo 'Docker is not available. Start Docker/Colima on this Mac first.' >&2
  exit 2
fi

if ! docker info >/dev/null 2>&1; then
  echo 'Docker is not running or this account cannot reach it. Start Docker/Colima and retry.' >&2
  exit 2
fi

run_demo() (
  cd "$demo_dir"
  sh scripts/demo.sh "$@"
)

show_status() (
  cd "$demo_dir"
  docker compose --profile stream ps
)

case "$action" in
  ready)
    run_demo start
    run_demo smoke
    show_status
    dashboard_port=$(sed -n 's/^DASHBOARD_PORT=//p' "$demo_dir/.env" | tail -n 1)
    dashboard_port=${dashboard_port:-18501}
    case "$dashboard_port" in *[!0-9]*|'') echo 'Invalid dashboard port in .env' >&2; exit 2 ;; esac
    dashboard_url="http://127.0.0.1:$dashboard_port"
    if command -v open >/dev/null 2>&1; then
      open "$dashboard_url"
    fi
    echo "AFG demo is ready at $dashboard_url. Start the live feed when you begin."
    ;;
  live)
    run_demo stream
    show_status
    echo 'Live synthetic feed started.'
    ;;
  pause)
    run_demo pause
    show_status
    echo 'Live synthetic feed paused.'
    ;;
  stop)
    run_demo stop
    show_status
    echo 'AFG demo stopped; its data remains on disk.'
    ;;
  status)
    show_status
    ;;
esac
