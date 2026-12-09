---
type: "Decision"
title: "Files of ROS packages"
description: "Refer to meshes and files installed by ROS packages with package://, kept as references by default."
tags: [bundle, assets, packaging, yaml]
status: draft
---

# Decision

A mesh `file` or a `${file:}` path written `package://<package>/<path>` names a file installed by that ROS package, as URDF writes it (FMT-28). A component uses the meshes of the vendor's description package, and a driver the files of the vendor's driver (the UR script from `ur_client_library`, the RTDE recipes from `ur_robot_driver`), without copying them into the registry. A path without `package://` stays relative to its file.

By default the bundle keeps the reference: it holds no copy, its `package.xml` depends on the package and the manifest lists the packages by name, without versions, so the bytes do not depend on the machine (BND-31). `rodl generate --copy-packages` copies the files instead, like those of the registry; the option exists at generation only, a source cannot ask for it. The installation replaces `package://<package>/` by the installed share folder in the places it already replaces `package://<bundle>/` (BND-22); the URDF keeps `package://` for meshes elsewhere.

A package not found is a warning, `bundle.package-unverified`, once per package, and the reference is written; it is an error, `bundle.package-not-found`, when copying. A found package without the file, a path that leaves the package and a name that is not a ROS package name are errors, `bundle.resource`.

A plain text with a `:` in a flow map or list is a warning of every reading, `yaml.unquoted-colon` (FMT-29): RODL reads it, but the `ruamel.yaml` of Ubuntu 22.04 and 24.04, which other tools of a platform may use, refuses it. The fix quotes it in single quotes, which take any text.

Why: the vendor's description packages are installed with the drivers; copying their meshes duplicates them and separates them from their updates. The copy remains for a bundle that must run without these packages.
