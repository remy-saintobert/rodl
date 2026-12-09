"""Names, versions of three numbers, exact references and the ranges ^ ~ (FMT-18, FMT-20, FMT-24)."""
import pytest

from rodl.versions import Range, Ref, Version, is_name


def test_parse_version():
    v = Version.parse("1.2.3")
    assert (v.major, v.minor, v.patch) == (1, 2, 3)
    assert str(v) == "1.2.3"


@pytest.mark.parametrize("text", [
    "1", "1.2", "1.2.3.4", "01.2.3", "1.02.3", "1.2.03", "v1.2.3", " 1.2.3", "1.2.3-",
    "1.2.3+", "1.2.3-01", "1.2.3-a..b", "1.2.3-a_b", "-1.2.3", "1.2.x", "",
    "1.2.3-rc1", "1.2.3+b", "1.0.0-alpha.1+exp",
])
def test_refuse_invalid_versions(text):
    with pytest.raises(ValueError, match="is not a version: expected MAJOR.MINOR.PATCH, three numbers without suffix"):
        Version.parse(text)


def test_versions_are_ordered_as_numbers():
    texts = ["0.0.1", "0.1.0", "1.0.0", "1.9.0", "1.10.0", "2.0.0", "10.0.0"]
    versions = [Version.parse(t) for t in texts]
    assert sorted(reversed(versions)) == versions


def test_parse_reference():
    ref = Ref.parse("ur5e@1.2.3")
    assert ref.name == "ur5e" and ref.version == Version.parse("1.2.3")
    assert str(ref) == "ur5e@1.2.3"


@pytest.mark.parametrize("text", [
    "ur5e", "ur5e@", "@1.2.3", "ur5e@1.2", "ur5e@^1.2.3", "ur.5e@1.2.3", "5e@1.2.3",
    "ur 5e@1.2.3", "a@b@1.2.3",
])
def test_refuse_invalid_references(text):
    with pytest.raises(ValueError):
        Ref.parse(text)


def test_reference_error_explains_the_expected_form():
    with pytest.raises(ValueError, match=r"name@MAJOR\.MINOR\.PATCH"):
        Ref.parse("ur5e")


@pytest.mark.parametrize("text, expected", [
    ("ur5e", True), ("a", True), ("base_link", True), ("left-arm", True), ("A1", True),
    ("5e", False), ("_a", False), ("-a", False), ("a.b", False), ("a b", False), ("a@b", False), ("", False),
])
def test_names(text, expected):
    assert is_name(text) is expected


@pytest.mark.parametrize("text, operator", [("arm@1.1.0", ""), ("arm@^1.1.0", "^"), ("arm@~1.1.0", "~")])
def test_parse_range(text, operator):
    r = Range.parse(text)
    assert (r.name, r.operator, r.version) == ("arm", operator, Version.parse("1.1.0"))
    assert str(r) == text


@pytest.mark.parametrize("text", [
    "arm", "arm@^", "arm@^1.2", "arm@>=1.0.0", "arm@^1.2.3-rc1", "arm@^^1.0.0", "arm@ ^1.0.0", "5e@^1.0.0",
])
def test_refuse_invalid_ranges(text):
    with pytest.raises(ValueError, match="is not a reference or a range: expected name@MAJOR.MINOR.PATCH, "
                                         r"name@\^MAJOR.MINOR.PATCH or name@~MAJOR.MINOR.PATCH"):
        Range.parse(text)


@pytest.mark.parametrize("wanted, version, expected", [
    ("^1.1.0", "1.1.0", True), ("^1.1.0", "1.9.9", True), ("^1.1.0", "1.0.9", False), ("^1.1.0", "2.0.0", False),
    ("^0.2.0", "0.2.5", True), ("^0.2.0", "0.3.0", False), ("^0.2.0", "0.1.9", False),
    ("^0.0.3", "0.0.3", True), ("^0.0.3", "0.0.4", False),
    ("~1.1.0", "1.1.7", True), ("~1.1.0", "1.2.0", False), ("~1.1.0", "1.0.0", False),
    ("~0.2.3", "0.2.9", True), ("~0.2.3", "0.3.0", False), ("~0.2.3", "0.2.2", False),
    ("1.1.0", "1.1.0", True), ("1.1.0", "1.1.1", False), ("1.1.0", "1.0.0", False),
])
def test_fits(wanted, version, expected):
    assert Range.parse(f"arm@{wanted}").fits(Ref.parse(f"arm@{version}")) is expected


def test_a_range_fits_only_its_name():
    assert not Range.parse("arm@^1.0.0").fits(Ref.parse("gripper@1.0.0"))
