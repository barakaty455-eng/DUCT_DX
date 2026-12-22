# Engineering Completion Status

Status: ACTIVE. Do not describe the application as engineering-complete. Multiple workflow segments remain only separately verified.

## Repository checkpoint

- Branch: `audit/phase1-engineering-integration`
- HEAD: `209905904b9b6d66959a446e1a013fcf74dc6959`
- Preserve all existing tracked and untracked changes; no commit, push, merge, or PR has been made.

## Completed in this execution

- Restored separate manufacturer-verification and per-record automatic-selection gates. Project-owner catalog authorization only supersedes the family release gate. The default Al-Andalosia dataset has 630 pending operating points, zero explicitly verified + per-record approved points, and is therefore enabled but currently yields no production selection.
- Updated RT08 to use deliberately verified test-only diffuser records for persistence and downstream integration mechanics. Its P4 result survives a separate-process reopen; P6 routing and sizing complete. CAD export correctly blocks at final pressure/fan acceptance because the test fixture lacks typed per-fitting K/geometry/source evidence, return-terminal pressure provenance, and confirmed indoor-unit ESP provenance. No DXF is written.
- Added request-aware candidate score behavior so unrequested NC and neck metrics cannot affect ranking; deterministic identity tie-break added.
- Added structured diagnostic decisions with affected fields/operation, severity, warning/block decision, and source provenance. Unknown diagnostics remain fail-closed.
- Interpolation now rejects mixed pressure/airflow bases and preserves both endpoint IDs, brackets, interpolation fraction, diagnostics, provenance and fingerprint inputs.
- The catalog compatibility prefilter now respects the exact revision approval scope and blocks mapped airflow/pressure diagnostics.
- Added runtime integration, stale-result/persistence, fitting/pressure/fan audits, and prioritized gap register.

## Validation

- Focused selection/pressure/dataset regression: 99 passed; Ruff and diff checks passed.
- Focused P6/CAD/process-restart command: `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_project_cad_export_service.py tests/test_project_cad_routing_export.py tests/test_p4_process_restart_rt08.py` — 30 passed in 21.16s.
- Python 3.11.9 final retry: `QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 PYENV_VERSION=3.11.9 python -X faulthandler -m pytest -q -rs` — 2,184 passed, 5 skipped, 0 failed, exit 0; pytest 167.63s; `/tmp/ductdx_py311_retry.log`; elapsed `/tmp/ductdx_py311_retry.time`. A prior run of the same test tree printed 2,184 passed but then exited 139 after summary; retry with faulthandler completed cleanly. No faulthandler error was emitted.
- Python 3.12.8: `QT_QPA_PLATFORM=offscreen python -m pytest -q -rs` — 2,184 passed, 5 skipped, 0 failed, exit 0; pytest 177.86s; `/tmp/ductdx_py312_verified.log`; elapsed `/tmp/ductdx_py312_verified.time`.

## Verified versus remaining

- Verified: catalog authorization scope and identity gate; pending manufacturer-verification and per-record approval gates remain active; diagnostic request applicability; production Al-Andalosia P4 adapter refuses current pending records; test-fixture P4 result save/reopen; stale report blocking; RT08 P6 routing/sizing from reopened test-fixture state; final pressure/fan export gate blocks with explicit evidence requirements; separate P6/routing/fan/CAD export boundary tests.
- Partially verified: fitting coefficient provenance/applicability audit; fan pressure acceptance under repository fixtures.
- Unverified: manufacturer-verified/individually approved Al-Andalosia operating points; their P4 persistence/reopen; accepted final fan pressure state and DXF write/reopen for a real approved-catalog project; independent primary-source reconciliation of every fitting K/geometry pair. Current RT08 uses test-only verified diffuser records and fails closed at final export because typed per-fitting K/geometry/source evidence, terminal pressure provenance, and confirmed equipment ESP are absent.
- Current skips: five symbol tests require unavailable original scripts. The >24 candidate UI behavior now has a deterministic passing fixture.

## Exact next action

Next: obtain traceable project-specific fitting geometry/K sources, terminal loss provenance, and equipment ESP evidence; use them in the same save/reopen RT08 workflow to demonstrate accepted pressure/fan state and DXF write/readback. Separately reconcile every shipped fitting coefficient against its primary source.
