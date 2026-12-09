---
type: "Function"
title: "Simulating a deployment"
description: "RODL writes the Gazebo SDF model and simulation requirements of a deployment, with optional SDFormat validation."
tags: [gazebo, sdf, simulator, deployment]
status: draft
code_state: d46e325
code:
  - src/rodl/description/assemblies.py
  - src/rodl/description/checks.py
  - src/rodl/description/components.py
  - src/rodl/description/fields.py
  - src/rodl/execution/fields.py
  - src/rodl/execution/profiles.py
  - src/rodl/execution/scopes.py
  - src/rodl/execution/sdf.py
  - src/rodl/execution/sdf_xml.py
  - src/rodl/execution/sdf_validation.py
  - src/rodl/execution/files.py
  - src/rodl/diagnostics/catalogue.py
tests:
  - tests/unit/test_gazebo_fields.py
  - tests/unit/test_gazebo_scopes.py
  - tests/unit/test_sdf_model.py
  - tests/unit/test_sdf_content.py
  - tests/unit/test_sdf_equivalence.py
  - tests/unit/test_sdf_validation.py
  - tests/unit/test_files.py
---

[Source format §6](../../spec/1-source-format.md#6-gazebo-s) describes the Gazebo content. [Bundle contract §2](../../spec/2-bundle-contract.md#2-driversyaml) describes the simulator metadata.

- **Simulation content** (GZ-1 to GZ-7, CMP-1, CMP-15, DRV-3, PRF-1, PRF-4, INS-6, INS-7, INS-9): `simulation.gazebo` of components changes links, joints, collisions and visuals. A chosen driver's `gazebo` block supplies sensors and plugins. The profile supplies the `simulator`, with engine `gazebo`. Choosing a driver with a Gazebo block requires a simulator (`simulator.missing`).
- **References** (REF-2 to REF-5, REF-15, ASM-10, GZ-7, GZ-19): component simulation reads names in the description writer's scope, and driver Gazebo content reads the chosen driver's scope. The profile's simulator can name elements with a mount path. The caller supplies the value of `${generated:controllers}` for the simulator.
- **Model geometry** (GZ-9 to GZ-13, GZ-16, CMP-8, CMP-11, CMP-13, BND-9): SDF 1.11 preserves link and frame placement. The robot's root sets the model origin, and `fixed_base` adds a fixed `world_joint`. Every simulated link needs inertia (`sdf.missing-inertial`). Planar and floating joints are refused (`sdf.unsupported-joint`). Continuous joints use revolute axes without position limits.
- **XML and sensors** (GZ-7, GZ-8, GZ-14 to GZ-17, GZ-23, GZ-24): maps merge children by tag and optional `@name`, lists append, and `@key` gives an attribute. Replacing a generated value or adding a duplicate generated singleton through a list or named map produces `sdf.generated-value`. A sensor goes on its named joint or the link carrying its target frame. Its pose is relative to that target. Conflicting model or link-local names produce `sdf.name-taken`. Camera sensors in the final SDF, including those added by free XML, produce `sdf.camera-info-taken` when their written or derived camera information topics coincide. Gazebo assigns topics at launch when the SDF supplies neither topic.
- **Deployment files** (BND-2, BND-5, BND-10, BND-18, BND-19): `files(run, mesh, file, controllers)` includes `robot.sdf` for a simulated deployment. The `simulator` entry in `drivers.yaml` names the model file, carries any requested `step` and `solver`, and lists topics sorted and deduplicated. A sensor's `topic` gets its mount path. For free content, RODL lists the whole resolved text when a value begins with `${topic:}`, optionally after a leading slash. A reference in the middle warns with `topic.not-listed`.
- **Validation** (GZ-20 to GZ-22, GZ-24): malformed XML produces `sdf.invalid-content`. When `sdformat14` is available, invalid values and sensor types produce `sdf.invalid`. Unknown elements warn with `sdf.unrecognized-element`, except the Gazebo sensor extension `gz_frame_id`. When the library reports an XML line, RODL maps it to the YAML writer. With no library, the SDF is written with `sdf.not-validated`.

## Example

```python
from rodl.execution.files import files
from rodl.execution.profiles import deployment
from rodl.registry import read

run, diagnostics = deployment(read(["examples/registry"]), "cell_07_gazebo")
assert run is not None, diagnostics
out, diagnostics = files(run, lambda mesh: f"package://b/{mesh.value}",
                         lambda place, path: f"package://b/files/{path}",
                         "package://b/deployments/cell_07_gazebo/controllers.yaml")
assert "robot.sdf" in out, diagnostics
```

The implementation follows [Gazebo deployment files](../decisions/gazebo.md). Worlds and their systems belong to the platform (GZ-18). The deployed controller and plugin behavior is checked at start. The bundle stage supplies the paths for packaged meshes, file references and controllers.
