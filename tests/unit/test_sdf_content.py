"""SDF material, free XML, plugins and sensors (GZ-7, GZ-8, GZ-14 to GZ-17, GZ-19, GZ-23, GZ-24)."""
from pathlib import Path

import pytest

from rodl.execution.profiles import deployment
from rodl.execution.scopes import settle
from rodl.execution.sdf import model
from rodl.registry import read

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/registry"
CONTROLLERS = "package://bundle/controllers.yaml"


def generate(registry, name):
    assert registry.diagnostics == []
    run, found = deployment(registry, name)
    assert run is not None, found
    assert settle(run, lambda place, path: f"package://bundle/{path}", CONTROLLERS) == []
    tree, found, _ = model(run, lambda file: file.value)
    return tree, found


def test_example_simulation_content_and_plugins():
    root, found = generate(read([EXAMPLES]), "cell_07_gazebo")
    assert found == []
    tree = root.find("model")
    palm = tree.find("link[@name='gripper_palm']")
    assert palm.findtext("collision/surface/friction/ode/mu") == "0.9"
    touch = palm.find("sensor[@name='gripper_touch']")
    assert touch.find("topic") is None
    contact = touch.find("contact")
    assert contact.findtext("collision") == "gripper_palm_shell_collision"
    assert contact.findtext("topic") == "gripper/touch"
    depth = tree.find("link[@name='wrist_camera_body']/sensor[@name='wrist_camera_depth']")
    assert depth.get("type") == "depth_camera"
    assert depth.find("pose").get("relative_to") == "wrist_camera_optical"
    assert [float(x) for x in depth.findtext("pose").split()][3:] == pytest.approx([1.570796, -1.570796, 0])
    assert depth.findtext("topic") == "wrist_camera/depth"
    assert depth.findtext("gz_frame_id") == "wrist_camera_optical"
    assert tree.findtext("plugin[@filename='gz_ros2_control-system']/parameters") == CONTROLLERS


def custom(tmp_path, *, sdf="{}", sensors=None, second_mount=False, simulation="", chosen=True):
    mounts = "\n      extra: {component: test_body@1.0.0, attach: {to: test/base}}" if second_mount else ""
    driver = "test_driver@1.0.0/test" if chosen else "none"
    drivers = f", extra: {{driver: {driver}}}" if second_mount else ""
    if simulation:
        joint = "type: revolute, limit: {lower: -1, upper: 1, effort: 10, velocity: 5}"
    else:
        joint = "type: fixed"
        simulation = "        joints: {tip_joint: {sdf: {provide_feedback: true}}}\n"
    text = f"""schema: 1
components:
  test_body@1.0.0:
    links:
      base:
        inertial: {{mass: 1, inertia: {{ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}}
        visuals:
          shape: {{geometry: {{box: {{size: [1, 1, 1]}}}}, material: {{color: [0.2, 0.3, 0.4, 1]}}}}
          mesh: {{geometry: {{mesh: {{file: mesh.dae}}}}}}
        collisions:
          pad: {{geometry: {{box: {{size: [1, 1, 1]}}}}}}
      tip: {{inertial: {{mass: 1, inertia: {{ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}}}}
    joints:
      tip_joint: {{{joint}, parent: base, child: tip}}
    simulation:
      gazebo:
{simulation}drivers:
  test_driver@1.0.0:
    component: test_body@^1.0.0
    drivers:
      test:
        gazebo:
          sensors: {sensors or '{force: {type: force_torque, joint: tip_joint, origin: {xyz: [0, 0, 0.1]}}}'}
          plugins: {{joint: {{filename: joint-lib, class: "joint::Plugin", parameters: {{joint_name: "${{joint:tip_joint}}"}}}}}}
assemblies:
  a@1.0.0:
    mounts:
      test: {{component: test_body@1.0.0}}{mounts}
instances:
  i: {{version: 1.0.0, assembly: a@1.0.0}}
profiles:
  p@1.0.0:
    assembly: a@1.0.0
    drivers: {{test: {{driver: {driver}}}{drivers}}}
    simulator:
      engine: gazebo
      sdf: {sdf}
deployments:
  g: {{instance: i, profile: p@1.0.0}}
"""
    (tmp_path / "test.rodl.yaml").write_text(text, encoding="utf-8")
    return generate(read([tmp_path]), "g")


def test_material_and_force_sensor_on_a_fixed_joint(tmp_path):
    root, found = custom(tmp_path)
    assert found == []
    mat = root.find("model/link/visual/material")
    assert mat.findtext("ambient") == mat.findtext("diffuse") == "0.2 0.3 0.4 1.0"
    joint = root.find("model/joint[@name='test_tip_joint']")
    assert joint.findtext("provide_feedback") == "true"
    force = joint.find("sensor[@name='test_force']")
    assert force.get("type") == "force_torque"
    assert force.findtext("pose") == "0.0 0.0 0.1 0.0 0.0 0.0"
    assert root.findtext("model/plugin[@name='joint::Plugin']/joint_name") == "test_tip_joint"


def test_named_xml_merges_with_a_link_and_lists_append(tmp_path):
    root, found = custom(tmp_path, sdf='''{link: {"@name": "${link:test/base}", gravity: false, light: [
        {"@name": first, "@type": point, cast_shadows: true}, {"@name": second, "@type": spot}]}}''')
    assert found == []
    links = root.findall("model/link[@name='test_base']")
    assert len(links) == 1
    assert links[0].findtext("gravity") == "false"
    lights = links[0].findall("light")
    assert [l.attrib for l in lights] == [{"name": "first", "type": "point"}, {"name": "second", "type": "spot"}]
    assert lights[0].findtext("cast_shadows") == "true"


@pytest.mark.parametrize("sdf", [
    '{link: {"@name": "${link:test/base}", inertial: {mass: 22}}}',
    '{link: {"@name": "${link:test/base}", pose: {"@relative_to": nope}}}',
])
def test_free_content_cannot_replace_generated_values(tmp_path, sdf):
    _, found = custom(tmp_path, sdf=sdf)
    [error] = found
    assert error.code.name == "sdf.generated-value"
    assert error.location.file.endswith("test.rodl.yaml")


@pytest.mark.parametrize("value, field, parent", [
    ("inertial: {mass: [22]}", "mass", "inertial"),
    ("inertial: [{mass: 22}]", "inertial", "link"),
    ("pose: [zero]", "pose", "link"),
])
def test_a_list_cannot_duplicate_a_generated_singleton(tmp_path, value, field, parent):
    root, found = custom(tmp_path, sdf='{link: {"@name": "${link:test/base}", ' + value + '}}')
    [error] = found
    assert error.code.name == "sdf.generated-value"
    assert f"'{field}' in <{parent}>" in error.message
    assert error.fix is not None
    text = (tmp_path / "test.rodl.yaml").read_text()
    assert value in text.splitlines()[error.location.line - 1]
    link = root.find("model/link[@name='test_base']")
    owner = link if parent == "link" else link.find(parent)
    assert len(owner.findall(field)) == 1


def test_invalid_xml_name_is_rejected(tmp_path):
    _, found = custom(tmp_path, sdf='{"bad name": 3}')
    [error] = found
    assert error.code.name == "sdf.invalid-content"


@pytest.mark.parametrize("target", ["at: nowhere", "joint: nowhere", "at: base, joint: tip_joint", ""])
def test_a_sensor_requires_one_existing_host(tmp_path, target):
    _, found = custom(tmp_path, sensors="{probe: {type: imu" + (", " + target if target else "") + "}}")
    [error] = found
    assert error.code.name == "sdf.invalid-sensor-target"
    assert "test_probe" in error.message


def test_two_cameras_cannot_share_camera_info(tmp_path):
    _, found = custom(tmp_path, sensors=(
        "{depth: {type: depth_camera, at: base, topic: depth}, "
        "color: {type: camera, at: base, topic: color}}"))
    [error] = found
    assert error.code.name == "sdf.camera-info-taken"
    assert "test/camera_info" in error.message
    assert len(error.also) == 1


@pytest.mark.parametrize("second_mount", [False, True])
def test_cameras_cannot_share_an_explicit_info_topic(tmp_path, second_mount):
    camera = "type: camera, at: base, sdf: {camera: {camera_info_topic: /shared}}"
    sensors = ("{depth: {" + camera + "}, color: {" + camera + "}}"
               if not second_mount else "{depth: {" + camera + "}}")
    if second_mount:
        sensors = sensors.replace("at: base,", "at: base, topic: depth,")
    _, found = custom(tmp_path, sensors=sensors, second_mount=second_mount)
    [error] = found
    assert error.code.name == "sdf.camera-info-taken"
    assert error.message == "two cameras share '/shared'"
    assert error.location.file.endswith("test.rodl.yaml")
    assert len(error.also) == 1


@pytest.mark.parametrize("raw", [
    'topic: test/color',
    'camera: {camera_info_topic: test/camera_info}',
])
def test_a_free_xml_camera_can_conflict_with_a_driver_camera(tmp_path, raw):
    sdf = ('{link: {"@name": "${link:test/base}", '
           'sensor: {"@name": added, "@type": camera, ' + raw + '}}}')
    _, found = custom(tmp_path, sdf=sdf, sensors="{depth: {type: camera, at: base, topic: depth}}")
    [error] = found
    assert error.code.name == "sdf.camera-info-taken"
    assert error.message == "two cameras share 'test/camera_info'"
    text = (tmp_path / "test.rodl.yaml").read_text().splitlines()
    assert raw in text[error.location.line - 1]
    assert "topic: depth" in text[error.also[0].location.line - 1]


def test_camera_topics_are_checked_after_the_model_is_merged(tmp_path):
    root, found = custom(
        tmp_path, sensors="{depth: {type: camera, at: base, topic: depth}, "
                          "color: {type: camera, at: base, topic: color}}",
        sdf='''{link: {"@name": "${link:test/base}",
                  sensor: {"@name": test_color, camera: {camera_info_topic: test/color_info}}}}''')
    assert found == []
    assert root.findtext(".//sensor[@name='test_color']/camera/camera_info_topic") == "test/color_info"


def test_cameras_without_written_topics_have_no_inferred_conflict(tmp_path):
    root, found = custom(tmp_path, sensors="{depth: {type: camera, at: base}, color: {type: camera, at: base}}")
    assert found == []
    assert len(root.findall("model/link/sensor")) == 2
    assert root.find(".//sensor/topic") is None


def test_a_sensor_cannot_have_a_shape_name_on_its_host(tmp_path):
    _, found = custom(tmp_path, sensors="{base_shape_visual: {type: imu, at: base}}")
    [error] = found
    assert error.code.name == "sdf.name-taken"
    assert "test_base_shape_visual" in error.message
    assert error.location.line > error.also[0].location.line


def test_an_unnamed_merge_needs_one_matching_child(tmp_path):
    _, found = custom(tmp_path, sdf='''{link: {"@name": "${link:test/base}", visual: {cast_shadows: true}}}''')
    [error] = found
    assert error.code.name == "sdf.invalid-content"
    assert error.message == "<visual> in <link> matches more than one element"


def test_component_xml_and_gazebo_references_reach_the_model_without_a_driver(tmp_path):
    simulation = """\
        links:
          base:
            sdf: {gravity: false, self_collide: true, battery: {"@name": main, voltage: 24}}
        collisions:
          base/pad:
            sdf: {surface: {friction: {ode: {mu: 0.8}}, contact: {ode: {kp: 1e5, min_depth: 0.01}}}, max_contacts: 4}
        visuals:
          base/shape:
            sdf:
              material: {pbr: {metal: {albedo_map: "${file:maps/albedo.png}"}}}
              plugin: {"@name": sample, "@filename": sample-lib, bodyname: "${link:base}"}
        joints:
          tip_joint:
            sdf: {axis: {dynamics: {spring_stiffness: 5}, xyz: {"@expressed_in": "${frame:base}"}}}
"""
    root, found = custom(tmp_path, simulation=simulation, chosen=False, sdf='''{
        static: true,
        gripper: {"@name": sample, gripper_link: "${link:test/tip}"},
        link: {"@name": "${link:test/base}",
               light: {"@name": lamp, pose: {"@relative_to": "${frame:test/base}"}}}
    }''')
    assert found == []
    model = root.find("model")
    base = model.find("link[@name='test_base']")
    assert base.findtext("gravity") == "false"
    assert base.findtext("self_collide") == "true"
    assert base.findtext("battery[@name='main']/voltage") == "24"
    pad = base.find("collision[@name='test_base_pad_collision']")
    assert pad.findtext("surface/friction/ode/mu") == "0.8"
    assert float(pad.findtext("surface/contact/ode/kp")) == 1e5
    assert pad.findtext("surface/contact/ode/min_depth") == "0.01"
    assert pad.findtext("max_contacts") == "4"
    shape = base.find("visual[@name='test_base_shape_visual']")
    assert shape.findtext("material/pbr/metal/albedo_map") == "package://bundle/maps/albedo.png"
    assert shape.findtext("plugin/bodyname") == "test_base"
    assert base.findtext("visual[@name='test_base_mesh_visual']/geometry/mesh/uri") == "mesh.dae"
    joint = model.find("joint[@name='test_tip_joint']")
    assert joint.findtext("axis/dynamics/spring_stiffness") == "5"
    assert joint.find("axis/xyz").get("expressed_in") == "test_base"
    assert model.findtext("static") == "true"
    assert model.findtext("gripper/gripper_link") == "test_tip"
    assert base.find("light/pose").get("relative_to") == "test_base"


def test_camera_and_plugin_references_reach_free_xml(tmp_path):
    root, found = custom(tmp_path, sensors='''{
        depth: {type: camera, at: base, topic: "camera/image", sdf: {
            gz_frame_id: "${frame:base}",
            camera: {optical_frame_id: "${frame:base}", camera_info_topic: "${topic:camera/info}",
                     trigger_topic: "${topic:camera/trigger}"},
            plugin: {"@filename": sample, parent_frame: "${frame:base}",
                     link_name: "${link:base}", left_joint: "${joint:tip_joint}", topic: "${topic:camera/raw}"}}}
        }
    ''')
    assert found == []
    sensor = root.find("model/link/sensor[@name='test_depth']")
    assert sensor.findtext("pose") == "0.0 0.0 0.0 0.0 0.0 0.0"
    assert sensor.findtext("camera/optical_frame_id") == "test_base"
    assert sensor.findtext("camera/camera_info_topic") == "test/camera/info"
    assert sensor.findtext("camera/trigger_topic") == "test/camera/trigger"
    assert sensor.findtext("plugin/parent_frame") == "test_base"
    assert sensor.findtext("plugin/link_name") == "test_base"
    assert sensor.findtext("plugin/left_joint") == "test_tip_joint"
    assert sensor.findtext("plugin/topic") == "test/camera/raw"


def test_a_link_added_through_free_xml_also_needs_inertial(tmp_path):
    _, found = custom(tmp_path, sdf='{link: {"@name": extra}}')
    [error] = found
    assert error.code.name == "sdf.missing-inertial"
    assert "link 'extra' has no inertial" in error.message
    assert error.location.file.endswith("test.rodl.yaml")


def test_named_map_cannot_duplicate_generated_inertial(tmp_path):
    _, found = custom(tmp_path, sdf='{link: {"@name": test_base, inertial: {"@name": extra, mass: 22}}}')
    [error] = found
    assert error.code.name == "sdf.generated-value"
    assert "inertial" in error.message


@pytest.mark.parametrize("kind", ["logical_camera", "rgbd_camera", "segmentation_camera"])
def test_distinct_sensor_topics_do_not_collide_for_these_types(tmp_path, kind):
    _, found = custom(tmp_path, sensors=(
        "{left: {type: KIND, at: base, topic: left}, right: {type: KIND, at: base, topic: right}}"
        .replace("KIND", kind)))
    assert found == []


@pytest.mark.parametrize("kind", ["rgbd_camera", "segmentation_camera", "rgbd", "segmentation"])
def test_camera_information_below_sensor_topic_collides_with_image_sibling(tmp_path, kind):
    _, found = custom(tmp_path, sensors=(
        "{left: {type: KIND, at: base, topic: depth}, right: {type: camera, at: base, topic: depth/image}}"
        .replace("KIND", kind)))
    [error] = found
    assert error.code.name == "sdf.camera-info-taken"
    assert "test/depth/camera_info" in error.message


def test_camera_information_compares_transport_names_in_default_namespace(tmp_path):
    _, found = custom(tmp_path, sensors=(
        "{left: {type: depth, at: base, topic: depth}, right: {type: camera, at: base, "
        "sdf: {camera: {camera_info_topic: /test/camera_info/}}}}"))
    [error] = found
    assert error.code.name == "sdf.camera-info-taken"
