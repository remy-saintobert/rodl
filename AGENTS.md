# AGENTS.md

The working rules of this repository, for every coding agent (Codex reads this file, Claude Code imports it). Skills are in `.agents/skills/`, subagents in `.agents/agents/`; the folders `.claude/` and `.codex/` only point at them.

**Project documentation:** start with `docs/spec/index.md` (the format as it must be), then `docs/okf/index.md` (knowledge bundle: what is delivered, decisions, constraints), `docs/roadmap.md` (features still to build) and `docs/work/` (developments in progress). See section 7.

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## 5. Test-Driven Development

**All development in this project follows TDD.**

For every change in behaviour, in this order:
1. Write a failing test that expresses the expected behaviour (red). Run it and check it fails for the expected reason.
2. Write the minimum code that makes it pass (green).
3. Refactor with all tests passing.

- No production code without a failing test that requires it.
- A bug fix starts with a test that reproduces the bug.
- The docstring of a test module cites the requirement IDs it covers (`docs/okf/conventions.md`, Tests and traceability).
- A step whose tests were written after the code says so in the work journal.

## 6. Planning

The main session plans and writes the code; no implementer agent.

For each step of a development:

1. **Form.** Settle the form of the feature with the user (options, behaviour, errors) and record it in the Decisions of the work plan.
2. **Implementation plan.** Write `docs/work/<name>/step-<N>.md`:
   - requirement IDs (of `docs/spec/`) and the decisions it applies;
   - files to change or create, with the existing functions and helpers to reuse;
   - the tests, with their expected red, or "passes on the current code" with why;
   - the code changes: behaviour, exact messages, diagnostic codes, exit statuses;
   - documentation edits and generated references to regenerate;
   - out of scope: what not to touch.
3. **Implementation.** Follow TDD, record the red of each test, run `scripts/test-matrix.sh no-ros`. When the plan turns out ambiguous or wrong, fix it, asking the user when the answer is a form choice. When the spec turns out ambiguous or wrong, stop and ask: the spec changes first.
4. **Check.** Run the full matrix, write the journal line (with any test without a red phase) and the resume point, and ask the user before committing (within a roadmap stage, see section 9).

Small changes (a typo, one line of docs) need no plan file. The implementation plans are part of the work folder and are deleted with it.

## 7. Documentation

Five places, five roles (details in `docs/okf/conventions.md`):

- `docs/spec/`: the specification of the format and of the bundle, normative, with requirement IDs. What the code must do; changed with the user, before the code.
- `docs/okf/`: OKF bundle of what is true: delivered features, implementation, decisions, constraints. Updated in the same branch as the code.
- `docs/guide/` (later): guide to the format for users and agents, on `examples/`.
- `docs/roadmap.md`: features still to build, by stage, with the spec sections and requirement IDs they deliver, and open questions.
- `docs/work/<name>/`: plan, journal and resume point of one development in progress. Deleted at merge, after what lasts has joined the bundle.

Before merging, run the skill `tdd-review` (`.agents/skills/tdd-review/`, subagents `spec-reviewer` then `code-reviewer` in `.agents/agents/`) and follow the checklist in `docs/okf/conventions.md`.

## 8. Build and test

Everything runs in the devcontainer images (Docker required): `no-ros`, `humble`, `jazzy`. Details in `docs/okf/procedures/devcontainers.md`.

**First time** (or after changing `.devcontainer/`): build the images.
```sh
scripts/check-images.sh            # all images; or: scripts/check-images.sh no-ros
```

**Validation loop**, from the repository root:
```sh
# Fast loop, no ROS: uv sync + every test.
scripts/test-matrix.sh no-ros

# A subset of tests, no ROS (pytest arguments after -q).
docker run --rm -v "$PWD":/ws -w /ws rodl-dev:no-ros bash -ic \
  'uv sync -q --locked && python -m pytest -q -p no:cacheprovider tests/unit/test_packaging.py' 2>/dev/null

# Before committing: every target. no-ros with uv; Humble and Jazzy with colcon build + colcon test.
scripts/test-matrix.sh
```

- There is no separate build step: `uv sync` installs the package without ROS, and `scripts/test-matrix.sh` runs `colcon build` itself on the ROS targets, out of the source tree.
- After changing the diagnostic catalogue, regenerate its reference page (a test checks it):
  ```sh
  docker run --rm -v "$PWD":/ws -w /ws rodl-dev:no-ros bash -ic \
    'uv sync -q --locked && python -m rodl.diagnostics.catalogue > docs/okf/reference/diagnostic-codes.md' 2>/dev/null
  ```
- After changing dependencies in `pyproject.toml`, update `uv.lock` with `uv lock` and `ros/rodl/package.xml` (a test checks they match).
- The Gazebo integration checks run in a separate image with `scripts/test-gazebo.sh`.

## 9. Working agreements

- Converse with the user in French; code, comments and documentation in English.
- Outside a roadmap stage, ask before each commit and before each next step of a plan. Never push unless asked.
- A roadmap stage is carried through without stopping at each step (user, 2026-12-02): settle the form with your own recommendations (the spec and the decisions as guides), write the step plans, implement with TDD, commit each step, run the skill `tdd-review` and fix its findings. Record each choice in "Choices to review" of the stage's work plan, with its reason. At the end, present every choice for one joint review with the user; merge into `main` only after it. A spec that turns out ambiguous or wrong is still not changed alone: record the reading taken as a choice to review.
- Nothing lives in one agent's memory. The work folder (`docs/work/<name>/plan.md`: decisions, journal, resume point) is the whole state of a development; its resume point says what is done and what comes next, well enough for another agent, Claude Code or Codex, to take over. Update it with each commit. A rule the user gives that lasts goes in this file.
- No backward compatibility: there are no users yet. No old forms, no aliases; keep the spec minimal.
- The repository stands alone: it names no other project as a source, and cites no file outside it.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
