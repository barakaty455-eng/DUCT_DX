import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication


def test_auto_design_uses_the_existing_cad_routing_controller():
    import main

    app = QApplication.instance() or QApplication([])
    window = main.App()
    window._startup_tasks_started = True
    try:
        duct = window.duct_design_page
        cad = window.cad_page
        assert duct.workspace_tabs.tabText(3) == "Auto Design"
        assert duct.auto_design_scroll.widget() is cad.auto_design_workspace
        assert cad.auto_design_workspace.isAncestorOf(cad.p6_route_button)
        assert not cad.isAncestorOf(cad.auto_design_workspace)
        assert cad.p6_route_button.isEnabled()
        assert not cad.generate_spatial_routes()
        assert "obstacle layer" in cad.p6_status.text().lower()
        assert not cad.p6_export_button.isEnabled()
    finally:
        window.close()
        app.processEvents()
