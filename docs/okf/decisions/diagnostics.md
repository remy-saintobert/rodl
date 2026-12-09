---
type: "Decision"
title: "Diagnostics are located, catalogued and scoped"
description: "A small diagnostic model, with the other locations of a problem and what each diagnostic concerns, so generation takes only the errors of what it generates."
tags: [decision, diagnostics]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-01T12:00:00Z }
---

# Decision

User, 2026-11-26.

- A diagnostic holds: severity, a code of the one catalogue (readable names, `registry.defined-twice`), message, location (file, line, column), notes, fix. No macro calls, no XML element or attribute.
- `also`: the other locations of the same problem, each with a short label (`also defined here`), rendered as more `-->` lines in text and in JSON.
- Rendered as text for a person, JSON for tools, and GitHub annotations or a GitLab Code Quality report for CI ([the commands](../functions/using-the-commands.md)).
- A file is shown from its package (`ur_description/arm.rodl.yaml`) only when it is below the `share/<package>` of an ament prefix read; else relative to the working folder when below it, else absolute. The rendering is given the prefixes (`Registry.prefixes`). User, 2026-12-01.
- Each diagnostic says what it concerns: the whole reading (no entries: an unreadable file, a missing root) or entries (section and key). `Registry.errors(entries)` gives the errors of the whole reading and those of the entries asked (FMT-26): generation takes those, `check` all.

# Why

- Codes and locations are what a person and an agent need to fix a source.
- An entry defined in two files is one problem: one diagnostic with both places, not two that look unrelated.
- A folder named `share` outside the prefixes is not a package: shortening it would hide where the file is.
- A broken entry should not block the generation of an instance that does not use it, but a broken file may hold any entry, so it blocks everything.
