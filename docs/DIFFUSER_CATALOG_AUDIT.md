# Diffuser catalog data audit

## Approved supplied Al-Andalosia source

The technical office approves the supplied 2026 manufacturer catalog for
catalog-based selection. The exact revision and authorization remain recorded
in `catalog/manufacturers/al_andalosia/2026/manifest.json`. This approval
does not claim supplier verification of individual transcriptions, certify
installation suitability, or change source values. The legacy reproduction
discussion below describes the older comparison tables.

The runtime distinguishes source approval, record eligibility, requested-field
applicability and calculation completeness. Pending transcription labels remain
visible. Unknown record statuses and identity mismatches cannot inherit the
approved revision's authorization. A published NC upper bound such as
`<20` can satisfy a catalog screening limit of 20 or greater without being
reported as an exact NC. Sound power in dB(A) is never converted to NC.

Pressure is retained in its published basis. A generic pressure-loss column
does not establish total pressure. The Round CCD column explicitly says
“Total pressure drop” and is mapped to total pressure. Signed return static
pressure is converted to its magnitude only where the source declares the
negative-gauge convention. The signed source value remains available.

### Diagnostic decisions

| Source diagnostic | Runtime treatment |
| --- | --- |
| Round CCD printed airflow versus unpublished An × Vn estimate | Retain the printed airflow with a warning. Never use the estimate as a replacement. |
| Printed Pt anomaly | Block a hard total-pressure requirement. Withhold the flagged value from preference ranking and calculation output when no hard limit is requested. |
| Non-numeric AK | Preserve the source cell. Do not use a synthetic AK value. |
| Ambiguous Throw label | Preserve the label. Do not use a guessed correction or unsupported throw basis. |
| Sound-power transposition hypothesis | Preserve the printed sound power and warning. Do not convert it to NC. |

Other unknown diagnostics fail closed. Required NC and throw criteria must
have an applicable published basis. Interpolation requires compatible bases
and valid endpoints. Catalog screening remains preliminary and cannot establish
room comfort, ADPI, installation compliance or final engineering approval.

## Scope and source files

This audit is based on publicly accessible Al-Andalosia catalogue reproductions, not a PDF supplied by the user and not a controlled current manufacturer PDF. Printed page labels differ by one between available copies. The [Square catalogue reproduction](https://id.scribd.com/document/407008815/Diffuser) and [separate 01 Square reproduction](https://www.scribd.com/document/1039144801/01-square) are user-uploaded sources and are treated as Evidence B, not manufacturer approval. The official [Square PDF URL](https://al-andalosia.com/wp-content/uploads/catalog/1-Square-Ceiling-Diffuser.pdf) currently resolves to an interactive website response in the research browser rather than retrievable PDF bytes.

The normalized records are exposed by `diffuser_catalog_records.py`. They cover the tables currently used by the diffuser calculator: ceiling-height flow/ΔT limits, supply circular CCD, return circular CCD, square 4-way 4SCD and square 3-way 3SCD. The page-8 SI selection guide is kept separate from the circular page-6 performance table. Source-page numbering must be interpreted against the specific reproduction/revision.

The module is an audit/normalization layer; it does not claim that the current calculator has been fully migrated to these records. Legacy calculation arrays remain active for compatibility.

## Automatic-selection quality gate

The exact Al-Andalosia 2026 revision `2026-12-21-uploaded-datasheet-bundle` is enabled for automatic-selection workflows by explicit project-owner authorization recorded in its manifest. This revision-level authorization supersedes the historical per-family and per-row release flags for this exact catalog identity; it does not rewrite `verification_status`, `automatic_selection_approved`, or `family_engine_approved`, and it does not claim manufacturer verification.

Automatic selection remains engineering-gated. Each candidate must have finite positive airflow and a compatible same-model operating curve. A requested hard pressure limit requires the matching pressure basis and a valid comparable value; a requested NC limit requires a numeric NC or conservative published upper bound with a documented NC basis; a requested throw requirement requires numeric throw and `throw_basis_verified=True`. Interpolation is restricted to in-range adjacent endpoints with matching pressure/airflow bases, and both endpoints are checked. Diagnostics block when they affect a required field or operation; unrelated diagnostics remain visible as warnings. Missing required values, invalid numeric values, incompatible pressure/airflow bases, unresolved AK conflicts when AK is consumed, and missing directional airflow for applicable 3SCD/4SCD patterns remain blocking conditions. A catalog ID alone cannot bypass these checks.

The default catalog is therefore available to the automatic selector, but not every operating point is valid for every request. Selection results must preserve the original row review labels and source provenance. Test-only fixtures remain isolated under `tests/` and must never be used by application code.

## External-source verification boundary

The supplier's public site is [Al-Andalosia](https://al-andalosia.com/). The official [Square diffuser PDF URL](https://al-andalosia.com/wp-content/uploads/catalog/1-Square-Ceiling-Diffuser.pdf) currently responds with a JavaScript catalogue page to browser extraction; direct HTTP HEAD from the audit environment returned HTTP 406. A current controlled manufacturer-hosted diffuser-performance PDF was therefore not obtained in this check. The detailed Square and Circular tables reviewed for this implementation were available as user-uploaded copies on Scribd. These copies carry Al-Andalosia branding, but their upload location and revision status do not establish that they are the latest controlled manufacturer revisions. They are transcription references, not current manufacturer approval.

The reproduced Intertek verification pages identify representative samples and test standards/reports. They are not the original full test reports and do not certify every catalogue size or operating point. The original reports and sample/model mapping have not been obtained.

No row is marked `manufacturer_confirmed`. That status is reserved for written supplier confirmation or a controlled manufacturer document that explicitly resolves the exact model, size and field.

## Confirmed differences and unresolved source questions

1. **Printed total flow versus legacy flow.** Some square-family `cfm` arrays in `catalog_data.py` differ from the rounded total CFM printed by the vendor. For example, the 9×9 row at 300 FPM is recorded in one printed total-flow table as 168 CFM, while the legacy array holds 169 CFM. Normalized rows preserve both values and emit an audit warning; this work does not change the calculator's active airflow interpolation.
2. **Return CCD airflow basis.** The return CCD table does not publish CFM or a verified effective-area/AK value. The normalized records leave return airflow unavailable and tag it `not_published_no_verified_ak`. Gross neck/face area is not assumed to be AK, so no airflow is inferred from it. The previous implementation that borrowed supply CFM by array index has been removed.
3. **Directional flow rounding and OCR conflict.** The 4SCD table lists CFM per side as rounded integers. Four times each per-side value can differ from the printed total by a few CFM. The 15×15 row at 500 FPM is especially uncertain: the available text extraction reads 159 CFM per side, while the printed total 780 CFM divided by four sides implies 195 CFM. The normalized record retains 195 as a reconciliation candidate and explicitly notes that it has not been visually confirmed from the source page. The audit checks side/total differences with an explicit 5 CFM tolerance; it does not silently claim the extracted 159 is verified.
4. **AK and model identity.** The 4SCD table prints AK values for 6×6 (0.13), 9×9 (0.28), 12×12 (0.50), 15×15 (0.79), 18×18 (0.13), 21×21 (1.54) and 24×24 (2.00) ft². The 18×18 value is anomalous and is withheld from the normalized numeric record. The old repository value 1.13 on 4SCD-18 was not source-traceable and has been removed. The same 4CCD round-neck table on printed pp.24–25 lists a 16-inch round-neck diffuser with AK=0.977 ft² fitting an 18×18 square neck, and another 16-inch row with AK=1.13 ft² fitting a 21×21 square neck. These 18×18/21×21 values are fit dimensions, not square 4SCD model sizes. They are not transferable. The independent 3SCD table on printed p.14 repeats the same AK sequence; its records retain their own family identity and provenance. Other AK values are catalog transcriptions only, not manufacturer-confirmed and not automatically ASHRAE Ao.
5. **Throw endpoints.** Available copies conflict on the terminal-velocity definitions (including 75/35 fpm and 50/100 fpm wording). The normalized records retain published ranges but do not relabel them T100/T50. The Legacy calculator still maps range endpoints to T100/T50 fields for compatibility; those outputs are proxies and must not be treated as verified manufacturer throw or comfort compliance. The UI now labels the T50/L display as a legacy proxy.
6. **Acoustics.** Circular tables show numeric NC values while the 4SCD table uses colour bands. The 3SCD table on p.14 has no numeric NC column. A separate SCD3/AND-GI-SCD3 copy has a dB(A) source column; its product-code/revision crosswalk to the 3SCD table is not established, so it is not mapped or treated as NC. The UI labels values as acoustic results rather than Estimated NC when numeric NC is absent. The p.8 selection guide separately lists LwA and LwNC; these quantities are not interchangeable. The records do not calculate room NC.
7. **Page-8 SI selection guide.** The guide separately lists LwA and LwNC labels, Aeff and dimensions. It is recorded separately and must be reconciled with the page-6 performance table before it drives automatic selection.
8. **Unsupported models.** The catalogue includes 1-way/2-way square and rectangular models, 3-way/4-way rectangular models and 4CCD round-neck tables. They are not normalized as active models yet. They require separate transcription and source checks before support can be claimed.

## Automated integrity checks

`validate_operating_points()` checks that numeric values are finite; velocities are positive, unique and strictly increasing per model/direction; available airflow values are positive and increasing (explicitly unavailable curves are not fabricated); total pressure does not decrease with velocity; throw ranges are non-negative and ordered; known four-side 4SCD flows reconcile to the published total within the documented rounding tolerance; and the 18×18 AK remains withheld while unambiguous AK transcriptions remain separate from legacy metadata. It emits warnings—not silent corrections—when legacy calculator flow differs from the printed total. The 3SCD table's side-A per-side CFM is transcribed; side-B per-side CFM is not published and remains unavailable, so automatic selection is blocked. The page-5 ceiling limits are exposed as source-traced rows and remain the common table used by the calculator.

`performance()` returns endpoint-clamped values for compatibility, but provides `in_range=False` and a warning that endpoint values were clamped and not extrapolated. Selection results carry that warning. Out-of-range endpoint values must not be interpreted as a validated operating point.

## Recommended next work

Before promoting catalog data, request supplier confirmation for the 18×18 AK and throw definitions, obtain the full original Intertek reports, then manually transcribe/check remaining 1/2/3/4-way rectangular and 4CCD tables. Add missing per-direction flow values only when the source provides them, and keep sound power, catalog NC and room NC as separate fields. Only after these checks should the normalized records become the sole calculation source and be used to rank or reject diffuser selections.
