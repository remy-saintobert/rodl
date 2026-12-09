"""An instance made one tree: mounts placed, elements named (ASM-3, ASM-4, ASM-11, ASM-14, ASM-16, INS-7, CMP-10, CMP-13, bundle
contract §1: the joints RODL adds)."""
import textwrap
from pathlib import Path

import pytest

from rodl.description.robot import robot
from rodl.diagnostics import Location, Severity, catalogue
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]

PARTS = """\
components:
  base@1.0.0:
    links: {body: {}, top: {}}
    joints: {lift: {type: fixed, parent: body, child: top, origin: {xyz: [0, 0, 1]}}}
    frames: {place: {parent: top, origin: {xyz: [0.1, 0, 0]}}}
  arm@1.0.0:
    root: mount_point
    links: {shoulder: {}, forearm: {}}
    joints:
      elbow:
        type: revolute
        parent: shoulder
        child: forearm
        origin: {xyz: [0, 0, 0.3]}
        axis: [0, 0, 1]
        limit: {lower: -1, upper: 1, effort: 1, velocity: 1}
    frames:
      mount_point: {parent: shoulder, origin: {xyz: [0, 0, -0.05]}}
      flange: {parent: forearm, origin: {xyz: [0, 0, 0.2]}}
    actuators: {drive: {joint: elbow}}
  tool@1.0.0: {links: {body: {}}, frames: {tip: {parent: body, origin: {xyz: [0, 0, 0.1]}}}}
assemblies:
  cell@1.0.0:
    mounts:
      base: {component: base@1.0.0, prefix: ""}
      arm: {component: arm@1.0.0, attach: {to: base/place}}
      tool: {component: tool@1.0.0, attach: {to: arm/flange, from: tip}}
  hall@1.0.0:
    mounts:
      floor: {component: tool@1.0.0}
      cell: {assembly: cell@1.0.0, attach: {to: floor/tip}}
"""


def built(tmp_path, text="", name="u"):
    (tmp_path / "parts.rodl.yaml").write_text("schema: 1\n" + PARTS, encoding="utf-8")
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + textwrap.dedent(text), encoding="utf-8")
    reg = read([tmp_path])
    assert reg.diagnostics == []
    return robot(reg, name)


def mounting(tmp_path, mounts):
    """A robot of the assembly x@1.0.0 whose mounts are `mounts`, a YAML flow map."""
    return built(tmp_path, f"assemblies:\n  x@1.0.0: {{mounts: {mounts}}}\n"
                           "instances:\n  u: {version: 1.0.0, assembly: x@1.0.0}\n")


def where(tmp_path, line, token, file="t.rodl.yaml"):
    lines = (tmp_path / file).read_text().splitlines()
    number, text = next((n, l) for n, l in enumerate(lines, 1) if line in l)
    return Location(str(tmp_path / file), number, text.index(token) + 1)


def tree(r):
    """Each element by its name: its parent and the name of its joint."""
    return {r.text(e): (r.text(r.up[e].parent), r.up[e].name) if e in r.up else None for e in r.elements()}


def xyz(r, text):
    [e] = [e for e in r.elements() if r.text(e) == text]
    return tuple(round(v, 12) for v in r.up[e].pose.translation)


def test_mount_frames_belong_to_one_component_copy(tmp_path):
    r, found = mounting(tmp_path, """{
        left: {component: tool@1.0.0, frames: {tcp: {parent: tip, origin: {xyz: [0, 0, 0.14]}}}},
        right: {component: tool@1.0.0, attach: {to: left/tcp}}
    }""")
    assert found == []
    assert tree(r)["left_tcp"] == ("left_tip", "left_tcp_frame")
    assert tree(r)["right_body"] == ("left_tcp", "right_attachment")
    assert "right_tcp" not in tree(r)
    assert xyz(r, "left_tcp") == (0, 0, 0.14)


def test_an_extending_assembly_adds_a_frame_to_a_nested_mount(tmp_path):
    r, found = built(tmp_path, """\
        assemblies:
          modified@1.0.0:
            extends: hall@1.0.0
            mounts:
              cell: {mounts: {tool: {frames: {tcp: {parent: tip}}}}}
        instances:
          u:
            version: 1.0.0
            assembly: modified@1.0.0
            mounts:
              cell: {mounts: {tool: {frames: {tcp: {origin: {xyz: [0, 0, 0.14]}}}}}}
        """)
    assert found == []
    assert tree(r)["cell_tool_tcp"] == ("cell_tool_tip", "cell_tool_tcp_frame")
    assert xyz(r, "cell_tool_tcp") == (0, 0, 0.14)


@pytest.mark.parametrize("frames, code, message", [
    ("tcp: {}", catalogue.FIELD_MISSING, "a frame needs 'parent'"),
    ("tcp: {parent: nowhere}", catalogue.COMPONENT_UNKNOWN_NAME,
     "frame 'tcp': parent 'nowhere' is not a link or a frame of the component"),
    ("body: {parent: top}", catalogue.COMPONENT_NAME_TAKEN, "frame 'body' has the name of a link"),
    ("tcp: {parent: other}, other: {parent: tcp}", catalogue.COMPONENT_NOT_A_TREE, "frames other, tcp form a cycle"),
    ("place: {parent: nowhere}", catalogue.OVERRIDE_STRUCTURE,
     "'parent' of a frame cannot change: an override changes values only"),
])
def test_mount_frames_are_checked(tmp_path, frames, code, message):
    r, found = mounting(tmp_path, f"{{tool: {{component: base@1.0.0, frames: {{{frames}}}}}}}")
    assert r is None
    [d] = found
    assert (d.code, d.message) == (code, message)


def test_an_instance_cannot_add_a_frame(tmp_path):
    r, [d] = built(tmp_path, """\
        instances:
          u:
            version: 1.0.0
            assembly: cell@1.0.0
            mounts: {tool: {frames: {tcp: {parent: tip}}}}
        """)
    assert r is None
    assert (d.code, d.message) == (catalogue.OVERRIDE_UNKNOWN_TARGET, "'tcp' is not a frame of tool@1.0.0")


def test_the_tree_of_an_instance(tmp_path):
    """ASM-4: what is mounted hangs at `to` by its root, or by `from`; CMP-13: a root frame is above the link without
    parent; the fixed joints RODL adds are `<frame>_frame` and `<mount>_attachment`."""
    r, found = built(tmp_path, "instances:\n  u: {version: 1.0.0, assembly: cell@1.0.0}\n")
    assert found == []
    assert r.name == "u" and r.text(r.top) == "body"
    assert tree(r) == {
        "body": None,
        "top": ("body", "lift"),
        "place": ("top", "place_frame"),
        "arm_shoulder": ("arm_mount_point", "arm_mount_point_frame"),
        "arm_forearm": ("arm_shoulder", "arm_elbow"),
        "arm_mount_point": ("place", "arm_attachment"),
        "arm_flange": ("arm_forearm", "arm_flange_frame"),
        "tool_body": ("arm_flange", "tool_attachment"),
        "tool_tip": ("tool_body", "tool_tip_frame"),
    }
    assert xyz(r, "arm_shoulder") == (0, 0, 0.05)
    assert xyz(r, "tool_body") == (0, 0, -0.1)
    assert r.up[next(e for e in r.elements() if r.text(e) == "arm_forearm")].joint["type"].value == "revolute"


def test_names_take_the_prefixes_of_every_mount(tmp_path):
    """CMP-10: from the outermost; the name of an attachment is the mount path, `/` written `_`."""
    r, found = built(tmp_path, "instances:\n  u: {version: 1.0.0, assembly: hall@1.0.0}\n")
    assert found == []
    t = tree(r)
    assert t["floor_body"] is None
    assert t["cell_body"] == ("floor_tip", "cell_attachment")
    assert t["cell_arm_mount_point"] == ("cell_place", "cell_arm_attachment")
    assert t["cell_tool_body"] == ("cell_arm_flange", "cell_tool_attachment")


@pytest.mark.parametrize("mounts, line, token, message, fix", [
    ("{a: {component: tool@1.0.0, attach: {to: b/tip}}, b: {component: tool@1.0.0, attach: {to: a/tip}}}",
     "x@1.0.0", "a:", "no mount of x@1.0.0 is its root: exactly one has no 'attach'", None),
    ("{a: {component: tool@1.0.0}, b: {component: tool@1.0.0}}",
     "x@1.0.0", "b:", "mount 'b' of x@1.0.0 has no 'attach': 'a' is the root already", None),
    ("{c: {assembly: cell@1.0.0}, t: {component: tool@1.0.0, attach: {to: c/tool/tip}}}",
     "x@1.0.0", "cell@1.0.0", "the root mount 'c' of x@1.0.0 is an assembly: the root is a component",
     "to build on cell@1.0.0, extend it: 'extends: cell@1.0.0'"),
])
def test_one_root_mount_a_component(tmp_path, mounts, line, token, message, fix):
    """ASM-3: exactly one mount has no `attach`; ASM-11: it is a component."""
    r, found = mounting(tmp_path, mounts)
    assert r is None
    [d] = found
    assert (d.code, d.message) == (catalogue.ASSEMBLY_INVALID_ROOT, message)
    assert d.location == where(tmp_path, line, token)
    assert (d.fix.message if d.fix else None) == fix


@pytest.mark.parametrize("attach, token, code, message, fix", [
    ("{to: bas/top}", "bas/top", catalogue.ATTACH_UNKNOWN_TARGET, "'bas/top': 'bas' is not a mount of x@1.0.0",
     "did you mean 'base'?"),
    ("{to: base/tpo}", "base/tpo", catalogue.ATTACH_UNKNOWN_TARGET,
     "'base/tpo': 'tpo' is not a link or a frame of tool@1.0.0", "did you mean 'tip'?"),
    ("{to: base}", "base}", catalogue.ATTACH_UNKNOWN_TARGET, "'base' ends at a mount: a link or a frame of it follows",
     None),
    ("{to: base/tip, from: tpi}", "tpi", catalogue.ATTACH_UNKNOWN_TARGET,
     "'tpi': 'tpi' is not a link or a frame of tool@1.0.0", "did you mean 'tip'?"),
    ("{to: t/tip}", "t/tip", catalogue.ATTACH_CYCLE, "mount 't' is attached to itself", None),
    ("{origin: {xyz: [0, 0, 1]}}", "attach", catalogue.FIELD_MISSING, "an attachment needs 'to'", None),
])
def test_an_attachment_names_what_there_is(tmp_path, attach, token, code, message, fix):
    """ASM-3: `to` is required and is `<mount>/<element>`; `from` an element of what is mounted (ASM-4)."""
    r, found = mounting(tmp_path, f"{{base: {{component: tool@1.0.0}}, t: {{component: tool@1.0.0, attach: {attach}}}}}")
    assert r is None
    [d] = found
    assert (d.code, d.message) == (code, message)
    assert d.location == where(tmp_path, "x@1.0.0", token)
    assert (d.fix.message if d.fix else None) == fix


def test_a_path_through_assemblies(tmp_path):
    """ASM-3: `to` goes through as many mounted assemblies as needed; ASM-4: `from` of an assembly is a path."""
    r, found = built(tmp_path, """\
        assemblies:
          x@1.0.0:
            mounts:
              floor: {component: tool@1.0.0}
              cell: {assembly: cell@1.0.0, attach: {to: floor/tip, from: arm/mount_point}}
              lamp: {component: tool@1.0.0, attach: {to: cell/tool/tip}}
        instances:
          u: {version: 1.0.0, assembly: x@1.0.0}
        """)
    assert found == []
    t = tree(r)
    assert t["lamp_body"] == ("cell_tool_tip", "lamp_attachment")
    assert t["cell_body"] == ("floor_tip", "cell_attachment")
    assert xyz(r, "cell_body") == (-0.1, 0, -1)  # the inverse of place above body


def test_from_is_rigid_to_the_root(tmp_path):
    """ASM-4: a joint that moves between `from` and the root is an error."""
    r, found = mounting(tmp_path, "{base: {component: tool@1.0.0}, arm: {component: arm@1.0.0, "
                                  "attach: {to: base/tip, from: flange}}}")
    assert r is None
    [d] = found
    assert (d.code, d.message) == (catalogue.ATTACH_NOT_RIGID,
                                   "'flange' of mount 'arm' is not rigid to its root 'mount_point': joint 'elbow' "
                                   "moves")
    assert d.location == where(tmp_path, "x@1.0.0", "flange")


def test_a_cycle_of_mounts(tmp_path):
    """ASM-3: a cycle is an error."""
    r, found = mounting(tmp_path, "{base: {component: tool@1.0.0}, a: {component: tool@1.0.0, attach: {to: b/tip}}, "
                                  "b: {component: tool@1.0.0, attach: {to: a/tip}}}")
    assert r is None
    [d] = found
    assert (d.code, d.message) == (catalogue.ATTACH_CYCLE, "mounts attach in a cycle: a, b, a")
    assert d.location == where(tmp_path, "x@1.0.0", "b/tip")


@pytest.mark.parametrize("mounts, message, second, first", [
    ("{a: {component: tool@1.0.0, prefix: ''}, b: {component: ip@1.0.0, prefix: '', attach: {to: a/tip}}}",
     "'body' names two links or frames: link 'body' of mount 'a' and link 'body' of mount 'b'", "body: {}", "body"),
    ("{a: {component: tool@1.0.0, prefix: x}, b: {component: ip@1.0.0, prefix: xt, attach: {to: a/tip}}}",
     "'xtip' names two links or frames: frame 'tip' of mount 'a' and link 'ip' of mount 'b'", "ip: {}", "tip:"),
])
def test_names_end_alike(tmp_path, mounts, message, second, first):
    """CMP-10: two links or frames with one name are an error, at the second, also the first."""
    r, found = built(tmp_path, "components:\n  ip@1.0.0: {links: {ip: {}, body: {}}, joints: "
                               "{j: {type: fixed, parent: ip, child: body}}}\n"
                               f"assemblies:\n  x@1.0.0: {{mounts: {mounts}}}\n"
                               "instances:\n  u: {version: 1.0.0, assembly: x@1.0.0}\n")
    assert r is None
    [d] = found
    assert (d.code, d.message) == (catalogue.ROBOT_NAME_TAKEN, message)
    assert d.location == where(tmp_path, "ip@1.0.0", second)
    assert (d.also[0].location, d.also[0].label) == (where(tmp_path, "tool@1.0.0: {links", first, "parts.rodl.yaml"),
                                                     "named here")


def test_a_joint_named_as_one_rodl_adds(tmp_path):
    """Bundle contract §1: an author's joint with the name of one RODL adds is an error."""
    r, found = built(tmp_path, """\
        components:
          j@1.0.0:
            links: {a: {}, b: {}}
            joints: {t_attachment: {type: fixed, parent: a, child: b}}
        assemblies:
          x@1.0.0:
            mounts:
              base: {component: j@1.0.0, prefix: ""}
              t: {component: tool@1.0.0, attach: {to: base/b}}
        instances:
          u: {version: 1.0.0, assembly: x@1.0.0}
        """)
    assert r is None
    [d] = found
    assert (d.code, d.message) == (catalogue.ROBOT_NAME_TAKEN,
                                   "'t_attachment' names two joints: joint 't_attachment' of mount 'base' and the "
                                   "attachment of mount 't'")
    assert d.location == where(tmp_path, "t: {component", "attach")
    assert d.also[0].location == where(tmp_path, "t_attachment", "t_attachment")


def test_two_actuators_with_one_name(tmp_path):
    """CMP-10: among actuators."""
    r, found = mounting(tmp_path, "{a: {component: arm@1.0.0, prefix: ''}, "
                                  "b: {component: arm@1.0.0, prefix: '', attach: {to: a/flange}}}")
    assert r is None
    [d] = [d for d in found if "actuators" in d.message]
    assert (d.code, d.message) == (catalogue.ROBOT_NAME_TAKEN, "'drive' names two actuators: actuator 'drive' of "
                                                               "mount 'a' and actuator 'drive' of mount 'b'")
    assert d.location == where(tmp_path, "drive: {joint: elbow}", "drive", "parts.rodl.yaml")


def test_two_joints_of_authors_with_one_name(tmp_path):
    """CMP-10: among joints, the author's."""
    r, found = mounting(tmp_path, "{a: {component: arm@1.0.0, prefix: ''}, "
                                  "b: {component: arm@1.0.0, prefix: '', attach: {to: a/flange}}}")
    assert r is None
    [d] = [d for d in found if d.message.startswith("'elbow'")]
    assert (d.code, d.message) == (catalogue.ROBOT_NAME_TAKEN, "'elbow' names two joints: joint 'elbow' of mount "
                                                               "'a' and joint 'elbow' of mount 'b'")


def test_a_component_in_error_stops_the_robot(tmp_path):
    """No placement while a component has an error: no cascade."""
    r, found = built(tmp_path, """\
        instances:
          u:
            version: 1.0.0
            assembly: cell@1.0.0
            mounts: {arm: {joints: {elbow: {limit: {lower: 2}}}}}
        """)
    assert r is None
    [d] = found
    assert d.code is catalogue.JOINT_INVALID_LIMIT
    assert d.location == where(tmp_path, "mounts: {arm", "2")  # at the instance that wrote it


@pytest.mark.parametrize("content", ["{links: {b: {}}, joints: {j: 3}}", "{links: {b: {}, a: 3}}",
                                     "{links: {b: {}}, frames: {f: [1]}}", "{links: {b: {}}, actuators: {x: 1}}"])
def test_a_thing_that_is_not_a_map(tmp_path, content):
    """Reported once, by the check of its fields: the checks of the component pass over it."""
    r, found = built(tmp_path, f"components:\n  c@1.0.0: {content}\n"
                               "assemblies:\n  x@1.0.0: {mounts: {m: {component: c@1.0.0}}}\n"
                               "instances:\n  u: {version: 1.0.0, assembly: x@1.0.0}\n")
    assert r is None
    assert [d.code for d in found] == [catalogue.FIELD_INVALID]


@pytest.mark.parametrize("assemblies", [
    "y@1.0.0: {mounts: {}}\n  x@1.0.0: {mounts: {m: {component: tool@1.0.0}}}",
    "y@1.0.0: {mounts: {}}\n  x@1.0.0: {mounts: {m: {component: tool@1.0.0}, n: {assembly: y@1.0.0, attach: {to: m/tip}}}}",
])
def test_an_assembly_with_no_mount(tmp_path, assemblies):
    """ASM-2: an assembly holds at least one mount, alone or mounted."""
    text = f"assemblies:\n  {assemblies}\ninstances:\n  u: {{version: 1.0.0, assembly: y@1.0.0}}\n"
    if "n: {" in assemblies:
        text = text.replace("assembly: y@1.0.0}\n", "assembly: x@1.0.0}\n")
    r, found = built(tmp_path, text)
    assert r is None
    [d] = found
    assert (d.code, d.message) == (catalogue.FIELD_INVALID, "'mounts' holds at least one mount")
    assert d.location == where(tmp_path, "y@1.0.0", "mounts")


def test_an_error_elsewhere_in_the_registry(tmp_path):
    """FMT-26: `robot` reads the entries it needs; an error in another one does not stop it."""
    r, found = built(tmp_path, """\
        components:
          broken@1.0.0: {links: {a: {}}, joints: {j: {type: revolute, parent: a, child: z}}}
        instances:
          u: {version: 1.0.0, assembly: cell@1.0.0}
        """)
    assert found == [] and r is not None


# --- ASM-14: a replacement -------------------------------------------------------------------

REPLACED = """\
    components:
      s@1.0.0: {links: {body: {}}, frames: {top: {parent: body}}}
    assemblies:
      x@1.0.0:
        extends: cell@1.0.0
        mounts: {MOUNT}
    instances:
      u: {version: 1.0.0, assembly: x@1.0.0}
    """


@pytest.mark.parametrize("mount, at, code, message", [
    ("{tool: {component: s@1.0.0}}", ("parts.rodl.yaml", "tool: {component", "tip}"), catalogue.ATTACH_UNKNOWN_TARGET,
     "'tip': 'tip' is not a link or a frame of s@1.0.0"),
    ("{arm: {component: s@1.0.0}}", ("parts.rodl.yaml", "tool: {component", "arm/flange"),
     catalogue.ATTACH_UNKNOWN_TARGET, "'arm/flange': 'flange' is not a link or a frame of s@1.0.0"),
    ("{base: {assembly: hall@1.0.0}}", ("t.rodl.yaml", "mounts: {base", "hall@1.0.0"), catalogue.ASSEMBLY_INVALID_ROOT,
     "the root mount 'base' of x@1.0.0 is an assembly: the root is a component"),
])
def test_what_a_replacement_keeps_must_hold(tmp_path, mount, at, code, message):
    """ASM-14 (1): a kept `from` exists on the new content; the root is replaced by a component only. (3): the
    mounts attached to the old content find their place on the new one."""
    r, found = built(tmp_path, REPLACED.replace("{MOUNT}", mount))
    assert r is None
    [d] = [d for d in found if d.code is code]
    assert d.message == message
    file, line, token = at
    assert d.location == where(tmp_path, line, token, file)


def test_the_instances_of_the_examples():
    for roots in [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")]:
        reg = read([ROOT / root for root in roots])
        for name in reg.entries["instances"]:
            r, found = robot(reg, name)
            assert [d for d in found if d.severity is Severity.ERROR] == [], name
            assert r is not None
