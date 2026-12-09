"""A source file read as strict YAML 1.2, core schema, with the position of every node (FMT-2, FMT-3); a key as
written, to quote it (FMT-18, FMT-20); the fix for a bare `${...}` in flow style (REF-11); a plain text with a colon in flow style (FMT-29)."""
import pytest

from rodl.diagnostics import Location, catalogue
from rodl.registry import documents

TEXT = """\
# An arm component.
schema: 1  # schema of this document
name: arm
links:
  base:
    mass: 4.0
    xyz: [0, 0, 0.1]
  tool: {mass: 1}
joints:
  - name: j1
    parent: base
  - name: j2
label: 'quoted'
"""


@pytest.fixture
def arm(tmp_path):
    path = tmp_path / "arm.rodl.yaml"
    path.write_text(TEXT, encoding="utf-8")
    return documents.read(path)


def refusal(tmp_path, content):
    path = tmp_path / "doc.rodl.yaml"
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8")
    with pytest.raises(documents.DocumentError) as error:
        documents.read(path)
    return str(path), error.value.diagnostic


def test_read_gives_the_data_and_the_absolute_file(arm, tmp_path):
    assert arm.file == str(tmp_path / "arm.rodl.yaml")
    assert arm.data["links"]["base"]["mass"] == 4.0
    assert arm.data["joints"][1]["name"] == "j2"


def test_location_of_a_value(arm):
    assert arm.location(["name"]) == Location(arm.file, 3, 7)
    assert arm.location(["links", "base", "xyz"]) == Location(arm.file, 7, 10)
    assert arm.location(["links", "base", "xyz", 2]) == Location(arm.file, 7, 17)
    assert arm.location(["joints", 1]) == Location(arm.file, 12, 5)


def test_location_of_a_key(arm):
    assert arm.location(["links", "base"], key=True) == Location(arm.file, 5, 3)


def test_a_key_as_written(tmp_path):
    source = documents.loads("a:\n  1.10: x\n  0x1F: y\n  ~: y\n  ? [1, 2]\n  : z\nc: {: z}\n",
                             str(tmp_path / "a.rodl.yaml"))
    keys = list(source.data["a"])
    assert [source.written(["a", k]) for k in keys] == ["1.10", "0x1F", "null", "[1, 2]"]
    assert source.written(["c", None]) == "null"


@pytest.mark.parametrize("text, column, written", [
    ("a: {width: ${width}}\n", 13, "${width}"),
    ("a: [1, ${w}]\n", 9, "${w}"),
    ("a: [x, {b: ${y / 2}}]\n", 13, "${y / 2}"),
])
def test_a_bare_expression_in_flow_style_is_to_quote(tmp_path, text, column, written):
    """REF-11: YAML refuses a bare ${...} in a flow map or list; the error says to quote it."""
    file, d = refusal(tmp_path, text)
    assert d.code is catalogue.YAML_INVALID
    assert d.location == Location(file, 1, column)
    assert d.fix.message == f'quote it in a flow map or list: "{written}"'


def test_another_yaml_error_has_no_such_fix(tmp_path):
    _, d = refusal(tmp_path, "a: {b: 1\n")
    assert d.fix is None


def test_location_of_the_whole_document(arm):
    assert arm.location([]) == Location(arm.file, 2, 1)


def test_loads_reads_text_as_the_file_it_will_be(tmp_path):
    file = str(tmp_path / "later.rodl.yaml")
    document = documents.loads(TEXT, file)
    assert document.file == file
    assert document.location(["links", "base", "xyz"]) == Location(file, 7, 10)
    assert not (tmp_path / "later.rodl.yaml").exists()


def test_invalid_syntax_is_a_located_diagnostic(tmp_path):
    file, d = refusal(tmp_path, "a:\n  b: 1\n c: 2\n")
    assert d.code is catalogue.YAML_INVALID
    assert d.location == Location(file, 3, 2)
    assert "expected <block end>" in d.message


def test_duplicate_key_is_a_located_diagnostic(tmp_path):
    file, d = refusal(tmp_path, "name: arm\nmass: 1\nname: arm2\n")
    assert d.code is catalogue.YAML_INVALID
    assert d.location == Location(file, 3, 1)
    assert 'duplicate key "name"' in d.message


@pytest.mark.parametrize("text, line, column, what", [
    ("a: &x 1\nb: 2\n", 1, 4, "anchor '&x'"),
    ("a: 1\nb: [1, *x]\n", 2, 8, "alias '*x'"),
    ("a:\n  b: !degrees 90\n", 2, 6, "tag '!degrees'"),
    ("a: !!str 2\n", 1, 4, "tag '!!str'"),
])
def test_anchors_aliases_and_tags_are_refused(tmp_path, text, line, column, what):
    file, d = refusal(tmp_path, text)
    assert d.code is catalogue.YAML_UNSUPPORTED
    assert d.location == Location(file, line, column)
    assert d.message == f"{what}: anchors, aliases and tags are not supported"
    assert d.fix.message == "write the value itself; for an angle in degrees, write ${radians(90)}"


def test_an_expression_is_read_as_its_text(tmp_path):
    path = tmp_path / "doc.rodl.yaml"
    path.write_text("rpy: [0, '${-pi/4}', '${radians(120)}']\n", encoding="utf-8")
    assert documents.read(path).data["rpy"] == [0, "${-pi/4}", "${radians(120)}"]


@pytest.mark.parametrize("written, value", [
    ("on", "on"), ("yes", "yes"), ("off", "off"),
    ("012", 12), ("+12", 12), ("1e-5", 1e-5), ("1.", 1.0), (".5", 0.5), ("0o12", 10), ("0x1F", 31),
    (".inf", float("inf")), ("-.Inf", float("-inf")),
    ("True", True), ("FALSE", False), ("~", None), ("Null", None), ("", None), ("'012'", "012"),
])
def test_core_schema_scalars(written, value):
    assert documents.loads(f"a: {written}\n", "/r/doc.rodl.yaml").data["a"] == value


def test_nan_is_a_number():
    value = documents.loads("a: .NaN\n", "/r/doc.rodl.yaml").data["a"]
    assert isinstance(value, float) and value != value


@pytest.mark.parametrize("written", ["2026-11-26", "2026-11-26T10:00:00Z", "1_000", "1:20", "0b101", "+.5e3x",
                                     "y", "NO"])
def test_forms_outside_the_core_schema_are_texts(written):
    assert documents.loads(f"a: {written}\n", "/r/doc.rodl.yaml").data["a"] == written


def test_several_documents_are_invalid(tmp_path):
    file, d = refusal(tmp_path, "a: 1\n---\nb: 2\n")
    assert d.code is catalogue.YAML_INVALID
    assert d.location.file == file and d.location.line == 2


def test_a_text_not_utf8_is_invalid(tmp_path):
    file, d = refusal(tmp_path, b"a: \xff\n")
    assert d.code is catalogue.YAML_INVALID
    assert d.location == Location(file)
    assert d.message.startswith("not UTF-8")


def test_reading_errors_concern_the_whole_reading(tmp_path):
    _, d = refusal(tmp_path, "name: arm\nname: arm2\n")
    assert d.entries == ()


@pytest.mark.parametrize("text, line, column, value, quoted", [
    ("schema: 1\na: {file: package://vendor/arm.stl}\n", 2, 11, "package://vendor/arm.stl",
     "'package://vendor/arm.stl'"),
    ("schema: 1\na: [x:y, \"q:r\"]\n", 2, 5, "x:y", "'x:y'"),
    ("schema: 1\na:\n  b: {c: [d, e:f]}\n", 3, 14, "e:f", "'e:f'"),
    ("schema: 1\na: [C:\\dir]\n", 2, 5, "C:\\dir", "'C:\\dir'"),
])
def test_a_plain_text_with_a_colon_in_flow_style_warns(text, line, column, value, quoted):
    """FMT-29: older YAML readers refuse it; the warning says to quote it."""
    source = documents.loads(text, "/r/a.rodl.yaml")
    [warning] = source.warnings
    assert warning.code is catalogue.YAML_UNQUOTED_COLON
    assert warning.message == f"'{value}' has a ':' in a flow map or list, which older YAML readers refuse"
    assert warning.location == Location("/r/a.rodl.yaml", line, column)
    assert warning.fix.message == f"quote it: {quoted}"


def test_the_fix_of_a_colon_doubles_an_apostrophe():
    [warning] = documents.loads("schema: 1\na: [it's:x]\n", "/r/a.rodl.yaml").warnings
    assert warning.fix.message == "quote it: 'it''s:x'"


def test_a_colon_in_block_style_or_quoted_does_not_warn():
    text = 'schema: 1\na: package://vendor/arm.stl\nb: {c: "package://vendor/arm.stl"}\nd: ${frame:x}\n'
    assert documents.loads(text, "/r/a.rodl.yaml").warnings == []
