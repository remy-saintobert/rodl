"""Free content and number fields: free content takes references and expressions at any depth, keys included, a number
field one expression alone (REF-2); keys replaced, a key giving a number, a key not a text kept, two keys that end alike (REF-8); a text
in a number field (REF-12); a bare expression in a number field (REF-14). Errors are collected and placed."""
import pytest

from rodl.diagnostics import Entry, Location, Related, catalogue
from rodl.registry import documents
from rodl.values import ExpressionError, content, diagnostic, number

NAMES = {"width": 640, "rate": 2.5, "robot_ip": "192.168.1.2"}


def refs(word, name):
    return f"arm_{name}"


def test_free_content_is_replaced_at_any_depth():
    value = {"camera": {"size": ["${width}", "${width / 2}", 3, True, None],
                        "${joint:elbow}": {"goal": "${rate * 2}"}},
             "ip": "tcp://${robot_ip}:50001", "plain": "a $ b"}
    result, errors = content(value, NAMES, refs)
    assert errors == []
    assert result == {"camera": {"size": [640, 320.0, 3, True, None], "arm_elbow": {"goal": 5.0}},
                      "ip": "tcp://192.168.1.2:50001", "plain": "a $ b"}
    assert type(result["camera"]["size"][0]) is int


def test_a_scalar_alone_is_free_content():
    assert content("${width}", NAMES, refs) == (640, [])


def test_order_of_keys_is_kept():
    result, _ = content({"b": 1, "${joint:a}": 2, "c": 3}, NAMES, refs)
    assert list(result) == ["b", "arm_a", "c"]


def test_every_error_is_collected_with_its_path():
    value = {"a": ["${widht}", "ok", {"b": "${1/0}"}], "${frme:x}": 1, "c": "${link:x", "${joint:j}": {"g": "${y}"}}
    result, errors = content(value, NAMES, refs)
    assert [(e.code, e.path, e.key) for e in errors] == [
        (catalogue.EXPRESSION_UNKNOWN_NAME, ("a", 0), False),
        (catalogue.EXPRESSION_NOT_FINITE, ("a", 2, "b"), False),
        (catalogue.REFERENCE_UNKNOWN_WORD, ("${frme:x}",), True),
        (catalogue.EXPRESSION_UNCLOSED, ("c",), False),
        (catalogue.EXPRESSION_UNKNOWN_NAME, ("${joint:j}", "g"), False),  # below a key replaced: as written
    ]
    assert result == {"a": ["${widht}", "ok", {"b": "${1/0}"}], "${frme:x}": 1, "c": "${link:x",
                      "arm_j": {"g": "${y}"}}


def test_a_key_that_gives_no_text():
    result, [error] = content({"${width}": 1, "a": 2}, NAMES, refs)
    assert error.code is catalogue.CONTENT_KEY_NOT_A_TEXT
    assert error.message == "the key '${width}' gives 640: a key is a text"
    assert (error.path, error.key) == (("${width}",), True)
    assert result == {"${width}": 1, "a": 2}


def test_two_keys_that_end_alike():
    result, [error] = content({"arm_elbow": 1, "${joint:elbow}": 2}, NAMES, refs)
    assert error.code is catalogue.CONTENT_KEYS_END_ALIKE
    assert error.message == "the keys 'arm_elbow' and '${joint:elbow}' both end as 'arm_elbow'"
    assert (error.path, error.key) == (("${joint:elbow}",), True)
    assert error.also == ((("arm_elbow",), "the first key"),)
    assert result == {"arm_elbow": 1}


def test_keys_that_end_alike_are_placed_with_the_first(tmp_path):
    file = str(tmp_path / "a.rodl.yaml")
    source = documents.loads("p:\n  arm_a: 1\n  '${joint:a}': 2\n", file)
    _, [error] = content(source.data["p"], NAMES, refs)
    d = diagnostic(error, source, ["p"])
    assert d.location == Location(file, 3, 3)
    assert d.also == (Related(Location(file, 2, 3), "the first key"),)


def test_a_key_that_is_not_a_text_is_kept():
    assert content({1: "${width}", None: 2}, NAMES, refs) == ({1: 640, None: 2}, [])


def test_references_are_refused_without_resolver():
    _, [error] = content({"a": "${link:x}"}, NAMES)
    assert error.code is catalogue.REFERENCE_NOT_ALLOWED
    assert error.message == "'${link:x}' is a reference: only an expression is allowed here"
    assert (error.path, error.key) == (("a",), False)


@pytest.mark.parametrize("value, result", [
    (0.5, 0.5), (3, 3), ("${width}", 640), ("${rate * 2}", 5.0), ("${pi/2}", 1.5707963267948966),
])
def test_a_number_field(value, result):
    got = number(value, NAMES)
    assert got == result and type(got) is type(result)


@pytest.mark.parametrize("value, fix", [
    ("pi/2", "write '${pi/2}'"), ("0.5", "write '${0.5}'"), ("${width} m", None), (" ${width}", None),
    ("${width}${width}", None),
])
def test_a_text_that_is_not_one_expression(value, fix):
    with pytest.raises(ExpressionError) as caught:
        number(value, NAMES)
    error = caught.value
    assert error.code is catalogue.NUMBER_INVALID
    assert error.message == f"'{value}' is not a number: a number field takes a number or one '${{...}}' alone"
    assert (error.fix.message if error.fix else None) == fix


@pytest.mark.parametrize("value", [float("inf"), float("-inf"), float("nan")])
def test_a_number_that_is_not_finite(value):
    """REF-9: `.inf` or `.nan` written in a number field is an error, as a result that is not finite."""
    with pytest.raises(ExpressionError) as caught:
        number(value, NAMES)
    assert caught.value.code is catalogue.NUMBER_INVALID
    assert caught.value.message == f"a number field takes a finite number: found {value}"


@pytest.mark.parametrize("value, found", [(True, "a boolean"), (None, "nothing"), ([1], "a list"), ({}, "a map")])
def test_another_kind_in_a_number_field(value, found):
    with pytest.raises(ExpressionError) as caught:
        number(value, NAMES)
    assert caught.value.code is catalogue.NUMBER_INVALID
    assert caught.value.message == f"a number field takes a number or one '${{...}}' alone: found {found}"


def test_a_text_value_in_a_number_field():
    with pytest.raises(ExpressionError) as caught:
        number("${robot_ip}", NAMES)
    assert caught.value.code is catalogue.EXPRESSION_TEXT_IN_COMPUTATION
    assert caught.value.message == "'robot_ip' is a text, in a number field: '${robot_ip}'"


def test_a_reference_in_a_number_field():
    with pytest.raises(ExpressionError) as caught:
        number("${link:x}", NAMES)
    assert caught.value.code is catalogue.REFERENCE_NOT_ALLOWED
    assert caught.value.message == "'${link:x}' is a reference: only an expression is allowed here"


def test_an_error_is_placed_in_its_source(tmp_path):
    file = str(tmp_path / "a.rodl.yaml")
    source = documents.loads("drivers:\n  d@1.0.0:\n    parameters:\n      a: [1, '${widht}']\n"
                             "      '${width}': 2\n", file)
    base = ["drivers", "d@1.0.0", "parameters"]
    _, (value, key) = content(source.data["drivers"]["d@1.0.0"]["parameters"], NAMES, refs)
    entry = Entry("drivers", "d@1.0.0")
    d = diagnostic(value, source, base, (entry,))
    assert (d.code, d.message, d.location, d.entries) == (
        catalogue.EXPRESSION_UNKNOWN_NAME, "unknown name 'widht' in '${widht}'", Location(file, 4, 14), (entry,))
    assert diagnostic(key, source, base).location == Location(file, 5, 7)


def test_the_example_of_computing_values():
    """The example of `docs/okf/functions/computing-values.md`."""
    from rodl.values import change, parameters
    assert parameters({"width": 640, "half": "${640 / 2}"}) == ({"width": 640, "half": 320.0}, [])
    assert content({"${name}_link": {"mass": "${2 * m}"}}, {"name": "arm", "m": 1.5},
                   references=lambda word, name: f"{word}:{name}") == ({"arm_link": {"mass": 3.0}}, [])
    assert number("${pi / 2}", {}) == 1.5707963267948966
    assert change("w", 1.0, 2) == 2.0
