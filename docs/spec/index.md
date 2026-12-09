---
type: "Reference"
title: "Specification"
description: "The RODL format and its bundle, as they must be: normative, changed with the user before the code."
tags: [spec, format, bundle]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Documents

| Document | Holds | State |
| :--- | :--- | :--- |
| [1-source-format.md](1-source-format.md) | The source format: files, registry, components, driver sets, references, Gazebo, assemblies, instances, overrides, profiles, deployments | draft 32 |
| [2-bundle-contract.md](2-bundle-contract.md) | What the generator writes and what a platform may expect of it | draft 22 |
| [3-mujoco.md](3-mujoco.md) | MuJoCo: a proposal, not in version 1 | proposal |

Before the implementation, the drafts were tried by a throwaway generator and launcher; what was run is in the sections "Tried" of the bundle contract. `[S]` marks what the user settled, `[P]` what is proposed.

# Requirement IDs

The first development that delivers part of a section (`docs/roadmap.md`) numbers that section whole, at its form step (a section is a § of a document: the bundle contract, one prefix, is numbered § by §, in its order), in the text, as `**FMT-3**`; the function pages of `docs/okf/` cite the IDs delivered. An ID is never reused nor changed in meaning.

| Prefix | Section |
| :--- | :--- |
| FMT | 1 §2 Files and registry |
| CMP | 1 §3 Component |
| DRV | 1 §4 Driver set |
| REF | 1 §5 References |
| GZ | 1 §6 Gazebo |
| ASM | 1 §7 Assembly |
| INS | 1 §8 Instance, §9 Overrides |
| PRF | 1 §10 Profile, §11 Deployment |
| RES | 1 §12 Reading a resolved robot |
| BND | 2 Bundle contract |

# Changing the spec

The spec changes before the code, with the user. A change found while implementing stops the step: the spec is changed and its draft number raised, then the step goes on. A rule that cannot be tested is rewritten until it can.

The [source JSON Schema](source.schema.json) describes RODL documents. The [deployment metadata JSON Schema](drivers.schema.json) describes the version 1 `drivers.yaml` contract. Regenerate both from the repository root with `python -m rodl.schemas`.
