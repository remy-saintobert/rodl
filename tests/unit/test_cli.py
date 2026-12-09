"""CLI source selection, output, launcher-independent generation and diagnostics (FMT-9 to FMT-11, FMT-22, FMT-26, FMT-27, ASM-15, PRF-9, PRF-11, RES-1, BND-1 to BND-7, BND-12, GZ-16, DIA-1 to DIA-4, PKG-1, FMT-28, BND-31)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/registry"


def command(*args, cwd=None, env=None):
    return subprocess.run([sys.executable, "-m", "rodl", *map(str, args)], cwd=cwd,
                          env=env, capture_output=True, text=True)


def test_generate_selected_deployment(tmp_path):
    result = command("generate", "--registry", EXAMPLES, "--package", "factory", "--output", tmp_path,
                     "--deployment", "cell_07_real", "--format", "json")
    assert result.returncode == 0, result.stderr
    output = Path(result.stdout.strip())
    assert output == tmp_path / "factory"
    assert (output / "deployments/cell_07_real/robot.urdf").is_file()
    assert not (output / "deployments/cell_07_gazebo").exists()
    assert json.loads(result.stderr) == {"format": 1, "diagnostics": []}


def test_missing_deployment_preserves_destination(tmp_path):
    output = tmp_path / "factory"
    output.mkdir()
    (output / "keep").touch()
    result = command("generate", "--registry", EXAMPLES, "--package", "factory", "--output", tmp_path,
                     "--deployment", "absent", "--format", "json")
    assert result.returncode == 1
    assert "entry.not-found" in result.stderr
    assert result.stdout == ""
    assert list(output.iterdir()) == [output / "keep"]


@pytest.mark.parametrize("form", ["text", "json", "github", "gitlab"])
def test_check_prints_the_requested_diagnostic_format(tmp_path, form):
    registry = tmp_path / "registry"
    registry.mkdir()
    (registry / "bad.rodl.yaml").write_text("schema: 3\n")
    result = command("check", "--registry", registry, "--format", form, cwd=tmp_path)
    assert result.returncode == 1
    assert result.stdout == ""
    code = "file.unsupported-schema"
    if form == "github":
        assert f"::error file=registry/bad.rodl.yaml,line=1,col=9,title={code}::" in result.stderr
    elif form == "gitlab":
        issue, = json.loads(result.stderr)
        assert issue["check_name"] == code
        assert issue["location"] == {"path": "registry/bad.rodl.yaml", "lines": {"begin": 1}}
        assert len(issue["fingerprint"]) == 64
    elif form == "json":
        assert json.loads(result.stderr)["diagnostics"][0]["code"] == code
    else:
        assert f"error[{code}]" in result.stderr


def test_source_usage_errors_have_status_two(tmp_path):
    empty = command("check", "--format", "json")
    assert empty.returncode == 2
    assert json.loads(empty.stderr)["diagnostics"][0]["code"] == "command.no-source"
    missing = command("check", "--registry", tmp_path / "missing", "--format", "json")
    assert missing.returncode == 2
    assert "registry.root-not-found" in missing.stderr


def test_ament_is_opt_in_and_can_be_combined_with_folders(monkeypatch, tmp_path):
    prefix = tmp_path / "install"
    marker = prefix / "share/ament_index/resource_index"
    for resource in ("packages", "rodl"):
        (marker / resource).mkdir(parents=True)
        (marker / resource / "input").touch()
    package = prefix / "share/input"
    package.mkdir()
    (package / "bad.rodl.yaml").write_text("schema: 3")
    folder = tmp_path / "folder"
    folder.mkdir()
    monkeypatch.setenv("AMENT_PREFIX_PATH", str(prefix))
    assert command("check", "--registry", folder).returncode == 0
    check = command("check", "--registry", folder, "--ament")
    assert check.returncode == 1
    assert "input/bad.rodl.yaml" in check.stderr


def test_check_validates_every_version_even_without_deployments(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0: {links: {base: {}, tip: {}}, frames: {target: {parent: base}},
    joints: {attach: {type: fixed, parent: base, child: tip}}}
  body@1.1.0: {links: {base: {}}}
assemblies:
  rig@1.0.0: {mounts: {main: {component: body@1.0.0}}}
  rig@1.1.0: {mounts: {different: {component: body@1.1.0}}}
drivers:
  sample@1.0.0:
    component: body@^1.0.0
    drivers:
      real: {process: {name: sample, parameters: {frame: "${frame:target}"}}}
profiles:
  run@1.0.0:
    assembly: rig@^1.0.0
    drivers: {main: {driver: sample@1.0.0/real}}
""")
    result = command("check", "--registry", tmp_path, "--format", "json")
    assert result.returncode == 1, result.stderr
    diagnostics = json.loads(result.stderr)["diagnostics"]
    assert any("body@1.1.0" in str(d["notes"]) and "target" in d["message"] for d in diagnostics)
    assert any("rig@1.1.0" in str(d["notes"]) and "main" in d["message"] for d in diagnostics)
    driver_error = next(d for d in diagnostics if "body@1.1.0" in str(d["notes"]))
    assert driver_error["location"]["line"] == 13
    assert driver_error["also"][-1]["location"]["line"] == 5
    assert "narrow its compatibility range" in driver_error["fix"]["message"]


def test_check_rejects_empty_compatibility_ranges(tmp_path):
    (tmp_path / "unused.rodl.yaml").write_text("""schema: 1
drivers:
  unused@1.0.0: {component: missing@^1.0.0}
profiles:
  unused@1.0.0: {assembly: missing@^1.0.0}
""")
    result = command("check", "--registry", tmp_path, "--format", "json")
    assert result.returncode == 1
    assert [d["code"] for d in json.loads(result.stderr)["diagnostics"]] == ["range.empty", "range.empty"]


def test_export_rebases_resources_and_preserves_free_keys(tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    (source / "config.txt").write_text("config")
    (source / "part.stl").write_text("solid part\nendsolid part\n")
    (source / "input.rodl.yaml").write_text("""schema: 1
components:
  part@1.0.0:
    links: {body: {visuals: {shape: {geometry: {mesh: {file: part.stl}}}}}}
drivers:
  part@1.0.0:
    component: part@1.0.0
    drivers:
      mock:
        process:
          name: node
          parameters: {z: "${file:config.txt}", a: "$${file:literal}"}
""")
    target = tmp_path / "export.rodl.yaml"
    result = command("export", "--registry", source, "--output", target)
    assert result.returncode == 0, result.stderr
    output = target.read_text()
    assert "input/part.stl" in output
    assert "${file:input/config.txt}" in output
    assert "$${file:literal}" in output
    assert output.index("z:") < output.index("a:", output.index("z:"))


def test_show_diff_and_profiles_use_resolved_data(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0:
    links: {base: {}, tip: {}}
    joints: {attach: {type: fixed, parent: base, child: tip, origin: {xyz: [1, 0, 0]}}}
assemblies:
  rig@1.0.0: {mounts: {main: {component: body@1.0.0}}}
instances:
  unit: {version: 1.0.0, assembly: rig@1.0.0}
  revised:
    version: 1.0.0
    assembly: rig@1.0.0
    mounts: {main: {joints: {attach: {origin: {xyz: [2, 0, 0]}}}}}
profiles:
  bare@1.0.0: {assembly: rig@1.0.0}
""")
    view = command("show", "--registry", tmp_path, "revised")
    assert view.returncode == 0, view.stderr
    fields = json.loads(view.stdout)["values"]
    xyz = next(item for path, item in fields.items() if path.endswith("/joints/attach/origin/xyz"))
    assert xyz["value"] == [2.0, 0.0, 0.0]
    assert xyz["location"]["file"].endswith("input.rodl.yaml")
    assert xyz["location"]["line"] == 13
    diff = command("diff", "--registry", tmp_path, "unit", "revised")
    assert diff.returncode == 0, diff.stderr
    changes = json.loads(diff.stdout)
    assert any(d["before"]["value"] == [1.0, 0.0, 0.0] and d["after"]["value"] == [2.0, 0.0, 0.0]
               for d in changes if d["before"] and d["after"])
    profiles = command("profiles", "--registry", tmp_path, "rig@1.0.0")
    assert profiles.returncode == 0, profiles.stderr
    assert profiles.stdout.strip() == "bare@1.0.0"


def test_show_refuses_duplicate_inputs_and_keeps_empty_links(tmp_path):
    source = """schema: 1
components:
  body@1.0.0: {links: {base: {}}}
assemblies:
  rig@1.0.0: {mounts: {main: {component: body@1.0.0}}}
instances:
  unit: {version: 1.0.0, assembly: rig@1.0.0}
"""
    (tmp_path / "input.rodl.yaml").write_text(source)
    result = command("show", "--registry", tmp_path, "unit")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["values"]["mounts/main/links/base"]["value"] == {}
    (tmp_path / "duplicate.rodl.yaml").write_text("schema: 1\ncomponents: {body@1.0.0: {links: {base: {}}}}")
    result = command("show", "--registry", tmp_path, "unit")
    assert result.returncode == 1
    assert "registry.defined-twice" in result.stderr


def test_check_validates_unused_gazebo_sensor_targets_and_process_parameters(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0: {links: {base: {}}}
drivers:
  sample@1.0.0:
    component: body@1.0.0
    drivers:
      sim: {gazebo: {sensors: {depth: {type: camera, at: absent}}}}
      physical: {process: {name: sample, parameters: {use_sim_time: true}}}
""")
    result = command("check", "--registry", tmp_path, "--format", "json")
    assert result.returncode == 1, result.stderr
    diagnostics = json.loads(result.stderr)["diagnostics"]
    assert any("no link or frame 'absent'" in d["message"] for d in diagnostics)
    assert any("use_sim_time" in d["message"] for d in diagnostics)


def test_diff_reports_inherited_default_pose_on_replacement(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0: {links: {base: {}}}
  addon@1.0.0: {links: {base: {}}}
assemblies:
  rig@1.0.0:
    mounts:
      main: {component: body@1.0.0}
      side: {component: body@1.0.0, attach: {to: main/base}}
  rig@1.1.0:
    extends: rig@1.0.0
    mounts:
      side: {component: addon@1.0.0}
""")
    result = command("diff", "--registry", tmp_path, "rig@1.0.0", "rig@1.1.0")
    assert result.returncode == 0, result.stderr
    assert "mount.replaced" in result.stderr
    assert any(d.get("change") == "pose kept on replaced mount" for d in json.loads(result.stdout))


def test_export_preserves_typed_numbers_and_generated_bytes(tmp_path):
    original = tmp_path / "source"
    original.mkdir()
    (original / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0:
    links: {base: {}, tip: {}}
    joints: {attach: {type: fixed, parent: base, child: tip, origin: {xyz: [1e-5, 1.00, 0xA]}}}
assemblies:
  rig@1.0.0: {mounts: {main: {component: body@1.0.0}}}
instances:
  unit: {version: 1.0.0, assembly: rig@1.0.0}
""")
    exported = tmp_path / "exported"
    exported.mkdir()
    result = command("export", "--registry", original, "--output", exported / "out.rodl.yaml")
    assert result.returncode == 0, result.stderr
    for root, output in [(original, tmp_path / "a"), (exported, tmp_path / "b")]:
        result = command("generate", "--registry", root, "--package", "factory", "--output", output)
        assert result.returncode == 0, result.stderr
    path = "factory/instances/unit.urdf"
    assert (tmp_path / "a" / path).read_bytes() == (tmp_path / "b" / path).read_bytes()


def test_generate_instance_with_dependencies_in_a_second_root(tmp_path):
    one, two = tmp_path / "one", tmp_path / "two"
    one.mkdir()
    two.mkdir()
    (one / "a.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0: {links: {base: {}}}
""")
    (two / "b.rodl.yaml").write_text("""schema: 1
assemblies:
  rig@1.0.0: {mounts: {main: {component: body@1.0.0}}}
instances:
  unit: {version: 1.0.0, assembly: rig@1.0.0}
  other: {version: 1.0.0, assembly: rig@1.0.0}
""")
    result = command("generate", "--registry", one, "--registry", two, "--package", "factory",
                     "--output", tmp_path / "out", "--instance", "unit")
    assert result.returncode == 0, result.stderr
    package = Path(result.stdout.strip())
    assert sorted(p.name for p in (package / "instances").iterdir()) == ["unit.urdf"]


def test_export_existing_destination_has_status_two(tmp_path):
    target = tmp_path / "existing.rodl.yaml"
    target.write_text("schema: 1")
    result = command("export", "--registry", EXAMPLES, "--output", target, "--format", "json")
    assert result.returncode == 2, result.stderr
    assert target.read_text() == "schema: 1"
    assert json.loads(result.stderr)["diagnostics"][0]["code"] == "command.output"


def test_mount_replacement_is_reported_even_when_reference_is_repeated(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0: {links: {base: {}}}
assemblies:
  rig@1.0.0:
    mounts:
      main: {component: body@1.0.0}
      side: {component: body@1.0.0, attach: {to: main/base}}
  rig@1.1.0:
    extends: rig@1.0.0
    mounts:
      side: {component: body@1.0.0}
""")
    check = command("check", "--registry", tmp_path, "--format", "json")
    assert check.returncode == 0, check.stderr
    replaced = next(d for d in json.loads(check.stderr)["diagnostics"] if d["code"] == "mount.replaced")
    assert len(replaced["also"]) == 1
    diff = command("diff", "--registry", tmp_path, "rig@1.0.0", "rig@1.1.0")
    assert diff.returncode == 0, diff.stderr
    changes = json.loads(diff.stdout)
    assert any(d.get("change") == "mount replaced" for d in changes)
    assert any(d.get("change") == "pose kept on replaced mount" for d in changes)


def test_show_can_print_yaml_values_without_a_native_json_representation(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0:
    links: {base: {}}
    simulation:
      gazebo:
        links:
          base:
            sdf: {custom: [{? [a, b]: two}], rate: .inf, 1: number, '1': text}
assemblies:
  rig@1.0.0: {mounts: {main: {component: body@1.0.0}}}
""")
    result = command("show", "--registry", tmp_path, "rig@1.0.0")
    assert result.returncode == 0, result.stderr

    def reject_constant(text):
        raise AssertionError(text)

    values = json.loads(result.stdout, parse_constant=reject_constant)["values"]
    assert {v["value"] for key, v in values.items() if "/sdf/" in key and v["value"] in ("text", "number")} == {
        "text", "number"}
    assert any("two" in str(v) and "'a'" in str(v) and "'b'" in str(v) for v in values.values())


def test_gitlab_preserves_distinct_compatibility_candidates(tmp_path):
    (tmp_path / "input.rodl.yaml").write_text("""schema: 1
components:
  body@1.0.0: {links: {base: {}}}
  body@1.1.0: {links: {base: {}}}
drivers:
  sample@1.0.0:
    component: body@^1.0.0
    drivers:
      real: {process: {name: sample, parameters: {frame: "${frame:absent}"}}}
""")
    result = command("check", "--registry", tmp_path, "--format", "gitlab")
    assert result.returncode == 1
    issues = json.loads(result.stderr)
    assert len(issues) == 2, issues
    assert len({d["fingerprint"] for d in issues}) == 2
    assert any("body@1.1.0" in d["description"] for d in issues)


# Files of ROS packages (FMT-22, FMT-28, CMP-9, BND-31).

PACKAGE_REGISTRY = """schema: 1
components:
  part@1.0.0:
    links: {body: {visuals: {shape: {geometry: {mesh: {file: "package://vendor/meshes/arm.stl"}}}}}}
assemblies:
  rig@1.0.0:
    mounts: {main: {component: part@1.0.0}}
instances:
  unit: {version: 1.0.0, assembly: rig@1.0.0}
drivers:
  part@1.0.0:
    component: part@1.0.0
    drivers:
      mock:
        process:
          name: node
          parameters: {recipe: "${file:package://vendor/config/recipe.txt}"}
"""


def vendor_environment(tmp_path, files=("meshes/arm.stl", "config/recipe.txt")):
    """A registry using the package `vendor`, and an environment whose only ament prefix holds that package."""
    prefix = tmp_path / "prefix"
    (prefix / "share/ament_index/resource_index/packages").mkdir(parents=True)
    (prefix / "share/ament_index/resource_index/packages/vendor").touch()
    for name in files:
        (prefix / "share/vendor" / name).parent.mkdir(parents=True, exist_ok=True)
        (prefix / "share/vendor" / name).write_text("solid arm\nendsolid arm\n")
    registry = tmp_path / "registry"
    registry.mkdir()
    (registry / "parts.rodl.yaml").write_text(PACKAGE_REGISTRY)
    return registry, {**os.environ, "AMENT_PREFIX_PATH": str(prefix)}


@pytest.mark.parametrize("copy", [False, True])
def test_generate_keeps_or_copies_package_files(tmp_path, copy):
    registry, env = vendor_environment(tmp_path)
    result = command("generate", "--registry", registry, "--package", "factory", "--output", tmp_path / "out",
                     *(["--copy-packages"] if copy else []), env=env)
    assert result.returncode == 0, result.stderr
    output = Path(result.stdout.strip())
    urdf = (output / "instances/unit.urdf").read_text()
    assert ("package://vendor/meshes/arm.stl" in urdf) is not copy
    assert (output / "meshes").is_dir() is copy
    assert ("<depend>vendor</depend>" in (output / "package.xml").read_text()) is not copy


def test_export_keeps_package_paths(tmp_path):
    registry, env = vendor_environment(tmp_path)
    target = tmp_path / "elsewhere/export.rodl.yaml"
    target.parent.mkdir()
    result = command("export", "--registry", registry, "--output", target, env=env)
    assert result.returncode == 0, result.stderr
    text = target.read_text()
    assert "file: package://vendor/meshes/arm.stl" in text
    assert "${file:package://vendor/config/recipe.txt}" in text


def test_check_refuses_a_file_missing_from_its_package(tmp_path):
    registry, env = vendor_environment(tmp_path, files=("config/recipe.txt",))
    result = command("check", "--registry", registry, "--format", "json", env=env)
    assert result.returncode == 1
    errors = json.loads(result.stderr)["diagnostics"]
    assert {d["code"] for d in errors} == {"bundle.resource"}
    assert {(d["location"]["file"].endswith("parts.rodl.yaml"), d["location"]["line"]) for d in errors} == {(True, 4)}


def test_check_warns_once_of_a_missing_package(tmp_path):
    registry, env = vendor_environment(tmp_path)
    (registry / "spare.rodl.yaml").write_text("""schema: 1
components:
  alpha@1.0.0:
    links: {body: {visuals: {shape: {geometry: {mesh: {file: "package://vendor/meshes/arm.stl"}}}}}}
""")  # audit meets vendor in alpha first, generation in part
    result = command("check", "--registry", registry, "--format", "json", env={**env, "AMENT_PREFIX_PATH": ""})
    assert result.returncode == 0, result.stderr
    warnings = json.loads(result.stderr)["diagnostics"]
    assert [d["code"] for d in warnings] == ["bundle.package-unverified"]  # vendor is used by three entries
    assert warnings[0]["location"]["file"].endswith("spare.rodl.yaml")
