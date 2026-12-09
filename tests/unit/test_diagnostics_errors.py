"""An exception for callers who prefer exceptions to diagnostics in results (decision kept: results carry
diagnostics, exceptions for bugs only)."""
from rodl.diagnostics import Diagnostic, DiagnosticsError, Location, catalogue, render_text


def test_diagnostics_error_holds_and_renders_every_diagnostic():
    first = Diagnostic(catalogue.YAML_INVALID, "first", location=Location("/r/a.rodl.yaml", 1, 1))
    second = Diagnostic(catalogue.YAML_UNSUPPORTED, "second", location=Location("/r/b.rodl.yaml", 2, 1))
    error = DiagnosticsError([first, second])
    assert error.diagnostics == [first, second]
    assert str(error) == render_text(first) + "\n\n" + render_text(second)


def test_diagnostics_error_shows_installed_files_from_their_package():
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location("/opt/ros/jazzy/share/arm/a.rodl.yaml", 1))
    error = DiagnosticsError([d], prefixes=("/opt/ros/jazzy",))
    assert str(error) == render_text(d, prefixes=("/opt/ros/jazzy",))
    assert "  --> arm/a.rodl.yaml:1" in str(error)
