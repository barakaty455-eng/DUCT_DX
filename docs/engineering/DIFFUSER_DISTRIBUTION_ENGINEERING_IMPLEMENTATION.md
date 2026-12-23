# Diffuser Distribution Engineering Implementation Review

**Review date:** 2026-12-23
**Branch:** `fix/review-findings-and-tabs-ui`
**Audited source HEAD:** `ab17f0f1d3a85d77e9f517061213f84c114402ea`

## Result

The repository already contains and calls the main placement, selection, airflow allocation, duct routing, pressure, persistence and export components. No replacement calculation engine was added in this audit. The production workflow is integrated through explicit IDs and validation gates, but it is not a fully automatic end-to-end diffuser-to-terminal connection: Room Designer's generated layout records do not automatically become P4 network terminal relationships. The user/project must explicitly map those terminal identities. The application also does not calculate actual room airflow/temperature fields or ADPI, so automatic diffuser placement remains preliminary geometry placement.

## Production workflow and evidence

| Stage | Production path and contract | Identity / persistence / gate | Result |
|---|---|---|---|
| CAD room | CAD import and Studio acceptance create current canonical room geometry | `project_room_id`, geometry revision and units preserved by room service | Verified through production callbacks and CAD/room tests |
| Room engineering | Accepted room geometry and engineering inputs feed room/project services | Geometry changes update revision and downstream dependency state | Verified; no claim that CAD alone supplies load or comfort data |
| Airflow | P4 allocation dialog / `integration.airflow_allocation` produces validated room/equipment airflow records | Canonical room, system, equipment/indoor-unit IDs, CFM, source and revision | Verified; missing or inconsistent relationships block |
| Indoor Unit selection | Confirmed equipment contract is read by the P4 service and Room Designer | Stable `indoor_unit_id`; associated room/system relationship | Verified for explicit project data |
| Indoor Unit placement | Main passes canonical ID to CAD Room Studio; `PlanView.add_indoor_unit_at` edits the corresponding placement; confirmation persists | Coordinates, ID and `placement_verified`; movement clears confirmation | Verified for manual placement; no automatic placement recommendation engine found |
| Terminal allocation | P4 `run_room_diffuser_selection` resolves allocation against exact room/equipment and selection | Allocation revision and equipment contract in request metadata | Verified |
| Diffuser selection | P4 production handler calls shared `DiffuserSelectionService` and records selected operating point | Candidate/product identity, airflow, pressure, NC/throw basis and source metadata retained | Verified subject to operating point eligibility and catalog limitations |
| Diffuser distribution | Room Designer re-resolves selected candidate, requires valid quantity/throw and geometry, then uses existing placement adapter/engine | Generated placement IDs, canonical room ID, geometry revision, candidate key/signature; PRELIMINARY | Verified for geometric layout; no coverage or ADPI claim |
| Duct network | P4 callback builds/imports typed network and validates explicit relationships | Every network terminal requires `ROOM_TERMINAL` and `TERMINAL_NETWORK`; supply demand reconciles to allocations | Verified when relationship evidence is supplied; auto-link from layout is absent |
| Duct routing/sizing | P6 `route_and_size_project` routes snapshot, assesses engineering and iterates widths | Per-network options keyed by exact network IDs; route completion, clearances and calculated sizes gated | Verified as P6 calculation path; fitting/fan final validation remains P4 |
| Pressure/fan | P4 `run_integrated_duct_network` uses typed sections, fittings, critical path and fan boundary | Fitting source, geometry, K/reference velocity and ESP required; no zero inference or duplicate fitting inputs | Verified by integration code and tests; all evidence must be present |
| Save/reopen | Project serialization stores placements and relationship evidence; reopen reconstruction retains canonical IDs/revisions | Stale or unconfirmed records cannot be promoted by reopening | Verified in room component/project persistence coverage |
| CAD export | Project CAD export source builder checks explicit confirmation, finite metre coordinates, canonical current geometry revision and resolved identity | Missing/stale/unverified placement is reported unavailable and export preflight blocks | Verified by direct source trace and export tests |

### Missing handoff

The generated Room Designer diffuser IDs are not automatically resolved to network terminal IDs and do not create `ROOM_TERMINAL` / `TERMINAL_NETWORK` relationships. The code correctly refuses to infer this from proximity. As a result, the required `Indoor Unit → Duct Network → Diffuser Terminals` relationship is persistent and validated only after explicit mapping. Fully automatic production mapping is not verified or implemented by this audit.

## Engineering implementation status

| Capability | Status | Evidence / limitation |
|---|---|---|
| Manufacturer-based diffuser candidate selection | Implemented with request-specific checks | Current Al-Andalosia catalog loader/service and P4 call path; original PDFs are absent so source transcription cannot be independently reread here |
| Airflow conservation | Implemented | Room allocations, terminal sums and confirmed equipment totals are cross-checked; this is flow balance, not room comfort proof |
| Throw screening | Implemented as product T50 or supported generic Zone 3 estimate | Terminal velocity basis and provenance retained; generic equation is not product-specific |
| Geometry placement | Implemented | Existing adapter/placement engine checks polygon, wall clearance and minimum separation |
| Throw-aware distribution | Partial | Rectangle branch uses deterministic geometric `place_in_rectangle` and ignores `throw_t50_m` in point optimization; quadtree tier uses `2*T50/0.95` target spacing. The latter is an algorithmic heuristic, not an ASHRAE/manufacturer rule. Do not describe all auto placements as throw optimized |
| Room coverage | Partial/unused | 3D geometric coverage helper exists but is not on the production path; geometric occupancy is not airflow coverage |
| ADPI | Not implemented | Requires occupied-zone spatial effective-draft temperature/velocity data or a validated equivalent. T0.25/L screening is not ADPI |
| Automatic Indoor Unit placement | Missing | Current user placement and confirmation are manual; no supported manufacturer outline/clearance optimizer found |
| Layout to network terminal identity | Disconnected | Separate explicit mapping required; no proximity inference |
| Pressure loss and critical path | Implemented subject to complete inputs | P4 typed fitting/path and fan workflow; P6 output alone cannot close all fitting K provenance |
| Installation approval | Not established by placement confirmation | Requires product, structure, access and project-specific installation evidence outside geometry point confirmation |

## Engineering source application

The inspected ASHRAE references support the use of explicit throw terminal-velocity basis, product-specific outlet constants/areas, pressure loss by section, reference-velocity-aware fitting losses, and a controlling pressure path. The implementation preserves those distinctions and blocks incomplete final pressure budgets. ASHRAE room-air guidance also makes clear that jet interaction, thermal buoyancy, ceiling attachment, occupied-zone speed and effective draft temperature affect room distribution. The code's preliminary T50/spacing checks and geometric points do not calculate these fields.

The 2019 HVAC Applications room-air chapter's ADPI procedure is not evidenced by a `calculate_adpi` production call: current screens and helper names containing “ADPI” are explicitly T50/L or geometric proxies. The 2017 Fundamentals Ch.20 generic (K_{c3}) equation is valid only for supported arrangements and stated area/flow basis; manufacturer values are not fabricated. Ch.21 pressure equations are implemented with typed path/fitting references. See [DIFFUSER_DISTRIBUTION_ENGINEERING_REFERENCES.md](DIFFUSER_DISTRIBUTION_ENGINEERING_REFERENCES.md) for filenames and page-level records.

## Regression and validation record

Validation for this documentation and test-stability update:

- Focused integration command: `python -m pytest -q tests/test_room_component_placements.py tests/test_diffuser_placement_returns.py tests/test_phase4_diffuser_selection.py tests/test_diffuser_pressure_policy.py tests/test_p43_diffuser_return_duct_integration.py tests/test_p44_invalidation_and_persistence.py tests/test_p42_multi_room_airflow_allocation.py tests/test_duct_network.py tests/test_critical_path_pressure.py tests/test_fan_pressure_critical_paths.py tests/test_fan_static_pressure.py tests/test_routed_network_engineering.py tests/test_phase5_network_integration.py tests/test_project_cad_mapping_placements.py tests/test_project_cad_export_validation.py tests/test_project_cad_export_sources.py tests/test_project_cad_export_service.py tests/test_p52_project_cad_export.py tests/test_unified_dependency_invalidation.py` — **350 passed**, 15.20 s.
- Python 3.12 focused order-sensitive modules: `env PYENV_VERSION=3.12.8 python -m pytest -q tests/test_p3_production_room_sync.py tests/test_qthread_lifecycle.py` — **19 passed**, 5.43 s.
- After the startup-worker lifecycle fix, the combined engineering/UI/thread focus command (the 350-case set above plus `tests/test_p3_production_room_sync.py tests/test_qthread_lifecycle.py`) — **369 passed**, 13.53 s, exit 0.
- Python 3.11.9 final full suite: `env PYENV_VERSION=3.11.9 python -m pytest -q -rs` — **2,251 passed, 5 skipped, 0 failed, 1 warning**, pytest 137.89 s; wall time 142.66 s; exit 0. Full log `/tmp/ductdx-distribution-final2-py311.log`; timing `/tmp/ductdx-distribution-final2-py311.time`.
- Python 3.12.8 final full suite: `env PYENV_VERSION=3.12.8 python -m pytest -q -rs` — **2,251 passed, 5 skipped, 0 failed, 1 warning**, pytest 139.38 s; wall time 144.66 s; exit 0. Full log `/tmp/ductdx-distribution-final2-py312.log`; timing `/tmp/ductdx-distribution-final2-py312.time`.
- Both versions report the same five skips: `tests/test_symbols.py:55`, original reference scripts unavailable. One warning is PyMuPDF's `fitz` API deprecation warning.
- `ruff check .`: passed.
- `python -m compileall -q room_designer.py main.py integration duct_design air_distribution tests`: passed.
- `git diff --check`: passed.

An initial Python 3.12 full run had an order-dependent source-introspection assertion failure. Subsequent validation exposed shutdown timers attempting to start catalog/search background workers after the window began closing. The source-path test now reads declared method bodies from the source AST. Production catalog verification and equipment search return when shutdown has started (and default to active when test doubles lack the shutdown attribute). The shutdown test holds a worker at a deterministic synchronization gate and checks that startup callbacks do not add workers. Final full suites above were run after these production and test fixes. Earlier transient logs are retained under `/tmp/ductdx-distribution-audit-*` and `/tmp/ductdx-distribution-release-py311.log`.

## Remaining engineering limitations

1. Original Al-Andalosia 34-PDF bundle is not available; review ZIP found locally is not the source bundle. Manufacturer page-level source verification remains unverified.
2. Room Designer layout IDs do not automatically bind to persistent network terminal identities; explicit mapping remains necessary.
3. No automatic indoor-unit location proposal exists; unit shape, service clearance and structure require evidence not available from the generic CAD symbol.
4. The production rectangle placement path does not use throw to optimize diffuser locations. Its output is geometry-feasible preliminary placement only.
5. The application does not compute actual room air velocity/temperature fields or ADPI.
6. A passing automated suite cannot validate a particular manufacturer's selected operating point or installed system without the original data and project evidence.

## Checkpoint

No engineering calculation source, catalog values, or PDFs were changed for this audit. `main.py` received only two shutdown guards so delayed startup callbacks cannot launch background work after close begins. Two existing tests were made deterministic and now cover that lifecycle edge without weakening their checks. `G13.csv` remains untracked and untouched. Commit only the three audit documents, the two test updates and the two-line lifecycle fix on the existing review branch. Do not merge into `main`.
