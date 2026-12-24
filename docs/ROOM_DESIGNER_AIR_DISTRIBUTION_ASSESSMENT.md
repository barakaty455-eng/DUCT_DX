# Room Designer Air Distribution Assessment

## Purpose

Room Designer separates four different engineering questions. It must never infer room comfort from diffuser count or a throw circle.

| Assessment | Meaning | Current behavior |
|---|---|---|
| Throw screening | Zone 3 centerline throw estimate using a generic ASHRAE coefficient or a verified product point | Preliminary only; not product approval |
| Geometric coverage | Sampled room volume intersected by idealized jet envelopes | Not calculated in Room Designer; the standalone geometry helper is not a fluid-flow model |
| Occupied-zone comfort / ADPI | Percentage of valid occupied-zone measurement points meeting the effective-draft-temperature and velocity limits | Calculated only after measured point data is imported |
| Jet interaction | Interaction of actual supply jets in the room | Not verified; cone overlap and ideal momentum mixing are not CFD |

## ADPI measurement calculation

`ted = (tx - tc) - 7.73 (Vx - 0.15)`

A measured point is comfortable only when both strict conditions hold:

- `-1.5 < ted < 1.0 °C`
- `Vx < 0.35 m/s`

`ADPI = 100 × comfortable occupied-zone points / valid occupied-zone points`

The default comparison threshold is 80%. Values exactly on a limit do not pass. The calculator rejects missing/non-finite values, negative velocity, duplicate sample IDs, and an empty occupied-zone set.

**Reference control:** ASHRAE HVAC Applications 2015, Chapter 57, Room Air Distribution is the edition stated in the project's review notes. The licensed source edition, equation, printed page, measurement protocol, and applicable occupied-zone definition must be verified before this output is described as formal compliance evidence.

ADPI is not inferred from Throw, number/location of diffusers, idealized jet cones, or a momentum approximation. The result applies only to supplied measurement points; it does not establish unsampled locations.

## Room Designer CSV import

Use the Room Designer button **Import Occupied-Zone Measurements (CSV)**. The CSV must contain these exact columns:

```csv
sample_id,x_m,y_m,z_m,air_temperature_c,air_velocity_m_s,control_temperature_c,occupied_zone
P01,2.0,2.0,1.1,24.1,0.18,24.0,true
P02,3.0,2.0,1.1,24.2,0.20,24.0,true
P03,4.0,2.0,1.1,24.4,0.36,24.0,true
```

All occupied-zone rows in one import must use the same `control_temperature_c`. Coordinates are stored in metres in the same XY plan coordinate frame as the current Room Designer room boundary; Z is measured upward from the room floor. Temperature is in °C and velocity in m/s. Occupied-zone XY points must lie inside the current room polygon and Z must lie between floor and ceiling. `occupied_zone` accepts true/false, 1/0, or yes/no. The user is responsible for ensuring the points follow the applicable measurement standard and occupied-zone sampling protocol.

Imported measurement rows, room-geometry context, selected diffuser operating-point signature, and calculation result are persisted with the Room. On reload, the assessment is checked against the current room geometry and diffuser operating point. If room geometry, ceiling height, or diffuser placements change, the stored ADPI is marked **STALE** and must be re-measured/re-imported. A change in the selected diffuser operating point also invalidates the stored result.

## ASHRAE Fundamentals edition mismatch

The current Zone 3 method identifiers and parts of the air-distribution physics module cite ASHRAE Fundamentals 2025, Chapter 20. The source copy identified in the project review as locally inspected is Fundamentals 2017. Do not silently relabel 2025 equations as 2017. Reconcile the equation/table/page against the controlled copy and record the verified edition before issuing a formal design report.

## Explicit non-claims

- A geometric percentage is not velocity coverage or comfort coverage.
- Geometric cone overlap is not physical jet collision or jet merging.
- A momentum screen is not a room airflow solver.
- A measured ADPI result is not CFD and does not certify unmeasured points.
- No Room Designer status should become APPROVED solely because ADPI meets 80%; other project, equipment, pressure, and source approvals remain independent.
