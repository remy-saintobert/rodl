---
type: "Procedure"
title: "Devcontainers and test matrix"
description: "Open a devcontainer per target, check the images, run the tests in every target."
tags: [procedure, devcontainer, tests]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
code: [.devcontainer/Dockerfile, .devcontainer/no-ros/devcontainer.json, .devcontainer/humble/devcontainer.json, .devcontainer/jazzy/devcontainer.json, .devcontainer/gazebo/devcontainer.json, .devcontainer/gazebo-gpu/devcontainer.json, .devcontainer/gazebo-nvidia/devcontainer.json, .devcontainer/gazebo/x11-cookie.sh, scripts/check-images.sh, scripts/test-matrix.sh, scripts/test-gazebo.sh, .github/workflows/tests.yml]
---

# Targets

One Dockerfile, three images (DEV-1, DEV-2): `rodl-dev:no-ros` (`python:3.10-slim`), `rodl-dev:humble` (`ros:humble-ros-core-jammy`), `rodl-dev:jazzy` (`ros:jazzy-ros-core-noble`). Each has a devcontainer in `.devcontainer/<target>/`. The venv is outside the workspace; in ROS images it sees the system packages. The images run as the user `dev` (uid 1000), not root: a test of a permission refused runs there, skipped only where the tests run as root. The Jazzy image provides the `sdformat14` Python bindings through `ros-jazzy-sdformat-vendor`; no-ROS and Humble cover generation when the binding is unavailable.

A fourth image, `rodl-dev:gazebo`, is the Jazzy image built with `SIMULATOR=gazebo` (DEV-3): the same Dockerfile adds Gazebo Harmonic and puts the `gz` tools on `PATH`. It has three devcontainers, which differ only in how Gazebo renders, and `scripts/check-images.sh gazebo` builds it, on request only; it is not a target of the test matrix. It preinstalls the standard Jazzy packages that the examples use: `ros_gz`, `gz_ros2_control`, the controllers, and the `ur_description`, `robotiq_description` and `realsense2_description` packages for the UR5e meshes. Nothing in it is specific to RODL, so a ROS installation with the same apt packages behaves the same. Its devcontainer shares the X11 display of the host, for the Gazebo window (`gui:=true`): before the container starts, `x11-cookie.sh` copies the cookie of the host display to `~/.cache/rodl/x11.xauth` as a cookie for any host name, and the container mounts it with the X11 socket. No `xhost` is needed; on a host without a display the cookie is empty and Gazebo runs headless.

| Devcontainer | Renders with | Needs on the host |
|---|---|---|
| `.devcontainer/gazebo/` (no GPU) | Mesa in software (llvmpipe): slower, works everywhere | nothing |
| `.devcontainer/gazebo-gpu/` (GPU Mesa) | the Intel or AMD GPU, through Mesa | `/dev/dri`, and the host user with uid 1000 |
| `.devcontainer/gazebo-nvidia/` (GPU NVIDIA) | the NVIDIA GPU, with the proprietary driver | the NVIDIA driver and `nvidia-container-toolkit`, its runtime registered in Docker (`nvidia-ctk runtime configure`) |

Without a GPU, Mesa prints `Failed to query drm device` and `failed to load driver`: warnings only. The GPU Mesa devcontainer bind-mounts `/dev/dri` and allows its devices (`--device-cgroup-rule=c 226:* rmw`) rather than passing them with `--device`: Docker recreates passed devices without the host's ACLs, and `dev` has neither the host's `video` nor `render` group, so EGL is refused access. The bind mount keeps the ACLs that the host session gives its user, uid 1000 like `dev`. Mesa cannot drive an NVIDIA GPU with the proprietary driver; a second GPU of that kind only adds an EGL warning. The NVIDIA devcontainer passes `--gpus=all` and selects NVIDIA for GLX and EGL (`__NV_PRIME_RENDER_OFFLOAD`, `__GLX_VENDOR_LIBRARY_NAME`, `__EGL_VENDOR_LIBRARY_FILENAMES`), which a laptop with two GPUs needs.

# Check the images

```sh
scripts/check-images.sh            # builds and smoke-tests the three test images; or: scripts/check-images.sh no-ros (or gazebo)
```

# Run the tests

```sh
scripts/test-matrix.sh no-ros      # uv sync, then pytest
scripts/test-matrix.sh             # every target: uv without ROS, colcon build and test on Humble and Jazzy (DEV-5, PKG-7)
```

The ROS targets build out of the source tree, mounted read only, and check the UR5e cell against the installed standard descriptions with `--ament` (FMT-9). Run `scripts/test-gazebo.sh` to build the Jazzy simulator image and exercise an installed bundle ([launcher](../functions/launching-a-deployment.md)).

GitHub Actions runs the same matrix on each push to `main` and each pull request (`.github/workflows/tests.yml`, DEV-4, PKG-7): one job per target builds its image with `scripts/check-images.sh` and runs `scripts/test-matrix.sh`. The Gazebo checks do not run there.
