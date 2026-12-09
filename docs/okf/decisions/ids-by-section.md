---
type: "Decision"
title: "A section of the spec is numbered whole"
description: "The first development that delivers part of a section numbers that section whole; function pages cite the IDs delivered."
tags: [decision, documentation, spec]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-01T12:00:00Z }
---

# Decision

User, 2026-12-01, settling a finding of a review.

- The first development that delivers part of a section of the spec numbers that section whole, at its form step, in the text ([spec index](../../spec/index.md)).
- Function pages cite the IDs delivered; a roadmap entry cites the IDs it will deliver.
- An ID is never reused nor changed in meaning.

# Why

- A section is read whole: its rules lean on one another, and numbering half of it leaves rules that a later development would have to slot in between.
- A development cites rules it does not deliver yet (reading a registry leaves the checks of a range to the execution): they need their IDs before they are delivered.

# Replaces

The point of [the spec is a place of its own, normative](spec-normative.md) saying a rule gets its ID when the development that delivers it starts. Section 2 of the source format was numbered whole, FMT-1 to FMT-27.
