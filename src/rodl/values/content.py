"""`${...}` in free content and in number fields, and where its errors are placed (REF-2, REF-8, REF-12, REF-14).

Free content takes references and expressions at any depth, keys included; a number field one expression alone.
"""
from __future__ import annotations

import math

from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from ..diagnostics import Diagnostic, Entry, Fix, Related, catalogue
from ..registry.documents import Source, kind_of
from .expressions import ExpressionError, Value
from .texts import ALONE, References, replace, value_of, written


def content(value: Any, names: Mapping[str, Value],
            references: References | None = None) -> tuple[Any, list[ExpressionError]]:
    """`value` with every text replaced, keys included, and every error found. A value or key in error is kept as
    written; of two keys that end alike, the first is kept."""
    errors: list[ExpressionError] = []

    def failed(error: ExpressionError, path: tuple, key: bool = False) -> None:
        error.path, error.key = path, key
        errors.append(error)

    def walk(v: Any, path: tuple) -> Any:
        if isinstance(v, list):
            return [walk(x, (*path, i)) for i, x in enumerate(v)]
        if isinstance(v, dict):
            out: dict = {}
            first: dict = {}  # each key of `out` as written
            for k, x in v.items():
                ended = k
                if isinstance(k, str):
                    try:
                        ended = replace(k, names, references)
                    except ExpressionError as e:
                        failed(e, (*path, k), key=True)
                        ended = k
                    if not isinstance(ended, str):
                        failed(ExpressionError(catalogue.CONTENT_KEY_NOT_A_TEXT,
                                               f"the key '{k}' gives {written(ended)}: a key is a text"),
                               (*path, k), key=True)
                        ended = k
                if ended in out:
                    alike = ExpressionError(catalogue.CONTENT_KEYS_END_ALIKE,
                                            f"the keys '{first[ended]}' and '{k}' both end as '{ended}'")
                    alike.also = (((*path, first[ended]), "the first key"),)
                    failed(alike, (*path, k), key=True)
                    continue
                first[ended] = k
                out[ended] = walk(x, (*path, k))
            return out
        if isinstance(v, str):
            try:
                return replace(v, names, references)
            except ExpressionError as e:
                failed(e, path)
                return v
        return v

    return walk(value, ()), errors


def number(value: Any, names: Mapping[str, Value]) -> int | float:
    """The value of a number field: a finite number, or one `${...}` alone whose expression gives a number."""
    if type(value) is float and not math.isfinite(value):
        raise ExpressionError(catalogue.NUMBER_INVALID, f"a number field takes a finite number: found {value}")
    if type(value) in (int, float):
        return value
    if not isinstance(value, str):
        raise ExpressionError(catalogue.NUMBER_INVALID,
                              f"a number field takes a number or one '${{...}}' alone: found {kind_of(value)}")
    alone = ALONE.fullmatch(value)
    if not alone:
        raise ExpressionError(
            catalogue.NUMBER_INVALID,
            f"'{value}' is not a number: a number field takes a number or one '${{...}}' alone",
            fix=Fix(f"write '${{{value}}}'") if "${" not in value else None)
    result = value_of(alone[1], names, None)
    if isinstance(result, str):
        raise ExpressionError(catalogue.EXPRESSION_TEXT_IN_COMPUTATION,
                              f"'{alone[1].strip()}' is a text, in a number field: '{value}'")
    return result


def diagnostic(error: ExpressionError, source: Source, path: Sequence[Any],
               entries: Iterable[Entry] = ()) -> Diagnostic:
    """`error`, found in the value at `path` of `source`, placed where the file writes it."""
    return Diagnostic(error.code, error.message, location=source.location([*path, *error.path], key=error.key),
                      also=tuple(Related(source.location([*path, *where], key=error.key), label)
                                 for where, label in error.also),
                      entries=tuple(entries), fix=error.fix)

