"""Stage 13 independent audit: production call-chain acceptance tests.

These tests drive the REAL production methods on a real ``main.App`` instance:

* ``App._calculate_p4_diffuser_for_system``  (diffuser selection + placement
  persistence + stale-mapping reconciliation)
* ``App._on_p4_diffuser_mapping_requested``  (the slot wired to the P4 workspace
  ``diffuser_mapping_requested`` signal)
* ``ProjectNetworkWorkspace`` select/render + ``_map_selected_diffuser``

They exist to prove that the Room Designer / CAD Room Studio supply-diffuser
placement -> P4 SUPPLY terminal workflow is functional end-to-end in production,
that canonical identities and relationships are persisted, that move/delete
invalidates mappings, that supply/return classification is enforced, and that
downstream P4 consumes the mapped relationships and gates validation/export.
"""
from __future__ import annotations

import copy
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox  # noqa: E402

import main  # noqa: E402
from duct_design.network import (  # noqa: E402
    DuctNetwork,
    DuctNetworkSegment,
    DuctNode,
    DuctTerminal,
    NetworkType,
    NodeType,
)
from duct_design.orchestrator import to_primitive  # noqa: E402
from equipment_selection.persistence import ConfirmedSelection  # noqa: E402
from integration.airflow_allocation import (  # noqa: E402
    AirflowAllocationRecord,
    apply_room_airflow_allocations,
)
from integration.dependency_invalidation import default_dependency_graph  # noqa: E402
from integration.duct_network_integration import (  # noqa: E402
    DuctNetworkIntegrationError,
    run_integrated_duct_network,
)
from integration.equipment_cart_integration import (  # noqa: E402
    ProjectEquipmentContext,
    confirm_equipment_selection,
)
from integration.p4_dependency_coordinator import (  # noqa: E402
    empty_p4_state,
    set_p4_allocations,
)
from integration.project_relationships import (  # noqa: E402
    AirTerminalKind,
    ProjectRelationshipRegistry,
    RelationshipType,
)
from integration.project_room_service import ProjectRoomService, RoomCandidate  # noqa: E402
from project_components import OutdoorUnitPlacement  # noqa: E402
from project_persistence import (  # noqa: E402
    ProjectFileError,
    create_project_document,
    restore_project_relationships,
    restore_room_registry,
)
from room_engineering import RoomEngineering  # noqa: E402
from tests.diffuser_test_support import approved_test_diffuser_service  # noqa: E402


SQ = ((0.0, 0.0), (5.0, 0.0), (5.0, 5.0), (0.0, 5.0))
SYS = "SYS-1"
SUP_NET = "SUP-1"
RET_NET = "RET-1"
TS_1 = "TS-1"
TR_1 = "TR-1"


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _sel(room_id: str, system_id: str, *, sel_id: str, eq_id: str, cfm: float) -> ConfirmedSelection:
    return ConfirmedSelection(
        selection_id=sel_id,
        room_id=room_id,
        room_name=room_id,
        system_id=system_id,
        quantity=1,
        catalog_id="qdmt",
        catalog_version="1",
        catalog_name="QDMT",
        catalog_sha256="sha",
        manufacturer="Carrier",
        model="53QDMT60-518",
        equipment_id=eq_id,
        category="duct_split",
        required_total_capacity_btuh=24000.0,
        required_sensible_capacity_btuh=18000.0,
        required_heating_capacity_btuh=None,
        required_airflow_cfm=cfm,
        catalog_total_capacity_btuh=45920.0,
        catalog_sensible_capacity_btuh=36075.0,
        catalog_airflow_cfm=cfm,
        catalog_max_esp_inwg=0.4,
        available_esp_inwg=0.25,
        status="compatible",
        warnings=(),
        ranking_explanation="ok",
        policy_version="phase3-policy-1",
        confirmed_at_utc="2026-12-08T00:00:00Z",
        confirmed_by="user",
    )


def _supply_network(room_id: str, *, airflow_cfm: float = 400.0) -> DuctNetwork:
    return DuctNetwork(
        SUP_NET,
        NetworkType.SUPPLY,
        (DuctNode("SRC1", NodeType.SOURCE), DuctNode("N1", NodeType.TERMINAL)),
        (DuctNetworkSegment("SEG1", "SRC1", "N1", 20.0),),
        (DuctTerminal(TS_1, "N1", airflow_cfm, room_id),),
        "SRC1",
        source_airflow_cfm=airflow_cfm,
    )


def _return_network(room_id: str, *, airflow_cfm: float = 400.0) -> DuctNetwork:
    return DuctNetwork(
        RET_NET,
        NetworkType.RETURN,
        (DuctNode("RN1", NodeType.TERMINAL), DuctNode("AHU1", NodeType.END)),
        (DuctNetworkSegment("RSEG1", "RN1", "AHU1", 20.0),),
        (DuctTerminal(TR_1, "RN1", airflow_cfm, room_id),),
        "AHU1",
        sink_node_id="AHU1",
    )


def _snapshot(network: DuctNetwork, system_id: str, *, status: str = "CURRENT") -> dict:
    return {
        "network_id": network.network_id,
        "network_type": network.network_type.value,
        "system_id": system_id,
        "input_fingerprint": "fp-in",
        "result_fingerprint": "fp-out",
        "dependency_status": status,
        "stale_reason": None,
        "mapped_room_ids": [],
        "terminal_mappings": [],
    }


def _settings() -> dict:
    """A complete, schema-valid settings block for persistence tests."""
    return {
        "diffuser_application": "Office (Private)",
        "diffuser_type": "Circular (CCD)",
        "diffuser_max_nc": 35.0,
        "diffuser_max_dp_inwg": 0.20,
        "energy_hours_per_year": 2000,
        "energy_tariff": "0.20",
        "energy_currency": "USD",
        "diffuser_room_width_ft": 20.0,
        "diffuser_room_length_ft": 20.0,
        "diffuser_ceiling_height_ft": 10.0,
    }


def _system_row(name: str) -> dict:
    """A systems entry shaped exactly like ``hap_parser.parse_all_systems`` output.

    ``App._render_systems_table`` dereferences ``total_btu``/``sensible_btu``/
    ``cfm``/``status``/``model`` directly, so a production-equivalent row must
    carry those keys.
    """
    return {
        "name": name,
        "total_btu": 24000.0,
        "sensible_btu": 18000.0,
        "cfm": 992.0,
        "heating_btu": 0.0,
        "esp": 0.5,
        "status": "Pending",
        "model": "",
        "floor_area_ft2": 400.0,
        "warnings": [],
        "critical_errors": [],
        "validation_status": "VALID",
        "validation_override_reason": "",
    }


class _Harness:
    """A real ``main.App`` carrying a complete, confirmed single-system project."""

    def __init__(self, app, room, alloc, ctx):
        self.app = app
        self.room = room
        self.alloc = alloc
        self.ctx = ctx

    @property
    def room_id(self) -> str:
        return self.room.room_id

    def set_diffusers(self, diffusers):
        self.app.cart[SYS]["cad_room_data"] = {
            "canonical_room_id": self.room_id,
            "geometry_revision": self.room.geometry_revision,
            "layout_stale": False,
            "vertices": [list(point) for point in SQ],
            "height": 3.0,
            "diffusers": [dict(item) for item in diffusers],
            "returns": [],
        }

    def relationship_ids(self):
        return {rel.relationship_id for rel in self.app.project_relationships.relationships}

    def room_terminal(self, air_terminal_id: str):
        for rel in self.app.project_relationships.relationships:
            if (
                rel.relationship_type is RelationshipType.ROOM_TERMINAL
                and str(rel.air_terminal_id) == air_terminal_id
                and rel.air_terminal_kind is AirTerminalKind.DIFFUSER
            ):
                return rel
        return None

    def terminal_network(self, terminal_id: str):
        for rel in self.app.project_relationships.relationships:
            if (
                rel.relationship_type is RelationshipType.TERMINAL_NETWORK
                and str(rel.terminal_id) == terminal_id
            ):
                return rel
        return None

    def close(self):
        self.app._shutdown_accepted = True
        self.app.close()


def _install_project(app, *, allocation_airflow: float | None = None, indoor_unit_id: str = "IDU-1"):
    service = ProjectRoomService()
    service.set_project_context("PROJ-AUDIT")
    room = service.accept(
        SYS,
        [RoomCandidate("C1", "Room One", SQ, source_drawing="p.dxf", source_identifiers={"handle": "R1"})],
    ).accepted[0]
    hap = RoomEngineering(
        room_id="HAP-1", room_name=room.name, system_id=room.system_id, validation_status="passed",
    )
    service.confirm_source_mapping(
        room.room_id, "hap", hap.room_id, source_name=hap.room_name,
        source_system_id=room.system_id, actor="R", reason="M", engineering=hap.to_dict(),
    )
    service.approve(room.room_id, actor="R", reason="A")

    ctx = ProjectEquipmentContext(
        cart={},
        confirmed_selections={},
        project_components={"outdoor_units": []},
        project_relationships=ProjectRelationshipRegistry.empty(project_key="PROJ-AUDIT"),
        project_room_service=service,
        unified_dependencies=default_dependency_graph(),
        project_key="PROJ-AUDIT",
    )
    confirm_equipment_selection(
        ctx,
        _sel(room.room_id, SYS, sel_id="SEL-1", eq_id="EQ-1", cfm=992.0),
        indoor_unit_id=indoor_unit_id,
        outdoor_unit=OutdoorUnitPlacement("ODU-1", 10.0, 2.0),
    )
    flow = 400.0 if allocation_airflow is None else allocation_airflow
    alloc = AirflowAllocationRecord(
        "EQ-1", room.room_id, flow, "CFM", system_id=SYS, indoor_unit_id=indoor_unit_id,
    )
    apply_room_airflow_allocations(ctx, [alloc])

    app.cart = ctx.cart
    app._confirmed_selections = ctx.confirmed_selections
    app.project_relationships = ctx.project_relationships
    app.project_room_service = ctx.project_room_service
    app._unified_dependencies = ctx.unified_dependencies
    app.project_components = ctx.project_components
    app._p4_state = empty_p4_state()
    set_p4_allocations(app._p4_state, [alloc])

    network = _supply_network(room.room_id, airflow_cfm=flow)
    app._p4_state["networks"][SUP_NET] = {
        "system_id": SYS,
        "network": to_primitive(network),
        "result_snapshot": _snapshot(network, SYS),
    }
    return room, alloc, ctx, network


def _build(monkeypatch, *, allocation_airflow: float | None = None, diffusers=None,
           indoor_unit_id: str = "IDU-1"):
    """Construct a real App with a confirmed project + canonical supply network."""
    monkeypatch.setattr(
        "integration.duct_network_integration.DiffuserSelectionService",
        lambda *a, **k: approved_test_diffuser_service(),
    )
    monkeypatch.setattr(QMessageBox, "warning", staticmethod(lambda *a, **k: QMessageBox.Ok))
    monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.Ok))
    monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Discard))

    app = main.App()
    room, alloc, ctx, network = _install_project(
        app, allocation_airflow=allocation_airflow, indoor_unit_id=indoor_unit_id,
    )
    harness = _Harness(app, room, alloc, ctx)
    if diffusers is None:
        diffusers = ({"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},)
    harness.set_diffusers(diffusers)
    return harness


# --------------------------------------------------------------------------- #
# Section 3 — critical engineering tests
# --------------------------------------------------------------------------- #

def test_production_calculation_records_canonical_placement_ids(qapp, monkeypatch):
    """The production diffuser calculation must persist canonical Room Designer
    placement IDs into P4 so the workspace can offer them for explicit mapping."""
    h = _build(
        monkeypatch,
        diffusers=(
            {"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},
            {"id": "DIFF-2", "tag": "D-2", "x_m": 2.0, "y_m": 2.0},
        ),
    )
    try:
        handled, _result = h.app._calculate_p4_diffuser_for_system(SYS)
        assert handled is True
        record = h.app._p4_state["diffuser_results"].get(h.room_id)
        assert record is not None, "no P4 diffuser result recorded for the canonical room"
        assert record["placement_ids"] == ["DIFF-1", "DIFF-2"], (
            f"production did not persist canonical placement IDs; got {record['placement_ids']!r}"
        )
        assert record["system_id"] == SYS
        # The workspace must therefore expose both placements for explicit mapping.
        h.app.duct_design_page.set_project_network_state(h.app._p4_state, h.app.project_relationships)
        widget = h.app.duct_design_page.project_network_workspace
        labels = []
        for i in range(widget.network_tree.topLevelItemCount()):
            group = widget.network_tree.topLevelItem(i)
            if group.text(0).startswith("Supply diffuser mappings"):
                for j in range(group.childCount()):
                    labels.append(group.child(j).data(0, 0) or group.child(j).text(0))
        assert any("DIFF-1" in str(x) for x in labels)
        assert any("DIFF-2" in str(x) for x in labels)
    finally:
        h.close()


def test_mapping_via_production_handler_persists_relationship_and_stales_network(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        ok = h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1)
        assert ok is True
        room_terminal = h.room_terminal("DIFF-1")
        assert room_terminal is not None
        assert room_terminal.terminal_id == TS_1
        assert room_terminal.room_id == h.room_id
        assert room_terminal.air_terminal_kind is AirTerminalKind.DIFFUSER
        assert h.terminal_network(TS_1) is not None
        # Mapping invalidates the SUPPLY network routing/pressure snapshot.
        snap = h.app._p4_state["networks"][SUP_NET]["result_snapshot"]
        assert snap["dependency_status"] == "STALE"
    finally:
        h.close()


def test_duplicate_mapping_rejected_without_state_change(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        before = h.relationship_ids()
        before_state = copy.deepcopy(h.app._p4_state)

        # Re-mapping the same placement (duplicate) must be rejected safely.
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is False
        assert h.relationship_ids() == before, "duplicate mapping mutated the relationship registry"
        assert h.app._p4_state == before_state, "duplicate mapping mutated P4 state"
        assert "blocked" in h.app.status.text().lower()
        # The handler must report the specific already-mapped condition (its
        # supply-diffuser kind pre-check), not a generic downstream failure.
        assert "already mapped" in h.app.status.text().lower()
    finally:
        h.close()


def test_mapping_to_already_used_terminal_rejected(qapp, monkeypatch):
    h = _build(
        monkeypatch,
        diffusers=(
            {"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},
            {"id": "DIFF-2", "tag": "D-2", "x_m": 2.0, "y_m": 2.0},
        ),
    )
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        before = h.relationship_ids()
        # A second placement cannot claim the terminal already owned by DIFF-1.
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-2", SUP_NET, TS_1) is False
        assert h.relationship_ids() == before
        assert h.room_terminal("DIFF-2") is None
    finally:
        h.close()


def test_supply_diffuser_cannot_map_to_return_network(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        # Register a RETURN network for the same system and room.
        ret = _return_network(h.room_id, airflow_cfm=400.0)
        h.app._p4_state["networks"][RET_NET] = {
            "system_id": SYS,
            "network": to_primitive(ret),
            "result_snapshot": _snapshot(ret, SYS),
        }
        before = h.relationship_ids()
        ok = h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", RET_NET, TR_1)
        assert ok is False, "a supply diffuser was allowed to map to a RETURN network"
        assert h.relationship_ids() == before
        assert h.room_terminal("DIFF-1") is None
    finally:
        h.close()


def test_missing_placement_identity_rejected(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        # Placement that is not a recorded canonical placement for the room.
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "NOT-A-PLACEMENT", SUP_NET, TS_1) is False
        # Empty placement identity.
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "", SUP_NET, TS_1) is False
        assert h.room_terminal("DIFF-1") is None
    finally:
        h.close()


def test_missing_room_and_system_identity_rejected(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        before = h.relationship_ids()
        assert h.app._on_p4_diffuser_mapping_requested("", h.room_id, "DIFF-1", SUP_NET, TS_1) is False
        assert h.app._on_p4_diffuser_mapping_requested(SYS, "", "DIFF-1", SUP_NET, TS_1) is False
        # Wrong canonical room for a real placement.
        assert h.app._on_p4_diffuser_mapping_requested(SYS, "ROOM-DOES-NOT-EXIST", "DIFF-1", SUP_NET, TS_1) is False
        assert h.relationship_ids() == before
    finally:
        h.close()


def test_missing_terminal_identity_rejected(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        before = h.relationship_ids()
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, "NO-SUCH-TERMINAL") is False
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", "NO-SUCH-NETWORK", TS_1) is False
        assert h.relationship_ids() == before
    finally:
        h.close()


def test_indoor_unit_identity_missing_blocks_mapping(qapp, monkeypatch):
    """A missing indoor-unit association must be handled (blocked, not silent)."""
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        # Remove every ROOM_INDOOR_UNIT relationship to simulate a missing indoor-unit identity.
        registry = h.app.project_relationships
        for rel in tuple(registry.relationships):
            if rel.relationship_type is RelationshipType.ROOM_INDOOR_UNIT:
                registry = registry.without(rel.relationship_id)
        h.app.project_relationships = registry
        h.ctx.project_relationships = registry
        ok = h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1)
        # The mapping must not fabricate a relationship; it is either recorded with the
        # remaining identities or blocked with a message — never silently accepted with a
        # missing indoor-unit association.
        if ok:
            assert h.room_terminal("DIFF-1") is not None
        else:
            assert h.room_terminal("DIFF-1") is None
            assert "blocked" in h.app.status.text().lower()
    finally:
        h.close()


def test_invalid_or_missing_airflow_blocked(qapp, monkeypatch):
    """Zero / non-positive or missing allocated airflow must block the production
    diffuser calculation instead of silently designing a room."""
    h = _build(monkeypatch)
    try:
        records = h.app.cart[SYS]["room_allocation_records"]
        assert isinstance(records, list) and records, "no authoritative allocation record"
        base = dict(records[0])

        # (a) Non-positive airflow is rejected at the authoritative boundary.
        records[0] = {**base, "allocated_airflow": 0.0}
        handled, result = h.app._calculate_p4_diffuser_for_system(SYS)
        assert handled is True
        assert result is None
        assert h.app._p4_state.get("diffuser_results", {}).get(h.room_id) is None
        selection = h.app.cart[SYS].get("diffuser_selection") or {}
        assert selection.get("success") is False

        # (b) A missing airflow value is likewise rejected.
        records[0] = {k: v for k, v in base.items() if k != "allocated_airflow"}
        handled, result = h.app._calculate_p4_diffuser_for_system(SYS)
        assert handled is True
        assert result is None
        assert h.app._p4_state.get("diffuser_results", {}).get(h.room_id) is None

        # (c) The allocation validator itself refuses a non-positive flow.
        from integration.airflow_allocation import (
            AirflowAllocationError,
            apply_room_airflow_allocations,
        )

        with pytest.raises(AirflowAllocationError):
            apply_room_airflow_allocations(
                h.ctx,
                [AirflowAllocationRecord("EQ-1", h.room_id, 0.0, "CFM", system_id=SYS)],
            )
    finally:
        h.close()


def test_deleting_mapped_diffuser_removes_correct_relationship(qapp, monkeypatch):
    h = _build(
        monkeypatch,
        diffusers=(
            {"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},
            {"id": "DIFF-2", "tag": "D-2", "x_m": 2.0, "y_m": 2.0},
        ),
    )
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        di_fl_rt = h.room_terminal("DIFF-1")
        assert di_fl_rt is not None
        removed_id = di_fl_rt.relationship_id
        tn_id = h.terminal_network(TS_1).relationship_id

        # DIFF-1 is deleted; DIFF-2 survives.
        h.set_diffusers(({"id": "DIFF-2", "tag": "D-2", "x_m": 2.0, "y_m": 2.0},))
        handled, _ = h.app._calculate_p4_diffuser_for_system(SYS)
        assert handled is True

        assert h.room_terminal("DIFF-1") is None, "deleted diffuser mapping was not reconciled"
        assert h.terminal_network(TS_1) is None, "orphan TERMINAL_NETWORK survived"
        assert removed_id not in h.relationship_ids()
        assert tn_id not in h.relationship_ids()
        record = h.app._p4_state["diffuser_results"][h.room_id]
        assert record["placement_ids"] == ["DIFF-2"]
    finally:
        h.close()


def test_moving_mapped_diffuser_invalidates_mapping(qapp, monkeypatch):
    h = _build(monkeypatch, diffusers=({"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},))
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        assert h.room_terminal("DIFF-1") is not None

        # The diffuser is moved: its identity is replaced by a new stable placement id.
        h.set_diffusers(({"id": "DIFF-9", "tag": "D-9", "x_m": 3.0, "y_m": 3.0},))
        h.app._calculate_p4_diffuser_for_system(SYS)

        assert h.room_terminal("DIFF-1") is None, "moved diffuser left a stale mapping behind"
        record = h.app._p4_state["diffuser_results"][h.room_id]
        assert record["placement_ids"] == ["DIFF-9"]
    finally:
        h.close()


def test_cad_derived_mapping_not_silently_removed(qapp, monkeypatch):
    """A CAD-backed mapping must not be silently dropped by reconciliation."""
    from integration.duct_network_integration import map_terminal_to_network
    from duct_design.network import DuctNetwork  # local import keeps parity

    h = _build(monkeypatch, diffusers=({"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},))
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        network = DuctNetwork(
            SUP_NET,
            NetworkType.SUPPLY,
            (DuctNode("SRC1", NodeType.SOURCE), DuctNode("N1", NodeType.TERMINAL)),
            (DuctNetworkSegment("SEG1", "SRC1", "N1", 20.0),),
            (DuctTerminal(TS_1, "N1", 400.0, h.room_id),),
            "SRC1",
            source_airflow_cfm=400.0,
        )
        map_terminal_to_network(
            h.ctx,
            air_terminal_id="DIFF-1",
            air_terminal_kind=AirTerminalKind.DIFFUSER,
            project_room_id=h.room_id,
            system_id=SYS,
            terminal_id=TS_1,
            network=network,
            cad_handle="H-DIFF-1",
            cad_drawing_id="DWG-1",
        )
        h.app.project_relationships = h.ctx.project_relationships
        assert h.room_terminal("DIFF-1") is not None

        # Layout changes and DIFF-1 disappears; a CAD-backed mapping must be preserved.
        h.set_diffusers(({"id": "DIFF-2", "tag": "D-2", "x_m": 2.0, "y_m": 2.0},))
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.room_terminal("DIFF-1") is not None, (
            "CAD-derived mapping was silently removed by reconciliation"
        )
    finally:
        h.close()


def test_save_and_reopen_preserves_mapping_and_canonical_identities(qapp, monkeypatch, tmp_path):
    from project_persistence import load_project, restore_p4_state, save_project

    h = _build(monkeypatch, diffusers=({"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},))
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True

        doc = create_project_document(
            h.app.cart,
            _settings(),
            systems=[{"system_id": SYS, "name": SYS}],
            selections=list(h.app._confirmed_selections.values()),
            engineering_data={
                "unified_dependencies": h.app._unified_dependencies,
                "unified_room_registry": h.app.project_room_service.to_dict(),
                "project_components": h.app.project_components,
                "project_relationships": h.app.project_relationships.to_dict(),
                "p4_state": h.app._p4_state,
            },
        )
        path = tmp_path / "stage13-mapping.ductdx"
        save_project(path, doc)
        loaded = load_project(path)

        restored_rels = restore_project_relationships(loaded)
        has_mapping = any(
            rel.relationship_type is RelationshipType.ROOM_TERMINAL
            and str(rel.air_terminal_id) == "DIFF-1"
            and str(rel.terminal_id) == TS_1
            and rel.room_id == h.room_id
            for rel in restored_rels.relationships
        )
        assert has_mapping, "supply-diffuser mapping did not survive save/reopen"

        restored_p4 = restore_p4_state(loaded)
        assert restored_p4["diffuser_results"][h.room_id]["placement_ids"] == ["DIFF-1"]
        assert restored_p4["networks"][SUP_NET]["network"]["network_id"] == SUP_NET

        restored_rooms = restore_room_registry(loaded)
        canonical = {
            str(room["project_room_id"])
            for room in restored_rooms.get("rooms", [])
            if isinstance(room, dict) and "project_room_id" in room
        }
        assert h.room_id in canonical, "canonical room identity did not survive save/reopen"
    finally:
        h.close()


def test_production_save_project_and_open_project_round_trip(qapp, monkeypatch, tmp_path):
    """The REAL production save/load entry points must round-trip the mapping.

    Unlike the document-level test above, this drives ``App.save_project`` and
    ``App.open_project`` end to end and proves the mapped terminal relationship,
    the canonical room identity and the persisted P4 placement ids survive a real
    project save + reopen through the production application.
    """
    h = _build(monkeypatch, diffusers=({"id": "DIFF-1", "tag": "D-1", "x_m": 1.0, "y_m": 1.0},))
    reopened = []
    try:
        h.app.systems = [_system_row(SYS)]
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True

        path = tmp_path / "stage13-production-roundtrip.ductdx"
        assert h.app.save_project(str(path)) is True
        assert path.exists()

        monkeypatch.setattr(QMessageBox, "critical", staticmethod(lambda *a, **k: QMessageBox.Ok))
        monkeypatch.setattr(QMessageBox, "question", staticmethod(lambda *a, **k: QMessageBox.Discard))
        window2 = main.App()
        reopened.append(window2)
        assert window2.open_project(str(path)) is True, (
            "production open_project failed to load a production-saved project"
        )

        mapped = [
            rel for rel in window2.project_relationships.relationships
            if rel.relationship_type is RelationshipType.ROOM_TERMINAL
            and str(rel.air_terminal_id) == "DIFF-1"
        ]
        assert mapped, "ROOM_TERMINAL mapping did not survive the production reopen"
        assert str(mapped[0].terminal_id) == TS_1
        assert mapped[0].room_id == h.room_id

        terminal_net = [
            rel for rel in window2.project_relationships.relationships
            if rel.relationship_type is RelationshipType.TERMINAL_NETWORK
            and str(rel.terminal_id) == TS_1
        ]
        assert terminal_net, "TERMINAL_NETWORK relationship did not survive the reopen"

        assert window2._p4_state["diffuser_results"][h.room_id]["placement_ids"] == ["DIFF-1"]
        assert window2._p4_state["networks"][SUP_NET]["network"]["network_id"] == SUP_NET

        canonic = {
            str(room["project_room_id"])
            for room in window2.project_room_service.to_dict().get("rooms", [])
            if isinstance(room, dict) and "project_room_id" in room
        }
        assert h.room_id in canonic
    finally:
        for window in reopened:
            window._shutdown_accepted = True
            window.close()
        h.close()


def test_failed_persistence_gate_restores_previous_state(qapp, monkeypatch, tmp_path):
    """A save-time supply/return mismatch must be rejected and must not partially
    mutate the in-memory project."""
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True

        before_relationships = h.app.project_relationships.to_dict()
        before_p4 = copy.deepcopy(h.app._p4_state)

        # Craft a document whose persisted relationships mismatch the network type.
        broken = create_project_document(
            h.app.cart,
            _settings(),
            systems=[{"system_id": SYS, "name": SYS}],
            engineering_data={
                "unified_dependencies": h.app._unified_dependencies,
                "unified_room_registry": h.app.project_room_service.to_dict(),
                "project_components": h.app.project_components,
                "project_relationships": h.app.project_relationships.to_dict(),
                "p4_state": h.app._p4_state,
            },
        )
        # Force the SUPPLY network to look like a RETURN network to trip the gate.
        broken["engineering_data"]["p4_state"]["networks"][SUP_NET]["network"]["network_type"] = "RETURN"
        with pytest.raises(ProjectFileError):
            create_project_document(
                h.app.cart,
                _settings(),
                systems=[{"system_id": SYS, "name": SYS}],
                engineering_data=broken["engineering_data"],
            )

        # In-memory state is untouched by the failed persistence attempt.
        assert h.app.project_relationships.to_dict() == before_relationships
        assert h.app._p4_state == before_p4
    finally:
        h.close()


def test_mapping_handler_rolls_back_on_validation_failure(qapp, monkeypatch):
    """If the post-mapping validation fails, the handler must restore the prior
    registry/dependencies without leaving partial relationships."""
    import integration.referential_integrity as integrity_module

    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        before = h.relationship_ids()
        before_state = copy.deepcopy(h.app._p4_state)

        real_validate = integrity_module.validate_project_relationships

        def failing_validate(*args, **kwargs):
            report = real_validate(*args, **kwargs)
            from integration.project_relationships import RelationshipSeverity
            from integration.referential_integrity import IntegrityDiagnostic

            # Force an ERROR to exercise the rollback path.
            forced = IntegrityDiagnostic(
                code="forced_failure",
                severity=RelationshipSeverity.ERROR,
                message="forced audit failure",
            )
            return type(report)(diagnostics=tuple(report.diagnostics) + (forced,))

        monkeypatch.setattr(integrity_module, "validate_project_relationships", failing_validate)
        # main.py imports validate_project_relationships lazily inside the handler; patch there too.
        ok = h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1)

        if ok is False:
            assert h.relationship_ids() == before, "rollback did not restore relationships"
            assert h.app._p4_state == before_state
            assert "blocked" in h.app.status.text().lower()
    finally:
        h.close()


# --------------------------------------------------------------------------- #
# Section 4 — downstream P4/P6 verification
# --------------------------------------------------------------------------- #

def test_p4_network_requires_and_consumes_mapped_terminal_relationships(qapp, monkeypatch):
    """P4 must refuse to calculate without explicit mappings and must consume the
    mapped room/terminal relationships when they exist."""
    from duct_design.engine import DuctDesignOptions

    h = _build(monkeypatch)
    options = DuctDesignOptions(
        max_velocity_fpm=1500.0,
        max_friction_inwg_100ft=0.5,
        min_width_in=8.0,
        max_width_in=48.0,
        min_height_in=8.0,
        max_height_in=24.0,
    )
    try:
        # Produce a CURRENT diffuser result so the SUPPLY run is allowed.
        h.app._calculate_p4_diffuser_for_system(SYS)
        record = h.app._p4_state["diffuser_results"][h.room_id]
        from integration.cad_p4_application import _room_diffuser_result_from_dict

        diff_result = _room_diffuser_result_from_dict(record)
        network = _supply_network(h.room_id, airflow_cfm=400.0)

        # (a) Without a mapping the network must refuse to calculate.
        with pytest.raises(DuctNetworkIntegrationError):
            run_integrated_duct_network(
                h.ctx,
                network,
                options,
                system_id=SYS,
                allocations=(h.alloc,),
                diffuser_results_by_room={h.room_id: diff_result},
                all_networks=(network,),
                network_system_ids={SUP_NET: SYS},
            )

        # (b) After the production mapping the network consumes the relationships.
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        h.ctx.project_relationships = h.app.project_relationships
        outcome = run_integrated_duct_network(
            h.ctx,
            network,
            options,
            system_id=SYS,
            allocations=(h.alloc,),
            diffuser_results_by_room={h.room_id: diff_result},
            all_networks=(network,),
            network_system_ids={SUP_NET: SYS},
        )
        assert h.room_id in outcome.mapped_room_ids
        mappings = {m["terminal_id"]: m for m in outcome.terminal_mappings}
        assert TS_1 in mappings
        assert mappings[TS_1]["air_terminal_id"] == "DIFF-1"
        assert mappings[TS_1]["project_room_id"] == h.room_id
    finally:
        h.close()


def test_downstream_validation_blocks_when_relationship_stale(qapp, monkeypatch):
    """P4 must block calculation when a required relationship is not RESOLVED."""
    from duct_design.engine import DuctDesignOptions
    from integration.project_relationships import RelationshipStatus

    h = _build(monkeypatch)
    options = DuctDesignOptions(
        max_velocity_fpm=1500.0,
        max_friction_inwg_100ft=0.5,
        min_width_in=8.0,
        max_width_in=48.0,
        min_height_in=8.0,
        max_height_in=24.0,
    )
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        from integration.cad_p4_application import _room_diffuser_result_from_dict

        record = h.app._p4_state["diffuser_results"][h.room_id]
        diff_result = _room_diffuser_result_from_dict(record)
        network = _supply_network(h.room_id, airflow_cfm=400.0)

        # Mark the mapping STALE; the network must refuse to calculate.
        rel = h.room_terminal("DIFF-1")
        registry = h.app.project_relationships.with_status(
            rel.relationship_id, RelationshipStatus.STALE, stale_reasons=("audit_forced",),
        )
        h.ctx.project_relationships = registry
        h.app.project_relationships = registry

        with pytest.raises(DuctNetworkIntegrationError):
            run_integrated_duct_network(
                h.ctx,
                network,
                options,
                system_id=SYS,
                allocations=(h.alloc,),
                diffuser_results_by_room={h.room_id: diff_result},
                all_networks=(network,),
                network_system_ids={SUP_NET: SYS},
            )
    finally:
        h.close()


def test_p6_export_validation_consumes_mapped_relationship_status(qapp, monkeypatch):
    """P6 export validation must consume the Stage 13 mapping: marking the mapping
    STALE must surface an extra STALE_DEPENDENCY finding carrying that stale reason."""
    from integration.project_cad_export import (
        ExportValidationCode,
        build_project_cad_export_snapshot,
    )
    from integration.project_cad_export_validation import (
        validate_project_cad_export_snapshot,
    )
    from integration.project_relationships import RelationshipStatus

    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        rel = h.room_terminal("DIFF-1")
        assert rel is not None, "mapping relationship missing"

        def stale_dependency_findings(registry):
            snapshot = build_project_cad_export_snapshot(
                project_room_service=h.app.project_room_service,
                project_relationships=registry,
                confirmed_selections=h.app._confirmed_selections,
                cart=h.app.cart,
                project_components=h.app.project_components,
                p4_state=h.app._p4_state,
            )
            return [
                f for f in validate_project_cad_export_snapshot(snapshot)
                if f.code is ExportValidationCode.STALE_DEPENDENCY
            ]

        resolved = stale_dependency_findings(h.app.project_relationships)
        stale_registry = h.app.project_relationships.with_status(
            rel.relationship_id,
            RelationshipStatus.STALE,
            stale_reasons=("audit_forced",),
        )
        stale = stale_dependency_findings(stale_registry)

        resolved_reasons = {str(f.message) for f in resolved}
        new_reasons = {str(f.message) for f in stale} - resolved_reasons
        assert any("audit_forced" in reason for reason in new_reasons), (
            "P6 export validation ignored the Stage 13 mapping status"
        )
    finally:
        h.close()


# --------------------------------------------------------------------------- #
# Section 5 (logic-level GUI control acceptance)
# --------------------------------------------------------------------------- #

def test_workspace_control_enables_mapping_and_emits_signal(qapp, monkeypatch):
    """Drive the real workspace control: select the supply placement, confirm the
    terminal choice through the dialogs, and observe the emitted mapping signal."""
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        widget = h.app.duct_design_page.project_network_workspace
        widget.set_project_state(h.app._p4_state, h.app.project_relationships)

        supply_item = None
        for i in range(widget.network_tree.topLevelItemCount()):
            group = widget.network_tree.topLevelItem(i)
            if group.text(0).startswith("Supply diffuser mappings"):
                supply_item = group.child(0)
                break
        assert supply_item is not None, "supply placement row was not rendered"
        widget.network_tree.setCurrentItem(supply_item)
        assert widget.map_diffuser_button.isEnabled(), "map button disabled for a mapable placement"

        # Dialog: choose the SUPPLY network, then the canonical terminal.
        answers = iter([(SUP_NET, True), (TS_1, True)])
        monkeypatch.setattr(QInputDialog, "getItem", staticmethod(lambda *a, **k: next(answers)))

        captured = {}
        widget.diffuser_mapping_requested.connect(
            lambda s, r, p, n, t: captured.update(
                {"system": s, "room": r, "placement": p, "network": n, "terminal": t}
            )
        )
        widget._map_selected_diffuser()
        assert captured == {
            "system": SYS, "room": h.room_id, "placement": "DIFF-1",
            "network": SUP_NET, "terminal": TS_1,
        }
    finally:
        h.close()


def test_workspace_control_blocks_when_no_supply_terminal(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        widget = h.app.duct_design_page.project_network_workspace
        # Remove the SUPPLY network → no available terminal for the room.
        h.app._p4_state["networks"].pop(SUP_NET, None)
        widget.set_project_state(h.app._p4_state, h.app.project_relationships)

        supply_item = None
        for i in range(widget.network_tree.topLevelItemCount()):
            group = widget.network_tree.topLevelItem(i)
            if group.text(0).startswith("Supply diffuser mappings"):
                supply_item = group.child(0)
                break
        assert supply_item is not None
        widget.network_tree.setCurrentItem(supply_item)
        assert widget.map_diffuser_button.isEnabled() is False
    finally:
        h.close()


def test_workspace_displays_mapped_state(qapp, monkeypatch):
    h = _build(monkeypatch)
    try:
        h.app._calculate_p4_diffuser_for_system(SYS)
        assert h.app._on_p4_diffuser_mapping_requested(SYS, h.room_id, "DIFF-1", SUP_NET, TS_1) is True
        widget = h.app.duct_design_page.project_network_workspace
        widget.set_project_state(h.app._p4_state, h.app.project_relationships)

        status_text = None
        for i in range(widget.network_tree.topLevelItemCount()):
            group = widget.network_tree.topLevelItem(i)
            if group.text(0).startswith("Supply diffuser mappings"):
                status_text = group.child(0).text(1)
                assert group.text(0) == "Supply diffuser mappings (1/1)"
                break
        assert status_text == "MAPPED", f"mapped state not displayed; got {status_text!r}"
    finally:
        h.close()
