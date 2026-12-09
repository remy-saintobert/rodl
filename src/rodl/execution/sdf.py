"""The SDF 1.11 model of a resolved robot (CMP-8, CMP-11, CMP-13, GZ-9 to GZ-13, GZ-16, BND-9)."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable

from ..description.fields import GEOMETRY, INERTIA
from ..description.nodes import Leaf, Map, Place
from ..description.robot import Edge, Element, Path
from ..description.urdf import AXIS, LIMIT, float_text
from ..diagnostics import Code, Diagnostic, Fix, Related, catalogue
from .profiles import Run
from .sdf_validation import camera_type
from .sdf_xml import XmlContent


def camera_information_topic(sensor: ET.Element, default_topic: str = "") -> str | None:
    """The camera information topic of a sensor, with its simulator default when supplied."""
    kind = camera_type(sensor.get("type", ""))
    if kind not in ("camera", "depth_camera", "thermal_camera", "wide_angle_camera",
                    "boundingbox_camera", "rgbd_camera", "segmentation_camera"):
        return None
    explicit = (sensor.findtext("camera/camera_info_topic") or "").strip()
    if explicit:
        return explicit
    topic = (sensor.findtext("topic") or "").strip() or default_topic
    if not topic:
        return None
    base = topic.removesuffix("/")
    if kind not in ("rgbd_camera", "segmentation_camera"):
        base = base.rpartition("/")[0]
    return base + "/camera_info"


def model(run: Run, mesh: Callable[[Leaf], str]) -> tuple[ET.Element, list[Diagnostic], dict[ET.Element, Place]]:
    """Build the model from the resolved robot and the settled simulator settings."""
    builder = _Model(run, mesh)
    builder.build()
    return builder.root, builder.found, builder.places


class _Model:
    def __init__(self, run: Run, mesh: Callable[[Leaf], str]):
        self.run, self.robot, self.mesh = run, run.robot, mesh
        self.root = ET.Element("sdf", version="1.11")
        self.declared_roots: dict[Path, Element] = {}
        self.root_links: dict[Path, Element] = {}
        for path, mount in self.robot.mounts.items():
            root = mount.node.get("root")
            if root is not None:
                self.declared_roots[path] = path, root.value
            self.root_links[path] = next(
                (path, name) for name in mount.node.named("links")
                if (path, name) not in self.robot.up or self.robot.up[path, name].joint is None)
        self.model = ET.SubElement(self.root, "model", name=self.robot.name,
                                   canonical_link=self.robot.text(self.body_of(self.robot.top)))
        self.names: dict[str, tuple[str, Place]] = {}
        self.found: list[Diagnostic] = []
        self.places: dict[ET.Element, Place] = {self.model: run.simulator.place}
        self.free = XmlContent(self.places, self.found)
        self.links: dict[Element, ET.Element] = {}
        self.joints: dict[str, ET.Element] = {}
        self.camera_info: dict[str, Place] = {}

    def build(self) -> None:
        for element in self.robot.elements():
            path, local = element
            node = self.robot.mounts[path].node
            if self.is_link(element):
                self.link(element, node["links"][local])
            else:
                self.frame(element, node["frames"][local])
        for element in self.robot.elements():
            if self.is_link(element):
                _, _, edge = self.placement(element)
                if edge is not None:
                    self.joint(element, edge)
        if self.run.simulated.get("fixed_base"):
            at = self.run.simulator["fixed_base"].place
            self.take("world_joint", "the fixed base joint", at)
            joint = ET.SubElement(self.model, "joint", name="world_joint", type="fixed")
            self.places[joint] = at
            self.free.text(joint, "parent", "world")
            self.free.text(joint, "child", self.robot.text(self.body_of(self.robot.top)))
        self.add_content()
        self.check_cameras(self.model)

    def add_content(self) -> None:
        generated = set(self.model)
        for path, driver in sorted(self.run.drivers.items()):
            gazebo = driver.values.get("gazebo") if driver is not None else None
            if gazebo is None:
                continue
            source = driver.blocks["gazebo"]
            for name, sensor in gazebo.get("sensors", {}).items():
                self.sensor(path, name, sensor, source["sensors"][name])
            self.plugins(gazebo.get("plugins", {}), source)
        self.plugins(self.run.simulated.get("plugins", {}), self.run.simulator)
        if "sdf" in self.run.simulated:
            self.free.merge(self.model, self.run.simulated["sdf"], self.run.simulator["sdf"])
        for child in self.model:
            if child not in generated:
                name = child.get("name")
                if child.tag in ("link", "frame", "joint") and name is not None:
                    self.take(name, f"{child.tag} '{name}'", self.places[child])
                if child.tag == "link" and child.find("inertial") is None:
                    shaped = any(item.tag in ("visual", "collision") for item in child)
                    self.missing_inertial(name or "<unnamed>", self.places[child], shaped)
            if child.tag == "link":
                self.check_link_names(child)

    def check_link_names(self, link: ET.Element) -> None:
        seen: dict[str, ET.Element] = {}
        for child in link:
            name = child.get("name")
            if child.tag not in ("collision", "visual", "sensor") or name is None:
                continue
            first = seen.get(name)
            if first is None:
                seen[name] = child
            else:
                self.report(catalogue.SDF_NAME_TAKEN,
                            f"'{name}' names both a {first.tag} and a {child.tag} in SDF link '{link.get('name')}'",
                            self.places[child], also=(Related(self.places[first].location(), "the first name"),))

    def sensor(self, path: Path, local: str, values: dict, source: Map) -> None:
        name = self.robot.text((path, local))
        target = values.get("at")
        joint = values.get("joint")
        attributes = {}
        if (target is None) == (joint is None):
            self.report(catalogue.SDF_INVALID_SENSOR_TARGET, f"sensor '{name}' needs exactly one of 'at' and 'joint'",
                        source.place)
            return
        if target is not None:
            element = path, target
            mount = self.robot.mounts[path].node
            if target not in mount["links"] and target not in mount.named("frames"):
                self.report(catalogue.SDF_INVALID_SENSOR_TARGET, f"sensor '{name}': no link or frame '{target}'",
                            source["at"].place)
                return
            host = self.links[self.body_of(element)]
            attributes["relative_to"] = self.robot.text(element)
        else:
            if joint not in self.robot.mounts[path].node.named("joints"):
                self.report(catalogue.SDF_INVALID_SENSOR_TARGET, f"sensor '{name}': no joint '{joint}'",
                            source["joint"].place)
                return
            host = self.joints.get(self.robot.text((path, joint)))
            if host is None:  # an unsupported joint was already reported
                return
        item = ET.SubElement(host, "sensor", name=name, type=values["type"])
        self.places[item] = source["type"].place
        if attributes or "origin" in values:
            origin = values.get("origin", {})
            pose = _numbers(v for key in ("xyz", "rpy") for v in origin.get(key, (0,) * 3))
            self.places[self.free.text(item, "pose", pose, **attributes)] = (source.get("origin") or source).place
        if "topic" in values:
            self.places[self.free.text(item, "topic", values["topic"])] = source["topic"].place
        if "sdf" in values:
            self.free.merge(item, values["sdf"], source["sdf"])

    def check_cameras(self, model: ET.Element) -> None:
        for child in model:
            if child.tag in ("link", "joint"):
                for sensor in child.findall("sensor"):
                    self.check_camera_info(sensor)
            elif child.tag == "model":
                self.check_cameras(child)

    def check_camera_info(self, sensor: ET.Element) -> None:
        info = camera_information_topic(sensor)
        if info is None:
            return
        explicit = sensor.find("camera/camera_info_topic")
        written = explicit if explicit is not None and (explicit.text or "").strip() else sensor.find("topic")
        at = self.places[written]
        key = info.removeprefix("/").removesuffix("/")
        first = self.camera_info.get(key)
        if first is None:
            self.camera_info[key] = at
        else:
            self.report(catalogue.SDF_CAMERA_INFO_TAKEN, f"two cameras share '{info}'", at,
                        also=(Related(first.location(), "the first camera topic"),))

    def plugins(self, plugins: dict, source: Map) -> None:
        for name, values in plugins.items():
            written = source["plugins"][name]
            item = ET.SubElement(self.model, "plugin", name=values["class"], filename=values["filename"])
            self.places[item] = written.place
            if "parameters" in values:
                self.free.merge(item, values["parameters"], written["parameters"])

    def simulation(self, element: ET.Element, path: Path, kind: str, name: str) -> None:
        values = self.run.simulation.get(path, {}).get(kind, {}).get(name, {})
        if "sdf" in values:
            written = self.robot.mounts[path].node["simulation"]["gazebo"][kind][name]["sdf"]
            self.free.merge(element, values["sdf"], written)

    def is_link(self, element: Element) -> bool:
        path, local = element
        return local in self.robot.mounts[path].node["links"]

    def body_of(self, element: Element) -> Element:
        """The link an element is fixed to, including the link of a declared root frame."""
        while not self.is_link(element):
            path, _ = element
            if element == self.declared_roots.get(path):
                return self.root_links[path]
            element = self.robot.up[element].parent
        return element

    def placement(self, element: Element) -> tuple[str, Iterable[float], Edge | None]:
        """The pose of a link and the edge that joins it. A root frame attaches to its own link."""
        edge = self.robot.up.get(element)
        if edge is None:
            return "__model__", (0,) * 6, None
        path, _ = element
        if element == self.root_links[path] and edge.parent == self.declared_roots.get(path):
            attachment = self.robot.up.get(edge.parent)
            if attachment is None:
                return "__model__", (*edge.origin[0], *edge.origin[1]), None
            xyz, rpy = attachment.pose.compose(edge.pose).xyz_rpy()
            return self.robot.text(attachment.parent), (*xyz, *rpy), attachment
        return self.robot.text(edge.parent), (*edge.origin[0], *edge.origin[1]), edge

    def take(self, name: str, what: str, place: Place) -> None:
        first = self.names.get(name)
        if first is None:
            self.names[name] = what, place
        else:
            self.report(catalogue.SDF_NAME_TAKEN, f"'{name}' names both {first[0]} and {what} in SDF", place,
                        also=(Related(first[1].location(), "the first name"),))

    def report(self, code: Code, message: str, place: Place, *, fix: Fix | None = None,
               also: tuple[Related, ...] = ()) -> None:
        self.found.append(Diagnostic(code, message, location=place.location(), entries=(place.entry.entry,),
                                     fix=fix, also=also))

    def frame(self, element: Element, node: Map) -> None:
        name = self.robot.text(element)
        self.take(name, f"frame '{name}'", node.place)
        path, _ = element
        if element == self.declared_roots.get(path):
            parent = self.root_links[path]
            xyz, rpy = self.robot.up[parent].pose.inverse().xyz_rpy()
        else:
            edge = self.robot.up[element]
            parent = edge.parent
            xyz, rpy = edge.origin
        frame = ET.SubElement(self.model, "frame", name=name, attached_to=self.robot.text(parent))
        self.places[frame] = node.place
        self.free.text(frame, "pose", _numbers((*xyz, *rpy)))

    def link(self, element: Element, node: Map) -> None:
        name = self.robot.text(element)
        self.take(name, f"link '{name}'", node.place)
        link = self.links[element] = ET.SubElement(self.model, "link", name=name)
        self.places[link] = node.place
        relative_to, pose, _ = self.placement(element)
        self.free.text(link, "pose", _numbers(pose), relative_to=relative_to)
        inertial = node.get("inertial")
        if inertial is None:
            self.missing_inertial(name, node.place, bool(node.named("visuals") or node.named("collisions")))
        else:
            out = self.free.singleton(link, "inertial")
            self.free.text(out, "pose", _origin(inertial))
            self.free.text(out, "mass", float_text(inertial["mass"].value))
            self.numeric_fields(self.free.singleton(out, "inertia"), inertial["inertia"], INERTIA.fields)
        for kind in ("visual", "collision"):
            for local, shape in node.named(kind + "s").items():
                item = self.shape(link, kind, f"{name}_{local}_{kind}", shape)
                self.simulation(item, element[0], kind + "s", f"{element[1]}/{local}")
        self.simulation(link, element[0], "links", element[1])

    def missing_inertial(self, name: str, place: Place, shaped: bool) -> None:
        fix = "give the link an inertial"
        if not shaped:
            fix += " or make it a frame"
        self.report(catalogue.SDF_MISSING_INERTIAL, f"link '{name}' has no inertial: Gazebo would give it a "
                    "mass of 1 kg", place, fix=Fix(fix))

    def shape(self, link: ET.Element, kind: str, name: str, node: Map) -> ET.Element:
        shape = ET.SubElement(link, kind, name=name)
        self.places[shape] = node.place
        self.free.text(shape, "pose", _origin(node))
        [(form, values)] = node["geometry"].items.items()
        geometry = self.free.singleton(self.free.singleton(shape, "geometry"), form)
        for key in GEOMETRY.fields[form].fields:
            value = values.get(key)
            if key == "file":
                self.free.text(geometry, "uri", self.mesh(value))
            elif value is not None:
                self.free.text(geometry, key, _numbers(value.value) if isinstance(value.value, list)
                      else float_text(value.value))
        if "material" in node:
            material = self.free.singleton(shape, "material")
            rgba = _numbers(node["material"]["color"].value)
            self.free.text(material, "ambient", rgba)
            self.free.text(material, "diffuse", rgba)
        return shape

    def joint(self, child: Element, edge: Edge) -> None:
        node = edge.joint
        kind = node["type"].value if node is not None else "fixed"
        self.take(edge.name, edge.what, edge.place)
        if kind in ("planar", "floating"):
            self.report(catalogue.SDF_UNSUPPORTED_JOINT,
                        f"joint '{edge.name}' has type '{kind}': SDF has no such joint type", node["type"].place)
            return
        joint = self.joints[edge.name] = ET.SubElement(self.model, "joint", name=edge.name,
                                                     type="revolute" if kind == "continuous" else kind)
        self.places[joint] = edge.place
        self.free.text(joint, "parent", self.robot.text(self.body_of(edge.parent)))
        self.free.text(joint, "child", self.robot.text(child))
        if kind != "fixed":
            self.axis(joint, child, kind, node)
        if node is not None:
            self.simulation(joint, child[0], "joints", node.place.path[-1])

    def axis(self, joint: ET.Element, child: Element, kind: str, node: Map) -> None:
        axis = self.free.singleton(joint, "axis")
        xyz = node.get("axis")
        self.free.text(axis, "xyz", _numbers(xyz.value if xyz is not None else AXIS))
        limit = node.get("limit")
        if limit is not None:
            self.numeric_fields(self.free.singleton(axis, "limit"), limit, LIMIT[2:] if kind == "continuous" else LIMIT)
        dynamics = node.get("dynamics")
        if dynamics is not None:
            self.numeric_fields(self.free.singleton(axis, "dynamics"), dynamics, ("damping", "friction"))
        mimic = node.get("mimic")
        if mimic is not None:
            target = self.robot.text((child[0], mimic["joint"].value))
            out = self.free.singleton(axis, "mimic", joint=target)
            for key, default in (("multiplier", 1), ("offset", 0), ("reference", 0)):
                value = mimic.get(key)
                self.free.text(out, key, float_text(value.value if value is not None else default))


    def numeric_fields(self, parent: ET.Element, node: Map, keys: Iterable[str]) -> None:
        for key in keys:
            if key in node:
                self.free.text(parent, key, float_text(node[key].value))


def _numbers(values: Iterable[float]) -> str:
    return " ".join(float_text(v) for v in values)


def _origin(node: Map) -> str:
    origin = node.named("origin")
    return _numbers(v for key in ("xyz", "rpy") for v in (origin[key].value if key in origin else (0,) * 3))
