# One image per target, selected with BASE_IMAGE (see DEV-1, DEV-2):
#   python:3.10-slim            no ROS
#   ros:humble-ros-core-jammy   ROS 2 Humble, Python 3.10
#   ros:jazzy-ros-core-noble    ROS 2 Jazzy, Python 3.12
# The ROS bases are the smallest official variants (ros-core).
# SIMULATOR=gazebo, on the Jazzy base only, adds Gazebo Harmonic and the standard
# ROS packages the examples use (DEV-3): ros2_control controllers, and the UR,
# Robotiq and RealSense descriptions for their meshes.
ARG BASE_IMAGE=python:3.10-slim

FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

FROM ${BASE_IMAGE}

ARG USERNAME=dev
ARG USER_UID=1000
ARG USER_GID=1000
ARG SIMULATOR=

ENV DEBIAN_FRONTEND=noninteractive

# ROS_DISTRO is set by the ROS base images and empty otherwise.
# In ROS images, xacro, ruamel.yaml and colcon come from the apt repositories,
# as they would on a robot; ament_index_python is already part of ros-core.
# check_urdf (liburdfdom-tools) checks the generated URDF in integration tests;
# python3-jsonschema validates the examples against the JSON Schemas of the format in the tests.
# A C/C++ compiler and rosdep build other ROS packages, such as those in
# .vendor/: rosdep installs their dependencies in the container.
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates git sudo \
    && if [ -n "${ROS_DISTRO:-}" ]; then \
         apt-get install -y --no-install-recommends \
           "ros-${ROS_DISTRO}-xacro" python3-ruamel.yaml python3-colcon-common-extensions make liburdfdom-tools python3-jsonschema \
           build-essential python3-rosdep \
         && rosdep init; \
       fi \
    && if [ "${ROS_DISTRO:-}" = jazzy ]; then \
         apt-get install -y --no-install-recommends ros-jazzy-sdformat-vendor; \
       fi \
    && if [ "${SIMULATOR}" = gazebo ]; then \
         [ "${ROS_DISTRO:-}" = jazzy ] || { echo "SIMULATOR=gazebo needs the Jazzy base"; exit 1; }; \
         apt-get install -y --no-install-recommends \
           python3-numpy libegl-mesa0 mesa-vulkan-drivers \
           ros-jazzy-gz-ros2-control ros-jazzy-ros-gz-sim ros-jazzy-ros-gz-bridge \
           ros-jazzy-robot-state-publisher ros-jazzy-ros2controlcli \
           ros-jazzy-joint-state-broadcaster ros-jazzy-joint-trajectory-controller \
           ros-jazzy-diff-drive-controller ros-jazzy-gripper-controllers \
           ros-jazzy-parallel-gripper-controller \
           ros-jazzy-ur-description ros-jazzy-robotiq-description ros-jazzy-realsense2-description; \
       elif [ -n "${SIMULATOR}" ]; then \
         echo "unknown SIMULATOR '${SIMULATOR}'"; exit 1; \
       fi \
    && rm -rf /var/lib/apt/lists/*

# Ubuntu 24.04 images ship a "ubuntu" user with UID 1000: replace it.
RUN if id -u ubuntu >/dev/null 2>&1; then userdel -r ubuntu 2>/dev/null || userdel ubuntu; fi \
    && groupadd --gid "${USER_GID}" "${USERNAME}" \
    && useradd --uid "${USER_UID}" --gid "${USER_GID}" -m -s /bin/bash "${USERNAME}" \
    && echo "${USERNAME} ALL=(root) NOPASSWD:ALL" > "/etc/sudoers.d/${USERNAME}" \
    && chmod 0440 "/etc/sudoers.d/${USERNAME}"

COPY --from=uv /uv /uvx /usr/local/bin/

# The venv lives outside the workspace so that each container, and the host,
# keeps its own. uv must use the container's Python, never download one.
ENV UV_PROJECT_ENVIRONMENT=/home/${USERNAME}/.venv \
    UV_PYTHON_DOWNLOADS=never \
    UV_LINK_MODE=copy

USER ${USERNAME}

# In ROS images the venv sees the system packages (xacro, ament_index_python,
# rclpy), as the generation at launch time will.
RUN if [ -n "${ROS_DISTRO:-}" ]; then \
      uv venv --system-site-packages --python /usr/bin/python3 "${UV_PROJECT_ENVIRONMENT}" \
      && rosdep update \
      && echo "source /opt/ros/${ROS_DISTRO}/setup.bash" >> ~/.bashrc; \
      if [ "${SIMULATOR}" = gazebo ]; then \
        echo 'export PATH="$PATH:/opt/ros/jazzy/opt/gz_tools_vendor/bin"' >> ~/.bashrc; \
      fi; \
    else \
      uv venv "${UV_PROJECT_ENVIRONMENT}"; \
    fi \
    && echo "source ${UV_PROJECT_ENVIRONMENT}/bin/activate" >> ~/.bashrc
