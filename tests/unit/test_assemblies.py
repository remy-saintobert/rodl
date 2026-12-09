"""Assemblies and instances resolved into a tree of mounts (ASM-1 to ASM-3, ASM-7, ASM-8, ASM-12 to ASM-14, INS-1,
INS-2, INS-5, INS-6, FMT-16, FMT-23): `extends`, mounts added, replaced or changed at any path, the changes of an
instance."""
import shutil
import textwrap
from pathlib import Path

import pytest

from rodl.description.assemblies import assembly, instance
from rodl.diagnostics import Entry, Location, Severity, catalogue
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]

EXAMPLES = ROOT / "examples/registry"


def registry(tmp_path, text=""):
    """The parts and cells of the examples, and `text`, a file of the sections given."""
    for name in ("parts.rodl.yaml", "picking_cell.rodl.yaml"):
        shutil.copy(f"{EXAMPLES}/{name}", tmp_path)
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + textwrap.dedent(text), encoding="utf-8")
    reg = read([tmp_path])
    assert reg.diagnostics == []
    return reg


def where(tmp_path, line, token):
    lines = (tmp_path / "t.rodl.yaml").read_text().splitlines()
    number, text = next((i, l) for i, l in enumerate(lines, 1) if line in l)
    return Location(str(tmp_path / "t.rodl.yaml"), number, text.index(token) + 1)


def resolved(tmp_path, text, ref="t@1.0.0"):
    return assembly(registry(tmp_path, text), ref)


def test_an_assembly_that_extends_another():
    a, found = assembly(read([EXAMPLES]), "picking_cell@1.0.0")
    assert found == []
    assert a.chain == (Entry("assemblies", "arm_cell@1.0.0"), Entry("assemblies", "picking_cell@1.0.0"))
    assert list(a.mounts) == ["arm", "scene_camera", "gripper", "wrist_camera"]
    arm, camera = a.mounts["arm"], a.mounts["wrist_camera"]
    assert (arm.component.ref, arm.assembly, arm.attach, arm.prefix) == ("arm@1.1.0", None, None, "arm_")
    assert camera.attach["to"].value == "arm/flange"
    assert camera.attach["origin"]["xyz"].value == [0.04, 0, 0.02]


def test_a_mount_changed_by_extends():
    a, found = assembly(read([EXAMPLES]), "picking_cell@1.1.0")
    assert found == []
    attach = a.mounts["gripper"].attach
    assert attach["to"].value == "arm/flange" and attach["origin"]["xyz"].value == [0, 0, 0.01]
    assert attach["origin"]["xyz"].place.entry.key == "picking_cell@1.1.0"


def test_a_mount_replaced_keeps_its_place():
    """ASM-14 (1): its attach and prefix are kept."""
    a, found = assembly(read([EXAMPLES]), "picking_cell_cam_b@1.0.0")
    assert found == []
    camera = a.mounts["wrist_camera"]
    assert camera.component.ref == "camera_b@2.0.0"
    assert camera.attach["origin"]["xyz"].value == [0.04, 0, 0.02] and camera.prefix == "wrist_camera_"


def test_an_assembly_mounted_and_replaced_by_path():
    """ASM-12, ASM-13: a mounted assembly is a copy; a mount below it is replaced by path."""
    a, found = assembly(read([EXAMPLES]), "dual_cell@1.0.0")
    assert found == []
    left, right = a.mounts["left"], a.mounts["right"]
    assert left.assembly.ref == right.assembly.ref == "picking_cell@1.0.0"
    assert left.assembly.mounts["wrist_camera"].component.ref == "camera@1.0.0"
    assert right.assembly.mounts["wrist_camera"].component.ref == "camera_b@2.0.0"
    assert right.assembly.mounts["wrist_camera"].attach["to"].value == "arm/flange"


def test_an_instance():
    """INS-2: changes of values, by mount."""
    i, found = instance(read([EXAMPLES]), "cell_07")
    assert found == []
    assert (i.name, i.version, i.assembly.ref) == ("cell_07", "1.0.0", "picking_cell@1.0.0")
    arm = i.assembly.mounts["arm"]
    assert arm.given["forearm_length"].value == 0.3512
    assert arm.given["forearm_length"].place.entry.entry == Entry("instances", "cell_07")
    assert i.assembly.mounts["wrist_camera"].attach["origin"]["xyz"].value == [0.0412, 0.0021, 0.0198]


def test_a_change_of_the_part_mounted(tmp_path):
    """ASM-3: `links`, `joints`, `frames`, `actuators`, `simulation` change a mounted component."""
    a, found = resolved(tmp_path, """\
        assemblies:
          t@1.0.0:
            mounts:
              arm: {component: arm@1.1.0, links: {forearm: {inertial: {mass: 3}}}}
        """)
    assert found == []
    mass = a.mounts["arm"].component.node["links"]["forearm"]["inertial"]["mass"]
    assert mass.value == 3 and mass.place.entry.entry == Entry("assemblies", "t@1.0.0")


def test_the_parameters_given_to_a_mount(tmp_path):
    """ASM-5, ASM-7: the highest layer wins."""
    reg = registry(tmp_path, """\
        assemblies:
          t@1.0.0:
            parameters: {reach: 0.4}
            mounts:
              arm: {component: arm@1.1.0, parameters: {forearm_length: "${reach}"}}
        instances:
          u: {version: 1.0.0, assembly: t@1.0.0, parameters: {reach: 0.5}, mounts: {arm: {parameters: {forearm_length: 0.3}}}}
        """)
    a, found = assembly(reg, "t@1.0.0")
    assert found == [] and a.mounts["arm"].given["forearm_length"].value == "${reach}"
    assert a.parameters["reach"].value == 0.4
    i, found = instance(reg, "u")
    assert found == [] and i.assembly.mounts["arm"].given["forearm_length"].value == 0.3
    assert i.given["reach"].value == 0.5


def test_extends_adds_and_changes_parameters(tmp_path):
    """ASM-7."""
    a, found = resolved(tmp_path, """\
        assemblies:
          b@1.0.0:
            parameters: {reach: 0.4}
            mounts: {arm: {component: arm@1.1.0}}
          t@1.0.0:
            extends: b@1.0.0
            parameters: {reach: 0.5, gap: 0.1}
        """)
    assert found == []
    assert {k: v.value for k, v in a.parameters.items()} == {"reach": 0.5, "gap": 0.1}


def test_a_nested_change(tmp_path):
    """ASM-3: `mounts` changes a mounted assembly, nested."""
    a, found = resolved(tmp_path, """\
        assemblies:
          t@1.0.0:
            mounts:
              table: {component: table@1.0.0}
              cell: {assembly: picking_cell@1.0.0, attach: {to: table/top}, mounts: {gripper: {attach: {origin: {xyz: [0, 0, 1]}}}}}
        """)
    assert found == []
    assert a.mounts["cell"].assembly.mounts["gripper"].attach["origin"]["xyz"].value == [0, 0, 1]


@pytest.mark.parametrize("mounts, message, fix, token", [
    ("nope: {attach: {origin: {xyz: [0, 0, 1]}}}", "'nope' is not a mount of picking_cell@1.0.0", None, "nope"),
    ("gripers: {attach: {origin: {xyz: [0, 0, 1]}}}", "'gripers' is not a mount of picking_cell@1.0.0",
     "did you mean 'gripper'?", "gripers"),
])
def test_an_unknown_mount(tmp_path, mounts, message, fix, token):
    """ASM-13: without `component` or `assembly`, a name not inherited is an unknown target."""
    a, [d] = resolved(tmp_path, f"""\
        assemblies:
          t@1.0.0:
            extends: picking_cell@1.0.0
            mounts: {{{mounts}}}
        """)
    assert (d.code, d.message) == (catalogue.OVERRIDE_UNKNOWN_TARGET, message)
    assert (d.fix.message if d.fix else None) == fix
    assert d.location == where(tmp_path, "mounts:", token)


def test_a_mount_is_added_at_the_top_only(tmp_path):
    """ASM-13."""
    a, [d] = resolved(tmp_path, """\
        assemblies:
          t@1.0.0:
            mounts:
              table: {component: table@1.0.0}
              cell: {assembly: picking_cell@1.0.0, attach: {to: table/top}, mounts: {extra: {component: camera@1.0.0}}}
        """)
    assert (d.code, d.message) == (catalogue.OVERRIDE_UNKNOWN_TARGET, "'extra' is not a mount of picking_cell@1.0.0")
    assert d.fix.message == "a mount is added at the top of an assembly only"


@pytest.mark.parametrize("change, message", [
    ("gripper: {prefix: g_}", "'prefix' of a mount cannot change: an override changes values only"),
    ("gripper: {attach: {to: arm/base_link}}", "'to' of an attachment cannot change: an override changes values only"),
    ("arm: {attach: {from: base_link}}", "'from' of an attachment cannot change: an override changes values only"),
])
def test_a_change_of_structure(tmp_path, change, message):
    """INS-6: `prefix`, `attach.from`, `attach.to` change with a replacement only."""
    a, [d] = resolved(tmp_path, f"""\
        assemblies:
          t@1.0.0:
            extends: picking_cell@1.0.0
            mounts: {{{change}}}
        """)
    assert (d.code, d.message) == (catalogue.OVERRIDE_STRUCTURE, message)
    assert d.location == where(tmp_path, "mounts: {", change.rstrip("}").split(": ")[-1])
    i, [d] = instance(registry(tmp_path, f"instances:\n  u: {{version: 1.0.0, assembly: picking_cell@1.0.0, "
                                         f"mounts: {{{change}}}}}\n"), "u")
    assert (d.code, d.message) == (catalogue.OVERRIDE_STRUCTURE, message)  # an instance neither


def test_a_replacement_rewrites_its_place(tmp_path):
    """ASM-14 (1): the same entry may rewrite `attach`, `from` and `to` included, and `prefix`."""
    a, found = resolved(tmp_path, """\
        assemblies:
          t@1.0.0:
            extends: picking_cell@1.0.0
            mounts: {gripper: {component: gripper@1.0.0, prefix: g_, attach: {to: arm/base_link}}}
        """)
    assert found == []
    gripper = a.mounts["gripper"]
    assert (gripper.prefix, gripper.attach["to"].value) == ("g_", "arm/base_link")


def test_an_empty_prefix_keeps_the_names(tmp_path):
    a, found = resolved(tmp_path, "assemblies:\n  t@1.0.0: {mounts: {arm: {component: arm@1.1.0, prefix: ''}}}\n")
    assert found == [] and a.mounts["arm"].prefix == ""


def test_a_replacement_drops_the_values_written_on_the_old_part(tmp_path):
    """ASM-8, ASM-14 (2): with a warning that lists them; the values of the same entry apply."""
    a, [d] = resolved(tmp_path, """\
        assemblies:
          b@1.0.0:
            mounts: {arm: {component: arm@1.1.0, parameters: {forearm_length: 0.3}, links: {forearm: {inertial: {mass: 3}}}}}
          t@1.0.0:
            extends: b@1.0.0
            mounts: {arm: {component: arm@1.1.0, joints: {elbow: {limit: {effort: 1}}}}}
        """)
    assert (d.code, d.severity) == (catalogue.MOUNT_VALUES_DROPPED, Severity.WARNING)
    assert d.message == "mount 'arm' is replaced: what was written for arm@1.1.0 is dropped: parameters, links"
    assert d.location == where(tmp_path, "mounts: {arm: {component: arm@1.1.0, joints", "arm@1.1.0")
    arm = a.mounts["arm"]
    assert arm.given == {}
    assert arm.component.node["links"]["forearm"]["inertial"]["mass"].value == 2
    assert arm.component.node["joints"]["elbow"]["limit"]["effort"].value == 1


@pytest.mark.parametrize("mount, code, message", [
    ("{component: arm@1.1.0, assembly: picking_cell@1.0.0}", catalogue.FIELD_INVALID,
     "a mount names exactly one of component, assembly: found 2"),
    ("{component: arm@1.1.0, links: {nope: {}}}", catalogue.OVERRIDE_UNKNOWN_TARGET, "'nope' is not a link of arm@1.1.0"),
    ("{component: arm@1.1.0, parameters: {reach: 1}}", catalogue.PARAMETER_UNKNOWN,
     "'reach' is not a parameter of arm@1.1.0"),
    ("{component: arm@1.1.0, mounts: {x: {prefix: a}}}", catalogue.OVERRIDE_UNKNOWN_TARGET,
     "'mounts' changes an assembly: mount 'arm' holds a component"),
    ("{assembly: arm_cell@1.0.0, links: {x: {}}}", catalogue.OVERRIDE_UNKNOWN_TARGET,
     "'links' changes a component: mount 'arm' holds an assembly"),
    ("{component: arm@1.1.0, atach: {to: x/y}}", catalogue.FIELD_UNKNOWN, "'atach' is not a field of a mount"),
    ("{component: arm@9.0.0}", catalogue.ENTRY_NOT_FOUND, "no component arm@9.0.0 in the registry"),
    ("{assembly: nope@1.0.0}", catalogue.ENTRY_NOT_FOUND, "no assembly nope@1.0.0 in the registry"),
    ("{component: arm@^1.0.0}", catalogue.FIELD_INVALID,
     "'^1.0.0' is not a version: expected MAJOR.MINOR.PATCH, three numbers without suffix"),
    ("{assembly: t@1.0.0}", catalogue.ENTRY_CYCLE, "t@1.0.0 mounts itself: t@1.0.0, t@1.0.0"),
    ("{component: arm@1.1.0, prefix: 1a_}", catalogue.NAME_INVALID,
     "'1a_' is not a prefix: a prefix is empty or starts with a letter, then letters, digits, '_' or '-'"),
])
def test_a_mount_in_error(tmp_path, mount, code, message):
    a, [d] = resolved(tmp_path, f"""\
        assemblies:
          t@1.0.0:
            mounts: {{arm: {mount}}}
        """)
    assert (d.code, d.message) == (code, message)
    assert d.entries == (Entry("assemblies", "t@1.0.0"),)
    assert d.location.line == 4  # the line of the mount; the column of each case is in the tests above and below


@pytest.mark.parametrize("text, token, code, message", [
    ("t@1.0.0: {mounts: {1m: {component: arm@1.1.0}}}", "1m", catalogue.NAME_INVALID,
     "'1m' is not a name: a name starts with a letter, then letters, digits, '_' or '-'"),
    ("t@1.0.0: {links: {a: {}}, mounts: {arm: {component: arm@1.1.0}}}", "links", catalogue.FIELD_UNKNOWN,
     "'links' is not a field of an assembly"),
])
def test_an_assembly_has_named_mounts_only(tmp_path, text, token, code, message):
    """ASM-1: no link of its own; FMT-18: a mount is named."""
    a, [d] = resolved(tmp_path, f"assemblies:\n  {text}\n")
    assert (d.code, d.message) == (code, message)
    assert d.location == where(tmp_path, "t@1.0.0", token)


def test_a_parameter_uses_no_other_parameter(tmp_path):
    """REF-13."""
    a, [d] = resolved(tmp_path, "assemblies:\n  t@1.0.0: {parameters: {a: 0.3, b: \"${a}\"}, "
                                "mounts: {arm: {component: arm@1.1.0}}}\n")
    assert (d.code, d.message) == (catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'a' in '${a}'")
    assert d.location == where(tmp_path, "t@1.0.0", '"${a}"')


@pytest.mark.parametrize("text, code, message", [
    ("{description: x}", catalogue.FIELD_MISSING, "an assembly needs 'mounts'"),
    ("{mounts: {}}", catalogue.FIELD_INVALID, "'mounts' holds at least one mount"),
])
def test_an_assembly_needs_mounts(tmp_path, text, code, message):
    """ASM-2."""
    a, [d] = resolved(tmp_path, f"assemblies:\n  t@1.0.0: {text}\n")
    assert (d.code, d.message) == (code, message)


def test_a_cycle_of_extends(tmp_path):
    a, [d] = resolved(tmp_path, """\
        assemblies:
          t@1.0.0: {extends: u@1.0.0}
          u@1.0.0: {extends: t@1.0.0}
        """)
    assert (a, d.code, d.message) == (None, catalogue.ENTRY_CYCLE, "t@1.0.0 extends itself: t@1.0.0, u@1.0.0, t@1.0.0")


@pytest.mark.parametrize("body, code, message", [
    ("{version: 1.0.0, assembly: picking_cell@1.0.0, mounts: {arm: {component: arm@1.1.0}}}",
     catalogue.OVERRIDE_STRUCTURE, "an instance changes values only: it adds or replaces no mount"),
    ("{version: 1.0.0, assembly: picking_cell@1.0.0, mounts: {extra: {component: arm@1.1.0}}}",
     catalogue.OVERRIDE_STRUCTURE, "an instance changes values only: it adds or replaces no mount"),
    ("{version: 1.0.0, assembly: picking_cell@1.0.0, parameters: {reach: 1}}", catalogue.PARAMETER_UNKNOWN,
     "'reach' is not a parameter of picking_cell@1.0.0"),
    ("{version: 1.0, assembly: picking_cell@1.0.0}", catalogue.FIELD_INVALID, "'version' is a text: found a number"),
    ("{version: 1.0.x, assembly: picking_cell@1.0.0}", catalogue.FIELD_INVALID,
     "'1.0.x' is not a version: expected MAJOR.MINOR.PATCH, three numbers without suffix"),
    ("{assembly: picking_cell@1.0.0}", catalogue.FIELD_MISSING, "an instance needs 'version'"),
    ("{version: 1.0.0}", catalogue.FIELD_MISSING, "an instance needs 'assembly'"),
    ("{version: 1.0.0, assembly: picking_cell@1.0.0, links: {}}", catalogue.FIELD_UNKNOWN,
     "'links' is not a field of an instance"),
])
def test_an_instance_in_error(tmp_path, body, code, message):
    """INS-1, INS-2."""
    i, found = instance(registry(tmp_path, f"instances:\n  u: {body}\n"), "u")
    assert [(d.code, d.message) for d in found] == [(code, message)]
    assert found[0].entries == (Entry("instances", "u"),)


def test_an_instance_not_found():
    i, [d] = instance(read([EXAMPLES]), "nope")
    assert (i, d.code, d.message, d.location) == (None, catalogue.ENTRY_NOT_FOUND, "no instance nope in the registry",
                                                  None)


@pytest.mark.parametrize("ref", ["arm_cell@1.0.0", "picking_cell@1.0.0", "picking_cell@1.1.0",
                                 "picking_cell_cam_b@1.0.0", "dual_cell@1.0.0", "rover@1.0.0", "rover_arm@1.0.0"])
def test_the_assemblies_of_the_examples(ref):
    assert assembly(read([EXAMPLES]), ref)[1] == []


@pytest.mark.parametrize("ref, mounts", [
    ("ur5e_base@1.0.0", {"arm", "wrist_camera"}),
    ("ur5e_cell@1.0.0", {"arm", "wrist_camera", "coupler", "gripper"}),
    ("ur5e_suction_cell@1.0.0", {"arm", "wrist_camera", "suction_cup"}),
])
def test_one_base_cell_with_two_tools_in_the_real_robot_example(ref, mounts):
    """The README's variant of a cell: the arm and camera written once, the tool changed (ASM-2, ASM-12, ASM-13)."""
    result, diagnostics = assembly(read([ROOT / "examples/real_robot/registry", ROOT / "ros/rodl_descriptions/registry"]), ref)
    assert diagnostics == []
    assert set(result.mounts) == mounts


def test_the_instances_of_the_examples():
    for roots in [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")]:
        reg = read([ROOT / root for root in roots])
        for name in reg.entries["instances"]:
            assert instance(reg, name)[1] == [], name
