"""The URDF of an instance (CMP-8, CMP-10, CMP-11, CMP-13, bundle contract §1: `instances/<instance>.urdf` and the
joints RODL adds)."""
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path

from rodl.description.robot import robot
from rodl.description.urdf import urdf
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]

ARM = """\
components:
  table@1.0.0: {links: {top: {}}}
  arm@1.0.0:
    root: mount_point
    links:
      shoulder:
        inertial:
          mass: 2
          origin: {xyz: [0, 0, 0.1]}
          inertia: {ixx: 0.1, ixy: 0, ixz: 0, iyy: 0.1, iyz: 0, izz: 0.05}
        visuals:
          shell:
            origin: {rpy: [0, 0, "${pi/2}"]}
            geometry: {box: {size: [0.1, 0.1, 0.2]}}
            material: {color: [1, 0.5, 0, 1]}
        collisions: {hull: {geometry: {cylinder: {radius: 0.05, length: 0.2}}}}
      forearm: {}
    joints:
      elbow:
        type: revolute
        parent: shoulder
        child: forearm
        origin: {xyz: [0, 0, 0.3]}
        axis: [0, 0, 1]
        limit: {lower: -1, upper: 1, effort: 10, velocity: 2}
    frames: {mount_point: {parent: shoulder, origin: {xyz: [0, 0, -0.05]}}}
assemblies:
  cell@1.0.0:
    mounts:
      table: {component: table@1.0.0}
      arm: {component: arm@1.0.0, attach: {to: table/top, origin: {xyz: [0.2, 0, 0]}}}
instances:
  u: {version: 1.0.0, assembly: cell@1.0.0}
"""


def no_mesh(file):
    raise AssertionError("no mesh expected")


def written(tmp_path, text, name="u", mesh=no_mesh):
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + textwrap.dedent(text), encoding="utf-8")
    reg = read([tmp_path])
    assert reg.diagnostics == []
    r, found = robot(reg, name)
    assert r is not None, found
    return urdf(r, mesh)


def one(text, name="u"):
    """A component `c@1.0.0` written as `text` (YAML, its fields), mounted alone."""
    return ("components:\n  c@1.0.0:\n" + textwrap.indent(textwrap.dedent(text), "    ")
            + "assemblies:\n  a@1.0.0: {mounts: {m: {component: c@1.0.0, prefix: ''}}}\n"
            + f"instances:\n  {name}: {{version: 1.0.0, assembly: a@1.0.0}}\n")


def joint(text, name):
    [element] = [j for j in ET.fromstring(text).findall("joint") if j.get("name") == name]
    return element


def test_the_text_of_an_instance(tmp_path):
    """Links, then joints in the order of their child; shapes named `<link>_<shape>_visual` (CMP-11); the root
    frame an empty link above the link without parent (CMP-13); a pose written is written as it is."""
    assert written(tmp_path, ARM) == """\
<?xml version="1.0"?>
<robot name="u">
  <link name="table_top" />
  <link name="arm_shoulder">
    <inertial>
      <origin xyz="0.0 0.0 0.1" rpy="0.0 0.0 0.0" />
      <mass value="2.0" />
      <inertia ixx="0.1" ixy="0.0" ixz="0.0" iyy="0.1" iyz="0.0" izz="0.05" />
    </inertial>
    <visual name="arm_shoulder_shell_visual">
      <origin xyz="0.0 0.0 0.0" rpy="0.0 0.0 1.5707963267948966" />
      <geometry>
        <box size="0.1 0.1 0.2" />
      </geometry>
      <material name="arm_shoulder_shell">
        <color rgba="1.0 0.5 0.0 1.0" />
      </material>
    </visual>
    <collision name="arm_shoulder_hull_collision">
      <origin xyz="0.0 0.0 0.0" rpy="0.0 0.0 0.0" />
      <geometry>
        <cylinder radius="0.05" length="0.2" />
      </geometry>
    </collision>
  </link>
  <link name="arm_forearm" />
  <link name="arm_mount_point" />
  <joint name="arm_mount_point_frame" type="fixed">
    <origin xyz="0.0 0.0 0.05" rpy="0.0 0.0 0.0" />
    <parent link="arm_mount_point" />
    <child link="arm_shoulder" />
  </joint>
  <joint name="arm_elbow" type="revolute">
    <origin xyz="0.0 0.0 0.3" rpy="0.0 0.0 0.0" />
    <parent link="arm_shoulder" />
    <child link="arm_forearm" />
    <axis xyz="0.0 0.0 1.0" />
    <limit lower="-1.0" upper="1.0" effort="10.0" velocity="2.0" />
  </joint>
  <joint name="arm_attachment" type="fixed">
    <origin xyz="0.2 0.0 0.0" rpy="0.0 0.0 0.0" />
    <parent link="table_top" />
    <child link="arm_mount_point" />
  </joint>
</robot>
"""


def test_numbers_in_their_shortest_exact_form(tmp_path):
    """CMP-11: what reads back the same float, with a point or an exponent; -0.0 is 0.0."""
    text = written(tmp_path, one("""\
        links: {a: {}, b: {}}
        joints: {j: {type: fixed, parent: a, child: b, origin: {xyz: [1e-05, -0.0, "${1/3}"], rpy: ["${pi}", 0, 0]}}}
        """))
    assert joint(text, "j").find("origin").attrib == {"xyz": "1e-05 0.0 0.3333333333333333",
                                                      "rpy": "3.141592653589793 0.0 0.0"}


def test_a_pose_computed_is_written_from_its_matrix(tmp_path):
    """ASM-4: an attachment by `from` is `origin` times the inverse of the pose of `from`."""
    text = written(tmp_path, """\
        components:
          t@1.0.0: {links: {body: {}}, frames: {tip: {parent: body, origin: {xyz: [0, 0, 0.1], rpy: [0, 0, "${pi/2}"]}}}}
        assemblies:
          a@1.0.0: {mounts: {b: {component: t@1.0.0}, c: {component: t@1.0.0, attach: {to: b/tip, from: tip}}}}
        instances:
          u: {version: 1.0.0, assembly: a@1.0.0}
        """)
    origin = joint(text, "c_attachment").find("origin").attrib
    xyz, rpy = ([float(x) for x in origin[k].split()] for k in ("xyz", "rpy"))
    assert [round(x, 12) for x in xyz] == [0, 0, -0.1] and [round(x, 12) for x in rpy] == [0, 0, -1.570796326795]


def test_what_urdf_ignores_is_not_written(tmp_path):
    """CMP-8: `lower` and `upper` of a continuous joint; axis, limit, dynamics, mimic of a fixed one. The effort and
    velocity of a continuous joint are written."""
    text = written(tmp_path, one("""\
        links: {a: {}, b: {}, c: {}}
        joints:
          turn: {type: continuous, parent: a, child: b, limit: {lower: -1, upper: 1, effort: 3, velocity: 4}}
          stay:
            type: fixed
            parent: a
            child: c
            axis: [0, 0, 1]
            limit: {effort: 1, velocity: 1}
            dynamics: {damping: 1}
            mimic: {joint: turn}
        """))
    turn, stay = joint(text, "turn"), joint(text, "stay")
    assert turn.find("limit").attrib == {"effort": "3.0", "velocity": "4.0"}
    assert [e.tag for e in stay] == ["origin", "parent", "child"]


def test_mimic_dynamics_sphere_and_axis_by_default(tmp_path):
    text = written(tmp_path, one("""\
        links:
          palm: {collisions: {ball: {geometry: {sphere: {radius: 0.02}}}}}
          f1: {}
          f2: {}
        joints:
          j1: {type: continuous, parent: palm, child: f1, dynamics: {friction: 0.1, damping: 0.5}}
          j2: {type: continuous, parent: palm, child: f2, mimic: {joint: j1, multiplier: -1}}
        """).replace("prefix: ''", "prefix: x_"))
    root = ET.fromstring(text)
    assert root.find("link/collision/geometry/sphere").attrib == {"radius": "0.02"}
    assert joint(text, "x_j1").find("axis").attrib == {"xyz": "1.0 0.0 0.0"}
    assert joint(text, "x_j1").find("dynamics").attrib == {"damping": "0.5", "friction": "0.1"}
    assert joint(text, "x_j2").find("mimic").attrib == {"joint": "x_j1", "multiplier": "-1.0"}


def test_a_mesh_is_written_by_the_caller(tmp_path):
    """The bundle places meshes (M6): the caller is given the file as written, with where it was written."""
    given = []

    def mesh(file):
        given.append(file)
        return "package://b/meshes/" + file.value

    text = written(tmp_path, one("""\
        links: {a: {visuals: {v: {geometry: {mesh: {file: meshes/a.stl, scale: [0.001, 0.001, 0.001]}}}}}}
        """), mesh=mesh)
    [file] = given
    assert (file.value, file.place.entry.entry.key) == ("meshes/a.stl", "c@1.0.0")
    assert ET.fromstring(text).find("link/visual/geometry/mesh").attrib == {
        "filename": "package://b/meshes/meshes/a.stl", "scale": "0.001 0.001 0.001"}


def test_the_instances_of_the_examples():
    """Every instance of the examples is written, one link per element and one joint per child."""
    for roots in [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")]:
        reg = read([ROOT / root for root in roots])
        for name in reg.entries["instances"]:
            r, _ = robot(reg, name)
            root = ET.fromstring(urdf(r, lambda file: "package://b/" + file.value))
            assert root.get("name") == name
            assert len(root.findall("link")) == len(r.elements())
            assert len(root.findall("joint")) == len(r.elements()) - 1


def test_attributes_in_one_order_whatever_the_order_written(tmp_path):
    text = written(tmp_path, one("""\
        links:
          a:
            inertial: {inertia: {izz: 3, iyy: 2, ixx: 1, iyz: 0, ixz: 0, ixy: 0}, mass: 1}
            collisions: {rod: {geometry: {cylinder: {length: 0.2, radius: 0.01}}}}
        """))
    link = ET.fromstring(text).find("link")
    assert list(link.find("inertial/inertia").attrib) == ["ixx", "ixy", "ixz", "iyy", "iyz", "izz"]
    assert list(link.find("collision/geometry/cylinder").attrib) == ["radius", "length"]
