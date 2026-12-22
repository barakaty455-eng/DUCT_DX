# Engineering Completion Status

Status: ACTIVE. The application is not declared engineering-complete; several downstream engineering and source-evidence gates remain open.

## Repository checkpoint

- Source branch: `audit/phase1-engineering-integration`
- Target branch: `main`
- Pull request: [#16 — Phase 1 engineering integration and CAD room acceptance](https://github.com/barakaty455-eng/DUCT_DX/pull/16) — merged by squash.
- Merge commit: `960fd08858ccef28e87acb1d461789cf9fe08c3c`
- Current main CI: pending fresh Python 3.11 / 3.12 matrix jobs. The merge is complete, but this status file does not claim the new CI has passed.

## Completed and merged into main

- Traced the production Project-to-CAD export path and documented active calculation engines, stale-result boundaries, persistence/reopen behavior, and the remaining pressure/fan/export evidence gaps.
- Added runtime integration and process-restart coverage for P4 selection, P6 routing/sizing, dependency invalidation, and CAD export readiness.
- Added request-aware candidate ranking, structured diagnostic decisions and source provenance, interpolation endpoint identity, and pressure/airflow basis compatibility checks.
- Enabled the exact Al-Andalosia revision `2026-12-21-uploaded-datasheet-bundle` in the dedicated `DiffuserSelectionService` registry through explicit project-owner authorization. It remains intentionally disabled in the generic SQLite equipment-catalog registry because the source records are packaged JSON, not SQLite equipment rows. The authorization is scoped to this exact manufacturer/catalog/revision identity; it does not rewrite source-row verification or approval labels and does not claim manufacturer verification.
- Kept request-specific engineering gates active: required airflow, requested pressure/acoustic/throw fields, mapped diagnostics, compatible interpolation endpoints, and applicable product constraints.
- Fixed CAD Room Studio acceptance state and prevented the embedded viewer's direct Open action from bypassing the engineering CAD import adapter. The workspace now requires the top-level Import DXF path, resolved units, a valid selected room, and an idle worker.
- Added regression tests for the CAD acceptance state, embedded Open restriction, owner-authorized pending catalog rows, and continued pressure-limit rejection.

## Validation

- Historical baseline at starting commit `42183b5` (before the current CAD/catalog fixes): Python 3.11.9 — 2,184 passed, 5 skipped; Python 3.12.8 — 2,184 passed, 5 skipped. These results do not validate the current fixes.
- Pre-merge PR CI and post-merge main CI are queued on GitHub Actions; neither Python matrix job has reported a result yet. The historical baseline above is not validation of the current fixes. Check the Actions run attached to the merge commit before declaring validation complete.

## Verified versus remaining

- Verified in the earlier baseline: P4 test-fixture persistence/reopen; P6 routing/sizing from reopened state; stale report blocking; final pressure/fan export gate correctly refuses incomplete evidence; separate P6/routing/fan/CAD export boundary tests.
- Partially verified: fitting coefficient provenance/applicability and fan pressure acceptance under repository fixtures.
- Still unverified: production Al-Andalosia selection/save/reopen for a representative approved workflow; accepted final fan pressure state and real-project DXF write/readback; independent primary-source reconciliation of every fitting K/geometry pair; manufacturer confirmation of source-level anomalies.
- The RT08 audit fixture intentionally uses test-only verified diffuser records and still fails closed at final export when typed per-fitting K/geometry/source evidence, return-terminal pressure provenance, or confirmed indoor-unit ESP is absent.
- Current known skips in the historical baseline: five symbol tests require unavailable original scripts.

## Next engineering work

Obtain traceable project-specific fitting geometry/K sources, terminal-loss provenance and equipment ESP evidence; use them in the same save/reopen RT08 workflow to demonstrate accepted pressure/fan state and DXF write/readback. Separately reconcile every shipped fitting coefficient against its primary source.
