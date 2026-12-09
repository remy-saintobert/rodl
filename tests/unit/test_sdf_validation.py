"""Optional SDFormat validation and YAML source locations (GZ-20 to GZ-22, GZ-24, BND-2)."""
import sys
from pathlib import Path

import pytest

from rodl.diagnostics import Severity
from rodl.execution.files import files
from rodl.execution.profiles import deployment
from rodl.registry import read

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/registry"
PROFILE = """\
schema: 1
profiles:
  validated@1.0.0:
    extends: picking_cell_gazebo@1.0.0
    assembly: picking_cell@^1.0.0
    simulator:
      sdf:
        link:
          "@name": "${link:wrist_camera/body}"
          {rule}
deployments:
  validated:
    instance: cell_07
    profile: validated@1.0.0
"""


def generated(name, extra=()):
    run, found = deployment(read([EXAMPLES, *extra]), name)
    assert run is not None, found
    return files(run, lambda node: node.value, lambda place, path: path, "controllers.yaml")


def validation_rule(tmp_path, rule):
    pytest.importorskip("sdformat14")
    (tmp_path / "rule.rodl.yaml").write_text(PROFILE.replace("{rule}", rule), encoding="utf-8")
    return generated("validated", [tmp_path])


def test_sdf_is_written_with_a_warning_when_sdformat_is_unavailable(monkeypatch):
    monkeypatch.setitem(sys.modules, "sdformat14", None)
    out, found = generated("cell_07_gazebo")
    assert "robot.sdf" in out
    [note] = found
    assert (note.code.name, note.severity) == ("sdf.not-validated", Severity.WARNING)
    assert generated("cell_07_real")[1] == []


def test_unknown_element_is_a_warning_at_the_yaml_value(tmp_path):
    out, found = validation_rule(tmp_path, "gravtiy: true")
    assert "robot.sdf" in out
    [warning] = found
    assert (warning.code.name, warning.severity) == ("sdf.unrecognized-element", Severity.WARNING)
    assert "gravtiy" in warning.message
    assert warning.location.file == str(tmp_path / "rule.rodl.yaml")
    assert warning.location.line == 10


def test_bad_element_value_stops_generation_at_its_yaml_line(tmp_path):
    out, found = validation_rule(tmp_path, "gravity: wrong")
    assert out == {}
    [error] = found
    assert (error.code.name, error.severity) == ("sdf.invalid", Severity.ERROR)
    assert "gravity" in error.message
    assert error.location.file == str(tmp_path / "rule.rodl.yaml")
    assert error.location.line == 10


def test_bad_sensor_type_is_located_at_the_yaml_sensor(tmp_path):
    out, found = validation_rule(tmp_path, "sensor: {'@name': wrong, '@type': cameraa}")
    assert out == {}
    [error] = found
    assert (error.code.name, error.severity) == ("sdf.invalid", Severity.ERROR)
    assert "cameraa" in error.message
    assert error.location.file == str(tmp_path / "rule.rodl.yaml")
    assert error.location.line == 10


def test_non_xml_characters_are_rejected_without_sdformat(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "sdformat14", None)
    (tmp_path / "rule.rodl.yaml").write_text(
        PROFILE.replace("{rule}", r'gravity: "bad\u0001"'), encoding="utf-8")
    out, found = generated("validated", [tmp_path])
    assert out == {}
    [error] = found
    assert (error.code.name, error.severity) == ("sdf.invalid-content", Severity.ERROR)
    assert error.location.file == str(tmp_path / "rule.rodl.yaml")
    assert error.location.line == 10


def test_native_camera_type_spelling_is_preserved(tmp_path):
    out, found = validation_rule(tmp_path, "sensor: {'@name': added, '@type': depth, camera: {}}")
    assert found == []
    assert 'type="depth"' in out["robot.sdf"]
