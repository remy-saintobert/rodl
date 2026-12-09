---
type: "Constraint"
title: "Constraints"
description: "Non-functional, packaging and development environment constraints."
tags: [constraints, packaging, devcontainer]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

Constraints that hold for every stage. Priorities: **Must**, **Should**, **Could**. IDs are stable and cited in the code. A launcher for the platform is the separate ROS package of PKG-2.

# Non-functional

| ID | Requirement | Priority |
| :--- | :--- | :--- |
| NFR-1 | The library installs and runs without ROS. Only package resolution needs a sourced ROS environment. | Must |
| NFR-2 | Supports ROS 2 Humble (Ubuntu 22.04, Python 3.10) and Jazzy (Ubuntu 24.04, Python 3.12); without ROS, Python 3.10 and later. | Must |
| NFR-3 | Few runtime dependencies, each justified. | Should |
| NFR-4 | Apache-2.0 licence. | Must |
| NFR-5 | Each stage ships with documentation and a runnable example. | Must |

# Diagnostics

Rules of the tool, not of the format.

| ID | Requirement | Priority |
| :--- | :--- | :--- |
| DIA-1 | A diagnostic has a severity, a code, a message, a location, the other locations of the same problem (`also`), notes, a fix, and what it concerns (the whole reading, or entries). | Must |
| DIA-2 | Text for a person in the style of compilers (code, location, the source line, `also` locations, notes, `help:`); JSON for tools and agents, `{"format": 1, "diagnostics": [...]}`, absolute paths, `null` for absent fields. | Must |
| DIA-3 | Nothing is lost silently: what the generator does not use is reported. From M3. | Must |
| DIA-4 | Every code is in one catalogue, with one severity, and keeps its meaning; emitting a code outside it is a bug. | Must |

# Packaging and dependencies

| ID | Requirement | Priority |
| :--- | :--- | :--- |
| PKG-1 | The same repository installs in two ways: as a standard Python package (`pyproject.toml`, installable with `uv` or `pip`, no ROS needed), and as a ROS 2 package built by colcon (`ros/rodl/package.xml`, beside the launcher's `ros/rodl_launch/`), visible in a ROS workspace and through the ament index. | Must |
| PKG-2 | The core library never imports a ROS module. ROS-specific code (the launcher) lives in a separate ROS package in the same repository, which depends on the core. | Must |
| PKG-3 | Every required runtime dependency is available both on PyPI and as a rosdep key that resolves to a system package (apt) on the supported Ubuntu releases. The same dependency is declared in `pyproject.toml` and `package.xml`. | Must |
| PKG-4 | Version bounds accept the versions shipped by the supported Ubuntu releases, not only the latest PyPI releases. | Must |
| PKG-5 | A dependency available only through pip is optional: an extra in `pyproject.toml`, with the feature that needs it reporting a clear error when it is missing. | Must |
| PKG-6 | Package resolution reads `AMENT_PREFIX_PATH` directly, without depending on `ament_index_python`, which is not on PyPI. | Must |
| PKG-7 | CI tests both installations: `uv` without ROS, and colcon in a ROS 2 container for each supported distribution. | Should |
| PKG-8 | Published on PyPI and, later, released into the ROS distributions through bloom. | Could |

# Development environment

| ID | Requirement | Priority |
| :--- | :--- | :--- |
| DEV-1 | Development and tests run in containers, one devcontainer per target: no ROS, and each supported ROS 2 distribution. | Must |
| DEV-2 | All targets are built from one parameterised Dockerfile, not one Dockerfile per target. | Should |
| DEV-3 | Optional features (simulators, mesh processing) are build options or optional dependency groups, not separate targets. | Should |
| DEV-4 | CI builds and tests with the same images as the devcontainers. | Must |
| DEV-5 | One command runs the full test matrix locally. | Should |
