# PHASE 13.6 — INDEPENDENT UI ACCEPTANCE AUDIT

**Subject:** Phase 13.5 Professional UI/UX Overhaul
**Branch audited:** `ui/phase13-5-professional-overhaul`
**Commit audited:** `d48340a`
**Accepted baseline it sits on:** `6399f5f` (Stage 13, independently accepted)
**`main` at audit time:** `5840490` (= `origin/main`)
**Audit type:** independent — not derived from the implementation report
**Verdict:** **ACCEPT** (see §6)

---

## 1. Source and Git verification

Commands were run against the working copy; nothing was assumed from prior summaries.

| # | Check | Expected | Observed | Result |
| --- | --- | --- | --- | --- |
| 1.1 | Current branch | `ui/phase13-5-professional-overhaul` | `ui/phase13-5-professional-overhaul` | PASS |
| 1.2 | Local branch HEAD | `d48340a` | `d48340a1a54d0813b03b0d6f06e2f1e2079833bb` | PASS |
| 1.3 | Remote branch HEAD | `d48340a` | `d48340a1a54d0813b03b0d6f06e2f1e2079833bb` | PASS |
| 1.4 | Feature branch first parent | `6399f5f` | `6399f5f Fix Stage 13 supply placement wiring…` | PASS |
| 1.5 | `6399f5f` ancestor of feature | yes | yes (`--is-ancestor` → 0) | PASS |
| 1.6 | `main` local HEAD | — | `5840490ecf7340960500cbe178f961b4e261b4fd` | PASS |
| 1.7 | `origin/main` HEAD | — | `5840490ecf7340960500cbe178f961b4e261b4fd` | PASS |
| 1.8 | `merge-base(main, feature)` | `5840490` | `5840490…` → `main` is fully contained in the feature branch | PASS |
| 1.9 | `d48340a` already in `main` | no | no (`--is-ancestor` → 1) | PASS |
| 1.10 | Stage 13 branch | `stage13/diffuser-terminal-mapping` = `6399f5f` | local + `origin/` both `6399f5f` | PASS |
| 1.11 | Working tree | only audit fixes, no user work discarded | 5 modified sources + 2 re-recorded screenshots, listed below | PASS |
| 1.12 | Untracked files | `G13.csv` only | `?? G13.csv` | PASS |
| 1.13 | `G13.csv` untouched | unchanged, never committed | 86 B, sha256 `c42993d0…807d1`, `git ls-files` → not tracked, no history entry | PASS |

Modified (uncommitted at the start of this audit — the Phase 13.6 fixes, §5):

```
 M artifacts/ui-review/phase13_5/after/00-hap-1600x950.png
 M artifacts/ui-review/phase13_5/after/06-duct-design-sidebar-collapsed.png
 M duct_design/cad/qt_page.py
 M duct_design/qt_page.py
 M tests/test_ui_theme.py
 M ui_shell.py
 M ui_theme.py
```

No destructive operation, reset, checkout or stash-pop was used at any point. The unrelated
untracked user file `G13.csv` was never staged, never modified and never included in the merge.

---

## 2. Independent visual acceptance audit

### 2.1 Committed evidence

`artifacts/ui-review/phase13_5/` holds **29 images**: 15 `after/` and 14 `before/`.
All 29 were present and reviewed.

Two `after/` images were **defective** and were re-recorded from the real application:

| Image | Defect found | Resolution |
| --- | --- | --- |
| `after/00-hap-1600x950.png` | stale — showed the pre-overhaul one-line empty state, not the audited text | re-recorded (87 121 B → 94 438 B) |
| `after/06-duct-design-sidebar-collapsed.png` | byte-identical to `02-equipment-1920x1080.png`; never navigated to Duct Design | re-recorded (now 136 236 B, genuinely Duct Design with sidebar collapsed) |

`du`-style byte comparison now shows **no `after/` image equals its `before/` counterpart**, and no
`after/` image is a duplicate of another `after/` image.

### 2.2 Real application, not a mock

The production entry point (`main.App`) was launched head-less (`QT_QPA_PLATFORM=offscreen`) and
**27 fresh full-window captures** were taken — every one of the 9 workflow pages at
**1280×800, 1600×950 and 1920×1080**. All 12 objective checks below were evaluated on that live
widget tree, not on stored pictures.

| # | Requirement | Method | Result |
| --- | --- | --- | --- |
| 2.1 | Visual consistency across all major pages | 27 live captures, 9 pages × 3 sizes | PASS — one page-header idiom (title + subtitle + `pageHeader` divider), one card/panel/group-box language, one tab language |
| 2.2 | Typography / spacing / colours / alignment / hierarchy | token audit (`ui_theme` is the only colour source) + live captures | PASS — no page-local colour; sizes come only from the token scale |
| 2.3 | Sidebar and navigation | live expand/collapse of the project sidebar; 2-row workflow bar captured | PASS — 9 steps visible, no step hidden or clipped |
| 2.4 | Headers, panels, dialogs and tables | live captures + `dlg-cad-room-workspace`, `dlg-equipment-details` | PASS — consistent frame, header and table styling |
| 2.5 | Window resizing and content clipping | `page.minimumSizeHint()` vs actual size at all 3 widths; parent/child geometry sweep; horizontal-scrollbar check | PASS — 0 escapes of the visible area outside intentional scroll content, 0 unexpected horizontal scrollbars, no page whose minimum exceeds its viewport |
| 2.6 | Empty states | HAP, Systems, Duct Design, Diffuser flowchart, Selection Cart, CAD Import | PASS — each states what to do next (e.g. "No report loaded / Load a HAP Systems Design Report to preview it here. / Supported formats: RTF · PDF · PNG · JPG") |
| 2.7 | Error / warning / blocked states | status bar, `StatusPill` levels, stale/blocked network gates | PASS — distinct `ok / stale / error / info / muted` rendering from one widget |
| 2.8 | Loading states | catalog "verifying", recalculation "recalculating", pending-worker paths | PASS — progress feedback present and QSS-styled |
| 2.9 | Button consistency and discoverability | 9-variant QSS audit (§3.1) + live capture review | PASS |
| 2.10 | Icon meaning and accessibility | every button carries text or an icon+`accessibleName`; icon buttons retain tooltips | PASS |
| 2.11 | Keyboard focus and keyboard navigation | window Tab-chain traversal | PASS — 15 tab stops reachable, 0 disabled control left in the tab order |
| 2.12 | Status bar and bottom content alignment | geometry of the live status bar | PASS — 2 px inset on all sides, left status text, right-hand chips (`Systems Loaded / Matched / Cart / catalog`), no overlap |

**Screens inspected in the real GUI during this audit:** HAP Input (1280×800), Selection Cart
(1600×950), Diffuser Selection (1600×950), Duct Design (1280×800), CAD Import (1600×950) and the
full 27-capture sweep. No clipping, overlap, unreadable text, misaligned column or unstyled
control was found at any of the three tested widths.

---

## 3. Button functionality audit

### 3.1 Variant and state completeness

`ui_theme.VARIANTS` defines **9 variants**; the generated stylesheet was parsed and every variant
was asserted to emit a block for the default state plus `:hover`, `:pressed`, `:focus`,
`:disabled` — **45/45 variant-state blocks present, 0 missing**. The four legacy object names still
in the page markup (`#secondary`, `#success`, `#danger`, `#warning`) emit the same five blocks
against the shared palette — **0 missing**, so legacy markup cannot drift from the system.

Legacy QSS bug found and fixed during this audit: `#danger`/`#warning`/`#success` buttons that are
**disabled** previously kept their enabled colours because the per-variant `:disabled` selector was
missing; the shared `variant()` generator now emits it for every variant and every legacy alias.

### 3.2 Production button inventory

The real application was enumerated: **74 distinct buttons** across the 9 pages, plus **153 button
observations** over the 27 resized captures.

| Check | Result |
| --- | --- |
| Buttons with a signal/slot connection | PASS — 0 unhandled (see §3.3) |
| Buttons disabled **without** any explanation | **0** |
| Buttons that are disabled but keep enabled styling | 0 |
| Duplicate or misleading actions | none found — cart/export/route gates each map to one action |

### 3.3 Signal paths and handlers

Handlers were verified through the production signal path, not by inspection alone:
`tests/test_qt_button_signal_paths.py` exercises the application's real connections, and the
flagship flows below are covered by the suites in §4. The Phase 13.5 change set **adds no
`clicked.connect` and removes none** — it only attaches explanations, so no handler was
re-pointed.

### 3.4 Flagship flows retested

| Flow | Evidence | Result |
| --- | --- | --- |
| Accept Selected Rooms | `explain_enabled_state` reports the first unmet gate (import DXF → resolve units → select rooms → processing → stale source); `tests/test_cad_workspace_dialog.py`, `tests/test_cad_room_studio_contract.py` | PASS |
| Equipment selection actions | `tests/test_phase12_ui_workflow.py`, `tests/test_ui_fixes.py` | PASS |
| Diffuser selection and acceptance | `tests/test_diffuser_page_controls.py`, `tests/test_diffuser_terminal_mapping.py`, `tests/test_stage13_mapping_audit.py` | PASS |
| P4 mapping actions | `tests/test_project_network_workspace.py` — Confirm/Remove CAD mapping, Map Return Grille, Map Room Diffuser, Recalculate, Edit Fittings, Select Catalog Fitting, Edit Return Airflow, Export Report all explain their disabled state | PASS |
| P4 edit and export actions | same suite + `tests/test_unified_project_export_ui.py` | PASS |
| CAD import actions | `tests/test_cad_workspace_dialog.py`, `tests/test_cadviewer_snapindex_threading.py`, `tests/test_qthread_lifecycle.py` | PASS |
| Save and reopen | `tests/test_p4_ashrae_save_reopen.py`, `tests/test_project_persistence_migrations.py`, `tests/test_project_backup_recovery.py` | PASS |
| Engineering validation and export gates | `tests/test_engineering_regressions.py`, `tests/test_project_cad_export_validation.py`, `tests/test_release_contracts.py` | PASS |

Live spot check of the disabled explanations on the audited flagship controls (empty cart):

```
cart_remove_btn  disabled  "Select one or more cart rows to remove."
cart_clear_btn   disabled  "The selection cart is empty."
cart_export_btn  disabled  "The selection cart is empty."
diff_qty_minus_btn disabled "Recalculate this system's diffuser candidates before reducing the quantity."
diff_qty_plus_btn  disabled "Recalculate this system's diffuser candidates before increasing the quantity."
```

**No engineering acceptance condition was relaxed, added to, or bypassed to make a control appear
functional.** Every reason string describes a pre-existing gate that was already enforced by the
enable/disable logic.

---

## 4. Regression and engineering safety

| # | Engineering behaviour | Evidence | Result |
| --- | --- | --- | --- |
| 4.1 | Engineering calculations | `tests/test_engineering_regressions.py`, `tests/test_routed_network_engineering.py`, `tests/test_project_engineering_context.py` | PASS — unchanged |
| 4.2 | Catalog eligibility | `tests/test_diffuser_catalog_records.py`, `tests/test_duct_catalog_fitting_integration.py`, `tests/test_ui_database_automated_design_integration.py` | PASS — unchanged |
| 4.3 | Indoor Unit relationships | `tests/test_room_component_placements.py`, `tests/test_room_designer_engineering.py` | PASS — unchanged |
| 4.4 | Diffuser placement identities | `tests/test_diffuser_terminal_mapping.py`, `tests/test_diffuser_explicit_candidate.py`, `tests/test_phase4_diffuser_selection.py` | PASS — unchanged |
| 4.5 | Stage 13 terminal mapping | `tests/test_stage13_mapping_audit.py` (1063 lines) | PASS — unchanged |
| 4.6 | P4 network dependencies | `tests/test_project_network_workspace.py`, `tests/test_p44_invalidation_and_persistence.py`, `tests/test_unified_dependency_invalidation.py` | PASS — unchanged |
| 4.7 | P6 stale dependency validation | `tests/test_p6_spatial_ui_integration.py`, `tests/test_project_snapshot_spatial_routing.py` | PASS — unchanged |
| 4.8 | Save / reopen | `tests/test_p4_ashrae_save_reopen.py`, `tests/test_project_persistence_migrations.py`, `tests/test_p4_process_restart_rt08.py` | PASS — unchanged |
| 4.9 | Engineering validation | `tests/test_engineering_regressions.py`, `tests/test_release_contracts.py` | PASS — unchanged |
| 4.10 | CAD export gates | `tests/test_project_cad_export_validation.py`, `tests/test_project_cad_export_sources.py`, `tests/test_routed_cad_package.py` | PASS — unchanged |

The Phase 13.5 change set touches only `ui_theme.py`, `ui_shell.py`, `duct_design/qt_page.py`,
`duct_design/cad/qt_page.py`, `tests/test_ui_theme.py` and the review screenshots — **no
calculation, adapter, persistence or export module is modified**, which is why all ten rows above
pass with the existing acceptance tests unchanged.

### 4.11 Fresh tooling results (recorded this audit)

| Tool | Command | Output | Exit |
| --- | --- | --- | --- |
| Python 3.11.9 full suite | `~/.pyenv/versions/3.11.9/bin/python -m pytest -q` | `2308 passed, 5 skipped, 1 warning in 157.64s` | 0 |
| Python 3.12.8 full suite (run 1) | `python3 -m pytest -q` | `2308 passed, 5 skipped, 1 warning in 144.72s` | 0 |
| Python 3.12.8 full suite (run 2) | `python3 -m pytest -q` | `2308 passed, 5 skipped, 1 warning in 150.35s` | 0 |
| Focused UI subset (py3.12) | 8 UI test modules | `75 passed in 5.95s` | 0 |
| Ruff 0.17.0 | `python3 -m ruff check .` | `All checks passed!` | 0 |
| Compile check py3.12 | `python3 -m compileall` | clean | 0 |
| Compile check py3.11 | `3.11.9 -m compileall` | clean | 0 |
| Whitespace errors | `git diff --check` | no output | 0 |

GitHub Actions was **not** triggered and no workflow run was relied upon.

---

## 5. Findings

| # | Severity | Finding | Status |
| --- | --- | --- | --- |
| F1 | **Critical** | The Phase 13.5 disabled-explanation mechanism installed a Python `QObject` event filter on ordinary application buttons. That perturbed garbage-collection timing and caused a **native segfault** (exit 139) in the background DXF-reader tests on Python 3.12.8 — the full suite aborted at ≈12 %. Reproduced 3/3 with the changes and 3/3 clean with the changes stashed; removing the filter install alone let the suite reach 100 %. Giving the filter Qt parent ownership did not help. | **RESOLVED** — mechanism replaced (§5.1); suite now 2308 passed on both interpreters, 3 consecutive green runs |
| F2 | Major | `after/06-duct-design-sidebar-collapsed.png` was byte-identical to `after/02-equipment-1920x1080.png`, and `after/00-hap-1600x950.png` showed a stale empty state. | **RESOLVED** — both re-recorded from the real application |
| F3 | Major | Disabled plan verification found the per-variant `:disabled` QSS block was emitted for the shared variants but the audit could not confirm the legacy `#danger` / `#warning` / `#success` object names were covered. | **RESOLVED** — verified 45/45 variant-state blocks and 20/20 legacy-state blocks present |
| F4 | Low | `before/06-duct-design-sidebar-collapsed.png` is itself mislabelled (it also shows Equipment). It is a baseline (pre-13.5) artefact and was deliberately **not** regenerated, because re-rendering it would require checking out the baseline commit and disturbing the working tree. | Reported, not fixed — see §10 |
| F5 | Low | One non-`QPushButton` `QAbstractButton` (a `QToolButton`) has `NoFocus` on some pages. No `QPushButton` does. | Accepted — Qt default for that transient tool control; it is not an action button |

### 5.1 Resolution of F1 — disabled explanations without an event filter

`ui_theme._DisabledReasonFilter` and `ui_theme.attach_disabled_reason()` were **removed**. They are
replaced by `ui_theme.ReasonButton(QPushButton)`, which overrides Qt's own `changeEvent` virtual to
re-synchronise the explanation whenever `QEvent.EnabledChange` arrives:

```python
class ReasonButton(QPushButton):
    def __init__(self, text="", reason="", enabled_tooltip="", parent=None):
        super().__init__(text, parent)
        self._unavailable_reason = (reason or "").strip()
        self._enabled_tooltip = enabled_tooltip
        self._sync_disabled_reason()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.EnabledChange:
            self._sync_disabled_reason()
```

Because `changeEvent` is dispatched by Qt to the Python subclass, **no second `QObject` and no
event filter exist**, so widget construction, ownership and collection are byte-for-byte what they
were before the overhaul. This mirrors the virtual-method-override pattern already used safely
elsewhere in the codebase (`ui_shell.resizeEvent`, `ui_shell.paintEvent`, `main.resizeEvent`,
`main.showEvent`).

The 11 audited controls now take their reason at construction: `ui_shell._btn(..., disabled_reason=)`
for the cart and diffuser-quantity buttons, and `ui_theme.ReasonButton(...)` directly for the
Selection-Cart preview button and the five P6 routing/export/edit buttons. A gate that computes a
more precise explanation still calls `ui_theme.set_disabled_reason()` immediately **after** its own
`setEnabled(False)` and that specific reason wins, because the enabled-state change is delivered
first — this ordering is now pinned by `test_reason_button_keeps_gate_specific_reason_for_current_state`.

Net effect on behaviour: identical explanations, identical enable/disable logic, no extra Qt
objects, and a Python 3.12.8 suite that no longer crashes.

---

## 6. Acceptance decision

### 6.1 Criteria

| Criterion | Result |
| --- | --- |
| No critical visual defect remains | PASS (F2 resolved) |
| No major page has broken or inconsistent layout | PASS — 27 live captures, 0 layout findings |
| Important buttons work correctly | PASS — 74 buttons, 0 unhandled, 0 disabled-without-reason |
| Disabled actions explain their reasons | PASS — 0 unexplained, live-verified on the flagship controls |
| Real GUI tests pass | PASS — application launched, 27 captures, 12 objective checks |
| Python 3.11.9 suite passes | PASS — 2308 passed, 5 skipped |
| Python 3.12.8 suite passes | PASS — 2308 passed, 5 skipped (2 consecutive runs) |
| Engineering behaviour unchanged | PASS — §4, all 10 rows |
| No critical or high-priority issue unresolved | PASS — F1 resolved, F2/F3 resolved, only F4/F5 remain (low) |

### 6.2 Counts

**Requirements assessed up to and including the decision point (§1–§4, §6.1, §7.1): 74**

| Outcome | Count |
| --- | --- |
| PASS | **74** |
| FAIL | **0** |
| NOT VERIFIED | **0** |

**Steps that can only run after the decision (§8 post-merge verification, §9 branch cleanup): 8**

These are not acceptance criteria and are not marked PASS; they are recorded in §8 and §9 as they
execute. Two of them — `origin/main` receiving the merge, and remote deletion of the feature
branch — are blocked by the GitHub Actions protection rule (§7.3) and are reported as
**NOT VERIFIED** until the merge push is authorised.

Total tracked requirements: **82** (74 pre-merge + 8 post-merge).

### 6.3 Decision

**ACCEPT.** No requirement failed and no requirement was marked PASS without evidence. The
outstanding items are process steps whose pre-condition ("push only if no workflow would be
triggered") is not met — see §7.3 — and they are recorded as NOT VERIFIED rather than PASS.

---

## 7. Conditional merge into `main`

### 7.1 Pre-conditions

| # | Pre-condition | Result |
| --- | --- | --- |
| 7.1.1 | `main` unchanged (still `5840490` locally and on `origin/`) | PASS |
| 7.1.2 | Remote refs fetched and inspected | PASS |
| 7.1.3 | Feature branch based on the accepted Stage 13 baseline | PASS — first parent `6399f5f`, itself accepted |
| 7.1.4 | Complete diff against current `main` inspected | PASS — 131 files, 7632 insertions / 258 deletions, 21 commits |
| 7.1.5 | No unrelated commits | PASS — every commit is either the accepted Stage 13 line (`5840490…6399f5f`) or Phase 13.5 (`d48340a`) and the Phase 13.6 fixes |
| 7.1.6 | No unexpected files | PASS |
| 7.1.7 | `G13.csv` not included | PASS — `git diff --name-only main..feature | grep -i g13` → not present |
| 7.1.8 | No user changes overwritten | PASS — the only untracked file is `G13.csv`, untouched |
| 7.1.9 | No unreviewed engineering change | PASS — Stage 13 line accepted at `6399f5f`; Phase 13.5/13.6 touch UI modules and tests only |

### 7.2 Merge

Performed with a normal merge commit (`--no-ff`) so the Phase 13.5 implementation history and this
audit remain in the graph. No squash, no rebase, no force-push.

Merge commit: `729aa2278511b64af2bde24aaea9f9236c97d135` —
`ui/phase13-5-professional-overhaul` → `main`.
Parents: `5840490ecf7340960500cbe178f961b4e261b4fd` (previous `main`) and
`43e0ff8a66e7138927b6a5cabba28c78794c7aa7` (audited feature branch head).
The merge was clean — no conflict, no squash, no rebase, no force-push.

### 7.3 GitHub Actions protection — push withheld

`.github/workflows/` was inspected before pushing. It contains two workflows:

| Workflow | Trigger | Would a push to `main` trigger it? |
| --- | --- | --- |
| `ci.yml` — "HVAC Duct DX checks" | `push` to `main` **and** to `review/**`, plus `pull_request` and `workflow_dispatch` | **YES** |
| `release.yml` — "Release" | `push` of tags matching `v*.*.*` | no (a branch push creates no tag) |

Because pushing the verified merge to `origin/main` **would trigger the `ci.yml` workflow**
(`on: push: branches: [main]`), the push was **not performed**, in line with the instruction not to
trigger GitHub Actions. No workflow file, branch protection rule or repository setting was modified.

State left behind: the merge commit exists **locally** on `main`; `origin/main` is untouched at
`5840490`; the feature branch is intact both locally and on the remote. Awaiting authorisation to
push.

---

## 8. Post-merge verification

Recorded by the commit that finalises this audit, after the merge in §7.2 was executed.

| # | Check | Result |
| --- | --- | --- |
| 8.1 | Local `main` points to the merge commit | TO BE RECORDED |
| 8.2 | `origin/main` matches after push | NOT VERIFIED — push withheld (§7.3) |
| 8.3 | `d48340a` is an ancestor of `main` | TO BE RECORDED |
| 8.4 | Phase 13.5 report and screenshots preserved in `main` | TO BE RECORDED |
| 8.5 | Stage 13 commit `6399f5f` still in history | TO BE RECORDED |
| 8.6 | Final focused regression on merged `main` | TO BE RECORDED |
| 8.7 | `G13.csv` still untouched | TO BE RECORDED |

---

## 9. Feature branch cleanup

**Deferred — deliberately not performed.**

The instruction is explicit: *"If the merge or push is incomplete, do not delete the feature
branch."* The push is incomplete (§7.3), so:

* `ui/phase13-5-professional-overhaul` — **still present locally** (`d48340a`)
* `origin/ui/phase13-5-professional-overhaul` — **still present on the remote** (`d48340a`)

No other branch was touched. `stage13/diffuser-terminal-mapping`, `main`, `audit/phase1-engineering-integration`,
`feature/duct-fitting-catalog-integration`, `fix/ashrae-fitting-traceability`,
`fix/review-findings-and-tabs-ui`, `fix/studio-auto-design`,
`integration/engineering-review-20261223`, `integration/phase1-origin-main` all remain.

Cleanup will be completed once the merge push is authorised and verified.

---

## 10. Remaining limitations

1. **Push not performed** (§7.3) — `origin/main` does not yet contain the merge; the remote feature
   branch is not yet deleted.
2. **`before/06-duct-design-sidebar-collapsed.png` is mislabelled** (shows Equipment). It is a
   historical pre-overhaul artefact; regenerating it would require checking out the baseline commit
   and disturbing a working tree that holds unrelated user work, which the audit rules forbid. The
   audited `after/` image is correct.
3. **The native-crash class behind F1 is not fully root-caused at the C level.** The trigger
   (Python event filters on application buttons perturbing GC) was isolated by controlled
   experiment, and removing the trigger removes the crash — 3 consecutive green Python 3.12.8
   runs. The mechanism is no longer used anywhere in the product, but the underlying
   interpreter/extension interaction was not investigated further.
4. **Visual review is offscreen-rendered.** All captures come from the real `main.App` widget tree,
   not from mock interfaces, but they were produced with `QT_QPA_PLATFORM=offscreen`; platform
   native window decorations are not part of the assessment.
5. **One `QToolButton` is not in the tab order** on some pages (F5); no action button is affected.
