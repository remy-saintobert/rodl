"""A deployment resolved: its profile and the chain it extends, the drivers and controllers chosen and changed,
`controller_manager`, `initial`, what a set serves (PRF-1 to PRF-8, PRF-10, DRV-2, ASM-14, INS-3, INS-5 to INS-7,
INS-9, FMT-16, FMT-23, FMT-25, FMT-26); CMP-6 with an `engine`."""
import textwrap
from pathlib import Path

import pytest

from rodl.description.nodes import Leaf, Map
from rodl.diagnostics import Location, Severity, catalogue
from rodl.execution.profiles import deployment
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/registry"


def resolved(tmp_path, text="", name="cell_07_real"):
    """The deployment `name` of the example registry, with the entries of `text` in a second root."""
    lines = text.splitlines(keepends=True)
    first = next((line for line in lines if line.strip()), "")
    indent = first[:len(first) - len(first.lstrip())]  # of a block written in the test; `unit` writes at column 0
    text = "".join(line[len(indent):] if line.startswith(indent) else line for line in lines)
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + text, encoding="utf-8")
    registry = read([EXAMPLES, tmp_path])
    assert registry.diagnostics == []
    return deployment(registry, name)


def plain(node):
    if isinstance(node, Map):
        return {k: plain(v) for k, v in node.items.items()}
    return node.value if isinstance(node, Leaf) else node


def codes(found, severity=None):
    return [(d.code, d.message) for d in found if severity is None or d.severity is severity]


def problem(found, code, words):
    """The one diagnostic of `code` whose message holds `words`."""
    [d] = [d for d in found if d.code is code and words in d.message]
    return d


def where(tmp_path, line, token, file="t.rodl.yaml"):
    lines = (tmp_path / file).read_text().splitlines()
    number, text = next((n, l) for n, l in enumerate(lines, 1) if line in l)
    return Location(str(tmp_path / file), number, text.index(token) + 1)


def unit(profile, drivers="", controllers="", instance="cell_07"):
    """A deployment `d` of `instance` with `profile`, and the choices given as YAML flow maps."""
    out = f"deployments:\n  d:\n    instance: {instance}\n    profile: {profile}\n"
    if drivers:
        out += f"    drivers: {drivers}\n"
    if controllers:
        out += f"    controllers: {controllers}\n"
    return out


# --- The examples ---------------------------------------------------------------------------------------------

@pytest.mark.parametrize("roots, name", [
    (("examples/registry",), n) for n in ("cell_07_real", "cell_07_desk", "cell_07_gazebo", "rover_01_mock",
                                       "rover_01_gazebo", "rover_arm_01_mock", "rover_arm_01_gazebo")
] + [(("examples/real_robot/registry", "ros/rodl_descriptions/registry"), n) for n in ("ur5e_03_real", "ur5e_03_mock", "ur5e_03_gazebo")])
def test_the_example_deployments_resolve(roots, name):
    run, found = deployment(read([ROOT / root for root in roots]), name)
    assert run is not None and codes(found) == []


def test_a_deployment_runs_what_its_profiles_and_itself_choose(tmp_path):
    """INS-3: the set, the profile chain from its base, the deployment."""
    run, found = resolved(tmp_path)
    assert found == []
    assert sorted(run.drivers) == [("arm",), ("gripper",), ("scene_camera",), ("wrist_camera",)]
    arm = run.drivers["arm",]
    assert (arm.set, arm.name) == ("acme_arm@1.0.0", "real")
    # The set wrote 500 and its address; the profile (the base of the one named) 250, the deployment the address.
    assert plain(arm.blocks["ros2_control"]) == {"main": {"plugin": "acme_arm/ArmSystem",
                                                          "parameters": {"robot_ip": "10.0.7.21", "rate": 250}}}
    assert (run.drivers["gripper",].set, run.drivers["gripper",].name) == ("acme_gripper@1.0.0", "real")
    camera = run.drivers["wrist_camera",]
    assert {k: v.value for k, v in camera.parameters.items()} == {"width": 640, "height": 480, "rate": 30}
    assert plain(camera.blocks["process"])["parameters"]["serial"] == "8412"
    assert run.drivers["scene_camera",] is None  # `none` in the deployment
    assert sorted(run.controllers) == ["arm_trajectory", "joint_state_broadcaster"]
    trajectory = run.controllers["arm_trajectory"]
    assert (trajectory.set, trajectory.mount, trajectory.type.value) == (
        "acme_arm@1.0.0", ("arm",), "joint_trajectory_controller/JointTrajectoryController")
    broadcaster = run.controllers["joint_state_broadcaster"]
    assert (broadcaster.set, broadcaster.mount) == (None, None)
    assert plain(run.controller_manager) == {"update_rate": 500}
    assert (run.name, run.profile, run.robot.name) == ("cell_07_real", "picking_cell_real@1.0.0", "cell_07")


def test_each_value_keeps_the_entry_that_wrote_it(tmp_path):
    run, _ = resolved(tmp_path)
    parameters = run.drivers["arm",].blocks["ros2_control"]["main"]["parameters"]
    assert parameters["rate"].place.entry.entry.key == "arm_cell_real@1.0.0"
    assert parameters["robot_ip"].place.entry.entry.key == "cell_07_real"


# --- Profiles: ranges and extends ------------------------------------------------------------------------------

def test_the_profile_holds_the_assembly_of_the_instance(tmp_path):
    """PRF-10, FMT-25."""
    run, found = resolved(tmp_path, unit("rover_mock@1.0.0"), "d")
    assert run is None
    d = problem(found, catalogue.PROFILE_OUT_OF_RANGE, "rover_mock@1.0.0 runs rover@^1.0.0")
    assert "instance cell_07 is of picking_cell@1.0.0" in d.message
    assert d.location == where(tmp_path, "profile: rover_mock", "rover_mock")


def test_a_base_holds_the_assembly_or_one_it_extends(tmp_path):
    """PRF-1: picking_cell extends arm_cell, whose profile is the base of picking_cell_real."""
    run, found = resolved(tmp_path, """\
        profiles:
          p@1.0.0: {extends: rover_mock@1.0.0, assembly: picking_cell@^1.0.0}
        """ + unit("p@1.0.0"), "d")
    assert run is None
    d = problem(found, catalogue.PROFILE_OUT_OF_RANGE, "rover_mock@1.0.0 runs rover@^1.0.0")
    assert "neither picking_cell@1.0.0 nor what it extends" in d.message
    assert d.location == where(tmp_path, "extends: rover_mock", "rover_mock")


@pytest.mark.parametrize("text, code, words", [
    (unit("nope@1.0.0"), catalogue.ENTRY_NOT_FOUND, "no profile nope@1.0.0 in the registry"),
    (unit("picking_cell_real@^1.0.0"), catalogue.FIELD_INVALID, "'^1.0.0' is not a version"),
    ("profiles:\n  p@1.0.0: {extends: q@1.0.0, assembly: picking_cell@^1.0.0}\n"
     "  q@1.0.0: {extends: p@1.0.0, assembly: picking_cell@^1.0.0}\n" + unit("p@1.0.0"),
     catalogue.ENTRY_CYCLE, "p@1.0.0 extends itself: p@1.0.0, q@1.0.0, p@1.0.0"),
    ("profiles:\n  p@1.0.0: {assembly: picking_cell}\n" + unit("p@1.0.0"), catalogue.FIELD_INVALID,
     "'picking_cell' is not a reference or a range"),
    (unit("picking_cell_real@1.0.0", instance="nobody"), catalogue.ENTRY_NOT_FOUND, "no instance nobody"),
])
def test_what_a_deployment_names_must_be_there(tmp_path, text, code, words):
    """FMT-16, FMT-23."""
    run, found = resolved(tmp_path, text, "d")
    assert run is None
    problem(found, code, words)


def test_a_deployment_that_is_not_there(tmp_path):
    run, found = resolved(tmp_path, name="nope")
    assert run is None and codes(found) == [(catalogue.ENTRY_NOT_FOUND, "no deployment nope in the registry")]


def test_a_profile_not_used_is_not_read(tmp_path):
    """FMT-26, PRF-8: a broken profile of another assembly stops nothing."""
    run, found = resolved(tmp_path, "profiles:\n  broken@1.0.0: {assembly: arm_cell@1.0.0, drivers: {x: {}}}\n")
    assert run is not None and found == []


def test_the_profiles_of_a_mounted_assembly_are_not_read(tmp_path):
    """PRF-8: dual_cell mounts picking_cell; a broken profile of picking_cell stops nothing."""
    run, found = resolved(tmp_path, """\
        profiles:
          broken@1.0.0: {assembly: picking_cell@^1.0.0, drivers: {x: {}}}
        instances:
          two: {version: 1.0.0, assembly: dual_cell@1.0.0}
        """ + unit("dual_cell_real@1.0.0", instance="two"), "d")
    assert run is not None and found == []


# --- Choosing a driver ------------------------------------------------------------------------------------------

def test_none_runs_nothing_and_holds_nothing_else(tmp_path):
    """PRF-3."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {driver: none, parameters: {a: 1}}}"),
                          "d")
    assert run is None
    problem(found, catalogue.FIELD_INVALID, "'driver: none' holds nothing else")


def test_a_mount_not_chosen_takes_no_change(tmp_path):
    """PRF-2: without `driver`, an entry changes an inherited choice; there is none."""
    run, found = resolved(tmp_path, """\
        profiles:
          p@1.0.0: {assembly: picking_cell@^1.0.0, drivers: {arm: {parameters: {a: 1}}}}
        """ + unit("p@1.0.0"), "d")
    assert run is None
    d = problem(found, catalogue.FIELD_MISSING, "mount 'arm' has no driver chosen to change")
    assert d.location == where(tmp_path, "drivers: {arm:", "arm")


def test_a_mount_at_none_takes_no_change(tmp_path):
    run, found = resolved(tmp_path, unit("picking_cell_desk@1.0.0", "{scene_camera: {parameters: {width: 1}}}"),
                          "d")
    assert run is None
    problem(found, catalogue.FIELD_MISSING, "mount 'scene_camera' has no driver chosen to change")


@pytest.mark.parametrize("drivers, code, words", [
    ("{arms: {driver: none}}", catalogue.CHOICE_NOT_FOUND, "'arms' is not a mount of picking_cell@1.0.0"),
    ("{arm/base: {driver: none}}", catalogue.CHOICE_NOT_FOUND, "'arm/base' is not a mount of picking_cell@1.0.0"),
    ("{arm: {driver: nope@1.0.0/real}}", catalogue.ENTRY_NOT_FOUND, "no driver set nope@1.0.0 in the registry"),
    ("{arm: {driver: acme_arm@1.0.0/rael}}", catalogue.CHOICE_NOT_FOUND,
     "'rael' is not a driver of acme_arm@1.0.0"),
    ("{arm: {driver: acme_arm@1.0.0}}", catalogue.FIELD_INVALID,
     "'acme_arm@1.0.0' is not a driver: expected <set>@<version>/<driver>, or none"),
    ("{arm: {driver: acme_arm@^1.0.0/real}}", catalogue.FIELD_INVALID, "'acme_arm@^1.0.0/real' is not a driver"),
])
def test_a_choice_names_what_there_is(tmp_path, drivers, code, words):
    """PRF-6, FMT-23."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", drivers), "d")
    assert run is None
    problem(found, code, words)


def test_a_close_name_is_suggested(tmp_path):
    _, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arms: {driver: none}}"), "d")
    assert problem(found, catalogue.CHOICE_NOT_FOUND, "'arms'").fix.message == "did you mean 'arm'?"
    _, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {driver: acme_arm@1.0.0/rael}}"), "d")
    assert problem(found, catalogue.CHOICE_NOT_FOUND, "'rael'").fix.message == "did you mean 'real'?"


def test_a_mounted_assembly_runs_no_driver(tmp_path):
    """PRF-6: a driver runs a mount of a component, named by its path."""
    run, found = resolved(tmp_path, """\
        instances:
          two: {version: 1.0.0, assembly: dual_cell@1.0.0}
        """ + unit("dual_cell_real@1.0.0", "{left: {driver: none}}", instance="two"), "d")
    assert run is None
    problem(found, catalogue.CHOICE_NOT_FOUND, "'left' is a mounted assembly: a driver runs a mount of a component")


def test_a_set_serves_the_component_of_its_mount(tmp_path):
    """DRV-2, PRF-3."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {driver: acme_gripper@1.0.0/real}}"),
                          "d")
    assert run is None
    d = problem(found, catalogue.CHOICE_NOT_SERVING, "acme_gripper@1.0.0 serves gripper@^1.0.0")
    assert "mount 'arm' holds arm@1.1.0" in d.message
    assert d.location == where(tmp_path, "drivers: {arm:", "acme_gripper")


def test_a_set_serves_what_extends_a_component_of_its_range(tmp_path):
    """DRV-2: `extends` changes values only."""
    run, found = resolved(tmp_path, """\
        components:
          other_arm@3.0.0: {extends: arm@1.1.0}
        assemblies:
          a@1.0.0: {extends: picking_cell@1.0.0, mounts: {arm: {component: other_arm@3.0.0}}}
        instances:
          u: {version: 1.0.0, assembly: a@1.0.0}
        profiles:
          p@1.0.0: {extends: picking_cell_real@1.0.0, assembly: a@^1.0.0}
        """ + unit("p@1.0.0", instance="u"), "d")
    assert codes(found, Severity.ERROR) == []
    assert run.drivers["arm",].set == "acme_arm@1.0.0"


def test_an_inherited_choice_that_no_longer_serves(tmp_path):
    """ASM-14 (3): the assembly replaced the component of a mount; the inherited choice is an error."""
    run, found = resolved(tmp_path, """\
        instances:
          b: {version: 1.0.0, assembly: picking_cell_cam_b@1.0.0}
        profiles:
          p@1.0.0: {extends: picking_cell_real@1.0.0, assembly: picking_cell_cam_b@^1.0.0}
        """ + unit("p@1.0.0", instance="b"), "d")
    assert run is None
    d = problem(found, catalogue.CHOICE_NOT_SERVING, "acme_camera@1.0.0 serves camera@^1.0.0")
    assert "mount 'wrist_camera' holds camera_b@2.0.0" in d.message
    assert d.fix.message == "choose another driver for mount 'wrist_camera'"
    assert d.location.file == str(EXAMPLES / "picking_cell_run.rodl.yaml")


def test_choosing_another_drops_the_values_of_the_former(tmp_path):
    """PRF-2: with a warning that names what was written."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {driver: acme_arm@1.0.0/mock}}"), "d")
    d = problem(found, catalogue.CHOICE_VALUES_DROPPED, "mount 'arm' runs another driver")
    assert "what was written on acme_arm@1.0.0/real is dropped: ros2_control" in d.message
    assert d.also[0].label == "the driver replaced"
    assert d.location == where(tmp_path, "driver: acme_arm@1.0.0/mock", "acme_arm@1.0.0/mock")
    assert plain(run.drivers["arm",].blocks) == {"ros2_control": {"main": {"plugin": "mock_components/GenericSystem"}}}


def test_choosing_the_same_driver_again_is_choosing(tmp_path):
    """PRF-6."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {driver: acme_arm@1.0.0/real}}"), "d")
    problem(found, catalogue.CHOICE_VALUES_DROPPED, "mount 'arm' runs another driver")
    assert plain(run.drivers["arm",].blocks["ros2_control"]["main"]["parameters"]) == {"robot_ip": "192.168.0.10",
                                                                                     "rate": 500}


def test_a_choice_without_values_drops_nothing(tmp_path):
    _, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{gripper: {driver: acme_gripper@1.0.0/mock}}"),
                        "d")
    assert found == []


# --- Changing a driver ------------------------------------------------------------------------------------------

def test_a_value_for_a_block_the_driver_does_not_have(tmp_path):
    """PRF-4."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {process: {parameters: {a: 1}}}}"), "d")
    assert run is None
    problem(found, catalogue.OVERRIDE_UNKNOWN_TARGET, "'process' is not a block of acme_arm@1.0.0/real")


@pytest.mark.parametrize("drivers, code, words", [
    ("{arm: {ros2_control: {second: {plugin: a/B}}}}", catalogue.OVERRIDE_UNKNOWN_TARGET,
     "'second' is not a hardware of acme_arm@1.0.0/real"),
    ("{arm: {ros2_control: {main: {plugin: a/B}}}}", catalogue.OVERRIDE_STRUCTURE,
     "'plugin' of a hardware cannot change"),
    ("{arm: {ros2_control: {main: {type: sensor}}}}", catalogue.OVERRIDE_STRUCTURE,
     "'type' of a hardware cannot change"),
    ("{gripper: {process: {name: other}}}", catalogue.OVERRIDE_STRUCTURE, "'name' of a process cannot change"),
    ("{arm: {ros2_control: {main: {sensors: {s: {}}}}}}", catalogue.OVERRIDE_UNKNOWN_TARGET,
     "'s' is not a sensor or a GPIO of acme_arm@1.0.0/real"),
])
def test_a_change_changes_values_only(tmp_path, drivers, code, words):
    """INS-5, INS-6, INS-7."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", drivers), "d")
    assert run is None
    problem(found, code, words)


def test_a_change_adds_a_key_to_free_content_with_a_warning(tmp_path):
    """INS-9."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0",
                                         "{gripper: {process: {parameters: {port: /dev/x, speed: 2}}}}"), "d")
    d = problem(found, catalogue.CONTENT_KEY_ADDED, "'speed' was not in the parameters of the process")
    assert d.location == where(tmp_path, "drivers: {gripper:", "speed")
    assert codes(found) == [(d.code, d.message)]  # `port` was there
    assert plain(run.drivers["gripper",].blocks["process"]["parameters"]) == {
        "port": "/dev/x", "baudrate": 115200, "joint": "${joint:slide}", "speed": 2}


def test_a_key_added_deep_in_free_content(tmp_path):
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0",
                                         "{gripper: {process: {parameters: {port: {a: 1}}}}}"), "d")
    assert codes(found) == []  # a map replaces a scalar: nothing was below it
    run, found = resolved(tmp_path, """\
        drivers:
          s@1.0.0: {component: gripper@^1.0.0, drivers: {x: {process: {name: n, parameters: {deep: {a: 1}}}}}}
        profiles:
          p@1.0.0:
            assembly: picking_cell@^1.0.0
            drivers: {gripper: {driver: s@1.0.0/x, process: {parameters: {deep: {a: 2, b: 3}}}}}
        """ + unit("p@1.0.0"), "d")
    assert codes(found, Severity.WARNING) == [
        (catalogue.CONTENT_KEY_ADDED, "'b' was not in the parameters of the process of mount 'gripper'")] + [
        (catalogue.MOUNT_NO_DRIVER, f"mount '{m}' runs no driver: {s} serves its component")
        for m, s in (("arm", "acme_arm@1.0.0"), ("scene_camera", "acme_camera@1.0.0"),
                     ("wrist_camera", "acme_camera@1.0.0"))]


@pytest.mark.parametrize("parameters, code, words", [
    ("{widht: 1}", catalogue.PARAMETER_UNKNOWN, "'widht' is not a parameter of acme_camera@1.0.0"),
    ("{width: wide}", catalogue.PARAMETER_KIND_CHANGED, "parameter 'width' is a number"),
    ("{width: '${component.fov}'}", catalogue.EXPRESSION_UNKNOWN_NAME, "component.fov"),
])
def test_the_parameters_of_a_set_change_as_parameters(tmp_path, parameters, code, words):
    """REF-12, REF-13, ASM-7: over constants and functions, of the same kind."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", f"{{wrist_camera: {{parameters: {parameters}}}}}"),
                          "d")
    assert run is None
    problem(found, code, words)


def test_a_parameter_of_a_set_takes_an_expression(tmp_path):
    run, _ = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{wrist_camera: {parameters: {width: '${2**10}'}}}"),
                      "d")
    assert run.drivers["wrist_camera",].parameters["width"].value == 1024


# --- Controllers ------------------------------------------------------------------------------------------------

def test_none_takes_a_controller_away(tmp_path):
    """PRF-7."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", controllers="{arm_trajectory: {controller: none}}"),
                          "d")
    assert found == [] and sorted(run.controllers) == ["joint_state_broadcaster"]


@pytest.mark.parametrize("controllers, code, words", [
    ("{nope: {controller: none}}", catalogue.CHOICE_NOT_FOUND, "no controller 'nope' to take away"),
    ("{arm_trajectory: {controller: none, parameters: {a: 1}}}", catalogue.FIELD_INVALID,
     "'controller: none' holds nothing else"),
    ("{other: {parameters: {a: 1}}}", catalogue.FIELD_MISSING,
     "controller 'other' is not chosen: a choice names 'controller' or 'type'"),
    ("{other: {controller: acme_arm@1.0.0/trajectory}}", catalogue.FIELD_MISSING,
     "a choice of controller with 'controller' needs 'mount'"),
    ("{other: {controller: acme_arm@1.0.0/trajectory, mount: arm, type: a/B}}", catalogue.FIELD_INVALID,
     "a choice of controller names 'controller' and its 'mount', or its own 'type': found both"),
    ("{other: {type: a/B, mount: arm}}", catalogue.FIELD_INVALID,
     "a choice of controller names 'controller' and its 'mount', or its own 'type': found both"),
    ("{other: {controller: acme_arm@1.0.0/trajectroy, mount: arm}}", catalogue.CHOICE_NOT_FOUND,
     "'trajectroy' is not a controller of acme_arm@1.0.0"),
    ("{other: {controller: acme_arm@1.0.0/trajectory, mount: arms}}", catalogue.CHOICE_NOT_FOUND,
     "'arms' is not a mount of picking_cell@1.0.0"),
    ("{other: {controller: acme_arm@1.0.0/trajectory, mount: gripper}}", catalogue.CHOICE_NOT_SERVING,
     "acme_arm@1.0.0 serves arm@^1.1.0: mount 'gripper' holds gripper@1.0.0"),
    ("{arm_trajectory: {mount: gripper}}", catalogue.FIELD_INVALID,
     "'mount' goes with 'controller': a change does not move controller 'arm_trajectory'"),
])
def test_choosing_controllers(tmp_path, controllers, code, words):
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", controllers=controllers), "d")
    assert run is None
    problem(found, code, words)


def test_changing_the_parameters_of_a_controller(tmp_path):
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0",
                                         controllers="{arm_trajectory: {parameters: {state_interfaces: [position]}}}"),
                          "d")
    assert found == []
    assert plain(run.controllers["arm_trajectory"].parameters) == {
        "joints": ["${joint:shoulder}", "${joint:elbow}"], "command_interfaces": ["position"],
        "state_interfaces": ["position"]}
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0",
                                         controllers="{joint_state_broadcaster: {parameters: {rate: 5}}}"), "d")
    problem(found, catalogue.CONTENT_KEY_ADDED, "'rate' was not in the parameters of controller "
                                               "'joint_state_broadcaster'")


def test_another_type_drops_the_values_of_the_former(tmp_path):
    """PRF-7: as for a driver, a warning when values were written on the former."""
    text = """\
        profiles:
          p@1.0.0:
            extends: picking_cell_real@1.0.0
            assembly: picking_cell@^1.0.0
            controllers: {arm_trajectory: {parameters: {joints: []}}}
        """
    run, found = resolved(tmp_path, text + unit("p@1.0.0", controllers="{arm_trajectory: {type: x/Other}}"), "d")
    assert codes(found) == [(catalogue.CHOICE_VALUES_DROPPED, "controller 'arm_trajectory' is chosen again: what "
                             "was written on acme_arm@1.0.0/trajectory is dropped: parameters")]
    assert found[0].also[0].label == "the controller replaced"
    assert run.controllers["arm_trajectory"].type.value == "x/Other"
    assert run.controllers["arm_trajectory"].mount is None
    _, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", controllers="{arm_trajectory: {type: x/Other}}"),
                        "d")
    assert found == []  # nothing was written on the former


def test_a_controller_whose_mount_runs_no_hardware(tmp_path):
    """PRF-7: a warning."""
    run, found = resolved(tmp_path, unit("picking_cell_real@1.0.0", "{arm: {driver: none}}"), "d")
    assert codes(found) == [
        (catalogue.CHOICE_VALUES_DROPPED, "mount 'arm' runs another driver: what was written on acme_arm@1.0.0/real "
                                          "is dropped: ros2_control"),
        (catalogue.CONTROLLER_NO_HARDWARE, "controller 'arm_trajectory': no hardware of ros2_control runs mount 'arm'")]
    assert run is not None


# --- controller_manager, initial ---------------------------------------------------------------------------------

def test_the_controller_manager_merges_through_the_chain(tmp_path):
    run, _ = resolved(tmp_path, """\
        profiles:
          p@1.0.0:
            extends: picking_cell_real@1.0.0
            assembly: picking_cell@^1.0.0
            controller_manager: {lock_memory: true}
        """ + unit("p@1.0.0"), "d")
    assert plain(run.controller_manager) == {"update_rate": 500, "lock_memory": True}


def gazebo(initial):
    return f"""\
        profiles:
          p@1.0.0:
            extends: picking_cell_gazebo@1.0.0
            assembly: picking_cell@^1.0.0
            initial: {initial}
        """ + unit("p@1.0.0")


def test_initial_is_inherited_and_null_takes_it_away(tmp_path):
    run, found = resolved(tmp_path, gazebo("{arm: {shoulder: '${pi/4}'}}"), "d")
    assert codes(found) == []
    assert {k: v.value for k, v in run.initial["arm",].items()} == {"elbow": 0.5,
                                                                     "shoulder": pytest.approx(0.785398, 1e-5)}
    run, _ = resolved(tmp_path, gazebo("{arm: {elbow: null}}"), "d")
    assert run.initial == {("arm",): {}}


def test_a_start_position_at_a_limit_or_on_a_continuous_joint(tmp_path):
    """PRF-1: the limits are in; a continuous joint has none."""
    run, found = resolved(tmp_path, gazebo("{arm: {elbow: 2.6}}"), "d")
    assert run is not None and codes(found) == []
    run, found = resolved(tmp_path, "profiles:\n  p@1.0.0: {extends: rover_mock@1.0.0, assembly: rover@^1.0.0, "
                          "initial: {base: {left_wheel_joint: 100}}}\n"
                          "deployments:\n  r: {instance: rover_01, profile: p@1.0.0}\n", "r")
    assert run is not None and found == []


@pytest.mark.parametrize("initial, code, words", [
    ("{arm: {elbow: 9}}", catalogue.INITIAL_INVALID,
     "start position 9 of joint 'elbow' of mount 'arm' is out of its limits [-2.6, 2.6]"),
    ("{arm: {wrist: 0}}", catalogue.INITIAL_INVALID, "mount 'arm' has no joint 'wrist'"),
    ("{gripper: {slide: 0}, wrist_camera: {x: 0}}", catalogue.INITIAL_INVALID,
     "mount 'wrist_camera' has no joint 'x'"),
    ("{arms: {elbow: 0}}", catalogue.CHOICE_NOT_FOUND, "'arms' is not a mount of picking_cell@1.0.0"),
    ("{arm: {elbow: '${forearm_length}'}}", catalogue.EXPRESSION_UNKNOWN_NAME, "forearm_length"),
    ("{arm: {elbow: high}}", catalogue.NUMBER_INVALID, "'high' is not a number"),
    ("{arm: 1}", catalogue.FIELD_INVALID, "'arm' of 'initial' is a map of joints: found a number"),
])
def test_what_initial_takes(tmp_path, initial, code, words):
    """PRF-1: constants and functions only; a joint with an actuator, in its limits."""
    run, found = resolved(tmp_path, gazebo(initial), "d")
    assert run is None
    problem(found, code, words)


def test_a_start_position_of_a_joint_without_actuator(tmp_path):
    run, found = resolved(tmp_path, """\
        components:
          bare@1.0.0:
            links: {a: {}, b: {}}
            joints: {j: {type: revolute, parent: a, child: b, limit: {lower: -1, upper: 1, effort: 1, velocity: 1}}}
        assemblies:
          x@1.0.0: {mounts: {m: {component: bare@1.0.0}}}
        instances:
          u: {version: 1.0.0, assembly: x@1.0.0}
        profiles:
          p@1.0.0: {assembly: x@^1.0.0, initial: {m: {j: 0}}}
        """ + unit("p@1.0.0", instance="u"), "d")
    assert run is None
    problem(found, catalogue.INITIAL_INVALID, "joint 'j' of mount 'm' has no actuator")


# --- A mount that is not named ----------------------------------------------------------------------------------

def test_a_mount_not_named_runs_nothing_with_a_warning(tmp_path):
    """PRF-5: a set of the registry serves its component; `none` says it is wanted."""
    run, found = resolved(tmp_path, """\
        profiles:
          p@1.0.0: {assembly: picking_cell@^1.0.0, drivers: {arm: {driver: acme_arm@1.0.0/mock}}}
        """ + unit("p@1.0.0"), "d")
    assert sorted(run.drivers) == [("arm",)]
    assert [m for c, m in codes(found)] == [
        "mount 'gripper' runs no driver: acme_gripper@1.0.0 serves its component",
        "mount 'scene_camera' runs no driver: acme_camera@1.0.0 serves its component",
        "mount 'wrist_camera' runs no driver: acme_camera@1.0.0 serves its component"]
    assert {c for c, m in codes(found)} == {catalogue.MOUNT_NO_DRIVER}
    assert {d.location for d in found} == {where(tmp_path, "  d:", "d:")}
    assert found[0].fix.message == "choose a driver for it, or write 'driver: none' if nothing is to run it"


def test_a_part_no_set_serves_is_silent(tmp_path):
    """PRF-5: the table of dual_cell has no driver at all."""
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + textwrap.dedent("""\
        instances:
          two: {version: 1.0.0, assembly: dual_cell@1.0.0}
        """) + unit("dual_cell_real@1.0.0", instance="two"), encoding="utf-8")
    run, found = deployment(read([EXAMPLES, tmp_path]), "d")
    assert run is not None and codes(found) == []


# --- CMP-6 with an engine ---------------------------------------------------------------------------------------

BODY = """\
components:
  bad@1.0.0:
    links:
      a:
        inertial: {mass: -1, inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}
        collisions: {s: {geometry: {box: {size: [1, 0, 1]}}}}
assemblies:
  one@1.0.0: {mounts: {b: {component: bad@1.0.0}}}
instances:
  i: {version: 1.0.0, assembly: one@1.0.0}
profiles:
  mock@1.0.0: {assembly: one@^1.0.0}
  sim@1.0.0: {assembly: one@^1.0.0, simulator: {engine: gazebo}}
deployments:
  plain: {instance: i, profile: mock@1.0.0}
  simulated: {instance: i, profile: sim@1.0.0}
"""


def test_a_body_no_engine_takes_is_a_warning_without_one(tmp_path):
    """CMP-6: vendors break these rules and ROS does not read them."""
    run, found = resolved(tmp_path, BODY, "plain")
    assert run is not None
    assert sorted(d.code.name for d in found) == ["link.invalid-inertia", "shape.invalid-size"]


def test_a_body_no_engine_takes_is_an_error_with_one(tmp_path):
    """CMP-6: an error when a deployment with an `engine` is generated; the warning becomes the error."""
    run, found = resolved(tmp_path, BODY, "simulated")
    assert run is None
    assert [(d.code, d.message) for d in found] == [
        (catalogue.ENGINE_INVALID_BODY, "link 'a': mass -1 is not positive: engine gazebo refuses it"),
        (catalogue.ENGINE_INVALID_BODY, "link 'a', shape 's': every size of a shape is positive: engine gazebo "
                                        "refuses it")]
    assert found[0].location == where(tmp_path, "mass: -1", "-1")
    assert found[0].also[0].label == "the engine"
    assert found[0].also[0].location == where(tmp_path, "engine: gazebo", "gazebo")
