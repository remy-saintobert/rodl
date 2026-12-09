"""Plan a launch from a bundle and a platform (BND-24 to BND-30, PKG-2)."""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest


from rodl_launch import plan as P

URDF = """<robot name="cell">
  <link name="l"><visual><mesh filename="package://cell/meshes/a.dae"/>
  <mesh filename="package://other/meshes/b.dae"/></visual></link>
  <ros2_control name="arm" type="system">
    <param name="script">/share/cell/scripts/arm.py</param>
  </ros2_control>
</robot>
"""
SDF = '<sdf version="1.9"><model name="cell"><uri>/share/cell/x.dae</uri></model></sdf>'
WORLD = '<sdf version="1.9"><world name="w"><physics name="p" type="dart"><max_step_size>0.5</max_step_size></physics></world></sdf>'
WORLD_NO_PHYSICS = '<sdf version="1.9"><world name="w"/></sdf>'
DRIVERS = {
    "schema": 1,
    "description": "robot.urdf",
    "drivers": {
        "b/c": {"driver": "node_drv", "parameters": "drivers/b/c.yaml"},
        "a": {"driver": "node_drv"},
    },
    "controllers": {"file": "controllers.yaml", "names": ["arm_trajectory", "jsb"]},
    "ros2_control": ["arm"],
}
PLATFORM = {"drivers": {"node_drv": {"package": "pkg", "executable": "exe"}}}


def make_bundle(tmp_path, drivers=None, deployment="d1"):
    bundle = tmp_path / "cell"
    dep = bundle / "deployments" / deployment
    dep.mkdir(parents=True)
    (dep / "robot.urdf").write_text(URDF)
    (dep / "robot.sdf").write_text(SDF)
    (dep / "controllers.yaml").write_text("controller_manager: {}\n")
    data = DRIVERS if drivers is None else drivers
    (dep / "drivers.yaml").write_text(json.dumps(data))
    return bundle


def sim_drivers(**simulator):
    data = dict(DRIVERS)
    data["simulator"] = {"engine": "gazebo", "model": "robot.sdf", **simulator}
    return data


def sim_platform(tmp_path, world=WORLD, pose=(0, 0, 0, 0, 0, 0)):
    path = tmp_path / "world.sdf"
    path.write_text(world)
    return {**PLATFORM, "world": str(path), "pose": list(pose)}


def run(tmp_path, drivers=None, platform=None, **kw):
    bundle = make_bundle(tmp_path, drivers)
    return P.plan(bundle, "d1", PLATFORM if platform is None else platform, tmp_path / "work", **kw)


def names(pl):
    return [p.name for p in pl.processes]


def proc(pl, name):
    return next(p for p in pl.processes if p.name == name)


def params(pl, path):
    return json.loads(pl.files[path])["/**"]["ros__parameters"]


# read_platform


def write_platform(tmp_path, text):
    path = tmp_path / "plat" / "platform.yaml"
    path.parent.mkdir(exist_ok=True)
    path.write_text(text)
    return path


def test_read_platform_defaults(tmp_path):
    """Bundle contract, section 4: defaults of a platform file."""
    assert P.read_platform(write_platform(tmp_path, "{}\n")) == {"drivers": {}, "pose": [0, 0, 0, 0, 0, 0]}


def test_read_platform_world_is_absolute(tmp_path):
    """Bundle contract, section 4: the world is relative to the platform file."""
    path = write_platform(tmp_path, "world: w/x.sdf\npose: [1, 2, 3, 0, 0, 0.5]\n")
    got = P.read_platform(path)
    assert got["world"] == str(path.parent.resolve() / "w" / "x.sdf")
    assert got["pose"] == [1, 2, 3, 0, 0, 0.5]


@pytest.mark.parametrize("text, message", [
    ("foo: 1\n", "platform: unknown field 'foo'"),
    ("drivers: {d: {package: p, executable: e, foo: 1}}\n", "platform: driver 'd': unknown field 'foo'"),
    ("drivers: {d: {executable: e}}\n", "platform: driver 'd': no 'package'"),
    ("drivers: {d: {package: p}}\n", "platform: driver 'd': executable or launch, one of them"),
    ("drivers: {d: {package: p, executable: e, launch: l}}\n", "platform: driver 'd': executable or launch, one of them"),
    ("drivers: {d: {package: p, executable: e, as: node}}\n", "platform: driver 'd': unknown field 'as'"),
    ("pose: [1, 2]\n", "platform: pose: six numbers"),
])
def test_read_platform_errors(tmp_path, text, message):
    """Bundle contract, section 4: errors of a platform file."""
    with pytest.raises(P.PlanError) as err:
        P.read_platform(write_platform(tmp_path, text))
    assert str(err.value) == message


# plan: errors


def test_unknown_deployment(tmp_path):
    """Bundle contract, section 3: a deployment must exist."""
    bundle = make_bundle(tmp_path)
    with pytest.raises(P.PlanError) as err:
        P.plan(bundle, "nope", PLATFORM, tmp_path / "work")
    assert str(err.value) == f"no deployment 'nope' in {bundle}"


def test_schema_two(tmp_path):
    """Bundle contract, section 3: schema 1 only."""
    with pytest.raises(P.PlanError) as err:
        run(tmp_path, {**DRIVERS, "schema": 2})
    assert str(err.value) == "drivers.yaml: schema 2, 1 expected"


def test_unknown_drivers_in_one_message(tmp_path):
    """Bundle contract, section 4: unknown drivers all reported, sorted."""
    drivers = {**DRIVERS, "drivers": {
        "b": {"driver": "y"}, "a": {"driver": "x"}, "c": {"driver": "y"}, "d": {"driver": "node_drv"}}}
    with pytest.raises(P.PlanError) as err:
        run(tmp_path, drivers)
    assert str(err.value) == "the platform does not know the driver 'x' (mounts a); 'y' (mounts b, c)"


def test_unknown_inactive(tmp_path):
    """Bundle contract, section 3: an inactive controller must exist."""
    with pytest.raises(P.PlanError) as err:
        run(tmp_path, inactive=("zzz",))
    assert str(err.value) == "inactive: no controller 'zzz'"


# description


def test_description_is_given_as_it_is(tmp_path):
    """Bundle contract, draft 13, section 5: an installed bundle needs no replacement."""
    pl = run(tmp_path)
    assert params(pl, str((tmp_path / "work").resolve() / "robot_state_publisher.yaml"))["robot_description"] == URDF


@pytest.mark.parametrize("name", ["robot.sdf", "controllers.yaml", "drivers.yaml", "drivers/b/c.yaml"])
def test_bundle_not_installed(tmp_path, name):
    """Bundle contract, draft 13, section 5: the sources of a bundle are refused."""
    bundle = make_bundle(tmp_path)
    path = bundle / "deployments" / "d1" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((path.read_text() if path.exists() else "") + "\n# package://cell/x\n")
    with pytest.raises(P.PlanError) as err:
        P.plan(bundle, "d1", PLATFORM, tmp_path / "work")
    assert str(err.value) == f"the bundle is not installed: {path.resolve()} has package://cell/"


# no simulator


def test_no_simulator_processes(tmp_path):
    """Bundle contract, section 4: processes without a simulator."""
    pl = run(tmp_path)
    assert names(pl) == ["robot_state_publisher", "controller_manager", "a", "b/c", "controllers"]
    work = (tmp_path / "work").resolve()
    assert not hasattr(pl, "cwd")
    assert params(pl, str(work / "robot_state_publisher.yaml"))["use_sim_time"] is False
    cm = proc(pl, "controller_manager")
    assert (cm.package, cm.executable) == ("controller_manager", "ros2_control_node")
    assert cm.parameters == [str((tmp_path / "cell").resolve() / "deployments" / "d1" / "controllers.yaml")]
    sp = proc(pl, "controllers")
    assert (sp.package, sp.executable) == ("controller_manager", "spawner")
    assert sp.arguments == ["arm_trajectory", "jsb", "--controller-manager-timeout", "60"]


def test_empty_ros2_control_has_no_manager(tmp_path):
    """Bundle contract, section 3: empty ros2_control needs no manager."""
    pl = run(tmp_path, {**DRIVERS, "ros2_control": []})
    assert "controller_manager" not in names(pl)


def test_no_controllers(tmp_path):
    """Bundle contract, section 3: no controllers, no spawner, no parameter file."""
    data = {k: v for k, v in DRIVERS.items() if k != "controllers"}
    pl = run(tmp_path, data)
    assert names(pl) == ["robot_state_publisher", "controller_manager", "a", "b/c"]
    assert proc(pl, "controller_manager").parameters == []


# drivers


def test_controllers_file_without_names(tmp_path):
    """Bundle contract, draft 16, sections 1 and 3: the file of the controller manager, with no controller to spawn."""
    pl = run(tmp_path, {**DRIVERS, "controllers": {"file": "controllers.yaml", "names": []}})
    assert proc(pl, "controller_manager").parameters == [
        str((tmp_path / "cell").resolve() / "deployments" / "d1" / "controllers.yaml")]
    assert "controllers" not in names(pl)


def test_node_driver(tmp_path):
    """Bundle contract, draft 13, sections 2 and 3: a node gets the parameter file of the bundle, unchanged."""
    pl = run(tmp_path)
    drv = proc(pl, "b/c")
    assert (drv.package, drv.executable, drv.node, drv.launch) == ("pkg", "exe", "b_c", False)
    time = str((tmp_path / "work").resolve() / "use_sim_time.yaml")
    assert drv.parameters == [str((tmp_path / "cell").resolve() / "deployments" / "d1" / "drivers" / "b" / "c.yaml"), time]
    assert params(pl, time) == {"use_sim_time": False}


def test_node_driver_without_parameters(tmp_path):
    """Bundle contract, draft 13, section 2: no parameters, no file."""
    pl = run(tmp_path)
    assert proc(pl, "a").parameters == [str((tmp_path / "work").resolve() / "use_sim_time.yaml")]
    assert proc(pl, "a").node == "a"


def test_launch_driver(tmp_path):
    """Bundle contract, draft 13, section 3: a launch file gets the mount, the parameter file and the clock."""
    pl = run(tmp_path, platform={"drivers": {"node_drv": {"package": "pkg", "launch": "cam.launch.py"}}})
    path = str((tmp_path / "cell").resolve() / "deployments" / "d1" / "drivers" / "b" / "c.yaml")
    drv = proc(pl, "b/c")
    assert (drv.package, drv.executable, drv.launch, drv.node) == ("pkg", "cam.launch.py", True, "")
    assert drv.arguments == ["mount:=b/c", "parameters:=" + path, "use_sim_time:=false"]
    assert drv.parameters == []
    assert proc(pl, "a").arguments == ["mount:=a", "parameters:=", "use_sim_time:=false"]


# simulator


def sim(tmp_path, pose=(0, 0, 0, 0, 0, 0), world=WORLD, gui=False, **simulator):
    return run(tmp_path, sim_drivers(**simulator), sim_platform(tmp_path, world, pose), gui=gui)


def world_root(pl, tmp_path):
    return ET.fromstring(pl.files[str((tmp_path / "work").resolve() / "world.sdf")])


def test_simulator_processes(tmp_path):
    """Bundle contract, section 4: processes with a simulator."""
    pl = sim(tmp_path)
    assert names(pl) == ["robot_state_publisher", "simulator", "a", "b/c", "clock", "controllers"]
    work = (tmp_path / "work").resolve()
    assert params(pl, str(work / "robot_state_publisher.yaml"))["use_sim_time"] is True
    assert params(pl, str(work / "use_sim_time.yaml"))["use_sim_time"] is True
    clock = proc(pl, "clock")
    assert (clock.package, clock.executable) == ("ros_gz_bridge", "parameter_bridge")
    assert clock.arguments == ["/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock"]


def test_simulator_world_include_and_pose(tmp_path):
    """Bundle contract, section 4: the model is included in the world at the pose."""
    pl = sim(tmp_path, pose=(1, 2, 0.5, 0, 0, 3))
    inc = world_root(pl, tmp_path).find("world").find("include")
    assert inc.find("uri").text == f"file://{(tmp_path / 'cell').resolve()}/deployments/d1/robot.sdf"
    assert inc.find("pose").text == "1 2 0.5 0 0 3"


def test_simulator_step_replaced(tmp_path):
    """Bundle contract, section 4: step sets max_step_size."""
    physics = world_root(sim(tmp_path, step=0.001), tmp_path).find("world").findall("physics")
    assert len(physics) == 1
    assert physics[0].find("max_step_size").text == "0.001"


def test_simulator_step_creates_max_step_size(tmp_path):
    """Bundle contract, section 4: max_step_size created when absent."""
    world = '<sdf><world name="w"><physics name="p" type="dart"/></world></sdf>'
    physics = world_root(sim(tmp_path, world=world, step=0.0005), tmp_path).find("world").find("physics")
    assert physics.find("max_step_size").text == "0.0005"


def test_simulator_step_creates_physics(tmp_path):
    """Bundle contract, section 4: physics created when absent."""
    physics = world_root(sim(tmp_path, world=WORLD_NO_PHYSICS, step=0.001), tmp_path).find("world").find("physics")
    assert (physics.get("type"), physics.get("name")) == ("ignored", "platform")
    assert physics.find("max_step_size").text == "0.001"
    assert physics.find("real_time_factor").text == "1"


def test_simulator_without_step_leaves_physics(tmp_path):
    """Bundle contract, section 4: without step the physics is untouched."""
    root = world_root(sim(tmp_path), tmp_path)
    assert root.find("world").find("physics").find("max_step_size").text == "0.5"
    other = tmp_path / "other"
    other.mkdir()
    root = world_root(sim(other, world=WORLD_NO_PHYSICS), other)
    assert root.find("world").find("physics") is None


def test_simulator_arguments(tmp_path):
    """Bundle contract, section 4: arguments of gz."""
    pl = sim(tmp_path, solver="dartsim")
    s = proc(pl, "simulator")
    assert (s.package, s.executable) == (None, "gz")
    assert s.arguments == ["sim", "-r", "-s", "--headless-rendering", "--physics-engine",
                           "gz-physics-dartsim-plugin", params_world(tmp_path)]
    for sub in ("x", "y"):
        (tmp_path / sub).mkdir()
    assert sim(tmp_path / "x", gui=True).processes[1].arguments == ["sim", "-r", params_world(tmp_path / "x")]
    assert "--physics-engine" not in proc(sim(tmp_path / "y"), "simulator").arguments


def params_world(tmp_path):
    return str((tmp_path / "work").resolve() / "world.sdf")


def test_simulator_other_engine(tmp_path):
    """Bundle contract, section 4: only gazebo."""
    with pytest.raises(P.PlanError) as err:
        run(tmp_path, sim_drivers(engine="mujoco"), sim_platform(tmp_path))
    assert str(err.value) == "no simulator for engine 'mujoco'"


def test_simulator_no_world(tmp_path):
    """Bundle contract, section 4: the platform must give a world."""
    with pytest.raises(P.PlanError) as err:
        run(tmp_path, sim_drivers(), PLATFORM)
    assert str(err.value) == "platform: no world, the deployment needs one"


def test_simulator_world_without_world_element(tmp_path):
    """Bundle contract, section 4: the world file needs a world."""
    platform = sim_platform(tmp_path, world="<sdf/>")
    with pytest.raises(P.PlanError) as err:
        run(tmp_path, sim_drivers(), platform)
    assert str(err.value) == f"{platform['world']}: no <world>"


# inactive


def test_inactive(tmp_path):
    """Bundle contract, section 3: inactive controllers have their own spawner."""
    pl = run(tmp_path, inactive=("jsb",))
    assert names(pl)[-2:] == ["controllers", "controllers_inactive"]
    assert proc(pl, "controllers").arguments == ["arm_trajectory", "--controller-manager-timeout", "60"]
    assert proc(pl, "controllers_inactive").arguments == ["jsb", "--inactive", "--controller-manager-timeout", "60"]


def test_all_inactive(tmp_path):
    """Bundle contract, section 3: all inactive, only the second spawner."""
    pl = run(tmp_path, inactive=("arm_trajectory", "jsb"))
    assert "controllers" not in names(pl)
    assert proc(pl, "controllers_inactive").arguments == [
        "arm_trajectory", "jsb", "--inactive", "--controller-manager-timeout", "60"]


# write


def test_plan_writes_nothing_and_write_writes_all(tmp_path):
    """Bundle contract, section 4: plan writes nothing; write writes every file."""
    pl = run(tmp_path)
    assert pl.files
    assert not (tmp_path / "work").exists()
    P.write(pl)
    for path, text in pl.files.items():
        assert Path(path).read_text() == text


def test_namespaced_ros_processes_target_the_robot_controller_manager(tmp_path):
    bundle = make_bundle(tmp_path)
    pl = P.plan(bundle, "d1", PLATFORM, tmp_path / "work", namespace="/fleet/r1/")
    assert proc(pl, "robot_state_publisher").namespace == "/fleet/r1"
    assert proc(pl, "controller_manager").namespace == "/fleet/r1"
    assert proc(pl, "b/c").namespace == "/fleet/r1"
    assert proc(pl, "controllers").arguments[-2:] == ["-c", "/fleet/r1/controller_manager"]


def test_namespaced_sdf_rewrites_listed_topics_and_sets_plugin_namespace(tmp_path):
    data = sim_drivers(topics=["/arm/image"])
    bundle = make_bundle(tmp_path, data)
    sdf = bundle / "deployments/d1/robot.sdf"
    source = """<sdf><model name="cell"><link name="head"><sensor name="a" type="camera">
      <topic>/arm/image</topic><camera><trigger_topic>owner/raw</trigger_topic></camera>
      </sensor></link>
      <plugin filename="gz_ros2_control-system">
        <ros><remapping>other:=kept</remapping><remapping>/tf:=/shared</remapping></ros>
        <custom topic="arm/image"/>
      </plugin></model></sdf>"""
    sdf.write_text(source)
    work = tmp_path / "work"
    pl = P.plan(bundle, "d1", sim_platform(tmp_path), work, namespace="fleet/r1")
    rewritten = ET.fromstring(pl.files[str(work / "robot.sdf")])
    assert rewritten.findtext(".//topic") == "fleet/r1/arm/image"
    assert rewritten.findtext(".//trigger_topic") == "owner/raw"
    assert rewritten.find(".//custom").get("topic") == "fleet/r1/arm/image"
    assert rewritten.findtext(".//plugin/ros/namespace") == "/fleet/r1"
    assert [r.text for r in rewritten.findall(".//plugin/ros/remapping")] == [
        "other:=kept", "/tf:=tf", "/tf_static:=tf_static"]
    assert world_root(pl, tmp_path).findtext("world/include/uri") == (work / "robot.sdf").as_uri()
    assert proc(pl, "clock").namespace == ""
    assert sdf.read_text() == source


def test_a_smaller_platform_step_is_kept(tmp_path):
    world = WORLD.replace("0.5", "0.0005")
    tree = world_root(sim(tmp_path, world=world, step=0.001), tmp_path)
    assert tree.findtext("world/physics/max_step_size") == "0.0005"


def test_implicit_camera_info_collision_in_the_selected_world(tmp_path):
    bundle = make_bundle(tmp_path, sim_drivers())
    sdf = bundle / "deployments/d1/robot.sdf"
    sdf.write_text("""<sdf><model name="cell"><link name="head">
      <sensor name="one" type="camera"><camera/></sensor>
      <sensor name="two" type="camera"><camera><camera_info_topic>
        /world/w/model/cell/link/head/sensor/one/camera_info
      </camera_info_topic></camera></sensor></link></model></sdf>""")
    with pytest.raises(P.PlanError, match=r"one/camera_info.*one.*two"):
        P.plan(bundle, "d1", sim_platform(tmp_path), tmp_path / "work")


def test_world_relative_include_keeps_its_resource_location(tmp_path):
    local = tmp_path / "scenery" / "floor.sdf"
    local.parent.mkdir()
    local.write_text("<sdf/>")
    world = '<sdf><world name="w"><include><uri>scenery/floor.sdf</uri></include></world></sdf>'
    tree = world_root(sim(tmp_path, world=world), tmp_path)
    assert tree.findtext("world/include/uri") == local.as_uri()


def test_caps_default_physics_without_increasing_it(tmp_path):
    tree = world_root(sim(tmp_path, world=WORLD_NO_PHYSICS, step=0.005), tmp_path)
    assert float(tree.findtext("world/physics/max_step_size", "0.001")) == 0.001


def test_mount_called_clock_is_still_namespaced(tmp_path):
    data = {**DRIVERS, "drivers": {"clock": {"driver": "node_drv"}}}
    bundle = make_bundle(tmp_path, data)
    pl = P.plan(bundle, "d1", PLATFORM, tmp_path / "work", namespace="r1")
    assert proc(pl, "clock").namespace == "/r1"


@pytest.mark.parametrize("text", ["[]", "drivers: []", "drivers: [x]", "pose: 0", "world: []", "invalid: ["])
def test_bad_platform_structure_reports_the_file(tmp_path, text):
    path = write_platform(tmp_path, text)
    with pytest.raises(P.PlanError, match=str(path)):
        P.read_platform(path)
