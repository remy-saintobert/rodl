"""Parameters: a number or a text by the first value, a change keeps the kind, a float stays a float, a boolean, a
list or a map is an error (REF-12); a parameter's expression reads only what the caller gives (REF-13); the name of
a parameter has no '-' and is none of the names of expressions nor `component` (FMT-19)."""
import math

import pytest

from rodl.diagnostics import catalogue
from rodl.values import ExpressionError, change, parameters


def test_values_and_kinds():
    raw = {"width": 640, "rate": 2.5, "fov": "${radians(87)}", "label": "radians(87)", "ip": "192.168.1.2",
           "count": "${2 * 3}", "name": "cam_${2}", "half": "${1/2}"}
    values, errors = parameters(raw)
    assert errors == []
    assert values == {"width": 640, "rate": 2.5, "fov": math.radians(87), "label": "radians(87)",
                      "ip": "192.168.1.2", "count": 6, "name": "cam_2", "half": 0.5}
    assert [type(v) for v in values.values()] == [int, float, float, str, str, int, str, float]
    assert list(values) == list(raw)


def test_names_given_by_the_caller():
    assert parameters({"forearm_length": "${reach}"}, {"reach": 0.4}) == ({"forearm_length": 0.4}, [])


def test_a_parameter_reads_no_other_parameter():
    values, [error] = parameters({"p": 1, "q": "${p * 2}"})
    assert error.code is catalogue.EXPRESSION_UNKNOWN_NAME
    assert (error.path, error.key) == (("q",), False)
    assert values == {"p": 1, "q": "${p * 2}"}


def test_a_reference_is_refused():
    _, [error] = parameters({"frame": "${frame:optical}"})
    assert error.code is catalogue.REFERENCE_NOT_ALLOWED
    assert error.message == "'${frame:optical}' is a reference: only an expression is allowed here"
    assert (error.path, error.key) == (("frame",), False)


@pytest.mark.parametrize("name, message", [
    ("a-b", "'a-b' cannot name a parameter: a letter, then letters, digits or '_'"),
    ("1a", "'1a' cannot name a parameter: a letter, then letters, digits or '_'"),
    ("_a", "'_a' cannot name a parameter: a letter, then letters, digits or '_'"),
    (1, "a key that is not a text cannot name a parameter: a letter, then letters, digits or '_'"),
    (True, "a key that is not a text cannot name a parameter: a letter, then letters, digits or '_'"),
    ("pi", "'pi' cannot name a parameter: it is a name of expressions"),
    ("max", "'max' cannot name a parameter: it is a name of expressions"),
    ("atan", "'atan' cannot name a parameter: it is a name of expressions"),
    ("component", "'component' cannot name a parameter: it is reserved"),
])
def test_names_refused(name, message):
    values, [error] = parameters({"ok": 1, name: 2})
    assert error.code is catalogue.PARAMETER_INVALID_NAME
    assert error.message == message
    assert (error.path, error.key) == ((name,), True)
    assert values == {"ok": 1}


def test_the_words_of_references_may_name_parameters():
    assert parameters({"frame": 1, "topic": "x"}) == ({"frame": 1, "topic": "x"}, [])


@pytest.mark.parametrize("value, found", [
    (True, "a boolean"), ([1, 2], "a list"), ({"a": 1}, "a map"), (None, "nothing"),
])
def test_kinds_refused(value, found):
    values, [error] = parameters({"p": value, "ok": 1})
    assert error.code is catalogue.PARAMETER_INVALID_KIND
    assert error.message == f"parameter 'p' is {found}: a parameter is a number or a text"
    assert (error.path, error.key) == (("p",), False)
    assert values == {"ok": 1}


def test_every_error_is_collected():
    _, errors = parameters({"a-b": 1, "c": True, "d": "${nope}"})
    assert [e.code for e in errors] == [catalogue.PARAMETER_INVALID_NAME, catalogue.PARAMETER_INVALID_KIND,
                                        catalogue.EXPRESSION_UNKNOWN_NAME]


@pytest.mark.parametrize("first, value, result", [
    (10.0, 12, 12.0), (10.0, 12.5, 12.5), (1, 2.5, 2.5), (1, 2, 2), ("a", "b", "b"),
])
def test_a_change_keeps_the_kind(first, value, result):
    got = change("p", first, value)
    assert got == result and type(got) is type(result)


@pytest.mark.parametrize("first, value, message", [
    (640, "x", "parameter 'p' is a number: it cannot become a text"),
    (0.5, "x", "parameter 'p' is a number: it cannot become a text"),
    ("x", 1, "parameter 'p' is a text: it cannot become a number"),
])
def test_a_change_of_kind_is_refused(first, value, message):
    with pytest.raises(ExpressionError) as caught:
        change("p", first, value)
    assert caught.value.code is catalogue.PARAMETER_KIND_CHANGED
    assert caught.value.message == message
    assert caught.value.path == ("p",)


@pytest.mark.parametrize("value, found", [
    (True, "a boolean"), ([1], "a list"), ({"a": 1}, "a map"), (None, "nothing"),
])
def test_a_change_to_another_kind_is_refused(value, found):
    """REF-12: a boolean, a list or a map is an error, in a change too."""
    with pytest.raises(ExpressionError) as caught:
        change("p", 1.0, value)
    assert caught.value.code is catalogue.PARAMETER_INVALID_KIND
    assert caught.value.message == f"parameter 'p' is given {found}: a parameter is a number or a text"
    assert caught.value.path == ("p",)
