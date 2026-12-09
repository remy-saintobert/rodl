---
type: "Decision"
title: "A section of the spec is numbered whole"
description: "The first stage that delivers part of a section numbers that section whole; the roadmap says which stage delivers each ID."
tags: [decision, documentation, spec]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-01T12:00:00Z }
---

# Decision

User, 2026-12-01, settling a finding of the review of M1.

- The first stage that delivers part of a section of the spec numbers that section whole, at its form step, in the text ([spec index](../../spec/index.md)).
- The roadmap says which stage delivers each ID ("FMT by stage").
- An ID is never reused nor changed in meaning.

# Why

- A section is read whole: its rules lean on one another, and numbering half of it leaves rules that a later stage would have to slot in between.
- A stage cites rules it does not deliver yet (M1 leaves the checks of a range to M4): they need their IDs before their stage.

# Replaces

The point of [the spec is a place of its own, normative](spec-normative.md) saying a rule gets its ID when the stage that delivers it starts. M1 numbered section 2 of the source format whole, FMT-1 to FMT-27.
