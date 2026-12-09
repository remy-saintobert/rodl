"""Parameters: their names, their kinds and their changes (REF-12, REF-13, FMT-19).

A parameter is a number or a text, by its first value; a change keeps the kind, and a parameter whose first value
is a float stays one. Its expression reads no other parameter: only the names the caller gives (at a mount of an
assembly, the parameters of that assembly).
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from ..diagnostics import catalogue
from ..versions import is_name
from .content import kind_of
from .expressions import CONSTANTS, FUNCTIONS, ExpressionError, Value
from .texts import replace

RESERVED = "component"


def parameters(raw: Mapping[Any, Any],
               names: Mapping[str, Value] | None = None) -> tuple[dict[str, Value], list[ExpressionError]]:
    """The parameters written in `raw`, evaluated over constants, functions and `names`, and every error found. A
    name or a kind refused is left out; a value whose expression fails is kept as written."""
    values: dict[str, Value] = {}
    errors: list[ExpressionError] = []
    for name, value in raw.items():
        problem = _name_problem(name)
        if problem:
            what = f"'{name}'" if isinstance(name, str) else "a key that is not a text"  # quoted by the file only
            errors.append(_at(ExpressionError(catalogue.PARAMETER_INVALID_NAME,
                                              f"{what} cannot name a parameter: {problem}"), name, key=True))
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            errors.append(_at(ExpressionError(
                catalogue.PARAMETER_INVALID_KIND,
                f"parameter '{name}' is {kind_of(value)}: a parameter is a number or a text"), name))
            continue
        if isinstance(value, str):
            try:
                value = replace(value, names or {})
            except ExpressionError as e:
                errors.append(_at(e, name))
        values[name] = value
    return values, errors


def change(name: str, first: Value, value: Value) -> Value:
    """`value` given to the parameter `name` whose first value is `first`, both evaluated: of the same kind, a float
    when `first` is one."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise _at(ExpressionError(catalogue.PARAMETER_INVALID_KIND,
                                  f"parameter '{name}' is given {kind_of(value)}: a parameter is a number or a text"),
                  name)
    if isinstance(first, str) != isinstance(value, str):
        was, becomes = ("a text", "a number") if isinstance(first, str) else ("a number", "a text")
        raise _at(ExpressionError(catalogue.PARAMETER_KIND_CHANGED,
                                  f"parameter '{name}' is {was}: it cannot become {becomes}"), name)
    if type(first) is float:
        return float(value)
    return value


def _name_problem(name: Any) -> str | None:
    if not isinstance(name, str) or not is_name(name) or "-" in name:
        return "a letter, then letters, digits or '_'"
    if name in CONSTANTS or name in FUNCTIONS:
        return "it is a name of expressions"
    if name == RESERVED:
        return "it is reserved"
    return None


def _at(error: ExpressionError, name: Any, key: bool = False) -> ExpressionError:
    error.path, error.key = (name,), key
    return error
