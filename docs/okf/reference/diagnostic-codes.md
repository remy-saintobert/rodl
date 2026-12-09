---
type: "Reference"
title: "Diagnostic codes"
description: "Every diagnostic code rodl emits, with its severity and meaning."
tags: [reference, diagnostics]
status: stable
generated: { by: "process:rodl.diagnostics.catalogue" }
code: [src/rodl/diagnostics/catalogue.py]
---

Generated from `src/rodl/diagnostics/catalogue.py`: do not edit. Regenerate with `python -m rodl.diagnostics.catalogue > docs/okf/reference/diagnostic-codes.md`.

A code keeps its meaning across versions and is never reused for another one (DIA-4).

| Code | Severity | Meaning |
| :--- | :--- | :--- |
| `actuator.invalid` | error | An actuator drives a fixed joint, a joint has two actuators, or a reduction is zero (CMP-7). |
| `assembly.invalid-root` | error | An assembly has no mount without `attach`, or several, or its root mount is an assembly (ASM-3, ASM-11). |
| `attach.cycle` | error | A mount is attached to itself, or mounts attach to one another in a cycle (ASM-3). |
| `attach.not-rigid` | error | `from` of an attachment is not rigid to the root of what is mounted: a joint between them moves (ASM-4). |
| `attach.unknown-target` | error | `to` or `from` of an attachment names no mount, or no link or frame of what is mounted (ASM-3, ASM-4, ASM-14). |
| `bundle.destination` | error | The bundle cannot be published at the requested destination (BND-2). |
| `bundle.invalid-name` | error | The bundle name cannot name a ROS package (BND-3). |
| `bundle.package-not-found` | error | A ROS package named by package:// is not found, and its files are to be copied (BND-31). |
| `bundle.package-unverified` | warning | A ROS package named by package:// is not found: the reference is kept, unverified (FMT-28, BND-31). |
| `bundle.resource` | error | A referenced bundle resource cannot be read within its registry root or its ROS package (FMT-21, FMT-28, CMP-9). |
| `choice.not-found` | error | A profile or a deployment names a driver or a controller that its set does not have, a mount that does not exist or holds an assembly (in `drivers`, `controllers` or `initial`), or takes away a controller that is not there (PRF-1, PRF-6, PRF-7). |
| `choice.not-serving` | error | The set of a driver or a controller chosen serves another component than that of its mount: its range holds neither the component nor one it extends (DRV-2, PRF-3, PRF-7, ASM-14). |
| `choice.values-dropped` | warning | Another driver or controller is chosen where one was: the values written on the former are dropped (PRF-2, PRF-7). |
| `command.no-source` | error | The command needs a registry folder or the ament index (FMT-9). |
| `command.output` | error | The command cannot write the requested output. |
| `component.invalid-root` | error | `root` is not rigid to the link without parent: a joint between them moves (CMP-13). |
| `component.name-taken` | error | A frame has the name of a link: links and frames share one namespace (CMP-2). |
| `component.not-a-tree` | error | The links and joints of a component are not one tree, or its frames form a cycle (CMP-4, CMP-12). |
| `component.unknown-name` | error | A parent, a child, the joint of a mimic or an actuator, `root`, or an entry of `simulation` names nothing of the component (CMP-2, CMP-12, CMP-13, GZ-4). |
| `content.key-added` | warning | A change adds a key to free content that was not there: the format does not know whether what runs reads it (INS-9). |
| `content.key-not-a-text` | error | A key of free content gives a number: a key is a text (REF-8). |
| `content.keys-end-alike` | error | Two keys of one map of free content are the same once replaced (REF-8). |
| `controller.name-taken` | error | A controller is named like a parameter of `controller_manager`: the type of each controller is a parameter of the controller manager, under its name (BND-8). |
| `controller.no-hardware` | warning | No hardware of `ros2_control` runs the mount of a controller (PRF-7). |
| `engine.invalid-body` | error | A mass, an inertia tensor or a size of a shape that a physics engine refuses, in a deployment whose profile has an `engine` (CMP-6). |
| `entry.cycle` | error | An entry extends or mounts itself, through others or not (FMT-16). |
| `entry.not-found` | error | A reference names an entry that is not in the registry (FMT-16). |
| `expression.invalid` | error | An expression is not one: its syntax, an operator or a call it may not hold, the arguments of a function (REF-9). |
| `expression.not-finite` | error | An expression gives no finite number: a division by zero, an overflow, a value out of a function's domain (REF-9). |
| `expression.text-in-computation` | error | A text is used in a computation or in a number field: a text is used alone or among other text (REF-12). |
| `expression.unclosed` | error | A '${' has no end, or holds a brace (REF-10). |
| `expression.unknown-name` | error | An expression names what is neither given nor a constant or a function (REF-10, REF-13). |
| `field.invalid` | error | A field holds a value of another kind: a map, a list of so many numbers, one of a set of words; a geometry is not exactly one kind; `links` or `mounts` holds none; a driver holds no block, `none` holds something else, an interface is not a map, a choice mixes its forms (CMP-1, CMP-2, CMP-3, ASM-2, DRV-3, DRV-4, PRF-3, PRF-7). |
| `field.missing` | error | A required field is missing from a thing, as resolved: `links` of a component, `mounts` of an assembly, `version` and `assembly` of an instance, `to` of an attachment, `component` of a driver set, `plugin` of a hardware, `mount` of a controller chosen from a set... (CMP-1, CMP-2, ASM-2, ASM-3, INS-2, DRV-1, PRF-7). |
| `field.unknown` | error | A field of an entry is not one of the thing that holds it, outside free content (FMT-6, CMP-1, CMP-2). |
| `file.invalid-section` | error | A section is not a map of entries (FMT-6). |
| `file.not-a-map` | error | A file is not a map of fields: it is empty, a list or a single value (FMT-6). |
| `file.unknown-field` | error | A file has a field at its top other than `schema` and the six sections (FMT-6). |
| `file.unreadable` | error | A file or folder below a root cannot be read: a permission, a broken link (FMT-11). |
| `file.unsupported-schema` | error | A file has no `schema`, or one other than 1 (FMT-15). |
| `hardware.invalid-joint` | error | A hardware runs a joint that is not there, has no actuator, or that another hardware runs (DRV-4). |
| `hardware.not-text` | error | A parameter of `ros2_control` is a list or a map: what it gives a hardware, a sensor or a GPIO is text (DRV-9). |
| `initial.invalid` | error | A start position of `initial` names a joint that is not there or has no actuator, or is out of its limits (PRF-1). |
| `joint.ignored-value` | warning | A value URDF ignores for the type of its joint: it is not written (CMP-8, DIA-3). |
| `joint.invalid-axis` | error | A joint that moves about or along its axis has an axis of zero (CMP-5). |
| `joint.invalid-limit` | error | A limit is missing or incomplete, its lower is above its upper, or an effort or a velocity is negative (CMP-5). |
| `link.invalid-inertia` | warning | A mass is not positive, or an inertia tensor is not positive definite or breaks the triangle inequality (CMP-6). |
| `mount.no-driver` | warning | A mount the profile does not name runs no driver, while a set of the registry serves its component; `driver: none` says it is wanted (PRF-5). |
| `mount.replaced` | info | A mount definition replaces an inherited mount (ASM-15). |
| `mount.values-dropped` | warning | A mount is replaced: the values written on its old content, by the base and the assemblies below, are dropped (ASM-8, ASM-14). |
| `name.invalid` | error | The name of a link, joint, frame, shape, actuator or mount is not a letter then letters, digits, '_' or '-'; a prefix is neither empty nor such a name; a part of a mount path, or a joint a hardware lists, is not a name (FMT-18, ASM-3, DRV-4). |
| `number.invalid` | error | A number field holds neither a finite number nor one '${...}' alone, such as a bare expression or `.inf` (REF-2, REF-9, REF-14). |
| `override.structure` | error | An override changes the structure: a type, a parent, a child, the joint of an actuator or a mimic, `root`, the `prefix`, `from` or `to` of a mount; an instance adds or replaces a mount (INS-1, INS-6). |
| `override.unknown-target` | error | An override names an element absent from its target where the override cannot add it. This also reports an attempt to address component content through a mount of an assembly, or the reverse (INS-6, INS-7, ASM-13, ASM-16, PRF-4). |
| `package.no-environment` | error | A ROS package is needed but no ROS environment is sourced (AMENT_PREFIX_PATH is empty). |
| `package.not-found` | error | A ROS package is not registered in any prefix of AMENT_PREFIX_PATH. |
| `parameter.invalid-kind` | error | A parameter is neither a number nor a text: a boolean, a list, a map, nothing (REF-12). |
| `parameter.invalid-name` | error | A parameter's name is not a letter then letters, digits or '_', or is a name of expressions or 'component' (FMT-19). |
| `parameter.kind-changed` | error | A change gives a text to a number parameter, or a number to a text parameter (REF-12). |
| `parameter.not-finite` | error | A value of a parameter file or of `controllers.yaml` is `.inf` or `.nan`: readers differ, and it has no meaning for a robot (BND-15). |
| `parameter.not-ros` | warning | A value of the parameter file of a driver is no ROS parameter (a null, a list of maps, of mixed types, empty): it is written, for a driver that is no ROS node (BND-12). |
| `parameter.unknown` | error | A change names a parameter that is not one of what it changes (ASM-7). |
| `parameter.unused` | warning | A parameter of an assembly that no expression reads: what extends the assembly may use it (ASM-10). |
| `parameter.use-sim-time` | error | A driver writes `use_sim_time` in its parameters: the platform sets it (BND-12). |
| `profile.out-of-range` | error | The assembly of the instance is not in the range of the profile of its deployment, or a profile extends one whose range holds neither the assembly nor one it extends (PRF-1, PRF-10, FMT-25). |
| `range.empty` | error | No registry entry is in a declared compatibility range (FMT-27). |
| `reference.not-allowed` | error | A reference is written where only an expression is allowed (REF-2), or `${generated:}` outside `simulator` of a profile (REF-3). |
| `reference.unknown-name` | error | A reference names a link, frame, joint, shape or mount that is not there (REF-3, REF-10, REF-15). |
| `reference.unknown-word` | error | A reference '${word:name}' names a word that is not one of section 5 (REF-3, REF-10). |
| `registry.defined-twice` | error | An entry is defined in more than one place, even identically (FMT-14). |
| `registry.invalid-key` | error | The key of an entry is not `name@MAJOR.MINOR.PATCH` (components, assemblies, drivers, profiles) or a name (instances, deployments) (FMT-18, FMT-20). |
| `registry.no-ros-environment` | warning | The ament index is read but no ROS environment is sourced: only the folders given are read (FMT-9). |
| `registry.root-not-found` | error | A root given to the tool does not exist or is not a folder, or a package registering rodl has no share folder (FMT-9). |
| `robot.name-taken` | error | Two generated names end alike: among links and frames, among joints (those RODL adds included), or among actuators (CMP-10). |
| `sdf.camera-info-taken` | error | Two cameras publish their camera info on the same topic (GZ-17). |
| `sdf.generated-value` | error | Free SDF content tries to replace a generated value or attribute, or duplicate a generated singleton (GZ-14). |
| `sdf.invalid` | error | SDFormat rejected the generated model (GZ-20, GZ-21, GZ-24). |
| `sdf.invalid-content` | error | Free SDF content cannot be written or merged as XML (GZ-14, GZ-24). |
| `sdf.invalid-sensor-target` | error | A Gazebo sensor has an invalid or ambiguous attachment (GZ-7). |
| `sdf.missing-inertial` | error | A link of a simulated robot has no inertial (GZ-12). |
| `sdf.name-taken` | error | Two elements of an SDF model share a name in the same scope (GZ-16). |
| `sdf.not-validated` | warning | SDFormat is unavailable and level 2 validation did not run (GZ-22). |
| `sdf.unrecognized-element` | warning | SDFormat does not recognize an element of the generated model (GZ-21, GZ-24). |
| `sdf.unsupported-joint` | error | A planar or floating joint cannot be written in SDF (GZ-9). |
| `shape.invalid-color` | error | A number of a color is outside [0, 1] (CMP-2). |
| `shape.invalid-size` | warning | A size of a box, a cylinder or a sphere is not positive (CMP-6). |
| `simulator.missing` | error | A profile without `simulator` chooses a driver with a `gazebo` block: there is no file to write it in (GZ-3). |
| `topic.not-listed` | warning | A `${topic:}` in the middle of a text of Gazebo content: not listed in `simulator.topics` (BND-19). |
| `yaml.invalid` | error | A file is not YAML, or has a duplicate key (FMT-2, FMT-3). |
| `yaml.unquoted-colon` | warning | A plain text with a colon in a flow map or list, which older YAML readers refuse (FMT-29). |
| `yaml.unsupported` | error | A file uses an anchor, an alias or a tag (FMT-3). |
