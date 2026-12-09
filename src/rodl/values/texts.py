"""What a text that holds `${...}` becomes (REF-1, REF-3, REF-6, REF-7, REF-10).

With `word:` a reference, whose meaning the caller gives; without, an expression. Alone in the text, the value keeps
its type; among other text, the result is a text.
"""
from __future__ import annotations

import difflib
import re
from collections.abc import Callable, Mapping

from ..diagnostics import Fix, catalogue
from .expressions import ExpressionError, Value, evaluate

WORDS = ("frame", "link", "joint", "collision", "visual", "prefix", "topic", "file", "generated")

References = Callable[[str, str], str]  # the text a reference becomes, from its word and its name

_TOKEN = re.compile(r"\$\$\{|\$\{([^{}]*)\}|\$\{")
ALONE = re.compile(r"\$\{([^{}]*)\}")


def replace(text: str, names: Mapping[str, Value], references: References | None = None) -> Value:
    """`text` with each `${...}` replaced, read once from left to right; `names` are those of its expressions,
    `references` the meaning of its words, or None where a reference is not allowed."""
    alone = ALONE.fullmatch(text)
    if alone:
        return value_of(alone[1], names, references)

    def sub(match: re.Match) -> str:
        if match[0] == "$${":
            return "${"
        if match[1] is None:
            raise ExpressionError(catalogue.EXPRESSION_UNCLOSED, f"'${{' without its end in '{text}'",
                                  fix=Fix("close it with '}', or write '$${' for the text '${'"))
        return written(value_of(match[1], names, references))

    return _TOKEN.sub(sub, text)


def value_of(inside: str, names: Mapping[str, Value], references: References | None) -> Value:
    """The value of what is between `${` and `}`: a reference, or an expression."""
    if ":" not in inside:
        return evaluate(inside, names)
    word, _, name = inside.partition(":")
    if word not in WORDS:
        close = difflib.get_close_matches(word.strip(), WORDS, n=1)
        raise ExpressionError(catalogue.REFERENCE_UNKNOWN_WORD, f"unknown word '{word}' in '${{{inside}}}'",
                              fix=Fix(f"did you mean '{close[0]}'?") if close else None)
    if references is None:
        raise ExpressionError(catalogue.REFERENCE_NOT_ALLOWED,
                              f"'${{{inside}}}' is a reference: only an expression is allowed here")
    return references(word, name)


def written(value: Value) -> str:
    """A value among other text: an integer without a point, a float in its shortest form that reads back."""
    return repr(value) if isinstance(value, float) else str(value)
