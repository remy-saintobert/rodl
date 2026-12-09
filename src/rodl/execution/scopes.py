"""`${...}` in what a deployment runs, each in the scope of its writer (REF-2, REF-3, REF-4, REF-15, DRV-8, DRV-9).

Replacement comes once every layer is applied. At a mount, content reads like the driver set of that mount: in a
driver, a bare name is a parameter of its set and `component.` one of the component it serves, with the values of
the mount; in a controller, `component.` only. What belongs to no mount (a controller with its own `type`) reads
no parameter, and its names carry the mount path; `controller_manager` is literal. Free content keeps its types, keys
included; elsewhere a text is literal.
"""
from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Mapping
from typing import Any

from ..description.components import evaluate
from ..description.nodes import Leaf, Map, Node, Place
from ..description.robot import Robot
from ..diagnostics import Diagnostic, Fix, Related, catalogue
from ..registry.documents import kind_of
from ..values import ExpressionError, diagnostic
from ..values.content import content
from ..values.expressions import Value
from ..values.texts import References, replace, written
from .fields import SENSOR
from .profiles import Path, Run

Files = Callable[[Place, str], str]  # the text `${file:path}` becomes, written at a place
Names = Mapping[str, Value] | Callable[[Place], Mapping[str, Value]]
_TOPIC = re.compile(r"(?<!\$)\$\{topic:")


def settle(run: Run, file: Files, controllers: str) -> list[Diagnostic]:
    """Replaces the values of the deployment, including Gazebo content when it has a simulator."""
    scopes = _Scopes(run.robot, file, controllers)
    for path, driver in run.drivers.items():
        if driver is not None:
            names = {**{k: leaf.value for k, leaf in driver.parameters.items()}, **scopes.component(path)}
            driver.values = scopes.blocks(driver.blocks, path, names)
    for controller in run.controllers.values():
        names = scopes.component(controller.mount) if controller.mount else {}
        controller.values = ({} if controller.parameters is None else
                             scopes.free(controller.parameters, controller.mount, names))
    run.manager = {} if run.controller_manager is None else _plain(run.controller_manager)  # literal (PRF-1)
    run.simulation = {}
    run.simulated = None
    if run.simulator is not None:
        run.simulation = scopes.simulation()
        run.simulated = scopes.simulator(run.simulator)
    run.topics = sorted(scopes.topics)
    run.needs_controllers = scopes.needs_controllers
    return list(dict.fromkeys(scopes.found))


class _Scopes:
    def __init__(self, robot: Robot, file: Files, controllers: str):
        self.robot, self.file, self.controllers = robot, file, controllers
        self.found: list[Diagnostic] = []
        self.topics: set[str] = set()
        self.needs_controllers = False

    def component(self, path: Path) -> dict[str, Value]:
        return {f"component.{k}": v for k, v in self.robot.mounts[path].parameters.items()}

    # -- what is replaced ------------------------------------------------------------------------------------------

    def blocks(self, blocks: Map, path: Path, names: Mapping[str, Value]) -> dict:
        """The blocks of a chosen driver, each evaluated at its mount."""
        out: dict = {}
        process = blocks.get("process")
        if isinstance(process, Map):
            out["process"] = self.fields(process, path, names)
        hardware = blocks.get("ros2_control")
        if isinstance(hardware, Map):
            out["ros2_control"] = {name: self.hardware(name, item, path, names) if isinstance(item, Map)
                                   else _plain(item) for name, item in hardware.items.items()}
        gazebo = blocks.get("gazebo")
        if isinstance(gazebo, Map):
            out["gazebo"] = self.gazebo(gazebo, path, names)
        return out

    def gazebo(self, node: Map, path: Path, names: Mapping[str, Value]) -> dict:
        out: dict = {}
        if "sensors" in node:
            sensors = out["sensors"] = {}
            for name, item in node.named("sensors").items():
                sensor, errors = evaluate(item, SENSOR, lambda place: names)
                self.found += errors
                values = sensors[name] = self.fields(sensor, path, names, gazebo=True)
                if "topic" in values:
                    topic = values["topic"] = self.named("topic", path, values["topic"])
                    self.topics.add(topic)
        if "plugins" in node:
            out["plugins"] = {name: self.fields(item, path, names, gazebo=True)
                              for name, item in node.named("plugins").items()}
        return out

    def simulation(self) -> dict[Path, dict]:
        out = {}
        for path, mount in self.robot.mounts.items():
            simulation = mount.node.get("simulation")
            gazebo = simulation.get("gazebo") if isinstance(simulation, Map) else None
            if isinstance(gazebo, Map):
                out[path] = {kind: {name: self.fields(item, path, mount.names_of or {}, gazebo=True)
                                    for name, item in entries.items.items()}
                             for kind, entries in gazebo.items.items()}
        return out

    def simulator(self, node: Map) -> dict:
        out = self.fields(node, None, {}, gazebo=True, generated=True)
        if "plugins" in node:
            out["plugins"] = {name: self.fields(item, None, {}, gazebo=True, generated=True)
                              for name, item in node.named("plugins").items()}
        return out

    def hardware(self, name: str, node: Map, path: Path, names: Mapping[str, Value]) -> dict:
        """A hardware: its `parameters` free content; the names of its sensors and GPIOs take references (DRV-6).
        What it gives a hardware, a sensor, a GPIO or an interface is text (DRV-9)."""
        self.texts(node, f"hardware '{name}'")
        out = self.fields(node, path, names)
        for field, what in (("sensors", "sensor"), ("gpios", "GPIO")):
            items = node.get(field)
            if not isinstance(items, Map):
                continue
            for key, item in items.items.items():
                if isinstance(item, Map):
                    self.texts(item, f"{what} '{key}'")
                    for kind in ("command", "state"):
                        for interface, held in item.named(kind).items():
                            if isinstance(held, Map):
                                self.texts(Map({"parameters": held}, held.place), f"interface '{interface}'")
                            elif held.value is not None:
                                self.found.append(Diagnostic(
                                    catalogue.FIELD_INVALID, f"interface '{interface}' of {what} '{key}' is "
                                    f"{kind_of(held.value)}: an interface holds a map of parameters, or nothing",
                                    location=held.place.location(), entries=(held.place.entry.entry,)))
            out[field] = self.map(items, path, names,
                                  lambda item: self.fields(item, path, names) if isinstance(item, Map)
                                  else _plain(item))
        return out

    def texts(self, node: Map, owner: str) -> None:
        """A list or a map among the `parameters` of `node` is an error: `ros2_control` takes text (DRV-9)."""
        for key, item in node.named("parameters").items():
            if isinstance(item, Map) or isinstance(item.value, list):
                self.found.append(Diagnostic(
                    catalogue.HARDWARE_NOT_TEXT,
                    f"parameter '{key}' of {owner} is {kind_of(item.value if isinstance(item, Leaf) else {})}: "
                    "ros2_control takes text", location=item.place.location(),
                    entries=(item.place.entry.entry,), fix=Fix("write the text the plugin reads, as \"1,2,3\"")))

    def fields(self, node: Map, path: Path | None, names: Names, *,
               gazebo: bool = False, generated: bool = False) -> dict:
        """A map whose `parameters` and Gazebo `sdf` are free content."""
        return {k: self.free(v, path, names, gazebo=gazebo, generated=generated)
                if k == "parameters" or (gazebo and k == "sdf") else _plain(v)
                for k, v in node.items.items()}

    def free(self, node: Node, path: Path | None, names: Names, *,
             gazebo: bool = False, generated: bool = False) -> Any:
        """Free content replaced at any depth, keys included (REF-2, REF-8); a value in error is kept as written."""
        if isinstance(node, Map):
            return self.map(node, path, names,
                            lambda item: self.free(item, path, names, gazebo=gazebo, generated=generated),
                            generated=generated)
        local = names(node.place) if callable(names) else names
        references = self.references(path, node.place, generated=generated)
        value, errors = content(node.value, local, references)
        self.found += [diagnostic(e, node.place.entry.source, node.place.path, (node.place.entry.entry,))
                       for e in errors]
        if gazebo and not errors:
            self.list_topics(node.value, value, node.place)
        return value

    def list_topics(self, written: Any, resolved: Any, place: Place, index: tuple = ()) -> None:
        """List settled topic text. Successful replacement preserves map and list order (BND-19)."""
        if isinstance(written, dict):
            for (key, item), value in zip(written.items(), resolved.values()):
                self.list_topics(item, value, place, (*index, key))
        elif isinstance(written, list):
            for i, (item, value) in enumerate(zip(written, resolved)):
                self.list_topics(item, value, place, (*index, i))
        elif isinstance(written, str) and _TOPIC.search(written):
            if written.startswith(("${topic:", "/${topic:")):
                self.topics.add(resolved)
            else:
                self.found.append(Diagnostic(
                    catalogue.TOPIC_NOT_LISTED,
                    f"'{written}' is not listed in the topics of the simulator: "
                    "the text does not start with '${topic:...}'",
                    location=place.entry.source.location((*place.path, *index)),
                    entries=(place.entry.entry,)))

    def map(self, node: Map, path: Path | None, names: Names, value: Callable[[Node], Any], *,
            generated: bool = False) -> dict:
        """A map whose keys are replaced: a key that gives no text, or two that end alike, is an error (REF-8)."""
        out: dict = {}
        first: dict = {}
        for key, item in node.items.items():
            ended = key
            if isinstance(key, str):
                try:
                    local = names(item.place) if callable(names) else names
                    ended = replace(key, local, self.references(path, item.place, generated=generated))
                except ExpressionError as e:
                    e.key = True
                    self.found.append(diagnostic(e, item.place.entry.source, item.place.path,
                                                 (item.place.entry.entry,)))
                    ended = key
                if not isinstance(ended, str):
                    self.report(catalogue.CONTENT_KEY_NOT_A_TEXT,
                                f"the key '{key}' gives {written(ended)}: a key is a text", item)
                    ended = key
            if ended in out:
                self.report(catalogue.CONTENT_KEYS_END_ALIKE,
                            f"the keys '{first[ended][0]}' and '{key}' both end as '{ended}'", item,
                            also=(Related(first[ended][1].place.location(key=True), "the first key"),))
                continue
            first[ended] = (key, item)
            out[ended] = value(item)
        return out

    def report(self, code, message: str, at: Node, also: tuple[Related, ...] = ()) -> None:
        self.found.append(Diagnostic(code, message, location=at.place.location(key=True),
                                     entries=(at.place.entry.entry,), also=also))

    # -- what a reference becomes ----------------------------------------------------------------------------------

    def references(self, path: Path | None, place: Place, *, generated: bool = False) -> References:
        """The meaning of `${word:name}` written at `place`, at the mount `path` or at none (REF-3, REF-15)."""
        def one(word: str, name: str) -> str:
            if word == "generated":
                if generated and name == "controllers":
                    self.needs_controllers = True
                    return self.controllers
                raise ExpressionError(catalogue.REFERENCE_NOT_ALLOWED, f"'${{generated:{name}}}' is the generated "
                                      "file of controllers: in 'simulator' of a profile only")
            if word == "file":
                return self.file(place, name)
            at, local = (path, name) if path is not None else self.mount_of(name)
            return self.named(word, at, local)
        return one

    def mount_of(self, name: str) -> tuple[Path, str]:
        """The mount a name outside a mount starts with, the longest, and the rest of the name."""
        parts = name.split("/")
        for n in range(len(parts) - 1, 0, -1):
            if tuple(parts[:n]) in self.robot.mounts:
                return tuple(parts[:n]), "/".join(parts[n:])
        raise ExpressionError(catalogue.REFERENCE_UNKNOWN_NAME, f"'{name}' names no mount: outside a mount, a name "
                              "starts with its mount path, as 'arm/elbow'")

    def named(self, word: str, path: Path, name: str) -> str:
        where = "/".join(path)
        if word == "topic":
            return f"{where}/{name}"
        prefix = self.robot.prefixes[path]
        if word == "prefix":
            return prefix + name
        node = self.robot.mounts[path].node
        links, frames, joints = (node.named(k) for k in ("links", "frames", "joints"))
        if word in ("collision", "visual"):
            link, _, shape = name.partition("/")
            self.need(link, links, f"mount '{where}' has no link '{link}'")
            shapes = links[link].named(word + "s")
            self.need(shape, shapes, f"link '{link}' of mount '{where}' has no {word} '{shape}'")
            return f"{prefix}{link}_{shape}_{word}"
        if word == "link":
            if name in frames:
                raise ExpressionError(catalogue.REFERENCE_UNKNOWN_NAME,
                                      f"mount '{where}' has no link '{name}': it is a frame")
            self.need(name, links, f"mount '{where}' has no link '{name}'")
        elif word == "frame":
            self.need(name, {**links, **frames}, f"mount '{where}' has no link or frame '{name}'")
        else:  # joint
            self.need(name, joints, f"mount '{where}' has no joint '{name}'")
        return prefix + name

    @staticmethod
    def need(name: str, known: Mapping[str, Any], message: str) -> None:
        if name not in known:
            close = difflib.get_close_matches(name, list(known), n=1)
            raise ExpressionError(catalogue.REFERENCE_UNKNOWN_NAME, message,
                                  fix=Fix(f"did you mean '{close[0]}'?") if close else None)



def _plain(node: Node) -> Any:
    return {k: _plain(v) for k, v in node.items.items()} if isinstance(node, Map) else node.value
