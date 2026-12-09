#!/usr/bin/env python3
"""List what differs between a source URDF and the URDF generated from its migration.

    compare_urdf.py SOURCE GENERATED [--names NAMES.yaml] [--package-path DIR]... [--samples N]

NAMES.yaml maps original names to generated ones: `links`, `joints`, `sensors`, `gpios`; a name not in it is
unchanged. Links are matched by name, joints by their child link. Compared, with a tolerance of 1e-9 (absolute or
relative): the links and moving joints of each side, parents, joint types, axes, limits, dynamics and mimics,
inertials, shapes, the pose of every link at random positions of the moving joints, and the `<ros2_control>`
blocks, matched by their joints (else sensors, GPIOs, plugin). Not compared: what URDF ignores (lower and upper of a
continuous joint; axis, limit, dynamics, mimic of a fixed joint), the `min` and `max` of interfaces and the names of
hardware, which RODL derives, nor an `initial_value` of 0 only in the generated URDF (DRV-5); a parameter naming
one file as a path and as `package://` is the same; a mimic joint listed by one block only is information (RODL gives it no
actuator). A mesh is compared by its content when its file is found
(`file://`, a path, `package://` through AMENT_PREFIX_PATH), else by its name; `--package-path DIR` names a folder of packages not installed, such as the output of
`rodl generate`. A fixed joint renamed, and an empty root link of the source only (`world`: the pose of a robot is that of its
mount), are information. Exit status: 0 when nothing but information is
listed, 1 otherwise, 2 when a file cannot be read. Lines come in a stable order. `--samples N` sets how many random
positions the poses are compared at (100). The tool lists; the agent explains or fixes what it lists.
"""
from __future__ import annotations

import argparse
import math
import os
import random
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

TOLERANCE = 1e-9


@dataclass(frozen=True)
class Difference:
    kind: str
    where: str
    what: str
    info: bool = False

    def __str__(self) -> str:
        return f"{'info: ' if self.info else ''}{self.kind} {self.where}: {self.what}"


def compare(source: str, generated: str, names: dict | None = None, samples: int = 100, seed: int = 0,
            folders: list[str] = ()) -> list[Difference]:
    """The differences between two URDF texts; `names` renames the source as described in the module; `folders`
    hold ROS packages not installed, searched before AMENT_PREFIX_PATH."""
    names = names or {}
    rename = {kind: dict(names.get(kind) or {}) for kind in ("links", "joints", "sensors", "gpios")}
    a, b = _Robot(ET.fromstring(source), rename), _Robot(ET.fromstring(generated))
    found: list[Difference] = []
    for name, link in a.links.items():
        if name not in b.links:
            root = name not in a.joints and not any(link.find(tag) is not None for tag in ("inertial", "visual",
                                                                                         "collision"))
            found.append(Difference("link", name, "only in the source, an empty root: the pose of the robot is that "
                                                  "of its mount", info=True) if root else
                         Difference("link", name, "only in the source"))
    found += [Difference("link", n, "only in the generated URDF") for n in b.links if n not in a.links]
    for child, joint in a.joints.items():
        if child in b.joints:
            found += _joint(child, joint, b.joints[child])
    for name in a.links:
        if name in b.links:
            found += _inertial(name, a.links[name].find("inertial"), b.links[name].find("inertial"))
            for tag in ("visual", "collision"):
                found += _shapes(name, tag, a.links[name].findall(tag), b.links[name].findall(tag), folders)
    found += _poses(a, b, samples, seed)
    found += _control(a, b, folders)
    return found


class _Robot:
    """A URDF with the source names replaced by the generated ones."""

    def __init__(self, root: ET.Element, rename: dict | None = None):
        rename = rename or {"links": {}, "joints": {}, "sensors": {}, "gpios": {}}
        self.rename = rename
        link = lambda name: rename["links"].get(name, name)
        self.links = {link(e.get("name")): e for e in root.findall("link")}
        self.joints: dict[str, dict] = {}
        for e in root.findall("joint"):
            mimic = e.find("mimic")
            self.joints[link(_end(e, "child"))] = {
                "name": rename["joints"].get(e.get("name"), e.get("name")), "type": e.get("type"),
                "parent": link(_end(e, "parent")), "origin": _transform(e.find("origin")),
                "axis": _numbers(e.find("axis"), "xyz", "1 0 0"), "limit": e.find("limit"),
                "dynamics": e.find("dynamics"),
                "mimic": None if mimic is None else (rename["joints"].get(mimic.get("joint"), mimic.get("joint")),
                                                     float(mimic.get("multiplier", 1)), float(mimic.get("offset", 0)))}
        self.blocks = root.findall("ros2_control")


def _end(joint: ET.Element, tag: str) -> str:
    element = joint.find(tag)
    if element is None or not element.get("link"):
        raise ValueError(f"joint {joint.get('name')}: no <{tag}>")
    return element.get("link")


def _joint(child: str, a: dict, b: dict) -> list[Difference]:
    out = []
    say = lambda what: out.append(Difference("joint", child, what))
    if a["name"] != b["name"]:
        out.append(Difference("joint", child, f"named '{a['name']}' in the source, '{b['name']}' generated",
                              info=a["type"] == b["type"] == "fixed"))
    if a["parent"] != b["parent"]:
        say(f"parent '{a['parent']}' in the source, '{b['parent']}' generated")
    if a["type"] != b["type"]:
        say(f"type '{a['type']}' in the source, '{b['type']}' generated")
        return out
    if a["type"] == "fixed":
        return out
    if not _close(a["axis"], b["axis"]):
        say(f"axis {_text(a['axis'])} in the source, {_text(b['axis'])} generated")
    keys = ("effort", "velocity") if a["type"] == "continuous" else ("lower", "upper", "effort", "velocity")
    for tag, fields, default in (("limit", keys, None), ("dynamics", ("damping", "friction"), 0.0)):
        x, y = a[tag], b[tag]
        for key in fields:
            u, v = _value(x, key, default), _value(y, key, default)
            if (u is None) != (v is None) or (u is not None and not _close([u], [v])):
                say(f"{tag} {key} {_shown(u)} in the source, {_shown(v)} generated")
    if (a["mimic"] is None) != (b["mimic"] is None) or (
            a["mimic"] and (a["mimic"][0] != b["mimic"][0] or not _close(a["mimic"][1:], b["mimic"][1:]))):
        say(f"mimic {_shown(a['mimic'])} in the source, {_shown(b['mimic'])} generated")
    return out


def _inertial(link: str, a: ET.Element | None, b: ET.Element | None) -> list[Difference]:
    if a is None or b is None:
        return [] if a is b else [Difference("inertial", link, f"only in the {'source' if b is None else 'generated URDF'}")]
    keys = ("ixx", "ixy", "ixz", "iyy", "iyz", "izz")
    x = [_value(a.find("mass"), "value", 0.0)] + _flat(_transform(a.find("origin"))) + [
        _value(a.find("inertia"), k, 0.0) for k in keys]
    y = [_value(b.find("mass"), "value", 0.0)] + _flat(_transform(b.find("origin"))) + [
        _value(b.find("inertia"), k, 0.0) for k in keys]
    return [] if _close(x, y) else [Difference("inertial", link, "mass, centre of mass or inertia differ")]


def _shapes(link: str, tag: str, a: list[ET.Element], b: list[ET.Element], folders) -> list[Difference]:
    if len(a) != len(b):
        return [Difference("shape", link, f"{len(a)} {tag} in the source, {len(b)} generated")]
    out = []
    for index, (x, y) in enumerate(zip(a, b), 1):
        gx, gy = _geometry(x), _geometry(y)
        if gx[0] != gy[0] or not _close(gx[1], gy[1]):
            out.append(Difference("shape", link, f"{tag} {index}: {gx[0]} {_text(gx[1])} in the source, "
                                                 f"{gy[0]} {_text(gy[1])} generated"))
        elif gx[0] == "mesh" and _mesh(gx[2], folders) != _mesh(gy[2], folders):
            out.append(Difference("shape", link, f"{tag} {index}: mesh '{gx[2]}' in the source, '{gy[2]}' generated"))
        elif not _close(_flat(_transform(x.find("origin"))), _flat(_transform(y.find("origin")))):
            out.append(Difference("shape", link, f"{tag} {index}: origin differs"))
    return out


def _geometry(shape: ET.Element) -> tuple[str, list[float], str]:
    geometry = shape.find("geometry")
    element = list(geometry)[0] if geometry is not None and len(geometry) else None
    if element is None:
        return ("none", [], "")
    if element.tag == "mesh":
        return ("mesh", _numbers(element, "scale", "1 1 1"), element.get("filename", ""))
    fields = {"box": ("size",), "cylinder": ("radius", "length"), "sphere": ("radius",)}.get(element.tag, ())
    return (element.tag, [n for f in fields for n in _numbers(element, f, "0")], "")


def _mesh(name: str, folders) -> bytes | str:
    """The content of a mesh file when it is found (`file://`, a path, `package://` through AMENT_PREFIX_PATH),
    else its name: two names of one file, or of two copies, are the same mesh."""
    path = _file(name, folders)
    try:
        return path.read_bytes() if path is not None else name
    except OSError:
        return name


def _file(name: str, folders) -> Path | None:
    """The file a name gives (`file://`, an absolute path, `package://`), resolved, when it exists; a relative path
    depends on where its reader runs, and stays a text."""
    path = None
    if name.startswith("file://"):
        path = Path(name[len("file://"):])
    elif name.startswith("package://"):
        package, _, rest = name[len("package://"):].partition("/")
        shares = [Path(f) for f in folders] + [Path(p) / "share" for p in
                                               os.environ.get("AMENT_PREFIX_PATH", "").split(os.pathsep) if p]
        path = next((share / package / rest for share in shares if (share / package).is_dir()), None)
    elif os.path.isabs(name):
        path = Path(name)
    try:
        return path.resolve() if path is not None and path.is_file() else None
    except OSError:
        return None


def _poses(a: _Robot, b: _Robot, samples: int, seed: int) -> list[Difference]:
    common = [name for name in a.links if name in b.links]
    if not common:
        return []
    anchor = min(common, key=lambda name: _depth(a, name))
    rng, worst = random.Random(seed), {}
    for _ in range(samples):
        positions = {}
        for joint in a.joints.values():
            if joint["type"] in ("revolute", "prismatic", "continuous") and joint["mimic"] is None:
                low, high = _value(joint["limit"], "lower", None), _value(joint["limit"], "upper", None)
                if joint["type"] == "continuous" or low is None or high is None:
                    low, high = -math.pi, math.pi
                positions[joint["name"]] = rng.uniform(low, high)
        pa, pb = _forward(a, positions), _forward(b, positions)
        if anchor not in pa or anchor not in pb:
            return []
        ia, ib = _inverse(pa[anchor]), _inverse(pb[anchor])
        for name in common:
            if name in pa and name in pb:
                error = max(abs(u - v) for u, v in zip(_flat(_mul(ia, pa[name])), _flat(_mul(ib, pb[name]))))
                worst[name] = max(worst.get(name, 0.0), error)
    return [Difference("pose", name, f"differs by up to {error:.3g} at random joint positions")
            for name, error in worst.items() if error > TOLERANCE]


def _depth(robot: _Robot, link: str) -> int:
    depth = 0
    while link in robot.joints and depth <= len(robot.joints):
        link, depth = robot.joints[link]["parent"], depth + 1
    return depth


def _forward(robot: _Robot, positions: dict[str, float]) -> dict[str, list[list[float]]]:
    by_name = {j["name"]: j for j in robot.joints.values()}
    poses = {name: _identity() for name in robot.links if name not in robot.joints}
    pending = dict(robot.joints)
    while pending:
        ready = [child for child, joint in pending.items() if joint["parent"] in poses]
        if not ready:
            break
        for child in ready:
            joint = pending.pop(child)
            pose = _mul(poses[joint["parent"]], joint["origin"])
            if joint["type"] in ("revolute", "continuous", "prismatic"):
                value = positions.get(joint["name"], 0.0)
                if joint["mimic"] is not None:
                    other = by_name.get(joint["mimic"][0])
                    base = positions.get(other["name"], 0.0) if other else 0.0
                    value = base * joint["mimic"][1] + joint["mimic"][2]
                pose = _mul(pose, _motion(joint["type"], joint["axis"], value))
            poses[child] = pose
    return poses


def _control(a: _Robot, b: _Robot, folders) -> list[Difference]:
    mimic = {j["name"] for robot in (a, b) for j in robot.joints.values() if j["mimic"] is not None}
    out = []
    ka, kb = _keyed(a.blocks, a.rename, mimic, "source", out), _keyed(b.blocks, None, mimic, "generated URDF", out)
    for (key, label), block in ka.items():
        if key not in {k for k, _ in kb}:
            out.append(Difference("ros2_control", label, "only in the source"))
            continue
        other = next(found for (k, _), found in kb.items() if k == key)
        say = lambda what: out.append(Difference("ros2_control", label, what))
        for field, x, y in (("plugin", _plugin(block), _plugin(other)),
                            ("type", block.get("type", "system"), other.get("type", "system"))):
            if x != y:
                say(f"{field} '{x}' in the source, '{y}' generated")
        out += [Difference("ros2_control", label, what)
                for what in _params("", _param_map(block.find("hardware")), _param_map(other.find("hardware")), folders)]
        for tag, kind in (("joint", "joints"), ("sensor", "sensors"), ("gpio", "gpios")):
            mine = {a.rename[kind].get(e.get("name"), e.get("name")): e for e in block.findall(tag)}
            theirs = {e.get("name"): e for e in other.findall(tag)}
            for side, names in (("source", mine.keys() - theirs.keys()), ("generated URDF", theirs.keys() - mine.keys())):
                for name in sorted(names):
                    if tag == "joint" and name in mimic:
                        out.append(Difference("ros2_control", label, f"joint {name} only in the {side}, a mimic joint",
                                              info=True))
                    else:
                        say(f"{tag} {name} only in the {side}")
            for name in sorted(mine.keys() & theirs.keys()):
                out += [Difference("ros2_control", label, f"{tag} {name}: {what}")
                        for what in _element(mine[name], theirs[name], folders)]
    mine = {k for k, _ in ka}
    out += [Difference("ros2_control", label, "only in the generated URDF") for key, label in kb if key not in mine]
    return out


def _keyed(blocks: list[ET.Element], rename: dict | None, mimic: set[str], side: str,
           out: list[Difference]) -> dict:
    """The blocks by their key; two blocks with one key cannot be matched, and are listed."""
    keyed: dict = {}
    for block in blocks:
        keyed.setdefault(_block_key(block, rename, mimic), []).append(block)
    for (_, label), found in keyed.items():
        if len(found) > 1:
            out.append(Difference("ros2_control", label, f"{len(found)} blocks in the {side}, matched the same way"))
    return {key: found[0] for key, found in keyed.items()}


def _block_key(block: ET.Element, rename: dict | None, mimic: set[str]) -> tuple[tuple, str]:
    """What matches a block on both sides, and the name that shows it: its joints but mimic ones."""
    rename = rename or {"joints": {}, "sensors": {}, "gpios": {}}
    for tag, kind in (("joint", "joints"), ("sensor", "sensors"), ("gpio", "gpios")):
        names = [rename[kind].get(e.get("name"), e.get("name")) for e in block.findall(tag)]
        if tag == "joint":
            names = [n for n in names if n not in mimic] or names
        if names:
            return (tag, frozenset(names)), names[0]
    return ("plugin", _plugin(block)), _plugin(block)


def _element(a: ET.Element, b: ET.Element, folders) -> list[str]:
    out = _params("", _param_map(a), _param_map(b), folders)
    for tag, label in (("command_interface", "command interface"), ("state_interface", "state interface")):
        x = {e.get("name"): e for e in a.findall(tag)}
        y = {e.get("name"): e for e in b.findall(tag)}
        out += [f"{label} '{n}' only in the source" for n in x if n not in y]
        out += [f"{label} '{n}' only in the generated URDF" for n in y if n not in x]
        for name in sorted(x.keys() & y.keys()):
            out += _params(f"{label} '{name}' ", _param_map(x[name], skip=("min", "max")),
                           _param_map(y[name], skip=("min", "max")), folders)
    return out


def _params(prefix: str, a: dict[str, str], b: dict[str, str], folders) -> list[str]:
    out = []
    for key in a.keys() | b.keys():
        x, y = a.get(key), b.get(key)
        if key == "initial_value" and x is None and _same_text(y, "0"):
            continue  # DRV-5: RODL writes the default of ros2_control
        if x is not None and y is not None and _file(x, folders) is not None and _file(x, folders) == _file(y, folders):
            continue  # one file, as a path and as package://
        if x is None or y is None:
            out.append(f"{prefix}parameter '{key}' only in the {'generated URDF' if x is None else 'source'}")
        elif not _same_text(x, y):
            out.append(f"{prefix}parameter '{key}' is '{x}' in the source, '{y}' generated")
    return sorted(out)


def _param_map(element: ET.Element | None, skip: tuple[str, ...] = ()) -> dict[str, str]:
    if element is None:
        return {}
    return {p.get("name"): (p.text or "").strip() for p in element.findall("param") if p.get("name") not in skip}


def _plugin(block: ET.Element) -> str:
    return (block.findtext("hardware/plugin") or "").strip()


def _same_text(x: str, y: str) -> bool:
    try:
        return _close([float(x)], [float(y)])
    except ValueError:
        return x == y


def _value(element: ET.Element | None, key: str, default: float | None) -> float | None:
    if element is None or element.get(key) is None:
        return default
    return float(element.get(key))


def _numbers(element: ET.Element | None, key: str, default: str) -> list[float]:
    text = element.get(key) if element is not None and element.get(key) else default
    return [float(x) for x in text.split()]


def _close(x, y) -> bool:
    return len(x) == len(y) and all(abs(u - v) <= TOLERANCE * max(1.0, abs(u), abs(v)) for u, v in zip(x, y))


def _shown(value) -> str:
    if isinstance(value, tuple):
        return "(" + ", ".join(_shown(v) for v in value) + ")"
    if isinstance(value, list):
        return _text(value)
    return "none" if value is None else repr(value) if isinstance(value, str) else f"{value:g}"


def _text(numbers: list[float]) -> str:
    return "[" + ", ".join(f"{n:g}" for n in numbers) + "]"


def _identity() -> list[list[float]]:
    return [[float(i == j) for j in range(4)] for i in range(4)]


def _mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def _flat(m) -> list[float]:
    return [m[i][j] for i in range(3) for j in range(4)]


def _inverse(m):
    r = [[m[j][i] for j in range(3)] for i in range(3)]
    t = [-sum(r[i][k] * m[k][3] for k in range(3)) for i in range(3)]
    return [r[0] + [t[0]], r[1] + [t[1]], r[2] + [t[2]], [0.0, 0.0, 0.0, 1.0]]


def _rotation(roll: float, pitch: float, yaw: float):
    cr, sr, cp, sp, cy, sy = (math.cos(roll), math.sin(roll), math.cos(pitch), math.sin(pitch), math.cos(yaw),
                              math.sin(yaw))
    return [[cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
            [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
            [-sp, cp * sr, cp * cr]]


def _transform(origin: ET.Element | None):
    xyz, rpy = _numbers(origin, "xyz", "0 0 0"), _numbers(origin, "rpy", "0 0 0")
    r = _rotation(*rpy)
    return [r[0] + [xyz[0]], r[1] + [xyz[1]], r[2] + [xyz[2]], [0.0, 0.0, 0.0, 1.0]]


def _motion(kind: str, axis: list[float], value: float):
    norm = math.sqrt(sum(a * a for a in axis)) or 1.0
    x, y, z = (a / norm for a in axis)
    if kind == "prismatic":
        m = _identity()
        m[0][3], m[1][3], m[2][3] = x * value, y * value, z * value
        return m
    c, s, t = math.cos(value), math.sin(value), 1 - math.cos(value)
    return [[t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0],
            [t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0],
            [t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0],
            [0.0, 0.0, 0.0, 1.0]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("source")
    parser.add_argument("generated")
    parser.add_argument("--names", help="YAML rename table: links, joints, sensors, gpios")
    parser.add_argument("--samples", type=int, default=100, help="random joint positions of the pose comparison")
    parser.add_argument("--package-path", action="append", default=[], metavar="DIR",
                        help="a folder of ROS packages not installed (the output of rodl generate); repeat")
    args = parser.parse_args(argv)
    try:
        names = None
        if args.names:
            from ruamel.yaml import YAML
            from ruamel.yaml.error import YAMLError
            try:
                names = YAML(typ="safe").load(Path(args.names).read_text(encoding="utf-8"))
            except YAMLError as error:
                raise ValueError(f"{args.names}: {error}") from None
            if not isinstance(names, dict) or not all(isinstance(names.get(kind) or {}, dict)
                                                      for kind in ("links", "joints", "sensors", "gpios")):
                raise ValueError(f"{args.names}: not a mapping of links, joints, sensors and gpios")
        found = compare(Path(args.source).read_text(encoding="utf-8"),
                        Path(args.generated).read_text(encoding="utf-8"), names, args.samples, folders=args.package_path)
    except (OSError, ET.ParseError, ValueError) as error:
        print(f"compare_urdf: {error}", file=sys.stderr)
        return 2
    for item in found:
        print(item)
    return 1 if any(not item.info for item in found) else 0


if __name__ == "__main__":
    sys.exit(main())
