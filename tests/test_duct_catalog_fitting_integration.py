"""End-to-end catalog coefficient resolution through duct and network sizing."""
from dataclasses import asdict, replace
import json
import math
import sqlite3
import threading

import pytest

from duct_design.catalog import DuctCatalogRepository, seed_duct_reference_tables
from duct_design.catalog_fitting import CatalogFittingSelection, catalog_records
from duct_design.engine import (
    IN_TO_M, PA_PER_IN_WG, DuctDesignCalculationError,
    DuctDesignOptions, DuctSegmentInput, air_properties, evaluate_rectangular_duct,
)
from duct_design.extended_catalog import seed_extended_duct_reference_tables
from duct_design.fitting.models import (
    CoefficientSource, CoefficientValidity, FittingGeometry, FittingType, ReferenceVelocity,
)
from duct_design.network import (
    DuctNetwork, DuctNetworkSegment, DuctNode, DuctTerminal, NetworkType, NodeType,
    calculate_duct_network,
)
from duct_design.orchestrator import network_from_mapping, to_primitive
from duct_design.round import RoundDuctInput, RoundDuctOptions, evaluate_round_duct


@pytest.fixture
def catalog(tmp_path, monkeypatch):
    path = tmp_path / "catalog.sqlite"
    with sqlite3.connect(path) as db:
        seed_duct_reference_tables(db)
        seed_extended_duct_reference_tables(db)
    monkeypatch.setenv("HVAC_DX_DATABASE", str(path))
    return DuctCatalogRepository(path)


def elbow():
    return CatalogFittingSelection("CR3-1", "INLET", FittingGeometry(
        inlet_width_in=16, inlet_height_in=12, outlet_width_in=16,
        outlet_height_in=12, angle_deg=90, radius_in=16,
    ))


def test_all_catalog_records_and_typed_provisional_coefficient(catalog):
    assert len(catalog.list_fitting_coefficients()) == 33
    coefficient = catalog.get_fitting_coefficient("CR3-1")
    assert coefficient.coefficient_id == "CR3-1"
    assert coefficient.fitting_type is FittingType.ELBOW_90_RECTANGULAR
    assert coefficient.reference_velocity is ReferenceVelocity.INLET
    assert coefficient.source is CoefficientSource.CATALOG_REFERENCE
    assert coefficient.validity is CoefficientValidity.PROVISIONAL
    assert coefficient.k == 0.45
    assert coefficient.source_document.endswith(".xlsx")
    assert catalog.get_fitting_coefficient("ER1-1") is None


def test_rectangular_catalog_loss_matches_independent_pressure_and_trace(catalog):
    options = DuctDesignOptions()
    result = evaluate_rectangular_duct(DuctSegmentInput("S1", 1000, 50, None, elbow()), 16, 12, options)
    density, _ = air_properties(options.air_temperature_c, options.absolute_pressure_kpa)
    # The existing duct catalog stores L/s per CFM rounded to five digits.
    velocity = 1000 * 0.00047195 / (16 * IN_TO_M * 12 * IN_TO_M)
    dynamic = density * velocity**2 / 2
    trace = result.catalog_fitting
    assert trace.loss.reference_velocity_fpm * 0.00508 == pytest.approx(velocity)
    assert trace.loss.dynamic_pressure_pa == pytest.approx(dynamic)
    assert trace.loss.pressure_loss_pa == pytest.approx(0.45 * dynamic)
    assert result.fitting_loss_inwg == pytest.approx(0.45 * dynamic / PA_PER_IN_WG)
    assert result.total_modeled_loss_inwg == pytest.approx(
        result.straight_friction_loss_inwg + result.fitting_loss_inwg
    )
    assert trace.coefficient.validity is CoefficientValidity.PROVISIONAL
    assert trace.source_sheet == "Fitting_K_Coefficients"
    assert len(trace.source_sha256) == 64
    assert any("PROVISIONAL" in warning for warning in result.warnings)


def test_outlet_reference_uses_outlet_area_not_inlet(catalog):
    geometry = FittingGeometry(inlet_width_in=20, inlet_height_in=12,
                               outlet_width_in=10, outlet_height_in=12, angle_deg=15)
    selection = CatalogFittingSelection("ER4-1", "OUTLET", geometry)
    result = evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None, selection),
                                       10, 12, DuctDesignOptions())
    trace = result.catalog_fitting
    outlet_velocity_fpm = 1000 * 0.00047195 / (10 * IN_TO_M * 12 * IN_TO_M) / 0.00508
    assert trace.loss.reference_velocity_fpm == pytest.approx(outlet_velocity_fpm)
    assert trace.loss.k == pytest.approx(0.08)
    with pytest.raises(DuctDesignCalculationError, match="reference section"):
        evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None,
            replace(selection, reference_section="INLET")), 10, 12, DuctDesignOptions())


@pytest.mark.parametrize("identity", ["MISSING", "ER1-1", "CR5-1", "CR6-2"])
def test_missing_formula_and_unsupported_catalog_records_fail(catalog, identity):
    with pytest.raises(DuctDesignCalculationError, match="missing or has an unsupported"):
        evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None,
            replace(elbow(), fitting_id=identity)), 16, 12, DuctDesignOptions())


@pytest.mark.parametrize("column,value", [
    ("k_value", None), ("k_value", -1), ("fitting_type", "UNKNOWN"),
    ("reference_velocity", "UNKNOWN"), ("validity", "UNSUPPORTED"),
])
def test_invalid_catalog_record_cannot_be_calculated(catalog, column, value):
    with sqlite3.connect(catalog.db_path) as db:
        db.execute(f"UPDATE duct_fitting_coefficient SET {column}=? WHERE fitting_id='CR3-1'", (value,))
    with pytest.raises(DuctDesignCalculationError, match="missing or has an unsupported"):
        evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None, elbow()),
                                  16, 12, DuctDesignOptions())


@pytest.mark.parametrize("change,reason", [
    ({"reference_section": "OUTLET"}, "reference section"),
    ({"geometry": replace(elbow().geometry, radius_in=12)}, "source subtype"),
    ({"geometry": replace(elbow().geometry, angle_deg=45)}, "90-degree"),
    ({"geometry": replace(elbow().geometry, inlet_width_in=14)}, "does not match"),
    ({"geometry": replace(elbow().geometry, radius_in=math.nan)}, "finite"),
])
def test_geometry_and_reference_constraints(catalog, change, reason):
    with pytest.raises(DuctDesignCalculationError, match=reason):
        evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None,
            replace(elbow(), **change)), 16, 12, DuctDesignOptions())


def test_manual_k_is_unchanged_and_conflicts_are_explicit(catalog):
    options = DuctDesignOptions()
    manual = evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, 0.45), 16, 12, options)
    selected = evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None, elbow()), 16, 12, options)
    assert manual.fitting_loss_inwg == pytest.approx(selected.fitting_loss_inwg)
    assert manual.catalog_fitting is None
    for k in (0, 0.45):
        with pytest.raises(DuctDesignCalculationError, match="either manual"):
            evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, k, elbow()), 16, 12, options)
    with pytest.raises(DuctDesignCalculationError, match="must be specified"):
        evaluate_rectangular_duct(DuctSegmentInput("S", 1000, 30, None), 16, 12, options)


def test_round_catalog_geometry_and_reference(catalog):
    geometry = FittingGeometry(inlet_diameter_in=12, outlet_diameter_in=12,
                               angle_deg=90, radius_in=12)
    result = evaluate_round_duct(RoundDuctInput("R", 500, 20, None,
        CatalogFittingSelection("CD3-1", "INLET", geometry)), 12, RoundDuctOptions())
    assert result.catalog_fitting.coefficient.k == 0.22
    assert result.fitting_loss_inwg == pytest.approx(0.22 * result.velocity_pressure_inwg)


def test_network_round_trip_uses_catalog_and_changes_fingerprint(catalog):
    segment = DuctNetworkSegment("S", "SRC", "T", 30, width_in=16, height_in=12,
                                 fitting_k=None, fitting_catalog=elbow())
    network = DuctNetwork("N", NetworkType.SUPPLY,
        (DuctNode("SRC", NodeType.SOURCE), DuctNode("T", NodeType.TERMINAL)),
        (segment,), (DuctTerminal("TERM", "T", 1000, pressure_loss_inwg=0.1),), "SRC")
    restored = network_from_mapping(json.loads(json.dumps(to_primitive(network))))
    assert restored == network
    result = calculate_duct_network(restored, DuctDesignOptions())
    assert result.validation.is_valid
    sizing = result.segments[0].sizing_result
    assert sizing.catalog_fitting.coefficient.coefficient_id == "CR3-1"
    assert sizing.fitting_loss_inwg == pytest.approx(sizing.catalog_fitting.loss.pressure_loss_inwg)
    changed = replace(network, segments=(replace(segment, fitting_catalog=replace(
        elbow(), fitting_id="CR3-2")),))
    assert to_primitive(changed) != to_primitive(network)
    old = to_primitive(replace(network, segments=(replace(segment, fitting_k=0.45, fitting_catalog=None),)))
    del old["segments"][0]["fitting_catalog"]
    assert network_from_mapping(old).segments[0].fitting_k == 0.45


def test_catalog_reads_run_off_calling_thread(catalog):
    class ObservedRepository:
        def list_fitting_coefficients(self):
            assert threading.current_thread() is not threading.main_thread()
            return catalog.list_fitting_coefficients()
    assert len(catalog_records(ObservedRepository())) == 33


def test_ui_selection_persists_and_invalidates_results(catalog, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog, QMessageBox
    from duct_design.qt_page import DuctDesignTab

    app = QApplication.instance() or QApplication([])
    tab = DuctDesignTab()
    class SelectionDialog:
        DialogCode = QDialog.DialogCode
        def __init__(self, *args, **kwargs):
            self.selection = elbow()
        def exec(self):
            return QDialog.DialogCode.Accepted
    monkeypatch.setattr("duct_design.catalog_fitting_dialog.CatalogFittingDialog", SelectionDialog)
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *args: QMessageBox.Yes))
    tab.segment_table.selectRow(0)
    tab.results_table.setRowCount(1)
    tab._select_catalog_fitting()
    assert tab.results_table.rowCount() == 0
    assert tab._segments_from_table()[0].fitting_catalog == elbow()
    assert tab.calculate() is True
    assert "CR3-1" in tab.results_table.item(0, 8).toolTip()
    data = json.loads(json.dumps(tab.to_project_data()))
    restored = DuctDesignTab()
    restored.restore_project_data(data)
    assert restored._segments_from_table()[0].fitting_catalog == elbow()
    restored.segment_table.selectRow(0)
    restored._clear_catalog_fitting()
    assert restored.segment_table.item(0, 3).data(Qt.UserRole) is None
    assert restored.segment_table.item(0, 3).text() == ""
    tab.close()
    restored.close()
    app.processEvents()


def test_catalog_section_controls_sizing_and_target_search(catalog):
    from duct_design.engine import size_rect
    from duct_design.round import size_round_duct
    from duct_design.target_friction import TargetFrictionSearchRequest, search_target_friction

    segment = DuctSegmentInput("S", 1000, 30, None, elbow())
    options = DuctDesignOptions()
    sized = size_rect(segment, options)
    assert (sized.width_in, sized.height_in) == (16, 12)
    target = search_target_friction(TargetFrictionSearchRequest(segment, options, 0.08))
    assert target.sizing_result.catalog_fitting == sized.catalog_fitting
    geometry = FittingGeometry(inlet_diameter_in=12, outlet_diameter_in=12, angle_deg=90, radius_in=12)
    rounded = size_round_duct(RoundDuctInput("R", 500, 20, None,
        CatalogFittingSelection("CD3-1", "INLET", geometry)), RoundDuctOptions())
    assert rounded.diameter_in == 12
    with pytest.raises(DuctDesignCalculationError, match="outside the permitted"):
        size_rect(segment, replace(options, max_width_in=15))


def test_p4_catalog_update_save_reopen_and_recalculate(catalog, tmp_path):
    from integration.cad_p4_application import CadP4ApplicationError, recalculate_p4_network
    from project_persistence import create_project_document, load_project, restore_p4_state, save_project
    from tests.test_p44_invalidation_and_persistence import _build_full_project, _settings

    service, ctx, state, _, _, _ = _build_full_project()
    original = state["networks"]["SUP-1"]["result_snapshot"]["input_fingerprint"]
    calculated = recalculate_p4_network(
        ctx, state, network_id="SUP-1", catalog_fitting_updates={"M1": elbow()},
    )
    entry = calculated.p4_state["networks"]["SUP-1"]
    assert entry["result_snapshot"]["input_fingerprint"] != original
    assert entry["network"]["segments"][0]["fitting_catalog"]["fitting_id"] == "CR3-1"
    segment = next(s for s in entry["result_snapshot"]["network_result"]["segments"] if s["segment_id"] == "M1")
    assert segment["sizing_result"]["catalog_fitting"]["coefficient"]["validity"] == "PROVISIONAL"
    from duct_design.reporting import engineering_report_table, export_project_network_report
    _, rows, _ = engineering_report_table(calculated.outcome.engineering_result)
    assert any(row[0] == "Catalog fitting (included in segment)" and "CR3-1" in row[6] for row in rows)
    report = tmp_path / "catalog-report.csv"
    export_project_network_report(entry, report)
    assert "CR3-1" in report.read_text()
    document = create_project_document(
        ctx.cart, _settings(), systems=[], project_name="Catalog round trip",
        selections=list(ctx.confirmed_selections.values()),
        engineering_data={
            "unified_dependencies": ctx.unified_dependencies,
            "unified_room_registry": service.to_dict(),
            "project_components": ctx.project_components,
            "project_relationships": ctx.project_relationships.to_dict(),
            "p4_state": calculated.p4_state,
        },
    )
    path = tmp_path / "catalog.ductdx"
    save_project(path, document)
    restored = restore_p4_state(load_project(path))
    repeated = recalculate_p4_network(ctx, restored, network_id="SUP-1")
    assert repeated.p4_state["networks"]["SUP-1"]["result_snapshot"]["input_fingerprint"] == entry["result_snapshot"]["input_fingerprint"]
    with pytest.raises(CadP4ApplicationError, match="unknown segment"):
        recalculate_p4_network(ctx, restored, network_id="SUP-1",
                               catalog_fitting_updates={"UNKNOWN": elbow()})
    with pytest.raises(CadP4ApplicationError, match="validation"):
        recalculate_p4_network(ctx, restored, network_id="SUP-1",
                               catalog_fitting_updates={"M1": replace(elbow(), fitting_id="MISSING")})


def test_project_workspace_emits_catalog_selection(catalog, monkeypatch):
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QMessageBox
    from duct_design.project_network_workspace import ProjectNetworkWorkspace

    app = QApplication.instance() or QApplication([])
    widget = ProjectNetworkWorkspace()
    widget.set_project_state({"networks": {"N": {
        "system_id": "SYS",
        "network": {"network_id": "N", "network_type": "SUPPLY", "source_node_id": "SRC",
                    "nodes": [], "segments": [{"segment_id": "S", "start_node_id": "SRC",
                                               "end_node_id": "T", "fitting_k": 0.4}],
                    "terminals": []},
        "result_snapshot": {"dependency_status": "STALE"},
    }}})
    root = widget.network_tree.topLevelItem(0)
    assert root.data(0, Qt.UserRole + 2) == "N"
    widget.network_tree.setCurrentItem(root)
    class Dialog:
        def __init__(self, *args, **kwargs):
            self.selection = elbow()
        def exec(self):
            return QDialog.Accepted
    monkeypatch.setattr("duct_design.catalog_fitting_dialog.CatalogFittingDialog", Dialog)
    monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *args: ("S", True)))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *args: QMessageBox.Yes))
    requests = []
    widget.catalog_fitting_edit_requested.connect(lambda *args: requests.append(args))
    widget._select_project_catalog_fitting()
    assert requests == [("N", "S", elbow())]
    widget.close()
    app.processEvents()


def test_catalog_and_typed_fittings_cannot_double_count(catalog):
    from duct_design.fitting.models import FittingInput
    from duct_design.orchestrator import EngineeringOrchestrator, EngineeringWorkflowError

    segment = DuctNetworkSegment("S", "SRC", "T", 30, width_in=16, height_in=12,
                                 fitting_k=None, fitting_catalog=elbow())
    network = DuctNetwork("N", NetworkType.SUPPLY,
        (DuctNode("SRC", NodeType.SOURCE), DuctNode("T", NodeType.TERMINAL)),
        (segment,), (DuctTerminal("TERM", "T", 1000),), "SRC")
    coefficient = catalog.get_fitting_coefficient("CR3-1")
    fitting = FittingInput("FIT", "S", coefficient.fitting_type, 1000, 1.2, coefficient,
                           elbow().geometry)
    with pytest.raises(EngineeringWorkflowError, match="count both"):
        EngineeringOrchestrator().calculate(network, DuctDesignOptions(), fittings=(fitting,))


def test_cad_snapshot_preserves_catalog_selection(catalog):
    from integration.project_cad_export import DuctSegmentSnapshot

    snapshot = DuctSegmentSnapshot(
        "S", "SRC", "T", 30, width_in=16, height_in=12,
        fitting_k=None, fitting_catalog=asdict(elbow()),
    )
    segment = DuctNetworkSegment(
        snapshot.segment_id, snapshot.start_node_id, snapshot.end_node_id,
        snapshot.length_ft, width_in=16, height_in=12,
        fitting_k=snapshot.fitting_k, fitting_catalog=snapshot.fitting_catalog,
    )
    assert segment.fitting_catalog == elbow()
    with pytest.raises(TypeError):
        snapshot.fitting_catalog["fitting_id"] = "OTHER"
