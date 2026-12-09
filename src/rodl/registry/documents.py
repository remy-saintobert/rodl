"""Source files read as strict YAML 1.2, core schema, with ruamel.yaml in round-trip mode (FMT-2, FMT-3).

Reading keeps the line and column of every node.
"""
from __future__ import annotations

import dataclasses
import os
import re
from collections.abc import Sequence
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.error import MarkedYAMLError
from ruamel.yaml.events import AliasEvent, CollectionEndEvent, CollectionStartEvent, ScalarEvent
from ruamel.yaml.resolver import BaseResolver

from ..diagnostics import Diagnostic, Fix, Location, catalogue


class DocumentError(Exception):
    """A file could not be read as YAML; `diagnostic` says where and why. Internal to reading: the registry puts
    the diagnostic in its result."""

    def __init__(self, diagnostic: Diagnostic):
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


@dataclasses.dataclass
class Source:
    """The data of one YAML file and the text it was read from; `file` is absolute."""
    file: str
    data: Any
    text: str
    root: str | None = None
    warnings: list[Diagnostic] = dataclasses.field(default_factory=list)

    def written(self, path: Sequence[Any]) -> str:
        """The key at the end of `path` as the file writes it: `1.10`, `0x1F`; a null is `null`, a list (read
        as a tuple) or a map as Python shows it."""
        key = path[-1]
        if key is None:
            return "null"
        location = self.location(path, key=True)
        line = self.text.splitlines()[location.line - 1]
        return _PLAIN.match(line, location.column - 1).group(0) or str(list(key) if isinstance(key, tuple) else key)

    def location(self, path: Sequence[str | int], *, key: bool = False) -> Location:
        """Where the node at `path` (keys and indices from the root) is written.

        With `key`, where its key is written instead of its value.
        """
        if not path:
            lc = getattr(self.data, "lc", None)
            return Location(self.file, lc.line + 1, lc.col + 1) if lc else Location(self.file)
        parent = self.data
        for part in path[:-1]:
            parent = parent[part]
        last = path[-1]
        if isinstance(last, int):
            line, column = parent.lc.item(last)
        else:
            line, column = parent.lc.key(last) if key else parent.lc.value(last)
        return Location(self.file, line + 1, column + 1)


def kind_of(value: Any) -> str:
    """The kind of a YAML value, in words: `a number`, `a text`, `a list`, `a map`, `a boolean`, `nothing`."""
    if value is None:
        return "nothing"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, (int, float)):
        return "a number"
    if isinstance(value, list):
        return "a list"
    return "a map" if isinstance(value, dict) else "a text"


class _CoreResolver(BaseResolver):
    """The core schema of YAML 1.2.2 (section 10.3.2), and nothing else: ruamel would also read dates, `1_000`
    and `0b101`; here they are texts."""

    def __init__(self, version=None, loader=None, loadumper=None):  # as ruamel calls a VersionedResolver
        super().__init__(loadumper if loadumper is not None else loader)

    @property
    def processing_version(self):
        return (1, 2)


for _tag, _pattern, _first in [
    ("null", r"(?:null|Null|NULL|~|)", "nN~"),
    ("bool", r"(?:true|True|TRUE|false|False|FALSE)", "tTfF"),
    ("int", r"(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)", "-+0123456789"),
    ("float", r"(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
              r"|[-+]?(?:\.inf|\.Inf|\.INF)|\.nan|\.NaN|\.NAN)", "-+.0123456789"),
]:
    _CoreResolver.add_implicit_resolver(f"tag:yaml.org,2002:{_tag}", re.compile(_pattern + r"\Z"),
                                        list(_first) + ([""] if _tag == "null" else []))


def _yaml() -> YAML:
    yaml = YAML()  # round-trip
    yaml.Resolver = _CoreResolver
    return yaml


def read(path: str | os.PathLike) -> Source:
    file = os.path.abspath(path)
    with open(file, "rb") as stream:
        data = stream.read()
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as e:
        raise DocumentError(Diagnostic(catalogue.YAML_INVALID, f"not UTF-8: {e.reason} at byte {e.start}",
                                       location=Location(file))) from e
    return loads(text, file)


def loads(text: str, file: str) -> Source:
    """The document of `text`, located as if read from `file` (which need not exist)."""
    try:
        warnings = _check_events(file, text)
        data = _yaml().load(text)
    except MarkedYAMLError as e:
        mark = e.problem_mark
        notes = ((f"{e.context} at line {e.context_mark.line + 1}",)
                 if e.context and e.context_mark else ())
        raise DocumentError(Diagnostic(
            catalogue.YAML_INVALID, e.problem,
            location=Location(file, mark.line + 1, mark.column + 1), notes=notes,
            fix=_flow_hint(text, mark.index))) from e
    return Source(file, data, text, warnings=warnings)


_EXPRESSION = re.compile(r"\$\{[^{}]*\}")


def _flow_hint(text: str, index: int) -> Fix | None:
    """YAML refuses a bare `${...}` in a flow map or list, failing on its `{`: say to quote it (REF-11)."""
    if index < 1 or not text.startswith("${", index - 1):
        return None
    expression = _EXPRESSION.match(text, index - 1)
    return Fix(f'quote it in a flow map or list: "{expression[0] if expression else "${...}"}"')


_TOKEN = re.compile(r"[^\s,\[\]{}]*")
_PLAIN = re.compile(r"[^\s,\[\]{}:#]*")  # a plain scalar that is not a text: no colon


def _check_events(file: str, text: str) -> list[Diagnostic]:
    """Refuse anchors, aliases and tags: each value is written once, at one place, as plain data (FMT-3). Warn of a
    plain text with a colon in flow style, which older readers refuse (FMT-29)."""
    warnings = []
    flow: list[bool] = []  # of each open collection, whether it is in flow style
    for event in _yaml().parse(text):
        if isinstance(event, CollectionStartEvent):
            flow.append(bool(event.flow_style))
        elif isinstance(event, CollectionEndEvent):
            flow.pop()
        elif (isinstance(event, ScalarEvent) and event.style is None and flow and flow[-1]
              and ":" in event.value):
            mark = event.start_mark
            warnings.append(Diagnostic(
                catalogue.YAML_UNQUOTED_COLON,
                f"'{event.value}' has a ':' in a flow map or list, which older YAML readers refuse",
                location=Location(file, mark.line + 1, mark.column + 1), fix=Fix("quote it: '" + event.value.replace("'", "''") + "'")))
        if isinstance(event, AliasEvent):
            what = f"alias '*{event.anchor}'"
        elif getattr(event, "anchor", None):
            what = f"anchor '&{event.anchor}'"
        elif getattr(event, "tag", None):
            # The written form (!!str), not the resolved tag (tag:yaml.org,2002:str).
            written = _TOKEN.match(text, event.start_mark.index).group(0)
            what = f"tag '{written}'"
        else:
            continue
        mark = event.start_mark
        raise DocumentError(Diagnostic(
            catalogue.YAML_UNSUPPORTED, f"{what}: anchors, aliases and tags are not supported",
            location=Location(file, mark.line + 1, mark.column + 1),
            fix=Fix("write the value itself; for an angle in degrees, write ${radians(90)}")))
    return warnings
