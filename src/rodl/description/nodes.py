"""Values that keep where they were written (RES-1, REF-5).

An entry is read into a tree of `Map` and `Leaf`: every node knows its entry and its path in the file, so an error
is placed at the value at fault and an expression is evaluated with the names of the entry that wrote it, whatever
the layer it ends in once merged. A list is one leaf: it is replaced whole (INS-4).
"""
from __future__ import annotations

import dataclasses
from typing import Any

from ..diagnostics import Location
from ..registry import RawEntry


@dataclasses.dataclass(frozen=True)
class Place:
    """Where a node is written: its entry and its path from the top of the file. `key`: placed at its key (a map)
    rather than at its value."""
    entry: RawEntry
    path: tuple
    key: bool = False

    def location(self, key: bool | None = None) -> Location:
        """Where the node is written; with `key`, at its key or at its value instead of as placed."""
        return self.entry.source.location(self.path, key=self.key if key is None else key)

    def written(self) -> str:
        """The key of the node as the file writes it."""
        return self.entry.source.written(self.path)


@dataclasses.dataclass(frozen=True, eq=False)
class Leaf:
    """A value that is not a map: a scalar or a list."""
    value: Any
    place: Place


@dataclasses.dataclass(frozen=True, eq=False)
class Map:
    """A map of nodes, in the order written."""
    items: dict
    place: Place

    def __getitem__(self, key: Any) -> Node:
        return self.items[key]

    def __contains__(self, key: Any) -> bool:
        return key in self.items

    def get(self, key: Any) -> Node | None:
        return self.items.get(key)

    def named(self, key: Any) -> dict:
        """The items of the map at `key`; none when there is no map there."""
        held = self.items.get(key)
        return held.items if isinstance(held, Map) else {}


Node = Leaf | Map


def wrap(raw: RawEntry) -> Map | Leaf:
    """The tree of an entry as written."""
    def node(value: Any, path: tuple) -> Node:
        if isinstance(value, dict):
            return Map({k: node(v, (*path, k)) for k, v in value.items()}, Place(raw, path, key=True))
        return Leaf(plain(value), Place(raw, path))
    return node(raw.data, (raw.section, raw.key))


def plain(value: Any) -> Any:
    """`value` with the types of Python, not those of the YAML reader (`ScalarFloat` is a float, but not exactly)."""
    if isinstance(value, dict):
        return {plain(k): plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    if isinstance(value, tuple):  # a complex key
        return tuple(plain(v) for v in value)
    for kind in (bool, int, float, str):
        if isinstance(value, kind):
            return kind(value)
    return value
