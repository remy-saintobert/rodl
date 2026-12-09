"""The fields of a driver set, a driver and its blocks, a hardware, a controller, a profile, a deployment and their
entries (DRV-1, DRV-3, DRV-4, DRV-10, PRF-1, PRF-2, PRF-7, PRF-10): a field not named is an error (FMT-6), a required
field missing, a field of another kind; names of drivers, hardware and controllers (FMT-18), mount paths as keys."""
import textwrap
from pathlib import Path

import pytest

from rodl.description.fields import check, check_required
from rodl.description.nodes import wrap
from rodl.diagnostics import catalogue
from rodl.execution.fields import DEPLOYMENT, DRIVER_SET, PROFILE
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]
THINGS = {"drivers": DRIVER_SET, "profiles": PROFILE, "deployments": DEPLOYMENT}


def entry(tmp_path, section, body, key=None):
    """The entry of `section` written as `body` (YAML below its key), wrapped."""
    key = key or ("d" if section == "deployments" else "k@1.0.0")
    text = f"schema: 1\n{section}:\n  {key}:\n" + textwrap.indent(textwrap.dedent(body), "    ")
    (tmp_path / "k.rodl.yaml").write_text(text, encoding="utf-8")
    registry = read([tmp_path])
    assert registry.diagnostics == []
    return wrap(registry.entries[section][key])


def checked(node, section):
    """Every problem of `node`, as written: the required fields of a set throughout, of a profile or a deployment
    at its top only (its choices hold changes, checked once applied)."""
    thing = THINGS[section]
    return check(node, thing) + check_required(node, thing, deep=section == "drivers")


def found(tmp_path, section, body):
    return [(d.code, d.message) for d in checked(entry(tmp_path, section, body), section)]


@pytest.mark.parametrize("roots", [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")])
def test_the_examples_are_accepted(roots):
    registry = read([ROOT / root for root in roots])
    assert registry.diagnostics == []
    for section in THINGS:
        for key, raw in registry.entries[section].items():
            assert checked(wrap(raw), section) == [], key


SET = """\
component: arm@^1.0.0
parameters: {rate: 30}
drivers:
  real:
    process: {name: arm_node, parameters: {rate: "${rate}"}}
    ros2_control:
      main:
        plugin: a/B
        type: system
        parameters: {ip: 1.2.3.4}
        joints: [elbow]
        sensors: {"${prefix:ft}": {state: {force.x: }, parameters: {frame: x}}}
        gpios: {reactivate: {command: {go: {min: 0}}}}
    gazebo: {sensors: {contact: {type: contact, at: tip, sdf: {anything: [1, {b: 2}]}}}, plugins: {p: {filename: f, class: c}}}
controllers:
  trajectory: {type: a/Trajectory, parameters: {joints: ["${joint:elbow}"]}}
"""


def test_a_whole_set_is_accepted(tmp_path):
    assert found(tmp_path, "drivers", SET) == []


@pytest.mark.parametrize("body, words", [
    ("component: a@1.0.0\nversion: 1\n", "'version' is not a field of a driver set"),
    ("component: a@1.0.0\ndrivers: {real: {proces: {name: n}}}\n", "'proces' is not a field of a driver"),
    ("component: a@1.0.0\ndrivers: {real: {process: {name: n, args: []}}}\n", "'args' is not a field of a process"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, joint: [x]}}}}\n",
     "'joint' is not a field of a hardware"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, sensors: {s: {status: {}}}}}}}\n",
     "'status' is not a field of a sensor or a GPIO"),
    ("component: a@1.0.0\ncontrollers: {c: {type: a/B, mount: arm}}\n", "'mount' is not a field of a controller"),
])
def test_a_field_not_named_in_a_set(tmp_path, body, words):
    assert (catalogue.FIELD_UNKNOWN, words) in found(tmp_path, "drivers", body)


@pytest.mark.parametrize("body, words", [
    ("drivers: {real: {process: {name: n}}}\n", "a driver set needs 'component'"),
    ("component: a@1.0.0\ndrivers: {real: {process: {parameters: {}}}}\n", "a process needs 'name'"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {type: system}}}}\n", "a hardware needs 'plugin'"),
    ("component: a@1.0.0\ncontrollers: {c: {parameters: {}}}\n", "a controller needs 'type'"),
])
def test_a_required_field_of_a_set(tmp_path, body, words):
    assert (catalogue.FIELD_MISSING, words) in found(tmp_path, "drivers", body)


@pytest.mark.parametrize("body, words", [
    ("component: a@1.0.0\ndrivers: {real: {}}\n", "a driver holds at least one of process, ros2_control, gazebo"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, type: motor}}}}\n",
     "'type' is one of system, sensor, actuator: found 'motor'"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, joints: elbow}}}}\n",
     "'joints' is a list of names: found a text"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, joints: [elbow, 2]}}}}\n",
     "'joints' is a list of names: found a number"),
    ("component: a@1.0.0\ndrivers: {real: {process: {name: n, parameters: [1]}}}\n",
     "'parameters' is a map: found a list"),
    ("component: [a]\n", "'component' is a text: found a list"),
])
def test_a_field_of_another_kind_in_a_set(tmp_path, body, words):
    assert (catalogue.FIELD_INVALID, words) in found(tmp_path, "drivers", body)


@pytest.mark.parametrize("body, words", [
    ("component: a@1.0.0\ndrivers: {1real: {process: {name: n}}}\n", "'1real' is not a name"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {ma.in: {plugin: a/B}}}}\n", "'ma.in' is not a name"),
    ("component: a@1.0.0\ncontrollers: {_c: {type: a/B}}\n", "'_c' is not a name"),
    ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, joints: [a b]}}}}\n",
     "'a b' is not a name"),
])
def test_names_in_a_set(tmp_path, body, words):
    assert any(code is catalogue.NAME_INVALID and words in message
               for code, message in found(tmp_path, "drivers", body))


def test_sensors_and_gpios_are_named_as_written(tmp_path):
    """DRV-6: a driver may impose a name, or ask for the prefix."""
    body = ("component: a@1.0.0\ndrivers: {real: {ros2_control: {main: {plugin: a/B, "
            "sensors: {'${prefix:tcp_fts_sensor}': {}}, gpios: {'reactivate gripper': {}}}}}}\n")
    assert found(tmp_path, "drivers", body) == []


PROFILE_BODY = """\
description: the real cell
extends: base@1.0.0
assembly: cell@^1.0.0
drivers:
  arm: {driver: acme@1.0.0/real, parameters: {rate: 10}, ros2_control: {main: {parameters: {ip: x}}}}
  left/gripper: {driver: none}
  cam: {process: {parameters: {serial: "1"}}, gazebo: {sensors: {}}}
controllers:
  jsb: {type: a/JSB, parameters: {x: 1}}
  traj: {controller: acme@1.0.0/trajectory, mount: arm}
  old: {controller: none}
controller_manager: {update_rate: 500}
simulator: {engine: gazebo, step: 0.001}
initial: {arm: {elbow: 0.5, wrist: null}}
"""


def test_a_whole_profile_is_accepted(tmp_path):
    assert found(tmp_path, "profiles", PROFILE_BODY) == []


def test_a_whole_deployment_is_accepted(tmp_path):
    body = ("description: unit 7\ninstance: u\nprofile: p@1.0.0\n"
            "drivers: {arm: {driver: none}}\ncontrollers: {traj: {parameters: {x: 1}}}\n")
    assert found(tmp_path, "deployments", body) == []


@pytest.mark.parametrize("section, body, code, words", [
    ("profiles", "drivers: {}\n", catalogue.FIELD_MISSING, "a profile needs 'assembly'"),
    ("profiles", "assembly: a@1.0.0\nmounts: {}\n", catalogue.FIELD_UNKNOWN, "'mounts' is not a field of a profile"),
    ("profiles", "assembly: a@1.0.0\ndrivers: {arm: {driver: none, prefix: x}}\n", catalogue.FIELD_UNKNOWN,
     "'prefix' is not a field of a choice of driver"),
    ("profiles", "assembly: a@1.0.0\ncontrollers: {c: {plugin: x}}\n", catalogue.FIELD_UNKNOWN,
     "'plugin' is not a field of a choice of controller"),
    ("profiles", "assembly: a@1.0.0\ninitial: [1]\n", catalogue.FIELD_INVALID, "'initial' is a map: found a list"),
    ("deployments", "profile: p@1.0.0\n", catalogue.FIELD_MISSING, "a deployment needs 'instance'"),
    ("deployments", "instance: u\n", catalogue.FIELD_MISSING, "a deployment needs 'profile'"),
    ("deployments", "instance: u\nprofile: p@1.0.0\nsimulator: {}\n", catalogue.FIELD_UNKNOWN,
     "'simulator' is not a field of a deployment"),
])
def test_fields_of_profiles_and_deployments(tmp_path, section, body, code, words):
    assert (code, words) in found(tmp_path, section, body)


@pytest.mark.parametrize("path, ok", [("arm", True), ("left/arm", True), ("a/b/c-d", True), ("left//arm", False),
                                      ("/arm", False), ("arm/", False), ("1arm", False), ("left/1arm", False)])
def test_the_drivers_of_a_profile_are_named_by_mount_paths(tmp_path, path, ok):
    body = f"assembly: a@1.0.0\ndrivers: {{'{path}': {{driver: none}}}}\n"
    problems = found(tmp_path, "profiles", body)
    assert problems == [] if ok else [(catalogue.NAME_INVALID,
                                       f"'{path}' is not a mount path: names joined by '/', each starting with a "
                                       "letter, then letters, digits, '_' or '-'")]
