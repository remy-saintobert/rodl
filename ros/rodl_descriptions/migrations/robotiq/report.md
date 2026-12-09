# Migration of the Robotiq 2F-85 and the UR-to-Robotiq adapter

First run of the skill `migrate-robot`, 2026-12-04. The migrating agent could not write this file; its report is saved here by the caller. Reviewed with `review-migration` and fixed the same day: the Gazebo driver moved into `robotiq_description@0.0.1`, the check profile given its solver, extracts and comparison run again.

## The user's answers

Given by the caller of the migration: the ways to run are real hardware, mock and Gazebo; the vendor's names are kept (the robotiq driver, its controllers and MoveIt configurations use them); no process (the vendor's launch starts none besides the controller manager).

## Sources

- `robotiq_description` 0.0.1 (Jazzy): `urdf/robotiq_2f_85_gripper.urdf.xacro` (one argument, `use_fake_hardware`, default `true`): `source.urdf` (no argument, the same as `source_mock.urdf`: the file has no variant without `<ros2_control>`), `source_mock.urdf` (`use_fake_hardware:=true`), `source_real.urdf` (`use_fake_hardware:=false`); `urdf/robotiq_2f_85_macro.urdf.xacro`, `urdf/robotiq_gripper.ros2_control.xacro`, `urdf/ur_to_robotiq_adapter.urdf.xacro` (a macro only), `launch/view_gripper.launch.py`.
- Wrappers of the work folder, the sources unchanged: `adapter.urdf.xacro` (`source_adapter.urdf`: the adapter on an empty `world`, `prefix=""`), `gripper_gazebo.urdf.xacro` (`source_gazebo.urdf`: the macro with `sim_ignition=true`, which the top-level file does not expose).
- `robotiq_controllers` 0.0.1: one type, `robotiq_controllers/RobotiqActivationController`; no controllers YAML in any installed package. `robotiq_driver` is not released for Jazzy: its block is that of the ros2_control xacro.

## Result

- `registry/robotiq.rodl.yaml`: component `robotiq_2f_85@1.0.0` (9 links, 8 joints, one actuator `robotiq_85_left_knuckle_motor`, five mimic joints without actuator); component `ur_to_robotiq_adapter@1.0.0` (link `ur_to_robotiq_link`, frame `gripper_mount_link`); driver set `robotiq_description@0.0.1` (`real`, `COM_port: "${com_port}"`, GPIO `reactivate_gripper` without prefix; `mock`; `gazebo`, `gz_ros2_control/GazeboSimSystem`, given by the `sim_ignition` variant of the package's xacro).
- The hardware is named after the mount path (DRV-4), `gripper` in `check.rodl.yaml`; the vendor names its block `RobotiqGripperHardwareInterface` (the macro's `name`). A tool that looks for that name needs a mount of that name.
- No name changed. `rodl check`: no error.
- Warnings of `rodl check`: only `sdf.not-validated` (no SDFormat in the image): the Gazebo SDF was not validated.

## Last comparison

`compare_urdf.py`, `names.yaml` empty, `--package-path out`:

- mock (`source_mock.urdf` / `deployments/robotiq_check_mock/robot.urdf`) and real (`source_real.urdf` / `deployments/robotiq_check_real/robot.urdf`): only `info:` lines (the empty `world` of the source, the five mimic joints listed by the vendor's block only); exit 0. RODL's `initial_value` 0 of the velocity state is derived (DRV-5) and not listed.
- adapter (`source_adapter.urdf` / `instances/ur_to_robotiq_check.urdf`): only `info:` lines; exit 0.
- gazebo (`source_gazebo.urdf` / `deployments/robotiq_check_gazebo/robot.urdf`): the `info:` lines and the plugin `ign_ros2_control/IgnitionSystem` in the source, `gz_ros2_control/GazeboSimSystem` generated: its current name. Exit 1 for this line only.
- description alone (`source.urdf` / `instances/robotiq_check.urdf`): the vendor's block only in the source, since the file has no variant without one. Exit 1 for this line only.

## Not migrated, reported

- The finger tips' `<surface>` written inside `<collision>`: URDF ignores it, so it has no effect in the source; not written to `simulation.gazebo`.
- The mimic joints of the vendor's mock and sim blocks (`mimic`, `multiplier` parameters): RODL gives them no actuator; `robot_state_publisher` computes them from the URDF `<mimic>`.
- `fake_sensor_commands` is copied as written; Jazzy's `GenericSystem` reads `mock_sensor_commands`, so it has no effect, as in the source.
- `sim_isaac`, `include_ros2_control` and the macro `prefix`; the adapter's `rotation` goes to the `origin` of its attachment.
- Initial position `robotiq_85_left_knuckle_joint: 0.7929` (`robotiq_gripper.ros2_control.xacro`): for the profile of a robot.
- Controllers: no controllers YAML; `RobotiqActivationController` is for a robot's profile.
- In Gazebo, mimic joints are followed by bullet-featherstone and not by dartsim (GZ-13): the check profile sets `solver: bullet-featherstone`, and so must the profile of a robot. The vendor's block lists the mimic joints with Ignition, saying the simulator "handles" them; RODL lists only the driven joint. Whether `gz_ros2_control` needs them listed is not checked here (no Gazebo run): a question for a run of the simulation.
