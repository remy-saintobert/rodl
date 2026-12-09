---
type: "Function"
title: "Generating a ROS bundle"
description: "Generate a deterministic ROS description package from a registry or a selection."
tags: [bundle, generation, ros]
status: draft
code_state: d46e325
code: [src/rodl/bundle/__init__.py, src/rodl/bundle/assets.py, src/rodl/bundle/package.py, src/rodl/packages.py, src/rodl/registry/index.py, src/rodl/registry/documents.py, src/rodl/description/components.py, src/rodl/description/assemblies.py, src/rodl/execution/profiles.py, src/rodl/execution/files.py]
tests: [tests/unit/test_bundle.py]
---

# Generate a package

From the repository root:

```python
from rodl.bundle import generate_bundle
from rodl.registry import read

result = generate_bundle(read(["examples/registry"]), "factory", deployments=["cell_07_gazebo"])
folder = result.write("out")
```

The result contains the package files as bytes and the diagnostics. An error suppresses the complete output. Writing publishes the folder under the supplied directory and returns its path. Regeneration refuses a destination containing unrelated files or edits to files checksummed in the previous manifest. The manifest describes its own package and has no checksum of itself.

- BND-1 to BND-3, BND-5 to BND-7. By default generate every instance and deployment. Passing either selection generates those entries and the instances used by the selected deployments. The manifest lists the generator version, selected deployments, instance versions, input entries and their source document hashes, and the SHA-256 of every other output file.
- FMT-21, CMP-9, REF-3, REF-10, BND-4 and BND-16. Paths are relative to the document that supplied them. Group a resource with its local COLLADA images or OBJ materials and MTL textures and preserve their relative layout. The group hash and the writer's section and key determine its package URI. An unreadable or out-of-root resource produces a located `bundle.resource`.
- BND-21 (installation), BND-22 and BND-23. Build with colcon, with or without symlink installation. Installed SDF and YAML contain the installed package path. Deployment URDFs resolve paths within hardware blocks and retain mesh URIs elsewhere. Installation preserves the generated sources.
- FMT-28, BND-22, BND-23 and BND-31. A mesh or `${file:}` path `package://<package>/<path>` names a file installed by a ROS package, found through `AMENT_PREFIX_PATH` (the `packages` argument of `generate_bundle`). By default the path stays a reference: the generated `package.xml` depends on the package, the manifest lists it under `packages`, and the generated `CMakeLists.txt` finds it with `ament_index_has_resource` and replaces `package://<package>/` by its installed share folder where it replaces the bundle's own paths. `copy_packages=True` copies the file and its companions under the writing entry, like a registry file. A package not found gives `bundle.package-unverified` (a warning, once per package) or, when copying, `bundle.package-not-found`. A package name that is not a ROS package name, a path that is empty, absolute or leaves the package, a missing file of a found package, and a companion that leaves the package when copying, give `bundle.resource`.
