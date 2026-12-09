"""The published command examples run against the example registry (NFR-5, BND-1, FMT-9, RES-1); the YAML excerpts of
the README and the concepts page quote the example registry and standard descriptions, mark skipped lines, and the
concepts page shows every section (NFR-5)."""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDE = ROOT / "docs/guide/index.md"
COMMANDS = re.findall(r"^\x60{3}sh rodl-test\n(.*?)^\x60{3}$", GUIDE.read_text(), re.M | re.S)


@pytest.mark.parametrize("commands", COMMANDS)
def test_runnable_guide(commands, tmp_path):
    env = {**os.environ, "RODL_GUIDE_OUTPUT": str(tmp_path), "RODL_GUIDE_PYTHON": sys.executable}
    # Also run in the ROS build, where the console script lives under lib/rodl.
    script = 'rodl() { "$RODL_GUIDE_PYTHON" -m rodl "$@"; }\n' + commands
    result = subprocess.run(["bash", "-ec", script],
                            cwd=ROOT, env=env, text=True, capture_output=True)
    assert result.returncode == 0, result.stderr


def _excerpts(page):
    """The YAML excerpts of a page, each under the path of the file it quotes."""
    return re.findall(
        r"^\x60((?:examples/|ros/rodl_descriptions/registry/)[^\x60]+\.rodl\.yaml)\x60\n\n\x60{3}yaml\n(.*?)^\x60{3}$",
        (ROOT / page).read_text(), re.M | re.S,
    )


CONCEPTS_EXCERPTS = _excerpts("docs/guide/concepts.md")
EXCERPTS = _excerpts("README.md") + CONCEPTS_EXCERPTS


def _code(line):
    """A YAML line without its trailing comment and spaces."""
    return line.split("  #")[0].rstrip()


def test_concepts_show_every_section():
    shown = "\n".join(yaml for _, yaml in CONCEPTS_EXCERPTS)
    for section in ("components:", "assemblies:", "instances:", "drivers:", "profiles:", "deployments:"):
        assert re.search(rf"^{section}", shown, re.M), section


@pytest.mark.parametrize("path, excerpt", EXCERPTS)
def test_excerpt_comes_from_the_example(path, excerpt):
    # Each line, but the "# ..." elisions, is a line of the file, in the same order. Lines follow each other in the
    # file, but for blank and comment lines, unless an elision stands between them.
    source = [_code(line) for line in (ROOT / path).read_text().splitlines()]
    at, elided = None, True
    for line in excerpt.splitlines():
        if line.strip() == "# ...":
            elided = True
            continue
        start = 0 if at is None else at + 1
        found = next((i for i in range(start, len(source)) if source[i] == _code(line)), None)
        assert found is not None, f"{path}: {line!r}"
        skipped = [other for other in source[start:found] if other.strip() and not other.lstrip().startswith("#")]
        assert elided or not skipped, f"{path}: {skipped} skipped before {line!r} without '# ...'"
        at, elided = found, False
