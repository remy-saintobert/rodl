# Devcontainers and editor support

## Devcontainers

The fastest way to try RODL is a devcontainer: everything is installed, from ROS to Gazebo and the robot descriptions. Open the repository in VS Code, run **Dev Containers: Reopen in Container** and pick a configuration:

| Devcontainer | Contains | Use it to |
| --- | --- | --- |
| `no-ros` | Python 3.10 and uv | write descriptions, check and generate them |
| `humble` | ROS 2 Humble | build and test on Humble |
| `jazzy` | ROS 2 Jazzy | build and test on Jazzy |
| `gazebo`, `gazebo-gpu`, `gazebo-nvidia` | Jazzy, Gazebo Harmonic, the `ros2_control` controllers, and the UR, Robotiq and RealSense descriptions | run the [tutorial](tutorial.md) and simulate a cell |

The three Gazebo devcontainers share one image and differ only in how Gazebo renders: `gazebo` in software, which works everywhere; `gazebo-gpu` on an Intel or AMD GPU, through Mesa; `gazebo-nvidia` on an NVIDIA GPU, once the NVIDIA driver and `nvidia-container-toolkit` are installed on the host ([devcontainers](../okf/procedures/devcontainers.md)).

The Gazebo image installs only standard Jazzy apt packages: a ROS machine with the same packages behaves the same. Every image comes from one Dockerfile: the Gazebo one is the Jazzy image built with the option `SIMULATOR=gazebo`. Without VS Code, `scripts/check-images.sh` builds the `no-ros`, Humble and Jazzy images, `scripts/check-images.sh gazebo` the Gazebo one, and `scripts/test-gazebo.sh` builds it and checks a simulated bundle. To open a shell in one, run `docker run --rm -it -v "$PWD":/ws -w /ws rodl-dev:gazebo bash`.

## Editor support

JSON schemas describe the source files and the generated `drivers.yaml`. With the VS Code [YAML extension](https://marketplace.visualstudio.com/items?itemName=redhat.vscode-yaml), add this to your settings to get completion and validation as you type:

```json
"yaml.schemas": {
  "docs/spec/source.schema.json": "*.rodl.yaml"
}
```

The schemas check the structure of a file. `rodl check` also checks references, values and version compatibility across the whole registry.
