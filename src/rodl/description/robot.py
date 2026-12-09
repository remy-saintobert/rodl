"""An instance made one tree (ASM-3, ASM-4, ASM-11, ASM-14, CMP-10, CMP-13; bundle contract §1, the joints RODL adds).

Each mount of a component is checked once settled; while one has an error nothing is placed. Then each assembly
is placed, inner ones first: one root mount, a component; each other mount hangs by its root, or by `from`, at
`to`. An element is a link or a frame of a mount: `(mount path, local name)`; its name is the prefixes of its mounts,
from the outermost, then its local name.
"""
from __future__ import annotations

import dataclasses
import difflib

from ..diagnostics import Code, Diagnostic, Fix, Related, Severity, catalogue
from ..registry import Registry
from .assemblies import Assembly, Instance, Mount, instance, settle
from .checks import check_component
from .fields import ATTACH, COMPONENT, check_required
from .nodes import Leaf, Map, Node, Place
from .poses import Transform, Vector3

Path = tuple[str, ...]
Element = tuple[Path, str]


@dataclasses.dataclass(frozen=True)
class Edge:
    """What joins an element to its parent: the pose of the element in its parent, as a transform and as the `xyz`
    and `rpy` to write (as written, or from the matrix when computed), the final name of the joint, where it is
    written, what it is in words, and the author's joint (None for a fixed joint RODL adds)."""
    parent: Element
    pose: Transform
    origin: tuple[Vector3, Vector3]
    name: str
    place: Place
    what: str
    joint: Map | None = None


@dataclasses.dataclass(eq=False)
class Robot:
    """The tree of an instance: the mounts of a component by path, their whole prefixes, the edge above each
    element but `top`; the version of the instance, its assembly then those that assembly extends."""
    name: str
    mounts: dict[Path, Mount]
    prefixes: dict[Path, str]
    up: dict[Element, Edge]
    top: Element | None = None
    version: str = ""
    assemblies: tuple[str, ...] = ()

    def text(self, element: Element) -> str:
        """The name of an element as generated (CMP-10)."""
        path, local = element
        return self.prefixes[path] + local

    def elements(self) -> list[Element]:
        """Every link, then every frame, of each mount, in the order written."""
        return [(path, local) for path, mount in self.mounts.items() for kind in ("links", "frames")
                for local in _named(mount.node, kind)]


def robot(registry: Registry, name: str) -> tuple[Robot | None, list[Diagnostic]]:
    """The instance `name` as one tree, and every problem found; None when one is an error."""
    resolved, found = instance(registry, name)
    if resolved is None:
        return None, found
    return resolved_robot(resolved, found)


def resolved_robot(resolved: Instance, diagnostics: list[Diagnostic] | None = None) -> tuple[Robot | None, list[Diagnostic]]:
    """Build the tree from an instance or a nominal instance prepared for inspection."""
    found = list(diagnostics or ()) + settle(resolved)
    chain = tuple(entry.key for entry in reversed(resolved.assembly.chain))
    builder = _Builder(Robot(resolved.name, {}, {}, {}, version=resolved.version, assemblies=chain))
    builder.collect(resolved.assembly, (), "")
    for mount in builder.robot.mounts.values():
        found += check_required(mount.node, COMPONENT) + check_component(mount.node)
    if not _errors(found):
        for path in builder.robot.mounts:
            builder.build(path)
        builder.robot.top = builder.place(resolved.assembly, ())
        if builder.robot.top is not None:
            builder.names()
        found += builder.found
    found = list(dict.fromkeys(found))
    return (None if _errors(found) else builder.robot), found


def _errors(found: list[Diagnostic]) -> bool:
    return any(d.severity is Severity.ERROR for d in found)


class _Builder:
    def __init__(self, robot: Robot):
        self.robot = robot
        self.found: list[Diagnostic] = []
        self.root_of: dict[Path, Element] = {}

    def report(self, code: Code, message: str, at: Node | Place, *, fix: str | None = None,
               also: tuple[Related, ...] = ()) -> None:
        place = at if isinstance(at, Place) else at.place
        self.found.append(Diagnostic(code, message, location=place.location(), entries=(place.entry.entry,),
                                     fix=Fix(fix) if fix else None, also=also))

    def collect(self, held: Assembly, at: Path, prefix: str) -> None:
        """The mounts of a component below `held`, by path, with their whole prefixes."""
        for mount in held.mounts.values():
            path = (*at, mount.name)
            if mount.component is not None:
                self.robot.mounts[path] = mount
                self.robot.prefixes[path] = prefix + mount.prefix
            else:
                self.collect(mount.assembly, path, prefix + mount.prefix)

    def build(self, path: Path) -> None:
        """The tree of one component, checked already; a root frame above the link without parent (CMP-13)."""
        node, prefix, up = self.robot.mounts[path].node, self.robot.prefixes[path], self.robot.up
        where = "/".join(path)
        for local, joint in _named(node, "joints").items():
            up[path, joint["child"].value] = Edge((path, joint["parent"].value), *_pose(joint), prefix + local,
                                                  joint.place, f"joint '{local}' of mount '{where}'", joint)
        frames = _named(node, "frames")
        for local, frame in frames.items():
            up[path, local] = Edge((path, frame["parent"].value), *_pose(frame), f"{prefix}{local}_frame",
                                   frame.place, f"the joint of frame '{local}' of mount '{where}'")
        top = (path, next(link for link in _named(node, "links") if (path, link) not in up))
        root = node.get("root")
        if root is None:
            self.root_of[path] = top
            return
        frame = (path, root.value)
        pose, _ = self.chain(frame, top)
        del up[frame]
        up[top] = Edge(frame, *_computed(pose.inverse()), f"{prefix}{root.value}_frame", frames[root.value].place,
                       f"the joint of frame '{root.value}' of mount '{where}'")
        self.root_of[path] = frame

    def chain(self, element: Element, top: Element) -> tuple[Transform, str | None]:
        """The pose of `element` relative to `top`, above it, and the first joint between them that moves."""
        pose, moving = Transform.identity(), None
        while element != top:
            edge = self.robot.up[element]
            if moving is None and edge.joint is not None and edge.joint["type"].value != "fixed":
                moving = edge.joint.place.path[-1]
            pose, element = edge.pose.compose(pose), edge.parent
        return pose, moving

    def place(self, held: Assembly, at: Path) -> Element | None:
        """The mounts of `held` attached, inner ones first; its top element, None when one cannot be placed."""
        tops: dict[str, Element | None] = {}
        for mount in held.mounts.values():
            path = (*at, mount.name)
            tops[mount.name] = self.root_of[path] if mount.component else self.place(mount.assembly, path)
        if None in tops.values():
            return None
        roots = [mount for mount in held.mounts.values() if mount.attach is None]
        if not roots:
            first = next(iter(held.mounts.values()))
            self.report(catalogue.ASSEMBLY_INVALID_ROOT,
                        f"no mount of {held.ref} is its root: exactly one has no 'attach'", first.place)
            return None
        root = roots[0]
        for extra in roots[1:]:
            self.report(catalogue.ASSEMBLY_INVALID_ROOT,
                        f"mount '{extra.name}' of {held.ref} has no 'attach': '{root.name}' is the root already",
                        extra.place, also=(Related(root.place.location(), "the root"),))
        if root.assembly is not None:
            self.report(catalogue.ASSEMBLY_INVALID_ROOT,
                        f"the root mount '{root.name}' of {held.ref} is an assembly: the root is a component",
                        root.ref, fix=f"to build on {root.ref.value}, extend it: 'extends: {root.ref.value}'")
        if len(roots) > 1 or root.assembly is not None:
            return None
        before = len(self.found)
        targets: dict[str, str] = {}
        for mount in held.mounts.values():
            if mount is not root:
                target = self.attach(held, at, mount, tops[mount.name])
                if target is not None:
                    targets[mount.name] = target
        self.cycles(held, targets)
        return tops[root.name] if len(self.found) == before else None

    def attach(self, held: Assembly, at: Path, mount: Mount, top: Element) -> str | None:
        """The root of `mount` joined at its `to`; the mount it is attached to, None when it cannot be."""
        missing = check_required(mount.attach, ATTACH)
        if missing:
            self.found += missing
            return None
        attach = mount.attach
        to = attach["to"]
        target = to.value.split("/")[0]
        if target == mount.name:
            self.report(catalogue.ATTACH_CYCLE, f"mount '{mount.name}' is attached to itself", to)
            return None
        parent = self.find(held, at, to)
        if parent is None:
            return None
        pose = _pose(attach)
        start = attach.get("from")
        if start is not None:
            path = (*at, mount.name)
            element = self.find(mount.assembly if mount.assembly else mount, path, start)
            if element is None:
                return None
            offset, moving = self.chain(element, top)
            if moving is not None:
                self.report(catalogue.ATTACH_NOT_RIGID, f"'{start.value}' of mount '{mount.name}' is not rigid to "
                            f"its root '{top[1]}': joint '{moving}' moves", start)
                return None
            pose = _computed(pose[0].compose(offset.inverse()))
        where = "/".join((*at, mount.name))
        self.robot.up[top] = Edge(parent, *pose, where.replace("/", "_") + "_attachment", attach.place,
                                  f"the attachment of mount '{where}'")
        return target

    def find(self, start: Assembly | Mount, at: Path, written: Leaf) -> Element | None:
        """The element `written` names from `start`: `<mount>/.../<link or frame>` from an assembly, a link or a
        frame from a mount of a component (ASM-3, ASM-4)."""
        text = written.value
        parts = text.split("/")
        here, path = start, at
        for i, part in enumerate(parts):
            if isinstance(here, Assembly):
                mount = here.mounts.get(part)
                if mount is None:
                    close = difflib.get_close_matches(part, list(here.mounts), n=1)
                    self.report(catalogue.ATTACH_UNKNOWN_TARGET, f"'{text}': '{part}' is not a mount of {here.ref}",
                                written, fix=f"did you mean '{close[0]}'?" if close else None)
                    return None
                here, path = mount.assembly or mount, (*path, part)
                continue
            name = "/".join(parts[i:])
            known = [*_named(here.node, "links"), *_named(here.node, "frames")]
            if name in known:
                return path, name
            close = difflib.get_close_matches(name, known, n=1)
            self.report(catalogue.ATTACH_UNKNOWN_TARGET,
                        f"'{text}': '{name}' is not a link or a frame of {here.component.ref}", written,
                        fix=f"did you mean '{close[0]}'?" if close else None)
            return None
        self.report(catalogue.ATTACH_UNKNOWN_TARGET, f"'{text}' ends at a mount: a link or a frame of it follows",
                    written)
        return None

    def cycles(self, held: Assembly, targets: dict[str, str]) -> None:
        """Each cycle of mounts attached to one another, once, at the `to` of its first mount (ASM-3)."""
        seen: set[frozenset[str]] = set()
        for name in targets:
            chain = [name]
            while targets.get(chain[-1]) in targets and targets[chain[-1]] not in chain:
                chain.append(targets[chain[-1]])
            last = targets.get(chain[-1])
            if last in chain:
                cycle = chain[chain.index(last):]
                if frozenset(cycle) not in seen:
                    seen.add(frozenset(cycle))
                    self.report(catalogue.ATTACH_CYCLE, f"mounts attach in a cycle: {', '.join((*cycle, last))}",
                                held.mounts[cycle[0]].attach["to"])

    def names(self) -> None:
        """Two names that end alike: among links and frames, among joints, among actuators (CMP-10)."""
        r = self.robot
        elements = []
        for path, mount in r.mounts.items():
            for kind in ("links", "frames"):
                for local, node in _named(mount.node, kind).items():
                    elements.append((r.text((path, local)), f"{kind[:-1]} '{local}' of mount '{'/'.join(path)}'",
                                     node.place))
        self.unique("links or frames", elements)
        self.unique("joints", [(edge.name, edge.what, edge.place) for edge in (r.up[e] for e in r.elements()
                                                                                if e in r.up)])
        self.unique("actuators", [(r.prefixes[path] + local, f"actuator '{local}' of mount '{'/'.join(path)}'",
                                   node.place) for path, mount in r.mounts.items()
                                  for local, node in _named(mount.node, "actuators").items()])

    def unique(self, kind: str, items: list[tuple[str, str, Place]]) -> None:
        seen: dict[str, tuple[str, Place]] = {}
        for text, what, place in items:
            if text not in seen:
                seen[text] = (what, place)
                continue
            first, at = seen[text]
            self.report(catalogue.ROBOT_NAME_TAKEN, f"'{text}' names two {kind}: {first} and {what}", place,
                        also=(Related(at.location(), "named here"),))


def _named(node: Map, field: str) -> dict[str, Node]:
    value = node.get(field)
    return dict(value.items) if isinstance(value, Map) else {}


def _pose(node: Map) -> tuple[Transform, tuple[Vector3, Vector3]]:
    """The `origin` of `node` as a transform and as written; zeros where not written."""
    origin = node.get("origin")

    def three(key: str) -> Vector3:
        return tuple(origin[key].value) if isinstance(origin, Map) and key in origin else (0.0, 0.0, 0.0)

    written = (three("xyz"), three("rpy"))
    return Transform.from_pose(*written), written


def _computed(pose: Transform) -> tuple[Transform, tuple[Vector3, Vector3]]:
    return pose, pose.xyz_rpy()
