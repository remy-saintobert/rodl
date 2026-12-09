---
type: "Function"
title: "Describing a robot"
description: "An instance resolved from its registry into one tree of links, frames and joints, every value in the scope of the entry that wrote it, checked, and written as its nominal URDF."
tags: [description, components, assemblies, instances, urdf, diagnostics]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T18:00:00Z }
code_state: d46e325
code:
  - src/rodl/description/__init__.py
  - src/rodl/description/nodes.py
  - src/rodl/description/fields.py
  - src/rodl/description/components.py
  - src/rodl/description/checks.py
  - src/rodl/description/assemblies.py
  - src/rodl/description/robot.py
  - src/rodl/description/poses.py
  - src/rodl/description/urdf.py
  - src/rodl/diagnostics/catalogue.py
  - src/rodl/registry/documents.py
tests:
  - tests/unit/test_poses.py
  - tests/unit/test_fields.py
  - tests/unit/test_components.py
  - tests/unit/test_component_checks.py
  - tests/unit/test_assemblies.py
  - tests/unit/test_settle.py
  - tests/unit/test_robot.py
  - tests/unit/test_urdf.py
---

For what runs a robot and for the [commands](using-the-commands.md): the description of [sections 3, 7, 8, 9 and 12 of the source format](../../spec/1-source-format.md), as a library over a [registry](reading-a-registry.md) read, with [values](computing-values.md) for every `${...}`. Execution is [executing a deployment](executing-a-deployment.md); Gazebo models are made by [simulating a deployment](simulating-a-deployment.md).

# What it does

Decision: [the description of a robot](../decisions/description.md).

- **Fields** (CMP-1, CMP-2, CMP-3, FMT-6, FMT-18, RES-1): each thing (link, joint, frame, actuator, shape, mount, assembly, instance...) has a table of fields. Each layer as written is checked for unknown fields (`field.unknown`, with the fields there are), values of another kind (`field.invalid`), names (`name.invalid`), exactly one geometry, at least one link (`field.invalid`), a collision without `material`; required fields are checked on the thing resolved (`field.missing`), at the place of the thing that lacks them. Every value keeps the entry and the path that wrote it.
- **Components** (CMP-1, INS-3 to INS-8, ASM-6, FMT-16, FMT-23, REF-8, REF-12 to REF-14, REF-15 in part): `extends` follows its chain (`entry.not-found` with the versions there are, `entry.cycle`); component inheritance merges maps by key, replaces scalars, lists and a geometry whole, and can supply optional fields. An inherited link, joint, frame, shape or actuator must already exist (`override.unknown-target`, with a suggestion). Structural fields such as `type`, `parent`, `child`, the `joint` of an actuator or a mimic, and `root` keep their values (`override.structure`, the first value as related place); a `root` added where the base has none is a change, the same value written again is none. A key of free content is named as written (`"${joint:elbow}"`, REF-8). The `description` of an extension replaces the base's. `extends` adds no parameter to a component. Parameters change only if they exist (`parameter.unknown`) and keep their kind; every entry of the chain reads the final values. Number fields are evaluated once every layer is merged; of REF-15, the replacement comes after the overrides.
- **Checks of a component** (CMP-4 to CMP-8, CMP-12 to CMP-14, DIA-3): links and frames share one namespace; one tree, frames without cycle; `root` a frame rigid to the link without parent; limits, axes; CMP-8 values ignored by URDF, one warning each; inertia and sizes (warnings); colors in [0, 1]; actuators. Codes `component.*`, `joint.*`, `link.invalid-inertia`, `shape.*`, `actuator.invalid`.
- **Assemblies and instances** (ASM-1 to ASM-8, ASM-10, ASM-12 to ASM-14, ASM-16, INS-1, INS-2): an entry of `mounts` adds, replaces or changes a mount, at any path below mounted assemblies (ASM-13); a replacement keeps `attach` and `prefix` and warns of the values dropped (`mount.values-dropped`). An assembly can add frames to a component mount, including an inherited or nested mount (ASM-16). An instance changes values only. An assembly holds at least one mount and no link; a prefix is empty or a name; an instance's `version` is MAJOR.MINOR.PATCH. `settle` gives each mount its final parameters, written one level at a time, and evaluates every value in the scope of its writer (REF-5): a component reads its parameters, an assembly its own and `component.` of what it mounts, an instance `component.` only. A parameter of an assembly nothing reads is a warning (`parameter.unused`).
- **The robot** (ASM-3, ASM-4, ASM-11, CMP-10, CMP-13, [bundle contract §1](../../spec/2-bundle-contract.md)): `robot(registry, name)` checks each mount's component, then places each assembly, inner ones first: one root mount, a component (`assembly.invalid-root`, whose fix names `extends`); each other mount hangs by its root, or by a rigid `from`, at `to`, a path through mounted assemblies (`attach.unknown-target`, `attach.not-rigid`, `attach.cycle`). A root frame sits above the link without parent. Names take the prefixes of every mount; the fixed joints RODL adds are `<frame>_frame` and `<mount path>_attachment`; two names that end alike among links and frames, joints or actuators are an error (`robot.name-taken`). Nothing is placed while a component has an error. It returns the robot, or None with an error, and every diagnostic.
- **URDF** (CMP-8, CMP-11): `urdf(robot, mesh, blocks=())` writes every link and frame, then each joint in the order of its child; shapes `<link>_<shape>_visual` and `_collision`, materials `<link>_<shape>`; `<robot>` named after the instance; numbers as floats in their shortest exact form (`1.0`, `1e-05`, `-0.0` as `0.0`); a pose written as written, a pose computed from its matrix; the axis of a moving joint always written (`1 0 0` by default); a mimic with what was written only; attributes in the order of URDF; nothing CMP-8 ignores. The `ros2_control` blocks of a deployment are written last. Same robot, same text.

# How to use it

```python
from rodl.registry import read
from rodl.description.robot import robot
from rodl.description.urdf import urdf

registry = read(["examples/real_robot/registry", "ros/rodl_descriptions/registry"])
r, diagnostics = robot(registry, "ur5e_03")      # None when a diagnostic is an error
text = urdf(r, lambda file: file.value)   # file: the value with its place
```

# Limits

- Component simulation is merged in the description. [Simulating a deployment](simulating-a-deployment.md) replaces it by writer and applies it to the SDF. The caller supplies the generated mesh path (CMP-9); the [bundle](generating-a-bundle.md) places it.
- ASM-15 and the views of RES-1 are delivered by the [commands](using-the-commands.md) (`check`, `show`, `diff`).
- No placement while a component has an error: an error in one part hides the errors of placement until it is fixed.

The [vendor geometry comparison](../../../tests/integration/compare-vendor.sh) checks a nominal generated UR5e cell against its vendor xacro with the description packages from the Jazzy Gazebo image. The 37 common links have identical poses in the comparison. The vendor xacro adds the empty root `world`.
