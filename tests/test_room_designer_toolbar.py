import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QMessageBox

from room_designer import Room, RoomDesignerDialog, Wall


@pytest.fixture
def designer(monkeypatch):
    import room_designer

    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    room = Room(
        name="Office", canonical_room_id="ROOM-1", system_id="SYS-1",
        geometry_revision=2,
        walls=[Wall(5, 0), Wall(4, 90), Wall(5, 180), Wall(4, 270)],
    )
    dialog = RoomDesignerDialog(
        room_data=room.to_dict(), project_room_id="ROOM-1", system_id="SYS-1",
    )
    dialog.resize(1366, 768)
    dialog.show()
    app.processEvents()
    yield dialog
    dialog.close()
    app.processEvents()


def test_toolbar_tools_fit_and_only_current_tool_is_highlighted(designer):
    buttons = (
        designer.btn_draw, designer.btn_select, designer.btn_pick_close,
        designer.btn_del_wall, designer.btn_door, designer.btn_window,
        designer.btn_damper, designer.btn_indoor_unit, designer.btn_outdoor_unit,
        designer.btn_auto_dist, designer.btn_fit, designer.btn_clear,
        designer.btn_export_dxf, designer.chk_osnap, designer.chk_ortho,
    )
    assert all(button.isVisible() for button in buttons)
    assert all(designer.rect().contains(
        button.mapTo(designer, button.rect().bottomRight())) for button in buttons)
    designer.btn_draw.click()
    assert designer.btn_draw.styleSheet()
    assert not designer.btn_select.styleSheet()
    QTest.keyClick(designer.plan, Qt.Key_Escape)
    assert designer.btn_select.styleSheet()
    assert not designer.btn_draw.styleSheet()
    assert designer.tabs.tabText(0).replace("&&", "&") == "📐 2D Floor Plan & Diffusers"


def test_clear_requires_confirmation_and_preserves_canonical_identity(designer, monkeypatch):
    original_room = designer.room
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.No)
    designer.action_clear()
    assert len(designer.room.walls) == 4
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    designer.action_clear()
    assert designer.room is original_room
    assert designer.room.canonical_room_id == "ROOM-1"
    assert designer.room.system_id == "SYS-1"
    assert not designer.room.walls
    assert designer.room.layout_stale
    assert designer.room.geometry_revision == 3
