---
type: "Function"
title: "Computing values"
description: "What ${...} becomes: expressions with their types, references through a meaning the caller gives, free content and number fields, parameters and their changes, with errors placed where the file writes them."
tags: [values, expressions, references, parameters, diagnostics]
status: draft
generated: { by: claude-code/opus-5-5, at: 2026-12-02T12:00:00Z }
code_state: d46e325
code:
  - src/rodl/values/__init__.py
  - src/rodl/values/expressions.py
  - src/rodl/values/texts.py
  - src/rodl/values/content.py
  - src/rodl/values/parameters.py
  - src/rodl/registry/documents.py
  - src/rodl/diagnostics/catalogue.py
  - src/rodl/registry/index.py
tests:
  - tests/unit/test_expressions.py
  - tests/unit/test_texts.py
  - tests/unit/test_content.py
  - tests/unit/test_parameters.py
  - tests/unit/test_registry_documents.py
  - tests/unit/test_registry_index.py
---

For what resolves a robot ([description](describing-a-robot.md), [execution](executing-a-deployment.md), [simulation](simulating-a-deployment.md)): the mechanism of [section 5 of the source format](../../spec/1-source-format.md), as a library. Which fields take `${...}`, which words mean what and which names an expression reads are given by the caller: each applies them to its sections.

# What it does

Decision: [values are a building block of the stages](../decisions/values-building-block.md).

- **Expressions** (REF-4, REF-9, REF-10, REF-13): `evaluate(text, names)` reads the inside of `${...}` through Python's syntax tree, never `eval`: numbers, `pi`, the names given, `+ - * / **`, unary signs, parentheses, `radians`, `degrees`, `sin`, `cos`, `tan`, `atan`, `sqrt`, `abs` and `min`, `max`. An integer when every operand is one, else a float; `/`, a negative power and the functions of one argument but `abs` give a float. Names are given bare (`width`) or qualified (`component.fov`). An integer beyond the range of floats is not finite, and an integer power is computed only when the same power in floats is finite. An expression nested too deeply to be read is invalid. An unknown name suggests a close one.
- **Texts** (REF-1, REF-3, REF-6, REF-7, REF-10): `replace(text, names, references)` replaces each `${...}` once, left to right. With `word:` a reference: the word, exactly what is before the first `:`, must be one of REF-3 (`WORDS`); its meaning is `references(word, name)`, given by the caller, or refused (`reference.not-allowed`) when the caller gives none. Alone in the text the value keeps its type; among text a number is written in its shortest form. `$${` is the text `${`; another `$` is itself.
- **Free content** (REF-2, REF-8): `content(value, names, references)` replaces at any depth, keys included; a text key must give a text; a key that is not a text (`1:`) is kept. Of two keys of one map that end alike the first is kept, and the error at the second names the first as `also`. Every error is collected with its path; a value in error is kept as written.
- **Number fields** (REF-2, REF-14): `number(value, names)` takes a finite number (`.inf` and `.nan` are refused, REF-9), or one `${...}` alone whose expression gives a number; any other text is refused, and when it holds no `${` (a bare expression, `'0.5'`) the fix writes it inside `${...}`.
- **Parameters** (REF-12, REF-13, FMT-19): `parameters(raw, names)` evaluates a map of parameters: a name is a letter then letters, digits or `_`, and none of `pi`, the functions or `component` (the words of references are names like others); a value is a number or a text. `change(name, first, value)` refuses a value that is neither, keeps the kind of the first value, and a parameter first a float stays one.
- **Errors** ([DIA-1, DIA-2, DIA-4](../constraints.md#diagnostics)): an `ExpressionError` holds a code, a message quoting the `${...}` and the name or word at fault, a fix, its path below the value given and the paths of its other places. `diagnostic(error, source, path, entries)` places it, and its `also`, at the line and column of the YAML value or key that holds it. Every code is in the [catalogue](../reference/diagnostic-codes.md): `expression.*`, `reference.*`, `content.*`, `number.invalid`, `parameter.*`.
- **Flow style** (REF-11): YAML refuses a bare `${...}` in a flow map or list; reading the file gives `yaml.invalid` with the fix `quote it in a flow map or list: "${width}"`.

# How to use it

```python
from rodl.values import content, diagnostic, number, parameters, change

values, errors = parameters({"width": 640, "half": "${640 / 2}"})       # {'width': 640, 'half': 320.0}
data, errors = content({"${name}_link": {"mass": "${2 * m}"}}, {"name": "arm", "m": 1.5},
                       references=lambda word, name: f"{word}:{name}")  # the caller's meaning of words
z = number("${pi / 2}", {})
diagnostics = [diagnostic(e, source, ["components", "arm@1.0.0", "parameters"]) for e in errors]
```

# Limits

- No field is known here: which fields are free content or number fields, which words are allowed where and what they mean are given by each caller.
- Who changes a parameter (`extends`, mounts, instances, profiles) and an unknown parameter are for the [description](describing-a-robot.md) and the [execution](executing-a-deployment.md); they call `change`.
- An error is located at its YAML value, not at a column inside the text.
