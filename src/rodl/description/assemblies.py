"""Assemblies and instances resolved into a tree of mounts (ASM-1 to ASM-3, ASM-7, ASM-8, ASM-12 to ASM-14, INS-1,
INS-2, INS-5, INS-6, FMT-16, FMT-23).

An assembly starts from the mounts and parameters of the one it extends; each entry of its `mounts` adds, replaces
or changes a mount (ASM-13), at any path below the mounted assemblies; an instance changes values only (INS-1).
Values keep where they were written: they are evaluated once every layer is applied, in the scope of their writer
(`settle`).
"""
from __future__ import annotations

import dataclasses
import difflib
import re
from collections import ChainMap
from collections.abc import Callable, Mapping
from typing import Any

from ..diagnostics import Code, Diagnostic, Entry, Fix, Related, catalogue
from ..registry import Registry
from ..values.content import content
from ..versions import Version
from .components import (Component, added, changed, component, defined, evaluate, given_value, merge, missing, reference,
                         unknown)
from .fields import ASSEMBLY, ATTACH, COMPONENT, FRAME, INSTANCE, Named, Thing, check, check_required
from .nodes import Leaf, Map, Node, Place, wrap

CONTENT = ("links", "joints", "frames", "actuators", "simulation")
PREFIX = re.compile(r"(?:[A-Za-z][A-Za-z0-9_-]*)?")
REWRITE = Thing(ATTACH.label, ATTACH.fields)  # a replacement may rewrite `from` and `to` (ASM-14)
MOUNT_COMPONENT = dataclasses.replace(COMPONENT, fields={**COMPONENT.fields, "frames": Named(FRAME, adds=True)})


@dataclasses.dataclass(eq=False)
class Mount:
    """A mount as resolved: what it mounts, its `prefix` and `attach`, the parameters `given` to what it mounts
    (as written, by name, the highest layer last), and `written`: the fields written on its content, which a
    replacement drops (ASM-14)."""
    name: str
    place: Place
    ref: Leaf
    prefix: str
    attach: Map | None
    component: Component | None = None
    assembly: Assembly | None = None
    given: dict[str, Leaf] = dataclasses.field(default_factory=dict)
    written: list[str] = dataclasses.field(default_factory=list)
    parameters: dict[str, Any] = dataclasses.field(default_factory=dict)  # final, once settled
    node: Map | None = None  # the component evaluated, once settled
    names_of: Callable[[Place], Mapping[str, Any]] | None = None


@dataclasses.dataclass(eq=False)
class Assembly:
    """An assembly as resolved: its chain of entries (the base first), its parameters and its mounts."""
    ref: str
    chain: tuple[Entry, ...]
    parameters: dict[str, Leaf]
    mounts: dict[str, Mount]


@dataclasses.dataclass(eq=False)
class Instance:
    """An instance: its assembly with its changes applied, and the parameters it gives the assembly."""
    name: str
    version: str
    assembly: Assembly
    given: dict[str, Leaf]
    place: Place
    parameters: dict[str, Any] = dataclasses.field(default_factory=dict)  # of its assembly, once settled


def assembly(registry: Registry, ref: str, *, report_replacements: bool = False) -> tuple[Assembly | None, list[Diagnostic]]:
    """The assembly `ref` resolved, and every problem found; None when it or what it extends cannot be read."""
    reader = _Reader(registry)
    reader.report_replacements = report_replacements
    return reader.assembly(ref, None, ()), reader.diagnostics()


def instance(registry: Registry, name: str) -> tuple[Instance | None, list[Diagnostic]]:
    """The instance `name` resolved, and every problem found; None when it or its assembly cannot be read."""
    reader = _Reader(registry)
    return reader.instance(name), reader.diagnostics()


class _Reader:
    def __init__(self, registry: Registry):
        self.registry = registry
        self.report_replacements = False
        self.found: list[Diagnostic] = []

    def diagnostics(self) -> list[Diagnostic]:
        """What was found, once: a component mounted twice is read twice."""
        return list(dict.fromkeys(self.found))

    def report(self, code: Code, message: str, at: Node, *, key: bool = False, fix: str | None = None,
               also: tuple[Related, ...] = ()) -> None:
        self.found.append(Diagnostic(code, message, location=at.place.location(key or None),
                                     entries=(at.place.entry.entry,), fix=Fix(fix) if fix else None, also=also))

    def instance(self, name: str) -> Instance | None:
        raw = self.registry.lookup("instances", name)
        if raw is None:
            self.found.append(Diagnostic(catalogue.ENTRY_NOT_FOUND, f"no instance {name} in the registry"))
            return None
        node = wrap(raw)
        self.found += check(node, INSTANCE)
        if not isinstance(node, Map):
            return None
        self.found += check_required(node, INSTANCE, deep=False)
        version = node.get("version")
        if isinstance(version, Leaf) and isinstance(version.value, str):
            try:
                Version.parse(version.value)
            except ValueError as e:
                self.report(catalogue.FIELD_INVALID, str(e), version)
        ref = node.get("assembly")
        if not reference(ref, self.found):
            return None
        top = self.assembly(ref.value, ref, ())
        if top is None:
            return None
        given = self.given(top.parameters, node.get("parameters"), top.ref, {})
        mounts = node.get("mounts")
        if isinstance(mounts, Map):
            self.apply(top, mounts, top.ref, (), new=False, instance=True)
        text = version.value if isinstance(version, Leaf) else ""
        return Instance(name, str(text), top, given, node.place)

    def assembly(self, ref: str, at: Leaf | None, stack: tuple[tuple[str, str], ...]) -> Assembly | None:
        raw = self.registry.lookup("assemblies", ref)
        if raw is None:
            self.found.append(missing(self.registry, "assemblies", ref, at))
            return None
        refs = [r for r, _ in stack]
        if ref in refs:
            cycle = stack[refs.index(ref):]
            verb = "extends" if all(v == "extends" for _, v in cycle) else "mounts"
            self.report(catalogue.ENTRY_CYCLE, f"{ref} {verb} itself: {', '.join((*refs[refs.index(ref):], ref))}",
                        at)
            return None
        node = wrap(raw)
        self.found += check(node, ASSEMBLY)
        if not isinstance(node, Map):
            return None
        extends, mounts = node.get("extends"), node.get("mounts")
        if extends is None:
            if mounts is None:
                self.report(catalogue.FIELD_MISSING, "an assembly needs 'mounts'", node)
            elif isinstance(mounts, Map) and not mounts.items:
                self.report(catalogue.FIELD_INVALID, "'mounts' holds at least one mount", mounts)
            result = Assembly(ref, (raw.entry,), defined(node.get("parameters"), self.found), {})
            target = ref
        else:
            if not reference(extends, self.found):
                return None
            base = self.assembly(extends.value, extends, (*stack, (ref, "extends")))
            if base is None:
                return None
            parameters = changed(base.parameters, node.get("parameters"), base.ref, self.found, add=True)
            result = Assembly(ref, (*base.chain, raw.entry), parameters, base.mounts)
            target = base.ref
        if isinstance(mounts, Map):
            self.apply(result, mounts, target, (*stack, (ref, "mounts")), new=True, instance=False)
        return result

    def apply(self, holder: Assembly, entries: Map, target: str, stack: tuple[tuple[str, str], ...], *,
              new: bool, instance: bool) -> None:
        """The entries of `mounts` applied to the mounts of `holder` (ASM-13); `target` names what they change;
        `new`: mounts may be added (the top of an assembly)."""
        for name, entry in entries.items.items():
            if not isinstance(entry, Map):
                continue  # reported by check
            kinds = [k for k in ("component", "assembly") if k in entry]
            old = holder.mounts.get(name)
            if kinds and instance:
                self.report(catalogue.OVERRIDE_STRUCTURE,
                            "an instance changes values only: it adds or replaces no mount", entry, key=True)
            elif len(kinds) > 1:
                self.report(catalogue.FIELD_INVALID,
                            f"a mount names exactly one of component, assembly: found {len(kinds)}", entry, key=True)
            elif kinds and old is None and not new:
                self.report(catalogue.OVERRIDE_UNKNOWN_TARGET, f"'{name}' is not a mount of {target}", entry,
                            key=True, fix="a mount is added at the top of an assembly only")
            elif kinds:
                mount = self.mount(name, entry, kinds[0], old, stack)
                if mount is not None:
                    if old is not None and not old.written and self.report_replacements:
                        self.report(catalogue.MOUNT_REPLACED, f"mount '{name}' replaces {old.ref.value} with {mount.ref.value}",
                                    entry[kinds[0]], also=(Related(old.ref.place.location(), "the mount replaced"),))
                    if old is not None and old.written:
                        self.report(catalogue.MOUNT_VALUES_DROPPED,
                                    f"mount '{name}' is replaced: what was written for {old.ref.value} is dropped: "
                                    f"{', '.join(old.written)}", entry[kinds[0]],
                                    also=(Related(old.ref.place.location(), "the mount replaced"),))
                    holder.mounts[name] = mount
                    self.change(mount, entry, stack, new=True, instance=False)
            elif old is None:
                close = difflib.get_close_matches(str(name), list(holder.mounts), n=1)
                self.report(catalogue.OVERRIDE_UNKNOWN_TARGET, f"'{name}' is not a mount of {target}", entry,
                            key=True, fix=f"did you mean '{close[0]}'?" if close else None)
            else:
                self.change(old, entry, stack, new=False, instance=instance)

    def mount(self, name: str, entry: Map, kind: str, old: Mount | None,
              stack: tuple[tuple[str, str], ...]) -> Mount | None:
        """A new mount of `entry`; a replacement keeps the `attach` and `prefix` of `old` (ASM-14)."""
        ref = entry[kind]
        if not reference(ref, self.found):
            return None
        mount = Mount(name, entry.place, ref, old.prefix if old else f"{name}_", old.attach if old else None)
        if kind == "component":
            mount.component, found = component(self.registry, ref.value, ref)
            self.found += found
        else:
            mount.assembly = self.assembly(ref.value, ref, stack)
        return mount if mount.component or mount.assembly else None

    def change(self, mount: Mount, entry: Map, stack: tuple[tuple[str, str], ...], *, new: bool,
               instance: bool) -> None:
        """The values of `entry` applied to `mount`; `new`: the entry that adds or replaces it."""
        prefix = entry.get("prefix")
        if isinstance(prefix, Leaf) and isinstance(prefix.value, str):
            if not new:
                self.report(catalogue.OVERRIDE_STRUCTURE,
                            "'prefix' of a mount cannot change: an override changes values only", prefix)
            elif not PREFIX.fullmatch(prefix.value):
                self.report(catalogue.NAME_INVALID, f"'{prefix.value}' is not a prefix: a prefix is empty or starts "
                            "with a letter, then letters, digits, '_' or '-'", prefix)
            else:
                mount.prefix = prefix.value
        attach = entry.get("attach")
        if isinstance(attach, Map):
            if mount.attach is None and new:
                mount.attach = attach
            else:
                base = mount.attach if mount.attach is not None else Map({}, attach.place)
                mount.attach, found = merge(base, attach, REWRITE if new else ATTACH, mount.ref.value)
                self.found += found
        held = mount.component.parameters if mount.component else mount.assembly.parameters
        given = entry.get("parameters")
        if isinstance(given, Map):
            mount.given.update(self.given(held, given, mount.ref.value, mount.given))
            mount.written += [] if "parameters" in mount.written else ["parameters"]
        content = {k: entry[k] for k in CONTENT if k in entry}
        if content and mount.component is None:
            for k in content:
                self.report(catalogue.OVERRIDE_UNKNOWN_TARGET,
                            f"'{k}' changes a component: mount '{mount.name}' holds an assembly", entry[k], key=True)
        elif content:
            over = Map(content, entry.place)
            kind = COMPONENT if instance else MOUNT_COMPONENT
            node, found = merge(mount.component.node, over, kind, mount.component.ref)
            self.found += added(mount.component.node, over, kind, mount.component.ref) + found
            mount.component = dataclasses.replace(mount.component, node=node)
            mount.written += [k for k in content if k not in mount.written]
        nested = entry.get("mounts")
        if isinstance(nested, Map) and mount.assembly is None:
            self.report(catalogue.OVERRIDE_UNKNOWN_TARGET,
                        f"'mounts' changes an assembly: mount '{mount.name}' holds a component", nested, key=True)
        elif isinstance(nested, Map):
            self.apply(mount.assembly, nested, mount.assembly.ref, stack, new=False, instance=instance)
            if "mounts" not in mount.written:
                mount.written.append("mounts")

    def given(self, held: dict[str, Leaf], written: Node | None, target: str,
              before: dict[str, Leaf]) -> dict[str, Leaf]:
        """The changes of parameters `written`, by name, each of a parameter that exists (ASM-7); evaluated in the
        scope of their writer by `settle`."""
        out = dict(before)
        if not isinstance(written, Map):
            return out
        for name, leaf in written.items.items():
            if name in held:
                out[name] = leaf
            else:
                self.found.append(unknown(leaf, held, target))
        return out


class _Reading(dict):
    """Parameters that remember which of them an expression read (ASM-10)."""
    def __init__(self, values: Mapping[str, Any]):
        super().__init__(values)
        self.read: set[str] = set()

    def __getitem__(self, name: str) -> Any:
        value = super().__getitem__(name)
        self.read.add(name)
        return value


def settle(resolved: Instance) -> list[Diagnostic]:
    """The parameters of every mount made final and every value evaluated, each in the scope of the entry that
    wrote it (REF-5): a component reads its parameters; an assembly, at its mounts, its own and `component.` of
    the component mounted, but in `parameters`; an instance `component.` only, but in `parameters` (constants and
    functions there). Sets `parameters` of the instance and of each mount, `node` of each mount of a component and
    their `attach` evaluated; returns every problem found."""
    found: list[Diagnostic] = []
    resolved.parameters = _final(resolved.assembly.parameters, resolved.given, lambda place: {}, found)
    _settle(resolved.assembly, resolved.parameters, (), found)
    return list(dict.fromkeys(found))


def _settle(held: Assembly, values: dict[str, Any], stack: tuple, found: list[Diagnostic]) -> None:
    reading = _Reading(values)
    stack = (*stack, (held.chain, reading))

    def scope(place: Place, qualified: Mapping[str, Any]) -> Mapping[str, Any]:
        """The names an expression written at `place` reads, `qualified` those of the component mounted."""
        entry = place.entry.entry
        if entry.section == "instances":
            return qualified
        own = next((names for chain, names in reversed(stack) if entry in chain), {})
        return ChainMap(dict(qualified), own)

    def mount_scope(mount: Mount) -> Callable[[Place], Mapping[str, Any]]:
        qualified = {f"component.{k}": v for k, v in mount.parameters.items()} if mount.component else {}

        def names_of(place: Place) -> Mapping[str, Any]:
            if place.entry.entry.section == "components":
                return mount.parameters
            return scope(place, qualified)
        return names_of

    for mount in held.mounts.values():
        first = mount.component.parameters if mount.component else mount.assembly.parameters
        mount.parameters = _final(first, mount.given, lambda place: scope(place, {}), found)
        names_of = mount.names_of = mount_scope(mount)
        if mount.attach is not None:
            mount.attach, errors = evaluate(mount.attach, ATTACH, names_of)
            found += errors
        if mount.component:
            mount.node, errors = evaluate(mount.component.node, COMPONENT, names_of)
            found += errors
            simulation = mount.node.get("simulation")
            if isinstance(simulation, Map):
                gazebo = simulation.get("gazebo")
                if isinstance(gazebo, Map):
                    for entries in gazebo.items.values():
                        if isinstance(entries, Map):
                            for item in entries.items.values():
                                if isinstance(item, Map) and "sdf" in item:
                                    _read_simulation(item["sdf"], names_of)
        else:
            _settle(mount.assembly, mount.parameters, stack, found)
    for name, leaf in held.parameters.items():
        if name not in reading.read:
            found.append(Diagnostic(catalogue.PARAMETER_UNUSED, f"parameter '{name}' of {held.ref} is not used",
                                    location=leaf.place.location(key=True), entries=(leaf.place.entry.entry,)))


def _read_simulation(node: Node, names_of: Callable[[Place], Mapping[str, Any]]) -> None:
    """Count parameter reads (ASM-10). Execution reports errors when there is a simulator."""
    if isinstance(node, Map):
        for key, item in node.items.items():
            content(key, names_of(item.place), lambda word, name: "")
            _read_simulation(item, names_of)
    else:
        content(node.value, names_of(node.place), lambda word, name: "")


def _final(first: dict[str, Leaf], given: dict[str, Leaf], scope: Callable[[Place], Mapping[str, Any]],
           found: list[Diagnostic]) -> dict[str, Any]:
    """The parameters `first` with the changes `given`, each evaluated in the scope of its writer, of the same
    kind (REF-12)."""
    out = {name: leaf.value for name, leaf in first.items()}
    for name, leaf in given.items():
        value = given_value(name, first[name], leaf, scope(leaf.place), found)
        if value is not None:
            out[name] = value
    return out
