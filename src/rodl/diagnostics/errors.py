"""An exception for callers who prefer exceptions to diagnostics in results."""
from __future__ import annotations

from collections.abc import Iterable, Sequence

from .model import Diagnostic
from .render import render_text


class DiagnosticsError(Exception):
    """Raised by `raise_for_errors()`; `diagnostics` holds the errors of the result. Installed files are shown from
    their package for the ament prefixes given."""

    def __init__(self, diagnostics: Iterable[Diagnostic], prefixes: Sequence[str] = ()):
        self.diagnostics = list(diagnostics)
        super().__init__("\n\n".join(render_text(d, prefixes) for d in self.diagnostics))
