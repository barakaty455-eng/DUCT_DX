# UI visual QA checklist

This checklist supplements the automated Qt offscreen tests. It is not considered
complete until the application has been opened and inspected on both Windows and
Fedora using a real desktop session.

## Windows

- [ ] Inspect at 100%, 125%, and 150% display scaling.
- [ ] Confirm SVG icons remain sharp and align vertically with button text.
- [ ] Open the ESP calculator and confirm Apply is disabled before a valid
      calculation; its icon must use the disabled palette and remain legible.
- [ ] Confirm warning, error, and information status icons align with their text.
- [ ] Resize the window so long warning messages wrap; icons must remain aligned
      and must not be clipped or detached from their message.
- [ ] Check the main workflow navigation, Room Designer toolbar, and export
      actions for clipping or excessive button width.

## Fedora

- [ ] Repeat the 100%, 125%, and 150% scaling checks in a GNOME session.
- [ ] Inspect both light and dark GTK/GNOME themes.
- [ ] Confirm icons remain legible against the application palette in both themes.
- [ ] Repeat the disabled Apply and long-warning checks.

## Disabled-action explanations

- [ ] Empty Room Designer: deletion, auto-distribution, DXF export, and Apply
      tooltips explain the missing selection or valid-room prerequisite.
- [ ] Duct Design: report export explains that a current connected-network
      calculation is required; a Cart snapshot is not presented as an authoritative
      report.
- [ ] CAD Import: report export explains that a current mapped-network result is
      required and that stale results must be rebuilt.

## Screenshot gate

After the Windows and Fedora checks pass, capture the real main application
window and add it under docs/images/. Update the README with that exact image.
Do not use a mockup, icon-sheet preview, or offscreen CI rendering as a substitute
for a desktop screenshot. Record the tested OS, theme, and display scale alongside
the capture.


## Equipment Selection — functional and visual states

Run these checks on the real desktop UI after the automated Qt suite passes.

### Catalog Search / Legacy

- [ ] Initial state: Add Selected, Add Best Match, Combine Units, and Export are disabled until a current search result exists.
- [ ] One suitable row: Add Selected is enabled; Combine Units is enabled.
- [ ] One NOT SUITABLE row: Add Selected and Combine Units are disabled; the decision reason is visible.
- [ ] Multiple suitable rows: Ctrl-click (Windows/Linux) or Command-click (macOS) selects complete rows; Add Selected is disabled and Combine Units is enabled.
- [ ] Mixed suitable / NOT SUITABLE selection: Combine Units is disabled and the selection message explains why.
- [ ] Change any capacity, sensible load, heating load, airflow, ESP value, ESP source/reference, sound, catalog, phase, outdoor temperature, fan speed, margin, or ceiling input after search: stale banner appears and every action that consumes old results is disabled.
- [ ] Attempt Add Selected, Add Best Match, Combine Units, and Export after changing inputs: each backend action rejects stale results even if invoked directly.
- [ ] Search again: stale banner clears and actions are re-enabled only for valid current results.
- [ ] Sort columns after changing requirements: sorting does not refresh the cached result signature or re-enable stale actions.
- [ ] Sort columns and select rows: selected model identity remains correct; multi-row selection does not silently add only the first row.
- [ ] Combine one row: default quantity is 2; changing quantity updates totals immediately.
- [ ] Combine several rows: each quantity is independent; setting every quantity to zero disables Add Combination.
- [ ] Combined check displays cooling, sensible, heating, and airflow totals separately.
- [ ] Mixed catalog family, unknown power supply, or inconsistent power supply is blocked with an explanation.
- [ ] Different fan-speed / ESP operating points do not produce a fabricated combined airflow or a misleading group ESP value.
- [ ] Under-capacity combination requires a documented manual review reason and remains NOT SUITABLE / unconfirmed.
- [ ] Manual override for a NOT SUITABLE single unit requires a reason and never changes its engineering status to approved.
- [ ] Selection Cart shows the full model combination and keeps it explicitly unconfirmed until the formal engineering confirmation workflow is completed.

### Engineering Selection / Phase 3

- [ ] No room selected: Load Requirements / Request Candidates / Confirm Selection states explain the missing prerequisite.
- [ ] Incomplete requirement: show missing fields; do not show a generic no-match message as if candidate evaluation completed.
- [ ] Valid requirement: candidates show status, warnings, source/provenance, and rejection reasons.
- [ ] Candidate selection enables Confirm only for an acceptable candidate.
- [ ] Switching room/system or changing ESP/application clears prior candidates and disables Confirm.
- [ ] Confirmed selection is tied to the canonical room/system identity and survives Save/Open.
- [ ] Revalidation flags changed requirements/catalog fingerprints without silently replacing the saved selection.

### Layout and interaction

- [ ] At 100%, 125%, and 150% scaling, table headers, row status, selection label, and all action buttons remain visible.
- [ ] At 1024 px width and typical laptop dimensions, the left requirement panel and right results panel remain usable; no action button is clipped.
- [ ] Long model names, long decision reasons, empty cells, and large candidate sets remain readable using horizontal scrolling or wrapping where appropriate.
- [ ] Keyboard-only navigation reaches every input, table, quantity spin box, and action button; disabled actions are skipped or clearly disabled.
- [ ] Focus indicators and selected-row contrast remain visible in the dark theme.
- [ ] Dialog can be resized; its totals and Add/Cancel actions remain visible without clipping.
- [ ] No misleading green "covers the load" state appears when any required metric is missing or unverified.
