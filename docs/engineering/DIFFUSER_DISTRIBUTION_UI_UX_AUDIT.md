# Diffuser Distribution — Production UI/UX Audit

**Phase 12 — Production UI/UX Audit and Complete User Workflow**

| | |
|---|---|
| Date | 2026-12-23 |
| Application | Duct DX Equipment Selector (PySide6 / Qt6 desktop) |
| Audit branch | `fix/review-findings-and-tabs-ui` (not merged to `main`) |
| Runtime | Python 3.12.8, PySide6 6.11.2, pytest 9.2.0 |
| GUI platform | `QT_QPA_PLATFORM=offscreen` (headless capture + real `QTest` interaction) |
| Evidence | `artifacts/ui-review/phase12/` (new), `artifacts/ui-review/after/` (existing) |

## 1. Purpose and method

DUCT_DX is used by HVAC engineers through the graphical interface. A capability is
considered complete only when an engineer can reach it, understand it and use it from
the running application — not merely because a service, class or unit test exists.

This audit therefore:

1. Launched the **real application** (`python main.py`) and inspected the production
   widget tree — the same `QMainWindow`, `QStackedWidget` pages and dialogs a user sees.
   No demonstration/sandbox UI was created.
2. Drove **real widgets with real signals** through `QTest` in
   [test_phase12_ui_workflow.py](file:///home/ali/Documents/DUCT_DX/tests/test_phase12_ui_workflow.py)
   (button enablement, confirmation state, blocked-operation dialogs, manual placement).
3. Captured screenshots of the running application into
   `artifacts/ui-review/phase12/` (existing evidence was not overwritten).
4. Ran the focused UI suite and the **full local regression suite**.

Results in this document are separated into *GUI interaction* evidence (a real user
action on a real widget) and *backend/contract* evidence (service-level tests). Per the
phase rules, backend tests are **not** counted as UI acceptance.

## 2. Workflow stage matrix

Status legend: **Fully usable** · **Usable with limitations** · **Backend exists but UI
disconnected** · **UI exists but backend incomplete** · **Missing** · **Not verified**.

| # | Workflow Stage | UI Entry Point | User Action | Backend Connected | Visual Verified | Test Result | Status |
|---|---|---|---|---|---|---|---|
| 1 | Import a CAD drawing | Left nav **CAD Import** page; **Open CAD Room Studio** (Diffuser Selection) → stage "1/3 Import CAD" | Choose a `.dxf` file; confirm units/source | `duct_design.cad.io.import_dxf`, shared `CadImport` with SHA-256 source identity | Yes — `phase12/shell-07-cad.png`, `after/07-cad-room-studio-dialog.png` | `test_cad_qt_page_status.py`, `test_cad_gui_integration.py` (GUI) | Fully usable |
| 2 | Detect and select a room | CAD Room Studio stage "2/3 Edit doors…" → canonical room acceptance | Review detected boundary, accept/edit, assign to canonical project room | `integration/cad_room_synchronization.py`, `ProjectRoomService` | Yes — `after/07-cad-room-studio-dialog.png` | `test_cad_room_studio_contract.py` (GUI) | Fully usable |
| 3 | Review room engineering data | Diffuser Selection → **Open Project Room Registry** | Open registry dialog; inspect canonical rooms, HAP mappings, provenance, approval, stale flags | `ProjectRoomService`, `room_registry` dialog | No (not captured this run) | `test_room_registry_dialog.py` (GUI) | Usable with limitations |
| 4 | Select the correct Indoor Unit | Left nav **Equipment Selection** page → **Selection Cart** | Search catalog, set margins, add the chosen Indoor Unit to the cart | `equipment_selection.EquipmentSelectionService` | Yes — `after/02-equipment*.png`, `after/03-cart.png` | `test_p41_equipment_cart_integration.py` (contract/GUI) | Fully usable |
| 5 | Place the Indoor Unit manually / automatic suggestion | Room Designer toolbar **Place Indoor Unit** on the floor plan | Click to place; select and drag to move | `PlanView.add_indoor_unit_at` (`placement_method` supports `manual`/`automatic`) | Yes — `phase12/room-designer-2d.png` | `test_phase12_ui_workflow.py::test_confirm_unit_button_enabled_only_after_indoor_unit_selected` (GUI) | Usable with limitations — manual placement works; no dedicated "auto-suggest" control is exposed |
| 6 | Confirm its location | Room Designer **Confirm Unit Location** button | Press confirm; a `QMessageBox.question` records the choice | `RoomDesignerDialog.confirm_indoor_unit_location` → `placement_method="manual"`, `placement_verified=True` | Yes — `phase12/room-designer-2d.png` | `test_phase12_ui_workflow.py::test_confirming_unit_location_records_then_move_clears_it` (GUI) | Fully usable |
| 7 | Select a diffuser model | Diffuser Selection → application / type / candidate combos | Pick application, type and a candidate from the combo | `diffuser_calculator`, Al-Andalosia 2026 catalog | Yes — `phase12/diffuser-after-1366x768.png`, `after/05-diffusers.png` | `test_diffuser_page_controls.py` (GUI), `test_phase4_diffuser_selection.py` | Fully usable |
| 8 | Generate a diffuser layout | Diffuser Selection **Recalculate** / **Auto-Select All Systems**; Room Designer **Auto-Space** | Press recalculate or auto-space | `PlacementEngine.place_diffusers` (geometry placement only) | Yes — `after/05-diffusers.png` | `test_phase12_ui_workflow.py::test_auto_distribution_blocked_until_unit_location_confirmed` (GUI) | Usable with limitations — geometry placement only; result is `PRELIMINARY`, ADPI/coverage not calculated |
| 9 | View all diffuser locations on the drawing | Room Designer 2D plan (`PlanView`); Diffuser Selection **floor-plan canvas** | Inspect plotted diffuser symbols and throw proxies | `symbols.qt_render`, `DiffuserCanvas` | Yes — `phase12/room-designer-2d.png`, `phase12/diffuser-after-1366x768.png` | `test_diffuser_canvas_symbols.py` (GUI) | Fully usable |
| 10 | Move / rotate a diffuser | Room Designer 2D plan | Select and drag to move; press **R** to rotate 90°; `Delete`/right-click to remove | `PlanView.move_diffuser_to`, `rotate_selected_component` | Yes — `phase12/room-designer-2d.png` | `test_phase12_ui_workflow.py::test_manual_diffuser_move_updates_the_plotted_position` (GUI) | Fully usable |
| 11 | Review airflow allocation | Diffuser Selection airflow card; P4 workspace **Manage Room Airflow Allocations** | Inspect per-unit CFM; edit room allocations | `airflow_utils`, `integration/duct_network_integration.py` | Partial — `phase12/diffuser-after-1366x768.png` (empty state) | `test_p42_multi_room_airflow_allocation.py`, `test_diffuser_ui_state_sync.py` | Usable with limitations |
| 12 | Review spacing and throw screening | Diffuser Selection metrics card — "Legacy T50-proxy/L Screening" | Read the screening band and evidence banner | `ui_shell.format_t50_screening`, `diffuser_calculator` | Yes — `after/05-diffusers.png` | `test_diffuser_page_controls.py` (GUI) | Usable with limitations — screening only; terminal-velocity basis and ADPI explicitly unverified |
| 13 | Transfer diffuser placements into the P4 terminal network | CAD Room Studio save → cart `cad_room_data`; then P4 workspace **Confirm Selected CAD Mapping** / **Map Selected Return Grille** | Save layout; then explicitly map terminals in the P4 workspace | `ProjectRoomService.record_dependency("diffuser")`, `integration/cad_p4_application.py` | No (not captured this run) | `test_cad_p4_application_integration.py`, `test_project_network_workspace.py` | **Backend exists but UI disconnected** — the Studio diffuser layout is **not** auto-converted into P4 terminal-network relationships; an explicit mapping step is required |
| 14 | Review terminal-to-duct / equipment relationships | Duct Design → project network workspace tree | Expand TOPOLOGY / MAPPING / REVIEW REQUIRED nodes | `duct_design/project_network_workspace.py` | Yes — `after/06-duct-design-project-networks.png` | `test_project_network_workspace.py` (GUI) | Fully usable |
| 15 | Run duct routing and pressure calculation | Duct Design **Calculate Manual Network**; P4 **Recalculate Selected Network** | Press calculate / recalculate | `duct_design` sizing + pressure engine | Yes — `after/06-duct-design-manual-network-advanced.png` | `test_duct_catalog_fitting_integration.py` | Usable with limitations |
| 16 | Review engineering warnings and validation | Duct Design `engineering_status` label; status bar; room `engineering_status="PRELIMINARY"` | Read status text and warnings | `room_designer_engineering`, `engineering_status` labels | Yes — `after/06-duct-design.png` | `test_phase12_ui_workflow.py` blocked-message tests (GUI) | Usable with limitations — status wording distinguishes PRELIMINARY vs approved, but see §4 |
| 17 | Save the project and reopen it | File menu → Save / Open; project persistence | Save project, close, reopen | `project_persistence.save_project` / `load_project` | No (not captured this run) | `test_p4_ashrae_save_reopen.py`, `test_project_persistence_migrations.py` | Usable with limitations |
| 18 | Export only valid and approved results | Left nav **Reports** page; **Export Manual Network Report** | Choose format, export | `report_builder`, `integration/project_cad_export.py` | Yes — `after/08-reports.png` | `test_p52_project_cad_export.py` | Usable with limitations |

## 3. UI control audit

Every control below invokes a production service (no mock/placeholder behaviour was found
in the shipped widgets).

- **Buttons** — Workflow step buttons (`app.step_btns`) invoke `go_page`; Diffuser buttons
  (`diff_recalc_btn`, `diff_auto_btn`, `diff_apply_fallback_btn`, `btn_open_cad_room_studio`,
  `btn_open_room_registry`) invoke their respective production handlers. A static guard,
  [test_qt_button_signal_paths.py](file:///home/ali/Documents/DUCT_DX/tests/test_qt_button_signal_paths.py),
  asserts no `clicked` signal is bound to an optional/absent slot.
- **Prerequisite gating** — `btn_confirm_unit` is disabled until an Indoor Unit is placed;
  `btn_apply` in the Room Designer stays disabled with an explanatory tooltip until a
  candidate, throw basis and at least one supply diffuser exist. P4 workspace buttons
  (`Confirm Selected CAD Mapping`, `Recalculate Selected Network`, …) stay disabled until a
  tree selection exists.
- **Room / equipment synchronization** — the Diffuser page keeps the active system in
  `diff_sys_combo` in sync with the cart; candidate combos are cleared and repopulated when
  the system changes (`test_diffuser_ui_state_sync.py`).
- **CAD symbol synchronization** — `DiffuserCanvas.positions` / `cad_room` are updated from
  the same payload that feeds the plan view, so plotted symbols track the saved layout
  (`test_diffuser_canvas_symbols.py`).
- **Dialog confirmation updates project state** — confirming the Indoor Unit records
  `placement_verified=True`; saving the Studio writes `item["cad_room_data"]`,
  `diffuser_selection` and the `diffuser` dependency inside a
  `project_room_service.transaction()` (rollback on cancel).
- **Failure explanations** — blocked operations raise explicit messages (see §4 and §5).
- **Loading without freezing / worker lifecycle** — diffuser calculation is dispatched to a
  `QThread`; `_active_threads` / `_background_threads` and an `_shutdown_requested` guard
  prevent background callbacks from touching destroyed windows (`test_qthread_lifecycle.py`).
- **No hidden functionality presented as available** — controls that cannot yet run (VCD /
  RVCD / access-door options) are gated by `SHOW_PHASE2_DUCT_OPTIONS` and are hidden rather
  than shown dead.

## 4. Engineering status semantics

The interface distinguishes engineering maturity rather than showing a single "success"
state. Verified mapping:

| Concept | Where it appears | Evidence |
|---|---|---|
| Placement Confirmed | Room Designer — `placement_verified` drives `btn_confirm_unit`; move clears it | GUI test, §2 #6 |
| Distribution Generated | Diffuser result panel after `place_diffusers`; `engineering_status="PRELIMINARY"` | `room_designer.get_result_data` |
| Terminal Network Connected | P4 workspace TOPOLOGY / MAPPING tree | `after/06-duct-design-project-networks.png` |
| Pressure Calculation Completed | Duct Design `engineering_status` label; P4 balancing table | `after/06-duct-design-manual-network-advanced.png` |
| Engineering Validation Passed | Room `apply_blockers`, layout/return validation warnings | `room_designer_engineering` |
| Final Export Approved | Reports page + `diffuser_selection["success"]` gate | `after/08-reports.png` |

Confirmed behaviour: a passed *preliminary geometry screen* is **never** presented as an
approved engineering result — `engineering_status` is pinned to `"PRELIMINARY"` and
`coverage_status` to `"not_calculated"`, with an explicit note that "Spatial jet
trajectory, ADPI, and room coverage are not calculated by this workflow."

Blocked-operation reasons are shown verbatim, for example:

- "Indoor Unit location not confirmed — Place and confirm the selected Indoor Unit
  location before automatic diffuser distribution."
- Room Designer apply tooltip: "Cannot save layout: No diffuser candidate is selected. No
  valid manufacturer or ASHRAE 50 fpm throw is available. At least one supply diffuser
  must be placed."
- Diffuser page with an empty cart: "No systems in the cart…" and "…an active system…"
  (see `test_phase12_ui_workflow.py`).

## 5. UX findings

### Fixed in this phase

1. **Unnecessary blank result panels.** On the Diffuser Selection page, four bordered result
   cards (`diff_airflow_lbl`, `diff_metrics_lbl`, `diff_return_result_lbl`,
   `diff_rationale_lbl`) rendered as empty boxes before any selection, wasting vertical
   space. All card writes now go through
   [`ui_shell.set_result_card`](file:///home/ali/Documents/DUCT_DX/ui_shell.py) and
   [`ui_shell.set_diffuser_rationale`](file:///home/ali/Documents/DUCT_DX/ui_shell.py),
   which collapse a card while it has no content. Before: `phase12/diffuser-1366x768.png`;
   after: `phase12/diffuser-after-1366x768.png` (cards hidden, no blank panels).

### Reviewed — no change required (measured, not assumed)

1. **"Show Project Sidebar" width** — an automated scan flagged the button as clipped
   (36 px vs 143 px). This is a **false positive**: the toggle uses
   `Qt.ToolButtonIconOnly`, so its 36 px icon-only size is correct.
2. **"Advanced Diagnostics" header** — a scan flagged 296 px vs 310 px. Measured on the
   running app the button width is 296 px with a size hint of 296 px and a text advance of
   286 px, so the label is fully rendered (no elision). **False positive.**

### Deferred / documented (not changed, to avoid redesigning unrelated screens)

- Diffuser geometry distribution remains explicitly a **geometry screen only**; the UI
  states this limitation but a coverage/ADPI path is out of scope for this phase.

## 6. Test results

Focused UI suite (real widgets / signals):

```
tests/test_diffuser_page_controls.py tests/test_diffuser_ui_state_sync.py
tests/test_diffuser_canvas_symbols.py tests/test_room_designer_toolbar.py
tests/test_room_component_placements.py tests/test_cad_room_studio_contract.py
tests/test_qt_button_signal_paths.py tests/test_cad_qt_page_status.py
tests/test_qthread_lifecycle.py tests/test_project_network_workspace.py
tests/test_diffuser_fallback_ui.py tests/test_phase12_ui_workflow.py
=> 103 passed
```

New GUI interaction tests added this phase
([test_phase12_ui_workflow.py](file:///home/ali/Documents/DUCT_DX/tests/test_phase12_ui_workflow.py)):

- Confirm-unit button enabled only after an Indoor Unit is selected.
- Confirming a location records it; moving the unit clears the confirmation.
- Automatic diffuser distribution is blocked until the unit location is confirmed.
- Manual diffuser movement updates the plotted position.
- Auto-select with an empty cart reports the blocked reason.
- Opening the CAD Room Studio without an active system reports the blocked reason.

Full local regression: **2039 passed, 5 skipped** (exit 0).

## 7. Evidence screenshots

All new captures are in `artifacts/ui-review/phase12/` and do not overwrite unrelated
evidence.

| Stage | File |
|---|---|
| Shell pages 0–8 | `shell-00-hap.png` … `shell-08-reports.png` |
| Diffuser page — empty state (before fix) | `diffuser-1366x768.png` |
| Diffuser page — empty state (after fix, no blank cards) | `diffuser-after-1366x768.png` |
| Diffuser page responsive widths | `diffuser-1024x600.png`, `diffuser-1280x720.png`, `diffuser-1600x950.png` |
| Room Designer 2D plan (Indoor Unit + diffusers) | `room-designer-2d.png` |
| CAD Room Studio dialog | `after/07-cad-room-studio-dialog.png` |
| Duct Design / P4 relationships | `after/06-duct-design-project-networks.png` |

Inspection of these images found no missing controls, no clipped content, and legible
status/validation text. Diffuser and Indoor Unit symbols are visible on the plan; P4
terminal-network relationships are visible in the workspace tree.

## 8. Integration gaps (user-facing)

1. **Room Designer → P4 terminal network (stage 13).** The Studio records the diffuser
   layout against the canonical room and a `diffuser` dependency, but does **not** create
   P4 terminal-network relationships. The engineer must open the P4 workspace and map
   terminals explicitly. Backend exists; the automatic UI handoff is disconnected.
2. **Indoor Unit automatic suggestion (stage 5).** `placement_method` supports `automatic`,
   but no UI control exposes an automatic/recommended Indoor Unit placement; only manual
   click-and-drag placement is available.
3. **Automatic diffuser distribution requires a confirmed unit (stage 8).** Auto-distribute
   is intentionally blocked until the Indoor Unit location is confirmed — an engineering
   guard, but a first-time user may only learn this from the warning dialog.

## 9. Acceptance assessment

An HVAC engineer can complete the supported stages from the running interface without
editing project files or touching internal Python code for: CAD import, room detection and
canonical acceptance, equipment selection and cart, manual Indoor Unit placement and
confirmation, diffuser selection and layout generation, on-screen diffuser viewing,
manual move/rotate, airflow and screening review, duct routing/pressure, warnings review,
save/reopen and report export.

Stage 13 (automatic diffuser layout → P4 terminal network) is the one workflow that still
requires an explicit, separate mapping step in the P4 workspace rather than a direct UI
handoff; it is classified **Backend exists but UI disconnected** and is the primary
remaining user-facing integration gap.

*Branch `fix/review-findings-and-tabs-ui` — not merged into `main`.*
