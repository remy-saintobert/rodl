# RODL command guide

Use this page when you have a registry of `*.rodl.yaml` files and want to work with it. For a first look at how the files fit together, read the [concepts](concepts.md). For a full ROS 2 run, follow the [tutorial](tutorial.md), in the `gazebo` devcontainer or [on your own machine](ur5e-gazebo.md).

| I want to… | Command |
| --- | --- |
| Find invalid descriptions and incompatible versions | `rodl check` |
| Build an installable ROS 2 package | `rodl generate` |
| Find profiles for an assembly version | `rodl profiles` |
| See the resolved values and their source locations | `rodl show` |
| Compare resolved assemblies or instances | `rodl diff` |
| Join a registry into one YAML file | `rodl export` |

Run these commands from the repository root with RODL installed. From a source checkout, prefix them with `uv run --locked`. The ROS installation also exposes them through `ros2 run rodl rodl`.

## Check the example registry

The check visits every declared compatibility version and reports diagnostics on stderr.

```sh rodl-test
rodl check --registry examples/registry --format json
```

Repeat `--registry DIR` to combine roots. Add `--ament` to read installed packages that register the `rodl` resource. With `--format github` the diagnostics are GitHub workflow annotations. With `--format gitlab` they form a GitLab Code Quality report. Normal output goes to stdout. Exit status 1 reports invalid registry content and status 2 reports an invalid invocation or inaccessible input or output.

The UR5e cell combines its local registry with the standard descriptions. From a source checkout, give both roots:

```sh rodl-test
rodl check --registry examples/real_robot/registry --registry ros/rodl_descriptions/registry
```

## Generate a ROS package

This example generates the Gazebo deployment of the picking cell. Set `RODL_GUIDE_OUTPUT` to the directory that should contain the generated package.

```sh rodl-test
rodl generate --registry examples/registry --package factory --output "$RODL_GUIDE_OUTPUT" --deployment cell_07_gazebo
```

Repeat `--deployment` or `--instance` to select several entries. With no selection, RODL generates every deployment and instance. A mesh or file written `package://<package>/...` stays a reference to that installed ROS package, and the bundle depends on it. Add `--copy-packages` to copy these files into the bundle instead. Build the resulting package with `colcon build --base-paths "$RODL_GUIDE_OUTPUT"` in a sourced ROS environment. Use the launcher with a platform configuration for a simulated deployment. [Launch an installed bundle](../okf/functions/launching-a-deployment.md)

## Add a frame to a mounted component

Define an assembly-specific tool centre point under the mount's `frames` field. For example, an assembly that
extends the UR5e cell can add a frame to its gripper:

```yaml
assemblies:
  ur5e_cell_with_tcp@1.0.0:
    extends: ur5e_cell@1.0.0
    mounts:
      gripper:
        frames:
          tcp: {parent: robotiq_85_base_link, origin: {xyz: [0, 0, 0.14]}}
```

The parent is a local link or frame of the mounted component. The usual prefix gives the generated name
`gripper_tcp`. Other mounts of the same component keep their own frames. An instance can calibrate the new
frame's pose. See [ASM-16](../spec/1-source-format.md#7-assembly-s).

## Inspect the resolved model

```sh rodl-test
rodl profiles --registry examples/registry picking_cell@1.0.0
rodl show --registry examples/registry cell_07
rodl diff --registry examples/registry picking_cell@1.0.0 cell_07
```

`profiles` lists the matching profile references. `show` prints the resolved instance as JSON. `diff` compares the nominal assembly with the calibrated unit. Changes include the source file and line.

## Export the source registry

```sh rodl-test
rodl export --registry examples/registry --output "$RODL_GUIDE_OUTPUT/registry.rodl.yaml"
```

The export joins entries into one YAML file and recalculates relative resource paths. Keep the file and the resources it references under a common registry root. Choose a new filename for each export.

## Migrate a robot from URDF or xacro

No command converts a robot: a coding agent does it, with the skill [`migrate-robot`](../../.agents/skills/migrate-robot/SKILL.md). Ask it to migrate the robot and give it the xacro, its arguments and the robot's other files (`<ros2_control>` xacros, controllers YAML, launch files). It writes components and driver sets, and checks them with two tools of the skill: `urdf_to_rodl.py` gives the values of the URDF in RODL fields, and `compare_urdf.py` lists what differs between the source and the URDF RODL generates. A second agent rereads the result with the skill [`review-migration`](../../.agents/skills/review-migration/SKILL.md).

The ROS package `rodl_descriptions` holds descriptions migrated this way (a UR5e, a Robotiq 2F-85, a RealSense D435i); once installed, `--ament` reads them. Change one through a new version or `extends`: an entry defined again under the same name is an error (FMT-14). The [UR5e tutorial](tutorial.md) uses `--ament` to combine the installed descriptions with `examples/real_robot`.

## Editor validation

Associate [source.schema.json](../spec/source.schema.json) with RODL source files in a YAML editor. Use [drivers.schema.json](../spec/drivers.schema.json) for the generated `drivers.yaml`. The schemas describe document structure. Run `rodl check` to validate references, parameter values, inherited definitions and version compatibility. See the [source format and bundle contract](../spec/index.md) for precise rules.
