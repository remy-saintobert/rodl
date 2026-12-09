---
type: "Convention"
title: "Conventions"
description: "Where each piece of information goes, fields, life cycle of pages."
tags: [okf]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-11-26T12:00:00Z }
---

# Scope

This bundle follows [OKF v0.2](https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md). It describes what is true of RODL: the behaviour of the code that exists, how it is built, and why. Five places, five roles:

| Place | Holds | Lifetime |
|---|---|---|
| `docs/spec/` | The format and the bundle as they must be, normative, with requirement IDs | permanent, changed with the user before the code |
| `docs/okf/` | What is true: delivered features, implementation, decisions, constraints | permanent, updated with the code |
| `docs/guide/` | The guide for users and agents: concepts, documents, recipes, on the examples (created with its first page) | permanent, updated with the format |
| `docs/roadmap.md` | What is still to build: stages, the spec sections and requirement IDs they deliver, open questions | until each feature is delivered |
| `docs/work/<name>/` | One development in progress: plan, journal, resume point, last review | deleted at merge |

A feature moves from the roadmap to a work folder when development starts, and into the bundle when it is merged. The spec says what must be true; a function page says what is delivered of it, cites the requirement IDs and links to the rules rather than repeating them. The work folders of completed developments stay in the Git history. The OKF log records the completed stages.

# Where a piece of information goes

| Folder | Question | Changes when | Type |
|---|---|---|---|
| `functions/` | What does RODL deliver, for whom? No code | the need changes | `Function` |
| `technical/` | How is it implemented? | the code changes | `Component` |
| `decisions/` | Why this choice? | the decision changes | `Decision` |
| `reference/` | Which value, which tool, which result? | the reference changes | `Reference` |
| `procedures/` | How to do it? | the tooling changes | `Procedure` |

A folder is created with its first page.

Pages at the root of the bundle describe the whole project: `overview.md` (`Overview`), `glossary.md` (`Glossary`), `constraints.md` (`Constraint`), `conventions.md` (`Convention`).

The OKF types `Component` and `Reference` are page types: a `Component` page describes a part of the implementation, not a robot component, and a `Reference` page is a table to look up, not a `name@version` reference ([glossary](glossary.md)).

A piece of information has one place; other pages link to it. To tell a function from a component: if the implementation changes without changing the expected behaviour, the function page does not move.

Requirement IDs stay stable: those of the spec (`FMT-3`, `BND-2`…, numbered as the [spec index](../spec/index.md) says) and those of the [constraints](constraints.md) (`PKG-3`, `DIA-1`). A delivered requirement is described in a function page that cites its ID.

# Frontmatter

- OKF: `type` (required), `title`, `description`, `tags`, `status`, `generated`, `verified`, `sources`.
- Project extensions: `code` and `tests` (paths from the repository root), `code_state` (commit at which the page was checked against the code).
- `code` and `tests` list every file of the function or component, new files included: a review reads them to find what the page must describe and which tests carry it.
- A page committed with its code can only name an earlier commit, so `code_state` alone does not say a page is stale: it is stale when `git diff <code_state>..HEAD -- <code> <tests>` changes a behaviour, option, code, name or module role the page does not describe.
- `status`: `draft` until a person has reviewed the page, then `stable`. A page generated from the code (`generated: { by: "process:…" }`) is `stable` without review and needs no `code_state`: a test checks it matches the code.
- `verified: { by: human:<id>, at: <date> }` is added only after a human review.
- `sources`: a removed document stays citable as `git:<commit>:<path>`, readable with `git show`.
- Every `.md` other than `index.md` and `log.md` has a frontmatter. `index.md` has none, except at the root for `okf_version`.

# Writing

- English. File names in lower case, hyphen-separated. A decision is named after its topic and says how it stands: edited in place when it changes, removed when it no longer holds.
- Short pages, structured with headings, lists and tables.
- Relative links (`../decisions/...`): OKF recommends root links, but they do not resolve on GitHub nor in editors.
- No history in a page: it describes the present state. History is in Git, reasons in `decisions/`.
- A known limitation stays in its page; a task to do goes to the roadmap or the work folder.

# Tests and traceability

- The docstring of a test module says what it covers and cites the requirement IDs (`"""An anchor in a source file is refused (FMT-2)."""`). A review follows these IDs from a function page to its tests.
- A test pins a claim of a page when one of its assertions fails if the claim is false. A claim of a function page (behaviour, refusal, diagnostic code, exit status, default, documented command) has such a test, through the API or the command the page shows.
- A new test fails on the code before the change (red, `AGENTS.md`). The review checks it by running the branch's tests on the code of its base; a step whose tests were written after the code says so in the journal.

# Before merging a development

- [ ] the skill `tdd-review` has run on the branch, its blockers and majors are fixed or turned into roadmap tasks with the user, its `review.md` is deleted with the work folder;
- [ ] the `functions/`, `technical/` and `reference/` pages touched are up to date, with `code_state` and with new files in `code` and `tests`;
- [ ] generated reference pages are regenerated (once they exist: the diagnostic codes, the JSON Schema);
- [ ] the spec says what the code does: a rule changed while implementing was changed in `docs/spec/` first, with its draft number raised;
- [ ] `README.md`, `docs/guide/` and the runnable examples match the commands and the API (NFR-5);
- [ ] decisions are in `decisions/` and up to date: a changed decision edited, one that no longer holds removed;
- [ ] lasting measurements and analyses have joined the bundle;
- [ ] delivered features are removed from `docs/roadmap.md`, remaining tasks are added to it;
- [ ] `log.md` has a line for the development;
- [ ] `docs/work/<name>/` is deleted.
