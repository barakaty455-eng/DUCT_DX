# Stage 13 — Supply Diffuser Placement → P4 Terminal Network Mapping

Status: implemented on branch `stage13/diffuser-terminal-mapping` (not merged to `main`).
Scope: Room Designer / CAD Room Studio generated supply diffuser placements and their
explicit association to canonical P4 duct terminals.

This report documents the production workflow. It is not a claim that a backend helper
exists: it records the user-visible control, the persisted relationships, and the
downstream P4/P6 consumption path.

---

## 1. Repository trace (authoritative identities and services)

| Concern | Canonical owner | File / symbol |
| --- | --- | --- |
| Placement data source | Room Designer | `room_designer.py` — `add_diffuser_at()`, `move_diffuser_to()`, `get_result_data()` (`diffusers[].id`, `tag`, `canonical_room_id`, `geometry_revision`) |
| Studio persistence | Project Cart | `main.py` (`cad_room_data` write, `canonical_room_id`/`geometry_revision`/`stale` set per placement) |
| Diffuser IDs in P4 | P4 coordinator | `integration/p4_dependency_coordinator.py` — `record_p4_diffuser_result()` → `diffuser_results[room_id]["placement_ids"]`, `["system_id"]` |
| Room identity | Project room registry | `integration/project_room_service.py` (`project_room_id` + `geometry_revision`) |
| Supply/return classification | Network model | `duct_design/network` — `NetworkType.SUPPLY` / `NetworkType.RETURN`; `AirTerminalKind.DIFFUSER` / `RETURN_GRILLE` |
| Relationship contract | Registry | `integration/project_relationships.py` — `ROOM_TERMINAL` (room_id, system_id, terminal_id, air_terminal_id, air_terminal_kind), `TERMINAL_NETWORK`, `ROOM_NETWORK` |
| Mapping/conversion service | Integration | `integration/duct_network_integration.py` — `map_terminal_to_network()`; `run_integrated_duct_network()` requires each terminal to have explicit ROOM_TERMINAL + TERMINAL_NETWORK |
| CAD promotion path (pre-existing) | Integration | `integration/cad_p4_application.py` — `integrate_cad_network_into_p4()` |
| Production UI entry point | P4 workspace | `duct_design/project_network_workspace.py` — `ProjectNetworkWorkspace.set_project_state()` |

Before Stage 13, `map_terminal_to_network()` was reachable only from the CAD promotion
path (`integrate_cad_network_into_p4`) and internal tests. The Room Designer supply
diffuser path had no UI control and created no `ROOM_TERMINAL`/`TERMINAL_NETWORK`
records (documented in `docs/engineering/DIFFUSER_DISTRIBUTION_ENGINEERING_IMPLEMENTATION.md`).

---

## 2. Backend service — no duplicate registry

New module: `integration/diffuser_terminal_mapping.py` (Qt-independent, no rendering).

- `DiffuserPlacementRecord` — frozen view of one canonical supply placement.
- `placements_from_room_data(system_id, project_room_id, diffusers)` — validates stable,
  unique placement IDs.
- `placements_from_p4_state(p4_state, *, system_id)` — derives placement identities from
  the persisted P4 `diffuser_results` (tag-free, ID-only).
- `placement_mapping_states(relationships, placements)` — resolves `UNMAPPED` / `MAPPED` /
  `STALE` / `BLOCKED` against the relationship registry only.
- `map_supply_placement_to_terminal(ctx, *, system_id, project_room_id, placement_id, network, terminal_id, ...)`
  — validates system, room, placement, network type (SUPPLY only), terminal existence,
  terminal↔room match, and terminal occupancy; then delegates to the existing
  `map_terminal_to_network(..., air_terminal_kind=AirTerminalKind.DIFFUSER, actor="user")`.
  No new relationship type, identity, or parallel map is created.
- `reconcile_placement_mappings(ctx, p4_state, *, current_placements_by_room)` — removes
  manual, non-CAD `DIFFUSER` `ROOM_TERMINAL` relationships whose placement ID no longer
  exists, plus the related `TERMINAL_NETWORK` and orphaned `ROOM_NETWORK` links, then calls
  `invalidate_for_network_change()`. Rooms absent from the current layout are left
  untouched, so CAD-derived mappings are never silently dropped.

---

## 3. Production UI workflow (call chain)

New control: `ProjectNetworkWorkspace.map_diffuser_button` ("Map Selected Room Diffuser",
objectName `mapSupplyDiffuserButton`).

Call chain:

```
QTreeWidget item selection
  → ProjectNetworkWorkspace._show_item_details()          # enables the button
  → map_diffuser_button.clicked
  → ProjectNetworkWorkspace._map_selected_diffuser()
       _available_supply_mapping_choices()                 # SUPPLY networks + free room terminals
       QInputDialog.getItem (network) → QInputDialog.getItem (terminal)
  → ProjectNetworkWorkspace.diffuser_mapping_requested(system_id, room_id, placement_id, network_id, terminal_id)
  → DuctDesignTab.diffuser_mapping_requested                 (duct_design/qt_page.py)
  → App._on_p4_diffuser_mapping_requested()                  (main.py)
       validates placement ÷ system, room, network, terminal
       map_supply_placement_to_terminal()  → map_terminal_to_network()
       invalidate_for_diffuser_change()
       validate_project_relationships(relationship_ids=new)
       (rollback on any failure: dependencies, room snapshot, relationships restored)
  → App.duct_design_page.set_project_network_state()         # re-render with persisted mapping
```

The workspace renders a top-level "Supply diffuser mappings (mapped/total)" group after the
canonical networks; each row carries the placement payload used to enable the button. The
summary line reports the mapped/total count.

---

## 4. Preservation guarantees

Mapping writes only new `ROOM_TERMINAL` + `TERMINAL_NETWORK` + `ROOM_NETWORK` records.
It never rewrites placement IDs, canonical room IDs, `geometry_revision`, airflow
allocation (`diffuser_results`), supply/return classification, or the indoor-unit
relationship (`ROOM_INDOOR_UNIT`).

- Supply diffusers are accepted only against `NetworkType.SUPPLY` terminals.
- Return grilles are accepted only against `NetworkType.RETURN` (unchanged path).
- `esc` guards reject a terminal already bound to another air terminal.

---

## 5. Duplicate and stale mapping prevention

- Duplicate: `main.App._on_p4_diffuser_mapping_requested` rejects a placement that already
  has a `DIFFUSER` `ROOM_TERMINAL`; `_available_supply_mapping_choices` excludes terminals
  already used by a `DIFFUSER` mapping; `map_terminal_to_network` re-checks occupancy.
- Moved/deleted: after every P4 diffuser recalculation, `reconcile_placement_mappings()`
  reconciles the registry against the recalculated `placement_ids`, so a deleted placement
  cannot leave a stale mapping and its network is invalidated for recalculation.

---

## 6. Persistence and downstream consumption

Mappings are ordinary `ROOM_TERMINAL`/`TERMINAL_NETWORK` records, so they persist through
the existing project save/reopen path (`project_persistence`) and the relationship
diagnostics surface. Downstream, `run_integrated_duct_network()` already requires an
explicit `ROOM_TERMINAL` + `TERMINAL_NETWORK` for every network terminal; P4 routing,
pressure checks, engineering validation, and the export gates therefore consume exactly
the mapped relationships. This mirrors the verified CAD promotion path
(`integrate_cad_network_into_p4`), which uses the same service.

---

## 7. Tests

Backend integration/regression — `tests/test_diffuser_terminal_mapping.py` (new):
placement ID validation (missing/duplicate), P4-state derivation, mapping-state
transitions, canonical relationship creation, rejection of non-SUPPLY network / room
mismatch / occupied terminal / missing terminal, reconciliation removing a deleted
placement, and reconciliation keeping a present placement.

GUI interaction — `tests/test_project_network_workspace.py` (extended):
`test_supply_diffuser_placement_mapping_workflow` (select placement → button enabled →
dialog choices → `diffuser_mapping_requested("SYS-1","ROOM-1","P1","SUP-1","T1")`) and
`test_supply_diffuser_mapping_blocked_without_supply_terminal` (UNMAPPED, button disabled).

---

## 8. Validation evidence (local Fedora desktop)

| Check | Command | Result |
| --- | --- | --- |
| Compile | `python -m py_compile` (4 changed files) | OK |
| Lint | `python -m ruff check .` | All checks passed |
| Whitespace | `git diff --check` | clean |
| Focused tests | `pytest` on workspace/p43/p44/cad_p4/phase12 | 61 passed |
| New Stage 13 tests | `pytest tests/test_diffuser_terminal_mapping.py tests/test_project_network_workspace.py` | 24 passed |
| Independent audit suite | `pytest tests/test_stage13_mapping_audit.py` | 23 passed |
| Full suite (Python 3.12.8) | `pytest -q` | 2292 passed, 5 skipped |
| Full suite (Python 3.11.9) | `pytest -q` | 2292 passed, 5 skipped |
| GUI evidence | offscreen `widget.grab()` | `artifacts/ui-review/phase13/p4-supply-diffuser-mapping.png`; `docs/engineering/stage13_acceptance_evidence_final/` |

Independent acceptance audit (production call chain, GUI acceptance, downstream
P4/P6 gating): [`STAGE13_ACCEPTANCE_AUDIT.md`](file:///home/ali/Documents/DUCT_DX/docs/engineering/STAGE13_ACCEPTANCE_AUDIT.md).
The audit demonstrated and fixed two production defects: the diffuser calculation did
not pass canonical placements into P4 (`placement_ids` stayed empty, so no supply row
was ever offered), and the duplicate-mapping guard compared a lower-case enum value to
`"DIFFUSER"` and never fired.

`G13.csv` is untouched. No GitHub Actions were triggered; all tests ran locally.

---

## 9. Secondary objective — automatic Indoor Unit placement

Investigation result: **no valid engineering recommendation algorithm exists.**
`room_designer.py` exposes only `add_indoor_unit_at()` (manual placement).
`placement_engine.py` implements diffuser layout (`place_diffusers`, `verify_placement`,
`validate_diffuser_layout`) with no Indoor Unit logic. No Indoor Unit recommendation,
scoring, or auto-placement routine was found.

Per the directive, no algorithm was invented, and no unsupported recommendation was
exposed. Exposing an automatic Indoor Unit recommendation remains **blocked**: it requires
a new, reviewed engineering algorithm that does not exist today.

---

## 10. Known limitations (not claimed complete)

- The supply-diffuser mapping group is populated from persisted P4 `diffuser_results`.
  Before a P4 diffuser recalculation has recorded `placement_ids`, no supply rows appear,
  so there is nothing to map yet.
- Placement tags are not shown when placements are derived from P4 state (ID-only); tags
  are retained on the persisted `cad_room_data` path.
- Re-mapping an already-mapped placement to a different terminal requires removing the
  existing mapping first (prevention of duplicate mappings is intentional).
