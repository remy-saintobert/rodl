"""A selected registry as a self-contained ROS package (BND-1 to BND-7, BND-16)."""
from __future__ import annotations

import dataclasses
import fcntl
import hashlib
import os
import tempfile
from collections.abc import Iterable
from importlib.metadata import version
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from ..description.robot import robot
from ..description.urdf import urdf
from ..diagnostics import Diagnostic, DiagnosticsError, Severity, catalogue
from ..execution.files import files, yaml_text
from ..execution.profiles import deployment
from ..packages import PackageIndex
from ..registry import Registry
from ..registry.index import TrackedRegistry
from .assets import PACKAGE_NAME, Assets
from .package import package_files


@dataclasses.dataclass
class BundleResult:
    name: str
    files: dict[str, bytes] | None
    diagnostics: list[Diagnostic]
    directories: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.files is not None

    def write(self, directory: str | os.PathLike) -> Path:
        """Publish the complete bundle in directory/name. Preserve a previous bundle on failure."""
        if self.files is None:
            raise DiagnosticsError(self.diagnostics)
        parent = Path(directory).absolute()
        dest = parent / self.name
        try:
            parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=parent) as tmp:
                stage = Path(tmp) / "new"
                for name in self.directories:
                    (stage / name).mkdir(parents=True, exist_ok=True)
                for name, data in self.files.items():
                    target = stage / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(data)
                fd = os.open(parent, os.O_RDONLY)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                    previous = Path(tmp) / "old"
                    try:
                        if os.path.lexists(dest):
                            if not _owned(dest, self.name):
                                raise ValueError(f"'{dest}' contains files outside the generated bundle")
                            dest.rename(previous)
                        stage.rename(dest)
                    finally:
                        if previous.exists() and not dest.exists():
                            previous.rename(dest)
                finally:
                    os.close(fd)
        except (ValueError, OSError) as exc:
            raise DiagnosticsError([Diagnostic(catalogue.BUNDLE_DESTINATION, str(exc))]) from exc
        return dest


def _owned(folder: Path, name: str) -> bool:
    if folder.is_symlink() or not folder.is_dir():
        return False
    manifest = folder / "manifest.yaml"
    if manifest.is_symlink() or not manifest.is_file():
        return False
    try:
        data = YAML(typ="safe").load(manifest.read_bytes())
    except (UnicodeError, YAMLError):
        return False
    if not isinstance(data, dict) or data.get("package") != name or not isinstance(data.get("sha256"), dict):
        return False
    for path in folder.rglob("*"):
        if path.is_symlink():
            return False
        if path.is_dir() or path == manifest:
            continue
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != data["sha256"].get(
                str(path.relative_to(folder))):
            return False
    return True


def generate_bundle(registry: Registry, name: str, *, instances: Iterable[str] | None = None,
                    deployments: Iterable[str] | None = None, copy_packages: bool = False,
                    packages: PackageIndex | None = None) -> BundleResult:
    """Generate all instances and deployments unless either selection is supplied. The files of ROS packages are
    found in `packages`, by default AMENT_PREFIX_PATH, and kept as references unless `copy_packages`."""
    if not PACKAGE_NAME.fullmatch(name):
        return BundleResult(name, None, [Diagnostic(catalogue.BUNDLE_INVALID_NAME, f"invalid ROS package name '{name}'")])
    whole = instances is None and deployments is None
    units = set(registry.entries["instances"] if whole else instances or ())
    runs = sorted(set(registry.entries["deployments"] if whole else deployments or ()))
    inputs = TrackedRegistry(registry)
    assets = Assets(name, packages, copy_packages)
    found: list[Diagnostic] = []
    output = {}
    versions = {}
    for key in runs:
        run, more = deployment(inputs, key)
        found.extend(more)
        if run is None:
            continue
        units.add(run.robot.name)
        folder = f"deployments/{key}"
        texts, more = files(run, assets.mesh, assets.file, f"package://{name}/{folder}/controllers.yaml")
        found.extend(more)
        output.update({f"{folder}/{p}": value.encode() for p, value in texts.items()})
    for key in sorted(units):
        model, more = robot(inputs, key)
        found.extend(more)
        if model is not None:
            versions[key] = model.version
            output[f"instances/{key}.urdf"] = urdf(model, assets.mesh).encode()
    found = list(dict.fromkeys(registry.errors(inputs.used) + found + assets.diagnostics))
    if any(d.severity is Severity.ERROR for d in found):
        return BundleResult(name, None, found)
    output.update(package_files(name, assets.packages))
    output.update(assets.files)
    sources: dict[str, dict[str, str]] = {}
    for entry in sorted(inputs.used, key=lambda e: (e.section, e.key)):
        text = registry.entries[entry.section][entry.key].source.text
        sources.setdefault(entry.section, {})[entry.key] = hashlib.sha256(text.encode()).hexdigest()
    manifest = {"schema": 1, "package": name, "generator": version("rodl"), "instances": versions,
                "deployments": runs, "inputs": sources,
                **({"packages": sorted(assets.packages)} if assets.packages else {}),
                "sha256": {p: hashlib.sha256(output[p]).hexdigest() for p in sorted(output)}}
    output["manifest.yaml"] = yaml_text(manifest).encode()
    return BundleResult(name, output, found, tuple(sorted(assets.directories)))
