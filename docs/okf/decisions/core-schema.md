---
type: "Decision"
title: "YAML is read as the core schema exactly"
description: "rodl resolves plain scalars with a resolver of its own, the four tags of the YAML 1.2 core schema, because ruamel also resolves dates, 1_000 and 0b101."
tags: [decision, yaml]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-27T12:00:00Z }
---

# Decision

User, 2026-11-27 (M1, FMT-2).

- A plain scalar is null, a boolean, an integer or a float only as the YAML 1.2.2 core schema writes them (section 10.3.2); everything else is a text: `2026-11-26`, `1_000`, `0b101`.
- rodl gives ruamel a resolver of its own. It must accept ruamel's `version` and `loader` arguments and give `processing_version`.

# Why

- ruamel resolves dates, `1_000` and `0b101` on the three versions checked (0.17.16 Humble, 0.17.21 Jazzy, 0.19.1 PyPI): a file would read differently from what the spec says, and from other YAML 1.2 readers.
- Another implementation of RODL must read the same values: the core schema is the one rule both can follow.
