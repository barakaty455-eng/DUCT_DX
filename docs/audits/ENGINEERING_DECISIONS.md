# Engineering Decisions

- Al-Andalosia revision `2026-12-21-uploaded-datasheet-bundle` is authorized by explicit project-owner confirmation for automatic selection. This does not imply manufacturer verification or product-level engineering approval.
- Authorization is bound to Al-Andalosia, catalog `al_andalosia_air_outlets_2026`, exact revision and dataset identity. Per-record identity must match before the override is applied.
- Historical verification and family approval metadata and source provenance remain preserved.
- `evaluate_operating_point_eligibility()` is the production request-specific gate used by `DiffuserSelectionService.select()` and its compatibility blocker wrapper. It returns structured field and diagnostic decisions; unknown diagnostics fail closed.
- The catalog module's `selection_eligible_points()` helper has no production callers and remains a limited airflow/pressure prefilter. It now applies the same exact owner revision scope and does not promote field verification metadata.
- Request hard pressure limits require a valid value in the requested total/static basis. Preference mode remains non-blocking when the requested basis is unavailable and records a warning. Total and static values are never converted implicitly.
- Interpolation requires matching pressure and airflow bases. The selected result records both endpoint identities/provenance/diagnostics and includes them in its result fingerprint.
