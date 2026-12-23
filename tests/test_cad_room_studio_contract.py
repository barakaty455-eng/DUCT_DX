"""Canonical identity, site-unit, and save/reopen contracts for CAD Room Studio."""
from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from integration.cad_room_studio_dialog import CADRoomStudioDialog
from integration.project_room_service import ProjectRoomService, RoomCandidate
from room_designer import (
    DiffuserPlacement,
    IndoorUnitPlacement,
    Opening,
    OutdoorUnitPlacement,
    Room,
    RoomDesignerDialog,
    Wall,
)
from project_persistence import (
    create_project_document,
    restore_engineering_data,
    restore_project_state,
    restore_room_registry,
)


def _candidate(*, height=3.2):
    return RoomCandidate(
        candidate_id="cad-room-handle-100",
        name="Conference Room",
        exterior_polygon_m=((0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)),
        source="CADViewer",
        source_drawing="office-plan.dxf",
        source_identifiers={"handle": "100"},
        source_layers=("A-WALL",),
        ceiling_height_m=height,
    )


def _project_settings():
    return {
        "diffuser_application": "Office",
        "diffuser_type": "Circular",
        "diffuser_max_nc": 30.0,
        "diffuser_max_dp_inwg": 0.1,
        "energy_hours_per_year": 2000,
        "energy_tariff": "0.15",
        "energy_currency": "$",
        "diffuser_room_width_ft": 20.0,
        "diffuser_room_length_ft": 20.0,
        "diffuser_ceiling_height_ft": 9.0,
    }


def _test_equipment_record():
    """Schema-valid synthetic equipment for persistence-only round-trip tests."""
    return {
        "model": "TEST-ROOM-ROUNDTRIP",
        "catalog": "TEST-FIXTURE",
        "class_kbtu": 24.0,
        "total_btu": 24_000.0,
        "sensible_btu": 18_000.0,
        "cfm": 800.0,
        "esp": None,
        "esp_provenance": "UNAVAILABLE",
        "outdoor": 43.0,
        "fan": "High",
        "status": "test fixture",
    }




def test_room_designer_geometry_edits_update_canonical_room_live(monkeypatch):
    import room_designer
    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    service = ProjectRoomService()
    canonical = service.accept("G01", (_candidate(),)).accepted[0]
    room_data = CADRoomStudioDialog._room_data(canonical)

    designer = RoomDesignerDialog(
        room_data=room_data,
        system_id="G01",
        project_room_id=canonical.project_room_id,
        on_geometry_changed=lambda polygon, height: service.update_geometry(
            "G01", canonical.project_room_id, polygon,
            ceiling_height_m=height,
        ),
    )
    try:
        designer.tabs.setCurrentIndex(designer.TAB_3D)
        assert designer.view3d.room is designer.room
        assert designer.plan.room is designer.room
        designer.room.walls[0].length = 7.0
        designer.room.walls[2].length = 7.0
        designer._invalidate_layout_if_geometry_changed()
        designer._update_3d()
        assert designer.view3d.room is designer.room
        assert designer.view3d.room.geometry.vertices == designer.room.geometry.vertices

        updated = service.find_room(canonical.project_room_id)
        assert updated is not None
        assert updated.geometry_revision == canonical.geometry_revision + 1
        expected_polygon = (
            (0.0, 0.0), (7.0, 0.0), (7.0, 4.0), (0.0, 4.0))
        assert len(updated.exterior_polygon_m) == len(expected_polygon)
        assert all(
            point == pytest.approx(expected, rel=0.0, abs=1e-12)
            for point, expected in zip(
                updated.exterior_polygon_m, expected_polygon, strict=True)
        )
        assert designer.room.geometry_revision == updated.geometry_revision
        assert designer.room.layout_stale is True
        assert designer.room.air_distribution_screening["stale"] is True
    finally:
        designer.close()
        app.processEvents()




def test_auto_distribution_revalidates_p4_provider_with_canonical_room_id(monkeypatch):
    import room_designer

    monkeypatch.setattr(room_designer, "HAS_3D", False)
    monkeypatch.setattr(
        room_designer.QMessageBox, "warning",
        lambda *args, **kwargs: room_designer.QMessageBox.Ok,
    )
    app = QApplication.instance() or QApplication([])
    service = ProjectRoomService()
    canonical = service.accept("G01", (_candidate(),)).accepted[0]
    calls = []

    def provider(layout, project_room_id):
        calls.append(project_room_id)
        return None

    designer = RoomDesignerDialog(
        room_data=CADRoomStudioDialog._room_data(canonical),
        system_id="G01",
        project_room_id=canonical.project_room_id,
        n_target_provider=provider,
    )
    try:
        calls.clear()
        designer.active_spec = None
        designer.auto_distribute_diffusers()
        assert calls == [canonical.project_room_id]
    finally:
        designer.close()
        app.processEvents()


def test_room_designer_passes_canonical_room_id_to_two_argument_diffuser_provider(monkeypatch):
    import room_designer
    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    service = ProjectRoomService()
    canonical = service.accept("G01", (_candidate(),)).accepted[0]
    calls = []

    def provider(layout, project_room_id):
        calls.append(project_room_id)
        return None

    designer = RoomDesignerDialog(
        room_data=CADRoomStudioDialog._room_data(canonical),
        system_id="G01",
        project_room_id=canonical.project_room_id,
        n_target_provider=provider,
    )
    try:
        assert calls == [canonical.project_room_id]
    finally:
        designer.close()
        app.processEvents()


def test_cancelling_studio_rolls_back_live_canonical_geometry_and_room():
    app = QApplication.instance() or QApplication([])
    service = ProjectRoomService()
    dialog = CADRoomStudioDialog(
        project_room_service=service,
        system_id="G01",
        system_cfm=500.0,
        system_name="G01",
    )
    snapshot = service.create_snapshot()
    accepted = service.accept("G01", (_candidate(),)).accepted[0]
    dialog._project_room_snapshot = snapshot
    dialog.project_room = accepted

    dialog.reject()
    app.processEvents()

    assert service.find_room(accepted.project_room_id) is None
    assert service.list_rooms("G01") == ()
    dialog.close()


def _studio_capture(candidates):
    return SimpleNamespace(
        accepted_candidates=tuple(candidates), source_sha256="test-source-hash",
        resolved_units="m",
    )


def test_studio_keeps_capture_when_room_has_holes_or_prompt_is_cancelled(monkeypatch):
    from PySide6.QtWidgets import QDialogButtonBox, QMessageBox, QInputDialog

    app = QApplication.instance() or QApplication([])
    service = ProjectRoomService()
    studio = CADRoomStudioDialog(
        project_room_service=service, system_id="G01", system_cfm=500,
        system_name="G01",
    )
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    hole = RoomCandidate(
        "office-a", "Office A", ((0, 0), (6, 0), (6, 4), (0, 4)),
        interior_holes_m=(((1, 1), (2, 1), (2, 2), (1, 2)),),
        source_drawing="sample.dxf", ceiling_height_m=3.0,
    )
    studio.cad_page.workspace_result = _studio_capture((hole,))
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: pytest.fail("single room prompted"))
    studio._on_cad_accepted()
    assert warnings and "interior holes" in warnings[-1]
    assert studio.cad_page.workspace_result is None
    assert not studio.cad_page.adapter._closed
    assert studio.pages.currentWidget() is studio.cad_page
    assert studio.cad_page.buttons.button(QDialogButtonBox.Cancel) is None
    assert studio.buttons.button(QDialogButtonBox.Cancel) is not None

    first, second = _candidate(), _candidate()
    studio.cad_page.workspace_result = _studio_capture((first, second))
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: ("", False))
    studio._on_cad_accepted()
    assert studio.cad_page.workspace_result is None
    assert not studio.cad_page.adapter._closed

    studio.cad_page.workspace_result = _studio_capture((_candidate(height=None),))
    monkeypatch.setattr(QInputDialog, "getDouble", lambda *a: (0.0, False))
    studio._on_cad_accepted()
    assert studio.cad_page.workspace_result is None
    assert service.list_rooms("G01") == ()
    studio.reject()
    app.processEvents()


def test_studio_accepts_single_room_without_picker(monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    app = QApplication.instance() or QApplication([])
    service = ProjectRoomService()
    studio = CADRoomStudioDialog(
        project_room_service=service, system_id="G01", system_cfm=500,
        system_name="G01",
    )
    monkeypatch.setattr(QInputDialog, "getItem", lambda *a: pytest.fail("single room prompted"))
    studio.cad_page.workspace_result = _studio_capture((_candidate(),))
    studio._on_cad_accepted()
    assert studio.project_room is not None
    assert studio.pages.currentWidget() is studio._designer
    studio.reject()
    app.processEvents()


def test_real_office_with_hole_keeps_studio_drawing_and_rooms(monkeypatch):
    import time

    from PySide6.QtWidgets import QDialog, QMessageBox

    app = QApplication.instance() or QApplication([])
    studio = CADRoomStudioDialog(
        project_room_service=ProjectRoomService(), system_id="G01",
        system_cfm=500, system_name="G01",
    )
    adapter = studio.cad_page.adapter
    drawing = Path(__file__).resolve().parents[1] / "CADViewer_Enhanced_Final/sample_real_plan.dxf"
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    try:
        adapter.import_dxf(drawing)
        monkeypatch.setattr(adapter._cad_module.DetectPreviewDialog, "exec", lambda self: QDialog.Accepted)
        adapter.viewer.a_detect.trigger()
        deadline = time.monotonic() + 30
        while getattr(adapter.viewer, "_worker", None) is not None and time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.02)
        assert getattr(adapter.viewer, "_worker", None) is None
        row = next(i for i, room in enumerate(adapter.viewer.rooms) if room.name == "Office A")
        assert adapter.viewer.rooms[row].holes
        adapter.viewer.table.selectRow(row)
        studio.cad_page.accept_workspace()
        assert warnings and "interior holes" in warnings[-1]
        assert not adapter._closed
        assert adapter.viewer.drawing is not None
        assert len(adapter.viewer.rooms) == 3
        assert "Detect Rooms" in studio.cad_page.selection_status.text()
    finally:
        studio.reject()
        app.processEvents()


def test_canonical_room_id_exists_before_designer_room_data_is_built():
    service = ProjectRoomService()
    accepted = service.accept("G01", (_candidate(),))
    assert accepted.ok
    assert len(accepted.accepted) == 1

    canonical = accepted.accepted[0]
    room_data = CADRoomStudioDialog._room_data(canonical)

    assert room_data["canonical_room_id"] == canonical.project_room_id
    assert room_data["geometry_revision"] == canonical.geometry_revision
    assert room_data["height"] == pytest.approx(3.2)
    assert len(room_data["walls"]) == 4


def test_missing_ceiling_height_blocks_designer_start_instead_of_using_2_8m():
    service = ProjectRoomService()
    accepted = service.accept("G01", (_candidate(height=None),))
    assert accepted.ok
    with pytest.raises(ValueError, match="Ceiling height is missing"):
        CADRoomStudioDialog._room_data(accepted.accepted[0])


def test_room_deserialization_rejects_missing_ceiling_height():
    with pytest.raises(ValueError, match="Room ceiling height is missing"):
        Room.from_dict({
            "canonical_room_id": "canonical-room-no-height",
            "system_id": "G01",
            "walls": [
                {"length": 6.0, "angle": 0.0},
                {"length": 4.0, "angle": 90.0},
                {"length": 6.0, "angle": 180.0},
                {"length": 4.0, "angle": 270.0},
            ],
        })


def test_previous_designer_height_cannot_override_missing_canonical_height():
    service = ProjectRoomService()
    accepted = service.accept("G01", (_candidate(height=None),))
    canonical = accepted.accepted[0]
    previous = {
        "canonical_room_id": canonical.project_room_id,
        "geometry_revision": canonical.geometry_revision,
        "height": 2.8,
    }
    with pytest.raises(ValueError, match="Ceiling height is missing"):
        CADRoomStudioDialog._room_data(canonical, previous)




def test_room_components_and_openings_keep_ids_across_project_close_reopen():
    app = QApplication.instance() or QApplication([])  # noqa: F841 - keep QApplication alive
    room_id = "canonical-roundtrip-room"
    room = Room(
        name="Roundtrip room",
        canonical_room_id=room_id,
        system_id="G01",
        geometry_revision=3,
        height=3.2,
        walls=[
            Wall(6.0, 0.0, wall_id="wall-1"),
            Wall(4.0, 90.0, wall_id="wall-2"),
            Wall(6.0, 180.0, wall_id="wall-3"),
            Wall(4.0, 270.0, wall_id="wall-4"),
        ],
        openings=[
            Opening("DOOR", 0, 1.0, opening_id="door-1", wall_id="wall-1"),
            Opening(
                "WINDOW", 1, 1.0, width=1.2, height=1.3,
                sill_height=0.9, opening_id="window-1", wall_id="wall-2",
            ),
        ],
        indoor_units=[IndoorUnitPlacement(
            2.0, 2.0, 90.0, indoor_unit_id="indoor-unit-1")],
        outdoor_units=[OutdoorUnitPlacement(
            x_m=40.0, y_m=20.0, rotation_deg=0.0,
            system_id="G01", project_room_id=room_id,
            component_id="outdoor-unit-1")],
        diffusers=[DiffuserPlacement(
            "D1", 2.0, 1.0, id="diffuser-1",
            canonical_room_id=room_id, geometry_revision=3)],
    )
    document = create_project_document(
        {"G01": {**_test_equipment_record(), "cad_room_data": room.to_dict()}},
        settings=_project_settings(),
        systems=[],
        project_name="CAD Studio component identity roundtrip",
    )
    reopened = json.loads(json.dumps(document))
    restored_cart, _, _, _ = restore_project_state(reopened)
    restored = Room.from_dict(restored_cart["G01"]["cad_room_data"])

    assert [wall.wall_id for wall in restored.walls] == [
        "wall-1", "wall-2", "wall-3", "wall-4"]
    assert [opening.opening_id for opening in restored.openings] == [
        "door-1", "window-1"]
    assert [opening.wall_id for opening in restored.openings] == [
        "wall-1", "wall-2"]
    assert restored.indoor_units[0].indoor_unit_id == "indoor-unit-1"
    assert restored.outdoor_units[0].component_id == "outdoor-unit-1"
    assert restored.diffusers[0].id == "diffuser-1"
    assert restored.canonical_room_id == room_id
    assert restored.geometry_revision == 3
    assert restored.validate_openings() == []

def test_site_outdoor_unit_round_trips_outside_room_with_stable_identity():
    room_id = "canonical-room-001"
    outdoor = OutdoorUnitPlacement(
        x_m=42.5,
        y_m=-18.0,
        rotation_deg=90.0,
        system_id="G01",
        project_room_id=room_id,
        component_id="outdoor-component-001",
    )
    diffuser = DiffuserPlacement(
        tag="D1",
        x_m=2.0,
        y_m=2.0,
        throw_t50_m=3.1,
        throw_basis="manufacturer_verified",
        diffuser_option_key="catalog:option-123",
        diffuser_operating_point_signature="catalog:option-123|CFM=450",
        canonical_room_id=room_id,
        geometry_revision=4,
    )
    room = Room(
        name="Conference Room",
        canonical_room_id=room_id,
        system_id="G01",
        geometry_revision=4,
        height=3.2,
        walls=[
            Wall(6.0, 0.0), Wall(4.0, 90.0),
            Wall(6.0, 180.0), Wall(4.0, 270.0),
        ],
        diffusers=[diffuser],
        outdoor_units=[outdoor],
        air_distribution_screening={
            "status": "screened",
            "coverage_status": "requires_validation",
            "geometry_revision": 4,
            "diffuser_option_key": "catalog:option-123",
            "operating_point_signature": "catalog:option-123|CFM=450",
        },
    )

    restored = Room.from_dict(room.to_dict())
    assert len(restored.outdoor_units) == 1
    saved = restored.outdoor_units[0]
    assert saved.component_id == "outdoor-component-001"
    assert saved.system_id == "G01"
    assert saved.project_room_id == room_id
    assert saved.x_m == pytest.approx(42.5)
    assert saved.y_m == pytest.approx(-18.0)
    assert saved.x_m > 6.0  # deliberately outside the room footprint
    assert restored.diffusers[0].diffuser_option_key == "catalog:option-123"
    assert restored.diffusers[0].diffuser_operating_point_signature == (
        "catalog:option-123|CFM=450")
    assert restored.air_distribution_screening["geometry_revision"] == 4


def test_outdoor_unit_wrong_system_is_rejected_on_room_restore():
    room = Room(
        name="Conference Room",
        canonical_room_id="canonical-room-002",
        system_id="G01",
        geometry_revision=1,
        height=3.2,
        walls=[Wall(6.0, 0.0), Wall(4.0, 90.0),
               Wall(6.0, 180.0), Wall(4.0, 270.0)],
        outdoor_units=[OutdoorUnitPlacement(
            x_m=30.0, y_m=30.0, system_id="G02",
            project_room_id="canonical-room-002",
            component_id="outdoor-component-wrong-system",
        )],
    )
    with pytest.raises(ValueError, match="system_id does not match"):
        Room.from_dict(room.to_dict())


def test_project_registry_save_restore_keeps_room_identity_and_system_relation():
    service = ProjectRoomService()
    accepted = service.accept("G01", (_candidate(),))
    room_id = accepted.accepted[0].project_room_id

    persisted = service.to_dict()
    reopened = ProjectRoomService()
    reopened.restore_dict(persisted)

    restored = reopened.find_room(room_id)
    assert restored is not None
    assert restored.project_room_id == room_id
    assert restored.system_id == "G01"
    assert restored.ceiling_height_m == pytest.approx(3.2)


def test_project_file_close_reopen_preserves_room_and_outdoor_unit_relations():
    service = ProjectRoomService()
    accepted = service.accept("G01", (_candidate(),))
    canonical = accepted.accepted[0]
    outdoor = OutdoorUnitPlacement(
        x_m=40.0, y_m=25.0, system_id="G01",
        project_room_id=canonical.project_room_id,
        component_id="outdoor-site-004",
    )
    room = Room(
        name=canonical.name,
        canonical_room_id=canonical.project_room_id,
        system_id="G01",
        geometry_revision=canonical.geometry_revision,
        height=canonical.ceiling_height_m,
        walls=[Wall(6.0, 0.0), Wall(4.0, 90.0),
               Wall(6.0, 180.0), Wall(4.0, 270.0)],
        outdoor_units=[outdoor],
    )
    cart = {
        "G01": {
            **_test_equipment_record(),
            "cad_room_data": room.to_dict(),
            "diffuser_selection": {
                "selected_option_key": "catalog:option-123",
                "selected_operating_point_signature": "catalog:option-123|CFM=450",
            },
        }
    }
    document = create_project_document(
        cart,
        settings=_project_settings(),
        systems=[],
        project_name="Studio round trip",
        engineering_data={"unified_room_registry": service.to_dict()},
    )

    # JSON encode/decode models a real file save, application close, and reopen.
    reopened_document = json.loads(json.dumps(document))
    restored_cart, _, _, _ = restore_project_state(reopened_document)
    restored_engineering = restore_engineering_data(reopened_document)
    restored_registry = ProjectRoomService()
    restored_registry.restore_dict(
        restore_room_registry(reopened_document))

    restored_room = Room.from_dict(restored_cart["G01"]["cad_room_data"])
    restored_canonical = restored_registry.find_room(
        canonical.project_room_id)
    assert restored_canonical is not None
    assert restored_room.canonical_room_id == canonical.project_room_id
    assert restored_room.system_id == "G01"
    assert restored_room.outdoor_units[0].component_id == "outdoor-site-004"
    assert restored_room.outdoor_units[0].system_id == "G01"
    assert restored_room.outdoor_units[0].project_room_id == canonical.project_room_id
    assert restored_room.outdoor_units[0].x_m == pytest.approx(40.0)
    assert restored_cart["G01"]["diffuser_selection"]["selected_option_key"] == (
        "catalog:option-123")
    assert restored_engineering["unified_room_registry"]["rooms"][0][
        "project_room_id"] == canonical.project_room_id


def test_geometry_revision_change_invalidates_saved_diffuser_results():
    service = ProjectRoomService()
    accepted = service.accept("G01", (_candidate(),))
    canonical = accepted.accepted[0]
    placement_snapshot = {
        "project_room_id": canonical.project_room_id,
        "geometry_revision": canonical.geometry_revision,
        "selected_option_key": "catalog:option-123",
        "operating_point_signature": "catalog:option-123|CFM=450",
    }
    for kind in ("equipment", "diffuser", "duct", "report"):
        service.record_dependency(
            canonical.project_room_id,
            kind,
            revision=1,
            input_value=placement_snapshot,
            result_value=placement_snapshot,
            upstream={"geometry": canonical.geometry_revision},
        )

    updated = service.update_geometry(
        "G01",
        canonical.project_room_id,
        ((0.0, 0.0), (7.0, 0.0), (7.0, 4.0), (0.0, 4.0)),
        ceiling_height_m=3.2,
    )

    assert updated.project_room_id == canonical.project_room_id
    assert updated.geometry_revision == canonical.geometry_revision + 1
    dependencies = service.dependency_state(canonical.project_room_id)
    for kind in ("equipment", "diffuser", "duct", "report"):
        assert dependencies[kind]["status"] != "CURRENT"
        assert dependencies[kind]["result_fingerprint"]


def test_room_designer_requires_explicit_confirm_and_clears_it_after_move(monkeypatch):
    import room_designer
    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    designer = RoomDesignerDialog(
        room_data={
            "name": "Room", "canonical_room_id": "room-canonical-4",
            "system_id": "G01", "height": 3.2,
            "walls": [
                {"length": 8, "angle": 0}, {"length": 6, "angle": 90},
                {"length": 8, "angle": 180}, {"length": 6, "angle": 270}],
            "indoor_units": [{"indoor_unit_id": "equipment-canonical-17",
                              "x_m": 3, "y_m": 3, "anchor": "center"}]},
        system_id="G01", project_room_id="room-canonical-4",
        equipment_indoor_unit_id="equipment-canonical-17")
    try:
        unit = designer.room.indoor_units[0]
        assert unit.placement_verified is False
        designer.plan.selected_component = ("indoor_unit", 0)
        designer.plan.component_selection_changed.emit(("indoor_unit", 0))
        assert designer.btn_confirm_unit.isEnabled()
        monkeypatch.setattr(
            room_designer.QMessageBox, "question",
            lambda *args, **kwargs: room_designer.QMessageBox.Yes)
        assert designer.confirm_indoor_unit_location()
        assert unit.placement_verified is True
        assert unit.indoor_unit_id == "equipment-canonical-17"
        assert designer.plan.rotate_selected_component()
        assert unit.placement_verified is False
    finally:
        designer.close()
        app.processEvents()


def test_integrated_diffuser_distribution_waits_for_confirmed_indoor_unit(monkeypatch):
    import room_designer
    monkeypatch.setattr(room_designer, "HAS_3D", False)
    app = QApplication.instance() or QApplication([])
    warnings = []
    monkeypatch.setattr(
        room_designer.QMessageBox, "warning",
        lambda *args, **kwargs: warnings.append(args[1]))
    designer = RoomDesignerDialog(
        room_data={
            "name": "Room", "canonical_room_id": "room-canonical-4",
            "system_id": "G01", "height": 3.2,
            "walls": [
                {"length": 8, "angle": 0}, {"length": 6, "angle": 90},
                {"length": 8, "angle": 180}, {"length": 6, "angle": 270}],
            "indoor_units": [{"indoor_unit_id": "equipment-canonical-17",
                              "x_m": 3, "y_m": 3, "anchor": "center"}]},
        system_id="G01", project_room_id="room-canonical-4",
        equipment_indoor_unit_id="equipment-canonical-17")
    try:
        assert designer.auto_distribute_diffusers() is None
        assert warnings == ["Indoor Unit location not confirmed"]
    finally:
        designer.close()
        app.processEvents()
