---
type: "Decision"
title: "The execution of a robot"
description: "A deployment is resolved as its layers are written, replaced once in the scope of each writer, and written as the files of its folder; what the description says stays a warning unless an engine refuses it."
tags: [decision, execution, drivers, profiles, deployments, ros2_control, yaml]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T23:00:00Z }
---

# Decision

Claude, 2026-12-02, done without stopping at each step as the user asked; the choices reviewed with the user on 2026-12-02: the `type` of a hardware is structure (INS-6 "types"); `use_sim_time` written by a driver and a value that is not finite are errors (bundle contract draft 19); the bundle contract is numbered § by §.

- **A package `rodl.execution`** over the [description](description.md) and the [values](values-building-block.md): `deployment(registry, name)` gives the run resolved. `files` gives the files of its folder by relative path. `file` gives `${file:}` its meaning, as `mesh` does for meshes. The [Gazebo decision](gazebo.md) adds the caller-supplied controllers path. The bundle places files.
- **Layers as written, replaced once.** The set, the profiles from the base and the deployment are merged as written (INS-3), each value keeping its place; replacement comes after (REF-15), each value over the names of its writer: a driver its set's parameters and `component.`, a controller `component.`, what belongs to no mount no parameter.
- **What a choice drops or a change adds is said.** Choosing another driver warns when values written on the former are lost; a change adding a key to free content warns (INS-9). What the set wrote is not the user's and is not reported.
- **Free content is the parameters.** In a driver the `parameters` of a process and of a hardware, the names of sensors and GPIOs; in a controller its `parameters`. The rest is literal (REF-2), `controller_manager` included (PRF-1).
- **`ros2_control` keeps a generator that had already run**, its tests adapted to the spec first: what RODL derives is a float in its shortest form, what the author writes is text as written (DRV-9).
- **YAML that any reader reads alike** (BND-15): texts single-quoted, keys YAML 1.1 reads as another type quoted, `null` written, no alias, a float with an exponent written with a point. The example bundle is the oracle, byte for byte.
- **CMP-6 with an engine** turns the warnings of masses, inertia and sizes into `engine.invalid-body` errors in place: one diagnostic per problem.
- **The detailed choices**, as reviewed with the user: the bundle contract §1 numbered with §2; PRF-9 and FMT-27 checked by `check`; fields of choices checked once applied; `choice.values-dropped`, `content.key-added`, `mount.no-driver`, `controller.no-hardware` as warnings; ranges checked at the deployment's `profile` and at `extends`; `initial` of constants within the limits; names outside a mount by the longest mount path; `${generated:}` refused outside `simulator`; `hardware.invalid-joint`, `hardware.not-text`, `parameter.not-ros`, `controller.name-taken`, `engine.invalid-body`, `parameter.use-sim-time`, `parameter.not-finite`; the `type` of a hardware is structure; `float_text` public; `urdf()` takes the blocks to write last.

# Why

- REF-15 and REF-4: who wrote a value decides what it reads, whatever the layer it ends in; one replacement after every layer cannot read a value a later layer changes.
- DIA-2 and INS-9: a value dropped or a key added by mistake is silent in the files; a warning at the line that did it lets an author see it.
- That `ros2_control` generation had run on real hardware and in the throwaway generator that tried the spec; written anew it would drift.
- A launcher on Humble reads YAML 1.1: `on`, `1e-05` or `null` unquoted read otherwise; the files of that generator load as written.
- CMP-6: vendors break these rules and ROS does not read them; a physics engine does, so the error belongs to the deployment that names one, and the description alone keeps the warning.
