import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QMessageBox, QScrollArea


def test_diffuser_actions_stay_visible_and_details_preserve_limitations(monkeypatch):
    import main

    app = QApplication.instance() or QApplication([])
    window = main.App()
    window._startup_tasks_started = True
    try:
        window.resize(1366, 768)
        window.stack.setCurrentIndex(5)
        window.show()
        app.processEvents()
        workflow = window.findChild(QScrollArea, "workflow")
        assert workflow is not None
        assert workflow.horizontalScrollBar().maximum() == 0
        for button in window.step_btns:
            assert button.isVisible()
            assert button.width() >= button.sizeHint().width()
        for button in (window.diff_recalc_btn, window.diff_auto_btn):
            assert button.isVisible()
            parent = button.parentWidget()
            scroll_areas = 0
            while parent is not None:
                scroll_areas += isinstance(parent, QScrollArea)
                parent = parent.parentWidget()
            # The application wraps each page in one outer scroll area.
            assert scroll_areas == 1
        messages = []
        monkeypatch.setattr(QMessageBox, "information", lambda *args: messages.append(args[2]))
        window.diffuser_catalog_details_btn.click()
        assert "automatic selection" in messages[0]
        assert "0.13 ft²" in messages[0]
        assert "preliminary" in messages[0]
    finally:
        window.close()
        app.processEvents()
