"""A component resolved: its `extends` chain merged (CMP-1, INS-3 to INS-8, FMT-16, FMT-23), its parameters read and
changed (ASM-6, REF-12, REF-13), its number fields evaluated with the names of the entry that wrote them (REF-2,
REF-5, REF-14)."""
import math
import textwrap
from pathlib import Path

import pytest

from rodl.description.components import component, evaluate
from rodl.description.fields import COMPONENT, check_required
from rodl.diagnostics import Entry, Location, catalogue
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]


def names(c):
    """The names every entry of the chain of `c` reads, its final parameters (ASM-6), whatever the place."""
    values = {name: leaf.value for name, leaf in c.parameters.items()}
    return lambda place: values

BASE = """\
base@1.0.0:
  description: the base
  parameters: {length: 0.4, angle: "${radians(90)}", label: tip}
  links:
    a: {inertial: {mass: 1, inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}
    b:
      visuals: {v: {geometry: {box: {size: [1, 1, 1]}}, material: {color: [1, 0, 0, 1]}}}
  joints:
    j: {type: revolute, parent: a, child: b, origin: {xyz: [0, 0, "${length}"]}, axis: [0, 0, 1]}
  frames:
    f: {parent: b}
  simulation: {gazebo: {links: {b: {sdf: {x: 1, y: {z: 2}}}}}}
"""


def registry(tmp_path, more=""):
    text = "schema: 1\ncomponents:\n" + textwrap.indent(BASE + textwrap.dedent(more), "  ")
    (tmp_path / "k.rodl.yaml").write_text(text, encoding="utf-8")
    reg = read([tmp_path])
    assert reg.diagnostics == []
    return reg


def at(tmp_path, line, column):
    return Location(str(tmp_path / "k.rodl.yaml"), line, column)


def line_of(tmp_path, text):
    """The line of the file that holds `text`, from 1."""
    lines = (tmp_path / "k.rodl.yaml").read_text().splitlines()
    return next(i for i, line in enumerate(lines, 1) if text in line)


def where(tmp_path, line, token):
    """The location of `token` in the line of the file that holds `line`."""
    text = (tmp_path / "k.rodl.yaml").read_text().splitlines()[line_of(tmp_path, line) - 1]
    return at(tmp_path, line_of(tmp_path, line), text.index(token) + 1)


def resolved(tmp_path, more, ref="ext@1.0.0"):
    c, found = component(registry(tmp_path, more), ref)
    return c, found


def test_a_component_alone(tmp_path):
    c, found = resolved(tmp_path, "", "base@1.0.0")
    assert found == []
    assert c.chain == (Entry("components", "base@1.0.0"),)
    assert {k: v.value for k, v in c.parameters.items()} == {"length": 0.4, "angle": math.pi / 2, "label": "tip"}
    assert "parameters" not in c.node and c.node["description"].value == "the base"
    assert c.node["joints"]["j"]["origin"]["xyz"].value == [0, 0, "${length}"]


EXT = """\
ext@1.0.0:
  extends: base@1.0.0
  description: the extension
  links:
    a: {inertial: {mass: 2}}
    b: {visuals: {v: {geometry: {sphere: {radius: 0.5}}}}}
  joints:
    j: {axis: [0, 1, 0], limit: {lower: -1, upper: 1, effort: 1, velocity: 1}}
  frames:
    f: {origin: {xyz: [0, 0, 1]}}
  simulation: {gazebo: {links: {b: {sdf: {y: {z: 3}}}}}}
"""


def test_extends_changes_values(tmp_path):
    """INS-4: maps merge by key, scalars and lists are replaced whole; INS-7: an optional field is added; INS-8: a
    geometry is replaced whole."""
    c, found = resolved(tmp_path, EXT)
    assert found == []
    assert c.chain == (Entry("components", "base@1.0.0"), Entry("components", "ext@1.0.0"))
    links = c.node["links"]
    assert links["a"]["inertial"]["mass"].value == 2
    assert links["a"]["inertial"]["inertia"]["izz"].value == 1
    assert list(links["b"]["visuals"]["v"]["geometry"].items) == ["sphere"]
    assert links["b"]["visuals"]["v"]["material"]["color"].value == [1, 0, 0, 1]
    joint = c.node["joints"]["j"]
    assert joint["axis"].value == [0, 1, 0] and joint["type"].value == "revolute"
    assert joint["limit"]["effort"].value == 1
    assert c.node["frames"]["f"]["origin"]["xyz"].value == [0, 0, 1]
    assert c.node["description"].value == "the extension"
    sdf = c.node["simulation"]["gazebo"]["links"]["b"]["sdf"]
    assert (sdf["x"].value, sdf["y"]["z"].value) == (1, 3)
    assert check_required(c.node, COMPONENT) == []


def test_a_value_keeps_the_entry_that_wrote_it(tmp_path):
    c, _ = resolved(tmp_path, EXT)
    assert c.node["links"]["a"]["inertial"]["mass"].place.entry.key == "ext@1.0.0"
    assert c.node["links"]["a"]["inertial"]["inertia"].place.entry.key == "base@1.0.0"
    assert c.node["links"]["a"].place.entry.key == "base@1.0.0"  # a thing is where it is defined


def test_extends_reads_the_inherited_parameters(tmp_path):
    """ASM-6, ASM-7: a change of a parameter is read by the expressions of the base."""
    more = """\
    ext@1.0.0:
      extends: base@1.0.0
      parameters: {length: 1}
      frames: {f: {origin: {xyz: ["${length * 2}", 0, 0]}}}
    """
    c, found = resolved(tmp_path, more)
    assert found == []
    assert c.parameters["length"].value == 1.0 and type(c.parameters["length"].value) is float  # REF-12
    node, found = evaluate(c.node, COMPONENT, names(c))
    assert found == []
    assert node["joints"]["j"]["origin"]["xyz"].value == [0, 0, 1.0]
    assert node["frames"]["f"]["origin"]["xyz"].value == [2.0, 0, 0]


@pytest.mark.parametrize("more, message, fix", [
    ("links: {c: {}}\n", "'c' is not a link of base@1.0.0", "an override adds no link: it changes values only"),
    ("joints: {jj: {axis: [1, 0, 0]}}\n", "'jj' is not a joint of base@1.0.0", "did you mean 'j'?"),
    ("links: {b: {collisions: {v: {geometry: {sphere: {radius: 1}}}}}}\n", "'v' is not a shape of base@1.0.0",
     "an override adds no shape: it changes values only"),
    ("frames: {tcp: {parent: a}}\n", "'tcp' is not a frame of base@1.0.0",
     "an override adds no frame: it changes values only"),
    ("actuators: {m: {joint: j}}\n", "'m' is not an actuator of base@1.0.0",
     "an override adds no actuator: it changes values only"),
])
def test_an_unknown_target_is_an_error(tmp_path, more, message, fix):
    """INS-6, INS-7: component inheritance does not add named elements of the description."""
    c, found = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n" + textwrap.indent(more, "  "))
    [d] = found
    assert (d.code, d.message, d.fix.message) == (catalogue.OVERRIDE_UNKNOWN_TARGET, message, fix)
    assert d.entries == (Entry("components", "ext@1.0.0"),)


def test_an_unknown_target_is_placed_at_its_key(tmp_path):
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n  links: {c: {}}\n")
    assert d.location == where(tmp_path, "links: {c: {}}", "c:")


@pytest.mark.parametrize("more, message", [
    ("joints: {j: {type: prismatic}}\n", "'type' of a joint cannot change: an override changes values only"),
    ("joints: {j: {child: a}}\n", "'child' of a joint cannot change: an override changes values only"),
    ("joints: {j: {parent: b}}\n", "'parent' of a joint cannot change: an override changes values only"),
    ("frames: {f: {parent: a}}\n", "'parent' of a frame cannot change: an override changes values only"),
    ("root: f\n", "'root' of a component cannot change: an override changes values only"),
])
def test_a_change_of_structure_is_an_error(tmp_path, more, message):
    """INS-6."""
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n" + textwrap.indent(more, "  "))
    assert (d.code, d.message) == (catalogue.OVERRIDE_STRUCTURE, message)


@pytest.mark.parametrize("change, message", [
    ("actuators: {m: {joint: k}}", "'joint' of an actuator cannot change: an override changes values only"),
    ("joints: {k: {mimic: {joint: k}}}", "'joint' of a mimic cannot change: an override changes values only"),
])
def test_what_an_actuator_or_a_mimic_names_cannot_change(tmp_path, change, message):
    """INS-6."""
    c, [d] = resolved(tmp_path, f"""\
        m@1.0.0:
          links: {{a: {{}}, b: {{}}, c: {{}}}}
          joints:
            j: {{type: continuous, parent: a, child: b}}
            k: {{type: continuous, parent: b, child: c, mimic: {{joint: j}}}}
          actuators: {{m: {{joint: j}}}}
        ext@1.0.0:
          extends: m@1.0.0
          {change}
        """)
    assert (d.code, d.message) == (catalogue.OVERRIDE_STRUCTURE, message)


def test_an_override_names_a_key_of_free_content_as_written(tmp_path):
    """REF-8: the key `"${joint:j}"` is named as written, since the override comes before replacement."""
    c, found = resolved(tmp_path, """\
        s@1.0.0:
          links: {a: {}}
          simulation: {gazebo: {links: {a: {sdf: {"${joint:j}": {p: 1, d: 1}}}}}}
        ext@1.0.0:
          extends: s@1.0.0
          simulation: {gazebo: {links: {a: {sdf: {"${joint:j}": {d: 2}}}}}}
        """)
    assert found == []
    merged = c.node["simulation"]["gazebo"]["links"]["a"]["sdf"]["${joint:j}"]
    assert (merged["p"].value, merged["d"].value) == (1, 2)


def test_a_change_of_structure_shows_where_it_was_written(tmp_path):
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n  joints: {j: {type: prismatic}}\n")
    assert d.location == where(tmp_path, "type: prismatic", "prismatic")
    [also] = d.also
    assert (also.location, also.label) == (where(tmp_path, "j: {type: revolute", "revolute"), "written here")


def test_the_same_structure_written_again_is_no_change(tmp_path):
    c, found = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n  joints: {j: {type: revolute, parent: a}}\n")
    assert found == []


def test_an_added_optional_field_is_checked_once_resolved(tmp_path):
    """INS-7: what it adds is complete; a required field missing is found on the thing resolved."""
    more = "ext@1.0.0:\n  extends: base@1.0.0\n  links: {b: {inertial: {mass: 1}}}\n"
    c, found = resolved(tmp_path, more)
    assert found == []
    [d] = check_required(c.node, COMPONENT)
    assert (d.code, d.message) == (catalogue.FIELD_MISSING, "an inertial needs 'inertia'")
    assert d.entries == (Entry("components", "ext@1.0.0"),)


def test_every_layer_is_checked(tmp_path):
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n  links: {a: {inertial: {mas: 2}}}\n")
    assert d.code is catalogue.FIELD_UNKNOWN and d.entries == (Entry("components", "ext@1.0.0"),)


@pytest.mark.parametrize("params, code, message", [
    ("{lenght: 1}", catalogue.PARAMETER_UNKNOWN, "'lenght' is not a parameter of base@1.0.0"),
    ("{label: 3}", catalogue.PARAMETER_KIND_CHANGED, "parameter 'label' is a text: it cannot become a number"),
    ("{length: [1]}", catalogue.PARAMETER_INVALID_KIND,
     "parameter 'length' is a list: a parameter is a number or a text"),
    ('{length: "${nothing}"}', catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'nothing' in '${nothing}'"),
])
def test_a_change_of_parameter(tmp_path, params, code, message):
    """ASM-7: a change of a parameter is of one that exists, of the same kind; CMP-1: `extends` adds none."""
    c, [d] = resolved(tmp_path, f"ext@1.0.0:\n  extends: base@1.0.0\n  parameters: {params}\n")
    assert (d.code, d.message) == (code, message)
    assert d.location.line == line_of(tmp_path, "parameters: " + params)


def test_an_unknown_parameter_suggests_one(tmp_path):
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.0.0\n  parameters: {lenght: 1}\n")
    assert d.fix.message == "did you mean 'length'?"


def test_a_missing_component_is_an_error(tmp_path):
    """FMT-16."""
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@1.1.0\n  links: {a: {}}\n")
    assert c is None
    assert (d.code, d.message) == (catalogue.ENTRY_NOT_FOUND, "no component base@1.1.0 in the registry")
    assert d.fix.message == "base is at 1.0.0"
    assert d.location == where(tmp_path, "extends: base@1.1.0", "base@1.1.0")


def test_a_missing_component_asked_for(tmp_path):
    c, [d] = component(registry(tmp_path), "nothing@1.0.0")
    assert c is None and (d.code, d.location, d.fix) == (catalogue.ENTRY_NOT_FOUND, None, None)


def test_a_cycle_of_extends_is_an_error(tmp_path):
    """FMT-16."""
    more = "x@1.0.0:\n  extends: y@1.0.0\ny@1.0.0:\n  extends: x@1.0.0\n"
    c, [d] = component(registry(tmp_path, more), "x@1.0.0")
    assert c is None
    assert (d.code, d.message) == (catalogue.ENTRY_CYCLE, "x@1.0.0 extends itself: x@1.0.0, y@1.0.0, x@1.0.0")
    assert d.location == where(tmp_path, "extends: x@1.0.0", "x@1.0.0")


def test_extends_names_an_exact_version(tmp_path):
    """FMT-23."""
    c, [d] = resolved(tmp_path, "ext@1.0.0:\n  extends: base@^1.0.0\n")
    assert c is None and d.code is catalogue.FIELD_INVALID
    assert d.message == "'^1.0.0' is not a version: expected MAJOR.MINOR.PATCH, three numbers without suffix"
    assert d.location == where(tmp_path, "extends: base@^1.0.0", "base@")


def test_number_fields_are_evaluated(tmp_path):
    c, _ = resolved(tmp_path, "", "base@1.0.0")
    node, found = evaluate(c.node, COMPONENT, names(c))
    assert found == []
    assert node["joints"]["j"]["origin"]["xyz"].value == [0, 0, 0.4]
    assert node["joints"]["j"]["origin"]["xyz"].place == c.node["joints"]["j"]["origin"]["xyz"].place
    assert node["simulation"]["gazebo"]["links"]["b"]["sdf"]["y"]["z"].value == 2  # free content: replaced later, by its own rules


@pytest.mark.parametrize("value, code", [
    ("pi", catalogue.NUMBER_INVALID),
    ('"${label}"', catalogue.EXPRESSION_TEXT_IN_COMPUTATION),
    ('"${nothing}"', catalogue.EXPRESSION_UNKNOWN_NAME),
])
def test_a_number_field_in_error(tmp_path, value, code):
    """REF-2, REF-14: placed at the value, in the entry that wrote it; the value is kept as written."""
    more = f"ext@1.0.0:\n  extends: base@1.0.0\n  links: {{a: {{inertial: {{mass: {value}}}}}}}\n"
    c, found = resolved(tmp_path, more)
    assert found == []
    node, [d] = evaluate(c.node, COMPONENT, names(c))
    assert d.code is code and d.entries == (Entry("components", "ext@1.0.0"),)
    assert d.location == where(tmp_path, "mass: " + value, value)


def test_an_element_of_a_list_in_error(tmp_path):
    more = 'ext@1.0.0:\n  extends: base@1.0.0\n  frames: {f: {origin: {rpy: [0, "${x}", 0]}}}\n'
    c, _ = resolved(tmp_path, more)
    node, [d] = evaluate(c.node, COMPONENT, names(c))
    assert d.code is catalogue.EXPRESSION_UNKNOWN_NAME
    assert d.location == where(tmp_path, "rpy:", '"${x}"')
    assert node["frames"]["f"]["origin"]["rpy"].value == [0, "${x}", 0]


@pytest.mark.parametrize("roots", [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")])
def test_the_components_of_the_examples(roots):
    reg = read([ROOT / root for root in roots])
    for ref in reg.entries["components"]:
        c, found = component(reg, ref)
        node, errors = evaluate(c.node, COMPONENT, names(c))
        assert found + errors + check_required(node, COMPONENT) == [], ref
