---
name: review-migration
description: Second pass of a migration into RODL made with the skill migrate-robot. Rereads the RODL files written against the sources of the robot and the conversion rules, reruns the checks, and reports what is wrong or missing. Read-only. Use in a fresh context after a migration, or when the user asks to review one.
---

# Review a migration into RODL

You did not write this migration: check it as a reviewer, from the sources, not from the migrating agent's account. You change no file; you report.

You are given the work folder of the migration (`migrations/<robot>/` beside the registry by default: `report.md`, `source*.urdf`, `extract*.yaml`, `names.yaml`, `check.rodl.yaml`), the RODL files written, and the source files of the robot. `report.md` says which files the migration read and with which arguments. The rules are those of the skill `migrate-robot` (`../migrate-robot/SKILL.md`): read it first.

## 1. Run the checks again

Expand each source again from the arguments of `report.md` and run `urdf_to_rodl.py` on it, into a folder of your own: read the RODL files against these extracts, not the saved ones; a saved extract that differs is a finding. Then run step 7 of `migrate-robot` yourself, into that folder: `rodl check`, one `rodl generate` of every deployment of `check.rodl.yaml` (`--deployment` repeated: each generation replaces its output folder), and `compare_urdf.py` for each variant that has a source. Report any error, any line of the comparison but `info:` lines that the migration's report does not explain, and any line the report explains that no longer appears; the exit status of `compare_urdf.py` is 0 when only `info:` lines are left. A Gazebo driver has no source: its check is `rodl check` and the generation.

## 2. What the tools do not see

Read the RODL files against the sources and `extract.yaml`:

- **Numbers.** Every number of a component, driver or controller is the source's, character for character, or an expression of the same value. Compare a sample of each kind (origins, inertias, limits, parameters) against `extract.yaml`, and every value the comparison cannot see: controller parameters, driver parameters, `initial`, Gazebo blocks.
- **`names.yaml`.** Each entry is a real rename of the generated URDF; none hides a difference.
- **Decomposition.** Cuts only at fixed joints; a mimic joint with the joint it follows; frames for empty leaves and for the empty link a cut hangs from; an actuator for each driven joint and none for a mimic joint.
- **Drivers.** One hardware per `<ros2_control>` block; no `min` or `max`; values of the unit (IP, serial, port) as set `parameters`; package files as `${file:package://...}`; sensor and GPIO names imposed by the driver as written, others with `${prefix:}`; one driver per way to run the robot the user asked for.
- **Controllers.** Each controller of the controllers YAML the user wants is there, with its type and parameters; joints as `${joint:...}`, frames as `${frame:...}`.
- **Not represented.** Each item of the last comment of `extract.yaml` is either written in RODL (a `<gazebo>` friction in `simulation.gazebo`) or reported to the user.
- **Sources.** No file of the robot left unread: list the files of the packages concerned and compare with `report.md`; a `<ros2_control>` xacro, a controllers YAML or a launch file the migration did not use is a finding. Launch files of tests, demos and other models only need to be listed in the report. A driver package that is not installed is reported as not checked.
- **The user's answers.** The drivers, names and processes follow the answers `report.md` records; an answer it does not record is a finding.
- **Driver sets.** Each is named after the package whose files give its drivers, with that package's version (step 5 of `migrate-robot`); a Gazebo block that a xacro argument of the vendor writes is given by that package.
- **Chosen values.** Each value no file gives is reported as a choice, with its source; values that go together agree (a field of view and the resolution).
- **Options.** Each xacro argument and launch default that changes the URDF (a safety controller, an accessory, a calibration file) is either migrated or reported in `report.md`.

## 3. Report

One list, most severe first: each finding with its file and line, what is wrong, and the source value it should have. Then what you could not check. Say "nothing left" only when the list is empty.
