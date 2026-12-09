---
type: "Decision"
title: "The ROS packages in ros/"
description: "The root is the Python project; the ROS packages of the core and the launcher sit side by side in ros/."
tags: [packaging, ros, colcon]
status: draft
---

# Decision

The repository root is the Python project: `pyproject.toml`, `src/`, `scripts/`, `tests/`. The ROS package of the core, `ros/rodl/`, holds only its `package.xml` and a `CMakeLists.txt` that installs the sources of the root. The launcher, `ros/rodl_launch/`, sits beside it. A plain `colcon build` of a workspace that holds the repository finds the ROS packages of `ros/`; `tests/COLCON_IGNORE` hides the test packages.

The launcher stays a small tool in this repository, a separate package (PKG-2). A full platform belongs to another repository.

Why: colcon does not look below a folder that is a package, so a root package hid the launcher. Moving the whole core into its package folder was set aside: it moves every source and test path. bloom wants a package folder that holds its sources (PKG-8): that move is left for when bloom is needed.
