---
name: migrate-robot
description: Migrate a robot described for ROS (a URDF or xacro, often a vendor package, with its ros2_control files, controllers and launch files) into RODL components, driver sets and, for a whole robot, an assembly and profiles; then prove the result against the source with the tools of this skill and a second review pass. Use when the user asks to migrate, import or convert a robot description into RODL.
---

# Migrate a robot into RODL

You turn the description of a robot into RODL files. The tools of this skill are exact and decide nothing; you decide what needs judgement, and ask the user when the choice is theirs.

- **The format.** `docs/spec/1-source-format.md` of RODL is the reference: components (section 3), driver sets (4), references `${...}` (5), Gazebo (6), assemblies (7), instances (8), profiles (10), deployments (11). `ros/rodl_descriptions/registry/` holds the migrated UR5e, Robotiq 2F-85 and RealSense D435i descriptions. `examples/real_robot/registry/cell.rodl.yaml` shows how a cell combines them in assemblies and profiles.
- **The tools**, in `scripts/` beside this file, run with the Python of RODL:
  - `urdf_to_rodl.py URDF [--root LINK]` prints the content of a URDF in RODL fields, numbers as written;
  - `compare_urdf.py SOURCE GENERATED [--names NAMES.yaml] [--package-path DIR]` lists what differs between the source and the URDF RODL generates.
- **Done** when `rodl check` reports no error, `compare_urdf.py` lists nothing you have not explained to the user, and the review (step 8) found nothing left. Never stop earlier without telling the user what is left.

## 0. Before starting

Ask the user, if they did not say:

- **the sources:** the top-level xacro or URDF and its xacro arguments, and every other file about the robot: the `<ros2_control>` xacros (often a `*.ros2_control.xacro`, or an argument such as `use_fake_hardware`, `sim_gazebo`), the driver package (it may have a top-level xacro of its own, for the real hardware and the mock), a simulation package (`*_simulation_gz`), the controllers YAML, the launch files. Read the package's README and launch files to find them. Ask for files you cannot find; never guess a value a file does not give.
- **the target:** the registry folder that receives the documents, and the folder of the migration's work, `migrations/<robot>/` beside the registry by default (`<package>/registry/` and `<package>/migrations/<robot>/`). Never inside the registry: a registry is read with its subfolders, so its check file would be read twice and its instances would join the description.
- **what already exists:** components and driver sets of the registry the robot can reuse (`rodl check --registry <registry>` and read its files): a gripper or a camera already migrated is mounted, not migrated again.
- **the names:** whether the generated names must stay the vendor's because drivers, controllers, MoveIt configurations or TF consumers use them.
- **the ways to run it:** real hardware, mock, Gazebo.

Write their answers in the report (step 9): the review checks the migration against them.

Read the files of every package concerned. Launch files of tests, demos and other models of the family are not sources: list them in the report as read and not used, with the reason.

xacro ignores, without a word, an argument the file does not declare: read the `<xacro:arg>` of the top-level file before choosing arguments.

## 1. Expand and extract

In the work folder, for the description alone (`source.urdf`, `extract.yaml`) and for each variant (`source_<variant>.urdf`, `extract_<variant>.yaml`: `real`, `mock`, `gazebo`, or an argument that changes the description, such as the nominal frames of a camera):

```sh
xacro <file.urdf.xacro> <argument>:=<value> ... > source.urdf
python3 <this skill>/scripts/urdf_to_rodl.py source.urdf > extract.yaml
```

Arguments and launch defaults change the URDF (a safety controller, an accessory, a calibration file): read the `<xacro:arg>` of the top-level file and the defaults of the vendor's launch files, and expand once more with any option that adds something, to see what it adds. A variant is expanded with the defaults of the vendor's launch file that starts it, since that is what users run; where a launch default and the xacro default differ, say which one the variant takes and report the other.

Run `xacro` in the sourced ROS environment with the system Python: under the Python of RODL (a virtual environment) it does not find its own module. Run `rodl` and the scripts with the Python of RODL. When RODL runs from its sources, set `PYTHONPATH` for those commands only, never for `xacro`: it replaces the ROS one, and `xacro` then fails with `No package metadata was found for xacro`.

If xacro fails on an error of the source (a property never defined, a file of the vendor's machine), stop and report it: never change the source. A part or an option the vendor gives only as a macro (an adapter, an accessory, a simulation argument the top-level file does not declare) is expanded through a wrapper xacro of the work folder that calls the macro; name it in the report. When the vendor's file puts the product under a base of its own (a test file's `base_link`), `--root <link>` starts the extract at the product. When every expansion has a `<ros2_control>` block, the comparison of the description alone lists that block as only in the source: expected.

`extract.yaml` already applies the mechanical rules: an empty link on a fixed joint that holds only such links (a leaf, a vendor's `flange` above `tool0`) is a frame; an empty root `world` is left out (the pose of a robot is that of its mount); an empty root link holding one fixed joint, frames aside, is the `root` frame (CMP-13), placed from the link it holds; a mesh of an installed package is `package://` (FMT-28); a `<ros2_control>` block is a hardware, its joints but mimic ones actuators (named after the vendor's transmission, else `<joint>_motor`), its initial positions `initial`. Its last comment lists what RODL does not represent: report each to the user. Read the top-level xacro for what the arguments chosen leave out (a safety controller, a calibration file, an option of the vendor) and report it too.

**Never type a number.** Copy the text of `extract.yaml`, or compute with a script; never round or "clean" a vendor value. A parameter is copied as the source writes it, also a boolean xacro rendered in Python (`"False"`): the plugin reads that text. A value `${pi/2}` is accepted where the source writes 1.5707963267948966 (the tolerance is 1e-9), not where it writes 1.570796327. A value no file gives and the robot needs (a field of view from a datasheet, a stream profile) is a parameter, and each is reported as a choice for the user, with its source; values that go together are checked together (a field of view is that of the resolution and aspect ratio chosen), and a comment calls it chosen, never a default of the product.

## 2. Decide the components

Propose a decomposition to the user, with your reasons:

- a component is what is made, sold or replaced on its own: an arm, a gripper or hand, a sensor, a base, an adapter;
- a cut is only at a fixed joint; that joint becomes the `attach` of the mount (`to: <mount>/<frame or link>`, `origin` of the joint), and the child's side starts with its own `root`;
- an empty link the cut joint hangs from (a vendor `tool0`, `flange`, `gripper_mount_link`) is a frame of the parent component: the attachment goes to it;
- a mimic joint and the joint it follows stay in one component;
- one product (an arm alone, a camera) is one component;
- each moving joint driven by the hardware has one actuator, as `extract.yaml` names it; a mimic joint has none, even when the vendor's `<ros2_control>` lists it (the comparison shows it as information).

## 3. Names

Propose a table: each link, joint, frame and actuator, its local name in its component, and its generated name. In the generated URDF each is `<prefix><local name>`, the prefix of the mount being `<mount>_` by default (CMP-10):

- keep the vendor's local names when its drivers, controllers or configurations name them; then choose prefixes that give the vendor's generated names, or `prefix: ""`;
- otherwise local names describe the part without vendor or side prefix (`upper_arm`, `palm`).

Write every link, moving joint, sensor and GPIO whose generated name differs from the source in `names.yaml` of the work folder, and nothing else. A fixed joint is matched by its child link: RODL names those of frames and attachments itself (`<frame>_frame`, `<mount>_attachment`), and the comparison shows them as information.

```yaml
links: {<source name>: <generated name>}
joints: {<source name>: <generated name>}
sensors: {<source name>: <generated name>}
gpios: {<source name>: <generated name>}
```

## 4. Write the description

In the target registry, one file per product or family (`ur5e.rodl.yaml`), `schema: 1`, with a first comment naming the source package and its version:

- **Component** `<name>@1.0.0`: `description` (the product, the source package and its version), `root`, `links`, `joints`, `frames`, `actuators` from `extract.yaml`, split as decided. A value the source computes from a xacro argument may become a `parameters` entry used through `${...}`, when the expression gives the same number. A value of the product that a driver reads (UR's `kinematics_hash`) is a component parameter, read by the driver as `${component.<name>}`.
- **Physics in Gazebo**: what the vendor writes in `<gazebo>` about the body (friction, contact, damping of a link or a collision) goes to `simulation.gazebo` of the component (GZ-3, GZ-4), in the words of SDF. What runs (sensors, plugins) goes to the `gazebo` block of a driver. Ask the user before writing a block no source file holds.

## 5. Write the drivers

A driver set is named after the package whose files give its drivers, and that package's version: the driver package (`ur_robot_driver@3.10.0`, its real and mock drivers), the description package when its xacro writes the blocks, a Gazebo one included when an argument of that xacro selects it (`robotiq_description@0.0.1`, `sim_ignition`), the simulation package (`ur_simulation_gz@2.6.0`). Only a driver no file gives (Gazebo for a camera) is named otherwise: it goes into the set whose parameters it shares (DRV-11), else into `<name>_gazebo@1.0.0`. A set written by an earlier pass under another name is renamed: there is no old name to keep. Each set is for `component: <name>@^1.0.0`:

- **`ros2_control`**: one hardware per `<ros2_control>` block of the source (`main` when there is one): `plugin`, `parameters` as text (DRV-9), `sensors`, `gpios`. Leave out `joints` only where DRV-4 gives the same default: the only hardware of the driver, not of `type: sensor`, running every joint with an actuator that has modes; otherwise list them. Interface `min` and `max` are derived (DRV-5): never written.
- **Values of the unit** (an IP address, a serial number, a port, a device path or USB port, any value that changes from one robot or machine to the next) become `parameters` of the set, used through `${robot_ip}`, so that a deployment changes them. A path to a file of a ROS package is `${file:package://<package>/<path>}`. A sensor or GPIO name the driver imposes is written as it is; one that is per robot takes `${prefix:<name>}` (DRV-6).
- **`process`**: what the vendor's launch starts besides the controller manager, one per driver (DRV-3): the driver node of a camera, or the main helper of an arm (`name` and `parameters`; ask the user what the platform calls it). The other nodes of the vendor's launch are the platform's: list them in the report.
- **Frames a driver publishes.** When the description holds frames the driver also publishes (a camera's optical frames), one publisher only: turn off the driver's (`publish_tf: false`) and report it. A frame the driver publishes that the description has not (`tool0_controller`) is named `${prefix:<name>}`, not `${frame:}`.
- **Hardware name.** RODL names the hardware after the mount path (DRV-4): report the vendor's name (`RobotiqGripperHardwareInterface`) when it differs, since a tool may look for it.
- **Mock and simulation:** a `mock` driver (`mock_components/GenericSystem`) and a `gazebo` driver (`gz_ros2_control/GazeboSimSystem`) when the user runs them. A plugin the vendor names by a former name (`ign_ros2_control/IgnitionSystem`) is written by its current one, and reported. A sensor or GPIO of the vendor's block goes into the Gazebo driver only when a source says the simulator serves it; otherwise report it. Mimic joints in Gazebo need the `bullet-featherstone` solver (GZ-13): the check profile sets it, and the report says so. A simulated sensor that gives other data than the real one (a depth image in metres, `32FC1`, where the camera gives millimetres, `16UC1`) is reported.
- **Controllers** from the controllers YAML: `type` and `parameters`, each joint named `${joint:<local name>}`, each frame `${frame:<local name>}`, each prefixed sensor or GPIO `${prefix:<name>}`. Each controller goes into the set whose hardware has its interfaces (a GPIO of the real driver only: not into the Gazebo set). The `controller_manager` keys of the YAML (`update_rate`) belong to a profile: report them. Without a controllers YAML, write none and report it: the profile of the user's robot chooses its controllers (a `joint_state_broadcaster` included).

## 6. A whole robot: assembly and profiles

When the source is a whole robot (an arm with its gripper and camera) or the user asks for one: an assembly that mounts the components (one mount per component, `attach` from the cut joints), and profiles that choose a driver per mount, the controllers and `initial` from `extract.yaml` (mount path → joint → value). A single product needs neither; its initial positions, which a profile holds, are reported to the user with their source file.

## 7. Check and compare

In the work folder, `check.rodl.yaml` mounts what was written, only to generate what the comparison needs: an assembly (the user's, or one mount per component with the prefixes of the table), an instance, and for each driver a profile choosing it, with the vendor's `initial` when the source writes initial values, and a deployment. It is never part of the description. A product the vendor places on a base of its own (a test file) is mounted on a check-only component that stands for it.

- The hardware of a mount is named after the mount path (DRV-4) and the comparison does not see hardware names: name the mount as the vendor names its block when the user wants that name.
- A profile of the Gazebo driver needs a `simulator` (`engine: gazebo`; the `gz_ros2_control` plugin with `${generated:controllers}` when a driver has `ros2_control`), as in `examples/registry/`. With a simulation package, its expansion is the source of the `gazebo` variant (parts of the world it adds, a `ground_plane`, are expected); without, `rodl check` and the generation are its check, and `sdf.not-validated` says the SDF was not validated where SDFormat is missing.
- One generation holds every instance and deployment: each `rodl generate` replaces its output.

```sh
rodl check --registry <registry> --registry <work>
rodl generate --registry <registry> --registry <work> --package check --output <work>/out \
  --instance <instance> [--instance ...] --deployment <deployment> [--deployment ...]
python3 <this skill>/scripts/compare_urdf.py <work>/source.urdf <work>/out/check/instances/<instance>.urdf \
  --names <work>/names.yaml --package-path <work>/out
python3 <this skill>/scripts/compare_urdf.py <work>/source_<variant>.urdf \
  <work>/out/check/deployments/<deployment>/robot.urdf --names <work>/names.yaml --package-path <work>/out
```

Loop: read each line, fix its cause, run again. Usual causes:

- `link ...: only in ...`: a rename missing from `names.yaml`, or a link lost or added by the decomposition;
- `pose`, `joint`, `inertial`, `shape`: a value changed or rounded; copy the source's from `extract.yaml`;
- `ros2_control`: a hardware missing from the driver, a parameter, a sensor or GPIO renamed and missing from `names.yaml`, an interface the actuator lacks;
- `info:` lines (an empty `world` of the source, a fixed joint renamed by RODL, a mimic joint listed by the vendor's block only) need nothing. The comparison already takes as equal what RODL derives (`min`, `max`, an `initial_value` of 0) and a package file written as a path or as `package://`. The exit status is 0 when only `info:` lines are left.

Never make the comparison pass by hiding a difference: no entry in `names.yaml` that is not a real rename, no change to the source or its arguments. A difference you cannot remove is a question for the user. Report every warning of `rodl check` with its cause: a vendor inertia that breaks CMP-6 is the vendor's, not silenced; `sdf.not-validated` says the SDF was not validated where SDFormat is missing.

## 8. Review

Run the skill `review-migration` in a fresh context: a subagent when your tool has them (give it the work folder, the target files and the sources), else ask the user to run it in a new session. Fix what it finds, run step 7 again, and review again until it finds nothing left.

## 9. Report

Write the report in `report.md` of the work folder, for the whole migration (a later pass that completes it rewrites the report and the files of the variants it expands again), so that a review and a later migration can read it; when you cannot write it (a subagent), give its text to the caller. Tell the user:

- the user's answers to step 0: the ways to run the robot, the names kept, what the platform calls each process;
- the source files read, with their package and version, and the xacro arguments of each variant; the files read and not used, with the reason;
- the files written, the decomposition and its reasons;
- the table of names;
- what RODL does not represent and the warnings left;
- the last output of `compare_urdf.py` and what each remaining line means, copied from a run of the files as they are committed: a later pass runs the tools again, extracts included, and rewrites this part.

The work folder stays, to run the comparison again after a vendor update; the user keeps or deletes it.
