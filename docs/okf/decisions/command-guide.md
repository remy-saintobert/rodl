---
type: "Decision"
title: "Command-line sources and formats"
description: "Read ament only on request, keep data and diagnostics separate, and derive editor schemas from field tables."
tags: [cli, schema, diagnostics]
status: draft
---

# Decision

Approved in the joint review on 2026-12-04.

Require at least one source option. Read repeatable registry roots in argument order, followed by any ament roots explicitly enabled with `--ament`. The ROS environment can otherwise change the contents of a registry unexpectedly. Use separate stdout and diagnostic streams. Use statuses 0 for success, 1 for invalid content and 2 for invocation and I/O errors.

Keep resolved model inspection as JSON tool output, with source locations. Keep the editor schema focused on document structure and use the actual generator and resolvers for semantic checks. The command guide exercises the shipped example registry.

The `check` command audits unused definitions and all versions in declared ranges. The `generate` command supports separate selections of instances and deployments. The `export` command preserves source values and rewrites resource paths relative to its output. The `profiles`, `show` and `diff` commands provide profile candidates and source-located resolved views.
