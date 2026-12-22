# Phase 1 Stale Results and Persistence Audit

## Verified boundaries

- Selection inputs include room/equipment IDs, allocated airflow, request constraints, system/confirmed-selection identity, allocation revision, room geometry revision and metadata in the input fingerprint (`diffuser_selection/service.py`, `DiffuserSelectionService.select`; `integration/duct_network_integration.py`, `run_room_diffuser_selection`).
- P4 stores the room selection and network snapshots with input/result fingerprints and dependency status (`integration/p4_dependency_coordinator.py`, `record_p4_diffuser_result`, `record_p4_network_outcome`). Project persistence serializes P4 state and validates restored snapshots.
- The RT08 separate-process test uses test-only verified diffuser records because the production Al-Andalosia rows remain pending. On reopen it verifies test selection identity and fingerprint for both rooms, exercises P6/CAD final-gate blocking, then mutates equipment dependencies and verifies stale report export is blocked.
- Unified CAD export reconstructs the engineering context from saved P4 state, rejects stale/incomplete snapshots before routing, reruns routing and sizing, and requires final pressure acceptance before DXF write (`integration/project_cad_export_service.py`, `prepare`, `export`; `integration/project_engineering_context.py`, snapshot validation).

## Findings

| Severity | Finding | Evidence and reproduction | Engineering impact | Correction / regression | Status |
| --- | --- | --- | --- | --- | --- |
| P1 | Stale P4/network results are guarded by dependency status and fingerprints at the CAD export service boundary. | `tests/test_project_cad_export_service.py::test_service_captures_saved_p4_inputs_in_immutable_export_context` prepares current and stale P4 snapshots; stale export raises before routing. | A changed upstream room/equipment/design input cannot be silently represented by an old accepted route result through this service path. | Retain the fail-closed snapshot validation and stale-state test. | VERIFIED at export-service boundary |
| P1 | Pending Al-Andalosia records are rejected before P4 result recording. The separate RT08 persistence test uses explicit test-only verified records. | `tests/test_p43_diffuser_return_duct_integration.py::test_default_owner_authorized_catalog_does_not_bypass_pending_record_gates`; `tests/runtime_p4_e2e_roundtrip.py`. | The approved catalog revision does not supply a selectable product until manufacturer/record gates pass; the test fixture proves persistence mechanics only. | Obtain and review individually verified/approved product records before claiming Al-Andalosia selection persistence. | VERIFIED gate behavior; production Al-Andalosia P4 selection UNVERIFIED/unavailable |
| P1 | Same-project reopened test-fixture selection reaches P6 routing/sizing but not accepted final pressure/fan state or DXF write/readback. | RT08 passes saved test-only P4 state and explicit placement evidence to the actual CAD export service. Routing completes; final gate blocks for missing typed fitting K/geometry/source evidence, terminal pressure provenance, and confirmed indoor-unit ESP. No DXF is written. | A project drawing cannot be proven to represent an accepted complete pressure/fan design; production Al-Andalosia selection itself remains unavailable. | Supply record-level verified catalog entries and traceable project fitting, terminal and ESP evidence; rerun same-project RT08 through accepted export and DXF readback. | PARTIALLY VERIFIED |
| P2 | Persistence restores snapshots but does not itself prove that every serialized engineering field is independently recalculated after reopen. | Project migration/persistence tests validate state shape and fingerprints; export service performs recalculation from canonical context. | A reopened snapshot must not be treated as final engineering truth without export-stage recomputation and acceptance. | Keep export recalculation mandatory; add end-to-end reopened-DXF inspection. | PARTIALLY VERIFIED |

## Regression commands

- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_p4_process_restart_rt08.py` — 1 passed in the focused run. This proves two-process P4 save/reopen and stale report blocking.
- `python -m pytest -q tests/test_project_cad_export_service.py tests/test_project_persistence_migrations.py tests/test_p43_diffuser_return_duct_integration.py` — included in the full suites; these test separate persistence/export boundaries.

The focused CAD/routing/process-restart group passed 30 tests; the two full supported-Python runs pass. The same-project RT08 now proves P6 routing/sizing and a fail-closed final pressure/fan block. Successful accepted DXF roundtrip remains unverified because project-specific engineering evidence is absent.

