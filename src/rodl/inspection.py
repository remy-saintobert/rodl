"""Registry export and source-located resolved views (FMT-22, ASM-15, PRF-11, RES-1)."""
from __future__ import annotations

import dataclasses
import io
import json
import math
import os
import re
import tempfile
from pathlib import Path

from ruamel.yaml import YAML

from .audit import nominal_robot
from .description.fields import ASSEMBLY, COMPONENT, GEOMETRY, INSTANCE, Free, Named, Thing
from .description.nodes import Map, plain, wrap
from .description.robot import robot
from .diagnostics import Diagnostic, Location, Severity, catalogue
from .execution.fields import DEPLOYMENT, DRIVER_SET, PROFILE
from .registry import Registry
from .registry.index import TrackedRegistry
from .versions import Range, Ref

FILE_REFERENCE = re.compile(r"\$\$\{|\$\{file:([^{}]*)\}")
SHAPES = {"components": COMPONENT, "assemblies": ASSEMBLY, "instances": INSTANCE, "drivers": DRIVER_SET,
          "profiles": PROFILE, "deployments": DEPLOYMENT}


def export(registry: Registry, target: Path) -> list[Diagnostic]:
    """Write joined source documents without running their semantic rules."""
    errors = registry.errors()
    if errors:
        return errors
    data = {"schema": 1}
    for section, entries in registry.entries.items():
        if entries:
            data[section] = {key: _rebase(plain(entry.data), SHAPES[section], Path(entry.source.file).parent, target.parent)
                             for key, entry in sorted(entries.items())}
    writer = YAML(typ="safe", pure=True)
    writer.default_flow_style = False
    writer.sort_base_mapping_type_on_output = False
    writer.representer.ignore_aliases = lambda value: True
    buf = io.StringIO()
    writer.dump(data, buf)
    try:
        with tempfile.NamedTemporaryFile(dir=target.parent) as staged:
            staged.write(buf.getvalue().encode())
            staged.flush()
            os.link(staged.name, target)
    except OSError as error:
        return [Diagnostic(catalogue.COMMAND_OUTPUT, f"cannot export '{target}': {error.strerror}",
                           location=Location(str(target)))]
    return []


def _rebase(value, kind, source: Path, target: Path):
    def path(name):
        if not name or Path(name).is_absolute() or name.startswith("package://"):
            return name
        return os.path.relpath(source / name, target)

    def free(item):
        if isinstance(item, str):
            return FILE_REFERENCE.sub(lambda m: "${file:" + path(m[1]) + "}" if m[1] else m[0], item)
        if isinstance(item, list):
            return [free(v) for v in item]
        if isinstance(item, dict):
            return {free(k): free(v) for k, v in item.items()}
        if isinstance(item, tuple):
            return tuple(free(v) for v in item)
        return item

    if isinstance(kind, Free):
        return free(value)
    if isinstance(value, dict):
        if isinstance(kind, Named):
            return {k: _rebase(v, kind.thing, source, target) for k, v in value.items()}
        if isinstance(kind, Thing):
            if kind is GEOMETRY.fields["mesh"]:
                return {k: path(v) if k == "file" and isinstance(v, str) else v for k, v in value.items()}
            return {k: _rebase(v, kind.fields.get(k), source, target) for k, v in value.items()}
    return value


def profiles(registry: Registry, assembly: str) -> tuple[list[str], list[Diagnostic]]:
    found = registry.errors()
    if assembly not in registry.entries["assemblies"]:
        found.append(Diagnostic(catalogue.ENTRY_NOT_FOUND, f"no assembly {assembly} in the registry"))
        return [], found
    ref = Ref.parse(assembly)
    selected = []
    for key, raw in sorted(registry.entries["profiles"].items()):
        if not isinstance(raw.data, dict) or not isinstance(raw.data.get("assembly"), str):
            continue
        try:
            if Range.parse(raw.data["assembly"]).fits(ref):
                selected.append(key)
        except ValueError:
            continue
    return selected, found


def _json_value(value):
    """Keep JSON-native values and tag the YAML types JSON cannot express."""
    if isinstance(value, dict):
        if "$rodl" not in value and all(isinstance(k, str) for k in value):
            return {k: _json_value(v) for k, v in value.items()}
        return {"$rodl": "map", "entries": [[_json_value(k), _json_value(v)] for k, v in value.items()]}
    if isinstance(value, tuple):
        return {"$rodl": "tuple", "items": [_json_value(v) for v in value]}
    if isinstance(value, list):
        return [_json_value(v) for v in value]
    if isinstance(value, float) and not math.isfinite(value):
        return {"$rodl": "number", "value": str(value)}
    return value


def _segment(key):
    if not isinstance(key, str):
        return "~2" + _segment(json.dumps(_json_value(key), separators=(",", ":"), ensure_ascii=True))
    return key.replace("~", "~0").replace("/", "~1")


def view(registry: Registry, name: str) -> tuple[dict, list[Diagnostic]]:
    tracked = TrackedRegistry(registry)
    if "@" in name:
        if name not in registry.entries["assemblies"]:
            return {}, [Diagnostic(catalogue.ENTRY_NOT_FOUND, f"no assembly {name} in the registry")]
        model, found = nominal_robot(tracked, "assemblies", name)
    else:
        model, found = robot(tracked, name)
    found = tracked.errors(tracked.used) + found
    if model is None or any(d.severity is Severity.ERROR for d in found):
        return {}, found

    values = {}

    def add(key, value, place):
        values[key] = {"value": _json_value(value), "location": dataclasses.asdict(place.location())}

    def walk(prefix, current):
        if isinstance(current, Map):
            if not current.items:
                add(prefix, {}, current.place)
            for key, child in current.items.items():
                walk(f"{prefix}/{_segment(key)}", child)
        else:
            add(prefix, current.value, current.place)

    for path, mount in sorted(model.mounts.items()):
        prefix = "mounts/" + "/".join(path)
        add(prefix + "/component", mount.component.ref, mount.ref.place)
        add(prefix + "/prefix", model.prefixes[path], mount.place)
        for key, value in mount.parameters.items():
            at = mount.given.get(key) or mount.component.parameters[key]
            add(prefix + "/parameters/" + _segment(key), value, at.place)
        if mount.attach is not None:
            walk(prefix + "/attach", mount.attach)
            origin = mount.attach.get("origin") or Map({}, mount.attach.place)
            pose = {axis: origin[axis].value if axis in origin else [0.0, 0.0, 0.0] for axis in ("xyz", "rpy")}
            add(prefix + "/attach/pose", pose, origin.place)
        for group in ("links", "frames", "joints", "actuators", "simulation"):
            node = mount.node.get(group)
            if node is not None:
                walk(f"{prefix}/{group}", node)
    for child, edge in model.up.items():
        add("placement/" + model.text(child), {"parent": model.text(edge.parent), "joint": edge.name,
                                              "xyz": list(edge.origin[0]), "rpy": list(edge.origin[1])}, edge.place)
    return {"name": model.name, "version": model.version, "assemblies": model.assemblies, "values": values}, found


def compare(before: dict, after: dict) -> list[dict]:
    left, right = before["values"], after["values"]
    result = []
    inherits = bool(before["assemblies"] and before["assemblies"][0] in after["assemblies"][1:])
    replacements = set()
    for path in sorted(left.keys() & right.keys()):
        if path.startswith("mounts/") and path.endswith("/component") and path.count("/") >= 2:
            old, new = left[path], right[path]
            if old["value"] != new["value"] or (inherits and old["location"] != new["location"]):
                replacements.add(path.removesuffix("/component"))
    for key in sorted(left.keys() | right.keys()):
        old, new = left.get(key), right.get(key)
        change = {"path": key, "before": old, "after": new}
        if key.removesuffix("/component") in replacements and key.endswith("/component"):
            result.append({**change, "change": "mount replaced"})
        elif old is None or new is None or old["value"] != new["value"]:
            result.append(change)
        elif key.endswith("/attach/pose") and key.removesuffix("/attach/pose") in replacements:
            if old["location"] == new["location"]:
                result.append({**change, "change": "pose kept on replaced mount"})
    return result
