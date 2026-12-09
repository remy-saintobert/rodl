---
type: "Function"
title: "Reading a registry"
description: "The *.rodl.yaml below folders given and below the ROS packages registering rodl, read as strict YAML into raw entries by section and key, with located diagnostics that say what they concern."
tags: [registry, diagnostics, yaml, ros]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-01T12:00:00Z }
code_state: d46e325
code:
  - src/rodl/registry/__init__.py
  - src/rodl/registry/index.py
  - src/rodl/registry/documents.py
  - src/rodl/versions.py
  - src/rodl/packages.py
  - src/rodl/diagnostics/__init__.py
  - src/rodl/diagnostics/model.py
  - src/rodl/diagnostics/catalogue.py
  - src/rodl/diagnostics/render.py
  - src/rodl/diagnostics/errors.py
tests:
  - tests/unit/test_registry_index.py
  - tests/unit/test_registry_packages.py
  - tests/unit/test_registry_documents.py
  - tests/unit/test_versions.py
  - tests/unit/test_packages.py
  - tests/unit/test_diagnostics_model.py
  - tests/unit/test_diagnostics_render.py
  - tests/unit/test_diagnostics_errors.py
  - tests/unit/test_diagnostic_codes_doc.py
---

For a library caller and the [commands](using-the-commands.md): read a registry where its files are and get its entries as written, or the diagnostics that say what is wrong and where. The contents of entries are not checked here: the [description](describing-a-robot.md) and the [execution](executing-a-deployment.md) check them.

# What it does

Rules of [the source format, section 2](../../spec/1-source-format.md); decisions: [roots](../decisions/registry-roots.md), [reading roots](../decisions/reading-roots.md), [core schema](../decisions/core-schema.md), [diagnostics](../decisions/diagnostics.md).

- **Files** (FMT-1, FMT-4, FMT-8): every `*.rodl.yaml` below the roots, read in place; hidden names skipped below a root (a hidden root is read); a link to a file followed and located where found, a link to a folder not followed.
- **Roots** (FMT-9, FMT-10): the folders given, then the `share/<package>` folders of the packages registering the ament resource `rodl`, a package read in the first prefix whose `packages` index has it. The order of roots only decides which definition of an entry defined twice is kept and named first.
- **YAML** (FMT-2, FMT-3): strict YAML 1.2, core schema exactly (a date or `1_000` is a text); duplicate keys, several documents, a text not UTF-8 are `yaml.invalid`; anchors, aliases and tags `yaml.unsupported`. A bare `${...}` in a flow map or list gets the fix to quote it ([computing values](computing-values.md)). A plain text with a `:` in a flow map or list (`{file: package://vendor/arm.stl}`, `class: gz::sim::Plugin` inside braces) is the warning `yaml.unquoted-colon` (FMT-29), whose fix quotes it in single quotes: the file is read, but the `ruamel.yaml` 0.17 of Ubuntu 22.04 and 24.04 refuses it in safe mode.
- **Top of a file** (FMT-6, FMT-7, FMT-15), checked in this order: a map, else `file.not-a-map`; `schema: 1` (the integer), else `file.unsupported-schema` and nothing more of the file; fields `schema` and the six sections, else `file.unknown-field` with a close name; each section a map, else `file.invalid-section`. Every section is optional.
- **Keys** (FMT-17, FMT-18, FMT-20): `components`, `assemblies`, `drivers`, `profiles` keyed by `name@MAJOR.MINOR.PATCH`; `instances`, `deployments` by a name; else `registry.invalid-key`, quoting a key that is not a text as written (`1.10`, `0x1F`; `null` for a null). Each section has its own names.
- **Union** (FMT-12 to FMT-14): entries indexed by section and key, however split across files; an entry defined more than once is one `registry.defined-twice` at the first place found, `also` the others, even identical. When two paths are one file (nested roots, a link into its own root) a note says so.
- **Errors of the whole reading** (FMT-11): a root missing or not a folder, or a package registering `rodl` without its folder (`registry.root-not-found`); a file or folder that cannot be read, a folder of the ament index included (`file.unreadable`); every error of a file. They concern no entry, so they block every request.
- **No ROS** (FMT-9): an index without prefix gives the warning `registry.no-ros-environment`; the folders are read.
- **Scope** (FMT-26): `errors(entries)` gives the errors of the whole reading and those of the entries asked (generation); `errors()` all (`check`). Warnings are never errors.
- **Diagnostics** ([DIA-1, DIA-2, DIA-4](../constraints.md#diagnostics)): every code in the [catalogue](../reference/diagnostic-codes.md); text for a person, JSON for tools.
- **Ranges** (FMT-24): `Range.parse` and `fits` read `^` and `~` as npm does; the [execution](executing-a-deployment.md) and `check` apply them.

Pinned by tests, not by a rule: `PackageIndex.find` and `resolve` (`package.no-environment`, `package.not-found`), for what reads `package://` URIs (FMT-28); `display_path` (a path under `<prefix>/share/<package>`, for an ament prefix read, shown from the package); `${...}` read as a text; the order of `Version`.

# How to use it

```python
from rodl.packages import PackageIndex
from rodl.registry import read
from rodl.diagnostics import Entry, render_text, render_json

registry = read(["robots"], packages=PackageIndex.from_environment())  # or read(["robots"]): no package
arm = registry.entries["components"]["arm@1.0.0"]      # RawEntry: section, key, data, source, location
asked = [Entry("instances", "cell")]
if not registry.ok(asked):
    print("\n".join(render_text(d, registry.prefixes) for d in registry.errors(asked)))
registry.raise_for_errors(asked)                       # DiagnosticsError, for callers who prefer exceptions
print(render_json(registry.diagnostics))
```

# Limits

- The contents of entries are not checked, nor what an entry references.
- `read` reads the ament index only when given one; the commands give it with `--ament`.
- A permission refused is tested only when the tests do not run as root.
