"""A component checked once resolved (CMP-2, CMP-4 to CMP-8, CMP-12, CMP-13, CMP-14, DIA-3): names, its tree,
limits, axes, inertia, sizes, colors, actuators, its root, values URDF ignores.

Over a single component; the rules of CMP-6 are warnings.
"""
import json
from pathlib import Path

import pytest

from rodl.description.checks import check_component
from rodl.description.components import component, evaluate
from rodl.description.fields import COMPONENT
from rodl.diagnostics import Entry, Location, Severity, catalogue
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]


def names(c):
    """The names every entry of the chain of `c` reads, its final parameters (ASM-6), whatever the place."""
    values = {name: leaf.value for name, leaf in c.parameters.items()}
    return lambda place: values

INERTIAL = {"mass": 1, "inertia": {"ixx": 1, "ixy": 0, "ixz": 0, "iyy": 1, "iyz": 0, "izz": 1}}
LIMIT = {"lower": -1, "upper": 1, "effort": 10, "velocity": 1}


def joint(type_="revolute", parent="a", child="b", **fields):
    return {"type": type_, "parent": parent, "child": child, "axis": [0, 0, 1], "limit": dict(LIMIT), **fields}


def checked(tmp_path, links, joints=None, frames=None, **more):
    """The diagnostics of a component k@1.0.0 with these links, joints and frames, written in flow style, one field
    a line."""
    data = {"links": links, **({"joints": joints} if joints else {}), **({"frames": frames} if frames else {}), **more}
    body = "".join(f"    {k}: {json.dumps(v)}\n" for k, v in data.items())
    (tmp_path / "k.rodl.yaml").write_text("schema: 1\ncomponents:\n  k@1.0.0:\n" + body, encoding="utf-8")
    registry = read([tmp_path])
    c, found = component(registry, "k@1.0.0")
    node, errors = evaluate(c.node, COMPONENT, names(c))
    assert registry.diagnostics + found + errors == []
    return check_component(node)


def where(tmp_path, field, token, nth=1):
    """The location of the `nth` `token` in the line of `field`."""
    lines = (tmp_path / "k.rodl.yaml").read_text().splitlines()
    number, text = next((i, line) for i, line in enumerate(lines, 1) if line.startswith(f"    {field}:"))
    column = -1
    for _ in range(nth):
        column = text.index(token, column + 1)
    return Location(str(tmp_path / "k.rodl.yaml"), number, column + 1)


@pytest.mark.parametrize("roots", [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")])
def test_the_components_of_the_examples_are_valid(roots):
    registry = read([ROOT / root for root in roots])
    for ref in registry.entries["components"]:
        c, _ = component(registry, ref)
        node, _ = evaluate(c.node, COMPONENT, names(c))
        assert check_component(node) == [], ref


# --- Names -----------------------------------------------------------------------------

@pytest.mark.parametrize("joints, frames, more, message, token", [
    ({"j": joint(parent="x")}, None, {}, "joint 'j': parent 'x' is not a link of the component", '"x"'),
    ({"j": joint(child="x")}, None, {}, "joint 'j': child 'x' is not a link of the component", '"x"'),
    ({"j": joint(mimic={"joint": "k"})}, None, {}, "joint 'j': mimic joint 'k' is not a joint of the component",
     '"k"'),
    ({"j": joint()}, {"f": {"parent": "x"}}, {}, "frame 'f': parent 'x' is not a link or a frame of the component",
     '"x"'),
    ({"j": joint()}, None, {"actuators": {"m": {"joint": "k"}}},
     "actuator 'm': joint 'k' is not a joint of the component", '"k"'),
    ({"j": joint()}, None, {"root": "x"}, "root 'x' is not a frame of the component", '"x"'),
])
def test_a_name_names_something_of_the_component(tmp_path, joints, frames, more, message, token):
    [d] = checked(tmp_path, {"a": {}, "b": {}}, joints, frames, **more)
    assert (d.code, d.message) == (catalogue.COMPONENT_UNKNOWN_NAME, message)
    field = next(iter(more)) if more else "frames" if frames else "joints"
    assert d.location == where(tmp_path, field, token)
    assert d.entries == (Entry("components", "k@1.0.0"),)


def test_an_unknown_name_suggests_one(tmp_path):
    [d] = checked(tmp_path, {"a": {}, "base": {}}, {"j": joint(child="bse")})
    assert d.fix.message == "did you mean 'base'?"


def test_a_root_names_a_frame_not_a_link(tmp_path):
    [d] = checked(tmp_path, {"a": {}, "b": {}}, {"j": joint()}, root="a")
    assert d.message == "root 'a' is not a frame of the component"


def test_a_frame_cannot_have_the_name_of_a_link(tmp_path):
    """CMP-2: links and frames share one namespace."""
    [d] = checked(tmp_path, {"a": {}, "b": {}}, {"j": joint()}, {"b": {"parent": "a"}})
    assert (d.code, d.message) == (catalogue.COMPONENT_NAME_TAKEN, "frame 'b' has the name of a link")
    assert d.location == where(tmp_path, "frames", '"b"')


# --- Tree (CMP-1, CMP-4, CMP-12) ----------------------------------------------------------

def test_links_hold_at_least_one_link(tmp_path):
    """CMP-1: reported on its own, not as a loop."""
    [d] = checked(tmp_path, {})
    assert (d.code, d.message) == (catalogue.FIELD_INVALID, "'links' holds at least one link")
    assert d.location == where(tmp_path, "links", "links")


def test_a_joint_is_between_two_links(tmp_path):
    """CMP-12: a frame is not the end of a joint."""
    [d] = checked(tmp_path, {"a": {}, "b": {}}, {"j": joint(parent="f")}, {"f": {"parent": "a"}})
    assert (d.code, d.message) == (catalogue.COMPONENT_UNKNOWN_NAME,
                                   "joint 'j': parent 'f' is not a link of the component")
    assert d.location == where(tmp_path, "joints", '"f"')


def test_several_links_without_parent(tmp_path):
    [d] = checked(tmp_path, {"a": {}, "b": {}, "c": {}}, {"j": joint()})
    assert d.code is catalogue.COMPONENT_NOT_A_TREE
    assert d.message == "the component has 2 links without parent (a, c): one is needed"
    assert d.location == where(tmp_path, "links", '"c"')


def test_a_link_with_two_parents(tmp_path):
    [d] = checked(tmp_path, {"a": {}, "b": {}, "c": {}},
                  {"j": joint(), "k": joint(parent="c", child="b"), "l": joint(child="c")})
    assert (d.code, d.message) == (catalogue.COMPONENT_NOT_A_TREE, "link 'b' is the child of several joints: j, k")
    assert d.location == where(tmp_path, "joints", '"b"', 2)


def test_a_loop(tmp_path):
    found = checked(tmp_path, {"a": {}, "b": {}, "c": {}},
                    {"j": joint(), "k": joint(parent="b", child="c"), "l": joint(parent="c", child="b")})
    assert catalogue.COMPONENT_NOT_A_TREE in [d.code for d in found]


def test_a_loop_away_from_the_top(tmp_path):
    [d] = checked(tmp_path, {"a": {}, "b": {}, "c": {}},
                  {"k": joint(parent="b", child="c"), "l": joint(parent="c", child="b")})
    assert d.message == "links b, c are not joined to the link without parent 'a': their joints form a loop"


def test_a_cycle_of_frames(tmp_path):
    [d] = checked(tmp_path, {"a": {}}, None, {"f": {"parent": "g"}, "g": {"parent": "f"}})
    assert (d.code, d.message) == (catalogue.COMPONENT_NOT_A_TREE, "frames f, g form a cycle")


# --- Root (CMP-13) -------------------------------------------------------------------------

def test_a_root_rigid_to_the_top(tmp_path):
    frames = {"mount": {"parent": "b", "origin": {"xyz": [0, 0, 1]}}}
    assert checked(tmp_path, {"a": {}, "b": {}}, {"j": {"type": "fixed", "parent": "a", "child": "b"}}, frames,
                   root="mount") == []


def test_a_root_below_a_moving_joint(tmp_path):
    [d] = checked(tmp_path, {"a": {}, "b": {}}, {"j": joint()}, {"tcp": {"parent": "b"}}, root="tcp")
    assert (d.code, d.message) == (catalogue.COMPONENT_INVALID_ROOT,
                                   "root 'tcp' is not rigid to 'a', the link without parent: joint 'j' moves")
    assert d.location == where(tmp_path, "root", '"tcp"')


# --- Inertia (CMP-6, CMP-14) ---------------------------------------------------------------

@pytest.mark.parametrize("inertial, message", [
    ({**INERTIAL, "mass": 0}, "link 'a': mass 0 is not positive"),
    ({**INERTIAL, "inertia": {**INERTIAL["inertia"], "iyy": -1}}, "link 'a': the inertia tensor is not positive definite"),
    ({**INERTIAL, "inertia": {**INERTIAL["inertia"], "ixy": 2}}, "link 'a': the inertia tensor is not positive definite"),
    ({**INERTIAL, "inertia": {**INERTIAL["inertia"], "izz": 3}},
     "link 'a': the principal moments (3, 1, 1) break the triangle inequality: no rigid body has them"),
])
def test_inertia_must_be_physically_valid(tmp_path, inertial, message):
    """A warning: vendors break these rules and ROS does not read them."""
    [d] = checked(tmp_path, {"a": {"inertial": inertial}})
    assert (d.code, d.message, d.severity) == (catalogue.LINK_INVALID_INERTIA, message, Severity.WARNING)


def test_a_rotated_valid_inertia_is_accepted(tmp_path):
    inertial = {"mass": 1, "inertia": {"ixx": 2, "ixy": 0.5, "ixz": 0.1, "iyy": 2, "iyz": 0.2, "izz": 3}}
    assert checked(tmp_path, {"a": {"inertial": inertial}}) == []


def test_inertial_is_optional(tmp_path):
    assert checked(tmp_path, {"a": {}}) == []


# --- Joints (CMP-5) --------------------------------------------------------------------------

@pytest.mark.parametrize("fields, message", [
    ({"limit": None}, "joint 'j' (revolute) needs a limit"),
    ({"limit": {"lower": -1, "upper": 1, "effort": 10}}, "joint 'j' (revolute): the limit lacks velocity"),
    ({"limit": {**LIMIT, "lower": 2}}, "joint 'j': lower 2 is above upper 1"),
    ({"limit": {**LIMIT, "effort": -1}}, "joint 'j': effort -1 is negative"),
    ({"limit": {**LIMIT, "velocity": -1}}, "joint 'j': velocity -1 is negative"),
    ({"type": "prismatic", "limit": None}, "joint 'j' (prismatic) needs a limit"),
    ({"type": "prismatic", "limit": {"lower": -1, "effort": 10, "velocity": 1}},
     "joint 'j' (prismatic): the limit lacks upper"),
])
def test_revolute_and_prismatic_joints_need_a_complete_limit(tmp_path, fields, message):
    j = {k: v for k, v in {**joint(), **fields}.items() if v is not None}
    [d] = checked(tmp_path, {"a": {}, "b": {}}, {"j": j})
    assert (d.code, d.message) == (catalogue.JOINT_INVALID_LIMIT, message)


def test_a_continuous_joint_needs_no_limit(tmp_path):
    j = {k: v for k, v in joint("continuous").items() if k != "limit"}
    assert checked(tmp_path, {"a": {}, "b": {}}, {"j": j}) == []


def test_any_limit_needs_an_effort_and_a_velocity(tmp_path):
    j = {**joint("continuous"), "limit": {"effort": 10}}
    [d] = checked(tmp_path, {"a": {}, "b": {}}, {"j": j})
    assert (d.code, d.message) == (catalogue.JOINT_INVALID_LIMIT, "joint 'j' (continuous): the limit lacks velocity")


@pytest.mark.parametrize("type_", ["revolute", "continuous", "prismatic"])
def test_a_moving_joint_needs_an_axis(tmp_path, type_):
    found = checked(tmp_path, {"a": {}, "b": {}}, {"j": joint(type_, axis=[0, 0, 0])})
    [d] = [d for d in found if d.code is catalogue.JOINT_INVALID_AXIS]
    assert (d.code, d.message) == (catalogue.JOINT_INVALID_AXIS, f"joint 'j' ({type_}): the axis is zero")


# --- Values URDF ignores (CMP-8, DIA-3) --------------------------------------------------------

def test_lower_and_upper_of_a_continuous_joint_are_ignored(tmp_path):
    found = checked(tmp_path, {"a": {}, "b": {}}, {"j": joint("continuous")})
    assert [(d.code, d.severity, d.message) for d in found] == [
        (catalogue.JOINT_IGNORED_VALUE, Severity.WARNING, "joint 'j' (continuous): 'lower' is ignored and not written"),
        (catalogue.JOINT_IGNORED_VALUE, Severity.WARNING, "joint 'j' (continuous): 'upper' is ignored and not written"),
    ]


def test_the_motion_of_a_fixed_joint_is_ignored(tmp_path):
    j = joint("fixed", dynamics={"damping": 1}, mimic={"joint": "j"})
    found = checked(tmp_path, {"a": {}, "b": {}}, {"j": j})
    assert [d.message for d in found] == [f"joint 'j' (fixed): '{k}' is ignored and not written"
                                          for k in ("axis", "limit", "dynamics", "mimic")]
    assert found[0].location == where(tmp_path, "joints", '"axis"')


# --- Shapes (CMP-2, CMP-6) -------------------------------------------------------------------

@pytest.mark.parametrize("geometry", [{"box": {"size": [1, 0, 1]}}, {"sphere": {"radius": -1}},
                                      {"cylinder": {"radius": 1, "length": 0}}])
def test_sizes_must_be_positive(tmp_path, geometry):
    [d] = checked(tmp_path, {"a": {"collisions": {"c": {"geometry": geometry}}}})
    assert (d.code, d.severity) == (catalogue.SHAPE_INVALID_SIZE, Severity.WARNING)
    assert d.message == "link 'a', shape 'c': every size of a shape is positive"


def test_a_color_is_in_0_1(tmp_path):
    shape = {"geometry": {"sphere": {"radius": 1}}, "material": {"color": [1, 0.5, 2, 1]}}
    [d] = checked(tmp_path, {"a": {"visuals": {"v": shape}}})
    assert (d.code, d.message) == (catalogue.SHAPE_INVALID_COLOR,
                                   "link 'a', shape 'v': each number of a color is in [0, 1]: found 2")


# --- Actuators (CMP-7) -------------------------------------------------------------------------

@pytest.mark.parametrize("actuators, message", [
    ({"m": {"joint": "j", "reduction": 0}}, "actuator 'm': the reduction is zero"),
    ({"m": {"joint": "f"}}, "actuator 'm' drives joint 'f', which is fixed"),
    ({"m": {"joint": "j"}, "n": {"joint": "j"}}, "joint 'j' is driven by actuators m, n: one at most"),
])
def test_actuators(tmp_path, actuators, message):
    joints = {"j": joint(), "f": {"type": "fixed", "parent": "b", "child": "c"}}
    [d] = checked(tmp_path, {"a": {}, "b": {}, "c": {}}, joints, actuators=actuators)
    assert (d.code, d.message) == (catalogue.ACTUATOR_INVALID, message)
