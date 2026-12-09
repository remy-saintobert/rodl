---
type: "Decision"
title: "Migrating robots with a coding agent"
description: "A coding agent converts a vendor robot with two skills and two scripts that decide nothing; the first standard descriptions, written this way, are the ROS package rodl_descriptions."
tags: [decision, migration, skills, descriptions]
status: draft
---

# Decision

Approved by the user on 2026-12-04, joint review closed on 2026-12-09. What is delivered is in [migrating a robot](../functions/migrating-a-robot.md).

- **The agent converts.** RODL has no `import` or `check --migration` command: a command would need many checks and exceptions, one per vendor. The agent reads every file about the robot (xacro, `<ros2_control>` xacros, controllers YAML, launch files) and follows the conversion rules of the skill `migrate-robot`.
- **Two skills, no subagent of their own.** `migrate-robot` converts; `review-migration` rereads in a fresh context (a subagent where the tool has them, else a new session). A skill is portable by copying its folder; a subagent needs a wrapper per tool.
- **Scripts of the skill, not commands of `rodl`.** `urdf_to_rodl.py` prints a URDF in RODL fields, numbers as written, so the agent never types a number; `compare_urdf.py` lists what differs between the source and the generated URDF. They list and extract, decide nothing, have their own tests and no requirement ID, and each stands alone, its helpers duplicated, to be copied with the skill. Xacros are expanded by the `xacro` command of ROS: no xacro dependency of RODL.
- **Done** when `rodl check` reports no error, `compare_urdf.py` lists nothing unexplained, and the review found nothing left.
- **A work folder per migration**, `migrations/<robot>/` beside the registry, never inside it: sources, extracts, rename table, a check file with the instances and deployments the comparison needs, and the report. `rodl_descriptions` keeps them, to compare again after a vendor update.
- **What the sources give, and only that.** Variants are expanded with the launch defaults (UR5e `safety_limits:=true`). A Gazebo block is written without a source file only when the user asks; its values are then reported as choices. Driver sets are named after the package that gives their drivers, with its version (`ur_robot_driver@3.10.0`): a vendor update is a new set version.
- **Standard descriptions in this repository**, in one ROS package `ros/rodl_descriptions/` that registers the `rodl` resource and depends on the vendor description packages whose meshes it names; the driver packages are the dependency of whoever runs them (BND-31). Split by family later. The driver packages were installed only for the migration, in a temporary image.
- **Values kept from the reports:** the UR process `ur_robot_driver`; `headless_mode` written twice, as each source writes it; RealSense depth 848×480 and colour 1280×720 at 30 fps with the datasheet's fields of view and clip; the RealSense nominal frames in the component, with `publish_tf: false` for the driver.
- **`examples/real_robot` uses the standard descriptions.** Its Robotiq controllers and unit calibration stay in the cell; the gripper uses the vendor frames, the former local `gripper_tcp` is dropped. To let an assembly name its own reference on a standard part, an assembly can add a frame to a component mount ([decision](mount-frames.md)).

# Why

A conversion is a judgement on files that differ from vendor to vendor; rules for an agent cover them better than a command with exceptions. The scripts remove what an agent does badly, copying numbers and comparing kinematics, and the second pass catches what the first agent missed.

# Acceptance

Each robot was migrated by a subagent given only the skill and forbidden to read `examples/real_robot/`, then reviewed by another with `review-migration`. Every comparison with a source exits 0 but expected lines (UR5e `ground_plane`; the Robotiq block of the description alone and a former plugin name; RealSense default frames and plug).

Against the former hand-written `examples/real_robot`: each migrated component generated the same URDF, but the example's own `tcp` frame of the gripper; the migrated real UR driver was more complete (15 GPIOs, the tool parameters, ports as set parameters); its process was `ur_robot_driver` where the example's platform knew `ur_tools`.

On the standard descriptions, the cell's three deployments plan and generate; in Gazebo its three controllers activate, depth and colour images and camera info publish with valid TF, and arm and gripper goals succeed. The nominal vendor comparison covers 37 links with zero pose error and no geometric, inertial or joint difference; only the vendor root `world` is extra.

# Left for later

On the [roadmap](../../roadmap.md): shipping the skills with the installed package, since they read the format reference in RODL's sources; replacing `tests/integration/compare_vendor_urdf.py`, which keeps its own forward kinematics, by `compare_urdf.py`.
