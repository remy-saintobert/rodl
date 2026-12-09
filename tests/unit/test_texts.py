"""`${...}` in a text: a text is a text, with `word:` a reference, else an expression (REF-1); the words, parsed and
given their meaning by the caller (REF-3); alone the type is kept, among text a text, numbers written in their
shortest form (REF-6); `$${` and other `$` (REF-7); no brace, an unknown word, a `${` without its end (REF-10)."""
import pytest

from rodl.diagnostics import catalogue
from rodl.values import WORDS, ExpressionError, replace

NAMES = {"width": 640, "height": 480, "w": 640, "robot_ip": "192.168.1.2", "ten": 10.0, "small": 1e-05,
         "a": "${b}"}


def refused(text, references=None):
    with pytest.raises(ExpressionError) as caught:
        replace(text, NAMES, references)
    return caught.value


class Resolver:
    """A fake meaning of the words: `<word>(<name>)`, and the calls it was given."""

    def __init__(self):
        self.calls = []

    def __call__(self, word, name):
        self.calls.append((word, name))
        return f"{word}({name})"


@pytest.mark.parametrize("text, value", [
    ("plain", "plain"), ("", ""), ("$", "$"), ("$$", "$$"), ("a$b", "a$b"), ("{x}", "{x}"),
    ("$${x}", "${x}"), ("$$${x}", "$${x}"), ("cost: $${price}", "cost: ${price}"),
])
def test_a_text_is_a_text_and_dollars(text, value):
    assert replace(text, NAMES) == value


def test_the_result_is_not_read_again():
    assert replace("${a}", NAMES) == "${b}"
    assert replace("x ${a}", NAMES) == "x ${b}"


@pytest.mark.parametrize("text, value, kind", [
    ("${width}", 640, int), ("${w / 2}", 320.0, float), ("${robot_ip}", "192.168.1.2", str),
    ("${ten}", 10.0, float),
])
def test_alone_the_type_is_kept(text, value, kind):
    result = replace(text, NAMES)
    assert result == value and type(result) is kind


@pytest.mark.parametrize("text, value", [
    ("${width},${height}", "640,480"), ("${ten}x", "10.0x"), ("${small}s", "1e-05s"),
    ("${0.1 + 0.2} m", "0.30000000000000004 m"), ("ip=${robot_ip}", "ip=192.168.1.2"),
    ("${width / 2}px", "320.0px"), (" ${width}", " 640"), ("${width} ", "640 "),
])
def test_among_text_the_result_is_a_text(text, value):
    assert replace(text, NAMES) == value


@pytest.mark.parametrize("word", WORDS)
def test_each_word_reaches_the_resolver(word):
    resolver = Resolver()
    assert replace(f"${{{word}:x}}", NAMES, resolver) == f"{word}(x)"
    assert resolver.calls == [(word, "x")]


def test_words_are_those_of_ref_3():
    assert WORDS == ("frame", "link", "joint", "collision", "visual", "prefix", "topic", "file", "generated")


def test_names_of_references_as_written():
    resolver = Resolver()
    assert replace("${prefix:}", NAMES, resolver) == "prefix()"
    assert replace("${collision:palm/shell}", NAMES, resolver) == "collision(palm/shell)"
    assert replace("/${topic:depth}/info", NAMES, resolver) == "/topic(depth)/info"
    assert replace("${file:a:b}", NAMES, resolver) == "file(a:b)"
    assert resolver.calls == [("prefix", ""), ("collision", "palm/shell"), ("topic", "depth"), ("file", "a:b")]


@pytest.mark.parametrize("text", ["${width", "a ${b", "${a{b}}", "${width} ${"])
def test_a_dollar_brace_without_its_end(text):
    error = refused(text)
    assert error.code is catalogue.EXPRESSION_UNCLOSED
    assert error.message == f"'${{' without its end in '{text}'"
    assert error.fix.message == "close it with '}', or write '$${' for the text '${'"


@pytest.mark.parametrize("text, word, fix", [
    ("${frme:x}", "frme", "did you mean 'frame'?"),
    ("${ frame:x}", " frame", "did you mean 'frame'?"),
    ("${a:b}", "a", None),
])
def test_an_unknown_word(text, word, fix):
    error = refused(text, Resolver())
    assert error.code is catalogue.REFERENCE_UNKNOWN_WORD
    assert error.message == f"unknown word '{word}' in '{text}'"
    assert (error.fix.message if error.fix else None) == fix


def test_a_reference_without_resolver():
    error = refused("x ${link:palm}")
    assert error.code is catalogue.REFERENCE_NOT_ALLOWED
    assert error.message == "'${link:palm}' is a reference: only an expression is allowed here"
    assert error.fix is None


def test_the_word_is_checked_before_the_resolver():
    assert refused("${frme:x}").code is catalogue.REFERENCE_UNKNOWN_WORD


def test_an_error_of_an_expression():
    error = refused("a ${widht}")
    assert error.code is catalogue.EXPRESSION_UNKNOWN_NAME
    assert error.message == "unknown name 'widht' in '${widht}'"
