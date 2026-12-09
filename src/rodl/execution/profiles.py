"""A deployment resolved: the profile it names and the chain that profile extends, the drivers and controllers they
choose and change, `controller_manager`, `initial` and `simulator` (PRF-1 to PRF-8, PRF-10, DRV-2, ASM-9, ASM-14,
INS-3, INS-5 to INS-7, INS-9, INS-10, FMT-16, FMT-23, FMT-25).

The layers of execution are applied in their order (INS-3): the set, the profiles from the base, the deployment. An
entry of `drivers` or `controllers` chooses, chooses another, or changes values (PRF-2, PRF-7). Values keep where
they were written: they are replaced once every layer is applied, in the scope of their writer (REF-15). The robot
is read, never changed (INS-10).
"""
from __future__ import annotations

import dataclasses
import difflib
import math

from ..description.components import added, changed, defined, merge, merge_free, missing, reference
from ..description.fields import FREE, NUMBER, Free, Named, Thing, check, check_required, is_path
from ..description.nodes import Leaf, Map, Node, wrap
from ..description.robot import Robot, robot
from ..diagnostics import Code, Diagnostic, Fix, Related, Severity, catalogue
from ..registry import Registry
from ..registry.documents import kind_of
from ..values import ExpressionError, diagnostic, number
from ..versions import Range, Ref, is_name
from .fields import BLOCKS, DEPLOYMENT, DRIVER_SET, PROFILE, SIMULATOR

Path = tuple[str, ...]
CHANGES = Thing("a driver", BLOCKS)  # what a choice changes of the blocks of its driver
CONTROLLER_CHANGES = Thing("a controller", {"parameters": FREE})  # what a choice changes of a controller


@dataclasses.dataclass(eq=False)
class Driver:
    """A driver chosen for a mount: its set and its name, the `driver` that chose it, the parameters of its set with
    their changes, its blocks with theirs, and the fields the profiles and the deployment wrote on it."""
    set: str
    name: str
    chosen: Leaf
    parameters: dict[str, Leaf]
    blocks: Map
    written: list[str] = dataclasses.field(default_factory=list)
    values: dict | None = None  # the blocks replaced, once settled (`scopes`)


@dataclasses.dataclass(eq=False)
class Controller:
    """A controller chosen: of a set, for a mount, or with its own `type` (`set` and `mount` None); the `controller`
    or `type` that chose it, its `type` and its `parameters`, and the fields written on it since."""
    name: str
    chosen: Leaf
    type: Leaf
    parameters: Map | None
    set: str | None = None
    mount: Path | None = None
    written: list[str] = dataclasses.field(default_factory=list)
    values: dict | None = None  # the parameters replaced, once settled (`scopes`)


@dataclasses.dataclass(eq=False)
class Run:
    """A deployment resolved: its robot and what runs it. A mount at `none` has None; a mount not named is absent."""
    name: str
    profile: str
    robot: Robot
    drivers: dict[Path, Driver | None] = dataclasses.field(default_factory=dict)
    controllers: dict[str, Controller] = dataclasses.field(default_factory=dict)
    controller_manager: Map | None = None
    simulator: Map | None = None
    initial: dict[Path, dict[str, Leaf]] = dataclasses.field(default_factory=dict)
    manager: dict | None = None  # `controller_manager` replaced, once settled (`scopes`)
    simulation: dict[Path, dict] = dataclasses.field(default_factory=dict)
    simulated: dict | None = None
    topics: list[str] = dataclasses.field(default_factory=list)
    needs_controllers: bool = False  # the simulator resolves `${generated:controllers}`


@dataclasses.dataclass(eq=False)
class _Set:
    ref: str
    node: Map
    parameters: dict[str, Leaf]
    serves: Range | None


def deployment(registry: Registry, name: str) -> tuple[Run | None, list[Diagnostic]]:
    """The deployment `name` resolved, and every problem found; None when one is an error."""
    reader = _Reader(registry)
    run = reader.deployment(name)
    found = list(dict.fromkeys(reader.found))
    return (None if any(d.severity is Severity.ERROR for d in found) else run), found


def profile_for_robot(registry: Registry, name: str, robot_: Robot, at: Leaf) -> tuple[Run | None, list[Diagnostic]]:
    """Resolve a profile against a nominal robot, before a deployment applies its overrides."""
    reader = _Reader(registry)
    reader.robot = robot_
    run = reader.profile(name, at, robot_.assemblies[:1], ())
    if run is not None:
        run.name = robot_.name
        reader.finish(run, at)
        reader.engine(run)
    return (None if any(d.severity is Severity.ERROR for d in reader.found) else run), reader.found


class _Reader:
    def __init__(self, registry: Registry):
        self.registry = registry
        self.found: list[Diagnostic] = []
        self.sets: dict[str, _Set | None] = {}
        self.robot: Robot | None = None

    def report(self, code: Code, message: str, at: Node, *, key: bool = False, fix: str | None = None,
               also: tuple[Related, ...] = ()) -> None:
        self.found.append(Diagnostic(code, message, location=at.place.location(key or None),
                                     entries=(at.place.entry.entry,), fix=Fix(fix) if fix else None, also=also))

    def deployment(self, name: str) -> Run | None:
        raw = self.registry.lookup("deployments", name)
        if raw is None:
            self.found.append(Diagnostic(catalogue.ENTRY_NOT_FOUND, f"no deployment {name} in the registry"))
            return None
        node = wrap(raw)
        self.found += check(node, DEPLOYMENT)
        if not isinstance(node, Map):
            return None
        self.found += check_required(node, DEPLOYMENT, deep=False)
        instance, profile = node.get("instance"), node.get("profile")
        if not (isinstance(instance, Leaf) and isinstance(instance.value, str)) or not reference(profile, self.found):
            return None
        self.robot, found = robot(self.registry, instance.value)
        self.found += found
        if self.robot is None:
            return None
        run = self.profile(profile.value, profile, self.robot.assemblies[:1], ())
        if run is None:
            return None
        run.name = name
        self.choose(run, node)
        self.finish(run, node)
        self.engine(run)
        return run

    def engine(self, run: Run) -> None:
        """With an `engine`, a body the engine refuses is an error (CMP-6): each warning becomes one, in place."""
        engine = run.simulator.get("engine") if run.simulator is not None else None
        if not isinstance(engine, Leaf):
            return
        also = Related(engine.place.location(), "the engine")
        self.found = [dataclasses.replace(d, code=catalogue.ENGINE_INVALID_BODY,
                                          message=f"{d.message}: engine {engine.value} refuses it",
                                          also=(*d.also, also))
                      if d.code in (catalogue.LINK_INVALID_INERTIA, catalogue.SHAPE_INVALID_SIZE) else d
                      for d in self.found]

    def profile(self, ref: str, at: Leaf, fits: tuple[str, ...], stack: tuple[str, ...]) -> Run | None:
        """The profile `ref` with the chain it extends applied; `fits`: the assemblies its range may hold, the first
        the one asked for."""
        raw = self.registry.lookup("profiles", ref)
        if raw is None:
            self.found.append(missing(self.registry, "profiles", ref, at))
            return None
        if ref in stack:
            cycle = ", ".join((*stack[stack.index(ref):], ref))
            self.report(catalogue.ENTRY_CYCLE, f"{ref} extends itself: {cycle}", at)
            return None
        node = wrap(raw)
        self.found += check(node, PROFILE)
        if not isinstance(node, Map):
            return None
        self.found += check_required(node, PROFILE, deep=False)
        written = node.get("assembly")
        if not (isinstance(written, Leaf) and isinstance(written.value, str)):
            return None
        try:
            runs = Range.parse(written.value)
        except ValueError as e:
            self.report(catalogue.FIELD_INVALID, str(e), written)
            return None
        held = next((a for a in fits if runs.fits(Ref.parse(a))), None)
        if held is None:
            whose = (f"instance {self.robot.name} is of {fits[0]}" if not stack else
                     f"neither {fits[0]} nor what it extends is in it")
            self.report(catalogue.PROFILE_OUT_OF_RANGE, f"profile {ref} runs {runs}: {whose}", at)
            return None
        extends = node.get("extends")
        if extends is None:
            run = Run("", ref, self.robot)
        else:
            if not reference(extends, self.found):
                return None
            chain = self.robot.assemblies
            run = self.profile(extends.value, extends, chain[chain.index(held):], (*stack, ref))
            if run is None:
                return None
            run.profile = ref
        self.choose(run, node)
        manager = node.get("controller_manager")
        if isinstance(manager, Map):
            run.controller_manager = manager if run.controller_manager is None else merge_free(
                run.controller_manager, manager)
        simulator = node.get("simulator")
        if isinstance(simulator, Map) and run.simulator is None:
            run.simulator = simulator
        elif isinstance(simulator, Map):
            self.added(run.simulator, simulator, SIMULATOR, f"the simulator of {ref}")
            run.simulator, found = merge(run.simulator, simulator, SIMULATOR, f"the simulator of {extends.value}")
            self.found += found
        self.initial(run, node.get("initial"))
        return run

    # -- choices ---------------------------------------------------------------------------------------------------

    def choose(self, run: Run, node: Map) -> None:
        """The entries of `drivers` and `controllers` of `node`, a profile or a deployment, applied to `run`."""
        drivers = node.get("drivers")
        for text, entry in (drivers.items.items() if isinstance(drivers, Map) else ()):
            path = self.mount(text, entry, "a driver") if isinstance(entry, Map) else None
            if path is not None:
                self.driver(run, path, entry)
        controllers = node.get("controllers")
        for name, entry in (controllers.items.items() if isinstance(controllers, Map) else ()):
            if isinstance(entry, Map) and isinstance(name, str) and is_name(name):
                self.controller(run, name, entry)

    def mount(self, text: object, at: Node, what: str) -> Path | None:
        """The mount of a component that `text` names, by its path (PRF-6); `what` is what runs it."""
        if not (isinstance(text, str) and is_path(text)):
            return None  # reported by check
        path = tuple(text.split("/"))
        if path in self.robot.mounts:
            return path
        if any(p[:len(path)] == path for p in self.robot.mounts):
            self.report(catalogue.CHOICE_NOT_FOUND,
                        f"'{text}' is a mounted assembly: {what} runs a mount of a component", at, key=True)
            return None
        known = ["/".join(p) for p in self.robot.mounts]
        close = difflib.get_close_matches(text, known, n=1)
        self.report(catalogue.CHOICE_NOT_FOUND, f"'{text}' is not a mount of {self.robot.assemblies[0]}", at,
                    key=True, fix=f"did you mean '{close[0]}'?" if close else None)
        return None

    def driver(self, run: Run, path: Path, entry: Map) -> None:
        where = "/".join(path)
        chosen = entry.get("driver")
        old = run.drivers.get(path)
        if chosen is not None:
            if not (isinstance(chosen, Leaf) and isinstance(chosen.value, str)):
                return  # reported by check
            if chosen.value == "none":
                if len(entry.items) > 1:
                    self.report(catalogue.FIELD_INVALID, "'driver: none' holds nothing else", chosen)
                    return
                driver = None
            else:
                driver = self.chosen(chosen)
                if driver is None:
                    return
            if old is not None and old.written:
                self.report(catalogue.CHOICE_VALUES_DROPPED,
                            f"mount '{where}' runs another driver: what was written on {old.set}/{old.name} is "
                            f"dropped: {', '.join(old.written)}", chosen,
                            also=(Related(old.chosen.place.location(), "the driver replaced"),))
            run.drivers[path] = driver
            if driver is None:
                return
        elif old is None:
            self.report(catalogue.FIELD_MISSING, f"mount '{where}' has no driver chosen to change: an entry that "
                        "chooses one names 'driver'", entry, key=True)
            return
        driver = run.drivers[path]
        target = f"{driver.set}/{driver.name}"
        parameters = entry.get("parameters")
        if parameters is not None:
            driver.parameters = changed(driver.parameters, parameters, driver.set, self.found)
            self.written(driver.written, "parameters")
        changes = {k: entry[k] for k in BLOCKS if k in entry}
        for block, value in changes.items():
            if block not in driver.blocks:
                self.report(catalogue.OVERRIDE_UNKNOWN_TARGET, f"'{block}' is not a block of {target}", value,
                            key=True, fix=f"{target} has {', '.join(driver.blocks.items)}")
                return
        if changes:
            over = Map(changes, entry.place)
            self.added(driver.blocks, over, CHANGES, f"mount '{where}'")
            driver.blocks, found = merge(driver.blocks, over, CHANGES, target)
            self.found += found
            for block in changes:
                self.written(driver.written, block)

    def chosen(self, at: Leaf) -> Driver | None:
        """A new driver, as its set writes it, from `<set>@<version>/<driver>` (FMT-23)."""
        offered = self.offer(at, "drivers", "driver")
        if offered is None:
            return None
        held, name, blocks = offered
        blocks = blocks if isinstance(blocks, Map) else Map({}, at.place)
        return Driver(held.ref, name, at, dict(held.parameters), blocks)

    def set(self, ref: str, at: Leaf) -> _Set | None:
        """The driver set `ref`, checked once."""
        if ref in self.sets:
            return self.sets[ref]
        raw = self.registry.lookup("drivers", ref)
        held = None
        if raw is None:
            self.found.append(missing(self.registry, "drivers", ref, at))
        else:
            node = wrap(raw)
            self.found += check(node, DRIVER_SET)
            if isinstance(node, Map):
                self.found += check_required(node, DRIVER_SET)
                held = _Set(ref, node, defined(node.get("parameters"), self.found), self.serves(node, report=True))
        self.sets[ref] = held
        return held

    def serves(self, node: Map, report: bool) -> Range | None:
        """The range of components a set serves; None when it is not one."""
        written = node.get("component")
        if not (isinstance(written, Leaf) and isinstance(written.value, str)):
            return None
        try:
            return Range.parse(written.value)
        except ValueError as e:
            if report:
                self.report(catalogue.FIELD_INVALID, str(e), written)
            return None

    def controller(self, run: Run, name: str, entry: Map) -> None:
        chosen, kind, mount = entry.get("controller"), entry.get("type"), entry.get("mount")
        old = run.controllers.get(name)
        if isinstance(chosen, Leaf) and chosen.value == "none":
            if len(entry.items) > 1:
                self.report(catalogue.FIELD_INVALID, "'controller: none' holds nothing else", chosen)
            elif old is None:
                self.report(catalogue.CHOICE_NOT_FOUND, f"no controller '{name}' to take away", chosen)
            else:
                del run.controllers[name]
            return
        if kind is not None and (chosen is not None or mount is not None):
            self.report(catalogue.FIELD_INVALID, "a choice of controller names 'controller' and its 'mount', or its "
                        "own 'type': found both", entry, key=True)
            return
        if chosen is not None and mount is None:
            self.report(catalogue.FIELD_MISSING, "a choice of controller with 'controller' needs 'mount'", entry,
                        key=True)
            return
        if chosen is None and mount is not None:
            self.report(catalogue.FIELD_INVALID, f"'mount' goes with 'controller': a change does not move controller "
                        f"'{name}'", mount, key=True)
            return
        new = None
        if chosen is not None:
            if not (isinstance(chosen, Leaf) and isinstance(chosen.value, str) and isinstance(mount, Leaf)):
                return  # reported by check
            new = self.offered(name, chosen, mount)
            if new is None:
                return
        elif isinstance(kind, Leaf):
            new = Controller(name, kind, kind, None)
        elif old is None:
            self.report(catalogue.FIELD_MISSING, f"controller '{name}' is not chosen: a choice names 'controller' or "
                        "'type'", entry, key=True)
            return
        if new is not None:
            if old is not None and old.written:
                was = f"{old.set}/{old.chosen.value.partition('/')[2]}" if old.set else old.type.value
                self.report(catalogue.CHOICE_VALUES_DROPPED,
                            f"controller '{name}' is chosen again: what was written on {was} is dropped: "
                            f"{', '.join(old.written)}", new.chosen,
                            also=(Related(old.chosen.place.location(), "the controller replaced"),))
            run.controllers[name] = old = new
        parameters = entry.get("parameters")
        if isinstance(parameters, Map):
            if new is None:  # a change: its keys must be there (INS-9)
                base = old.parameters if old.parameters is not None else Map({}, entry.place)
                self.added(Map({"parameters": base}, base.place), Map({"parameters": parameters}, entry.place),
                           CONTROLLER_CHANGES, f"controller '{name}'")
                self.written(old.written, "parameters")
            old.parameters = parameters if old.parameters is None else merge_free(old.parameters, parameters)

    def offered(self, name: str, at: Leaf, mount: Leaf) -> Controller | None:
        """A controller of a set, for a mount (PRF-7)."""
        offered = self.offer(at, "controllers", "controller")
        if offered is None:
            return None
        held, _, node = offered
        path = self.mount(mount.value, mount, "a controller") if isinstance(mount.value, str) else None
        if path is None:
            return None
        kind = node.get("type") if isinstance(node, Map) else None
        if not isinstance(kind, Leaf):
            return None  # reported by check
        parameters = node.get("parameters")
        return Controller(name, at, kind, parameters if isinstance(parameters, Map) else None, held.ref, path)

    def offer(self, at: Leaf, field: str, what: str) -> tuple[_Set, str, Node] | None:
        """The set, the name and the entry of `field` that `<set>@<version>/<name>` names (FMT-23)."""
        ref, _, name = at.value.partition("/")
        try:
            Ref.parse(ref)
            if not is_name(name):
                raise ValueError
        except ValueError:
            self.report(catalogue.FIELD_INVALID,
                        f"'{at.value}' is not a {what}: expected <set>@<version>/<{what}>, or none", at)
            return None
        held = self.set(ref, at)
        if held is None:
            return None
        offers = held.node.get(field)
        offers = offers.items if isinstance(offers, Map) else {}
        if name not in offers:
            close = difflib.get_close_matches(name, list(offers), n=1)
            self.report(catalogue.CHOICE_NOT_FOUND, f"'{name}' is not a {what} of {ref}", at,
                        fix=f"did you mean '{close[0]}'?" if close else None)
            return None
        return held, name, offers[name]

    # -- free content ----------------------------------------------------------------------------------------------

    def added(self, base: Map, over: Map, thing: Thing, owner: str) -> None:
        self.found += added(base, over, thing, owner)

    @staticmethod
    def written(fields: list[str], field: str) -> None:
        if field not in fields:
            fields.append(field)

    # -- initial ---------------------------------------------------------------------------------------------------

    def initial(self, run: Run, written: Node | None) -> None:
        """The start positions of `written` over those of `run`: constants and functions only; null takes one
        away (PRF-1)."""
        if not isinstance(written, Map):
            return
        for text, joints in written.items.items():
            path = self.mount(text, joints, "a start position")
            if path is None:
                continue
            if not isinstance(joints, Map):
                self.report(catalogue.FIELD_INVALID,
                            f"'{text}' of 'initial' is a map of joints: found {kind_of(joints.value)}", joints)
                continue
            positions = run.initial.setdefault(path, {})
            for joint, leaf in joints.items.items():
                if isinstance(leaf, Leaf) and leaf.value is None:
                    positions.pop(joint, None)
                    continue
                try:
                    value = number(leaf.value if isinstance(leaf, Leaf) else {}, {})
                except ExpressionError as e:
                    self.found.append(diagnostic(e, leaf.place.entry.source, leaf.place.path,
                                                 (leaf.place.entry.entry,)))
                    continue
                positions[joint] = Leaf(value, leaf.place)

    # -- the whole ---------------------------------------------------------------------------------------------------

    def finish(self, run: Run, node: Node) -> None:
        """What holds once every layer is applied: each set serves the component of its mount (DRV-2, ASM-14),
        start positions, the controllers' hardware, the mounts that run nothing."""
        for path, driver in run.drivers.items():
            if driver is not None:
                self.serving(driver.set, driver.chosen, path, "driver")
        for name, controller in run.controllers.items():
            if controller.mount is None:
                continue
            self.serving(controller.set, controller.chosen, controller.mount, "controller")
            driver = run.drivers.get(controller.mount)
            if driver is None or "ros2_control" not in driver.blocks:
                self.report(catalogue.CONTROLLER_NO_HARDWARE, f"controller '{name}': no hardware of ros2_control "
                            f"runs mount '{'/'.join(controller.mount)}'", controller.chosen)
        for path, positions in run.initial.items():
            self.positions(path, positions)
        self.unnamed(run, node)
        self.simulator(run)

    def simulator(self, run: Run) -> None:
        """`simulator` complete, its step a positive number (GZ-6, BND-18); without one, no `gazebo` block (GZ-3)."""
        if run.simulator is None:
            for path, driver in sorted(run.drivers.items()):
                if driver is not None and "gazebo" in driver.blocks:
                    self.report(catalogue.SIMULATOR_MISSING, f"driver {driver.set}/{driver.name} of mount "
                                f"'{'/'.join(path)}' has a gazebo block: profile {run.profile} has no simulator to "
                                "write it in", driver.chosen)
            return
        self.found += check_required(run.simulator, SIMULATOR)
        step = run.simulator.get("step")
        if isinstance(step, Leaf) and NUMBER.accepts(step.value):
            value = step.value
            if type(value) in (int, float) and value > 0 and (type(value) is int or math.isfinite(value)):
                return
            shown = f"'{value}'" if isinstance(value, str) else f"{value:g}"
            self.report(catalogue.FIELD_INVALID, f"'step' is a positive number of seconds: found {shown}", step)

    def serving(self, ref: str, at: Leaf, path: Path, what: str) -> None:
        held = self.sets.get(ref)
        if held is None or held.serves is None:
            return
        component = self.robot.mounts[path].component
        bases = [entry.key for entry in reversed(component.chain)]
        if not any(held.serves.fits(Ref.parse(b)) for b in bases):
            where = "/".join(path)
            self.report(catalogue.CHOICE_NOT_SERVING,
                        f"{ref} serves {held.serves}: mount '{where}' holds {component.ref}", at,
                        fix=f"choose another {what} for mount '{where}'")

    def positions(self, path: Path, positions: dict[str, Leaf]) -> None:
        where = "/".join(path)
        node = self.robot.mounts[path].node
        joints = node.named("joints")
        driven = {a["joint"].value for a in node.named("actuators").values() if isinstance(a, Map) and "joint" in a}
        for name, leaf in positions.items():
            if name not in joints:
                self.report(catalogue.INITIAL_INVALID, f"mount '{where}' has no joint '{name}'", leaf, key=True)
                continue
            if name not in driven:
                self.report(catalogue.INITIAL_INVALID, f"joint '{name}' of mount '{where}' has no actuator", leaf,
                            key=True)
                continue
            joint = joints[name]
            limit = joint.get("limit")
            if joint["type"].value == "continuous" or not isinstance(limit, Map):
                continue
            low, high = limit.get("lower"), limit.get("upper")
            if low is None or high is None:
                continue
            if not low.value <= leaf.value <= high.value:
                self.report(catalogue.INITIAL_INVALID, f"start position {leaf.value} of joint '{name}' of mount "
                            f"'{where}' is out of its limits [{low.value}, {high.value}]", leaf)

    def unnamed(self, run: Run, node: Node) -> None:
        """A warning for each mount not named whose component a set of the registry serves (PRF-5)."""
        ranges = []
        for ref, raw in sorted(self.registry.entries["drivers"].items()):
            written = raw.data.get("component") if isinstance(raw.data, dict) else None
            try:
                ranges.append((ref, Range.parse(written)))
            except (ValueError, AttributeError, TypeError):
                continue
        for path, mount in sorted(self.robot.mounts.items()):
            if path in run.drivers:
                continue
            bases = [Ref.parse(entry.key) for entry in reversed(mount.component.chain)]
            serving = next((ref for ref, r in ranges if any(r.fits(b) for b in bases)), None)
            if serving is not None:
                self.report(catalogue.MOUNT_NO_DRIVER,
                            f"mount '{'/'.join(path)}' runs no driver: {serving} serves its component", node,
                            key=True, fix="choose a driver for it, or write 'driver: none' if nothing is to run it")

