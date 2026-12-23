"""Stage 13 tests: explicit supply-diffuser placement -> canonical P4 terminal mapping.

These tests exercise the backend mapping service that backs the production P4
workspace control. They assert that the canonical ``ROOM_TERMINAL`` /
``TERMINAL_NETWORK`` relationships are the only persisted identity, that every
invalid request fails closed, and that a stale mapping cannot survive a moved or
deleted diffuser placement.
"""
from __future__ import annotations

import pytest

from duct_design.network import (
    DuctNetwork,
    DuctNetworkSegment,
    DuctNode,
    DuctTerminal,
    NetworkType,
    NodeType,
)
from integration.dependency_invalidation import default_dependency_graph
from integration.diffuser_terminal_mapping import (
    DiffuserTerminalMappingError,
    map_supply_placement_to_terminal,
    placement_mapping_states,
    placements_from_p4_state,
    placements_from_room_data,
    reconcile_placement_mappings,
)
from integration.equipment_cart_integration import ProjectEquipmentContext
from integration.project_relationships import (
    AirTerminalKind,
    ProjectRelationshipRegistry,
    RelationshipType,
)
from integration.project_room_service import ProjectRoomService


ROOM = "ROOM-1"
SYSTEM = "SYS-1"


def _supply_network(*, flow: float = 400.0) -> DuctNetwork:
    return DuctNetwork(
        "SUP-NET-1",
        NetworkType.SUPPLY,
        (
            DuctNode("SRC", NodeType.SOURCE),
            DuctNode("J1", NodeType.JUNCTION),
            DuctNode("NA", NodeType.TERMINAL),
            DuctNode("NB", NodeType.TERMINAL),
        ),
        (
            DuctNetworkSegment("MAIN", "SRC", "J1", 20.0),
            DuctNetworkSegment("BR-A", "J1", "NA", 15.0),
            DuctNetworkSegment("BR-B", "J1", "NB", 18.0),
        ),
        (
            DuctTerminal("TERM-A", "NA", flow, ROOM),
            DuctTerminal("TERM-B", "NB", flow, ROOM),
        ),
        "SRC",
        source_airflow_cfm=flow * 2,
    )


def _return_network(*, flow: float = 320.0) -> DuctNetwork:
    return DuctNetwork(
        "RET-NET-1",
        NetworkType.RETURN,
        (
            DuctNode("RGA", NodeType.TERMINAL),
            DuctNode("RJ", NodeType.JUNCTION),
            DuctNode("AHU-RET", NodeType.END),
        ),
        (
            DuctNetworkSegment("RET-BR-A", "RGA", "RJ", 12.0),
            DuctNetworkSegment("RET-MAIN", "RJ", "AHU-RET", 20.0),
        ),
        (DuctTerminal("TERM-RET-A", "RGA", flow, ROOM),),
        "AHU-RET",
        sink_node_id="AHU-RET",
    )


def _ctx() -> ProjectEquipmentContext:
    return ProjectEquipmentContext(
        cart={},
        confirmed_selections={},
        project_components={"outdoor_units": []},
        project_relationships=ProjectRelationshipRegistry.empty(project_key="PROJ-1"),
        project_room_service=ProjectRoomService(),
        unified_dependencies=default_dependency_graph(),
        project_key="PROJ-1",
    )


def _map(ctx, placement_id: str, terminal_id: str, network=None):
    return map_supply_placement_to_terminal(
        ctx,
        system_id=SYSTEM,
        project_room_id=ROOM,
        placement_id=placement_id,
        network=network or _supply_network(),
        terminal_id=terminal_id,
    )


def test_placements_from_room_data_validates_stable_unique_ids():
    records = placements_from_room_data(
        SYSTEM, ROOM, [{"id": "P1", "tag": "D-1"}, {"id": "P2"}]
    )
    assert [record.placement_id for record in records] == ["P1", "P2"]
    assert records[0].label == "D-1 · ROOM-1"
    assert records[1].tag == ""

    with pytest.raises(DiffuserTerminalMappingError, match="no stable placement id"):
        placements_from_room_data(SYSTEM, ROOM, [{"tag": "missing"}])
    with pytest.raises(DiffuserTerminalMappingError, match="Duplicate supply diffuser placement id"):
        placements_from_room_data(SYSTEM, ROOM, [{"id": "P1"}, {"id": "P1"}])


def test_placements_from_p4_state_derives_per_room_identities():
    state = {
        "diffuser_results": {
            "ROOM-1": {"system_id": SYSTEM, "placement_ids": ["P1", "P2"]},
            "ROOM-2": {"system_id": "SYS-2", "placement_ids": ["P3"]},
        }
    }
    scoped = placements_from_p4_state(state, system_id=SYSTEM)
    assert {(r.project_room_id, r.placement_id) for r in scoped} == {
        ("ROOM-1", "P1"),
        ("ROOM-1", "P2"),
    }
    every = placements_from_p4_state(state, system_id="")
    assert len(every) == 3


def test_placement_mapping_states_transition_unmapped_to_mapped():
    ctx = _ctx()
    placements = placements_from_room_data(SYSTEM, ROOM, [{"id": "P1", "tag": "D-1"}])

    unmapped = placement_mapping_states(ctx.project_relationships, placements)
    assert unmapped[0].status == "UNMAPPED"
    assert unmapped[0].terminal_id is None

    _map(ctx, "P1", "TERM-A")
    mapped = placement_mapping_states(ctx.project_relationships, placements)
    assert mapped[0].status == "MAPPED"
    assert mapped[0].terminal_id == "TERM-A"
    assert mapped[0].network_id == "SUP-NET-1"


def test_map_supply_placement_creates_canonical_relationships_only():
    ctx = _ctx()
    registry = _map(ctx, "P1", "TERM-A")
    by_type = {}
    for rel in registry.relationships:
        by_type.setdefault(rel.relationship_type, []).append(rel)

    room_terminal = by_type[RelationshipType.ROOM_TERMINAL][0]
    assert room_terminal.air_terminal_kind is AirTerminalKind.DIFFUSER
    assert room_terminal.air_terminal_id == "P1"
    assert room_terminal.room_id == ROOM
    assert room_terminal.terminal_id == "TERM-A"
    assert by_type[RelationshipType.TERMINAL_NETWORK][0].network_id == "SUP-NET-1"
    assert by_type[RelationshipType.ROOM_NETWORK][0].room_id == ROOM


def test_map_supply_placement_rejects_non_supply_network():
    ctx = _ctx()
    with pytest.raises(DiffuserTerminalMappingError, match="SUPPLY network"):
        _map(ctx, "P1", "TERM-RET-A", network=_return_network())
    assert not ctx.project_relationships.relationships


def test_map_supply_placement_rejects_room_mismatch():
    ctx = _ctx()
    with pytest.raises(DiffuserTerminalMappingError, match="belongs to room"):
        map_supply_placement_to_terminal(
            ctx,
            system_id=SYSTEM,
            project_room_id="ROOM-OTHER",
            placement_id="P1",
            network=_supply_network(),
            terminal_id="TERM-A",
        )
    assert not ctx.project_relationships.relationships


def test_map_supply_placement_rejects_occupied_terminal():
    ctx = _ctx()
    _map(ctx, "P1", "TERM-A")
    with pytest.raises(DiffuserTerminalMappingError, match="already mapped"):
        _map(ctx, "P2", "TERM-A")


def test_map_supply_placement_rejects_missing_terminal():
    ctx = _ctx()
    with pytest.raises(DiffuserTerminalMappingError, match="does not exist in network"):
        _map(ctx, "P1", "NO-SUCH-TERMINAL")
    assert not ctx.project_relationships.relationships


def test_reconcile_removes_mapping_for_deleted_placement():
    ctx = _ctx()
    _map(ctx, "P1", "TERM-A")
    p4_state = {"networks": {}, "diffuser_results": {}}

    summary = reconcile_placement_mappings(
        ctx,
        p4_state,
        current_placements_by_room={ROOM: ["P2"]},
    )
    assert summary["removed_relationship_ids"]
    remaining_types = {rel.relationship_type for rel in ctx.project_relationships.relationships}
    assert RelationshipType.ROOM_TERMINAL not in remaining_types
    assert RelationshipType.TERMINAL_NETWORK not in remaining_types


def test_reconcile_keeps_mapping_for_existing_placement():
    ctx = _ctx()
    _map(ctx, "P1", "TERM-A")
    p4_state = {"networks": {}, "diffuser_results": {}}

    summary = reconcile_placement_mappings(
        ctx,
        p4_state,
        current_placements_by_room={ROOM: ["P1"]},
    )
    assert summary["removed_relationship_ids"] == ()
    remaining_types = {rel.relationship_type for rel in ctx.project_relationships.relationships}
    assert RelationshipType.ROOM_TERMINAL in remaining_types
