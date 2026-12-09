"""Expressions inside `${...}`: grammar, functions, types, errors (REF-9, REF-10); a text is used alone, never in a
computation (REF-12); names, bare or qualified, are given by the caller (REF-4); a name not given is unknown, as a
parameter in the expression of a parameter (REF-13)."""
import math

import pytest

from rodl.diagnostics import catalogue
from rodl.values import ExpressionError, evaluate


@pytest.mark.parametrize("text, value, kind", [
    ("pi", math.pi, float),
    ("pi/2", math.pi / 2, float),
    ("-pi/4", -math.pi / 4, float),
    ("+pi", math.pi, float),
    ("2*pi", 2 * math.pi, float),
    ("(pi - 1) * 3", (math.pi - 1) * 3, float),
    ("radians(120)", math.radians(120), float),
    ("radians(-170)", math.radians(-170), float),
    ("0.06 + 0.03", 0.06 + 0.03, float),
    ("1e-3", 0.001, float),
    (" pi / 2 ", math.pi / 2, float),
    ("degrees(pi)", 180.0, float),
    ("sin(pi/2)", 1.0, float),
    ("cos(0)", 1.0, float),
    ("tan(0)", 0.0, float),
    ("atan(1)", math.pi / 4, float),
    ("sqrt(4)", 2.0, float),
    ("abs(-0.5)", 0.5, float),
    ("abs(-1)", 1, int),
    ("min(0.3, 0.1, 0.2)", 0.1, float),
    ("max(0.3, 0.1)", 0.3, float),
    ("2 ** 3", 8, int),
    ("-2 ** 2", -4, int),
    ("-(3)", -3, int),
    ("1 + 2 * 3 - 4", 3, int),
    ("4/2", 2.0, float),
    ("2**-1", 0.5, float),
    ("2 ** 0.5", math.sqrt(2), float),
    ("1 + 2.0", 3.0, float),
    ("min(1, 2.0)", 1.0, float),
    ("max(1, 2)", 2, int),
])
def test_value_and_type(text, value, kind):
    result = evaluate(text, {})
    assert result == value and type(result) is kind


def test_names_are_given_by_the_caller():
    names = {"length": 0.5, "margin": 0.02, "count": 3, "component.fov": 1.5}
    assert evaluate("length + margin", names) == 0.52
    assert evaluate("count * 2", names) == 6 and type(evaluate("count * 2", names)) is int
    assert evaluate("component.fov / 2", names) == 0.75


def test_pi_and_functions_are_not_read_from_the_names():
    assert evaluate("pi + radians(180)", {"pi": 3, "radians": 0}) == 2 * math.pi


def test_a_text_alone_is_the_text():
    assert evaluate("robot_ip", {"robot_ip": "192.168.1.2"}) == "192.168.1.2"
    assert evaluate(" component.hash ", {"component.hash": "abc"}) == "abc"


NOT_AN_EXPRESSION = ("is not an expression: only numbers, pi, names, + - * / **, parentheses and the functions "
                     "radians, degrees, sin, cos, tan, atan, sqrt, abs, min, max")


@pytest.mark.parametrize("text, code, message, fix", [
    ("pi/", catalogue.EXPRESSION_INVALID, "invalid expression '${pi/}'", None),
    ("", catalogue.EXPRESSION_INVALID, "invalid expression '${}'", None),
    ("pi // 2", catalogue.EXPRESSION_INVALID, f"'${{pi // 2}}' {NOT_AN_EXPRESSION}", None),
    ("pi % 2", catalogue.EXPRESSION_INVALID, f"'${{pi % 2}}' {NOT_AN_EXPRESSION}", None),
    ("True", catalogue.EXPRESSION_INVALID, f"'${{True}}' {NOT_AN_EXPRESSION}", None),
    ("'a'", catalogue.EXPRESSION_INVALID, f"'${{'a'}}' {NOT_AN_EXPRESSION}", None),
    ("1j", catalogue.EXPRESSION_INVALID, f"'${{1j}}' {NOT_AN_EXPRESSION}", None),
    ("a if b else c", catalogue.EXPRESSION_INVALID, f"'${{a if b else c}}' {NOT_AN_EXPRESSION}", None),
    ("1 < 2", catalogue.EXPRESSION_INVALID, f"'${{1 < 2}}' {NOT_AN_EXPRESSION}", None),
    ("x[0]", catalogue.EXPRESSION_INVALID, f"'${{x[0]}}' {NOT_AN_EXPRESSION}", None),
    ("(1)(2)", catalogue.EXPRESSION_INVALID, f"'${{(1)(2)}}' {NOT_AN_EXPRESSION}", None),
    ("radians(90, 1)", catalogue.EXPRESSION_INVALID, "radians() takes one argument, in '${radians(90, 1)}'", None),
    ("radians(x=1)", catalogue.EXPRESSION_INVALID, "radians() takes one argument, in '${radians(x=1)}'", None),
    ("max(1)", catalogue.EXPRESSION_INVALID, "max() takes two arguments or more, in '${max(1)}'", None),
    ("PI/2", catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'PI' in '${PI/2}'", "did you mean 'pi'?"),
    ("radian(90)", catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'radian' in '${radian(90)}'",
     "did you mean 'radians'?"),
    ("math.pi", catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'math.pi' in '${math.pi}'", None),
    ("pi/2 + safety_distance", catalogue.EXPRESSION_UNKNOWN_NAME,
     "unknown name 'safety_distance' in '${pi/2 + safety_distance}'", None),
    ("__import__('os')", catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name '__import__' in '${__import__('os')}'",
     None),
    ("1/0", catalogue.EXPRESSION_NOT_FINITE, "'${1/0}' is not a finite number: division by zero", None),
    ("1.0/0", catalogue.EXPRESSION_NOT_FINITE, "'${1.0/0}' is not a finite number: division by zero", None),
    ("sqrt(-1)", catalogue.EXPRESSION_NOT_FINITE, "'${sqrt(-1)}' is not a finite number", None),
    ("10.0 ** 400", catalogue.EXPRESSION_NOT_FINITE, "'${10.0 ** 400}' is not a finite number", None),
    ("10 ** 400", catalogue.EXPRESSION_NOT_FINITE, "'${10 ** 400}' is not a finite number", None),
    ("1e400", catalogue.EXPRESSION_NOT_FINITE, "'${1e400}' is not a finite number", None),
    ("1e400 - 1e400", catalogue.EXPRESSION_NOT_FINITE, "'${1e400 - 1e400}' is not a finite number", None),
    ("10**300 * 10**300", catalogue.EXPRESSION_NOT_FINITE, "'${10**300 * 10**300}' is not a finite number", None),
    ("10**300 * 10**300 / 1", catalogue.EXPRESSION_NOT_FINITE, "'${10**300 * 10**300 / 1}' is not a finite number",
     None),
    ("10**300 * 10**300 + 0.5", catalogue.EXPRESSION_NOT_FINITE,
     "'${10**300 * 10**300 + 0.5}' is not a finite number", None),
])
def test_refusals(text, code, message, fix):
    with pytest.raises(ExpressionError) as caught:
        evaluate(text, {})
    error = caught.value
    assert error.code is code
    assert error.message == message
    assert (error.fix.message if error.fix else None) == fix


def test_the_suggestion_includes_the_names_given():
    with pytest.raises(ExpressionError) as caught:
        evaluate("widht * 2", {"width": 1})
    assert caught.value.fix.message == "did you mean 'width'?"


def test_a_qualified_name_not_given_is_unknown_whole():
    with pytest.raises(ExpressionError) as caught:
        evaluate("component.fov", {"fov": 1.0})
    assert caught.value.code is catalogue.EXPRESSION_UNKNOWN_NAME
    assert caught.value.message == "unknown name 'component.fov' in '${component.fov}'"


@pytest.mark.parametrize("text", ["robot_ip * 2", "-robot_ip", "abs(robot_ip)", "max(robot_ip, 1)"])
def test_a_text_in_a_computation(text):
    with pytest.raises(ExpressionError) as caught:
        evaluate(text, {"robot_ip": "192.168.1.2"})
    assert caught.value.code is catalogue.EXPRESSION_TEXT_IN_COMPUTATION
    assert caught.value.message == f"'robot_ip' is a text, used in a computation in '${{{text}}}'"


def test_a_huge_integer_power_is_refused_at_once():
    """Computed, `2 ** 10 ** 10` would not end: the test would hang."""
    with pytest.raises(ExpressionError) as caught:
        evaluate("2 ** 10 ** 10", {})
    assert caught.value.code is catalogue.EXPRESSION_NOT_FINITE


@pytest.mark.parametrize("text", ["+".join(["1"] * 1000), "-" * 1000 + "1"])
def test_an_expression_too_deep_is_invalid(text):
    with pytest.raises(ExpressionError) as caught:
        evaluate(text, {})
    assert caught.value.code is catalogue.EXPRESSION_INVALID
    assert caught.value.message == f"'${{{text}}}' is nested too deeply to be read"


def test_a_parameter_given_no_names_reads_none():
    """The expression of a parameter is evaluated over constants and functions only (REF-13)."""
    with pytest.raises(ExpressionError) as caught:
        evaluate("length / 2", {})
    assert caught.value.code is catalogue.EXPRESSION_UNKNOWN_NAME
    assert caught.value.message == "unknown name 'length' in '${length / 2}'"
