---
type: "Decision"
title: "Gazebo deployment files"
description: "Build SDF directly from the resolved robot and keep SDFormat validation optional."
tags: [decision, gazebo, sdf, validation]
status: draft
---

# Decision

- Generate the SDF 1.11 model directly from the resolved robot. Keep every link
  and authored joint. A declared massless root frame locates the model and
  attaches to its physical root link. A fixed world or mount joint connects
  physical links while the model retains the authored reference frames for
  poses.
- Resolve component, driver and simulator content in their existing scopes
  before writing XML. The caller supplies the path for the generated
  controllers file. Store the file when that reference is used.
- Component simulation overrides may add named entries for existing
  description elements. Added keys in free content receive the INS-9 warning.
- Free XML can append repeatable children. A list or named map that duplicates a generated
  singleton is refused without requiring SDFormat.
- Check camera information topic collisions after the final XML merge.
  Include free XML sensors and derive camera information topics from written
  sensor topics according to the sensor type. RGB-D and segmentation sensors
  publish camera information below their topic. Logical cameras do not publish
  camera information. Compare names in the default transport namespace. Gazebo assigns implicit topics at launch, which
  the launcher verifies.
- Keep the SDF, URDF and driver metadata in the same deployment result.
  The bundle stage supplies the paths and installs the files.
- Use the optional SDFormat 14 Python binding. Jazzy supplies it through the
  vendor package. Unknown elements are warnings, with an exception for
  Gazebo's `gz_frame_id` inside a sensor.

# Why

Direct generation preserves empty frames, inertial properties and moving
joints. The example deployments compare their SDF links and frames, poses,
moving joints and total mass with their URDF. Optional validation makes
located feedback available in the simulation environment while keeping the
library usable for generation without Gazebo.
