"""The fields of a component and of the things it holds (CMP-1, CMP-2, CMP-3, FMT-6, FMT-18, GZ-4).

One table per thing says its fields and which are required. `check` reads one layer as written (a component, an
override): fields that are not named, values of another kind, names. `check_required` reads the thing as resolved:
an override writes only what it changes (CMP-2). Number fields are only told from other kinds here; their value is
evaluated with the names of the entry that wrote it (REF-2, REF-5).
"""
from __future__ import annotations

import dataclasses
import difflib
from typing import Any

from ..diagnostics import Diagnostic, Fix, catalogue
from ..registry.documents import kind_of
from ..versions import is_name
from .nodes import Leaf, Map, Node


class Kind:
    """What a field holds."""


@dataclasses.dataclass(frozen=True)
class Thing(Kind):
    """A map of fields. `label` names it with its article (`a link`); `one_of`: exactly one of these fields;
    `some`: at least one; `structure`: the fields an override does not change (INS-6)."""
    label: str
    fields: dict[str, Kind]
    required: tuple[str, ...] = ()
    one_of: bool = False
    structure: tuple[str, ...] = ()
    some: bool = False


@dataclasses.dataclass(frozen=True)
class Named(Kind):
    """A map of named things (FMT-18). `keys`: what a key is: a name, a mount path (`base/arm`), a shape
    (`<link>/<shape>`), or any text (a name a driver imposes, DRV-6). `adds`: the merge may add one
    (INS-7, simulation and frames of assembly mounts)."""
    thing: Thing
    keys: str = "name"
    adds: bool = False


@dataclasses.dataclass(frozen=True)
class Scalar(Kind):
    """A number field (a number or a text holding `${...}`), a text, or a name of something of the component."""
    expected: str

    def accepts(self, value: Any) -> bool:
        if isinstance(value, bool) or value is None:
            return False
        return isinstance(value, str) or (self is NUMBER and isinstance(value, (int, float)))


@dataclasses.dataclass(frozen=True)
class Numbers(Kind):
    """A list of `count` number fields."""
    count: int


@dataclasses.dataclass(frozen=True)
class Choice(Kind):
    """One of `words`, or with `many` a list of them."""
    words: tuple[str, ...]
    many: bool = False


class Free(Kind):
    """Free content: a map of anything (REF-8), checked by its own rules."""


class Names(Kind):
    """A list of names of things of the component (the `joints` of a hardware)."""


class Flag(Kind):
    """`true` or `false`."""


NUMBER, TEXT, NAME = Scalar("a number"), Scalar("a text"), Scalar("a name")
FREE = Free()
FLAG = Flag()
JOINT_TYPES = ("revolute", "continuous", "prismatic", "fixed", "floating", "planar")
INTERFACES = ("position", "velocity", "acceleration", "effort")

ORIGIN = Thing("an origin", {"xyz": Numbers(3), "rpy": Numbers(3)})
INERTIA = Thing("an inertia", {k: NUMBER for k in ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")},
                required=("ixx", "ixy", "ixz", "iyy", "iyz", "izz"))
INERTIAL = Thing("an inertial", {"mass": NUMBER, "origin": ORIGIN, "inertia": INERTIA}, required=("mass", "inertia"))
GEOMETRY = Thing("a geometry", {
    "box": Thing("a box", {"size": Numbers(3)}, required=("size",)),
    "cylinder": Thing("a cylinder", {"radius": NUMBER, "length": NUMBER}, required=("radius", "length")),
    "sphere": Thing("a sphere", {"radius": NUMBER}, required=("radius",)),
    "mesh": Thing("a mesh", {"file": TEXT, "scale": Numbers(3)}, required=("file",)),
}, one_of=True)
MATERIAL = Thing("a material", {"color": Numbers(4)}, required=("color",))
VISUAL = Thing("a shape", {"origin": ORIGIN, "geometry": GEOMETRY, "material": MATERIAL}, required=("geometry",))
COLLISION = Thing("a shape", {"origin": ORIGIN, "geometry": GEOMETRY}, required=("geometry",))
LINK = Thing("a link", {"inertial": INERTIAL, "visuals": Named(VISUAL), "collisions": Named(COLLISION)})
JOINT = Thing("a joint", {
    "type": Choice(JOINT_TYPES), "parent": NAME, "child": NAME, "origin": ORIGIN, "axis": Numbers(3),
    "limit": Thing("a limit", {k: NUMBER for k in ("lower", "upper", "effort", "velocity")}),
    "dynamics": Thing("a dynamics", {"damping": NUMBER, "friction": NUMBER}),
    "mimic": Thing("a mimic", {"joint": NAME, "multiplier": NUMBER, "offset": NUMBER}, required=("joint",),
                   structure=("joint",)),
}, required=("type", "parent", "child"), structure=("type", "parent", "child"))
FRAME = Thing("a frame", {"parent": NAME, "origin": ORIGIN}, required=("parent",), structure=("parent",))
ACTUATOR = Thing("an actuator", {
    "joint": NAME, "reduction": NUMBER, "offset": NUMBER,
    "command": Choice(INTERFACES, many=True), "state": Choice(INTERFACES, many=True),
}, required=("joint",), structure=("joint",))
SDF = {"sdf": FREE}  # what the simulation of a link, a joint or a shape holds (GZ-4)
GAZEBO_BODY = Thing("a gazebo body", {
    "links": Named(Thing("a link", SDF), adds=True), "joints": Named(Thing("a joint", SDF), adds=True),
    "collisions": Named(Thing("a shape", SDF), keys="shape", adds=True),
    "visuals": Named(Thing("a shape", SDF), keys="shape", adds=True),
})
SIMULATION = Thing("a simulation", {"gazebo": GAZEBO_BODY})
COMPONENT = Thing("a component", {
    "description": TEXT, "extends": TEXT, "parameters": FREE, "links": Named(LINK), "joints": Named(JOINT),
    "frames": Named(FRAME), "actuators": Named(ACTUATOR), "root": NAME, "simulation": SIMULATION,
}, required=("links",), structure=("root",))

ATTACH = Thing("an attachment", {"from": TEXT, "to": TEXT, "origin": ORIGIN}, required=("to",),
               structure=("from", "to"))
MOUNT = Thing("a mount", {
    "component": TEXT, "assembly": TEXT, "attach": ATTACH, "prefix": TEXT, "parameters": FREE,
    "links": Named(LINK), "joints": Named(JOINT), "frames": Named(FRAME), "actuators": Named(ACTUATOR),
    "simulation": SIMULATION,
}, structure=("prefix",))
MOUNT.fields["mounts"] = Named(MOUNT)  # nested in a mounted assembly
ASSEMBLY = Thing("an assembly", {"description": TEXT, "extends": TEXT, "parameters": FREE, "mounts": Named(MOUNT)})
INSTANCE = Thing("an instance", {
    "version": TEXT, "description": TEXT, "assembly": TEXT, "parameters": FREE, "mounts": Named(MOUNT),
}, required=("version", "assembly"))

NAME_RULE = "a name starts with a letter, then letters, digits, '_' or '-'"
PATH_RULE = "names joined by '/', each starting with a letter, then letters, digits, '_' or '-'"
SHAPE_RULE = "'<link>/<shape>', two names joined by '/'"


def check(node: Node, thing: Thing) -> list[Diagnostic]:
    """Every error of `node`, one layer as written, read as `thing`: fields not named, kinds, names."""
    found: list[Diagnostic] = []

    def error(code, message: str, at: Node, *, key: bool = False, fix: str | None = None) -> None:
        place = at.place
        found.append(Diagnostic(code, message, location=place.location(key or None), entries=(place.entry.entry,),
                                fix=Fix(fix) if fix else None))

    def invalid(name: str, expected: str, at: Node, what: str | None = None) -> None:
        value = at.value if isinstance(at, Leaf) else {}
        error(catalogue.FIELD_INVALID, f"'{name}' is {expected}: found {what or kind_of(value)}", at)

    def field(name: str, kind: Kind, at: Node) -> None:
        if isinstance(kind, (Thing, Named, Free)):
            if not isinstance(at, Map):
                invalid(name, "a map", at)
            elif isinstance(kind, Thing):
                walk(at, kind)
            elif isinstance(kind, Named):
                for key, item in at.items.items():
                    if kind.keys == "name" and not (isinstance(key, str) and is_name(key)):
                        error(catalogue.NAME_INVALID, f"'{item.place.written()}' is not a name: {NAME_RULE}",
                              item, key=True)
                    elif kind.keys == "path" and not (isinstance(key, str) and is_path(key)):
                        error(catalogue.NAME_INVALID, f"'{item.place.written()}' is not a mount path: {PATH_RULE}",
                              item, key=True)
                    elif kind.keys == "shape" and not (isinstance(key, str) and is_path(key)
                                                       and key.count("/") == 1):
                        error(catalogue.NAME_INVALID, f"'{item.place.written()}' is not a shape: {SHAPE_RULE}",
                              item, key=True)
                    field(str(key), kind.thing, item)
            return
        value = at.value if isinstance(at, Leaf) else {}
        if isinstance(kind, Flag):
            if not isinstance(value, bool):
                invalid(name, "true or false", at)
        elif isinstance(kind, Scalar):
            if not kind.accepts(value):
                invalid(name, kind.expected, at)
        elif isinstance(kind, Names):
            if not isinstance(value, list):
                invalid(name, "a list of names", at)
            elif any(not isinstance(v, str) for v in value):
                invalid(name, "a list of names", at, kind_of(next(v for v in value if not isinstance(v, str))))
            else:
                for v in value:
                    if not is_name(v):
                        error(catalogue.NAME_INVALID, f"'{v}' is not a name: {NAME_RULE}", at)
        elif isinstance(kind, Numbers):
            expected = f"a list of {kind.count} numbers"
            if not isinstance(value, list):
                invalid(name, expected, at)
            elif len(value) != kind.count:
                invalid(name, expected, at, str(len(value)))
        elif kind.many:
            expected = f"a list of {', '.join(kind.words)}"
            if not isinstance(value, list):
                invalid(name, expected, at)
            else:
                wrong = [v for v in value if v not in kind.words or not isinstance(v, str)]
                if wrong:
                    invalid(name, expected, at, _found(wrong[0]))
        elif not (isinstance(value, str) and value in kind.words):
            invalid(name, f"one of {', '.join(kind.words)}", at, _found(value))

    def walk(at: Map, kind: Thing) -> None:
        for key, item in at.items.items():
            if key in kind.fields:
                field(key, kind.fields[key], item)
                continue
            close = difflib.get_close_matches(str(key), kind.fields, n=1)
            fix = f"did you mean '{close[0]}'?" if close else f"{kind.label} has {', '.join(kind.fields)}"
            error(catalogue.FIELD_UNKNOWN, f"'{item.place.written()}' is not a field of {kind.label}", item,
                  key=True, fix=fix)
        if kind.some and not any(key in kind.fields for key in at.items):
            error(catalogue.FIELD_INVALID, f"{kind.label} holds at least one of {', '.join(kind.fields)}", at)
        if kind.one_of:
            count = sum(key in kind.fields for key in at.items)
            if count != 1:
                error(catalogue.FIELD_INVALID,
                      f"{kind.label} is exactly one of {', '.join(kind.fields)}: found {count}", at)

    if isinstance(node, Map):
        walk(node, thing)
    else:
        error(catalogue.FIELD_INVALID, f"{thing.label} is a map: found {kind_of(node.value)}", node)
    return found


def check_required(node: Node, thing: Thing, deep: bool = True) -> list[Diagnostic]:
    """Every required field missing from `node`, a thing as resolved, read as `thing`; without `deep`, of `node`
    only (what it holds are changes)."""
    found: list[Diagnostic] = []

    def walk(at: Node, kind: Kind) -> None:
        if not isinstance(at, Map):
            return
        if isinstance(kind, Named):
            for item in at.items.values():
                walk(item, kind.thing)
        elif isinstance(kind, Thing):
            for name in kind.required:
                if name not in at:
                    found.append(Diagnostic(catalogue.FIELD_MISSING, f"{kind.label} needs '{name}'",
                                            location=at.place.location(), entries=(at.place.entry.entry,)))
            for key, item in at.items.items():
                if key in kind.fields and deep:
                    walk(item, kind.fields[key])

    walk(node, thing)
    return found


def is_path(text: str) -> bool:
    """Whether `text` is a mount path: names joined by `/`."""
    return all(is_name(part) for part in text.split("/"))


def _found(value: Any) -> str:
    return f"'{value}'" if isinstance(value, str) else kind_of(value)
