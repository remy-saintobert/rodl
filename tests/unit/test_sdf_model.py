"""The SDF model of a resolved robot (GZ-9 to GZ-13, GZ-16, CMP-8, CMP-11, CMP-13, BND-9)."""
from pathlib import Path

import pytest

from rodl.execution.profiles import deployment
from rodl.execution.scopes import settle
from rodl.execution.sdf import model
from rodl.registry import read

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/registry"
INERTIAL = "{mass: 1, inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}"
LIMIT = "{lower: -1, upper: 1, effort: 10, velocity: 5}"


def generated(registry, name):
    run, found = deployment(registry, name)
    assert run is not None, found
    assert settle(run, lambda place, path: path, "controllers.yaml") == []
    tree, found, _ = model(run, lambda file: f"package://test/{file.value}")
    return tree, found


def test_the_rover_is_placed_by_its_massless_root_frame():
    root, found = generated(read([EXAMPLES]), "rover_01_gazebo")
    assert found == []
    assert root.attrib == {"version": "1.11"}
    model = root.find("model")
    assert model.get("name") == "rover_01"
    chassis = model.find("link[@name='base_chassis']")
    pose = chassis.find("pose")
    assert pose.get("relative_to") == "__model__"
    assert list(map(float, pose.text.split())) == [0, 0, 0.08, 0, 0, 0]
    assert chassis.findtext("inertial/mass") == "10.0"
    assert chassis.findtext("collision[@name='base_chassis_body_collision']/geometry/box/size") == "0.5 0.32 0.12"
    frame = model.find("frame[@name='base_footprint']")
    assert frame.get("attached_to") == "base_chassis"
    assert list(map(float, frame.findtext("pose").split())) == [0, 0, -0.08, 0, 0, 0]
    assert model.find("link[@name='base_footprint']") is None
    assert model.find("joint[@name='base_footprint_frame']") is None
    assert model.find("joint[@name='world_joint']") is None
    wheel = model.find("joint[@name='base_left_wheel_joint']")
    assert wheel.get("type") == "revolute"
    assert wheel.findtext("axis/xyz") == "0.0 1.0 0.0"
    assert wheel.findtext("axis/limit/effort") == "20.0"
    assert wheel.find("axis/limit/lower") is None
    assert model.find("joint[@name='base_caster_joint']").get("type") == "fixed"
    lidar = model.find("link[@name='lidar_body']")
    assert lidar.find("pose").get("relative_to") == "base_lidar_mount"
    assert model.findtext("joint[@name='lidar_attachment']/parent") == "base_chassis"


def test_fixed_base_uses_a_joint_to_world():
    root, found = generated(read([EXAMPLES]), "cell_07_gazebo")
    assert found == []
    world = root.find("model/joint[@name='world_joint']")
    assert world.get("type") == "fixed"
    assert world.findtext("parent") == "world"
    assert world.findtext("child") == "arm_base_link"


def small_robot(tmp_path, *, kind="revolute", inertial=True, child="tip", mimic=False):
    first = "{inertial: " + INERTIAL + "}" if inertial else "{}"
    extra_link = f"      end: {{inertial: {INERTIAL}}}\n" if mimic else ""
    limit = f", limit: {LIMIT}" if kind == "revolute" else ""
    extra_joint = ("      follow: {type: revolute, parent: tip, child: end, "
                   f"limit: {LIMIT}, mimic: {{joint: moving}}, dynamics: {{damping: 0.2}}}}\n") if mimic else ""
    (tmp_path / "model.rodl.yaml").write_text(f"""schema: 1
components:
  body@1.0.0:
    links:
      base: {first}
      {child}: {{inertial: {INERTIAL}}}
{extra_link}    joints:
      moving: {{type: {kind}, parent: base, child: {child}{limit}}}
{extra_joint}assemblies:
  a@1.0.0:
    mounts: {{arm: {{component: body@1.0.0}}}}
instances:
  i: {{version: 1.0.0, assembly: a@1.0.0}}
profiles:
  p@1.0.0: {{assembly: a@1.0.0, simulator: {{engine: gazebo}}}}
deployments:
  g: {{instance: i, profile: p@1.0.0}}
""", encoding="utf-8")
    return generated(read([tmp_path]), "g")


@pytest.mark.parametrize("kind", ["planar", "floating"])
def test_joint_types_sdf_cannot_represent(tmp_path, kind):
    _, found = small_robot(tmp_path, kind=kind)
    [error] = found
    assert error.code.name == "sdf.unsupported-joint"
    assert f"type '{kind}'" in error.message
    assert error.location.line == 8


def test_a_link_needs_inertial(tmp_path):
    _, found = small_robot(tmp_path, inertial=False)
    [error] = found
    assert error.code.name == "sdf.missing-inertial"
    assert "arm_base" in error.message and "make it a frame" in error.fix.message
    assert error.location.line == 5


def test_links_and_joints_share_a_namespace(tmp_path):
    _, found = small_robot(tmp_path, child="moving")
    [error] = found
    assert error.code.name == "sdf.name-taken"
    assert "arm_moving" in error.message
    assert error.also[0].location.line == 6


def test_mimic_defaults_and_dynamics(tmp_path):
    root, found = small_robot(tmp_path, mimic=True)
    assert found == []
    axis = root.find("model/joint[@name='arm_follow']/axis")
    assert axis.findtext("dynamics/damping") == "0.2"
    mimic = axis.find("mimic")
    assert mimic.get("joint") == "arm_moving"
    assert [mimic.findtext(key) for key in ("multiplier", "offset", "reference")] == ["1.0", "0.0", "0.0"]
