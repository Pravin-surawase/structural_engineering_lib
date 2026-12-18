"""Regression checks for the legacy xlwings worksheet preview."""

from types import SimpleNamespace
from unittest.mock import MagicMock

from structural_lib.services import excel_bridge


def test_legacy_shear_preview_rejects_nonpositive_link_diameter():
    assert excel_bridge.IS456_ShearSpacing(120, 300, 450, 25, 500, 8, 0.5) == 300
    for diameter in (0, -8):
        result = excel_bridge.IS456_ShearSpacing(120, 300, 450, 25, 500, diameter, 0.5)
        assert isinstance(result, str) and result.startswith("Error: dia_stirrup")


def test_legacy_sheet_requires_review_and_considers_shear(monkeypatch):
    book = MagicMock()
    sheet = book.sheets.add.return_value
    cells = {}
    sheet.range.side_effect = lambda address: cells.setdefault(address, MagicMock())
    monkeypatch.setattr(
        excel_bridge, "xw", SimpleNamespace(Book=SimpleNamespace(caller=lambda: book))
    )

    excel_bridge.create_design_sheet()

    assert cells["A1"].value[-1] == "Review status"
    assert "ISNUMBER(K2),ISNUMBER(N2)" in cells["Q2"].formula
    assert '"Review detailing"' in cells["Q2"].formula
    assert '"Safe"' not in cells["Q2"].formula
