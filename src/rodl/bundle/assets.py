"""Resolve a resource at its writer and place its local dependency tree by content (FMT-21, BND-4); a file of a ROS
package is kept as a reference or copied (FMT-28, BND-31)."""
from __future__ import annotations

import hashlib
import os
import posixpath
import re
import shlex
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

from ..description.nodes import Leaf, Place
from ..diagnostics import Diagnostic, catalogue
from ..packages import PackageError, PackageIndex

PACKAGE_NAME = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")  # REP 144


class Assets:
    def __init__(self, package: str, packages: PackageIndex | None = None, copy: bool = False):
        self.package = package
        self.index = packages if packages is not None else PackageIndex.from_environment()
        self.copy = copy
        self.files: dict[str, bytes] = {}
        self.directories: set[str] = set()
        self.diagnostics: list[Diagnostic] = []
        self.packages: set[str] = set()  # the ROS packages kept as references
        self.missing: set[str] = set()  # the ROS packages not found

    def mesh(self, leaf: Leaf) -> str:
        return self.collect("meshes", leaf.place, leaf.value)

    def file(self, place: Place, name: str) -> str:
        return self.collect("files", place, name)

    def collect(self, kind: str, place: Place, name: str) -> str:
        entry = place.entry
        if name.startswith("package://"):
            found = self._package_file(place, name)
            if found is None:
                return name
            root, path = found
            folder, relative = path.parent, path.name
            label = f"package '{root.name}'"
        else:
            folder = Path(entry.source.file).parent
            root = Path(entry.source.root or folder)
            relative = name
            label = "the registry root"
        group: dict[Path, bytes] = {}
        traversed: set[Path] = set()
        pending = [(folder, relative)]
        try:
            while pending:
                base, relative = pending.pop()
                path, directories = _local(root, label, base, relative)
                if group:
                    traversed.update(directories)
                else:
                    primary = path
                if path in group:
                    continue
                if not path.is_file():
                    raise ValueError(f"resource '{relative}' is not a regular file")
                data = group[path] = path.read_bytes()
                pending.extend((path.parent, child) for child in _companions(path, data))
        except (ValueError, OSError, LookupError, ET.ParseError) as error:
            self.diagnostics.append(Diagnostic(catalogue.BUNDLE_RESOURCE, f"cannot include '{name}': {error}",
                                               location=place.location(), entries=(entry.entry,)))
            return name
        top = Path(os.path.commonpath({p.parent for p in group} | traversed))
        digest = hashlib.sha256()
        for path in sorted(group, key=lambda p: p.relative_to(top).as_posix()):
            digest.update(path.relative_to(top).as_posix().encode() + b"\0" + group[path])
        dest = f"{kind}/{entry.section}/{entry.key.replace('@', '-')}/{digest.hexdigest()[:12]}"
        for path, data in group.items():
            self.files[f"{dest}/{path.relative_to(top)}"] = data
        self.directories.update(f"{dest}/{path.relative_to(top)}" for path in traversed if path != top)
        return f"package://{self.package}/{dest}/{primary.relative_to(top)}"

    def _package_file(self, place: Place, name: str) -> tuple[Path, Path] | None:
        """The share folder and the file of a `package://` name to copy; None when the name is kept or refused."""
        package, _, path = name[len("package://"):].partition("/")
        if not package:
            return self._refuse(place, name, "no package named")
        if not PACKAGE_NAME.fullmatch(package):
            return self._refuse(place, name, f"'{package}' is not a ROS package name")
        if not path or path.startswith("/") or posixpath.normpath(path).split("/")[0] in ("..", "."):
            return self._refuse(place, name, f"'{path}' must be a relative path inside package '{package}'")
        try:
            share = Path(self.index.find(package))
        except PackageError as error:
            if not self.copy:
                self.packages.add(package)
            if package not in self.missing:  # said once per package
                self.missing.add(package)
                code, message = ((catalogue.BUNDLE_PACKAGE_NOT_FOUND,
                                  f"cannot copy '{name}': package '{package}' not found") if self.copy else
                                 (catalogue.BUNDLE_PACKAGE_UNVERIFIED,  # audit.py recognises this message
                                  f"package '{package}' not found: '{name}' is kept unverified"))
                self.diagnostics.append(Diagnostic(code, message, location=place.location(),
                                                   entries=(place.entry.entry,), fix=error.diagnostic.fix))
            return None
        if not (share / path).is_file():
            return self._refuse(place, name, f"'{path}' is not a file of package '{package}'")
        if not self.copy:
            self.packages.add(package)
            return None
        return share, share / path

    def _refuse(self, place: Place, name: str, reason: str) -> None:
        self.diagnostics.append(Diagnostic(catalogue.BUNDLE_RESOURCE, f"cannot include '{name}': {reason}",
                                           location=place.location(), entries=(place.entry.entry,)))


def _local(root: Path, label: str, folder: Path, relative: str) -> tuple[Path, set[Path]]:
    parts = Path(relative)
    if parts.is_absolute():
        raise ValueError(f"'{relative}' must be relative to its writer")
    path = folder
    traversed = {folder}
    for index, part in enumerate(parts.parts):
        path = path.parent if part == ".." else path / part
        if not path.is_relative_to(root):
            raise ValueError(f"'{relative}' leaves {label}")
        if index + 1 < len(parts.parts):
            if path.is_symlink() or not path.is_dir():
                raise ValueError(f"'{relative}' traverses a linked or missing directory")
            traversed.add(path)
    return path, traversed


def _companions(path: Path, data: bytes):
    ext = path.suffix.lower()
    if ext == ".dae":
        for image in ET.fromstring(data).findall(".//{*}image/{*}init_from"):
            value = image.findtext("{*}ref") or image.text or ""
            if value.strip() and not value.strip().startswith("#"):
                yield unquote(value.strip())
    elif ext in (".obj", ".mtl"):
        for line in data.decode("utf-8-sig").splitlines():
            tokens = shlex.split(line, comments=True) if line.lstrip().startswith(
                ("mtllib", "map_", "bump", "disp", "decal", "refl", "norm")) else []
            if tokens and tokens[0] == "mtllib" and ext == ".obj":
                yield from tokens[1:]
            elif len(tokens) > 1 and ext == ".mtl" and (
                    tokens[0].startswith("map_") or tokens[0] in ("bump", "disp", "decal", "refl", "norm")):
                yield tokens[-1]
