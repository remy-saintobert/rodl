#!/usr/bin/env bash
# Build the Jazzy simulator image and run the installed-bundle integration check.
set -euo pipefail
root="$(cd "$(dirname "$0")/.." && pwd)"
image="${RODL_GAZEBO_IMAGE:-rodl-dev:gazebo}"
if [ -z "${RODL_GAZEBO_IMAGE:-}" ]; then
  "$root/scripts/check-images.sh" gazebo
fi
docker run --rm -v "$root:/ws:ro" -w /tmp "$image" bash -ic '
  source /opt/ros/jazzy/setup.bash
  export PATH="$PATH:/opt/ros/jazzy/opt/gz_tools_vendor/bin"
  timeout 170 /ws/tests/integration/launch-gazebo.sh "$@"
' rodl-gazebo "$@"
