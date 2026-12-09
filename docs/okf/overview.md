---
type: "Overview"
title: "Overview"
description: "Purpose, scope and state of RODL."
tags: [overview]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Purpose

RODL, *Robot Overlay Description Language*, is the source of a robotic platform, written by people and agents. A registry of source files describes parts (components), robots (assemblies) and units (instances), and how each runs (drivers, profiles, deployments). The generator resolves it into a bundle: URDF, SDF, `ros2_control`, controllers and driver parameters, for the real robot or a simulator. A platform reads the bundle, never the source.

The long-term aim is a generic platform that, from a description, starts the right ROS nodes with the right parameters, real or simulated. The bundle says what is possible; the platform decides how. A bundle must be usable without the launcher of this project, which is a minimal instrument to validate the contract.

# Scope

The format and the bundle are specified in [docs/spec](../spec/index.md). Out of scope: MoveIt, navigation, applications, worlds, interfaces of the platform, secrets. MuJoCo is a proposal, not in version 1.

# State

Delivered: [reading a registry](functions/reading-a-registry.md) (M1), [computing values](functions/computing-values.md) (M2), [describing a robot](functions/describing-a-robot.md) (M3, its URDF), [executing a deployment](functions/executing-a-deployment.md) (M4, deployment files), and [simulating a deployment](functions/simulating-a-deployment.md) (M5, SDF and simulator metadata), and [generating a ROS bundle](functions/generating-a-bundle.md) (M6), as a library. The separate ROS package [launches an installed deployment](functions/launching-a-deployment.md) (M7). The [commands and guide](functions/using-the-commands.md) cover checking, generation and inspection (M8). A coding agent [migrates a robot](functions/migrating-a-robot.md) into RODL with two skills; the first standard descriptions, written this way, are a ROS package. Remaining extensions are tracked on the [roadmap](../roadmap.md). RODL is implemented from its spec ([decision](decisions/new-repository.md)).
