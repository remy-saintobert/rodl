---
type: "Glossary"
title: "Glossary"
description: "Vocabulary of RODL."
tags: [glossary]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

The terms of the format are defined in [the source format](../spec/1-source-format.md) and [the bundle contract](../spec/2-bundle-contract.md); this page names them and adds those of the project.

| Term | Meaning |
| :--- | :--- |
| Registry | The `*.rodl.yaml` files below its roots, read where they are as the union of their entries |
| Marker | The empty file `share/ament_index/resource_index/rodl/<package>` by which a ROS package registers its share folder as a root |
| Prefix | A folder of `AMENT_PREFIX_PATH`, holding installed packages; the first prefix that has a package wins. The prefix of a mount: the text put before the names of what it mounts, its name and `_` by default (ASM-3) |
| Raw entry | An entry as written in its file, with its section, key and source, before its section checks it |
| Diagnostic, code | A located problem, with its severity, message, `also` locations, notes and fix; its code is a readable name from the one [catalogue](reference/diagnostic-codes.md) |
| What a diagnostic concerns | The whole reading (no entries: it blocks every request) or the entries it names |
| Component, assembly, instance | A part, a robot made of mounts, a unit with its own values: the description |
| Driver set, profile, deployment | What runs a part, a robot, a unit: the execution |
| Mount | A place of a part in an assembly, with its name, its attachment and its overrides |
| Mount path | The names of the mounts from the top of an instance to one mount (`bench/left`); `/` written `_` in the name of an attachment |
| Element | A link or a frame of a mounted component, `(mount path, local name)`; its name is the prefixes of its mounts then its local name (CMP-10) |
| Root, root mount | A folder of a registry: given to the tool, or the `share/<package>` folder of an installed ROS package that registers the ament resource `rodl`. The root of a component: its frame `root`, at the top of its tree (CMP-13). The root mount: the mount of an assembly without `attach`, a component (ASM-11) |
| Writer, scope | The entry that wrote a value; the names it reads (REF-4, REF-5): a component its parameters, an assembly its own and `component.`, an instance `component.`; at a mount, a driver the parameters of its set and `component.`, a controller `component.`; what belongs to no mount no parameter |
| Settle | Make the parameters of every mount final and evaluate values in the scope of their writers. For a run also replace the driver, controller and Gazebo content |
| Structure | The fields an override cannot change: `type`, `parent`, `child`, the `joint` of an actuator or a mimic, `root`; of a mount, what it mounts, `prefix`, `from` and `to`; the `name` of a process, the `plugin` of a hardware (INS-1, INS-6) |
| Run | A deployment resolved: its robot, the driver of each mount and the controllers chosen, `controller_manager`, `initial`, `simulator` |
| Choice | An entry of `drivers` or `controllers` of a profile or a deployment: it chooses, chooses another, or changes values (PRF-2, PRF-7) |
| Hardware | An entry of the `ros2_control` block of a driver: one `<ros2_control>` element of `robot.urdf` (DRV-4) |
| SDF, SDFormat | The model format read by Gazebo and the library that reads and validates it (GZ-20) |
| Canonical link | The physical link carrying the implicit frame of an SDF model. RODL uses the root component's root link |
| Bundle | What the generator writes for a registry: a ROS package holding descriptions and deployments |
| Platform | What reads a bundle and starts the robot; not part of RODL |
| Launcher | `rodl_launch`, the minimal platform of this project, used to validate the bundle contract |
| Throwaway generator | The generator and launcher, thrown away since, that tried the drafts before the implementation; what they ran is in the sections "Tried" of the bundle contract |
| Reference | Two meanings: `name@version`, how an entry names another (FMT-18); `${word:name}`, a text another part gives (REF-1). The code says `Ref` for the first, `references` for the second |
| Word | What comes before `:` in `${word:name}`: `frame`, `link`, `joint`... (REF-3); its meaning is given by the stage that reads the field |
| Standard descriptions | The components and driver sets of `ros/rodl_descriptions/`, migrated from vendor packages and installed as a root |
| Migration, work folder | The conversion of a vendor's description into RODL files by a coding agent (skill `migrate-robot`); its folder, beside the registry, holds the expanded sources, the extracts, the rename table, the check file and the report |
| Extract | What `urdf_to_rodl.py` prints for an expanded URDF: its content in RODL fields, numbers as written |
| Rename table | `names.yaml` of a work folder: the source names of links, moving joints, sensors and GPIOs that the generated URDF names otherwise |
| Free content | A field whose value is passed on as written, with `${...}` replaced at any depth, keys included (REF-2, REF-8) |
| Number field | A field that takes a number or one `${...}` alone (REF-2, REF-14) |
| Kind of a parameter | A number or a text, by its first value; a change keeps it (REF-12) |
| `Component` page, `Reference` page | OKF page types: a part of the implementation, a table to look up; not a robot component nor a `name@version` reference |

- **Platform** — the configuration and ROS processes that choose a deployment, its world, driver executables or launch files, and controller activation.
- **Launcher** — the separate ROS package that starts an installed RODL deployment with its platform configuration.
