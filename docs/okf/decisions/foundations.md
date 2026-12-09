---
type: "Decision"
title: "Foundations of the tool"
description: "The name, the core without ROS, the ROS distributions, the licence, the ROS packaging, the YAML library, the data model and how errors reach the caller."
tags: [decision, packaging, api]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Decision

User, 2026-11-26. The format decisions are in the spec; these are the decisions of the tool.

- **The name.** The format and its tool are RODL, the *Robot Overlay Description Language*: overlays, layers that override or complete values by path, are its central mechanism. One name serves the format, the command, the Python package and module, and the ROS package (`rodl`). Files are `*.rodl.yaml`, so editors keep YAML and associate the JSON Schema by this pattern.
- **A core without ROS.** The Python package installs and runs without ROS and never imports a ROS module (NFR-1); what needs ROS lives in separate ROS packages of the same repository (PKG-2). Package resolution reads `AMENT_PREFIX_PATH` directly, without `ament_index_python`, which is not on PyPI (PKG-6).
- **Humble and Jazzy.** RODL supports ROS 2 Humble (Ubuntu 22.04, Python 3.10) and Jazzy (Ubuntu 24.04, Python 3.12); without ROS, Python 3.10 and later (NFR-2). Dependency bounds accept the versions both Ubuntu releases ship (PKG-4).
- **Apache-2.0** (NFR-4).
- **One ROS package built by `ament_cmake_python`**, as `xacro` is. `pyproject.toml` stays the only description of the Python package (PKG-1). `CMakeLists.txt` installs the `rodl` script itself, since `ament_cmake_python` installs none.
- **ruamel.yaml** reads and writes YAML (lower bound 0.17.16): a dependency of `pyproject.toml` and an `exec_depend` of `package.xml` (rosdep key `python3-ruamel.yaml`).
- **Dataclasses, not pydantic**, with RODL's own checks; optional fields are passed by keyword.
- **Results carry diagnostics.** A public call returns a result whose `diagnostics` hold the user's errors and warnings; `raise_for_errors()` raises them for callers who prefer exceptions. Exceptions are for bugs only; inside a stage, [values](values-building-block.md) raise errors that their callers place.
- **Readable diagnostic codes**: a domain, a dot and a kebab-case name (`registry.defined-twice`), from one catalogue module, the only source of codes (DIA-4). The [reference page](../reference/diagnostic-codes.md) is generated from it.

# Why

- "Overlay" says what the format does; "Language" places it beside URDF, SDF and MJCF, as a description rather than one more tool. `rodl` was free on PyPI and in rosdistro when checked, on 2026-11-23.
- Offline generation and CI must work with a plain `uv` install; on a robot the same code runs inside ROS, and only package resolution needs a sourced environment.
- Humble and Jazzy are the two current LTS distributions; Python 3.10 is the oldest of their Pythons.
- Apache-2.0 is the licence of the ROS 2 core, with an explicit patent grant.
- `ament_cmake_python` lets one repository install with `uv` or `pip` and with colcon, without describing the Python package twice.
- Diagnostics need the line and column of every value: `ruamel.yaml` gives them on the loaded data itself. It is in apt (0.17.16 on Ubuntu 22.04, 0.17.21 on 24.04) and its round-trip API behaves the same up to 0.19.
- Ubuntu 22.04 ships pydantic 1 and PyPI pydantic 2: one dependency could not satisfy both installations. Own checks give diagnostics with their locations, which a generic validator does not.
- Several errors and warnings come together and must reach the command line, the launcher and an agent the same way.
- A person or an agent understands a readable code without looking it up; one catalogue keeps a code's meaning stable, and a code is never reused.
