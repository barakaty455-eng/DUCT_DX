# Final Engineering Completion Audit — 2026-12-24

**Repository:** `~/Documents/DUCT_DX`
**Branch audited:** `main` @ `729aa2278511b64af2bde24aaea9f9236c97d135`
**Method:** direct inspection of the current production source (not prior summaries), cross-checked
against the existing engineering documents listed at the end.
**Scope:** the 26-stage HVAC workflow, the Indoor-Unit → Duct → Diffuser identity contracts, and the
engineering calculations.

> This audit supersedes the older `docs/engineering/FINAL_ENGINEERING_INTEGRATION_AUDIT.md`
> (2026-12-23), which was written on the review branch **before** `main` gained the CAD Room Studio
> wiring, the canonical-identity chain, and the dependency-invalidation call sites. Where a prior
> conclusion has changed, it is marked **UPDATED**.

---

## A. HVAC engineering workflow — stage-by-stage

Legend: **✅ Fully implemented & connected** · **🟡 Implemented, connected, preliminary** ·
**⛔ Explicitly not calculated** · **⚠️ Implemented but not connected**

| # | Stage | Status | Implementation (file:line) | Production caller (file:line) | UI entry point (file:line) |
| --- | --- | --- | --- | --- | --- |
| 1 | CAD import | ✅ | `duct_design/cad/io.py` `import_dxf` | `duct_design/cad/qt_page.py:758` `import_file` | `CadIntegrationPage` "Import DXF" button |
| 2 | Room detection | ⚠️ / manual | `CADViewer_Enhanced_Final/room_detection/engine.py` (standalone viewer) | not in app workflow | app path maps rooms via CAD Room Studio; auto-detector lives in the bundled CADViewer project |
| 3 | Room selection | ✅ | `integration/cad_workspace_dialog.py`, `integration/room_registry_dialog.py` | `ui_shell.py:2646` `open_room_registry` | Diffuser Selection → "Open Project Room Registry" |
| 4 | Room engineering data | ✅ | `room_engineering/models.py` `RoomEngineering` | `equipment_selection/room_adapter.py` `room_engineering_to_input` | Systems tab "read selected room/system engineering result" |
| 5 | Cooling/heating load inputs | ✅ | `room_engineering/models.py` `RoomLoads`; `hap/validation.py` | `hap/structured_parser.py`, `hap/legacy_adapter.py` | HAP import + Manual Input dialog |
| 6 | Supply airflow calculation | ✅ | `diffuser_calculator.py`; `duct_design/network/network_engine.py` | `duct_design/orchestrator.py` | Duct Design page airflow column |
| 7 | Indoor Unit selection | ✅ | `equipment_selection/engine.py` `EquipmentSelectionEngine.select` | `equipment_selection/service.py` | Equipment Selection page "Search Suitable Equipment" |
| 8 | Indoor Unit placement | ✅ | `room_designer.py` `IndoorUnitPlacement`, `add_indoor_unit_at` | Room Designer canvas events | Room Designer "Place Indoor Unit" |
| 9 | Placement confirmation | ✅ | `room_designer.py` `confirm_indoor_unit_location`, `placement_verified` | `integration/diffuser_terminal_mapping.py` gate | Room Designer "Confirm Unit Location" |
| 10 | Terminal airflow allocation | ✅ | `airflow_utils.py` `resolve_diffuser_airflow`; `duct_design/airflow_allocation_dialog.py` | `main.py` allocation handler | Duct Design "Manage Room Airflow Allocations" |
| 11 | Diffuser catalog selection | ✅ | `diffuser_selection/service.py` (request-specific eligibility) | `main.py` auto-select handler | Diffuser Selection "Auto-Select All Systems" |
| 12 | Diffuser distribution | 🟡 | `room_designer.py` `auto_distribute_diffusers` | Room Designer distribution button | Room Designer "Auto-Space (Balanced Distribution)" |
| 13 | Manual diffuser adjustment | ✅ | `room_designer.py` drag handlers, `move_diffuser_to` | canvas mouse events | Room Designer drag + +/- quantity |
| 14 | Throw and spacing evaluation | 🟡 | `air_distribution/selection.py` screening; `room_designer_engineering.py` | `diffuser_selection/service.py` | Room Designer throw read-out; labelled screening only |
| 15 | Room coverage evaluation | ⛔ | `room_designer.py` emits `coverage_status="not_calculated"` | — | shown as an explicit "not calculated" notice |
| 16 | Indoor Unit-to-duct relationships | ✅ | `integration/project_relationships.py`, `integration/referential_integrity.py` | `main.py` relationship-resolution handler | Duct Design / CAD relationship diagnostics |
| 17 | Duct routing | 🟡 | `duct_design/routing/spatial_router.py` `route_duct_network` (preliminary) | `integration/project_cad_export_service.py` | Duct Design "Auto Design" tab |
| 18 | Duct sizing | ✅ | `duct_design/round.py`, `duct_design/target_friction.py` | `duct_design/qt_page.py` sizing handler | Duct Design "Calculate duct sizes" |
| 19 | Fitting pressure losses | ✅ | `duct_design/fitting/engine.py`; `ashrae_database/auto_resolver.py` | `duct_design/orchestrator.py` | Duct Design / fitting dialog |
| 20 | Critical path calculation | ✅ | `duct_design/network/pressure_analysis.py` `analyze_critical_path` | `duct_design/orchestrator.py` | Duct Design critical-path read-out |
| 21 | Total pressure loss | ✅ | `duct_design/orchestrator.py`; `duct_design/fan/engine.py` | orchestrator | Duct Design "Total modelled loss" column |
| 22 | Equipment ESP compatibility | ✅ | `equipment_selection/engine.py`; `duct_design/fan/engine.py` | `main.py` selection gate | Equipment Selection ESP status |
| 23 | Engineering validation | ✅ | `room_engineering/models.py` `validation_status`; `project_persistence.py` | `main.py` validation gate | per-page validation status |
| 24 | Project persistence | ✅ | `project_persistence.py` save/load/migrate | `main.py` save/open | File menu Save/Open (Ctrl+S) |
| 25 | Engineering reports | ✅ | `project_reporting.py`, `report_builder.py` | `ui_shell.py` report handler | Reports tab "Export Project Report" |
| 26 | CAD export | 🟡 | `integration/project_cad_export*.py`, `project_cad_dxf.py` | `main.py` unified export | File menu "Unified Project CAD Export…" |

### Notes on the non-✅ stages

- **Stage 2 — Room detection.** Automatic room detection ships inside the bundled
  `CADViewer_Enhanced_Final` viewer/engine, but the main application's supported path is *explicit*
  room capture and validation through CAD Room Studio (`_synchronize_canonical_rooms`,
  `duct_design/cad/qt_page.py:655`). This is a deliberate design choice (explicit source-room IDs),
  not a defect. Classified **P3** (auto-detection as a convenience front-end).
- **Stage 12 / 14 / 17 / 26 — preliminary screening.** These are connected and usable, but the code
  and UI label them as preliminary: throw values are ASHRAE-aligned screening, routing is
  "preliminary … Routes only; it does not size ducts", and CAD export carries a
  "preliminary plan-view drawing, not fabrication output" notice. This is correct and honest.
- **Stage 15 — Room coverage / ADPI.** Explicitly **not calculated**; the Room Designer output and
  the UI record `coverage_status="not_calculated"` and state that spatial jet trajectory and ADPI
  are not computed. This must not be presented as an ADPI result.

### Per-stage detail (input → output · validation · persistence · test evidence)

Every row below was read from the current production source. Dataclass/function names and the
persistence format strings are cited where they define the contract; representative test files were
verified to exist under `tests/` (or `CADViewer_Enhanced_Final/tests/`).

| # | Input → Output | Validation rules | Persistence | Representative tests |
| --- | --- | --- | --- | --- |
| 1 | DXF path + target units → `CadImport` / `CadEntity` (`duct_design/cad/io.py`, `models.py`) | extension must be `.dxf`; exists; `max_bytes`; known unit (`io.import_dxf`); `geometry_diagnostics` | not persisted by the importer (in-memory parse) | `test_cad_workspace_dialog`, `test_cad_geometry_corrections`, `test_project_cad_dxf` |
| 2 | `Drawing` + `DetectionConfig` → `EngineResult` / `RoomResult` (`room_detection/engine.py`, `config.py`) | min/max area, compactness, wall-gap tolerance, layer exclusion | not persisted (standalone front-end) | `CADViewer_Enhanced_Final/tests/test_auto_room_detector`, `test_rooms`, `test_ensemble` |
| 3 | `RoomCandidate` → `ProjectRoom` / `CADWorkspaceResult` (`integration/project_room_service.py`, `cad_workspace_dialog.py`) | `ProjectRoomService._validate` (≥3 vertices, positive area/perimeter, Shapely validity); accept-reason gate list | `to_dict`/`restore_dict` — `project-room-registry/v1` | `test_cad_workspace_dialog`, `test_project_room_service_transactions`, `test_room_registry_dialog` |
| 4 | per-room fields → `RoomEngineering` / `RoomEngineeringResult` (`room_engineering/models.py`) | `validate_room`/`validate_rooms` (dims, sign, cooling sensible+latent≈total) | `to_dict`/`from_dict` — `room-engineering/v1` | `test_phase2_room_engineering`, `test_p31_unified_room_engineering` |
| 5 | HAP report → `AirSystem` (cooling/heating/fan/ventilation) (`hap/structured_parser.py`) | `hap.validation.validate_system` (missing loads, sensible≤total, coil-vs-fan airflow) | feeds `RoomEngineering` (persisted via project) | `tests/hap/test_validation`, `test_hap_import_lifecycle` |
| 6 | `DuctNetwork` + options → `DuctNetworkResult` / `EngineeringCalculationResult` (`duct_design/network/network_engine.py`, `orchestrator.py`) | policy/options validation; segment-flow mismatch; shape consistency | result snapshot with `input_fingerprint`/`result_fingerprint` | `test_duct_network`, `test_duct_design_engine`, `test_supply_return_network` |
| 7 | `EquipmentSelectionRequest` → `EquipmentSelectionResult` / `ConfirmedSelection` (`equipment_selection/`) | positive finite ESP + traceable source; phase filter; system match on confirm | `ConfirmedSelection` schema v2 (`persistence.py`) | `test_equipment_selection_engine`, `test_phase3_persistence`, `test_missing_esp_is_unavailable` |
| 8 | (x,y) → `IndoorUnitPlacement` in `room.indoor_units` (`room_designer.py`) | `__post_init__` (id/method/verified); footprint inside room; no overlap | `Room.to_dict` (`indoor_unit_id`, `placement_verified`) | `test_room_component_placements`, `test_phase12_ui_workflow` |
| 9 | selected component → `placement_verified=True` (`room_designer.confirm_indoor_unit_location`) | requires selection + valid geometry + explicit user confirmation | persisted in `Room.to_dict` | `test_phase12_ui_workflow`, `test_p3_canonical_placement_integrity` |
| 10 | item mapping → allocation dict; `AirflowAllocationRecord` (`airflow_utils.py`, `integration/airflow_allocation.py`) | `validate_room_airflow_allocations` (dupes, missing, positive finite, total≤equipment) | `AirflowAllocationRecord.to_dict`/`from_dict` | `test_airflow_allocation_contract`, `test_p42_multi_room_airflow_allocation` |
| 11 | `DiffuserSelectionRequest` → `DiffuserSelectionResult` (`diffuser_selection/`) | `_validate_request` (ids, positive flows, type, pressure basis); canonical-ready gate | `as_dict` + `input_fingerprint`/`dependency_status` | `test_phase4_diffuser_selection`, `test_diffuser_signature_contract` |
| 12 | geometry + spec + qty → `room.diffusers` (`room_designer.auto_distribute_diffusers`) | unit confirmed; geometry valid; valid spec/qty; placement success | `Room.to_dict` diffusers incl. option key + operating-point signature | `test_phase12_ui_workflow`, `test_diffuser_placement_returns` |
| 13 | index + (x,y) → `LayoutValidationResult` (`room_designer.move_diffuser_to`) | index bounds; `validate_diffuser_layout` (clearance, spacing, inside room) | same as stage 12 | `test_room_designer_undo`, `test_diffuser_rule_adjustments` |
| 14 | candidate + airflow + mounting height → screening dict / `ThrowDecision` (`air_distribution/selection.py`, `room_designer_engineering.py`) | finite airflow; known family/neck; finite positive target velocities | stored in layout snapshot (`throw_basis`, signature) | `test_air_distribution_engine`, `test_air_distribution_selection_validation` |
| 15 | geometry + placements → `coverage_status="not_calculated"` (`room_designer.py:3304`) | none — ADPI/coverage intentionally **not computed** | persisted key + explicit notice | `test_room_designer_engineering` |
| 16 | relationships + rooms + components + networks → `IntegrityValidationReport` (`integration/referential_integrity.py`) | `validate_project_relationships` (dupe ids, exclusivity, cross-existence, CAD scope) | `project.relationships` (schema v9) | `test_p2_referential_integrity`, `test_p2_relationship_contract` |
| 17 | nodes/segments/obstacles → `SpatialRoutingResult` (`duct_design/routing/spatial_router.py`) | obstacle inflation + clearance; A* orthogonality; intersection check | in `engineering_data.duct_design.result_snapshot` | `test_spatial_duct_router`, `test_project_snapshot_spatial_routing` |
| 18 | `RoundDuctInput` + options → `RoundDuctResult` (`duct_design/round.py`, `target_friction.py`) | `validate_round_options` (finite positives, diameter bounds) | in `EngineeringCalculationResult` | `test_duct_design_round`, `test_target_friction` |
| 19 | `FittingInput` + geometry → `FittingLossResult` / `FittingCoefficient` (`duct_design/fitting/engine.py`) | geometry/density consistency; ASHRAE applicability limits | in result snapshot | `test_fitting_dynamic_losses`, `test_automatic_ashrae_fitting_resolution` |
| 20 | `DuctNetwork` + result → `CriticalPathAnalysisResult` (`network/pressure_analysis.py`) | finite losses; positive airflow; connected acyclic topology | `EngineeringCalculationResult.critical_path` | `test_critical_path_pressure`, `test_fan_pressure_critical_paths` |
| 21 | network + options + fittings + fan → `EngineeringCalculationResult` (+`FanPressureResult`) (`orchestrator.py`, `fan/engine.py`) | unique segment ids; no ΣK double-count; consistent air density | JSON snapshot + SHA-256 fingerprint | `test_fan_static_pressure`, `test_fan_boundary_inventory` |
| 22 | `required_esp` (+source) → `EquipmentSelectionResult` (`equipment_selection/engine.py`) | ESP finite/positive + traceable; capacity/airflow/ESP ≥ required | `project.selections`; ESP provenance normalised | `test_missing_esp_is_unavailable`, `test_equipment_selection_characterization` |
| 23 | room data → `validation_status` + messages (`room_engineering/validation.py`) | load/airflow consistency, design-condition bounds, source traceability | in `engineering_data.room_engineering` | `test_phase2_room_engineering`, `test_phase3_phase2_integration` |
| 24 | project document → migrated + validated document (`project_persistence.py`) | `validate_project_document` (non-finite geometry, dupe ids, provenance, vertices) | `.ductdx` JSON schema v9 + `_migrate_*` | `test_project_persistence_migrations`, `test_p4_ashrae_save_reopen` |
| 25 | stored project document (no recalculation) → report rows / exports (`project_reporting.py`, `report_builder.py`) | validates the document before rendering | exports to file (not stored back) | `test_project_reporting`, `test_report_missing_esp` |
| 26 | export request + services → `ProjectCadExportExecutionResult` / DXF (`integration/project_cad_export_service.py`) | readiness/context/routing gates; `*BlockedError` on failure | DXF to disk; validation state in `p4_state`/`unified_dependencies` | `test_project_cad_export_service`, `test_project_cad_export_validation` |

---

## B. Indoor Unit → Duct → Diffuser integration

All identity contracts are present, explicit (never inferred from coordinate proximity) and
persisted.

| Contract | Where defined | Where enforced / consumed |
| --- | --- | --- |
| `indoor_unit_id` | `entity_identity.py` `ensure_indoor_unit_ids`; `room_designer.py` `IndoorUnitPlacement` | `integration/project_relationships.py` (`ROOM_INDOOR_UNIT`, `OUTDOOR_INDOOR_UNIT`); equipment-cart link in `main.py` |
| `component_id` | `project_components.py` `OutdoorUnitPlacement.component_id` | `integration/project_relationships.py` |
| `connected_indoor_unit_ids` | `project_components.py` | `integration/equipment_cart_integration.py`, `integration/referential_integrity.py` |
| `project_room_id` / `canonical_room_id` | `integration/project_room_service.py` `ProjectRoom`; `room_designer.py` Room | `integration/cad_room_studio_dialog.py`, `RoomDesignerDialog` |
| `placement_verified` / `placement_method` | `room_designer.py` `IndoorUnitPlacement` | cleared on drag/rotation; required by diffuser-distribution gate |
| terminal identity | `duct_design/network/models.py` `DuctTerminal.terminal_id` (required) | uniqueness enforced in `ProjectRelationshipRegistry._validate_unique` |

Verification results:

- **Every diffuser/terminal belongs to a room via an explicit ID.** `RelationshipType.ROOM_TERMINAL`
  requires `room_id` + `terminal_id`; `integration/diffuser_terminal_mapping.py`
  `map_supply_placement_to_terminal` takes `project_room_id` as a mandatory argument. No
  coordinate-proximity association exists. **PASS**
- **Room Designer → P4 terminal handoff is wired to production.** `main.py`
  `_calculate_p4_diffuser_for_system` passes canonical placement IDs into
  `run_room_diffuser_selection`, builds explicit `ROOM_TERMINAL`/`TERMINAL_NETWORK` relationships,
  and `reconcile_placement_mappings` prunes stale mappings when a diffuser moves or is deleted.
  **PASS — UPDATED** (the 2026-12-23 audit listed this as blocked; the production caller now exists).
- **Terminal identities are unique and stable** (UUID hex, immutable). **PASS**
- **Save/reopen preserves the relationship graph.** `main.py` serialises
  `project_relationships.to_dict()`; `project_persistence.py` `restore_project_relationships`
  validates it on load. **PASS**
- **Equipment / diffuser / topology change invalidates downstream results.**
  `integration/p4_dependency_coordinator.py` exposes `invalidate_for_equipment_change`,
  `invalidate_for_indoor_unit_placement_change`, `invalidate_for_diffuser_change`,
  `invalidate_for_network_change`, `invalidate_for_cad_change`, … each keyed by
  `input_fingerprint` / `result_fingerprint` / a monotonically increasing revision
  (`integration/dependency_invalidation.py`), and these are called from the production UI handlers in
  `main.py` (room-designer drag, network edits, CAD import, equipment selection). **PASS**

---

## C. Engineering calculations — implementation and applicability

| Calculation | Implementation | Reference basis | Applicability / limitation |
| --- | --- | --- | --- |
| Airflow allocation | `airflow_utils.py`, `integration/airflow_allocation.py` | continuity | ✅ used for sizing & diffuser allocation |
| Diffuser throw | `air_distribution/selection.py` screening | ASHRAE jet model | 🟡 screening estimate, not certified |
| Terminal velocity | `diffuser_selection/service.py` | neck/face area × flow | ✅ from catalog geometry |
| Face / neck velocity | `diffuser_calculator.py` | catalog neck size | ✅ |
| Pressure drop | `diffuser_calculator.py` + performance range guard | Al-Andalosia 2026 catalog | ✅ out-of-range results withheld (`in_range=False`) |
| Noise criteria | `diffuser_calculator.py` (`NC`) | catalog NC data | ✅ where catalog supplies it |
| Diffuser spacing | `room_designer.py` `auto_distribute_diffusers` | equal-spacing heuristic | 🟡 spacing heuristic, not ADPI |
| Room distribution | `room_designer.py` geometry adapter | geometric screening | ⛔ ADPI not calculated |
| Duct friction loss | `duct_design/round.py`, `target_friction.py` | Darcy-Weisbach / equal-friction | ✅ |
| Fitting losses | `duct_design/fitting/engine.py` | ASHRAE Duct Fitting Database (bundled sqlite) | ✅; applicability kept **provisional** on purpose |
| Critical path | `duct_design/network/pressure_analysis.py` | longest source→terminal path | ✅ |
| Total system pressure | `duct_design/orchestrator.py`, `fan/engine.py` | sum of friction + fitting + terminal | ✅ |
| ESP compatibility | `equipment_selection/engine.py` | manufacturer published ESP | ✅ requires documented ESP |
| ADPI | — | — | ⛔ **not implemented** — must not be claimed |

Critical honesty checks (all satisfied):

- Preliminary geometric screening is **not** labelled as room airflow simulation, and **ADPI is not
  claimed** anywhere (`room_designer.py` `coverage_status=not_calculated`; UI notice).
- Manufacturer performance data is read from the catalog — none is invented in code.
- The **updated Al-Andalosia 2026 catalog is the current company-specific source**
  (`catalog/al_andalosia_2026.py`, `catalog/manufacturers/al_andalosia/2026/*`). The original
  34-PDF manufacturer archive is **not present in the repository**; per-file PDF page-level
  verification is therefore **incomplete** (`docs/ANDALOSIA_DIFFUSER_CATALOG_VERIFICATION.md`).
- Fitting applicability is intentionally **provisional** (`CoefficientValidity.PROVISIONAL`), matching
  review decision `2d4839a`. This is why the obsolete
  `fix/ashrae-fitting-traceability` branch must **not** be merged (see the branch audit).

---

## D. Result summary (distinguishing the required categories)

- **Fully implemented & connected:** stages 1, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 16, 18, 19, 20, 21,
  22, 23, 24, 25 (20 of 26).
- **Implemented, connected, preliminary (correctly labelled):** stages 12, 14, 17, 26.
- **Explicitly not calculated (correctly disclosed):** stage 15 (room coverage / ADPI).
- **Preliminary calculation only:** diffuser throw/spacing screening; spatial routing.
- **Not connected to the app workflow by design:** stage 2 auto room-detection front-end.
- **Insufficient source data:** manufacturer page-level probe verification (archive unavailable).
- **Not verified at this stage:** none additional — every stage above is backed by source and by the
  passing test suite (see the release report for counts).

## E. Cross-references

`docs/engineering/FINAL_ENGINEERING_INTEGRATION_AUDIT.md` (superseded where noted),
`docs/engineering/INDOOR_UNIT_AND_DIFFUSER_PLACEMENT_RECOVERY.md`,
`docs/engineering/STAGE13_ACCEPTANCE_AUDIT.md`,
`docs/P3_CANONICAL_PLACEMENT_INTEGRITY.md`, `docs/ASHRAE_FITTING_DATABASE.md`,
`docs/ANDALOSIA_DIFFUSER_CATALOG_VERIFICATION.md`, `docs/FITTING_DYNAMIC_LOSS_AUDIT.md`.
