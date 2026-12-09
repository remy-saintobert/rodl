#!/usr/bin/env bash
# BND-21, BND-24 and BND-29. Launch a real generated package in headless Gazebo.
# Run on Jazzy with the Gazebo Harmonic ROS plugins and controllers installed.
set -eo pipefail
set -m
root="$(cd "$(dirname "$0")/../.." && pwd)"
fixtures="$root/tests/integration/fixtures"
mode=launch
case "${1:-}" in
  --plain|--shared|--adapters|--desk|--dry-run)
    mode="${1#--}"
    shift
    ;;
esac
deployment_name=cell_07_gazebo
if [ "${1:-}" = "--rover" ]; then
  deployment_name=rover_arm_01_gazebo
  shift
fi
if [ "$mode" = desk ]; then deployment_name=cell_07_desk; fi
namespace="${1:-}"
launch_args=()
if [ -n "$namespace" ]; then launch_args+=("namespace:=$namespace"); fi
manager="${namespace}/controller_manager"
check_args=()
if [ -n "$namespace" ]; then
  check_args=(--ros-args -r "__ns:=$namespace" -r /tf:=tf -r /tf_static:=tf_static)
fi
scratch="$(mktemp -d)"
cd "$scratch"
export ROS_DOMAIN_ID="${RODL_TEST_DOMAIN_ID:-72}"
export GZ_PARTITION="rodl-m7-$ROS_DOMAIN_ID-$$"
pids=()
cleanup() {
  local status=$?
  for pid in "${pids[@]}"; do kill -INT -- "-$pid" 2>/dev/null || true; done
  for pid in "${pids[@]}"; do wait "$pid" 2>/dev/null || true; done
  if [ "$status" -ne 0 ]; then tail -n 80 ./*.log; fi
  cd /
  rm -rf "$scratch"
}
trap cleanup EXIT

packages=("$root/ros/rodl" "$root/ros/rodl_launch")
if [ "$mode" = adapters ] || [ "$mode" = desk ]; then packages+=("$fixtures/adapters"); fi
colcon build --paths "${packages[@]}" --build-base core-build --install-base core-install
source core-install/setup.bash
python3 - "$root/examples/registry" "$deployment_name" <<'PY'
import sys
from rodl.bundle import generate_bundle
from rodl.registry import read

bundle = generate_bundle(read([sys.argv[1]]), "factory", deployments=[sys.argv[2]])
print(bundle.write("bundles"))
PY
colcon build --paths bundles/factory --build-base bundle-build --install-base install
source install/setup.bash
start() {
  local label=$1
  shift
  "$@" >"$label.log" 2>&1 &
  pids+=("$!")
}

bundle="$scratch/install/factory/share/factory"
if [ "$mode" = plain ]; then
  deployment="$bundle/deployments/cell_07_gazebo"
  export GZ_SIM_SYSTEM_PLUGIN_PATH="${LD_LIBRARY_PATH:-}"
  start gz gz sim -r -s --headless-rendering "$fixtures/world.sdf"
  start description ros2 run robot_state_publisher robot_state_publisher --ros-args \
    -p robot_description:="$(cat "$deployment/robot.urdf")" -p use_sim_time:=true
  timeout 30 bash -c '
    until gz service -l | grep -Fxq /world/cell/create; do sleep 1; done
  '
  spawn="$(gz service -s /world/cell/create --reqtype gz.msgs.EntityFactory --reptype gz.msgs.Boolean \
    --timeout 10000 --req "sdf_filename: \"$deployment/robot.sdf\"")"
  printf '%s\n' "$spawn" | grep -q 'data: true'
  start clock ros2 run ros_gz_bridge parameter_bridge '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock'
  for camera in scene_camera wrist_camera; do
    start "$camera" ros2 run ros_gz_bridge parameter_bridge --ros-args -r "__node:=$camera" \
      --params-file "$deployment/drivers/$camera.yaml" -p use_sim_time:=true
  done
  start controllers ros2 run controller_manager spawner arm_trajectory joint_state_broadcaster
elif [ "$mode" = shared ]; then
  start shared python3 "$root/tests/integration/shared_world.py" "$bundle" "$fixtures/platform.yaml"
  for robot in /r1 /r2; do
    timeout 45 bash -c '
      until ros2 control list_controllers -c "$1" 2>/dev/null | grep -Eq "^arm_trajectory.*[[:space:]]active"; do sleep 1; done
    ' bash "$robot/controller_manager"
  done
  RODL_OBSERVE_ROBOT=/r2 timeout 65 python3 "$root/tests/integration/verify_robot.py" cell sim \
    --ros-args -r __ns:=/r1 -r /tf:=tf -r /tf_static:=tf_static
  timeout 65 python3 "$root/tests/integration/verify_robot.py" cell sim \
    --ros-args -r __ns:=/r2 -r /tf:=tf -r /tf_static:=tf_static
  exit
elif [ "$mode" = dry-run ]; then
  ros2 launch rodl_launch deploy.launch.py bundle:="$bundle" deployment:="$deployment_name" \
    platform:="$fixtures/platform.yaml" inactive:=arm_trajectory dry_run:=true >plan.log
  python3 - <<'PYTEST'
import json
from pathlib import Path

text = Path("plan.log").read_text()
result, _ = json.JSONDecoder().raw_decode(text[text.index('{'):])
inactive = next(p for p in result["processes"] if p["name"] == "controllers_inactive")
assert inactive["arguments"][:2] == ["arm_trajectory", "--inactive"], result
assert all(not Path(path).exists() for path in result["files"])
PYTEST
  exit
elif [ "$mode" = adapters ] || [ "$mode" = desk ]; then
  start launch ros2 launch rodl_launch deploy.launch.py bundle:="$bundle" \
    deployment:="$deployment_name" platform:="$fixtures/platform_adapters.yaml" "${launch_args[@]}"
  timeout 40 bash -c '
    until ros2 service list | grep -Fx "$1" >/dev/null; do sleep 1; done
  ' bash "$namespace/wrist_camera/set_enabled"
  # The bridge may come up after the service: with its type, echo waits for the topic.
  timeout 15 ros2 topic echo --once "$namespace/wrist_camera/depth" sensor_msgs/msg/Image --no-arr >camera.log
  grep -q 'frame_id: wrist_camera_optical' camera.log
  timeout 10 ros2 service call "$namespace/wrist_camera/set_enabled" std_srvs/srv/SetBool '{data: true}' >service.log
  grep -q 'success=True' service.log
  exit
else
  start launch ros2 launch rodl_launch deploy.launch.py bundle:="$bundle" \
    deployment:="$deployment_name" platform:="$fixtures/platform.yaml" "${launch_args[@]}"
fi
timeout 40 bash -c '
  until ros2 control list_controllers -c "$1" 2>/dev/null | grep -Eq "[[:space:]]active([[:space:]]|$)"; do sleep 1; done
' bash "$manager"
if [ "$deployment_name" = rover_arm_01_gazebo ]; then
  timeout 60 python3 "$root/tests/integration/verify_rover.py" sim "${check_args[@]}"
  timeout 60 python3 "$root/tests/integration/verify_robot.py" rover_arm sim "${check_args[@]}"
else
  timeout 100 python3 "$root/tests/integration/verify_robot.py" cell sim "${check_args[@]}"
fi
