"""What `${...}` without a word computes (REF-9, REF-10, REF-12, REF-13).

Numbers, `pi`, names, `+ - * / **`, unary signs, parentheses and the functions of `FUNCTIONS`: no condition, loop,
text or other call. The text is read with Python's parser and evaluated by walking its syntax tree through a
whitelist, never with `eval`. Types follow REF-9: an integer when all an operation takes is one, else a float.
"""
from __future__ import annotations

import ast
import difflib
import math
import operator
from collections.abc import Mapping
from typing import Union

from ..diagnostics import Code, Fix, catalogue

Value = Union[int, float, str]

CONSTANTS = {"pi": math.pi}
_ONE = {"radians": math.radians, "degrees": math.degrees, "sin": math.sin, "cos": math.cos, "tan": math.tan,
        "atan": math.atan, "sqrt": math.sqrt, "abs": abs}
_MANY = {"min": min, "max": max}
FUNCTIONS = {**_ONE, **_MANY}

_BINARY = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}
_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


class ExpressionError(Exception):
    """A value could not be replaced. Its callers place it (`rodl.values.diagnostic`) and put the diagnostic in their
    result. `path`: the keys and indices from the value given to the value in error; `key`: the error is about the
    key at the end of `path`; `also`: the other places of the problem, each a path and a label, keys too when `key`."""

    def __init__(self, code: Code, message: str, fix: Fix | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.fix = fix
        self.path: tuple = ()
        self.key = False
        self.also: tuple[tuple[tuple, str], ...] = ()


def evaluate(text: str, names: Mapping[str, Value]) -> Value:
    """The value of `text`, the inside of `${...}`; `names` gives the value of each name, bare (`width`) or
    qualified (`component.fov`). A text is only the value of a name alone."""
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError:
        raise ExpressionError(catalogue.EXPRESSION_INVALID, f"invalid expression '${{{text}}}'") from None
    try:
        return _Walk(text, names).value(tree.body)
    except RecursionError:
        raise ExpressionError(catalogue.EXPRESSION_INVALID,
                              f"'${{{text}}}' is nested too deeply to be read") from None


class _Walk:
    def __init__(self, text: str, names: Mapping[str, Value]):
        self.text = text
        self.names = names

    def value(self, node: ast.AST) -> Value:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return self.finite(node.value)
        if isinstance(node, (ast.Name, ast.Attribute)):
            return self.name(node)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY:
            return _UNARY[type(node.op)](self.number(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in (*_BINARY, ast.Pow):
            left, right = self.number(node.left), self.number(node.right)
            if isinstance(node.op, ast.Pow):
                return self.power(left, right)
            try:
                return self.finite(_BINARY[type(node.op)](left, right))
            except ZeroDivisionError:
                raise self.not_finite(": division by zero") from None
            except OverflowError:  # an integer too large for a float, met by a float or `/`
                raise self.not_finite() from None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            return self.call(node)
        raise self.invalid()

    def number(self, node: ast.AST) -> int | float:
        value = self.value(node)
        if isinstance(value, str):
            raise ExpressionError(catalogue.EXPRESSION_TEXT_IN_COMPUTATION,
                                  f"'{ast.unparse(node)}' is a text, used in a computation in '${{{self.text}}}'")
        return value

    def name(self, node: ast.Name | ast.Attribute) -> Value:
        written = _dotted(node)
        if written is None:  # an attribute of something else than a name
            raise self.invalid()
        if written in CONSTANTS:
            return CONSTANTS[written]
        if written in self.names:
            value = self.names[written]
            return value if isinstance(value, str) else self.finite(value)
        raise self.unknown(written, [*self.names, *CONSTANTS, *FUNCTIONS])

    def call(self, node: ast.Call) -> int | float:
        name = node.func.id
        if name not in FUNCTIONS:
            raise self.unknown(name, FUNCTIONS)
        many = name in _MANY
        if node.keywords or (len(node.args) < 2 if many else len(node.args) != 1):
            takes = "two arguments or more" if many else "one argument"
            raise ExpressionError(catalogue.EXPRESSION_INVALID, f"{name}() takes {takes}, in '${{{self.text}}}'")
        args = [self.number(arg) for arg in node.args]
        try:
            result = FUNCTIONS[name](*args)
        except (ValueError, OverflowError):
            raise self.not_finite() from None
        if name == "abs" or (many and all(type(a) is int for a in args)):
            return self.finite(result)
        return self.finite(float(result))

    def power(self, base: int | float, exponent: int | float) -> int | float:
        try:
            as_float = math.pow(base, exponent)  # first: an integer power too large is refused before computed
        except (ValueError, OverflowError, ZeroDivisionError):
            raise self.not_finite() from None
        if type(base) is int and type(exponent) is int and exponent >= 0:
            if not math.isfinite(as_float):
                raise self.not_finite()
            return base ** exponent
        return self.finite(as_float)

    def finite(self, value: int | float) -> int | float:
        """`value`, when it is a finite float or an integer a float can hold."""
        try:
            finite = math.isfinite(value)
        except OverflowError:  # an integer beyond the floats
            finite = False
        if not finite:
            raise self.not_finite()
        return value

    def invalid(self) -> ExpressionError:
        return ExpressionError(
            catalogue.EXPRESSION_INVALID,
            f"'${{{self.text}}}' is not an expression: only numbers, pi, names, + - * / **, parentheses and the "
            f"functions {', '.join(FUNCTIONS)}")

    def not_finite(self, why: str = "") -> ExpressionError:
        return ExpressionError(catalogue.EXPRESSION_NOT_FINITE, f"'${{{self.text}}}' is not a finite number{why}")

    def unknown(self, name: str, known) -> ExpressionError:
        lower = {k.lower(): k for k in known}
        close = difflib.get_close_matches(name.lower(), lower, n=1)
        return ExpressionError(catalogue.EXPRESSION_UNKNOWN_NAME, f"unknown name '{name}' in '${{{self.text}}}'",
                               fix=Fix(f"did you mean '{lower[close[0]]}'?") if close else None)


def _dotted(node: ast.AST) -> str | None:
    """`a.b.c` as written, or None when it is not names joined by dots."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        head = _dotted(node.value)
        return f"{head}.{node.attr}" if head is not None else None
    return None
