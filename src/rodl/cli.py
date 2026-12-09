"""Command-line entry points for the registry and bundle library."""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from .audit import audit
from .bundle import generate_bundle
from .diagnostics import (Diagnostic, DiagnosticsError, Severity, catalogue, render_github, render_gitlab,
                          render_json, render_text)
from .inspection import compare, export, profiles, view
from .packages import PackageIndex
from .registry import read


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rodl", description="Check a RODL registry or generate a ROS bundle.")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check", "generate", "export", "profiles", "show", "diff"):
        command = commands.add_parser(name)
        command.add_argument("--registry", action="append", default=[], metavar="DIR",
                             help="read a registry root; repeat for several roots")
        command.add_argument("--ament", action="store_true", help="include ROS packages that register RODL")
        command.add_argument("--format", choices=("text", "json", "github", "gitlab"), default="text",
                             help="diagnostics format")
        if name == "export":
            command.add_argument("--output", type=Path, required=True, metavar="FILE")
        if name == "profiles":
            command.add_argument("assembly")
        if name in ("show", "diff"):
            command.add_argument("entry", help="instance name or assembly name@version")
        if name == "diff":
            command.add_argument("other", help="instance name or assembly name@version")
        if name == "generate":
            command.add_argument("--package", required=True, help="name of the generated ROS package")
            command.add_argument("--output", required=True, metavar="DIR", help="parent of the generated package")
            command.add_argument("--instance", action="append", help="select an instance; repeat for several")
            command.add_argument("--deployment", action="append", help="select a deployment; repeat for several")
            command.add_argument("--copy-packages", action="store_true",
                                 help="copy the files of ROS packages named by package:// instead of referring to them")
    return parser


def _report(found: list[Diagnostic], form: str, prefixes: Sequence[str] = ()) -> None:
    if form == "text":
        text = "\n\n".join(render_text(item, prefixes) for item in found)
    elif form == "json":
        text = render_json(found)
    elif form == "github":
        text = render_github(found, prefixes)
    else:
        text = render_gitlab(found, prefixes)
    if text:
        print(text, file=sys.stderr)


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if not args.registry and not args.ament:
        found = [Diagnostic(catalogue.COMMAND_NO_SOURCE, "supply --registry DIR or --ament")]
        _report(found, args.format)
        return 2
    registry = read(args.registry, PackageIndex.from_environment() if args.ament else None)
    if any(d.code in (catalogue.REGISTRY_ROOT_NOT_FOUND, catalogue.FILE_UNREADABLE) for d in registry.diagnostics):
        _report(registry.diagnostics, args.format, registry.prefixes)
        return 2

    if args.command == "check":
        found = audit(registry)
        _report(found, args.format, registry.prefixes)
        return int(any(d.severity is Severity.ERROR for d in found))

    if args.command == "export":
        target = args.output.absolute()
        found = export(registry, target)
        _report(found, args.format, registry.prefixes)
        if found:
            return 2 if any(d.code is catalogue.COMMAND_OUTPUT for d in found) else 1
        print(target)
        return 0
    if args.command == "profiles":
        names, found = profiles(registry, args.assembly)
        _report(found, args.format, registry.prefixes)
        if found:
            return 1
        for name in names:
            print(name)
        return 0
    if args.command in ("show", "diff"):
        data, found = view(registry, args.entry)
        if args.command == "diff":
            other, more = view(registry, args.other)
            found.extend(more)
            if data and other:
                data = compare(data, other)
        _report(list(dict.fromkeys(found)), args.format, registry.prefixes)
        if any(d.severity is Severity.ERROR for d in found):
            return 1
        print(json.dumps(data, indent=2, allow_nan=False))
        return 0

    result = generate_bundle(registry, args.package, instances=args.instance, deployments=args.deployment,
                             copy_packages=args.copy_packages)
    found = list(dict.fromkeys([d for d in registry.diagnostics if d.severity is not Severity.ERROR]
                               + result.diagnostics))
    if not result.ok:
        _report(found, args.format, registry.prefixes)
        return 1
    try:
        folder = result.write(args.output)
    except DiagnosticsError as error:
        _report(found + error.diagnostics, args.format, registry.prefixes)
        return 2
    _report(found, args.format, registry.prefixes)
    print(folder)
    return 0
