---
type: "Reference"
title: "Roadmap"
description: "What is still to build, by stage: the spec sections each delivers, open questions."
tags: [roadmap]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

What is delivered is described in the [functions](okf/functions/index.md) of the knowledge bundle; this page lists what is still to build.

# Planned, stage to decide

- **Contribution policy** (user, 2026-12-04; after the first release, by the user's choice). Decide whether outside contributions are accepted, and under which terms, then add a Contributing section to the README. Until then the README has a neutral Development section.
- **`--package-path DIR`** (user, 2026-12-04). Find the ROS packages named by `package://` (FMT-28) in folders given to the tool, besides `AMENT_PREFIX_PATH`, like `ROS_PACKAGE_PATH`. Then `--copy-packages` works without a ROS installation, in CI or for a simulator outside ROS.
- **Skills shipped with RODL** (user, 2026-12-09). The skills `migrate-robot` and `review-migration` read the format reference and examples in RODL's sources (`docs/spec/1-source-format.md`, `ros/rodl_descriptions/registry/`); in a user's project without them the agent needs those sources at hand. Ship the skills, with what they read, in the installed package ([decision](okf/decisions/migration-skill.md)).
- **One URDF comparison** (user, 2026-12-09). `tests/integration/compare_vendor_urdf.py`, the geometry comparison of the vendor cell (`tests/integration/compare-vendor.sh`), keeps its own forward kinematics; replace it by the skill's `compare_urdf.py`.
- **The launcher checks the systems of the world** (user, 2026-12-04). A sensor of the model whose Gazebo system the platform's world does not load publishes nothing, and no error says so (bundle contract, section 4): a camera, depth camera or lidar without `Sensors`, an IMU without `Imu`, a contact sensor without `Contact`, a force-torque sensor without `ForceTorque`. The launcher stops planning with an error that names the sensor and the missing system; it adds nothing to the world, which stays the platform's. Spec first: section 4 of the bundle contract and a requirement of the launcher.

# Left from the review of M1

Questions found by `/tdd-review` of M1 (2026-12-01); its other findings were fixed at step 0 of M2.

- Question: a `rodl` marker in a prefix whose `packages` index lacks the package is read as a package, and a later prefix having both reads it twice. Whether such a marker counts.

# Open questions

- Known limits of the format, found when the drafts were tried: two Robotiq 2F-85 in one robot (a GPIO name imposed by the driver), two controller managers in one robot.
- Not tried yet: real drivers on hardware, simulation on Humble, contact and force sensors, transmissions, textures, SDF `@name` merging, Gazebo without any controller, `--controller-ros-args` instead of remapping through the controller manager.
- MuJoCo ([proposal](spec/3-mujoco.md)) after version 1.
