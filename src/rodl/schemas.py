"""Draft 7 schemas for registry documents and the deployment metadata."""
from __future__ import annotations

import json
from pathlib import Path

from .description.fields import GEOMETRY, NUMBER, Choice, Flag, Free, Named, Names, Numbers, Scalar, Thing
from .execution.fields import BLOCKS, CHOICE
from .inspection import SHAPES
from .versions import NAME

DRAFT = "http://json-schema.org/draft-07/schema#"
_NAME = NAME.pattern
_VERSION = r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)"
_REF = f"{_NAME}@{_VERSION}"
_PATH = f"{_NAME}(?:/{_NAME})*"
_TEXT = {"type": "string"}


def _mapping(pattern, value):
    out = {"type": "object", "additionalProperties": value}
    if pattern:
        out["propertyNames"] = {"pattern": f"^{pattern}$"}
    return out


def _object(properties, required=()):
    out = {"type": "object", "properties": properties, "additionalProperties": False}
    if required:
        out["required"] = list(required)
    return out


class _SourceSchema:
    def __init__(self):
        self.ids = {}
        self.definitions = {}

    def thing(self, kind, partial=False):
        identity = id(kind), partial
        if identity not in self.ids:
            label = kind.label.split(" ", 1)[1].replace(" ", "-") + ("-override" if partial else "")
            name = label
            suffix = 2
            while name in self.definitions:
                name = f"{label}-{suffix}"
                suffix += 1
            self.ids[identity] = name
            self.definitions[name] = {}
            properties = {key: self.field(value, partial or key in ("mounts", "simulator")
                                          or (kind is CHOICE and key in BLOCKS))
                          for key, value in kind.fields.items()}
            out = _object(properties, kind.required if not partial else ())
            out["description"] = kind.label.capitalize()
            if kind.some and not partial:
                out["minProperties"] = 1
            if kind.one_of:
                if partial:
                    names = list(properties)
                    out["not"] = {"anyOf": [{"required": [a, b]} for i, a in enumerate(names) for b in names[i + 1:]]}
                else:
                    out["minProperties"] = out["maxProperties"] = 1
            self.definitions[name] = out
        return {"$ref": f"#/definitions/{self.ids[identity]}"}

    def field(self, kind, partial):
        if isinstance(kind, Thing):
            return self.thing(kind, partial and kind is not GEOMETRY)
        if isinstance(kind, Named):
            pattern = {"name": _NAME, "path": _PATH, "shape": f"{_NAME}/{_NAME}", "text": None}[kind.keys]
            return _mapping(pattern, self.thing(kind.thing, partial))
        if isinstance(kind, Free):
            return {"type": "object"}
        if isinstance(kind, Flag):
            return {"type": "boolean"}
        if isinstance(kind, Numbers):
            return {"type": "array", "items": self.field(NUMBER, partial), "minItems": kind.count, "maxItems": kind.count}
        if isinstance(kind, Names):
            return {"type": "array", "items": {"type": "string", "pattern": f"^{_NAME}$"}}
        if isinstance(kind, Choice):
            item = {"enum": list(kind.words)}
            return {"type": "array", "items": item} if kind.many else item
        if kind is NUMBER:
            return {"anyOf": [{"type": "number"}, {"type": "string", "pattern": r"^\$\{[^{}]+\}$"}]}
        if isinstance(kind, Scalar):
            return _TEXT
        raise TypeError(kind)


def source_schema():
    w = _SourceSchema()
    fields = {"schema": {"const": 1}}
    for section, shape in SHAPES.items():
        name = _NAME if section in ("instances", "deployments") else _REF
        ordinary = w.thing(shape)
        if section == "components":
            ordinary = {"if": {"required": ["extends"]}, "then": w.thing(shape, True), "else": ordinary}
        if section == "assemblies":
            ordinary = {"allOf": [ordinary, {"anyOf": [{"required": ["mounts"]}, {"required": ["extends"]}]}]}
        fields[section] = _mapping(name, ordinary)
    return {"$schema": DRAFT, "title": "RODL source format 2",
            **_object(fields, ("schema",)), "definitions": w.definitions}


def drivers_schema():
    strings = {"type": "array", "items": _TEXT}
    named = {"type": "string", "pattern": f"^{_NAME}$"}
    ref = {"type": "string", "pattern": f"^{_REF}$"}
    version = {"type": "string", "pattern": f"^{_VERSION}$"}
    driver = _object({"component": ref, "driver": _TEXT, "parameters": _TEXT}, ("component", "driver"))
    props = {
        "schema": {"const": 1}, "robot": _object({"name": named, "version": version}, ("name", "version")),
        "deployment": named, "profile": ref, "description": _TEXT, "drivers": _mapping(_PATH, driver),
        "controllers": _object({"file": _TEXT, "names": strings}, ("file", "names")), "ros2_control": strings,
        "simulator": _object({"engine": {"const": "gazebo"}, "model": _TEXT, "topics": strings,
                              "step": {"type": "number", "exclusiveMinimum": 0}, "solver": _TEXT},
                             ("engine", "model", "topics")),
    }
    required = ("schema", "robot", "deployment", "profile", "description", "drivers", "ros2_control")
    return {"$schema": DRAFT, "title": "RODL bundle deployment metadata 1", **_object(props, required)}


def write_schemas(directory: Path) -> None:
    for name, schema in (("source", source_schema()), ("drivers", drivers_schema())):
        (directory / f"{name}.schema.json").write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write_schemas(Path("docs/spec"))
