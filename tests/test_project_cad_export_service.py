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
    assert workflow.engineering_context is not None
    assert workflow.engineering_context.network_inputs == ()
    try:
        with pytest.raises(ProjectCadEngineeringBlockedError, match="routing/sizing"):
            service.export(workflow)
    finally:
        routing_workflow.route_and_size_project = original_route
    assert received_snapshots == [workflow.snapshot]
    assert not request.destination_path.exists()
    assert room_service.to_dict() == room_before
    assert relationships.to_dict() == relationships_before


def test_stale_report_sibling_does_not_mark_cad_engineering_snapshot_stale(tmp_path):
    from integration.dependency_invalidation import default_dependency_graph, mark_current

    room_service, relationships = _sources()
    graph = default_dependency_graph()
    for kind in graph:
        graph = mark_current(
            graph, kind, revision=1,
            input_value={"kind": kind, "input": 1},
            result_value={"kind": kind, "result": 1},
        )
    graph["report"]["status"] = "STALE"
    workflow = ProjectCadExportService().prepare(
        ProjectCadExportRequest(tmp_path / "report-sibling-stale.dxf", project_key="PROJECT-1"),
        project_room_service=room_service,
        project_relationships=relationships,
        unified_dependencies=graph,
    )
    assert workflow.snapshot.dependency_status == "CURRENT"




def test_service_captures_saved_p4_inputs_in_immutable_export_context(tmp_path, monkeypatch):
    from duct_design.engine import DuctDesignOptions
    from duct_design.orchestrator import FanBoundaryInput, to_primitive

    room_service, relationships = _sources()
    saved_options = DuctDesignOptions(max_velocity_fpm=725.0)
    p4_state = {
        "networks": {
            "SUP-1": {
                "system_id": "SYS-1",
                "network": {
                    "network_id": "SUP-1",
                    "network_type": "SUPPLY",
                    "source_node_id": "N0",
                    "nodes": [
                        {"node_id": "N0", "node_type": "SOURCE"},
                        {"node_id": "N1", "node_type": "TERMINAL"},
                    ],
                    "segments": [{
                        "segment_id": "S1", "start_node_id": "N0",
                        "end_node_id": "N1", "length_ft": 10.0,
                        "airflow_cfm": 500.0, "width_in": 12.0, "height_in": 8.0,
                    }],
                    "terminals": [],
                },
                "result_snapshot": {
                    "dependency_status": "CURRENT",
                    "input_fingerprint": "saved-p4-input",
                    "result_fingerprint": "saved-p4-result",
                    "provenance": {
                        "calculation_inputs": {
                            "options": to_primitive(saved_options),
                            "fittings": [],
                            "fan_boundary": to_primitive(FanBoundaryInput()),
                        },
                    },
                },
            },
        },
    }

    workflow = ProjectCadExportService().prepare(
        ProjectCadExportRequest(tmp_path / "context.dxf", project_key="PROJECT-1"),
        project_room_service=room_service,
        project_relationships=relationships,
        p4_state=p4_state,
    )

    saved = workflow.engineering_context.network("SUP-1")
    assert saved is not None
    assert saved.calculation_inputs_current
    assert saved.input_fingerprint == "saved-p4-input"
    assert saved.result_fingerprint == "saved-p4-result"
    assert saved.system_id == "SYS-1"
    assert saved.fittings == ()
    assert saved.options == saved_options

    captured_route_options = []

    class StopBeforeRouting(RuntimeError):
        pass

    def capture_options(**kwargs):
        captured_route_options.append(kwargs["design_options"])
        raise StopBeforeRouting("test stops before route execution")

    monkeypatch.setattr(
        "duct_design.routing.workflow.route_and_size_project", capture_options,
    )
    with pytest.raises(StopBeforeRouting):
        ProjectCadExportService().export(workflow)
    assert captured_route_options == [{"SUP-1": saved_options}]

    from copy import deepcopy

    stale_state = deepcopy(p4_state)
    stale_state["networks"]["SUP-1"]["result_snapshot"][
        "dependency_status"
    ] = "STALE"
    stale_workflow = ProjectCadExportService().prepare(
        ProjectCadExportRequest(tmp_path / "stale-context.dxf", project_key="PROJECT-1"),
        project_room_service=room_service,
        project_relationships=relationships,
        p4_state=stale_state,
    )
    route_calls = []
    monkeypatch.setattr(
        "duct_design.routing.workflow.route_and_size_project",
        lambda **_kwargs: route_calls.append(True),
    )
    with pytest.raises(ProjectCadEngineeringBlockedError, match="stale"):
        ProjectCadExportService().export(stale_workflow)
    assert route_calls == []


def test_service_blocks_partial_export_when_p4_network_has_no_spatial_route(tmp_path):
    from duct_design.engine import DuctDesignOptions
    from duct_design.orchestrator import FanBoundaryInput, to_primitive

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
                "result_snapshot": {
                    "dependency_status": "CURRENT",
                    "input_fingerprint": "input-current",
                    "result_fingerprint": "result-current",
                    "provenance": {
                        "calculation_inputs": {
                            "options": to_primitive(DuctDesignOptions()),
                            "fittings": [],
                            "fan_boundary": to_primitive(FanBoundaryInput()),
                        },
                    },
                },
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
