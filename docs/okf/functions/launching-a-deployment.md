---
type: "Function"
title: "Launching a deployment"
description: "Start an installed RODL deployment with the platform's driver and simulator choices."
tags: [launcher, ros, gazebo]
status: draft
code_state: 83aa2a9
code: [ros/rodl_launch/rodl_launch/plan.py, ros/rodl_launch/launch/deploy.launch.py, ros/rodl_launch/package.xml, ros/rodl_launch/setup.py, scripts/test-gazebo.sh, src/rodl/execution/sdf.py]
tests: [tests/launcher/test_plan.py, tests/integration/launch-gazebo.sh, tests/integration/shared_world.py, tests/integration/verify_robot.py, tests/integration/verify_rover.py]
---

# Start the deployment

Build the core and its separate ROS launcher, then source the install space.

```sh
colcon build
source install/setup.bash
ros2 launch rodl_launch deploy.launch.py bundle:=/path/to/installed/share/factory \
  deployment:=cell_07_gazebo platform:=tests/integration/fixtures/platform.yaml
```

The platform maps driver names to ROS executables or launch files and supplies the Gazebo world and robot pose. The launcher starts the robot description, uses the simulator or a separate controller manager, and applies the platform's controller activation choices (BND-24, BND-25, BND-29). Use `inactive:=name1,name2` to configure controllers without activating them.

Pass `namespace:=/fleet/r1` to apply the robot namespace, TF remappings and controller-manager target. The namespaced copy of the SDF prefixes the bundle's listed topics and applies the namespaced Gazebo control plugin settings. The clock stays global. The launcher caps the world physics step at the robot's declared maximum and checks camera information topics calculated from the deployment and inline world models (BND-18, BND-19, BND-26 to BND-28, GZ-17).

Camera collision checking covers models available as inline XML. The platform manages collisions involving models that Gazebo resolves from world includes or spawns dynamically.

Invalid platform YAML and incompatible driver mappings stop planning. Plan errors also identify an absent deployment, a wrong bundle schema and unknown controller names.

Use `dry_run:=true` to print the planned files and processes. Run `scripts/test-gazebo.sh` for the Jazzy integration scenario. Pass `--plain` to exercise the installed bundle using the platform's ordinary ROS and Gazebo commands (BND-21).

Use `--adapters /fleet/r1` and `--desk /fleet/r1` to validate the same camera interface from Gazebo and the stand-in vendor driver. Use `--shared` to verify separate ROS namespaces in one world, `--rover` for motion, lidar and IMU, and `--dry-run` to verify the installed CLI planning options. The vendor geometry comparison lives with the [robot description checks](describing-a-robot.md).
