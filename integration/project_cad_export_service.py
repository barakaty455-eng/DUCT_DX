"""Application service coordinating project snapshot, readiness, geometry and DXF."""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from integration.project_cad_dxf import ProjectCadDxfWriteResult, write_project_cad_dxf
from integration.project_cad_export import (
    ExportValidationSeverity,
    ProjectCadExportRequest,
)
from integration.project_cad_export_workflow import (
    ProjectCadExportWorkflowResult,
    build_project_cad_export_workflow,
)
from integration.project_cad_geometry import ProjectCadGeometry, generate_project_cad_geometry
from integration.project_relationships import ProjectRelationshipRegistry
from integration.project_room_service import ProjectRoomService


class ProjectCadExportBlockedError(RuntimeError):
    """Raised when validation/readiness does not permit any DXF output."""

    def __init__(self, workflow: ProjectCadExportWorkflowResult):
        self.workflow = workflow
        messages = "; ".join(
            finding.message
            for finding in workflow.readiness.findings
            if finding.severity is ExportValidationSeverity.ERROR
        )
        super().__init__(
            messages or "No supported verified geometry is ready for DXF export."
        )


class ProjectCadEngineeringBlockedError(RuntimeError):
    """Raised when routing, sizing, or final pressure acceptance is incomplete."""

    def __init__(
        self,
        routed_result: object,
        *,
        workflow: ProjectCadExportWorkflowResult | None = None,
        context_diagnostics: Sequence[str] = (),
    ):
        self.routed_result = routed_result
        self.workflow = workflow
        self.context_diagnostics = tuple(context_diagnostics)
        diagnostics = tuple(getattr(routed_result, "diagnostics", ()))
        assessment_notes = tuple(
            diagnostic
            for _network_id, assessment in getattr(routed_result, "assessments", ())
            for diagnostic in getattr(assessment, "diagnostics", ())
        )
        details = tuple(dict.fromkeys((*diagnostics, *assessment_notes)))
        if workflow is not None:
            details += self.context_diagnostics
            if workflow.engineering_context_error:
                details += (workflow.engineering_context_error,)
            elif workflow.engineering_context is None:
                details += (
                    "Canonical P4 engineering context is unavailable; final pressure recalculation cannot be traced.",
                )
            else:
                for item in workflow.engineering_context.network_inputs:
                    if not item.calculation_inputs_current:
                        details += item.diagnostics or (
                            f"Saved P4 engineering inputs for {item.network_id!r} are stale or incomplete.",
                        )
        status = (
            "canonical P4 engineering context is unavailable"
            if workflow is not None and (
                workflow.engineering_context_error or self.context_diagnostics
            )
            else "routing/sizing did not converge"
            if not getattr(routed_result, "is_complete", False)
            else "final pressure/fan acceptance is incomplete"
        )
        super().__init__(
            f"Unified CAD engineering export blocked: {status}. "
            + ("; ".join(details) if details else "No validated final engineering result is available.")
        )
@dataclass(frozen=True)
class ProjectCadExportExecutionResult:
    """Completed local export result with readiness and source traceability."""

    workflow: ProjectCadExportWorkflowResult
    geometry: ProjectCadGeometry
    dxf: ProjectCadDxfWriteResult
    routed_engineering: object
    routed_cad_package: object

    def __post_init__(self) -> None:
        if not isinstance(self.workflow, ProjectCadExportWorkflowResult):
            raise TypeError("workflow must be a ProjectCadExportWorkflowResult.")
        if not isinstance(self.geometry, ProjectCadGeometry):
            raise TypeError("geometry must be a ProjectCadGeometry.")
        if not isinstance(self.dxf, ProjectCadDxfWriteResult):
            raise TypeError("dxf must be a ProjectCadDxfWriteResult.")
        from duct_design.routing.workflow import ProjectRoutedEngineeringResult
        from duct_design.routing.cad_package import RoutedCadPackage
        if not isinstance(self.routed_engineering, ProjectRoutedEngineeringResult):
            raise TypeError("routed_engineering must be a ProjectRoutedEngineeringResult.")
        if not isinstance(self.routed_cad_package, RoutedCadPackage):
            raise TypeError("routed_cad_package must be a RoutedCadPackage.")
        expected_path = self.workflow.result.request.destination_path.expanduser().resolve()
        if self.dxf.path != expected_path:
            raise ValueError("DXF result path does not match the export request.")


class ProjectCadExportService:
    """Stateless Python service API for the desktop application's unified export."""

    def prepare(
        self,
        request: ProjectCadExportRequest,
        *,
        project_room_service: ProjectRoomService,
        project_relationships: ProjectRelationshipRegistry,
        confirmed_selections: Mapping[tuple[str, str], object] | None = None,
        cart: Mapping[str, Mapping[str, object]] | None = None,
        project_components: Mapping[str, object] | None = None,
        p4_state: Mapping[str, object] | None = None,
        unified_dependencies: Mapping[str, Mapping[str, object]] | None = None,
        project_name: str | None = None,
        schema_version: int | None = None,
        units: str = "meters",
        cad_drawings: Sequence[object] = (),
        verified_placements: Sequence[object] = (),
        cad_layer_categories: Mapping[str, Mapping[str, str]] | None = None,
        metadata: Mapping[str, object] | None = None,
        source_diagnostics: Sequence[str] = (),
    ) -> ProjectCadExportWorkflowResult:
        workflow = build_project_cad_export_workflow(
            request,
            project_room_service=project_room_service,
            project_relationships=project_relationships,
            confirmed_selections=confirmed_selections,
            cart=cart,
            project_components=project_components,
            p4_state=p4_state,
            unified_dependencies=unified_dependencies,
            project_name=project_name,
            schema_version=schema_version,
            units=units,
            cad_drawings=cad_drawings,
            verified_placements=verified_placements,
            cad_layer_categories=cad_layer_categories,
            metadata=metadata,
            source_diagnostics=source_diagnostics,
        )
        try:
            from integration.project_engineering_context import ProjectEngineeringContext
            engineering_context = ProjectEngineeringContext.from_p4_state(
                p4_state,
                project_key=request.project_key or project_room_service.project_key,
            )
        except (TypeError, ValueError, RuntimeError, KeyError) as exc:
            return replace(
                workflow,
                engineering_context_error=(
                    f"Canonical P4 engineering context could not be captured: {exc}"
                ),
            )
        return replace(workflow, engineering_context=engineering_context)

    def export(
        self,
        workflow: ProjectCadExportWorkflowResult,
    ) -> ProjectCadExportExecutionResult:
        if not isinstance(workflow, ProjectCadExportWorkflowResult):
            raise TypeError("workflow must be a ProjectCadExportWorkflowResult.")
        if not workflow.readiness.dxf_export_possible:
            raise ProjectCadExportBlockedError(workflow)
        if workflow.engineering_context_error:
            raise ProjectCadEngineeringBlockedError(
                None, workflow=workflow,
            )
        context_diagnostics = list(
            workflow.engineering_context.validate_network_snapshots(
                workflow.snapshot.networks
            )
        )
        for network in workflow.engineering_context.network_inputs:
            if not network.calculation_inputs_current:
                details = network.diagnostics or (
                    "Saved P4 dependency status, fingerprints, or calculation inputs are stale or incomplete.",
                )
                context_diagnostics.extend(
                    f"P4 network {network.network_id!r}: {detail}"
                    for detail in details
                )
        if context_diagnostics:
            raise ProjectCadEngineeringBlockedError(
                None,
                workflow=workflow,
                context_diagnostics=context_diagnostics,
            )
        from duct_design.routing.workflow import route_and_size_project
        from duct_design.routing.cad_package import build_routed_cad_package
        from integration.project_cad_routing_export import merge_routed_duct_geometry

        design_options_by_network = {
            item.network_id: item.options
            for item in workflow.engineering_context.network_inputs
            if item.options is not None
        }
        routed = route_and_size_project(
            snapshot=workflow.snapshot,
            design_options=design_options_by_network,
        )
        if not routed.is_complete or not routed.is_final_design:
            raise ProjectCadEngineeringBlockedError(routed, workflow=workflow)
        dimension_overrides = {
            (network_id, segment_id): (width_in, height_in)
            for network_id, assessment in routed.assessments
            for segment_id, width_in, height_in in assessment.selected_dimensions_in
        }
        package = build_routed_cad_package(
            routed.routing,
            workflow.snapshot.networks,
            segment_dimension_overrides_in=dimension_overrides,
        )
        geometry = merge_routed_duct_geometry(
            generate_project_cad_geometry(workflow.snapshot),
            package.geometry,
        )
        dxf = write_project_cad_dxf(geometry, workflow.result.request)
        return ProjectCadExportExecutionResult(workflow, geometry, dxf, routed, package)


__all__ = [
    "ProjectCadExportBlockedError",
    "ProjectCadEngineeringBlockedError",
    "ProjectCadExportExecutionResult",
    "ProjectCadExportService",
]
