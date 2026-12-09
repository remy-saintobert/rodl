#!/usr/bin/env bash
# Build every devcontainer image and run a smoke test in each (DEV-5).
# Usage: scripts/check-images.sh [target ...]   (default: no-ros humble jazzy)
# gazebo is the Jazzy image built with SIMULATOR=gazebo (DEV-3), on request only.
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
declare -A base=(
  [no-ros]=python:3.10-slim
  [humble]=ros:humble-ros-core-jammy
  [jazzy]=ros:jazzy-ros-core-noble
  [gazebo]=ros:jazzy-ros-core-noble
)
targets=("$@")
[ ${#targets[@]} -eq 0 ] && targets=(no-ros humble jazzy)

for t in "${targets[@]}"; do
  img="rodl-dev:$t"
  echo "== $t (${base[$t]})"
  simulator=""; [ "$t" = gazebo ] && simulator=gazebo
  docker build -q -t "$img" --build-arg "BASE_IMAGE=${base[$t]}" --build-arg "SIMULATOR=$simulator" \
    "$root/.devcontainer" >/dev/null
  docker image inspect -f '   image size: {{.Size}} bytes' "$img"
  # bash -i reads ~/.bashrc: ROS sourced (if any) and venv activated.
  docker run --rm -e "TARGET=$t" "$img" bash -ic '
    echo "   python: $(python --version 2>&1) at $(command -v python)"
    echo "   uv: $(uv --version)"
    if [ -n "${ROS_DISTRO:-}" ]; then
      python -c "import xacro, ament_index_python, ruamel.yaml; print(\"   ROS\", \"$ROS_DISTRO\", \"xacro, ament_index_python, ruamel.yaml importable\")"
      echo "   colcon: $(command -v colcon)"
      echo "   check_urdf: $(command -v check_urdf || echo missing)"
      c++ --version >/dev/null 2>&1 && echo "   compiler: c++ $(c++ -dumpversion)" \
        || { echo "   no C++ compiler"; exit 1; }
      rosdep resolve urdf >/dev/null 2>&1 && echo "   rosdep: initialised and updated" \
        || { echo "   rosdep missing or not initialised"; exit 1; }
      if [ "$ROS_DISTRO" = jazzy ]; then
        python -c "import sdformat14; print(\"   SDFormat 14 importable\")" || exit 1
      fi
      if [ "$TARGET" = gazebo ]; then
        gz sim --versions >/dev/null && ros2 pkg prefix ur_description >/dev/null \
          && echo "   gz sim and the UR5e descriptions" || exit 1
      fi
    else
      python -c "import importlib.util as u; assert u.find_spec(\"ament_index_python\") is None; print(\"   no ROS packages visible\")"
    fi
  ' 2>/dev/null
done
