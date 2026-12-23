# PHASE 13.5 — Professional UI/UX Overhaul

**HVAC Duct DX — complete desktop application interface improvement**

| Field | Value |
| --- | --- |
| Branch | `ui/phase13-5-professional-overhaul` |
| Baseline commit | `6399f5f` (`stage13/diffuser-terminal-mapping`) |
| Scope | Interface only — no engineering behaviour changed |
| Status | Local verification complete; branch pushed; **no PR, not merged into `main`** |

This document is the PHASE 13.5 deliverable. It records the audit, the shared
design system, the button system, the page-by-page work, the defects found and
fixed, the regression results, the real-GUI acceptance results and the
remaining limitations.

The Stage 13 engineering implementation at `6399f5f` is preserved unchanged.
The only commits on this branch are UI work; `G13.csv` is untouched, no branch
was deleted and no Git history was rewritten.

---

## 1. Complete UI inventory

Every user-facing surface was inspected in the running application (not from
mock widgets).

### Application frame

| Surface | Widget / owner | Notes |
| --- | --- | --- |
| Main window | `main.App` (QMainWindow) | header + workflow bar + splitter(sidebar / stack) + status bar |
| Header | `ui_shell._build_header` | app title, project + stats, sidebar toggle |
| Workflow bar | `ui_shell._build_workflow` | 9 step buttons, 2 rows, `›` separators |
| Navigation sidebar | `ui_shell._build_sidebar` | PROJECT / SYSTEMS sections, HAP list, stats |
| Status bar | `StatusLabel` + `sb_counts` | message + `Systems Loaded · Matched · Cart` |
| Menus / toolbar | `ui_shell._build_menus` | File / Go / Tools / View / Help |
| Content scroll | `ui_shell._scroll` | per-page `QScrollArea` |

### Pages (stack order)

1. HAP Input — `ui_shell._build_hap_page`
2. Systems — `ui_shell._build_systems_page`
3. Equipment Selection — `ui_shell._build_equipment_page`
   * Catalog Search (Legacy / Unconfirmed) tab
   * Engineering Selection (Phase 3) panel — `_build_engineering_selection_panel`
4. Selection Cart — `ui_shell._build_cart_page`
5. Energy & Cost — `ui_shell._build_energy_page`
6. Diffuser Selection — `ui_shell._build_diffuser_page`
7. Duct Design — `duct_design.qt_page.DuctDesignTab`
   * Project Networks (P4) — `duct_design.project_network_workspace.ProjectNetworkWorkspace`
   * Manual Network (Advanced)
   * Independent Sizing
   * Auto Design — `duct_design.cad.qt_page.CadIntegrationPage`
8. CAD Import — `duct_design.cad.qt_page.CadIntegrationPage` (same widget instance)
9. Reports — `ui_shell._build_reports_page`

### Dialogs / popups

| Dialog | Owner |
| --- | --- |
| CAD Room Workspace | `integration.cad_workspace_dialog.CADWorkspaceDialog` |
| Project Room Registry | `integration.room_registry_dialog` |
| Equipment Details | `ui_shell.EquipmentDetailsDialog` |
| Combine Units | `ui_shell.CombineUnitsDialog` |
| Airflow Allocation | `duct_design.airflow_allocation_dialog` |
| Fitting / ASHRAE resolution | `duct_design.fitting.qt_dialog`, `duct_design.routing.ashrae_resolution_dialog` |
| Fan editor | `duct_design.fan.qt_editor` |
| Room Designer toolbar | `room_designer` |
| ESP calculator / manual input | `manual_input` |

Every table, group box, tab bar, action bar, tooltip and status indicator on the
surfaces above was checked for alignment, clipping, crowding, contrast and
functional wiring.

---

## 2. Before / after screenshots

Evidence: `artifacts/ui-review/phase13_5/before/` and `.../after/`.

| Page / surface | Before | After |
| --- | --- | --- |
| HAP Input | `00-hap-1600x950.png` | `00-hap-1600x950.png` |
| Systems | `01-systems-1600x950.png` | `01-systems-1600x950.png` |
| Equipment Selection | `02-equipment-1600x950.png` | `02-equipment-1600x950.png` |
| Equipment (maximised) | `02-equipment-1920x1080.png` | `02-equipment-1920x1080.png` |
| Selection Cart | `03-cart-1600x950.png` | `03-cart-1600x950.png` |
| Energy & Cost | `04-energy-1600x950.png` | `04-energy-1600x950.png` |
| Diffuser Selection | `05-diffusers-1600x950.png` | `05-diffusers-1600x950.png` |
| Diffuser (smaller) | `05-diffusers-1280x720.png` | `05-diffusers-1280x720.png` |
| Duct Design | `06-duct-design-1600x950.png` | `06-duct-design-1600x950.png` |
| Duct (sidebar collapsed) | `06-duct-design-sidebar-collapsed.png` | `06-duct-design-sidebar-collapsed.png` |
| CAD Import | `07-cad-1600x950.png` | `07-cad-1600x950.png` |
| Reports | `08-reports-1600x950.png` | `08-reports-1600x950.png` |
| Equipment Details dialog | `dlg-equipment-details.png` | `dlg-equipment-details.png` |
| CAD Room Workspace dialog | `dlg-cad-room-workspace.png` | `dlg-cad-room-workspace.png` |
| Combine Units dialog | — (not captured in baseline) | `dlg-combine-units.png` |

The screenshots were produced by driving the real `main.App` in an offscreen Qt
platform (`QT_QPA_PLATFORM=offscreen`), navigating every page with
`ui_shell.go_page` and grabbing each widget — not from mock interfaces.

### Observable differences

* **Header / scaffold** — every page now renders a `pageHeader` frame with a
  divider under the title block; the title/subtitle hierarchy is consistent on
  all nine pages.
* **Equipment Selection** — the Catalog Search action bar (Add Selected Row,
  Add Best Match, Combine Units, Export Results) moved from floating *above* the
  tab bar to *inside* the Catalog Search tab, directly under the results table.
* **CAD Import** — `Import DXF`, `Build and calculate mapped network` and
  `Export CAD-derived engineering report` are natural-width, left-aligned action
  buttons instead of full-width banners.
* **Tabs** — one visual language: underline tabs, matching the workflow bar,
  replacing the previous boxed tabs that looked like buttons.
* **Buttons** — one height, one padding, one palette, defined hover / pressed /
  focus / disabled states everywhere (see §4).
* **HAP Input** — the empty preview surface now states what to load and which
  formats are supported instead of a bare “No report loaded”.

---

## 3. Design system specifications

The design system lives in one new module, [`ui_theme.py`](../../ui_theme.py),
and is the single source of truth for the whole application. No page styles
itself independently.

### Colour palette

| Token | Value | Use |
| --- | --- | --- |
| `BG` | `#0B1220` | window / workspace |
| `BG_SOFT` | `#111827` | panels, sidebar, workflow bar |
| `SURFACE` | `#172033` | cards, group boxes, menus |
| `SURFACE_HI` | `#1F2937` | inputs, inactive tabs |
| `BORDER` / `BORDER_STRONG` | `#26344D` / `#33466B` | separators, control outlines |
| `TEXT` / `TEXT_STRONG` | `#E5E7EB` / `#F8FAFC` | body / emphasised |
| `MUTED` / `FAINT` | `#94A3B8` / `#64748B` | captions, disabled icons |
| `BRAND` (`hover`/`pressed`) | `#2563EB` / `#3B82F6` / `#1D4ED8` | primary actions |
| `ACCENT_TEXT` | `#93C5FD` | section headers |
| `SUCCESS` | `#10B981` | suitable / current |
| `WARNING` | `#F59E0B` | stale / caution |
| `DANGER` | `#EF4444` | destructive / blocked |
| `INFO` | `#38BDF8` | informational |
| `DISABLED_BG` / `DISABLED_FG` | `#1B2439` / `#5B6B85` | disabled controls |
| `FOCUS` | `#60A5FA` | keyboard focus ring |

### Typography

| Token | Size | Use |
| --- | --- | --- |
| `FS_BASE` | 12 px | body |
| `FS_SMALL` | 11 px | captions, table text |
| `FS_TITLE` | 18 px | page title |
| `FS_APP` | 20 px | app title |
| `FS_STAT` | 22 px | stat-card value |

Family: `Inter → Noto Sans → DejaVu Sans → Segoe UI`; monospace
`DejaVu Sans Mono → JetBrains Mono` for mapping JSON / debug output.

### Spacing, radius, sizes

* Spacing scale: `SP_XS 4 · SP_SM 8 · SP_MD 12 · SP_LG 16 · SP_XL 24`.
* Radius: `R_SM 4 · R_MD 6 · R_LG 8`.
* Controls: button heights `24 / 28 / 34`, button padding `14`, input height
  `26`, icons `16 / 18 / 24`.

### Component styles

Defined once and reused: **panel** (`QGroupBox`), **card** (`QFrame#card`,
`QFrame#bestCard`), **table** (`QTableWidget` + `QHeaderView::section`),
**input** (`QLineEdit` / `QSpinBox` / `QDoubleSpinBox` / `QComboBox`), **page
header** (`QFrame#pageHeader`), **action bar** (`QFrame#actionBar`), **empty
state** (`QFrame#emptyState` + `#emptyTitle` / `#emptyHint`), **status pill**
(`QFrame#pill[level="ok|stale|error|info|muted"]`), **navigation states**
(`QPushButton#step[current="true"|state="done"|state="error"]`), **dialog
layout** (shared `QDialog` background + button box styling) and **status
indicators** (message colours + pills).

`ui_shell.THEME` is now an alias of `ui_theme.STYLESHEET`, and the previously
duplicated `ui_shell.C_*` colour constants are re-exported from the same tokens,
so the identity cannot drift.

---

## 4. Button system changes

Nine variants are defined in `ui_theme.VARIANTS` and generated uniformly:

| Variant | objectName | Meaning |
| --- | --- | --- |
| Primary | `btnPrimary` | the one main action on a surface |
| Secondary | `btnSecondary` | alternate actions |
| Tertiary | `btnTertiary` | quiet / inline actions |
| Destructive | `btnDestructive` | irreversible actions |
| Success | `btnSuccess` | confirm / add / calculate |
| Warning | `btnWarning` | caution actions |
| Icon | `btnIcon` | icon-only |
| Toolbar | `btnToolbar` | toolbar buttons |
| Bar | `btnBar` | full-width action-bar buttons |

Each variant emits `default`, `:hover`, `:pressed`, `:focus` and `:disabled`
blocks, so the states are guaranteed consistent.

### Backwards compatibility

Existing page markup already used the legacy objectNames `#secondary`,
`#success`, `#danger` and `#warning`. Instead of restyling every page
individually, `_button_qss()` emits those legacy selectors against the *same*
palette as their shared variant (`danger → destructive`, etc.). No page had to
be rewritten to gain consistent buttons.

### Standardised factory

`ui_theme.make_button(text, variant, *, slot, tip, icon, icon_size,
object_name, full_width, small)` creates a button that already belongs to the
system (correct objectName, pointing cursor, minimum height). `apply_variant`
re-styles an existing button onto the system. `ui_shell._btn` now also applies
the standard pointer cursor and minimum height.

### Disabled-state explanations

Requirement: *every disabled action must explain why it is unavailable.*
`ui_theme.set_disabled_reason(widget, reason)` writes the reason to both the
tooltip (prefixed `Unavailable — …`) and the accessible description;
`explain_enabled_state(widget, conditions, messages, order)` enables/disables a
control **and** reports the first failing gate in priority order;
`first_blocking_reason` implements the priority logic.

Applied to the two highest-risk workflows:

* **CAD “Accept selected rooms”** — the accept button now carries the reason for
  the first unmet gate (import a DXF, resolve units, select a room, processing
  in progress, stale source, …).
* **P4 Project Networks** — Confirm/Remove CAD mapping, Map Return Grille, Map
  Room Diffuser, Recalculate Network, Edit Fittings, Select Catalog Fitting,
  Edit Return Airflow and Export Report all explain why they are disabled, both
  before any selection and for each selected topology item.

No button handler was removed or re-pointed; the workflow buttons keep the exact
signal paths the existing regression tests exercise.

---

## 5. Page-by-page improvements

| Page | Change |
| --- | --- |
| **Frame / all pages** | Shared `pageHeader` divider; single tab language; consistent button heights; token-driven colours. |
| **HAP Input** | Report-file group box framed; primary vs secondary buttons distinguished; empty preview now explains what to load and the supported formats. |
| **Systems** | Page header divider; table headers styled by the shared rule. |
| **Equipment Selection** | Action bar moved inside the Catalog Search tab under the results table (was ambiguously floating above the tab bar); BEST MATCH card and tab panel use the shared card/tab styles. |
| **Selection Cart** | Consistent action bar; destructive `Clear Cart` and `Remove Selected` use the destructive/warning variants with confirmation (unchanged behaviour). |
| **Energy & Cost** | Group box + stat cards share the panel/card styles. |
| **Diffuser Selection** | `Recalculate` (primary), `Apply Fallback Layout` (secondary) and `Auto-Select All Systems` (success) are now real button variants instead of tab-styled buttons; room-dimension inputs align on the shared input grid. |
| **Duct Design (P4)** | Two dense button rows retained but every action explains its disabled state; topology tree, evidence panel and balancing table use the shared table/panel styles. |
| **CAD Import** | `Import DXF`, `Build…` and `Export…` are natural-width left-aligned buttons rather than full-width banners; entity group box framed; export button tooltip states the blocking reason. |
| **Reports** | Group boxes framed, actions natural width, page header divider. |
| **Dialogs** | Shared `QDialog` background + standard button box; Combine Units / Equipment Details / CAD Room Workspace reviewed at their real sizes. |

Engineering workflows were preserved: no calculation, gate or ordering was
changed.

---

## 6. Functional issues discovered

| # | Issue | Where | Impact |
| --- | --- | --- | --- |
| U1 | Catalog Search action bar floated above the tab bar, so its four buttons looked like they applied to whichever tab was open. | Equipment Selection | Confusing ownership of actions. |
| U2 | `Import DXF` / `Build…` / `Export…` rendered as full-width banners, dominating the page and burying the real content. | CAD Import | Visual hierarchy inverted. |
| U3 | Tabs were boxed and coloured like buttons, competing with the real buttons. | Equipment, Duct Design | Unclear affordance (“is this a tab or a button?”). |
| U4 | Greyed-out mapping buttons gave no indication of why they were unavailable. | P4 Project Networks | Dead-end controls. |
| U5 | `Accept selected rooms` was disabled with no reason. | CAD Room Workspace | Users could not tell what was missing. |
| U6 | Empty HAP preview showed a bare “No report loaded” in a large void. | HAP Input | No guidance. |
| U7 | Duplicated colour constants and a hand-written style sheet in `ui_shell` were the only theme. | Whole app | Every page risked drifting. |

---

## 7. Root causes and fixes

| # | Root cause | Fix |
| --- | --- | --- |
| U1 | `bar` layout added to `rv` (the parent of `right_tabs`) instead of the Catalog Search tab body `sv`. | Added the action bar to `sv` in `ui_shell._build_equipment_page`. |
| U2 | `layout.addWidget(button)` with no alignment/stretch. | `layout.addWidget(button, 0, Qt.AlignLeft)` + `setMinimumWidth(...)` in `duct_design/cad/qt_page.py`. |
| U3 | A single hand-written `QTabBar` rule in `ui_shell.THEME`. | Underline tab rule in `ui_theme.build_stylesheet()`, matching the workflow bar. |
| U4 | `_show_item_details` called `setEnabled(...)` without a reason. | New `ProjectNetworkWorkspace._set_action_state(button, enabled, reason)` drives every mapping/edit/export action through `ui_theme`. |
| U5 | `accept_button.setEnabled(...)` only. | `CADWorkspaceDialog._update_accept_state` now uses `ui_theme.explain_enabled_state`, and the initial state carries a reason. |
| U6 | Preview text was the bare string `"No report loaded"`. | Informative empty-state text in `_build_hap_page`. |
| U7 | No shared design module. | New `ui_theme.py`; `ui_shell.THEME = ui_theme.STYLESHEET`; `ui_shell.C_*` re-exported from `ui_theme`. |

No engineering calculation, validation, dependency check or export gate was
modified. The Stage 13 supply-diffuser mapping, P4 relationship registry, P6
dependency validation and export gates are byte-for-byte untouched.

---

## 8. Regression results

Local only — **no GitHub Actions were triggered**.

| Check | Command | Result |
| --- | --- | --- |
| New shared-component tests | `pytest tests/test_ui_theme.py` | 13 passed |
| Button signal paths | `pytest tests/test_qt_button_signal_paths.py` | passed |
| CAD room workspace contract | `pytest tests/test_cad_workspace_dialog.py` | 20 passed |
| Duct design layout | `pytest tests/test_duct_design_workspace_layout.py` | passed |
| UI fixes / Phase 12 / Phase 3 / Stage 13 | `pytest tests/test_ui_fixes.py tests/test_phase12_ui_workflow.py tests/test_phase3_app_integration.py tests/test_stage13_mapping_audit.py` | passed |
| Full suite (Python 3.12.8) | `python3 -m pytest -q` | see below |
| Full suite (Python 3.11.9) | `~/.pyenv/versions/3.11.9/bin/python -m pytest -q` | see below |
| Ruff | `ruff check <changed files>` | All checks passed |
| Compile | `python3 -m compileall <changed files>` | OK |
| Whitespace | `git diff --check` | clean |

Regression safety verified explicitly:

* Existing button handlers remain connected (real `QTest.mouseClick` suites on
  CAD import/export and duct export still pass; the AST guard that forbids
  binding `clicked` to an optional-`path` slot still passes).
* Existing signals/slots still work (Phase 3 button enable/disable assertions
  pass).
* Save / reopen, P4 diffuser mapping and P6 export dependency validation are
  unchanged (Stage 13 audit suite passes).

* **Full suite, Python 3.12.8** — `2305 passed, 5 skipped, 1 warning in
  146.50s`.
* **Full suite, Python 3.11.9** — `2305 passed, 5 skipped, 1 warning in
  150.24s`.

Both interpreters report an identical pass/skip count, so the design-system
change is behaviour-neutral with respect to the engineering test suite.

---

## 9. Real GUI acceptance results

The application was launched (offscreen Qt platform) at its real production
size and every workflow page was exercised.

| Scenario | Result |
| --- | --- |
| All 9 pages reachable and rendered | Pass |
| Normal window (1600×950) | Pass — screenshots in `after/` |
| Maximised (1920×1080) | Pass — `02-equipment-1920x1080.png` |
| Smaller supported window (1280×720) | Pass — `05-diffusers-1280x720.png` |
| Sidebar collapsed | Pass — `06-duct-design-sidebar-collapsed.png` |
| Page transitions | Pass — every `step` button navigates |
| Dialogs open/close | Pass — Equipment Details, Combine Units, CAD Room Workspace |
| Empty states | Pass — HAP preview, Systems, Duct Design, Diffuser flowchart |
| Disabled buttons | Pass — greyed with tooltip explanation |
| No clipped / overlapping content observed | Pass on the audited pages |

The CAD “Accept selected rooms” button is verified disabled-with-reason in
`tests/test_ui_theme.py::test_cad_accept_button_explains_why_it_is_disabled`,
and its enable/disable gates remain pinned by
`tests/test_cad_workspace_dialog.py`.

---

## 10. Remaining UI limitations

* **Dense action rows** — the P4 Project Networks page still has two rows of
  eight small buttons. They are consistent and self-explaining, but a future
  toolbar/menu grouping would read better at very small widths.
* **Capture fidelity** — screenshots were taken with the offscreen Qt platform,
  so some native OS chrome (real menu-bar drawing, DPI scaling quirks) is not
  represented.

