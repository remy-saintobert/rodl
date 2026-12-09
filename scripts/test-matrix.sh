#!/usr/bin/env bash
# Run the tests in every target (DEV-5, PKG-7): uv without ROS, colcon with ROS.
# Usage: scripts/test-matrix.sh [target ...]   (default: all targets)
# Builds the images first with scripts/check-images.sh if they are missing.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
targets=("$@")
[ ${#targets[@]} -eq 0 ] && targets=(no-ros humble jazzy)
failed=()

for t in "${targets[@]}"; do
  img="rodl-dev:$t"
  docker image inspect "$img" >/dev/null 2>&1 || "$root/scripts/check-images.sh" "$t" >/dev/null
  echo "== $t"
  if [ "$t" = no-ros ]; then
    # bash -i reads ~/.bashrc: venv activated.
    cmd='uv sync -q --locked && PYTHONPATH="/ws/ros/rodl_launch:${PYTHONPATH:-}" python -m pytest -q -p no:cacheprovider'
    mount="$root:/ws"
  else
    # Build out of the source tree, read only, as colcon does in CI.
    cmd='source /opt/ros/$ROS_DISTRO/setup.bash
      opts="--base-paths /ws --build-base /tmp/b --install-base /tmp/i"
      colcon --log-base /tmp/log build $opts >/dev/null || exit
      source /tmp/i/setup.bash
      # FMT-9: the tutorial reads the installed standard descriptions alongside its own registry.
      ros2 run rodl rodl check --ament --registry /ws/examples/real_robot/registry >/tmp/cell-check.log 2>&1 ||
        { cat /tmp/cell-check.log; exit 1; }
      colcon --log-base /tmp/log test $opts >/dev/null
      colcon --log-base /tmp/log test-result --test-result-base /tmp/b --verbose || exit
      python -m pytest -q -p no:cacheprovider /ws/tests/launcher || exit
      ros2 launch rodl_launch deploy.launch.py --show-args >/dev/null || exit
      ros2 run rodl rodl --help >/dev/null'
    mount="$root:/ws:ro"
  fi
  if docker run --rm -v "$mount" -w /ws "$img" bash -ic "$cmd" 2>/dev/null | sed 's/^/   /'; then
    :
  else
    failed+=("$t")
  fi
done

if [ ${#failed[@]} -gt 0 ]; then
  echo "FAILED: ${failed[*]}"
  exit 1
fi
echo "all targets passed"
