"""The `<ros2_control>` elements of `robot.urdf` (DRV-4, DRV-5, DRV-6, DRV-9, CMP-8, CMP-10, BND-20): one per hardware
of the driver a mount runs, named after the mount path; joint interfaces derived from the actuators and the limits,
start positions from `initial`; the plugin, its type, parameters, joints, sensors and GPIOs from the driver.
A hardware is of a driver a profile chooses; names of sensors and GPIOs as written; parameters are text; numbers are
floats."""
import xml.etree.ElementTree as ET

import pytest

from rodl.diagnostics import Severity, catalogue
from rodl.execution.profiles import deployment
from rodl.execution.ros2_control import blocks
from rodl.execution.scopes import settle
from rodl.registry import read

REGISTRY = """\
schema: 1
components:
  drive@1.0.0:
    links: {a: {}, b: {}, c: {}, d: {}}
    joints:
      j: {type: revolute, parent: a, child: b, axis: [0, 0, 1], limit: {lower: -1, upper: 2, effort: 10, velocity: 3}}
      k: {type: continuous, parent: b, child: c, axis: [0, 0, 1], limit: {effort: 5, velocity: 4}}
      passive: {type: continuous, parent: c, child: d, axis: [0, 0, 1]}
    actuators:
      mj: {joint: j, command: [position, velocity], state: [position, velocity]}
      mk: {joint: k, reduction: 50, offset: 0.1, command: [velocity, effort], state: [position]}
assemblies:
  pair@1.0.0:
    mounts:
      arm: {component: drive@1.0.0, prefix: ""}
      aux: {component: drive@1.0.0, attach: {to: arm/d}}
  cell@1.0.0:
    mounts:
      floor: {component: drive@1.0.0}
      cell: {assembly: pair@1.0.0, attach: {to: floor/d}}
instances:
  pair_1: {version: 1.0.0, assembly: pair@1.0.0}
  cell_1: {version: 1.0.0, assembly: cell@1.0.0}
drivers:
  drive_set@1.0.0:
    component: drive@^1.0.0
    drivers:
      mock: {ros2_control: {mock: {plugin: mock_components/GenericSystem}}}
      real:
        ros2_control:
          driver:
            plugin: drive_driver/DriveHardware
            parameters: {robot_ip: 192.168.56.101, update_rate: 500, headless: true}
            sensors: {"${prefix:ft}": {state: {force.x: , torque.z: }, parameters: {frame_id: c}}}
            gpios: {"${prefix:speed}": {command: {fraction: {min: 0, max: 1}}, state: {factor: }}}
      split:
        ros2_control:
          j_drive: {plugin: a/A, joints: [j], parameters: {port: /dev/ttyUSB0, id: 1}}
          k_drive: {plugin: a/A, joints: [k], parameters: {port: /dev/ttyUSB0, id: 2}}
          imu: {plugin: b/Imu, type: sensor, sensors: {"${prefix:imu}": {state: {orientation.x: }}}}
profiles:
  pair@1.0.0:
    assembly: pair@^1.0.0
    initial: {aux: {j: 0.25}}
  cell@1.0.0:
    assembly: cell@^1.0.0
"""


def run_of(tmp_path, drivers, instance="pair_1"):
    """The deployment of `instance` with the `drivers` given (a flow map), resolved and settled."""
    profile = "cell@1.0.0" if instance == "cell_1" else "pair@1.0.0"
    text = REGISTRY + (f"deployments:\n  d: {{instance: {instance}, profile: {profile}, "
                                               f"drivers: {drivers}}}\n")
    (tmp_path / "r.rodl.yaml").write_text(text, encoding="utf-8")
    registry = read([tmp_path])
    assert registry.diagnostics == []
    run, found = deployment(registry, "d")
    assert run is not None, found
    assert settle(run, lambda place, path: path, "controllers.yaml") == []
    return run


def generated(tmp_path, drivers, instance="pair_1"):
    found, diagnostics = blocks(run_of(tmp_path, drivers, instance))
    assert diagnostics == []
    return found


def params(element):
    return {p.get("name"): p.text for p in element.findall("param")}


def interfaces(element, kind):
    return {i.get("name"): params(i) for i in element.findall(f"{kind}_interface")}


MOCK = "drive_set@1.0.0/mock"
REAL = "drive_set@1.0.0/real"
SPLIT = "drive_set@1.0.0/split"


# --- Blocks ------------------------------------------------------------------------------------------------------

def test_a_mount_without_ros2_control_has_no_block(tmp_path):
    assert generated(tmp_path, "{arm: {driver: none}, aux: {driver: none}}") == []


def test_one_block_per_mount_named_after_it(tmp_path):
    """DRV-4, DRV-6: the joints that an actuator with modes drives, by their generated names."""
    found = generated(tmp_path, f"{{arm: {{driver: {MOCK}}}, aux: {{driver: {REAL}}}}}")
    assert [(b.get("name"), b.get("type")) for b in found] == [("arm", "system"), ("aux", "system")]
    arm, aux = found
    assert [j.get("name") for j in arm.findall("joint")] == ["j", "k"]
    assert [j.get("name") for j in aux.findall("joint")] == ["aux_j", "aux_k"]


def test_blocks_are_sorted_by_mount(tmp_path):
    """BND-20."""
    found = generated(tmp_path, f"{{aux: {{driver: {MOCK}}}, arm: {{driver: {MOCK}}}}}")
    assert [b.get("name") for b in found] == ["arm", "aux"]


def test_the_interfaces_are_derived_from_the_actuators(tmp_path):
    """DRV-5: min and max from the limits, floats (CMP-11); state interfaces start at 0."""
    [arm] = generated(tmp_path, f"{{arm: {{driver: {MOCK}}}, aux: {{driver: none}}}}")
    assert arm.find("hardware/plugin").text == "mock_components/GenericSystem"
    assert params(arm.find("hardware")) == {}
    j, k = arm.findall("joint")
    assert interfaces(j, "command") == {"position": {"min": "-1.0", "max": "2.0"},
                                        "velocity": {"min": "-3.0", "max": "3.0"}}
    assert interfaces(k, "command") == {"velocity": {"min": "-4.0", "max": "4.0"},
                                        "effort": {"min": "-5.0", "max": "5.0"}}
    assert interfaces(j, "state") == {"position": {"initial_value": "0.0"}, "velocity": {"initial_value": "0.0"}}
    assert interfaces(k, "state") == {"position": {"initial_value": "0.0"}}


def test_a_transmission_only_where_the_actuator_is_not_the_joint(tmp_path):
    """DRV-5: named after the actuator, generated names."""
    [aux] = generated(tmp_path, f"{{arm: {{driver: none}}, aux: {{driver: {MOCK}}}}}")
    [transmission] = aux.findall("transmission")
    assert transmission.get("name") == "aux_mk_transmission"
    assert transmission.find("plugin").text == "transmission_interface/SimpleTransmission"
    assert transmission.find("actuator").attrib == {"name": "aux_mk", "role": "actuator1"}
    joint = transmission.find("joint")
    assert joint.attrib == {"name": "aux_k", "role": "joint1"}
    assert (joint.find("mechanical_reduction").text, joint.find("offset").text) == ("50.0", "0.1")


def test_a_driver_gives_the_plugin_its_parameters_sensors_and_gpios(tmp_path):
    """DRV-4, DRV-6, DRV-9: parameters as text; names of sensors and GPIOs as written, here with the prefix."""
    [aux] = generated(tmp_path, f"{{arm: {{driver: none}}, aux: {{driver: {REAL}}}}}")
    assert aux.find("hardware/plugin").text == "drive_driver/DriveHardware"
    assert params(aux.find("hardware")) == {"robot_ip": "192.168.56.101", "update_rate": "500", "headless": "true"}
    [sensor] = aux.findall("sensor")
    assert sensor.get("name") == "aux_ft"
    assert interfaces(sensor, "state") == {"force.x": {}, "torque.z": {}}
    assert params(sensor) == {"frame_id": "c"}
    [gpio] = aux.findall("gpio")
    assert gpio.get("name") == "aux_speed"
    assert interfaces(gpio, "command") == {"fraction": {"min": "0", "max": "1"}}
    assert interfaces(gpio, "state") == {"factor": {}}


def test_initial_is_the_start_position(tmp_path):
    """DRV-5, PRF-1: the initial value of position; of the others, 0."""
    [aux] = generated(tmp_path, f"{{arm: {{driver: none}}, aux: {{driver: {REAL}}}}}")
    j = aux.find("joint")
    assert interfaces(j, "state") == {"position": {"initial_value": "0.25"}, "velocity": {"initial_value": "0.0"}}


def test_values_given_at_the_mount(tmp_path):
    found = generated(tmp_path, f"{{arm: {{driver: none}}, aux: {{driver: {REAL}, ros2_control: {{driver: "
                                "{parameters: {robot_ip: 10.0.0.3}}}}}")
    assert params(found[0].find("hardware"))["robot_ip"] == "10.0.0.3"


# --- Several hardware ---------------------------------------------------------------------------------------------

def test_one_block_per_hardware_with_the_joints_it_lists(tmp_path):
    """DRV-4: `<mount path>_<hardware>` when the driver has several."""
    found = generated(tmp_path, f"{{arm: {{driver: none}}, aux: {{driver: {SPLIT}}}}}")
    assert [(b.get("name"), b.get("type")) for b in found] == [
        ("aux_j_drive", "system"), ("aux_k_drive", "system"), ("aux_imu", "sensor")]
    j, k, imu = found
    assert [x.get("name") for x in j.findall("joint")] == ["aux_j"]
    assert [x.get("name") for x in k.findall("joint")] == ["aux_k"]
    assert j.find("transmission") is None and k.find("transmission") is not None
    assert params(k.find("hardware")) == {"port": "/dev/ttyUSB0", "id": "2"}
    assert imu.findall("joint") == [] and imu.find("hardware/plugin").text == "b/Imu"
    assert [s.get("name") for s in imu.findall("sensor")] == ["aux_imu"]


SETS = """\
  more@1.0.0:
    component: drive@^1.0.0
    drivers:
      only_j: {ros2_control: {main: {plugin: a/A, joints: [j]}}}
      sensor: {ros2_control: {main: {plugin: a/A, type: sensor}}}
      nowhere: {ros2_control: {main: {plugin: a/A, joints: [x]}}}
      passive: {ros2_control: {main: {plugin: a/A, joints: [passive]}}}
      twice: {ros2_control: {one: {plugin: a/A, joints: [j]}, two: {plugin: a/A, joints: [j, k]}}}
      listed: {ros2_control: {main: {plugin: a/A, parameters: {ids: [1, 2]}}}}
      deep: {ros2_control: {main: {plugin: a/A, sensors: {s: {parameters: {m: {a: 1}}}}}}}
      named: {ros2_control: {main: {plugin: a/A, sensors: {ft: {}}}}}
      joint_named: {ros2_control: {main: {plugin: a/A, sensors: {j: {}}}}}
      scalar: {ros2_control: {main: {plugin: a/A, gpios: {g: {command: {fraction: 5}}}}}}
"""


def more(tmp_path, arm, aux="none"):
    """The blocks and the problems with `arm` and `aux` run by drivers of `more@1.0.0`."""
    text = REGISTRY.replace("profiles:\n", SETS + "profiles:\n")
    (tmp_path / "r.rodl.yaml").write_text(
        text + f"deployments:\n  d: {{instance: pair_1, profile: pair@1.0.0, drivers: {{arm: {{driver: {arm}}}, "
               f"aux: {{driver: {aux}}}}}}}\n", encoding="utf-8")
    registry = read([tmp_path])
    assert registry.diagnostics == []
    run, found = deployment(registry, "d")
    assert run is not None, found
    found = settle(run, lambda place, path: path, "controllers.yaml")
    out, diagnostics = blocks(run) if all(d.severity is not Severity.ERROR for d in found) else ([], [])
    return out, found + diagnostics


def test_the_only_hardware_runs_the_joints_it_lists(tmp_path):
    [arm], found = more(tmp_path, "more@1.0.0/only_j")
    assert found == []
    assert arm.get("name") == "arm" and [j.get("name") for j in arm.findall("joint")] == ["j"]


def test_a_sensor_runs_no_joint_by_default(tmp_path):
    """DRV-4."""
    [arm], found = more(tmp_path, "more@1.0.0/sensor")
    assert found == [] and arm.findall("joint") == []


def test_an_actuator_without_modes_is_no_joint_of_a_block(tmp_path):
    text = REGISTRY.replace("      mk: {joint: k,", "      mp: {joint: passive}\n      mk: {joint: k,")
    (tmp_path / "r.rodl.yaml").write_text(
        text + f"deployments:\n  d: {{instance: pair_1, profile: pair@1.0.0, drivers: {{arm: {{driver: {MOCK}}}, "
               "aux: {driver: none}}}\n", encoding="utf-8")
    run, found = deployment(read([tmp_path]), "d")
    assert run is not None, found
    assert settle(run, lambda place, path: path, "controllers.yaml") == []
    [arm], found = blocks(run)
    assert found == [] and [j.get("name") for j in arm.findall("joint")] == ["j", "k"]


def test_no_range_for_a_continuous_position_nor_for_acceleration(tmp_path):
    text = REGISTRY.replace("command: [velocity, effort]", "command: [position, acceleration]")
    (tmp_path / "r.rodl.yaml").write_text(
        text + f"deployments:\n  d: {{instance: pair_1, profile: pair@1.0.0, drivers: {{arm: {{driver: {MOCK}}}, "
               "aux: {driver: none}}}\n", encoding="utf-8")
    run, found = deployment(read([tmp_path]), "d")
    assert run is not None, found
    assert settle(run, lambda place, path: path, "controllers.yaml") == []
    [arm], _ = blocks(run)
    k = arm.findall("joint")[1]
    assert interfaces(k, "command") == {"position": {}, "acceleration": {}}


def test_a_mount_is_named_by_its_path(tmp_path):
    """DRV-4: `/` written `_`; the prefixes of the mounts, from the outermost (CMP-10)."""
    [block] = generated(tmp_path, f"{{cell/arm: {{driver: none}}, cell/aux: {{driver: {MOCK}}}}}", "cell_1")
    assert block.get("name") == "cell_aux"
    assert [j.get("name") for j in block.findall("joint")] == ["cell_aux_j", "cell_aux_k"]
    assert block.find("transmission").get("name") == "cell_aux_mk_transmission"


@pytest.mark.parametrize("arm, aux, code, at, words", [
    ("more@1.0.0/nowhere", "none", catalogue.HARDWARE_INVALID_JOINT, ("nowhere:", "[x]"),
     "hardware 'main' of mount 'arm' runs joint 'x': mount 'arm' has no joint 'x'"),
    ("more@1.0.0/passive", "none", catalogue.HARDWARE_INVALID_JOINT, ("passive:", "[passive]"),
     "hardware 'main' of mount 'arm' runs joint 'passive': it has no actuator"),
    ("more@1.0.0/twice", "none", catalogue.HARDWARE_INVALID_JOINT, ("twice:", "[j, k]"),
     "hardware 'two' of mount 'arm' runs joint 'j': hardware 'one' runs it"),
    ("more@1.0.0/listed", "none", catalogue.HARDWARE_NOT_TEXT, ("listed:", "[1, 2]"),
     "parameter 'ids' of hardware 'main' is a list: ros2_control takes text"),
    ("more@1.0.0/deep", "none", catalogue.HARDWARE_NOT_TEXT, ("deep:", "m: {a: 1}"),
     "parameter 'm' of sensor 's' is a map: ros2_control takes text"),
    ("more@1.0.0/named", "more@1.0.0/named", catalogue.ROBOT_NAME_TAKEN, ("named:", "ft"),
     "'ft' names two joints, sensors or GPIOs: sensor 'ft' of mount 'arm' and sensor 'ft' of mount 'aux'"),
    ("drive_set@1.0.0/mock", "more@1.0.0/joint_named", catalogue.ROBOT_NAME_TAKEN, ("joint_named:", "j"),
     "'j' names two joints, sensors or GPIOs: joint 'j' of mount 'arm' and sensor 'j' of mount 'aux'"),
    ("more@1.0.0/scalar", "none", catalogue.FIELD_INVALID, ("scalar:", "5"),
     "interface 'fraction' of GPIO 'g' is a number: an interface holds a map of parameters, or nothing"),
])
def test_what_a_hardware_cannot_be(tmp_path, arm, aux, code, at, words):
    """DRV-4: a joint with an actuator, one hardware each; DRV-9: text; DRV-6: names that end alike. Each at the
    value at fault, in the set that wrote it."""
    _, found = more(tmp_path, arm, aux)
    [d] = [d for d in found if (d.code, d.message) == (code, words)]
    line, token = at
    text = (tmp_path / "r.rodl.yaml").read_text().splitlines()[d.location.line - 1]
    assert line in text and text[d.location.column - 1:].startswith(token), (text, d.location.column)


def test_hardware_names_that_end_alike(tmp_path):
    """CMP-10: `cell_arm` and `cell/arm` give one name (the root of a mounted assembly has no joint of its own)."""
    text = REGISTRY.replace("      floor: {component: drive@1.0.0}\n      cell: {assembly: pair@1.0.0, attach: {to: "
                            "floor/d}}\n", "      cell_arm: {component: drive@1.0.0, prefix: x_}\n"
                            "      cell: {assembly: pair@1.0.0, attach: {to: cell_arm/d}}\n")
    (tmp_path / "r.rodl.yaml").write_text(
        text + f"deployments:\n  d: {{instance: cell_1, profile: cell@1.0.0, drivers: {{cell/arm: {{driver: {MOCK}}}, "
               f"cell/aux: {{driver: none}}, cell_arm: {{driver: {MOCK}}}}}}}\n", encoding="utf-8")
    run, found = deployment(read([tmp_path]), "d")
    assert run is not None, found
    assert settle(run, lambda place, path: path, "controllers.yaml") == []
    _, found = blocks(run)
    assert [d.message for d in found if d.code is catalogue.ROBOT_NAME_TAKEN] == [
        "'cell_arm' names two hardware: hardware 'mock' of mount 'cell/arm' and hardware 'mock' of mount 'cell_arm'"]


def test_the_same_run_gives_the_same_blocks(tmp_path):
    drivers = f"{{arm: {{driver: {MOCK}}}, aux: {{driver: {REAL}}}}}"
    first = [ET.tostring(b) for b in generated(tmp_path, drivers)]
    assert first == [ET.tostring(b) for b in generated(tmp_path, drivers)]
