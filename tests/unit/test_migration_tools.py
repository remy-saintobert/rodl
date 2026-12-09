"""The tools of the skill migrate-robot (a practice of the repository, no requirement ID): `compare_urdf.py` lists
what differs between a source URDF and the URDF generated from its migration, through a rename table;
`urdf_to_rodl.py` prints the content of a URDF in the fields of RODL (CMP-2, CMP-13, DRV-4, DRV-5, FMT-28, PRF-1)."""
import importlib.util
import re
import sys
from pathlib import Path

import pytest
from ruamel.yaml import YAML

SCRIPTS = Path(__file__).resolve().parents[2] / ".agents/skills/migrate-robot/scripts"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look the module up
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def tool():
    return load("compare_urdf")


ARM = """<robot name="arm">
  <link name="base"/>
  <link name="upper">
    <inertial><origin xyz="0 0 0.1"/><mass value="2.0"/>
      <inertia ixx="0.01" ixy="0" ixz="0" iyy="0.01" iyz="0" izz="0.005"/></inertial>
    <visual><origin xyz="0 0 0.1"/><geometry><mesh filename="package://v/upper.dae"/></geometry></visual>
    <collision><geometry><box size="0.1 0.1 0.2"/></geometry></collision>
  </link>
  <link name="lower"/>
  <link name="tool"/>
  <joint name="shoulder" type="revolute"><parent link="base"/><child link="upper"/>
    <origin xyz="0 0 0.2" rpy="0 0 1.5707963267948966"/><axis xyz="0 1 0"/>
    <limit lower="-3" upper="3" effort="100" velocity="2"/><dynamics damping="0.1"/></joint>
  <joint name="elbow" type="revolute"><parent link="upper"/><child link="lower"/>
    <origin xyz="0 0 0.3"/><axis xyz="0 1 0"/><limit lower="-2" upper="2" effort="50" velocity="2"/>
    <mimic joint="shoulder" multiplier="0.5"/></joint>
  <joint name="tool_joint" type="fixed"><parent link="lower"/><child link="tool"/><origin xyz="0 0 0.25"/></joint>
  <ros2_control name="arm_hw" type="system">
    <hardware><plugin>mock_components/GenericSystem</plugin><param name="rate">100</param></hardware>
    <joint name="shoulder">
      <command_interface name="position"><param name="min">-3</param><param name="max">3</param></command_interface>
      <state_interface name="position"><param name="initial_value">0.0</param></state_interface>
      <state_interface name="velocity"/>
    </joint>
  </ros2_control>
</robot>"""


def diff(tool, source, generated, names=None):
    return [str(item) for item in tool.compare(source, generated, names)]


def test_identical_robots_differ_in_nothing(tool):
    assert diff(tool, ARM, ARM) == []


def test_a_renamed_link_is_listed_unless_the_table_names_it(tool):
    renamed = ARM.replace('"lower"', '"forearm"')
    found = diff(tool, ARM, renamed)
    assert "link lower: only in the source" in found and "link forearm: only in the generated URDF" in found
    assert diff(tool, ARM, renamed, {"links": {"lower": "forearm"}}) == []


def test_a_renamed_moving_joint_is_listed_unless_the_table_names_it(tool):
    renamed = ARM.replace('"shoulder"', '"arm_shoulder"')
    assert "joint upper: named 'shoulder' in the source, 'arm_shoulder' generated" in diff(tool, ARM, renamed)
    assert diff(tool, ARM, renamed, {"joints": {"shoulder": "arm_shoulder"}}) == []


def test_a_renamed_fixed_joint_is_information(tool):
    found = tool.compare(ARM, ARM.replace('"tool_joint"', '"tool_frame"'))
    assert [str(item) for item in found] == ["info: joint tool: named 'tool_joint' in the source, 'tool_frame' generated"]
    assert all(item.info for item in found)


@pytest.mark.parametrize("change, expected", [
    (('xyz="0 0 0.3"', 'xyz="0 0 0.300001"'), "pose lower: differs by up to 1e-06 at random joint positions"),
    (('<axis xyz="0 1 0"/><limit lower="-2"', '<axis xyz="1 0 0"/><limit lower="-2"'),
     "joint lower: axis [0, 1, 0] in the source, [1, 0, 0] generated"),
    (('upper="2" effort="50"', 'upper="2.5" effort="50"'), "joint lower: limit upper 2 in the source, 2.5 generated"),
    (('damping="0.1"', 'damping="0.2"'), "joint upper: dynamics damping 0.1 in the source, 0.2 generated"),
    (('multiplier="0.5"', 'multiplier="0.6"'),
     "joint lower: mimic ('shoulder', 0.5, 0) in the source, ('shoulder', 0.6, 0) generated"),
    (('name="elbow" type="revolute"', 'name="elbow" type="continuous"'),
     "joint lower: type 'revolute' in the source, 'continuous' generated"),
    (('<parent link="lower"/><child link="tool"/>', '<parent link="upper"/><child link="tool"/>'),
     "joint tool: parent 'lower' in the source, 'upper' generated"),
    (('<mass value="2.0"/>', '<mass value="2.5"/>'), "inertial upper: mass, centre of mass or inertia differ"),
    (('izz="0.005"', 'izz="0.006"'), "inertial upper: mass, centre of mass or inertia differ"),
    (('package://v/upper.dae', 'package://v/other.dae'),
     "shape upper: visual 1: mesh 'package://v/upper.dae' in the source, 'package://v/other.dae' generated"),
    (('size="0.1 0.1 0.2"', 'size="0.1 0.1 0.3"'),
     "shape upper: collision 1: box [0.1, 0.1, 0.2] in the source, box [0.1, 0.1, 0.3] generated"),
])
def test_a_changed_value_is_listed(tool, change, expected):
    found = diff(tool, ARM, ARM.replace(*change))
    assert expected in found and all(not line.startswith("info") for line in found), found


def test_a_change_below_the_tolerance_is_nothing(tool):
    assert diff(tool, ARM, ARM.replace('xyz="0 0 0.3"', 'xyz="0 0 0.3000000000001"')) == []


def test_a_missing_inertial_is_listed(tool):
    found = diff(tool, ARM, ARM.replace('<inertial><origin xyz="0 0 0.1"/>', '<inertial_gone><origin xyz="0 0 0.1"/>')
                 .replace("</inertial>", "</inertial_gone>"))
    assert "inertial upper: only in the source" in found


def test_an_added_shape_is_listed(tool):
    extra = '<collision><geometry><sphere radius="0.1"/></geometry></collision></link>\n  <link name="lower"/>'
    found = diff(tool, ARM, ARM.replace('</link>\n  <link name="lower"/>', extra))
    assert "shape upper: 1 collision in the source, 2 generated" in found


@pytest.mark.parametrize("change, expected", [
    (("GenericSystem", "Other"), "ros2_control shoulder: plugin 'mock_components/GenericSystem' in the source, "
                                 "'mock_components/Other' generated"),
    (('<param name="rate">100</param>', '<param name="rate">50</param>'),
     "ros2_control shoulder: parameter 'rate' is '100' in the source, '50' generated"),
    (('<state_interface name="velocity"/>', ''),
     "ros2_control shoulder: joint shoulder: state interface 'velocity' only in the source"),
])
def test_a_changed_ros2_control_block_is_listed(tool, change, expected):
    assert expected in diff(tool, ARM, ARM.replace(*change))


def test_min_max_and_the_hardware_name_are_not_compared(tool):
    generated = ARM.replace('<param name="min">-3</param><param name="max">3</param>', "").replace("arm_hw", "arm")
    assert diff(tool, ARM, generated) == []


def test_a_block_without_counterpart_is_listed(tool):
    start, end = ARM.index("<ros2_control"), ARM.index("</ros2_control>") + len("</ros2_control>")
    assert diff(tool, ARM, ARM[:start] + ARM[end:]) == ["ros2_control shoulder: only in the source"]


@pytest.fixture
def files(tmp_path):
    (tmp_path / "a.urdf").write_text(ARM)
    (tmp_path / "b.urdf").write_text(ARM.replace('"lower"', '"forearm"'))
    return tmp_path


def test_the_command_line_lists_a_difference_with_status_1(tool, files, capsys):
    assert tool.main([str(files / "a.urdf"), str(files / "b.urdf")]) == 1
    assert "link lower: only in the source" in capsys.readouterr().out


def test_the_command_line_reads_the_rename_table(tool, files):
    (files / "names.yaml").write_text("links: {lower: forearm}\n")
    assert tool.main([str(files / "a.urdf"), str(files / "b.urdf"), "--names", str(files / "names.yaml")]) == 0


def test_only_information_gives_status_0(tool, tmp_path, capsys):
    (tmp_path / "a.urdf").write_text(ARM)
    (tmp_path / "b.urdf").write_text(ARM.replace('"tool_joint"', '"tool_frame"'))
    assert tool.main([str(tmp_path / "a.urdf"), str(tmp_path / "b.urdf")]) == 0
    assert capsys.readouterr().out == "info: joint tool: named 'tool_joint' in the source, 'tool_frame' generated\n"


@pytest.mark.parametrize("names, generated, message", [
    (None, None, "missing.urdf"),
    ("links: [lower\n", ARM, "names.yaml"),
    ("- lower\n", ARM, "names.yaml: not a mapping"),
    (None, ARM.replace('<child link="tool"/>', ""), "joint tool_joint: no <child>"),
])
def test_an_input_that_cannot_be_read_gives_status_2(tool, tmp_path, capsys, names, generated, message):
    (tmp_path / "a.urdf").write_text(ARM)
    args = [str(tmp_path / "a.urdf"), str(tmp_path / "missing.urdf")]
    if generated is not None:
        (tmp_path / "b.urdf").write_text(generated)
        args[1] = str(tmp_path / "b.urdf")
    if names is not None:
        (tmp_path / "names.yaml").write_text(names)
        args += ["--names", str(tmp_path / "names.yaml")]
    assert tool.main(args) == 2
    err = capsys.readouterr().err
    assert err.startswith("compare_urdf: ") and message in err, err


def test_the_lines_come_in_a_stable_order(tool):
    """Two runs list the same lines in the same order, whatever the hash seed (agents compare listings)."""
    source = ARM.replace("</ros2_control>", """<joint name="elbow"><param name="p">1</param></joint>
  </ros2_control>""").replace('<state_interface name="velocity"/>\n    </joint>',
                               '<state_interface name="velocity"/><param name="p">1</param>\n    </joint>')
    generated = source.replace('<param name="p">1</param>', '<param name="p">2</param>')
    assert diff(tool, source, generated) == [
        "ros2_control shoulder: joint elbow: parameter 'p' is '1' in the source, '2' generated",
        "ros2_control shoulder: joint shoulder: parameter 'p' is '1' in the source, '2' generated"]


def test_two_blocks_matched_the_same_way_are_listed(tool):
    """Blocks without joints, sensors or GPIOs are matched by their plugin: two such blocks cannot be told apart."""
    block = '<ros2_control name="x" type="system"><hardware><plugin>p/P</plugin></hardware></ros2_control>'
    source = ARM.replace("</robot>", block + block.replace('"x"', '"y"') + "</robot>")
    assert "ros2_control p/P: 2 blocks in the source, matched the same way" in diff(tool, source, source)


def test_a_relative_path_is_a_text_not_a_file(tool, tmp_path, monkeypatch):
    """A relative parameter is read by the plugin from where it runs: it is compared as written."""
    (tmp_path / "config").mkdir()
    (tmp_path / "config/x.yaml").write_text("x")
    monkeypatch.chdir(tmp_path)
    source = ARM.replace('<param name="rate">100</param>', '<param name="rate">config/x.yaml</param>')
    generated = ARM.replace('<param name="rate">100</param>', f'<param name="rate">{tmp_path}/config/x.yaml</param>')
    assert diff(tool, source, generated) == [
        f"ros2_control shoulder: parameter 'rate' is 'config/x.yaml' in the source, '{tmp_path}/config/x.yaml' generated"]


def test_a_mesh_is_compared_by_its_file_whatever_names_it(tool, tmp_path, monkeypatch):
    share = tmp_path / "prefix/share/v"
    share.mkdir(parents=True)
    (share / "upper.dae").write_text("mesh")
    (share / "copy.dae").write_text("mesh")
    (share / "other.dae").write_text("another mesh")
    monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path / "prefix"))
    assert diff(tool, ARM.replace("package://v/upper.dae", f"file://{share}/upper.dae"), ARM) == []
    assert diff(tool, ARM, ARM.replace("package://v/upper.dae", "package://v/copy.dae")) == []
    assert diff(tool, ARM, ARM.replace("package://v/upper.dae", "package://v/other.dae")) == [
        "shape upper: visual 1: mesh 'package://v/upper.dae' in the source, 'package://v/other.dae' generated"]


def test_a_package_is_also_found_in_a_folder_given(tool, tmp_path, monkeypatch, capsys):
    """A bundle just generated is not installed: its folder is given with --package-path."""
    monkeypatch.delenv("AMENT_PREFIX_PATH", raising=False)
    (tmp_path / "out/cell/meshes").mkdir(parents=True)
    (tmp_path / "out/cell/meshes/upper.dae").write_text("mesh")
    (tmp_path / "upper.dae").write_text("mesh")
    (tmp_path / "a.urdf").write_text(ARM.replace("package://v/upper.dae", str(tmp_path / "upper.dae")))
    (tmp_path / "b.urdf").write_text(ARM.replace("package://v/upper.dae", "package://cell/meshes/upper.dae"))
    args = [str(tmp_path / "a.urdf"), str(tmp_path / "b.urdf")]
    assert tool.main(args) == 1
    assert tool.main(args + ["--package-path", str(tmp_path / "out")]) == 0


# urdf_to_rodl.py

@pytest.fixture(scope="module")
def extract():
    return load("urdf_to_rodl")


VENDOR = ARM.replace('<link name="base"/>', '''<material name="grey"><color rgba="0.5 0.5 0.5 1"/></material>
  <gazebo reference="base"><mu1>0.2</mu1></gazebo>
  <link name="base">
    <visual name="shell"><geometry><mesh filename="file://PREFIX/share/v/base.dae" scale="0.001 0.001 0.001"/></geometry>
      <material name="grey"/></visual>
  </link>''').replace('izz="0.005"', 'izz="1e-05"').replace(
    '<dynamics damping="0.1"/>', '<dynamics damping="0.1"/><safety_controller k_velocity="10"/>').replace(
    "</ros2_control>", '''<sensor name="tcp_fts"><state_interface name="force.x"/><param name="frame_id">tool</param></sensor>
  </ros2_control>
  <transmission name="t"><type>transmission_interface/SimpleTransmission</type>
    <joint name="shoulder"><hardwareInterface>position</hardwareInterface></joint>
    <actuator name="m"><mechanicalReduction>2</mechanicalReduction></actuator></transmission>''')


def generated_urdf(tmp_path, component):
    """The URDF rodl generates for one component mounted alone, without prefix."""
    from rodl.bundle import generate_bundle
    from rodl.registry import read

    registry = tmp_path / "registry"
    registry.mkdir()
    with (registry / "c.rodl.yaml").open("w") as stream:
        YAML(typ="safe").dump({"schema": 1, "components": {"c@1.0.0": component},
                               "assemblies": {"cell@1.0.0": {"mounts": {"c": {"component": "c@1.0.0", "prefix": ""}}}},
                               "instances": {"c": {"version": "1.0.0", "assembly": "cell@1.0.0"}}}, stream)
    generate_bundle(read([str(registry)]), "cell", instances=["c"]).write(tmp_path / "out")
    return (tmp_path / "out/cell/instances/c.urdf").read_text()


def extracted(extract, text, monkeypatch, tmp_path):
    (tmp_path / "prefix/share/v").mkdir(parents=True, exist_ok=True)
    (tmp_path / "prefix/share/v/package.xml").write_text("<package/>")
    (tmp_path / "prefix/share/v/base.dae").write_text("mesh")
    monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path / "prefix"))
    return extract.extract(text.replace("PREFIX", str(tmp_path / "prefix")))


def test_numbers_are_written_as_in_the_urdf(extract, monkeypatch, tmp_path):
    text = extracted(extract, VENDOR, monkeypatch, tmp_path)
    assert "rpy: [0, 0, 1.5707963267948966]" in text and "izz: 1e-05" in text and "mass: 2.0" in text


def test_an_empty_leaf_link_on_a_fixed_joint_is_a_frame(extract, monkeypatch, tmp_path):
    data = YAML(typ="safe").load(extracted(extract, VENDOR, monkeypatch, tmp_path))
    assert data["frames"] == {"tool": {"parent": "lower", "origin": {"xyz": [0, 0, 0.25]}}}
    assert "tool" not in data["links"] and "tool_joint" not in data["joints"]
    assert data["links"]["lower"] == {}


def test_a_mesh_of_a_package_and_a_named_material(extract, monkeypatch, tmp_path):
    data = YAML(typ="safe").load(extracted(extract, VENDOR, monkeypatch, tmp_path))
    assert data["links"]["base"]["visuals"]["shell"] == {
        "geometry": {"mesh": {"file": "package://v/base.dae", "scale": [0.001, 0.001, 0.001]}},
        "material": {"color": [0.5, 0.5, 0.5, 1]}}
    assert list(data["links"]["upper"]["visuals"]) == ["visual"]


def test_a_ros2_control_block_gives_hardware_actuators_and_initial(extract, monkeypatch, tmp_path):
    data = YAML(typ="safe").load(extracted(extract, VENDOR, monkeypatch, tmp_path))
    assert data["ros2_control"] == {"arm_hw": {
        "plugin": "mock_components/GenericSystem", "parameters": {"rate": "100"}, "joints": ["shoulder"],
        "sensors": {"tcp_fts": {"state": {"force.x": None}, "parameters": {"frame_id": "tool"}}}}}
    assert data["actuators"] == {"m": {"joint": "shoulder", "reduction": 2, "command": ["position"],
                                       "state": ["position", "velocity"]}}
    assert data["initial"] == {"shoulder": 0.0}


def test_what_rodl_does_not_represent_is_listed(extract, monkeypatch, tmp_path):
    text = extracted(extract, VENDOR, monkeypatch, tmp_path)
    tail = text[text.index("# Not represented"):]
    assert "<gazebo reference=\"base\">" in tail and "safety_controller of joint shoulder" in tail


def test_the_extract_generates_the_same_robot(extract, tool, monkeypatch, tmp_path):
    """Round trip: the extract as a component, generated by rodl, compares equal to the source."""
    data = YAML(typ="safe").load(extracted(extract, VENDOR, monkeypatch, tmp_path))
    generated = generated_urdf(tmp_path, {key: data[key] for key in ("links", "joints", "frames", "actuators")
                                          if data.get(key)})
    source = VENDOR.replace("PREFIX", str(tmp_path / "prefix"))
    start, end = source.index("<ros2_control"), source.index("</ros2_control>") + len("</ros2_control>")
    found = [str(item) for item in tool.compare(source[:start] + source[end:], generated) if not item.info]
    assert found == []


def test_a_mimic_joint_listed_by_one_block_only_is_information(tool):
    """A vendor block may list its mimic joints; RODL gives them no actuator, so its block does not."""
    source = ARM.replace("<state_interface name=\"velocity\"/>\n    </joint>", """<state_interface name="velocity"/>
    </joint>
    <joint name="elbow"><command_interface name="position"/><state_interface name="position"/></joint>""")
    found = tool.compare(source, ARM)
    assert [str(item) for item in found] == ["info: ros2_control shoulder: joint elbow only in the source, a mimic joint"]


ROOTED = """<robot name="base">
  <link name="world"/>
  <link name="base_link"/>
  <link name="body"><inertial><mass value="1"/><inertia ixx="1" ixy="0" ixz="0" iyy="1" iyz="0" izz="1"/></inertial>
    <visual><geometry><box size="1 1 1"/></geometry></visual></link>
  <joint name="world_joint" type="fixed"><parent link="world"/><child link="base_link"/><origin xyz="1 0 0"/></joint>
  <link name="base"/>
  <joint name="base_link-base" type="fixed"><parent link="base_link"/><child link="base"/>
    <origin rpy="0 0 3.141592653589793"/></joint>
  <joint name="base_link-body" type="fixed"><parent link="base_link"/><child link="body"/>
    <origin xyz="0 0 0.1" rpy="0 0 3.141592653589793"/></joint>
</robot>"""


def test_an_empty_root_is_the_root_frame_and_world_is_left_out(extract, tool, tmp_path):
    """CMP-13: a vendor's empty base_link is the `root` frame, placed from the link it holds; `world` is the pose of
    the robot, which belongs to an assembly."""
    text = extract.extract(ROOTED)
    data = YAML(typ="safe").load(text)
    assert data["root"] == "base_link" and list(data["links"]) == ["body"] and "joints" not in data
    assert data["frames"]["base_link"]["parent"] == "body" and data["frames"]["base"]["parent"] == "base_link"
    assert "link world and its joint world_joint" in text[text.index("# Not represented"):]
    generated = generated_urdf(tmp_path, {key: data[key] for key in ("root", "links", "frames")})
    found = [str(item) for item in tool.compare(ROOTED, generated) if not item.info]
    assert found == []


def test_the_skills_name_tools_that_exist():
    skills = SCRIPTS.parent.parent
    for name in ("migrate-robot", "review-migration"):
        text = (skills / name / "SKILL.md").read_text(encoding="utf-8")
        for script in re.findall(r"(\w+\.py)", text):
            assert (SCRIPTS / script).is_file(), (name, script)
    assert "../migrate-robot/SKILL.md" in (skills / "review-migration/SKILL.md").read_text(encoding="utf-8")
    assert "review-migration" in (skills / "migrate-robot/SKILL.md").read_text(encoding="utf-8")


def test_an_actuator_is_named_after_its_transmission_or_its_joint(extract):
    """The vendor's transmission names the actuator; without one, `<joint>_motor`, `_joint` left out."""
    text = ARM.replace('"shoulder"', '"shoulder_joint"')
    data = YAML(typ="safe").load(extract.extract(text))
    assert list(data["actuators"]) == ["shoulder_motor"]


def test_an_empty_link_holding_only_frames_is_a_frame(extract):
    """A vendor flange: empty, on a fixed joint, holding only tool0."""
    text = ROOTED.replace('<link name="base"/>', '''<link name="base"/>
  <link name="flange"/><link name="tool0"/>
  <joint name="body-flange" type="fixed"><parent link="body"/><child link="flange"/><origin xyz="0 0 1"/></joint>
  <joint name="flange-tool0" type="fixed"><parent link="flange"/><child link="tool0"/><origin xyz="0 0 0.1"/></joint>''')
    data = YAML(typ="safe").load(extract.extract(text))
    assert data["frames"]["flange"] == {"parent": "body", "origin": {"xyz": [0, 0, 1]}}
    assert data["frames"]["tool0"] == {"parent": "flange", "origin": {"xyz": [0, 0, 0.1]}}
    assert list(data["links"]) == ["body"]


def test_an_empty_world_root_of_the_source_is_information(tool):
    """The pose of a robot is that of its mount: a source `world` is expected to go."""
    generated = ROOTED.replace('<link name="world"/>', "").replace(
        '<joint name="world_joint" type="fixed"><parent link="world"/><child link="base_link"/><origin xyz="1 0 0"/></joint>', "")
    assert [str(item) for item in tool.compare(ROOTED, generated)] == [
        "info: link world: only in the source, an empty root: the pose of the robot is that of its mount"]


def test_a_derived_initial_value_of_zero_is_nothing(tool):
    """DRV-5: RODL writes `initial_value` 0 on every state but position; a source without it means the same."""
    generated = ARM.replace('<state_interface name="velocity"/>',
                            '<state_interface name="velocity"><param name="initial_value">0.0</param></state_interface>')
    assert diff(tool, ARM, generated) == []
    other = generated.replace('<param name="initial_value">0.0</param></state_interface>',
                              '<param name="initial_value">1.0</param></state_interface>')
    assert diff(tool, ARM, other) == [
        "ros2_control shoulder: joint shoulder: state interface 'position' parameter 'initial_value' is '0.0' in the "
        "source, '1.0' generated",
        "ros2_control shoulder: joint shoulder: state interface 'velocity' parameter 'initial_value' only in the "
        "generated URDF"]


def test_a_parameter_naming_one_file_two_ways_is_the_same(tool, tmp_path, monkeypatch):
    """xacro writes the path of a package file, RODL `package://`: installing the bundle makes it the path."""
    (tmp_path / "prefix/share/drv/resources").mkdir(parents=True)
    (tmp_path / "prefix/share/drv/resources/script").write_text("x")
    monkeypatch.setenv("AMENT_PREFIX_PATH", str(tmp_path / "prefix"))
    source = ARM.replace('<param name="rate">100</param>',
                         f'<param name="script">{tmp_path}/prefix/share/drv/resources/script</param>')
    generated = ARM.replace('<param name="rate">100</param>', '<param name="script">package://drv/resources/script</param>')
    assert diff(tool, source, generated) == []


def test_mimic_joints_get_no_actuator(extract):
    """A mimic joint follows another: RODL gives it no actuator, even when the vendor's block lists it."""
    text = ARM.replace("</ros2_control>", '''<joint name="elbow"><command_interface name="position"/></joint>
  </ros2_control>''')
    data = YAML(typ="safe").load(extract.extract(text))
    assert [a["joint"] for a in data["actuators"].values()] == ["shoulder"]
    assert "joint elbow of <ros2_control> 'arm_hw': a mimic joint, no actuator" in text_of(extract, text)


def text_of(extract, text):
    out = extract.extract(text)
    return out[out.index("# Not represented"):]


def test_what_a_shape_or_block_holds_beyond_rodl_is_listed(extract):
    text = ARM.replace('<collision><geometry><box size="0.1 0.1 0.2"/></geometry></collision>',
                       '<collision><geometry><box size="0.1 0.1 0.2"/></geometry><surface><mu>1</mu></surface>'
                       '</collision>').replace('<ros2_control name="arm_hw" type="system">',
                                               '<ros2_control name="arm_hw" type="system" rw_rate="0">')
    tail = text_of(extract, text)
    assert "<surface> in a collision of link upper" in tail and "rw_rate=\"0\" of <ros2_control> 'arm_hw'" in tail


def test_the_root_can_be_chosen(extract):
    """A vendor test file holds the product under a base of its own: `--root` starts the robot at the product."""
    data = YAML(typ="safe").load(extract.extract(ROOTED, root="body"))
    assert "root" not in data and list(data["links"]) == ["body"] and "frames" not in data
    text = ROOTED.replace('<link name="body">', '<link name="screw"/>\n  <link name="body">').replace(
        '<joint name="base_link-body" type="fixed"><parent link="base_link"/>',
        '<joint name="base_link-screw" type="fixed"><parent link="base_link"/><child link="screw"/></joint>\n'
        '  <joint name="screw-body" type="fixed"><parent link="screw"/>')
    out = extract.extract(text, root="screw")
    data = YAML(typ="safe").load(out)
    assert data["root"] == "screw" and data["frames"]["screw"]["parent"] == "body"
    assert "links and joints above screw: base, base_link, world" in out


def test_an_empty_root_holding_a_chain_of_frames_is_the_root_frame(extract):
    """Frames aside means every frame, a flange holding tool0 included."""
    text = ROOTED.replace('<link name="base"/>', '''<link name="base"/>
  <link name="flange"/><link name="tool0"/>
  <joint name="base_link-flange" type="fixed"><parent link="base_link"/><child link="flange"/></joint>
  <joint name="flange-tool0" type="fixed"><parent link="flange"/><child link="tool0"/></joint>''')
    data = YAML(typ="safe").load(extract.extract(text))
    assert data["root"] == "base_link" and data["frames"]["flange"]["parent"] == "base_link"


def test_the_command_line_prints_the_extract(extract, tmp_path, capsys):
    (tmp_path / "a.urdf").write_text(ROOTED)
    assert extract.main([str(tmp_path / "a.urdf"), "--root", "body"]) == 0
    assert capsys.readouterr().out == extract.extract(ROOTED, root="body")


@pytest.mark.parametrize("text, message", [
    (None, "missing.urdf"),
    (ROOTED, "no link nowhere"),
    (ROOTED.replace('<inertia ixx="1" ixy="0" ixz="0" iyy="1" iyz="0" izz="1"/>', ""), "link body: no <inertia>"),
    (ROOTED.replace('<child link="body"/>', ""), "joint base_link-body: no <child>"),
    (ROOTED.replace('<geometry><box size="1 1 1"/></geometry>', ""), "link body: a visual without <geometry>"),
])
def test_an_input_that_cannot_be_read_gives_status_2_and_says_where(extract, tmp_path, capsys, text, message):
    path = tmp_path / ("missing.urdf" if text is None else "a.urdf")
    if text is not None:
        path.write_text(text)
    assert extract.main([str(path)] + (["--root", "nowhere"] if message == "no link nowhere" else [])) == 2
    err = capsys.readouterr().err
    assert err.startswith("urdf_to_rodl: ") and message in err, err
