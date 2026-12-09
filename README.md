# RODL

**Describe your robot once. Run it on hardware, with mock hardware or in Gazebo.**

[![tests](https://github.com/remy-saintobert/rodl/actions/workflows/tests.yml/badge.svg)](https://github.com/remy-saintobert/rodl/actions/workflows/tests.yml)
![Licence: Apache-2.0](https://img.shields.io/badge/licence-Apache--2.0-blue)
![ROS 2: Humble | Jazzy](https://img.shields.io/badge/ROS%202-Humble%20%7C%20Jazzy-22314E)
![Python: 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB)

<p align="center"><img src="docs/images/rodl-demo.gif" alt="An excerpt of the UR5e cell description beside the cell running in Gazebo: the arm moves to a pose and the Robotiq gripper closes"></p>

RODL, the *Robot Overlay Description Language*, is one YAML format for everything you know about your robots, and a generator that turns it into a ready-to-run ROS 2 package.

Each part is described once and reused everywhere. No more URDFs copied from cell to cell until they drift apart, no more xacro files so full of conditionals that nobody dares to touch them. A cell assembles its parts, each physical robot overrides only the values measured on it, and the same description runs on the real hardware, with mock hardware or in Gazebo.

## Why RODL

- **Assemble robots from components.** Describe the UR5e, the Robotiq 2F-85 and the RealSense D435i once, as versioned components. An assembly mounts them into a cell; a variant extends it and changes only its tool.
- **Calibrate each unit by overlay.** An instance is one physical robot. It records only what was measured on it, and `rodl diff` shows what the calibration changed, file and line included.
- **Real, mock or Gazebo, from the same description.** A profile selects the drivers and controllers; a deployment runs one instance with one profile, with the same geometry and calibration.
- **Generate a plain ROS 2 package.** `rodl generate` writes a deterministic colcon package: URDF, SDF, `ros2_control` controllers, driver parameters and a checksummed manifest. `rodl_launch` starts any of its deployments with one `ros2 launch`.
- **Catch errors before launch.** `rodl check` validates references, values and version compatibility, and reports each problem with its file and line, in the terminal, as GitHub annotations or as a GitLab Code Quality report.
- **Migrate your robots with a coding agent.** Two skills for Claude Code or Codex convert a vendor's xacro into RODL and prove the result against the vendor's URDF.

## At a glance

Describe the robot, generate a package, launch it.

```mermaid
flowchart LR
    subgraph describe ["1. Describe: the registry"]
        direction TB
        C["Components"] --> A["Assembly"]
        A --> I["Instance"]
        D["Driver sets"] --> P["Profile"]
        I --> E["Deployment"]
        P --> E
    end
    describe -- "rodl check<br/>rodl generate" --> B["2. Generate<br/>ROS 2 package"]
    B -- "ros2 launch rodl_launch" --> R["3. Launch<br/>real · mock · Gazebo"]
```

A cell is a few lines: the UR5e cell of the example mounts the Robotiq gripper on the arm, and runs the calibrated unit `ur5e_03` in Gazebo.

`examples/real_robot/registry/cell.rodl.yaml`

```yaml
assemblies:
  # ...
  ur5e_cell@1.0.0:
    extends: ur5e_base@1.0.0
    mounts:
      coupler: {component: ur_to_robotiq_adapter@1.0.0, prefix: gripper_, attach: {to: arm/tool0}}
      gripper: {component: robotiq_2f_85@1.0.0, attach: {to: coupler/gripper_mount_link}}
# ...
deployments:
  # ...
  ur5e_03_gazebo: {instance: ur5e_03, profile: ur5e_cell_gazebo@1.0.0}
```

The [concepts](docs/guide/concepts.md) walk through the six kinds of entries on this cell: component, assembly, instance, driver set, profile and deployment.

## Quick start

**Try it in a devcontainer.** Open the repository in VS Code, run **Dev Containers: Reopen in Container**, pick **rodl · ROS 2 Jazzy + Gazebo**, and follow the [tutorial](docs/guide/tutorial.md): it takes the UR5e cell from its description to a robot moving in Gazebo. Everything is installed, from ROS to Gazebo and the robot descriptions ([devcontainers](docs/guide/setup.md)).

**Without ROS**, RODL is a Python package (Python 3.10 or later, one dependency). You can check, generate, inspect and export descriptions, enough to write a registry or to generate bundles in CI:

```sh
git clone https://github.com/remy-saintobert/rodl.git rodl
cd rodl
pip install .
rodl check --registry examples/registry
```

With [uv](https://docs.astral.sh/uv/), run from the checkout instead: `uv run --locked rodl check --registry examples/registry`.

**With ROS 2** Humble or Jazzy, build it in a colcon workspace. The repository holds three packages in `ros/`: `rodl`, the tool, `rodl_launch`, the launcher, and `rodl_descriptions`, the standard descriptions (add `--packages-skip rodl_descriptions` to leave them out):

```sh
mkdir -p ~/rodl_ws/src && cd ~/rodl_ws
git clone https://github.com/remy-saintobert/rodl.git src/rodl
rosdep install --from-paths src --ignore-src -y
colcon build
source install/setup.bash
ros2 run rodl rodl --help
```

## Commands

Every command reads one or more registries with `--registry DIR`, or the installed ROS packages with `--ament`.

| I want to… | Command |
| --- | --- |
| find invalid descriptions and incompatible versions | `rodl check` |
| build an installable ROS 2 package | `rodl generate --package ur_cell --output out --deployment ur5e_03_gazebo` |
| list the profiles that fit an assembly | `rodl profiles ur5e_cell@1.0.0` |
| see every resolved value and the file and line it comes from | `rodl show ur5e_03` |
| see what a calibration or a variant changes | `rodl diff ur5e_cell@1.0.0 ur5e_03` |
| join a registry into one YAML file | `rodl export --output registry.rodl.yaml` |

The [command guide](docs/guide/index.md) has every option, with examples that the test suite runs.

## Migrate your robots with a coding agent

`rodl_descriptions` holds ready-to-use descriptions of a UR5e, a Robotiq 2F-85 gripper with its UR adapter and a RealSense D435i camera, with their driver sets. Your registry mounts them with `--ament`, without copying them.

To bring in another robot, give the job to a coding agent such as Claude Code or Codex, with the two skills of `.agents/skills/`:

- [`migrate-robot`](.agents/skills/migrate-robot/SKILL.md) converts the vendor's xacro and the robot's other files (`<ros2_control>` xacros, controllers YAML, launch files) into components and driver sets. It then proves the result: `rodl check` passes, and `compare_urdf.py` finds no unexplained difference with the vendor's URDF, for each variant.
- [`review-migration`](.agents/skills/review-migration/SKILL.md) rereads the migration in a fresh context and reports what is wrong or missing.

Then ask, for example:

```text
Migrate the Kinova Gen3 of kortex_description into RODL with the skill migrate-robot.
```

The descriptions of `rodl_descriptions` were migrated this way. Their work folders, in `ros/rodl_descriptions/migrations/`, let you rerun the comparison after a vendor update.

## RODL and your ROS stack

**Do I have to drop URDF and xacro?** No. RODL replaces the hand-written sources, but its output is a standard URDF. RViz, `robot_state_publisher`, `ros2_control` and every tool that reads a `robot_description` use it as before.

**Does it work with MoveIt?** MoveIt reads the generated URDF. RODL generates no SRDF and no MoveIt configuration: MoveIt is out of the scope of the format, and SRDF is a possible later extension.

**Do I need RODL at run time?** No. The bundle is an ordinary ROS package. `rodl_launch` is a convenience, and ordinary ROS commands start the bundle too.

## Documentation

- [Concepts](docs/guide/concepts.md): the six kinds of entries, and how RODL finds and combines the files.
- [Tutorial](docs/guide/tutorial.md): from description to running robot, in Gazebo, then on the real cell.
- [Command guide](docs/guide/index.md): every command, with runnable examples.
- [Devcontainers and editor support](docs/guide/setup.md): the images, and completion and validation in VS Code.
- [UR5e in Gazebo on your own machine](docs/guide/ur5e-gazebo.md): the packages the tutorial needs outside the devcontainer.
- [Launcher](docs/okf/functions/launching-a-deployment.md): platform files, namespaces and launch options.
- [Specification](docs/spec/index.md): the source format and the bundle contract, with requirement IDs.

## Project status

RODL is young: 0.1.0 is its first release. The source format is `schema: 1`. It is settled at RODL 1.0: while RODL is at 0.x, the format can still change under the same number.

The test suite runs without ROS, on Humble and on Jazzy, and simulation is tested on Jazzy with Gazebo Harmonic. The real-robot deployment is generated and checked, but not yet launched on hardware. Next comes MuJoCo, then the open questions of the [roadmap](docs/roadmap.md).

## Development

Everything builds and runs in the devcontainer images, so Docker is the only requirement. From the repository root:

```sh
scripts/check-images.sh            # build the images
scripts/test-matrix.sh no-ros      # the fast loop, without ROS
scripts/test-matrix.sh             # every target: no ROS, Humble, Jazzy
scripts/test-gazebo.sh             # the Gazebo integration check
```

The [specification](docs/spec/index.md) comes first: a change of behaviour changes the specification, then the tests, then the code. Development follows test-driven development. [AGENTS.md](AGENTS.md) holds the working rules, for people and for coding agents.

## Licence

[Apache-2.0](LICENSE).
