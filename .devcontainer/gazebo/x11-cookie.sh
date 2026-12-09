#!/bin/sh
# Run on the host before the container starts (initializeCommand). Copies the cookie of
# the host display into a file the container mounts, as a cookie for any host name
# (family "ffff"): the container has its own host name. Without a display, the file is empty.
set -eu
cookie="$HOME/.cache/rodl/x11.xauth"
mkdir -p "$(dirname "$cookie")"
: > "$cookie"
if [ -n "${DISPLAY:-}" ] && command -v xauth >/dev/null 2>&1; then
  xauth nlist "$DISPLAY" | sed -e 's/^..../ffff/' | xauth -f "$cookie" nmerge -
fi
