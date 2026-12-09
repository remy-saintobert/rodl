"""The fields of the Gazebo content and their layers: `simulation` of a component and of a mount (CMP-1, CMP-15,
GZ-4), the `gazebo` block of a driver (DRV-3, GZ-5), `simulator` of a profile (PRF-1, GZ-1, GZ-6); a `gazebo` block
with no simulator (GZ-3); what an override may add or change (INS-6, INS-7, INS-9, PRF-4); a finite physics step
(REF-9, BND-15, BND-18)."""
import textwrap
from pathlib import Path

import pytest

from rodl.description.fields import check
from rodl.description.nodes import wrap
from rodl.description.robot import robot
from rodl.diagnostics import Severity, catalogue
from rodl.execution.fields import DRIVER_SET, PROFILE
from rodl.execution.profiles import deployment
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/registry"


def registry(tmp_path, text):
    """The examples and the entries of `text`, whose first line gives the indent of a block written in a test."""
    lines = text.splitlines(keepends=True)
    first = next((line for line in lines if line.strip()), "")
    indent = first[:len(first) - len(first.lstrip())]
    text = "".join(line[len(indent):] if line.startswith(indent) else line for line in lines)
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + text, encoding="utf-8")
    out = read([EXAMPLES, tmp_path])
    assert out.diagnostics == []
    return out


def codes(found, severity=None):
    return [(d.code, d.message) for d in found if severity is None or d.severity is severity]


def written(tmp_path, section, key, body):
    """Every error of the entry `key` of `section` written as `body`, one layer as written."""
    entries = registry(tmp_path, f"{section}:\n  {key}:\n" + textwrap.indent(textwrap.dedent(body), "    "))
    thing = {"drivers": DRIVER_SET, "profiles": PROFILE}.get(section)
    from rodl.description.fields import COMPONENT  # a component when not a set or a profile
    return codes(check(wrap(entries.entries[section][key]), thing or COMPONENT))


# --- As written -----------------------------------------------------------------------------------------------

BODY = """\
links: {palm: {collisions: {shell: {geometry: {box: {size: [1, 1, 1]}}}}}}
simulation:
"""


@pytest.mark.parametrize("simulation, expected", [
    ("{mujoco: {}}", (catalogue.FIELD_UNKNOWN, "'mujoco' is not a field of a simulation")),
    ("{gazebo: {sensors: {}}}", (catalogue.FIELD_UNKNOWN, "'sensors' is not a field of a gazebo body")),
    ("{gazebo: {links: {palm: {pose: 1}}}}", (catalogue.FIELD_UNKNOWN, "'pose' is not a field of a link")),
    ("{gazebo: {links: {palm: {sdf: 3}}}}", (catalogue.FIELD_INVALID, "'sdf' is a map: found a number")),
    ("{gazebo: {collisions: {palm: {sdf: {}}}}}",
     (catalogue.NAME_INVALID, "'palm' is not a shape: '<link>/<shape>', two names joined by '/'")),
    ("{gazebo: {visuals: {palm/a/b: {sdf: {}}}}}",
     (catalogue.NAME_INVALID, "'palm/a/b' is not a shape: '<link>/<shape>', two names joined by '/'")),
])
def test_simulation_of_a_component_is_read_by_its_fields(tmp_path, simulation, expected):
    """CMP-1, GZ-4: `simulation` holds `gazebo`: links and joints by name, shapes by `<link>/<shape>`, each `sdf`."""
    assert written(tmp_path, "components", "c@1.0.0", BODY + f"  {simulation}\n") == [expected]


SET = """\
component: camera@^1.0.0
drivers:
  sim:
    gazebo:
"""


@pytest.mark.parametrize("block, expected", [
    ("{sensors: {d: {type: imu, at: body, frame: x}}}", (catalogue.FIELD_UNKNOWN, "'frame' is not a field of a sensor")),
    ("{sensors: {d: {type: imu, at: body, origin: {xyz: 1}}}}",
     (catalogue.FIELD_INVALID, "'xyz' is a list of 3 numbers: found a number")),
    ("{plugins: {p: {filename: f, class: c, sdf: {}}}}", (catalogue.FIELD_UNKNOWN, "'sdf' is not a field of a plugin")),
    ("{plugins: {p: {filename: f, class: c, parameters: 1}}}", (catalogue.FIELD_INVALID, "'parameters' is a map: found a number")),
    ("{lights: {}}", (catalogue.FIELD_UNKNOWN, "'lights' is not a field of a gazebo block")),
    ("{sensors: {2d: {type: imu, at: body}}}", (catalogue.NAME_INVALID, "'2d' is not a name: a name starts with a "
                                                "letter, then letters, digits, '_' or '-'")),
])
def test_the_gazebo_block_of_a_driver_is_read_by_its_fields(tmp_path, block, expected):
    """DRV-3, GZ-5: sensors (`type`, `at` or `joint`, `origin`, `topic`, `sdf`) and plugins (`filename`, `class`,
    `parameters`)."""
    assert written(tmp_path, "drivers", "s@1.0.0", SET + f"      {block}\n") == [expected]


@pytest.mark.parametrize("simulator, expected", [
    ("{engine: mujoco}", (catalogue.FIELD_INVALID, "'engine' is one of gazebo: found 'mujoco'")),
    ("{engine: gazebo, fixed_base: yes}", (catalogue.FIELD_INVALID, "'fixed_base' is true or false: found a text")),
    ("{engine: gazebo, world: w}", (catalogue.FIELD_UNKNOWN, "'world' is not a field of a simulator")),
    ("{engine: gazebo, solver: [a]}", (catalogue.FIELD_INVALID, "'solver' is a text: found a list")),
    ("{engine: gazebo, plugins: {p: {filename: f, class: c, x: 1}}}",
     (catalogue.FIELD_UNKNOWN, "'x' is not a field of a plugin")),
])
def test_the_simulator_of_a_profile_is_read_by_its_fields(tmp_path, simulator, expected):
    """PRF-1, GZ-1, GZ-6: `engine` is `gazebo`; `step`, `solver`, `fixed_base`, `plugins`, `sdf`."""
    body = f"assembly: arm_cell@^1.0.0\nsimulator: {simulator}\n"
    assert written(tmp_path, "profiles", "p@1.0.0", body) == [expected]


def test_the_required_fields_of_sensors_and_plugins(tmp_path):
    """GZ-5: a sensor has its `type`, a plugin its `filename` and `class`."""
    from rodl.description.fields import check_required
    entries = registry(tmp_path, "drivers:\n  s@1.0.0:\n" + textwrap.indent(
        SET + "      {sensors: {d: {at: body}}, plugins: {p: {class: c}}}\n", "    "))
    found = codes(check_required(wrap(entries.entries["drivers"]["s@1.0.0"]), DRIVER_SET))
    assert found == [(catalogue.FIELD_MISSING, "a sensor needs 'type'"),
                     (catalogue.FIELD_MISSING, "a plugin needs 'filename'")]


# --- A deployment resolved ------------------------------------------------------------------------------------

def unit(profile, drivers=""):
    out = f"deployments:\n  d:\n    instance: cell_07\n    profile: {profile}\n"
    return out + (f"    drivers: {drivers}\n" if drivers else "")


def test_a_gazebo_block_needs_a_simulator(tmp_path):
    """GZ-3: a profile without `simulator` that chooses a driver with a `gazebo` block is an error, at the choice."""
    run, found = deployment(registry(tmp_path, """\
        profiles:
          p@1.0.0:
            assembly: picking_cell@^1.0.0
            drivers: {wrist_camera: {driver: acme_camera@1.0.0/gazebo}}
        """ + unit("p@1.0.0")), "d")
    assert run is None
    [d] = [d for d in found if d.severity is Severity.ERROR]
    assert (d.code, d.message) == (
        catalogue.SIMULATOR_MISSING, "driver acme_camera@1.0.0/gazebo of mount 'wrist_camera' has a gazebo block: "
        "profile p@1.0.0 has no simulator to write it in")
    assert "acme_camera@1.0.0/gazebo" in (tmp_path / "t.rodl.yaml").read_text().splitlines()[d.location.line - 1]


def test_a_driver_without_a_gazebo_block_runs_without_a_simulator(tmp_path):
    """GZ-3: names mean nothing; `arm_gazebo/gazebo` has `ros2_control` only."""
    run, found = deployment(registry(tmp_path, """\
        profiles:
          p@1.0.0:
            assembly: picking_cell@^1.0.0
            drivers: {arm: {driver: arm_gazebo@1.0.0/gazebo}}
        """ + unit("p@1.0.0")), "d")
    assert run is not None and codes(found, Severity.ERROR) == []


@pytest.mark.parametrize("simulator, expected", [
    ("{fixed_base: true}", (catalogue.FIELD_MISSING, "a simulator needs 'engine'")),
    ("{engine: gazebo, step: .inf}", (catalogue.FIELD_INVALID, "'step' is a positive number of seconds: found inf")),
    ("{engine: gazebo, step: [1]}", (catalogue.FIELD_INVALID, "'step' is a number: found a list")),
    ("{engine: gazebo, step: 0}", (catalogue.FIELD_INVALID, "'step' is a positive number of seconds: found 0")),
    ("{engine: gazebo, step: -0.001}", (catalogue.FIELD_INVALID, "'step' is a positive number of seconds: found -0.001")),
    ("{engine: gazebo, step: \"${0.001}\"}",
     (catalogue.FIELD_INVALID, "'step' is a positive number of seconds: found '${0.001}'")),
])
def test_the_simulator_resolved_has_its_engine_and_a_positive_step(tmp_path, simulator, expected):
    """GZ-6, BND-18: `engine` is required; `step` is a number of seconds, literal (REF-2, elsewhere)."""
    run, found = deployment(registry(tmp_path, f"""\
        profiles:
          p@1.0.0: {{assembly: picking_cell@^1.0.0, simulator: {simulator}}}
        """ + unit("p@1.0.0")), "d")
    assert run is None and codes(found, Severity.ERROR) == [expected]


def test_a_profile_changes_the_simulator_it_extends(tmp_path):
    """INS-4, INS-6, INS-7, INS-9: maps merge by key; a plugin is not added; a key added to `parameters` warns."""
    run, found = deployment(registry(tmp_path, """\
        profiles:
          p@1.0.0:
            extends: picking_cell_gazebo@1.0.0
            assembly: picking_cell@^1.0.0
            simulator:
              step: 0.002
              plugins:
                ros2_control: {parameters: {hold_joints: false}}
                other: {filename: f, class: c}
        """ + unit("p@1.0.0")), "d")
    assert codes(found) == [
        (catalogue.CONTENT_KEY_ADDED, "'hold_joints' was not in the parameters of a plugin 'ros2_control' of "
                                      "the simulator of p@1.0.0"),
        (catalogue.OVERRIDE_UNKNOWN_TARGET, "'other' is not a plugin of the simulator of picking_cell_gazebo@1.0.0")]


def test_a_profile_changes_the_simulator_values(tmp_path):
    run, found = deployment(registry(tmp_path, """\
        profiles:
          p@1.0.0:
            extends: picking_cell_gazebo@1.0.0
            assembly: picking_cell@^1.0.0
            simulator: {step: 0.002, solver: dartsim, fixed_base: false}
        """ + unit("p@1.0.0")), "d")
    assert codes(found) == []
    simulator = run.simulator
    assert (simulator["engine"].value, simulator["step"].value, simulator["solver"].value,
            simulator["fixed_base"].value) == ("gazebo", 0.002, "dartsim", False)
    assert list(simulator["plugins"].items) == ["ros2_control"]


@pytest.mark.parametrize("change, expected", [
    ("{sensors: {depth: {type: camera}}}",
     (catalogue.OVERRIDE_STRUCTURE, "'type' of a sensor cannot change: an override changes values only")),
    ("{sensors: {depth: {at: body}}}",
     (catalogue.OVERRIDE_STRUCTURE, "'at' of a sensor cannot change: an override changes values only")),
    ("{sensors: {depth: {joint: x}}}",
     (catalogue.OVERRIDE_STRUCTURE, "'joint' of a sensor cannot change: an override changes values only")),
    ("{sensors: {color: {type: camera, at: optical}}}",
     (catalogue.OVERRIDE_UNKNOWN_TARGET, "'color' is not a sensor of acme_camera@1.0.0/gazebo")),
])
def test_a_choice_changes_values_of_the_gazebo_block(tmp_path, change, expected):
    """INS-6: `type`, `at`, `joint` of a simulator block are structure; INS-7: a sensor is not added (PRF-4)."""
    run, found = deployment(registry(tmp_path, unit("picking_cell_gazebo@1.0.0",
                                                    f"{{wrist_camera: {{gazebo: {change}}}}}")), "d")
    assert codes(found, Severity.ERROR) == [expected]


def test_a_choice_changes_the_sdf_of_a_sensor(tmp_path):
    """PRF-4, INS-9: values of `sdf` change; a key added warns."""
    run, found = deployment(registry(tmp_path, unit(
        "picking_cell_gazebo@1.0.0",
        "{wrist_camera: {gazebo: {sensors: {depth: {topic: d2, sdf: {update_rate: 15, always_on: true}}}}}}")), "d")
    assert codes(found) == [(catalogue.CONTENT_KEY_ADDED, "'always_on' was not in the sdf of a sensor 'depth' of "
                                                          "mount 'wrist_camera'")]
    depth = run.drivers["wrist_camera",].blocks["gazebo"]["sensors"]["depth"]
    assert (depth["topic"].value, depth["sdf"]["update_rate"].value) == ("d2", 15)


# --- The description ------------------------------------------------------------------------------------------

def test_a_mount_adds_to_the_simulation_of_its_component(tmp_path):
    """INS-7: `simulation` is the one place where an override adds a named thing; INS-9: a key added to `sdf`
    warns."""
    found = robot(registry(tmp_path, """\
        assemblies:
          a@1.0.0:
            extends: picking_cell@1.0.0
            mounts:
              gripper:
                simulation:
                  gazebo:
                    links: {finger: {sdf: {gravity: false}}}
                    collisions: {palm/shell: {sdf: {surface: {friction: {ode: {mu: 0.5, mu3: 1}}}}}}
        instances:
          i: {version: 1.0.0, assembly: a@1.0.0}
        """), "i")
    r, found = found
    assert codes(found) == [(catalogue.CONTENT_KEY_ADDED,
                             "'mu3' was not in the sdf of a shape 'palm/shell' of gripper@1.0.0")]
    body = r.mounts["gripper",].node["simulation"]["gazebo"]
    assert body["links"]["finger"]["sdf"]["gravity"].value is False
    assert body["collisions"]["palm/shell"]["sdf"]["surface"]["friction"]["ode"]["mu"].value == 0.5


@pytest.mark.parametrize("body, expected", [
    ("{links: {thumb: {sdf: {}}}}", "simulation of link 'thumb': 'thumb' is not a link of the component"),
    ("{joints: {twist: {sdf: {}}}}", "simulation of joint 'twist': 'twist' is not a joint of the component"),
    ("{collisions: {palm/rim: {sdf: {}}}}",
     "simulation of shape 'palm/rim': 'rim' is not a collision of link 'palm'"),
    ("{visuals: {palm/shell: {sdf: {}}}}",
     "simulation of shape 'palm/shell': 'shell' is not a visual of link 'palm'"),
    ("{visuals: {hand/shell: {sdf: {}}}}", "simulation of shape 'hand/shell': 'hand' is not a link of the component"),
])
def test_simulation_names_what_the_component_has(tmp_path, body, expected):
    """GZ-4: each entry names a link, a joint or a shape of the component."""
    r, found = robot(registry(tmp_path, f"""\
        assemblies:
          a@1.0.0:
            extends: picking_cell@1.0.0
            mounts:
              gripper: {{simulation: {{gazebo: {body}}}}}
        instances:
          i: {{version: 1.0.0, assembly: a@1.0.0}}
        """), "i")
    assert r is None and codes(found, Severity.ERROR) == [(catalogue.COMPONENT_UNKNOWN_NAME, expected)]
