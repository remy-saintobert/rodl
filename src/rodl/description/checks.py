"""A component checked once resolved and evaluated (CMP-2, CMP-4 to CMP-8, CMP-12 to CMP-14, GZ-4, DIA-3).

Over one component: names, its tree, limits and axes, inertia,
sizes, actuators; with the root (CMP-13), cycles of frames (CMP-12), colors (CMP-2) and the values URDF ignores
(CMP-8). A value that is not a number here was reported when evaluated, and is skipped.
"""
from __future__ import annotations

import difflib
import math
from collections.abc import Iterable
from typing import Any

from ..diagnostics import Code, Diagnostic, Fix, catalogue
from .nodes import Leaf, Map, Node

LIMITED = ("revolute", "prismatic")
MOVING = ("revolute", "continuous", "prismatic")
IGNORED = {"continuous": ("limit", ("lower", "upper")), "fixed": (None, ("axis", "limit", "dynamics", "mimic"))}


def check_component(node: Map) -> list[Diagnostic]:
    """Every problem of the component `node`, resolved and evaluated."""
    found: list[Diagnostic] = []

    def report(code: Code, message: str, at: Node, *, key: bool = False, fix: str | None = None) -> None:
        found.append(Diagnostic(code, message, location=at.place.location(key or None),
                                entries=(at.place.entry.entry,), fix=Fix(fix) if fix else None))

    links, joints, frames, actuators = (_items(node, k) for k in ("links", "joints", "frames", "actuators"))

    def named(at: Node | None, kinds: Iterable[dict], what: str, owner: str, role: str) -> str | None:
        """The name `at` holds when it names one of `kinds`; else None, reported unless not a text."""
        if not isinstance(at, Leaf) or not isinstance(at.value, str):
            return None
        known = [name for kind in kinds for name in kind]
        if at.value in known:
            return at.value
        close = difflib.get_close_matches(at.value, known, n=1)
        report(catalogue.COMPONENT_UNKNOWN_NAME, f"{owner}{role} '{at.value}' is not {what} of the component", at,
               fix=f"did you mean '{close[0]}'?" if close else None)
        return None

    # Names (CMP-2, CMP-12, CMP-13)
    ends: dict[str, tuple[str, str]] = {}
    for name, joint in joints.items():
        parent = named(joint.get("parent"), [links], "a link", f"joint '{name}': ", "parent")
        child = named(joint.get("child"), [links], "a link", f"joint '{name}': ", "child")
        if parent and child:
            ends[name] = (parent, child)
        mimic = joint.get("mimic")
        if isinstance(mimic, Map):
            named(mimic.get("joint"), [joints], "a joint", f"joint '{name}': ", "mimic joint")
    up: dict[str, str] = {}
    for name, frame in frames.items():
        if name in links:
            report(catalogue.COMPONENT_NAME_TAKEN, f"frame '{name}' has the name of a link", frame, key=True)
        parent = named(frame.get("parent"), [links, frames], "a link or a frame", f"frame '{name}': ", "parent")
        if parent:
            up[name] = parent
    driven: dict[str, list[str]] = {}
    for name, actuator in actuators.items():
        target = named(actuator.get("joint"), [joints], "a joint", f"actuator '{name}': ", "joint")
        if target:
            driven.setdefault(target, []).append(name)
    root = named(node.get("root"), [frames], "a frame", "", "root")

    # Tree (CMP-4, CMP-12)
    parents: dict[str, list[str]] = {}
    for name, (_, child) in ends.items():
        parents.setdefault(child, []).append(name)
    for link, names in parents.items():
        if len(names) > 1:
            report(catalogue.COMPONENT_NOT_A_TREE,
                   f"link '{link}' is the child of several joints: {', '.join(names)}", joints[names[1]]["child"])
    tops = [link for link in links if link not in parents]
    known = bool(links) and len(ends) == len(joints)  # else a joint names what is not a link: reported above
    tree = known and len(tops) == 1
    written = node.get("links")
    if isinstance(written, Map) and not written.items:
        report(catalogue.FIELD_INVALID, "'links' holds at least one link", written)
    elif known and not tops:
        report(catalogue.COMPONENT_NOT_A_TREE, "the component has no link without parent: its joints form a loop",
               node["links"] if "links" in node else node)
    elif known and len(tops) > 1:
        report(catalogue.COMPONENT_NOT_A_TREE,
               f"the component has {len(tops)} links without parent ({', '.join(tops)}): one is needed",
               links[tops[1]], key=True)
    elif known:
        below: dict[str, list[str]] = {}
        for parent, child in ends.values():
            below.setdefault(parent, []).append(child)
        reached, todo = set(), [tops[0]]
        while todo:
            link = todo.pop()
            if link not in reached:
                reached.add(link)
                todo += below.get(link, [])
        loose = [link for link in links if link not in reached]
        if loose:
            tree = False
            report(catalogue.COMPONENT_NOT_A_TREE,
                   f"links {', '.join(loose)} are not joined to the link without parent '{tops[0]}': "
                   "their joints form a loop", links[loose[0]], key=True)
    cycles = set()
    for name in frames:
        seen, at = [], name
        while at in up and at not in seen:
            seen.append(at)
            at = up[at]
        if at in seen:
            cycles.add(tuple(sorted(seen[seen.index(at):])))
    for cycle in sorted(cycles):
        report(catalogue.COMPONENT_NOT_A_TREE, f"frames {', '.join(cycle)} form a cycle", frames[cycle[0]]["parent"])

    # Root (CMP-13)
    if root and tree and not cycles:
        link = root
        while link in up:
            link = up[link]
        child_of = {child: name for name, (_, child) in ends.items()}
        while link in child_of:
            name = child_of[link]
            if _text(joints[name], "type") != "fixed":
                report(catalogue.COMPONENT_INVALID_ROOT,
                       f"root '{root}' is not rigid to '{tops[0]}', the link without parent: joint '{name}' moves",
                       node["root"])
                break
            link = ends[name][0]

    # Joints (CMP-5, CMP-8)
    for name, joint in joints.items():
        kind = _text(joint, "type")
        limit = joint.get("limit")
        if not isinstance(limit, Map):
            if kind in LIMITED and limit is None:
                report(catalogue.JOINT_INVALID_LIMIT, f"joint '{name}' ({kind}) needs a limit", joint["type"])
        else:
            needed = ("lower", "upper", "effort", "velocity") if kind in LIMITED else ("effort", "velocity")
            missing = [k for k in needed if k not in limit]
            if missing:
                report(catalogue.JOINT_INVALID_LIMIT, f"joint '{name}' ({kind}): the limit lacks {', '.join(missing)}",
                       limit)
            lower, upper = _number(limit.get("lower")), _number(limit.get("upper"))
            if kind in LIMITED and lower is not None and upper is not None and lower > upper:
                report(catalogue.JOINT_INVALID_LIMIT, f"joint '{name}': lower {lower:g} is above upper {upper:g}",
                       limit["lower"])
            for k in ("effort", "velocity"):
                value = _number(limit.get(k))
                if value is not None and value < 0:
                    report(catalogue.JOINT_INVALID_LIMIT, f"joint '{name}': {k} {value:g} is negative", limit[k])
        axis = joint.get("axis")
        if kind in MOVING and isinstance(axis, Leaf) and _numbers(axis) == [0, 0, 0]:
            report(catalogue.JOINT_INVALID_AXIS, f"joint '{name}' ({kind}): the axis is zero", axis)
        if kind in IGNORED:
            inside, fields = IGNORED[kind]
            holder = joint.get(inside) if inside else joint
            for k in fields:
                if isinstance(holder, Map) and k in holder:
                    report(catalogue.JOINT_IGNORED_VALUE, f"joint '{name}' ({kind}): '{k}' is ignored and not written",
                           holder[k], key=True)

    # Actuators (CMP-7)
    for name, actuator in actuators.items():
        if _number(actuator.get("reduction")) == 0:
            report(catalogue.ACTUATOR_INVALID, f"actuator '{name}': the reduction is zero", actuator["reduction"])
    for target, names in driven.items():
        if _text(joints[target], "type") == "fixed":
            for name in names:
                report(catalogue.ACTUATOR_INVALID, f"actuator '{name}' drives joint '{target}', which is fixed",
                       actuators[name]["joint"])
        if len(names) > 1:
            report(catalogue.ACTUATOR_INVALID,
                   f"joint '{target}' is driven by actuators {', '.join(names)}: one at most",
                   actuators[names[1]]["joint"])

    # Simulation (GZ-4)
    simulation = node.get("simulation")
    body = simulation.get("gazebo") if isinstance(simulation, Map) else None
    if isinstance(body, Map):
        for kind, known in (("links", links), ("joints", joints)):
            for name, item in _items(body, kind).items():
                if name not in known:
                    close = difflib.get_close_matches(name, list(known), n=1)
                    report(catalogue.COMPONENT_UNKNOWN_NAME, f"simulation of {kind[:-1]} '{name}': '{name}' is not "
                           f"a {kind[:-1]} of the component", item, key=True,
                           fix=f"did you mean '{close[0]}'?" if close else None)
        for kind in ("collisions", "visuals"):
            for name, item in _items(body, kind).items():
                link, _, shape = name.partition("/")
                if link not in links:
                    report(catalogue.COMPONENT_UNKNOWN_NAME, f"simulation of shape '{name}': '{link}' is not a link "
                           "of the component", item, key=True)
                elif shape not in _items(links[link], kind):
                    report(catalogue.COMPONENT_UNKNOWN_NAME, f"simulation of shape '{name}': '{shape}' is not a "
                           f"{kind[:-1]} of link '{link}'", item, key=True)

    # Links (CMP-2, CMP-6)
    for name, link in links.items():
        inertial = link.get("inertial")
        if isinstance(inertial, Map):
            _inertia(name, inertial, report)
        for field in ("visuals", "collisions"):
            for shape_name, shape in _items(link, field).items():
                _shape(f"link '{name}', shape '{shape_name}'", shape, report)
    return found


def _inertia(link: str, inertial: Map, report) -> None:
    mass = _number(inertial.get("mass"))
    if mass is not None and mass <= 0:
        report(catalogue.LINK_INVALID_INERTIA, f"link '{link}': mass {mass:g} is not positive", inertial["mass"])
    tensor = inertial.get("inertia")
    if not isinstance(tensor, Map):
        return
    values = [_number(tensor.get(k)) for k in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")]
    if None in values:
        return
    xx, xy, xz, yy, yz, zz = values
    det = xx * (yy * zz - yz ** 2) - xy * (xy * zz - yz * xz) + xz * (xy * yz - yy * xz)
    if not (xx > 0 and xx * yy - xy ** 2 > 0 and det > 0):
        report(catalogue.LINK_INVALID_INERTIA, f"link '{link}': the inertia tensor is not positive definite", tensor)
        return
    moments = _eigenvalues(xx, xy, xz, yy, yz, zz)
    tolerance = 1e-9 * max(moments)
    if any(moments[k] > moments[(k + 1) % 3] + moments[(k + 2) % 3] + tolerance for k in range(3)):
        report(catalogue.LINK_INVALID_INERTIA,
               f"link '{link}': the principal moments ({', '.join(f'{m:.6g}' for m in moments)}) "
               "break the triangle inequality: no rigid body has them", tensor)


def _eigenvalues(xx: float, xy: float, xz: float, yy: float, yz: float, zz: float) -> tuple[float, float, float]:
    """Eigenvalues of a symmetric 3×3 matrix, largest first, by the trigonometric method."""
    off = xy ** 2 + xz ** 2 + yz ** 2
    if off == 0:
        return tuple(sorted((xx, yy, zz), reverse=True))
    q = (xx + yy + zz) / 3
    p = math.sqrt(((xx - q) ** 2 + (yy - q) ** 2 + (zz - q) ** 2 + 2 * off) / 6)
    b = [[(xx - q) / p, xy / p, xz / p], [xy / p, (yy - q) / p, yz / p], [xz / p, yz / p, (zz - q) / p]]
    r = (b[0][0] * (b[1][1] * b[2][2] - b[1][2] * b[2][1]) - b[0][1] * (b[1][0] * b[2][2] - b[1][2] * b[2][0])
         + b[0][2] * (b[1][0] * b[2][1] - b[1][1] * b[2][0])) / 2
    phi = math.acos(max(-1.0, min(1.0, r))) / 3
    first = q + 2 * p * math.cos(phi)
    third = q + 2 * p * math.cos(phi + 2 * math.pi / 3)
    return first, 3 * q - first - third, third


def _shape(what: str, shape: Node, report) -> None:
    geometry = shape.get("geometry") if isinstance(shape, Map) else None
    if isinstance(geometry, Map):
        sizes = []
        for kind, fields in (("box", ()), ("cylinder", ("radius", "length")), ("sphere", ("radius",))):
            body = geometry.get(kind)
            if isinstance(body, Map):
                sizes += _numbers(body.get("size")) if kind == "box" else [_number(body.get(k)) for k in fields]
        if any(size is not None and size <= 0 for size in sizes):
            report(catalogue.SHAPE_INVALID_SIZE, f"{what}: every size of a shape is positive", geometry)
    material = shape.get("material") if isinstance(shape, Map) else None
    color = material.get("color") if isinstance(material, Map) else None
    outside = [c for c in _numbers(color) if c is not None and not 0 <= c <= 1]
    if outside:
        report(catalogue.SHAPE_INVALID_COLOR, f"{what}: each number of a color is in [0, 1]: found {outside[0]:g}",
               color)


def _items(node: Node, field: str) -> dict[str, Map]:
    """The named things of `field` in `node`: the maps whose names are texts (`check` reports the others)."""
    value = node.get(field) if isinstance(node, Map) else None
    return {k: v for k, v in value.items.items() if isinstance(k, str) and isinstance(v, Map)} \
        if isinstance(value, Map) else {}


def _text(node: Map, field: str) -> str | None:
    value = node.get(field)
    return value.value if isinstance(value, Leaf) and isinstance(value.value, str) else None


def _number(node: Node | None) -> float | None:
    if isinstance(node, Leaf) and type(node.value) in (int, float):
        return node.value
    return None


def _numbers(node: Node | None) -> list[Any]:
    """The numbers of a list; None for an element that is not one."""
    if isinstance(node, Leaf) and isinstance(node.value, list):
        return [x if type(x) in (int, float) else None for x in node.value]
    return []
