# Concepts

The UR5e cell combines its [local registry](../../examples/real_robot/registry/) with the [standard descriptions](../../ros/rodl_descriptions/registry/). In the excerpts below, `# ...` marks the lines left out.

Entries refer to each other by name and version, such as `ur5e@1.0.0`, or by a compatible range, such as `ur5e@^1.0.0`. They can sit in any file: [how RODL finds and combines the files](#how-rodl-finds-and-combines-the-files) comes after the six concepts.

## Component

A **component** is a reusable part: its links, joints, frames and meshes, as a URDF would describe them. It knows nothing about where it is mounted or how it is run.

The UR5e is the component `ur5e@1.0.0`. The Robotiq gripper and the RealSense camera are components too. Their meshes are not copied into the registry: `package://` refers to them in the vendor's installed description package, as a URDF does.

`ros/rodl_descriptions/registry/ur5e.rodl.yaml`

```yaml
components:
  ur5e@1.0.0:
    # ...
    root: base_link
    links:
      # ...
      shoulder_link:
        inertial: {mass: 3.761, origin: {xyz: [0.0, -0.00193, -0.02561], rpy: [1.570796326794897, 0, 0]}, inertia: {ixx: 0.0070021, ixy: 7.3e-07, ixz: -1.053e-05, iyy: 0.00648091, iyz: 0.00049994, izz: 0.00657286}}
        visuals:
          visual: {origin: {rpy: [0, 0, 3.141592653589793]}, geometry: {mesh: {file: "package://ur_description/meshes/ur5e/visual/shoulder.dae"}}}
      # ...
    frames:
      # ...
      tool0: {parent: flange, origin: {rpy: [1.5707963267948966, 0, 1.5707963267948966]}}
      # ...
    joints:
      shoulder_pan_joint: {type: revolute, parent: base_link_inertia, child: shoulder_link, origin: {xyz: [0, 0, 0.1625]}, axis: [0, 0, 1], limit: {lower: -6.283185307179586, upper: 6.283185307179586, effort: 150.0, velocity: 3.141592653589793}, dynamics: {damping: 0, friction: 0}}
```

## Assembly

An **assembly** places components, or smaller assemblies, together. Each mount gets a name, and a prefix keeps the names of two parts apart.

An assembly can also **extend** another one. It keeps every mount of its base and can add mounts, replace them or change their values. Write the common part of your cells once, and give each variant only its own difference.

In the example, `ur5e_base@1.0.0` holds what every cell shares: the arm, and the camera on its wrist. `ur5e_cell@1.0.0` adds the Robotiq gripper through a coupler on the arm's `tool0` frame. `ur5e_suction_cell@1.0.0` puts a suction cup there instead. Neither variant repeats the arm or the camera, and a change to the camera mount in the base reaches both.

`examples/real_robot/registry/cell.rodl.yaml`

```yaml
assemblies:
  ur5e_base@1.0.0:
    description: The arm and its wrist camera, whatever the tool
    mounts:
      arm: {component: ur5e@1.0.0}
      wrist_camera:
        component: realsense_d435i@1.0.0
        prefix: wrist_
        attach: {to: arm/tool0, origin: {xyz: [0, -0.07, 0.02], rpy: [0, "${-pi/2}", "${pi/2}"]}}

  ur5e_cell@1.0.0:
    extends: ur5e_base@1.0.0
    mounts:
      coupler: {component: ur_to_robotiq_adapter@1.0.0, prefix: gripper_, attach: {to: arm/tool0}}
      gripper: {component: robotiq_2f_85@1.0.0, attach: {to: coupler/gripper_mount_link}}

  ur5e_suction_cell@1.0.0:
    extends: ur5e_base@1.0.0
    mounts:
      suction_cup: {component: suction_cup@1.0.0, attach: {to: arm/tool0}}
```

## Instance

An **instance** is one physical robot built from an assembly. It records only what was measured on that unit, and RODL overlays these values on the nominal assembly.

The arm on the bench is the instance `ur5e_03`. It carries the factory calibration of its arm and the hand-eye calibration of its camera.

`examples/real_robot/registry/cell.rodl.yaml`

```yaml
instances:
  ur5e_03:
    version: 1.0.0
    assembly: ur5e_cell@1.0.0
    mounts:
      arm: {parameters: {kinematics_hash: calib_5521}, joints: {shoulder_pan_joint: {origin: {xyz: [0, 0, 0.16243]}}}}
      wrist_camera: {attach: {origin: {xyz: [0.0008, -0.0712, 0.0204]}}}
```

The overlay merges maps by key and replaces lists as a whole. The camera keeps the `rpy` and `to` of the assembly and takes the measured `xyz`. The shoulder joint keeps its axis and limits and moves from 0.1625 m to 0.16243 m. `rodl diff ur5e_cell@1.0.0 ur5e_03` lists each change with the file and line that made it.

## Driver set

A **driver set** offers ways to run a component: the `ros2_control` hardware plugin, the processes to start and their parameters. Its values can refer to the component, such as a parameter or a prefixed frame name.

The UR5e has two driver sets. `ur_robot_driver@3.10.0` runs the real arm through the Universal Robots driver, and `ur_simulation_gz@2.6.0` runs it in Gazebo.

`ros/rodl_descriptions/registry/ur5e.rodl.yaml`

```yaml
drivers:
  ur_robot_driver@3.10.0:
    # ...
    component: ur5e@^1.0.0
    # ...
    parameters: {robot_ip: "0.0.0.0", reverse_ip: "0.0.0.0", reverse_port: 50001, script_sender_port: 50002, script_command_port: 50004, trajectory_port: 50003, tool_tcp_port: 54321}
    drivers:
      real:
        # ...
        ros2_control:
          main:
            plugin: ur_robot_driver/URPositionHardwareInterface
            parameters:
              robot_ip: "${robot_ip}"
              # ...
              kinematics/hash: "${component.kinematics_hash}"
    # ...
  ur_simulation_gz@2.6.0:
    # ...
    component: ur5e@^1.0.0
    drivers:
      gazebo:
        ros2_control:
          main:
            plugin: gz_ros2_control/GazeboSimSystem
```

## Profile

A **profile** chooses how to run an assembly. It is a selection: for each mount, the driver to use among those its driver sets offer, then the controllers, and the simulator if there is one. A profile can extend another one, so the common part is written once.

The cell has a base profile, `ur5e_cell_base@1.0.0`, and three profiles that extend it: `ur5e_cell_real`, `ur5e_cell_mock` and `ur5e_cell_gazebo`.

`examples/real_robot/registry/cell.rodl.yaml`

```yaml
profiles:
  ur5e_cell_base@1.0.0:
    description: What every way to run this cell shares
    assembly: ur5e_cell@^1.0.0
    initial: {arm: {shoulder_lift_joint: -1.57, wrist_1_joint: -1.57}}
    controller_manager: {update_rate: 500}
    controllers:
      joint_state_broadcaster: {type: joint_state_broadcaster/JointStateBroadcaster}

  ur5e_cell_real@1.0.0:
    extends: ur5e_cell_base@1.0.0
    # ...
    drivers:
      arm: {driver: ur_robot_driver@3.10.0/real}
      gripper: {driver: robotiq_description@0.0.1/real}
      wrist_camera:
        driver: realsense2_camera@4.59.1/real
        # ...
    # ...
  ur5e_cell_gazebo@1.0.0:
    extends: ur5e_cell_base@1.0.0
    # ...
    simulator:
      engine: gazebo
      # ...
    drivers:
      arm: {driver: ur_simulation_gz@2.6.0/gazebo}
      gripper: {driver: robotiq_description@0.0.1/gazebo}
      wrist_camera: {driver: realsense2_camera@4.59.1/gazebo}
```

## Deployment

A **deployment** pairs one instance with one profile: this robot, run this way. It can also set the values that belong to one site, such as an IP address or a camera serial number.

The instance `ur5e_03` has three deployments. Only the real one needs the robot's address and the camera's serial number.

`examples/real_robot/registry/cell.rodl.yaml`

```yaml
deployments:
  ur5e_03_real:
    instance: ur5e_03
    profile: ur5e_cell_real@1.0.0
    drivers:
      arm: {parameters: {robot_ip: 10.0.3.11}}
      wrist_camera: {parameters: {serial_no: "_934222071234"}}
  ur5e_03_mock: {instance: ur5e_03, profile: ur5e_cell_mock@1.0.0}
  ur5e_03_gazebo: {instance: ur5e_03, profile: ur5e_cell_gazebo@1.0.0}
```

## How RODL finds and combines the files

**A registry is every `*.rodl.yaml` file below its roots.** A root is a folder you pass with `--registry`, which you can repeat. With `--ament`, the roots also include the installed ROS packages that register a RODL description. RODL finds them through `AMENT_PREFIX_PATH`, like ROS does, so your workspace overlays `/opt/ros`. A vendor can ship its components in its ROS package, and your own registry uses them as they are, without copying.

**How you split the files is up to you.** File names, folders and reading order mean nothing. One large file and a hundred small ones give the same registry. The standard registry splits its files by vendor. The example's separate `cell.rodl.yaml` combines the parts and chooses how to run them. `rodl export` joins a registry into one file.

**The complete description is the merge of these entries, and the result never depends on the files.** An entry is defined once: two definitions of the same entry are an error, reported at both places. A file never overrides another. Values change only through explicit layers, and the higher layer wins:

| Side | Layers, from the base to the top |
| --- | --- |
| Description | component → assembly, along its `extends` chain → instance |
| Execution | driver set → profile, along its `extends` chain → deployment |

`rodl show` prints every resolved value with the file and line of the layer that set it. The [tutorial](tutorial.md) runs this cell in Gazebo.
