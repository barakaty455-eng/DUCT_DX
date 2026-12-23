# Final Branch Integration Audit — 2026-12-24

**Author:** automated final completion audit
**Repository:** `~/Documents/DUCT_DX`
**Remote:** `https://github.com/barakaty455-eng/DUCT_DX.git` (`origin`)
**Integration target:** `main`
**`origin/main` at audit time:** `5840490ecf7340960500cbe178f961b4e261b4fd`
**Local `main` at audit time:** `729aa2278511b64af2bde24aaea9f9236c97d135` (23 ahead / 0 behind `origin/main`)

---

## 1. Phase 1 — repository protection and verification

| # | Check | Command | Observed | Result |
| --- | --- | --- | --- | --- |
| 1.1 | Repository root | `pwd` | `/home/ali/Documents/DUCT_DX` | PASS |
| 1.2 | Remote URL (fetch) | `git remote -v` | `https://github.com/barakaty455-eng/DUCT_DX.git` | PASS |
| 1.3 | Remote URL (push) | `git remote -v` | `https://github.com/barakaty455-eng/DUCT_DX.git` | PASS |
| 1.4 | Current branch | `git rev-parse --abbrev-ref HEAD` | `main` | PASS |
| 1.5 | HEAD | `git rev-parse HEAD` | `729aa2278511b64af2bde24aaea9f9236c97d135` | PASS |
| 1.6 | Working tree | `git status` | 1 modified tracked doc + 1 untracked file | see §4 |
| 1.7 | Fetch (non-pruning, protects the "gone" upstream) | `git fetch --all` | up to date | PASS |
| 1.8 | Local branches | `git branch -vv` | 11 (incl. 2 backup refs) | PASS |
| 1.9 | Remote branches | `git branch -r -vv` | 5 | PASS |
| 1.10 | Stashes | `git stash list` | 1 (`stash@{0}`) | preserved, see §5 |
| 1.11 | Historical commit `8f8c965` | `git branch -a --contains` | present in `main` | PASS |
| 1.12 | Historical commit `ab17f0f` | `git branch -a --contains` | present in `main` | PASS |
| 1.13 | Historical branch `fix/review-findings-and-tabs-ui` | `git branch -vv` | `ef1a00b`, ancestor of `main` | PASS |

A **non-pruning** `git fetch --all` was used deliberately: the local branch
`audit/phase1-engineering-integration` has an upstream that is `gone`; pruning would have removed the
`origin/audit/phase1-engineering-integration` tracking ref.

### Backup references created (non-destructive)

| Ref | Points to | Purpose |
| --- | --- | --- |
| `refs/tags/backup/pre-final-release-20261224` (annotated) | `729aa22` (via tag object `1f8922a`) | immutable snapshot of `main` before release |
| `refs/heads/backup/main-729aa22-pre-final` | `729aa22` | movable snapshot of `main` before release |

Pre-existing backups under `refs/backup/ductdx-integration/20261223T005243Z/*` were **not** touched.
No destructive command (`reset --hard`, `clean`, branch delete, stash drop, force push) was used.

---

## 2. Full branch inventory

`ahead/behind` are relative to `origin/main`. "merged into main" = `git merge-base --is-ancestor`.

| Branch | SHA | Upstream | ahead / behind `origin/main` | merged into `main` | Classification |
| --- | --- | --- | --- | --- | --- |
| `main` | `729aa22` | `origin/main` | 23 / 0 | — | **Integration target** |
| `fix/review-findings-and-tabs-ui` | `ef1a00b` | `origin/fix/review-findings-and-tabs-ui` | 18 / 0 | YES | **3. Already integrated** |
| `stage13/diffuser-terminal-mapping` | `6399f5f` | `origin/stage13/diffuser-terminal-mapping` | 20 / 0 | YES | **3. Already integrated** |
| `ui/phase13-5-professional-overhaul` | `43e0ff8` | `origin/ui/phase13-5-professional-overhaul` | 22 / 0 | YES | **3. Already integrated** |
| `fix/studio-auto-design` | `ab17f0f` | `origin/fix/review-findings-and-tabs-ui` | 16 / 0 | YES | **3. Already integrated** |
| `feature/duct-fitting-catalog-integration` | `5840490` | `origin/main` | 0 / 0 | YES | **3. Already integrated (identical to `origin/main`)** |
| `integration/engineering-review-20261223` | `0b2f678` | `origin/main` | 0 / 10 behind | YES | **3. Already integrated** |
| `integration/phase1-origin-main` | `9dbe037` | `origin/main` | 0 / 15 behind | YES | **3. Already integrated** |
| `audit/phase1-engineering-integration` | `42183b5` | *(gone)* | 1 / 17 behind | no | **5. Obsolete / superseded** |
| `fix/ashrae-fitting-traceability` | `02b5827` | `origin/fix/ashrae-fitting-traceability` | 2 / 15 behind | no | **5. Obsolete / superseded (would revert newer review decisions)** |
| `backup/main-729aa22-pre-final` | `729aa22` | — | 23 / 0 | YES | *safety backup (this audit)* |

Remote branches:

| Remote branch | SHA | Classification |
| --- | --- | --- |
| `origin/main` | `5840490` | release target — 23 commits behind local `main` |
| `origin/fix/review-findings-and-tabs-ui` | `ef1a00b` | already integrated into local `main` |
| `origin/stage13/diffuser-terminal-mapping` | `6399f5f` | already integrated into local `main` |
| `origin/ui/phase13-5-professional-overhaul` | `43e0ff8` | already integrated into local `main` |
| `origin/fix/ashrae-fitting-traceability` | `1f25bc1` | obsolete / superseded |

### 2.1 Commit graph (abridged)

```
*   729aa22 (main, backup/main-729aa22-pre-final) Merge Phase 13.5 professional UI/UX overhaul into main
|\
| * 43e0ff8 (ui/phase13-5-professional-overhaul) Fix disabled-state explanations …
| * d48340a Add Phase 13.5 professional UI/UX overhaul
| * 6399f5f (stage13/diffuser-terminal-mapping) Fix Stage 13 supply placement wiring …
| * ec50bee Add explicit supply-diffuser placement to P4 terminal mapping
| * ef1a00b (fix/review-findings-and-tabs-ui) Add PHASE 12 production UI/UX audit …
| * 8f8c965 Audit diffuser distribution and network integration
| * ab17f0f (fix/studio-auto-design) Correct recorded placement test commands
| … (indoor-unit reconnection, CAD hover, diffuser queue, out-of-range protection) …
|/
* 5840490 (origin/main, origin/HEAD, feature/duct-fitting-catalog-integration) fix(duct): integrate fitting K catalog …
* ec62b5d … 565b4a9 … (origin/main history)
* e4865b2 (integration/engineering-review-20261223) Integrate reviewed CAD, fitting and approved diffuser catalog changes
*   …
* 9dbe037 (integration/phase1-origin-main) docs: record Phase 1 merge checkpoint
```

---

## 3. Per-branch evidence and rationale

### 3.1 `fix/review-findings-and-tabs-ui` (`ef1a00b`) — already integrated
Direct ancestor of `main` (linear chain merged by `729aa22`). Contains the diffuser-distribution
audit and network-integration work (`8f8c965`) and the historical references named in the mission.
**No action.**

### 3.2 `stage13/diffuser-terminal-mapping` (`6399f5f`) — already integrated
Ancestor of `main`. Supply-diffuser → P4 terminal mapping and its acceptance audit are in `main`.
**No action.**

### 3.3 `ui/phase13-5-professional-overhaul` (`43e0ff8`) — already integrated
Ancestor of `main` (merge commit `729aa22`). The professional UI overhaul and the Phase 13.6
independent acceptance audit are in `main`.
**No action.**

### 3.4 `fix/studio-auto-design` (`ab17f0f`) — already integrated
Ancestor of `main`. Its single commit "Correct recorded placement test commands" is in `main`.
**No action.**

### 3.5 `feature/duct-fitting-catalog-integration` (`5840490`) — already integrated
Byte-identical to `origin/main`. **No action.**

### 3.6 `integration/engineering-review-20261223` (`0b2f678`) and `integration/phase1-origin-main` (`9dbe037`) — already integrated
Both are ancestors of `main` (reachable through `e4865b2` / `5840490`). Their review decisions —
including "Keep evaluated fitting applicability provisional" (`2d4839a`) and "Keep CAD Room Studio
open when room selection cannot proceed" (`87257d5`) — are the ones now deliberately preserved in
`main`. **No action.**

### 3.7 `audit/phase1-engineering-integration` (`42183b5`) — OBSOLETE / SUPERSEDED
- Branch point (merge-base with `main`) is `209905904`, an old ancestor; the branch is **17 commits
  behind** `origin/main` and lacks the whole modern tree (`ui_theme.py`, `integration/diffuser_terminal_mapping.py`,
  the Phase 13.5 UI overhaul, etc.).
- `git cherry -v main audit/phase1-engineering-integration` reports `+` for its single commit — i.e. an
  equivalent change is **already present in `main`** under a different SHA.
- Net `git diff main audit/phase1-engineering-integration` is dominated by **deletions of newer code**
  (e.g. `ui_theme.py` −530, `duct_design/project_network_workspace.py` −369, `main.py` −414,
  `diffuser_selection/service.py` loses the `manufacturer_source_approval` / `catalog_record_eligibility`
  / `engineering_applicability` / `calculation_completeness` fields that `main` now has).
- Merging it would **revert newer implementations**.
**Decision: do not merge.** Preserved locally and under `refs/backup/ductdx-integration/…`.

### 3.8 `fix/ashrae-fitting-traceability` (`02b5827` local / `1f25bc1` origin) — OBSOLETE / SUPERSEDED
- Branch point is `9dbe037`; **15 commits behind** `origin/main`.
- Its two commits duplicate work now present in `main` under newer, review-adjusted commits:
  - `1f25bc1` "improve ASHRAE fitting provenance and traceability" ≈ `63f2b4f` in `main`;
  - `02b5827` "Keep CAD Room Studio open when room selection cannot proceed" ≈ `87257d5` in `main`.
- The branch is **not** an equivalent patch of `main`'s versions because `main` deliberately changed the
  decision afterwards:
  - branch sets `CoefficientSource.VERIFIED_REFERENCE` / `CoefficientValidity.VERIFIED`;
    `main` keeps `CATALOG_REFERENCE` / `PROVISIONAL` per `2d4839a` ("Keep evaluated fitting
    applicability provisional …").
  - branch **removes** `airflow_conversion_m3_s_per_cfm` handling and the `CoefficientSource(...)`
    enum normalisation that `main` gained via `fb59fe7`.
- Merging it would **revert the provisional-applicability review decision** and the source-enum
  normalisation.
**Decision: do not merge.** Preserved locally and under `refs/backup/ductdx-integration/…`.

---

## 4. Working-tree state (must be preserved, not lost)

| Path | State | Handling |
| --- | --- | --- |
| `docs/engineering/PHASE13_6_INDEPENDENT_UI_ACCEPTANCE.md` | modified (+5 / −3) — records the completed merge SHA `729aa22` and its parents | committed as part of the final documentation update |
| `G13.csv` | untracked (86 B, the G13 room boundary geometry) | committed as the G13 acceptance input |

`G13.csv` has never been staged or committed before, is byte-identical to the pre-existing saved copy,
and is an engineering input (not a secret). It is added deliberately so the G13 acceptance fix is
reproducible.

---

## 5. Stash inventory

`stash@{0}` — *"WIP before Phase 1 integration with origin main"*, created on
`audit/phase1-engineering-integration` (an **old** base, 17+ commits behind `origin/main`).

The stash touches 31 files (+1308 / −99), including `main.py`, `room_designer_engineering.py`,
`integration/duct_network_integration.py`, `duct_design/project_network_workspace.py`,
`diffuser_selection/service.py`, `duct_design/fan/*`, `duct_design/network/pressure_analysis.py`.

**Assessment: superseded, not merged.** Its largest unique artefact is
`bind_indoor_unit_placement_to_project_equipment()` in `room_designer_engineering.py`, which binds a
CAD placement to the canonical `indoor_unit_id` / `project_room_id` / `system_id` and records
`placement_verified`. `main` already implements exactly this contract — verified in
`docs/engineering/INDOOR_UNIT_AND_DIFFUSER_PLACEMENT_RECOVERY.md` and commit `cbaa3fc`
("Reconnect confirmed indoor unit placement in CAD Studio"), which persists `placement_method` and
`placement_verified` and gates diffuser distribution on a confirmed placement whose ID equals the
selected equipment ID. `main`'s version is the newer, reviewed, tested one; the stash predates it and
is based on the same old, superseded tree as `audit/phase1-engineering-integration`.

**Decision: keep the stash intact (never dropped); do not apply it.**

---

## 6. Proposed integration order

**None required.** Every local and remote branch is either (already integrated) or (obsolete /
superseded by newer reviewed work). There is therefore **no branch to merge into `main`**.

The remaining release action is to publish the already-integrated local `main` (23 commits ahead of
`origin/main`) to `origin/main`, subject to the regression gate in Phase 7.

| Order | Branch | Action |
| --- | --- | --- |
| — | `fix/review-findings-and-tabs-ui`, `stage13/…`, `ui/phase13-5-…`, `fix/studio-auto-design`, `feature/duct-fitting-catalog-integration`, `integration/…` | already in `main` — no-op |
| — | `audit/phase1-engineering-integration` | obsolete — no merge; keep locally + backup ref |
| — | `fix/ashrae-fitting-traceability` | superseded — no merge; keep locally + backup ref |
| — | `stash@{0}` | keep, do not apply |

---

## 7. Branches intentionally preserved without merging

- `audit/phase1-engineering-integration` (`42183b5`)
- `fix/ashrae-fitting-traceability` (`02b5827` local, `1f25bc1` remote)
- `stash@{0}`

None of these are deleted. Their content is recoverable from the local refs and from
`refs/backup/ductdx-integration/20261223T005243Z/*`.
