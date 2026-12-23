"""PHASE 12 UI acceptance tests (real production Qt widgets).

These tests drive the actual widgets with ``QTest`` and real signal delivery so a
passing result proves a user-visible interaction, not merely that a method
exists. They cover the diffuser-distribution workflow stages PHASE 12 audits:
indoor-unit placement confirmation, blocked automatic distribution, manual
diffuser movement, and blocked-operation messages on the Diffuser Selection page.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def no_modal_dialogs(monkeypatch):
    """Never block the offscreen event loop on a modal message box."""
    for name in ("warning", "information", "critical"):
        monkeypatch.setattr(
            QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.Ok))
    monkeypatch.setattr(
        QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))


def _capture_dialogs(monkeypatch):
    """Record QMessageBox text; questions auto-accept. Overrides the autouse spy."""
    captured = {"warning": [], "information": [], "critical": []}

    def record(kind):
        def spy(parent=None, title="", text="", *args, **kwargs):
            captured[kind].append((str(title), str(text)))
            return QMessageBox.Ok
        return staticmethod(spy)

    for kind in captured:
        monkeypatch.setattr(QMessageBox, kind, record(kind))
    monkeypatch.setattr(
        QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))
    return captured


@pytest.fixture
def designer(qapp, monkeypatch):
    import room_designer

    monkeypatch.setattr(room_designer, "HAS_3D", False)
    room = room_designer.Room(
        name="Office", canonical_room_id="ROOM-1", system_id="SYS-1",
        geometry_revision=2,
        walls=[room_designer.Wall(5, 0), room_designer.Wall(4, 90),
               room_designer.Wall(5, 180), room_designer.Wall(4, 270)],
    )
    dialog = room_designer.RoomDesignerDialog(
        room_data=room.to_dict(), system_cfm=500.0, system_name="SYS-1",
        project_room_id="ROOM-1", system_id="SYS-1",
        equipment_indoor_unit_id="IU-1",
    )
    dialog.resize(1366, 768)
    dialog.show()
    qapp.processEvents()
    yield dialog
    dialog.close()
    qapp.processEvents()


# ---------------------------------------------------------------------------
# Indoor Unit placement confirmation (Room Designer)
# ---------------------------------------------------------------------------


def test_confirm_unit_button_enabled_only_after_indoor_unit_selected(designer, qapp):
    assert designer.btn_confirm_unit.isEnabled() is False
    assert designer.plan.add_indoor_unit_at(2.5, 2.0) is True
    qapp.processEvents()
    # Placing emits component_selection_changed -> confirmation control enables.
    assert designer.plan.selected_component == ("indoor_unit", 0)
    assert designer.btn_confirm_unit.isEnabled() is True


def test_confirming_unit_location_records_then_move_clears_it(designer, qapp):
    assert designer.plan.add_indoor_unit_at(2.5, 2.0) is True
    qapp.processEvents()
    assert designer.confirm_indoor_unit_location() is True
    unit = designer.room.indoor_units[0]
    assert unit.indoor_unit_id == "IU-1"
    assert unit.placement_method == "manual"
    assert unit.placement_verified is True
    # Re-placing (moving) the equipment-tagged unit must clear the confirmation.
    assert designer.plan.add_indoor_unit_at(3.0, 2.0) is True
    qapp.processEvents()
    assert designer.room.indoor_units[0].placement_verified is False


def test_auto_distribution_blocked_until_unit_location_confirmed(designer, monkeypatch, qapp):
    captured = _capture_dialogs(monkeypatch)
    assert designer.plan.add_indoor_unit_at(2.5, 2.0) is True
    qapp.processEvents()

    designer.auto_distribute_diffusers()
    assert any("not confirmed" in f"{title} {text}"
               for title, text in captured["warning"]), captured

    assert designer.confirm_indoor_unit_location() is True
    captured["warning"].clear()
    designer.auto_distribute_diffusers()
    # The unit-confirmation blocker must no longer fire once confirmed.
    assert not any("Indoor Unit location not confirmed" in text
                   for _, text in captured["warning"]), captured


# ---------------------------------------------------------------------------
# Manual diffuser movement on the CAD plan
# ---------------------------------------------------------------------------


def test_manual_diffuser_move_updates_the_plotted_position(designer, qapp):
    for holder in (designer, designer.plan):
        holder.active_throw_m = 3.0
        holder.active_throw_basis = "test_throw"
    designer.plan.face_half_extent_m = 0.0

    assert designer.plan.add_diffuser_at(2.5, 2.0).valid is True
    assert len(designer.room.diffusers) == 1

    result = designer.plan.move_diffuser_to(0, 3.0, 2.0)
    assert result.valid is True
    assert designer.room.diffusers[0].x_m == pytest.approx(3.0)
    assert designer.room.diffusers[0].y_m == pytest.approx(2.0)


# ---------------------------------------------------------------------------
# Diffuser Selection page blocked-operation messages (real buttons)
# ---------------------------------------------------------------------------


def test_auto_select_all_systems_with_empty_cart_reports_blocked(qapp, monkeypatch):
    import main

    captured = _capture_dialogs(monkeypatch)
    window = main.App()
    window._startup_tasks_started = True
    window.show()
    qapp.processEvents()
    try:
        window.cart.clear()
        QTest.mouseClick(window.diff_auto_btn, Qt.MouseButton.LeftButton)
        qapp.processEvents()
        assert any("No systems in the cart" in text
                   for _, text in captured["information"]), captured
    finally:
        window.close()
        qapp.processEvents()


def test_open_cad_room_studio_blocks_without_active_system(qapp, monkeypatch):
    import main

    captured = _capture_dialogs(monkeypatch)
    window = main.App()
    window._startup_tasks_started = True
    window.show()
    qapp.processEvents()
    try:
        window.cart.clear()
        window.open_cad_room_studio_for_current_system()
        qapp.processEvents()
        assert any("active system" in text.lower()
                   for _, text in captured["information"]), captured
    finally:
        window.close()
        qapp.processEvents()
