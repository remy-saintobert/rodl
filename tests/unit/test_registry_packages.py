"""Roots from the ament index: the share folders of the packages registering the resource `rodl`, read after the
folders given (FMT-9, FMT-10, FMT-11)."""
import os

import pytest

from rodl.diagnostics import DiagnosticsError, Location, Related, Severity, catalogue
from rodl.packages import PackageIndex
from rodl.registry import read

ARM = "schema: 1\ncomponents:\n  arm@1.0.0:\n    mass: 4.0\n"
CELL = "schema: 1\ninstances:\n  cell: {}\n"


def prefix_with(root, files, registered=("arm",)):
    """A prefix whose packages `registered` register `rodl`, with `files` (path below the prefix -> text)."""
    index = root / "share" / "ament_index" / "resource_index"
    (index / "packages").mkdir(parents=True)
    (index / "rodl").mkdir()
    for name in registered:
        (index / "packages" / name).touch()
        (index / "rodl" / name).touch()
    for path, text in files.items():
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text(text, encoding="utf-8")
    return str(root)


def test_a_package_registering_rodl_is_a_root(tmp_path):
    prefix = prefix_with(tmp_path / "install", {"share/arm/models/arm.rodl.yaml": ARM})
    registry = read([], packages=PackageIndex([prefix]))
    assert registry.diagnostics == []
    assert registry.entries["components"]["arm@1.0.0"].location == Location(
        os.path.join(prefix, "share", "arm", "models", "arm.rodl.yaml"), 3, 3)


def test_folders_are_read_before_packages(tmp_path):
    prefix = prefix_with(tmp_path / "install", {"share/arm/arm.rodl.yaml": ARM})
    folder = tmp_path / "robots"
    folder.mkdir()
    (folder / "arm.rodl.yaml").write_text(ARM, encoding="utf-8")
    [d] = read([folder], packages=PackageIndex([prefix])).diagnostics
    assert d.code is catalogue.REGISTRY_DEFINED_TWICE
    assert d.location.file == str(folder / "arm.rodl.yaml")
    assert d.also == (Related(Location(os.path.join(prefix, "share", "arm", "arm.rodl.yaml"), 3, 3),
                              "also defined here"),)


def test_a_link_to_a_file_in_a_package_is_followed(tmp_path):
    prefix = prefix_with(tmp_path / "install", {})
    target = tmp_path / "src" / "arm.rodl.yaml"
    target.parent.mkdir()
    target.write_text(ARM, encoding="utf-8")
    link = tmp_path / "install" / "share" / "arm" / "arm.rodl.yaml"
    link.parent.mkdir(parents=True)
    link.symlink_to(target)
    registry = read([], packages=PackageIndex([prefix]))
    assert registry.diagnostics == []
    assert registry.entries["components"]["arm@1.0.0"].location == Location(str(link), 3, 3)


def test_the_same_package_reached_as_a_folder_is_one_file(tmp_path):
    prefix = prefix_with(tmp_path / "install", {"share/arm/arm.rodl.yaml": ARM})
    [d] = read([os.path.join(prefix, "share", "arm")], packages=PackageIndex([prefix])).diagnostics
    assert d.code is catalogue.REGISTRY_DEFINED_TWICE
    assert d.notes[0].startswith("both paths are the same file")


def test_a_marker_without_its_folder(tmp_path):
    prefix = prefix_with(tmp_path / "install", {})
    registry = read([], packages=PackageIndex([prefix]))
    [d] = registry.diagnostics
    folder = os.path.join(prefix, "share", "arm")
    assert d.code is catalogue.REGISTRY_ROOT_NOT_FOUND
    assert d.message == f"package 'arm' registers rodl but has no folder '{folder}'"
    assert d.location == Location(folder)
    assert d.entries == ()
    assert not registry.ok()


def test_an_index_without_prefix_warns(tmp_path):
    (tmp_path / "arm.rodl.yaml").write_text(ARM, encoding="utf-8")
    registry = read([tmp_path], packages=PackageIndex([]))
    assert list(registry.entries["components"]) == ["arm@1.0.0"]
    [d] = registry.diagnostics
    assert d.code is catalogue.REGISTRY_NO_ROS_ENVIRONMENT
    assert d.severity is Severity.WARNING
    assert d.message == "no package is read: AMENT_PREFIX_PATH is empty"
    assert d.location is None
    assert d.fix.message == "source /opt/ros/<distro>/setup.bash, or the setup.bash of your workspace"
    assert registry.ok()


def test_without_an_index_the_environment_is_not_read(tmp_path, monkeypatch):
    prefix = prefix_with(tmp_path / "install", {"share/arm/arm.rodl.yaml": ARM})
    monkeypatch.setenv("AMENT_PREFIX_PATH", prefix)
    folder = tmp_path / "robots"
    folder.mkdir()
    (folder / "cell.rodl.yaml").write_text("schema: 1\ninstances:\n  cell: {}\n", encoding="utf-8")
    registry = read([folder])
    assert registry.diagnostics == []
    assert list(registry.entries["components"]) == []
    assert list(registry.entries["instances"]) == ["cell"]


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_resource_folder_is_unreadable(tmp_path):
    overlay = prefix_with(tmp_path / "overlay", {"share/arm/arm.rodl.yaml": ARM})
    underlay = prefix_with(tmp_path / "underlay", {"share/cell/cell.rodl.yaml": CELL}, registered=("cell",))
    locked = os.path.join(overlay, "share", "ament_index", "resource_index", "rodl")
    os.chmod(locked, 0)
    try:
        registry = read([], packages=PackageIndex([overlay, underlay]))
    finally:
        os.chmod(locked, 0o755)
    [d] = registry.diagnostics
    assert d.code is catalogue.FILE_UNREADABLE
    assert d.message == "cannot read: Permission denied"
    assert d.location == Location(locked)
    assert d.entries == ()
    assert list(registry.entries["instances"]) == ["cell"]
    assert not registry.ok()


def test_errors_raised_show_files_from_their_package(tmp_path):
    prefix = prefix_with(tmp_path / "install", {"share/arm/arm.rodl.yaml": "schema: 3\n"})
    registry = read([], packages=PackageIndex([prefix]))
    assert registry.prefixes == (prefix,)
    with pytest.raises(DiagnosticsError) as error:
        registry.raise_for_errors()
    assert "  --> arm/arm.rodl.yaml:1:9" in str(error.value)
