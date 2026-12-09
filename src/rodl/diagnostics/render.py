"""Diagnostics for a person in a terminal, and as JSON for tools and agents (DIA-2)."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import os
from collections.abc import Sequence

from .model import Diagnostic, Location, Severity

JSON_FORMAT = 1


def render_text(diagnostic: Diagnostic, prefixes: Sequence[str] = ()) -> str:
    """The diagnostic for a person; `prefixes` are the ament prefixes whose installed files are shown from their
    package."""
    d = diagnostic
    out = [f"{d.severity.value}[{d.code.name}]: {d.message}"]
    if d.location is not None:
        out += _place(d.location, prefixes)
    for related in d.also:
        out += _place(related.location, prefixes, related.label)
    out += [f"  = {note}" for note in d.notes]
    if d.fix is not None:
        out.append(f"  = help: {d.fix.message}")
    return "\n".join(out)


def _place(location: Location, prefixes: Sequence[str], label: str | None = None) -> list[str]:
    """The `-->` line of a location, then its source line when it can be read."""
    out = [f"  --> {location_text(location, prefixes)}" + (f": {label}" if label else "")]
    text = _source_line(location)
    if text is not None:
        gutter = " " * (len(str(location.line)) + 2)
        out += [f"{gutter}|", f" {location.line} | {text}", f"{gutter}|"]
    return out


def render_json(diagnostics: list[Diagnostic]) -> str:
    return json.dumps({"format": JSON_FORMAT,
                       "diagnostics": [_as_dict(d) for d in diagnostics]}, indent=2)


def _as_dict(d: Diagnostic) -> dict:
    return {
        "severity": d.severity.value,
        "code": d.code.name,
        "message": d.message,
        "location": dataclasses.asdict(d.location) if d.location else None,
        "also": [{"location": dataclasses.asdict(r.location), "label": r.label} for r in d.also],
        "entries": [dataclasses.asdict(e) for e in d.entries],
        "notes": list(d.notes),
        "fix": {"message": d.fix.message} if d.fix else None,
    }


_GITHUB = {Severity.ERROR: "error", Severity.WARNING: "warning", Severity.INFO: "notice"}
_GITLAB = {Severity.ERROR: "major", Severity.WARNING: "minor", Severity.INFO: "info"}


def render_github(diagnostics: list[Diagnostic], prefixes: Sequence[str] = ()) -> str:
    """One workflow command per diagnostic, which GitHub Actions shows on the line of the file."""
    lines = []
    for d in diagnostics:
        properties = []
        if d.location is not None:
            properties.append(f"file={_github_property(display_path(d.location.file, prefixes))}")
            properties += [f"{key}={n}" for key, n in (("line", d.location.line), ("col", d.location.column))
                           if n is not None]
        properties.append(f"title={_github_property(d.code.name)}")
        text = "\n".join([d.message, *d.notes, *([f"help: {d.fix.message}"] if d.fix else [])])
        lines.append(f"::{_GITHUB[d.severity]} {','.join(properties)}::{_github_data(text)}")
    return "\n".join(lines)


def render_gitlab(diagnostics: list[Diagnostic], prefixes: Sequence[str] = ()) -> str:
    """A GitLab Code Quality report: a JSON list of issues, each on a line of a file."""
    issues = []
    for d in diagnostics:
        path = display_path(d.location.file, prefixes) if d.location is not None else "."
        line = (d.location.line if d.location is not None else None) or 1
        description = f"{d.code.name}: {d.message}" + (f" (help: {d.fix.message})" if d.fix else "")
        if d.notes:
            description += " (" + " | ".join(d.notes) + ")"
        column = d.location.column if d.location is not None else None
        fingerprint = hashlib.sha256(f"{path}\0{line}\0{column}\0{description}".encode()).hexdigest()
        issues.append({"description": description, "check_name": d.code.name, "fingerprint": fingerprint,
                       "severity": _GITLAB[d.severity], "location": {"path": path, "lines": {"begin": line}}})
    return json.dumps(issues, indent=2)


def _github_data(text: str) -> str:
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def _github_property(text: str) -> str:
    return _github_data(text).replace(":", "%3A").replace(",", "%2C")


def location_text(location: Location, prefixes: Sequence[str] = ()) -> str:
    """file:line:column, the file shown as by display_path."""
    parts = [display_path(location.file, prefixes)]
    parts += [str(n) for n in (location.line, location.column) if n is not None]
    return ":".join(parts)


def display_path(path: str, prefixes: Sequence[str] = ()) -> str:
    """Files installed below `<prefix>/share/<package>` for a prefix of `prefixes` from their package, files under
    the working directory relative to it, others absolute."""
    path = os.path.abspath(path)
    for prefix in prefixes:
        share = os.path.join(os.path.abspath(prefix), "share") + os.sep
        if path.startswith(share):
            return path[len(share):]
    cwd = os.getcwd()
    if path.startswith(cwd + os.sep):
        return os.path.relpath(path, cwd)
    return path


def _source_line(location: Location) -> str | None:
    if location.line is None:
        return None
    try:
        with open(location.file, encoding="utf-8", errors="replace") as f:
            for number, text in enumerate(f, 1):
                if number == location.line:
                    return text.rstrip("\n")
    except OSError:
        return None
    return None
