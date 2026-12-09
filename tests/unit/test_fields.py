"""The fields of a component and of the things it holds (CMP-1, CMP-2, CMP-3): a field not named is an error (FMT-6),
a required field missing, a field of another kind; names of links, joints, frames, shapes, actuators (FMT-18); every
value keeps where it was written (RES-1)."""
import textwrap

import pytest

from rodl.description.fields import COMPONENT, check, check_required
from rodl.description.nodes import Leaf, Map, wrap
from rodl.diagnostics import Entry, Location, catalogue
from rodl.registry import read

ENTRY = Entry("components", "k@1.0.0")


def component(tmp_path, body):
    """The component `k@1.0.0` written as `body` (YAML below its key), wrapped."""
    text = "schema: 1\ncomponents:\n  k@1.0.0:\n" + textwrap.indent(textwrap.dedent(body), "    ")
    (tmp_path / "k.rodl.yaml").write_text(text, encoding="utf-8")
    registry = read([tmp_path])
    assert registry.diagnostics == []
    return wrap(registry.entries["components"]["k@1.0.0"])


def at(tmp_path, line, column):
    return Location(str(tmp_path / "k.rodl.yaml"), line, column)


ARM = """\
parameters: {length: 0.4}
links:
  base: {inertial: {mass: 1, inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}
  tip:
    visuals: {body: {geometry: {box: {size: [0.1, 0.1, "${length}"]}}, material: {color: [1, 0, 0, 1]}}}
    collisions: {body: {origin: {xyz: [0, 0, 0.1]}, geometry: {mesh: {file: tip.stl, scale: [1, 1, 1]}}}}
joints:
  j: {type: revolute, parent: base, child: tip, axis: [0, 0, 1], limit: {lower: -1, upper: 1, effort: 1, velocity: 1},
      dynamics: {damping: 0.1}, mimic: {joint: j, multiplier: 2}}
frames:
  tcp: {parent: tip, origin: {xyz: [0, 0, 0.2], rpy: ["${pi/2}", 0, 0]}}
actuators:
  m: {joint: j, reduction: 2, command: [position], state: [position, velocity]}
root: tcp
simulation: {gazebo: {links: {tip: {sdf: {anything: [1, {b: 2}]}}}, collisions: {tip/body: {sdf: {}}}}}
"""


def test_a_whole_component_is_accepted(tmp_path):
    node = component(tmp_path, ARM)
    assert check(node, COMPONENT) == []
    assert check_required(node, COMPONENT) == []


def test_every_value_keeps_where_it_was_written(tmp_path):
    node = component(tmp_path, ARM)
    assert isinstance(node, Map) and node.place.entry.entry == ENTRY
    mass = node["links"]["base"]["inertial"]["mass"]
    assert isinstance(mass, Leaf) and mass.value == 1
    assert mass.place.path == ("components", "k@1.0.0", "links", "base", "inertial", "mass")
    assert mass.place.location() == at(tmp_path, 6, 31)
    assert node["links"]["base"].place.location() == at(tmp_path, 6, 7)  # a map: at its key
    size = node["links"]["tip"]["visuals"]["body"]["geometry"]["box"]["size"]
    assert size.value == [0.1, 0.1, "${length}"]  # a list is one value, replaced whole (INS-4)


def test_values_are_plain(tmp_path):
    """A value is a Python int, float, text or list, as an expression gives them: `type(x) is float` holds."""
    node = component(tmp_path, 'links: {l: {inertial: {mass: 0.5, origin: {xyz: [1, 2.5, "a"]}}}}\n')
    inertial = node["links"]["l"]["inertial"]
    assert type(inertial["mass"].value) is float
    assert type(inertial["origin"]["xyz"].value) is list
    assert [type(x) for x in inertial["origin"]["xyz"].value] == [int, float, str]


@pytest.mark.parametrize("body, line, column, message, fix", [
    ("links: {l: {inertia: {}}}\n", 4, 17, "'inertia' is not a field of a link", "did you mean 'inertial'?"),
    ("links: {l: {}}\nmass: 1\n", 5, 5, "'mass' is not a field of a component",
     "a component has description, extends, parameters, links, joints, frames, actuators, root, simulation"),
    ("links: {l: {visuals: {v: {geometry: {box: {size: [1, 1, 1]}}, colour: {}}}}}\n", 4, 67,
     "'colour' is not a field of a shape", "a shape has origin, geometry, material"),
    ("links: {l: {}}\njoints: {j: {type: fixed, parent: l, child: l, orign: {}}}\n", 5, 52,
     "'orign' is not a field of a joint", "did you mean 'origin'?"),
    ("links: {l: {collisions: {c: {geometry: {sphere: {radius: 1}}, material: {color: [1, 1, 1, 1]}}}}}\n", 4, 67, "'material' is not a field of a shape",
     "a shape has origin, geometry"),
])
def test_a_field_not_named_is_an_error(tmp_path, body, line, column, message, fix):
    [d] = check(component(tmp_path, body), COMPONENT)
    assert (d.code, d.message, d.fix.message) == (catalogue.FIELD_UNKNOWN, message, fix)
    assert d.location == at(tmp_path, line, column)
    assert d.entries == (ENTRY,)


@pytest.mark.parametrize("body, message", [
    ("links: 3\n", "'links' is a map: found a number"),
    ("links: {l: {}}\nroot: [a]\n", "'root' is a name: found a list"),
    ("links: {l: {}}\ndescription: 3\n", "'description' is a text: found a number"),
    ("links: {l: {}}\nparameters: 3\n", "'parameters' is a map: found a number"),
    ("links: {l: {}}\nsimulation: [gazebo]\n", "'simulation' is a map: found a list"),
    ("links: {l: {}}\nframes: {f: {parent: l, origin: {xyz: [0, 0]}}}\n", "'xyz' is a list of 3 numbers: found 2"),
    ("links: {l: {}}\nframes: {f: {parent: l, origin: {rpy: 0}}}\n", "'rpy' is a list of 3 numbers: found a number"),
    ("links: {l: {}}\njoints: {j: {type: hinge, parent: l, child: l}}\n",
     "'type' is one of revolute, continuous, prismatic, fixed, floating, planar: found 'hinge'"),
    ("links: {l: {}}\nactuators: {m: {joint: j, command: [torque]}}\n",
     "'command' is a list of position, velocity, acceleration, effort: found 'torque'"),
    ("links: {l: {visuals: {v: {geometry: {box: {size: [1, 1, 1]}, sphere: {radius: 1}}}}}}\n",
     "a geometry is exactly one of box, cylinder, sphere, mesh: found 2"),
    ("links: {l: {visuals: {v: {geometry: {}}}}}\n",
     "a geometry is exactly one of box, cylinder, sphere, mesh: found 0"),
    ("links: {l: {visuals: {v: {geometry: {mesh: {file: 3}}}}}}\n", "'file' is a text: found a number"),
    ("links: {l: {visuals: {v: {geometry: {box: {size: [1, 1, 1]}}, material: {color: [1, 0, 0]}}}}}\n",
     "'color' is a list of 4 numbers: found 3"),
])
def test_a_field_of_another_kind_is_an_error(tmp_path, body, message):
    [d] = check(component(tmp_path, body), COMPONENT)
    assert (d.code, d.message) == (catalogue.FIELD_INVALID, message)


def test_the_kind_is_placed_at_the_value(tmp_path):
    [d] = check(component(tmp_path, "links: {l: {}}\nframes: {f: {parent: l, origin: {xyz: [0, 0]}}}\n"), COMPONENT)
    assert d.location == at(tmp_path, 5, 43)


@pytest.mark.parametrize("field", ["links", "joints", "frames", "actuators"])
def test_names_of_things(tmp_path, field):
    """FMT-18: a link, joint, frame, shape or actuator is named."""
    body = "links: {l: {}}\n" if field != "links" else ""
    [d] = check(component(tmp_path, body + f"{field}: {{1a: {{}}}}\n"), COMPONENT)
    assert d.code is catalogue.NAME_INVALID
    assert d.message == "'1a' is not a name: a name starts with a letter, then letters, digits, '_' or '-'"


def test_a_shape_is_named(tmp_path):
    [d] = check(component(tmp_path, "links: {l: {collisions: {_c: {geometry: {sphere: {radius: 1}}}}}}\n"), COMPONENT)
    assert (d.code, d.location) == (catalogue.NAME_INVALID, at(tmp_path, 4, 30))


def test_free_content_takes_anything(tmp_path):
    body = "links: {l: {}}\nparameters: {a: 1, b: x}\nsimulation: {gazebo: {links: {l: {sdf: {x: {y: [1, {z: true}]}}}}}}\n"
    assert check(component(tmp_path, body), COMPONENT) == []


def test_every_error_is_found(tmp_path):
    body = "links: {l: {mas: 1}}\njoints: {j: {type: hinge, parent: l, child: l}}\nnope: 1\n"
    assert [d.code for d in check(component(tmp_path, body), COMPONENT)] == [
        catalogue.FIELD_UNKNOWN, catalogue.FIELD_INVALID, catalogue.FIELD_UNKNOWN]


@pytest.mark.parametrize("body, line, column, message", [
    ("description: x\n", 3, 3, "a component needs 'links'"),
    ("links: {l: {inertial: {mass: 1}}}\n", 4, 17, "an inertial needs 'inertia'"),
    ("links: {l: {inertial: {inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}}\n", 4, 17,
     "an inertial needs 'mass'"),
    ("links: {l: {inertial: {mass: 1, inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0}}}}\n", 4, 37,
     "an inertia needs 'izz'"),
    ("links: {l: {}}\njoints: {j: {type: fixed, child: l}}\n", 5, 14, "a joint needs 'parent'"),
    ("links: {l: {}}\nframes: {f: {origin: {}}}\n", 5, 14, "a frame needs 'parent'"),
    ("links: {l: {visuals: {v: {origin: {}}}}}\n", 4, 27, "a shape needs 'geometry'"),
    ("links: {l: {visuals: {v: {geometry: {cylinder: {radius: 1}}}}}}\n", 4, 42, "a cylinder needs 'length'"),
    ("links: {l: {visuals: {v: {geometry: {mesh: {scale: [1, 1, 1]}}}}}}\n", 4, 42, "a mesh needs 'file'"),
    ("links: {l: {visuals: {v: {geometry: {box: {size: [1, 1, 1]}}, material: {}}}}}\n", 4, 67,
     "a material needs 'color'"),
    ("links: {l: {}}\njoints: {j: {type: fixed, parent: l, child: l, mimic: {offset: 1}}}\n", 5, 52,
     "a mimic needs 'joint'"),
    ("links: {l: {}}\nactuators: {m: {reduction: 2}}\n", 5, 17, "an actuator needs 'joint'"),
])
def test_a_required_field_missing(tmp_path, body, line, column, message):
    """Checked on the thing as resolved: an override writes only what it changes (CMP-2)."""
    [d] = check_required(component(tmp_path, body), COMPONENT)
    assert (d.code, d.message, d.location) == (catalogue.FIELD_MISSING, message, at(tmp_path, line, column))


def test_a_component_is_a_map(tmp_path):
    [d] = check(component(tmp_path, "3\n"), COMPONENT)
    assert (d.code, d.message, d.location) == (catalogue.FIELD_INVALID, "a component is a map: found a number",
                                               at(tmp_path, 4, 5))
