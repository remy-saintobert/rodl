"""Diagnostics read in a terminal and as JSON (DIA-2)."""
import json
import os

from rodl.diagnostics import Diagnostic, Entry, Fix, Location, Related, catalogue, render_json, render_text


def test_text_shows_code_location_source_line_notes_and_fix(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.rodl.yaml").write_text("schema: 1\ncomponents:\n  arm@1.0.0:\n")
    d = Diagnostic(catalogue.YAML_INVALID, "something is wrong",
                   location=Location(str(tmp_path / "a.rodl.yaml"), line=3, column=3),
                   notes=("first note",), fix=Fix("do this instead"))
    assert render_text(d) == "\n".join([
        "error[yaml.invalid]: something is wrong",
        "  --> a.rodl.yaml:3:3",
        "   |",
        " 3 |   arm@1.0.0:",
        "   |",
        "  = first note",
        "  = help: do this instead",
    ])


def test_text_shows_each_also_place_with_its_label_and_source_line(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.rodl.yaml").write_text("schema: 1\ncomponents:\n  arm@1.0.0:\n")
    (tmp_path / "b.rodl.yaml").write_text("schema: 1\n\n\n\n\ncomponents:\n  arm@1.0.0:\n")
    d = Diagnostic(catalogue.YAML_INVALID, "components 'arm@1.0.0' is defined twice",
                   location=Location(str(tmp_path / "a.rodl.yaml"), 3, 3),
                   also=(Related(Location(str(tmp_path / "b.rodl.yaml"), 7, 3), "also defined here"),),
                   fix=Fix("remove one of them"))
    assert render_text(d) == "\n".join([
        "error[yaml.invalid]: components 'arm@1.0.0' is defined twice",
        "  --> a.rodl.yaml:3:3",
        "   |",
        " 3 |   arm@1.0.0:",
        "   |",
        "  --> b.rodl.yaml:7:3: also defined here",
        "   |",
        " 7 |   arm@1.0.0:",
        "   |",
        "  = help: remove one of them",
    ])


def test_text_also_place_without_source_shows_its_location_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    d = Diagnostic(catalogue.YAML_INVALID, "boom",
                   also=(Related(Location(str(tmp_path / "missing.rodl.yaml"), 2, 1), "also here"),))
    assert render_text(d) == "error[yaml.invalid]: boom\n  --> missing.rodl.yaml:2:1: also here"


def test_text_without_location_has_header_and_notes_only():
    d = Diagnostic(catalogue.YAML_INVALID, "boom", notes=("why",))
    assert render_text(d) == "error[yaml.invalid]: boom\n  = why"


def test_text_without_readable_source_keeps_the_location(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location(str(tmp_path / "missing.rodl.yaml"), 7))
    assert render_text(d) == "error[yaml.invalid]: boom\n  --> missing.rodl.yaml:7"


def test_installed_files_are_shown_from_their_package(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    installed = os.path.join("/opt/ros/jazzy/share", "acme_rodl", "arm.rodl.yaml")
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location(installed, 12, 4))
    assert "  --> acme_rodl/arm.rodl.yaml:12:4" in render_text(d, prefixes=("/opt/ros/humble", "/opt/ros/jazzy"))


def test_a_share_folder_outside_the_prefixes_is_not_shortened(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    inside = str(tmp_path / "work" / "share" / "robots" / "a.rodl.yaml")
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location(inside, 1))
    assert "  --> work/share/robots/a.rodl.yaml:1" in render_text(d)
    outside = "/home/me/share/robots/a.rodl.yaml"
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location(outside, 1))
    assert f"  --> {outside}:1" in render_text(d, prefixes=("/opt/ros/jazzy",))


def test_files_outside_the_working_directory_are_shown_absolute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location("/elsewhere/x.rodl.yaml", 1))
    assert "  --> /elsewhere/x.rodl.yaml:1" in render_text(d)


def test_json_is_versioned_and_complete():
    d = Diagnostic(catalogue.YAML_INVALID, "boom", location=Location("/r/a.rodl.yaml", 2, 3),
                   also=(Related(Location("/r/b.rodl.yaml", 4, 1), "also defined here"),),
                   entries=(Entry("components", "arm@1.0.0"),), notes=("n",), fix=Fix("f"))
    assert json.loads(render_json([d])) == {
        "format": 1,
        "diagnostics": [{
            "severity": "error",
            "code": "yaml.invalid",
            "message": "boom",
            "location": {"file": "/r/a.rodl.yaml", "line": 2, "column": 3},
            "also": [{"location": {"file": "/r/b.rodl.yaml", "line": 4, "column": 1},
                      "label": "also defined here"}],
            "entries": [{"section": "components", "key": "arm@1.0.0"}],
            "notes": ["n"],
            "fix": {"message": "f"},
        }],
    }


def test_json_without_location_or_fix_uses_null():
    out = json.loads(render_json([Diagnostic(catalogue.YAML_INVALID, "boom")]))["diagnostics"][0]
    assert out["location"] is None and out["fix"] is None and out["also"] == [] and out["entries"] == []
