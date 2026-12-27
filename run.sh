#!/usr/bin/env bash
set -euo pipefail

readonly IMAGE="hemogoblin-build"
readonly CACHE="hemogoblin-cache"
readonly STATE="hemogoblin-state"

here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
server="${HEMOGOBLIN_JELLYFIN:-}"
if [[ -z $server ]]; then
  printf 'run.sh: set HEMOGOBLIN_JELLYFIN to your Jellyfin server, for example HEMOGOBLIN_JELLYFIN=http://jellyfin.local:8096\n' >&2
  exit 64
fi
runtime="${XDG_RUNTIME_DIR:?XDG_RUNTIME_DIR is not set}"
wayland="${WAYLAND_DISPLAY:?run.sh needs a Wayland session}"
[[ $wayland == /* ]] || wayland="$runtime/$wayland"
user="$(id -u):$(id -g)"

docker build -q -t "$IMAGE" -f "$here/Containerfile" "$here" >/dev/null
docker run --rm --user "$user" --cap-drop ALL --security-opt no-new-privileges \
  -v "$here/app:/src/app:ro" -v "$here/tests:/src/tests:ro" -v "$CACHE:/cache" \
  "$IMAGE" bash /src/tests/build.sh --no-tests

options=(
  --rm --init --name hemogoblin
  --user "$user" --cap-drop ALL --security-opt no-new-privileges
  --tmpfs "/run/hemogoblin:uid=$(id -u),gid=$(id -g),mode=0700"
  -v "$CACHE:/cache:ro" -v "$STATE:/state"
  -v "$wayland:/run/host/wayland" -v "$here/session.sh:/session.sh:ro"
  --device /dev/dri
  -e HOME=/run/hemogoblin -e XDG_RUNTIME_DIR=/run/hemogoblin -e XDG_STATE_HOME=/state
  -e WAYLAND_DISPLAY=/run/host/wayland -e "WLR_BACKENDS=${WLR_BACKENDS:-wayland}" -e WLR_LIBINPUT_NO_DEVICES=1
  -e "HEMOGOBLIN_JELLYFIN=$server" -e "HEMOGOBLIN_MPV_OPTIONS=${HEMOGOBLIN_MPV_OPTIONS:-}"
  -e "HEMOGOBLIN_LANG=${HEMOGOBLIN_LANG:-}" -e "HEMOGOBLIN_AUDIO=${HEMOGOBLIN_AUDIO:-}"
)
for node in /dev/dri/card* /dev/dri/renderD*; do
  options+=(--group-add "$(stat -c %g "$node")")
done
if [[ -S $runtime/pulse/native ]]; then
  options+=(-v "$runtime/pulse:/run/host/pulse" -e PULSE_SERVER=unix:/run/host/pulse/native)
else
  printf 'run.sh: no PulseAudio socket, Hemogoblin runs without sound\n' >&2
fi

exec docker run "${options[@]}" "$IMAGE" cage -- sh /session.sh
