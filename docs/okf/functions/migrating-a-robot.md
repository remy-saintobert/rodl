---
type: "Function"
title: "Migrating a robot"
description: "A coding agent turns a vendor's URDF or xacro, its ros2_control files and controllers into RODL files, with two skills and two scripts; the first standard descriptions, written this way, are a ROS package."
tags: [migration, skills, descriptions, ros]
status: draft
code_state: cf7435e
code: [.agents/skills/migrate-robot/SKILL.md, .agents/skills/migrate-robot/scripts/compare_urdf.py, .agents/skills/migrate-robot/scripts/urdf_to_rodl.py, .agents/skills/review-migration/SKILL.md, ros/rodl_descriptions/CMakeLists.txt, ros/rodl_descriptions/package.xml, ros/rodl_descriptions/registry/ur5e.rodl.yaml, ros/rodl_descriptions/registry/robotiq.rodl.yaml, ros/rodl_descriptions/registry/realsense.rodl.yaml, ros/rodl_descriptions/.gitignore, ros/rodl_descriptions/migrations/]
tests: [tests/unit/test_migration_tools.py, tests/unit/test_packaging.py, tests/unit/test_agents.py]
---

# Migrate a robot

No command of RODL converts a robot: a coding agent does, with the skill `migrate-robot`. The skill holds the conversion rules (components cut at fixed joints, frames for empty links, names and prefixes, a `<ros2_control>` block as the hardware of a driver, driver sets named after the package that gives their drivers, values of the unit as set parameters, numbers never typed). The agent reads every file of the robot: the xacro and its arguments, the `<ros2_control>` xacros, the controllers YAML, the launch files.

Two scripts of the skill give determinism and decide nothing. They run with the Python of RODL, standard library and `ruamel.yaml` only, and have no requirement ID; each script stands alone, to be copied with the skill:

- `urdf_to_rodl.py URDF [--root LINK]` prints the content of an expanded URDF in RODL fields, numbers as written, and lists what RODL does not represent. It applies the mechanical rules: empty leaf links and links holding only such links are frames, an empty root `world` is left out, an empty root holding one fixed joint is the `root` frame (CMP-13), a mesh of an installed package is `package://` (FMT-28), a `<ros2_control>` block gives a hardware, actuators (none for a mimic joint) and `initial`.
- `compare_urdf.py SOURCE GENERATED [--names FILE] [--package-path DIR] [--samples N]` lists what differs between the source and the URDF RODL generates: links and joints matched through a rename table, kinematics, inertials, shapes (meshes by content), poses at random joint positions, and `<ros2_control>` blocks without the values RODL derives (DRV-4, DRV-5). Lines prefixed `info:` need nothing; exit 0 when only they are left, 1 otherwise, 2 when an input cannot be read. Lines come in a stable order.

The migration works in a folder of its own, `migrations/<robot>/` beside the registry, never inside it (a registry is read with its subfolders): the expanded sources, the extracts, `names.yaml`, `check.rodl.yaml` (an instance and deployments only to generate what the comparison needs) and `report.md`. A second agent rereads it in a fresh context with the skill `review-migration`: it expands and extracts again, reruns the checks, and reads the RODL files against the sources.

# Standard descriptions

`ros/rodl_descriptions/` is an `ament_cmake` package that installs `registry/` as its share folder and registers the `rodl` resource, so `rodl --ament` reads it (FMT-9); the tests check this through the CMake file and read the registry from the source tree, not from an installed package. It depends on the vendor description packages whose meshes it names; the driver packages are the dependency of whoever runs the drivers (BND-31). It holds a UR5e (`ur_robot_driver@3.10.0`, `ur_simulation_gz@2.6.0`), a Robotiq 2F-85 and its UR adapter (`robotiq_description@0.0.1`) and a RealSense D435i (`realsense2_camera@4.59.1`), each migrated with the skill; their work folders are kept in `migrations/` to compare again after a vendor update.
