"""A registry read from its roots: every `*.rodl.yaml` below them, its entries indexed by section and key
(FMT-1, FMT-4, FMT-6 to FMT-8, FMT-11 to FMT-15, FMT-17, FMT-26).

Nothing is copied or imported: the files are read where they are. The contents of entries are not checked here.
"""
from __future__ import annotations

import dataclasses
import difflib
import os
from collections.abc import Iterable
from typing import Any

from ..diagnostics import Diagnostic, DiagnosticsError, Entry, Fix, Location, Related, Severity, catalogue
from ..packages import PackageIndex
from ..versions import Ref, is_name
from . import documents
from .documents import Source, kind_of

SECTIONS = ("components", "assemblies", "instances", "drivers", "profiles", "deployments")
_NAMED = ("instances", "deployments")  # keyed by a name; the other sections by name@version
_FIELDS = ("schema",) + SECTIONS
_SUFFIX = ".rodl.yaml"


@dataclasses.dataclass(frozen=True)
class RawEntry:
    """An entry as written, not checked: its section, its key, its data and the file it was found in."""
    section: str
    key: str
    data: Any
    source: Source

    @property
    def location(self) -> Location:
        return self.source.location([self.section, self.key], key=True)

    @property
    def entry(self) -> Entry:
        return Entry(self.section, self.key)


@dataclasses.dataclass
class Registry:
    """The entries by section and key, as written; when one is defined twice, the first found. `prefixes`: the
    ament prefixes read for packages."""
    entries: dict[str, dict[str, RawEntry]] = dataclasses.field(
        default_factory=lambda: {section: {} for section in SECTIONS})
    diagnostics: list[Diagnostic] = dataclasses.field(default_factory=list)
    prefixes: tuple[str, ...] = ()

    def lookup(self, section: str, key: str) -> RawEntry | None:
        """Look up one input used by a resolver."""
        return self.entries[section].get(key)

    def errors(self, entries: Iterable[Entry] | None = None) -> list[Diagnostic]:
        """The errors; with `entries`, those of the whole reading and those of the entries given (FMT-26)."""
        errors = [d for d in self.diagnostics if d.severity is Severity.ERROR]
        if entries is None:
            return errors
        asked = set(entries)
        return [d for d in errors if not d.entries or asked.intersection(d.entries)]

    def ok(self, entries: Iterable[Entry] | None = None) -> bool:
        return not self.errors(entries)

    def raise_for_errors(self, entries: Iterable[Entry] | None = None) -> None:
        """Raise DiagnosticsError with the errors of `errors(entries)`, if any."""
        errors = self.errors(entries)
        if errors:
            raise DiagnosticsError(errors, self.prefixes)


class TrackedRegistry(Registry):
    """Share a registry's entries while tracking the ones opened by a resolver."""

    def __init__(self, source: Registry):
        super().__init__(source.entries, source.diagnostics, source.prefixes)
        self.used: set[Entry] = set()

    def lookup(self, section: str, key: str) -> RawEntry | None:
        raw = super().lookup(section, key)
        if raw is not None:
            self.used.add(raw.entry)
        return raw


def read(folders: Iterable[str | os.PathLike], packages: PackageIndex | None = None) -> Registry:
    """The registry of the files below `folders`, in the order given, then below the share folders of the
    packages of `packages` that register `rodl` (FMT-9, FMT-10)."""
    registry = Registry(prefixes=packages.prefixes if packages is not None else ())
    roots = []
    for folder in folders:
        root = os.path.abspath(folder)
        if os.path.isdir(root):
            roots.append(root)
        else:
            what = "is not a folder" if os.path.exists(root) else "does not exist"
            registry.diagnostics.append(Diagnostic(catalogue.REGISTRY_ROOT_NOT_FOUND, f"root '{root}' {what}",
                                                   location=Location(root)))
    if packages is not None and not packages.prefixes:
        registry.diagnostics.append(Diagnostic(
            catalogue.REGISTRY_NO_ROS_ENVIRONMENT, "no package is read: AMENT_PREFIX_PATH is empty",
            fix=Fix("source /opt/ros/<distro>/setup.bash, or the setup.bash of your workspace")))
    unreadable: list[OSError] = []
    registering = packages.registering("rodl", unreadable) if packages is not None else []
    registry.diagnostics += [_unreadable(e.filename, e) for e in unreadable]
    for package, root in registering:
        if os.path.isdir(root):
            roots.append(root)
        else:
            registry.diagnostics.append(Diagnostic(
                catalogue.REGISTRY_ROOT_NOT_FOUND, f"package '{package}' registers rodl but has no folder '{root}'",
                location=Location(root)))
    found: dict[Entry, list[RawEntry]] = {}
    for root in roots:
        for file in _files(root, registry.diagnostics):
            for raw in _read_file(file, root, registry.diagnostics):
                found.setdefault(raw.entry, []).append(raw)
    for entry, raws in found.items():
        registry.entries[entry.section][entry.key] = raws[0]
        if len(raws) > 1:
            registry.diagnostics.append(_defined_twice(entry, raws))
    return registry


def _files(folder: str, diagnostics: list[Diagnostic]) -> Iterable[str]:
    """The source files below `folder`, sorted; hidden names and links to folders skipped (FMT-1, FMT-4)."""
    try:
        with os.scandir(folder) as listing:
            names = sorted((e.name, e.is_dir(follow_symlinks=False), e.is_symlink() and e.is_dir())
                           for e in listing)
    except OSError as e:
        diagnostics.append(_unreadable(folder, e))
        return
    for name, is_folder, links_to_folder in names:
        path = os.path.join(folder, name)
        if name.startswith(".") or links_to_folder:
            continue
        if is_folder:
            yield from _files(path, diagnostics)
        elif name.endswith(_SUFFIX):
            yield path


def _unreadable(path: str, error: OSError) -> Diagnostic:
    return Diagnostic(catalogue.FILE_UNREADABLE, f"cannot read: {error.strerror}", location=Location(path))


def _read_file(file: str, root: str, diagnostics: list[Diagnostic]) -> list[RawEntry]:
    """The entries of a file with a good key; its errors concern the whole reading (FMT-11)."""
    try:
        source = documents.read(file)
    except OSError as e:
        diagnostics.append(_unreadable(file, e))
        return []
    except documents.DocumentError as e:
        diagnostics.append(e.diagnostic)
        return []
    source.root = root
    diagnostics.extend(source.warnings)
    data = source.data
    if not isinstance(data, dict):
        diagnostics.append(Diagnostic(catalogue.FILE_NOT_A_MAP, f"a file is a map of fields: found {kind_of(data)}",
                                      location=source.location([])))
        return []
    if "schema" not in data:
        diagnostics.append(Diagnostic(catalogue.FILE_UNSUPPORTED_SCHEMA, "no 'schema': expected 'schema: 1'",
                                      location=source.location([])))
        return []
    schema = data["schema"]
    if type(schema) is not int or schema != 1:
        diagnostics.append(Diagnostic(catalogue.FILE_UNSUPPORTED_SCHEMA,
                                      f"unsupported schema {_written(schema)}: expected 'schema: 1'",
                                      location=source.location(["schema"])))
        return []
    raws = []
    for field, value in data.items():
        if field == "schema":
            continue
        if field not in SECTIONS:
            near = difflib.get_close_matches(str(field), _FIELDS, n=1)
            diagnostics.append(Diagnostic(catalogue.FILE_UNKNOWN_FIELD, f"unknown field '{field}'",
                                          location=source.location([field], key=True),
                                          fix=Fix(f"did you mean '{near[0]}'?") if near else None))
        elif not isinstance(value, dict):
            diagnostics.append(Diagnostic(catalogue.FILE_INVALID_SECTION,
                                          f"'{field}' is a map of entries: found {kind_of(value)}",
                                          location=source.location([field], key=True)))
        else:
            for key in value:
                problem = _key_problem(field, key, key if isinstance(key, str) else source.written([field, key]))
                if problem:
                    diagnostics.append(Diagnostic(catalogue.REGISTRY_INVALID_KEY, problem,
                                                  location=source.location([field, key], key=True)))
                else:
                    raws.append(RawEntry(field, key, value[key], source))
    return raws


def _key_problem(section: str, key: Any, written: str) -> str | None:
    """Why `key` (`written` in the file) cannot key an entry of `section`, or None (FMT-18, FMT-20)."""
    text = key if isinstance(key, str) else written
    if section in _NAMED:
        if isinstance(key, str) and is_name(key):  # `true:` is a boolean, not the name `True`
            return None
        return (f"'{text}' is not a name: an entry of {section} is named, without version; "
                "a name starts with a letter, then letters, digits, '_' or '-'")
    try:
        Ref.parse(text)
    except ValueError as e:
        return str(e)
    return None


def _written(value: Any) -> str:
    """A scalar as YAML writes it."""
    if isinstance(value, str):
        return f"'{value}'"
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _defined_twice(entry: Entry, raws: list[RawEntry]) -> Diagnostic:
    """One diagnostic for an entry found more than once, at the first place found (FMT-14)."""
    first, *others = raws
    real = [os.path.realpath(raw.source.file) for raw in raws]
    shared = sorted({path for path in real if real.count(path) > 1})
    if shared:
        notes = (f"both paths are the same file {', '.join(shared)}: "
                 "two roots overlap, or a link points into its own root",)
        fix = Fix("give roots that do not overlap, or remove the link")
    else:
        notes = ()
        fix = Fix("keep one: files never override each other; a change is a new version")
    return Diagnostic(catalogue.REGISTRY_DEFINED_TWICE,
                      f"{entry.section} '{entry.key}' is defined {len(raws)} times",
                      location=first.location,
                      also=tuple(Related(raw.location, "also defined here") for raw in others),
                      entries=(entry,), notes=notes, fix=fix)
