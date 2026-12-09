"""Generated schemas reflect the RODL source and bundle contracts (FMT-2, FMT-6, CMP-1 to CMP-3, BND-10 to BND-20)."""
import json
from pathlib import Path

import jsonschema
import pytest
from ruamel.yaml import YAML

from rodl.schemas import drivers_schema, source_schema

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("filename, schema", [("source.schema.json", source_schema), ("drivers.schema.json", drivers_schema)])
def test_schema_artifact_is_current(filename, schema):
    path = ROOT / "docs/spec" / filename
    assert path.read_text() == json.dumps(schema(), indent=2) + "\n"


def test_source_examples_and_strict_structure():
    schema = source_schema()
    jsonschema.Draft7Validator.check_schema(schema)
    yaml = YAML(typ="safe")
    for path in (ROOT / "examples").rglob("*.rodl.yaml"):
        jsonschema.validate(yaml.load(path.read_text()), schema)
    with pytest.raises(jsonschema.ValidationError) as typo:
        jsonschema.validate({"schema": 1, "components": {"x@1.0.0": {"links": {"base": {"typo": 1}}}}}, schema)
    assert "'typo'" in typo.value.message
    with pytest.raises(jsonschema.ValidationError) as deployment:
        jsonschema.validate({"schema": 1, "deployments": {"x": {"instance": "unit"}}}, schema)
    assert list(deployment.value.absolute_path)[:2] == ["deployments", "x"]


# JSON Schema reads 1.0 as the integer 1: only rodl refuses it (test_registry_index.py).
@pytest.mark.parametrize("value", [2, 0, "1", True])
def test_source_schema_requires_schema_1(value):
    with pytest.raises(jsonschema.ValidationError) as err:
        jsonschema.validate({"schema": value}, source_schema())
    assert list(err.value.absolute_path) == ["schema"]


def test_driver_examples_and_required_fields():
    schema = drivers_schema()
    jsonschema.Draft7Validator.check_schema(schema)
    yaml = YAML(typ="safe")
    for path in (ROOT / "examples/bundle").rglob("drivers.yaml"):
        value = yaml.load(path.read_text())
        jsonschema.validate(value, schema)
        del value["ros2_control"]
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(value, schema)


@pytest.mark.parametrize("geometry", [{}, {"box": {}}])
def test_replacement_geometry_must_be_complete(geometry):
    instance = {"version": "1.0.0", "assembly": "rig@1.0.0",
                "mounts": {"main": {"links": {"base": {"visuals": {"v": {"geometry": geometry}}}}}}}
    with pytest.raises(jsonschema.ValidationError) as err:
        jsonschema.validate({"schema": 1, "instances": {"x": instance}}, source_schema())
    assert "geometry" in err.value.absolute_path
