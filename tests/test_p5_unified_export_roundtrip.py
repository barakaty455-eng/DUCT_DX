from __future__ import annotations

import json


import pytest

from integration.project_cad_export import (
    ProjectCadExportRequest,
    VerifiedSpatialPlacement,
)
from integration.project_cad_export_service import ProjectCadExportService
from integration.project_relationships import (
    AirTerminalKind,
    ProjectRelationship,
    ProjectRelationshipRegistry,
    RelationshipSource,
    RelationshipStatus,
    RelationshipType,
)
from integration.project_room_service import ProjectRoomService, RoomCandidate
from room_engineering import RoomEngineering


def _xdata_payload(entity):
    entries = entity.get_xdata("HVAC_DUCT_DX")
    return json.loads("".join(
        entry.value for entry in entries[2:] if entry.code == 1000
    ))


def test_unrouted_fixture_is_blocked_from_engineering_dxf_export(tmp_path):
    project_key = "PROJECT-P5-ROUNDTRIP"
    rooms = ProjectRoomService()
    rooms.set_project_context(project_key)
    rooms.accept(
        "SYS-1",
        [RoomCandidate(
            "ROOM-CAD-1",
            "Office",
            ((0.0, 0.0), (8.0, 0.0), (8.0, 6.0), (0.0, 6.0)),
            interior_holes_m=(
                ((1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)),
            ),
            source_drawing="floorplan.dxf",
            source_identifiers={"source_room_id": "CAD-ROOM-7"},
        )],
    )
    room = rooms.list_all_rooms()[0]
    hap_room = RoomEngineering(
        room_id="HAP-ROOM-1",
        room_name="Office",
        system_id="SYS-1",
        validation_status="passed",
    )
    rooms.confirm_source_mapping(
        room.project_room_id,
        "hap",
        hap_room.room_id,
        source_name=hap_room.room_name,
        source_system_id="SYS-1",
        actor="Reviewer",
        reason="Mapped verified test source",
        engineering=hap_room.to_dict(),
    )
    rooms.approve(room.project_room_id, actor="Reviewer", reason="Approved test room")
    relationship = ProjectRelationship.create(
        RelationshipType.ROOM_TERMINAL,
        status=RelationshipStatus.RESOLVED,
        source=RelationshipSource.IMPORTED,
        room_id=room.project_room_id,
        system_id="SYS-1",
        terminal_id="TERM-1",
        air_terminal_id="AT-1",
        air_terminal_kind=AirTerminalKind.DIFFUSER,
        import_fingerprint="LAYOUT-FINGERPRINT",
        metadata={"placement_source": "persisted_room_layout"},
    )
    relationships = ProjectRelationshipRegistry.empty(
        project_key=project_key,
    ).with_relationship(relationship)
    service = ProjectCadExportService()
    request = ProjectCadExportRequest(
        tmp_path / "verified-project.dxf",
        project_key=project_key,
    )
    workflow = service.prepare(
        request,
        project_room_service=rooms,
        project_relationships=relationships,
        verified_placements=(VerifiedSpatialPlacement(
            entity_type="air_terminal",
            entity_id="AT-1",
            system_id="SYS-1",
            room_id=room.project_room_id,
            x_m=3.25,
            y_m=2.5,
            rotation_deg=45.0,
            source="persisted_room_layout",
        ),),
    )
    assert workflow.readiness.dxf_export_possible
    from integration.project_cad_export_service import ProjectCadEngineeringBlockedError
    with pytest.raises(ProjectCadEngineeringBlockedError, match="routing/sizing"):
        service.export(workflow)
    assert not request.destination_path.exists()
