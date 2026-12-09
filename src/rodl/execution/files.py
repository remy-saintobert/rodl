"""The files of a deployment folder (BND-5, BND-8, BND-10 to BND-15, BND-17, BND-20, DRV-7, DRV-10).

`robot.urdf`, the description of the instance with the `ros2_control` of the deployment; `robot.sdf` when a
simulator is chosen; `drivers.yaml`, what to start; `drivers/<mount path>.yaml`, the parameters of each driver
that has some; `controllers.yaml` when there is something for it. The bundle places the deployment folder (M6).
Every YAML text is final and quoted, and the same run gives the same bytes.
"""
from __future__ import annotations

import io
import math
import xml.etree.ElementTree as ET
from collections.abc import Callable
from typing import Any

from ruamel.yaml import YAML
from ruamel.yaml.nodes import ScalarNode
from ruamel.yaml.resolver import VersionedResolver
from ruamel.yaml.scalarstring import SingleQuotedScalarString

from ..description.nodes import Leaf, Map, Node
from ..description.urdf import urdf
from ..diagnostics import Diagnostic, Related, Severity, catalogue
from .profiles import Run
from .ros2_control import blocks
from .scopes import Files, settle
from .sdf import model
from .sdf_validation import validate


def files(run: Run, mesh: Callable[[Leaf], str], file: Files, controllers: str) -> tuple[dict[str, str], list[Diagnostic]]:
    """The files of the deployment `run` by path, and every problem found; none when one is an error (BND-2)."""
    found = settle(run, file, controllers) + _taken(run) + _not_finite(run)
    elements, more = blocks(run) if not _errors(found) else ([], [])
    found += more
    if _errors(found):
        return {}, found
    out = {"robot.urdf": urdf(run.robot, mesh, elements)}
    head = {"schema": 1, "robot": {"name": run.robot.name, "version": run.robot.version}, "deployment": run.name,
            "profile": run.profile, "description": "robot.urdf"}
    if run.simulated is not None:
        sdf, more, places = model(run, mesh)
        found += more
        if _errors(found):
            return {}, found
        ET.indent(sdf, "  ")
        xml = '<?xml version="1.0"?>\n' + ET.tostring(sdf, encoding="unicode") + "\n"
        found += validate(xml, sdf, places, run.simulator.place)
        if _errors(found):
            return {}, found
        out["robot.sdf"] = xml
        head["simulator"] = {"engine": run.simulated["engine"], "model": "robot.sdf",
                             **{key: run.simulated[key] for key in ("step", "solver") if key in run.simulated},
                             "topics": run.topics}
    drivers: dict[str, Any] = {}
    for path in sorted(run.drivers):
        driver = run.drivers[path]
        process = (driver.values or {}).get("process") if driver is not None else None
        if process is None:
            continue  # BND-13
        where = "/".join(path)
        entry = drivers[where] = {"component": run.robot.mounts[path].component.ref, "driver": process["name"]}
        parameters = process.get("parameters")
        if parameters and "use_sim_time" in parameters:
            at = driver.blocks["process"]["parameters"]
            key = next(n for k, n in at.items.items() if k == "use_sim_time")
            found.append(Diagnostic(catalogue.PARAMETER_USE_SIM_TIME, f"parameter 'use_sim_time' of the driver of "
                                    f"mount '{where}' is set by the platform: a driver does not write it",
                                    location=key.place.location(key=True), entries=(key.place.entry.entry,)))
        if parameters:
            entry["parameters"] = f"drivers/{where}.yaml"
            out[entry["parameters"]] = yaml_text({"/**": {"ros__parameters": parameters}})
            found += _not_ros(parameters, driver.blocks["process"]["parameters"], where)
    head["drivers"] = drivers
    if run.controllers or run.manager or run.needs_controllers:  # BND-5
        names = sorted(run.controllers)
        head["controllers"] = {"file": "controllers.yaml", "names": names}
        manager = {**run.manager, **{name: {"type": run.controllers[name].type.value} for name in names}}
        controllers = {"/**/controller_manager": {"ros__parameters": manager}}
        for name in names:
            if run.controllers[name].values:
                controllers[f"/**/{name}"] = {"ros__parameters": run.controllers[name].values}
        out["controllers.yaml"] = yaml_text(controllers)
    head["ros2_control"] = [element.get("name") for element in elements]
    out["drivers.yaml"] = yaml_text(head)
    return ({} if _errors(found) else out), found


def _taken(run: Run) -> list[Diagnostic]:
    """A controller named like a parameter of the manager: both would be one key (BND-8)."""
    if run.controller_manager is None:
        return []
    out = []
    for name in sorted(set(run.controllers) & set(run.controller_manager.items)):
        at, key = run.controllers[name].chosen.place, run.controller_manager.items[name].place
        out.append(Diagnostic(catalogue.CONTROLLER_NAME_TAKEN, f"controller '{name}' is named like a parameter of "
                              "controller_manager: both are keys of its parameters", location=at.location(),
                              entries=(at.entry.entry,), also=(Related(key.location(key=True), "the parameter"),)))
    return out


def _not_finite(run: Run) -> list[Diagnostic]:
    """`.inf` and `.nan` written in what the YAML files hold (BND-15)."""
    written = [d.blocks["process"].get("parameters") for d in run.drivers.values()
               if d is not None and isinstance(d.blocks.get("process"), Map)]
    written += [c.parameters for c in run.controllers.values()] + [run.controller_manager]
    out = []
    for node in written:
        for leaf in _leaves(node):
            values = leaf.value if isinstance(leaf.value, list) else [leaf.value]
            bad = next((v for v in values if isinstance(v, float) and not math.isfinite(v)), None)
            if bad is not None:
                text = ".nan" if math.isnan(bad) else ("-.inf" if bad < 0 else ".inf")
                out.append(Diagnostic(catalogue.PARAMETER_NOT_FINITE, f"{text} is not a finite number: a parameter "
                                      "file has no such value", location=leaf.place.location(),
                                      entries=(leaf.place.entry.entry,)))
    return out


def _leaves(node: Node | None) -> list[Leaf]:
    if isinstance(node, Map):
        return [leaf for item in node.items.values() for leaf in _leaves(item)]
    return [node] if isinstance(node, Leaf) else []


def _errors(found: list[Diagnostic]) -> bool:
    return any(d.severity is Severity.ERROR for d in found)


def _not_ros(values: dict, written: Node, where: str) -> list[Diagnostic]:
    """A warning for each value that is no ROS parameter (BND-12), at the key that wrote it."""
    keys = list(written.items.values()) if isinstance(written, Map) else []
    out = []
    for (key, value), node in zip(values.items(), keys):
        if not _ros(value):
            out.append(Diagnostic(catalogue.PARAMETER_NOT_ROS,
                                  f"parameter '{key}' of the driver of mount '{where}' is no ROS parameter: it is "
                                  "written for a driver that is no ROS node", location=node.place.location(key=True),
                                  entries=(node.place.entry.entry,)))
    return out


def _ros(value: Any) -> bool:
    """What a ROS parameter file accepts: maps of values, and lists of values of one type."""
    if isinstance(value, dict):
        return all(map(_ros, value.values()))
    if isinstance(value, list):
        return (len({type(x) for x in value}) == 1
                and all(isinstance(x, (bool, int, float, str)) for x in value))
    return isinstance(value, (bool, int, float, str))


_RESOLVER = VersionedResolver(version=(1, 1))
_TEXT = "tag:yaml.org,2002:str"


def _key(key: Any) -> Any:
    """A key that YAML 1.1 reads as another type is quoted (BND-15)."""
    if isinstance(key, str) and _RESOLVER.resolve(ScalarNode, key, (True, False)) != _TEXT:
        return SingleQuotedScalarString(key)
    return key


def _quoted(value: Any) -> Any:
    if isinstance(value, dict):
        return {_key(k): _quoted(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_quoted(v) for v in value]
    return SingleQuotedScalarString(value) if isinstance(value, str) else value


def _float(value: float) -> str:
    """The shortest text that reads back as `value`, with a point before an exponent: YAML 1.1 reads `1e-05` as a
    text (BND-15)."""
    text = repr(value)
    mantissa, e, exponent = text.partition("e")
    return f"{mantissa}.0e{exponent}" if e and "." not in mantissa else text


def yaml_text(value: dict) -> str:
    """Block style, every text quoted, `null` written; no anchor (BND-15)."""
    writer = YAML()
    writer.default_flow_style = False
    writer.width = 4096
    writer.representer.ignore_aliases = lambda data: True
    writer.representer.add_representer(
        type(None), lambda representer, data: representer.represent_scalar("tag:yaml.org,2002:null", "null"))
    writer.representer.add_representer(
        float, lambda representer, data: representer.represent_scalar("tag:yaml.org,2002:float", _float(data)))
    text = io.StringIO()
    writer.dump(_quoted(value), text)
    return text.getvalue()
