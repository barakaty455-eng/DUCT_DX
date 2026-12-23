import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from duct_design.qt_page import DuctDesignTab
from duct_design.round import RoundDuctInput, size_round_duct


def test_round_independent_sizing_uses_round_engine_and_restores_shape(monkeypatch):
    import duct_design.qt_page as qt_page

    app = QApplication.instance() or QApplication([])
    page = DuctDesignTab()
    calls = []

    def observe(segment, options):
        result = size_round_duct(segment, options)
        calls.append((segment, options, result))
        return result

    monkeypatch.setattr(qt_page, "size_round_duct", observe)
    try:
        page.sizing_mode.setCurrentText("Target Friction")
        page.sizing_shape.setCurrentText("Round")
        assert page.sizing_mode.currentText() == "Size by Constraints"
        assert not page.sizing_mode.isEnabled()
        assert page.calculate()
        segment, options, result = calls[0]
        assert isinstance(segment, RoundDuctInput)
        assert result.velocity_fpm <= options.max_velocity_fpm
        assert result.friction_rate_inwg_100ft <= options.max_friction_inwg_100ft
        assert page.results_table.item(0, 1).text() == f"{result.diameter_in:g}"
        assert page.results_table.horizontalHeaderItem(1).text() == "Diameter (in)"
        saved = page.to_project_data()
        restored = DuctDesignTab()
        try:
            assert restored.restore_project_data(saved)
            assert restored.sizing_shape.currentText() == "Round"
            assert restored.results_table.rowCount() == 0
        finally:
            restored.close()
        page.sizing_shape.setCurrentText("Rectangular")
        assert page.results_table.rowCount() == 0
        assert page.sizing_mode.isEnabled()
    finally:
        page.close()
        app.processEvents()
