"""Deferred service integration tests for Unified Project CAD Export."""
from __future__ import annotations

import pytest

from integration.project_cad_export import ProjectCadExportRequest
from integration.project_cad_export_service import (
    ProjectCadExportBlockedError,
    ProjectCadEngineeringBlockedError,
    ProjectCadExportService,
)
from integration.project_relationships import ProjectRelationshipRegistry
from integration.project_room_service import ProjectRoomService, RoomCandidate


def _sources():
    room_service = ProjectRoomService()
    room_service.set_project_context("PROJECT-1")
    room_service.accept(
        "SYS-1",
        [RoomCandidate(
            "ROOM-CAD-1",
            "Office",
            ((0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)),
            interior_holes_m=(
                ((1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)),
            ),
        )],
    )
    relationships = ProjectRelationshipRegistry((), project_key="PROJECT-1")
    return room_service, relationships


def test_service_blocks_export_without_routed_engineering(tmp_path):
    from duct_design.routing import workflow as routing_workflow

    room_service, relationships = _sources()
    room_before = room_service.to_dict()
    relationships_before = relationships.to_dict()
    request = ProjectCadExportRequest(
        tmp_path / "unified.dxf",
        project_key="PROJECT-1",
    )
    service = ProjectCadExportService()

    workflow = service.prepare(
        request,
        project_room_service=room_service,
        project_relationships=relationships,
    )
    received_snapshots = []
    original_route = routing_workflow.route_and_size_project

    def trace_route(*, snapshot, **kwargs):
        received_snapshots.append(snapshot)
        return original_route(snapshot=snapshot, **kwargs)

    routing_workflow.route_and_size_project = trace_route
    assert workflow.readiness.dxf_export_possible
    assert workflow.readiness.full_spatial_coverage
    try:
        with pytest.raises(ProjectCadEngineeringBlockedError, match="routing/sizing"):
            service.export(workflow)
    finally:
        routing_workflow.route_and_size_project = original_route
    assert received_snapshots == [workflow.snapshot]
    assert not request.destination_path.exists()
    assert room_service.to_dict() == room_before
    assert relationships.to_dict() == relationships_before


def test_service_blocks_partial_export_when_p4_network_has_no_spatial_route(tmp_path):
    room_service, relationships = _sources()
    request = ProjectCadExportRequest(tmp_path / "partial.dxf", project_key="PROJECT-1")
    p4_state = {
        "networks": {
            "SUP-1": {
                "system_id": "SYS-1",
                "network": {
                    "network_id": "SUP-1",
                    "network_type": "SUPPLY",
                    "source_node_id": "N0",
                    "nodes": [{"node_id": "N0", "node_type": "SOURCE"}],
                    "segments": [
                        {
                            "segment_id": "S1",
                            "start_node_id": "N0",
                            "end_node_id": "N0",
                            "length_ft": 12.0,
                        },
                    ],
                    "terminals": [],
                },
                "result_snapshot": {},
            },
        },
    }

    service = ProjectCadExportService()
    workflow = service.prepare(
        request,
        project_room_service=room_service,
        project_relationships=relationships,
        p4_state=p4_state,
    )
    assert workflow.readiness.dxf_export_possible
    assert not workflow.readiness.full_spatial_coverage
    with pytest.raises(ProjectCadEngineeringBlockedError, match="routing/sizing"):
        service.export(workflow)
    assert not request.destination_path.exists()


def test_service_blocks_when_no_verified_geometry_is_available(tmp_path):
    room_service = ProjectRoomService()
    relationships = ProjectRelationshipRegistry((), project_key=None)
    service = ProjectCadExportService()
    workflow = service.prepare(
        ProjectCadExportRequest(tmp_path / "empty.dxf"),
        project_room_service=room_service,
        project_relationships=relationships,
    )

    with pytest.raises(ProjectCadExportBlockedError):
        service.export(workflow)

    assert not (tmp_path / "empty.dxf").exists()


def test_service_does_not_call_writer_when_routing_is_incomplete(monkeypatch, tmp_path):
    room_service, relationships = _sources()
    service = ProjectCadExportService()
    workflow = service.prepare(
        ProjectCadExportRequest(tmp_path / "failure.dxf", project_key="PROJECT-1"),
        project_room_service=room_service,
        project_relationships=relationships,
    )

    calls = []
    def fail_write(*_args, **_kwargs):
        calls.append(True)
        raise OSError("disk unavailable")

    monkeypatch.setattr(
        "integration.project_cad_export_service.write_project_cad_dxf",
        fail_write,
    )
    with pytest.raises(ProjectCadEngineeringBlockedError):
        service.export(workflow)
    assert calls == []
