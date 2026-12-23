# Final Engineering Integration Audit — 2026-12-23

## Repository state

- Working branch: `fix/review-findings-and-tabs-ui`.
- Local and remote review branch matched at `9649322f706e8a0fc57cef0806179abb8a37cad6` before this audit's pressure changes.
- `origin/main`: `5840490ecf7340960500cbe178f961b4e261b4fd`.
- `G13.csv` remains untracked and byte-for-byte equal to the preexisting saved copy under `/tmp/DUCT_DX_review/`.
- No catalog/manufacturer source data or screenshots were changed by this audit.

## CAD revision manifest — BLOCKED / NOT MERGE READY

The service API supports `CadRoomSynchronization.revision_source_room_ids` and `revision_complete`; `synchronize_cad_rooms()` only marks absent rooms stale when the complete flag is true. This correctly prevents a partial API request from implying deletion.

The production application does not connect that capability to its UI workflow:

- `CADWorkspaceDialog.accept_workspace()` creates a result containing `accepted_candidates` from selected table rows only. `CadViewerAdapter.candidates()` likewise iterates selected rows.
- `MainWindow._synchronize_cad_workspace()` can call `synchronize_cad_rooms()`, but repository-wide search finds no production caller; only its definition and direct tests exist.
- The visible `Open CAD Room Studio` button launches `open_cad_room_studio_for_current_system()`. That workflow captures one selected room, updates its canonical project room, and does not call the revision synchronizer.
- `CADViewer_Enhanced_Final.core.Room.uid` is generated with `uuid.uuid4()` at room construction. It is not a stable source identity across imports.
- The legacy synchronization method asks for a source ID only for selected candidates. It has no authoritative inventory or user confirmation for the full drawing.
- The Studio save path creates a new random CAD session ID. Reimport/session continuity is therefore not established by the active path.

The existing direct service tests prove manifest semantics only. They do not prove that the real UI supplies a complete room inventory, stable source IDs, or explicit completion confirmation. The application must add an explicit full-inventory review and stable per-room source-ID mapping before deletion detection can be enabled. No inventory was inferred from the selected subset.

## P4 and Legacy diffuser eligibility — BLOCKED / NOT CONSISTENT

- `_calculate_p4_diffuser_for_system()` routes P4 allocation inputs through `run_room_diffuser_selection()` and `DiffuserSelectionService`; the latter calls request-specific operating-point eligibility.
- `_calculate_current_diffuser_sync()` remains the fallback/Legacy path and calls `diffuser_calculator.rank_options()` and `select_layout_for_geometry()` over the static `DiffuserModel` catalog.
- These paths do not share one eligibility result or common authorization/verification provenance object. No equivalent-input parameterized test comparing both decision paths was found or added.
- The exact Al-Andalosia owner authorization scope and original manufacturer metadata were not changed in this audit.

Unifying these paths requires an adapter for the Legacy static catalog that preserves product fields and source provenance. This audit did not introduce an incomplete adapter or claim policy consistency.

## Pressure boundary safety — IMPLEMENTED AND TESTED

`diffuser_calculator.performance()` now returns `in_range=False` with pressure, throw, and NC metrics set to `None` outside the published velocity range. It retains the actual velocity and an explanatory warning. Exact minimum/maximum endpoints and in-range interpolation remain unchanged. `calculate_performance()` raises on invalid results; `rank_options()` excludes out-of-range candidates; `evaluate_layout()` skips invalid catalog models and fails when no valid candidate remains; placement consumers require in-range performance before using throw values.

`return_diffuser_performance()` and `select_return_diffusers()` remain blocked at their existing unverified manufacturer AK/CFM basis gates. They do not reach `_interp()` or return endpoint-clamped engineering results.

Regression coverage includes exact endpoints, below/above range, absent metrics for invalid results, automatic ranking exclusion, and rejection of an out-of-range fixed layout. The geometry-only characteristic-length test now uses 200 CFM per SCD terminal, inside the model's published maximum; its prior 250 CFM point exceeded that limit and depended on endpoint clamping.

## End-to-end engineering integration — PARTIALLY VERIFIED

The complete CAD → room engineering → airflow → diffuser → duct network → pressure → validation → persistence/report/export chain has not been demonstrated as one production workflow. Existing module tests cover parts of P4 allocation, CAD synchronization, pressure, and export independently. The active CAD workflow and shared eligibility gaps above prevent a claim of integrated completion.

## Validation

- Focused diffuser/P4 suite: `PYTHONPATH=tests python -m pytest -q tests/test_diffuser*.py tests/test_room_designer_engineering.py tests/test_p4*.py` — 241 passed.
- Python 3.11.9 full suite: `QT_QPA_PLATFORM=offscreen PYENV_VERSION=3.11.9 python -m pytest -q -rs` — 2246 passed, 5 skipped, 0 failed, one existing `fitz` FutureWarning; pytest 145.59s (runner elapsed 150.56s), exit 0. Full log: `/tmp/DUCT_DX_review/final-final-py311.log`.
- Python 3.12.8 full suite: `QT_QPA_PLATFORM=offscreen PYENV_VERSION=3.12.8 python -m pytest -q -rs` — 2246 passed, 5 skipped, 0 failed, one existing `fitz` FutureWarning; pytest 144.00s (runner elapsed 149.18s), exit 0. Full log: `/tmp/DUCT_DX_review/final-final-py312.log`.
- A run before the last test adjustment crashed while a DXF parser `QThread` was still unwinding. `test_dxf_changed_after_import_cannot_be_accepted` exits its loop on the result callback, which precedes `QThread.finished` cleanup. The test now joins the worker and delivers cleanup before dialog teardown; the focused test passed three consecutive Python 3.11 runs, followed by the two clean full suites above.
- Five skips in both full runs are the existing unavailable reference-script tests in `tests/test_symbols.py`.
- `ruff check .`: passed.
- Source-only `compileall` excluding virtual environments, build outputs, books, installed packages, and caches: passed.
- `git diff --check`: passed.

## Merge decision

Do not merge. The CAD revision manifest is not integrated into a production UI path, and P4/Legacy eligibility decisions are not unified. Both are engineering integration blockers despite the passing test suites.
