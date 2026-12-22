# Engineering Test Evidence

## Focused validation

- `python -m pytest -q tests/test_al_andalosia_2026_dataset.py tests/test_al_andalosia_2026_review_ui.py tests/test_phase4_diffuser_selection.py tests/test_diffuser_pressure_policy.py tests/test_p43_diffuser_return_duct_integration.py tests/test_ui_database_automated_design_integration.py` — 115 passed, 1 warning.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_phase4_diffuser_selection.py tests/test_p4_process_restart_rt08.py tests/test_p43_diffuser_return_duct_integration.py` — 59 passed in 18.36s (before the diagnostic-decision payload extension).
- `python -m pytest -q tests/test_phase4_diffuser_selection.py tests/test_diffuser_pressure_policy.py tests/test_p4_process_restart_rt08.py` — 57 passed in 17.87s after diagnostic-decision payload changes.
- `python -m ruff check diffuser_selection/service.py tests/test_phase4_diffuser_selection.py tests/runtime_p4_e2e_roundtrip.py` — passed.
- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_project_cad_export_service.py tests/test_project_cad_routing_export.py tests/test_p4_process_restart_rt08.py` — 30 passed in 21.16s after extending RT08 through same-project P6 routing/sizing and the fail-closed pressure/fan gate.

## Full suites

- Python 3.11.9: `QT_QPA_PLATFORM=offscreen PYTHONFAULTHANDLER=1 PYENV_VERSION=3.11.9 python -X faulthandler -m pytest -q -rs` — exit 0, 2,184 passed, 5 skipped, 1 warning, pytest 167.63s; `/tmp/ductdx_py311_retry.log`; external elapsed `/tmp/ductdx_py311_retry.time`. A previous run printed the same pytest summary but exited 139 after summary; this retry exited 0 without faulthandler output.
- Python 3.12.8: `QT_QPA_PLATFORM=offscreen python -m pytest -q -rs` — exit 0, 2,184 passed, 5 skipped, 1 warning, pytest 177.86s; `/tmp/ductdx_py312_verified.log`; external elapsed `/tmp/ductdx_py312_verified.time`.

The five remaining skips are symbol tests requiring unavailable original reference scripts. The >24 candidate case now uses a deterministic 25-model fixture and passes. The sole warning is a PyMuPDF `fitz` API deprecation.

## Integration evidence

- `QT_QPA_PLATFORM=offscreen python -m pytest -q tests/test_p4_process_restart_rt08.py` — 1 passed after changing the two-process fixture to the default production diffuser service. It persists selected diffuser results and verifies catalog/model/room identity and result fingerprints after reopening in another Python process, then verifies a stale report export is blocked.
- `python -m pytest -q tests/test_runtime_integration_workflow.py tests/test_project_persistence_migrations.py tests/test_project_cad_routing_export.py tests/test_project_spatial_routing_adapter.py tests/test_p6_spatial_ui_integration.py tests/test_fan_pressure_critical_paths.py tests/test_fan_boundary_inventory.py tests/test_critical_path_pressure.py` — previously 140 passed.
- `python -m pytest -q tests/test_p43_diffuser_return_duct_integration.py tests/test_phase4_diffuser_selection.py tests/test_project_persistence_migrations.py tests/test_cad_p4_application_integration.py` — previously 90 passed, including default catalog selection through the P4 room adapter.

The default Al-Andalosia registry is enabled, but actual selection is blocked because all 630 records are pending and none is explicitly approved at record level. A P4 adapter regression asserts this refusal. RT08 uses explicit test-only verified diffuser records to exercise P4 save/reopen and P6/CAD mechanics; routing and sizing complete, then export blocks because typed fitting K/geometry/source evidence, terminal pressure provenance, and confirmed indoor-unit ESP are absent. No DXF is written. This does not prove production Al-Andalosia persistence or successful final DXF export.
