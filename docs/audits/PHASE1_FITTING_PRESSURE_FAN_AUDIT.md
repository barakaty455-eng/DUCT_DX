# Phase 1 Fitting, Pressure, and Fan Audit

## Verified call path

`duct_design.orchestrator.EngineeringOrchestrator.calculate()` derives segment airflow from the duct network, replaces each fitting input with that segment's calculated airflow, and calls `calculate_fitting_losses()` once. It aggregates the returned losses by segment and adds them to the segment sizing loss fields before critical-path analysis. The critical-path analyzer receives that updated network result. When its result is complete, `pressure_path_from_critical_path()` builds the path consumed by `calculate_fan_pressure()`.

`duct_design.integration.verify_equipment_esp()` rejects incomplete critical paths and incomplete terminal pressure budgets as unverified. It also requires verified operating-point ESP evidence matching the available ESP value. A complete path over available ESP returns FAIL. `integration.project_cad_export_service.ProjectCadExportService.export()` requires complete/final routed engineering and a complete final pressure-budget assessment before writing DXF.

## Findings

| Severity | Finding and evidence | Status |
| --- | --- | --- |
| P1 | Fitting inputs are bound to a segment and receive the calculated segment airflow before loss calculation (`duct_design/orchestrator.py`, `EngineeringOrchestrator.calculate`). Losses are added once by segment before critical-path analysis. Existing regression coverage: `tests/test_fitting_pressure_integration.py`, `tests/test_critical_path_pressure.py`, `tests/test_fan_pressure_critical_paths.py`. | VERIFIED |
| P1 | Fan calculation consumes the completed critical path, includes typed equipment boundary contributions, and does not trust the legacy `boundaries_defined` Boolean (`duct_design/orchestrator.py`, `calculate`; `duct_design/fan/engine.py`, `calculate_fan_pressure`). `verify_equipment_esp` blocks incomplete path or terminal pressure budget. | VERIFIED by code and focused tests; not verified against a physical fan test or measured commissioning data. |
| P1 | Legacy aggregate segment ΣK without fitting-specific source/applicability evidence marks the fan result preliminary (`duct_design/orchestrator.py`, `calculate`). Fitting applicability and close-coupling uncertainty also prevent a complete modeled fan status. | VERIFIED by code and fitting/fan regressions. |
| P2 | Fitting data records expose coefficient source and fitting identity in typed fitting inputs/results (`duct_design/fitting/models.py`, `FittingInput`; `duct_design/fitting/engine.py`, `calculate_fitting_losses`). The repository tests exercise provenance and applicability contracts; this audit has not independently reconciled every coefficient against its original handbook page or supplier geometry. | PARTIALLY VERIFIED |
| P1 | A single Al-Andalosia-selected project saves/reopens and completes P6 routing/sizing, but does not yet pass fan acceptance or export/reopen a DXF. RT08 exercises the actual export service and observes the expected final pressure/fan gate. | PARTIALLY VERIFIED |

## Pressure provenance and limits

The pressure calculation uses per-segment design outputs and traceable fitting result IDs. Critical-path pressure includes fitting-augmented segment sizing results and the terminal pressure budget when supplied. ESP validation fails closed when the pressure budget is incomplete or verified equipment evidence is absent. A remaining limitation is independent verification of all fitting coefficient source documents and geometry applicability across the full catalog.

## Regression evidence

- `python -m pytest -q tests/test_fan_pressure_critical_paths.py tests/test_fan_boundary_inventory.py tests/test_critical_path_pressure.py tests/test_fitting_dynamic_losses.py` — covered in the full suite; the exact combined count is not isolated in this run.
- `python -m pytest -q tests/test_runtime_integration_workflow.py tests/test_project_persistence_migrations.py tests/test_project_cad_routing_export.py tests/test_project_spatial_routing_adapter.py tests/test_p6_spatial_ui_integration.py tests/test_fan_pressure_critical_paths.py tests/test_fan_boundary_inventory.py tests/test_critical_path_pressure.py` — previously 140 passed.

