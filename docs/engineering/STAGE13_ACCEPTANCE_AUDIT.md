# Stage 13 — Independent Engineering & Production UI Acceptance Audit

Audit type: independent acceptance audit of the Stage 13 implementation
(`stage13/diffuser-terminal-mapping`). The auditor did not author the Stage 13 code
and re-derived every conclusion from the running production application, the real
project state, and executable tests.

Scope audited: Room Designer / CAD Room Studio supply-diffuser placement →
explicit P4 terminal-network mapping → downstream P4 routing/pressure and P6
validation/export consumption.

Reference implementation notes: [`DIFFUSER_TERMINAL_MAPPING_IMPLEMENTATION.md`](file:///home/ali/Documents/DUCT_DX/docs/engineering/DIFFUSER_TERMINAL_MAPPING_IMPLEMENTATION.md).

---

## 1. Git & repository verification

| # | Requirement | Evidence | Verdict |
| --- | --- | --- | --- |
| 1.1 | Current branch | `git rev-parse --abbrev-ref HEAD` → `stage13/diffuser-terminal-mapping` | **PASS** |
| 1.2 | HEAD is `ec50bee` | `git rev-parse HEAD` → `ec50bee74b37b59d8d8bfc8d93ec453cad41b07c` | **PASS** |
| 1.3 | Remote tracking | `@{u}` → `origin/stage13/diffuser-terminal-mapping`; `git rev-parse HEAD origin/…` identical | **PASS** |
| 1.4 | Based on the intended baseline | `fix/review-findings-and-tabs-ui` is an ancestor; `git merge-base HEAD fix/review-findings-and-tabs-ui` = `ef1a00b` (the PHASE 12 audit commit). `git merge-base HEAD main` = `5840490`; branch is 19 commits ahead of `main`. | **PASS** |
| 1.5 | `G13.csv` preserved | Untracked (`git ls-files --error-unmatch` fails), unmodified (sha256 `c42993d04bf101d8f5c6…`) | **PASS** |
| 1.6 | Existing user changes preserved | No destructive git operations were run; working tree still holds the pre-audit `M main.py` plus untracked audit artefacts | **PASS** |
| 1.7 | No merge into `main` | `main` tip unchanged at `5840490` | **PASS** |

Commit log at HEAD:

```
ec50bee Add explicit supply-diffuser placement to P4 terminal mapping
ef1a00b Add PHASE 12 production UI/UX audit and workflow acceptance tests
8f8c965 Audit diffuser distribution and network integration
```

---

## 2. Implementation audit — production call chain and state changes

Files inspected: [`integration/diffuser_terminal_mapping.py`](file:///home/ali/Documents/DUCT_DX/integration/diffuser_terminal_mapping.py),
[`duct_design/project_network_workspace.py`](file:///home/ali/Documents/DUCT_DX/duct_design/project_network_workspace.py),
[`duct_design/qt_page.py`](file:///home/ali/Documents/DUCT_DX/duct_design/qt_page.py),
[`main.py`](file:///home/ali/Documents/DUCT_DX/main.py),
[`integration/project_relationships.py`](file:///home/ali/Documents/DUCT_DX/integration/project_relationships.py),
[`integration/duct_network_integration.py`](file:///home/ali/Documents/DUCT_DX/integration/duct_network_integration.py),
[`integration/p4_dependency_coordinator.py`](file:///home/ali/Documents/DUCT_DX/integration/p4_dependency_coordinator.py),
[`project_persistence.py`](file:///home/ali/Documents/DUCT_DX/project_persistence.py).

Traced production call chain (all steps executed and observed):

```
Room Designer / Studio  → cart[SYS]["cad_room_data"]["diffusers"]  (canonical placement ids)
App._calculate_p4_diffuser_for_system            (main.py:7466)
  → run_room_diffuser_selection(..., diffuser_placements=placements)
  → record_p4_diffuser_result  → p4_state["diffuser_results"][room]["placement_ids"]
  → reconcile_placement_mappings(...)            (drops stale manual mappings only)
  → duct_design_page.set_project_network_state(...)
ProjectNetworkWorkspace.network_tree selection
  → _show_item_details() enables map_diffuser_button
  → _map_selected_diffuser() → QInputDialog.getItem(network) → (terminal)
  → diffuser_mapping_requested(system, room, placement, network, terminal)
DuctDesignTab.diffuser_mapping_requested          (qt_page.py)
App._on_p4_diffuser_mapping_requested             (main.py:2752)
  → duplicate / system / room / placement / network / terminal validation
  → map_supply_placement_to_terminal → map_terminal_to_network
       writes ROOM_TERMINAL + TERMINAL_NETWORK (+ ROOM_NETWORK)
  → invalidate_for_diffuser_change(...)        → network result_snapshot → STALE
  → validate_project_relationships(relationship_ids=new)
  → on failure: dependencies/rooms/relationships restored, status set, returns False
  → on success: committed, True
```

Actual project-state changes confirmed by execution (not by reading source):

- `project_relationships` gains `ROOM_TERMINAL(air_terminal_kind=diffuser)`,
  `TERMINAL_NETWORK`; no parallel registry is created.
- `p4_state["networks"][SUP-1]["result_snapshot"]["dependency_status"]` flips to `STALE`.
- `p4_state["diffuser_results"][room]["placement_ids"]` carries the canonical ids.

### 2.1 Defects demonstrated and fixed

Two genuine production defects were demonstrated during this audit. Both are in
[`main.py`](file:///home/ali/Documents/DUCT_DX/main.py) and were **uncommitted at the
start of the audit** — i.e. `ec50bee` alone did not satisfy the Stage 13 workflow.

| # | Defect | Why it breaks the production workflow | Fix | Evidence |
| --- | --- | --- | --- | --- |
| D1 | `_calculate_p4_diffuser_for_system` never passed `diffuser_placements`, so `run_room_diffuser_selection` produced an empty proposal set and P4 recorded `placement_ids == []` for Room Designer/Studio placements. | The P4 workspace derives "Supply diffuser mappings" rows from `placement_ids`; with an empty list the engineer could never select a placement to map. The workflow existed in code but was unreachable through the UI. | Pass the canonical placements of the allocation's matching canonical room into the selector. | [`main.py` main.py:7567-7591](file:///home/ali/Documents/DUCT_DX/main.py#L7567-L7591) |
| D2 | The "already mapped" duplicate guard compared the lower-case enum value `"diffuser"` against the literal `"DIFFUSER"`, so it never fired (dead code). Duplicate re-mapping was only stopped by a downstream generic error. | The intended, engineer-facing message was never shown; a misleading generic error replaced it. | Compare case-insensitively (`.upper()`). | [`main.py` main.py:2798-2808](file:///home/ali/Documents/DUCT_DX/main.py#L2798-L2808) |

### 2.2 Non-defect investigated and cleared

During GUI acceptance a reopen failure surfaced as
`Could not apply project: 'total_btu'`. Root-cause trace:

- The string is only reachable from the `open_project` apply block
  ([`main.py` main.py:3929](file:///home/ali/Documents/DUCT_DX/main.py#L3929)).
- Instrumenting the apply steps localised the `KeyError('total_btu')` to
  `_render_systems_table` ([`main.py` main.py:6704](file:///home/ali/Documents/DUCT_DX/main.py#L6704)),
  which dereferences `s["total_btu"]` directly.
- `parse_all_systems` ([`hap_parser.py` hap_parser.py:451-514](file:///home/ali/Documents/DUCT_DX/hap_parser.py#L451-L514))
  always emits `total_btu`/`sensible_btu`/`cfm`/`status`/`model`, and
  `project_persistence` preserves `systems` verbatim.

Conclusion: the failure was caused by the **audit driver's synthetic `systems` row**,
not by any production path. It is **not a Stage 13 defect** and was therefore not
"fixed" — instead the driver was corrected to mirror the production save path, and a
new test (`test_production_save_project_and_open_project_round_trip`) now locks the
real `App.save_project` → `App.open_project` round trip. (Observation for the
backlog, out of scope: `_render_systems_table` has no defensive default if a
hand-edited document omits those keys.)

---

## 3. Critical engineering tests

New independent suite:
[`tests/test_stage13_mapping_audit.py`](file:///home/ali/Documents/DUCT_DX/tests/test_stage13_mapping_audit.py)
(23 tests). Every test drives **real production methods** on a real `main.App`
instance — not backend helpers fed literal ids.

| # | Critical requirement | Test | Verdict |
| --- | --- | --- | --- |
| 3.1 | Moving a mapped diffuser invalidates/updates its mapping | `test_moving_mapped_diffuser_invalidates_mapping` | **PASS** |
| 3.2 | Deleting a mapped diffuser removes the correct relationship | `test_deleting_mapped_diffuser_removes_correct_relationship` | **PASS** |
| 3.3 | CAD-derived mappings cannot become stale silently | `test_cad_derived_mapping_not_silently_removed` (CAD-backed `ROOM_TERMINAL` survives reconciliation) | **PASS** |
| 3.4 | Duplicate mapping rejected safely, state unchanged | `test_duplicate_mapping_rejected_without_state_change`, `test_mapping_to_already_used_terminal_rejected` | **PASS** |
| 3.5 | Supply / Return classifications remain correct | `test_supply_diffuser_cannot_map_to_return_network` | **PASS** |
| 3.6 | Missing room / diffuser / terminal / indoor-unit identity handled | `test_missing_placement_identity_rejected`, `test_missing_room_and_system_identity_rejected`, `test_missing_terminal_identity_rejected`, `test_indoor_unit_identity_missing_blocks_mapping` | **PASS** |
| 3.7 | Invalid or missing airflow is blocked | `test_invalid_or_missing_airflow_blocked` (0.0 and missing both blocked; `apply_room_airflow_allocations` raises `AirflowAllocationError`) | **PASS** |
| 3.8 | Save/reopen preserves mappings and canonical identities | `test_save_and_reopen_preserves_mapping_and_canonical_identities` (document level) **and** `test_production_save_project_and_open_project_round_trip` (real `App.save_project`/`open_project`) | **PASS** |
| 3.9 | Failed persistence restores previous state without partial relationships | `test_mapping_handler_rolls_back_on_validation_failure`, `test_failed_persistence_gate_restores_previous_state` | **PASS** |
| 3.10 | Production calculation persists canonical placement ids | `test_production_calculation_records_canonical_placement_ids` (guards defect D1) | **PASS** |

Result: `23 passed` on Python 3.12.8 (and 3.11.9, see §6).

---

## 4. Downstream verification (P4 / P6)

Source existence was **not** accepted as proof; each row is backed by an executed
test or a traced production call.

| # | Requirement | Method | Verdict |
| --- | --- | --- | --- |
| 4.1 | P4 refuses to route without an explicit mapping, then consumes the mapping | `test_p4_network_requires_and_consumes_mapped_terminal_relationships`: `run_integrated_duct_network` raises `DuctNetworkIntegrationError` before mapping; after mapping returns `outcome.mapped_room_ids` containing the room and `terminal_mappings[TS-1]` with the correct `air_terminal_id`/`project_room_id` | **PASS** |
| 4.2 | Correct room and equipment associations | same test asserts `mappings[TS_1]["project_room_id"] == room` and `air_terminal_id == "DIFF-1"` | **PASS** |
| 4.3 | Stale routing / pressure results invalidated | `test_mapping_via_production_handler_persists_relationship_and_stales_network`: network `result_snapshot.dependency_status == "STALE"` after mapping | **PASS** |
| 4.4 | Validation blocked when a required relationship is missing or stale | `test_downstream_validation_blocks_when_relationship_stale`: a `STALE` mapping makes `run_integrated_duct_network` raise | **PASS** |
| 4.5 | P6 export consumes the mapped relationship status | `test_p6_export_validation_consumes_mapped_relationship_status`: via the production snapshot builder + export validator, marking the mapping `STALE` adds a `STALE_DEPENDENCY` finding carrying the mapping's stale reason (`audit_forced`) that does not exist for the `RESOLVED` registry | **PASS** |
| 4.6 | Export readiness gate wired to relationships | Traced production `export_unified_project_cad` → `build_project_cad_export_sources(project_relationships=…)` → `ProjectCadExportService.prepare(project_relationships=…)` → `readiness.dxf_export_possible` ([`main.py` main.py:9851-9905](file:///home/ali/Documents/DUCT_DX/main.py#L9851-L9905)) | **PASS** |

Existing P6 validator coverage (independent of Stage 13) also confirms stale/absent
relationships are blocking findings:
`tests/test_project_cad_export_validation.py::test_validation_reports_stale_relationships_and_invalid_endpoints`
and `::test_validation_blocks_resolved_relationship_with_stale_room_geometry_revision`.

---

## 5. Actual GUI acceptance

Real application (`main.App`), real Duct Design page, real
`ProjectNetworkWorkspace` controls and dialogs, run offscreen on the Fedora desktop.
Evidence directory (new, non-overwriting):
[`docs/engineering/stage13_acceptance_evidence_final/`](file:///home/ali/Documents/DUCT_DX/docs/engineering/stage13_acceptance_evidence_final).

Observed console output (abridged):

```
CALC handled= True
SUPPLY STATES (unmapped): [('DIFF-1 · <canonical room>', 'UNMAPPED')]
MAP BUTTON ENABLED: True
ROOM_TERMINAL DIFF-1: TS-1
SUPPLY STATES (mapped): [('DIFF-1 · <canonical room>', 'MAPPED')]
SUPPLY NETWORK STATUS: STALE
DUPLICATE ok= False status= Supply diffuser mapping blocked: This supply diffuser placement is already mapped …
SAVED True 78806
REOPENED True
REOPEN ROW: ('DIFF-1 · <canonical room>', 'MAPPED')
SUPPLY STATES (blocked): [('DIFF-1 · <canonical room>', 'BLOCKED')]
```

| # | GUI step | Evidence file | Verdict |
| --- | --- | --- | --- |
| 5.1 | Duct Design page with the unmapped supply placement listed | `01_duct_design_unmapped.png` | **PASS** |
| 5.2 | Select the room diffuser (details panel + enabled Map button) | `02_select_room_diffuser.png` | **PASS** |
| 5.3 | Select the available network and terminal through the real dialogs | `03_dialog_network.png`, `03_dialog_terminal.png` | **PASS** |
| 5.4 | Confirm the mapping; workspace shows `MAPPED`; network `STALE` | `04_mapped_confirmed.png` | **PASS** |
| 5.5 | Duplicate mapping blocked with the engineer-facing reason | `05_duplicate_blocked.png` | **PASS** |
| 5.6 | Save and reopen the project; mapping + canonical identity restored | `06_saved_and_reopened.png`, `stage13_acceptance_project.ductdx` | **PASS** |
| 5.7 | Blocked/stale state rendered as `BLOCKED` | `07_blocked_state.png` | **PASS** |

---

## 6. Validation (local Fedora desktop, no CI)

| Check | Command | Result |
| --- | --- | --- |
| Full suite — Python 3.12.8 | `QT_QPA_PLATFORM=offscreen python -m pytest -q` | **2292 passed, 5 skipped** |
| Full suite — Python 3.11.9 | `QT_QPA_PLATFORM=offscreen /home/ali/.pyenv/versions/3.11.9/bin/python -m pytest -q` | **2292 passed, 5 skipped** |
| Stage 13 audit suite | `python -m pytest tests/test_stage13_mapping_audit.py -q` | **23 passed** |
| Lint | `ruff check .` (ruff 0.17.0) | All checks passed |
| Compile | `python -m compileall <changed files>` | OK |
| Whitespace | `git diff --check` | clean (exit 0) |

No GitHub Actions were triggered; all suites ran locally.

---

## 7. Final decision

| Section | Verdict |
| --- | --- |
| 1. Git & baseline integrity | **PASS** |
| 2. Implementation audit (call chain + state) | **PASS** — after fixing D1, D2 |
| 3. Critical engineering tests (3.1–3.10) | **PASS** |
| 4. Downstream P4/P6 consumption & gating (4.1–4.6) | **PASS** |
| 5. Real GUI acceptance (5.1–5.7) | **PASS** |
| 6. Local validation on 3.11.9 & 3.12.8, Ruff, compile, `git diff --check` | **PASS** |

Overall: the Stage 13 workflow is **accepted** on the review branch, conditional on the
two demonstrated defects (D1, D2) being committed/pushed to
`stage13/diffuser-terminal-mapping` (see §8). No requirement was left FAIL.

### Not verified / out of scope

| Item | Status |
| --- | --- |
| Automatic Indoor Unit placement recommendation UI | **NOT VERIFIED — blocked**: no valid engineering recommendation algorithm exists in the codebase (`room_designer.add_indoor_unit_at` is manual only; `placement_engine` has diffuser-only logic). No algorithm was invented. |
| `_render_systems_table` robustness to hand-edited documents lacking `systems` display keys | **Observation only** — unreachable through the production save path; not fixed to avoid out-of-scope change. |

### Known limitations (consistent with the implementation report)

- The supply-diffuser mapping group is populated from persisted P4
  `diffuser_results`; a P4 diffuser calculation must run first.
- Re-mapping an already-mapped placement requires removing the existing mapping first
  (intentional duplicate prevention).

---

## 8. Fixes applied and delivery

Fixes for D1 and D2 are committed to the existing review branch
`stage13/diffuser-terminal-mapping` together with the new audit suite and GUI
evidence. `G13.csv` remains untouched and uncommitted. No PR was opened and `main`
was not modified.
