---
type: "Decision"
title: "ROS launcher and simulator integration"
description: "Read installed bundles in a separate ROS package and apply platform choices when starting a robot."
tags: [launcher, gazebo, ros]
status: draft
---

# Decision

The planner reads an installed bundle and a platform YAML file. The platform supplies the driver mappings, world, robot pose and controller activation choices. The planner imports no ROS modules. The separate `rodl_launch` package builds ROS actions from that plan.

The root is the default ROS namespace. A robot namespace scopes driver launch files, ROS nodes and TF topics, and selects the corresponding controller manager. Gazebo receives a copy of the model with its listed topics and control plugin scoped to the robot. The clock is global. The launcher handles one deployment per invocation. A platform that starts several deployments in one world chooses a step and solver compatible with all of them.

Use Jazzy with Gazebo Harmonic for live simulator checks. Humble checks the installed ROS entry point and planning in the regular test matrix. Validate launch-time camera information topics for the deployment and inline models of the chosen world. The platform is responsible for collision checks involving external world includes and dynamically spawned models.
