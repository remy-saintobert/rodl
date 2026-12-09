"""`${...}` in what a deployment runs, in the scope of its writer (REF-2, REF-3, REF-4, REF-15, DRV-8, DRV-9): in a
driver, the parameters of its set and `component.` of its mount; in a controller of a set, `component.` only; in
what belongs to no mount, names that carry the mount path; never a parameter of an assembly (ASM-9). Free content
keeps its types; elsewhere a text is literal, `controller_manager` included (PRF-1)."""
import textwrap
from pathlib import Path

import pytest

from rodl.diagnostics import Location, Severity, catalogue
from rodl.execution.profiles import deployment
from rodl.execution.scopes import settle
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples/registry"


def files(place, path):
    return f"package://bundle/files/{path}"


def settled(tmp_path, text="", name="cell_07_real", file=files):
    """The deployment `name` of the example registry with the entries of `text`, resolved, then settled."""
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + text, encoding="utf-8")
    registry = read([EXAMPLES, tmp_path])
    assert registry.diagnostics == []
    run, found = deployment(registry, name)
    assert run is not None, found
    return run, settle(run, file, "controllers.yaml")


def codes(found):
    return [(d.code, d.message) for d in found]


def at(tmp_path, line, token):
    lines = (tmp_path / "t.rodl.yaml").read_text().splitlines()
    number, text = next((n, l) for n, l in enumerate(lines, 1) if line in l)
    return Location(str(tmp_path / "t.rodl.yaml"), number, text.index(token) + 1)


def test_the_example_runs_as_its_bundle_says(tmp_path):
    """The values of examples/bundle/deployments/cell_07_real."""
    run, found = settled(tmp_path)
    assert found == []
    assert run.drivers["wrist_camera",].values == {"process": {"name": "acme_camera", "parameters": {
        "serial": "8412", "width": 640, "height": 480, "frame_id": "wrist_camera_optical"}}}
    assert run.drivers["gripper",].values == {"process": {"name": "acme_gripper", "parameters": {
        "port": "/dev/gripper", "baudrate": 115200, "joint": "gripper_slide"}}}
    assert run.drivers["arm",].values == {"ros2_control": {"main": {
        "plugin": "acme_arm/ArmSystem", "parameters": {"robot_ip": "10.0.7.21", "rate": 250}}}}
    assert run.controllers["arm_trajectory"].values == {"joints": ["arm_shoulder", "arm_elbow"],
                                                        "command_interfaces": ["position"],
                                                        "state_interfaces": ["position", "velocity"]}
    assert run.controllers["joint_state_broadcaster"].values == {}
    assert run.manager == {"update_rate": 500}


def deploy(drivers="", controllers="", profile="picking_cell_real@1.0.0", extra=""):
    out = extra + f"deployments:\n  d:\n    instance: cell_07\n    profile: {profile}\n"
    if drivers:
        out += f"    drivers: {drivers}\n"
    if controllers:
        out += f"    controllers: {controllers}\n"
    return out


SET = """\
drivers:
  s@1.0.0:
    component: camera@^1.0.0
    parameters: {width: 100}
    drivers:
      x:
        process:
          name: n
          parameters:
            w: "${width}"
            fov: "${component.fov}"
            both: "${width}x${component.far}"
            link: "${link:body}"
            frame: "${frame:optical}"
            prefix: "${prefix:lamp}"
            empty: "${prefix:}"
            topic: "${topic:depth/image}"
            file: "${file:config/a.json}"
            "${prefix:key}": 1
            list: ["${width}", "${frame:body}"]
            deep: {a: ["${width * 2}"]}
            literal: "$${width}"
            float: 600.0
            quoted: "0123"
        ros2_control:
          main:
            plugin: "a/${width}"
            parameters: {rate: "${width}"}
            sensors: {"${prefix:ft}": {parameters: {frame: "${frame:optical}"}}}
"""


def test_a_driver_reads_its_set_and_the_component_of_its_mount(tmp_path):
    """REF-4: a bare name is of the set, `component.` of the component, with the values of the mount; DRV-9:
    free content keeps its types."""
    run, found = settled(tmp_path, SET + deploy("{wrist_camera: {driver: s@1.0.0/x}}"), "d")
    assert found == []
    values = run.drivers["wrist_camera",].values
    assert values["process"]["parameters"] == {
        "w": 100, "fov": 1.2, "both": "100x6", "link": "wrist_camera_body", "frame": "wrist_camera_optical",
        "prefix": "wrist_camera_lamp", "empty": "wrist_camera_", "topic": "wrist_camera/depth/image",
        "file": "package://bundle/files/config/a.json", "wrist_camera_key": 1,
        "list": [100, "wrist_camera_body"], "deep": {"a": [200]}, "literal": "${width}", "float": 600.0,
        "quoted": "0123"}
    # REF-2: the plugin is literal; DRV-6: names of sensors take references.
    assert values["ros2_control"] == {"main": {"plugin": "a/${width}", "parameters": {"rate": 100}, "sensors": {
        "wrist_camera_ft": {"parameters": {"frame": "wrist_camera_optical"}}}}}


def test_values_given_at_the_mount_change_every_use(tmp_path):
    """REF-15: replacement comes after every layer."""
    run, found = settled(tmp_path, SET + deploy("{wrist_camera: {driver: s@1.0.0/x, parameters: {width: 7}}}"), "d")
    assert found == []
    assert run.drivers["wrist_camera",].values["process"]["parameters"]["w"] == 7
    assert run.drivers["wrist_camera",].values["ros2_control"]["main"]["parameters"]["rate"] == 7


def test_content_written_at_a_mount_reads_like_its_set(tmp_path):
    """REF-15: in a profile or a deployment, at a mount, the names of the set."""
    run, found = settled(tmp_path, deploy("{wrist_camera: {process: {parameters: {width: '${width * 2}'}}}}"), "d")
    assert found == []
    assert run.drivers["wrist_camera",].values["process"]["parameters"]["width"] == 1280 * 2


def test_the_component_reads_the_values_of_the_mount(tmp_path):
    """REF-4: the instance gives the arm a forearm of 0.3512."""
    text = """\
drivers:
  s@1.0.0:
    component: arm@^1.1.0
    drivers: {x: {process: {name: n, parameters: {l: "${component.forearm_length}"}}}}
    controllers: {c: {type: a/B, parameters: {l: "${component.forearm_length}", j: "${joint:elbow}"}}}
"""
    run, found = settled(tmp_path, text + deploy("{arm: {driver: s@1.0.0/x}}",
                                                 "{arm_trajectory: {controller: none}, c: {controller: s@1.0.0/c, "
                                                 "mount: arm}}"), "d")
    assert [d for d in found if d.severity is Severity.ERROR] == []
    assert run.drivers["arm",].values == {"process": {"name": "n", "parameters": {"l": 0.3512}}}
    assert run.controllers["c"].values == {"l": 0.3512, "j": "arm_elbow"}


def test_a_controller_reads_no_parameter_of_its_set(tmp_path):
    """REF-4: in a controller, `component.` only."""
    text = """\
drivers:
  s@1.0.0:
    component: arm@^1.1.0
    parameters: {rate: 1}
    drivers: {x: {ros2_control: {main: {plugin: a/B}}}}
    controllers: {c: {type: a/B, parameters: {r: "${rate}"}}}
"""
    _, found = settled(tmp_path, text + deploy("{arm: {driver: s@1.0.0/x}}", "{c: {controller: s@1.0.0/c, "
                                                                             "mount: arm}}"), "d")
    [d] = [d for d in found if d.code is catalogue.EXPRESSION_UNKNOWN_NAME]
    assert "rate" in d.message
    assert d.location == at(tmp_path, 'r: "${rate}"', '"${rate}"')


def test_what_belongs_to_no_mount_names_the_mount(tmp_path):
    """REF-15: a controller with its own `type`, `controller_manager`: names carry the mount path; no parameter."""
    controllers = ("{both: {type: a/B, parameters: {joints: ['${joint:arm/elbow}', '${joint:gripper/slide}'], "
                   "link: '${link:arm/forearm}', shape: '${collision:gripper/palm/shell}', "
                   "topic: '${topic:wrist_camera/depth}', prefix: '${prefix:arm/x}', half: '${pi/2}'}}}")
    run, found = settled(tmp_path, deploy(controllers=controllers), "d")
    assert found == []
    assert run.controllers["both"].values == {"joints": ["arm_elbow", "gripper_slide"], "link": "arm_forearm",
                                              "shape": "gripper_palm_shell_collision",
                                              "topic": "wrist_camera/depth", "prefix": "arm_x",
                                              "half": 1.5707963267948966}


@pytest.mark.parametrize("value, code, words", [
    ("'${joint:elbow}'", catalogue.REFERENCE_UNKNOWN_NAME, "'elbow' names no mount: outside a mount, a name "
                                                           "starts with its mount path, as 'arm/elbow'"),
    ("'${joint:arm/wrist}'", catalogue.REFERENCE_UNKNOWN_NAME, "mount 'arm' has no joint 'wrist'"),
    ("'${component.fov}'", catalogue.EXPRESSION_UNKNOWN_NAME, "component.fov"),
    ("'${forearm_length}'", catalogue.EXPRESSION_UNKNOWN_NAME, "forearm_length"),
    ("'${generated:controllers}'", catalogue.REFERENCE_NOT_ALLOWED,
     "'${generated:controllers}' is the generated file of controllers: in 'simulator' of a profile only"),
])
def test_what_belongs_to_no_mount_refuses(tmp_path, value, code, words):
    _, found = settled(tmp_path, deploy(controllers=f"{{both: {{type: a/B, parameters: {{x: {value}}}}}}}"), "d")
    [d] = [d for d in found if d.code is code]
    assert words in d.message


@pytest.mark.parametrize("value, words, fix", [
    ("${link:optical}", "mount 'wrist_camera' has no link 'optical': it is a frame", None),
    ("${frame:opticl}", "mount 'wrist_camera' has no link or frame 'opticl'", "did you mean 'optical'?"),
    ("${joint:x}", "mount 'wrist_camera' has no joint 'x'", None),
    ("${collision:body/shell}", "link 'body' of mount 'wrist_camera' has no collision 'shell'", None),
    ("${visual:nope/shell}", "mount 'wrist_camera' has no link 'nope'", None),
])
def test_a_reference_to_what_is_not_there(tmp_path, value, words, fix):
    """REF-3, REF-10: located at the value, with the closest name."""
    text = f"""\
drivers:
  s@1.0.0:
    component: camera@^1.0.0
    drivers: {{x: {{process: {{name: n, parameters: {{v: "{value}"}}}}}}}}
"""
    _, found = settled(tmp_path, text + deploy("{wrist_camera: {driver: s@1.0.0/x}}"), "d")
    [d] = [d for d in found if d.code is catalogue.REFERENCE_UNKNOWN_NAME]
    assert d.message == words
    assert (d.fix.message if d.fix else None) == fix
    assert d.location == at(tmp_path, "parameters: {v:", f'"{value}"')


def test_generated_is_refused_in_a_driver(tmp_path):
    text = """\
drivers:
  s@1.0.0:
    component: camera@^1.0.0
    drivers: {x: {process: {name: n, parameters: {v: "${generated:controllers}"}}}}
"""
    _, found = settled(tmp_path, text + deploy("{wrist_camera: {driver: s@1.0.0/x}}"), "d")
    assert codes(found) == [(catalogue.REFERENCE_NOT_ALLOWED, "'${generated:controllers}' is the generated file of "
                                                              "controllers: in 'simulator' of a profile only")]


def test_a_file_is_given_where_it_is_written(tmp_path):
    """REF-3: the bundle places the file (M6); here the caller gives its text, from the place that wrote it."""
    seen = []

    def file(place, path):
        seen.append((place.entry.key, path))
        return "f"

    text = """\
drivers:
  s@1.0.0:
    component: camera@^1.0.0
    drivers: {x: {process: {name: n, parameters: {v: "${file:a.json}"}}}}
"""
    run, found = settled(tmp_path, text + deploy("{wrist_camera: {driver: s@1.0.0/x, process: {parameters: "
                                                 "{v: '${file:b.json}'}}}}"), "d", file=file)
    assert found == [] and run.drivers["wrist_camera",].values["process"]["parameters"] == {"v": "f"}
    assert seen == [("d", "b.json")]


def test_keys_that_end_alike(tmp_path):
    """REF-8."""
    text = """\
drivers:
  s@1.0.0:
    component: camera@^1.0.0
    drivers: {x: {process: {name: n, parameters: {"${prefix:a}": 1, wrist_camera_a: 2}}}}
"""
    _, found = settled(tmp_path, text + deploy("{wrist_camera: {driver: s@1.0.0/x}}"), "d")
    assert codes(found) == [(catalogue.CONTENT_KEYS_END_ALIKE,
                             "the keys '${prefix:a}' and 'wrist_camera_a' both end as 'wrist_camera_a'")]


@pytest.mark.parametrize("roots", [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")])
def test_every_example_deployment_settles(roots):
    registry = read([ROOT / root for root in roots])
    for name in registry.entries["deployments"]:
        run, found = deployment(registry, name)
        assert run is not None and found == [], name
        assert settle(run, files, "controllers.yaml") == [], name


def test_the_controller_manager_is_literal(tmp_path):
    """PRF-1: `controller_manager` holds parameters, literal; REF-2: elsewhere, the value is literal."""
    extra = ("profiles:\n  p@1.0.0: {extends: picking_cell_real@1.0.0, assembly: picking_cell@^1.0.0, "
             "controller_manager: {rate: '${pi}', '${joint:arm/elbow}': 1}}\n")
    run, found = settled(tmp_path, deploy(profile="p@1.0.0", extra=extra), "d")
    assert found == []
    assert run.manager == {"update_rate": 500, "rate": "${pi}", "${joint:arm/elbow}": 1}


def test_a_driver_reads_no_parameter_of_an_assembly(tmp_path):
    """ASM-9: execution reads `component.`, already resolved, never a parameter of the assembly."""
    extra = textwrap.dedent("""\
        assemblies:
          t@1.0.0:
            extends: picking_cell@1.0.0
            parameters: {reach: 0.4}
            mounts: {arm: {parameters: {forearm_length: "${reach}"}}}
        instances:
          u: {version: 1.0.0, assembly: t@1.0.0}
        profiles:
          p@1.0.0: {extends: picking_cell_real@1.0.0, assembly: t@^1.0.0}
        deployments:
          d:
            instance: u
            profile: p@1.0.0
            drivers:
              arm: {ros2_control: {main: {parameters: {length: '${component.forearm_length}', reach: '${reach}'}}}}
        """)
    run, found = settled(tmp_path, extra, "d")
    assert [d.code for d in found if d.severity is Severity.ERROR] == [catalogue.EXPRESSION_UNKNOWN_NAME]
    assert "reach" in found[-1].message
    assert run.drivers["arm",].values["ros2_control"]["main"]["parameters"]["length"] == 0.4
