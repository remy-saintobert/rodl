---
type: "Function"
title: "Executing a deployment"
description: "A deployment resolved from its profile chain into the drivers and controllers a robot runs, every value replaced in the scope of its writer, and written as the files of its folder, including robot.urdf, optional robot.sdf, drivers.yaml, controllers.yaml and parameter files."
tags: [execution, drivers, profiles, deployments, ros2_control, yaml, diagnostics]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T23:00:00Z }
code_state: d46e325
code:
  - src/rodl/execution/__init__.py
  - src/rodl/execution/fields.py
  - src/rodl/execution/profiles.py
  - src/rodl/execution/scopes.py
  - src/rodl/execution/ros2_control.py
  - src/rodl/execution/files.py
  - src/rodl/description/nodes.py
  - src/rodl/description/fields.py
  - src/rodl/description/components.py
  - src/rodl/description/robot.py
  - src/rodl/description/urdf.py
  - src/rodl/diagnostics/catalogue.py
tests:
  - tests/unit/test_execution_fields.py
  - tests/unit/test_profiles.py
  - tests/unit/test_scopes.py
  - tests/unit/test_ros2_control.py
  - tests/unit/test_files.py
---

Execution implements [sections 4, 10 and 11 of the source format](../../spec/1-source-format.md) and the content of the files of [bundle contract §2](../../spec/2-bundle-contract.md), as a library over a [robot described](describing-a-robot.md), with [values](computing-values.md) for every `${...}`. See [simulating a deployment](simulating-a-deployment.md) for the SDF and `simulator`. The bundle stage places the files and writes the manifest.

# What it does

Decision: [the execution of a robot](../decisions/execution.md).

- **Fields** (DRV-1, DRV-3, DRV-4, DRV-10, PRF-1, PRF-10, FMT-6, FMT-18): tables for a driver set, a driver and its blocks, a hardware, a controller, a profile, a deployment. A choice holds changes, so its required fields are checked once applied. A profile's `drivers` keys are mount paths. Keys of `sensors` and `gpios` inside `ros2_control` hardware can be any text. A driver with no block is `field.invalid`.
- **A deployment resolved** (PRF-1 to PRF-8, PRF-10, DRV-2, ASM-9, ASM-14, INS-3, INS-5 to INS-7, INS-9, INS-10, FMT-16, FMT-23, FMT-25): `deployment(registry, name)` reads the instance's robot, then the profile chain from the base (`profile.out-of-range`, `entry.cycle`), each layer choosing a driver or a controller, choosing another (`choice.values-dropped` when values written on the former are lost) or changing values (`content.key-added` for each key added to free content). A set serves a mount whose component, or one it extends, is in its range (`choice.not-serving`); a mount with no driver while a set serves it warns (`mount.no-driver`, PRF-5); a controller of a mount with no hardware warns; a change does not move a controller (`field.invalid`). `initial` holds constants, on joints with an actuator, within the limits (`initial.invalid`). With an `engine` in `simulator`, the CMP-6 warnings of the robot become `engine.invalid-body` errors.
- **References** (REF-2, REF-3, REF-4, REF-15, DRV-8, DRV-9): `settle(run, file, controllers)` replaces every value once every layer is applied, in the scope of its writer. A driver reads the parameters of its set and `component.` of its mount; a controller `component.` only; what belongs to no mount reads no parameter and its names start with a mount path, the longest; `controller_manager` is literal (PRF-1). `${link:}`, `${frame:}`, `${joint:}`, `${collision:}`, `${visual:}`, `${prefix:}`, `${topic:}` get their meaning (`reference.unknown-name`, with the closest name); `${generated:}` is refused outside `simulator` (REF-3); a resolved `${generated:controllers}` creates `controllers.yaml` (BND-5) and is replaced by the path from the caller. A list or a map given to `ros2_control` is `hardware.not-text`; an interface that is no map, `field.invalid`.
- **`ros2_control`** (DRV-4 to DRV-6, DRV-9, CMP-8, CMP-10, BND-20): `blocks(run)` gives one element per hardware, by mount path, named after it; the joints listed or, when it is the driver's only hardware and not a sensor, every joint an actuator with modes drives; interfaces with `min`, `max` and `initial_value`; a SimpleTransmission when the reduction is not 1 or the offset not 0 (`hardware.invalid-joint`, `robot.name-taken`).
- **The files** (BND-5, BND-8, BND-10 to BND-15, BND-17, BND-20, DRV-7, DRV-10): `files(run, mesh, file, controllers)` gives `robot.urdf` (the instance, then the blocks), optional `robot.sdf`, `drivers.yaml`, `controllers.yaml` when something is for it, and `drivers/<mount path>.yaml` for each process with parameters; nothing when there is an error. A controller named like a parameter of `controller_manager` is `controller.name-taken`; `use_sim_time` in the parameters of a driver is `parameter.use-sim-time` (BND-12); `.inf` or `.nan` in a file is `parameter.not-finite`. Every text quoted, keys YAML 1.1 reads as another type quoted, floats with an exponent written with a point; a value no ROS parameter can be warns (`parameter.not-ros`). Same run, same bytes.

# How to use it

```python
from rodl.registry import read
from rodl.execution.profiles import deployment
from rodl.execution.files import files

registry = read(["examples/registry"])
run, diagnostics = deployment(registry, "cell_07_real")   # None when a diagnostic is an error
out, more = files(run, lambda f: f"package://b/{f.value}", lambda place, path: f"package://b/files/{path}",
                  "package://b/deployments/cell_07_real/controllers.yaml")
# out: robot.urdf, drivers.yaml, controllers.yaml, drivers/gripper.yaml, drivers/wrist_camera.yaml
```

Checked byte for byte against `examples/bundle/deployments/cell_07_real` and `cell_07_desk` (`drivers.yaml` without `simulator`, `controllers.yaml`, parameter files).

# Limits

- `${file:}` goes through the caller's function; [bundle generation](generating-a-bundle.md) resolves these paths and reports missing resources.
- PRF-9, FMT-27 and PRF-1 (a set or a profile against every version of its range) and PRF-11 are delivered by the [commands](using-the-commands.md) (`check`, `profiles`).
- DRV-11 says what the format does not have (a section for sensors): it has no test of its own.
