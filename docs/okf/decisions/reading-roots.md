---
type: "Decision"
title: "How the roots of a registry are read"
description: "read(folders, packages=None); the same file reached twice; what stops a root or a file; a ROS environment missing or a package folder missing or unreadable."
tags: [decision, registry, ros]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-01T12:00:00Z }
---

# Decision

User, 2026-11-26 to 2026-12-01. Applies [a registry is read where its files are](registry-roots.md).

- `read(folders, packages=None)`: the caller passes the ament index (`PackageIndex.from_environment()`) or nothing; without it the environment is not read. The commands read the index only with `--ament` ([using the commands](../functions/using-the-commands.md)). Folders are read first, then packages in the order of the prefixes.
- The same file reached twice (nested roots, a link into its own root) defines its entries twice: `registry.defined-twice`, with a note that both paths are one file and the fix `give roots that do not overlap, or remove the link`.
- A root that does not exist or is not a folder is `registry.root-not-found`, an error of the whole reading.
- A file whose `schema` is missing or not the integer 2 reports that error only: the rest of the file is not read.
- An index without prefix gives the warning `registry.no-ros-environment`; the folders given are read.
- A package registering `rodl` without its share folder is `registry.root-not-found`.
- A resource folder or a `packages` index that cannot be listed is `file.unreadable` at that folder; the other prefixes are read.
- `find` and `resolve` come with the index, for what reads `package://` URIs.

# Why

- Each path found is a file of its own: its relative paths are resolved where it was found, so deduplicating by real path would change the meshes found.
- A missing root, a package without its folder or a folder that cannot be listed may hold the entry asked: they block every generation (FMT-11).
- A file of another schema cannot be read by the rules of this one: its other errors would only mislead.
- Without ROS the tool stays usable on folders; the warning says why no package was read.
