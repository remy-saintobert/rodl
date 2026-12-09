"""A registry read from folders: its files found below the roots, the top of each file checked, the entries
indexed by section and key, with located diagnostics that say what they concern (FMT-1, FMT-3, FMT-4, FMT-6,
FMT-7, FMT-8, FMT-11, FMT-12, FMT-13, FMT-14, FMT-15, FMT-17, FMT-18, FMT-20, FMT-26)."""
import os

import pytest

from rodl.diagnostics import DiagnosticsError, Entry, Location, Related, catalogue
from rodl.registry import SECTIONS, read

ARM = "schema: 1\ncomponents:\n  arm@1.0.0:\n    mass: 4.0\n"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def codes(registry):
    return [d.code for d in registry.diagnostics]


def keys(registry):
    return {section: sorted(entries) for section, entries in registry.entries.items() if entries}


# Reading

def test_entries_are_indexed_by_section_and_key(tmp_path):
    a = write(tmp_path / "a.rodl.yaml", ARM)
    write(tmp_path / "b.rodl.yaml", "schema: 1\ninstances:\n  cell:\n    assembly: cell@1.0.0\n")
    registry = read([tmp_path])
    assert registry.diagnostics == []
    assert set(registry.entries) == set(SECTIONS)
    arm = registry.entries["components"]["arm@1.0.0"]
    assert (arm.section, arm.key, arm.data["mass"]) == ("components", "arm@1.0.0", 4.0)
    assert arm.location == Location(str(a), 3, 3)
    assert arm.entry == Entry("components", "arm@1.0.0")
    assert registry.entries["instances"]["cell"].data["assembly"] == "cell@1.0.0"


def test_only_rodl_yaml_files_are_read(tmp_path):
    for name in ("a.yaml", "a.rodl.yml", "README.md", "a.rodl.yaml.bak"):
        write(tmp_path / name, "schema: 1\ncomponents:\n  other@1.0.0: {}\n")
    write(tmp_path / "b.rodl.yaml", ARM)
    registry = read([tmp_path])
    assert keys(registry) == {"components": ["arm@1.0.0"]}
    assert registry.diagnostics == []


def test_hidden_files_and_folders_are_not_read(tmp_path):
    write(tmp_path / ".a.rodl.yaml", "schema: 1\ncomponents:\n  a@1.0.0: {}\n")
    write(tmp_path / ".hidden" / "b.rodl.yaml", "schema: 1\ncomponents:\n  b@1.0.0: {}\n")
    write(tmp_path / "sub" / "c.rodl.yaml", "schema: 1\ncomponents:\n  c@1.0.0: {}\n")
    assert keys(read([tmp_path])) == {"components": ["c@1.0.0"]}


def test_a_hidden_root_is_read(tmp_path):
    write(tmp_path / ".robots" / "a.rodl.yaml", ARM)
    assert keys(read([tmp_path / ".robots"])) == {"components": ["arm@1.0.0"]}


def test_a_link_to_a_file_is_followed_and_located_where_found(tmp_path):
    target = write(tmp_path / "elsewhere" / "a.rodl.yaml", ARM)
    link = tmp_path / "root" / "link.rodl.yaml"
    link.parent.mkdir()
    link.symlink_to(target)
    registry = read([tmp_path / "root"])
    assert registry.diagnostics == []
    assert registry.entries["components"]["arm@1.0.0"].location == Location(str(link), 3, 3)


def test_a_link_to_a_folder_is_not_followed(tmp_path):
    write(tmp_path / "elsewhere" / "a.rodl.yaml", ARM)
    (tmp_path / "root").mkdir()
    (tmp_path / "root" / "sub").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    registry = read([tmp_path / "root"])
    assert keys(registry) == {}
    assert registry.diagnostics == []


def test_how_entries_are_split_means_nothing(tmp_path):
    write(tmp_path / "one" / "all.rodl.yaml",
          "schema: 1\ncomponents:\n  a@1.0.0: {mass: 1}\n  b@1.0.0: {mass: 2}\ninstances:\n  c: {x: 3}\n")
    write(tmp_path / "many" / "z.rodl.yaml", "schema: 1\ncomponents:\n  a@1.0.0: {mass: 1}\n")
    write(tmp_path / "many" / "deep" / "y.rodl.yaml", "schema: 1\ncomponents:\n  b@1.0.0: {mass: 2}\n")
    write(tmp_path / "many" / "x.rodl.yaml", "schema: 1\ninstances:\n  c: {x: 3}\n")
    one, many = read([tmp_path / "one"]), read([tmp_path / "many"])

    def data(registry):
        return {s: {k: dict(e.data) for k, e in entries.items()} for s, entries in registry.entries.items()}

    assert data(one) == data(many)
    assert one.diagnostics == many.diagnostics == []


def test_every_section_is_optional(tmp_path):
    write(tmp_path / "a.rodl.yaml", "schema: 1\n")
    registry = read([tmp_path])
    assert keys(registry) == {}
    assert registry.diagnostics == []


def test_each_section_has_its_own_names(tmp_path):
    write(tmp_path / "a.rodl.yaml", "schema: 1\ncomponents:\n  arm@1.0.0: {}\nassemblies:\n  arm@1.0.0: {}\n")
    registry = read([tmp_path])
    assert keys(registry) == {"components": ["arm@1.0.0"], "assemblies": ["arm@1.0.0"]}
    assert registry.diagnostics == []


def test_several_roots_are_one_registry(tmp_path):
    write(tmp_path / "r1" / "a.rodl.yaml", ARM)
    write(tmp_path / "r2" / "b.rodl.yaml", "schema: 1\nprofiles:\n  sim@1.0.0: {}\n")
    assert keys(read([tmp_path / "r1", str(tmp_path / "r2")])) == {"components": ["arm@1.0.0"],
                                                                     "profiles": ["sim@1.0.0"]}


# Defined twice

def test_an_entry_defined_twice_is_located_at_both(tmp_path):
    a = write(tmp_path / "a.rodl.yaml", ARM)
    b = write(tmp_path / "b.rodl.yaml", "schema: 1\n\ncomponents:\n  arm@1.0.0:\n    mass: 4.0\n")
    registry = read([tmp_path])
    [d] = registry.diagnostics
    assert d.code is catalogue.REGISTRY_DEFINED_TWICE
    assert d.message == "components 'arm@1.0.0' is defined 2 times"
    assert d.location == Location(str(a), 3, 3)
    assert d.also == (Related(Location(str(b), 4, 3), "also defined here"),)
    assert d.entries == (Entry("components", "arm@1.0.0"),)
    assert d.notes == ()
    assert d.fix.message == "keep one: files never override each other; a change is a new version"
    assert registry.entries["components"]["arm@1.0.0"].source.file == str(a)


def test_three_definitions_are_one_diagnostic(tmp_path):
    for name in ("a", "b", "c"):
        write(tmp_path / f"{name}.rodl.yaml", ARM)
    [d] = read([tmp_path]).diagnostics
    assert d.message == "components 'arm@1.0.0' is defined 3 times"
    assert [r.location.file for r in d.also] == [str(tmp_path / "b.rodl.yaml"), str(tmp_path / "c.rodl.yaml")]


def nested_roots(tmp_path):
    a = write(tmp_path / "r" / "sub" / "a.rodl.yaml", ARM)
    return [tmp_path / "r", tmp_path / "r" / "sub"], a


def link_in_its_root(tmp_path):
    a = write(tmp_path / "r" / "models" / "a.rodl.yaml", ARM)
    (tmp_path / "r" / "link.rodl.yaml").symlink_to(a)
    return [tmp_path / "r"], a


@pytest.mark.parametrize("layout", [nested_roots, link_in_its_root])
def test_the_same_file_reached_twice_defines_its_entries_twice(tmp_path, layout):
    roots, real = layout(tmp_path)
    [d] = read(roots).diagnostics
    assert d.code is catalogue.REGISTRY_DEFINED_TWICE
    assert len(d.also) == 1
    assert d.notes == (f"both paths are the same file {os.path.realpath(real)}: "
                       "two roots overlap, or a link points into its own root",)
    assert d.fix.message == "give roots that do not overlap, or remove the link"


def test_two_files_alike_are_not_the_same_file(tmp_path):
    write(tmp_path / "a.rodl.yaml", ARM)
    write(tmp_path / "b.rodl.yaml", ARM)
    [d] = read([tmp_path]).diagnostics
    assert d.notes == ()
    assert d.fix.message.startswith("keep one")


# The top of a file

@pytest.mark.parametrize("text, found, line, column", [
    ("", "nothing", None, None), ("# only a comment\n", "nothing", None, None), ("- a\n", "a list", 1, 1),
    ("text\n", "a text", None, None), ("3\n", "a number", None, None), ("true\n", "a boolean", None, None),
])
def test_a_file_is_a_map(tmp_path, text, found, line, column):
    a = write(tmp_path / "a.rodl.yaml", text)
    [d] = read([tmp_path]).diagnostics
    assert d.code is catalogue.FILE_NOT_A_MAP
    assert d.message == f"a file is a map of fields: found {found}"
    assert d.location == Location(str(a), line, column)
    assert d.entries == ()


def test_schema_is_required(tmp_path):
    a = write(tmp_path / "a.rodl.yaml", "# an arm\ncomponents:\n  arm@1.0.0: {}\n")
    registry = read([tmp_path])
    [d] = registry.diagnostics
    assert d.code is catalogue.FILE_UNSUPPORTED_SCHEMA
    assert d.message == "no 'schema': expected 'schema: 1'"
    assert d.location == Location(str(a), 2, 1)
    assert keys(registry) == {}


@pytest.mark.parametrize("value", ["2", "0", "'1'", "1.0", "true"])
def test_schema_other_than_1(tmp_path, value):
    a = write(tmp_path / "a.rodl.yaml", f"colour: red\nschema: {value}\ncomponents:\n  arm: {{}}\n")
    registry = read([tmp_path])
    [d] = registry.diagnostics
    assert d.code is catalogue.FILE_UNSUPPORTED_SCHEMA
    assert d.message == f"unsupported schema {value}: expected 'schema: 1'"
    assert d.location == Location(str(a), 2, 9)
    assert d.entries == ()
    assert keys(registry) == {}


def test_an_unknown_field_is_an_error(tmp_path):
    a = write(tmp_path / "a.rodl.yaml", "schema: 1\ncomponent:\n  x@1.0.0: {}\ncolour: red\n"
                                         "instances:\n  cell: {}\n")
    registry = read([tmp_path])
    near, far = registry.diagnostics
    assert near.code is far.code is catalogue.FILE_UNKNOWN_FIELD
    assert near.message == "unknown field 'component'"
    assert near.location == Location(str(a), 2, 1)
    assert near.fix.message == "did you mean 'components'?"
    assert far.message == "unknown field 'colour'"
    assert far.fix is None
    assert near.entries == far.entries == ()
    assert keys(registry) == {"instances": ["cell"]}


@pytest.mark.parametrize("text, found", [
    ("components:\n", "nothing"), ("components: []\n", "a list"), ("components: arm\n", "a text"),
])
def test_a_section_is_a_map(tmp_path, text, found):
    a = write(tmp_path / "a.rodl.yaml", "schema: 1\n" + text)
    [d] = read([tmp_path]).diagnostics
    assert d.code is catalogue.FILE_INVALID_SECTION
    assert d.message == f"'components' is a map of entries: found {found}"
    assert d.location == Location(str(a), 2, 1)
    assert d.entries == ()


@pytest.mark.parametrize("section", ["components", "assemblies", "drivers", "profiles"])
@pytest.mark.parametrize("key, message", [
    ("arm", "'arm' is not a reference"),
    ("arm@1.0", "'1.0' is not a version"),
    ("arm@^1.0.0", "'^1.0.0' is not a version"),
    ("5e@1.0.0", "'5e@1.0.0' is not a reference"),
    ("1.0", "'1.0' is not a reference"),
])
def test_keys_of_versioned_sections_are_references(tmp_path, section, key, message):
    a = write(tmp_path / "a.rodl.yaml", f"schema: 1\n{section}:\n  good@1.0.0: {{}}\n  {key}: {{}}\n")
    registry = read([tmp_path])
    [d] = registry.diagnostics
    assert d.code is catalogue.REGISTRY_INVALID_KEY
    assert d.message.startswith(message)
    assert d.location == Location(str(a), 4, 3)
    assert d.entries == ()
    assert keys(registry) == {section: ["good@1.0.0"]}


@pytest.mark.parametrize("section", ["instances", "deployments"])
@pytest.mark.parametrize("key", ["cell@1.0.0", "_cell", "1", "true"])
def test_keys_of_instances_and_deployments_are_names(tmp_path, section, key):
    write(tmp_path / "a.rodl.yaml", f"schema: 1\n{section}:\n  {key}: {{}}\n")
    [d] = read([tmp_path]).diagnostics
    assert d.code is catalogue.REGISTRY_INVALID_KEY
    assert d.message == (f"'{key}' is not a name: an entry of {section} is named, without version; "
                         "a name starts with a letter, then letters, digits, '_' or '-'")


@pytest.mark.parametrize("section, key, message", [
    ("components", "1.10", "'1.10' is not a reference"),
    ("components", "0x1F", "'0x1F' is not a reference"),
    ("instances", "~", "'null' is not a name"),
    ("instances", "null", "'null' is not a name"),
    ("instances", "1.10", "'1.10' is not a name"),
    ("instances", "TRUE", "'TRUE' is not a name"),
])
def test_a_key_that_is_not_a_text_is_quoted_as_written(tmp_path, section, key, message):
    a = write(tmp_path / "a.rodl.yaml", f"schema: 1\n{section}:\n  {key}: {{}}\n")
    [d] = read([tmp_path]).diagnostics
    assert d.code is catalogue.REGISTRY_INVALID_KEY
    assert d.message.startswith(message + ":")
    assert d.location == Location(str(a), 3, 3)


def test_a_complex_key_is_quoted_whole(tmp_path):
    write(tmp_path / "a.rodl.yaml", "schema: 1\ninstances:\n  ? [1, 2]\n  : {}\n")
    [d] = read([tmp_path]).diagnostics
    assert d.message.startswith("'[1, 2]' is not a name:")


# Errors of reading

def test_a_yaml_error_is_in_the_result(tmp_path):
    write(tmp_path / "a.rodl.yaml", "schema: 1\nschema: 1\n")
    write(tmp_path / "b.rodl.yaml", ARM)
    registry = read([tmp_path])
    assert codes(registry) == [catalogue.YAML_INVALID]
    assert keys(registry) == {"components": ["arm@1.0.0"]}


def test_a_broken_link_is_unreadable(tmp_path):
    link = tmp_path / "a.rodl.yaml"
    link.symlink_to(tmp_path / "missing.rodl.yaml")
    [d] = read([tmp_path]).diagnostics
    assert d.code is catalogue.FILE_UNREADABLE
    assert d.message.startswith("cannot read: ")
    assert d.location == Location(str(link))
    assert d.entries == ()


@pytest.mark.skipif(os.geteuid() == 0, reason="root reads anything")
def test_an_unreadable_file_or_folder_is_unreadable(tmp_path):
    file = write(tmp_path / "a.rodl.yaml", ARM)
    folder = tmp_path / "b"
    write(folder / "b.rodl.yaml", "schema: 1\ninstances:\n  b: {}\n")
    write(tmp_path / "c.rodl.yaml", "schema: 1\ninstances:\n  c: {}\n")
    os.chmod(file, 0)
    os.chmod(folder, 0)
    try:
        registry = read([tmp_path])
    finally:
        os.chmod(file, 0o644)
        os.chmod(folder, 0o755)
    assert [(d.code, d.message, d.location, d.entries) for d in registry.diagnostics] == [
        (catalogue.FILE_UNREADABLE, "cannot read: Permission denied", Location(str(file)), ()),
        (catalogue.FILE_UNREADABLE, "cannot read: Permission denied", Location(str(folder)), ())]
    assert keys(registry) == {"instances": ["c"]}


def test_a_missing_root(tmp_path):
    write(tmp_path / "r" / "a.rodl.yaml", ARM)
    registry = read([tmp_path / "missing", tmp_path / "r"])
    [d] = registry.diagnostics
    assert d.code is catalogue.REGISTRY_ROOT_NOT_FOUND
    assert d.message == f"root '{tmp_path / 'missing'}' does not exist"
    assert d.location == Location(str(tmp_path / "missing"))
    assert keys(registry) == {"components": ["arm@1.0.0"]}


def test_a_root_that_is_a_file(tmp_path):
    a = write(tmp_path / "a.rodl.yaml", ARM)
    [d] = read([a]).diagnostics
    assert d.code is catalogue.REGISTRY_ROOT_NOT_FOUND
    assert d.message == f"root '{a}' is not a folder"


def test_a_relative_root_is_made_absolute(tmp_path, monkeypatch):
    write(tmp_path / "r" / "a.rodl.yaml", ARM)
    monkeypatch.chdir(tmp_path)
    arm = read(["r"]).entries["components"]["arm@1.0.0"]
    assert arm.source.file == str(tmp_path / "r" / "a.rodl.yaml")
    assert arm.location == Location(str(tmp_path / "r" / "a.rodl.yaml"), 3, 3)


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_the_first_root_given_holds_the_entry_defined_twice(tmp_path, order):
    for name in "ab":
        write(tmp_path / name / "arm.rodl.yaml", ARM)
    first, second = (tmp_path / name / "arm.rodl.yaml" for name in order)
    registry = read([tmp_path / name for name in order])
    [d] = registry.diagnostics
    assert d.code is catalogue.REGISTRY_DEFINED_TWICE
    assert d.location == Location(str(first), 3, 3)
    assert d.also == (Related(Location(str(second), 3, 3), "also defined here"),)
    assert registry.entries["components"]["arm@1.0.0"].source.file == str(first)


# Scope of errors (FMT-26)

def test_errors_of_a_file_concern_every_entry(tmp_path):
    write(tmp_path / "a.rodl.yaml", "schema: 1\ncomponents:\n  bad: {}\n")
    write(tmp_path / "b.rodl.yaml", "schema: 1\ncomponents:\n  other@1.0.0: {}\n")
    registry = read([tmp_path])
    asked = [Entry("components", "other@1.0.0")]
    assert [d.code for d in registry.errors(asked)] == [catalogue.REGISTRY_INVALID_KEY]
    assert not registry.ok(asked)


def test_defined_twice_concerns_only_its_entry(tmp_path):
    write(tmp_path / "a.rodl.yaml", ARM)
    write(tmp_path / "b.rodl.yaml", ARM + "  gripper@1.0.0: {}\n")
    registry = read([tmp_path])
    gripper, arm = [Entry("components", "gripper@1.0.0")], [Entry("components", "arm@1.0.0")]
    assert registry.errors(gripper) == [] and registry.ok(gripper)
    assert [d.code for d in registry.errors(arm)] == [catalogue.REGISTRY_DEFINED_TWICE]
    assert registry.errors() == registry.diagnostics and not registry.ok()


def test_raise_for_errors(tmp_path):
    write(tmp_path / "good" / "a.rodl.yaml", ARM)
    read([tmp_path / "good"]).raise_for_errors()
    write(tmp_path / "bad" / "a.rodl.yaml", "schema: 3\n")
    bad = read([tmp_path / "bad"])
    with pytest.raises(DiagnosticsError) as error:
        bad.raise_for_errors()
    assert error.value.diagnostics == bad.errors()


def test_a_colon_in_flow_style_warns_and_the_entry_is_read(tmp_path):
    """FMT-29: a warning of the reading; the file is read."""
    (tmp_path / "a.rodl.yaml").write_text(
        "schema: 1\ncomponents:\n  part@1.0.0:\n    links: {body: {visuals: {s: {geometry: {mesh: {file: package://v/a.stl}}}}}}\n")
    registry = read([str(tmp_path)])
    assert [d.code for d in registry.diagnostics] == [catalogue.YAML_UNQUOTED_COLON]
    assert "part@1.0.0" in registry.entries["components"]
