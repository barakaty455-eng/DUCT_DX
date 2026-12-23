# DUCT_DX branch integration audit

## Current integration decision

The project owner subsequently approved the supplied Al-Andalosia source for
automatic selection. The policy implementation and regression tests distinguish
source authorization from field validity, requested engineering applicability,
and calculation completeness. Historical verification and source values remain
unchanged. See `docs/DIFFUSER_CATALOG_AUDIT.md` for diagnostic treatment.

The earlier branch inventory and blocked validation below are retained as
historical evidence. The current integrated tree passed both supported Python
suites with 2,199 passed, 5 skipped and 1 warning per version. The skips require
unavailable original symbol scripts. The warning is the PyMuPDF fitz deprecation.
The final merge was staged on main without conflicts. See
`docs/engineering/CODEX_RECOVERY.md` for the current release checkpoint.


## State and release gate

Repository `/home/ali/Documents/DUCT_DX`, remote
`https://github.com/barakaty455-eng/DUCT_DX.git`. Initial local and remote
main were both `9dbe037cfb8d12411cd8786886d92a189b6ea94d`.
The initial checkout was main with three modified CAD Room Studio files.
Their contents matched the changes in local commit `02b5827`. They were
preserved on the integration branch as `87257d5`. The existing stash
`0696204` remains untouched, including its untracked-file snapshot.
`books/` is excluded locally and is not tracked.

Fetched with `git fetch --all --prune`. Recovery refs for all seven initial
local and remote-tracking branch tips are under
`refs/backup/ductdx-integration/20261223T005243Z/`. No reset, force push,
or branch deletion was performed.

Integration branch `integration/engineering-review-20261223` starts at
`origin/main`. The deferred Owner Override policy and its two tests are
unchanged. Both failures reproduce against an archive of the original
`origin/main`, so the requested passing-test release gate is unmet.

## Branch matrix

| Ref | Merge base with initial origin/main | Main-only commits | Branch-only commits | Decision |
| --- | --- | --- | --- | --- |
| main | 9dbe037 | none | none | Duplicate of origin/main |
| integration/phase1-origin-main | 9dbe037 | none | none | Duplicate of main |
| audit/phase1-engineering-integration | 2099059 | 960fd08, 9dbe037 | 42183b5 | Superseded by squash on main; do not merge older catalog and CAD behavior |
| origin/audit/phase1-engineering-integration | 2099059 | 960fd08, 9dbe037 | 42183b5, 808a3e9, bb5356d, 9dba522 | Squash-equivalent production tree, except completion-status document |
| fix/ashrae-fitting-traceability | 9dbe037 | none | 1f25bc1, 02b5827 | Ready with applicability correction; both logical changes integrated |
| origin/fix/ashrae-fitting-traceability | 9dbe037 | none | 1f25bc1 | Ready with applicability correction; integrated |
| integration/engineering-review-20261223 | 9dbe037 | none | 87257d5, 63f2b4f and subsequent fixes | Current review branch; release blocked |

Commands used include `git merge-base origin/main REF`,
`git rev-list --left-right --count origin/main...REF`,
`git log --format='%h %s' origin/main..REF` and
`git diff --name-status origin/main REF`. The remote audit tree differs
from initial main only in `docs/audits/ENGINEERING_COMPLETION_STATUS.md`;
main retains the newer squash/merge checkpoint. The local audit branch is
an ancestor of the remote audit branch and lacks the later CAD fixes.
The original stash contains further uncommitted work, not a branch tip.
It was not applied. Its differences span catalog policy, pressure provenance,
UI, and tests, including eight untracked files. These are unfinished and
must be reviewed separately before integration.

## Integration decisions

* `02b5827` → `87257d5` preserves the exact CAD Room Studio and workspace
  changes and their tests. Unsupported holes and cancelled prompts resume
  capture; one room avoids a picker; embedded workspace keeps its drawing.
  The real DXF Office A test exercises asynchronous detection and confirms
  the drawing survives. Files are `integration/cad_room_studio_dialog.py`,
  `integration/cad_workspace_dialog.py` and
  `tests/test_cad_room_studio_contract.py`.
* `1f25bc1` → `63f2b4f` was cherry-picked without conflicts. It adds
  equation IDs/text, source version/hash, units, inputs/outputs to typed
  fitting results and reports. Focused tests exposed a regression from
  classifying every evaluated coefficient as verified. `2d4839a` retains
  provisional coefficient applicability, preserves the trace, and adds
  regression coverage. It also restores equation tuples after P4
  serialization. `fb59fe7` normalizes the source enum on calculated
  results, fixing report export for string-backed inputs.
* No source catalog values, authorization flags, equations, limits or K
  values were changed. No merge conflicts occurred.

## Engineering review

* `main.py:export_unified_project_cad` prepares a snapshot through
  `ProjectCadExportService.prepare`. The service validates the P4 engineering
  context and freshness before `route_and_size_project`, builds the routed
  package and only writes DXF for a complete final design. Snapshot and
  relationship tests cover canonical room, component and indoor-unit
  identities and stale geometry. This is automated fixture evidence, not
  independent acceptance of an installed project.
* `run_integrated_duct_network` validates topology and project relationships
  before the authoritative engineering engines. Critical-path analysis uses
  stored segment totals and terminal losses; fan adaptation takes one
  critical path rather than summing parallel branches. Missing terminal
  pressure marks the budget incomplete and fan validation blocks complete
  approval. Existing terminal-source propagation is limited and needs
  project-specific provenance verification before engineering sign-off.
* The fitting repository opens SQLite read-only, checks integrity and
  retains its version and SHA-256. The resolver requires reviewed geometry,
  an explicit reference velocity and matching source identity. The reviewed
  rectangular elbow compares calculated loss with density-normalized Po
  where available. Unsupported geometry and fittings remain unresolved.
  Source validation and equation evaluation do not establish installed
  geometry applicability. Tee path evidence and fitting interaction remain
  limitations. Reports show fitting details without adding their numerical
  losses a second time.
* ASHRAE Duct Systems Design Guide, chapter 1, printed p. 1
  (PDF p. 20), Eq. 1-1, relates section friction and dynamic loss to
  velocity pressure and fitting coefficient. The implementation follows
  that relationship. Printed p. 4 (PDF p. 23) distinguishes total,
  static and velocity pressure and shows distinct converging/diverging
  tee paths. These pages do not verify each project-specific fitting.
* The Al-Andalosia catalog is unchanged. Request-specific selection and
  owner override remain as in main. The two deferred tests disagree with
  the current owner-authorized behavior. No policy decision was made.

## Validation

Full test commands and outcomes are recorded below after the final runs.

### Final runs

Both full runs used `QT_QPA_PLATFORM=offscreen PYENV_VERSION=VERSION python -m pytest -q -rs`.
They ran after the final production-code change.

| Version | Passed | Failed | Skipped | Warnings | Pytest duration | Exit |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| 3.11.9 | 2191 | 2 | 5 | 1 | 117.59 s | 1 |
| 3.12.8 | 2191 | 2 | 5 | 1 | 123.95 s | 1 |

Full logs with tracebacks are in `/tmp/ductdx-final-3.11.9.log` and
`/tmp/ductdx-final-3.12.8.log`. The five symbol tests require unavailable
original reference scripts. The warning is the PyMuPDF `fitz` deprecation.

The two failures in both runs are

* `tests/test_p43_diffuser_return_duct_integration.py::test_default_owner_authorized_catalog_does_not_bypass_pending_record_gates`
  expects an exception, but the owner-authorized selection proceeds.
* `tests/test_phase4_diffuser_selection.py::test_round_ccd_records_are_linked_and_retain_engineering_gates`
  expects NO_CANDIDATE, but the service returns SELECTED.

Both fail identically against an isolated `git archive origin/main` snapshot.
The baseline command and tracebacks are recorded in
`/tmp/ductdx-main-deferred-baseline.log`. These tests and policy remain
unchanged. The release gate requires passing tests, so main was not merged
or pushed and no branches were deleted.

Focused fitting, CAD Studio, P4 persistence, engineering context and runtime
workflow modules passed 184 tests on each interpreter, using
`QT_QPA_PLATFORM=offscreen PYENV_VERSION=VERSION python -m pytest -q`
with `tests/test_ashrae_fitting_database.py`,
`tests/test_automatic_ashrae_fitting_resolution.py`,
`tests/test_fitting_dynamic_losses.py`,
`tests/test_cad_room_studio_contract.py`,
`tests/test_cad_workspace_dialog.py`,
`tests/test_project_engineering_context.py`,
`tests/test_p44_invalidation_and_persistence.py` and
`tests/test_runtime_integration_workflow.py`.
A separate focused diffuser/P4/P6/fan/export run had 224 passed and the two
deferred failures. `ruff check .` and `git diff --check` passed.

### Remaining verification

The automated tests do not establish a complete, independently approved
project-specific CAD release. Fitting geometry applicability, complete fan
boundary evidence, terminal source propagation and actual installed-project
review remain necessary. A project owner must resolve the deferred policy
conflict before a passing release can be demonstrated without changing
the deferred behavior. Re-run both full suites and recheck origin/main
before merging or pushing. Retain all branches and recovery refs until
a successful push and final comparison.

### Initial local audit tree differences

The following are file differences against initial main, not changes to apply wholesale.

```text
M	CADViewer_Enhanced_Final/main.py
M	catalog/al_andalosia_2026.py
M	catalog/al_andalosia_2026_review.py
M	catalog/existing.py
M	catalog/manufacturers/al_andalosia/2026/PDF_REVIEW.md
M	catalog/manufacturers/al_andalosia/2026/README.md
M	diffuser_selection/service.py
M	docs/AL_ANDALOSIA_SQUARE_ROUND_AUDIT.md
M	docs/DIFFUSER_CATALOG_AUDIT.md
M	docs/audits/ENGINEERING_COMPLETION_STATUS.md
M	integration/cad_workspace_dialog.py
M	integration/cadviewer_adapter.py
M	tests/test_al_andalosia_2026_dataset.py
M	tests/test_cad_workspace_dialog.py
M	tests/test_phase4_diffuser_selection.py
```
