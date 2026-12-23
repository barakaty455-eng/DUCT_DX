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
