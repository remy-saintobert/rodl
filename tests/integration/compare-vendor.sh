#!/usr/bin/env bash
# CMP-8, CMP-11, BND-9. Validate the nominal description against the vendor xacro.
set -eo pipefail
root="$(cd "$(dirname "$0")/../.." && pwd)"
scratch="$(mktemp -d)"
trap 'rm -rf "$scratch"' EXIT
cd "$scratch"
cp -r "$root/examples/real_robot/registry" registry
xacro "$root/tests/integration/fixtures/vendor_cell.urdf.xacro" > vendor.urdf
RODL_STANDARD_REGISTRY="$root/ros/rodl_descriptions/registry" PYTHONPATH="$root/src:${PYTHONPATH:-}" python3 - <<'PY'
from os import environ
from pathlib import Path
from ruamel.yaml import YAML

from rodl.bundle import generate_bundle
from rodl.registry import read

source = Path("registry/cell.rodl.yaml")
yaml = YAML()
data = yaml.load(source.read_text())
data["instances"]["ur5e_03"].pop("mounts", None)
with source.open("w") as stream:
    yaml.dump(data, stream)
generate_bundle(read(["registry", environ["RODL_STANDARD_REGISTRY"]]), "ur_cell", instances=["ur5e_03"]).write("bundles")
PY
check_urdf bundles/ur_cell/instances/ur5e_03.urdf
python3 "$root/tests/integration/compare_vendor_urdf.py" vendor.urdf bundles/ur_cell/instances/ur5e_03.urdf
