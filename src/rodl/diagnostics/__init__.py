"""Structured diagnostics: model, catalogue of codes, rendering (DIA-1, DIA-2, DIA-4)."""
from . import catalogue
from .catalogue import CATALOGUE
from .errors import DiagnosticsError
from .model import Code, Diagnostic, Entry, Fix, Location, Related, Severity
from .render import render_github, render_gitlab, render_json, render_text

__all__ = ["CATALOGUE", "Code", "Diagnostic", "DiagnosticsError", "Entry", "Fix", "Location", "Related", "Severity", "catalogue",
           "render_github", "render_gitlab", "render_json", "render_text"]
