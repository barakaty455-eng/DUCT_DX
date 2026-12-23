import pytest

from diffuser_selection import (
    DiffuserCatalogRegistry,
    DiffuserSelectionRequest,
    DiffuserSelectionService,
    DiffuserSelectionStatus,
)
from diffuser_selection.service import DiffuserCatalog, request_from_equipment


@pytest.mark.parametrize("parameter, kwargs, blocked", [
    ("Throw", {}, False),
    ("Throw", {"required_throw_ft": 8}, True),
    ("NC", {}, False),
    ("NC", {"max_nc": 30}, True),
    ("AK", {}, False),
    ("Pt", {"max_pressure_drop_inwg": 0.5}, True),
    ("Pt", {}, False),
    ("Ps", {}, False),
    ("unmapped-field", {}, True),
])
def test_catalog_diagnostic_applicability_is_request_specific(parameter, kwargs, blocked):
    from diffuser_selection.service import evaluate_operating_point_eligibility

    record = {
        "model_id": "DIAG", "family": "supply", "airflow_cfm": 300,
        "total_pressure_inwg": 0.1, "family_engine_approved": True,
        "verification_status": "verified", "automatic_selection_approved": True,
        "engineering_diagnostics": ({
            "parameter_name": parameter,
            "anomaly_classification": "TEST_DIAGNOSTIC",
            "source_pdf": "catalog.pdf", "source_pdf_page": 2,
        },),
    }
    request = DiffuserSelectionRequest(
        room_id="R1", equipment_id="AHU-1", room_airflow_cfm=300,
        equipment_airflow_cfm=500, **kwargs,
    )
    eligibility = evaluate_operating_point_eligibility(record, request)
    assert bool(eligibility.reasons) is blocked
    decision = eligibility.diagnostic_decisions[0]
    assert decision["parameter_name"] == parameter
    assert decision["source_provenance"] == {
        "source_pdf": "catalog.pdf", "source_pdf_page": 2,
    }
    if blocked:
        assert decision["decision"] == "block"
    else:
        assert decision["decision"] == "warn"
        assert any("retained as a warning" in warning for warning in eligibility.warnings)


def test_catalog_diagnostic_inherits_operating_point_source_provenance():
    from diffuser_selection.service import evaluate_operating_point_eligibility

    record = {
        "airflow_cfm": 300,
        "family_engine_approved": True,
        "source_pdf": "approved-source.pdf",
        "source_pdf_sha256": "b" * 64,
        "source_pdf_page": 9,
        "source_table_id": "TABLE-2",
        "source_row_id": "ROW-17",
        "engineering_diagnostics": ({
            "parameter_name": "Throw",
            "anomaly_classification": "POSSIBLE_SOURCE_LABEL_TYPO",
        },),
    }
    eligibility = evaluate_operating_point_eligibility(record, DiffuserSelectionRequest(
        room_id="R1", equipment_id="AHU-1", room_airflow_cfm=300,
        equipment_airflow_cfm=500,
    ))
    provenance = eligibility.diagnostic_decisions[0]["source_provenance"]
    assert provenance == {
        "source_pdf": "approved-source.pdf",
        "source_pdf_sha256": "b" * 64,
        "source_pdf_page": 9,
        "source_table_id": "TABLE-2",
        "source_row_id": "ROW-17",
    }


def test_approved_source_does_not_authorize_unknown_record_status():
    from dataclasses import replace
    from diffuser_selection.service import default_diffuser_registry

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    point = dict(catalog.records[0], verification_status="unknown")
    result = DiffuserSelectionService(DiffuserCatalogRegistry((
        replace(catalog, records=(point,)),
    ))).select(DiffuserSelectionRequest(
        "R1", "AHU", point["airflow_cfm"], 5000,
        catalog_id=catalog.catalog_id, family=point["family"],
        allow_additional_diffusers=False,
    ))
    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any("verification_status" in reason for reason in result.rejection_reasons)


def test_published_round_airflow_is_retained_with_continuity_warning():
    from dataclasses import replace
    from diffuser_selection.service import default_diffuser_registry

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    point = next(p for p in catalog.records if p["family"] == "round_ccd_supply"
                 and p["neck_size"] == "12 in" and p["neck_velocity_fpm"] == 300)
    result = DiffuserSelectionService(DiffuserCatalogRegistry((
        replace(catalog, records=(point,)),
    ))).select(DiffuserSelectionRequest(
        "R1", "AHU", 225, 500, catalog_id=catalog.catalog_id,
        family="round_ccd_supply", max_pressure_drop_inwg=0.5,
        allow_additional_diffusers=False,
    ))
    assert result.selected
    assert result.airflow_per_diffuser_cfm == 225
    assert any("printed airflow is retained" in warning for warning in result.warnings)
    assert result.candidate["eligibility"]["diagnostic_decisions"][0]["decision"] == "warn"


def test_flagged_pressure_is_not_used_for_preference_or_reported_as_valid():
    from dataclasses import replace
    from diffuser_selection.service import default_diffuser_registry

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    point = next(p for p in catalog.records if any(
        d["parameter_name"] == "Pt" for d in p["engineering_diagnostics"]
    ))
    service = DiffuserSelectionService(DiffuserCatalogRegistry((
        replace(catalog, records=(point,)),
    )))
    request = DiffuserSelectionRequest(
        "R1", "AHU", point["airflow_cfm"], 10000, catalog_id=catalog.catalog_id,
        family=point["family"], max_pressure_drop_inwg=0.5,
        pressure_limit_mode="preference", allow_additional_diffusers=False,
    )
    result = service.select(request)
    assert result.selected
    assert result.pressure_drop_inwg is None
    assert result.candidate["pressure_assessment"]["comparable"] is False
    assert service.select(replace(request, pressure_limit_mode="hard_limit")).status is (
        DiffuserSelectionStatus.NO_CANDIDATE
    )


def test_catalog_pressure_labels_do_not_mix_static_total_and_generic_loss():
    from dataclasses import replace

    from diffuser_selection.service import default_diffuser_registry

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    generic = next(p for p in catalog.records if p["family"] == "square_scd3")
    static = next(p for p in catalog.records if p["family"] == "square_scd1_scd2_return")
    assert generic["pressure_loss_inwg"] is not None
    assert generic["total_pressure_inwg"] is None
    assert static["static_pressure_inwg"] > 0
    assert static["total_pressure_inwg"] is None
    assert static["source_pressure_value"] < 0
    assert static["static_pressure_basis_verified"]
    result = DiffuserSelectionService(DiffuserCatalogRegistry((
        replace(catalog, records=(static,)),
    ))).select(DiffuserSelectionRequest(
        "R1", "AHU", static["airflow_cfm"], 5000, diffuser_type="return",
        catalog_id=catalog.catalog_id, pressure_basis="static",
        max_pressure_drop_inwg=1, allow_additional_diffusers=False,
    ))
    assert result.selected
    assert result.pressure_drop_inwg == pytest.approx(static["static_pressure_inwg"])
    assert result.provenance["pressure_value_basis"] == "static"


def test_owner_override_requires_exact_record_identity_and_preserves_metadata():
    from dataclasses import replace
    from diffuser_selection.service import (
        _al_andalosia_2026_selection_records,
        _record_matches_authorization,
        default_diffuser_registry,
    )

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    context = catalog.authorization
    assert context is not None and context.valid_owner_override
    record = dict(_al_andalosia_2026_selection_records()[0])
    assert _record_matches_authorization(record, context)
    original = (record["family_engine_approved"], record["verification_status"])
    for key, value in (
        ("manufacturer", "Other"), ("catalog_id", "other_catalog"),
        ("catalog_revision", "other_revision"), ("dataset_identity", "other_dataset"),
        ("manufacturer", None), ("catalog_id", ""),
        ("catalog_revision", 3), ("dataset_identity", None),
    ):
        changed = dict(record)
        changed[key] = value
        assert not _record_matches_authorization(changed, context), (key, value)
    assert (record["family_engine_approved"], record["verification_status"]) == original
    assert record["source_pdf"] and record["source_pdf_sha256"]
    assert not replace(context, revision="other_revision").valid_owner_override
    assert not replace(context, manufacturer="Other").valid_owner_override
    assert not replace(context, dataset_identity="other_dataset").valid_owner_override


def test_default_registry_binds_authorization_to_approved_catalog_only():
    from dataclasses import replace
    from diffuser_selection.service import default_diffuser_registry

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    assert catalog.enabled is True
    assert catalog.authorization is not None
    assert catalog.authorization.valid_owner_override
    assert catalog.authorization.revision == "2026-12-21-uploaded-datasheet-bundle"
    assert not replace(catalog.authorization, automatic_selection_enabled=False).valid_owner_override
    assert not replace(catalog.authorization, approval_status="unconfirmed").valid_owner_override
    assert not replace(catalog.authorization, owner_authorized=False).valid_owner_override
    assert not replace(catalog.authorization, authorization_scope="all_revisions").valid_owner_override
    assert not replace(catalog.authorization, authorization_source="supplier_verified").valid_owner_override


def test_exact_owner_override_releases_pending_record_without_promoting_metadata():
    from dataclasses import replace
    from diffuser_selection.service import default_diffuser_registry

    source_catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    record = dict(source_catalog.records[0])
    original_metadata = {
        key: record.get(key)
        for key in ("verification_status", "automatic_selection_approved", "family_engine_approved")
    }
    record.update({
        "verification_status": "transcribed_pending_review",
        "automatic_selection_approved": False,
        "family_engine_approved": False,
    })
    test_catalog = replace(source_catalog, records=(record,))
    result = DiffuserSelectionService(DiffuserCatalogRegistry((test_catalog,))).select(
        DiffuserSelectionRequest(
            room_id="R1", equipment_id="AHU-1", room_airflow_cfm=50,
            equipment_airflow_cfm=500,
            catalog_id="al_andalosia_air_outlets_2026",
            family="square_scd1_scd2_supply",
        )
    )
    assert result.status is DiffuserSelectionStatus.SELECTED
    eligibility = result.candidate["eligibility"]
    assert eligibility["authorization_context"]["authorized"] is True
    assert eligibility["manufacturer_verification_status"] == "transcribed_pending_review"
    assert eligibility["record_selection_approval"] is False
    assert record["verification_status"] == "transcribed_pending_review"
    assert record["automatic_selection_approved"] is False
    assert record["family_engine_approved"] is False
    assert {
        key: source_catalog.records[0].get(key) for key in original_metadata
    } == original_metadata
    assert not replace(
        source_catalog.authorization, revision="other_revision"
    ).valid_owner_override


def test_selected_candidate_exposes_structured_eligibility_and_provenance():
    catalog = DiffuserCatalog(
        catalog_id="eligible", manufacturer="Vendor", version="1",
        records=({
            "model_id": "MODEL-A", "family": "supply", "neck_size": "10 in",
            "airflow_cfm": 300, "total_pressure_inwg": 0.1,
            "pressure_basis": "total_pressure", "airflow_basis": "per_diffuser",
            "family_engine_approved": True, "verification_status": "verified",
            "automatic_selection_approved": True,
            "source_pdf": "source.pdf", "source_pdf_sha256": "a" * 64,
            "source_pdf_page": 3, "source_table_id": "T1", "source_row_id": "R4",
        },),
    )
    result = DiffuserSelectionService(DiffuserCatalogRegistry((catalog,))).select(
        DiffuserSelectionRequest(
            room_id="ROOM-1", equipment_id="AHU-1", room_airflow_cfm=300,
            equipment_airflow_cfm=500, catalog_id="eligible", family="supply",
        )
    )
    assert result.status is DiffuserSelectionStatus.SELECTED
    assert result.model_id == "MODEL-A"
    eligibility = result.candidate["eligibility"]
    assert eligibility["status"] == "eligible_with_warnings"
    assert any("throw_max_ft" in warning for warning in eligibility["warnings"])
    assert eligibility["source_provenance"]["source_pdf"] == "source.pdf"
    assert eligibility["calculation_basis"]["pressure_basis"] == "total_pressure"


def test_unrequested_nc_does_not_change_deterministic_candidate_ranking():
    records = (
        {"model_id": "Z-MODEL", "family": "supply", "neck_size": "10 in",
         "airflow_cfm": 300, "total_pressure_inwg": 0.1, "nc_numeric": 15,
         "family_engine_approved": True, "verification_status": "verified",
         "automatic_selection_approved": True},
        {"model_id": "A-MODEL", "family": "supply", "neck_size": "10 in",
         "airflow_cfm": 300, "total_pressure_inwg": 0.1, "nc_numeric": 35,
         "family_engine_approved": True, "verification_status": "verified",
         "automatic_selection_approved": True},
    )
    def select(points):
        registry = DiffuserCatalogRegistry((DiffuserCatalog(
            catalog_id="ranking", manufacturer="Vendor", version="1", records=points,
        ),))
        return DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
            room_id="R1", equipment_id="AHU-1", room_airflow_cfm=300,
            equipment_airflow_cfm=500, catalog_id="ranking", family="supply",
        ))

    first = select(records)
    reversed_records = select(tuple(reversed(records)))
    assert first.model_id == reversed_records.model_id == "A-MODEL"


def test_default_catalog_owner_policy_keeps_engineering_rejections():
    result = DiffuserSelectionService().select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=50,
        equipment_airflow_cfm=995, catalog_id="al_andalosia_air_outlets_2026",
        family="square_scd1_scd2_supply", max_pressure_drop_inwg=0.001,
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any("pressure" in reason.casefold() for reason in result.rejection_reasons)


def test_room_allocation_cannot_exceed_selected_equipment_airflow():
    result = DiffuserSelectionService().select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=1001,
        equipment_airflow_cfm=995,
    ))

    assert result.status is DiffuserSelectionStatus.AIRFLOW_MISMATCH
    assert "exceeds equipment airflow" in result.rejection_reasons[0]


def test_dynamic_catalog_can_be_added_and_disabled_without_engine_change():
    registry = DiffuserCatalogRegistry()
    registry.register(DiffuserCatalog(
        catalog_id="aurora_diffusers", manufacturer="Aurora", version="2026",
        records=(
            {
                "model_id": "AUR-24", "family": "AUR-supply", "neck_size": "12 in",
                "airflow_cfm": 400, "total_pressure_inwg": 0.10,
                "throw_max_ft": 16, "nc_numeric": 24, "verification_status": "verified",
                "automatic_selection_approved": True,
                "family_engine_approved": True,
                "nc_basis_verified": True, "throw_basis_verified": True,
                "source_pdf": "aurora.pdf", "source_pdf_sha256": "a" * 64,
                "source_pdf_page": 8, "source_row_id": "ROW-400",
            },
            {
                "model_id": "AUR-24", "family": "AUR-supply", "neck_size": "12 in",
                "airflow_cfm": 500, "total_pressure_inwg": 0.12,
                "throw_max_ft": 18, "nc_numeric": 25, "verification_status": "verified",
                "automatic_selection_approved": True,
                "family_engine_approved": True,
                "nc_basis_verified": True, "throw_basis_verified": True,
                "source_pdf": "aurora.pdf", "source_pdf_sha256": "a" * 64,
                "source_pdf_page": 8, "source_row_id": "ROW-500",
            },
        ),
    ))
    service = DiffuserSelectionService(registry)
    request = DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=450,
        equipment_airflow_cfm=995, catalog_id="aurora_diffusers", family="AUR-supply",
        max_nc=30, required_throw_ft=15,
    )

    selected = service.select(request)
    assert selected.status is DiffuserSelectionStatus.SELECTED
    assert selected.model_id == "AUR-24"
    assert selected.airflow_per_diffuser_cfm == pytest.approx(450)
    assert selected.catalog_airflow_cfm == pytest.approx(500)
    assert selected.pressure_drop_inwg == pytest.approx(0.11)
    assert selected.throw_max_ft == pytest.approx(17)
    assert selected.nc_numeric == pytest.approx(25.0)
    assert selected.candidate["nc_interpolation_policy"] == "maximum_verified_bracket_endpoint"
    assert selected.candidate["nc_bracket_values"] == [24.0, 25.0]
    assert any("worse verified endpoint" in warning for warning in selected.warnings)
    assert selected.candidate["curve_bracket_cfm"] == [400.0, 500.0]
    assert selected.candidate["interpolation_fraction"] == pytest.approx(0.5)
    assert [item["airflow_cfm"] for item in selected.candidate["interpolation_endpoints"]] == [400.0, 500.0]
    assert [item["endpoint_id"] for item in selected.candidate["interpolation_endpoints"]] == [
        "ROW-400", "ROW-500",
    ]
    assert all(
        item["source_provenance"]["source_pdf"] == "aurora.pdf"
        for item in selected.candidate["interpolation_endpoints"]
    )
    assert any("interpolated" in warning for warning in selected.warnings)
    registry.set_enabled("aurora_diffusers", False)
    disabled = service.select(request)
    assert disabled.status is DiffuserSelectionStatus.NO_CANDIDATE


@pytest.mark.parametrize("basis_field", ["pressure_basis", "airflow_basis"])
def test_interpolation_rejects_incompatible_endpoint_bases(basis_field):
    from diffuser_selection.service import _operating_point_at_flow

    low = {
        "model_id": "BASIS", "family": "supply", "airflow_cfm": 300,
        "total_pressure_inwg": 0.1, "pressure_basis": "total_pressure",
        "airflow_basis": "per_diffuser",
    }
    high = {**low, "airflow_cfm": 500, "total_pressure_inwg": 0.2}
    high[basis_field] = "incompatible_basis"
    assert _operating_point_at_flow((low, high), 400) is None


def test_pressure_diagnostic_blocks_only_the_requested_pressure_basis():
    from diffuser_selection.service import evaluate_operating_point_eligibility

    record = {
        "airflow_cfm": 300, "total_pressure_inwg": 0.12,
        "static_pressure_inwg": 0.07, "static_pressure_basis_verified": True,
        "family_engine_approved": True,
        "engineering_diagnostics": ({
            "parameter_name": "Pt", "anomaly_classification": "PRINTING_ISSUE",
        },),
    }
    total_request = DiffuserSelectionRequest(
        "R1", "AHU", 300, 500, pressure_basis="total", max_pressure_drop_inwg=0.5,
    )
    static_request = DiffuserSelectionRequest(
        "R1", "AHU", 300, 500, pressure_basis="static", max_pressure_drop_inwg=0.5,
    )
    total = evaluate_operating_point_eligibility(record, total_request)
    static = evaluate_operating_point_eligibility(record, static_request)
    assert total.diagnostic_decisions[0]["decision"] == "block"
    assert static.diagnostic_decisions[0]["decision"] == "warn"
    assert static.required_fields == ("airflow_cfm", "static_pressure_inwg")


def test_missing_catalog_nc_does_not_pass_an_explicit_nc_limit():
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="incomplete", manufacturer="Vendor", version="1",
        records=({"model_id": "X", "family": "supply", "airflow_cfm": 500,
                  "total_pressure_inwg": 0.1, "throw_max_ft": 20},),
    ),))
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=500,
        equipment_airflow_cfm=500, catalog_id="incomplete", max_nc=35,
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any("NC" in reason for reason in result.rejection_reasons)


def test_requested_airflow_outside_catalog_curve_is_rejected_without_extrapolation():
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="bounded", manufacturer="Vendor", version="1",
        records=(
            {"model_id": "X", "family": "supply", "neck_size": "10 in",
             "airflow_cfm": 300, "total_pressure_inwg": 0.10,
             "throw_max_ft": 12, "nc_numeric": 25},
            {"model_id": "X", "family": "supply", "neck_size": "10 in",
             "airflow_cfm": 500, "total_pressure_inwg": 0.20,
             "throw_max_ft": 20, "nc_numeric": 30},
        ),
    ),))
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=250,
        equipment_airflow_cfm=500, catalog_id="bounded", family="supply",
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any("extrapolation is not allowed" in reason
               for reason in result.rejection_reasons)


def test_confirmed_equipment_contract_is_the_source_of_equipment_airflow():
    request = request_from_equipment(
        room_id="G02",
        equipment={"selected_equipment_id": "EQ-2", "rated_airflow_cfm": 995},
        room_airflow_cfm=396,
    )

    assert request.equipment_id == "EQ-2"
    assert request.room_airflow_cfm == pytest.approx(396)
    assert request.equipment_airflow_cfm == pytest.approx(995)


def test_interpolation_requires_both_endpoint_points_to_be_verified():
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="mixed_quality", manufacturer="Vendor", version="1",
        records=(
            {"model_id": "X", "family": "supply", "neck_size": "10 in",
             "airflow_cfm": 300, "total_pressure_inwg": 0.1,
             "verification_status": "verified"},
            {"model_id": "X", "family": "supply", "neck_size": "10 in",
             "airflow_cfm": 500, "total_pressure_inwg": 0.2,
             "verification_status": "transcribed_needs_vendor_confirmation"},
        ),
    ),))
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=400,
        equipment_airflow_cfm=500, catalog_id="mixed_quality", family="supply",
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert result.rejection_reasons


@pytest.mark.parametrize("overrides, required, expected", [
    ({"catalog_ak_raw_ft2": 0.13, "calculator_ak_ft2": 1.13}, {}, "AK conflicts"),
    ({"nc_numeric": None}, {"max_nc": 35}, "numeric NC"),
    ({"nc_numeric": 25, "nc_basis_verified": False}, {"max_nc": 35}, "NC basis"),
    ({"throw_max_ft": None}, {"required_throw_ft": 10}, "throw is missing"),
    ({"throw_max_ft": 12, "throw_basis_verified": False},
     {"required_throw_ft": 10}, "throw definition"),
    ({"family": "3SCD", "directional_flow_cfm_each": None}, {}, "directional airflow"),
])
def test_quality_gate_rejects_unresolved_operating_point_data(overrides, required, expected):
    record = {
        "model_id": "X", "family": "supply", "neck_size": "10 in",
        "airflow_cfm": 400, "total_pressure_inwg": 0.1,
        "throw_max_ft": 12, "nc_numeric": 25, "verification_status": "verified",
                "automatic_selection_approved": True,
                "family_engine_approved": True,
        "nc_basis_verified": True, "throw_basis_verified": True,
    }
    record.update(overrides)
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="quality", manufacturer="Vendor", version="1", records=(record,),
    ),))
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=400,
        equipment_airflow_cfm=500, catalog_id="quality", **required,
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any(expected in reason for reason in result.rejection_reasons)

@pytest.mark.parametrize("approval_fields, expected", [
    ({"automatic_selection_approved": True, "family_engine_approved": False},
     "family_engine_approved"),
    ({"automatic_selection_approved": True},
     "family_engine_approved"),
    ({}, "family_engine_approved"),
])
def test_automatic_selection_requires_explicit_catalog_and_family_approval(
    approval_fields, expected,
):
    record = {
        "model_id": "APPROVAL-GATE", "family": "supply", "neck_size": "10 in",
        "airflow_cfm": 400, "total_pressure_inwg": 0.1,
        "throw_max_ft": 12, "nc_numeric": 25,
        "verification_status": "verified",
        "nc_basis_verified": True, "throw_basis_verified": True,
    }
    # Approval flags are deliberately absent unless each parameterized case
    # explicitly supplies them; absence must fail closed just like False.
    record.update(approval_fields)
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="approval", manufacturer="Vendor", version="1", records=(record,),
    ),))
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=400,
        equipment_airflow_cfm=500, catalog_id="approval",
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any(expected in reason for reason in result.rejection_reasons)


def test_interpolated_nc_uses_worse_verified_bracket_endpoint_for_limit():
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="acoustic-bracket", manufacturer="Vendor", version="1",
        records=(
            {"model_id": "X", "family": "supply", "neck_size": "10 in",
             "airflow_cfm": 400, "total_pressure_inwg": 0.10,
             "throw_max_ft": 12, "nc_numeric": 24,
             "verification_status": "verified",
                "automatic_selection_approved": True,
                "family_engine_approved": True, "nc_basis_verified": True},
            {"model_id": "X", "family": "supply", "neck_size": "10 in",
             "airflow_cfm": 500, "total_pressure_inwg": 0.20,
             "throw_max_ft": 20, "nc_numeric": 25,
             "verification_status": "verified",
                "automatic_selection_approved": True,
                "family_engine_approved": True, "nc_basis_verified": True},
        ),
    ),))
    service = DiffuserSelectionService(registry)
    request = DiffuserSelectionRequest(
        room_id="ROOM-1", equipment_id="AHU-1", room_airflow_cfm=450,
        equipment_airflow_cfm=600, catalog_id="acoustic-bracket",
        family="supply", max_nc=24.9,
    )

    rejected = service.select(request)
    assert rejected.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any("NC limit" in reason for reason in rejected.rejection_reasons)

    accepted = service.select(DiffuserSelectionRequest(
        **{**request.__dict__, "max_nc": 25.0},
    ))
    assert accepted.status is DiffuserSelectionStatus.SELECTED
    assert accepted.nc_numeric == pytest.approx(25.0)


def test_explicit_empty_project_room_registry_fails_closed():
    from integration.project_room_service import ProjectRoomService

    registry = ProjectRoomService()
    request = DiffuserSelectionRequest(
        room_id="UNREGISTERED",
        equipment_id="AHU-1",
        room_airflow_cfm=400.0,
        equipment_airflow_cfm=995.0,
        family="CCD-supply",
    )

    with pytest.raises(KeyError, match="Unknown canonical room ID"):
        DiffuserSelectionService().select(request, room_registry=registry)


@pytest.mark.parametrize("overrides, expected", [
    ({"tolerance_cfm": float("nan")}, "airflow tolerance"),
    ({"max_nc": float("inf")}, "maximum NC"),
    ({"max_pressure_drop_inwg": -0.1}, "maximum pressure drop"),
    ({"required_throw_ft": float("nan")}, "required throw"),
    ({"quantity": True}, "quantity bounds"),
    ({"quantity": 1.5}, "quantity bounds"),
    ({"max_quantity": 0}, "quantity bounds"),
    ({"diffuser_type": "supply/return"}, "diffuser_type"),
    ({"metadata": None}, "metadata"),
])
def test_invalid_request_fields_are_rejected_without_raising(overrides, expected):
    request = DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=400,
        equipment_airflow_cfm=995, **overrides,
    )
    result = DiffuserSelectionService().select(request)

    assert result.status is DiffuserSelectionStatus.INVALID_REQUEST
    assert any(expected in reason for reason in result.rejection_reasons)


def test_default_registry_exposes_owner_authorized_2026_source():
    from diffuser_selection.service import default_diffuser_registry

    registry = default_diffuser_registry()
    catalog = registry.get("al_andalosia_air_outlets_2026")

    assert len(catalog.records) == 630
    assert catalog.enabled is True
    assert catalog.source_file.endswith("operating_points.json")
    assert all(
        point["verification_status"] != "verified"
        for point in catalog.records
    )
    assert all(point["throw_max_ft"] is None for point in catalog.records)
    assert any(point["throw_label"] for point in catalog.records)
    assert any(point["source_pdf_page"] for point in catalog.records)
    assert sum(point["source_data_user_reviewed"] for point in catalog.records) == 540
    assert all(
        not point["source_data_user_reviewed"]
        for point in catalog.records if point["family"] in {"round_ccd_supply"}
    )

    # Exact revision authorization releases the catalog for automatic
    # selection while preserving the source row's pending review metadata.
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=50,
        equipment_airflow_cfm=995,
        catalog_id="al_andalosia_air_outlets_2026",
        family="square_scd1_scd2_supply",
    ))
    assert result.status is DiffuserSelectionStatus.SELECTED
    eligibility = result.candidate["eligibility"]
    assert eligibility["authorization_context"]["authorized"] is True
    assert eligibility["manufacturer_verification_status"] == (
        "visually_transcribed_pending_supplier_confirmation"
    )
    assert eligibility["record_selection_approval"] is False


def test_2026_catalog_conversion_keeps_nc_and_throw_source_labels_raw():
    from diffuser_selection.service import _al_andalosia_2026_selection_records

    records = _al_andalosia_2026_selection_records()
    assert len(records) == 630
    nc_label = next(point for point in records if point["nc_label"] == "<15")
    assert nc_label["nc_numeric"] is None
    assert nc_label["throw_max_ft"] is None
    assert nc_label["throw_label"]
    assert nc_label["source_pdf"]
    assert nc_label["source_table_id"]
    assert nc_label["source_row_id"]





def test_round_ccd_records_are_linked_and_retain_engineering_gates():
    from diffuser_selection.service import _al_andalosia_2026_selection_records, default_diffuser_registry
    records = _al_andalosia_2026_selection_records()
    round_points = [p for p in records if p["family"] == "round_ccd_supply"]
    assert len(round_points) == 90
    sample = next(p for p in round_points if p["neck_size"] == "12 in" and p["neck_velocity_fpm"] == 300)
    assert sample["airflow_cfm"] == 225
    assert sample["airflow_basis"] == "printed_per_diffuser_total; neck_velocity_reference=An"
    assert sample["source_pdf_sha256"] == "fba78a08567c50472b0061d389567e2bc50b069d681f46f65663f31bb2e5aaf4"
    assert sample["an_ft2"] == 0.785
    assert sample["ak_ft2"] == 0.38
    assert sample["velocity_pressure_inwg"] == 0.007
    assert sample["total_pressure_inwg"] == 0.026
    assert sample["throw_max_ft"] is None
    assert sample["nc_numeric"] is None
    assert sample["automatic_selection_approved"] is False
    registry = default_diffuser_registry()
    catalog = registry.get("al_andalosia_air_outlets_2026")
    assert len(catalog.records) == 630
    assert catalog.enabled is True
    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=225,
        equipment_airflow_cfm=995, catalog_id="al_andalosia_air_outlets_2026",
        family="round_ccd_supply",
    ))
    assert result.status is DiffuserSelectionStatus.SELECTED
    assert result.candidate["eligibility"]["manufacturer_source_approval"] == "project_owner_approved_source"
    assert result.candidate["verification_status"] != "verified"
    assert result.nc_numeric is None
    assert result.throw_max_ft is None
    constrained = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=225,
        equipment_airflow_cfm=995, catalog_id="al_andalosia_air_outlets_2026",
        family="round_ccd_supply", max_nc=0,
    ))
    assert constrained.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any("NC" in reason for reason in constrained.rejection_reasons)


def test_published_nc_upper_bound_is_conservative_and_never_an_exact_rating():
    from dataclasses import replace
    from diffuser_selection.service import default_diffuser_registry

    catalog = default_diffuser_registry().get("al_andalosia_air_outlets_2026")
    point = next(p for p in catalog.records if p["family"] == "round_ccd_supply"
                 and p["nc_upper_bound"] == 20 and not p["engineering_diagnostics"])
    service = DiffuserSelectionService(DiffuserCatalogRegistry((
        replace(catalog, records=(point,)),
    )))
    request = DiffuserSelectionRequest(
        "R1", "AHU", point["airflow_cfm"], 5000, catalog_id=catalog.catalog_id,
        max_nc=20, allow_additional_diffusers=False,
    )
    accepted = service.select(request)
    assert accepted.selected
    assert accepted.nc_numeric is None
    assert accepted.candidate["nc_upper_bound"] == 20
    assert not service.select(replace(request, max_nc=19)).selected
    assert not any(p["nc_basis_verified"] for p in catalog.records
                   if p["family"] == "square_scd3")


def test_nc_interpolation_requires_compatible_source_bases():
    common = {
        "model_id": "NC-TEST", "family": "supply", "neck_size": "10 in",
        "total_pressure_inwg": 0.1, "pressure_basis": "total",
        "family_engine_approved": True, "automatic_selection_approved": True,
        "verification_status": "verified", "nc_basis_verified": True,
    }
    low = {**common, "airflow_cfm": 300, "nc_upper_bound": 20,
           "nc_source_basis": "10dB_room_attenuation"}
    high = {**common, "airflow_cfm": 500, "nc_numeric": 25,
            "nc_source_basis": "manufacturer_catalog_NC_label"}
    service = DiffuserSelectionService(DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="nc-test", manufacturer="Test", version="1", records=(low, high),
    ),)))
    request = DiffuserSelectionRequest(
        "R1", "AHU", 400, 1000, catalog_id="nc-test", max_nc=30,
        allow_additional_diffusers=False,
    )
    assert not service.select(request).selected
    compatible = {**high, "nc_source_basis": low["nc_source_basis"]}
    service = DiffuserSelectionService(DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="nc-test", manufacturer="Test", version="1", records=(low, compatible),
    ),)))
    result = service.select(request)
    assert result.selected
    assert result.nc_numeric is None
    assert result.candidate["nc_upper_bound"] == 25


@pytest.mark.parametrize("endpoint, approval_fields, expected", [
    ("high", {"automatic_selection_approved": True, "family_engine_approved": False},
     "family_engine_approved"),
    ("high", {"automatic_selection_approved": True},
     "family_engine_approved"),
    ("low", {"automatic_selection_approved": True, "family_engine_approved": False},
     "family_engine_approved"),
])
def test_interpolation_requires_explicit_approval_of_both_curve_endpoints(
    endpoint, approval_fields, expected,
):
    low = {
        "model_id": "BRACKET-APPROVAL", "family": "supply", "neck_size": "10 in",
        "airflow_cfm": 300, "total_pressure_inwg": 0.10,
        "throw_max_ft": 12, "nc_numeric": 24,
        "verification_status": "verified",
        "automatic_selection_approved": True, "family_engine_approved": True,
        "nc_basis_verified": True, "throw_basis_verified": True,
    }
    high = {
        **low, "airflow_cfm": 500, "total_pressure_inwg": 0.20,
        "throw_max_ft": 20, "nc_numeric": 25,
    }
    target = low if endpoint == "low" else high
    # high starts as a copy of low. Remove omitted approval fields so this
    # case tests absence instead of inheriting the lower endpoint's approval.
    for field in ("automatic_selection_approved", "family_engine_approved"):
        if field not in approval_fields:
            target.pop(field, None)
    target.update(approval_fields)
    registry = DiffuserCatalogRegistry((DiffuserCatalog(
        catalog_id="bracket-approval", manufacturer="Vendor", version="1",
        records=(low, high),
    ),))

    result = DiffuserSelectionService(registry).select(DiffuserSelectionRequest(
        room_id="G01", equipment_id="AHU-1", room_airflow_cfm=400,
        equipment_airflow_cfm=500, catalog_id="bracket-approval", family="supply",
    ))

    assert result.status is DiffuserSelectionStatus.NO_CANDIDATE
    assert any(expected in reason for reason in result.rejection_reasons)
