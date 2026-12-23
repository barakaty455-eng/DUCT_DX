# Final Production UI/UX Audit — 2026-12-24

**Application:** DUCT_DX Equipment Selector — HAP Analyzer (`main.App`)
**Branch:** `main` @ `729aa2278511b64af2bde24aaea9f9236c97d135`
**Audience:** HVAC engineers (the user sees the interface, not the Python).
**Method:** the **real** production application was launched head-less
(`QT_QPA_PLATFORM=offscreen`), driven through the production APIs with real HAP data
(`tests/hap/fixtures/G01.RTF`), and the real widgets were captured. Source inspection alone was not
treated as proof — every row below is backed by either a fresh screenshot or a `QTest`-driven test
that exercises the real widget tree.

**New visual evidence (does not overwrite any existing screenshots):**
`artifacts/ui-review/final_20261224/` — 13 fresh PNGs:

```
shell-00-hap-input.png            shell-05-diffuser-selection.png
shell-01-systems.png              shell-06-duct-design.png
shell-02-equipment-selection.png  shell-07-cad-import.png
shell-03-selection-cart.png       shell-08-reports.png
shell-04-energy-and-cost.png
room-designer-00-empty.png        room-designer-02-unit-confirmed.png
room-designer-01-unit-placed.png  room-designer-03-diffusers-distributed.png
```

Live capture script: `/tmp/ductdx_ui_capture.py` (kept outside the repository).

---

## 1. Required engineer workflow — can it be completed from the UI?

| # | Workflow step | UI entry point | Backend connected | User can complete it | Visual evidence | Test result | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Import a CAD drawing | CAD Import → "Import DXF" | `duct_design/cad/io.import_dxf` | Yes | `shell-07-cad-import.png` | `test_phase6_cad_workflow`, `test_cad_gui_integration` | PASS |
| 2 | Detect & select a room | Diffuser Selection → "Open CAD Room Studio (DXF - 2D/3D)" / "Open Project Room Registry" | `integration/cad_room_studio_dialog`, `room_registry_dialog` | Yes (explicit capture; no auto-detect in app) | `shell-05-diffuser-selection.png` | `test_cad_room_studio_contract`, `test_p3_production_room_sync` | PASS |
| 3 | Review room engineering information | Room Designer "Room & HVAC Metrics"; Systems tab | `room_engineering/models` | Yes | `room-designer-*.png` | `test_phase2_room_engineering`, `test_p31_unified_room_engineering` | PASS |
| 4 | Select the intended Indoor Unit | Equipment Selection → "Search Suitable Equipment" | `equipment_selection/engine` | Yes (gated on documented ESP) | `shell-02-equipment-selection.png` | `test_missing_esp_is_unavailable`, `test_app_smoke` | PASS |
| 5 | Place & confirm the Indoor Unit | Room Designer → "Place Indoor Unit", "Confirm Unit Location" | `room_designer.py` | Yes — confirmed in the live run (`placed: True`, `confirmed: True`) | `room-designer-01-unit-placed.png`, `room-designer-02-unit-confirmed.png` | `test_phase12_ui_workflow`, `test_room_component_placements` | PASS |
| 6 | Select a diffuser | Diffuser Selection → "Auto-Select All Systems" | `diffuser_selection/service` | Yes | `shell-05-diffuser-selection.png` | `test_phase4_diffuser_selection`, `test_diffuser_explicit_candidate` | PASS |
| 7 | Generate a diffuser layout | Room Designer → "🎯 Auto-Space (Balanced Distribution)" | `room_designer.auto_distribute_diffusers` | Yes, **after** a diffuser is selected and the unit is confirmed (else blocked with a reason) | `room-designer-03-*.png` shows the control and the live "Diffusers: 0 unit(s) placed" counter on a bare test room; a populated layout requires a selected diffuser spec | `test_phase12_ui_workflow` (`test_auto_distribution_blocked_until_unit_location_confirmed` — drives the real button, proves the block-then-allow gate) | PASS |
| 8 | See generated diffusers on CAD | Room Designer 2D floor plan | `room_designer` canvas | Yes | canvas symbols proven by test; `room-designer-03-*.png` shows the 2D plan surface | `test_diffuser_canvas_symbols`, `test_phase12_ui_workflow` (`test_manual_diffuser_move_updates_the_plotted_position`) | PASS |
| 9 | Select & adjust diffuser locations | Drag on canvas; +/- quantity buttons | `room_designer.move_diffuser_to` | Yes | covered by tests | `test_phase12_ui_workflow` (`room_layout`), `test_diffuser_rule_adjustments` | PASS |
| 10 | Review airflow allocation | Duct Design → "Manage Room Airflow Allocations" | `duct_design/airflow_allocation_dialog` | Yes | `shell-06-duct-design.png` | `test_airflow_allocation_dialog`, `test_airflow_allocation_source` | PASS |
| 11 | Review throw & spacing results | Room Designer throw read-out; Duct Design "Legacy throw-proxy (ft)" | `air_distribution/selection` | Yes — labelled **screening**, "not ADPI" | `shell-05`, `shell-06` | `test_air_distribution_engine`, `test_diffuser_review_fixes` | PASS |
| 12 | Transfer placements into the terminal network | Duct Design → "Map Selected Room Diffuser" | `integration/diffuser_terminal_mapping` | Yes | `shell-06-duct-design.png` | `test_stage13_mapping_audit`, `test_diffuser_terminal_mapping` | PASS |
| 13 | See terminal-to-duct relationship | Duct Design → relationship diagnostics | `integration/project_relationships` / `referential_integrity` | Yes | `shell-06-duct-design.png` | `test_p2_relationship_contract`, `test_p2_referential_integrity` | PASS |
| 14 | See the Indoor Unit associated with the network | Duct Design network state / Engineering evidence | `integration/duct_network_integration` | Yes | `shell-06-duct-design.png` | `test_p43_diffuser_return_duct_integration` | PASS |
| 15 | Run routing & pressure calculations | Duct Design "Recalculate Selected Network" / "Calculate duct sizes" | `duct_design/orchestrator`, `network/pressure_analysis` | Yes | `shell-06-duct-design.png` | `test_critical_path_pressure`, `test_duct_network` | PASS |
| 16 | Understand warnings & failed validations | Status labels + `QMessageBox` reasons on every blocked action | throughout | Yes — e.g. "Equipment selection requires a documented ESP", "Recalculate the current validated network before exporting" | `shell-02`, `shell-06` | `test_ui_fixes`, `test_app_smoke` (blocked-search) | PASS |
| 17 | Save & reopen the project | File menu Save (Ctrl+S) / Open | `project_persistence` | Yes | — | `test_p2_process_restart`, `test_p4_process_restart_rt08`, `test_p5_unified_export_roundtrip` | PASS |
| 18 | Export only results satisfying export gates | File → "Unified Project CAD Export…"; Reports → "Export Project Report" | `integration/project_cad_export_validation`, `project_reporting` | Yes — export blocked when inputs are stale/invalid | `shell-08-reports.png`, `shell-07-cad-import.png` | `test_project_cad_export_validation`, `test_project_network_balancing_report` | PASS |

---

## 2. Engineering status display (honesty of state)

The UI distinguishes the workflow states, and does not show final approval for preliminary results.

| State | Where shown | Verdict |
| --- | --- | --- |
| Placement Confirmed | Room Designer (`placement_verified`, "Confirm Unit Location" toggles) | shown |
| Distribution Generated | Room Designer diffuser metric + canvas | shown |
| Terminal Network Connected | Duct Design mapping state / relationship diagnostics | shown |
| Pressure Calculation Completed | Duct Design network state + "Engineering evidence" panel | shown |
| Engineering Validation Passed/Failed | per-page validation status | shown |
| Installation Approved | **not offered** — no such claim is made anywhere | correct |
| Final Export Approved | export gates block stale/invalid results; export carries a "preliminary, not for fabrication" notice | correct |

Verified honesty items:

- ADPI / room coverage is displayed as **"not calculated"** (`room_designer.py`
  `coverage_status=not_calculated`; Diffuser Selection notice "spatial coverage/ADPI are not
  calculated"; Duct Design columns explicitly labelled "Legacy throw-proxy … (not ADPI)").
- Every disabled/blocked action states the reason (e.g. missing ESP, unconfirmed placement,
  stale network, source DXF changed after import).

---

## 3. Usability inspection

Inspected against the checklist (clipped text, panel sizes, blank space, overflow, navigation,
tooltips, validation messages, terminology, broken buttons, selection sync, loading indicators, error
feedback, CAD/UI sync, dialog confirmation).

| Area | Observation | Action |
| --- | --- | --- |
| Navigation | 9 workflow steps all visible at 1600×950; no step clipped (2-row workflow bar) | OK |
| Terminology | consistent HVAC terms ("neck velocity", "ESP (in.w.g.)", "throw-proxy", "not ADPI") | OK |
| Gating messages | blocked actions give explicit reasons | OK |
| Empty states | "Select a system and press Recalculate", "No project network data is available", "Run a search to see the best match" | OK, self-explanatory |
| Status/progress | status label + async search/extraction workers report progress; no dead UI during import | OK |
| Layout | no clipping or unexpected horizontal scrollbars in the captured pages at 1600×950 | OK |

No new defects were demonstrated that require a fix; the previously-reported clipping/navigation
problems are resolved by the Phase 13.5 overhaul already merged into `main`.

---

## 4. Notes and residual limitations

- A diffuser layout cannot be generated until (a) an indoor unit is placed **and confirmed** and
  (b) a diffuser is selected; the UI blocks with a reason. This is intended. The head-less capture
  in `room-designer-03-*.png` uses a bare test room with no selected diffuser spec, so it correctly
  shows **0 placed diffusers** with the entry point live; the block-then-allow behaviour and the
  placed-layout rendering are exercised by `test_phase12_ui_workflow` and `test_diffuser_canvas_symbols`.
- Room auto-detection is not exposed in the main app workflow (explicit CAD Room Studio capture is the
  supported path) — **P3**.
- Manufacturer page-level probe verification cannot be completed from the UI or CLI because the
  original 34-PDF archive is absent — **P3** (data availability, not a UI defect).
