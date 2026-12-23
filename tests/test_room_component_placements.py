import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QPointF, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from project_persistence import create_project_document, restore_project_state
from room_designer import (
    DamperPlacement,
    IndoorUnitPlacement,
    Opening,
    PlanView,
    Room,
    Wall,
)


def test_legacy_room_dict_without_new_components_loads_with_empty_lists():
    legacy = {
        "name": "Old room",
        "height": 2.8,
        "wall_thickness": 0.2,
        "walls": [
            {"length": 5, "angle": 0},
            {"length": 4, "angle": 90},
            {"length": 5, "angle": 180},
            {"length": 4, "angle": 270},
        ],
        "openings": [],
        "diffusers": [],
        "returns": [],
    }
    room = Room.from_dict(legacy)
    assert room.dampers == []
    assert room.indoor_units == []
    assert Room.from_dict(room.to_dict()).to_dict()["dampers"] == []


def test_legacy_component_origin_is_migrated_once_to_center():
    legacy = {
        "height": 2.8,
        "walls": [
            {"length": 8, "angle": 0}, {"length": 6, "angle": 90},
            {"length": 8, "angle": 180}, {"length": 6, "angle": 270},
        ],
        "dampers": [{"x_m": 1.0, "y_m": 1.0, "rotation_deg": 0, "scale": 1}],
        "indoor_units": [{"x_m": 2.0, "y_m": 2.0, "rotation_deg": 0}],
    }
    centered = Room.from_dict(legacy)
    assert centered.dampers[0].x_m == pytest.approx(1.515)
    assert centered.dampers[0].y_m == pytest.approx(1.0025)
    assert centered.indoor_units[0].x_m == pytest.approx(2.4075)
    assert centered.indoor_units[0].y_m == pytest.approx(2.775)
    again = Room.from_dict(centered.to_dict())
    assert again.dampers[0].x_m == pytest.approx(centered.dampers[0].x_m)
    assert again.indoor_units[0].y_m == pytest.approx(centered.indoor_units[0].y_m)


def test_component_placements_round_trip_through_project_document():
    room = Room(
        name="Components",
        walls=[Wall(5, 0), Wall(4, 90), Wall(5, 180), Wall(4, 270)],
        dampers=[DamperPlacement(1.25, 2.5, 30, 1.2)],
        indoor_units=[IndoorUnitPlacement(3.0, 3.5, 90)],
    )
    document = create_project_document(
        {"System A": {
            "cad_room_data": room.to_dict(),
            "model": "TEST-UNIT",
            "catalog": "Test catalog",
            "class_kbtu": 24,
            "total_btu": 24000,
            "sensible_btu": 18000,
            "cfm": 800,
            "esp": 0.5,
            "outdoor": 95,
            "fan": "High",
            "status": "Selected",
        }}, settings={
            "diffuser_application": "Supply",
            "diffuser_type": "4-way",
            "diffuser_max_nc": 35,
            "diffuser_max_dp_inwg": 0.1,
            "energy_hours_per_year": 2000,
            "energy_tariff": "0.1",
            "energy_currency": "USD",
            "diffuser_room_width_ft": 16,
            "diffuser_room_length_ft": 20,
            "diffuser_ceiling_height_ft": 9,
        })
    cart, _, _, _ = restore_project_state(document)
    restored = Room.from_dict(cart["System A"]["cad_room_data"])
    assert restored.dampers == [DamperPlacement(1.25, 2.5, 30, 1.2)]
    assert restored.indoor_units == [IndoorUnitPlacement(3.0, 3.5, 90)]


def test_indoor_unit_identity_and_confirmation_survive_project_round_trip():
    unit = IndoorUnitPlacement(
        3.0, 3.5, 90, indoor_unit_id="equipment-canonical-17",
        placement_method="manual", placement_verified=True)
    room = Room(
        canonical_room_id="room-canonical-4",
        walls=[Wall(8, 0), Wall(6, 90), Wall(8, 180), Wall(6, 270)],
        indoor_units=[unit])
    document = create_project_document(
        {"System A": {"cad_room_data": room.to_dict(),
                      "model": "TEST-UNIT", "catalog": "TEST",
                      "class_kbtu": 24, "total_btu": 24000,
                      "sensible_btu": 18000, "cfm": 800, "esp": 0.5,
                      "outdoor": 95, "fan": "High", "status": "test"}},
        settings={"diffuser_application": "Supply", "diffuser_type": "4-way",
                  "diffuser_max_nc": 35, "diffuser_max_dp_inwg": 0.1,
                  "energy_hours_per_year": 2000, "energy_tariff": "0.1",
                  "energy_currency": "USD", "diffuser_room_width_ft": 16,
                  "diffuser_room_length_ft": 20,
                  "diffuser_ceiling_height_ft": 9})
    cart, _, _, _ = restore_project_state(document)
    restored = Room.from_dict(cart["System A"]["cad_room_data"])
    assert restored.indoor_units[0].indoor_unit_id == "equipment-canonical-17"
    assert restored.indoor_units[0].placement_method == "manual"
    assert restored.indoor_units[0].placement_verified is True


def test_integrated_manual_placement_uses_canonical_equipment_id():
    app = QApplication.instance() or QApplication([])
    view = PlanView(equipment_indoor_unit_id="equipment-canonical-17")
    view.set_room(Room(
        canonical_room_id="room-canonical-4",
        walls=[Wall(8, 0), Wall(6, 90), Wall(8, 180), Wall(6, 270)]))
    assert view.add_indoor_unit_at(3.0, 3.0)
    unit = view.room.indoor_units[0]
    assert unit.indoor_unit_id == "equipment-canonical-17"
    assert (unit.x_m, unit.y_m) == pytest.approx((3.0, 3.0))
    assert unit.placement_verified is False
    assert unit.placement_method == "manual"
    view.close()
    app.processEvents()


def test_indoor_unit_move_clears_location_confirmation():
    app = QApplication.instance() or QApplication([])
    view = PlanView()
    view.set_room(Room(
        walls=[Wall(8, 0), Wall(6, 90), Wall(8, 180), Wall(6, 270)],
        indoor_units=[IndoorUnitPlacement(
            3, 3, indoor_unit_id="unit-1", placement_verified=True)]))
    view.selected_component = ("indoor_unit", 0)
    assert view.rotate_selected_component()
    assert view.room.indoor_units[0].placement_verified is False
    view.close()
    app.processEvents()


def test_plan_view_renders_new_component_symbols_offscreen(tmp_path):
    app = QApplication.instance() or QApplication([])
    room = Room(
        walls=[Wall(5, 0), Wall(4, 90), Wall(5, 180), Wall(4, 270)],
        dampers=[DamperPlacement(1.0, 1.0, 20, 1.0)],
        indoor_units=[IndoorUnitPlacement(2.5, 2.0, 0)],
    )
    view = PlanView()
    view.resize(520, 500)
    view.zoom = 48.0
    view.pan = QPointF(100.0, 360.0)
    view.set_room(room)
    view.show()
    app.processEvents()
    image = view.grab().toImage()
    assert not image.isNull()
    assert image.save(str(tmp_path / "room_component_placements.png"))
    view.close()


def test_toolbar_placement_modes_add_components_on_click():
    app = QApplication.instance() or QApplication([])
    view = PlanView()
    view.resize(520, 500)
    view.zoom = 48.0
    view.pan = QPointF(100.0, 360.0)
    view.set_room(Room(
        walls=[Wall(8, 0), Wall(6, 90), Wall(8, 180), Wall(6, 270)]))
    view.show()
    app.processEvents()
    view.mode = "ADD_DAMPER"
    QTest.mouseMove(view, QPoint(196, 264))
    QTest.mouseClick(view, Qt.LeftButton, pos=QPoint(196, 264))
    assert len(view.room.dampers) == 1
    assert view.mode == "SELECT"
    assert view.selected_component == ("damper", 0)
    assert view.rotate_selected_component()
    assert view.room.dampers[0].rotation_deg == 90
    assert view.delete_selected_component()
    assert view.room.dampers == []
    view.mode = "ADD_INDOOR_UNIT"
    QTest.mouseMove(view, QPoint(244, 216))
    QTest.mouseClick(view, Qt.LeftButton, pos=QPoint(244, 216))
    assert len(view.room.indoor_units) == 1
    assert view.mode == "SELECT"
    view.close()


def test_component_placement_rejects_outside_and_overlapping_footprints():
    view = PlanView()
    view.set_room(Room(
        walls=[Wall(8, 0), Wall(6, 90), Wall(8, 180), Wall(6, 270)]))
    assert not view.add_indoor_unit_at(0.1, 0.1)
    assert view.last_component_placement_error
    assert view.add_damper_at(2, 2)
    assert not view.add_indoor_unit_at(2, 2)
    assert len(view.room.dampers) == 1
    assert view.room.indoor_units == []


def test_door_and_window_keep_stable_wall_identity_after_save_restore():
    room = Room(
        height=3.2,
        walls=[
            Wall(6.0, 0.0, wall_id="wall-east"),
            Wall(4.0, 90.0, wall_id="wall-north"),
            Wall(6.0, 180.0, wall_id="wall-west"),
            Wall(4.0, 270.0, wall_id="wall-south"),
        ],
        openings=[
            Opening(
                "DOOR", 0, 1.0, width=0.9, height=2.1,
                opening_id="door-001", wall_id="wall-east",
            ),
            Opening(
                "WINDOW", 1, 1.0, width=1.2, height=1.3,
                sill_height=0.9, opening_id="window-001",
                wall_id="wall-north",
            ),
        ],
    )

    restored = Room.from_dict(room.to_dict())

    assert restored.walls[0].wall_id == "wall-east"
    assert restored.walls[1].wall_id == "wall-north"
    assert restored.openings[0].opening_id == "door-001"
    assert restored.openings[0].wall_id == restored.walls[0].wall_id
    assert restored.openings[1].opening_id == "window-001"
    assert restored.openings[1].wall_id == restored.walls[1].wall_id
    assert restored.validate_openings() == []


def test_opening_does_not_silently_move_to_a_different_wall():
    room = Room(
        height=3.2,
        walls=[
            Wall(6.0, 0.0, wall_id="wall-east"),
            Wall(4.0, 90.0, wall_id="wall-north"),
        ],
        openings=[
            Opening(
                "DOOR", 0, 1.0, opening_id="door-001",
                wall_id="wall-north",
            ),
        ],
    )

    errors = room.validate_openings()

    assert any("original wall" in error for error in errors)

