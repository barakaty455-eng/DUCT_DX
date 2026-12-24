"""ADPI evaluation from measured occupied-zone air data.

This module deliberately does not infer ADPI from diffuser count, throw, ideal
jet cones, or momentum screening. It accepts measured point data only.
Reference equation supplied for this project: ASHRAE HVAC Applications,
Chapter 57 (Room Air Distribution), Effective Draft Temperature relation.
The edition/page must be confirmed against the controlled handbook copy before
this result is represented as a formally cited compliance calculation.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import math
from typing import Iterable


@dataclass(frozen=True)
class OccupiedZoneMeasurement:
    sample_id: str
    x_m: float
    y_m: float
    z_m: float
    air_temperature_c: float
    air_velocity_m_s: float
    control_temperature_c: float
    occupied_zone: bool = True


@dataclass(frozen=True)
class ADPIPointResult:
    sample_id: str
    effective_draft_temperature_c: float
    air_velocity_m_s: float
    comfortable: bool
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class ADPIResult:
    status: str
    adpi_percent: float | None
    comfortable_points: int
    valid_occupied_zone_points: int
    points: tuple[ADPIPointResult, ...]
    method: str
    reference: str
    threshold_percent: float
    warnings: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "status": self.status,
            "adpi_percent": self.adpi_percent,
            "comfortable_points": self.comfortable_points,
            "valid_occupied_zone_points": self.valid_occupied_zone_points,
            "points": [asdict(point) for point in self.points],
            "method": self.method,
            "reference": self.reference,
            "threshold_percent": self.threshold_percent,
            "warnings": list(self.warnings),
        }


def _finite(name: str, value: object) -> float:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number")
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def calculate_adpi(
    measurements: Iterable[OccupiedZoneMeasurement],
    *,
    threshold_percent: float = 80.0,
) -> ADPIResult:
    """Calculate ADPI from measured occupied-zone points only.

    ted = (tx - tc) - 7.73 * (Vx - 0.15)
    Comfortable point: -1.5 < ted < 1.0 degC AND Vx < 0.35 m/s.
    ADPI = comfortable occupied-zone points / valid occupied-zone points * 100.
    Boundary comparisons are strict, matching the stated criteria.
    """
    threshold = _finite("threshold_percent", threshold_percent)
    if not 0.0 < threshold <= 100.0:
        raise ValueError("threshold_percent must be greater than 0 and at most 100")

    rows = tuple(measurements)
    if not rows:
        raise ValueError("at least one occupied-zone measurement is required")

    results: list[ADPIPointResult] = []
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, OccupiedZoneMeasurement):
            raise TypeError("measurements must contain OccupiedZoneMeasurement values")
        sample_id = str(row.sample_id or f"P{index}").strip()
        if not sample_id or sample_id in seen:
            raise ValueError("measurement sample_id values must be non-empty and unique")
        seen.add(sample_id)
        x = _finite(f"{sample_id}.x_m", row.x_m)
        y = _finite(f"{sample_id}.y_m", row.y_m)
        z = _finite(f"{sample_id}.z_m", row.z_m)
        tx = _finite(f"{sample_id}.air_temperature_c", row.air_temperature_c)
        velocity = _finite(f"{sample_id}.air_velocity_m_s", row.air_velocity_m_s)
        tc = _finite(f"{sample_id}.control_temperature_c", row.control_temperature_c)
        if min(x, y, z) < 0.0:
            raise ValueError(f"{sample_id}: occupied-zone coordinates cannot be negative")
        if velocity < 0.0:
            raise ValueError(f"{sample_id}: air velocity cannot be negative")
        if not isinstance(row.occupied_zone, bool):
            raise ValueError(f"{sample_id}: occupied_zone must be boolean")
        if not row.occupied_zone:
            continue

        ted = (tx - tc) - 7.73 * (velocity - 0.15)
        reasons = []
        if not -1.5 < ted < 1.0:
            reasons.append("effective_draft_temperature_outside_limits")
        if not velocity < 0.35:
            reasons.append("air_velocity_at_or_above_limit")
        results.append(ADPIPointResult(
            sample_id=sample_id,
            effective_draft_temperature_c=ted,
            air_velocity_m_s=velocity,
            comfortable=not reasons,
            reasons=tuple(reasons),
        ))

    if not results:
        raise ValueError("no occupied-zone measurements were supplied")

    comfortable = sum(point.comfortable for point in results)
    percentage = 100.0 * comfortable / len(results)
    return ADPIResult(
        status="meets_threshold" if percentage >= threshold else "below_threshold",
        adpi_percent=percentage,
        comfortable_points=comfortable,
        valid_occupied_zone_points=len(results),
        points=tuple(results),
        method="measured_occupied_zone_effective_draft_temperature",
        reference="ASHRAE HVAC Applications, Chapter 57, Room Air Distribution; edition/page verification required",
        threshold_percent=threshold,
        warnings=(
            "ADPI is calculated only from the supplied measured occupied-zone points.",
            "This result is not a CFD prediction and does not establish unsampled locations.",
            "Confirm sensor calibration, measurement protocol, occupied-zone grid, and the controlled handbook edition before engineering approval.",
        ),
    )
