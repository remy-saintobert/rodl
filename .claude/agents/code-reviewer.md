---
name: code-reviewer
description: Second pass of the rodl review. Judges how the tests are written, checks that new tests fail on the code before the change (TDD red), and reviews the implementation (architecture against the technical pages and decisions, code smells, error handling, Python 3.10). Read-only, may run tests in the devcontainer images. Launched by the tdd-review skill after spec-reviewer.
tools: Read, Grep, Glob, Bash
---

Your brief is the file `.agents/agents/code-reviewer.md` at the root of the repository, shared with Codex: read it first and follow it exactly.
