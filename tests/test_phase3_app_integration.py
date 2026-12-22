"""Phase 3 application integration: room result -> confirmed selection -> project.

These tests drive the real ``main.App`` window (offscreen) so the whole
workflow is exercised: the validated room engineering result is turned into an
:class:`EquipmentRequirement`, the Phase 1 selection service evaluates the real
catalog, the user confirms a candidate, and the confirmed selection survives a
project save/open round-trip and is revalidated on reopen.
"""
import os
import sys
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QItemSelectionModel, Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QAbstractItemView, QApplication, QMessageBox, QTableWidgetItem,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def no_modal_dialogs(monkeypatch):
    for name in ("warning", "information", "critical"):
        monkeypatch.setattr(
            QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.Ok))
    monkeypatch.setattr(
        QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Yes))


def _room(**overrides):
    room = {
        "name": "AHU-1",
        "total_btu": 18_000.0,
        "sensible_btu": 13_000.0,
        "cfm": 750.0,
        "heating_btu": 0.0,
        "esp": 0.15,
        "status": "Pending",
        "model": "",
        "floor_area_ft2": 500.0,
        "warnings": [],
        "critical_errors": [],
    }
    room.update(overrides)
    return room


def _window_with_room(room=None):
    import main

    window = main.App()
    window.systems = [room or _room()]
    window.esp.setText("0.15")
    window.esp_source.setText("HAP test fixture / system schedule")
    window._p3_refresh_systems()
    return window


def _select_first_compatible(window):
    window._p3_load_requirement()
    assert window._p3_requirement is not None
    assert window._p3_requirement.status.value == "valid"
    window._p3_search_candidates()
    outcome = window._p3_outcome
    assert outcome is not None
    assert outcome.acceptable, "expected at least one compatible catalog unit"
    # Ranked candidates put acceptable units first.
    window.p3_table.selectRow(0)
    window._p3_on_candidate_selected()
    assert window.p3_confirm_btn.isEnabled()
    return outcome


def test_ui_workflow_confirms_and_persists_selection(qapp, tmp_path):
    window = _window_with_room()
    try:
        outcome = _select_first_compatible(window)
        chosen = outcome.acceptable[0]
        window._p3_confirm()
        assert len(window._confirmed_selections) == 1
        selection = next(iter(window._confirmed_selections.values()))
        assert selection.model == chosen.model
        assert selection.catalog_id == chosen.catalog_id
        assert selection.provenance.get("catalog_sha256")
        assert selection.available_esp_provenance["status"] == (
            "UNVERIFIED_CATALOG_POINT"
        )
        assert selection.available_esp_provenance["manufacturer_operating_point_approved"] is False
        assert selection.required_esp_provenance["status"] == "SOURCE_RECORDED"
        assert selection.required_esp_provenance["source_reference"] == (
            "HAP test fixture / system schedule"
        )

        # The downstream contract must carry the catalog's rated airflow, not
        # the room's required airflow.
        contract = selection.downstream_contract()
        assert contract["rated_airflow_cfm"] == selection.catalog_airflow_cfm
        assert contract["selected_equipment_id"] == selection.equipment_id
        assert contract["confirmed"] is True

        path = tmp_path / "phase3.ductdx"
        window._project_dirty = False
        assert window.save_project(str(path)) is True

        # Reopen: the confirmed selection must come back, not be recomputed.
        window._project_dirty = False
        assert window.open_project(str(path)) is True
        assert len(window._confirmed_selections) == 1
        restored = next(iter(window._confirmed_selections.values()))
        assert restored.model == selection.model
        assert restored.catalog_id == selection.catalog_id
        assert restored.catalog_sha256 == selection.catalog_sha256
        assert restored.room_id == selection.room_id
        assert restored.system_id == selection.system_id
        assert window.p3_saved_table.rowCount() == 1
        assert window._p3_revalidations
        assert all(
            result.status.value == "current"
            for result in window._p3_revalidations.values())
    finally:
        window.close()


def test_cad_room_studio_survives_real_app_save_close_and_reopen(qapp, tmp_path):
    import main
    from integration.project_room_service import RoomCandidate
    from room_designer import (
        DiffuserPlacement,
        IndoorUnitPlacement,
        Opening,
        OutdoorUnitPlacement,
        Room,
        Wall,
    )

    window = _window_with_room(_room(name="G01"))
    _select_first_compatible(window)
    window._p3_confirm()
    assert window.cart["G01"].get("model")
    room_id = None
    reopened = None
    try:
        candidate = RoomCandidate(
            candidate_id="cad-room-app-e2e",
            name="G01 Conference",
            exterior_polygon_m=((0.0, 0.0), (6.0, 0.0), (6.0, 4.0), (0.0, 4.0)),
            source="CADViewer",
            source_drawing="app-e2e.dxf",
            source_identifiers={"handle": "A100"},
            source_layers=("A-WALL",),
            ceiling_height_m=3.2,
        )
        canonical = window.project_room_service.accept("G01", (candidate,)).accepted[0]
        room_id = canonical.project_room_id
        room = Room(
            name=canonical.name,
            canonical_room_id=room_id,
            system_id="G01",
            geometry_revision=canonical.geometry_revision,
            height=3.2,
            walls=[
                Wall(6.0, 0.0, wall_id="wall-east"),
                Wall(4.0, 90.0, wall_id="wall-north"),
                Wall(6.0, 180.0, wall_id="wall-west"),
                Wall(4.0, 270.0, wall_id="wall-south"),
            ],
            openings=[
                Opening("DOOR", 0, 1.0, opening_id="door-1", wall_id="wall-east"),
                Opening(
                    "WINDOW", 1, 1.0, width=1.2, height=1.3,
                    sill_height=0.9, opening_id="window-1", wall_id="wall-north",
                ),
            ],
            diffusers=[DiffuserPlacement(
                "D1", 2.0, 2.0, id="diffuser-1",
                canonical_room_id=room_id,
                geometry_revision=canonical.geometry_revision,
                throw_basis="ASHRAE_Fundamentals_2025_Ch20_Zone3_Eq4_Eq5",
                diffuser_option_key="P4|catalog-a|1|CCD-12",
                diffuser_operating_point_signature="P4|catalog-a|1|CCD-12|CFM=450",
            )],
            indoor_units=[IndoorUnitPlacement(
                3.0, 2.0, 0.0, indoor_unit_id="indoor-1")],
            outdoor_units=[OutdoorUnitPlacement(
                40.0, 25.0, system_id="G01",
                project_room_id=room_id, component_id="outdoor-1")],
        )
        window.cart["G01"].update({
            "canonical_room_id": room_id,
            "cad_room_data": room.to_dict(),
            "diffuser_selection": {
                "calculation_source": "P4",
                "selected_option_key": "P4|catalog-a|1|CCD-12",
                "selected_operating_point_signature": "P4|catalog-a|1|CCD-12|CFM=450",
                "positions_m": [(2.0, 2.0)],
            },
        })
        project_path = tmp_path / "cad-studio-full-e2e.ductdx"
        window._mark_project_dirty()
        assert window.save_project(str(project_path)) is True
    finally:
        window.close()
        qapp.processEvents()

    reopened = main.App()
    try:
        assert reopened.open_project(str(project_path)) is True
        assert reopened.project_room_service.find_room(room_id) is not None
        restored_data = reopened.cart["G01"]["cad_room_data"]
        restored = Room.from_dict(restored_data)
        assert restored.canonical_room_id == room_id
        assert restored.system_id == "G01"
        assert [wall.wall_id for wall in restored.walls] == [
            "wall-east", "wall-north", "wall-west", "wall-south"]
        assert [opening.opening_id for opening in restored.openings] == [
            "door-1", "window-1"]
        assert [opening.wall_id for opening in restored.openings] == [
            "wall-east", "wall-north"]
        assert restored.diffusers[0].id == "diffuser-1"
        assert restored.indoor_units[0].indoor_unit_id == "indoor-1"
        assert restored.outdoor_units[0].component_id == "outdoor-1"
        assert restored.outdoor_units[0].project_room_id == room_id
        assert restored.outdoor_units[0].system_id == "G01"
        selection = reopened.cart["G01"]["diffuser_selection"]
        assert selection["selected_option_key"] == "P4|catalog-a|1|CCD-12"
        assert selection["selected_operating_point_signature"] == (
            "P4|catalog-a|1|CCD-12|CFM=450")
    finally:
        if reopened is not None:
            reopened.close()
            qapp.processEvents()


def test_reopened_selection_is_flagged_when_requirement_changes(qapp, tmp_path):
    window = _window_with_room()
    try:
        _select_first_compatible(window)
        window._p3_confirm()
        original = next(iter(window._confirmed_selections.values()))
        path = tmp_path / "phase3-stale.ductdx"
        window._project_dirty = False
        assert window.save_project(str(path)) is True

        window._project_dirty = False
        assert window.open_project(str(path)) is True

        # The room load grows far beyond the confirmed unit's capacity.
        window.systems[0]["total_btu"] = 90_000.0
        window.systems[0]["sensible_btu"] = 70_000.0
        window._p3_revalidate_all()

        result = window._p3_revalidations[original.selection_id]
        assert result.needs_attention
        assert result.status.value in {"requirement_changed", "no_longer_compatible"}
        # No silent replacement: the confirmed model is still the saved one.
        assert window._confirmed_selections[original.key].model == original.model
    finally:
        window.close()


def test_project_without_selections_opens_as_empty(qapp):
    from project_persistence import create_project_document, restore_selections

    settings = {
        "diffuser_application": "Office",
        "diffuser_type": "Square",
        "diffuser_max_nc": 30.0,
        "diffuser_max_dp_inwg": 0.1,
        "energy_hours_per_year": 2000,
        "energy_tariff": "0.15",
        "energy_currency": "$",
        "diffuser_room_width_ft": 20.0,
        "diffuser_room_length_ft": 20.0,
        "diffuser_ceiling_height_ft": 9.0,
    }
    document = create_project_document({}, settings, [], project_name="legacy")
    assert "selections" not in document
    assert restore_selections(document) == []


def test_incomplete_requirement_does_not_claim_a_match(qapp):
    window = _window_with_room(_room(total_btu=0.0, sensible_btu=0.0, cfm=0.0))
    try:
        window._p3_load_requirement()
        assert window._p3_requirement is not None
        assert window._p3_requirement.status.value == "incomplete"
        window._p3_search_candidates()
        assert window._p3_outcome is not None
        assert window._p3_outcome.acceptable == ()
        assert "evaluation not performed" in window.p3_status.text().lower()
        assert "incomplete" in window.p3_status.text().lower()
    finally:
        window.close()


def test_phase3_room_picker_and_sidebar_stay_on_the_same_system(qapp, monkeypatch):
    window = _window_with_room(_room(name="G01", total_btu=24_000.0))
    try:
        window.systems = [
            _room(name="G01", total_btu=24_000.0, sensible_btu=18_000.0,
                  cfm=800.0, esp=0.15),
            _room(name="G03", total_btu=36_000.0, sensible_btu=27_000.0,
                  cfm=1_200.0, esp=0.20),
        ]
        window._current_system_idx = 0
        window._p3_refresh_systems()

        assert window.p3_system_combo.currentData() == "G01"
        assert window.p3_system_combo.currentText() == "G01"

        window._p3_load_requirement()
        assert window._p3_requirement.system_id == "G01"

        # Phase 3 navigation updates engineering context without running
        # the independent legacy catalog search.
        legacy_search_calls = []
        monkeypatch.setattr(window, "search", lambda: legacy_search_calls.append(True))

        # Selecting G03 in Phase 3 must also select/load G03 in the main UI.
        window.p3_system_combo.setCurrentIndex(
            window.p3_system_combo.findData("G03")
        )
        assert window._current_system_idx == 1
        assert window.btu.text() == "36000"
        assert window.p3_system_combo.currentData() == "G03"
        assert window._p3_requirement is None
        assert not window.p3_confirm_btn.isEnabled()
        assert legacy_search_calls == []

        # Main/legacy navigation retains its original explicit search behavior.
        window._load_system_into_fields(0)
        assert legacy_search_calls == [True]
        assert window.p3_system_combo.currentData() == "G01"
        assert window._p3_requirement is None
        assert not window.p3_confirm_btn.isEnabled()
    finally:
        window.close()



def test_phase3_does_not_auto_select_a_room_from_another_system(qapp):
    window = _window_with_room(_room(name="G01"))
    try:
        window.systems = [
            _room(name="G01", total_btu=24_000.0),
            _room(name="G03", total_btu=36_000.0),
        ]
        window.room_engineering_result = _phase2_payload()
        window._current_system_idx = 1

        window._p3_refresh_systems()

        assert window.p3_system_combo.count() == 1
        assert window.p3_system_combo.currentIndex() == -1
        assert window.p3_system_combo.currentData() is None
        assert window._p3_selected_room() is None
    finally:
        window.close()


def test_phase3_never_accepts_generated_rooftop_rows(qapp):
    window = _window_with_room(_room(
        total_btu=50_000.0,
        sensible_btu=30_000.0,
        cfm=2_000.0,
        esp=0.20,
    ))
    try:
        window.p3_application.setCurrentText("rooftop")
        window._p3_load_requirement()
        window._p3_search_candidates()

        outcome = window._p3_outcome
        assert outcome is not None
        assert outcome.acceptable == ()
        assert outcome.rejected
        assert all(
            item.status.value == "unverified_catalog_data"
            for item in outcome.rejected
            if item.provenance.get("performance_data_status") == "generated_unverified"
        )
        assert any(
            item.provenance.get("performance_data_status") == "generated_unverified"
            for item in outcome.rejected
        )
    finally:
        window.close()


def _phase2_payload(total_w=5275.0, sensible_w=3810.0, airflow_m3_s=0.354):
    """A real Phase 2 room result, as persisted under engineering_data."""
    from room_engineering import (
        EngineeringValue, RoomAirflow, RoomEngineering, RoomEngineeringResult, RoomLoads,
    )

    def ev(value, unit):
        return EngineeringValue(value, unit, "hap_report", "Cooling", 12, "G01.RTF#x")

    room = RoomEngineering(
        room_id="G01:zone-1:space-g01",
        room_name="Office",
        system_id="G01",
        zone_id="zone-1",
        loads=RoomLoads(
            total_cooling_w=ev(total_w, "W") if total_w is not None else None,
            sensible_cooling_w=ev(sensible_w, "W") if sensible_w is not None else None,
        ),
        airflow=RoomAirflow(
            supply_m3_s=ev(airflow_m3_s, "m³/s") if airflow_m3_s is not None else None),
        source_report="G01.RTF#x",
        validation_status="passed",
    )
    return RoomEngineeringResult((room,), "G01.RTF#x", "passed").to_dict()


def test_app_builds_requirement_from_real_phase2_contract(qapp):
    window = _window_with_room()
    try:
        window.room_engineering_result = _phase2_payload()
        window._p3_refresh_systems()

        # The combo now lists the official Phase 2 room id, not the legacy name.
        assert window.p3_system_combo.currentData() == "G01:zone-1:space-g01"

        window._p3_load_requirement()
        requirement = window._p3_requirement
        assert requirement is not None
        assert requirement.status.value == "valid"
        assert requirement.room_id == "G01:zone-1:space-g01"
        assert requirement.provenance["contract"] == "room-engineering/v1"
        assert requirement.provenance["values"]["total_cooling"]["si_unit"] == "W"
        # 5275 W -> Btu/h via the documented factor.
        assert requirement.required_total_capacity_btuh == pytest.approx(
            5275.0 * 3.412141633)
    finally:
        window.close()


def test_app_reports_incomplete_when_phase2_room_has_no_load(qapp):
    window = _window_with_room()
    try:
        window.room_engineering_result = _phase2_payload(total_w=None, sensible_w=None)
        window._p3_refresh_systems()
        window._p3_load_requirement()
        requirement = window._p3_requirement
        assert requirement is not None
        assert requirement.status.value == "incomplete"
        # A search is still permitted, but it must never claim a match.
        window._p3_search_candidates()
        assert window._p3_outcome is not None
        assert window._p3_outcome.acceptable == ()
    finally:
        window.close()


def test_switching_room_invalidates_previous_phase3_candidates(qapp):
    window = _window_with_room(_room(name="G01", total_btu=18_000.0))
    try:
        window.systems.append(_room(
            name="G03", total_btu=42_000.0, sensible_btu=31_000.0,
            cfm=1_500.0, esp=0.18,
            # Explicit fixture-only provenance: G03 has its own documented
            # system ESP reference; never inherit G01's source on a room switch.
            esp_source_reference="TEST FIXTURE: G03 system ESP design schedule",
        ))
        window._p3_refresh_systems()
        assert window.p3_system_combo.currentData() == "G01"

        window._p3_load_requirement()
        assert window._p3_requirement.room_name == "G01"
        window._p3_search_candidates()
        assert window._p3_outcome is not None

        # Changing the visible room must also change the loaded requirement,
        # clear old candidates, and disable confirmation before another action.
        window.p3_system_combo.setCurrentIndex(1)
        assert window.p3_system_combo.currentData() == "G03"
        assert window._p3_requirement is not None
        assert window._p3_requirement.room_name == "G03"
        assert window._p3_requirement_room_id == "G03"
        assert window._p3_outcome is None
        assert window._p3_rows == []
        assert window.p3_table.rowCount() == 0
        assert not window.p3_confirm_btn.isEnabled()

        # Changing a requirement input invalidates even the newly loaded room.
        window.p3_application.setCurrentText("rooftop")
        assert window._p3_requirement is None
        assert window._p3_requirement_room_id is None
        assert window.p3_table.rowCount() == 0
        assert not window.p3_search_btn.isEnabled()
        assert not window.p3_confirm_btn.isEnabled()
    finally:
        window.close()



def _populate_legacy_result_rows(window, statuses=("SUITABLE", "SUITABLE")):
    window.table.clear()
    window.table.setColumnCount(17)
    window.table.setRowCount(len(statuses))
    for row, status in enumerate(statuses):
        window.table.setItem(row, 0, QTableWidgetItem(status))
        window.table.setItem(row, 1, QTableWidgetItem("QDMT"))
        window.table.setItem(row, 2, QTableWidgetItem(f"MODEL-{row + 1}"))
        window.table.setItem(
            row, 16, QTableWidgetItem(f"Catalog screening reason {row + 1}")
        )
    window._results_signature = __import__("ui_shell").input_signature(window)


def test_legacy_unit_table_supports_multiple_row_selection_and_routes_to_combine(qapp):
    window = _window_with_room()
    try:
        _populate_legacy_result_rows(window)
        assert (
            window.table.selectionMode()
            == QAbstractItemView.SelectionMode.ExtendedSelection
        )

        window.table.selectRow(0)
        window.table.selectionModel().select(
            window.table.model().index(1, 0),
            QItemSelectionModel.Select | QItemSelectionModel.Rows,
        )
        window._on_row_selected()

        assert len(window.table.selectionModel().selectedRows()) == 2
        assert window.selected_row == -1
        assert not window.add_to_cart_btn.isEnabled()
        assert window.combine_btn.isEnabled()
        assert "2 rows selected" in window.selected_label.text()
    finally:
        window.close()


def test_legacy_single_unit_staging_preserves_catalog_decision_reason(qapp, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    window = _window_with_room()
    try:
        _populate_legacy_result_rows(window, statuses=("SUITABLE",))
        monkeypatch.setattr(
            QInputDialog, "getText",
            staticmethod(lambda *args, **kwargs: ("G01", True)),
        )
        window.table.selectRow(0)
        window._on_row_selected()

        window._add_to_selection()

        assert window.cart["G01"]["decision_reason"] == "Catalog screening reason 1"
    finally:
        window.close()


def test_legacy_unit_actions_are_disabled_and_rejected_when_results_become_stale(qapp):
    window = _window_with_room()
    try:
        _populate_legacy_result_rows(window, statuses=("SUITABLE",))
        window.table.selectRow(0)
        window._on_row_selected()
        assert window.add_to_cart_btn.isEnabled()

        before = dict(window.cart)
        original_signature = window._results_signature
        window.esp_source.setText("Different documented ESP reference")

        assert not window.stale_banner.isHidden()
        assert not window.add_to_cart_btn.isEnabled()
        assert not window.combine_btn.isEnabled()
        assert not window.add_best_btn.isEnabled()
        assert not window.export.isEnabled()

        window._add_to_selection()
        window._add_best_match()
        window.export_report()

        # Re-rendering cached rows for sorting must not refresh their source
        # signature or re-enable actions after the requirement was edited.
        import ui_shell
        window._last_render = ([], 18_000.0, 13_000.0, 750.0, 0.15, "High", 43, False)
        window.render = lambda *_args: setattr(
            window, "_results_signature", ui_shell.input_signature(window)
        )
        window._on_result_header_clicked(2)
        assert window._results_signature == original_signature
        assert not window.add_to_cart_btn.isEnabled()
        assert window.cart == before
    finally:
        window.close()


def test_legacy_unit_selection_does_not_enable_add_for_not_suitable_rows(qapp):
    window = _window_with_room()
    try:
        _populate_legacy_result_rows(window, statuses=("NOT SUITABLE",))
        window.table.selectRow(0)
        window._on_row_selected()

        assert not window.add_to_cart_btn.isEnabled()
        assert not window.combine_btn.isEnabled()
        assert "cannot add as suitable" in window.selected_label.text()
    finally:
        window.close()


def test_combine_units_action_passes_all_selected_rows_to_dialog(qapp, monkeypatch):
    import ui_shell

    window = _window_with_room()
    try:
        _populate_legacy_result_rows(window)
        metadata = {
            "airflow_cfm": 450.0,
            "airflow_esp_inwg": 0.15,
            "fan_speed_resolved": "High",
            "catalog_prefix": "qdmt",
        }
        for row in range(2):
            values = {
                3: "24K", 4: "24,000", 5: "18,000", 6: "12,000",
                7: "3.20", 8: "450", 9: "40", 10: "220V/1Ph",
                11: "42QDMT", 12: "38QDMT", 13: "Indoor dims",
                14: "Outdoor dims", 15: "High", 16: "Suitable",
            }
            for column, value in values.items():
                window.table.setItem(row, column, QTableWidgetItem(value))
            window.table.item(row, 0).setData(Qt.UserRole, dict(metadata))
        window._results_signature = ui_shell.input_signature(window)
        window.table.selectRow(0)
        window.table.selectionModel().select(
            window.table.model().index(1, 0),
            QItemSelectionModel.Select | QItemSelectionModel.Rows,
        )

        captured = {}

        class FakeDialog:
            def __init__(self, _parent, units, requirements):
                captured["units"] = units
                captured["requirements"] = requirements

            def exec(self):
                return 1

            def result_units(self):
                return [dict(unit, qty=1) for unit in captured["units"]]

            def totals(self):
                return {"cap": 48_000.0, "sens": 36_000.0,
                        "heat": 24_000.0, "flow": 900.0, "n": 2}

            all_ok = True

        monkeypatch.setattr(ui_shell, "CombineUnitsDialog", FakeDialog)
        window._add_combo_to_selection = lambda units, totals, covers: captured.update(
            added_units=units, totals=totals, covers=covers
        )
        window._combine_units()

        assert len(captured["units"]) == 2
        assert len(captured["added_units"]) == 2
        assert captured["requirements"]["heat"] == pytest.approx(0.0)
        assert captured["covers"] is True
    finally:
        window.close()


def test_combination_airflow_is_not_summed_across_incompatible_esp_points(qapp):
    import ui_shell

    first = {
        "model": "MODEL-A", "catalog": "QDMT", "status": "SUITABLE",
        "cap": 12_000.0, "sens": 9_000.0, "heat": 11_000.0,
        "flow": 400.0, "eer": 3.0, "power": "220V/1Ph",
        "airflow_cfm": 400.0, "airflow_esp_inwg": 0.15,
        "fan_speed_resolved": "High", "catalog_prefix": "qdmt",
    }
    second = dict(first, model="MODEL-B", airflow_esp_inwg=0.25)
    dialog = ui_shell.CombineUnitsDialog(
        None, [first, second],
        {"total": 20_000.0, "sens": 15_000.0, "heat": 18_000.0, "cfm": 700.0},
    )
    try:
        assert dialog.selection_valid
        assert dialog.totals()["flow"] is None
        assert dialog.totals()["airflow_status"] == "unknown_incompatible_operating_points"
        assert not dialog.all_ok
        assert "unverified" in dialog.result_lbl.text().lower()
    finally:
        dialog.close()


def test_not_suitable_single_unit_requires_manual_override_reason(qapp, monkeypatch):
    import main

    window = _window_with_room()
    try:
        _populate_legacy_result_rows(window, statuses=("NOT SUITABLE",))
        window.table.selectRow(0)
        window._on_row_selected()
        assert not window.add_to_cart_btn.isEnabled()

        monkeypatch.setattr(
            main.QInputDialog, "getText",
            staticmethod(lambda *_args, **_kwargs: ("", False)),
        )
        before = dict(window.cart)
        window._add_to_selection()
        assert window.cart == before
    finally:
        window.close()


def test_combination_backend_recomputes_coverage_and_requires_override_reason(
    qapp, monkeypatch
):
    import main

    window = _window_with_room()
    try:
        window.btu.setText("18000")
        window.sens.setText("13000")
        window.cfm.setText("750")
        window.heat.setText("0")
        _populate_legacy_result_rows(window, statuses=("SUITABLE",))
        window.auto_advance_cb.setChecked(False)

        responses = iter([
            ("Insufficient capacity; engineering review required", True),
            ("AHU-1", True),
        ])
        monkeypatch.setattr(
            main.QInputDialog, "getText",
            staticmethod(lambda *_args, **_kwargs: next(responses)),
        )
        unit = {
            "status": "SUITABLE", "qty": 1, "model": "53QDMT30-718",
            "catalog": "QDMT", "table_prefix": "", "klass": 30.0,
            "cap": 10_000.0, "sens": 8_000.0, "heat": 0.0,
            "eer": 3.0, "sound": 40.0, "power": "220V/1Ph",
            "indoor": "42QDMT30", "outdoor_unit": "38QDMT30",
            "dims": "Indoor dimensions", "outdoor_dims": "Outdoor dimensions",
            "airflow_cfm": 300.0, "airflow_esp_inwg": 0.15,
            "fan_speed_resolved": "High", "catalog_prefix": "qdmt",
        }
        # Deliberately pass a false-positive dialog result; the backend must
        # recompute capacity and airflow from the actual unit records.
        window._add_combo_to_selection(
            [unit], {"cap": 99_999.0, "sens": 99_999.0, "heat": 99_999.0,
                     "flow": 99_999.0, "n": 1},
            True,
        )

        staged = window.cart["AHU-1"]
        assert staged["status"] == "NOT SUITABLE (combined)"
        assert staged["manual_override_reason"] == (
            "Insufficient capacity; engineering review required"
        )
        assert staged["selection_confirmed"] is False
        assert staged["available_unit_cfm"] == pytest.approx(300.0)
    finally:
        window.close()


def test_selection_cart_displays_airflow_confirmation_and_override_provenance(qapp):
    window = _window_with_room()
    try:
        window.cart = {
            "AHU-1": {
                "system": "AHU-1",
                "catalog": "QDMT",
                "model": "53QDMT30-718 + 53QDMT30-718",
                "table_prefix": "",
                "class_kbtu": 60.0,
                "rated_capacity": 53_080.0,
                "indoor_model": "42QDMT30 + 42QDMT30",
                "outdoor_model": "38QDMT30 + 38QDMT30",
                "indoor_dims": "—",
                "outdoor_dims": "—",
                "total_btu": 48_000.0,
                "sensible_btu": 36_000.0,
                "cfm": 1_400.0,
                "available_unit_cfm": None,
                "available_unit_cfm_status": "unknown_incompatible_operating_points",
                "required_esp_inwg": 0.15,
                "required_esp_provenance": {
                    "source_reference": "HAP system ESP schedule"
                },
                "airflow_esp_inwg": None,
                "fan_speed_resolved": None,
                "outdoor": 43,
                "fan": "High",
                "sound_dba": 42.0,
                "power_supply": "220V/1Ph",
                "eer": 3.0,
                "selection_confirmed": False,
                "status": "NOT SUITABLE (combined)",
                "manual_override_reason": "Operating points require review",
                "units": [{
                    "model": "53QDMT30-718", "table_prefix": "", "qty": 2,
                }],
            }
        }
        window._render_cart()
        headers = [
            window.cart_table.horizontalHeaderItem(column).text()
            for column in range(window.cart_table.columnCount())
        ]
        assert "Available Unit Airflow (CFM)" in headers
        assert "Airflow Point Status" in headers
        assert "Engineering Confirmation" in headers
        assert "Manual Review Reason" in headers
        row = 0
        assert (
            window.cart_table.item(
                row, headers.index("Available Unit Airflow (CFM)")
            ).text() == "Unknown / unverified"
        )
        assert (
            window.cart_table.item(
                row, headers.index("Engineering Confirmation")
            ).text() == "Unconfirmed"
        )
        assert (
            window.cart_table.item(
                row, headers.index("Manual Review Reason")
            ).text() == "Operating points require review"
        )
    finally:
        window.close()


def test_combine_units_dialog_checks_quantities_and_rejects_mixed_catalogs(qapp):
    import ui_shell

    unit = {
        "model": "MODEL-A", "catalog": "QDMT", "status": "SUITABLE",
        "cap": 12_000.0, "sens": 9_000.0, "heat": 11_000.0,
        "flow": 400.0, "eer": 3.0,
        "power": "220V/1Ph", "airflow_cfm": 400.0,
        "airflow_esp_inwg": 0.15, "fan_speed_resolved": "High",
        "catalog_prefix": "qdmt",
    }
    dialog = ui_shell.CombineUnitsDialog(
        None, [unit], {
            "total": 20_000.0, "sens": 15_000.0,
            "heat": 18_000.0, "cfm": 700.0,
        }
    )
    try:
        assert dialog.selection_valid
        assert dialog.spins[0].value() == 2
        assert dialog.totals()["cap"] == pytest.approx(24_000.0)
        assert dialog.totals()["heat"] == pytest.approx(22_000.0)
        assert dialog.totals()["flow"] == pytest.approx(800.0)
        assert dialog.all_ok
        dialog.spins[0].setValue(0)
        assert dialog.totals()["n"] == 0
        assert not dialog.all_ok
        assert not dialog.ok.isEnabled()
    finally:
        dialog.close()

    mixed = dict(unit, model="MODEL-B", catalog="Miraco")
    invalid = ui_shell.CombineUnitsDialog(
        None, [unit, mixed], {
            "total": 20_000.0, "sens": 15_000.0,
            "heat": 18_000.0, "cfm": 700.0,
        }
    )
    try:
        assert not invalid.selection_valid
        assert not invalid.ok.isEnabled()
        assert "one catalog family" in invalid.validation_message
    finally:
        invalid.close()
