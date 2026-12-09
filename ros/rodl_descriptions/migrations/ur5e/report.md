# Migration of the UR5e

First run of the skill `migrate-robot`, 2026-12-04, then reviewed with `review-migration`. Completed the same day with the
drivers (`ur_robot_driver`, `ur_simulation_gz` installed), reviewed again and fixed: the Gazebo set renamed after its
package, the sources expanded with the launch defaults (`safety_limits:=true`), extracts and comparison run again.

## The user's answers

Given by the caller of the migration: the ways to run are real hardware, mock and Gazebo; the vendor's names are kept (the
UR driver and MoveIt configurations use them); the process of the real driver is named `ur_robot_driver`, a choice for
the joint review. The previous cell platform called it `ur_tools`; it now maps `ur_robot_driver` to `dashboard_client`.

## Sources

All of ROS 2 Jazzy, in `/opt/ros/jazzy/share`.

- `ur_description` 3.6.1: `urdf/ur.urdf.xacro` (`source.urdf`, `extract.yaml`) with `ur_type:=ur5e name:=ur5e`;
  `urdf/ur_macro.xacro`, `urdf/inc/*.xacro`, `config/ur5e/*.yaml`, `config/initial_positions.yaml`,
  `launch/view_ur.launch.xml` and its wrapper `launch/view_ur.launch.py`. Its `urdf/ur_mocked.urdf.xacro` with
  `urdf/ros2_control_mock_hardware.xacro` was the mock of the first pass; no longer used: the driver package gives it.
  `source.urdf` is expanded with `ur_type:=ur5e name:=ur5e safety_limits:=true` (the launch default).
- `ur_robot_driver` 3.10.0: `urdf/ur.urdf.xacro` with `urdf/ur.ros2_control.xacro`, `config/ur_controllers.yaml`,
  `config/ur5e_update_rate.yaml`, `launch/ur5e.launch.py`, `ur_control.launch.py`, `ur_rsp.launch.py`,
  `ur_dashboard_client.launch.py`, `resources/rtde_{input,output}_recipe.txt`, `hardware_interface_plugin.xml`.
  Arguments, from `ur_rsp.launch.py` (the defaults of its launch arguments, `name` and `ur_type` from `ur5e.launch.py`):
  - `source_real.urdf`, `extract_real.yaml`: `name:=ur5e ur_type:=ur5e robot_ip:=0.0.0.0 safety_limits:=true
    script_filename:=<ur_client_library>/resources/external_control.urscript
    input_recipe_filename:=<ur_robot_driver>/resources/rtde_input_recipe.txt
    output_recipe_filename:=<ur_robot_driver>/resources/rtde_output_recipe.txt use_mock_hardware:=false`;
  - `source_mock.urdf`, `extract_mock.yaml`: the same with `use_mock_hardware:=true` (replaces the first pass's files of
    the same name, which came from `ur_mocked.urdf.xacro`);
  - `robot_ip` has no default in the launch files: `0.0.0.0` is the default of the xacro;
  - `safety_limits:=true`, the default of every launch file (the xacro's is `false`): it adds only the
    `<safety_controller>` of each joint, which RODL does not represent.
  - Read and not used: `launch/test_*.launch.py` and `config/test_*goal_publishers_config.yaml` (test helpers), the
    launch files of the other UR models.
- `ur_client_library` 2.17.0: `resources/external_control.urscript` (the `script_filename` of the launch).
- `ur_simulation_gz` 2.6.0: `urdf/ur_gz.urdf.xacro` with `urdf/ur_gz.ros2_control.xacro`, `config/ur_controllers.yaml`,
  `launch/ur_sim_control.launch.py`, and `launch/ur_sim_moveit.launch.py`, which wraps it. `source_gazebo.urdf`,
  `extract_gazebo.yaml`: `name:=ur ur_type:=ur5e safety_limits:=true
  simulation_controllers:=<ur_simulation_gz>/config/ur_controllers.yaml` (the launch defaults).
- `ur_controllers` 3.10.0: the controller types (`controller_plugins.xml`).

## Result

`registry/ur5e.rodl.yaml`:

- component `ur5e@1.0.0`, unchanged but for one parameter, `kinematics_hash: calib_12788084448423163542` (the `hash` of
  `config/ur5e/default_kinematics.yaml`, which the real hardware receives as `kinematics/hash`): it belongs to the
  description, since a calibrated unit changes it with its kinematics, so the driver reads `${component.kinematics_hash}`.
  One product, vendor local names, `root: base_link`, frames `base_link`, `base`, `ft_frame`, `flange`, `tool0`, six
  actuators (position, velocity, effort).
- driver set `ur_robot_driver@3.10.0` (replaces `ur_description@3.6.1`, removed: the driver package gives the mock too,
  and `ur_control.launch.py` with `use_mock_hardware:=true` uses this one, with every GPIO and their mock initial values):
  - `parameters` of the unit: `robot_ip`, `reverse_ip` (`0.0.0.0`), `reverse_port` 50001, `script_sender_port` 50002,
    `script_command_port` 50004, `trajectory_port` 50003, `tool_tcp_port` 54321: the defaults of the xacro;
  - `real`: hardware `main`, `ur_robot_driver/URPositionHardwareInterface`, its parameters as the source writes them,
    files as `${file:package://...}`, `tf_prefix: ${prefix:}`, the sensors `tcp_fts_sensor`, `tcp_pose` and the 15 GPIOs
    named `${prefix:...}` (the vendor prefixes them with `tf_prefix`); a `process` `ur_robot_driver`
    (`robot_ip`, `headless_mode: false`) for the nodes `ur_control.launch.py` starts with real hardware; `headless_mode`
    is written twice, as each source writes it: `false` in the process, `"False"` in the hardware; the vendor's launch
    sets both from one argument, so a deployment that turns it on changes both (a choice for the joint review);
  - `mock`: hardware `main`, `mock_components/GenericSystem`, the same sensors and GPIOs, with the mock initial values
    of `robot_mode` (7), `safety_mode` (1), `program_running` (1);
  - 18 controllers: every one of `config/ur_controllers.yaml`; joints `${joint:}`, `base` as `${frame:base}`,
    `tool0_controller` (a frame the driver publishes, not in the URDF), `tcp_fts_sensor`, `tcp_pose` and `speed_scaling`
    as `${prefix:...}`, `tf_prefix` as `${prefix:}`. They serve `real` and `mock` alike (the mock has the same GPIOs).
- driver set `ur_simulation_gz@2.6.0`: `gazebo`, hardware
  `main`, `gz_ros2_control/GazeboSimSystem`, no parameter, sensor or GPIO (the source has none); 5 controllers of its
  `config/ur_controllers.yaml`: `joint_state_broadcaster`, `joint_trajectory_controller`,
  `scaled_joint_trajectory_controller` (`speed_scaling_interface_name: ""`), `forward_velocity_controller`,
  `forward_position_controller`.

Work folder: `check.rodl.yaml` (profiles `ur5e_check_real`, `_mock`, `_gazebo` with every controller of their set,
`update_rate: 500`, the initial positions of `config/initial_positions.yaml`; deployments of the same names),
`names.yaml` (empty), sources and extracts, `out/`.

## Names

No name changed: local names are the vendor's, mount `ur5e` with `prefix: ""` in `check.rodl.yaml`, `names.yaml` empty.
Links, joints, frames as in the first pass; actuators `<joint without _joint>_motor`; sensors `tcp_fts_sensor`,
`tcp_pose`; GPIOs `speed_scaling`, `gpio`, `payload`, `gravity`, `friction_model`, `resend_robot_program`,
`hand_back_control`, `zero_ftsensor`, `freedrive_mode`, `tool_contact`, `system_interface`, `force_mode`,
`trajectory_passthrough`, `twist`, `get_robot_software_version`; each generated `<prefix><name>`. The hardware is named
after the mount (`ur5e`), as the vendor's real and mock blocks (`name:=ur5e`); the Gazebo source names it `ur`.

## Not migrated, reported

- `safety_limits:=true` (default of the launch files, expanded): a `<safety_controller>` per joint, not represented by
  RODL.
- `smart_panel:=true` (`ur_description`): a link and a joint on `wrist_3_link`; could be a component of its own.
- `kinematics_params`: the calibration of a unit; the nominal origins and hash are written.
- `rw_rate="0"` attribute of the vendor's `<ros2_control>` (real and mock), listed by `urdf_to_rodl.py`: RODL has no
  field for it. 0 means the rate of the controller manager.
- Controller manager values, for the profile of a robot: `update_rate: 500` (`config/ur5e_update_rate.yaml`; also in
  the Gazebo controllers YAML), `enforce_command_limits: false` (`config/ur_controllers.yaml`),
  `hardware_synchronization.expect_blocking_read_write` (`blocking_read`, false) and `overruns.print_warnings`
  (`not headless_mode`) of `ur_control.launch.py`.
- Which controllers are active is the platform's: the vendor activates `joint_state_broadcaster`,
  `io_and_status_controller`, `speed_scaling_state_broadcaster`, `force_torque_sensor_broadcaster`,
  `tcp_pose_broadcaster` (not with mock hardware: it is not loaded then), `ur_configuration_controller`,
  `gravity_update_controller`, `friction_model_controller` and `scaled_joint_trajectory_controller`; the others are
  loaded inactive. In Gazebo it loads only `joint_state_broadcaster` and `scaled_joint_trajectory_controller`.
- Gazebo controllers left out: `io_and_status_controller` and `speed_scaling_state_broadcaster`, declared in the YAML
  of `ur_simulation_gz` but with no GPIO to read in its hardware (the launch never loads them).
- The process: `ur_control.launch.py` starts, with real hardware, `dashboard_client` (`robot_ip`,
  `receive_timeout` 20.0, `autoconnect` true), `ur_robot_state_helper` (`headless_mode`, `robot_ip`),
  `controller_stopper` (`headless_mode`, `joint_controller_active`, `consistent_controllers`), `urscript_interface`
  (`robot_ip`); always `trajectory_until_node` (`motion_controller`); with `use_tool_communication`,
  `ur_tool_comm` (`robot_ip`, `tool_tcp_port`, `tool_device_name`). RODL has one process per driver: it is written as
  one, `ur_robot_driver`, with `robot_ip` and `headless_mode`; its name and the mapping to these nodes are the
  platform's (a choice for the user). The spawner's `verify_payload_on_set` (true with real hardware) is not written.
- Tool communication (`use_tool_communication`, off by default): its hardware parameters are written as the source
  writes them; a deployment changes them in `ros2_control.main.parameters`.
- `ur_simulation_gz`: the `ground_plane` link and its joint on `world` (a part of the world, not of the robot), the
  empty `<gazebo reference="world">`, `<ros><namespace>` (empty) of the plugin, `force_abs_paths` of the meshes.
- `config/initial_positions.yaml`: initial positions belong to the profile of a robot.

Warnings of `rodl check`: only `sdf.not-validated` (no SDFormat in the image). No CMP-6 warning.

## Last comparison

`compare_urdf.py`, with `names.yaml` (empty) and `--package-path out`:

- description (`source.urdf` / `instances/ur5e_check.urdf`) and mock (`source_mock.urdf` /
  `deployments/ur5e_check_mock/robot.urdf`): only `info:` lines (the empty `world` of the source, five fixed joints of
  frames named by RODL); exit 0.
- real (`source_real.urdf` / `deployments/ur5e_check_real/robot.urdf`): only `info:` lines; exit 0. The file
  parameters (`script_filename`, the recipes) are the same files, written `${file:package://...}` (REF-3, FMT-28).
- gazebo (`source_gazebo.urdf` / `deployments/ur5e_check_gazebo/robot.urdf`): the `info:` lines and
  `link ground_plane: only in the source` (the world's floor, not migrated). Exit 1 for this line only.
