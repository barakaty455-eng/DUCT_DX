# DUCT_DX recovery checkpoint

## Integration in progress

- Starting branch: `integration/engineering-review-20261223`
- Starting HEAD: `0b2f6785a64332d6923a02130bfc0761d1fd3082`
- Initial local and remote main: `9dbe037cfb8d12411cd8786886d92a189b6ea94d`
- Verified copies and binary patches of the five modified files, index,
  refs and stash inventory are in `.git/ductdx-recovery/20261223T011748Z/`.
- Existing stash `0696204` and recovery refs remain untouched. `books/` is
  excluded locally and must never be staged.
- Integration commits: `87257d5`, `63f2b4f`, `2d4839a`, `fb59fe7`, `0b2f678`.
  The branch audit is in `docs/audits/DUCT_DX_BRANCH_INTEGRATION_AUDIT.md`.
- Uncommitted changes cover the approved Al-Andalosia source policy, tests
  and documentation. Original source values and historical verification
  records remain unchanged.
- Earlier baseline on original main had two deferred owner-policy failures.
  The latest owner decision resolves that policy. Full validation must run
  against the integrated tree before pushing.

## Next action

Fetch and confirm remote main has not changed, switch to main without
overwriting the preserved work, fast-forward from origin, and merge the
existing integration branch. Run focused and full tests, Ruff and diff checks
before committing and pushing. Verify the remote SHA after pushing.

## Integration validation

- Switched to main, ran `git pull --ff-only origin main`, and merged
  `integration/engineering-review-20261223` with `--no-ff --no-commit`.
  No conflicts. Remote main remained at the initial SHA.
- Focused diffuser suite under Python 3.12.8 passed 121 tests. An earlier
  focused run found a warning-text regression in
  `test_dynamic_catalog_can_be_added_and_disabled_without_engine_change`.
  The warning now distinguishes verified endpoints from pending catalog data.
- `QT_QPA_PLATFORM=offscreen PYENV_VERSION=VERSION python -m pytest -q -rs`
  passed under 3.11.9 and 3.12.8. Each reported 2199 passed, 5 skipped,
  1 warning, exit 0. Pytest durations were 131.14 s and 128.28 s.
  Logs are `/tmp/ductdx-main-3.11.9.log` and
  `/tmp/ductdx-main-3.12.8.log`. Five symbol tests require unavailable
  reference scripts. The warning is the PyMuPDF fitz deprecation.
- `ruff check .`, `git diff --check`, and
  `git diff --cached --check` passed.
- Original owner-policy failures were reproduced on original main. The
  approved policy now permits eligible records while preserving physical
  constraints and historical verification metadata.

Next action is to commit the validated merge and policy changes on main,
push normally, verify the remote SHA, then continue the original UI and
engineering tasks.

## Main integration pushed

- Commit `e4865b2bf766b0ce78e02ae696d2c91545f0cf7c` pushed successfully.
  Fetch confirmed local and remote main match. No force push.
- CAD Room Studio was checked with the real sample DXF at 1366×768.
  Screenshot inspected at `/tmp/ductdx-cad-studio-1366.png`.
- An isolated `tests/test_ui_fixes.py` run passed its assertions but exited
  134 on Qt shutdown with a running QThread. The full integration suites
  exited normally. This isolated teardown limitation remains to investigate.

## Room Designer toolbar task

- Replaced the overflowing toolbar with two visible rows, synchronized the
  active tool highlight after canvas mode changes, and escaped Qt ampersands.
- Clear now requires confirmation and retains the canonical room identity.
- Inspected the 1366×768 screenshot at
  `/tmp/ductdx-room-designer-1366.png`.
- Focused Room Designer, engineering and placement tests passed 28 tests.
  Ruff and diff checks passed.
- Next action is full-suite validation, then commit and push this task.

Room Designer validation passed on Python 3.11.9 and 3.12.8.
Both full runs reported 2201 passed, 5 skipped, 1 warning, exit 0.
Logs are `/tmp/ductdx-toolbar-VERSION.log`. The same five symbol
tests lack original reference scripts. Ruff and diff checks passed.

## Undo and redo

- Toolbar task pushed as `b4f01341a4b5b4863e1c99b52d38061baa9c1c8f`;
  remote main verified.
- Added room edit history and Ctrl+Z / Ctrl+Y. Restoring geometry uses
  the canonical synchronization path, advances revisions and keeps results
  stale until revalidated. New edits clear redo history.
- Focused undo, toolbar and CAD Studio tests passed 20 tests.
- Inspected `/tmp/ductdx-room-designer-1366.png` at 1366×768.
- Full-suite validation is next.

Undo/redo full suites passed on 3.11.9 and 3.12.8 with 2202 passed,
5 skipped, 1 warning each, exit 0. Logs are `/tmp/ductdx-undo-VERSION.log`.
Ruff and diff checks passed.

## Diffuser Selection controls

- Undo/redo pushed as `43dabaaa955a4163b377707998611c5c3a076b7f`;
  remote main verified.
- Moved Recalculate and Auto-Select above the scrolling input pane. The
  catalog notice is concise, with the full product limitations in Details.
  Updated the notice to reflect the approved source policy.
- Focused tests passed 70 tests. Ruff and diff checks passed.
- Inspected `/tmp/ductdx-diffuser-1366.png` at 1366×768.
- Full-suite validation is next.

Diffuser UI full suites passed on 3.11.9 and 3.12.8 with 2203 passed,
5 skipped, 1 warning each, exit 0. Logs are `/tmp/ductdx-diffuser-ui-VERSION.log`.

## Independent round sizing

- Diffuser UI pushed as `a59e5b5cc56c6366115749825116d3b08f870e56`;
  remote main verified.
- Added Round / Rectangular choice to Independent Sizing. Round sizing calls
  `size_round_duct` with the existing velocity, friction, roughness and
  diameter constraints. Target friction remains rectangular-only.
- Focused sizing tests passed 27 tests. Inspected
  `/tmp/ductdx-round-sizing-1366.png` at 1366×768. Ruff and diff checks passed.
- Full-suite validation is next.

Independent sizing full suites passed on 3.11.9 and 3.12.8 with 2204 passed,
5 skipped, 1 warning each, exit 0. Logs are `/tmp/ductdx-round-ui-VERSION.log`.

## Project Networks reporting

- Independent round sizing pushed as
  `1e441041ac1a4f510121190c193242cfd7b8b9ae`; remote verified.
- Added a terminal balancing table and Export Report for current validated
  project networks. Exports reuse the standard report writers and stored
  segment, fitting, critical-path, fan and balancing evidence. Stale
  results cannot be exported.
- Focused report/workspace tests passed 17 tests. Inspected
  `/tmp/ductdx-network-balancing-1366.png` at 1366×768.
- Full-suite validation is next.

Project Networks report full suites passed on 3.11.9 and 3.12.8 with 2205
passed, 5 skipped, 1 warning each, exit 0.

## Fan Boundary form

- Project Networks reporting pushed as
  `5545cd9daa79c0489cf2f16f1b1930989c8c8af0`; remote verified.
- Replaced the raw Fan Boundary JSON box with structured controls for
  reference planes, velocities, inventory, reviewed classes and attributed
  pressure contributions. The existing JSON project representation and
  engineering validator remain in use.
- Focused editor, inventory, runtime and UI tests passed 49 tests.
  Inspected `/tmp/ductdx-fan-boundary-1366.png` at 1366×768.
- Ruff and diff checks passed. Full-suite validation is next.

Fan Boundary validation passed in an isolated copy of main plus the form
changes, before Auto Design changes. Python 3.12.8 full suite reported
2207 passed, 5 skipped, 1 warning, exit 0. Log
`/tmp/ductdx-fan-only-full.log`. The earlier combined runs terminated
before their summaries and are not counted as passing.

## Auto Design workspace

- Fan Boundary form pushed as
  `c10c7fecf2f5c349c4e716210ecc918b12d86aca`; remote verified.
- Moved the existing P6 routing controls into Duct Design's Auto Design tab.
  CAD Import retains the same routing controller and current-snapshot gates.
- Focused Auto Design, routing and runtime tests passed 42 tests.
  Inspected `/tmp/ductdx-auto-design-1366.png` at 1366×768.
- Ruff and diff checks passed. Full-suite validation is next.

Auto Design full suites passed on 3.11.9 and 3.12.8 with 2208 passed,
5 skipped, 1 warning each, exit 0. Logs are
`/tmp/ductdx-auto-final-3.11.9.log` and
`/tmp/ductdx-auto-final-3.12.8.log`. Skips require unavailable original
symbol reference scripts. The warning is the third-party fitz deprecation.

Auto Design pushed as `565b4a9763253e0f7eed4bf4708cfe6fdd17e299`.
Fetch and remote inspection confirmed main matched.

## Delivery checkpoint

- All eight requested tasks have been implemented and pushed on main.
  CAD Room Studio was included in the integration commit. Subsequent task
  commits are listed above and in the main history.
- Both final full test runs passed with the results recorded above.
  Ruff and whitespace checks passed. The five skipped symbol tests need
  original reference scripts that are not available in this environment.
- The ASHRAE comparison was delivered separately outside the repository as
  `~/Documents/DUCT_DX_ASHRAE_REVIEW.md`. No book files or review findings
  were committed.
- The original branches, stash and local recovery references remain intact.
  No branches were deleted and no history was rewritten.
- Next action for a future session is to obtain the missing symbol reference
  scripts if those five tests need to run. Installed-system engineering
  acceptance still requires project-specific evidence and review.

## Review branch continuation — 2026-12-23

- Remote `origin/main` remains at `5840490ecf7340960500cbe178f961b4e261b4fd`.
- Work is on `fix/review-findings-and-tabs-ui`, based on that main commit.
  Existing G13 working edits were preserved in `/tmp/DUCT_DX_review/` before
  creating the branch. `G13.csv` remains untracked and was not staged.
- Commits pushed to the review branch: `dd8f8d5` (CAD acceptance refresh),
  `637801e` (complete CAD revision manifest), `f923f6c` (hover selection),
  `a746297` (catalog operating range), `c8b72b4` (diffuser queue completion),
  `fcdb288` (real queued CAD worker regression), `692d503` (reject stale DXF
  at acceptance and synchronization).
- Baseline on this checkout: Python 3.12.8 `pytest -q`: 2237 passed, 5
  skipped, 1 warning, exit 0, 128.56 seconds; `ruff check .` passed;
  `git diff --check` passed. `python -m compileall -q .` failed on the
  installed PySide6 `.venv` template `__init__.tmpl.py`; rerun source-only.
- Focused results after changes: CAD workspace, studio contract, adapter
  lifecycle, and P3 synchronization: 42 passed; diffuser catalog/review,
  P4 selection/pressure, and P4 e2e: 99 passed; queue and diffuser UI state:
  16 passed; CAD synchronization + hover tests: 33 passed. G13 stale-source
  and queued-worker tests passed in the focused CAD run.
- G13 test uses the actual asynchronous importer for `sample_real_plan.dxf`
  and actual QThread queued finish delivery. That fixture does not contain
  G13; the G13 geometry remains reconstructed from the recorded area and
  perimeter. No claim of detecting G13 from that drawing is made.
- Confirmed further work remains: connect the complete CAD revision manifest
  to a user-confirmed production workflow; finish/verify P4 versus Legacy
  diffuser eligibility consistency; finish remaining engineering workflow
  and ASHRAE page review. Do not merge until these are resolved or documented
  as blockers with local test evidence.
- Final focused review suite after the latest edits: 190 passed in 22.49s.
  Hover selection regression plus CADViewer threading tests: 14 passed in
  14.92s. The older `test_hover_sync_both_directions` assertion expected
  hover to change the table current row; updated it to assert temporary plan
  highlighting while preserving the prior table selection.
- Full Python 3.11.9 suite, command
  `QT_QPA_PLATFORM=offscreen PYENV_VERSION=3.11.9 python -m pytest -q -rs`:
  2245 passed, 5 skipped, 0 failed, 1 existing `fitz` FutureWarning, pytest
  126.55s (runner elapsed 130.71s), exit 0. Full output:
  `/tmp/DUCT_DX_review/final-py311-rerun.log`.
- Full Python 3.12.8 suite, command
  `QT_QPA_PLATFORM=offscreen PYENV_VERSION=3.12.8 python -m pytest -q -rs`:
  2245 passed, 5 skipped, 0 failed, 1 existing `fitz` FutureWarning, pytest
  125.24s (runner elapsed 129.90s), exit 0. Full output:
  `/tmp/DUCT_DX_review/final-py312.log`.
- `ruff check .` passed. Source-only compileall passed with virtual
  environments, build outputs, books, site-packages, and caches excluded.
  `git diff --check` passed after the final source and checkpoint edits.
- G13 visible reproduction gate values while the CAD worker is running:
  `cad_import_present=true`, `source_path_present=true`,
  `cad_import_matches_active_source=true`, `cad_import_targets_meters=true`,
  `resolved_units_valid=true`, `drawing_present=true`,
  `selected_row_present=true`, `selected_room=true`, `worker_idle=false`,
  `import_ready=true`. The disabled button was therefore correctly blocked
  only by the still-running worker. Queued completion refresh now enables it
  after the worker finishes and rechecks all gates. The DXF fixture still
  does not contain G13; the G13 geometry is reconstructed from recorded
  measurements.
- The 3.11 full run exposed the obsolete hover/current-row expectation;
  after correcting the regression expectation, both full Python suites pass.
  Commit `c28ff5164c6777a6a75237ce6c250c3fa7f6892a` contains the updated test
  and checkpoint and is pushed to `origin/fix/review-findings-and-tabs-ui`.
  Keep `G13.csv` untracked and unstaged.

## Final integration audit continuation — 2026-12-23

- Verified `origin/fix/review-findings-and-tabs-ui` matched local HEAD
  `9649322f706e8a0fc57cef0806179abb8a37cad6`; `origin/main` remains
  `5840490ecf7340960500cbe178f961b4e261b4fd`.
- Implemented out-of-range performance withholding in `diffuser_calculator.py`:
  `performance()` now returns no pressure/throw/NC engineering metrics outside
  published limits. `evaluate_layout()` skips invalid catalog models;
  `rank_options()` filters invalid candidates; calculation/placement consumers
  reject invalid results. Endpoints and in-range interpolation are unchanged.
- Added regression coverage in `tests/test_diffuser_catalog_records.py` for
  missing invalid metrics, rank and fixed-layout rejection, and automatic
  layout rejection. Updated `tests/test_engineering_regressions.py` to use an
  in-range operating point for its unrelated geometry assertion.
- Full suites after final code/test changes: Python 3.11.9 `2246 passed, 5
  skipped, 0 failed`, 1 `fitz` FutureWarning, pytest 145.59s, exit 0; Python
  3.12.8 `2246 passed, 5 skipped, 0 failed`, same warning, pytest 144.00s,
  exit 0. Logs are `/tmp/DUCT_DX_review/final-final-py311.log` and
  `/tmp/DUCT_DX_review/final-final-py312.log`.
- A Python 3.11 run before the latest test synchronization crashed during
  teardown while the DXF parser QThread was unwinding. The stale-import test
  now joins the worker and processes queued cleanup before closing. The test
  passed three consecutive focused runs; both final full suites passed.
- Focused suite `PYTHONPATH=tests python -m pytest -q tests/test_diffuser*.py
  tests/test_room_designer_engineering.py tests/test_p4*.py`: 241 passed.
- Ruff, source-only compileall, and `git diff --check` passed after current
  code/tests. `G13.csv` remains identical to `/tmp/DUCT_DX_review/G13.csv`.
- Added `docs/engineering/FINAL_ENGINEERING_INTEGRATION_AUDIT.md`. Merge
  remains blocked: the complete CAD revision manifest has no production UI
  caller and stable complete inventory confirmation, and P4/Legacy diffuser
  eligibility remains separate. Do not merge or claim engineering completion.
