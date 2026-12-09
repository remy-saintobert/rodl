---
type: "Decision"
title: "Values are a building block of the stages"
description: "rodl.values computes what ${...} becomes over what the caller gives (names, the meaning of words) and reports internal errors that its callers place as diagnostics, at the YAML value."
tags: [decision, values, diagnostics]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T12:00:00Z }
---

# Decision

User, 2026-12-01 (the form) and 2026-12-02 (review of the choices).

- `rodl.values` knows no section nor field. The caller gives the names an expression reads, bare and qualified, and the meaning of the words of references as a resolver `references(word, name)`. Where only expressions are allowed, the caller gives no resolver and a reference is refused.
- Its functions report a user error as an `ExpressionError` (code, message, fix, path below the value given). `evaluate`, `replace`, `number` and `change` raise it; `content` and `parameters` return every one they find. The callers, the stages that read sections, place each with `diagnostic(error, source, path, entries)` and put the diagnostic in their result. This narrows the kept decision "results carry diagnostics; exceptions for bugs only" ([foundations](foundations.md)) to the APIs of the stages.
- An error is located at the YAML value or key that holds the text: its line and column. The message quotes the `${...}` and the name or word at fault; there is no column inside the text.
- The detailed choices, reviewed and approved by the user on 2026-12-02: an integer power is computed only when the same power in floats is finite, and an integer beyond the floats is not finite; the word of a reference is exactly what precedes the first `:`, its name may be empty; every error of free content and parameters is collected, the value in error kept as written; a key giving a number is an error, a key that is not a text kept, of two keys alike the first kept and named as `also`; a number field takes a number or one `${...}` alone; parameters are read by `parameters` and changed by `change`, the stages saying who changes what; `pi`, the functions and `component` cannot name a parameter, the words of references can; a null is not a parameter; the codes `content.*`, `number.invalid`, `parameter.*`.

# Why

- Which fields take `${...}`, which words are allowed where, what a word means and which names are seen (REF-2 to REF-5) depend on the resolved robot: the description, the execution and the simulation give them. One mechanism, tested with a fake resolver, serves every stage.
- A value has no source: placing an error needs the file and the path, which only the caller has. An internal exception keeps the evaluation simple; the result of a stage still carries diagnostics.
- ruamel gives the line and column of a scalar, not of its text once unquoted: a column inside the text would be wrong for quoted and folded scalars.
- The choices: an evaluation always ends; a person or an agent sees every mistake of a map at once; the format reads as written (a word is not trimmed, a key that is not a text not converted); who changes a parameter is known only with the robot resolved.
