"""The values of an instance settled: parameters given down the mounts and every value evaluated in the scope of
the entry that wrote it (ASM-5 to ASM-7, ASM-10, REF-4, REF-5, REF-12, REF-13)."""
import shutil
import textwrap
from pathlib import Path

import pytest

from rodl.description.assemblies import instance, settle
from rodl.diagnostics import Entry, Location, Severity, catalogue
from rodl.registry import read

ROOT = Path(__file__).resolve().parents[2]

HALL = """\
components:
  floor@1.0.0: {links: {ground: {}}, frames: {place: {parent: ground}}}
assemblies:
  bench@1.0.0:
    parameters: {reach: 0.4, gap: 0.05}
    mounts:
      table: {component: table@1.0.0}
      left:
        component: arm@1.1.0
        parameters: {forearm_length: "${reach}"}
        attach: {to: table/top, origin: {xyz: ["${reach + gap}", 0, 0]}}
  hall@1.0.0:
    parameters: {size: 0.5}
    mounts:
      floor: {component: floor@1.0.0}
      bench: {assembly: bench@1.0.0, parameters: {reach: "${size}"}, attach: {to: floor/place}}
"""


def settled(tmp_path, text, name="u"):
    shutil.copy(ROOT / "examples/registry/parts.rodl.yaml", tmp_path)
    (tmp_path / "hall.rodl.yaml").write_text("schema: 1\n" + HALL, encoding="utf-8")
    (tmp_path / "t.rodl.yaml").write_text("schema: 1\n" + textwrap.dedent(text), encoding="utf-8")
    reg = read([tmp_path])
    assert reg.diagnostics == []
    i, found = instance(reg, name)
    assert found == []
    return i, settle(i)


def where(tmp_path, line, token):
    lines = (tmp_path / "t.rodl.yaml").read_text().splitlines()
    number, text = next((n, l) for n, l in enumerate(lines, 1) if line in l)
    return Location(str(tmp_path / "t.rodl.yaml"), number, text.index(token) + 1)


def test_parameters_go_down_the_mounts(tmp_path):
    """ASM-5: a mount receives a value only when it is written, in the scope of the writer."""
    i, found = settled(tmp_path, "instances:\n  u: {version: 1.0.0, assembly: hall@1.0.0, parameters: {size: 0.45}}\n")
    assert found == []
    assert i.parameters == {"size": 0.45}
    bench = i.assembly.mounts["bench"]
    assert bench.parameters == {"reach": 0.45, "gap": 0.05}
    left = bench.assembly.mounts["left"]
    assert left.parameters == {"forearm_length": 0.45}
    assert left.attach["origin"]["xyz"].value == [0.5, 0, 0]
    assert left.node["frames"]["flange"]["origin"]["xyz"].value == [0, 0, 0.45]
    assert left.node["links"]["forearm"]["inertial"]["origin"]["xyz"].value == [0, 0, 0.225]


def test_the_highest_layer_wins(tmp_path):
    """ASM-7: an instance that writes `forearm_length` at `left` no longer follows `reach` there."""
    i, found = settled(tmp_path, """\
        instances:
          u:
            version: 1.0.0
            assembly: hall@1.0.0
            parameters: {size: 0.45}
            mounts: {bench: {mounts: {left: {parameters: {forearm_length: 0.4512}}}}}
        """)
    assert found == []
    assert i.assembly.mounts["bench"].assembly.mounts["left"].parameters == {"forearm_length": 0.4512}


def test_the_expressions_of_the_base_take_the_final_values(tmp_path):
    """ASM-7: what extends an assembly changes a value its base reads."""
    i, found = settled(tmp_path, """\
        assemblies:
          bench_wide@1.0.0: {extends: bench@1.0.0, parameters: {reach: 0.6}}
        instances:
          u: {version: 1.0.0, assembly: bench_wide@1.0.0}
        """)
    assert found == []
    left = i.assembly.mounts["left"]
    assert left.parameters == {"forearm_length": 0.6} and left.attach["origin"]["xyz"].value == [0.65, 0, 0]


def test_two_copies_have_their_own_values(tmp_path):
    """ASM-12: an assembly mounted twice is two copies."""
    i, found = settled(tmp_path, """\
        assemblies:
          two@1.0.0:
            mounts:
              floor: {component: floor@1.0.0}
              a: {assembly: bench@1.0.0, parameters: {reach: 0.3}, attach: {to: floor/place}}
              b: {assembly: bench@1.0.0, attach: {to: floor/place}}
        instances:
          u: {version: 1.0.0, assembly: two@1.0.0}
        """)
    assert found == []
    a, b = (i.assembly.mounts[n].assembly.mounts["left"] for n in "ab")
    assert (a.parameters, b.parameters) == ({"forearm_length": 0.3}, {"forearm_length": 0.4})
    assert (a.node["frames"]["flange"]["origin"]["xyz"].value[2], b.node["frames"]["flange"]["origin"]["xyz"].value[2]) == (0.3, 0.4)


def test_who_wrote_it(tmp_path):
    """REF-5: at a mount, a bare name is of the assembly, `component.` of the component mounted; in an instance,
    `component.` only."""
    i, found = settled(tmp_path, """\
        assemblies:
          k@1.0.0:
            parameters: {reach: 0.4}
            mounts:
              arm:
                component: arm@1.1.0
                links: {forearm: {inertial: {mass: "${reach * 10 + component.forearm_length}"}}}
        instances:
          u:
            version: 1.0.0
            assembly: k@1.0.0
            mounts: {arm: {frames: {flange: {origin: {xyz: [0, 0, "${component.forearm_length * 2}"]}}}}}
        """)
    assert found == []
    arm = i.assembly.mounts["arm"]
    assert arm.node["links"]["forearm"]["inertial"]["mass"].value == pytest.approx(4.35)
    assert arm.node["frames"]["flange"]["origin"]["xyz"].value == [0, 0, 0.7]


@pytest.mark.parametrize("text, line, token, code", [
    ("""\
     instances:
       u: {version: 1.0.0, assembly: hall@1.0.0, mounts: {floor: {links: {ground: {inertial: {mass: "${size}", inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}}}}}
     """, "mass:", '"${size}"', catalogue.EXPRESSION_UNKNOWN_NAME),
    ("""\
     assemblies:
       k@1.0.0: {mounts: {arm: {component: arm@1.1.0, parameters: {forearm_length: "${component.forearm_length}"}}}}
     instances:
       u: {version: 1.0.0, assembly: k@1.0.0}
     """, "forearm_length:", '"${component', catalogue.EXPRESSION_UNKNOWN_NAME),
    ("""\
     instances:
       u: {version: 1.0.0, assembly: hall@1.0.0, parameters: {size: small}}
     """, "size: small", "small", catalogue.PARAMETER_KIND_CHANGED),
    ("""\
     assemblies:
       k@1.0.0: {mounts: {floor: {component: floor@1.0.0}, b: {assembly: bench@1.0.0, attach: {to: floor/place, origin: {xyz: ["${component.x}", 0, 0]}}}}}
     instances:
       u: {version: 1.0.0, assembly: k@1.0.0}
     """, "component.x", '"${component.x}"', catalogue.EXPRESSION_UNKNOWN_NAME),
    ("""\
     components:
       c@1.0.0: {links: {a: {inertial: {mass: "${reach}"}}}}
     assemblies:
       k@1.0.0: {parameters: {reach: 0.4}, mounts: {floor: {component: floor@1.0.0}, c: {component: c@1.0.0, attach: {to: floor/place, origin: {xyz: ["${reach}", 0, 0]}}}}}
     instances:
       u: {version: 1.0.0, assembly: k@1.0.0}
     """, "mass:", '"${reach}"', catalogue.EXPRESSION_UNKNOWN_NAME),
    ("""\
     assemblies:
       k@1.0.0: {mounts: {arm: {component: arm@1.1.0, links: {forearm: {inertial: {mass: "${forearm_length}"}}}}}}
     instances:
       u: {version: 1.0.0, assembly: k@1.0.0}
     """, "mass:", '"${forearm_length}"', catalogue.EXPRESSION_UNKNOWN_NAME),
    ("""\
     components:
       c@1.0.0: {parameters: {l: 1}, links: {a: {inertial: {mass: "${component.l}"}}}}
     assemblies:
       k@1.0.0: {mounts: {c: {component: c@1.0.0}}}
     instances:
       u: {version: 1.0.0, assembly: k@1.0.0}
     """, "mass:", '"${component.l}"', catalogue.EXPRESSION_UNKNOWN_NAME),
    ("""\
     assemblies:
       k@1.0.0: {mounts: {arm: {component: arm@1.1.0, parameters: {forearm_length: short}}}}
     instances:
       u: {version: 1.0.0, assembly: k@1.0.0}
     """, "forearm_length:", "short", catalogue.PARAMETER_KIND_CHANGED),
])
def test_a_name_out_of_scope(tmp_path, text, line, token, code):
    """REF-5: an instance reads no bare name; the `parameters` of a mount no `component.`; with a mounted
    assembly, `component.` is refused; ASM-5: a component reads only its parameters, bare; REF-12: a parameter
    keeps its kind."""
    i, found = settled(tmp_path, textwrap.dedent(text))
    errors = [d for d in found if d.severity is Severity.ERROR]
    assert [d.code for d in errors] == [code]
    assert errors[0].location == where(tmp_path, line, token)


def test_a_float_parameter_stays_one(tmp_path):
    """REF-12."""
    i, found = settled(tmp_path, "instances:\n  u: {version: 1.0.0, assembly: hall@1.0.0, parameters: {size: 1}}\n")
    assert found == [] and type(i.parameters["size"]) is float


def test_a_parameter_nothing_uses(tmp_path):
    """ASM-10: a warning, at the parameter."""
    i, found = settled(tmp_path, """\
        assemblies:
          k@1.0.0: {parameters: {spare: 1, used: 2}, mounts: {floor: {component: floor@1.0.0, links: {ground: {inertial: {mass: "${used}", inertia: {ixx: 1, ixy: 0, ixz: 0, iyy: 1, iyz: 0, izz: 1}}}}}}}
        instances:
          u: {version: 1.0.0, assembly: k@1.0.0}
        """)
    [d] = found
    assert (d.code, d.severity, d.message) == (catalogue.PARAMETER_UNUSED, Severity.WARNING,
                                               "parameter 'spare' of k@1.0.0 is not used")
    assert d.location == where(tmp_path, "spare", "spare")
    assert d.entries == (Entry("assemblies", "k@1.0.0"),)


def test_the_instances_of_the_examples():
    for roots in [("examples/registry",), ("examples/real_robot/registry", "ros/rodl_descriptions/registry")]:
        reg = read([ROOT / root for root in roots])
        for name in reg.entries["instances"]:
            i, _ = instance(reg, name)
            assert settle(i) == [], name
