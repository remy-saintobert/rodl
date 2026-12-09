---
type: "Decision"
title: "The description of a robot"
description: "Values keep where they were written and are evaluated in the scope of their writer; one merge for every override; a robot is checked part by part, then placed, then named; the URDF writes what was written."
tags: [decision, description, components, assemblies, urdf]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T18:00:00Z }
---

# Decision

Claude, 2026-12-02, done without stopping at each step as the user asked; the choices reviewed and approved by the user on 2026-12-02.

- **Values keep their place.** A value read from a file is a leaf with its entry and its path; a map is placed at its key, a scalar or a list at its value. An error is placed at the value at fault, a missing field at the thing that lacks it, in whichever layer wrote it.
- **Two checks of fields.** Each layer as written is checked for unknown fields, kinds and names; required fields on the thing resolved, since an override writes only what it changes.
- **One merge.** `extends`, the changes of a mount and those of an instance use one `merge`. Maps merge by key, scalars, lists and geometry are replaced whole, and an optional field can be added whole. Structure is fixed. See the decisions for named additions in [Gazebo overrides](gazebo.md) and [component mounts](mount-frames.md).
- **Scope by writer.** Number fields and parameters are evaluated once every layer is applied, each over the names of the entry that wrote it (REF-5), found from its place; an assembly mounted twice is two copies with their own values.
- **Checked, then placed, then named.** Each mount's component is checked alone; nothing is placed while one has an error. An element is `(mount path, local name)`; its name is computed once from the prefixes, and two that end alike are an error.
- **The URDF writes what was written.** A pose written is written as written; only a pose computed is written from its matrix. Numbers are written as floats in their shortest exact form (`2.0`, `1e-05`, format draft 26); attributes in the order of URDF.
- **The detailed choices, reviewed and approved by the user on 2026-12-02:**
  - Fields: one table per thing; `field.unknown`, `field.missing`, `field.invalid`, `name.invalid`; a list is one value, replaced whole; a map placed at its key, a scalar or a list at its value; a collision has no `material`; an empty `links` or `mounts` is `field.invalid` at its key; one `kind_of`.
  - Components: what an override adds is checked complete with the thing resolved; the structure is `type`, `parent`, `child`, the `joint` of an actuator and of a mimic, `root` (a `root` added where the base has none is a change, the same value again is none), and of a mount what it mounts, `prefix`, `from`, `to`; the `description` of an extension replaces the base's; `extends` adds no parameter to a component; values are plain Python values; a thing keeps the place where it is defined, a value the place of its last writer; number fields are evaluated once every override is merged.
  - Checks: codes by thing; CMP-6 gives warnings, a color outside [0, 1] an error; "a joint that moves about or along an axis" is revolute, continuous or prismatic; one CMP-8 warning per field ignored, at its key; no cascade (the tree only when every joint end is known, the root only when the tree holds, a value in error kept as written and not checked for its kind, a named thing that is not a map reported once).
  - Assemblies: the instance's parameters over constants only; a replacement keeps `attach` and `prefix`, may rewrite them in the same entry, and warns of the values dropped (`mount.values-dropped`); content written at a mount merges into its component; a prefix is empty or a name; unused parameters found by what is read; one rule for the change of a parameter (exists, same kind, kept when in error).
  - The robot: one tree `up` of elements `(mount path, local name)`; the root frame takes the joint `<root>_frame`; a name taken is reported at the second, the first as related place; `to` is required; codes `assembly.invalid-root`, `attach.*`, `robot.name-taken`.
  - The URDF: `robot(registry, name)` then `urdf(robot, mesh)`; the axis of a moving joint always written, `1 0 0` by default; a mimic with what was written only; `.inf` and `.nan` refused in a number field (`number.invalid`, format draft 26).
  - Kept as they are: `Transform.about` and `distance` (for the vendor comparison), `Instance.version` (for the bundle); a parameter refused for its kind still gives `unknown name` at each reader (a rule of [values](values-building-block.md), left as a limit); `check_component` one function in marked sections.
  - The vendor comparison (`compare_urdf.py`) is an integration test; the words of REF-3 and INS-9 for blocks and controllers belong to the [execution](execution.md).

# Why

- RES-1 and DIA-2: a person or an agent fixes the line the diagnostic names; a merged value that lost its place would be reported in the wrong file.
- A shared merge implements INS-4 to INS-8 for `extends`, mounts and instances. The rules for each context determine which kinds of elements it can add.
- ASM-5 to ASM-7: who wrote a value decides what it reads, whatever the layer it ends in.
- A placement through a part in error only repeats its error; one error per cause keeps the list short.
- A URDF is read as floats; a float written `2.0` reads as what it is (CMP-11, draft 26). A non-finite number has no meaning in a robot, written or computed (REF-9).
- A value read back from a matrix is no longer the one written (`1.5707963267948966` from `${pi/2}` may come back otherwise); the nominal URDF of the UR5e cell equals the vendor's (`compare_urdf.py`).
