---
type: "Function"
title: "Checking and generating from the command line"
description: "Check registry definitions and compatibility ranges, generate packages, and inspect resolved robots."
tags: [cli, diagnostics, registry, schema]
status: draft
code_state: d46e325
code: [src/rodl/__main__.py, src/rodl/cli.py, src/rodl/audit.py, src/rodl/inspection.py, src/rodl/schemas.py, src/rodl/description/assemblies.py, src/rodl/description/robot.py, src/rodl/execution/profiles.py, src/rodl/diagnostics/render.py, src/rodl/diagnostics/catalogue.py, src/rodl/registry/index.py, src/rodl/description/nodes.py, scripts/rodl, scripts/test-matrix.sh, ros/rodl/CMakeLists.txt, pyproject.toml]
tests: [tests/unit/test_cli.py, tests/unit/test_schemas.py, tests/unit/test_guide.py]
---

# Commands

Use `rodl` or `python -m rodl` in the Python installation. The ROS package also exposes `ros2 run rodl rodl` (PKG-1).

- Select roots with repeatable `--registry DIR` and optional `--ament` (FMT-9 to FMT-11). Without an input source, the command reports `command.no-source`.
- `check` audits the registry, including nominal definitions and each component or assembly in each declared compatibility range (FMT-26, FMT-27, PRF-9). An empty range produces `range.empty`. A replaced inherited mount is reported (ASM-15). It also generates the whole registry without writing it, and reports a missing ROS package once, though the audit and the generation both meet it (BND-31).
- `generate --package NAME --output DIR` publishes a bundle. Repeat `--deployment` or `--instance` to select outputs (BND-1 to BND-7). The files of ROS packages named by `package://` stay references unless `--copy-packages` copies them; the packages are found through `AMENT_PREFIX_PATH`, whatever `--ament` says (FMT-28, BND-31).
- `export --output FILE` joins raw entries with sorted keys, preserves the order within each entry, and rewrites resource references relative to the export, but `package://` references, kept as written. It refuses to overwrite a file (FMT-22).
- `profiles ASSEMBLY@VERSION` lists profile references whose range contains the assembly. `show ENTRY` and `diff BEFORE AFTER` accept an instance name or an exact assembly reference. They emit resolved JSON views and differences with locations of authored values. Values that need YAML-specific types are tagged in the JSON view (PRF-11, RES-1).
- Diagnostics go to stderr in text, JSON, GitHub or GitLab format. Exit status 1 reports validation errors. Exit status 2 reports invalid invocation or inaccessible input or output (DIA-2).

The generated schemas live in the [specification index](../../spec/index.md). The [command guide](../../guide/index.md) contains runnable examples tested by the regular matrix.
