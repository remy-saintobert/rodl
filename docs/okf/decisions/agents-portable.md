---
type: "Decision"
title: "Rules written once, for every coding agent"
description: "AGENTS.md holds the working rules, .agents/ the skills and subagents; .claude/ and .codex/ only point at them, and the work folder is the whole state of a development."
tags: [decision, practices, agents]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T16:00:00Z }
---

# Decision

User, 2026-12-02: the repository is worked on with Claude Code and with Codex, and a development may move from one to the other.

- **`AGENTS.md`** holds the working rules (TDD, planning, documentation, build, agreements); Codex reads it, and `CLAUDE.md` holds only `@AGENTS.md`, which Claude Code imports.
- **Skills** live in `.agents/skills/<name>/SKILL.md`, where Codex looks; `.claude/skills` is a link to that folder.
- **Subagents** are written once in `.agents/agents/<name>.md`; `.claude/agents/<name>.md` (front matter, tools) and `.codex/agents/<name>.toml` (`developer_instructions`) are thin wrappers that send to it.
- **No rule in an agent's memory.** The autonomy of a roadmap stage is a rule of `AGENTS.md`; the work folder and its resume point are the whole state of a development.
- `tests/unit/test_agents.py` checks the wrappers, the link and the import.

# Why

- One source of each rule: two copies drift, and the tool that reads the stale one does otherwise.
- Codex reads `AGENTS.md` and `.agents/skills`, not `CLAUDE.md` nor `.claude/`; Claude Code imports a file and follows a link. The subagent formats differ (Markdown, TOML), not what the subagents do.
- A memory stays with one tool and one machine; Codex's own documentation puts required rules in `AGENTS.md`.

# Limits

- A Codex subagent cannot narrow its tools: it takes the sandbox of its parent, so a reviewer is read-only by its brief alone.
- Codex reads `.codex/` only in a project marked trusted.
