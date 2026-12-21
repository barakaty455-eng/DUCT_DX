# CAD Room Studio — Primary Acceptance Workflow

Status: **Normative acceptance contract**

Location: **Diffuser Selection → CAD Room Studio**

This document defines the end-to-end engineering workflow. It is not a UI-only checklist. Every stage must produce validated data consumed by the next stage without manual re-entry, identity loss, or silent defaults.

## 1. Primary workflow

1. **Upload DWG / DXF**
   - Import one architectural source drawing into the Studio session.
   - Record source file identity/fingerprint, format, units, layers, entities, diagnostics, and import/conversion provenance.
   - Validate file readability, supported entities, unit interpretation, geometry quality, and unsupported content.
   - A DWG conversion must preserve traceability to the original file; do not silently treat a converted DXF as the original source.
2. **Detect / Draw Room**
   - Detect candidate room boundaries from the imported drawing or let the user draw a boundary manually.
   - Validate polygon closure, dimensions, units, self-intersection, and source-entity provenance where applicable.
   - Create or restore one stable `project_room_id` for the canonical project room.
   - Store the accepted geometry and its `geometry_revision`.
3. **Doors & Windows**
   - Attach each opening to a valid wall in the accepted room geometry.
   - Persist opening kind, wall identity/index, offset, width, height, sill height where relevant, and opening/hinge direction when known.
   - Reject invalid wall references and out-of-wall dimensions; do not silently clamp or invent dimensions.
4. **Place Indoor / Outdoor Units**
   - Place the Indoor Unit and Outdoor Unit with stable component identities and explicit system relationships.
   - Preserve `indoor_unit_id`, `component_id`, system identity, and canonical `project_room_id` relationships.
   - Outdoor Unit placement may be outside the room and outside the building. Its service/site location and system relationship must be represented without forcing it inside room geometry.
5. **2D / 3D Room Design**
   - Both views must read and edit the same canonical geometry and component model.
   - Switching views must not create a second geometry store, duplicate elements, or change identities.
   - Geometry edits must increment `geometry_revision` and invalidate dependent results.
6. **Diffuser Placement**
   - Select diffuser options and quantities from the approved/current catalog data only.
   - Place diffusers with stable `component_id` values and explicit room/system/indoor-unit relationships.
   - Persist orientation, air pattern/direction, operating point, selected option identity, and required engineering inputs.
   - Prevent stale or cross-room/cross-system candidates from being accepted.
7. **Throw / Coverage Validation**
   - Validate Throw, Coverage, Air Distribution, airflow balance/consistency, overlap, dead zones, and applicable geometric/engineering constraints.
   - Record calculation inputs, source/catalog revision, geometry revision, operating-point signature, results, diagnostics, and validity state.
   - A result is usable only when all required inputs are present and its signatures match the current geometry and operating point.
8. **Save Project**
   - Persist source provenance, canonical room geometry, revisions, openings, equipment, diffusers, relationships, engineering inputs, and valid results.
   - Save must not create duplicate room/component records or silently substitute missing values.
9. **Close / Reopen**
   - Reopen the saved project and restore the same room/component identities, relationships, source references, geometry, revisions, and valid results.
   - Revalidate persisted result signatures. Mark results stale/incomplete if dependencies no longer match; never display stale results as current.

## 2. Mandatory invariants

- One stable `project_room_id` per canonical project room.
- Stable `component_id` for every persisted placed component; preserve `indoor_unit_id` for Indoor Unit identity.
- Indoor Unit, Outdoor Unit, and Diffusers retain their intended room/system relationships across edits and Save/Open.
- One canonical Room Geometry is shared by detection, manual editing, 2D, 3D, placement, validation, and persistence.
- Outdoor Unit location is not constrained to the room polygon.
- Any geometry change increments `geometry_revision` and invalidates every dependent result.
- Changes to diffuser selection or operating point invalidate affected Throw/Coverage results.
- Missing or unverified data remains explicitly `Missing`, `Incomplete`, or `Unverified`; no engineering-significant fallback may be presented as measured, selected, or approved data.
- Imported geometry must retain source traceability. A file hash alone does not prove that accepted room polygons came from the checked source entities.
- Save/Open must preserve identities and relationships, not merely reproduce a visually similar drawing.

## 3. Stage hand-off contracts

| Stage | Required output | Must be rejected when |
|---|---|---|
| Import | Source identity, format, units, layers/entities, diagnostics, provenance | File unreadable, units ambiguous for a required calculation, or invalid source |
| Room | Valid accepted geometry, stable `project_room_id`, geometry revision | Invalid/open/self-intersecting boundary or untraceable detected geometry where traceability is required |
| Openings | Valid wall association and dimensions | Missing wall, invalid offset, or unsupported/invented dimensions |
| Equipment | Stable component identities and explicit system/room relations | Missing identity or contradictory system/room mapping |
| 2D / 3D | Same canonical model and revision | View-specific geometry/data divergence |
| Diffusers | Approved option, stable identity, location/orientation, operating point | Unapproved catalog data, stale candidate, or mismatched room/system |
| Validation | Results tied to exact inputs and revisions | Missing required inputs or stale signatures |
| Save | Complete persisted project state | Identity/relationship loss or silent default substitution |
| Reopen | Restored state and revalidated results | Identity mismatch, relationship drift, or stale results presented as valid |

## 4. Primary acceptance tests

The end-to-end acceptance suite must cover:

1. Import a representative DXF and a supported DWG conversion path; verify source fingerprint, units, layers, entities, diagnostics, and provenance.
2. Detect a room and manually draw a room; verify stable room identity and valid geometry revision.
3. Add doors/windows to specific walls; save/reopen and verify wall associations, dimensions, and directions.
4. Place Indoor and Outdoor Units; verify the Outdoor Unit can be outside the room/building while retaining the intended system relationship.
5. Edit geometry in 2D, switch to 3D, and back; verify one model, unchanged identities, and consistent geometry.
6. Place multiple diffusers; verify stable component IDs, orientation, air direction, room/system links, and approved catalog source.
7. Run Throw/Coverage; change geometry and operating point separately; verify dependent results become stale and cannot be consumed as current.
8. Save, close, and reopen; compare identities, relationships, source provenance, geometry, revisions, inputs, and result validity.
9. Exercise negative controls: missing units, missing dimensions, unsupported entities, invalid openings, stale candidates, missing operating points, and mismatched room/system references must remain explicit failures/incomplete states rather than being silently defaulted.
10. Run the relevant test suite on Python 3.11 and 3.12.

## 5. Implementation boundaries

- The Studio replaces the two separate room-workspace entry points with one integrated room workflow inside **Diffuser Selection**.
- The existing **CAD Import** duct-network workflow is separate and must not be deleted merely because it also uses CAD files.
- Reuse the existing canonical room registry, persistence, synchronization, geometry revision, and invalidation services. Do not create duplicate room registries or geometry engines.
- No destructive removal of legacy files or unrelated CAD Import functionality until replacement coverage and regression tests prove that the old path is no longer required.
- This contract does not authorize merging into `main`. Implementation and acceptance must be reviewed on the dedicated feature branch first.
