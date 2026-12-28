#!/usr/bin/env bash
set -euo pipefail

readonly JELLYFIN_IMAGE="jellyfin/jellyfin:12.1@sha256:78d3ea1207d1322471fcac39a614f004f2ccf7e878f95ab2977d752f07e4dd7e"
readonly IMAGE="jellyfin-tv-build"
readonly CACHE="jellyfin-tv-cache"

here="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"

case "${1:-}" in
-*)
  printf 'Usage: check.sh [pattern]\n' >&2
  exit 64
  ;;
esac
pattern="${1:-}"

network="jellyfin-tv-net-$$"
media="jellyfin-tv-media-$$"
server="jellyfin-tv-jellyfin-$$"
runner="jellyfin-tv-check-$$"
user="$(id -u):$(id -g)"

cleanup() {
  docker rm -f -v "$runner" "$server" >/dev/null 2>&1 || true
  docker volume rm "$media" >/dev/null 2>&1 || true
  docker network rm "$network" >/dev/null 2>&1 || true
}
trap cleanup EXIT

rm -rf "$here/results"
mkdir -p "$here/results"

docker build -t "$IMAGE" -f "$here/Containerfile" "$here"
docker network create "$network" >/dev/null
docker volume create "$media" >/dev/null

printf 'check: creating test videos\n'
docker run --rm --name "$runner" --network none -v "$media:/testmedia" -v "$here/tests:/src/tests:ro" \
  "$IMAGE" python3 -B /src/tests/testdata.py /testmedia

printf 'check: starting Jellyfin\n'
docker run -d --name "$server" --network "$network" --network-alias jellyfin -v "$media:/testmedia:ro" \
  "$JELLYFIN_IMAGE" >/dev/null

printf 'check: building and testing the app\n'
docker run --rm --name "$runner" --network "$network" --user "$user" \
  -v "$here/app:/src/app:ro" -v "$here/tests:/src/tests:ro" \
  -v "$here/session.sh:/src/session.sh:ro" \
  -v "$CACHE:/cache" -v "$here/results:/results" \
  -e HOME=/cache/home -e PYTHONDONTWRITEBYTECODE=1 \
  -e JELLYFIN_TV_BINARY=/cache/app/jellyfin-tv -e JELLYFIN_TV_RESULTS=/results \
  -e JELLYFIN_TV_SERVER=http://jellyfin:8096 -e "JELLYFIN_TV_PATTERN=$pattern" \
  "$IMAGE" bash -c 'bash /src/tests/build.sh && python3 /src/tests/run.py' || {
  docker logs "$server" >"$here/results/jellyfin.log" 2>&1 || true
  false
}
