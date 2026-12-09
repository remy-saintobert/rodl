"""The example platform of the UR5e cell starts its deployments: every driver is mapped, the world is valid and has no
model the robot collides with, controllers are spawned, and the real camera keeps its configured streams
(BND-17, BND-24, BND-25, BND-29, GZ-17)."""
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from rodl.bundle import generate_bundle
from rodl.packages import PackageIndex
from rodl.registry import read
from rodl_launch import plan as P

ROOT = Path(__file__).resolve().parents[2]
EXAMPLE = ROOT / "examples/real_robot"
STANDARD = ROOT / "ros/rodl_descriptions/registry"


@pytest.mark.parametrize("variant, arm_controller, camera", [
    ("gazebo", "joint_trajectory_controller", "parameter_bridge"),
    ("real", "scaled_joint_trajectory_controller", "realsense2_camera_node"),
    ("mock", "joint_trajectory_controller", None),
])
def test_the_example_platform_plans_each_deployment(tmp_path, variant, arm_controller, camera):
    deployment = f"ur5e_03_{variant}"
    result = generate_bundle(read([EXAMPLE / "registry", STANDARD]), "ur_cell", deployments=[deployment],
                             packages=PackageIndex([]))
    assert result.ok, result.diagnostics
    bundle = result.write(tmp_path / "src")
    for path in (bundle / "deployments").rglob("*"):  # as the installation does (BND-22)
        if path.suffix in (".sdf", ".yaml"):
            path.write_text(path.read_text().replace("package://ur_cell/", f"{bundle}/"))
    plan = P.plan(bundle, deployment, P.read_platform(EXAMPLE / "platform.yaml"), tmp_path / "work")
    processes = {process.name: process for process in plan.processes}
    assert {"joint_state_broadcaster", arm_controller, "robotiq_gripper_controller"} <= set(
        processes["controllers"].arguments
    )
    if camera is None:
        assert "wrist_camera" not in processes
    else:
        assert processes["wrist_camera"].executable == camera


def test_the_real_cell_keeps_its_camera_motion_streams():
    deployment = "ur5e_03_real"
    result = generate_bundle(read([EXAMPLE / "registry", STANDARD]), "ur_cell", deployments=[deployment],
                             packages=PackageIndex([]))
    assert result.ok, result.diagnostics
    yaml = YAML(typ="safe")
    driver = yaml.load(result.files[f"deployments/{deployment}/drivers/wrist_camera.yaml"])
    parameters = driver["/**"]["ros__parameters"]
    assert parameters["serial_no"] == "_934222071234"
    assert parameters["enable_gyro"] is True
    assert parameters["enable_accel"] is True


def test_the_example_world_has_a_floor_a_light_and_nothing_else():
    platform = P.read_platform(EXAMPLE / "platform.yaml")
    world = ET.parse(platform["world"]).getroot().find("world")
    assert [model.get("name") for model in world.findall("model")] == ["ground"]
    assert world.find("light").get("type") == "directional"
    assert world.find("model/link/visual") is not None
    assert world.find("scene/sky") is None
