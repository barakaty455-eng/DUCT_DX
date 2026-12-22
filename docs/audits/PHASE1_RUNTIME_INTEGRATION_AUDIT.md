# Phase 1 Runtime Integration Audit (current evidence)

## Verified runtime boundaries

- Catalog: `diffuser_selection.service._al_andalosia_2026_selection_records()` loads dataset and manifest, normalizes airflow/pressure units, retains manufacturer status and source coordinates, record identity, and engineering diagnostics.
- Registry: `default_diffuser_registry()` constructs `CatalogAuthorizationContext` from manifest and dataset envelope. `DiffuserSelectionService.select()` passes that trusted context into the production quality gate; record identity is checked before family-release override.
- Candidate/result: ranked result includes stable catalog/model/family and quantity. Candidate includes a structured eligibility payload with reasons, warnings, fields, basis, provenance, constraints, and authorization scope.
- Interpolation: both source points are run through the same request eligibility check. Mixed pressure/airflow bases reject the bracket. Interpolated result preserves both endpoint IDs, source provenance, diagnostic records, bracket and ratio; these inputs are included in the result fingerprint.
- Room/equipment→selection/P4: `integration.duct_network_integration.run_room_diffuser_selection()` validates normalized allocation against canonical `project_room_id`, equipment ID, allocation revision and confirmed system; passes a `DiffuserSelectionRequest` with room/system/indoor-unit/allocation identity to the selection service; rejects failed selection and placement-count mismatch; then records a P4 outcome.
- P6/export: `ProjectCadExportService.export()` validates export readiness, reconstructs canonical P4 engineering context, blocks stale/incomplete P4 inputs, maps saved design options by network ID, calls `route_and_size_project`, requires complete/final pressure-budget assessment, then merges routed duct geometry and writes DXF.
- Persistence: project document validation serializes diffuser selection snapshots and P4 state; restore validates layouts and marks invalid saved layout/selection stale instead of restoring it as current.

## Tests executed

The seven diagnostics currently present in the packaged operating-point data map as follows: Airflow → airflow operation; Pt → total-pressure operation; Throw → throw operation; Sound Power → sound-power operation; AK → effective-area operation. For a request that consumes the affected operation, the diagnostic blocks; otherwise it remains a structured warning. Unknown parameter names and malformed diagnostic records block conservatively. Diagnostic provenance uses diagnostic-level source coordinates when supplied and otherwise inherits the containing operating-point source PDF/hash/page/table/row. Current anomaly labels are `PUBLISHER_PRINTING_TYPO`, `POSSIBLE_SOURCE_LABEL_TYPO`, `POSSIBLE_ROW_TRANSPOSITION`, and `NON_NUMERIC_SOURCE_CELL`; labels are preserved as diagnostic codes and do not replace source values.

`python -m pytest -q tests/test_runtime_integration_workflow.py tests/test_p43_diffuser_return_duct_integration.py tests/test_project_persistence_migrations.py tests/test_cad_p4_application_integration.py` — 72 passed.

`python -m pytest -q tests/test_fan_pressure_critical_paths.py tests/test_fan_boundary_inventory.py tests/test_critical_path_pressure.py tests/test_p6_spatial_ui_integration.py tests/test_project_snapshot_spatial_routing.py tests/test_p62_return_automated_workflow.py` — 86 passed.

These are boundary/integration tests; they do not prove one real GUI-created project completes every stage through a reopened, exported DXF.

## Remaining unverified items

- GUI acceptance and P4 persisted result identity/provenance in one end-to-end project session.
- Save→new process→reopen→recalculate→DXF roundtrip with the approved catalog revision.
- Stale invalidation after each requested upstream mutation.
- Fan selection using a complete real routed system pressure inventory.
- CADViewer reopened-DXF entity/provenance validation for this exact full workflow.

## Additional runtime evidence

- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_p4_process_restart_rt08.py` — 1 passed. The test launches separate create and reopen Python subprocesses and asserts report/P4 evidence parity plus stale-export blocking.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_runtime_integration_workflow.py tests/test_project_persistence_migrations.py tests/test_project_cad_routing_export.py tests/test_project_spatial_routing_adapter.py tests/test_p6_spatial_ui_integration.py tests/test_fan_pressure_critical_paths.py tests/test_fan_boundary_inventory.py tests/test_critical_path_pressure.py` — 140 passed.

## Default production catalog through P4, persistence, and reopen

`test_default_owner_authorized_catalog_does_not_bypass_pending_record_gates` in `tests/test_p43_diffuser_return_duct_integration.py` invokes the real P4 room adapter with the default service and verifies that pending manufacturer verification and missing per-record approval reject selection. No P4 selection result is recorded from these current catalog rows.

The default owner-authorized Al-Andalosia registry is enabled, but the production selector rejects its current records because all 630 are pending and none has `automatic_selection_approved: true`. `test_default_owner_authorized_catalog_does_not_bypass_pending_record_gates` exercises the real P4 adapter and confirms that it fails before recording a selected diffuser. RT08 separately uses deliberately verified test-only records to exercise P4 persistence, reopen, P6 routing/sizing and the final pressure/fan export gate. It is not evidence that an Al-Andalosia production selection can be persisted. Its export is blocked for typed fitting K/geometry/source evidence, terminal pressure provenance, and confirmed indoor-unit ESP; no DXF is written.

Current full suites pass: Python 3.11.9 and Python 3.12.8 each report 2,184 passed, 5 skipped and 0 failed on the final runs. Exact commands and logs are listed in `ENGINEERING_COMPLETION_STATUS.md`.
