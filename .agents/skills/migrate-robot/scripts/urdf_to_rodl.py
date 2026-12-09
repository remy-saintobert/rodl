#!/usr/bin/env python3
"""Print the content of a URDF in the fields of RODL, for an agent to move into documents.

    urdf_to_rodl.py URDF [--root LINK]

The output is YAML but not a document: the sections `root`, `links`, `frames`, `joints`, `actuators` (fields of
a component), `ros2_control` (hardware of a driver) and `initial` (of a profile), then a comment listing what RODL does
not represent. Names are unchanged and numbers are written as in the URDF, so that no number is typed by hand. An
empty link on a fixed joint that holds only such links (a leaf, a vendor's flange above tool0) is a frame. An empty root link `world` holding one fixed joint is left out: the pose of the
robot is that of its mount. An empty root link then holding one fixed joint, frames aside, is the frame `root` (CMP-13), placed
from the link it holds by the inverse of the joint's origin. A mesh `file://<prefix>/share/<package>/...` of a package of
AMENT_PREFIX_PATH is written `package://<package>/...`. An actuator takes the name of the actuator of the joint's
transmission, else `<joint>_motor` (`_joint` left out). `--root LINK` starts the robot at the product when a vendor's test file puts it under a base of its own. The tool
chooses no component, name, driver or profile.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
PLAIN = re.compile(r"[A-Za-z_][A-Za-z0-9_./-]*")


class Num(str):
    """A number, written as the URDF writes it."""


def extract(text: str, root: str | None = None) -> str:
    """The YAML text described in the module, for the URDF `text`; with `root`, of the robot from that link."""
    start = root
    root = ET.fromstring(text)
    skipped: list[str] = [f"<gazebo{_attributes(e)}>" for e in root.findall("gazebo")]
    materials = {m.get("name"): m for m in root.findall("material")}
    joints = root.findall("joint")
    all_links = root.findall("link")
    if start is not None:
        all_links, joints = _subtree(start, all_links, joints, skipped)
    empty = {link.get("name") for link in all_links if not _link(link, materials, [])}
    links, frames, out_joints = {}, {}, {}
    if _empty_root(all_links, joints, empty) == "world":
        joint = next(j for j in joints if _end(j, "parent") == "world")
        skipped.append(f"link world and its joint {joint.get('name')}: the pose of the robot is that of its mount")
        joints.remove(joint)
        all_links = [link for link in all_links if link.get("name") != "world"]
    root_frame = _empty_root(all_links, joints, empty)
    if root_frame is not None:  # CMP-13: an empty root is the frame `root`, placed from the link it holds
        joint = next(j for j in joints if _end(j, "parent") == root_frame and _end(j, "child") not in
                     _frames(joints, empty))
        joints.remove(joint)
        all_links = [link for link in all_links if link.get("name") != root_frame]
        frames[root_frame] = {"parent": _end(joint, "child"), **_inverse(joint.find("origin"))}
    by_child = {_end(j, "child"): j for j in joints}
    framed = _frames(joints, empty)
    for link in all_links:
        name = link.get("name")
        content = _link(link, materials, skipped)
        joint = by_child.get(name)
        if name in framed:
            frames[name] = {"parent": _end(joint, "parent"), **_origin(joint.find("origin"))}
        else:
            links[name] = content
    for joint in joints:
        if _end(joint, "child") not in frames:
            out_joints[joint.get("name")] = _joint(joint, skipped)
    reductions, motors = _transmissions(root, skipped)
    by_joint, hardware, initial = {}, {}, {}
    mimic = {j.get("name") for j in joints if j.find("mimic") is not None}
    for block in root.findall("ros2_control"):
        hardware[block.get("name")] = _hardware(block, by_joint, initial, skipped, mimic)
    actuators = {}
    for joint, actuator in by_joint.items():
        name = motors.get(joint) or (joint[:-len("_joint")] if joint.endswith("_joint") else joint) + "_motor"
        actuators[name] = {"joint": joint, **reductions.get(joint, {}),
                           **{k: v for k, v in actuator.items() if k != "joint"}}
    lines = [f"# urdf_to_rodl: the content of robot '{root.get('name')}', names unchanged, numbers as written.",
             "# Not a document: move each part to its component, driver set or profile."]
    lines += [f"root: {root_frame}"] if root_frame else []
    lines += _section("links", links, expand=True)
    lines += _section("frames", frames)
    lines += _section("joints", out_joints)
    lines += _section("actuators", actuators)
    lines += _section("ros2_control", hardware, expand=True)
    if initial:
        lines += [f"initial: {_flow(initial)}"]
    lines += ["# Not represented:"] + [f"#   - {item}" for item in skipped] if skipped else []
    return "\n".join(lines) + "\n"


def _subtree(start: str, links: list[ET.Element], joints: list[ET.Element], skipped: list[str]):
    """The links and joints from `start` down; what is above it is listed."""
    if start not in {link.get("name") for link in links}:
        raise ValueError(f"no link {start}")
    kept, grown = {start}, True
    while grown:
        grown = False
        for j in joints:
            if _end(j, "parent") in kept and _end(j, "child") not in kept:
                kept.add(_end(j, "child"))
                grown = True
    dropped = sorted(link.get("name") for link in links if link.get("name") not in kept)
    if dropped:
        skipped.append(f"links and joints above {start}: {', '.join(dropped)}")
    return ([link for link in links if link.get("name") in kept],
            [j for j in joints if _end(j, "child") in kept and _end(j, "parent") in kept])


def _empty_root(links: list[ET.Element], joints: list[ET.Element], empty: set[str]) -> str | None:
    """The root link when it is empty and holds one fixed joint, frames aside, else None."""
    children = {_end(j, "child") for j in joints}
    roots = [link.get("name") for link in links if link.get("name") not in children]
    if len(roots) != 1 or roots[0] not in empty:
        return None
    framed = _frames(joints, empty)
    held = [j for j in joints if _end(j, "parent") == roots[0] and _end(j, "child") not in framed]
    return roots[0] if len(held) == 1 and held[0].get("type") == "fixed" else None


def _end(joint: ET.Element, tag: str) -> str:
    element = joint.find(tag)
    if element is None or not element.get("link"):
        raise ValueError(f"joint {joint.get('name')}: no <{tag}>")
    return element.get("link")


def _inverse(origin: ET.Element | None) -> dict:
    """The origin of the parent in the child: a single angle is negated as written, else computed."""
    xyz = [float(n) for n in _numbers(origin.get("xyz") if origin is not None else None)] or [0.0] * 3
    rpy_text = _numbers(origin.get("rpy") if origin is not None else None) or [Num("0")] * 3
    rpy = [float(n) for n in rpy_text]
    r = _rotation(*rpy)
    position = [-sum(r[k][i] * xyz[k] for k in range(3)) for i in range(3)]
    if sum(1 for a in rpy if a != 0) == 1:
        angles = [Num("0") if a == 0 else Num(str(n)[1:] if str(n).startswith("-") else f"-{n}")
                  for a, n in zip(rpy, rpy_text)]
    else:
        t = [[r[j][i] for j in range(3)] for i in range(3)]
        angles = [math.atan2(t[2][1], t[2][2]), math.atan2(-t[2][0], math.hypot(t[0][0], t[1][0])),
                  math.atan2(t[1][0], t[0][0])]
        angles = [Num(_short(a)) for a in angles]
    out = {}
    if any(abs(v) > 1e-12 for v in position):
        out["xyz"] = [Num(_short(v)) for v in position]
    if any(float(a) != 0 for a in angles):
        out["rpy"] = angles
    return {"origin": out} if out else {}


def _short(value: float) -> str:
    return "0" if abs(value) < 1e-12 else repr(value)


def _rotation(roll: float, pitch: float, yaw: float) -> list[list[float]]:
    cr, sr, cp, sp, cy, sy = (math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch), math.cos(yaw),
                              math.sin(yaw))
    return [[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
            [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
            [-sp, cp * sr, cp * cr]]


def _link(link: ET.Element, materials: dict, skipped: list[str]) -> dict:
    content = {}
    inertial = link.find("inertial")
    if inertial is not None:
        inertia = inertial.find("inertia")
        for tag, element in (("mass", inertial.find("mass")), ("inertia", inertia)):
            if element is None:
                raise ValueError(f"link {link.get('name')}: no <{tag}> in <inertial>")
        content["inertial"] = {"mass": Num(inertial.find("mass").get("value")), **_origin(inertial.find("origin")),
                               "inertia": {k: Num(inertia.get(k, "0")) for k in
                                           ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")}}
    for tag, key in (("visual", "visuals"), ("collision", "collisions")):
        shapes = {}
        for index, shape in enumerate(link.findall(tag), 1):
            name = shape.get("name")
            if not name or not NAME.fullmatch(name) or name in shapes:
                name = tag if index == 1 and tag not in shapes else f"{tag}_{index}"
            shapes[name] = _shape(shape, materials, skipped, link.get("name"))
        if shapes:
            content[key] = shapes
    return content


def _shape(shape: ET.Element, materials: dict, skipped: list[str], link: str) -> dict:
    out = dict(_origin(shape.find("origin")))
    skipped += [f"<{child.tag}> in a {shape.tag} of link {link}" for child in shape
                if child.tag not in ("origin", "geometry", "material")]
    geometry = shape.find("geometry")
    if geometry is None or not len(geometry):
        raise ValueError(f"link {link}: a {shape.tag} without <geometry>")
    geometry = geometry[0]
    if geometry.tag == "mesh":
        mesh = {"file": _mesh(geometry.get("filename"))}
        scale = _numbers(geometry.get("scale"))
        if scale and any(float(n) != 1 for n in scale):
            mesh["scale"] = scale
        out["geometry"] = {"mesh": mesh}
    else:
        fields = {"box": ("size",), "cylinder": ("radius", "length"), "sphere": ("radius",)}.get(geometry.tag)
        if fields is None:
            raise ValueError(f"link {link}: unknown geometry <{geometry.tag}>")
        out["geometry"] = {geometry.tag: {f: (_numbers(geometry.get(f)) if f == "size" else Num(geometry.get(f)))
                                          for f in fields}}
    material = shape.find("material")
    if material is not None:
        color = material.find("color")
        if color is None and material.get("name") in materials:
            named = materials[material.get("name")]
            color = named.find("color")
            if named.find("texture") is not None:
                skipped.append(f"texture of material '{material.get('name')}' (link {link})")
        if material.find("texture") is not None:
            skipped.append(f"texture of a {shape.tag} of link {link}")
        if color is not None:
            out["material"] = {"color": _numbers(color.get("rgba"))}
    return out


def _joint(joint: ET.Element, skipped: list[str]) -> dict:
    name = joint.get("name")
    out = {"type": joint.get("type"), "parent": _end(joint, "parent"),
           "child": _end(joint, "child"), **_origin(joint.find("origin"))}
    axis = joint.find("axis")
    if axis is not None:
        out["axis"] = _numbers(axis.get("xyz"))
    for tag, keys in (("limit", ("lower", "upper", "effort", "velocity")), ("dynamics", ("damping", "friction")),
                      ("mimic", ("joint", "multiplier", "offset"))):
        element = joint.find(tag)
        if element is not None:
            out[tag] = {k: element.get(k) if k == "joint" else Num(element.get(k)) for k in keys if element.get(k)}
    for tag in ("safety_controller", "calibration"):
        if joint.find(tag) is not None:
            skipped.append(f"{tag} of joint {name}")
    return out


def _frames(joints: list[ET.Element], empty: set[str]) -> set[str]:
    """Empty links on a fixed joint that hold only such links: frames of their component."""
    held: dict[str, list[ET.Element]] = {}
    for joint in joints:
        held.setdefault(_end(joint, "parent"), []).append(joint)
    on_fixed = {_end(j, "child") for j in joints if j.get("type") == "fixed"}
    framed: set[str] = set()
    changed = True
    while changed:
        changed = False
        for link in (empty & on_fixed) - framed:
            if all(j.get("type") == "fixed" and _end(j, "child") in framed for j in held.get(link, [])):
                framed.add(link)
                changed = True
    return framed


def _transmissions(root: ET.Element, skipped: list[str]) -> tuple[dict[str, dict], dict[str, str]]:
    """The reduction and offset of each joint with a simple transmission, and the name of its actuator."""
    out, names = {}, {}
    for transmission in root.findall("transmission"):
        kind = (transmission.findtext("type") or transmission.get("type") or "").strip()
        joints, actuators = transmission.findall("joint"), transmission.findall("actuator")
        if not kind.endswith("SimpleTransmission") or len(joints) != 1 or len(actuators) != 1:
            skipped.append(f"transmission {transmission.get('name')} ({kind or 'no type'})")
            continue
        values = {}
        if actuators[0].get("name"):
            names[joints[0].get("name")] = actuators[0].get("name")
        for element in (actuators[0], joints[0]):
            for tag in ("mechanicalReduction", "mechanical_reduction"):
                if element.findtext(tag):
                    values["reduction"] = Num(element.findtext(tag).strip())
            if element.findtext("offset"):
                values["offset"] = Num(element.findtext("offset").strip())
        if values.get("reduction") not in (None, "1", "1.0") or values.get("offset") not in (None, "0", "0.0"):
            out[joints[0].get("name")] = values
    return out, names


def _hardware(block: ET.Element, actuators: dict, initial: dict, skipped: list[str], mimic: set[str]) -> dict:
    out: dict = {"plugin": (block.findtext("hardware/plugin") or "").strip()}
    skipped += [f'{k}="{v}" of <ros2_control> \'{block.get("name")}\'' for k, v in block.attrib.items()
                if k not in ("name", "type")]
    if block.get("type", "system") != "system":
        out["type"] = block.get("type")
    parameters = _params(block.find("hardware"))
    if parameters:
        out["parameters"] = parameters
    names = []
    for joint in block.findall("joint"):
        name = joint.get("name")
        if name in mimic:
            skipped.append(f"joint {name} of <ros2_control> '{block.get('name')}': a mimic joint, no actuator")
            continue
        names.append(name)
        actuator: dict = {"joint": name}
        for tag, key in (("command_interface", "command"), ("state_interface", "state")):
            interfaces = joint.findall(tag)
            if interfaces:
                actuator[key] = [i.get("name") for i in interfaces]
            for interface in interfaces:
                for param, value in _params(interface).items():
                    if param == "initial_value" and tag == "state_interface" and interface.get("name") == "position":
                        initial[name] = Num(value)
                    elif param not in ("min", "max", "initial_value"):
                        skipped.append(f"parameter '{param}' of the {key} interface '{interface.get('name')}' "
                                       f"of joint {name} in <ros2_control> '{block.get('name')}'")
        for param in _params(joint):
            skipped.append(f"parameter '{param}' of joint {name} in <ros2_control> '{block.get('name')}'")
        actuators[name] = actuator
    if names:
        out["joints"] = names
    for tag, key in (("sensor", "sensors"), ("gpio", "gpios")):
        elements = {}
        for element in block.findall(tag):
            entry = {}
            for itag, ikey in (("command_interface", "command"), ("state_interface", "state")):
                interfaces = {i.get("name"): (_params(i) or None) for i in element.findall(itag)}
                if interfaces:
                    entry[ikey] = interfaces
            if _params(element):
                entry["parameters"] = _params(element)
            elements[element.get("name")] = entry
        if elements:
            out[key] = elements
    return out


def _params(element: ET.Element | None) -> dict[str, str]:
    if element is None:
        return {}
    return {p.get("name"): (p.text or "").strip() for p in element.findall("param")}


def _origin(origin: ET.Element | None) -> dict:
    if origin is None:
        return {}
    out = {}
    for key in ("xyz", "rpy"):
        numbers = _numbers(origin.get(key))
        if numbers and any(float(n) != 0 for n in numbers):
            out[key] = numbers
    return {"origin": out} if out else {}


def _numbers(text: str | None) -> list[Num]:
    return [Num(n) for n in text.split()] if text else []


def _mesh(name: str) -> str:
    if name.startswith("file://"):
        path = name[len("file://"):]
        for prefix in os.environ.get("AMENT_PREFIX_PATH", "").split(os.pathsep):
            share = os.path.join(prefix, "share") + os.sep
            if prefix and path.startswith(share):
                package, _, rest = path[len(share):].partition("/")
                if os.path.isdir(share + package):
                    return f"package://{package}/{rest}"
    return name


def _attributes(element: ET.Element) -> str:
    return "".join(f' {k}="{v}"' for k, v in element.attrib.items())


NAMED = ("visuals", "collisions", "sensors", "gpios")  # maps of named things: one line each


def _section(title: str, entries: dict, expand: bool = False) -> list[str]:
    """One line per entry; with `expand`, one line per field of an entry and per thing it names."""
    if not entries:
        return []
    lines = [f"{title}:"]
    for name, value in entries.items():
        if not (expand and value):
            lines.append(f"  {_key(name)}: {_flow(value)}")
            continue
        lines.append(f"  {_key(name)}:")
        for field, content in value.items():
            if field in NAMED:
                lines.append(f"    {field}:")
                lines += [f"      {_key(k)}: {_flow(v)}" for k, v in content.items()]
            else:
                lines.append(f"    {field}: {_flow(content)}")
    return lines


def _flow(value) -> str:
    if isinstance(value, dict):
        return "{" + ", ".join(f"{_key(k)}: {_flow(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(_flow(v) for v in value) + "]"
    if value is None:
        return "null"
    if isinstance(value, Num):
        float(value)  # a URDF number that is not one is an error of the source
        return str(value)
    return _key(value)


def _key(text: str) -> str:
    """Plain when YAML reads it back as this text, else quoted."""
    return text if PLAIN.fullmatch(text) and text.lower() not in ("null", "true", "false", "yes", "no", "on", "off") \
        else json.dumps(text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("urdf")
    parser.add_argument("--root", metavar="LINK", help="start the robot at this link: what is above it is left out")
    args = parser.parse_args(argv)
    try:
        print(extract(Path(args.urdf).read_text(encoding="utf-8"), args.root), end="")
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"urdf_to_rodl: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
