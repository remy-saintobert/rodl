---
type: "Decision"
title: "Implemented from its spec"
description: "RODL is implemented from its spec, test first, with the practices of this repository."
tags: [decision, project, migration]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Decision

User, 2026-11-26.

- RODL is implemented in this repository, package and command `rodl`, from its spec (`docs/spec/`).
- Every behaviour comes with its tests, written first against the spec. The throwaway generator that tried the spec is not production code: its checks became tests.
- The practices: OKF bundle, work folders, TDD, two-pass review, devcontainers and test matrix, Humble and Jazzy.

# Why

- The format was specified whole (components, assemblies, instances; drivers, profiles, deployments; one syntax `${...}`), and no user needs compatibility with an earlier format.
- The spec was tried end to end by a throwaway generator and a launcher on two robots, a mobile base and two robots in one world: the base is solid enough to build on.
- Starting clean keeps the code small and the documentation true from the first commit.
