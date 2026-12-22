"""Regression tests for the CAD Room Workspace dialog contract."""
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture()
def dialog(qapp):
    from integration.cad_workspace_dialog import CADWorkspaceDialog

    dlg = CADWorkspaceDialog()
    yield dlg
    dlg.adapter.close()
    dlg.deleteLater()
    qapp.processEvents()


def test_embedded_viewer_open_is_disabled_to_require_engineering_import(dialog):
    assert dialog.adapter.viewer.a_open.isEnabled() is False
    assert "Import DXF" in dialog.adapter.viewer.a_open.toolTip()


def test_dialog_result_method_is_not_shadowed(dialog):
    assert dialog.workspace_result is None
    assert callable(dialog.result)
    assert dialog.result() == QDialog.Rejected


def test_reject_clears_workspace_result_and_keeps_result_callable(dialog):
    dialog.workspace_result = "sentinel"
    dialog.reject()
    assert dialog.workspace_result is None
    assert dialog.result() == QDialog.Rejected


def test_close_is_deferred_instead_of_dropped_while_worker_runs(dialog, monkeypatch):
    """A close request asks the worker to stop and gives visible feedback."""
    calls = []

    class FakeWorker:
        def __init__(self):
            self.interrupted = False

        def isRunning(self):
            return True

        def requestInterruption(self):
            self.interrupted = True
            calls.append("interrupt")

    worker = FakeWorker()
    monkeypatch.setattr(dialog.adapter.viewer, "_worker", worker, raising=False)
    scheduled = []
    monkeypatch.setattr(
        "integration.cad_workspace_dialog.QTimer.singleShot",
        lambda delay, callback: scheduled.append((delay, callback)),
    )

    dialog.reject()

    assert worker.interrupted is True
    assert dialog._close_pending is True
    assert "Cancelling" in dialog.selection_status.text()
    assert scheduled and scheduled[0][0] == 50


def test_worker_timeout_does_not_force_destroy_running_qthread(dialog, monkeypatch):
    """A worker that ignores interruption must not be destroyed with its dialog."""
    class FakeWorker:
        def isRunning(self):
            return True

        def requestInterruption(self):
            pass

    monkeypatch.setattr(dialog.adapter.viewer, "_worker", FakeWorker(), raising=False)
    dialog._defer_until_idle(dialog.reject, attempts=0)

    assert dialog._close_pending is False
    assert "kept open" in dialog.selection_status.text()
    assert dialog.result() == QDialog.Rejected


def test_accept_button_tracks_selected_room_and_resolved_import(dialog):
    dialog.adapter.cad_import = object()
    dialog.adapter.source_path = "/tmp/selected-room.dxf"
    dialog.adapter.resolved_units = "m"
    dialog.adapter.viewer.drawing = object()
    dialog.adapter.viewer.rooms = [object()]
    dialog.adapter.viewer.table.setRowCount(1)
    dialog.adapter.viewer.table.selectRow(0)

    dialog._update_selection_status()

    assert dialog._update_accept_state() is True
    assert dialog.accept_button.isEnabled()


def test_accept_button_stays_disabled_without_resolved_units_or_room_selection(dialog):
    dialog.adapter.cad_import = object()
    dialog.adapter.source_path = "/tmp/selected-room.dxf"
    dialog.adapter.resolved_units = None
    dialog.adapter.viewer.drawing = object()
    dialog.adapter.viewer.rooms = [object()]
    dialog.adapter.viewer.table.setRowCount(1)
    dialog.adapter.viewer.table.selectRow(0)

    assert dialog._update_accept_state() is False
    assert not dialog.accept_button.isEnabled()

    dialog.adapter.resolved_units = "m"
    dialog.adapter.viewer.table.clearSelection()
    assert dialog._update_accept_state() is False
    assert not dialog.accept_button.isEnabled()


def test_accept_button_stays_disabled_while_cad_worker_is_running(dialog, monkeypatch):
    dialog.adapter.cad_import = object()
    dialog.adapter.source_path = "/tmp/selected-room.dxf"
    dialog.adapter.resolved_units = "m"
    dialog.adapter.viewer.drawing = object()
    dialog.adapter.viewer.rooms = [object()]
    dialog.adapter.viewer.table.setRowCount(1)
    dialog.adapter.viewer.table.selectRow(0)

    class FakeWorker:
        def isRunning(self):
            return True

    monkeypatch.setattr(dialog.adapter.viewer, "_worker", FakeWorker(), raising=False)

    assert dialog._update_accept_state() is False
    assert not dialog.accept_button.isEnabled()
