#!/usr/bin/env bash
set -euo pipefail

readonly IMAGE="jellyfin-tv-build"
readonly CACHE="jellyfin-tv-cache"
readonly STATE="jellyfin-tv-state"

here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
server="${JELLYFIN_TV_SERVER:-}"
if [[ -z $server ]]; then
  printf 'run.sh: set JELLYFIN_TV_SERVER to your Jellyfin server, for example JELLYFIN_TV_SERVER=http://jellyfin.local:8096\n' >&2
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
  --rm --init --name jellyfin-tv
  --user "$user" --cap-drop ALL --security-opt no-new-privileges
  --tmpfs "/run/jellyfin-tv:uid=$(id -u),gid=$(id -g),mode=0700"
  -v "$CACHE:/cache:ro" -v "$STATE:/state"
  -v "$wayland:/run/host/wayland" -v "$here/session.sh:/session.sh:ro"
  --device /dev/dri
  -e HOME=/run/jellyfin-tv -e XDG_RUNTIME_DIR=/run/jellyfin-tv -e XDG_STATE_HOME=/state
  -e WAYLAND_DISPLAY=/run/host/wayland -e "WLR_BACKENDS=${WLR_BACKENDS:-wayland}" -e WLR_LIBINPUT_NO_DEVICES=1
  -e "JELLYFIN_TV_SERVER=$server" -e "JELLYFIN_TV_MPV_OPTIONS=${JELLYFIN_TV_MPV_OPTIONS:-}"
  -e "JELLYFIN_TV_LANG=${JELLYFIN_TV_LANG:-}" -e "JELLYFIN_TV_AUDIO=${JELLYFIN_TV_AUDIO:-}"
)
for node in /dev/dri/card* /dev/dri/renderD*; do
  options+=(--group-add "$(stat -c %g "$node")")
done
if [[ -S $runtime/pulse/native ]]; then
  options+=(-v "$runtime/pulse:/run/host/pulse" -e PULSE_SERVER=unix:/run/host/pulse/native)
else
  printf 'run.sh: no PulseAudio socket, jellyfin-tv.blood runs without sound\n' >&2
fi

exec docker run "${options[@]}" "$IMAGE" cage -- sh /session.sh
