"""Plan of a launch: what to write and what to start, from a bundle and a platform file. No ROS import."""
import dataclasses
import json
import math
import re
import xml.etree.ElementTree as ET
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

from rodl.execution.sdf import camera_information_topic
from rodl.execution.sdf_validation import camera_type


class PlanError(Exception):
    pass


@dataclasses.dataclass
class Process:
    name: str  # unique label
    package: "str | None"  # None: `executable` is a command, not a ROS executable
    executable: str
    arguments: list = dataclasses.field(default_factory=list)
    parameters: list = dataclasses.field(default_factory=list)  # absolute paths of parameter files
    node: str = ""  # name of the node
    namespace: str = ""
    launch: bool = False  # `executable` is a launch file of the package


@dataclasses.dataclass
class Plan:
    files: dict  # absolute path in `work` -> text to write before starting
    processes: list


def _load(path):
    return YAML(typ="safe").load(Path(path).read_text())


def read_platform(path):
    path = Path(path).resolve()
    try:
        data = _load(path)
    except (OSError, YAMLError, UnicodeError) as error:
        raise PlanError(f"{path}: {error}") from error
    if data is None:
        data = {}
    if not isinstance(data, dict) or any(not isinstance(key, str) for key in data):
        raise PlanError(f"{path}: platform must be a map with text keys")
    unknown = sorted(set(data) - {"drivers", "world", "pose"})
    if unknown:
        raise PlanError(f"platform: unknown field '{unknown[0]}'")
    drivers = data.get("drivers", {})
    if not isinstance(drivers, dict):
        raise PlanError(f"{path}: platform drivers must be a map")
    for name, driver in drivers.items():
        if not isinstance(name, str) or not isinstance(driver, dict) or any(
                not isinstance(key, str) for key in driver):
            raise PlanError(f"{path}: platform driver mappings need a text name and a map with text keys")
        unknown = sorted(set(driver) - {"package", "executable", "launch"})
        if unknown:
            raise PlanError(f"platform: driver '{name}': unknown field '{unknown[0]}'")
        if "package" not in driver:
            raise PlanError(f"platform: driver '{name}': no 'package'")
        if ("executable" in driver) == ("launch" in driver):
            raise PlanError(f"platform: driver '{name}': executable or launch, one of them")
        if any(not isinstance(value, str) or not value for value in driver.values()):
            raise PlanError(f"{path}: platform driver '{name}' fields must be nonempty texts")
    pose = data.get("pose", [0] * 6)
    if not isinstance(pose, list):
        raise PlanError(f"{path}: platform pose must be a list")
    if len(pose) != 6 or not all(type(x) in (int, float) and math.isfinite(x) for x in pose):
        raise PlanError("platform: pose: six numbers")
    out = {"drivers": drivers, "pose": pose}
    if "world" in data:
        if not isinstance(data["world"], str) or not data["world"]:
            raise PlanError(f"{path}: platform world must be a nonempty path")
        out["world"] = str((path.parent / data["world"]).resolve())
    return out


def _params(values):
    return json.dumps({"/**": {"ros__parameters": values}}, indent=2)


def _spawner(name, controllers, inactive):
    if not controllers:
        return []
    arguments = [*controllers, *(["--inactive"] if inactive else []), "--controller-manager-timeout", "60"]
    return [Process(name, "controller_manager", "spawner", arguments)]


def _namespace_model(tree, topics, namespace):
    listed = {topic.lstrip("/") for topic in topics}

    def mounted(text):
        topic = (text or "").strip().lstrip("/")
        return f"{namespace[1:]}/{topic}" if topic in listed else text

    for element in tree.iter():
        element.text = mounted(element.text)
        for key, value in element.attrib.items():
            element.set(key, mounted(value))
        if element.tag == "plugin" and "gz_ros2_control" in element.get("filename", ""):
            ros = element.find("ros")
            if ros is None:
                ros = ET.SubElement(element, "ros")
            ns = ros.find("namespace")
            if ns is None:
                ns = ET.SubElement(ros, "namespace")
            ns.text = namespace
            for source in ("/tf", "/tf_static"):
                for remap in ros.findall("remapping"):
                    if (remap.text or "").partition(":=")[0].strip() == source:
                        ros.remove(remap)
                ET.SubElement(ros, "remapping").text = f"{source}:={source[1:]}"


def _check_camera_topics(world, model):
    # Gazebo Harmonic supplies a scoped name and a sensor-specific suffix to each sensor.
    seen = {}

    def visit(element, scope):
        name = element.get("name")
        if not name or element.tag not in ("model", "link", "joint", "sensor"):
            return
        scope += f"/{element.tag}/{name}"
        if element.tag == "sensor":
            kind = camera_type(element.get("type", ""))
            suffix = {"rgbd_camera": "", "depth_camera": "/depth_image",
                      "segmentation_camera": "/segmentation", "boundingbox_camera": "/boundingbox"}.get(kind, "/image")
            topic = camera_information_topic(element, scope + suffix)
            if topic:
                key = topic.strip("/")
                if key in seen:
                    raise PlanError(f"camera information topic '/{key}' is shared by '{seen[key]}' and '{scope}'")
                seen[key] = scope
        else:
            for child in element:
                visit(child, scope)

    scope = f"/world/{world.get('name', 'default')}"
    for child in world.findall("model") + model.findall("model"):
        visit(child, scope)


def plan(bundle, deployment, platform, work, inactive=(), gui=False, *, namespace=""):
    namespace = namespace.strip("/")
    if namespace and not re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*(?:/[a-zA-Z_][a-zA-Z_0-9]*)*", namespace):
        raise PlanError(f"invalid ROS namespace '{namespace}'")
    if namespace:
        namespace = "/" + namespace
    bundle = Path(bundle).resolve()
    work = Path(work).resolve()
    folder = bundle / "deployments" / deployment
    if not folder.is_dir():
        raise PlanError(f"no deployment '{deployment}' in {bundle}")
    data = _load(folder / "drivers.yaml")
    if data.get("schema") != 1:
        raise PlanError(f"drivers.yaml: schema {data.get('schema')}, 1 expected")
    mounts = data.get("drivers") or {}
    known = platform.get("drivers", {})
    unknown = {}
    for mount, entry in sorted(mounts.items()):
        if entry["driver"] not in known:
            unknown.setdefault(entry["driver"], []).append(mount)
    if unknown:
        listing = "; ".join(f"'{d}' (mounts {', '.join(m)})" for d, m in sorted(unknown.items()))
        raise PlanError(f"the platform does not know the driver {listing}")
    controllers = data.get("controllers") or {}
    names = list(controllers.get("names") or [])
    for name in inactive:
        if name not in names:
            raise PlanError(f"inactive: no controller '{name}'")
    simulator = data.get("simulator")
    sim_time = simulator is not None
    files, processes = {}, []
    for path in sorted(folder.rglob("*")):
        if path.suffix in (".sdf", ".yaml") and f"package://{bundle.name}/" in path.read_text():
            raise PlanError(f"the bundle is not installed: {path} has package://{bundle.name}/")

    time = str(work / "use_sim_time.yaml")
    files[time] = _params({"use_sim_time": sim_time})
    rsp = str(work / "robot_state_publisher.yaml")
    files[rsp] = _params({"robot_description": (folder / data["description"]).read_text(), "use_sim_time": sim_time})
    processes.append(Process("robot_state_publisher", "robot_state_publisher", "robot_state_publisher",
                             parameters=[rsp]))

    if simulator:
        if simulator.get("engine") != "gazebo":
            raise PlanError(f"no simulator for engine '{simulator.get('engine')}'")
        if "world" not in platform:
            raise PlanError("platform: no world, the deployment needs one")
        world_file = Path(platform["world"]).resolve()
        tree = ET.parse(world_file)
        world = tree.getroot().find("world")
        if world is None:
            raise PlanError(f"{platform['world']}: no <world>")
        for uri in world.iter("uri"):
            value = (uri.text or "").strip()
            if value and "://" not in value and not Path(value).is_absolute():
                local = world_file.parent / value
                if local.exists():
                    uri.text = local.resolve().as_uri()
        include = ET.SubElement(world, "include")
        model = folder / simulator["model"]
        assembled = ET.parse(model)
        if namespace:
            _namespace_model(assembled, simulator.get("topics", ()), namespace)
            model = work / "robot.sdf"
            files[str(model)] = ET.tostring(assembled.getroot(), encoding="unicode")
        _check_camera_topics(world, assembled.getroot())
        ET.SubElement(include, "uri").text = model.as_uri()
        ET.SubElement(include, "pose").text = " ".join(str(x) for x in platform["pose"])
        if "step" in simulator:
            physics = world.find("physics")
            if physics is None:
                physics = ET.SubElement(world, "physics", {"type": "ignored", "name": "platform"})
                ET.SubElement(physics, "real_time_factor").text = "1"
            step = physics.find("max_step_size")
            if step is None:
                step = ET.SubElement(physics, "max_step_size")
            if step.text is None:
                step.text = str(min(0.001, simulator["step"]))
            elif float(step.text) > simulator["step"]:
                step.text = str(simulator["step"])
        world_path = str(work / "world.sdf")
        files[world_path] = ET.tostring(tree.getroot(), encoding="unicode")
        arguments = ["sim", "-r"] + ([] if gui else ["-s", "--headless-rendering"])
        if simulator.get("solver"):
            arguments += ["--physics-engine", f"gz-physics-{simulator['solver']}-plugin"]
        processes.append(Process("simulator", None, "gz", arguments + [world_path]))
    elif data.get("ros2_control"):
        file = [str(folder / controllers["file"])] if controllers else []
        processes.append(Process("controller_manager", "controller_manager", "ros2_control_node",
                                 parameters=file))

    for mount, entry in sorted(mounts.items()):
        driver = known[entry["driver"]]
        path = str(folder / entry["parameters"]) if "parameters" in entry else ""
        if "launch" in driver:
            processes.append(Process(mount, driver["package"], driver["launch"], [
                f"mount:={mount}", f"parameters:={path}", f"use_sim_time:={str(sim_time).lower()}"], launch=True))
        else:
            processes.append(Process(mount, driver["package"], driver["executable"], parameters=[*filter(None, [path]), time],
                                     node=mount.replace("/", "_")))

    clock = None
    if simulator:
        clock = Process("clock", "ros_gz_bridge", "parameter_bridge", ["/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"])
        processes.append(clock)
    processes += _spawner("controllers", [n for n in names if n not in inactive], False)
    processes += _spawner("controllers_inactive", [n for n in names if n in inactive], True)
    if namespace:
        for process in processes:
            if process.package is None or process is clock:
                continue
            process.namespace = namespace
            if process.launch:
                process.arguments.append(f"namespace:={namespace}")
            if process.package == "controller_manager" and process.executable == "spawner":
                process.arguments.extend(["-c", f"{namespace}/controller_manager"])
    return Plan(files, processes)


def write(plan):
    for path, text in plan.files.items():
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        Path(path).write_text(text)
