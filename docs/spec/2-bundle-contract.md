# Bundle contract: specification, draft 22

Status: draft for review. What a platform reads. Versioned apart from the source format, with its own JSON Schema. Example: [example/bundle](../../examples/bundle) (its URDF and SDF are left out).

## 1. Bundle [S: several deployments, shared meshes]

```
factory/
  package.xml  CMakeLists.txt      a ROS description package, as today
  manifest.yaml                    deployments, inputs, packages, versions, SHA-256
  meshes/<section>/<name>-<version>/<hash>/   once, whatever the number of units; not those of ROS packages, unless copied (BND-31)
  files/<section>/<name>-<version>/<hash>/    files named by `${file:}`; likewise
  instances/<instance>.urdf        the description alone
  deployments/<deployment>/
    robot.urdf                     with the ros2_control of the profile
    robot.sdf                      when the profile has a `simulator`
    controllers.yaml               when there is something for it
    drivers.yaml                   what to start
    drivers/<mount path>.yaml      the parameters of a driver, a ROS parameter file
```

**BND-1** The tree of a bundle, above.

- **BND-2** The resolved result, without RODL. Generation writes the whole registry, or the deployments and instances asked for, with only the meshes and files they use. Everything asked for is generated, or nothing is written. Same inputs give identical bytes.
- **BND-3** The name of the package is given to the generation: it belongs to no unit, and `package://<bundle>/...` uses it.
- **BND-4** `<section>` and `<name>-<version>` are of the entry that wrote the path; an instance or a deployment has no version [S]. `<hash>` is the first 12 digits of the SHA-256 of the content: of each file, sorted by path, its path below the folder they share, a zero byte, its bytes. Below it, the file, and those it names, as they are placed relative to each other. So a source path is nowhere in a bundle.
- **BND-5** `controllers.yaml` is written when the deployment has controllers, parameters of `controller_manager`, or `${generated:controllers}`.
- **BND-6** Identical bytes hold for one generator; another may write a pose with other angles.
- **BND-7** The platform chooses a deployment at launch by its folder.
- **BND-8** `controllers.yaml` is the parameter file of ROS 2 control: `controller_manager` with its parameters and the type of each controller, then each controller with its parameters.

**BND-9** **Joints RODL adds**, all `fixed`. Their names are part of the contract: changing one is a major change of it.

| Name | What | In |
| :--- | :--- | :--- |
| `<frame>_frame` | joins a frame, written as an empty link, to its parent; a frame that is the root, to the link below it | URDF (a frame is a `<frame>` in SDF) |
| `<mount>_attachment` | joins what is mounted to its support; `<mount>` is the path, `/` written `_` | URDF, SDF |
| `world_joint` | `fixed_base: true` | SDF |

`<frame>` is the final name, with its prefix. The name is added even to one that ends alike (`camera_depth_frame_frame`). An author's joint with the same name is an error at generation.

## 2. `drivers.yaml`

**BND-10** The fields of `drivers.yaml`:

| Field | Required | Meaning |
| :--- | :--- | :--- |
| `schema` | yes | `1` |
| `robot` | yes | `{name, version}` |
| `deployment`, `profile` | yes | its name; `name@version` |
| `description` | yes | the URDF, relative to this file |
| `simulator` | no | `engine`, `model` (the SDF, relative), `step`, `solver` (what the robot requires, below), `topics` (those of the SDF, below) |
| `drivers` | yes | map mount path → driver; may be empty |
| `controllers` | no | when there is a `controllers.yaml`: `file` (relative) and `names`, those that can be loaded, may be empty; which are active, and when, is the platform's (section 3) |
| `ros2_control` | yes | names of the hardware blocks in the URDF; not empty means a controller manager is needed |

**BND-11** A driver: `component` (`name@version`), `driver` (the opaque name) and, when it has some, `parameters`: the file `drivers/<mount path>.yaml`, relative.

**BND-12** That file is a ROS parameter file, `/**: {ros__parameters: {...}}`, given as it is (`--params-file`) to the node, or to each node, of the driver. `use_sim_time` is not in it: the platform sets it, and written in the parameters of a driver it is an error [S]. A value that is no ROS parameter (a list of maps, of mixed types, a null) is written, with a warning: a driver that is no ROS node may read it.

- **BND-13** Only what the profile runs is listed. A mount at `none`, or whose driver has no `process`, is absent from `drivers`.
- **BND-14** Everything is final: overrides applied, names prefixed, references replaced. A reader needs no rule of RODL.
- **BND-15** Types are kept: a float stays a float. Every text value of these files, `controllers.yaml` and the parameter files is quoted, and a key that YAML 1.1 reads as another type: readers differ (`on`; `package://` in a flow map stops one of them). No anchor or alias: ROS refuses them. A value that is not finite (`.inf`, `.nan`) is an error [S]: readers differ, and it has no meaning for a robot (REF-9).
- **BND-16** A file of a parameter is a path of the bundle (section 5).
- **BND-17** `controllers.yaml` has its keys under `/**/` (`/**/controller_manager`, `/**/<controller>`): the same file serves at the root and in any namespace.
- **BND-18** `simulator.step` is the largest physics step the robot accepts, `simulator.solver` the only physics engine it accepts; absent, anything goes. They are requirements, not settings: the world is the platform's and several robots may share it. It takes a step no larger than the smallest; two different solvers cannot share a world.
- **BND-19** `simulator.topics` is made by the generator while it writes the SDF: the whole text of each element or attribute that `topic` or a leading `${topic:}` gave, sorted, once each. The SDF holds plain names and works as it is. A platform that gives the robot a namespace adds it, in its copy, before the texts equal to one of them (after a leading `/`); topics Gazebo derives (`/points`, camera info) follow. A `${topic:}` in the middle of a text is not listed, with a warning. A literal topic is the author's and is left alone.
- **BND-20** Order is not meaningful; mounts are sorted.

## 3. What the platform does

**BND-24** It maps each `driver` to what it starts and gives it its parameter file; it starts the simulator, the controller manager (in Gazebo, the plugin is one) with `controllers.file`, and the controllers. An unknown driver name is found by the platform, at start.

- **BND-25** A driver name stands for whatever the platform starts: a node, several, a launch file. It is given the mount path and the parameter file, and must know nothing of the robot: two mounts with one driver start it twice. A single node is named after its mount (`/` written `_`).
- **BND-26** Names of topics, services and actions in the bundle are relative to one namespace for the robot, chosen by the platform (the root by default). What comes from a mount is under `<mount path>/`, as `${topic:}` writes it.
- **BND-27** With a namespace other than the root, the platform also, in what it starts and never in the bundle: gives the namespace to each node, and to the spawners (`-c /<ns>/controller_manager`, or their own namespace); remaps `/tf` and `/tf_static` to `tf` and `tf_static`, two robots having the same frame names; in its copy of the SDF, prefixes `simulator.topics` and adds to the plugin of `gz_ros2_control`, if it is there, `<ros><namespace>` and the same remapping of `/tf` and `/tf_static`: a controller may publish TF (odometry). At the root none of this is needed.
- **BND-28** A controller that prefixes its frames with its namespace (`diff_drive_controller` of Jazzy, by default) is told not to in its parameters, by whoever writes the controller: the frames stay those of the description, and robots are told apart by their TF topics.
- **BND-29** The bundle says which controllers are possible, not which are active: that depends on the task and changes while the robot runs. A platform can choose without RODL (informative): load and configure all of them inactive; the controller manager gives the command interfaces each requires; activate those in no conflict; for the others, the application or the operator asks (by `type` and joints). Interfaces of one joint under two names (position, velocity) are a conflict that this comparison does not see: compare by joint. Order between controllers (activation before motion, chained) is not expressed and was not tried.
- **BND-30** One interface for a real and a simulated part (topic names, a service the driver lacks) is the work of what the platform starts. RODL has no remapping: it could rename, not add a service or merge two topics. RODL names the topics of a simulated sensor because they have no other name.

## 4. What it does not hold

- The systems of the Gazebo world (sensors, imu, contact, force-torque) are loaded by the world, which the platform owns; without them a sensor publishes nothing, and no error says so.
- The address of the host computer, asked by some drivers (`host_ip`), is a value of the deployment.

## 5. Paths of the bundle

**BND-21** A bundle is usable without a platform: built and installed as a ROS package, it is started with ordinary commands (`gz sim`, `robot_state_publisher`, `ros2_control_node`, `spawner`, `ros2 run ... --params-file`). What a platform adds (namespaces, clock, choices) is optional.

**BND-22** In the sources, every path of the bundle is `package://<bundle>/...`; that of the controllers is the form of `${generated:controllers}`. **The installation replaces `package://<bundle>/` by the installed path**, as plain text, in the SDF, `controllers.yaml`, `drivers.yaml` and the parameter files, and inside `<ros2_control>` only of `robot.urdf` [S]: a hardware plugin takes paths of the file system (the script and recipes of UR); elsewhere in the URDF, meshes keep `package://`, which the ROS tools read. It replaces `package://<package>/` of each package the bundle refers to (BND-31) by the installed `share/<package>` of that package, in the same places. **BND-23** The generated `CMakeLists.txt` does it at configuration, so the sources do not change and `--symlink-install` works. It finds each referred package there. An installed package that is moved is built again. A platform that reads the sources replaces the paths itself.

**BND-31** **Files of ROS packages** [S]. A path `package://<package>/<path>` of the source (source format, FMT-28) stays a reference by default: the bundle holds no copy, its `package.xml` depends on `<package>` (`<depend>`: the build finds it, BND-23, and the robot runs with it), and the manifest lists the packages it refers to, by name. An option of the generation, `--copy-packages` in the `rodl generate` command, copies these files instead, like those of the registry (BND-4, under the entry that wrote the path), and the bundle depends on none of these packages; a package not found is then an error. The option exists at generation only: a source file cannot ask for it.

Why: `gz_ros2_control` requires the path of a controller file, and takes it as a path of the file system. Tried on Jazzy: absolute, and relative to the working directory of Gazebo, work; relative to the SDF, `file://`, `model://` and `package://` end Gazebo with an exception; without a file the plugin does not start.

`robot_state_publisher` is started with the installed `robot.urdf`: the plugin reads `/robot_description`.

## 6. Tried (2026-11-25, Jazzy, Gazebo 8.15, SDFormat 14.9, headless)

A scratch generator wrote `robot.sdf` and `robot.urdf` from the example (unit `cell_07`, profile `gazebo`), as they were in draft 5: `controllers.yaml` was written by hand, not generated.

| What | Result |
| :--- | :--- |
| SDF valid | yes, two warnings (`gz_frame_id`) |
| `ros2_control` of the arm and gripper, `initial` | loaded; `arm_elbow` at 0.5 |
| Trajectory controller and joint state broadcaster | active |
| Depth camera, with its `origin` | 2.9375 m to a wall at 2.9375 m, published in `scene_camera_optical` |
| The same without `origin` | looks elsewhere: no return |
| Unit override of `width`, `height` | image of 640 × 480 |

Not tried: the contact sensor (no contact), lidar, IMU, force sensor, MJCF, Humble, a mesh, a start by a platform.

## 7. Tried with a general generator (2026-11-25, the same versions)

A throwaway generator, written before the implementation, knew no robot: whole bundles of both examples, drafts 16 and 7. Its tests were written after it.

| What | `cell_07` | `ur5e_03` (UR5e, 2F-85, D435i) |
| :--- | :--- | :--- |
| URDF read by `check_urdf`, SDF valid (the `gz_frame_id` warnings) | yes | yes |
| Poses of every link and frame, total mass: URDF against SDF | equal | equal |
| Nominal URDF against the vendor xacro | | no difference but `world` and `gripper_tcp` |
| `drivers.yaml`, `controllers.yaml` | those of `example/bundle` | written |
| Gazebo: loaded, generated `controllers.yaml`, controllers active, `initial` reached | yes | yes |
| Root | `arm_base_link` has a mass: KDL warns | `arm_base_link`, a frame: no warning; the base link is turned by pi, as the vendor's |
| Depth camera | 2.9375 m to a wall at 2.9375 m | publishes, in its frame |
| Gripper action, six joints | | follow with bullet-featherstone; not with dartsim |

Not tried: the process drivers, the hardware plugins of the real robot (the UR files were placeholders), the arm moved by a trajectory, the contact sensor, the IMU data.

## 8. Tried with a launcher (2026-11-25, the same versions)

A throwaway launcher, written before the implementation, read the bundle and one [platform file](../../tests/integration/fixtures/platform.yaml) (driver names to executables, world), never RODL, and knew no robot. One platform file for both robots. The state was checked through ROS topics, actions and TF only. The checks: [simulator integration scenarios](../../tests/integration/launch-gazebo.sh).

| What | `cell_07_gazebo` | `ur5e_03_gazebo` | `ur5e_03_mock` |
| :--- | :--- | :--- | :--- |
| Controllers active, initial positions | yes | yes | yes |
| Trajectory through its action, final error | 1e-12 rad | 1e-6 rad | 0 |
| Gripper action | | reached | reached |
| Images and camera info in ROS, in a frame of TF | 2 cameras, depth 2.9375 m | depth and colour | |
| IMU | | equals gravity turned by TF (0.01), in a frame of TF | |

`cell_07_desk`, `cell_07_real` and `ur5e_03_real` were only planned (`dry_run`): their drivers are not installed. The contact sensor was not read.

What the launcher had to know beyond the bundle:

| What | Origin |
| :--- | :--- |
| Executable of each driver name, world, pose of the robot in it, GUI | platform |
| `use_sim_time`, clock bridge, plugin path, physics step and engine from `simulator` | platform |
| Which controllers are activated (the launcher: all, less `inactive`) | platform (section 3). Tried on `ur5e_03_mock` with a second trajectory controller: both, inactive, report the same six interfaces, and the manager refuses the two together |
| Name of a node, namespace of the topics | implicit: written in section 3 (draft 8) |
| `package://<bundle>/` to resolve in the SDF and in `ros2_control` | closed (draft 13): the installation does it (section 5) |
| A file of a parameter was relative to `drivers.yaml`, and nothing told it from a text | gap, closed (draft 9): `package://`, tried with a node that reads its file |
| `bridges`: the parameters of one driver name were known to the launcher | closed (draft 13): the bridge takes its own ROS parameters (`bridge_names`, `bridges`), checked on Jazzy; `expand_gz_topic_names` gives its Gazebo side the namespace of the node |
| Frame in the message of the IMU: an IMU without `gz_frame_id` published in a frame that TF does not have | the description (fixed in the example); the generator could warn |
| The real camera publishes under its own topic names, the simulated one under `${topic:}` | platform: depends on the driver and the interface, not on the robot (section 3) |
| Several nodes under one driver name (`ur_tools`) | platform (section 3) |
| Two robots on one platform: topics and `controller_manager` would collide | platform: namespaces (section 3), tried with two robots in one world |

Nothing was specific to a robot.

Section 3 was tried with a second [platform file](../../tests/integration/fixtures/platform_adapters.yaml) and unchanged bundles: `acme_camera` and `gz_bridge` are launch files ([adapters](../../tests/integration/fixtures/adapters)). `cell_07_desk` starts a fake vendor camera (topics of its own, no service), `cell_07_gazebo` the bridges, once per camera. Both give `<mount>/depth`, `<mount>/camera_info` and `<mount>/set_enabled`, in the frame of the description. Not tried: a real vendor driver.

Two copies of `ur5e_03_gazebo` in one world, one namespace each, were run by a [script](../../tests/integration/shared_world.py), with `simulator.topics` to prefix the SDF, keys `/**/` in `controllers.yaml`, `/tf` remapped and a namespace in the ROS 2 control plugin: trajectories and parameters separate, a plugin topic that is not named `topic` prefixed, a literal one shared. Run again with draft 14: the script no longer changes the keys of `controllers.yaml` (it changes one rate, to tell the robots apart).

Draft 13 was run again: both examples installed (plain and `--symlink-install`), then started in Gazebo by the launcher and, without it, by ordinary commands only, with the same checks as above; a node read a file of the bundle given in its parameters.

Draft 14 (keys `/**/`, no `solver` for `cell_07`): at the root, the mock and both Gazebo examples by the launcher, and `cell_07_gazebo` without it, with the same results.

A mobile base ([rover](../../examples/registry/rover.rodl.yaml), 2026-11-26): continuous wheels, a free base whose root is a frame on the ground, a lidar and an IMU, driven by `diff_drive_controller` with the launcher ([drive](../../tests/integration/verify_rover.py)). In mock and in Gazebo (with a ground in the world), odometry, wheels and TF agree; in Gazebo the base stays upright, the lidar sees the wall where odometry puts it, the IMU gives gravity in its frame. `odom` is a name in the parameters of the controller, not a frame of the description. The arm of the examples mounted on it (`rover_arm`): one controller manager serves both, the arm reaches its target after the drive, in mock and in Gazebo. Gazebo turns up to 10 % more or less than odometry says: the wheels slip, physics only. Two bases in one world, one namespace each ([two_robots](../../tests/integration/shared_world.py)): each driven alone, at its own place, its TF apart, once two things were done, now in section 3: the remapping of `/tf` in the plugin of `gz_ros2_control` (the controllers run in the simulator, and only the UR had been tried, whose controllers publish no TF), and `tf_frame_prefix_enable: false` in the controller (it published `r1/odom` to `r1/base_footprint`, a tree apart from the description). The remapping is passed to the controllers by the controller manager, which warns that this is deprecated (`--controller-ros-args` of the spawner instead). Nothing was changed in the format or the generator.

## To prove

A real driver started from a bundle, several nodes for one driver, several worlds or machines. Checking driver names and parameters against a list given by the platform is for later.

The production checks exercise the installed bundle and launcher ([simulator tests](../../tests/integration/launch-gazebo.sh)), compare the nominal UR5e description with vendor xacro ([vendor check](../../tests/integration/compare-vendor.sh)), and check the equivalence of generated URDF and SDF ([model tests](../../tests/unit/test_sdf_equivalence.py)).
