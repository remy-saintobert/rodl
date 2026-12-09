"""Names, versions `MAJOR.MINOR.PATCH`, exact references and the ranges `^` `~` (FMT-18, FMT-20, FMT-24).

A range is never resolved (FMT-25): it only says whether a version fits it.
"""
from __future__ import annotations

import dataclasses
import re

# A name starts with a letter (FMT-18).
NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")

# Three numbers, without leading zero nor suffix (FMT-20).
_VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")


def is_name(text: str) -> bool:
    return NAME.fullmatch(text) is not None


@dataclasses.dataclass(frozen=True, order=True)
class Version:
    """A version, ordered as its three numbers."""
    major: int
    minor: int
    patch: int

    @classmethod
    def parse(cls, text: str) -> Version:
        m = _VERSION.fullmatch(text)
        if not m:
            raise ValueError(f"'{text}' is not a version: expected MAJOR.MINOR.PATCH, three numbers without suffix")
        return cls(*(int(n) for n in m.groups()))

    def __str__(self) -> str:
        return f"{self.major}.{self.minor}.{self.patch}"


@dataclasses.dataclass(frozen=True)
class Ref:
    """An exact reference to one version of an entry."""
    name: str
    version: Version

    @classmethod
    def parse(cls, text: str) -> Ref:
        name, sep, version = text.partition("@")
        if not sep or not is_name(name):
            raise ValueError(f"'{text}' is not a reference: expected name@MAJOR.MINOR.PATCH, "
                             f"the name starting with a letter, then letters, digits, '_' or '-'")
        return cls(name, Version.parse(version))

    def __str__(self) -> str:
        return f"{self.name}@{self.version}"


@dataclasses.dataclass(frozen=True)
class Range:
    """What a field that takes an exact version or a range holds: `operator` is "" (exact), "^" or "~"."""
    name: str
    operator: str
    version: Version

    @classmethod
    def parse(cls, text: str) -> Range:
        name, sep, rest = text.partition("@")
        operator = rest[:1] if rest[:1] in ("^", "~") else ""
        try:
            if not sep or not is_name(name):
                raise ValueError
            return cls(name, operator, Version.parse(rest[len(operator):]))
        except ValueError:
            raise ValueError(f"'{text}' is not a reference or a range: expected name@MAJOR.MINOR.PATCH, "
                             f"name@^MAJOR.MINOR.PATCH or name@~MAJOR.MINOR.PATCH") from None

    def fits(self, ref: Ref) -> bool:
        """Whether `ref` is in this range, as npm reads `^` and `~`."""
        if ref.name != self.name:
            return False
        low = self.version
        if self.operator == "":
            return ref.version == low
        if self.operator == "^":
            high = (Version(low.major + 1, 0, 0) if low.major else
                    Version(0, low.minor + 1, 0) if low.minor else
                    Version(0, 0, low.patch + 1))
        else:
            high = Version(low.major, low.minor + 1, 0)
        return low <= ref.version < high

    def __str__(self) -> str:
        return f"{self.name}@{self.operator}{self.version}"
