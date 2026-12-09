"""Registry-wide checks over all nominal definitions and compatibility candidates (FMT-26, FMT-27, PRF-9)."""
from __future__ import annotations

import dataclasses

from .bundle import generate_bundle
from .bundle.assets import Assets
from .description.assemblies import Assembly, Instance, Mount, assembly
from .description.components import component, defined
from .description.fields import check, check_required
from .description.nodes import Leaf, Map, wrap
from .description.robot import Robot, resolved_robot
from .description.urdf import urdf
from .diagnostics import Diagnostic, Fix, Related, Severity, catalogue
from .execution.fields import DRIVER_SET, PROFILE
from .execution.files import files
from .execution.profiles import Controller, Driver, Run, profile_for_robot
from .execution.sdf import model as sdf_model
from .execution.scopes import settle
from .registry import RawEntry, Registry
from .versions import Range, Ref


def _errors(found: list[Diagnostic]) -> bool:
    return any(d.severity is Severity.ERROR for d in found)


def nominal_robot(registry: Registry, section: str, key: str) -> tuple[Robot | None, list[Diagnostic]]:
    raw = registry.lookup(section, key)
    at = wrap(raw).place
    if section == "components":
        part, found = component(registry, key)
        top = Assembly(key, (), {}, {"part": Mount("part", at, Leaf(key, at), "", None, component=part)})
    else:
        top, found = assembly(registry, key, report_replacements=True)
    if top is None or _errors(found):
        return None, found
    model, more = resolved_robot(Instance(Ref.parse(key).name, str(Ref.parse(key).version), top, {}, at))
    return model, found + more


def _candidates(section: dict[str, RawEntry], text: Leaf, found: list[Diagnostic]) -> list[str]:
    try:
        version = Range.parse(text.value)
    except ValueError as exc:
        found.append(Diagnostic(catalogue.FIELD_INVALID, str(exc), location=text.place.location(),
                                entries=(text.place.entry.entry,)))
        return []
    matches = [key for key in sorted(section) if version.fits(Ref.parse(key))]
    if not matches:
        found.append(Diagnostic(catalogue.RANGE_EMPTY, f"no entry matches {version}", location=text.place.location(),
                                entries=(text.place.entry.entry,), fix=Fix("correct the range or publish a matching entry")))
    return matches


def _against(diagnostic: Diagnostic, candidate: RawEntry) -> Diagnostic:
    if diagnostic.severity is not Severity.ERROR:
        return diagnostic
    notes = (*diagnostic.notes, f"checked against {candidate.key}")
    if diagnostic.fix is not None:
        notes += (diagnostic.fix.message,)
    return dataclasses.replace(diagnostic, notes=notes,
                               also=(*diagnostic.also, Related(candidate.location, "the compatibility candidate")),
                               fix=Fix("correct the entry or narrow its compatibility range"))


def _check_set(key: str, node: Map, at: Leaf, robot: Robot, assets: Assets) -> list[Diagnostic]:
    found: list[Diagnostic] = []
    parameters = defined(node.get("parameters"), found)
    for name, spec in node.named("drivers").items():
        run = Run("check", "", robot, drivers={("part",): Driver(key, name, at, parameters, spec)})
        _, errors = files(run, assets.mesh, assets.file, "controllers.yaml")
        found += errors
        if not _errors(errors) and "gazebo" in spec:
            run.simulator = Map({}, at.place)
            run.simulated = {}
            _, diagnostics, _ = sdf_model(run, assets.mesh)
            found += [d for d in diagnostics if at.place.entry.entry in d.entries]
    for name, spec in node.named("controllers").items():
        controller = Controller(name, at, spec["type"], spec.get("parameters"), key, ("part",))
        found += settle(Run("check", "", robot, controllers={name: controller}), assets.file, "controllers.yaml")
    return found


def audit(registry: Registry) -> list[Diagnostic]:
    """Check all definitions as well as asking the bundle generator to validate all output units."""
    found = list(registry.diagnostics)
    assets = Assets("rodl_check")
    models: dict[tuple[str, str], Robot | None] = {}
    for kind in ("components", "assemblies"):
        for key in sorted(registry.entries[kind]):
            model, diagnostics = nominal_robot(registry, kind, key)
            found += diagnostics
            if model is not None:
                urdf(model, assets.mesh)
            models[kind, key] = model
    for kind, field, target, shape in (("drivers", "component", "components", DRIVER_SET),
                                        ("profiles", "assembly", "assemblies", PROFILE)):
        for key, raw in sorted(registry.entries[kind].items()):
            node = wrap(raw)
            errors = check(node, shape) + check_required(node, shape, deep=kind == "drivers")
            found += errors
            if _errors(errors):
                continue
            at = node[field]
            for candidate in _candidates(registry.entries[target], at, found):
                model = models[target, candidate]
                if model is None:
                    continue
                if kind == "drivers":
                    diagnostics = _check_set(key, node, at, model, assets)
                else:
                    run, diagnostics = profile_for_robot(registry, key, model, at)
                    if run is not None:
                        diagnostics += files(run, assets.mesh, assets.file, "controllers.yaml")[1]
                found += [_against(d, registry.entries[target][candidate]) for d in diagnostics]
    found += assets.diagnostics
    found += [d for d in generate_bundle(registry, "rodl_check").diagnostics
              if not _reported_package(d, assets.missing)]
    return list(dict.fromkeys(found))


def _reported_package(diagnostic: Diagnostic, missing: set[str]) -> bool:
    """A missing package the audit has already reported: generation would report it again at another entry."""
    return diagnostic.code is catalogue.BUNDLE_PACKAGE_UNVERIFIED and any(
        diagnostic.message.startswith(f"package '{package}' not found") for package in missing)
