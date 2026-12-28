#!/bin/sh
set -eu
unset DISPLAY

fit() {
  applied=""
  while :; do
    current="$(wlr-randr | awk '!/^ / { name = $1 } /current/ { split($1, size, "x"); print name, size[1]; exit }')"
    width="${current#* }"
    if [ -n "$current" ] && [ "$width" != "$applied" ]; then
      scale="$(awk -v width="$width" 'BEGIN { printf "%.6f", width / 1920 }')"
      if wlr-randr --output "${current% *}" --scale "$scale"; then applied="$width"; fi
    fi
    sleep 2
  done
}

fit &
watcher=$!
status=0
setsid "${JELLYFIN_TV_BINARY:-/cache/app/jellyfin-tv}" &
app=$!
wait "$app" || status=$?
kill -s KILL -- "-$app" 2>/dev/null || true
kill "$watcher"
exit "$status"
