"""ROS 2 packages and the packages registering a resource, read from AMENT_PREFIX_PATH only (PKG-6, FMT-10)."""
import os

import pytest

from rodl.diagnostics import catalogue
from rodl.packages import PackageError, PackageIndex


def make_prefix(root, *packages, rodl=()):
    """An ament prefix with the given packages registered and their share directory, and the names of `rodl`
    registering the resource `rodl`."""
    index = root / "share" / "ament_index" / "resource_index" / "packages"
    index.mkdir(parents=True)
    for name in packages:
        (index / name).touch()
        (root / "share" / name).mkdir()
    if rodl:
        (index.parent / "rodl").mkdir()
        for name in rodl:
            (index.parent / "rodl" / name).touch()
    return str(root)


def test_find_returns_the_share_directory(tmp_path):
    prefix = make_prefix(tmp_path / "ws", "ur_description")
    assert PackageIndex([prefix]).find("ur_description") == os.path.join(prefix, "share", "ur_description")


def test_first_prefix_wins(tmp_path):
    overlay = make_prefix(tmp_path / "overlay", "arm")
    underlay = make_prefix(tmp_path / "underlay", "arm")
    assert PackageIndex([overlay, underlay]).find("arm").startswith(overlay)


def test_a_share_directory_without_index_entry_is_not_a_package(tmp_path):
    prefix = make_prefix(tmp_path / "ws")
    (tmp_path / "ws" / "share" / "stray").mkdir()
    with pytest.raises(PackageError) as caught:
        PackageIndex([prefix]).find("stray")
    d = caught.value.diagnostic
    assert d.code is catalogue.PACKAGE_NOT_FOUND
    assert d.message == f"package 'stray' not found in AMENT_PREFIX_PATH ({prefix})"


def test_unknown_package_names_prefixes_and_close_names(tmp_path):
    prefix = make_prefix(tmp_path / "ws", "robotiq_description", "ur_description")
    with pytest.raises(PackageError) as caught:
        PackageIndex([prefix]).find("robotiq_descriptions")
    d = caught.value.diagnostic
    assert d.code is catalogue.PACKAGE_NOT_FOUND
    assert d.message == f"package 'robotiq_descriptions' not found in AMENT_PREFIX_PATH ({prefix})"
    assert d.fix.message == "did you mean: robotiq_description?"


def test_unknown_package_without_close_name_suggests_sourcing(tmp_path):
    prefix = make_prefix(tmp_path / "ws", "ur_description")
    with pytest.raises(PackageError) as caught:
        PackageIndex([prefix]).find("kuka_lbr")
    d = caught.value.diagnostic
    assert d.code is catalogue.PACKAGE_NOT_FOUND
    assert d.fix.message == "build the workspace that contains 'kuka_lbr' and source its setup.bash"


def test_no_ros_environment_is_explicit():
    with pytest.raises(PackageError) as caught:
        PackageIndex.from_environment({}).find("ur_description")
    d = caught.value.diagnostic
    assert d.code is catalogue.PACKAGE_NO_ENVIRONMENT
    assert d.message == ("package 'ur_description' cannot be found: no ROS environment is sourced "
                         "(AMENT_PREFIX_PATH is empty)")
    assert d.fix.message == ("source /opt/ros/<distro>/setup.bash, or the setup.bash of the workspace that "
                             "contains 'ur_description'")


def test_from_environment_splits_and_skips_empty_entries(tmp_path):
    a = make_prefix(tmp_path / "a", "x")
    b = make_prefix(tmp_path / "b", "y")
    index = PackageIndex.from_environment({"AMENT_PREFIX_PATH": f"{a}{os.pathsep}{os.pathsep}{b}"})
    assert index.prefixes == (a, b)


def test_resolve_package_and_file_uris(tmp_path):
    prefix = make_prefix(tmp_path / "ws", "ur_description")
    index = PackageIndex([prefix])
    assert index.resolve("package://ur_description/meshes/base.stl") == os.path.join(
        prefix, "share", "ur_description", "meshes", "base.stl")
    assert index.resolve("file:///tmp/base.stl") == "/tmp/base.stl"


def test_resolve_leaves_other_uris_to_the_caller(tmp_path):
    index = PackageIndex([make_prefix(tmp_path / "ws")])
    assert index.resolve("https://example.com/base.stl") is None
    assert index.resolve("meshes/base.stl") is None


def test_resolve_unknown_package_raises(tmp_path):
    prefix = make_prefix(tmp_path / "ws")
    with pytest.raises(PackageError) as caught:
        PackageIndex([prefix]).resolve("package://nope/a.stl")
    d = caught.value.diagnostic
    assert d.code is catalogue.PACKAGE_NOT_FOUND
    assert d.message == f"package 'nope' not found in AMENT_PREFIX_PATH ({prefix})"


def share(prefix, name):
    return os.path.join(prefix, "share", name)


def registering(*prefixes):
    """The packages registering `rodl`, asserting every folder could be listed."""
    unreadable = []
    found = PackageIndex(list(prefixes)).registering("rodl", unreadable)
    assert unreadable == []
    return found


def test_registering_lists_the_packages_of_a_resource(tmp_path):
    prefix = make_prefix(tmp_path / "ws", "b_robot", "a_robot", "other", rodl=("b_robot", "a_robot"))
    assert registering(prefix) == [("a_robot", share(prefix, "a_robot")),
                                                          ("b_robot", share(prefix, "b_robot"))]


def test_registering_follows_the_prefixes_and_the_first_wins(tmp_path):
    overlay = make_prefix(tmp_path / "overlay", "arm", rodl=("arm",))
    underlay = make_prefix(tmp_path / "underlay", "arm", "cell", rodl=("arm", "cell"))
    assert registering(overlay, underlay) == [("arm", share(overlay, "arm")),
                                                                     ("cell", share(underlay, "cell"))]


def test_an_overlay_without_the_resource_hides_the_underlay(tmp_path):
    overlay = make_prefix(tmp_path / "overlay", "arm")
    underlay = make_prefix(tmp_path / "underlay", "arm", rodl=("arm",))
    assert registering(overlay, underlay) == []


def test_hidden_markers_are_not_packages(tmp_path):
    prefix = make_prefix(tmp_path / "ws", ".arm", rodl=(".arm",))
    assert registering(prefix) == []


def test_missing_prefixes_and_resources_give_nothing(tmp_path):
    without = make_prefix(tmp_path / "ws", "arm")
    assert registering(str(tmp_path / "missing"), without) == []


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads anything")
@pytest.mark.parametrize("folder", ["rodl", "packages"])
def test_an_unreadable_folder_is_reported_and_skipped(tmp_path, folder):
    overlay = make_prefix(tmp_path / "overlay", "arm", rodl=("arm",))
    underlay = make_prefix(tmp_path / "underlay", "cell", rodl=("cell",))
    locked = os.path.join(overlay, "share", "ament_index", "resource_index", folder)
    os.chmod(locked, 0)
    try:
        unreadable = []
        found = PackageIndex([overlay, underlay]).registering("rodl", unreadable)
    finally:
        os.chmod(locked, 0o755)
    assert ("cell", share(underlay, "cell")) in found
    [error] = unreadable
    assert isinstance(error, PermissionError)
    assert error.filename == locked
