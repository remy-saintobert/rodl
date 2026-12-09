"""The `<ros2_control>` elements of `robot.urdf` (DRV-4 to DRV-6, DRV-9, CMP-8, CMP-10, BND-20).

One element per hardware of the driver a mount runs, sorted by mount path: named after the mount path, `/` written
`_`, with `_<hardware>` when the driver has several. The joints of a hardware are those it lists or, for the only
hardware of a driver whose `type` is not `sensor`, every joint that an actuator with modes drives:

- a command interface per `command` of the actuator, with `min` and `max` from the limit (position: `lower` and
  `upper`, not for a continuous joint; velocity and effort: plus or minus the largest);
- a state interface per `state`, with `initial_value`: the start position of `initial` for position, else 0;
- a SimpleTransmission when the reduction is not 1 or the offset not 0.

The plugin, its parameters, sensors and GPIOs come from the driver, replaced (`scopes`).
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from typing import Any

from ..description.nodes import Leaf, Map, Node, Place
from ..description.urdf import float_text
from ..diagnostics import Code, Diagnostic, Related, catalogue
from ..values.texts import written
from .profiles import Path, Run


def blocks(run: Run) -> tuple[list[ET.Element], list[Diagnostic]]:
    """The `<ros2_control>` elements of a settled `run`, and every problem found."""
    builder = _Blocks(run)
    for path in sorted(run.drivers):
        driver = run.drivers[path]
        if driver is not None and "ros2_control" in (driver.values or {}):
            builder.mount(path, driver.values["ros2_control"], driver.blocks["ros2_control"])
    builder.unique("hardware", builder.hardware)
    builder.unique("joints, sensors or GPIOs", builder.interfaces)
    return builder.out, builder.found


class _Blocks:
    def __init__(self, run: Run):
        self.run = run
        self.out: list[ET.Element] = []
        self.found: list[Diagnostic] = []
        self.hardware: list[tuple[str, str, Place]] = []  # each name generated, what it is, where it is written
        self.interfaces: list[tuple[str, str, Place]] = []

    def report(self, code: Code, message: str, at: Node, also: tuple[Related, ...] = ()) -> None:
        self.found.append(Diagnostic(code, message, location=at.place.location(), entries=(at.place.entry.entry,),
                                     also=also))

    def mount(self, path: Path, values: dict, nodes: Map) -> None:
        robot = self.run.robot
        where, prefix = "/".join(path), robot.prefixes[path]
        node = robot.mounts[path].node
        joints, actuators = node.named("joints"), node.named("actuators")
        driven = {actuator["joint"].value: (name, actuator) for name, actuator in actuators.items()}
        initial = self.run.initial.get(path, {})
        runs: dict[str, str] = {}  # joint → the hardware that runs it
        for name, hardware in values.items():
            at = nodes[name]
            kind = hardware.get("type", "system")
            listed = hardware.get("joints")
            if listed is None:
                listed = ([joint for joint, (_, actuator) in driven.items() if _modes(actuator, "command")
                           or _modes(actuator, "state")] if len(values) == 1 and kind != "sensor" else [])
            chosen = []
            for joint in listed:
                problem = (f"mount '{where}' has no joint '{joint}'" if joint not in joints else
                           "it has no actuator" if joint not in driven else
                           f"hardware '{runs[joint]}' runs it" if joint in runs else None)
                if problem:
                    self.report(catalogue.HARDWARE_INVALID_JOINT,
                                f"hardware '{name}' of mount '{where}' runs joint '{joint}': {problem}", at["joints"])
                    continue
                runs[joint] = name
                chosen.append(joint)
            label = "_".join(path) + (f"_{name}" if len(values) > 1 else "")
            self.hardware.append((label, f"hardware '{name}' of mount '{where}'", at.place))
            element = ET.Element("ros2_control", name=label, type=kind)
            plugin = ET.SubElement(element, "hardware")
            ET.SubElement(plugin, "plugin").text = hardware["plugin"]
            _params(plugin, hardware.get("parameters"))
            for joint in chosen:
                self.joint(element, joints[joint], prefix + joint, driven[joint][1], initial.get(joint))
                self.interfaces.append((prefix + joint, f"joint '{joint}' of mount '{where}'", joints[joint].place))
            self.items(element, hardware, at, where)
            for joint in chosen:
                _transmission(element, prefix, joint, *driven[joint])
            self.out.append(element)

    def items(self, element: ET.Element, hardware: dict, at: Map, where: str) -> None:
        """The sensors and GPIOs of a hardware, named as replaced (DRV-6), with their interfaces."""
        for field, tag in (("sensors", "sensor"), ("gpios", "gpio")):
            for (text, item), (local, held) in zip(hardware.get(field, {}).items(), at.named(field).items()):
                self.interfaces.append((text, f"{tag} '{local}' of mount '{where}'", held.place))
                e = ET.SubElement(element, tag, name=text)
                item = item or {}
                for interfaces, kind_tag in (("command", "command_interface"), ("state", "state_interface")):
                    for interface, parameters in (item.get(interfaces) or {}).items():
                        _params(ET.SubElement(e, kind_tag, name=interface), parameters)
                _params(e, item.get("parameters"))

    @staticmethod
    def joint(element: ET.Element, node: Map, name: str, actuator: Map, start: Leaf | None) -> None:
        """A `<joint>` with its interfaces, derived from the actuator and the limit (DRV-5)."""
        j = ET.SubElement(element, "joint", name=name)
        for mode in _modes(actuator, "command"):
            interface = ET.SubElement(j, "command_interface", name=mode)
            for key, value in (interface_range(node, mode) or {}).items():
                ET.SubElement(interface, "param", name=key).text = float_text(value)
        for mode in _modes(actuator, "state"):
            interface = ET.SubElement(j, "state_interface", name=mode)
            value = start.value if mode == "position" and start is not None else 0
            ET.SubElement(interface, "param", name="initial_value").text = float_text(value)

    def unique(self, kind: str, items: list[tuple[str, str, Place]]) -> None:
        """Two names that end alike (CMP-10, DRV-6)."""
        seen: dict[str, tuple[str, Place]] = {}
        for text, what, place in items:
            if text not in seen:
                seen[text] = (what, place)
                continue
            first, at = seen[text]
            self.found.append(Diagnostic(catalogue.ROBOT_NAME_TAKEN, f"'{text}' names two {kind}: {first} and {what}",
                                         location=place.location(), entries=(place.entry.entry,),
                                         also=(Related(at.location(), "named here"),)))


def _transmission(element: ET.Element, prefix: str, joint: str, local: str, actuator: Map) -> None:
    """A SimpleTransmission when the actuator is not the joint: a reduction not 1 or an offset not 0 (DRV-5)."""
    reduction, offset = _value(actuator, "reduction", 1), _value(actuator, "offset", 0)
    if reduction == 1 and offset == 0:
        return
    t = ET.SubElement(element, "transmission", name=f"{prefix}{local}_transmission")
    ET.SubElement(t, "plugin").text = "transmission_interface/SimpleTransmission"
    ET.SubElement(t, "actuator", name=prefix + local, role="actuator1")
    j = ET.SubElement(t, "joint", name=prefix + joint, role="joint1")
    ET.SubElement(j, "mechanical_reduction").text = float_text(reduction)
    ET.SubElement(j, "offset").text = float_text(offset)


def interface_range(joint: Map, mode: str) -> dict[str, float] | None:
    """`min` and `max` of the command interface `mode` of `joint`, from its limit: lower and upper for position
    (none for a continuous joint), plus or minus the largest value for velocity and effort, none for acceleration."""
    limit = joint.get("limit")
    if not isinstance(limit, Map):
        return None
    if mode == "position":
        if joint["type"].value == "continuous" or "lower" not in limit or "upper" not in limit:
            return None
        return {"min": limit["lower"].value, "max": limit["upper"].value}
    if mode in ("velocity", "effort") and mode in limit:
        largest = limit[mode].value
        return {"min": -largest, "max": largest}
    return None


def _params(parent: ET.Element, parameters: dict | None) -> None:
    for key, value in (parameters or {}).items():
        ET.SubElement(parent, "param", name=key).text = _text(value)


def _text(value: Any) -> str:
    """A value given to `ros2_control`: text (DRV-9)."""
    if isinstance(value, bool):
        return "true" if value else "false"
    return written(value)


def _modes(actuator: Map, field: str) -> list[str]:
    modes = actuator.get(field)
    return list(modes.value) if isinstance(modes, Leaf) and isinstance(modes.value, list) else []


def _value(actuator: Map, field: str, default: float) -> float:
    held = actuator.get(field)
    return held.value if isinstance(held, Leaf) else default

