"""The reference page of diagnostic codes is generated from the catalogue (DIA-4)."""
from pathlib import Path

from rodl.diagnostics import catalogue

PAGE = Path(__file__).resolve().parents[2] / "docs/okf/reference/diagnostic-codes.md"


def test_reference_page_is_up_to_date():
    assert PAGE.read_text(encoding="utf-8") == catalogue.render_reference(), (
        "regenerate with: python -m rodl.diagnostics.catalogue > " + str(PAGE))


def test_reference_page_lists_every_code():
    page = catalogue.render_reference()
    for code in catalogue.CATALOGUE.values():
        assert f"`{code.name}`" in page


def test_a_generated_page_is_stable():
    assert "\nstatus: stable\n" in catalogue.render_reference()
