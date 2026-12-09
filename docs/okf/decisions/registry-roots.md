---
type: "Decision"
title: "A registry is read where its files are"
description: "No import into a registry: the tool reads the *.rodl.yaml below folders given and below the installed ROS packages that register the ament resource rodl."
tags: [decision, registry, ros]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Decision

User, 2026-11-26. Source format, draft 22, section 2.

- A registry is the union of the `*.rodl.yaml` found below its roots; nothing is copied or imported into it.
- A root is a folder given to the tool, or the `share/<package>` folder of a ROS package that registers the ament resource `rodl`, found through `AMENT_PREFIX_PATH`: the install space, not `src`. The index is read directly, without `ament_index_python` ([PKG-6](../constraints.md)).
- A package is read in the first prefix that has it, as ament does.
- A symbolic link to a file is followed (`--symlink-install`), one to a folder is not.
- A mesh or `${file:}` path stays in the root of the file that wrote it, checked where the file was found.
- A file that cannot be read is an error even of generation.

# Why

- A ROS project keeps its RODL files beside its meshes, in its own packages: reading them in place removes a copy that goes stale.
- The install space is what ROS resolves: the overlay over `/opt/ros`, packages installed as binaries, and the dependencies of a bundle generated at build time, already installed. The marker keeps the tool from walking every package of `/opt/ros`.
- A folder given by hand keeps the tool usable without ROS.
- A path confined to its package keeps packages independent; a broken file may hold the entry asked, so it cannot be skipped.
