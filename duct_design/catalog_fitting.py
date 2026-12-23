"""Resolve a catalog fitting against the physical section used for sizing.

A selection explicitly identifies the section represented by the duct segment.
Only single-flow fittings with supported geometry are resolved here. Branch
flows and ambiguous source definitions require the separate typed workflow.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from .catalog import DuctCatalogRepository
from .fitting.models import (
    CoefficientSource, CoefficientValidity, FittingCoefficient, FittingGeometry,
    FittingLossResult, FittingType,
)

# SQLite connections are opened and closed on this worker, including when
# selection is initiated by the Qt page. The caller waits for the read.
_CATALOG_READS = ThreadPoolExecutor(max_workers=1, thread_name_prefix="duct-catalog")


def catalog_records(repository):
    return _CATALOG_READS.submit(repository.list_fitting_coefficients).result()


def _catalog_record(repository, fitting_id):
    def read():
        coefficient = repository.get_fitting_coefficient(fitting_id)
        record = next((r for r in repository.list_fitting_coefficients()
                       if r["fitting_id"] == fitting_id), None)
        return coefficient, record
    return _CATALOG_READS.submit(read).result()


@dataclass(frozen=True)
class CatalogFittingSelection:
    fitting_id: str
    reference_section: str
    geometry: FittingGeometry


@dataclass(frozen=True)
class CatalogFittingTrace:
    coefficient: FittingCoefficient
    loss: FittingLossResult
    source_sheet: str
    source_row: int
    source_sha256: str


def catalog_selection_from_mapping(value):
    """Read the optional selection in older or current project JSON."""
    if value is None or isinstance(value, CatalogFittingSelection):
        return value
    if not isinstance(value, Mapping) or not isinstance(value.get("geometry"), Mapping):
        raise ValueError("Catalog fitting selection requires an identity and geometry.")
    try:
        return CatalogFittingSelection(
            fitting_id=value["fitting_id"],
            reference_section=value["reference_section"],
            geometry=FittingGeometry(**value["geometry"]),
        )
    except (KeyError, TypeError) as exc:
        raise ValueError(f"Invalid catalog fitting selection: {exc}") from exc


def validate_fitting_source(manual_k, selection) -> float:
    """Return the aggregate manual K, or zero for an explicit catalog selection."""
    from .engine import DuctDesignCalculationError, _finite_positive

    if selection is not None:
        if not isinstance(selection, CatalogFittingSelection):
            raise DuctDesignCalculationError("Invalid catalog fitting selection.")
        if manual_k is not None:
            raise DuctDesignCalculationError(
                "Choose either manual fitting K or a catalog fitting; set manual K to null for a catalog selection."
            )
        return 0.0
    if manual_k is None:
        raise DuctDesignCalculationError("A manual K or catalog fitting must be specified.")
    _finite_positive("fitting K", manual_k, allow_zero=True)
    return manual_k


def matches_catalog_section(selection, *, width_in=None, height_in=None, diameter_in=None):
    """Keep sizing candidates aligned with the explicitly represented section."""
    from .engine import DuctDesignCalculationError

    if selection.reference_section not in ("INLET", "OUTLET") or not isinstance(selection.geometry, FittingGeometry):
        raise DuctDesignCalculationError("Catalog fitting requires an explicit inlet or outlet section and geometry.")
    side = selection.reference_section.lower()
    geometry = selection.geometry
    pairs = (
        (getattr(geometry, f"{side}_diameter_in"), diameter_in),
    ) if diameter_in is not None else (
        (getattr(geometry, f"{side}_width_in"), width_in),
        (getattr(geometry, f"{side}_height_in"), height_in),
    )
    return all(
        isinstance(actual, (int, float)) and not isinstance(actual, bool)
        and math.isfinite(actual) and expected is not None
        and math.isclose(actual, expected, rel_tol=1e-6)
        for actual, expected in pairs
    )


def resolve_catalog_fitting(selection, *, segment_id, airflow_cfm, density, conversion, width_in=None,
                            height_in=None, diameter_in=None, repository=None):
    """Evaluate one catalog record using the existing fitting-loss engine.

    A segment carries the full flow through both sections of a single-flow
    fitting. The selected reference section must match the calculated duct.
    Provisional source data remain provisional in the returned trace.
    """
    from .engine import DuctDesignCalculationError
    from .fitting.engine import FittingCalculationError, _validate_geometry, calculate_fitting_loss
    from .fitting.models import FittingInput

    def fail(message):
        raise DuctDesignCalculationError(f"Catalog fitting: {message}")

    if not isinstance(selection.fitting_id, str) or not selection.fitting_id.strip():
        fail("a fitting ID is required.")
    if not isinstance(selection.geometry, FittingGeometry):
        fail("explicit fitting geometry is required.")
    try:
        _validate_geometry(selection.geometry)
    except (FittingCalculationError, TypeError, ValueError) as exc:
        fail(str(exc))
    repo = repository or DuctCatalogRepository()
    coefficient, record = _catalog_record(repo, selection.fitting_id)
    if coefficient is None:
        fail(f"{selection.fitting_id!r} is missing or has an unsupported K, type, or reference velocity.")
    if (coefficient.validity is not CoefficientValidity.PROVISIONAL
            or coefficient.source is not CoefficientSource.CATALOG_REFERENCE):
        fail("unexpected catalog coefficient validity or source.")
    if record is None:
        fail("source record cannot be resolved.")
    if selection.reference_section not in ("INLET", "OUTLET"):
        fail("reference section must be INLET or OUTLET.")
    if coefficient.reference_velocity.value != selection.reference_section:
        fail("the segment reference section does not match the coefficient's declared velocity basis.")

    # The segment model cannot supply separate branch flows or source-defined
    # user velocities. Do not approximate them with the segment's velocity.
    angles = {
        FittingType.ELBOW_ROUND: (90, "round"),
        FittingType.ELBOW_45_ROUND: (45, "round"),
        FittingType.ELBOW_90_RECTANGULAR: (90, "rect"),
        FittingType.ELBOW_45_RECTANGULAR: (45, "rect"),
    }
    geometry = selection.geometry
    fitting_type = coefficient.fitting_type
    # These source notes describe corrections or recommendations, not extra
    # geometry limits. Unknown notes require review before use.
    allowed_notes = {
        "-", "AMCA / ASHRAE reference", "AMCA / ASHRAE",
        "Die stamped / AMCA-ASHRAE (corrected from 0.45)",
        "Preferred minimum; AMCA-ASHRAE (corrected from 0.22)",
        "AMCA-ASHRAE (corrected from 0.15)",
    }
    if record["notes"] not in allowed_notes:
        fail("source notes require a separate engineering applicability review.")
    if fitting_type in angles:
        angle, shape = angles[fitting_type]
        if shape == "round" and any(
            getattr(geometry, f"{side}_{dimension}_in") is not None
            for side in ("inlet", "outlet") for dimension in ("width", "height")
        ):
            fail("round fitting geometry cannot also specify rectangular dimensions.")
        if shape == "rect" and any(
            getattr(geometry, f"{side}_diameter_in") is not None for side in ("inlet", "outlet")
        ):
            fail("rectangular fitting geometry cannot also specify round diameters.")
        if geometry.angle_deg != angle:
            fail(f"the source requires a {angle}-degree elbow.")
        subtype = record["subtype"]
        match = re.fullmatch(r"R/([DW])=([0-9]+(?:\.[0-9]+)?)", subtype or "")
        if match:
            basis, ratio = match.groups()
            dimension = diameter_in if basis == "D" else width_in
            if not dimension or not geometry.radius_in or not math.isclose(
                geometry.radius_in / dimension, float(ratio), rel_tol=1e-6
            ):
                fail(f"geometry must satisfy source subtype {subtype}.")
        elif subtype != "-":
            fail(f"unsupported source subtype {subtype!r}.")
        if shape == "round" and diameter_in is None:
            fail("round elbow requires a round segment.")
        if shape == "rect" and (width_in is None or height_in is None):
            fail("rectangular elbow requires a rectangular segment.")
        # Geometry on both sides must describe the same section for an elbow.
        for side in ("inlet", "outlet"):
            dimensions = (
                (getattr(geometry, f"{side}_diameter_in"), diameter_in)
                if shape == "round" else
                (getattr(geometry, f"{side}_width_in"), width_in)
            )
            if dimensions[0] is None or not math.isclose(
                dimensions[0], dimensions[1], rel_tol=1e-6
            ):
                fail(f"{side} geometry does not match the sized segment.")
            if shape == "rect":
                height = getattr(geometry, f"{side}_height_in")
                if height is None or not math.isclose(height, height_in, rel_tol=1e-6):
                    fail(f"{side} height does not match the sized segment.")
    elif fitting_type is FittingType.TRANSITION_CONVERGING and selection.fitting_id == "ER4-1":
        if geometry.angle_deg != 15:
            fail("ER4-1 requires the source's 15-degree contraction.")
        if diameter_in is not None and any(
            getattr(geometry, f"{side}_{dimension}_in") is not None
            for side in ("inlet", "outlet") for dimension in ("width", "height")
        ):
            fail("round transition geometry cannot also specify rectangular dimensions.")
        if diameter_in is None and any(
            getattr(geometry, f"{side}_diameter_in") is not None for side in ("inlet", "outlet")
        ):
            fail("rectangular transition geometry cannot also specify round diameters.")
        if geometry.flow_direction not in (None, "CONVERGING"):
            fail("transition flow direction must be converging.")
        for side in ("inlet", "outlet"):
            if diameter_in is not None:
                if getattr(geometry, f"{side}_diameter_in") is None:
                    fail("both round transition diameters are required.")
            elif (getattr(geometry, f"{side}_width_in") is None
                  or getattr(geometry, f"{side}_height_in") is None):
                fail("both rectangular transition sections are required.")
        side = selection.reference_section.lower()
        if diameter_in is not None:
            actual = getattr(geometry, f"{side}_diameter_in")
            matches = math.isclose(actual, diameter_in, rel_tol=1e-6)
            contracting = geometry.inlet_diameter_in > geometry.outlet_diameter_in
        else:
            matches = all(math.isclose(getattr(geometry, f"{side}_{name}_in"), value, rel_tol=1e-6)
                          for name, value in (("width", width_in), ("height", height_in)))
            contracting = (geometry.inlet_width_in * geometry.inlet_height_in >
                           geometry.outlet_width_in * geometry.outlet_height_in)
        if not matches or not contracting:
            fail("transition geometry must contract and match the reference section.")
    else:
        fail(f"{fitting_type.value} requires geometry or flow information unsupported by segment sizing.")

    try:
        loss = calculate_fitting_loss(FittingInput(
            fitting_id=f"{segment_id}:{selection.fitting_id}", segment_id=segment_id,
            fitting_type=fitting_type, airflow_cfm=airflow_cfm,
            air_density_kg_m3=density, coefficient=coefficient, geometry=geometry,
            airflow_conversion_m3_s_per_cfm=conversion,
        ))
    except (FittingCalculationError, TypeError, ValueError, OverflowError) as exc:
        raise DuctDesignCalculationError(f"Catalog fitting: {exc}") from exc
    return CatalogFittingTrace(coefficient, loss, record["source_sheet"],
                               record["source_row"], record["source_sha256"])


def apply_catalog_fitting(result, selection, density, conversion):
    """Add exactly one traced catalog loss to a zero-manual-K sizing result."""
    from dataclasses import replace

    trace = resolve_catalog_fitting(
        selection, segment_id=result.tag, airflow_cfm=result.airflow_cfm, density=density,
        conversion=conversion,
        width_in=getattr(result, "width_in", None),
        height_in=getattr(result, "height_in", None),
        diameter_in=getattr(result, "diameter_in", None),
    )
    loss = trace.loss.pressure_loss_inwg
    return replace(
        result, fitting_loss_inwg=loss,
        total_modeled_loss_inwg=result.straight_friction_loss_inwg + loss,
        catalog_fitting=trace,
        warnings=(*result.warnings, "Catalog fitting coefficient is PROVISIONAL; engineering review required."),
    )
