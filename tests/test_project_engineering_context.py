"""Persistence-to-export projection tests for the existing canonical P4 records."""
from __future__ import annotations

from dataclasses import replace
from types import SimpleNamespace

from duct_design.engine import DuctDesignOptions
from duct_design.fitting.models import (
    CoefficientSource,
    CoefficientValidity,
    FittingCoefficient,
    FittingGeometry,
    FittingInput,
    FittingType,
    ReferenceVelocity,
)
from duct_design.orchestrator import FanBoundaryInput, to_primitive
from integration.project_engineering_context import ProjectEngineeringContext


def _p4_state(*, fittings=(), dependency_status="CURRENT"):
    options = DuctDesignOptions()
    fan_boundary = FanBoundaryInput()
    return {
        "networks": {
            "SUP-1": {
                "system_id": "SYS-1",
                "network": {"network_id": "SUP-1", "network_type": "SUPPLY"},
                "result_snapshot": {
                    "dependency_status": dependency_status,
                    "input_fingerprint": "input-v1",
                    "result_fingerprint": "result-v1",
                    "provenance": {
                        "calculation_inputs": {
                            "options": to_primitive(options),
                            "fittings": to_primitive(tuple(fittings)),
                            "fan_boundary": to_primitive(fan_boundary),
                        },
                    },
                },
            },
        },
    }


def _fitting() -> FittingInput:
    coefficient = FittingCoefficient(
        coefficient_id="ASHRAE-CR3-1-Co",
        fitting_type=FittingType.ELBOW_90_RECTANGULAR,
        k=0.5,
        reference_velocity=ReferenceVelocity.INLET,
        source=CoefficientSource.CATALOG_REFERENCE,
        source_reference=(
            "ASHRAE Duct Fitting Database v4.0.0, CR3-1, output Co"
        ),
        validity=CoefficientValidity.PROVISIONAL,
        source_version="4.0.0",
        source_database_sha256=(
            "b27461a5757f9a8ef72dbf6c69ccb6399fa7e7bddb6fdd810d77080c9ad3879d"
        ),
        evaluation_unit_system="IP",
        evaluation_inputs=(
            ("H", 8.0), ("Q", 1000.0), ("RR", 1.5),
            ("Theta", 90.0), ("W", 12.0),
        ),
        evaluation_outputs=(("Co", 0.5),),
    )
    return FittingInput(
        fitting_id="SUP-1:N1:ELBOW",
        segment_id="S1",
        fitting_type=FittingType.ELBOW_90_RECTANGULAR,
        airflow_cfm=1000.0,
        air_density_kg_m3=1.2,
        coefficient=coefficient,
        geometry=FittingGeometry(
            inlet_width_in=12.0, inlet_height_in=8.0,
            outlet_width_in=12.0, outlet_height_in=8.0,
            angle_deg=90.0, radius_in=18.0, turning_vane_count=0,
        ),
    )


def test_context_restores_typed_p4_fitting_geometry_and_provenance():
    fitting = _fitting()
    state = _p4_state(fittings=(fitting,))

    context = ProjectEngineeringContext.from_p4_state(
        state, project_key="PROJECT-1",
    )

    network = context.network("SUP-1")
    assert network is not None
    assert network.calculation_inputs_current
    assert network.input_fingerprint == "input-v1"
    assert network.result_fingerprint == "result-v1"
    assert network.fittings == (fitting,)
    assert network.fittings[0].geometry.radius_in == 18.0
    assert network.fittings[0].geometry.inlet_width_in == 12.0
    assert network.fittings[0].coefficient.source_reference.endswith("CR3-1, output Co")
    assert network.fan_boundary == FanBoundaryInput()
    assert len(context.p4_state_fingerprint) == 64


def test_context_fingerprint_changes_when_canonical_p4_input_changes():
    first = ProjectEngineeringContext.from_p4_state(_p4_state())
    changed = _p4_state()
    changed["networks"]["SUP-1"]["result_snapshot"]["provenance"][
        "calculation_inputs"
    ]["options"]["max_velocity_fpm"] += 1.0

    second = ProjectEngineeringContext.from_p4_state(changed)

    assert first.p4_state_fingerprint != second.p4_state_fingerprint


def test_context_keeps_stale_saved_fitting_records_non_current():
    context = ProjectEngineeringContext.from_p4_state(
        _p4_state(fittings=(_fitting(),), dependency_status="STALE")
    )

    network = context.network("SUP-1")
    assert network is not None
    assert not network.calculation_inputs_current
    assert network.fittings[0].geometry.radius_in == 18.0


def test_context_does_not_invent_missing_saved_calculation_inputs():
    state = _p4_state()
    del state["networks"]["SUP-1"]["result_snapshot"]["provenance"][
        "calculation_inputs"
    ]

    context = ProjectEngineeringContext.from_p4_state(state)

    network = context.network("SUP-1")
    assert network is not None
    assert not network.calculation_inputs_current
    assert network.options is None
    assert network.fan_boundary is None
    assert network.fittings == ()
    assert "no defaults were substituted" in network.diagnostics[0]


def test_context_rejects_duplicate_saved_fitting_ids():
    fitting = _fitting()
    duplicate_identity = replace(fitting, segment_id="S2")

    context = ProjectEngineeringContext.from_p4_state(
        _p4_state(fittings=(fitting, duplicate_identity))
    )

    network = context.network("SUP-1")
    assert network is not None
    assert not network.calculation_inputs_current
    assert any("identities are not unique" in item for item in network.diagnostics)


def test_context_rejects_export_snapshot_from_a_different_p4_revision():
    context = ProjectEngineeringContext.from_p4_state(_p4_state())
    changed_snapshot = SimpleNamespace(
        network_id="SUP-1",
        system_id="SYS-1",
        network_type="SUPPLY",
        dependency_status="CURRENT",
        input_fingerprint="newer-input",
        result_fingerprint="result-v1",
    )

    diagnostics = context.validate_network_snapshots((changed_snapshot,))

    assert diagnostics == (
        "Export network 'SUP-1' input fingerprint does not match saved P4.",
    )
