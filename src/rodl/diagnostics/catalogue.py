"""Every diagnostic code rodl emits (DIA-4).

A code keeps its meaning across versions and is never reused for another one.
Regenerate the reference page after a change:
    python -m rodl.diagnostics.catalogue > docs/okf/reference/diagnostic-codes.md
"""
from __future__ import annotations

from .model import Code, Severity

YAML_INVALID = Code(
    "yaml.invalid", Severity.ERROR,
    "A file is not YAML, or has a duplicate key (FMT-2, FMT-3).")

YAML_UNQUOTED_COLON = Code(
    "yaml.unquoted-colon", Severity.WARNING,
    "A plain text with a colon in a flow map or list, which older YAML readers refuse (FMT-29).")

YAML_UNSUPPORTED = Code(
    "yaml.unsupported", Severity.ERROR,
    "A file uses an anchor, an alias or a tag (FMT-3).")

REGISTRY_ROOT_NOT_FOUND = Code(
    "registry.root-not-found", Severity.ERROR,
    "A root given to the tool does not exist or is not a folder, or a package registering rodl has no share "
    "folder (FMT-9).")

REGISTRY_NO_ROS_ENVIRONMENT = Code(
    "registry.no-ros-environment", Severity.WARNING,
    "The ament index is read but no ROS environment is sourced: only the folders given are read (FMT-9).")

PACKAGE_NO_ENVIRONMENT = Code(
    "package.no-environment", Severity.ERROR,
    "A ROS package is needed but no ROS environment is sourced (AMENT_PREFIX_PATH is empty).")

PACKAGE_NOT_FOUND = Code(
    "package.not-found", Severity.ERROR,
    "A ROS package is not registered in any prefix of AMENT_PREFIX_PATH.")

FILE_UNREADABLE = Code(
    "file.unreadable", Severity.ERROR,
    "A file or folder below a root cannot be read: a permission, a broken link (FMT-11).")

FILE_NOT_A_MAP = Code(
    "file.not-a-map", Severity.ERROR,
    "A file is not a map of fields: it is empty, a list or a single value (FMT-6).")

FILE_UNSUPPORTED_SCHEMA = Code(
    "file.unsupported-schema", Severity.ERROR,
    "A file has no `schema`, or one other than 1 (FMT-15).")

FILE_UNKNOWN_FIELD = Code(
    "file.unknown-field", Severity.ERROR,
    "A file has a field at its top other than `schema` and the six sections (FMT-6).")

FILE_INVALID_SECTION = Code(
    "file.invalid-section", Severity.ERROR,
    "A section is not a map of entries (FMT-6).")

REGISTRY_INVALID_KEY = Code(
    "registry.invalid-key", Severity.ERROR,
    "The key of an entry is not `name@MAJOR.MINOR.PATCH` (components, assemblies, drivers, profiles) or a name "
    "(instances, deployments) (FMT-18, FMT-20).")

REGISTRY_DEFINED_TWICE = Code(
    "registry.defined-twice", Severity.ERROR,
    "An entry is defined in more than one place, even identically (FMT-14).")

EXPRESSION_INVALID = Code(
    "expression.invalid", Severity.ERROR,
    "An expression is not one: its syntax, an operator or a call it may not hold, the arguments of a function "
    "(REF-9).")

EXPRESSION_UNKNOWN_NAME = Code(
    "expression.unknown-name", Severity.ERROR,
    "An expression names what is neither given nor a constant or a function (REF-10, REF-13).")

EXPRESSION_NOT_FINITE = Code(
    "expression.not-finite", Severity.ERROR,
    "An expression gives no finite number: a division by zero, an overflow, a value out of a function's domain "
    "(REF-9).")

EXPRESSION_TEXT_IN_COMPUTATION = Code(
    "expression.text-in-computation", Severity.ERROR,
    "A text is used in a computation or in a number field: a text is used alone or among other text (REF-12).")

EXPRESSION_UNCLOSED = Code(
    "expression.unclosed", Severity.ERROR,
    "A '${' has no end, or holds a brace (REF-10).")

REFERENCE_UNKNOWN_WORD = Code(
    "reference.unknown-word", Severity.ERROR,
    "A reference '${word:name}' names a word that is not one of section 5 (REF-3, REF-10).")

REFERENCE_NOT_ALLOWED = Code(
    "reference.not-allowed", Severity.ERROR,
    "A reference is written where only an expression is allowed (REF-2), or `${generated:}` outside `simulator` of "
    "a profile (REF-3).")

REFERENCE_UNKNOWN_NAME = Code(
    "reference.unknown-name", Severity.ERROR,
    "A reference names a link, frame, joint, shape or mount that is not there (REF-3, REF-10, REF-15).")

CONTENT_KEY_NOT_A_TEXT = Code(
    "content.key-not-a-text", Severity.ERROR,
    "A key of free content gives a number: a key is a text (REF-8).")

CONTENT_KEYS_END_ALIKE = Code(
    "content.keys-end-alike", Severity.ERROR,
    "Two keys of one map of free content are the same once replaced (REF-8).")

NUMBER_INVALID = Code(
    "number.invalid", Severity.ERROR,
    "A number field holds neither a finite number nor one '${...}' alone, such as a bare expression or `.inf` "
    "(REF-2, REF-9, REF-14).")

PARAMETER_INVALID_NAME = Code(
    "parameter.invalid-name", Severity.ERROR,
    "A parameter's name is not a letter then letters, digits or '_', or is a name of expressions or 'component' "
    "(FMT-19).")

PARAMETER_INVALID_KIND = Code(
    "parameter.invalid-kind", Severity.ERROR,
    "A parameter is neither a number nor a text: a boolean, a list, a map, nothing (REF-12).")

PARAMETER_KIND_CHANGED = Code(
    "parameter.kind-changed", Severity.ERROR,
    "A change gives a text to a number parameter, or a number to a text parameter (REF-12).")

FIELD_UNKNOWN = Code(
    "field.unknown", Severity.ERROR,
    "A field of an entry is not one of the thing that holds it, outside free content (FMT-6, CMP-1, CMP-2).")

FIELD_MISSING = Code(
    "field.missing", Severity.ERROR,
    "A required field is missing from a thing, as resolved: `links` of a component, `mounts` of an assembly, "
    "`version` and `assembly` of an instance, `to` of an attachment, `component` of a driver set, `plugin` of a "
    "hardware, `mount` of a controller chosen from a set... (CMP-1, CMP-2, ASM-2, ASM-3, INS-2, DRV-1, PRF-7).")

FIELD_INVALID = Code(
    "field.invalid", Severity.ERROR,
    "A field holds a value of another kind: a map, a list of so many numbers, one of a set of words; a geometry "
    "is not exactly one kind; `links` or `mounts` holds none; a driver holds no block, `none` holds something else, "
    "an interface is not a map, a choice mixes its forms (CMP-1, CMP-2, CMP-3, ASM-2, DRV-3, DRV-4, PRF-3, PRF-7).")

NAME_INVALID = Code(
    "name.invalid", Severity.ERROR,
    "The name of a link, joint, frame, shape, actuator or mount is not a letter then letters, digits, '_' or '-'; "
    "a prefix is neither empty nor such a name; a part of a mount path, or a joint a hardware lists, is not a name "
    "(FMT-18, ASM-3, DRV-4).")

OVERRIDE_UNKNOWN_TARGET = Code(
    "override.unknown-target", Severity.ERROR,
    "An override names an element absent from its target where the override cannot add it. "
    "This also reports an attempt to address component content through a mount of an assembly, or the reverse "
    "(INS-6, INS-7, ASM-13, ASM-16, PRF-4).")

OVERRIDE_STRUCTURE = Code(
    "override.structure", Severity.ERROR,
    "An override changes the structure: a type, a parent, a child, the joint of an actuator or a mimic, `root`, "
    "the `prefix`, `from` or `to` of a mount; an instance adds or replaces a mount (INS-1, INS-6).")

PARAMETER_UNKNOWN = Code(
    "parameter.unknown", Severity.ERROR,
    "A change names a parameter that is not one of what it changes (ASM-7).")

ENTRY_NOT_FOUND = Code(
    "entry.not-found", Severity.ERROR,
    "A reference names an entry that is not in the registry (FMT-16).")

ENTRY_CYCLE = Code(
    "entry.cycle", Severity.ERROR,
    "An entry extends or mounts itself, through others or not (FMT-16).")

COMPONENT_UNKNOWN_NAME = Code(
    "component.unknown-name", Severity.ERROR,
    "A parent, a child, the joint of a mimic or an actuator, `root`, or an entry of `simulation` names nothing of "
    "the component (CMP-2, CMP-12, CMP-13, GZ-4).")

COMPONENT_NAME_TAKEN = Code(
    "component.name-taken", Severity.ERROR,
    "A frame has the name of a link: links and frames share one namespace (CMP-2).")

COMPONENT_NOT_A_TREE = Code(
    "component.not-a-tree", Severity.ERROR,
    "The links and joints of a component are not one tree, or its frames form a cycle (CMP-4, CMP-12).")

COMPONENT_INVALID_ROOT = Code(
    "component.invalid-root", Severity.ERROR,
    "`root` is not rigid to the link without parent: a joint between them moves (CMP-13).")

JOINT_INVALID_LIMIT = Code(
    "joint.invalid-limit", Severity.ERROR,
    "A limit is missing or incomplete, its lower is above its upper, or an effort or a velocity is negative "
    "(CMP-5).")

JOINT_INVALID_AXIS = Code(
    "joint.invalid-axis", Severity.ERROR,
    "A joint that moves about or along its axis has an axis of zero (CMP-5).")

JOINT_IGNORED_VALUE = Code(
    "joint.ignored-value", Severity.WARNING,
    "A value URDF ignores for the type of its joint: it is not written (CMP-8, DIA-3).")

LINK_INVALID_INERTIA = Code(
    "link.invalid-inertia", Severity.WARNING,
    "A mass is not positive, or an inertia tensor is not positive definite or breaks the triangle inequality "
    "(CMP-6).")

SHAPE_INVALID_SIZE = Code(
    "shape.invalid-size", Severity.WARNING,
    "A size of a box, a cylinder or a sphere is not positive (CMP-6).")

SHAPE_INVALID_COLOR = Code(
    "shape.invalid-color", Severity.ERROR,
    "A number of a color is outside [0, 1] (CMP-2).")

ACTUATOR_INVALID = Code(
    "actuator.invalid", Severity.ERROR,
    "An actuator drives a fixed joint, a joint has two actuators, or a reduction is zero (CMP-7).")

MOUNT_VALUES_DROPPED = Code(
    "mount.values-dropped", Severity.WARNING,
    "A mount is replaced: the values written on its old content, by the base and the assemblies below, are "
    "dropped (ASM-8, ASM-14).")

PARAMETER_UNUSED = Code(
    "parameter.unused", Severity.WARNING,
    "A parameter of an assembly that no expression reads: what extends the assembly may use it (ASM-10).")

ASSEMBLY_INVALID_ROOT = Code(
    "assembly.invalid-root", Severity.ERROR,
    "An assembly has no mount without `attach`, or several, or its root mount is an assembly (ASM-3, ASM-11).")

ATTACH_UNKNOWN_TARGET = Code(
    "attach.unknown-target", Severity.ERROR,
    "`to` or `from` of an attachment names no mount, or no link or frame of what is mounted (ASM-3, ASM-4, "
    "ASM-14).")

ATTACH_NOT_RIGID = Code(
    "attach.not-rigid", Severity.ERROR,
    "`from` of an attachment is not rigid to the root of what is mounted: a joint between them moves (ASM-4).")

ATTACH_CYCLE = Code(
    "attach.cycle", Severity.ERROR,
    "A mount is attached to itself, or mounts attach to one another in a cycle (ASM-3).")

ROBOT_NAME_TAKEN = Code(
    "robot.name-taken", Severity.ERROR,
    "Two generated names end alike: among links and frames, among joints (those RODL adds included), or among "
    "actuators (CMP-10).")

PROFILE_OUT_OF_RANGE = Code(
    "profile.out-of-range", Severity.ERROR,
    "The assembly of the instance is not in the range of the profile of its deployment, or a profile extends one "
    "whose range holds neither the assembly nor one it extends (PRF-1, PRF-10, FMT-25).")

CHOICE_NOT_FOUND = Code(
    "choice.not-found", Severity.ERROR,
    "A profile or a deployment names a driver or a controller that its set does not have, a mount that does not "
    "exist or holds an assembly (in `drivers`, `controllers` or `initial`), or takes away a controller that is not "
    "there (PRF-1, PRF-6, PRF-7).")

CHOICE_NOT_SERVING = Code(
    "choice.not-serving", Severity.ERROR,
    "The set of a driver or a controller chosen serves another component than that of its mount: its range holds "
    "neither the component nor one it extends (DRV-2, PRF-3, PRF-7, ASM-14).")

CHOICE_VALUES_DROPPED = Code(
    "choice.values-dropped", Severity.WARNING,
    "Another driver or controller is chosen where one was: the values written on the former are dropped (PRF-2, "
    "PRF-7).")

HARDWARE_INVALID_JOINT = Code(
    "hardware.invalid-joint", Severity.ERROR,
    "A hardware runs a joint that is not there, has no actuator, or that another hardware runs (DRV-4).")

HARDWARE_NOT_TEXT = Code(
    "hardware.not-text", Severity.ERROR,
    "A parameter of `ros2_control` is a list or a map: what it gives a hardware, a sensor or a GPIO is text (DRV-9).")

CONTROLLER_NAME_TAKEN = Code(
    "controller.name-taken", Severity.ERROR,
    "A controller is named like a parameter of `controller_manager`: the type of each controller is a parameter of "
    "the controller manager, under its name (BND-8).")

ENGINE_INVALID_BODY = Code(
    "engine.invalid-body", Severity.ERROR,
    "A mass, an inertia tensor or a size of a shape that a physics engine refuses, in a deployment whose profile "
    "has an `engine` (CMP-6).")

PARAMETER_USE_SIM_TIME = Code(
    "parameter.use-sim-time", Severity.ERROR,
    "A driver writes `use_sim_time` in its parameters: the platform sets it (BND-12).")

PARAMETER_NOT_FINITE = Code(
    "parameter.not-finite", Severity.ERROR,
    "A value of a parameter file or of `controllers.yaml` is `.inf` or `.nan`: readers differ, and it has no meaning "
    "for a robot (BND-15).")

PARAMETER_NOT_ROS = Code(
    "parameter.not-ros", Severity.WARNING,
    "A value of the parameter file of a driver is no ROS parameter (a null, a list of maps, of mixed types, empty): "
    "it is written, for a driver that is no ROS node (BND-12).")

CONTENT_KEY_ADDED = Code(
    "content.key-added", Severity.WARNING,
    "A change adds a key to free content that was not there: the format does not know whether what runs reads it "
    "(INS-9).")

MOUNT_NO_DRIVER = Code(
    "mount.no-driver", Severity.WARNING,
    "A mount the profile does not name runs no driver, while a set of the registry serves its component; "
    "`driver: none` says it is wanted (PRF-5).")

CONTROLLER_NO_HARDWARE = Code(
    "controller.no-hardware", Severity.WARNING,
    "No hardware of `ros2_control` runs the mount of a controller (PRF-7).")

INITIAL_INVALID = Code(
    "initial.invalid", Severity.ERROR,
    "A start position of `initial` names a joint that is not there or has no actuator, or is out of its limits "
    "(PRF-1).")

SIMULATOR_MISSING = Code(
    "simulator.missing", Severity.ERROR,
    "A profile without `simulator` chooses a driver with a `gazebo` block: there is no file to write it in (GZ-3).")

TOPIC_NOT_LISTED = Code(
    "topic.not-listed", Severity.WARNING,
    "A `${topic:}` in the middle of a text of Gazebo content: not listed in `simulator.topics` (BND-19).")

SDF_UNSUPPORTED_JOINT = Code(
    "sdf.unsupported-joint", Severity.ERROR,
    "A planar or floating joint cannot be written in SDF (GZ-9).")

SDF_MISSING_INERTIAL = Code(
    "sdf.missing-inertial", Severity.ERROR,
    "A link of a simulated robot has no inertial (GZ-12).")

SDF_NAME_TAKEN = Code(
    "sdf.name-taken", Severity.ERROR,
    "Two elements of an SDF model share a name in the same scope (GZ-16).")

BUNDLE_RESOURCE = Code(
    "bundle.resource", Severity.ERROR,
    "A referenced bundle resource cannot be read within its registry root or its ROS package (FMT-21, FMT-28, CMP-9).")

BUNDLE_PACKAGE_UNVERIFIED = Code(
    "bundle.package-unverified", Severity.WARNING,
    "A ROS package named by package:// is not found: the reference is kept, unverified (FMT-28, BND-31).")

BUNDLE_PACKAGE_NOT_FOUND = Code(
    "bundle.package-not-found", Severity.ERROR,
    "A ROS package named by package:// is not found, and its files are to be copied (BND-31).")

BUNDLE_INVALID_NAME = Code(
    "bundle.invalid-name", Severity.ERROR,
    "The bundle name cannot name a ROS package (BND-3).")

BUNDLE_DESTINATION = Code(
    "bundle.destination", Severity.ERROR,
    "The bundle cannot be published at the requested destination (BND-2).")


SDF_GENERATED_VALUE = Code(
    "sdf.generated-value", Severity.ERROR,
    "Free SDF content tries to replace a generated value or attribute, or duplicate a generated singleton (GZ-14).")

SDF_INVALID_CONTENT = Code(
    "sdf.invalid-content", Severity.ERROR,
    "Free SDF content cannot be written or merged as XML (GZ-14, GZ-24).")

SDF_INVALID_SENSOR_TARGET = Code(
    "sdf.invalid-sensor-target", Severity.ERROR,
    "A Gazebo sensor has an invalid or ambiguous attachment (GZ-7).")

SDF_CAMERA_INFO_TAKEN = Code(
    "sdf.camera-info-taken", Severity.ERROR,
    "Two cameras publish their camera info on the same topic (GZ-17).")

SDF_NOT_VALIDATED = Code(
    "sdf.not-validated", Severity.WARNING,
    "SDFormat is unavailable and level 2 validation did not run (GZ-22).")

SDF_UNRECOGNIZED_ELEMENT = Code(
    "sdf.unrecognized-element", Severity.WARNING,
    "SDFormat does not recognize an element of the generated model (GZ-21, GZ-24).")

SDF_INVALID = Code(
    "sdf.invalid", Severity.ERROR,
    "SDFormat rejected the generated model (GZ-20, GZ-21, GZ-24).")

COMMAND_NO_SOURCE = Code(
    "command.no-source", Severity.ERROR,
    "The command needs a registry folder or the ament index (FMT-9).")

RANGE_EMPTY = Code(
    "range.empty", Severity.ERROR,
    "No registry entry is in a declared compatibility range (FMT-27).")

MOUNT_REPLACED = Code(
    "mount.replaced", Severity.INFO,
    "A mount definition replaces an inherited mount (ASM-15).")

COMMAND_OUTPUT = Code(
    "command.output", Severity.ERROR,
    "The command cannot write the requested output.")

CATALOGUE: dict[str, Code] = {
    code.name: code for code in globals().values() if isinstance(code, Code)}


def render_reference() -> str:
    """The OKF reference page of the catalogue."""
    rows = "\n".join(f"| `{c.name}` | {c.severity.value} | {c.summary} |"
                     for c in sorted(CATALOGUE.values(), key=lambda c: c.name))
    return f'''---
type: "Reference"
title: "Diagnostic codes"
description: "Every diagnostic code rodl emits, with its severity and meaning."
tags: [reference, diagnostics]
status: stable
generated: {{ by: "process:rodl.diagnostics.catalogue" }}
code: [src/rodl/diagnostics/catalogue.py]
---

Generated from `src/rodl/diagnostics/catalogue.py`: do not edit. Regenerate with `python -m rodl.diagnostics.catalogue > docs/okf/reference/diagnostic-codes.md`.

A code keeps its meaning across versions and is never reused for another one (DIA-4).

| Code | Severity | Meaning |
| :--- | :--- | :--- |
{rows}
'''


if __name__ == "__main__":
    print(render_reference(), end="")
