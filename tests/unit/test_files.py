"""The files of a deployment folder (BND-2, BND-5, BND-8, BND-10 to BND-15, BND-17 to BND-20,
DRV-7, DRV-10, ASM-16, BND-9, GZ-14, INS-10):
`robot.urdf`, the description unchanged (INS-10) with the `ros2_control` blocks, `drivers.yaml`, `controllers.yaml`
when there is something for it, and the parameter file of each driver. examples/bundle/deployments/cell_07_real
and cell_07_desk are the oracle (BND-14), as is cell_07_gazebo for its simulator metadata (BND-18, BND-19)."""
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from rodl.description.robot import robot
from rodl.description.urdf import urdf
from rodl.diagnostics import Severity, catalogue
from rodl.execution.files import files
from rodl.execution.profiles import deployment
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/registry"
BUNDLE = ROOT / "examples/bundle/deployments"


def mesh(file):
    return "package://b/" + file.value


def file(place, path):
    return "package://b/files/" + path


def generated(tmp_path, text="", name="cell_07_real", *, file_for=file):
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + text, encoding="utf-8")
    registry = read([EXAMPLES, tmp_path])
    assert registry.diagnostics == []
    run, found = deployment(registry, name)
    assert run is not None, found
    return files(run, mesh, file_for, "controllers.yaml")


@pytest.mark.parametrize("name, paths", [
    ("cell_07_real", ["controllers.yaml", "drivers.yaml", "drivers/gripper.yaml", "drivers/wrist_camera.yaml"]),
    ("cell_07_desk", ["drivers.yaml", "drivers/wrist_camera.yaml"]),
])
def test_the_files_of_the_example_bundle(tmp_path, name, paths):
    """BND-10 to BND-15: byte for byte; BND-5: no `controllers.yaml` when there is nothing for it."""
    out, found = generated(tmp_path, name=name)
    assert found == []
    assert sorted(out) == sorted(["robot.urdf", *paths])
    for path in paths:
        assert out[path] == (BUNDLE / name / path).read_text(encoding="utf-8"), path


def test_robot_urdf_is_the_instance_with_its_blocks(tmp_path):
    """Bundle §1: the description of the instance, then the `ros2_control` of the profile; INS-10: the deployment
    changes values of its drivers, never one of the description."""
    out, _ = generated(tmp_path)
    registry = read([EXAMPLES])
    instance = ET.fromstring(urdf(robot(registry, "cell_07")[0], mesh))
    root = ET.fromstring(out["robot.urdf"])
    for e in [*root, *instance]:
        e.tail = None  # the indent after the last one
    assert [ET.tostring(e) for e in root][:len(instance)] == [ET.tostring(e) for e in instance]
    assert [(e.tag, e.get("name")) for e in root][len(instance):] == [("ros2_control", "arm")]


def yaml(text):
    return YAML(typ="safe", pure=True).load(text)


DEPLOY = "deployments:\n  d:\n    instance: cell_07\n    profile: {profile}\n"


def test_controllers_yaml_when_only_the_controller_manager_has_parameters(tmp_path):
    """BND-5."""
    text = ("profiles:\n  p@1.0.0: {assembly: picking_cell@^1.0.0, controller_manager: {update_rate: 100}, "
            "drivers: {arm: {driver: acme_arm@1.0.0/mock}, gripper: {driver: none}, scene_camera: {driver: none}, "
            "wrist_camera: {driver: none}}}\n" + DEPLOY.format(profile="p@1.0.0"))
    out, found = generated(tmp_path, text, "d")
    assert found == []
    assert yaml(out["controllers.yaml"]) == {"/**/controller_manager": {"ros__parameters": {"update_rate": 100}}}
    assert yaml(out["drivers.yaml"])["controllers"] == {"file": "controllers.yaml", "names": []}


def test_a_controller_is_not_named_like_a_parameter_of_the_manager(tmp_path):
    """BND-8: the type of each controller is a parameter of the controller manager, under its name."""
    text = ("profiles:\n  p@1.0.0: {extends: picking_cell_real@1.0.0, assembly: picking_cell@^1.0.0, "
            "controllers: {update_rate: {type: a/B}}}\n" + DEPLOY.format(profile="p@1.0.0"))
    out, found = generated(tmp_path, text, "d")
    assert out == {}
    [d] = found
    assert (d.code, d.message) == (catalogue.CONTROLLER_NAME_TAKEN, "controller 'update_rate' is named like a "
                                   "parameter of controller_manager: both are keys of its parameters")
    assert d.also[0].label == "the parameter"


def test_controllers_yaml_when_the_simulator_names_it(tmp_path):
    """BND-5: `${generated:controllers}` in `simulator`."""
    text = ("profiles:\n  p@1.0.0: {assembly: picking_cell@^1.0.0, simulator: {engine: gazebo, plugins: {x: "
            "{filename: f, class: c, parameters: {p: '${generated:controllers}'}}}}, "
            "drivers: {arm: {driver: none}, gripper: {driver: none}, "
            "scene_camera: {driver: none}, wrist_camera: {driver: none}}}\n" + DEPLOY.format(profile="p@1.0.0"))
    out, found = generated(tmp_path, text, "d")
    assert all(d.code is catalogue.SDF_NOT_VALIDATED for d in found)
    assert yaml(out["controllers.yaml"]) == {"/**/controller_manager": {"ros__parameters": {}}}


def test_only_what_runs_is_listed(tmp_path):
    """BND-13: a mount at none, or whose driver has no process, is absent; DRV-7."""
    out, _ = generated(tmp_path)
    assert sorted(yaml(out["drivers.yaml"])["drivers"]) == ["gripper", "wrist_camera"]


def test_a_process_without_parameters_has_no_file(tmp_path):
    """BND-11."""
    text = ("drivers:\n  s@1.0.0: {component: camera@^1.0.0, drivers: {x: {process: {name: cam}}}}\n"
            + DEPLOY.format(profile="picking_cell_real@1.0.0") + "    drivers: {wrist_camera: {driver: s@1.0.0/x}}\n")
    out, found = generated(tmp_path, text, "d")
    assert found == []
    assert yaml(out["drivers.yaml"])["drivers"]["wrist_camera"] == {"component": "camera@1.0.0", "driver": "cam"}
    assert "drivers/wrist_camera.yaml" not in out


def test_a_mount_path_names_the_parameter_file(tmp_path):
    """BND-11, BND-20: `drivers/<mount path>.yaml`, mounts sorted."""
    text = ("instances:\n  two: {version: 1.0.0, assembly: dual_cell@1.0.0}\n"
            "deployments:\n  d: {instance: two, profile: dual_cell_real@1.0.0}\n")
    out, found = generated(tmp_path, text, "d")
    drivers = yaml(out["drivers.yaml"])["drivers"]
    assert list(drivers) == ["left/gripper", "left/scene_camera", "left/wrist_camera", "right/gripper",
                             "right/wrist_camera"]
    assert drivers["left/wrist_camera"]["parameters"] == "drivers/left/wrist_camera.yaml"
    assert yaml(out["drivers/left/wrist_camera.yaml"])["/**"]["ros__parameters"]["frame_id"] == \
        "left_wrist_camera_optical"
    assert yaml(out["drivers.yaml"])["ros2_control"] == ["left_arm", "right_arm"]


SET = """\
drivers:
  s@1.0.0:
    component: camera@^1.0.0
    drivers:
      x:
        process:
          name: cam
          parameters:
            "on": yes-text
            "1": one
            "null": ~
            float: 600.0
            small: 0.00001
            int: 3
            flag: true
            text: "0123"
            word: "on"
            url: "package://a/b: c"
            nested: {a: 1, b: [1, 2]}
            maps: [{a: 1}]
            mixed: [1, a]
            empty: []
"""


def test_types_are_kept_and_texts_quoted(tmp_path):
    """BND-15: every text quoted, and a key YAML 1.1 reads as another type; BND-12: a value that is no ROS
    parameter is written, with a warning."""
    out, found = generated(tmp_path, SET + DEPLOY.format(profile="picking_cell_real@1.0.0")
                           + "    drivers: {wrist_camera: {driver: s@1.0.0/x}}\n", "d")
    text = out["drivers/wrist_camera.yaml"]
    for line in ("    'on': 'yes-text'\n", "    '1': 'one'\n", "    'null': null\n", "    float: 600.0\n",
                 "    int: 3\n", "    flag: true\n", "    text: '0123'\n", "    word: 'on'\n",
                 "    url: 'package://a/b: c'\n", "    small: 1.0e-05\n"):  # YAML 1.1 reads 1e-05 as a text
        assert line in text, line
    values = yaml(text)["/**"]["ros__parameters"]
    assert values["small"] == 0.00001 and isinstance(values["small"], float)
    assert values["nested"] == {"a": 1, "b": [1, 2]}
    assert [(d.code, d.message) for d in found] == [
        (catalogue.PARAMETER_NOT_ROS, f"parameter '{key}' of the driver of mount 'wrist_camera' is no ROS parameter: "
                                      "it is written for a driver that is no ROS node")
        for key in ("null", "maps", "mixed", "empty")]
    assert all(d.severity is Severity.WARNING for d in found)
    line = (tmp_path / "t.rodl.yaml").read_text().splitlines()[found[0].location.line - 1]
    assert line[found[0].location.column - 1:].startswith('"null": ~')


def test_use_sim_time_is_the_platforms(tmp_path):
    """BND-12: the platform sets `use_sim_time`; a driver that writes it is refused."""
    text = ("drivers:\n  s@1.0.0: {component: camera@^1.0.0, drivers: {x: {process: {name: cam, parameters: "
            "{use_sim_time: true}}}}}\n" + DEPLOY.format(profile="picking_cell_real@1.0.0")
            + "    drivers: {wrist_camera: {driver: s@1.0.0/x}}\n")
    out, found = generated(tmp_path, text, "d")
    assert out == {}
    [d] = found
    assert (d.code, d.message) == (catalogue.PARAMETER_USE_SIM_TIME, "parameter 'use_sim_time' of the driver of mount "
                                   "'wrist_camera' is set by the platform: a driver does not write it")
    line = (tmp_path / "t.rodl.yaml").read_text().splitlines()[d.location.line - 1]
    assert line[d.location.column - 1:].startswith("use_sim_time")


def test_a_value_that_is_not_finite(tmp_path):
    """BND-15: `.inf` and `.nan` are refused in the parameter files and `controllers.yaml`."""
    text = ("drivers:\n  s@1.0.0: {component: camera@^1.0.0, drivers: {x: {process: {name: cam, parameters: "
            "{gain: {max: .inf}}}}}}\n"
            "profiles:\n  p@1.0.0: {extends: picking_cell_real@1.0.0, assembly: picking_cell@^1.0.0, "
            "controller_manager: {rate: .nan}}\n" + DEPLOY.format(profile="p@1.0.0")
            + "    drivers: {wrist_camera: {driver: s@1.0.0/x}}\n")
    out, found = generated(tmp_path, text, "d")
    assert out == {}
    assert [(d.code, d.message) for d in found] == [
        (catalogue.PARAMETER_NOT_FINITE, f"{v} is not a finite number: a parameter file has no such value")
        for v in (".inf", ".nan")]


def test_controllers_have_their_keys_under_any_namespace(tmp_path):
    """BND-8, BND-17: the manager with the type of each controller, then each controller that has parameters."""
    out, _ = generated(tmp_path)
    assert list(yaml(out["controllers.yaml"])) == ["/**/controller_manager", "/**/arm_trajectory"]


def test_an_error_writes_nothing(tmp_path):
    """BND-2: everything, or nothing."""
    text = ("drivers:\n  s@1.0.0: {component: camera@^1.0.0, drivers: {x: {process: {name: cam, parameters: "
            "{v: '${joint:nope}'}}}}}\n" + DEPLOY.format(profile="picking_cell_real@1.0.0")
            + "    drivers: {wrist_camera: {driver: s@1.0.0/x}}\n")
    out, found = generated(tmp_path, text, "d")
    assert out == {} and [d.code for d in found] == [catalogue.REFERENCE_UNKNOWN_NAME]


def test_the_same_run_gives_the_same_bytes(tmp_path):
    """BND-2."""
    assert generated(tmp_path)[0] == generated(tmp_path)[0]


@pytest.mark.parametrize("roots", [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")])
def test_every_example_deployment_gives_its_files(roots):
    registry = read([ROOT / root for root in roots])
    for name in registry.entries["deployments"]:
        run, _ = deployment(registry, name)
        out, found = files(run, mesh, file, "controllers.yaml")
        assert all(d.code is catalogue.SDF_NOT_VALIDATED for d in found) and "drivers.yaml" in out, (name, found)


@pytest.mark.parametrize("name", ["cell_07_gazebo", "rover_01_gazebo", "rover_arm_01_gazebo"])
def test_gazebo_deployment_writes_sdf_and_simulator_metadata(tmp_path, name):
    """BND-10, BND-18, BND-19."""
    out, _ = generated(tmp_path, name=name)
    assert ET.fromstring(out["robot.sdf"]).find("model").get("name") == name.removesuffix("_gazebo")
    simulator = yaml(out["drivers.yaml"])["simulator"]
    assert simulator["model"] == "robot.sdf"
    assert simulator["engine"] == "gazebo"
    if name == "cell_07_gazebo":
        assert out["drivers.yaml"] == (BUNDLE / name / "drivers.yaml").read_text(encoding="utf-8")
    else:
        assert "step" not in simulator and "solver" not in simulator
    assert generated(tmp_path, name=name)[0] == out


def test_a_model_error_aborts_deployment_output(tmp_path):
    """BND-2, GZ-14."""
    text = ("profiles:\n  p@1.0.0: {extends: picking_cell_gazebo@1.0.0, assembly: picking_cell@^1.0.0, "
            "simulator: {sdf: {link: {'@name': '${link:arm/base_link}', inertial: {mass: 99}}}}}\n"
            + DEPLOY.format(profile="p@1.0.0"))
    out, found = generated(tmp_path, text, "d")
    assert out == {}
    assert [d.code for d in found] == [catalogue.SDF_GENERATED_VALUE]


@pytest.mark.parametrize("written,controllers", [
    ("'$${generated:controllers}'", False),
    ("[{path: '${generated:controllers}'}]", True),
])
def test_only_resolved_controller_references_require_the_file(tmp_path, written, controllers):
    """BND-5 includes references inside lists and excludes escapes."""
    text = ("profiles:\n  p@1.0.0: {assembly: picking_cell@^1.0.0, simulator: {engine: gazebo, "
            "plugins: {x: {filename: f, class: c, parameters: {p: " + written + "}}}}, "
            "drivers: {arm: {driver: none}, gripper: {driver: none}, "
            "scene_camera: {driver: none}, wrist_camera: {driver: none}}}\n"
            + DEPLOY.format(profile="p@1.0.0"))
    out, found = generated(tmp_path, text, "d")
    assert out, found
    assert ("controllers.yaml" in out) == controllers


def test_solver_and_unique_xml_topics_are_written(tmp_path):
    """BND-18, BND-19: preserve the solver and include attribute topics once."""
    text = """\
profiles:
  p@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    simulator:
      solver: bullet-featherstone
      plugins:
        ros2_control:
          parameters:
            bridge:
              "@topic": "${topic:wrist_camera/depth}"
""" + DEPLOY.format(profile="p@1.0.0")
    out, found = generated(tmp_path, text, "d")
    assert out, found
    root = ET.fromstring(out["robot.sdf"])
    assert root.find("world") is None
    bridge = root.find("model/plugin[@filename='gz_ros2_control-system']/bridge")
    assert bridge.get("topic") == "wrist_camera/depth"
    expected = {"engine": "gazebo", "model": "robot.sdf", "step": 0.001, "solver": "bullet-featherstone",
                "topics": ["gripper/touch", "scene_camera/depth", "wrist_camera/depth"]}
    assert yaml(out["drivers.yaml"])["simulator"] == expected


def test_a_topic_with_a_file_reference_matches_the_written_text(tmp_path):
    """BND-19: record the resolved output without calling the file resolver again."""
    text = """\
profiles:
  p@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    simulator:
      plugins:
        ros2_control:
          parameters:
            bridge:
              "@topic": "${topic:wrist_camera/depth}/${file:one}"
""" + DEPLOY.format(profile="p@1.0.0")
    paths = iter(("one-1", "one-2"))
    out, found = generated(tmp_path, text, "d", file_for=lambda place, path: next(paths))
    assert out, found
    root = ET.fromstring(out["robot.sdf"])
    bridge = root.find("model/plugin[@filename='gz_ros2_control-system']/bridge")
    topic = bridge.get("topic")
    assert topic == "wrist_camera/depth/one-1"
    assert topic in yaml(out["drivers.yaml"])["simulator"]["topics"]



def test_gazebo_bundle_writes_a_mount_frame_without_a_physical_link(tmp_path):
    out, found = generated(tmp_path, """\
components:
  stand@1.0.0:
    links:
      body:
        inertial: {mass: 1, inertia: {ixx: 0.1, ixy: 0, ixz: 0, iyy: 0.1, iyz: 0, izz: 0.1}}
assemblies:
  frame_cell@1.0.0:
    mounts:
      stand:
        component: stand@1.0.0
        frames: {tcp: {parent: body}}
instances:
  with_frame: {version: 1.0.0, assembly: frame_cell@1.0.0}
profiles:
  frame_profile@1.0.0: {assembly: frame_cell@1.0.0, simulator: {engine: gazebo}}
deployments:
  with_frame: {instance: with_frame, profile: frame_profile@1.0.0}
""", "with_frame")
    assert out, found
    urdf_robot = ET.fromstring(out["robot.urdf"])
    link = urdf_robot.find("link[@name='stand_tcp']")
    assert link is not None and link.find("inertial") is None
    joint = urdf_robot.find("joint[@name='stand_tcp_frame']")
    assert joint.get("type") == "fixed"
    assert joint.find("parent").get("link") == "stand_body"
    assert joint.find("child").get("link") == "stand_tcp"
    assert [float(value) for value in joint.find("origin").get("xyz").split()] == [0, 0, 0]
    model = ET.fromstring(out["robot.sdf"]).find("model")
    assert model.find("link[@name='stand_tcp']") is None
    frame = model.find("frame[@name='stand_tcp']")
    assert frame.get("attached_to") == "stand_body"
    assert [float(value) for value in frame.findtext("pose").split()] == [0, 0, 0, 0, 0, 0]
