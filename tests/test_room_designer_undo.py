import os
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from room_designer import Room, RoomDesignerDialog, Wall


def test_undo_redo_syncs_geometry_and_keeps_revisions_monotonic(monkeypatch):
    import room_designer

    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    room = Room(
        name="Office", canonical_room_id="ROOM-1", system_id="SYS-1",
        geometry_revision=2,
        walls=[Wall(5, 0), Wall(4, 90), Wall(5, 180), Wall(4, 270)],
    )
    changes = []

    def sync(polygon, height):
        changes.append((polygon, height))
        return SimpleNamespace(project_room_id="ROOM-1", geometry_revision=2 + len(changes))

    dialog = RoomDesignerDialog(
        room_data=room.to_dict(), project_room_id="ROOM-1", system_id="SYS-1",
        on_geometry_changed=sync,
    )
    try:
        dialog.show()
        dialog.activateWindow()
        dialog.plan.setFocus()
        app.processEvents()
        canonical_room = dialog.room
        dialog.height_spin.setValue(3.2)
        assert dialog.room.geometry_revision == 3
        assert dialog.room.layout_stale
        QTest.keyClick(dialog.plan, Qt.Key_Z, Qt.ControlModifier)
        app.processEvents()
        assert dialog.room is canonical_room
        assert dialog.room.height == pytest.approx(2.8)
        assert dialog.room.geometry_revision == 4
        assert dialog.room.layout_stale
        assert dialog.plan.room is canonical_room
        QTest.keyClick(dialog.plan, Qt.Key_Y, Qt.ControlModifier)
        app.processEvents()
        assert dialog.room.height == pytest.approx(3.2)
        assert dialog.room.geometry_revision == 5
        assert [height for _, height in changes] == pytest.approx([3.2, 2.8, 3.2])
        dialog.undo_edit()
        dialog.height_spin.setValue(3.4)
        assert not dialog.btn_redo.isEnabled()
    finally:
        dialog.close()
        app.processEvents()
