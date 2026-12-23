"""Report serialization for an existing authoritative engineering result."""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from .orchestrator import EngineeringCalculationResult, to_primitive


ENGINEERING_SCOPE_NOTICE = (
    "PRELIMINARY ENGINEERING SCREENING ONLY — NOT A CONSTRUCTION-READY DESIGN OR "
    "SMACNA COMPLIANCE CERTIFICATION. Duct dimensions and losses depend on the "
    "entered network, airflow, geometry, fitting coefficients, and assumptions. "
    "This report does not establish duct gauge, reinforcement, leakage class, "
    "sealing, supports, insulation, acoustic compliance, or complete fan external "
    "static pressure. Filters, coils, dampers, louvers, equipment internals, and "
    "other system components are excluded unless explicitly represented with "
    "verified inputs. Fixed-flow balancing requirements are not damper settings "
    "or a nonlinear airflow-balancing solution. Engineer review against the "
    "project criteria and adopted standards is required before construction."
)


def project_network_balancing_table(entry: Mapping) -> tuple[tuple[str, ...], list[tuple]]:
    """Report stored fixed-flow requirements without recalculating or filling gaps."""
    snapshot = entry.get("result_snapshot")
    if not isinstance(snapshot, Mapping):
        raise ValueError("No project network result is available.")
    result = snapshot.get("network_result") or {}
    validation = result.get("validation") or {}
    if (
        snapshot.get("dependency_status") != "CURRENT"
        or not snapshot.get("input_fingerprint")
        or not snapshot.get("result_fingerprint")
        or result.get("calculation_status") not in {"COMPLETE", "COMPLETE_WITH_WARNINGS"}
        or validation.get("is_valid") is not True
    ):
        raise ValueError("Recalculate the current validated network before exporting.")
    balancing = snapshot.get("pressure_balancing") or {}
    headers = (
        "Network", "Terminal", "Path segments", "Current loss (in.w.g.)",
        "Additional loss (in.w.g.)", "Equalized loss (in.w.g.)", "Critical",
        "Balancing status", "Input fingerprint", "Result fingerprint",
    )
    rows = []
    for item in balancing.get("terminal_requirements") or ():
        rows.append((
            snapshot.get("network_id"), item.get("terminal_id"),
            ", ".join(item.get("segment_ids") or ()),
            item.get("current_path_loss_inwg"), item.get("required_additional_loss_inwg"),
            item.get("equalized_path_loss_inwg"), item.get("is_critical"),
            balancing.get("status") or "UNAVAILABLE",
            snapshot["input_fingerprint"], snapshot["result_fingerprint"],
        ))
    return headers, rows


def export_project_network_report(entry: Mapping, path: str | Path) -> Path:
    """Export stored network, fitting, critical-path and balancing evidence."""
    from exporters import export_table

    _, balancing_rows = project_network_balancing_table(entry)
    snapshot = entry["result_snapshot"]
    network = snapshot["network_result"]
    rows = [(
        "Network", network.get("network_id"), network.get("calculated_airflow_cfm"),
        None, None, None,
        f"{network.get('calculation_status')}; input={snapshot['input_fingerprint']}; "
        f"result={snapshot['result_fingerprint']}", None,
    )]
    for segment in network.get("segments") or ():
        sizing = segment.get("sizing_result") or {}
        rows.append((
            "Duct segment", segment.get("segment_id"), segment.get("calculated_airflow_cfm"),
            sizing.get("straight_friction_loss_inwg"), sizing.get("fitting_loss_inwg"),
            sizing.get("total_modeled_loss_inwg"), segment.get("validation_status"), None,
        ))
        if sizing.get("catalog_fitting"):
            rows.append((
                "Catalog fitting (included in segment)", segment.get("segment_id"),
                None, None, None, None,
                json.dumps(sizing["catalog_fitting"], ensure_ascii=False, sort_keys=True), None,
            ))
    for fitting in snapshot.get("fitting_results") or ():
        rows.append((
            "Typed fitting (included in segment)", fitting.get("fitting_id"), None,
            None, None, None, json.dumps(fitting, ensure_ascii=False, sort_keys=True), None,
        ))
    critical = snapshot.get("critical_path") or {}
    if critical:
        rows.append((
            "Critical path", critical.get("critical_terminal_id"), None, None, None,
            critical.get("critical_path_pressure_loss_inwg"), critical.get("status"), None,
        ))
    for row in balancing_rows:
        rows.append(("Balancing requirement", row[1], None, None, None, row[4],
                     f"{row[7]}; current={row[3]}; equalized={row[5]}; "
                     f"critical={row[6]}; path={row[2]}", None))
    fan = snapshot.get("fan_result") or {}
    if fan:
        rows.append(("Fan pressure", fan.get("fan_id"), fan.get("design_airflow_cfm"),
                     None, None, fan.get("fan_total_pressure_inwg"), fan.get("status"), None))
    destination = Path(path)
    extension = destination.suffix.lower().lstrip(".")
    if extension not in {"csv", "xlsx", "pdf", "html", "json", "md"}:
        raise ValueError("Choose CSV, XLSX, PDF, HTML, JSON, or Markdown.")
    export_table(
        str(destination), extension, HEADERS, rows,
        "Stored fixed-design-flow balancing requirements. These are not damper "
        "settings or a field-balancing solution. " + ENGINEERING_SCOPE_NOTICE,
        title="Duct DX Project Network Report",
    )
    return destination


HEADERS = (
    "Record", "ID", "Airflow (CFM)", "Straight loss (in.w.g.)",
    "Fitting loss (in.w.g.)", "Total loss (in.w.g.)", "Status",
    "Standard uncertainty (in.w.g.)",
)
def engineering_report_table(result: EngineeringCalculationResult) -> tuple[tuple[str, ...], list[tuple[object, ...]], str]:
    """Build a report table from stored result fields only; no engine is called."""
    segment_by_id = {item.segment_id: item for item in result.network.segments}
    rows: list[tuple[object, ...]] = [(
        "Network", result.network_result.network_id,
        result.network_result.calculated_airflow_cfm, None, None, None,
        result.network_result.calculation_status.value, None,
    )]
    for item in result.network_result.segments:
        sizing = item.sizing_result
        segment_status = item.validation_status.value
        source_segment = segment_by_id.get(item.segment_id)
        if source_segment is not None and source_segment.fitting_k is not None and source_segment.fitting_k > 0:
            segment_status += " / LEGACY ΣK UNVERIFIED"
        if sizing and sizing.catalog_fitting:
            segment_status += " / PROVISIONAL CATALOG"
        rows.append((
            "Duct segment", item.segment_id, item.calculated_airflow_cfm,
            sizing.straight_friction_loss_inwg if sizing else None,
            sizing.fitting_loss_inwg if sizing else None,
            sizing.total_modeled_loss_inwg if sizing else None,
            segment_status, None,
        ))
        if sizing and sizing.catalog_fitting:
            rows.append((
                "Catalog fitting (included in segment)", item.segment_id, None,
                None, sizing.fitting_loss_inwg, None,
                json.dumps(to_primitive(sizing.catalog_fitting), sort_keys=True), None,
            ))
    for item in result.fitting_results:
        details = [
            item.status.value,
            f"applicability={item.applicability_status.value}",
            f"close-coupling={item.close_coupling_status.value}",
            f"uncertainty={item.uncertainty_status.value}",
            *item.applicability_reasons,
            *item.close_coupling_reasons,
            *item.uncertainty_reasons,
        ]
        # The segment row owns the numeric aggregate. Keep fitting rows as
        # traceability-only details to prevent double-counting in report totals.
        details.extend((
            f"K={item.k:.9g}",
            f"reference_velocity_basis={item.reference_velocity.value}",
            f"reference_velocity_fpm={item.reference_velocity_fpm:.9g}",
            f"dynamic_pressure_inwg={item.dynamic_pressure_inwg:.9g}",
            f"pressure_loss_pa={item.pressure_loss_pa:.9g}",
            f"pressure_loss_included_in_segment_inwg={item.pressure_loss_inwg:.9g}",
            f"source={item.coefficient_source.value}",
            f"source_document={item.source_document or 'not recorded'}",
            f"source_page={item.source_page or 'not recorded'}",
            f"coefficient_definition={item.coefficient_definition or 'not recorded'}",
            f"source_version={item.source_version or 'not recorded'}",
            f"source_database_sha256={item.source_database_sha256 or 'not recorded'}",
            f"evaluation_unit_system={item.evaluation_unit_system or 'not recorded'}",
            f"evaluation_inputs={dict(item.evaluation_inputs)}",
            f"evaluation_input_units={dict(item.evaluation_input_units)}",
            f"evaluation_outputs={dict(item.evaluation_outputs)}",
            f"evaluation_output_units={dict(item.evaluation_output_units)}",
            f"evaluation_equations={dict(item.evaluation_equations)}",
        ))
        rows.append(("Typed fitting", item.fitting_id, None, None,
                     None, None, "; ".join(details),
                     item.pressure_loss_standard_uncertainty_inwg))
    if result.critical_path is not None:
        path_status = result.critical_path.status.value
        legacy_k_segments = tuple(
            segment.segment_id
            for segment in result.network.segments
            if segment.fitting_k is not None and segment.fitting_k > 0
        )
        if legacy_k_segments:
            path_status += " / LEGACY ΣK UNVERIFIED"
        rows.append(("Critical path", result.critical_path.critical_terminal_id or "—", None,
                     None, None, result.critical_path.critical_path_pressure_loss_inwg,
                     path_status, None))
    if result.pressure_balancing is not None:
        balancing = result.pressure_balancing
        if balancing.terminal_requirements:
            for requirement in balancing.terminal_requirements:
                rows.append((
                    "Balancing requirement", requirement.terminal_id, None, None, None,
                    requirement.required_additional_loss_inwg,
                    "CRITICAL" if requirement.is_critical else balancing.status.value,
                    None,
                ))
                rows.append((
                    "Equalized path", requirement.terminal_id, None, None, None,
                    requirement.equalized_path_loss_inwg, balancing.status.value,
                    None,
                ))
        else:
            rows.append((
                "Pressure balancing", balancing.network_id, None, None, None,
                balancing.critical_path_pressure_loss_inwg, balancing.status.value,
                None,
            ))
    if result.fan_result is not None:
        rows.append(("Fan pressure", result.fan_result.fan_id,
                     result.fan_result.design_airflow_cfm, None, None,
                     result.fan_result.fan_total_pressure_inwg,
                     result.fan_result.status.value, None))
    summary = (
        f"Input fingerprint ({result.input_fingerprint_schema}): {result.input_fingerprint}. "
        f"Result fingerprint ({result.result_fingerprint_schema}): {result.result_fingerprint}. "
        "Values are copied from the authoritative engineering result model; this report does not recalculate."
        " Uncertainty is reported only when explicit independent input uncertainties were supplied. "
        "Legacy aggregate ΣK values are not fitting-specific verified coefficients. "
        "Typed fitting detail rows are informational only; their losses are already "
        "included in the corresponding duct-segment totals and must not be summed again. "
        + ENGINEERING_SCOPE_NOTICE
    )
    return HEADERS, rows, summary


def export_engineering_report(result: EngineeringCalculationResult, path: str | Path) -> Path:
    """Export the same result model to PDF, XLSX, Markdown, or JSON."""
    if getattr(result, "dependency_status", "CURRENT") != "CURRENT":
        reason = getattr(result, "dependency_reason", None) or "upstream inputs changed; recalculate before exporting."
        raise ValueError(
            f"Cannot export {result.dependency_status} engineering result: {reason}"
        )
    destination = Path(path)
    extension = destination.suffix.lower().lstrip(".")
    if extension == "json":
        payload = {
            "title": "HVAC DUCT DX Engineering Report",
            "input_fingerprint_schema": result.input_fingerprint_schema,
            "input_fingerprint": result.input_fingerprint,
            "result_fingerprint_schema": result.result_fingerprint_schema,
            "result_fingerprint": result.result_fingerprint,
            "summary": (
                "Authoritative result model; no recalculation. "
                + ENGINEERING_SCOPE_NOTICE
            ),
            "engineering_result": to_primitive(result),
        }
        destination.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
        return destination
    if extension not in {"pdf", "xlsx", "md", "csv", "html"}:
        raise ValueError("Engineering report format must be .pdf, .xlsx, .md, .csv, .html, or .json.")
    from exporters import export_table

    headers, rows, summary = engineering_report_table(result)
    export_table(str(destination), extension, headers, rows, summary)
    return destination
