# Indoor Unit and Diffuser Placement Recovery

## Scope and current decision

This recovery reconnects the existing manual Indoor Unit placement to the
confirmed equipment identity used by CAD Room Studio. It persists a separate
user location confirmation and requires that confirmation before the integrated
CAD Room Studio path distributes diffusers. It does not assert that the unit's
manufacturer installation requirements have been checked or that a final
engineering layout has been approved.

## Original functionality and history

The repository history contains manual Indoor Unit placement, not an automatic
Indoor Unit proposal engine. Commit
`290f0eeecd6537490ddf57657a11fe3c98c3643a` added `IndoorUnitPlacement`,
`PlanView.add_indoor_unit_at`, the `ADD_INDOOR_UNIT` interaction and its
component placement tests. The code remains in `room_designer.py`; it was not
deleted. `ac01228` added the room diffuser distribution workflow, and
`90112bfa8e2d76a7f059756c1332658fce30ceed` integrated the CAD Room Studio and
P4 diffuser selection path. The history searches for automatic indoor-unit
placement/proposals and deleted placement engines found no prior implementation
to restore. Adding one would require equipment dimensions, service-clearance
rules, ceiling/structural constraints and duct-connectivity criteria that are
not established by this historical code or verified project data.

## Reconnected production path

`main.py` now passes the selected cart item's `indoor_unit_id` to
`CADRoomStudioDialog`. The dialog passes it to `RoomDesignerDialog` and then to
`PlanView`. A manual placement in this integrated path uses that exact ID.
Existing placements with that ID are moved in place, preserving identity;
other records do not silently inherit it. The CAD room remains the source of
metric coordinates and canonical room identity.

The placement model now persists `placement_method` and
`placement_verified`. Old saved records load as manual and unconfirmed. The
new **Confirm Unit Location** action rechecks the current room-symbol footprint
and overlap constraints, then records an explicit user confirmation. Its
prompt states that the drawn footprint is not a verified manufacturer outline
and that clearances, structural conditions and duct connection need separate
review. A drag, rotation, or canonical room geometry change clears the
confirmation. The integrated diffuser distribution entry point requires one
confirmed placement whose ID equals the selected equipment ID.

## Existing engines and engineering limitations

Diffuser distribution continues to use the existing `place_diffusers_in_geometry`
adapter and placement engine, with its selected diffuser quantity and documented
throw inputs. The implementation remains preliminary throw/spacing screening;
the Room Designer output explicitly records `coverage_status=not_calculated`
and says ADPI and spatial jet trajectory are not calculated. The saved diffuser
layout is not made final by Indoor Unit location confirmation.

The current placement symbol dimensions are UI geometry, not approved physical
equipment dimensions. No automatic Indoor Unit placement proposal, verified
service-clearance check, unit-to-terminal network assignment, duct-routing
feasibility check, or final layout approval is established by this recovery.
Existing export code requires a persisted `placement_verified` value and
current room revision; the new fields flow through Room serialization and the
CAD Studio save payload. A complete verified network from each terminal through
the duct system to equipment still requires separate integration evidence.

## Regression coverage

Added tests verify canonical equipment ID use for manual placement, persistence
of that ID/method/confirmation through project save and reopen, confirmation
clearing after rotation, explicit confirmation UI behavior, and diffuser
distribution blocking until the exact integrated equipment placement is
confirmed. Existing room component, CAD Studio, placement engine, Phase 3
integration and P4 persistence suites also pass (see execution log in the
completion response).

## Repository state

This report and implementation are on branch `fix/review-findings-and-tabs-ui`.
The work started at HEAD
`a7bbe7bdbcac888f4433d850d023b000ae7c67eb`. Implementation and tests were
committed as `cbaa3fc37810df231935c534aca8fe92ebfb5dce` and pushed to the
existing review branch. Untracked `G13.csv` remains untouched.

Validation on the committed source state:

| Command | Result |
| --- | --- |
| `python --version && python -m pytest -q -rs` (Python 3.12.8) | 2,251 passed, 5 skipped, 0 failed; 146.45 s; exit 0. Log: `/tmp/ductdx-placement-py312.log` |
| `PYENV_VERSION=3.11.9 python --version && PYENV_VERSION=3.11.9 python -m pytest -q -rs` | 2,251 passed, 5 skipped, 0 failed; 146.24 s; exit 0. Log: `/tmp/ductdx-placement-py311.log` |
| `ruff check .` | Passed |
| `python -m compileall -q room_designer.py main.py integration tests` | Passed |
| `git diff --check` | Passed before commit |

Both full suites report the existing `fitz` deprecation warning and skip the
five symbol tests because their original reference scripts are unavailable.
