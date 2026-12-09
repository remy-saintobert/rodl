"""Free Gazebo content as SDF elements and attributes (GZ-14, GZ-24)."""
from __future__ import annotations

import dataclasses
import re
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from typing import Any

from ..description.nodes import Leaf, Map, Node, Place
from ..diagnostics import Diagnostic, Fix, catalogue

_NAME = re.compile(r"[^\W\d][\w.-]*", re.UNICODE)


class XmlContent:
    """Merge settled values and remember the places that contribute to the resulting XML."""

    def __init__(self, places: dict[ET.Element, Place], found: list[Diagnostic]):
        self.places = places
        self.found = found
        self.singletons: set[tuple[ET.Element, str]] = set()

    def singleton(self, parent: ET.Element, tag: str, **attributes: str) -> ET.Element:
        """Create a generated child whose tag may occur only once beneath this parent."""
        self.singletons.add((parent, tag))
        return ET.SubElement(parent, tag, attributes)

    def text(self, parent: ET.Element, tag: str, text: str, **attributes: str) -> ET.Element:
        child = self.singleton(parent, tag, **attributes)
        child.text = text
        return child

    def merge(self, parent: ET.Element, values: Any, source: Node | Place, *, named: bool = False) -> None:
        place = source if isinstance(source, Place) else source.place
        if values is None:
            return
        if not isinstance(values, dict):
            self.error(catalogue.SDF_INVALID_CONTENT, f"content of <{parent.tag}> must be a map", place)
            return
        for key, value, at in _items(values, source):
            attribute = isinstance(key, str) and key.startswith("@")
            tag = key[1:] if attribute else key
            if not isinstance(tag, str) or not _NAME.fullmatch(tag):
                self.error(catalogue.SDF_INVALID_CONTENT, f"'{key}' is not an XML name", _place(at))
                continue
            if attribute:
                if named and key == "@name":
                    continue  # the selector already identified or named this element
                if tag in parent.attrib:
                    self.generated(parent, key, _place(at))
                elif isinstance(value, (dict, list)):
                    self.error(catalogue.SDF_INVALID_CONTENT, f"'{key}' needs a scalar value", _place(at))
                else:
                    parent.set(tag, scalar(value))
                    self.places.setdefault(parent, _place(at))
            elif isinstance(value, list):
                if value and (parent, tag) in self.singletons:
                    self.duplicate(parent, tag, _extend(_place(at), 0))
                    continue
                for i, item in enumerate(value):
                    self.child(parent, tag, item, _extend(_place(at), i), append=True)
            else:
                self.child(parent, tag, value, at, append=False)

    def child(self, parent: ET.Element, tag: str, value: Any, source: Node | Place, *, append: bool) -> None:
        place = _place(source)
        name = value.get("@name") if isinstance(value, dict) else None
        candidates = [child for child in parent if child.tag == tag
                      and (name is None or child.get("name") == scalar(name))] if not append else []
        if len(candidates) > 1:
            self.error(catalogue.SDF_INVALID_CONTENT, f"<{tag}> in <{parent.tag}> matches more than one element",
                       place)
            return
        if not candidates and (parent, tag) in self.singletons:
            self.duplicate(parent, tag, place)
            return
        if candidates and not isinstance(value, dict):
            self.generated(parent, tag, place)
            return
        element = candidates[0] if candidates else ET.SubElement(parent, tag)
        self.places.setdefault(element, place)
        if isinstance(value, dict):
            valid_name = name is not None and not isinstance(name, (dict, list))
            if valid_name:
                element.set("name", scalar(name))
            self.merge(element, value, source, named=valid_name)
        elif isinstance(value, list):
            self.error(catalogue.SDF_INVALID_CONTENT, f"nested lists cannot write <{tag}>", place)
        else:
            element.text = scalar(value)

    def duplicate(self, parent: ET.Element, tag: str, place: Place) -> None:
        fix = ("change links.<link>.inertial.mass in the robot description"
               if parent.tag == "inertial" and tag == "mass"
               else "change the generated value in the robot description")
        self.error(catalogue.SDF_GENERATED_VALUE,
                   f"'{tag}' in <{parent.tag}> already has a generated element and can occur only once",
                   place, fix=Fix(fix))

    def generated(self, parent: ET.Element, field: str, place: Place) -> None:
        self.error(catalogue.SDF_GENERATED_VALUE, f"'{field}' in <{parent.tag}> writes a generated value", place)

    def error(self, code, message: str, place: Place, *, fix: Fix | None = None) -> None:
        self.found.append(Diagnostic(code, message, location=place.location(key=False),
                                     entries=(place.entry.entry,), fix=fix))


def scalar(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return "" if value is None else str(value)


def _place(source: Node | Place) -> Place:
    return source if isinstance(source, Place) else source.place


def _extend(place: Place, key: Any) -> Place:
    return dataclasses.replace(place, path=(*place.path, key), key=False)


def _items(values: dict, source: Node | Place) -> Iterator[tuple[Any, Any, Node | Place]]:
    """Free-content replacement preserves map order and the list structure."""
    if isinstance(source, Map):
        for (key, value), at in zip(values.items(), source.items.values()):
            yield key, value, at
        return
    place = _place(source)
    raw = source.value if isinstance(source, Leaf) else place.entry.data
    if isinstance(source, Place):
        for step in place.path[2:]:
            raw = raw[step]
    for (key, value), original in zip(values.items(), raw):
        yield key, value, _extend(place, original)
