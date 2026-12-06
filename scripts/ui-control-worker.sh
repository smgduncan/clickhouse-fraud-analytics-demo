#!/bin/sh
set -eu
cd "$(dirname "$0")/.."

project_dir=$(pwd -P)
control="$project_dir/.runtime/ui-control"
worker="$project_dir/scripts/ui-control-worker.sh"
mkdir -p "$control"
mode=${1:-}

case "$mode" in
  start)
    if ! command -v python3 >/dev/null 2>&1; then
      echo 'Python 3 is unavailable on this Mac; dashboard controls remain offline.' >&2
      exit 0
    fi
    snapshot=${2:-}
    if [ -z "$snapshot" ] && [ -s "$control/baseline-path" ]; then
      snapshot=$(cat "$control/baseline-path")
    fi
    if [ -n "$snapshot" ]; then
      snapshot=$(cd "$snapshot" && pwd -P)
      test -s "$snapshot/data.tar.gz"
      test -s "$snapshot/.env"
      (cd "$snapshot" && shasum -a 256 -c SHA256SUMS >/dev/null)
    fi
    previous_snapshot=$(cat "$control/baseline-path" 2>/dev/null || true)
    current=$(cat "$control/pid" 2>/dev/null || true)
    if [ -n "$current" ] && kill -0 "$current" 2>/dev/null; then
      if [ -f "$control/processing" ]; then
        echo 'A demo control action is still in progress.'
        exit 0
      fi
      if [ "$snapshot" = "$previous_snapshot" ] && [ -f "$control/heartbeat" ]; then
        now=$(date +%s)
        touched=$(stat -f %m "$control/heartbeat")
        if [ "$((now - touched))" -lt 5 ]; then
          echo 'Demo UI controller already running.'
          exit 0
        fi
      fi
      kill "$current" 2>/dev/null || true
      sleep 1
    fi
    if [ -n "$snapshot" ]; then
      printf '%s\n' "$snapshot" > "$control/baseline-path"
    else
      rm -f "$control/baseline-path"
    fi
    rm -f "$control/heartbeat" "$control/reset-enabled"
    python3 - "$worker" "$control/worker.log" <<'PY'
import subprocess
import sys

with open(sys.argv[2], "ab", buffering=0) as log:
    subprocess.Popen(
        ["/bin/sh", sys.argv[1], "run"],
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
        close_fds=True,
    )
PY
    sleep 1
    current=$(cat "$control/pid" 2>/dev/null || true)
    if [ -z "$current" ] || ! kill -0 "$current" 2>/dev/null || [ ! -f "$control/heartbeat" ]; then
      echo 'Demo UI controller failed to start; see .runtime/ui-control/worker.log.' >&2
      exit 1
    fi
    echo 'Demo UI controller ready.'
    ;;
  stop)
    if [ -f "$control/processing" ]; then
      echo 'A demo control action is in progress; wait for it to finish before stopping.' >&2
      exit 1
    fi
    current=$(cat "$control/pid" 2>/dev/null || true)
    if [ -n "$current" ]; then kill "$current" 2>/dev/null || true; fi
    rm -f "$control/pid" "$control/heartbeat" "$control/reset-enabled"
    ;;
  run)
    snapshot=$(cat "$control/baseline-path" 2>/dev/null || true)
    printf '%s\n' "$$" > "$control/pid"
    trap 'exit 0' INT TERM
    trap 'rm -f "$control/pid" "$control/heartbeat" "$control/reset-enabled"' EXIT
    if [ -f "$control/processing" ]; then
      rm -f "$control/processing"
      printf 'failed\n' > "$control/status"
    else
      printf 'idle\n' > "$control/status"
    fi
    if [ -n "$snapshot" ]; then touch "$control/reset-enabled"; else rm -f "$control/reset-enabled"; fi
    while :; do
      touch "$control/heartbeat"
      if [ -f "$control/request" ] && mv "$control/request" "$control/processing" 2>/dev/null; then
        action=$(cat "$control/processing")
        case "$action" in
          start)
            printf 'starting\n' > "$control/status"
            if sh scripts/demo.sh stream; then printf 'running\n' > "$control/status"; else printf 'failed\n' > "$control/status"; fi
            ;;
          pause)
            printf 'pausing\n' > "$control/status"
            if sh scripts/demo.sh pause; then printf 'paused\n' > "$control/status"; else printf 'failed\n' > "$control/status"; fi
            ;;
          restore)
            if [ -z "$snapshot" ]; then
              printf 'failed\n' > "$control/status"
            else
              printf 'restoring\n' > "$control/status"
              if sh scripts/restore-demo.sh "$snapshot" --yes; then printf 'restored\n' > "$control/status"; else printf 'failed\n' > "$control/status"; fi
            fi
            ;;
          *) printf 'failed\n' > "$control/status" ;;
        esac
        rm -f "$control/processing"
      fi
      sleep 1
    done
    ;;
  *) echo 'Usage: sh scripts/ui-control-worker.sh {start [SNAPSHOT]|stop}' >&2; exit 2 ;;
esac
