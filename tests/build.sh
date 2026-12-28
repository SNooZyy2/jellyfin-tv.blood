#!/usr/bin/env bash
set -euo pipefail
export HOME=/cache/home
mkdir -p "$HOME" /cache/app
rm -rf /cache/app/src
cp -r /src/app/. /cache/app/
cd /cache/app
blood pkg fetch
if [[ ${1:-} != --no-tests ]]; then
  blood test
fi
blood build -o jellyfin-tv
