# RODL source format: specification, draft 32

Status: draft for review; a throwaway generator tried it (bundle contract, sections 7 and 8). It stands alone: nothing is defined elsewhere but in the bundle contract. **[S]** settled by the user (2026-11-24 to 26), **[P]** proposed. Schema 1 is settled at RODL 1.0; while RODL is at 0.x, the format may still change under the same number (user, 2026-12-09).
Companion: [bundle contract](2-bundle-contract.md). Example: [example/registry](../../examples/registry).

## 1. Purpose [S]

The source of a robotic platform, written by people and agents, in two levels. A registry of source files is resolved into a bundle; a platform reads the bundle, never this format.

RODL, *Robot Overlay Description Language*, describes robots by composition (mounts) and overlays (layers that change values by path). Files never override each other: only `extends`, mounts, instances, profiles and deployments do. It is unrelated to the overlays of ROS workspaces, where one entry hides another.

| | A part | A robot | A unit |
| :--- | :--- | :--- | :--- |
| **Description**: kinematics, dynamics | `components` | `assemblies` | `instances` |
| **Execution**: what runs it, with what values | `drivers` | `profiles` | `deployments` |
| Usually written by | the supplier of the part | the integrator | who runs the machine |

- Execution names description, never the reverse: the first row is read and generated alone, and gives a URDF. Nothing of the second row is required.
- Execution is data, without logic: what depends on the parts mounted or on their values. No package, executable or launch file, no condition, order, event or restart. The format starts nothing; a driver name is opaque, the platform maps it to what it starts.
- What has a standard name is written with it: hardware plugins, controllers, sensors and plugins of a simulator.
- A value that changes the geometry or the dynamics belongs to the instance, true in reality and in simulation; one that changes how the unit runs (address, serial number) to the deployment.
- Out of scope: MoveIt, navigation, applications, worlds, interfaces of the platform, secrets.

## 2. Files and registry

**FMT-1** A file is `*.rodl.yaml`; no other file is read. **FMT-2** It is strict YAML 1.2 (core schema: `on` is a text, `012` is 12, `1e-5` a number). **FMT-3** Duplicate keys, anchors, aliases and tags are errors. **FMT-29** A plain text with a `:` in a flow map or list (`{file: package://vendor/arm.stl}`, `[a:b]`) is a warning, located, whose fix quotes it: YAML 1.2 reads it, but the `ruamel.yaml` of Ubuntu 22.04 and 24.04 refuses it in its safe mode, and other tools of a platform may read the file with it. **FMT-4** Hidden files and folders are not read; a symbolic link to a file is followed, one to a folder is not [S]. **FMT-5** Units are SI (m, rad, kg, s, N, N·m): a value is never converted. **FMT-6** A field that is not named in this document is an error, except in free content.

| Field | Meaning |
| :--- | :--- |
| `schema` | `1`, required |
| `components` | map `name@MAJOR.MINOR.PATCH` → component |
| `assemblies` | map `name@MAJOR.MINOR.PATCH` → assembly |
| `instances` | map name → instance: one unit each |
| `drivers` | map `name@MAJOR.MINOR.PATCH` → driver set of one component |
| `profiles` | map `name@MAJOR.MINOR.PATCH` → profile of one assembly |
| `deployments` | map name → deployment: a profile applied to an instance |

**FMT-7** Every section is optional: a simple robot is one file, shared parts have their own [S].

**FMT-8** A registry is the union of its files [S], found below its roots, where they are: nothing is copied or imported [S].

- **FMT-9** **Roots** [S]. A root is a folder given to the tool, or the `share/<package>` folder of a ROS package that registers the ament resource `rodl` (an empty marker `share/ament_index/resource_index/rodl/<package>`), found through `AMENT_PREFIX_PATH`. So a registry is read where the packages are installed, the workspace over `/opt/ros`, as ROS finds them; `--symlink-install` installs links to the files of `src`, which are followed.
- **FMT-10** A package is read in the first prefix of `AMENT_PREFIX_PATH` that has it, as ament does; the same package in a later prefix is hidden [S]. Two roots that hold the same entry are an entry defined twice.
- **FMT-11** A file that cannot be read (not strict YAML, a `schema` other than `1`, an unknown section, a key that is not a name or `name@version`) is an error even of generation: it may hold what is asked [S].

**FMT-12** Every source file of a root is read and its entries are indexed, by section, by `name@version` (an instance or a deployment by its name). How entries are split among files, the names of the files, their folders and their order mean nothing [S]: one large file and a hundred small ones are the same registry.

- **FMT-13** Nothing in a file holds for that file only, except its paths: no defaults, no local names.
- **FMT-14** An entry defined twice is an error located at both, even when the two are identical. Files never override each other: overriding is only `extends`, a mount, the instance, a profile or a deployment.
- **FMT-15** `schema` is required; a `schema` other than `1` is an error in any file: a registry has one [S].
- **FMT-16** A missing reference is an error, and so is a cycle of `extends` or of assemblies.
- **FMT-17** Each section has its own names.
- **FMT-18** A name (of an entry, mount, link, joint, frame, shape, actuator, driver, controller, hardware) starts with a letter, then letters, digits, `_` or `-`. **FMT-19** A parameter has no `-`, and is none of the names of expressions (section 5) nor `component`. **FMT-20** A version is `MAJOR.MINOR.PATCH`, three numbers, without suffix [S].
- **FMT-21** A mesh or `${file:}` path is relative to the file that wrote it, where it was found (before a link is followed), and stays in the root of that file [S]: a root does not name the files of another RODL root, it uses its components. The files it names (textures of a `.dae`, an `.obj` or its `.mtl`) go with it. Where they go in the bundle depends on their content, not on their path (bundle contract, section 1), so moving a file changes no bundle. A file installed by a ROS package is named by `package://` instead (FMT-28).
- **FMT-28** **Files of ROS packages** [S]. A mesh or `${file:}` path written `package://<package>/<path>` names a file installed by that ROS package: `<path>` below its `share/<package>` folder, as URDF writes it. So a component uses the meshes of the vendor's description package, and a driver the files of the vendor's driver, without copying them. The package is found as ament finds it, in the first prefix of `AMENT_PREFIX_PATH` that has it (FMT-10). `<package>` is a ROS package name; `<path>` is relative, not empty, and stays in that folder. When the package is found, the file must exist (CMP-9). When it is not found, the path is kept and the generation warns, unless the files are copied (BND-31): the bundle names the package, and its build needs it (bundle contract, BND-31). Export writes the path as it was written (FMT-22).

**FMT-22** **Export.** A registry can be written as one file: the sections of all its files joined, entries sorted, the order inside an entry kept (free content may depend on it), no rule applied. Its paths are written again, relative to the new file; comments are lost. It is a form to carry, not to edit. It holds no mesh or other file: a registry that can be moved is this file and its resources, in a folder. Reading it gives the same registry, and its bundles are identical byte for byte, except what a manifest says of the source files [S].

**Versions.** Choosing is exact, being compatible is a range [S].

| Reference | Version |
| :--- | :--- |
| `extends`, `component` or `assembly` of a mount, `assembly` of an instance, `driver` and `controller` of a profile or a deployment, `profile` of a deployment | exact |
| `component` of a driver set, `assembly` of a profile | exact or range |

**FMT-23** Each reference takes the version of this table.

- **FMT-24** A range is `^1.1.0` (from 1.1.0, below 2.0.0; `^0.2.0` is below 0.3.0) or `~1.1.0` (from 1.1.0, below 1.2.0), as npm reads them [S].
- **FMT-25** A range is never resolved: the mount says which component, the instance which assembly, and the range only says whether it fits. So a new version in the registry changes no bundle.
- **FMT-26** **Scope of errors** [S]. Generating fails on an error in what is asked and what it names, only. What concerns other entries of the registry is for `check`: publishing a version never stops the generation of a robot that does not use it. The range checks below are of `check`.
- **FMT-27** A set or a profile is checked against every version of the registry in its range; one that does not fit is an error, whose fix is to narrow the range or correct the entry. None in the range is an error.
- What MAJOR means for a component or an assembly: something another entry may name was removed, renamed or changed in kind (link, joint, frame, shape, actuator, parameter, mount), `root` changed, or the component of a mount is no longer compatible with the former. Adding is MINOR. Whether a change of geometry is breaking is for its author [S].

A released entry is frozen; how that is recorded is for the registry tools, not the format.

## 3. Component

| **CMP-1** Field | Meaning |
| :--- | :--- |
| `description` | free text |
| `extends` | `name@version` of a component; changes values only [S] |
| `parameters` | named numbers or texts (section 5) |
| `links` | map name → link; at least one |
| `joints`, `frames`, `actuators` | map name → joint, frame, actuator |
| `root` | the frame that is the reference of the part [S]; by default, its link without parent |
| `simulation` | `gazebo`: what its body needs in a simulator, whatever runs it (section 6) |

**CMP-2** **Fields** [S]. Below, *number* is a number field: a number, or one expression in `${...}` (section 5). A field in **bold** is required where the thing is defined; an override writes only what it changes. Links and frames share one namespace.

| Thing | Fields |
| :--- | :--- |
| link | `inertial`; `visuals` and `collisions`, maps name → shape |
| inertial | **`mass`**; `origin` (centre of mass, axes of the tensor); **`inertia`**: **`ixx` `ixy` `ixz` `iyy` `iyz` `izz`** about it |
| shape | `origin`; **`geometry`**; a visual may have `material: {color: [r, g, b, a]}`, each in [0, 1] |
| geometry | exactly one of `box: {size}` (3 numbers), `cylinder: {radius, length}` (along z), `sphere: {radius}`, `mesh: {file, scale}` (`scale`: 3 numbers, default 1); centred on the origin, but a mesh, placed as its file; all but `scale` required |
| joint | **`type`**; **`parent`**, **`child`**: links; `origin` relative to the parent; `axis` (3 numbers, in the joint, default `[1, 0, 0]`); `limit`; `dynamics`; `mimic` |
| limit | `lower`, `upper`, `effort`, `velocity` |
| dynamics | `damping`, `friction` |
| mimic | **`joint`** of the component; `multiplier` (1), `offset` (0): position = multiplier × other + offset |
| frame | **`parent`**: a link or a frame; `origin` |
| actuator | **`joint`**; `reduction` (1), `offset` (0): joint = actuator / reduction + offset; `command`, `state`: lists of `position`, `velocity`, `acceleration`, `effort` |
| origin | `xyz` and `rpy`, 3 numbers each, default zeros; `rpy` are rotations about the fixed x, y, z axes |

**CMP-3** `type` is `revolute`, `continuous`, `prismatic`, `fixed`, `floating` or `planar`.

**Checked** [S], each an error unless said:

- **CMP-4** The links and joints of a component form one tree: one link without parent, one parent each, no loop.
- **CMP-5** `revolute` and `prismatic` need `lower`, `upper`, `effort` and `velocity`, `lower` not above `upper`; any `limit` has `effort` and `velocity`, neither negative. A joint that moves about or along an axis has one that is not zero.
- **CMP-6** A mass is positive; the tensor is positive definite and its principal moments keep the triangle inequality. Every size of a shape is positive. The rules of this line are warnings, but errors when a deployment with an `engine` is generated: vendors break them and ROS does not read them.
- **CMP-7** An actuator drives a joint that is not fixed, a joint has one actuator at most, a reduction is not zero.
- **CMP-8** A value URDF ignores for the type of its joint (`lower` and `upper` of a continuous one; axis, limit, dynamics, mimic of a fixed one) is a warning and is not written. The effort and velocity of a continuous joint are written, in URDF, `ros2_control` and SDF.
- **CMP-9** A mesh file exists. One of a ROS package not found is a warning (FMT-28), unless copied (bundle contract, BND-31).

**CMP-10** **Names generated** [S]. The name of a link, frame, joint or actuator is preceded by the prefixes of its mounts, from the outermost. Two that end alike are an error among links and frames, among joints (those RODL adds included), among actuators, and among hardware names. **CMP-11** A shape is `<link>_<shape>_visual` or `_collision`, its material `<link>_<shape>`. The URDF `<robot>` and the SDF `<model>` have the name of the instance. Numbers are written as floats, in their shortest exact form, with a point or an exponent (`2.0`, `1e-05`).

- **CMP-12** The parent of a frame is a link or another frame of the component; a cycle is an error [S]. A frame has no mass, no shape and no joint: a joint is between two links. A mount attaches to either.
- **CMP-13** `root` names a frame rigid to the link without parent (no moving joint between them). It is what a mount places and what `fixed_base` fixes, and the top of the tree of the component: in the URDF an empty link, with a fixed joint to that link, the form vendors write. It puts no mass in a simulator. An empty `base_link` of a vendor is written so.
- **CMP-14** `inertial` is optional: it is needed to simulate, not to describe [S] (section 6).

**CMP-15** A component knows no driver [S]. `simulation` stays in it: it describes the body, and a table has no driver.

## 4. Driver set [S]

**DRV-1** Ways to run one component, written apart from it: several sets, by several suppliers, may name the same component. A set is the only place where a driver is written.

| Field | Meaning |
| :--- | :--- |
| `description` | free text |
| `component` | `name@version` or `name@range`, required |
| `parameters` | named numbers or texts, as those of a component: what the drivers of the set share (resolution, rate, address) and the part does not impose |
| `drivers` | map name → driver |
| `controllers` | map name → controller [S] |

**DRV-2** A set serves a mount whose component is in its range, or extends one that is: `extends` changes values only [S]. A physical property used by a driver (`fov`) stays a parameter of the component.

**DRV-3** A driver is one way to run the component, in up to three blocks, at least one [S]. Names of drivers are free (`real`, `mock`, `gazebo`).

| Block | Says | To | Goes to |
| :--- | :--- | :--- | :--- |
| `process` | what is started: `name`, opaque, and its `parameters`, free | the platform | `drivers.yaml` |
| `ros2_control` | map name → hardware (below) | the controller manager | URDF |
| `gazebo` | what the robot adds to the model (section 6) | Gazebo | SDF |

**DRV-4** **Hardware** [S]. One `<ros2_control>` element each, named after the mount path (`/` written `_`), with `_<hardware>` when the driver has several.

| Field | Meaning |
| :--- | :--- |
| `plugin` | required, as pluginlib names it |
| `type` | `system` (default), `sensor` or `actuator` |
| `parameters` | map name → value |
| `joints` | joints it runs, each with an actuator; by default, when it is the only hardware of the driver and its `type` is not `sensor`, every one with an actuator that has modes, else none. One joint has one hardware |
| `sensors`, `gpios` | map name → `command` and `state` (maps interface → its parameters, or nothing), `parameters` |

**DRV-5** What its joints give is derived from the component, never written:

- a command interface for each `command` of the actuator, with `min` and `max` from the limit: `lower` and `upper` for position, not for a continuous joint; plus and minus the largest for velocity and effort;
- a state interface for each `state`, with `initial_value`: for position, the value of `initial` (section 10) or 0; for the others, 0;
- a `<transmission name="<actuator>_transmission">` when `reduction` is not 1 or `offset` not 0, with plugin `transmission_interface/SimpleTransmission`, `<actuator name="<actuator>" role="actuator1">` and `<joint name="<joint>" role="joint1">` holding `mechanical_reduction` and `offset` (not tried by the throwaway generator of the drafts). `<actuator>` is the generated name of the actuator.

**DRV-6** Its `<joint>` has the generated name of the joint (`${joint:}`), not of the actuator. The names of `sensors` and `gpios` are written as they are [S], `${prefix:tcp_fts_sensor}` when they want the prefix: a driver may impose a name (`reactivate_gripper`). Two that end alike among the joints, sensors and GPIOs of a robot are an error when it is generated: their interfaces would be one. A part whose driver imposes such a name can be there once, unless a set gives it `${prefix:}`.

**DRV-7** Only `process` is of a platform; standard tools read the others. A simulator starts no driver: it reads its file and simulates. `ros2_control` serves the real and the simulated part alike, with another plugin.

**DRV-8** One word, `parameters`, whose place gives the meaning: of a component, of the part; of a driver set, shared by its drivers; in a block, received by what runs.

**DRV-9** The `parameters` of a block hold text, numbers, booleans, lists and maps. They keep their type: `600.0` stays a float, `"0123"` a text, because ROS parameters are typed. The exception is `ros2_control` [S]: what it gives a hardware, a joint, a sensor or a GPIO is text, so a list or a map there is an error, and its author writes the text the plugin reads (`"1,2,3"`, `"${a},${b}"`). Keys are any text (`rgb_camera.color_profile`).

**DRV-10** A controller has a `type` (the plugin of `ros2_control`) and free `parameters`, which a profile or a deployment changes directly: no parameter of the set reaches it. The set offers it, the profile chooses it. It is beside the drivers, not in one: it speaks to the hardware through `ros2_control`, so the same serves the real, mock and simulated part.

**DRV-11** There is no section for sensors [S]: their values are parameters, written once and used by each driver through `${...}`. One may be added later without changing a valid file.

## 5. References [S: `${...}`; S: list]

**REF-1** Everywhere, a text is a text and what is computed is in `${...}` [S]. With `word:`, it is a reference; without, an expression.

| **REF-2** Where | What `${...}` takes |
| :--- | :--- |
| free content: `parameters` of a driver, a hardware, a controller or a plugin, `sdf`, the names of `sensors` and `gpios`; at any depth, lists and keys included | references and expressions |
| the number fields of the description, of an `origin`, of `initial` | one expression, alone; its value is a number |
| `parameters` of a component, of an assembly, of a set, and their changes | expressions over constants and functions; at a mount of an assembly, over the parameters of that assembly too |
| elsewhere | nothing: the value is literal |

| **REF-3** Written | Becomes |
| :--- | :--- |
| `${width}`, `${rate * 60}`, `${component.fov}` | the value of an expression; names below |
| `${frame:optical}` | the prefixed link or frame |
| `${link:palm}` | the prefixed link; a frame is refused (a simulator frame is no link) |
| `${joint:slide}` | the prefixed joint |
| `${collision:palm/shell}`, `${visual:palm/shell}` | the name generated for this shape |
| `${prefix:lamp}` | the prefix of the mount, then the text, which may be empty: a name the content itself defines, or that a driver builds |
| `${topic:depth}` | `<mount path>/depth`; in a Gazebo block, start the text with it: then it can be given a namespace |
| `${file:config/a.json}` | a path relative to the file that wrote it, copied into the bundle; written `package://<bundle>/...`, which the installation makes a path |
| `${file:package://ur_robot_driver/resources/rtde_input_recipe.txt}` | a file of a ROS package (FMT-28), kept as a reference or copied (bundle contract, BND-31); the installation makes it a path |
| `${generated:controllers}` | the generated file of controllers; in `simulator` of a profile only [S] |

- **REF-4** **Names** [S]. A bare name is mine, a qualified one is of what I name: in a component, `fov` is its parameter; in a driver, `width` is a parameter of its set and `component.fov` one of the component it serves, with the values of the mount. In a controller, `component.` only. So a parameter added to a component changes no driver set.
- **REF-5** **Who wrote it** [S]. An expression reads the names of the entry that wrote it, whatever the layer it ends in:

  | Written in | `reach` | `component.length` |
  | :--- | :--- | :--- |
  | a component | its parameter | refused |
  | a mount of an assembly (`attach.origin`, changes to the part) | parameter of the assembly | parameter of the component mounted |
  | the `parameters` of a mount | parameter of the assembly | refused |
  | an instance | refused | parameter of the component mounted, but in `parameters` |

  With a mounted assembly, `component.` is refused: `attach.origin` has no single component to read.
- **REF-6** Alone in the value, an expression keeps its type: `${width}` is a number, quoted or not. Among other text, or several, the result is text: `${width},${height}`, `/${topic:depth}/info`. In text, an integer is written without a point, another number in its shortest form that reads back the same, always with a point or an exponent (`10.0`, `1e-05`).
- **REF-7** `$${` is the text `${`. Another `$` is literal. The result is not read again.
- **REF-8** **Keys** [S]. The key of free content is replaced too: `"${joint:elbow}": {goal: 0.1}`. A key that gives a number is an error; a key that is not a text (`1:`) is kept as written. Two keys that end alike in a map are an error. An override names a key as it is written, `"${joint:elbow}"`, since it comes before replacement.
- **REF-9** **Expression** [S]. Numbers, `pi`, names, `+ - * / **`, unary signs, parentheses and the functions `radians`, `degrees`, `sin`, `cos`, `tan`, `atan`, `sqrt`, `abs` (one argument), `min`, `max` (two or more). Angles are in radians. No condition, loop, text or call else. A result that is not finite (a division by zero) is an error, and so is a number field written `.inf` or `.nan`. As in Python, `**` binds tighter than a sign before it (`-2**2` is -4). `/`, a negative power and any function of one argument give a float, but `abs`; everything else an integer when all it takes is, else a float [S].
- **REF-10** An expression has no brace nor `:`. An unknown word, name or file is an error, located, and so is a `${` without its end.
- **REF-11** YAML refuses a bare `${width}` in a flow map or list: it is quoted there (`{width: "${width}"}`), and bare in block style. The error of the reader says so.
- **REF-12** **Parameters** [S]. A parameter is a number or a text, by its first value: `${radians(87)}` is a number, `radians(87)` a text. A change keeps the kind, and a parameter whose first value is a float stays one (`10.0` changed to `12` is `12.0`), so that the type of a ROS parameter does not depend on a deployment [S]; an integer may become a float. A boolean, a list or a map is an error. A text is used alone or among other text (`${robot_ip}`, `${component.kinematics_hash}`); in a computation or a number field it is an error.
- **REF-13** A parameter uses no other parameter, nor `component.` [S], but what an assembly gives a mount (section 7): each is a value that can be changed, with no order nor cycle; what is computed from it is written where it is used (`${length / 2}`). In its expression a parameter is an error, as an unknown name.
- **REF-14** A bare expression in a number field (`rpy: [pi/2, 0, 0]`) is an error, whose fix writes `"${pi/2}"`.

**REF-15** Replacement comes after the overrides: a deployment that writes `parameters: {width: 640}` at a mount changes every use of it in the driver it runs. In a profile or a deployment, content written at a mount reads like the driver set of that mount; content that belongs to no mount (`simulator`, a controller with a `type`) has no expression over parameters, and its names carry the mount path, for every word that has one: `${joint:arm/elbow}`, `${collision:arm/palm/shell}`, `${topic:arm/x}` [S].

## 6. Gazebo [S]

**GZ-1** The one simulator of version 1 [S]: `engine` is `gazebo`. A contact sensor, a force sensor and the data of a plugin are [P] until tried (a lidar and an IMU were); what was run is in the [bundle contract](2-bundle-contract.md#6-tried-2026-11-25-jazzy-gazebo-815-sdformat-149-headless). [MuJoCo](3-mujoco.md) is proposed apart; it, or another, can be added without changing a valid file.

**GZ-2** RODL knows the envelope, what only it can resolve: where a thing is, what it is added to, its name, its topic, its references. The inside is copied, in the words of the simulator (`type` included).

**GZ-3** Two places, by what the content is for:

- `simulation` of a component: its body (friction, contact, appearance, joint springs). Written whenever the profile has this engine, driver or not: a table has no driver.
- `gazebo` of a driver: what runs (sensors, actuators, plugins). Written when the profile chooses the driver. A profile without `simulator` that chooses a driver with a `gazebo` block is an error: there is no file to write the block in [S]. A driver without it is accepted everywhere; names (`real`, `gazebo`) are free and mean nothing.

| **GZ-4** `simulation.gazebo` | Meaning |
| :--- | :--- |
| `links`, `joints` | map name → `sdf` |
| `collisions`, `visuals` | map `<link>/<name>` → `sdf` |

| **GZ-5** `gazebo` of a driver | Meaning |
| :--- | :--- |
| `sensors` | map name → `type` (of SDF), `at` (link or frame) or `joint`, `origin`, `topic`, `sdf` |
| `plugins` | map name → `filename`, `class`, `parameters`; in the model |

| **GZ-6** `simulator` of a profile | Meaning |
| :--- | :--- |
| `engine` | `gazebo`, required |
| `step`, `solver` | optional, what the robot requires: the largest physics step, the only physics engine it accepts. The world, and what it uses, is the platform's; a profile that requires nothing writes nothing |
| `fixed_base` | whether the robot is fixed to `world` by its root, default false: a free robot falls |
| `plugins` | as in a `gazebo` driver: those that serve the whole model |
| `sdf` | content of the model (`self_collide`) |

- **GZ-7** `topic` of a sensor is relative to its mount: `<mount path>/<topic>` in the SDF; absent, it is not written. A sensor has `at` or `joint`, exactly one; its name is prefixed, as a link's.
- **GZ-8** `material.color` of a visual gives `ambient` and `diffuse`.
- **GZ-9** `planar` and `floating` joints are an error with an `engine`: SDF has neither [S].
- **GZ-10** The origin of the model is the root of the robot, a frame when its component has a `root`.
- **GZ-11** In the SDF a frame is a `<frame>` and every joint stays, fixed ones too, so a force sensor is a `joint` sensor.
- **GZ-12** With an `engine`, a link without `inertial` is an error [S], whose fix is a mass, or a frame when the link has no shape: an SDF gives 1 kg to a link without one, silently, and a converter from URDF merges or drops it, so that what names it is lost. RODL never merges a link.
- **GZ-13** A `continuous` joint is written `revolute` without `lower` and `upper`: dartsim makes a continuous one fixed. `mimic` is written; in Gazebo 8 bullet-featherstone follows it, dartsim reports an error and leaves the joint free: the `solver` of the profile is chosen for it.
- **GZ-14** Content is merged into what RODL generates, element by element: an element with `@name` into the one of that name, or added; one without into the only one of its kind, or added. A list appends elements. Adding a second occurrence of a generated element that SDF permits only once under its parent is an error, even without SDFormat. Writing a value RODL generates (a mass, a limit, a pose) is an error. Change the generated value in the description.
- **GZ-15** A plugin inside a sensor or a visual, a light, a battery are free content (`sdf: {plugin: {"@filename": ...}}`, `links: {head: {sdf: {light: ...}}}`).
- **GZ-16** SDF wants unique names: in a model, across links, frames and joints (a clash is an error when the SDF is generated); in a link, across shapes and sensors (shapes are suffixed `_collision`, `_visual`).
- **GZ-17** RODL checks the camera information topics of sensors in the final SDF, including sensors added through free XML. For sensors that publish camera information, use the written `camera_info_topic` when present. Otherwise, RGB-D and segmentation cameras append `/camera_info` to their written sensor topic. Other image cameras derive it beside the written image topic. Compare topic names in the default Gazebo Transport namespace. For example, `<mount path>/depth` and `<mount path>/color` both give `<mount path>/camera_info`, while `depth/image` and `color/image` under that mount give separate topics. Sharing a determined topic is an error. When neither topic is written, Gazebo assigns the topic at launch.
- **GZ-18** Worlds and their systems are not described.

**GZ-19** **Completeness.** Checked against the SDF 1.11 schema of a model and the `<gazebo>` blocks of the released descriptions of the vendor image: every field that names another element, a topic or a file has a reference, and every element has a place.

| Seen | Written with |
| :--- | :--- |
| `topic`, `camera_info_topic`, `trigger_topic`, plugin topics | `topic`, `${topic:}` |
| `contact/collision` | `${collision:}` |
| `optical_frame_id`, `gz_frame_id`, `parent_frame`, `expressed_in`, `relative_to` | `${frame:}` |
| `gripper_link`, `link_name`, `bodyname` | `${link:}` |
| `left_joint`, `joint_name`, `mimic@joint` | `${joint:}` |
| `pbr` maps, mesh and texture `file` | `${file:}` |
| controller file of `gz_ros2_control` | `${generated:}` |
| `mu1`, `kp`, `minDepth`, `maxContacts` | `simulation.gazebo.collisions` |
| `material`, `pbr`, visual plugin | `simulation.gazebo.visuals` |
| `selfCollide`, `gravity`, `light` | `simulation.gazebo.links` |
| `springStiffness`, `provideFeedback` | `simulation.gazebo.joints` |
| `static`, `gripper` of the model | `simulator.sdf` |

Not covered: an include of another SDF model, a joint SDF has and URDF has not (`universal`, `screw`, `gearbox`), a closed loop between mounts, a wheel surface that depends on the world.

**GZ-20** **Validation**, by whom owns the grammar:

| Level | What | By |
| :--- | :--- | :--- |
| 1 | envelope, names, `${...}` | RODL, always |
| 2 | inside of `sdf` | the SDFormat library, when installed |
| 3 | parameters of a process, a plugin | the platform, the plugin, at start |

**GZ-21** SDFormat 14 reports a wrong value or sensor type as an error, an unknown element (a typing mistake) as a warning only, also for `gz_frame_id`, which Gazebo reads. Level 2 turns these warnings into ours, but for a list of known ones.

**GZ-22** Without the tool of level 2, the file is written and the result says it was not validated.

**GZ-23** **Pose.** `origin` (`xyz`, `rpy`, default zeros) places the thing relative to `at`, for the simulator only: it compensates a difference of convention without adding a frame to the URDF. From a ROS optical frame (z forward, x right, y down):

| Simulator | Camera looks along | `origin` from the optical frame |
| :--- | :--- | :--- |
| Gazebo | +x, z up | `rpy: ["${pi/2}", "${-pi/2}", 0]` |

The data is still published in the ROS frame: `sdf: {gz_frame_id: "${frame:optical}"}`, with `camera: {optical_frame_id: ...}` for the camera info.

**GZ-24** **Free content as XML.** In `sdf`, a key is a child element, a map its children, a list repeated elements. `@key` is an attribute. An error of level 2 is given at the YAML line that wrote the value, as far as the tool locates it.

## 7. Assembly [S]

**ASM-1** Mounts only. No link of its own: a small local part is a component of the same file.

| **ASM-2** Field | Meaning |
| :--- | :--- |
| `description` | free text |
| `extends` | `name@version` of one assembly: start from its mounts and parameters |
| `parameters` | named numbers or texts (section 5), given to the mounts explicitly [S] |
| `mounts` | map name → mount; required without `extends` |

| **ASM-3** Mount field | Meaning |
| :--- | :--- |
| `component` or `assembly` | `name@version`; exactly one in a new mount |
| `attach` | `{from, to, origin}`, `to` required; `to` is `<mount>/<element>`, of a component, through as many mounted assemblies as needed. A cycle is an error. Exactly one mount, the root, has none |
| `prefix` | default `<mount>_`; the characters of a name, or empty, which keeps the names |
| `parameters` | changes to those of the mounted component or assembly |
| `links`, `joints`, `frames`, `actuators`, `simulation` | Changes to a mounted component. An assembly can also add frames with `frames` (ASM-16). |
| `mounts` | changes to a mounted assembly, nested: `mounts: {bench: {mounts: {left: ...}}}` |

**ASM-4** **Attachment** [S]. `origin` is the pose of `from` relative to `to`. `from` is a link or a frame of what is mounted, the root by default; of a mounted assembly, a path like `to` (`arm/base_link`). It must be rigid to the root: a joint that moves between them is an error. The tree still joins the support to the root, at a pose computed from the resolved values; so the values written are those measured (a camera by its screw).

**ASM-5** **Parameters** [S]. `parameters: {reach: 0.4}` of an assembly is read by the expressions it writes; a mount receives a value only when it is written, `left: {parameters: {forearm_length: "${reach}"}}`, one level at a time by `parameters`, or deeper by nested `mounts`, always in the scope of the writer. A part never reads the assembly that holds it, so there is no cycle.

- **ASM-6** What extends a component, like what extends an assembly, reads the inherited parameters.
- **ASM-7** What extends an assembly changes a value, or adds a parameter; the expressions of the base take the final values. A mount or an instance changes a value that exists, of the same kind. The highest layer wins: an instance that writes `forearm_length` at `left` no longer follows `reach` there.
- **ASM-8** Replacing a mount drops the parameters given to it, like its other values.

```yaml
assemblies:
  bench@1.0.0:
    parameters: {reach: 0.4, gap: 0.05}
    mounts:
      table: {component: table@1.0.0}
      left:
        component: arm@1.1.0
        parameters: {forearm_length: "${reach}"}
        attach: {to: table/left, origin: {xyz: ["${reach + gap}", 0, 0]}}
  hall@1.0.0:
    parameters: {size: 0.5}
    mounts:
      floor: {component: floor@1.0.0}
      bench: {assembly: bench@1.0.0, parameters: {reach: "${size}"}, attach: {to: floor/place}}
instances:
  hall_01:
    version: 1.0.0
    assembly: hall@1.0.0
    parameters: {size: 0.45}
    mounts: {bench: {mounts: {left: {parameters: {forearm_length: 0.4512}}}}}     # a measured part
```

- **ASM-9** Execution does not read them: a driver reads `component.`, already resolved.
- **ASM-10** A parameter nothing uses is a warning: what extends the assembly may use it.

**ASM-11** **The root is a component.** The root mount of an assembly is always a component, never an assembly: to build on an assembly, extend it. An assembly as root is an error whose fix names `extends`. So the tree of the robot decides, and there is one way to write each case: the assembly that is the base of what is built is extended, one placed on something else is mounted with `attach`. Two copies side by side need a root component, which may be a link without geometry.

**ASM-12** Two relations: `extends` is "the same platform, modified", its mounts keep their names and paths; a mount with `assembly` is "contains a copy of", its content is below the mount's name and prefix. Being mounted is a position, not a kind of assembly. A replacement by path and a mounted named variant give the same names; the variant is for what is reused.

**ASM-13** What an entry of `mounts` does depends on its name and on `component`/`assembly`:

| The name | With `component` or `assembly` | Without |
| :--- | :--- | :--- |
| is not inherited | **adds** a mount; at the top level of the assembly only | error: unknown target |
| is inherited | **replaces** the mount; at any path | **changes values** or adds frames (ASM-16); at any path |

Inherited means: from the base, or, below a mount of an assembly, from that assembly. No mount is removed, for now.

**ASM-14** Replacing a mount:

1. keeps its `attach` and `prefix`, which the same entry may rewrite, `attach.from` and `attach.to` included (a kept `from` must exist on the new content); the root stays the root, replaced by a component only;
2. drops every other value written on the old content, by the base and the assemblies below it, with a warning that lists them, also when only the version changes; values written by the same entry apply to the new content;
3. is checked like the rest: mounts attached to the old content and values of the instance must exist on the new one. In a profile, an inherited choice stays, with its values, when its set serves the new component, else it is an error: another is chosen (section 10) [S].

**ASM-15** `check` and `diff` report each replacement: with `extends`, a new mount given the name of an inherited one replaces it. `diff` also reports a pose kept on a replaced mount: the new part may define its origin elsewhere.

**ASM-16** [S]. An assembly can define a new frame under `frames` of a component mount, including a mount reached
through `extends` or nested `mounts`. A new frame defines its `parent` and optional `origin` (CMP-2). Its parent
is a link or frame in the resolved mount. The name belongs to that mount, follows its prefixes (CMP-10) and
shares the link and frame namespace (CMP-2). Existing frames keep their parent (INS-6). A component's
`extends` and an instance may adjust existing frames under the usual override rules (INS-7).

```yaml
mounts:
  gripper:
    frames:
      tcp: {parent: robotiq_85_base_link, origin: {xyz: [0, 0, 0.14]}}
```

## 8. Instance

**INS-1** Values only: an instance never adds or replaces a mount [S].

| **INS-2** Field | Meaning |
| :--- | :--- |
| `version` | required: the current state of the unit; its name is the key in `instances` |
| `description` | free text |
| `assembly` | `name@version`, required |
| `parameters` | changes to those of the assembly [S] |
| `mounts` | changes, by mount, nested in mounted assemblies |

## 9. Overrides

**INS-3** Two orders that never cross, lowest first. **INS-4** Maps merge by key; scalars and lists are replaced whole.

| | Order |
| :--- | :--- |
| Description | the `extends` chain of the component, the component, its mount; the `extends` chain of the assembly, the assembly, and so on through the assemblies above; the instance |
| Execution | the driver set; the `extends` chain of the profile, the profile; the deployment |

**INS-5** An override changes values only. Two entries change more: one of `mounts`, in an assembly (section 7), and one of `drivers` or `controllers`, in a profile or a deployment (section 10). **INS-6** An unknown target is an error; so is a change of structure: types, parents, children, references, `root`, what a mount names, `prefix`, `attach.from`, `attach.to`, the `name` of a process, the `plugin` of a hardware, the `type` of a controller, and in a simulator block `type`, `at`, `joint`. **INS-7** It may add an optional field that is absent from a thing that exists, when what it adds is complete (`inertial`, `limit`, `mimic`, `material`, `origin`...) [S]; it adds no named thing (link, joint, frame, shape, actuator, hardware, sensor, plugin, driver), except in `simulation` and when an assembly adds a frame to a component mount (ASM-16). **INS-8** A `geometry` is replaced whole. **INS-9** It may add an entry to free content (`parameters` of a block or a controller, `sdf`), which the format does not know: a warning says that the key was not there [S]. **INS-10** Execution changes no value of the description.

## 10. Profile [S]

**PRF-1** A way to run an assembly, written apart from it: one may be added without touching the assembly.

| Field | Meaning |
| :--- | :--- |
| `description` | free text |
| `extends` | `name@version` of one profile: start from its content |
| `assembly` | `name@version` or `name@range`, required; with `extends`, each version in it is in the range of the base or extends an assembly that is |
| `drivers` | map mount path (`arm`, `base/arm`) → what runs it |
| `controllers` | map name → controller [S] |
| `controller_manager` | parameters of the controller manager (`update_rate`), literal [S] |
| `simulator` | the engine and what serves the whole model (section 6) |
| `initial` | map mount path → joint → start position; a joint without actuator, or a value out of its limits, is an error [S]. Constants and functions only. It is the `initial_value` of ROS 2 control, and has no other effect. `null` takes an inherited one away [S] |

**PRF-2** An entry of `drivers` follows the rule of `mounts`:

| The mount | With `driver` | Without |
| :--- | :--- | :--- |
| is not inherited | **chooses** | error |
| is inherited, from the base or, in a deployment, from the profile | **chooses another**, and drops the values written on the former, with a warning | **changes values** |

- **PRF-3** `driver` is `<set>@<version>/<driver>`, or `none`: nothing runs it, and the entry holds nothing else. The set must serve the component of the mount (section 4); so a mount whose component the assembly replaced needs a new choice.
- **PRF-4** Beside `driver`: `parameters` (of the set), `process`, `ros2_control`, `gazebo`, changes to the driver chosen. A value for a block it does not have is an error.
- **PRF-5** A mount that is not named has no driver: nothing runs it, and it is no error (a table) [S]. When a set of the registry serves its component, a warning says so; `driver: none` says it is wanted, and is silent [S]. The warning changes nothing that is generated.
- **PRF-6** A driver, set or mount that does not exist is an error, and so is the path of a mounted assembly [S]. Choosing the same driver again is choosing: the values of the former are dropped.
- **PRF-7** An entry of `controllers` has `controller` (`<set>@<version>/<controller>`) and `mount`, or its own `type` and `parameters` when it covers several mounts. With `controller` or `type`, it chooses, or chooses another and drops the values of the former with a warning; without, it changes the `parameters` of an inherited one. `controller: none` takes an inherited one away, and holds nothing else [S]. The set must serve the component of the mount. A controller whose mount no hardware runs is a warning [S]. Its key is its name in the controller manager, as written, without prefix [S]. The profile says which controllers there are; their activation is the platform's.
- **PRF-8** Profiles of a mounted assembly are not read.
- **PRF-9** Every profile of the registry is checked against every assembly of its range.

## 11. Deployment [S]

**PRF-10** A profile applied to an instance. It names both, so nothing is searched.

| Field | Meaning |
| :--- | :--- |
| `description` | free text |
| `instance` | its name, required |
| `profile` | `name@version`, required; its range holds the assembly of the instance |
| `drivers`, `controllers` | as in a profile that extends this one: values of the unit, or another choice (`none` for a broken camera) |

**PRF-11** An instance without deployment is a description alone. A tool lists the profiles of an assembly; generation does not need it.

## 12. Reading a resolved robot

**RES-1** The resolved robot is a view of the tools (`show`, `diff`), with the file and line of every value. It is not a format and goes into no bundle.

## Later

MuJoCo ([proposed](3-mujoco.md)), a section for sensors, parameters that use parameters, a driver that runs several mounts, `extends` of a driver set or of a deployment, wider ranges (`>=1.1.0 <3.0.0`), typed interfaces of components, removing a mount, SRDF, transmissions beyond a ratio. Each can be added without changing a valid file.
