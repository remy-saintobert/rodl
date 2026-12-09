---
name: tdd-review
description: Review rodl in two passes, spec then code. spec-reviewer checks the documentation agrees with itself and that the tests assert the specification; code-reviewer then judges the tests (TDD red check included) and the implementation. Reviews a development (the branch against main, or a commit range) or the state of the project at one commit (all, all@<commit>). Use before merging a development, at the end of a plan step, for an audit of main, or when the user asks for a review of this project.
argument-hint: "[BASE..HEAD | all | all@<commit>]"
---

# Review of rodl

Two read-only subagents, spec then code (`.agents/agents/spec-reviewer.md`, `.agents/agents/code-reviewer.md`); you gather the context, pass it on, merge the reports and ask the user what to fix. You fix nothing during the review.

To launch one: in Claude Code, the Agent tool with that subagent type; in Codex, spawn the custom agent of that name (`.codex/agents/`). Without subagents, run each pass yourself, in order, following its file.

## 1. Target

Two modes.

**A change** (red check included):

- No argument: `BASE=$(git merge-base main HEAD)`, range `BASE..HEAD`. If the range is empty and the working tree has changes, say that uncommitted changes are not reviewed and ask whether to review the last commit instead.
- `A..B`: that range. `B` must be the checked-out commit; otherwise review it as a state (`all@B`) or check it out first.

Collect, for the prompts: `git log --format='%h %s' BASE..HEAD`, `git diff --stat BASE..HEAD`, and the work folder: the `docs/work/<name>/` directories the range touches (`docs/work/README.md` lists developments in progress).

**A state** (no red check: there is no earlier code to compare with):

- `all`: the checked-out tree. Say whether it has uncommitted changes; they are reviewed as they are.
- `all@<commit>` (a commit, branch or tag): the agents read a separate detached checkout, never the current one:

  ```sh
  sha=$(git rev-parse --short "<commit>^{commit}")
  dir=$(mktemp -d)/rodl-$sha
  git worktree add --detach "$dir" "$sha" -q
  ```

  Pass `$dir` to every agent as the checkout directory. Remove it at the end, also when the review stops early: `git worktree remove --force "$dir"`.

## 2. Spec review

**A change**: launch one `spec-reviewer` with the target, commit list, diff stat and work folder path. Wait for its report.

**A state**: one agent cannot read the whole project, so split by function. Launch in parallel, in one message:

- one `spec-reviewer` per page of `docs/okf/functions/` (not `index.md`), scope `function <page>`: the page, the pages it links to, its `code:` and `tests:` files, its requirement IDs in the roadmap and the constraints;
- one `spec-reviewer` with scope `bundle`: Part A only, over every page of `docs/okf/`, `docs/roadmap.md`, `README.md` and `examples/`, no traceability matrix.

Give each the checkout directory and the commit (`git rev-parse --short HEAD` there). Wait for all of them.

## 3. Code review

**A change**: launch one `code-reviewer` with the target, commit list, diff stat and the whole spec-reviewer report (its matrix tells which tests carry which claims). Wait for its report.

**A state**: launch in parallel one `code-reviewer` per function page, same scope as its spec-reviewer, with that spec-reviewer's report. Modules listed by several pages (`diagnostics`, `registry`) are reviewed by each, through what that page uses; you remove duplicate findings when merging. Modules under `src/rodl/` in no page's `code:` are a spec finding (`bundle` scope reports them): list them under "Not checked".

Spec before code on purpose: the code review skips what the spec review already found and reads the tests through the matrix.

## 4. Merge the reports

Remove duplicates (the same `path:line` and defect from two scopes): keep the most severe, list the scopes. Then check each `blocker` and `major` yourself: open the `path:line` and confirm the evidence. Drop a finding that does not hold and say so in one line; keep a `question` as it is.

Write one report:

```
# Review of <target> (<date>, commit <sha>)

Summary: <n> blockers, <n> major, <n> minor, <n> questions. Red check: <one line, or "not applicable: state review">.

## Findings
| # | Severity | Scope | Where | Finding | Fix |
(spec findings S…, code findings C…, most severe first)

## Traceability matrix
(per function page: rows not `covered`, with the count of covered rows)

## Not checked
(what the agents say they did not reach or could not run; modules in no page's `code:`)
```

- A change with a work folder: write it to `docs/work/<name>/review.md`, replacing an earlier review, and add a journal line to the plan (date, counts, file).
- A state, or a change without a work folder: show the report in the conversation and offer to save it as `docs/work/review-<sha>/review.md` (a work folder of its own, deleted once its findings are fixed or moved to the roadmap).

The work folder holds findings not yet settled; what is fixed leaves it.

## 5. Ask

Give the counts and the blockers in a few lines, then ask the user which findings to fix. Each fix is a change like any other: a missing or wrong test first (AGENTS.md, TDD), then the code; a documentation fix in the same branch. Ask before committing.
