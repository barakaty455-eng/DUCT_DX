"""Regression tests for the CAD Room Workspace dialog contract."""
import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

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
    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/selected-room.dxf", target_units="meters"
    )
    dialog.adapter.source_path = "/tmp/selected-room.dxf"
    dialog.adapter.resolved_units = "m"
    dialog.adapter.viewer.drawing = object()
    dialog.adapter.viewer.rooms = [object()]
    dialog.adapter.viewer.table.setRowCount(1)
    dialog.adapter.viewer.table.selectRow(0)

    dialog._update_selection_status()

    conditions = dialog._accept_conditions()
    assert all(conditions[name] for name in (
        "cad_import_present", "source_path_present",
        "cad_import_matches_active_source", "cad_import_targets_meters",
        "resolved_units_valid", "drawing_present", "selected_room", "worker_idle",
        "import_ready",
    ))
    assert dialog._update_accept_state() is True
    assert dialog.accept_button.isEnabled()


def test_accept_button_stays_disabled_without_resolved_units_or_room_selection(dialog):
    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/selected-room.dxf", target_units="meters"
    )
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
    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/selected-room.dxf", target_units="meters"
    )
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


def test_selected_g13_state_recovers_after_cad_worker_finishes(qapp, monkeypatch):
    """The visible selected-room status must recover after transient worker-busy state."""
    from pathlib import Path
    from PySide6.QtCore import QEventLoop, QThread, QTimer
    from CADViewer_Enhanced_Final.core import Room
    from integration.cadviewer_adapter import UNIT_SCALES

    from integration.cad_workspace_dialog import CADWorkspaceDialog

    dialog = CADWorkspaceDialog()
    path = Path(__file__).resolve().parents[1] / "CADViewer_Enhanced_Final" / "sample_real_plan.dxf"
    loop = QEventLoop()
    imported = {}
    dialog.adapter.import_dxf_async(
        path, "m",
        lambda units: (imported.update(units=units), loop.quit()),
        lambda message: (imported.update(error=message), loop.quit()),
    )
    QTimer.singleShot(30_000, loop.quit)
    loop.exec()
    qapp.processEvents()
    assert "error" not in imported
    assert dialog.adapter.cad_import is not None
    assert dialog.adapter.source_path == str(path)
    dialog.adapter._apply_units(str(path), None, "m")
    dialog.unit_override.setCurrentIndex(dialog.unit_override.findData("m"))
    dialog.adapter.viewer.drawing.unit_scale = UNIT_SCALES["m"]

    # G13 measurement fixture from G13.csv: area 33.39 m² and perimeter
    # 24.36 m to the table's two-decimal display precision.
    width = (12.18 + (14.7924 ** 0.5)) / 2
    height = (12.18 - (14.7924 ** 0.5)) / 2
    room = Room(
        points=[(0, 0), (width, 0), (width, height), (0, height)],
        name="G13",
    )
    dialog.adapter.viewer.rooms = [room]
    dialog.adapter.viewer.refresh_rooms()
    dialog.adapter.viewer.table.selectRow(0)

    class FinishingWorker(QThread):
        def run(self):
            self.msleep(250)

    worker = FinishingWorker()
    monkeypatch.setattr(dialog.adapter.viewer, "_worker", worker, raising=False)
    worker.start()
    dialog._update_selection_status()
    values = dialog._accept_conditions()
    assert values == {
        "cad_import_present": True,
        "source_path_present": True,
        "cad_import_matches_active_source": True,
        "cad_import_targets_meters": True,
        "resolved_units_valid": True,
        "drawing_present": True,
        "selected_row_present": True,
        "selected_room": True,
        "worker_idle": False,
        "import_ready": True,
    }
    assert room.area_m2() == pytest.approx(33.39, abs=0.01)
    assert room.perimeter_m() == pytest.approx(24.36, abs=0.01)
    assert dialog.adapter.viewer.table.item(0, 0).text() == "G13"
    assert dialog.adapter.viewer.table.item(0, 1).text() == "33.39"
    assert dialog.adapter.viewer.table.item(0, 2).text() == "24.36"
    assert dialog.selection_status.text() == (
        "1 room(s) selected. Review geometry, holes, and measurements in CADViewer."
    )
    assert not dialog.accept_button.isEnabled()

    loop = QEventLoop()
    worker.finished.connect(loop.quit)
    QTimer.singleShot(500, loop.quit)
    loop.exec()
    assert worker.wait(500)
    qapp.processEvents()

    assert dialog._accept_conditions()["worker_idle"] is True
    assert dialog.accept_button.isEnabled()
    dialog.accept_workspace()
    assert dialog.result() == QDialog.Accepted
    assert dialog.workspace_result is not None
    assert dialog.workspace_result.accepted_candidates[0].name == "G13"
    dialog.adapter.close()
    dialog.close()


def test_invalid_units_missing_import_and_stale_worker_stay_blocked(dialog, monkeypatch):
    from types import SimpleNamespace

    viewer = dialog.adapter.viewer
    viewer.drawing = object()
    viewer.rooms = [object()]
    viewer.table.setRowCount(1)
    viewer.table.selectRow(0)

    dialog.adapter.cad_import = None
    dialog.adapter.source_path = "/tmp/old.dxf"
    dialog.adapter.resolved_units = "m"
    assert not dialog._update_accept_state()
    assert not dialog.accept_button.isEnabled()
    viewer.table.setRowCount(2)
    viewer.rooms = [object()]
    viewer.table.clearSelection()
    viewer.table.selectRow(1)
    assert dialog._accept_conditions()["selected_row_present"] is True
    assert dialog._accept_conditions()["selected_room"] is False
    assert not dialog._update_accept_state()
    assert not dialog.accept_button.isEnabled()

    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/old.dxf", target_units="meters"
    )
    dialog.adapter.resolved_units = "unknown"
    assert not dialog._update_accept_state()
    assert not dialog.accept_button.isEnabled()

    dialog.adapter.resolved_units = "m"
    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/different.dxf", target_units="meters"
    )
    assert not dialog._update_accept_state()
    assert not dialog.accept_button.isEnabled()

    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/old.dxf", target_units="inches"
    )
    assert not dialog._update_accept_state()
    assert not dialog.accept_button.isEnabled()

    dialog.adapter.cad_import = SimpleNamespace(
        path="/tmp/old.dxf", target_units="meters"
    )
    class Worker:
        def isRunning(self):
            return True
    monkeypatch.setattr(viewer, "_worker", Worker(), raising=False)
    assert not dialog._update_accept_state()
    assert not dialog.accept_button.isEnabled()


def test_dxf_changed_after_import_cannot_be_accepted(qapp, tmp_path, monkeypatch):
    from pathlib import Path
    from PySide6.QtCore import QEventLoop, QTimer
    from PySide6.QtWidgets import QMessageBox
    from CADViewer_Enhanced_Final.core import Room

    from integration.cad_workspace_dialog import CADWorkspaceDialog

    source = Path(__file__).resolve().parents[1] / "CADViewer_Enhanced_Final" / "sample_real_plan.dxf"
    path = tmp_path / "plan.dxf"
    path.write_bytes(source.read_bytes())
    dialog = CADWorkspaceDialog()
    loop = QEventLoop()
    outcome = {}
    dialog.adapter.import_dxf_async(
        path, "m",
        lambda units: (outcome.update(units=units), loop.quit()),
        lambda message: (outcome.update(error=message), loop.quit()),
    )
    QTimer.singleShot(30_000, loop.quit)
    loop.exec()
    qapp.processEvents()
    assert "error" not in outcome
    # The result callback is queued before QThread.finished cleanup. Join the
    # native worker and deliver that cleanup before this test closes the
    # dialog, otherwise teardown can race the DXF parser thread.
    worker = dialog.adapter.viewer._worker
    if worker is not None:
        assert worker.wait(30_000)
        qapp.processEvents()
        assert dialog.adapter.viewer._worker is None
    assert dialog.adapter.source_sha256
    dialog.adapter.viewer.rooms = [
        Room(points=[(0, 0), (4, 0), (4, 4), (0, 4)], name="Review room")]
    dialog.adapter.viewer.refresh_rooms()
    dialog.adapter.viewer.table.selectRow(0)
    assert dialog._update_accept_state()

    path.write_bytes(path.read_bytes() + b"\n")
    warnings = []
    monkeypatch.setattr(
        QMessageBox, "warning", staticmethod(lambda *args, **kwargs: warnings.append(args[2])))
    dialog.accept_workspace()

    assert dialog.result() == QDialog.Rejected
    assert dialog.workspace_result is None
    assert not dialog.accept_button.isEnabled()
    assert "stale" in dialog.selection_status.text().lower()
    assert warnings and "changed after import" in warnings[0]
    dialog.adapter.close()
    dialog.close()
