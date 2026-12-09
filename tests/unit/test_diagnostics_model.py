"""Diagnostics carry a catalogued code, a severity, locations and what they concern (DIA-1, DIA-4)."""
import re

import pytest

from rodl.diagnostics import CATALOGUE, Code, Diagnostic, Entry, Fix, Location, Related, Severity, catalogue


def test_severity_comes_from_the_code():
    d = Diagnostic(catalogue.YAML_INVALID, "boom")
    assert d.severity is Severity.ERROR is catalogue.YAML_INVALID.severity


def test_code_outside_the_catalogue_is_refused():
    rogue = Code("yaml.rogue", Severity.ERROR, "Not catalogued.")
    with pytest.raises(ValueError, match="yaml.rogue"):
        Diagnostic(rogue, "boom")


def test_catalogue_names_are_readable_and_unique():
    names = [c.name for c in CATALOGUE.values()]
    assert len(names) == len(set(names))
    for name in names:
        assert re.fullmatch(r"[a-z]+\.[a-z]+(-[a-z]+)*", name), name


def test_diagnostic_holds_location_also_entries_notes_and_fix():
    where = Location("/r/a.rodl.yaml", line=3, column=5)
    other = Related(Location("/r/b.rodl.yaml", line=7, column=3), "also defined here")
    entry = Entry("components", "arm@1.0.0")
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=where, also=(other,), entries=(entry,),
                   notes=("a note",), fix=Fix("remove one"))
    assert (d.location, d.also, d.entries, d.notes, d.fix) == (
        where, (other,), (entry,), ("a note",), Fix("remove one"))


def test_defaults_concern_the_whole_reading():
    d = Diagnostic(catalogue.YAML_INVALID, "boom")
    assert (d.location, d.also, d.entries, d.notes, d.fix) == (None, (), (), (), None)
