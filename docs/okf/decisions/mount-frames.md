---
type: "Decision"
title: "Frames local to a component mount"
description: "An assembly may define a frame on a mounted component while keeping the frame local to that mount."
tags: [decision, assemblies, components, frames]
status: draft
---

# Decision

Approved by the user on 2026-12-04. An assembly can define a frame with a parent and an optional pose under
`frames` of a component mount (ASM-16). The frame uses the mounted component's element names and the ordinary
mount prefixes. This supersedes the restriction on new frames in assembly mounts in the
[description decision](description.md). Component inheritance and instance overrides can adjust an
existing frame's pose.

# Why

A tool centre point can belong to a particular assembly even when its gripper is a standard component. The
assembly describes the extra reference in the same graph as the mounted part. RODL writes it as a fixed joint
and empty link in URDF and as a frame in SDF.
