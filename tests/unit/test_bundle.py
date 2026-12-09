"""Generate and install a self-contained bundle (FMT-21, CMP-9, REF-3, REF-10, BND-1 to BND-7, BND-16, BND-21 to BND-23, FMT-28, BND-31)."""
import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from rodl.bundle import generate_bundle
from rodl.diagnostics import DiagnosticsError
from rodl.packages import PackageIndex
from rodl.registry import read

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
SOURCE = """schema: 1
components:
  body@1.2.0:
    links:
      base:
        visuals: {shape: {geometry: {mesh: {file: art/base.obj}}}}
assemblies:
  rig@1.0.0:
    mounts: {main: {component: body@1.2.0}}
instances:
  unit: {version: 2.0.0, assembly: rig@1.0.0}
"""


def asset_registry(root):
    root.mkdir()
    (root / "model.rodl.yaml").write_text(SOURCE)
    (root / "art").mkdir()
    (root / "art/base.obj").write_text("mtllib paint.mtl\n")
    (root / "art/paint.mtl").write_text("map_Kd ../texture.png\n")
    (root / "texture.png").write_bytes(b"pixel")
    return read([root])


def test_mesh_group_hash_and_output_are_independent_of_source_location(tmp_path):
    a = generate_bundle(asset_registry(tmp_path / "a"), "factory")
    b = generate_bundle(asset_registry(tmp_path / "b"), "factory")
    assert a.ok and a.files == b.files
    digest = hashlib.sha256(b"art/base.obj\0mtllib paint.mtl\nart/paint.mtl\0map_Kd ../texture.png\ntexture.png\0pixel")
    folder = f"meshes/components/body-1.2.0/{digest.hexdigest()[:12]}/"
    assert a.files[folder + "texture.png"] == b"pixel"
    assert ("package://factory/" + folder + "art/base.obj").encode() in a.files["instances/unit.urdf"]
    manifest = YAML(typ="safe").load(a.files["manifest.yaml"])
    assert manifest["instances"] == {"unit": "2.0.0"}
    assert manifest["inputs"]["components"]["body@1.2.0"] == hashlib.sha256(SOURCE.encode()).hexdigest()
    assert manifest["sha256"] == {p: hashlib.sha256(v).hexdigest() for p, v in a.files.items() if p != "manifest.yaml"}
    assert str(tmp_path).encode() not in a.files["manifest.yaml"]


@pytest.mark.parametrize("reference", ["../../outside.png", "missing.png", "/outside.png"])
def test_failed_asset_is_located_and_preserves_previous_bundle(tmp_path, reference):
    root = tmp_path / "registry"
    registry = asset_registry(root)
    output = generate_bundle(registry, "factory").write(tmp_path)
    before = (output / "manifest.yaml").read_bytes()
    (root / "art/paint.mtl").write_text("map_Kd " + reference)
    bad = generate_bundle(registry, "factory")
    assert bad.files is None
    [error] = bad.diagnostics
    assert error.code.name == "bundle.resource"
    assert error.location.file == str(root / "model.rodl.yaml")
    with pytest.raises(DiagnosticsError):
        bad.write(tmp_path)
    assert (output / "manifest.yaml").read_bytes() == before


def test_a_symlinked_document_reads_assets_where_installed(tmp_path):
    root = tmp_path / "install"
    asset_registry(root)
    src = root / "model.rodl.yaml"
    src.rename(tmp_path / "source.yaml")
    src.symlink_to(tmp_path / "source.yaml")
    assert generate_bundle(read([root]), "factory").ok


def test_select_replace_and_refuse_unrelated_output(tmp_path):
    registry = read([EXAMPLES / "registry"])
    selected = generate_bundle(registry, "factory", deployments=["cell_07_real"])
    assert selected.ok
    folder = selected.write(tmp_path)
    assert (folder / "deployments/cell_07_real/drivers.yaml").is_file()
    assert (folder / "instances/cell_07.urdf").is_file()
    assert len(list((folder / "deployments").iterdir())) == 1
    assert not (folder / "files").exists()
    empty = generate_bundle(registry, "factory", instances=[])
    empty.write(tmp_path)
    assert not (folder / "deployments").exists()
    (folder / "manifest.yaml").unlink()
    with pytest.raises(DiagnosticsError) as caught:
        selected.write(tmp_path)
    assert caught.value.diagnostics[0].code.name == "bundle.destination"
    assert not (folder / "deployments").exists()


def rig_input(tmp_path):
    extra = tmp_path / "extra"
    extra.mkdir()
    (extra / "rig.rodl.yaml").write_text("""schema: 1
instances:
  rig: {version: 1.0.0, assembly: sensor_rig@1.0.0}
deployments:
  sensor_rig_real: {instance: rig, profile: sensor_rig_real@1.0.0}
""")
    return extra


def test_whole_example_matches_committed_metadata_and_copies_driver_files(tmp_path):
    result = generate_bundle(read([EXAMPLES / "registry", rig_input(tmp_path)]), "factory")
    assert result.ok, result.diagnostics
    yaml = YAML(typ="safe")
    for path in (EXAMPLES / "bundle").rglob("*.yaml"):
        assert yaml.load(result.files[str(path.relative_to(EXAMPLES / "bundle"))]) == yaml.load(path.read_bytes())
    [asset] = [p for p in result.files if p.startswith("files/drivers/realsense-1.0.0/")]
    assert result.files[asset] == (EXAMPLES / "registry/config/d435i_high_density.json").read_bytes()
    assert any(("package://factory/" + asset).encode() in data for data in result.files.values())


@pytest.mark.parametrize("name", ["../elsewhere", "A package"])
def test_invalid_package_name(name):
    result = generate_bundle(read([]), name)
    assert result.files is None
    assert result.diagnostics[0].code.name == "bundle.invalid-name"


@pytest.mark.parametrize("symlink", [False, True])
def test_colcon_install_resolves_deployment_paths(tmp_path, symlink):
    if not os.environ.get("ROS_DISTRO"):
        pytest.skip("requires a ROS installation")
    extra = rig_input(tmp_path)
    examples = tmp_path / "registry"
    shutil.copytree(EXAMPLES / "registry", examples)
    parts = examples / "parts.rodl.yaml"
    parts.write_text(parts.read_text().replace("cylinder: {radius: 0.08, length: 0.1}", "mesh: {file: arm.stl}", 1))
    (examples / "arm.stl").write_bytes(b"solid arm\nendsolid arm\n")
    (extra / "hardware.rodl.yaml").write_text("""schema: 1
deployments:
  cell_files:
    instance: cell_07
    profile: picking_cell_real@1.0.0
    drivers:
      arm: {ros2_control: {main: {parameters: {script: "${file:recipe.txt}"}}}}
""")
    (extra / "recipe.txt").write_text("hardware recipe")
    registry = read([examples, extra])
    result = generate_bundle(registry, "factory", deployments=["cell_07_gazebo", "sensor_rig_real", "cell_files"])
    assert result.ok, result.diagnostics
    folder = result.write(tmp_path / "src")
    subprocess.run(["colcon", "build", "--base-paths", str(folder), *(["--symlink-install"] if symlink else [])],
                   cwd=tmp_path, check=True, stdout=subprocess.PIPE)
    share = tmp_path / "install/factory/share/factory"
    for path, data in result.files.items():
        assert (folder / path).read_bytes() == data
        if path == "deployments/cell_files/robot.urdf":
            assert b"package://factory/files/deployments/cell_files/" in data
            assert b"package://factory/meshes/" in data
        if path.startswith("deployments/") and path.endswith(".urdf"):
            data = data.replace(b"package://factory/files/", (str(share) + "/files/").encode())
        elif path.startswith("deployments/"):
            data = data.replace(b"package://factory/", (str(share) + "/").encode())
        if path != "CMakeLists.txt":
            assert (share / path).read_bytes() == data


def test_regeneration_preserves_a_locally_edited_package(tmp_path):
    result = generate_bundle(asset_registry(tmp_path / "assets"), "factory")
    folder = result.write(tmp_path)
    package = folder / "package.xml"
    package.write_text("local edits")
    with pytest.raises(DiagnosticsError):
        result.write(tmp_path)
    assert package.read_text() == "local edits"


def test_dae_image_references_keep_layout_and_ignore_internal_surface_names(tmp_path):
    root = tmp_path / "assets"
    asset_registry(root)
    source = root / "model.rodl.yaml"
    source.write_text(SOURCE.replace("base.obj", "base.dae"))
    (root / "art/base.dae").write_text("""<COLLADA xmlns="urn:collada">
      <library_images><image id="paint"><init_from>../texture.png</init_from></image></library_images>
      <surface><init_from>paint</init_from></surface></COLLADA>""")
    result = generate_bundle(read([root]), "factory")
    assert result.ok
    assert {Path(p).name for p in result.files if p.startswith("meshes/")} == {"base.dae", "texture.png"}


def test_selected_output_uses_only_its_dependency_errors(tmp_path):
    root = tmp_path / "assets"
    asset_registry(root)
    (root / "unused.rodl.yaml").write_text("schema: 1\ninstances: {unused: {version: 1.0.0, assembly: rig@1.0.0}}\n")
    (root / "duplicate.rodl.yaml").write_text((root / "unused.rodl.yaml").read_text())
    registry = read([root])
    assert generate_bundle(registry, "factory", instances=["unit"]).ok
    assert not generate_bundle(registry, "factory", instances=["unused"]).ok
    assert not generate_bundle(registry, "factory").ok


def test_referenced_resource_cannot_traverse_a_directory_link(tmp_path):
    root = tmp_path / "assets"
    asset_registry(root)
    elsewhere = tmp_path / "elsewhere"
    (root / "art").rename(elsewhere)
    (root / "art").symlink_to(elsewhere, target_is_directory=True)
    result = generate_bundle(read([root]), "factory")
    assert result.files is None
    assert result.diagnostics[0].code.name == "bundle.resource"


def test_default_generation_only_blocks_on_used_components(tmp_path):
    root = tmp_path / "assets"
    asset_registry(root)
    duplicate = "schema: 1\ncomponents: {other@1.0.0: {links: {base: {}}}}\n"
    for filename in ["a.rodl.yaml", "b.rodl.yaml"]:
        (root / filename).write_text(duplicate)
    assert generate_bundle(read([root]), "factory").ok
    (root / "b.rodl.yaml").write_text(SOURCE)
    invalid = generate_bundle(read([root]), "factory")
    assert not invalid.ok
    assert any(d.entries and d.entries[0].key == "body@1.2.0" for d in invalid.diagnostics)


def test_manifest_records_selected_and_inherited_inputs_and_package_metadata(tmp_path):
    from importlib.metadata import version
    import xml.etree.ElementTree as ET

    root = tmp_path / "assets"
    asset_registry(root)
    p = root / "model.rodl.yaml"
    text = SOURCE.replace("  rig@1.0.0:", "  base_rig@1.0.0:").replace(
        "instances:\n", "  rig@1.0.0: {extends: base_rig@1.0.0}\ninstances:\n")
    p.write_text(text + """profiles:
  bare@1.0.0: {assembly: rig@1.0.0, drivers: {main: {driver: none}}}
deployments:
  chosen: {instance: unit, profile: bare@1.0.0}
  other: {instance: unit, profile: bare@1.0.0}
""")
    result = generate_bundle(read([root]), "factory", deployments=["chosen"])
    assert result.ok, result.diagnostics
    manifest = YAML(typ="safe").load(result.files["manifest.yaml"])
    assert manifest["generator"] == version("rodl")
    assert manifest["deployments"] == ["chosen"]
    assert set(manifest["inputs"]["assemblies"]) == {"base_rig@1.0.0", "rig@1.0.0"}
    assert set(manifest["inputs"]["deployments"]) == {"chosen"}
    package = ET.fromstring(result.files["package.xml"])
    assert package.findtext("name") == "factory"
    assert package.findtext("version") == "0.0.0"
    assert package.findtext("maintainer") == package.findtext("license") == "Unspecified"
    assert package.find("maintainer").get("email") == "unspecified@example.invalid"
    assert package.findtext("buildtool_depend") == "ament_cmake"


def test_unknown_dae_encoding_returns_a_located_diagnostic(tmp_path):
    root = tmp_path / "assets"
    asset_registry(root)
    (root / "model.rodl.yaml").write_text(SOURCE.replace("base.obj", "base.dae"))
    (root / "art/base.dae").write_bytes(b'<?xml version="1.0" encoding="unknown-rodl-encoding"?><COLLADA/>')
    result = generate_bundle(read([root]), "factory")
    assert result.files is None
    [error] = result.diagnostics
    assert error.code.name == "bundle.resource"
    assert error.location.file == str(root / "model.rodl.yaml")


@pytest.mark.parametrize("reference", ["../art/paint.mtl", "empty/../paint.mtl"])
def test_copied_obj_can_open_the_material_at_its_written_path(tmp_path, reference):
    root = tmp_path / "assets"
    registry = asset_registry(root)
    (root / "art/empty").mkdir()
    (root / "art/base.obj").write_text("mtllib " + reference)
    (root / "art/paint.mtl").write_text("newmtl paint")
    folder = generate_bundle(registry, "factory").write(tmp_path)
    [mesh] = list(folder.rglob("base.obj"))
    material = mesh.read_text().removeprefix("mtllib ")
    assert (mesh.parent / material).read_text() == "newmtl paint"


def test_an_interrupted_publication_restores_the_old_package(tmp_path, monkeypatch):
    result = generate_bundle(asset_registry(tmp_path / "assets"), "factory")
    folder = result.write(tmp_path)
    manifest = (folder / "manifest.yaml").read_bytes()
    rename = Path.rename

    def interrupt_publish(path, target):
        if target == folder and path.name == "new":
            raise KeyboardInterrupt
        return rename(path, target)

    monkeypatch.setattr(Path, "rename", interrupt_publish)
    with pytest.raises(KeyboardInterrupt):
        result.write(tmp_path)
    assert (folder / "manifest.yaml").read_bytes() == manifest


# Files of ROS packages (FMT-28, CMP-9, BND-22, BND-23, BND-31).

PACKAGE_SOURCE = """schema: 1
components:
  body@1.2.0:
    links:
      base:
        visuals: {shape: {geometry: {mesh: {file: "FILE"}}}}
        collisions: {shape: {geometry: {mesh: {file: "FILE"}}}}
assemblies:
  rig@1.0.0:
    mounts: {main: {component: body@1.2.0}}
instances:
  unit: {version: 2.0.0, assembly: rig@1.0.0}
"""
DAE = (b'<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema"><library_images>'
       b'<image id="paint"><init_from>arm.png</init_from></image></library_images></COLLADA>')


def vendor_prefix(tmp_path):
    """An ament prefix holding the package `vendor`: a mesh with its texture, and a configuration file."""
    prefix = tmp_path / "prefix"
    index = prefix / "share/ament_index/resource_index/packages"
    index.mkdir(parents=True)
    (index / "vendor").touch()
    share = prefix / "share/vendor"
    (share / "meshes").mkdir(parents=True)
    (share / "meshes/arm.dae").write_bytes(DAE)
    (share / "meshes/arm.png").write_bytes(b"pixel")
    (share / "config").mkdir()
    (share / "config/recipe.txt").write_text("vendor recipe")
    return prefix


def package_registry(root, file="package://vendor/meshes/arm.dae"):
    root.mkdir()
    (root / "model.rodl.yaml").write_text(PACKAGE_SOURCE.replace("FILE", file))
    return read([root])


def test_a_package_mesh_stays_a_reference(tmp_path):
    index = PackageIndex([str(vendor_prefix(tmp_path))])
    result = generate_bundle(package_registry(tmp_path / "registry"), "factory", packages=index)
    assert result.ok, result.diagnostics
    assert result.diagnostics == []
    assert b'filename="package://vendor/meshes/arm.dae"' in result.files["instances/unit.urdf"]
    assert not any(path.startswith("meshes/") for path in result.files)
    assert b"<depend>vendor</depend>" in result.files["package.xml"]
    assert YAML(typ="safe").load(result.files["manifest.yaml"])["packages"] == ["vendor"]


HARDWARE_FROM_VENDOR = """schema: 1
deployments:
  cell_files:
    instance: cell_07
    profile: picking_cell_real@1.0.0
    drivers:
      arm: {ros2_control: {main: {parameters: {script: "${file:package://vendor/config/recipe.txt}"}}}}
      gripper: {process: {parameters: {recipe: "${file:package://vendor/config/recipe.txt}"}}}
"""


def test_a_package_file_in_a_driver_parameter_stays_a_reference(tmp_path):
    index = PackageIndex([str(vendor_prefix(tmp_path))])
    extra = rig_input(tmp_path)
    (extra / "hardware.rodl.yaml").write_text("""schema: 1
deployments:
  cell_files:
    instance: cell_07
    profile: picking_cell_real@1.0.0
    drivers:
      arm: {ros2_control: {main: {parameters: {script: "${file:package://vendor/config/recipe.txt}"}}}}
""")
    result = generate_bundle(read([EXAMPLES / "registry", extra]), "factory", deployments=["cell_files"],
                             packages=index)
    assert result.ok, result.diagnostics
    assert b"package://vendor/config/recipe.txt" in result.files["deployments/cell_files/robot.urdf"]
    assert not any(path.endswith("recipe.txt") for path in result.files)
    assert b"<depend>vendor</depend>" in result.files["package.xml"]


def test_copy_packages_copies_a_package_file_of_a_deployment(tmp_path):
    index = PackageIndex([str(vendor_prefix(tmp_path))])
    extra = rig_input(tmp_path)
    (extra / "hardware.rodl.yaml").write_text(HARDWARE_FROM_VENDOR)
    result = generate_bundle(read([EXAMPLES / "registry", extra]), "factory", deployments=["cell_files"],
                             packages=index, copy_packages=True)
    assert result.ok, result.diagnostics
    [copy] = [path for path in result.files if path.endswith("recipe.txt")]
    assert copy.startswith("files/deployments/cell_files/")
    assert result.files[copy] == b"vendor recipe"
    assert f"package://factory/{copy}".encode() in result.files["deployments/cell_files/robot.urdf"]
    assert f"package://factory/{copy}".encode() in result.files["deployments/cell_files/drivers/gripper.yaml"]
    assert b"package://vendor/" not in result.files["deployments/cell_files/robot.urdf"]
    assert b"<depend>" not in result.files["package.xml"]


def test_a_bundle_without_packages_is_unchanged(tmp_path):
    result = generate_bundle(read([EXAMPLES / "registry"]), "factory", packages=PackageIndex([]))
    assert result.ok, result.diagnostics
    assert b"<depend>" not in result.files["package.xml"]
    assert b"ament_index_has_resource" not in result.files["CMakeLists.txt"]
    assert "packages" not in YAML(typ="safe").load(result.files["manifest.yaml"])


def test_a_missing_package_warns_and_keeps_the_reference(tmp_path):
    root = tmp_path / "registry"
    result = generate_bundle(package_registry(root), "factory", packages=PackageIndex([]))
    assert result.ok, result.diagnostics
    [warning] = result.diagnostics
    assert warning.code.name == "bundle.package-unverified"
    assert warning.message == "package 'vendor' not found: 'package://vendor/meshes/arm.dae' is kept unverified"
    assert warning.location.file == str(root / "model.rodl.yaml")
    assert warning.fix.message == ("source /opt/ros/<distro>/setup.bash, or the setup.bash of the workspace"
                                   " that contains 'vendor'")
    assert b'filename="package://vendor/meshes/arm.dae"' in result.files["instances/unit.urdf"]
    assert b"<depend>vendor</depend>" in result.files["package.xml"]


def test_a_missing_file_of_a_found_package(tmp_path):
    index = PackageIndex([str(vendor_prefix(tmp_path))])
    root = tmp_path / "registry"
    result = generate_bundle(package_registry(root, "package://vendor/meshes/none.stl"), "factory", packages=index)
    assert result.files is None
    assert {d.code.name for d in result.diagnostics} == {"bundle.resource"}
    error = result.diagnostics[0]
    assert error.message == ("cannot include 'package://vendor/meshes/none.stl': "
                             "'meshes/none.stl' is not a file of package 'vendor'")
    assert error.location.file == str(root / "model.rodl.yaml")


@pytest.mark.parametrize("file, message", [
    ("package://vendor", "'' must be a relative path inside package 'vendor'"),
    ("package://vendor/", "'' must be a relative path inside package 'vendor'"),
    ("package://vendor/../other/x.stl", "'../other/x.stl' must be a relative path inside package 'vendor'"),
    ("package://vendor//x.stl", "'/x.stl' must be a relative path inside package 'vendor'"),
    ("package://vendor/a/../../x.stl", "'a/../../x.stl' must be a relative path inside package 'vendor'"),
    ("package://vendor/./", "'./' must be a relative path inside package 'vendor'"),
    ("package:///x.stl", "no package named"),
    ("package://Vendor-2/x.stl", "'Vendor-2' is not a ROS package name"),
    ("package://ven<dor/x.stl", "'ven<dor' is not a ROS package name"),
])
def test_a_package_path_must_stay_in_its_package(tmp_path, file, message):
    index = PackageIndex([str(vendor_prefix(tmp_path))])
    result = generate_bundle(package_registry(tmp_path / "registry", file), "factory", packages=index)
    assert result.files is None
    assert {d.code.name for d in result.diagnostics} == {"bundle.resource"}
    assert result.diagnostics[0].message == f"cannot include '{file}': {message}"
    assert result.diagnostics[0].location.file == str(tmp_path / "registry" / "model.rodl.yaml")


def test_copy_packages_copies_like_a_registry_file(tmp_path):
    index = PackageIndex([str(vendor_prefix(tmp_path))])
    result = generate_bundle(package_registry(tmp_path / "registry"), "factory", packages=index, copy_packages=True)
    assert result.ok, result.diagnostics
    digest = hashlib.sha256(b"arm.dae\0" + DAE + b"arm.png\0pixel").hexdigest()[:12]
    folder = f"meshes/components/body-1.2.0/{digest}/"
    assert result.files[folder + "arm.dae"] == DAE
    assert result.files[folder + "arm.png"] == b"pixel"
    assert f'filename="package://factory/{folder}arm.dae"'.encode() in result.files["instances/unit.urdf"]
    assert b"<depend>" not in result.files["package.xml"]
    assert "packages" not in YAML(typ="safe").load(result.files["manifest.yaml"])


def test_copy_packages_keeps_a_companion_inside_its_package(tmp_path):
    prefix = vendor_prefix(tmp_path)
    (prefix / "share/vendor/meshes/arm.dae").write_bytes(DAE.replace(b"arm.png", b"../../other/arm.png"))
    result = generate_bundle(package_registry(tmp_path / "registry"), "factory",
                             packages=PackageIndex([str(prefix)]), copy_packages=True)
    assert result.files is None
    assert result.diagnostics[0].message == ("cannot include 'package://vendor/meshes/arm.dae': "
                                             "'../../other/arm.png' leaves package 'vendor'")


def test_copy_packages_needs_the_package(tmp_path):
    root = tmp_path / "registry"
    result = generate_bundle(package_registry(root), "factory", packages=PackageIndex([]), copy_packages=True)
    assert result.files is None
    [error] = result.diagnostics
    assert error.code.name == "bundle.package-not-found"
    assert error.message == "cannot copy 'package://vendor/meshes/arm.dae': package 'vendor' not found"
    assert error.location.file == str(root / "model.rodl.yaml")


def vendor_bundle(tmp_path):
    """A bundle written to tmp_path/src whose mesh and driver files come from the package `vendor`, and the prefix
    holding `vendor`."""
    prefix = vendor_prefix(tmp_path)
    extra = rig_input(tmp_path)
    examples = tmp_path / "registry"
    shutil.copytree(EXAMPLES / "registry", examples)
    parts = examples / "parts.rodl.yaml"
    parts.write_text(parts.read_text().replace("cylinder: {radius: 0.08, length: 0.1}",
                                               'mesh: {file: "package://vendor/meshes/arm.dae"}', 1))
    (extra / "hardware.rodl.yaml").write_text(HARDWARE_FROM_VENDOR)
    result = generate_bundle(read([examples, extra]), "factory", deployments=["cell_07_gazebo", "cell_files"],
                             packages=PackageIndex([str(prefix)]))
    assert result.ok, result.diagnostics
    return result.write(tmp_path / "src"), prefix


@pytest.mark.parametrize("symlink", [False, True])
def test_colcon_install_resolves_package_paths(tmp_path, symlink):
    if not os.environ.get("ROS_DISTRO"):
        pytest.skip("requires a ROS installation")
    folder, prefix = vendor_bundle(tmp_path)
    env = {**os.environ, "AMENT_PREFIX_PATH": os.pathsep.join([str(prefix), os.environ["AMENT_PREFIX_PATH"]])}
    subprocess.run(["colcon", "build", "--base-paths", str(folder), *(["--symlink-install"] if symlink else [])],
                   cwd=tmp_path, env=env, check=True, stdout=subprocess.PIPE)
    share = tmp_path / "install/factory/share/factory"
    vendor = f"{prefix}/share/vendor/"
    assert (vendor + "meshes/arm.dae") in (share / "deployments/cell_07_gazebo/robot.sdf").read_text()
    urdf = (share / "deployments/cell_files/robot.urdf").read_text()
    assert 'filename="package://vendor/meshes/arm.dae"' in urdf
    assert (vendor + "config/recipe.txt") in urdf
    assert "package://vendor/config/recipe.txt" not in urdf
    gripper = (share / "deployments/cell_files/drivers/gripper.yaml").read_text()
    assert (vendor + "config/recipe.txt") in gripper
    assert "package://" not in gripper
    assert "parameters: 'drivers/gripper.yaml'" in (share / "deployments/cell_files/drivers.yaml").read_text()


def test_colcon_build_stops_without_a_package_of_the_bundle(tmp_path):
    if not os.environ.get("ROS_DISTRO"):
        pytest.skip("requires a ROS installation")
    folder, _ = vendor_bundle(tmp_path)
    build = subprocess.run(["colcon", "build", "--base-paths", str(folder), "--event-handlers", "console_direct+"],
                           cwd=tmp_path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    assert build.returncode != 0
    message = "package 'vendor' is required by this bundle: install it and source its setup.bash"
    assert message in " ".join(build.stdout.split())  # CMake wraps its messages
