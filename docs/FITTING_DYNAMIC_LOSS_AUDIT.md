# Fitting & Dynamic Pressure Loss Engine Audit

## Current implementation

The fitting engine supports typed fitting-specific local-loss calculations and
an ASHRAE SQLite source integration. The database is opened read-only; its
schema, version, SQLite integrity, and SHA-256 are checked. Source equations
are evaluated through a restricted AST interpreter, while source tables are
interpolated by the repository.

ASHRAE-backed coefficients retain the source version and database SHA-256,
coefficient output variable, evaluation unit system, evaluated inputs and
outputs with units, and ordered equation IDs/text used for the evaluation.
The typed fitting result and human-readable report preserve this evidence.
JSON exports retain the complete result model.

## Source validation versus engineering applicability

A validated source dataset and a successful numerical evaluation are separate
from proof that a coefficient applies to a particular installed fitting.

The bridge identifies evaluated ASHRAE data as `VERIFIED_REFERENCE` and marks
the source/evaluation validity `VERIFIED`. This records that the supplied
source data are accepted as validated and that the database evaluator returned
a finite coefficient. It does **not** automatically approve the fitting for
construction or waive the applicability checks.

The applicability engine remains an independent gate. It requires the
appropriate source classification, source document/page, the required
coefficient definition (`TOTAL_PRESSURE_LOSS`), and any explicitly declared
geometry/flow limits before returning `APPLICABLE`. The actual ASHRAE output
symbol (for example `Co`) is retained and is not relabelled as
`TOTAL_PRESSURE_LOSS`. If page-level provenance or semantic coefficient
definition is not present in the record, the result remains `UNVERIFIED`;
fan status therefore remains review-required. Source-data validation,
equation evaluation, geometry matching, applicability, and engineering
approval are distinct states.

## Calculation contract

\[
\Delta P = K q_{ref} = K \frac{\rho V_{ref}^{2}}{2}
\]

where `K` is the dimensionless loss coefficient, `rho` is project air
density in kg/m³, and `V_ref` is the explicitly selected reference velocity.
The engine records reference velocity in FPM and returns pressure loss in Pa
and in.w.g. The reference-velocity basis is explicit (inlet, outlet, branch,
straight-through, or user-defined).

The network orchestrator replaces fitting airflow with the actual airflow of
its assigned segment and includes each typed fitting loss once. Legacy
aggregate `fitting_k` and typed fitting losses are not silently combined.

## Automatic resolution coverage

Automatic resolution is fail-closed. A reviewed mapping exists for the
documented rectangular 90-degree elbow case (ASHRAE key `CR3-1`). Unsupported
families remain `UNMAPPED`; incomplete geometry, missing airflow, source
version/hash mismatch, and ambiguous junction reference paths remain
unresolved. These are mapping or project-evidence limitations, not evidence
that the source dataset is incorrect.

Where available, calculated pressure loss is compared with the ASHRAE
`Po` output normalized to project air density. A mismatch is rejected.

## Fitting interaction

Close coupling is assessed only when multiple fittings in one segment have
explicit positions and reference-section hydraulic diameters. Spacing below
six hydraulic diameters is reported as a warning. No interaction correction
factor is applied because the available evidence does not establish a
defensible correction model. Missing geometry or route adjacency across
segments is reported as insufficient data. Six-D is a warning threshold, not
a universal correction factor.

## Reporting and audit trail

Typed fitting rows in human-readable reports include fitting/segment identity,
coefficient ID and K, reference-velocity basis and calculated velocity,
dynamic pressure and fitting pressure loss, applicability/interaction/
uncertainty statuses and reasons, source document/page when recorded, source
database version and SHA-256, evaluation unit system, evaluated inputs and
outputs with units, and ordered equation IDs/text.

Typed fitting rows are traceability-only. Their losses are already included in
the corresponding duct-segment totals and must not be summed again. Reports
copy the authoritative result; they do not recalculate.

## Explicit limitations

- Automatic mapping coverage is partial; no unreviewed fitting rules are
  generated from fitting names alone.
- Tee main-path and branch-path losses require separate, defensible flow-path
  elements.
- Equation rows are retained, but individual table-block/interpolation
  coordinates are not yet persisted as a per-result trace.
- No fitting-interaction correction is calculated.
- Legacy aggregate `DuctNetworkSegment.fitting_k` has no fitting-level
  source/applicability evidence.
- Reports do not certify SMACNA compliance, construction readiness, duct
  gauge, reinforcement, leakage class, supports, insulation, acoustics, or a
  complete fan ESP budget.

## Scope

This audit describes current repository behavior. It does not claim every
ASHRAE fitting family has an automatic geometry mapping, alter source
coefficients, invent manufacturer data, or upgrade unmapped configurations
to approved design status.
