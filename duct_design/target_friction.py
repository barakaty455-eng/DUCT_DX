"""Target straight-duct friction search over the existing rectangular evaluator."""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from .engine import (
    _candidate_dimensions,
    DuctDesignCalculationError,
    DuctDesignOptions,
    DuctSegmentInput,
    DuctSizingResult,
    evaluate_rectangular_duct,
    validate_design_inputs,
)


@dataclass(frozen=True)
class TargetFrictionSearchRequest:
    """Inputs for selecting a rectangular size near a target straight friction rate."""

    segment: DuctSegmentInput
    options: DuctDesignOptions
    target_friction_inwg_100ft: float


@dataclass(frozen=True)
class TargetFrictionSearchResult:
    """Auditable target-friction selection and the full existing sizing result."""

    sizing_result: DuctSizingResult
    target_friction_inwg_100ft: float
    friction_deviation_inwg_100ft: float

    @property
    def actual_friction_inwg_100ft(self) -> float:
        return self.sizing_result.friction_rate_inwg_100ft

    @property
    def tag(self) -> str:
        return self.sizing_result.tag

    @property
    def airflow_cfm(self) -> float:
        return self.sizing_result.airflow_cfm

    @property
    def width_in(self) -> float:
        return self.sizing_result.width_in

    @property
    def height_in(self) -> float:
        return self.sizing_result.height_in

    @property
    def velocity_fpm(self) -> float:
        return self.sizing_result.velocity_fpm

    @property
    def equivalent_diameter_in(self) -> float:
        return self.sizing_result.equivalent_diameter_in

    @property
    def reynolds_number(self) -> float:
        return self.sizing_result.reynolds_number

    @property
    def darcy_friction_factor(self) -> float:
        return self.sizing_result.darcy_friction_factor

    @property
    def straight_friction_loss_inwg(self) -> float:
        return self.sizing_result.straight_friction_loss_inwg

    @property
    def fitting_loss_inwg(self) -> float:
        return self.sizing_result.fitting_loss_inwg

    @property
    def total_modeled_loss_inwg(self) -> float:
        return self.sizing_result.total_modeled_loss_inwg

    @property
    def warnings(self) -> tuple[str, ...]:
        return self.sizing_result.warnings


def search_target_friction(request: TargetFrictionSearchRequest) -> TargetFrictionSearchResult:
    """Select the valid rectangular candidate closest to the requested friction rate.

    The target is an optimization objective, not a maximum-friction constraint.
    ``DuctDesignOptions.max_friction_inwg_100ft`` is validated as part of the
    shared options model but is intentionally not applied by this search.
    Maximum velocity, dimensions, size increments, and aspect ratio remain
    hard constraints. Ties are deterministic: target deviation, area, distance
    from square, width, then height.
    """
    if (
        not math.isfinite(request.target_friction_inwg_100ft)
        or request.target_friction_inwg_100ft <= 0
    ):
        raise DuctDesignCalculationError(
            "Target friction rate must be finite and positive."
        )

    segment = validate_design_inputs((request.segment,), request.options)[0]
    sizing_segment = replace(segment, fitting_k=0.0, fitting_catalog=None) if segment.fitting_catalog else segment
    candidates: list[TargetFrictionSearchResult] = []
    for width, height in _candidate_dimensions(request.options):
        if segment.fitting_catalog is not None:
            from .catalog_fitting import matches_catalog_section
            if not matches_catalog_section(segment.fitting_catalog, width_in=width, height_in=height):
                continue
        sizing_result = evaluate_rectangular_duct(
            sizing_segment, width, height, request.options
        )
        if sizing_result.velocity_fpm > request.options.max_velocity_fpm:
            continue
        deviation = abs(
            sizing_result.friction_rate_inwg_100ft
            - request.target_friction_inwg_100ft
        )
        candidates.append(
            TargetFrictionSearchResult(
                sizing_result=sizing_result,
                target_friction_inwg_100ft=request.target_friction_inwg_100ft,
                friction_deviation_inwg_100ft=deviation,
            )
        )

    if not candidates:
        if segment.fitting_catalog is not None:
            raise DuctDesignCalculationError(
                "Catalog reference section is outside the permitted sizing grid or design limits."
            )
        raise DuctDesignCalculationError(
            f"No rectangular duct size within {request.options.min_width_in:g}–"
            f"{request.options.max_width_in:g} in width and "
            f"{request.options.min_height_in:g}–{request.options.max_height_in:g} in height "
            "satisfies the maximum velocity and aspect-ratio constraints."
        )

    selected = min(
        candidates,
        key=lambda item: (
            item.friction_deviation_inwg_100ft,
            item.sizing_result.area_sq_in,
            abs(math.log(item.width_in / item.height_in)),
            item.width_in,
            item.height_in,
        ),
    )
    if segment.fitting_catalog is not None:
        from .catalog_fitting import apply_catalog_fitting
        from .engine import air_properties, duct_airflow_conversion
        density, _ = air_properties(request.options.air_temperature_c, request.options.absolute_pressure_kpa)
        selected = replace(selected, sizing_result=apply_catalog_fitting(
            selected.sizing_result, segment.fitting_catalog, density, duct_airflow_conversion()
        ))
    return selected
