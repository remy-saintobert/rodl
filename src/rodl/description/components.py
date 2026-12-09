"""A component resolved: its `extends` chain merged, its parameters read and changed, its number fields evaluated
(CMP-1, INS-3 to INS-8, ASM-6, ASM-7, FMT-16, FMT-23, REF-2, REF-5, REF-12 to REF-14).

`merge` applies one override to a thing: maps merge by key, scalars and lists are replaced whole, a geometry too;
an optional field absent is added whole, and is checked complete with the thing resolved (`check_required`); a
named thing is added only where its field allows it (INS-7), and structural fields keep their values. It serves `extends`
here and the overrides of mounts and instances; `added` warns of a key added to free content (INS-9).
"""
from __future__ import annotations

import dataclasses
import difflib
from collections.abc import Callable, Mapping
from typing import Any

from ..diagnostics import Diagnostic, Entry, Fix, Related, catalogue
from ..registry import Registry
from ..values import ExpressionError, change, diagnostic, number, parameters
from ..versions import Ref
from .fields import COMPONENT, NUMBER, Free, Named, Numbers, Thing, check
from .nodes import Leaf, Map, Node, Place, wrap

Value = Any


@dataclasses.dataclass(frozen=True)
class Component:
    """A component as resolved: `node` without `extends` nor `parameters`, values as written; `parameters` their
    final values, each at the place that gave it; `chain` its entries, the base first."""
    ref: str
    node: Map
    parameters: dict[str, Leaf]
    chain: tuple[Entry, ...]


def component(registry: Registry, ref: str, at: Leaf | None = None) -> tuple[Component | None, list[Diagnostic]]:
    """The component `ref` resolved, and every error found; None when it or a base is missing or in a cycle. `at`
    is the reference to it, where a missing one is placed."""
    found: list[Diagnostic] = []
    return _read(registry, ref, at, (), found), found


def _read(registry: Registry, ref: str, at: Leaf | None, stack: tuple[str, ...],
          found: list[Diagnostic]) -> Component | None:
    raw = registry.lookup("components", ref)
    if raw is None:
        found.append(missing(registry, "components", ref, at))
        return None
    if ref in stack:
        cycle = ", ".join((*stack[stack.index(ref):], ref))
        found.append(Diagnostic(catalogue.ENTRY_CYCLE, f"{ref} extends itself: {cycle}", location=at.place.location(),
                                entries=(at.place.entry.entry,)))
        return None
    node = wrap(raw)
    found += check(node, COMPONENT)
    if not isinstance(node, Map):
        return None
    items = dict(node.items)
    extends, written = items.pop("extends", None), items.pop("parameters", None)
    own = Map(items, node.place)
    if extends is None:
        return Component(ref, own, defined(written, found), (raw.entry,))
    if not reference(extends, found):
        return None
    base = _read(registry, extends.value, extends, (*stack, ref), found)
    if base is None:
        return None
    merged, errors = merge(base.node, own, COMPONENT, base.ref)
    found += added(base.node, own, COMPONENT, base.ref) + errors
    return Component(ref, merged, changed(base.parameters, written, base.ref, found), (*base.chain, raw.entry))


def merge(base: Map, over: Map, thing: Thing, target: str) -> tuple[Map, list[Diagnostic]]:
    """`over` applied to `base`, both read as `thing`; `target` names what is changed (`arm@1.0.0`). Fields that
    are not of `thing` or of another kind are left to `check`."""
    found: list[Diagnostic] = []

    def things(old: Map | None, new: Map, kind: Named) -> Map | None:
        items = dict(old.items) if old is not None else {}
        for key, item in new.items.items():
            if key not in items and kind.adds:
                items[key] = item
            elif key not in items:
                close = difflib.get_close_matches(str(key), [str(k) for k in items], n=1)
                noun = kind.thing.label.split(" ", 1)[1]
                fix = f"did you mean '{close[0]}'?" if close else f"an override adds no {noun}: it changes values only"
                found.append(Diagnostic(
                    catalogue.OVERRIDE_UNKNOWN_TARGET, f"'{item.place.written()}' is not {kind.thing.label} of {target}",
                    location=item.place.location(key=True), entries=(item.place.entry.entry,), fix=Fix(fix)))
            elif isinstance(items[key], Map) and isinstance(item, Map):
                items[key] = fields(items[key], item, kind.thing)
        if old is None:
            return Map(items, new.place) if kind.adds else None
        return Map(items, old.place)

    def fields(old: Map, new: Map, kind: Thing) -> Map:
        items = dict(old.items)
        for key, item in new.items.items():
            sub, was = kind.fields.get(key), items.get(key)
            if sub is None:
                continue
            if isinstance(sub, Named):
                if isinstance(item, Map) and (was is None or isinstance(was, Map)):
                    merged = things(was, item, sub)
                    if merged is not None:
                        items[key] = merged
            elif key in kind.structure:
                if not (isinstance(was, Leaf) and isinstance(item, Leaf) and was.value == item.value):
                    found.append(Diagnostic(
                        catalogue.OVERRIDE_STRUCTURE,
                        f"'{key}' of {kind.label} cannot change: an override changes values only",
                        location=item.place.location(), entries=(item.place.entry.entry,),
                        also=(Related(was.place.location(), "written here"),) if was is not None else ()))
            elif was is None:
                items[key] = item
            elif isinstance(sub, Free):
                items[key] = merge_free(was, item)
            elif isinstance(sub, Thing) and not sub.one_of and isinstance(was, Map) and isinstance(item, Map):
                items[key] = fields(was, item, sub)
            else:
                items[key] = item
        return Map(items, old.place)

    return fields(base, over, thing), found


def added(base: Map, over: Map, thing: Thing, owner: str) -> list[Diagnostic]:
    """A warning for each key `over` adds to free content of `base`, both read as `thing` (INS-9); `owner` names
    what is changed (`mount 'arm'`)."""
    found: list[Diagnostic] = []

    def free(old: Node, new: Node, what: str) -> None:
        if not (isinstance(old, Map) and isinstance(new, Map)):
            return
        for key, item in new.items.items():
            if key in old.items:
                free(old.items[key], item, what)
            else:
                found.append(Diagnostic(catalogue.CONTENT_KEY_ADDED,
                                        f"'{item.place.written()}' was not in {what} of {owner}",
                                        location=item.place.location(key=True), entries=(item.place.entry.entry,)))

    def walk(old: Map, new: Map, kind: Thing, what: str) -> None:
        for key, item in new.items.items():
            sub, was = kind.fields.get(key), old.items.get(key)
            if was is None:
                continue
            if isinstance(sub, Free):
                free(was, item, f"the {key} of {what}" if what else f"the {key}")
            elif isinstance(sub, Named) and isinstance(item, Map) and isinstance(was, Map):
                for name, thing_ in item.items.items():
                    if isinstance(thing_, Map) and isinstance(was.items.get(name), Map):
                        walk(was.items[name], thing_, sub.thing, f"{sub.thing.label} '{name}'")
            elif isinstance(sub, Thing) and isinstance(item, Map) and isinstance(was, Map):
                walk(was, item, sub, sub.label.replace("a ", "the ", 1))

    walk(base, over, thing, "")
    return found


def merge_free(old: Node, new: Node) -> Node:
    """Free content merged: maps by key, anything else replaced (INS-4)."""
    if not (isinstance(old, Map) and isinstance(new, Map)):
        return new
    items = dict(old.items)
    for key, item in new.items.items():
        items[key] = merge_free(items[key], item) if key in items else item
    return Map(items, old.place)


def changed(first: dict[str, Leaf], written: Node | None, target: str, found: list[Diagnostic],
            add: bool = False) -> dict[str, Leaf]:
    """The parameters `first` with the changes `written`, over constants and functions only (REF-13): each of a
    parameter that exists (ASM-7); with `add`, a new one is added (what extends an assembly)."""
    out = dict(first)
    if not isinstance(written, Map):
        return out
    for name, leaf in written.items.items():
        if name not in first and not add:
            found.append(unknown(leaf, first, target))
            continue
        value = given_value(name, first.get(name), leaf, {}, found)
        if value is not None:
            out[name] = Leaf(value, leaf.place)
    return out


def given_value(name: str, first: Leaf | None, leaf: Node, names: Mapping[str, Value],
          found: list[Diagnostic]) -> Value | None:
    """The value `leaf` gives the parameter `name`, evaluated over `names`, of the kind of `first` when there is one
    (REF-12); None when it is in error: the parameter keeps its value."""
    place = leaf.place
    values, errors = parameters({name: leaf.value if isinstance(leaf, Leaf) else {}}, names)
    try:
        if errors:
            raise errors[0]
        return change(name, first.value, values[name]) if first is not None else values[name]
    except ExpressionError as e:
        found.append(diagnostic(e, place.entry.source, place.path[:-1], (place.entry.entry,)))
        return None


def unknown(leaf: Node, known: Mapping[str, Leaf], target: str) -> Diagnostic:
    """A change of a parameter `target` does not have (ASM-7), with the closest one."""
    close = difflib.get_close_matches(str(leaf.place.path[-1]), list(known), n=1)
    return Diagnostic(catalogue.PARAMETER_UNKNOWN, f"'{leaf.place.written()}' is not a parameter of {target}",
                      location=leaf.place.location(key=True), entries=(leaf.place.entry.entry,),
                      fix=Fix(f"did you mean '{close[0]}'?") if close else None)


def defined(written: Node | None, found: list[Diagnostic]) -> dict[str, Leaf]:
    """The parameters a component defines: over constants and functions only (REF-13)."""
    if not isinstance(written, Map):
        return {}
    return {name: Leaf(value, written[name].place) for name, value in _evaluated(written, {}, found).items()}


def _evaluated(written: Map, names: Mapping[str, Value], found: list[Diagnostic]) -> dict[str, Value]:
    raw = {key: node.value if isinstance(node, Leaf) else {} for key, node in written.items.items()}
    values, errors = parameters(raw, names)
    place = written.place
    found += [diagnostic(e, place.entry.source, place.path, (place.entry.entry,)) for e in errors]
    return values


def evaluate(node: Map, thing: Thing, names_of: Callable[[Place], Mapping[str, Value]]) -> tuple[Map, list[Diagnostic]]:
    """`node` with its number fields evaluated, each over `names_of(its place)`: the names of the entry that wrote it
    (REF-5). A value in error is kept as written. Free content is left as written: its replacement has its own
    rules (REF-8)."""
    found: list[Diagnostic] = []

    def one(value: Any, place: Place, index: tuple) -> Any:
        try:
            return number(value, names_of(place))
        except ExpressionError as e:
            found.append(diagnostic(e, place.entry.source, (*place.path, *index), (place.entry.entry,)))
            return value

    def walk(at: Node, kind: Any) -> Node:
        if isinstance(at, Map) and isinstance(kind, Named):
            return Map({key: walk(item, kind.thing) for key, item in at.items.items()}, at.place)
        if isinstance(at, Map) and isinstance(kind, Thing):
            return Map({key: walk(item, kind.fields[key]) if key in kind.fields else item
                        for key, item in at.items.items()}, at.place)
        if isinstance(at, Leaf) and kind is NUMBER:
            return Leaf(one(at.value, at.place, ()), at.place)
        if isinstance(at, Leaf) and isinstance(kind, Numbers) and isinstance(at.value, list):
            return Leaf([one(x, at.place, (i,)) for i, x in enumerate(at.value)], at.place)
        return at

    return walk(node, thing), found


def reference(at: Node, found: list[Diagnostic]) -> bool:
    """Whether `at` is an exact reference `name@MAJOR.MINOR.PATCH` (FMT-23); else reported, unless not a text."""
    if not isinstance(at, Leaf) or not isinstance(at.value, str):
        return False  # reported by check
    try:
        Ref.parse(at.value)
    except ValueError as e:
        found.append(Diagnostic(catalogue.FIELD_INVALID, str(e), location=at.place.location(),
                                entries=(at.place.entry.entry,)))
        return False
    return True


def missing(registry: Registry, section: str, ref: str, at: Leaf | None) -> Diagnostic:
    """A reference to an entry not in the registry; the fix gives the versions there are of its name."""
    what = {"components": "component", "assemblies": "assembly", "profiles": "profile",
            "drivers": "driver set"}[section]
    name = ref.partition("@")[0]
    versions = sorted((k.partition("@")[2] for k in registry.entries[section] if k.partition("@")[0] == name),
                      key=lambda v: tuple(int(n) for n in v.split(".")))
    return Diagnostic(catalogue.ENTRY_NOT_FOUND, f"no {what} {ref} in the registry",
                      location=at.place.location() if at else None,
                      entries=(at.place.entry.entry,) if at else (),
                      fix=Fix(f"{name} is at {', '.join(versions)}") if versions and at else None)
