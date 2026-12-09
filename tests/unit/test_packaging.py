"""The two installations (PKG-1) declare the same package (PKG-3), the core needs no ROS (PKG-2), and a plain colcon
build of the repository finds its ROS packages (PKG-1, PKG-2): the core, the launcher, and the standard descriptions,
a registry in a ROS package (FMT-9)."""
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]

# PyPI name -> rosdep key, for every runtime dependency.
ROSDEP_KEYS = {"ruamel.yaml": "python3-ruamel.yaml"}


def pyproject():
    return (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def package_xml():
    return ET.parse(ROOT / "ros/rodl/package.xml").getroot()


def test_versions_match():
    version = re.search(r'^version = "([^"]+)"', pyproject(), re.M).group(1)
    for package in ("rodl", "rodl_launch", "rodl_descriptions"):
        assert ET.parse(ROOT / "ros" / package / "package.xml").getroot().findtext("version") == version, package
    setup = (ROOT / "ros/rodl_launch/setup.py").read_text(encoding="utf-8")
    assert re.search(r'version="([^"]+)"', setup).group(1) == version


def test_runtime_dependencies_match():
    block = re.search(r"^dependencies = \[(.*?)\]", pyproject(), re.M | re.S).group(1)
    pypi = {re.match(r"[A-Za-z0-9_.-]+", d).group(0) for d in re.findall(r'"([^"]+)"', block)}
    rosdep = {e.text for e in package_xml().findall("exec_depend")}
    assert pypi == set(ROSDEP_KEYS)
    assert rosdep == set(ROSDEP_KEYS.values())


def test_core_imports_no_ros_module():
    code = ("import sys, rodl; "
            "print(sorted(m for m in sys.modules "
            "if m.split('.')[0] in {'rclpy', 'ament_index_python', 'launch', 'launch_ros'}))")
    out = subprocess.run([sys.executable, "-c", code], check=True, capture_output=True, text=True)
    assert out.stdout.strip() == "[]"


def test_colcon_finds_the_ros_packages():
    if shutil.which("colcon") is None:
        pytest.skip("requires colcon")
    out = subprocess.run(["colcon", "--log-base", "/dev/null", "list", "--names-only", "--base-paths", str(ROOT)],
                         check=True, capture_output=True, text=True)
    assert out.stdout.split() == ["rodl", "rodl_descriptions", "rodl_launch"]


def test_the_standard_descriptions_are_a_registry_of_their_package():
    """FMT-9: the package registers the resource `rodl` and installs its registry as its share folder."""
    cmake = (ROOT / "ros/rodl_descriptions/CMakeLists.txt").read_text(encoding="utf-8")
    assert "ament_index_register_resource(rodl)" in cmake
    assert "install(DIRECTORY registry/ DESTINATION share/${PROJECT_NAME})" in cmake


def test_the_standard_descriptions_have_no_error():
    """The registry of the package holds the migrated components and driver sets, and `rodl check` finds no error in
    them; without ROS the vendor packages are not found: warnings only (FMT-28)."""
    from rodl.registry import read

    registry = read([str(ROOT / "ros/rodl_descriptions/registry")])
    assert set(registry.entries["components"]) == {"ur5e@1.0.0", "robotiq_2f_85@1.0.0", "ur_to_robotiq_adapter@1.0.0",
                                                   "realsense_d435i@1.0.0"}
    assert set(registry.entries["drivers"]) == {"ur_robot_driver@3.10.0", "ur_simulation_gz@2.6.0",
                                                "robotiq_description@0.0.1", "realsense2_camera@4.59.1"}
    out = subprocess.run([sys.executable, "-m", "rodl", "check", "--registry", str(ROOT / "ros/rodl_descriptions/registry"),
                          "--format", "json"], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
