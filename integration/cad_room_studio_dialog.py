"""Single-window CAD Room Studio orchestration.

The CAD capture page and engineering designer are hosted as child widgets in
one QDialog. A canonical ProjectRoom is created/resolved before the designer
page is constructed, so every downstream placement carries one stable ID.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QLabel, QMessageBox,
    QInputDialog, QStackedWidget, QVBoxLayout,
)

from integration.cad_workspace_dialog import CADWorkspaceDialog
from integration.project_room_service import ProjectRoomService


class CADRoomStudioDialog(QDialog):
    """One-window CAD import, canonical-room resolution, and room design flow."""

    def __init__(
        self,
        *,
        parent=None,
        project_room_service: ProjectRoomService,
        system_id: str,
        system_cfm: float,
        system_name: str,
        existing_room_data: dict | None = None,
        indoor_unit_id: str | None = None,
        n_target_provider: Callable | None = None,
        return_spec_provider: Callable | None = None,
        on_room_identity_resolved: Callable | None = None,
    ):
        super().__init__(parent)
        self.setWindowTitle(f"CAD Room Studio — {system_name}")
        self.resize(1480, 920)
        self.project_room_service = project_room_service
        self.system_id = str(system_id or "").strip()
        if not self.system_id:
            raise ValueError("CAD Room Studio requires an active system_id.")
        self.system_cfm = float(system_cfm or 0.0)
        self.system_name = str(system_name or self.system_id)
        self.existing_room_data = dict(existing_room_data or {})
        self.indoor_unit_id = str(indoor_unit_id).strip() if indoor_unit_id else None
        self.n_target_provider = n_target_provider
        self.return_spec_provider = return_spec_provider
        self.on_room_identity_resolved = on_room_identity_resolved
        self.workspace_result = None
        self.project_room = None
        self.result_data = None
        self._designer = None
        self._rejecting = False
        self._project_room_snapshot = None
        self._project_room_committed = False

        root = QVBoxLayout(self)
        self.stage_label = QLabel(
            "1 / 3 — Import CAD, use Detect Rooms or Draw Room, then select a room")
        self.stage_label.setWordWrap(True)
        root.addWidget(self.stage_label)
        self.room_summary = QLabel("")
        self.room_summary.setWordWrap(True)
        self.room_summary.setVisible(False)
        root.addWidget(self.room_summary)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        self.cad_page = CADWorkspaceDialog(self, embedded=True)
        self.cad_page.setWindowFlags(Qt.Widget)
        self.pages.addWidget(self.cad_page)
        self.cad_page.accepted.connect(self._on_cad_accepted)
        self.cad_page.rejected.connect(self._on_embedded_cad_rejected)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Cancel)
        self.buttons.rejected.connect(self.reject)
        root.addWidget(self.buttons)

    @staticmethod
    def _room_data(project_room, previous=None):
        vertices = tuple(project_room.exterior_polygon_m)
        if len(vertices) < 3:
            raise ValueError("The selected CAD room has fewer than three vertices.")
        walls = []
        for index, start in enumerate(vertices):
            end = vertices[(index + 1) % len(vertices)]
            length = math.dist(start, end)
            if not math.isfinite(length) or length <= 1e-8:
                raise ValueError("CAD room contains a zero-length or invalid wall.")
            walls.append({
                "length": length,
                "angle": math.degrees(math.atan2(
                    end[1] - start[1], end[0] - start[0])) % 360.0,
            })
        if (project_room.ceiling_height_m is not None
                and previous
                and previous.get("canonical_room_id") == project_room.project_room_id
                and previous.get("geometry_revision") == project_room.geometry_revision
                and previous.get("height") is not None
                and math.isclose(
                    float(previous["height"]),
                    float(project_room.ceiling_height_m),
                    rel_tol=0.0, abs_tol=1e-8)):
            data = dict(previous)
            data.update({
                "name": project_room.name,
                "canonical_room_id": project_room.project_room_id,
                "system_id": project_room.system_id,
                "geometry_revision": project_room.geometry_revision,
            })
            return data
        if project_room.ceiling_height_m is None:
            raise ValueError(
                "Ceiling height is missing. Enter a verified height before starting design.")
        return {
            "name": project_room.name,
            "canonical_room_id": project_room.project_room_id,
            "system_id": project_room.system_id,
            "geometry_revision": project_room.geometry_revision,
            "height": float(project_room.ceiling_height_m),
            "wall_thickness": 0.20,
            "origin": list(vertices[0]),
            "walls": walls,
            "openings": [],
            "diffusers": [],
            "returns": [],
            "dampers": [],
            "indoor_units": [],
            "outdoor_units": [],
            "layout_stale": True,
            "layout_validation_errors": [],
        }

    def _on_cad_accepted(self):
        result = self.cad_page.workspace_result
        if result is None:
            QMessageBox.warning(self, "CAD Room Studio",
                                "CAD capture did not return an accepted drawing.")
            return
        candidates = tuple(result.accepted_candidates)
        if not candidates:
            QMessageBox.warning(self, "CAD Room Studio",
                                "Select exactly one room candidate to continue.")
            return
        if len(candidates) == 1:
            candidate = candidates[0]
        else:
            labels = [f"{candidate.name} | {candidate.candidate_id}" for candidate in candidates]
            selected, ok = QInputDialog.getItem(
                self, "Choose design room", "Select the room to design:", labels, 0, False)
            if not ok or selected not in labels:
                self.cad_page.resume_capture()
                return
            candidate = candidates[labels.index(selected)]

        if candidate.interior_holes_m:
            QMessageBox.warning(
                self, "Unsupported room topology",
                "This designer path cannot yet preserve interior holes. "
                "No canonical room or design was created.")
            self.cad_page.resume_capture()
            return

        if candidate.ceiling_height_m is None:
            height, ok = QInputDialog.getDouble(
                self, "Verified ceiling height",
                "Ceiling height (m). Enter a measured/project-specified value:",
                0.0, 0.1, 100.0, 3)
            if not ok or height <= 0:
                self.cad_page.resume_capture()
                return
            candidate = replace(candidate, ceiling_height_m=float(height))

        candidate = replace(
            candidate,
            metadata={
                **dict(candidate.metadata),
                "source_sha256": str(result.source_sha256 or ""),
                "resolved_units": result.resolved_units,
            },
        )
        try:
            # Canonical mutations stay provisional until the complete Studio
            # draft is accepted. Live edits are rolled back if the user cancels.
            self._project_room_snapshot = self.project_room_service.create_snapshot()
            accepted = self.project_room_service.accept(self.system_id, (candidate,))
            if accepted.errors:
                raise ValueError("; ".join(error.message for error in accepted.errors))
            if accepted.accepted:
                project_room = accepted.accepted[0]
            elif accepted.duplicate_ids:
                project_room = self.project_room_service.find_room(
                    accepted.duplicate_ids[0])
            else:
                raise ValueError("Canonical room service returned no room identity.")
            if project_room is None:
                raise ValueError("Canonical room could not be restored from the registry.")
            if project_room.system_id != self.system_id:
                raise ValueError("Canonical room belongs to a different HVAC system.")
            room_data = self._room_data(project_room, self.existing_room_data)
        except (KeyError, TypeError, ValueError) as exc:
            QMessageBox.warning(self, "Canonical room unavailable", str(exc))
            self._rollback_uncommitted_room()
            self.cad_page.resume_capture()
            return

        # Identity is now durable in the canonical service before the designer exists.
        self.workspace_result = result
        self.project_room = project_room
        self.room_summary.setVisible(True)
        self.room_summary.setText(
            f"Room: {project_room.name}\n"
            f"project_room_id: {project_room.project_room_id}\n"
            f"System: {project_room.system_id}\n"
            f"Geometry revision: {project_room.geometry_revision}\n"
            f"Ceiling height: {project_room.ceiling_height_m:.3f} m"
        )
        try:
            from room_designer import RoomDesignerDialog
            self._designer = RoomDesignerDialog(
                parent=self,
                room_data=room_data,
                system_cfm=self.system_cfm,
                system_name=self.system_name,
                n_target_provider=self.n_target_provider,
                return_spec_provider=self.return_spec_provider,
                system_id=self.system_id,
                project_room_id=project_room.project_room_id,
                equipment_indoor_unit_id=self.indoor_unit_id,
                on_geometry_changed=self._on_designer_geometry_changed,
            )
            self._designer.setWindowFlags(Qt.Widget)
            self.pages.addWidget(self._designer)
            self.pages.setCurrentWidget(self._designer)
            self.stage_label.setText("2 / 3 — Edit doors, windows, equipment, diffusers and throw screening")
            self._designer.accepted.connect(self._on_designer_accepted)
            self._designer.rejected.connect(self.reject)
        except (ImportError, RuntimeError, TypeError, ValueError) as exc:
            QMessageBox.critical(self, "Room Designer unavailable", str(exc))
            self.reject()

    def _on_designer_geometry_changed(self, exterior_polygon_m, ceiling_height_m):
        """Commit each validated edit to the canonical room during the Studio session."""
        if self.project_room is None:
            raise ValueError("Cannot synchronize geometry before canonical room resolution.")
        updated = self.project_room_service.update_geometry(
            self.system_id,
            self.project_room.project_room_id,
            exterior_polygon_m,
            self.project_room.interior_holes_m,
            ceiling_height_m=ceiling_height_m,
        )
        self.project_room = updated
        self.room_summary.setText(
            f"Room: {updated.name}\n"
            f"project_room_id: {updated.project_room_id}\n"
            f"System: {updated.system_id}\n"
            f"Geometry revision: {updated.geometry_revision}\n"
            f"Ceiling height: {updated.ceiling_height_m:.3f} m\n"
            "Live canonical geometry synchronized; dependent results marked stale."
        )
        return updated

    def _on_designer_accepted(self):
        if self._designer is None or self.project_room is None:
            return
        try:
            result = self._designer.get_result_data()
            room_data = result.get("room_dict") or {}
            if room_data.get("canonical_room_id") != self.project_room.project_room_id:
                raise ValueError("Designer result changed or lost project_room_id.")
            if result.get("height_m") is None or float(result["height_m"]) <= 0:
                raise ValueError("A verified ceiling height is required to save the design.")
            for item in room_data.get("outdoor_units", []):
                if item.get("project_room_id") != self.project_room.project_room_id:
                    raise ValueError("Outdoor Unit is linked to a different canonical room.")
                if item.get("system_id") != self.system_id:
                    raise ValueError("Outdoor Unit is linked to a different HVAC system.")
                if item.get("coordinate_space") != "site":
                    raise ValueError("Outdoor Unit coordinates must use site coordinates.")
            self.result_data = result
            if self.on_room_identity_resolved is not None:
                self.on_room_identity_resolved(self.project_room)
            self._project_room_committed = True
            self._project_room_snapshot = None
            self.stage_label.setText("3 / 3 — Draft captured; ready for project persistence")
            super().accept()
        except (KeyError, TypeError, ValueError) as exc:
            QMessageBox.warning(self, "Studio draft not saved", str(exc))

    def get_result_data(self):
        if self.result_data is None or self.project_room is None:
            raise RuntimeError("CAD Room Studio has no accepted design result.")
        return {
            "workspace_result": self.workspace_result,
            "project_room": self.project_room,
            "system_id": self.system_id,
            "result": self.result_data,
        }

    def _rollback_uncommitted_room(self):
        """Restore canonical room/dependency state when the Studio is cancelled."""
        if self._project_room_snapshot is None or self._project_room_committed:
            return
        self.project_room_service.restore_snapshot(self._project_room_snapshot)
        self._project_room_snapshot = None
        self.project_room = None
        self.result_data = None

    def _on_embedded_cad_rejected(self):
        if self._rejecting:
            return
        self._rollback_uncommitted_room()
        self._rejecting = True
        super().reject()

    def reject(self):
        if self._rejecting:
            return
        self._rollback_uncommitted_room()
        self._rejecting = True
        if self.cad_page is not None:
            self.cad_page.reject()
        super().reject()
