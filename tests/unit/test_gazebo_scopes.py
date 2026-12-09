"""`${...}` in Gazebo content, in the scope of its writer (REF-2, REF-3, REF-4, REF-5, REF-15, GZ-7): `simulation`
of a component as the description reads it; a `gazebo` block of a driver like its driver; `simulator` with names
that carry the mount path, and `${generated:controllers}` there only. The topics a deployment publishes in Gazebo
are listed (BND-19): the whole text of a sensor's `topic` and of a value that starts with `${topic:}`."""
import math
import textwrap
from pathlib import Path

import pytest

from rodl.description.robot import robot
from rodl.diagnostics import Severity, catalogue
from rodl.execution.profiles import deployment
from rodl.execution.scopes import settle
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/registry"
CONTROLLERS = "package://bundle/controllers.yaml"


def files(place, path):
    return f"package://bundle/files/{path}"


def settled(tmp_path, text="", name="cell_07_gazebo"):
    """The deployment `name` of the example registry with the entries of `text`, resolved, then settled."""
    lines = text.splitlines(keepends=True)
    text = lines[0].lstrip() + textwrap.dedent("".join(lines[1:])) if lines else ""
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + text, encoding="utf-8")
    registry = read([EXAMPLES, tmp_path])
    assert registry.diagnostics == []
    run, found = deployment(registry, name)
    assert run is not None, found
    return run, settle(run, files, CONTROLLERS)


def codes(found):
    return [(d.code, d.message) for d in found]


def test_the_example_lists_the_topics_of_its_bundle(tmp_path):
    """examples/bundle/deployments/cell_07_gazebo/drivers.yaml: the topics of sensors and of `sdf`, not those of a
    process (`gz_bridge` names `${topic:depth}` for ROS)."""
    run, found = settled(tmp_path)
    assert found == []
    assert run.topics == ["gripper/touch", "scene_camera/depth", "wrist_camera/depth"]


def test_a_gazebo_block_reads_like_its_driver(tmp_path):
    """The parameters of the set with the values of the deployment, `component.` of the mount, references at the
    mount; `origin` is evaluated, `topic` is under the mount path (GZ-7), the other fields are literal."""
    run, _ = settled(tmp_path)
    depth = run.drivers["wrist_camera",].values["gazebo"]["sensors"]["depth"]
    assert depth == {"type": "depth_camera", "at": "optical",
                     "origin": {"rpy": [math.pi / 2, -math.pi / 2, 0]}, "topic": "wrist_camera/depth",
                     "sdf": {"update_rate": 30, "gz_frame_id": "wrist_camera_optical",
                             "camera": {"horizontal_fov": 1.2, "image": {"width": 640, "height": 480},
                                        "clip": {"near": 0.2, "far": 6}}}}
    touch = run.drivers["gripper",].values["gazebo"]["sensors"]["touch"]
    assert touch["sdf"] == {"contact": {"collision": "gripper_palm_shell_collision", "topic": "gripper/touch"}}
    assert "topic" not in touch


SET = """\
drivers:
  lamp_set@1.0.0:
    component: camera@^1.0.0
    parameters: {power: 3}
    drivers:
      gazebo:
        gazebo:
          sensors: {light: {type: camera, joint: "${joint:none}", origin: {xyz: ["${power / 10}", 0, 0]}}}
          plugins:
            glow: {filename: "${power}", class: "a::Glow", parameters: {power: "${power}", fov: "${component.fov}", topic: "/${topic:glow}", at: "${link:body}"}}
"""


def test_a_plugin_has_free_parameters_and_literal_fields(tmp_path):
    text = SET + """\
profiles:
  p@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    drivers: {wrist_camera: {driver: lamp_set@1.0.0/gazebo}}
deployments:
  d: {instance: cell_07, profile: p@1.0.0}
"""
    run, found = settled(tmp_path, text, "d")
    assert found == []
    gazebo = run.drivers["wrist_camera",].values["gazebo"]
    assert gazebo["plugins"]["glow"] == {"filename": "${power}", "class": "a::Glow", "parameters": {
        "power": 3, "fov": 1.2, "topic": "/wrist_camera/glow", "at": "wrist_camera_body"}}
    assert gazebo["sensors"]["light"]["joint"] == "${joint:none}"  # a name, literal
    assert gazebo["sensors"]["light"]["origin"] == {"xyz": [0.3, 0, 0]}
    assert "/wrist_camera/glow" in run.topics


def test_a_change_of_a_profile_reads_like_the_driver(tmp_path):
    """REF-15: content written at a mount in a profile or a deployment reads like the driver set of that mount."""
    text = """\
profiles:
  p@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    drivers:
      wrist_camera: {gazebo: {sensors: {depth: {sdf: {update_rate: "${rate * 2}", camera: {horizontal_fov: "${component.fov / 2}"}}}}}}
deployments:
  d: {instance: cell_07, profile: p@1.0.0, drivers: {wrist_camera: {parameters: {rate: 15}}}}
"""
    run, found = settled(tmp_path, text, "d")
    assert found == []
    sdf = run.drivers["wrist_camera",].values["gazebo"]["sensors"]["depth"]["sdf"]
    assert sdf["update_rate"] == 30 and sdf["camera"]["horizontal_fov"] == 0.6


def test_an_unknown_name_in_a_gazebo_block(tmp_path):
    text = """\
profiles:
  p@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    drivers:
      wrist_camera: {gazebo: {sensors: {depth: {origin: {xyz: ["${reach}", 0, 0]}, sdf: {a: "${link:lens}", b: "${generated:controllers}"}}}}}
deployments:
  d: {instance: cell_07, profile: p@1.0.0}
"""
    _, found = settled(tmp_path, text, "d")
    assert (catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'reach' in '${reach}'") in codes(found)
    assert (catalogue.REFERENCE_UNKNOWN_NAME, "mount 'wrist_camera' has no link 'lens'") in codes(found)
    assert any(d.code is catalogue.REFERENCE_NOT_ALLOWED and "in 'simulator' of a profile only" in d.message
               for d in found)


COMPONENT = """\
components:
  lamp@1.0.0:
    parameters: {mu: 0.5}
    links:
      bulb: {collisions: {glass: {geometry: {sphere: {radius: 0.05}}}}, inertial: {mass: 0.1, inertia: {ixx: 0.001, ixy: 0, ixz: 0, iyy: 0.001, iyz: 0, izz: 0.001}}}
    simulation:
      gazebo:
        links: {bulb: {sdf: {light: {"@name": "${link:bulb}", intensity: "${mu * 2}"}}}}
        collisions: {bulb/glass: {sdf: {surface: {friction: {ode: {mu: "${mu}"}}}}}}
assemblies:
  lit_cell@1.0.0:
    extends: picking_cell@1.0.0
    parameters: {grip: 0.8}
    mounts:
      lamp:
        component: lamp@1.0.0
        attach: {to: arm/base_link}
        parameters: {mu: 0.7}
      gripper:
        simulation: {gazebo: {collisions: {palm/shell: {sdf: {surface: {friction: {ode: {mu: "${grip}", mu2: "${grip}"}}}}}}}}
instances:
  lit_07:
    version: 1.0.0
    assembly: lit_cell@1.0.0
    mounts:
      lamp: {simulation: {gazebo: {links: {bulb: {sdf: {light: {intensity: "${component.mu * 10}"}}}}}}}
profiles:
  lit_gazebo@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: lit_cell@^1.0.0
deployments:
  d: {instance: lit_07, profile: lit_gazebo@1.0.0}
"""


def test_simulation_reads_the_names_of_its_writer(tmp_path):
    """REF-5: a component its parameters (with the values of the mount), a mount of an assembly the parameters of
    the assembly, an instance `component.`; references at the mount."""
    run, found = settled(tmp_path, COMPONENT, "d")
    assert found == []
    assert run.simulation["lamp",] == {
        "links": {"bulb": {"sdf": {"light": {"@name": "lamp_bulb", "intensity": 7.0}}}},
        "collisions": {"bulb/glass": {"sdf": {"surface": {"friction": {"ode": {"mu": 0.7}}}}}}}
    assert run.simulation["gripper",] == {
        "collisions": {"palm/shell": {"sdf": {"surface": {"friction": {"ode": {"mu": 0.8, "mu2": 0.8}}}}}}}
    assert ("arm",) not in run.simulation


def test_a_parameter_read_in_simulation_only_is_used(tmp_path):
    """ASM-10: `grip` is read by the `simulation` of a mount alone; the description counts it as used."""
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + COMPONENT, encoding="utf-8")
    _, found = robot(read([EXAMPLES, tmp_path]), "lit_07")
    assert [d for d in found if d.code is catalogue.PARAMETER_UNUSED] == []


def test_simulation_is_not_replaced_without_a_simulator(tmp_path):
    """GZ-3: `simulation` is written when the profile has an engine; else it is not read."""
    text = COMPONENT.replace('"${mu}"', '"${link:none}"').replace(
        "profiles:\n", "profiles:\n  lit_real@1.0.0: {extends: picking_cell_real@1.0.0, assembly: lit_cell@^1.0.0}\n"
    ) + "  real: {instance: lit_07, profile: lit_real@1.0.0}\n"
    run, found = settled(tmp_path, text, "real")
    assert found == []
    assert run.simulation == {} and run.simulated is None and run.topics == []


SIMULATOR = """\
profiles:
  p@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    simulator:
      plugins:
        ros2_control: {parameters: {parameters: "${generated:controllers}", joint: "${joint:arm/elbow}", n: "${2 * pi}", t: "${topic:gripper/state}"}}
      sdf: {self_collide: true, link: {"@name": "${link:gripper/palm}"}}
deployments:
  d: {instance: cell_07, profile: p@1.0.0}
"""


def test_the_simulator_reads_constants_and_names_with_their_mount(tmp_path):
    """REF-15: no parameter, names carry the mount path; `${generated:controllers}` the text given."""
    run, found = settled(tmp_path, SIMULATOR, "d")
    assert found == []
    assert run.simulated == {
        "engine": "gazebo", "fixed_base": True, "step": 0.001,
        "plugins": {"ros2_control": {"filename": "gz_ros2_control-system",
                                     "class": "gz_ros2_control::GazeboSimROS2ControlPlugin",
                                     "parameters": {"parameters": CONTROLLERS, "joint": "arm_elbow",
                                                    "n": 2 * math.pi, "t": "gripper/state"}}},
        "sdf": {"self_collide": True, "link": {"@name": "gripper_palm"}}}
    assert "gripper/state" in run.topics


def test_the_simulator_reads_no_parameter(tmp_path):
    text = SIMULATOR.replace('"${2 * pi}"', '"${width}"').replace('"${joint:arm/elbow}"', '"${joint:elbow}"')
    _, found = settled(tmp_path, text, "d")
    assert any(d.code is catalogue.EXPRESSION_UNKNOWN_NAME and "'width'" in d.message for d in found)
    assert any(d.code is catalogue.REFERENCE_UNKNOWN_NAME and "'elbow' names no mount" in d.message for d in found)


@pytest.mark.parametrize("value, listed", [
    ('"${topic:gripper/a}"', ["gripper/a"]),
    ('"/${topic:gripper/a}"', ["/gripper/a"]),
    ('"${topic:gripper/a}/raw"', ["gripper/a/raw"]),
    ('"/robot/a"', []),                                           # literal: the author's (BND-19)
    ('["${topic:gripper/a}", "${topic:gripper/b}"]', ["gripper/a", "gripper/b"]),
    ('"$${topic:gripper/a}"', []),
])
def test_which_topics_are_listed(tmp_path, value, listed):
    text = SIMULATOR.replace('"${topic:gripper/state}"', value)
    run, found = settled(tmp_path, text, "d")
    assert found == []
    assert sorted(set(run.topics) - {"gripper/touch", "scene_camera/depth", "wrist_camera/depth"}) == listed


def test_a_topic_in_the_middle_of_a_text_is_not_listed(tmp_path):
    """BND-19: a platform could not give it a namespace."""
    text = SIMULATOR.replace('"${topic:gripper/state}"', '"/ns/${topic:gripper/state}"')
    run, found = settled(tmp_path, text, "d")
    assert "/ns/gripper/state" not in run.topics
    [warning] = found
    assert (warning.code, warning.severity) == (catalogue.TOPIC_NOT_LISTED, Severity.WARNING)
    assert warning.message == ("'/ns/${topic:gripper/state}' is not listed in the topics of the simulator: "
                               "the text does not start with '${topic:...}'")
    assert warning.location.line == text.splitlines().index(
        next(l for l in text.splitlines() if "/ns/" in l)) + 2  # schema: 1 comes first
