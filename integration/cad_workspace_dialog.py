"""Modal CAD room capture dialog for the production HVAC application."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFileDialog, QLabel, QMessageBox,
    QVBoxLayout,
)

from .cadviewer_adapter import CadViewerAdapter, UNIT_SCALES
from .project_room_service import RoomCandidate
from duct_design.cad.models import CadImport
import ui_theme


@dataclass(frozen=True)
class CADWorkspaceResult:
    accepted_candidates: tuple[RoomCandidate, ...]
    source_drawing: str
    resolved_units: str | None
    acceptance_status: str
    cad_import: CadImport
    source_sha256: str = ""


class CADWorkspaceDialog(QDialog):
    """Capture-only wrapper; it never mutates application room state."""

    # Ordered most-upstream gate first so the reported reason is actionable.
    _ACCEPT_REASON_ORDER = (
        "cad_import_present", "source_path_present", "drawing_present",
        "cad_import_matches_active_source", "cad_import_targets_meters",
        "resolved_units_valid", "selected_row_present", "selected_room",
        "worker_idle", "import_ready",
    )
    _ACCEPT_REASONS = {
        "cad_import_present": "Import a DXF drawing with the Import DXF button first.",
        "source_path_present": "Import a DXF drawing with the Import DXF button first.",
        "drawing_present": "Import a DXF drawing with the Import DXF button first.",
        "cad_import_matches_active_source": (
            "The imported DXF no longer matches the active source; import it again."),
        "cad_import_targets_meters": "Resolve the drawing units to metres before accepting rooms.",
        "resolved_units_valid": "Resolve the drawing units before accepting rooms.",
        "selected_row_present": "Select a room row in the table.",
        "selected_room": "The selected table row is not a supported room.",
        "worker_idle": "CAD processing is still running; wait for it to finish.",
        "import_ready": "Finish importing the DXF and resolving its units.",
    }

    def __init__(self, parent=None, *, embedded=False):
        super().__init__(parent)
        self.setWindowTitle("CAD Room Workspace")
        self.resize(1350, 850)
        # Keep QDialog.result() callable; the captured payload has its own name.
        self.workspace_result: Optional[CADWorkspaceResult] = None
        self.embedded = embedded
        self._close_pending = False
        self._accept_waiting_worker = None
        self.adapter = CadViewerAdapter(self)
        # The embedded viewer's Open action bypasses the engineering import
        # adapter (CadImport, units, source fingerprint and provenance).
        # Force this workspace through the explicit Import DXF action above.
        self.adapter.viewer.a_open.setEnabled(False)
        self.adapter.viewer.a_open.setToolTip(
            "Use the Import DXF button above to create the engineering CAD import."
        )

        layout = QVBoxLayout(self)
        self.unit_status = QLabel(
            "Use Import DXF above to create the engineering CAD import. DXF units are "
            "resolved from metadata when reliable; otherwise choose drawing units explicitly."
        )
        self.unit_status.setWordWrap(True)
        layout.addWidget(self.unit_status)
        self.unit_override = QComboBox()
        self.unit_override.addItem("Choose units for unitless/ambiguous DXF…", None)
        for unit in UNIT_SCALES:
            self.unit_override.addItem(unit, unit)
        self.unit_override.setToolTip("Used only when the DXF does not contain reliable unit metadata.")
        layout.addWidget(self.unit_override)
        self.import_button = QDialogButtonBox()
        self.import_button.addButton("Import DXF", QDialogButtonBox.ActionRole)
        self.import_button.clicked.connect(self.import_dxf)
        layout.addWidget(self.import_button)
        layout.addWidget(self.adapter.viewer, 1)
        self.adapter.viewer.table.itemSelectionChanged.connect(self._update_selection_status)
        self.selection_status = QLabel(
            "Import a drawing, then use Detect Rooms or Draw Room. Select a room row to continue.")
        self.selection_status.setWordWrap(True)
        layout.addWidget(self.selection_status)
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.NoButton if embedded else QDialogButtonBox.Cancel)
        self.accept_button = self.buttons.addButton("Accept selected rooms", QDialogButtonBox.AcceptRole)
        self.accept_button.setEnabled(False)
        ui_theme.set_disabled_reason(
            self.accept_button, self._ACCEPT_REASONS["cad_import_present"])
        self.buttons.rejected.connect(self.reject)
        self.accept_button.clicked.connect(self.accept_workspace)
        layout.addWidget(self.buttons)
        self.unit_override.currentIndexChanged.connect(self._update_unit_status)

    def import_dxf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import DXF", "", "DXF files (*.dxf)")
        if not path:
            return

        self.import_button.setEnabled(False)
        self.accept_button.setEnabled(False)

        def imported(resolved):
            self.import_button.setEnabled(True)
            self.unit_status.setText(
                f"Resolved units: {resolved} ({UNIT_SCALES[resolved]} m per drawing unit). "
                "Conversion to metres occurs once when rooms are accepted."
            )
            self._update_selection_status()
            self._update_accept_state()

        def failed(message):
            self.import_button.setEnabled(True)
            self.accept_button.setEnabled(False)
            self._update_accept_state()
            QMessageBox.warning(self, "DXF import", message)

        self.adapter.import_dxf_async(
            path, self.unit_override.currentData(), imported, failed)

    def _update_unit_status(self):
        if self.adapter.source_path:
            return
        selected = self.unit_override.currentData()
        self.unit_status.setText(
            "Explicit override selected: " + str(selected)
            if selected else
            "DXF units are resolved from metadata when reliable. If metadata is missing, "
            "choose the drawing units explicitly before accepting rooms."
        )

    def _update_selection_status(self):
        rows = sorted({index.row() for index in self.adapter.viewer.table.selectedIndexes()})
        self.selection_status.setText(
            f"{len(rows)} room(s) selected. Review geometry, holes, and measurements in CADViewer."
            if rows else "No rooms selected. Select one or more room rows before accepting."
        )
        self._update_accept_state()

    def resume_capture(self):
        """Keep the loaded drawing available when Studio cannot use a room."""
        self.workspace_result = None
        self.selection_status.setText(
            "Use Detect Rooms or Draw Room, then select a supported room in the table.")
        self._update_accept_state()

    def _update_accept_state(self):
        """Keep acceptance enabled only when the imported CAD state is usable."""
        conditions = self._accept_conditions()
        # Every disabled state explains *why* it is unavailable (tooltip +
        # accessible description), so a greyed-out button is never a dead end.
        reason = ui_theme.explain_enabled_state(
            self.accept_button, conditions, self._ACCEPT_REASONS,
            self._ACCEPT_REASON_ORDER, enabled=all(conditions.values()))
        ready = not reason
        if conditions["selected_room"] and conditions["import_ready"] and not conditions["worker_idle"]:
            self._schedule_accept_refresh()
        else:
            self._accept_waiting_worker = None
        return ready

    def _accept_conditions(self) -> dict[str, bool]:
        """Expose each independent acceptance gate for diagnostics and tests."""
        viewer = self.adapter.viewer
        selected_rows = {
            index.row() for index in viewer.table.selectedIndexes()
        }
        selected_room = any(
            0 <= row < len(getattr(viewer, "rooms", ()))
            for row in selected_rows
        )
        import_ready = (
            self.adapter.cad_import is not None
            and bool(self.adapter.source_path)
            and self._cad_import_matches_active_source()
            and getattr(self.adapter.cad_import, "target_units", None) == "meters"
            and self.adapter.resolved_units in UNIT_SCALES
            and getattr(viewer, "drawing", None) is not None
        )
        return {
            "cad_import_present": self.adapter.cad_import is not None,
            "source_path_present": bool(self.adapter.source_path),
            "cad_import_matches_active_source": self._cad_import_matches_active_source(),
            "cad_import_targets_meters": (
                getattr(self.adapter.cad_import, "target_units", None) == "meters"
            ),
            "resolved_units_valid": self.adapter.resolved_units in UNIT_SCALES,
            "drawing_present": getattr(viewer, "drawing", None) is not None,
            "selected_row_present": bool(selected_rows),
            "selected_room": selected_room,
            "worker_idle": self._busy_worker() is None,
            "import_ready": bool(import_ready),
        }

    def _cad_import_matches_active_source(self) -> bool:
        cad_import = self.adapter.cad_import
        if cad_import is None or not self.adapter.source_path:
            return False
        try:
            return Path(cad_import.path).resolve() == Path(self.adapter.source_path).resolve()
        except (AttributeError, OSError, TypeError, ValueError):
            return False

    def _schedule_accept_refresh(self):
        """Recheck after a worker exits so transient busy state cannot stick."""
        worker = self._busy_worker()
        if worker is None or worker is self._accept_waiting_worker:
            return
        finished = getattr(worker, "finished", None)
        if finished is None:
            return
        self._accept_waiting_worker = worker
        try:
            finished.connect(self._refresh_accept_after_worker, Qt.ConnectionType.QueuedConnection)
            # The thread may finish after the running check but before the
            # signal connection. Recheck after connecting to close that race.
            if not worker.isRunning():
                QTimer.singleShot(0, self._refresh_accept_after_worker)
        except (AttributeError, RuntimeError, TypeError):
            self._accept_waiting_worker = None

    def _refresh_accept_after_worker(self):
        self._accept_waiting_worker = None
        self._update_accept_state()

    def accept_workspace(self):
        if not self._update_accept_state():
            QMessageBox.information(
                self, "CAD import not ready",
                "Finish importing the DXF, resolve its drawing units, and select at least one room."
            )
            return
        try:
            current_digest = self.adapter._source_fingerprint(self.adapter.source_path)
        except (OSError, TypeError, ValueError) as exc:
            current_digest = None
            stale_detail = str(exc)
        else:
            stale_detail = "the DXF content changed after import"
        if (not self.adapter.source_sha256
                or current_digest != self.adapter.source_sha256):
            self.accept_button.setEnabled(False)
            self.selection_status.setText(
                "The imported DXF is stale. Import the current drawing again before accepting rooms.")
            QMessageBox.warning(
                self, "CAD import is stale",
                f"The source drawing no longer matches the geometry shown in CADViewer; "
                f"acceptance is blocked. {stale_detail}",
            )
            return
        try:
            candidates = self.adapter.candidates()
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot accept rooms", str(exc))
            return
        if not candidates:
            QMessageBox.information(self, "No rooms selected", "Select at least one room to accept.")
            return
        if self.adapter.cad_import is None:
            QMessageBox.warning(
                self, "CAD import incomplete",
                "The engineering CAD representation was not created. No rooms can be synchronized.")
            return
        self.workspace_result = CADWorkspaceResult(
            accepted_candidates=candidates,
            source_drawing=self.adapter.source_path,
            resolved_units=self.adapter.resolved_units,
            acceptance_status="accepted",
            cad_import=self.adapter.cad_import,
            source_sha256=str(self.adapter.source_sha256 or ""),
        )
        self.accept()

    def _busy_worker(self):
        """Return the CADViewer worker if a CAD operation is still running."""
        worker = getattr(self.adapter.viewer, "_worker", None)
        return worker if worker is not None and worker.isRunning() else None

    def _defer_until_idle(self, action, attempts=100):
        """Request cancellation and retry closing without blocking the GUI thread.

        A QThread must never be destroyed while it is still running. If the
        worker does not stop within the bounded polling window, leave the
        workspace open with an explicit status message; the user can retry
        after the operation finishes.
        """
        worker = self._busy_worker()
        if worker is None:
            self._close_pending = False
            action()
            return
        worker.requestInterruption()
        if not self._close_pending:
            self._close_pending = True
            self.selection_status.setText(
                "Cancelling the current CAD operation before closing the workspace…")
        if attempts <= 0:
            self._close_pending = False
            self.selection_status.setText(
                "The CAD operation is still running. The workspace was kept open "
                "to avoid destroying an active worker. Try closing again when it finishes.")
            return
        QTimer.singleShot(50, lambda: self._defer_until_idle(action, attempts - 1))

    def reject(self):
        if self._busy_worker() is not None:
            self._defer_until_idle(self.reject)
            return
        self._close_pending = False
        self.workspace_result = None
        self.adapter.close()
        super().reject()

    def accept(self):
        if self._busy_worker() is not None:
            QMessageBox.information(
                self, "CAD operation in progress",
                "Wait for the CAD operation to finish before accepting rooms.")
            return
        if self.embedded:
            # Studio may need the drawing again if the chosen room is unsupported
            # or a prompt is cancelled. Keep the viewer and its document alive.
            self.accepted.emit()
            return
        self.adapter.close()
        super().accept()

    def closeEvent(self, event):
        if self._busy_worker() is not None:
            event.ignore()
            self._defer_until_idle(self.close)
            return
        self._close_pending = False
        self.adapter.close()
        event.accept()
