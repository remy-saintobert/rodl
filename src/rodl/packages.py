"""ROS 2 packages, their URIs and the packages registering a resource, read from AMENT_PREFIX_PATH only (PKG-6).

No dependency on ament_index_python, which is not on PyPI.
"""
from __future__ import annotations

import difflib
import os
from collections.abc import Mapping, Sequence

from .diagnostics import Diagnostic, Fix, catalogue


class PackageError(Exception):
    """A package could not be resolved; `diagnostic` says why."""

    def __init__(self, diagnostic: Diagnostic):
        super().__init__(diagnostic.message)
        self.diagnostic = diagnostic


class PackageIndex:
    """The packages of a list of ament prefixes; the first prefix wins."""

    def __init__(self, prefixes: Sequence[str]):
        self.prefixes = tuple(prefixes)

    @classmethod
    def from_environment(cls, environ: Mapping[str, str] = os.environ) -> PackageIndex:
        value = environ.get("AMENT_PREFIX_PATH", "")
        return cls([p for p in value.split(os.pathsep) if p])

    def find(self, name: str) -> str:
        """The share directory of package `name`."""
        if not self.prefixes:
            raise PackageError(Diagnostic(
                catalogue.PACKAGE_NO_ENVIRONMENT,
                f"package '{name}' cannot be found: no ROS environment is sourced "
                f"(AMENT_PREFIX_PATH is empty)",
                fix=Fix(f"source /opt/ros/<distro>/setup.bash, or the setup.bash of the "
                        f"workspace that contains '{name}'")))
        known: list[str] = []
        for prefix in self.prefixes:
            index = _index_dir(prefix)
            if os.path.isfile(os.path.join(index, name)):
                return os.path.join(prefix, "share", name)
            if os.path.isdir(index):
                known += os.listdir(index)
        # ROS package names share suffixes (_description...): a high cutoff keeps
        # only names that look like a typo of the one asked.
        close = difflib.get_close_matches(name, known, n=3, cutoff=0.8)
        fix = (f"did you mean: {', '.join(close)}?" if close else
               f"build the workspace that contains '{name}' and source its setup.bash")
        raise PackageError(Diagnostic(
            catalogue.PACKAGE_NOT_FOUND,
            f"package '{name}' not found in AMENT_PREFIX_PATH ({', '.join(self.prefixes)})",
            fix=Fix(fix)))

    def registering(self, resource: str, unreadable: list[OSError]) -> list[tuple[str, str]]:
        """The packages that register `resource`, with their share folder, in the order of the prefixes; a package
        is read in the first prefix that has it (FMT-10). A folder that cannot be listed is added to `unreadable`
        and gives nothing."""
        found: list[tuple[str, str]] = []
        seen: set[str] = set()  # the packages of the prefixes before
        for prefix in self.prefixes:
            found += [(name, os.path.join(prefix, "share", name))
                      for name in _names(os.path.join(os.path.dirname(_index_dir(prefix)), resource), unreadable)
                      if name not in seen]
            seen.update(_names(_index_dir(prefix), unreadable))
        return found

    def resolve(self, uri: str) -> str | None:
        """The path of a `package://` or `file://` URI; None for any other form."""
        if uri.startswith("package://"):
            package, _, rest = uri[len("package://"):].partition("/")
            return os.path.join(self.find(package), *rest.split("/"))
        if uri.startswith("file://"):
            return uri[len("file://"):]
        return None


def _index_dir(prefix: str) -> str:
    return os.path.join(prefix, "share", "ament_index", "resource_index", "packages")


def _names(folder: str, unreadable: list[OSError]) -> list[str]:
    """The names of an ament resource folder, sorted, but hidden ones; none when it does not exist or cannot be
    listed (added to `unreadable`)."""
    if not os.path.isdir(folder):
        return []
    try:
        names = os.listdir(folder)
    except OSError as e:
        unreadable.append(e)
        return []
    return sorted(name for name in names if not name.startswith("."))
