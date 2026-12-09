"""What a diagnostic holds (DIA-1)."""
from __future__ import annotations

import dataclasses
import enum


class Severity(str, enum.Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclasses.dataclass(frozen=True)
class Code:
    """A catalogued diagnostic code: its name never changes meaning (DIA-4)."""
    name: str
    severity: Severity
    summary: str


@dataclasses.dataclass(frozen=True)
class Location:
    """Where something was written. `file` is absolute."""
    file: str
    line: int | None = None
    column: int | None = None


@dataclasses.dataclass(frozen=True)
class Related:
    """Another place of the same problem; `label` says what it is, in a few words."""
    location: Location
    label: str


@dataclasses.dataclass(frozen=True)
class Entry:
    """An entry of the registry: its section and its key as written (`arm@1.0.0`, `cell_a`)."""
    section: str
    key: str


@dataclasses.dataclass(frozen=True)
class Fix:
    """A suggested fix."""
    message: str


@dataclasses.dataclass(frozen=True)
class Diagnostic:
    """A structured message. Without `entries` it concerns the whole reading, and blocks every generation;
    with them, those entries only (FMT-26)."""
    code: Code
    message: str
    location: Location | None = None
    also: tuple[Related, ...] = ()
    entries: tuple[Entry, ...] = ()
    notes: tuple[str, ...] = ()
    fix: Fix | None = None

    def __post_init__(self):
        from .catalogue import CATALOGUE
        if CATALOGUE.get(self.code.name) is not self.code:
            raise ValueError(f"diagnostic code {self.code.name!r} is not in the catalogue")

    @property
    def severity(self) -> Severity:
        return self.code.severity
