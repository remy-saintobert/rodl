"""Compare the URDF and SDF of every simulated example (BND-2, BND-10, GZ-10, GZ-11, GZ-12, GZ-13)."""
import xml.etree.ElementTree as ET
from functools import cache
from pathlib import Path

import pytest

from rodl.description.poses import Transform
from rodl.execution.files import files
from rodl.execution.profiles import deployment
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]


def numbers(text):
    return tuple(map(float, text.split()))


def urdf_tree(robot):
    edges = {}
    for joint in robot.findall("joint"):
        origin = joint.find("origin")
        edges[joint.find("child").get("link")] = (
            joint.find("parent").get("link"),
            Transform.from_pose(numbers(origin.get("xyz")), numbers(origin.get("rpy"))),
        )
    return edges


def sdf_tree(model):
    edges = {}
    for element in model:
        if element.tag not in ("link", "frame"):
            continue
        pose = element.find("pose")
        xyzrpy = numbers(pose.text)
        edges[element.get("name")] = (pose.get("relative_to") or element.get("attached_to"),
                                      Transform.from_pose(xyzrpy[:3], xyzrpy[3:]))
    return edges


def global_poses(edges):
    @cache
    def pose(name):
        if name not in edges:
            return Transform.identity()
        parent, local = edges[name]
        return pose(parent).compose(local)

    return pose


def moving_joints(model):
    return {joint.get("name") for joint in model.findall("joint") if joint.get("type") != "fixed"}


@pytest.mark.parametrize("roots, expected", [
    (("examples/registry",), {"cell_07_gazebo", "rover_01_gazebo", "rover_arm_01_gazebo"}),
    (("examples/real_robot/registry", "ros/rodl_descriptions/registry"), {"ur5e_03_gazebo"}),
])
def test_simulated_examples_preserve_the_urdf(roots, expected):
    registry = read([ROOT / root for root in roots])
    compared = set()
    for name in registry.entries["deployments"]:
        run, found = deployment(registry, name)
        assert run is not None, found
        if run.simulator is None:
            continue
        out, found = files(run, lambda node: node.value, lambda place, path: path, "controllers.yaml")
        assert not any(d.severity.value == "error" for d in found), (name, found)
        robot = ET.fromstring(out["robot.urdf"])
        model = ET.fromstring(out["robot.sdf"]).find("model")
        links_and_frames = sdf_tree(model)
        assert set(links_and_frames) == {link.get("name") for link in robot.findall("link")}, name
        urdf_pose = global_poses(urdf_tree(robot))
        sdf_pose = global_poses(links_and_frames)
        for link in links_and_frames:
            assert urdf_pose(link).distance(sdf_pose(link)) == pytest.approx((0, 0), abs=1e-9), (name, link)
        assert moving_joints(robot) == moving_joints(model), name
        assert sum(float(m.text) for m in model.iter("mass")) == pytest.approx(
            sum(float(m.get("value")) for m in robot.iter("mass"))), name
        compared.add(name)
    assert expected <= compared
