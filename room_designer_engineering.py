"""Engineering-safe throw resolution and apply gates for Room Designer.

Manufacturer throw labels in the Al-Andalosia source are not yet confirmed as
T50/T100. The Room Designer therefore uses the ASHRAE Fundamentals 2025
Chapter 20 Zone 3 correlation as a separate preliminary estimate unless a
supplier-verified T50 is explicitly present on the selected specification.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ThrowDecision:
    throw_m: float | None
    status: str
    metadata: dict[str, Any]
    warnings: tuple[str, ...] = ()


def _positive(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number > 0 else None


def resolve_room_designer_throw(spec: object, *, mounting_height_m: float) -> ThrowDecision:
    """Resolve the 50 fpm placement distance without relabelling vendor data.

    A manufacturer T50 is used only when both its throw basis and operating
    point are explicitly verified. Otherwise a generic ASHRAE Zone 3 estimate
    is returned for preliminary placement. Unsupported families fail closed.
    """
    height = _positive(mounting_height_m)
    if height is None:
        return ThrowDecision(None, "invalid_mounting_height", {}, (
            "A finite positive ceiling/mounting height is required.",))

    if (
        getattr(spec, "throw_basis_verified", False) is True
        and getattr(spec, "throw_data_complete", False) is True
        and str(getattr(spec, "verification_status", "")).strip().casefold() == "verified"
    ):
        throw_ft = _positive(getattr(spec, "throw_t50_ft", None))
        if throw_ft is not None:
            return ThrowDecision(
                throw_ft * 0.3048,
                "manufacturer_verified_t50",
                {
                    "method": "manufacturer_catalog_T50",
                    "target_velocity_fpm": 50.0,
                    "verification_status": "verified",
                    "source_model": str(getattr(spec, "model", "")),
                    "area_basis": "manufacturer_test_basis",
                    "zone4_50fpm_reduction_applied": False,
                },
            )

    kind = str(getattr(spec, "kind", "")).strip().casefold()
    family = {
        "round": "ccd-supply",
        "square": "4scd",
        "square3": "3scd",
    }.get(kind)
    airflow = _positive(getattr(spec, "cfm_per_unit", None))
    size = str(getattr(spec, "size_label", "") or "").strip()
    if family is None or airflow is None or not size:
        return ThrowDecision(None, "insufficient_selection_data", {}, (
            "The selected diffuser does not provide a supported family, neck size, and positive airflow.",))

    from air_distribution.selection import evaluate_selected_diffuser_screening

    screening = evaluate_selected_diffuser_screening(
        {
            "model_id": str(getattr(spec, "model", "unknown")),
            "family": family,
            "neck_size": size,
            "throw_direction": (
                "radial-horizontal" if family == "ccd-supply"
                else "four-way-horizontal" if family == "4scd"
                else "three-way-horizontal"
            ),
            "verification_status": str(
                getattr(spec, "verification_status", "transcribed_needs_vendor_confirmation")
            ),
        },
        airflow_per_diffuser_cfm=airflow,
        quantity=int(getattr(spec, "qty", 1) or 1),
        mounting_height_m=height,
        target_velocities_fpm=(50.0, 100.0, 150.0),
    )
    if screening.get("status") != "screened":
        return ThrowDecision(
            None,
            str(screening.get("status") or "ashrae_screening_unavailable"),
            screening,
            tuple(screening.get("warnings", ())) + (
                "Automatic placement is blocked because no defensible 50 fpm throw is available.",
            ),
        )

    throw_m = _positive(
        screening.get("throw_zone3_m_by_terminal_velocity_fpm", {}).get("50.0")
    )
    if throw_m is None:
        return ThrowDecision(None, "invalid_ashrae_throw_result", screening, (
            "ASHRAE screening did not return a finite positive 50 fpm throw.",))

    screening = {
        **screening,
        "method": "ASHRAE_Fundamentals_2025_Ch20_Zone3_Eq4_Eq5",
        "equation": "X = Kc3 * Qo / (Vx * sqrt(Ao))",
        "equation_units": {
            "Qo": "m3/s",
            "Vx": "m/s",
            "Ao": "m2",
            "X": "m",
        },
        "target_velocity_fpm": 50.0,
        "throw_m": throw_m,
        "throw_ft": throw_m / 0.3048,
        "verification_status": "generic_standard_reference_not_product_verified",
        "zone4_50fpm_reduction_applied": False,
        "approval_status": "PRELIMINARY",
    }
    return ThrowDecision(
        throw_m,
        "preliminary_ashrae_zone3",
        screening,
        tuple(screening.get("warnings", ())) + (
            "This generic Zone 3 estimate is for preliminary placement only; it is not a manufacturer-certified throw or ADPI result.",
            "The conditional 30% Zone 4 reduction was not applied because Zone 4 applicability has not been established.",
        ),
    )


def room_layout_apply_blockers(
    *,
    geometry_valid: bool,
    layout_stale: bool,
    validation_errors: list[str] | tuple[str, ...],
    active_spec: object | None,
    active_option_key: str | None,
    active_operating_point_signature: str | None,
    active_throw_m: float | None,
    supply_count: int,
    placements: list[object] | tuple[object, ...],
    return_warnings: list[str] | tuple[str, ...],
) -> tuple[str, ...]:
    """Return hard blockers for saving a Room Designer layout as a draft."""
    placements = tuple(placements)
    blockers: list[str] = []
    if not geometry_valid:
        blockers.append("Room geometry is invalid.")
    if active_spec is None:
        blockers.append("No diffuser candidate is selected.")
    if _positive(active_throw_m) is None:
        blockers.append("No valid manufacturer or ASHRAE 50 fpm throw is available.")
    if isinstance(supply_count, bool) or supply_count < 1:
        blockers.append("At least one supply diffuser must be placed.")
    supply_placements = [item for item in placements if hasattr(item, "throw_basis")]
    if len(supply_placements) != supply_count:
        blockers.append("The placed supply diffuser count does not match the saved layout count.")
    if supply_count > 0 and (
        not isinstance(active_option_key, str) or not active_option_key.strip()
    ):
        blockers.append("No stable selected diffuser identity is available.")
    if supply_count > 0 and (
        not isinstance(active_operating_point_signature, str)
        or not active_operating_point_signature.strip()
    ):
        blockers.append("No current diffuser operating-point signature is available.")
    if any(
        getattr(item, "diffuser_option_key", None) != active_option_key
        for item in supply_placements
    ):
        blockers.append("Placed supply diffusers do not match the currently selected diffuser candidate.")
    if any(
        getattr(item, "diffuser_operating_point_signature", None)
        != active_operating_point_signature
        for item in supply_placements
    ):
        blockers.append("Placed supply diffusers do not match the current airflow/throw operating point.")
    if layout_stale:
        blockers.append("The current diffuser layout is stale.")
    blockers.extend(str(item) for item in validation_errors if str(item).strip())
    if any(bool(getattr(item, "stale", False)) for item in placements):
        blockers.append("One or more diffuser placements are stale.")
    if any(
        hasattr(item, "throw_basis")
        and (
            not isinstance(getattr(item, "throw_basis", None), str)
            or getattr(item, "throw_basis").strip().casefold()
            in {"", "legacy_unverified", "unknown", "none"}
        )
        for item in placements
    ):
        blockers.append("One or more supply diffusers have no traceable throw basis.")
    blockers.extend(str(item) for item in return_warnings if str(item).strip())
    return tuple(dict.fromkeys(blockers))


__all__ = [
    "ThrowDecision",
    "resolve_room_designer_throw",
    "room_layout_apply_blockers",
    "P4RoomDesignerDiffuserSpec",
    "p4_room_designer_spec",
]


@dataclass(frozen=True)
class P4RoomDesignerDiffuserSpec:
    """Minimal, explicit adapter from a selected P4 room result to Room Designer."""

    kind: str
    size_label: str
    cfm_per_unit: float
    qty: int
    model: str
    selection_key: str
    verification_status: str = "transcribed_needs_vendor_confirmation"
    throw_basis_verified: bool = False
    throw_data_complete: bool = False
    throw_t50_ft: float | None = None


def p4_room_designer_spec(room_result: dict[str, Any]) -> P4RoomDesignerDiffuserSpec | None:
    """Adapt only a current, selected P4 result; never infer a legacy candidate."""
    if not isinstance(room_result, dict):
        return None
    raw = room_result.get("diffuser_result")
    if not isinstance(raw, dict) or str(raw.get("status") or "") != "selected":
        return None
    if str(room_result.get("dependency_status") or "").upper() != "CURRENT":
        return None
    family = str(raw.get("family") or "")
    kind = {
        "CCD-supply": "round",
        "4SCD": "square",
        "3SCD": "square3",
    }.get(family)
    model = str(raw.get("model_id") or "").strip()
    size = str(raw.get("neck_size") or "").strip()
    airflow = _positive(raw.get("airflow_per_diffuser_cfm"))
    quantity = raw.get("quantity")
    if (
        kind is None or not model or not size or airflow is None
        or isinstance(quantity, bool) or not isinstance(quantity, int)
        or quantity < 1
    ):
        return None
    # The P4 result must retain the exact source catalog identity. "unknown"
    # placeholders would make unrelated selections look like the same source.
    catalog_id = str(raw.get("catalog_id") or "").strip()
    catalog_version = str(raw.get("catalog_version") or "").strip()
    fingerprint_value = str(
        room_result.get("result_fingerprint")
        or raw.get("result_fingerprint")
        or ""
    ).strip()
    if not catalog_id or not catalog_version or not fingerprint_value:
        return None
    selection_key = (
        f"P4|{catalog_id}|{catalog_version}|{model}|{size}|{quantity}|"
        f"{fingerprint_value}"
    )
    candidate = raw.get("candidate")
    candidate = candidate if isinstance(candidate, dict) else {}
    verification = str(
        candidate.get("verification_status")
        or "transcribed_needs_vendor_confirmation"
    )
    return P4RoomDesignerDiffuserSpec(
        kind=kind,
        size_label=size,
        cfm_per_unit=airflow,
        qty=quantity,
        model=model,
        selection_key=selection_key,
        verification_status=verification,
    )
