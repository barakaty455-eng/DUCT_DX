from dataclasses import replace

import pytest

from diffuser_catalog_records import (
    ceiling_selection_limits,
    cfm_balance_issue,
    circular_selection_guide,
    operating_points,
    validate_operating_points,
)
from diffuser_calculator import (
    calculate_performance, evaluate_layout, get_catalog, performance,
    rank_options, room_layout_from_geometry, select_layout_for_geometry,
)
from room_geometry import RoomGeometry


def test_supported_diffuser_data_normalizes_with_provenance_and_geometry():
    records = operating_points()
    assert records
    assert {record.family for record in records} == {
        "CCD-supply", "CCD-return", "4SCD", "3SCD"
    }
    assert all(record.printed_page > 0 for record in records)
    assert all(record.verification_status for record in records)
    assert all(record.face_shape and record.neck_shape for record in records)
    assert all((record.airflow_cfm is None or record.airflow_cfm > 0) and record.neck_velocity_fpm > 0 for record in records)


def test_current_vendor_tables_have_ordered_operating_points_and_explicit_audit_warnings():
    issues = validate_operating_points()
    errors = [issue for issue in issues if issue.severity == "ERROR"]
    warnings = [issue for issue in issues if issue.severity == "WARNING"]
    assert errors == []
    # Several legacy SQUARE flows were calculated from face area × velocity;
    # the new records preserve the printed total values and make differences visible.
    assert any(issue.field == "calculator_airflow_cfm" for issue in warnings)
    assert any(issue.field == "directional_flow_cfm_each" for issue in warnings)


def test_supplier_total_airflows_are_not_silently_replaced_by_legacy_calculations():
    square_9_at_300 = next(
        row for row in operating_points()
        if row.model_id == "4SCD-9"
        and row.throw_direction == "each-of-4-sides"
        and row.neck_velocity_fpm == 300
    )
    assert square_9_at_300.airflow_cfm == 168
    assert square_9_at_300.calculator_airflow_cfm == 169
    assert square_9_at_300.directional_flow_cfm_each == 42
    assert square_9_at_300.printed_page == 11


def test_directional_flow_balance_checks_total_with_declared_rounding_tolerance():
    assert cfm_balance_issue(168, (42, 42, 42, 42), tolerance_cfm=5) is None
    issue = cfm_balance_issue(160, (42, 42, 42, 42), tolerance_cfm=5)
    assert issue == "directional flow sum differs from total by 8 CFM"


def test_bad_catalog_row_is_reported_instead_of_accepted():
    row = next(
        item for item in operating_points()
        if item.model_id == "CCD-6" and item.neck_velocity_fpm == 300
    )
    issues = validate_operating_points((replace(row, total_pressure_inwg=-0.1),))
    assert any(issue.field == "total_pressure_inwg" for issue in issues)


def test_ccd_metric_selection_guide_is_separate_and_source_traced():
    guide = circular_selection_guide()
    assert len(guide) == 8
    assert guide[0].model_id == "CCD-6-SI-guide"
    assert guide[0].printed_page == 8
    assert guide[0].min_flow_m3h < guide[0].max_flow_m3h
    assert guide[0].effective_area_m2 > 0
    assert "LwA 40 dB(A)" in guide[0].notes


def test_ceiling_limits_are_source_traced_and_match_the_calculator_table():
    rows = ceiling_selection_limits()
    assert [row.ceiling_height_ft for row in rows] == [8, 10, 12, 14, 16]
    assert all(row.printed_page == 5 for row in rows)
    assert rows[0].max_airflow_cfm_per_diffuser == 800
    assert rows[-1].max_supply_delta_t_f == 30


def test_3scd_side_a_cfm_is_transcribed_and_side_b_remains_unavailable():
    rows = operating_points()
    side_a = next(
        item for item in rows
        if item.model_id == "3SCD-12" and item.throw_direction == "a"
        and item.neck_velocity_fpm == 400
    )
    side_b = next(
        item for item in rows
        if item.model_id == "3SCD-12" and item.throw_direction == "b"
        and item.neck_velocity_fpm == 400
    )
    assert side_a.directional_flow_cfm_each == 150
    assert side_b.directional_flow_cfm_each is None
    issues = validate_operating_points((side_b,))
    assert any(
        issue.field == "directional_flow_cfm_each"
        and issue.severity == "WARNING"
        and "side-B" in issue.message
        for issue in issues
    )


def test_15_in_4scd_500_fpm_side_flow_ocr_conflict_is_disclosed():
    row = next(
        item for item in operating_points()
        if item.model_id == "4SCD-15"
        and item.throw_direction == "each-of-4-sides"
        and item.neck_velocity_fpm == 500
    )
    assert row.airflow_cfm == 780
    assert row.directional_flow_cfm_each == 195
    assert "text extraction reads 159 CFM per side" in row.notes
    assert "not visually confirmed" in row.notes


def test_18_in_square_ak_anomaly_is_withheld_from_numeric_records():
    row = next(
        item for item in operating_points()
        if item.model_id == "4SCD-18" and item.throw_direction == "each-of-4-sides"
    )
    assert row.catalog_ak_raw_ft2 is None
    assert row.calculator_ak_ft2 is None
    assert not any(
        issue.field == "AK"
        for issue in validate_operating_points((row,))
    )


def test_unambiguous_4scd_ak_transcriptions_are_separate_from_legacy_metadata():
    expected = {6: 0.13, 9: 0.28, 12: 0.50, 15: 0.79, 21: 1.54, 24: 2.00}
    records = operating_points()
    for size, ak in expected.items():
        row = next(
            item for item in records
            if item.model_id == f"4SCD-{size}"
            and item.throw_direction == "each-of-4-sides"
        )
        assert row.catalog_ak_raw_ft2 == ak
        assert row.calculator_ak_ft2 is None



def test_3scd_table_has_cfm_fpm_and_side_a_flow_but_no_numeric_nc():
    rows = operating_points()
    side_a = next(item for item in rows if item.model_id == "3SCD-6" and item.throw_direction == "a")
    side_b = next(item for item in rows if item.model_id == "3SCD-6" and item.throw_direction == "b")
    assert side_a.airflow_basis == "catalog_table_reported"
    assert side_a.airflow_cfm == 50
    assert side_a.neck_velocity_fpm == 200
    assert side_a.directional_flow_cfm_each == 19
    assert side_b.directional_flow_cfm_each is None
    assert "side-B per-side CFM is not published" in side_b.notes
    assert side_a.nc_numeric is None
    assert "no numeric NC" in side_a.nc_label
    assert "dB(A) source is not mapped" in side_a.acoustic_basis
    model = get_catalog("Square 3-way")[0]
    result = performance(model, model.cfm[2])
    assert result.nc is None
    assert "no numeric NC" in result.nc_label


def test_3scd_18_inch_ak_anomaly_is_withheld():
    row = next(
        item for item in operating_points()
        if item.model_id == "3SCD-18" and item.throw_direction == "a"
    )
    assert row.catalog_ak_raw_ft2 is None
    assert "AK=0.13 ft²" in row.notes


def test_return_ccd_does_not_invent_cfm_without_verified_effective_area():
    records = operating_points()
    return_rows = [row for row in records if row.family == "CCD-return"]
    assert return_rows
    assert all(row.airflow_cfm is None for row in return_rows)
    assert all(row.calculator_airflow_cfm is None for row in return_rows)
    assert all(row.airflow_basis == "not_published_no_verified_ak" for row in return_rows)
    assert all("effective-area/AK basis is not established" in row.notes for row in return_rows)


def test_catalog_validator_rejects_non_finite_operating_values():
    row = next(item for item in operating_points() if item.model_id == "CCD-6" and item.neck_velocity_fpm == 300)
    issues = validate_operating_points((
        replace(row, airflow_cfm=float("nan")),
        replace(row, neck_velocity_fpm=float("inf")),
    ))
    assert any(issue.field == "airflow_cfm" and "finite" in issue.message for issue in issues)
    assert any(issue.field == "neck_velocity_fpm" and "finite" in issue.message for issue in issues)


def test_flow_balance_rejects_non_finite_inputs_and_invalid_tolerance():
    assert "finite" in cfm_balance_issue(100, (50, float("nan")))
    assert "tolerance" in cfm_balance_issue(100, (50, 50), tolerance_cfm=-1)


def test_performance_exposes_clamping_warning_beyond_catalog_range():
    diffuser = next(item for item in get_catalog("ccd") if item.neck_dia_inch == 10)
    result = performance(diffuser, diffuser.cfm[-1] * 1.1)
    assert not result.in_range
    assert result.warning is not None
    assert "outside catalog table" in result.warning
    assert "no engineering result is available" in result.warning
    assert result.pt is None
    assert result.t100 is None
    assert result.t50 is None
    assert result.t50_back is None
    assert result.nc is None


def test_catalog_performance_boundaries_and_ranking_do_not_extrapolate():
    diffuser = next(item for item in get_catalog("ccd") if item.neck_dia_inch == 10)

    minimum = performance(diffuser, diffuser.v[0] * diffuser.neck_area_ft2)
    maximum = performance(diffuser, diffuser.v[-1] * diffuser.neck_area_ft2)
    assert minimum.in_range
    assert maximum.in_range
    assert minimum.pt == diffuser.pt[0]
    assert maximum.pt == diffuser.pt[-1]

    below = performance(diffuser, diffuser.v[0] * diffuser.neck_area_ft2 - 0.01)
    above = performance(diffuser, diffuser.v[-1] * diffuser.neck_area_ft2 + 0.01)
    assert not below.in_range and below.warning
    assert not above.in_range and above.warning
    assert all(value is None for value in (
        below.pt, below.t100, below.t50, below.t50_back, below.nc,
        above.pt, above.t100, above.t50, above.t50_back, above.nc,
    ))
    with pytest.raises(ValueError, match="outside catalog table"):
        calculate_performance(
            diffuser, diffuser.v[-1] * diffuser.neck_area_ft2 + 0.01)

    assert rank_options(
        diffuser.v[-1] * diffuser.neck_area_ft2 + 0.01,
        catalog=[diffuser], max_qty=1, top=1
    ) == []


def test_manual_layout_rejects_out_of_range_performance_before_acceptance():
    diffuser = next(item for item in get_catalog("ccd") if item.neck_dia_inch == 10)
    geometry = RoomGeometry.from_vertices(
        [(0, 0), (6, 0), (6, 6), (0, 6)], 3.0)
    room = room_layout_from_geometry(geometry)
    with pytest.raises(RuntimeError, match="No catalog diffuser can handle"):
        evaluate_layout(
            1_000_000, positions_ft=[(10, 10)], room=room,
            catalog=[diffuser])
    automatic = select_layout_for_geometry(
        geometry, 1_000_000, catalog=[diffuser])
    assert not automatic.success
    assert automatic.selected_model is None
    assert automatic.placed_quantity == 0
