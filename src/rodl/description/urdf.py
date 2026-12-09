"""The URDF of an instance (CMP-8, CMP-11, CMP-13; bundle contract §1, `instances/<instance>.urdf`).

Every link and every frame is a `<link>`, in the order of the robot; then each joint, in the order of its child: the
author's, or a fixed one RODL adds. A shape is `<link>_<shape>_visual` or `_collision`, its material
`<link>_<shape>`. Numbers are written in their shortest exact form, with a point or an exponent. What URDF ignores for
the type of a joint is not written (`check_component` warns of it). A mesh is written by the function the caller
gives: the bundle places meshes (M6).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable

from .fields import GEOMETRY, INERTIA
from .nodes import Leaf, Map
from .robot import Robot

AXIS = (1.0, 0.0, 0.0)  # URDF's default
LIMIT = ("lower", "upper", "effort", "velocity")


def urdf(robot: Robot, mesh: Callable[[Leaf], str], blocks: Iterable[ET.Element] = ()) -> str:
    """The text of the URDF of `robot`; `mesh(file)` gives the `filename` of a mesh from its `file` as written;
    `blocks` are written last (the `ros2_control` of a deployment)."""
    root = ET.Element("robot", name=robot.name)
    for element in robot.elements():
        path, local = element
        name = robot.text(element)
        link = ET.SubElement(root, "link", name=name)
        node = robot.mounts[path].node["links"].get(local)
        if isinstance(node, Map):
            _link(link, name, node, mesh)
    for element in robot.elements():
        edge = robot.up.get(element)
        if edge is None:
            continue
        kind = edge.joint["type"].value if edge.joint is not None else "fixed"
        joint = ET.SubElement(root, "joint", name=edge.name, type=kind)
        _sub(joint, "origin", xyz=_numbers(edge.origin[0]), rpy=_numbers(edge.origin[1]))
        _sub(joint, "parent", link=robot.text(edge.parent))
        _sub(joint, "child", link=robot.text(element))
        if kind != "fixed":
            _moving(joint, kind, edge.joint, lambda local: robot.prefixes[element[0]] + local)
    root.extend(blocks)
    ET.indent(root, "  ")
    return '<?xml version="1.0"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def _link(link: ET.Element, name: str, node: Map, mesh: Callable[[Leaf], str]) -> None:
    inertial = node.get("inertial")
    if isinstance(inertial, Map):
        out = _sub(link, "inertial")
        _origin(out, inertial)
        _sub(out, "mass", value=float_text(inertial["mass"].value))
        inertia = inertial["inertia"]
        _sub(out, "inertia", **{k: float_text(inertia[k].value) for k in INERTIA.fields})
    for kind in ("visual", "collision"):
        shapes = node.get(kind + "s")
        for shape, item in (shapes.items.items() if isinstance(shapes, Map) else ()):
            out = _sub(link, kind, name=f"{name}_{shape}_{kind}")
            _origin(out, item)
            [(form, geometry)] = item["geometry"].items.items()
            attributes = {}
            for k in GEOMETRY.fields[form].fields:  # in the order of URDF, whatever the order written
                v = geometry.get(k)
                if k == "file":
                    attributes["filename"] = mesh(v)
                elif v is not None:
                    attributes[k] = _numbers(v.value) if isinstance(v.value, list) else float_text(v.value)
            _sub(_sub(out, "geometry"), form, **attributes)
            material = item.get("material")
            if isinstance(material, Map):
                _sub(_sub(out, "material", name=f"{name}_{shape}"), "color", rgba=_numbers(material["color"].value))


def _moving(joint: ET.Element, kind: str, node: Map, text: Callable[[str], str]) -> None:
    """Axis, limit, dynamics and mimic of a joint that moves; of a continuous one, no `lower` nor `upper` (CMP-8)."""
    axis = node.get("axis")
    _sub(joint, "axis", xyz=_numbers(axis.value if axis is not None else AXIS))
    limit = node.get("limit")
    if isinstance(limit, Map):
        keys = LIMIT[2:] if kind == "continuous" else LIMIT
        _sub(joint, "limit", **{k: float_text(limit[k].value) for k in keys if k in limit})
    dynamics = node.get("dynamics")
    if isinstance(dynamics, Map):
        _sub(joint, "dynamics", **{k: float_text(dynamics[k].value) for k in ("damping", "friction") if k in dynamics})
    mimic = node.get("mimic")
    if isinstance(mimic, Map):
        _sub(joint, "mimic", joint=text(mimic["joint"].value),
             **{k: float_text(mimic[k].value) for k in ("multiplier", "offset") if k in mimic})


def _origin(parent: ET.Element, node: Map) -> None:
    origin = node.get("origin")

    def three(key: str) -> Iterable[float]:
        return origin[key].value if isinstance(origin, Map) and key in origin else (0, 0, 0)

    _sub(parent, "origin", xyz=_numbers(three("xyz")), rpy=_numbers(three("rpy")))


def _sub(parent: ET.Element, tag: str, **attributes: str) -> ET.Element:
    return ET.SubElement(parent, tag, attributes)


def float_text(value: float) -> str:
    """The shortest text that reads back as the same float, with a point or an exponent; -0.0 is 0.0."""
    value = float(value)
    return repr(value) if value != 0 else "0.0"


def _numbers(values: Iterable[float]) -> str:
    return " ".join(float_text(v) for v in values)
