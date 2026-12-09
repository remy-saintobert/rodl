---
type: "Decision"
title: "The spec is a place of its own, normative"
description: "docs/spec holds the format and the bundle as they must be, with requirement IDs; the OKF bundle says what is delivered and links to the rules."
tags: [decision, documentation, spec]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Decision

User, 2026-11-26. `docs/spec/` is a fifth place of documentation, beside `docs/okf/`, the guide, the roadmap and the work folders ([conventions](../conventions.md)).

- It holds the source format, the bundle contract and the MuJoCo proposal, as they must be.
- Its rules get requirement IDs when the first stage delivering part of their section starts, the section whole ([numbered whole](ids-by-section.md), replacing "when the stage that delivers them starts"); the roadmap stages cite them, function pages say what is delivered and link to the rules.
- It changes before the code, with the user; a change found while implementing stops the step until the spec is changed.

# Why

- The spec is written before the code and for other implementers too: it must stay whole and readable, not split across function pages as they are delivered.
- The OKF bundle keeps its role, what is true of the code, without pages for what does not exist yet.
