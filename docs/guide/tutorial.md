# Tutorial: from description to running robot

This tutorial takes the UR5e cell of [`examples/real_robot`](../../examples/real_robot/registry/) from its description to a robot running in Gazebo. The cell is a UR5e arm with a Robotiq 2F-85 gripper and a RealSense D435i wrist camera, and you will run its deployment `ur5e_03_gazebo`. Nothing is copied: the registry refers to the meshes of the vendors' description packages with `package://`.

## 1. Open the devcontainer

Open the repository in VS Code, run **Dev Containers: Reopen in Container** and pick one of the **rodl · ROS 2 Jazzy + Gazebo** devcontainers: **(no GPU)** works everywhere, **(GPU Mesa)** renders on an Intel or AMD GPU, **(GPU NVIDIA)** on an NVIDIA GPU once `nvidia-container-toolkit` is installed ([devcontainers](../okf/procedures/devcontainers.md)). The image has ROS 2 Jazzy, Gazebo Harmonic, the `ros2_control` controllers and the UR, Robotiq and RealSense descriptions. They are all standard Jazzy apt packages. To follow the tutorial on your own ROS 2 Jazzy machine instead, install the [packages it needs](ur5e-gazebo.md).

In a terminal of the container, from the repository root, build RODL, its launcher and the standard descriptions in a scratch workspace:

```bash
repo="$PWD"
demo="$(mktemp -d)" && cd "$demo"
colcon build --base-paths "$repo" --build-base core-build --install-base core-install
source "$demo/core-install/setup.bash"
```

## 2. Check the registry

```bash
ros2 run rodl rodl check --ament --registry "$repo/examples/real_robot/registry"
```

The `--ament` flag discovers the installed `rodl_descriptions` package. RODL checks its entries together with the cell registry. The command succeeds with warnings for files of the real UR driver, which the Gazebo image does not install, and for mounts whose execution drivers are selected only in the derived profiles. Add `--format json` to get diagnostics for CI or an editor.

## 3. Generate the bundle

```bash
ros2 run rodl rodl generate --ament --registry "$repo/examples/real_robot/registry" \
  --package ur_cell --output "$demo/bundles" --deployment ur5e_03_gazebo
```

The bundle is an ordinary ROS 2 package:

```text
ur_cell/
  package.xml  CMakeLists.txt
  manifest.yaml                       the inputs, the packages it refers to, and the SHA-256 of every file
  instances/ur5e_03.urdf              the calibrated robot alone
  deployments/ur5e_03_gazebo/
    robot.urdf  robot.sdf             with ros2_control and the Gazebo plugins
    controllers.yaml                  the controller manager parameters
    drivers.yaml                      what to start
    drivers/wrist_camera.yaml         the camera bridge parameters
```

There is no `meshes/` folder: `package.xml` depends on `ur_description`, `robotiq_description` and `realsense2_description`, and the build finds the meshes there. Add `--copy-packages` to copy them into the bundle instead.

## 4. Build and launch

```bash
colcon build --paths "$demo/bundles/ur_cell" --build-base bundle-build --install-base bundle-install
source "$demo/bundle-install/setup.bash"

ros2 launch rodl_launch deploy.launch.py \
  bundle:="$demo/bundle-install/ur_cell/share/ur_cell" \
  deployment:=ur5e_03_gazebo \
  platform:="$repo/examples/real_robot/platform.yaml" \
  gui:=true
```

`rodl_launch` has no launch file for this robot. It reads the bundle: it starts Gazebo with the SDF, spawns the robot, starts `robot_state_publisher` and the camera bridge, and activates the controllers. The [platform file](../../examples/real_robot/platform.yaml) holds what belongs to the machine rather than the robot: the world, here a floor under even light, and the executable for each driver. `gui:=true` opens the Gazebo window on the display of your desktop, which the devcontainer shares; without it Gazebo runs headless. Add `dry_run:=true` to print the launch plan instead.

## 5. See it run

In a second terminal of the container, source the same workspaces. Replace the path with the value of `demo` from the first terminal:

```bash
demo=/tmp/tmp.XXXXXXXXXX
source "$demo/core-install/setup.bash" && source "$demo/bundle-install/setup.bash"
ros2 control list_controllers
ros2 topic echo --once /joint_states
ros2 topic echo --once /wrist_camera/depth/camera_info
```

The three controllers are active: `joint_trajectory_controller`, `robotiq_gripper_controller` and `joint_state_broadcaster`. The joint states and the camera calibration are published. The simulated camera streams depth on `/wrist_camera/depth/image_rect_raw` and colour on `/wrist_camera/color/image_raw`.

Now move the robot through its controllers, as an application would. Send the arm to a pose, reached in three seconds:

```bash
ros2 action send_goal /joint_trajectory_controller/follow_joint_trajectory control_msgs/action/FollowJointTrajectory \
  "{trajectory: {joint_names: [arm_shoulder_pan_joint, arm_shoulder_lift_joint, arm_elbow_joint, arm_wrist_1_joint, arm_wrist_2_joint, arm_wrist_3_joint],
    points: [{positions: [0.0, -1.57, 1.57, -1.57, -1.57, 0.0], time_from_start: {sec: 3}}]}}"
```

Then close the gripper. Its position goes from 0.0, open, to 0.8, closed:

```bash
ros2 action send_goal /robotiq_gripper_controller/gripper_cmd control_msgs/action/ParallelGripperCommand \
  "{command: {position: [0.7]}}"
```

Both goals end with `SUCCEEDED`, and you see the cell move in the Gazebo window. The joint names carry the name of their mount, `arm_` and `gripper_`, given by the assembly. Stop the launch with Ctrl+C in the first terminal.

<p align="center"><img src="../images/ur5e-gazebo.png" width="420" alt="The UR5e cell of the example, with its Robotiq gripper and RealSense camera, in Gazebo"></p>

## 6. Switch to the real robot

The real cell is the same instance with another profile. Generate its deployment:

```bash
ros2 run rodl rodl generate --ament --registry "$repo/examples/real_robot/registry" \
  --package ur_cell_real --output "$demo/bundles" --deployment ur5e_03_real
```

Only the execution changes: the profile `ur5e_cell_real` selects the UR, Robotiq and RealSense drivers, and the deployment adds what belongs to this unit, the robot's IP address and the camera's serial number. Build and launch it as in step 4, with `deployment:=ur5e_03_real`, on a machine where these drivers are installed.

This step is not tested on a real cell yet: the test suite generates and checks the real bundle, but it has not been launched on hardware.
