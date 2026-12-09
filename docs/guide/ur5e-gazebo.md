# Run the UR5e cell in Gazebo on your own machine

The [tutorial](tutorial.md) runs the example UR5e cell, deployment `ur5e_03_gazebo`, in the `gazebo` devcontainer. This page lists what that image provides, to follow the same tutorial on a ROS 2 Jazzy machine.

## Install the packages

The tutorial needs Gazebo Harmonic, the `ros2_control` controllers, and the UR, Robotiq and RealSense description packages, whose meshes the registry refers to with `package://`. They are all standard Jazzy apt packages:

```sh
sudo apt install python3-colcon-common-extensions \
  ros-jazzy-gz-ros2-control ros-jazzy-ros-gz-sim ros-jazzy-ros-gz-bridge \
  ros-jazzy-robot-state-publisher ros-jazzy-ros2controlcli \
  ros-jazzy-joint-state-broadcaster ros-jazzy-joint-trajectory-controller \
  ros-jazzy-gripper-controllers ros-jazzy-parallel-gripper-controller \
  ros-jazzy-ur-description ros-jazzy-robotiq-description ros-jazzy-realsense2-description
```

The `gz` command is installed in `/opt/ros/jazzy/opt/gz_tools_vendor/bin`. Add that folder to `PATH`:

```sh
source /opt/ros/jazzy/setup.bash
export PATH="$PATH:/opt/ros/jazzy/opt/gz_tools_vendor/bin"
```

Then follow the tutorial from step 1, the `colcon build` of RODL, its launcher and the standard descriptions, in a clone of the repository.

## Verify the simulator setup

With Docker available, this runs a smaller example, the picking cell, in the `gazebo` image: it generates and installs a bundle, starts Gazebo, and checks arm motion and camera data.

```sh
scripts/test-gazebo.sh
```
