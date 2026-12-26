# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Detailing Module — IS 456:2000 / SP 34:1987 Reinforcement Detailing

This module provides pure functions for calculating detailing parameters
required for shop drawings and fabrication.

References:
- IS 456:2000, Cl 26.2 (Development/Anchorage)
- IS 456:2000, Cl 26.3 (Spacing)
- IS 456:2000, Cl 26.5 (Stirrups)
- IS 13920:2016, Cl 6.2.6 (Splice locations for seismic)
- SP 34:1987 (Handbook on Detailing)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

from structural_lib.codes.is13920.beam import check_face_steel, link_tail_mm
from structural_lib.core.error_messages import positive_value_required
from structural_lib.core.errors import (
    ComplianceError,
    ConfigurationError,
    MaterialError,
)
from structural_lib.core.validation import (
    require_nonblank_string,
    require_nonnegative_real,
    require_positive_real,
    require_strict_bool,
)

from .._validation import require_finite_real
from ..common.bond import (
    COMPRESSION_BOND_FACTOR,
    MAX_LAP_DIAMETER_MM,
    PLAIN_BOND_NMM2,
    bond_length_mm,
    straight_lap_mm,
    tension_bend_credit_mm,
    tension_bond_nmm2,
)
from ..common.reinforcement import _minimum_is456_bar_clearance_mm
from ..traceability import clause

__all__ = [
    # Classes
    "BarArrangement",
    "SideFaceArrangement",
    "StirrupArrangement",
    "TorsionDetailingResult",
    "BeamDetailingResult",
    "HookDimensions",
    "TensionBarAnchorageResultV1",
    "AnchorageCheckResult",
    # Functions
    "get_bond_stress",
    "calculate_development_length",
    "calculate_development_length_unrounded",
    "calculate_lap_length",
    "get_min_bend_radius",
    "calculate_standard_hook",
    "calculate_anchorage_length",
    "evaluate_tension_bar_anchorage_v1",
    "calculate_stirrup_anchorage",
    "check_anchorage_at_simple_support",
    "calculate_bar_spacing",
    "check_min_spacing",
    "check_side_face_reinforcement",
    "select_bar_arrangement",
    "get_stirrup_legs",
    "format_bar_callout",
    "format_stirrup_callout",
    "create_beam_detailing",
    # Constants
    "BOND_STRESS_DEFORMED",
    "STANDARD_BAR_DIAMETERS",
]

# =============================================================================
# Constants
# =============================================================================

# Design bond stress (τbd), IS 456 Cl 26.2.1.1 (60% increase for deformed bars).
BOND_STRESS_DEFORMED = {
    grade: tension_bond_nmm2(PLAIN_BOND_NMM2[min(grade, 40)], deformed=True)
    for grade in (*PLAIN_BOND_NMM2, 45, 50)
}

# Standard bar diameters (mm)
STANDARD_BAR_DIAMETERS = [8, 10, 12, 16, 20, 25, 32]

# Standard stirrup diameters (mm)
STANDARD_STIRRUP_DIAMETERS = [6, 8, 10, 12]


# =============================================================================
# Data Classes
# =============================================================================


@dataclass
class BarArrangement:
    """Represents a reinforcement bar arrangement."""

    count: int
    diameter: float  # mm
    area_provided: float  # mm²
    spacing: float  # mm (center-to-center)
    layers: int

    def callout(self) -> str:
        """Return standard callout notation (e.g., '3-16φ')."""
        return f"{self.count}-{int(self.diameter)}φ"


@dataclass
class StirrupArrangement:
    """Represents a stirrup arrangement for a zone."""

    diameter: float  # mm
    legs: int
    spacing: float  # mm
    zone_length: float  # mm

    def callout(self) -> str:
        """Return standard callout notation (e.g., '2L-8φ@150')."""
        return f"{self.legs}L-{int(self.diameter)}φ@{int(self.spacing)}"


@dataclass
class SideFaceArrangement:
    """Additional full-span longitudinal bars placed on both side faces."""

    count_each_face: int
    diameter: float  # mm
    area_required_each_face: float  # mm²
    area_provided_each_face: float  # mm²
    spacing: float  # mm (center-to-center between adjacent longitudinal bars)
    max_spacing: float  # mm

    def callout(self) -> str:
        """Return the bar callout for one face."""

        return f"{self.count_each_face}-{int(self.diameter)}φ/face"


@dataclass
class TorsionDetailingResult:
    """IS 456 longitudinal distribution and closed-stirrup evidence."""

    primary_area_required: float  # mm², equivalent moment Me1 face
    opposite_area_required: float  # mm², equivalent moment Me2 face
    primary_tension_face: Literal["TOP", "BOTTOM"]
    side_face_bars: SideFaceArrangement | None
    corner_bars_enclosed: bool
    full_span_corner_bars: bool
    closed_stirrups: bool
    max_stirrup_spacing: float  # mm
    clause_refs: tuple[str, ...]


@dataclass
class BeamDetailingResult:
    """Complete detailing result for a beam section."""

    beam_id: str
    story: str
    b: float  # mm
    D: float  # mm
    span: float  # mm
    cover: float  # mm

    # Reinforcement
    top_bars: list[BarArrangement]  # [start, mid, end]
    bottom_bars: list[BarArrangement]  # [start, mid, end]
    stirrups: list[StirrupArrangement]  # [start, mid, end]

    # Detailing parameters
    ld_tension: float  # Development length for tension bars (mm)
    ld_compression: float  # Compression development length, rounded up to whole mm
    lap_length: float  # Lap splice length (mm)

    # Validity
    is_valid: bool
    remarks: str
    torsion: TorsionDetailingResult | None = None
    # Filled by the design service only. Standalone drafting carries no strength verdict.
    design_accepted: bool | None = field(default=None, kw_only=True, repr=False)
    verified_layout_sha256: str | None = field(default=None, kw_only=True, repr=False)
    # All requested rows follow the same physical schedule into quantity consumers.
    case_checks: tuple[dict[str, object], ...] = field(default=(), kw_only=True)

    def to_3d_json(self, is_seismic: bool = False) -> dict:
        """
        Serialize this detailing result into 3D visualization JSON.

        .. deprecated::
            Use ``beam_to_3d_geometry(result, is_seismic).to_dict()``
            from ``structural_lib.visualization.geometry_3d`` instead.
            This convenience method will be removed in v1.0.0.

        Args:
            is_seismic: True to use 135° stirrup hooks.

        Returns:
            Dict matching the BeamGeometry3D schema.
        """
        import warnings

        warnings.warn(
            "BeamDetailingResult.to_3d_json() is deprecated. "
            "Use beam_to_3d_geometry(result, is_seismic).to_dict() "
            "from structural_lib.visualization.geometry_3d instead. "
            "Will be removed in v1.0.0.",
            DeprecationWarning,
            stacklevel=2,
        )
        from structural_lib.visualization.geometry_3d import beam_to_3d_geometry

        return beam_to_3d_geometry(self, is_seismic=is_seismic).to_dict()


# =============================================================================
# Development Length (IS 456 Cl 26.2.1)
# =============================================================================


@clause("26.2.1.1")
def get_bond_stress(fck: float, bar_type: str = "deformed") -> float:
    """
    Get design bond stress τbd.

    Args:
        fck: Characteristic compressive strength of concrete (N/mm²)
        bar_type: "plain" or "deformed"

    Returns:
        τbd in N/mm²

    Notes:
        - Uses the nearest lower grade from IS 456 Cl 26.2.1.1.
        - M40 and above use the same bond stress; no extrapolation is made.
        - The first grade is M20. Deformed bars use 1.6 times the plain value.
    """
    fck = require_finite_real("fck", fck)
    if fck <= 0:
        raise MaterialError(
            positive_value_required("concrete strength fck", fck, unit="N/mm²"),
            details={"fck": fck, "minimum_exclusive": 0},
            clause_ref="Cl. 6.2",
        )
    if bar_type not in {"plain", "deformed"}:
        raise ValueError("bar_type must be either 'plain' or 'deformed'")

    if fck < 20:
        raise MaterialError(
            "IS 456 design bond stress requires at least M20 concrete.",
            details={"fck": fck, "minimum": 20},
            clause_ref="Cl. 26.2.1.1",
        )
    grade = max(g for g in PLAIN_BOND_NMM2 if g <= fck)
    return tension_bond_nmm2(PLAIN_BOND_NMM2[grade], deformed=bar_type == "deformed")


@clause("26.2.1")
def calculate_development_length_unrounded(
    bar_dia: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
    *,
    in_compression: bool = False,
) -> float:
    """Calculate the exact development length used for compliance decisions.

    Ld = (φ × σs) / (4 × τbd)

    Args:
        bar_dia: Bar diameter φ (mm)
        fck: Concrete strength (N/mm²)
        fy: Steel yield strength (N/mm²)
        bar_type: "plain" or "deformed"
        stress_ratio: σs/fy ratio (default 0.87 for limit state)
        in_compression: Apply the compression bond-stress factor when true

    Returns:
        Unrounded development length Ld (mm)

    Raises:
        MaterialError: If inputs are invalid (bar_dia, fck, fy <= 0)
        ComplianceError: If bond stress calculation fails

    Reference:
        IS 456:2000, Clause 26.2.1
    """
    bar_dia = require_finite_real("bar_dia", bar_dia)
    fck = require_finite_real("fck", fck)
    fy = require_finite_real("fy", fy)
    stress_ratio = require_finite_real("stress_ratio", stress_ratio)

    if bar_dia <= 0:
        raise MaterialError(
            positive_value_required("bar diameter", bar_dia, unit="mm"),
            details={"bar_dia": bar_dia, "minimum_exclusive": 0},
            clause_ref="Cl. 26.2.1",
        )
    if fck <= 0:
        raise MaterialError(
            positive_value_required("concrete strength fck", fck, unit="N/mm²"),
            details={"fck": fck, "minimum_exclusive": 0},
            clause_ref="Cl. 6.2",
        )
    if fy <= 0:
        raise MaterialError(
            positive_value_required("steel yield strength fy", fy, unit="N/mm²"),
            details={"fy": fy, "minimum_exclusive": 0},
            clause_ref="Cl. 6.2",
        )
    if stress_ratio <= 0:
        raise MaterialError(
            positive_value_required("stress ratio", stress_ratio, unit=""),
            details={"stress_ratio": stress_ratio, "minimum_exclusive": 0},
            clause_ref="Cl. 26.2.1",
        )

    if not isinstance(in_compression, bool):
        raise ValueError("in_compression must be a boolean.")
    sigma_s = stress_ratio * fy
    tau_bd = get_bond_stress(fck, bar_type)

    if tau_bd <= 0:
        raise ComplianceError(
            f"Invalid bond stress tau_bd = {tau_bd:.2f} N/mm² for fck={fck} N/mm², bar_type='{bar_type}'. "
            "Bond stress must be positive per IS 456 Cl. 26.2.1.1. Check input parameters. [Cl. 26.2.1.1]",
            details={"tau_bd": tau_bd, "fck": fck, "bar_type": bar_type},
            clause_ref="Cl. 26.2.1.1",
        )

    if in_compression:
        tau_bd *= COMPRESSION_BOND_FACTOR
    return bond_length_mm(bar_dia, sigma_s, tau_bd)


@clause("26.2.1")
def calculate_development_length(
    bar_dia: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
) -> float:
    """Return the tension development length rounded to the nearest mm.

    Compliance code must use :func:`calculate_development_length_unrounded`
    so rounding cannot turn a short anchorage into a passing one.
    """
    ld = calculate_development_length_unrounded(
        bar_dia=bar_dia,
        fck=fck,
        fy=fy,
        bar_type=bar_type,
        stress_ratio=stress_ratio,
    )

    return round(ld, 0)


@clause("26.2.5")
def calculate_lap_length(
    bar_dia: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    splice_percent: float = 50.0,
    is_seismic: bool = False,
    in_tension: bool = True,
) -> float:
    """
    Estimate a straight lap from IS 456 Cl 26.2.5.1 minima.

    Tension assumes flexure with adequate cover and spacing. The legacy
    1.5 and 1.3 estimating allowances do not qualify a seismic splice or
    replace checks of stagger, location, congestion and confinement.

    Args:
        bar_dia: Bar diameter (mm)
        fck: Concrete strength (N/mm²)
        fy: Steel yield strength (N/mm²)
        bar_type: "plain" or "deformed"
        splice_percent: Percentage of bars spliced at section
        is_seismic: If True, include the seismic estimating allowance
        in_tension: If True, tension splice; else compression splice

    Returns:
        Lap length (mm), rounded up after applying the bar-diameter minimum.

    Raises:
        ValueError: If bar_dia, fck, or fy are invalid.
    """
    ld = calculate_development_length_unrounded(
        bar_dia, fck, fy, bar_type, in_compression=not in_tension
    )

    if bar_dia > MAX_LAP_DIAMETER_MM:
        raise ValueError(
            "IS 456 Cl. 26.2.5.1(a), Amendment 3 limits lap splices to 32 mm."
        )
    minimum = straight_lap_mm(bar_dia, ld, compression=not in_tension)
    if in_tension:
        percent = 150 if is_seismic else 130 if splice_percent > 50 else 100
        minimum = max(minimum, percent * ld / 100)
    return float(math.ceil(minimum))


# =============================================================================
# Anchorage and Hooks (IS 456 Cl 26.2.2 / 26.2.3.3 / SP 34)
# =============================================================================


@dataclass(kw_only=True)
class BeamDetailingWithStirrupStations(BeamDetailingResult):
    """A detailing result with explicit stirrup centreline stations by zone."""

    stirrup_stations_by_zone_mm: tuple[tuple[float, ...], ...]


@dataclass
class HookDimensions:
    """Dimensions for a standard hook per IS 456 Cl 26.2.2.

    Attributes:
        hook_type: Type of hook ("90", "135", "180")
        bar_dia: Bar diameter in mm
        internal_radius: Internal radius of bend in mm
        extension: Straight extension after bend in mm
        equivalent_length: Equivalent development length contribution in mm
        total_length: Total bar length consumed by hook in mm
    """

    hook_type: str
    bar_dia: float
    internal_radius: float
    extension: float
    equivalent_length: float
    total_length: float


@dataclass(frozen=True)
class TensionBarAnchorageResultV1:
    """Exact straight-plus-bend/hook anchorage evidence for a tension bar."""

    arrangement: Literal[
        "straight", "bend_45", "bend_90", "bend_135", "bend_180", "u_hook_180"
    ]
    required_development_length_mm: float
    available_straight_length_mm: float
    anchorage_value_mm: float
    total_available_development_length_mm: float
    shortfall_mm: float
    utilization_ratio: float
    is_adequate: bool
    clause_refs: tuple[str, ...]


@clause("26.2.2.1")
def get_min_bend_radius(bar_dia: float, bar_type: str = "deformed") -> float:
    """
    Return the estimating convention for internal bend radius in mm.

    A real bend requires its reviewed fabrication radius and a fit check.
    """
    if bar_dia <= 0:
        raise MaterialError(
            positive_value_required("bar diameter", bar_dia, unit="mm"),
            details={"bar_dia": bar_dia, "minimum_exclusive": 0},
            clause_ref="Cl. 26.2.2.1",
        )

    if bar_type not in ("plain", "deformed"):
        raise ValueError("bar_type must be either 'plain' or 'deformed'")
    if bar_type == "plain":
        return 2 * bar_dia

    # Deformed bars
    if bar_dia <= 25:
        return 2 * bar_dia
    else:
        return 3 * bar_dia


@clause("26.2.2")
def calculate_standard_hook(
    bar_dia: float,
    hook_type: str = "180",
    bar_type: str = "deformed",
) -> HookDimensions:
    """
    Calculate standard hook dimensions per IS 456 Cl 26.2.2.

    Standard hooks provide anchorage at bar ends where straight
    development length is insufficient.

    Args:
        bar_dia: Bar diameter (mm)
        hook_type: "90", "135", or "180"
        bar_type: "deformed" or "plain"

    Returns:
        HookDimensions with all hook geometry

    Raises:
        ValueError: If hook_type is invalid
        MaterialError: If bar_dia is invalid

    Reference:
        IS 456:2000, Clause 26.2.2
        SP 34:1987, Section 3.2 (Hook details)

    Notes:
        The geometry fields retain the existing detailing convention. The
        equivalent anchorage value follows IS 456 Cl. 26.2.2.1: 4φ for each
        45-degree bend, capped at 16φ; the 180-degree U-hook value is 16φ.
    """
    if bar_dia <= 0:
        raise MaterialError(
            positive_value_required("bar diameter", bar_dia, unit="mm"),
            details={"bar_dia": bar_dia, "minimum_exclusive": 0},
            clause_ref="Cl. 26.2.2",
        )

    valid_hook_types = ("90", "135", "180")
    if hook_type not in valid_hook_types:
        raise ValueError(
            f"Invalid hook_type '{hook_type}'. Must be one of {valid_hook_types}."
        )

    # Internal bend radius
    r = get_min_bend_radius(bar_dia, bar_type)

    # Extension after bend (straight portion)
    if hook_type == "180":
        extension = max(4 * bar_dia, 65)  # Min 4φ or 65mm
    elif hook_type == "135":
        # Generic hook geometry. Seismic links use link_tail_mm.
        extension = 6 * bar_dia
    else:  # 90°
        extension = 12 * bar_dia  # Min 12φ

    # IS 456 Cl. 26.2.2.1 anchorage value: 4φ per 45 degrees, max 16φ.
    equivalent_length = tension_bend_credit_mm(bar_dia, int(hook_type))

    # Total length of bar consumed by hook
    # Arc length + extension
    angle_rad = math.radians(int(hook_type))
    arc_length = angle_rad * (r + bar_dia / 2)
    total_length = arc_length + extension

    return HookDimensions(
        hook_type=hook_type,
        bar_dia=bar_dia,
        internal_radius=round(r, 0),
        extension=round(extension, 0),
        equivalent_length=equivalent_length,
        total_length=round(total_length, 0),
    )


@clause("26.2.1", "26.2.2.1")
def evaluate_tension_bar_anchorage_v1(
    *,
    bar_dia: float,
    fck: float,
    fy: float,
    available_straight_length_mm: float,
    arrangement: Literal[
        "straight", "bend_45", "bend_90", "bend_135", "bend_180", "u_hook_180"
    ],
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
) -> TensionBarAnchorageResultV1:
    """Evaluate exact development length with a normalized bend/hook value.

    Geometry and fit are deliberately outside this shared primitive. Callers
    must establish that the bend or U-hook physically fits its member and its
    approved fabrication basis before accepting the anchorage outcome.
    """
    available_straight_length_mm = require_finite_real(
        "available_straight_length_mm", available_straight_length_mm
    )
    if available_straight_length_mm < 0:
        raise ConfigurationError("available_straight_length_mm must be non-negative")

    required_mm = calculate_development_length_unrounded(
        bar_dia=bar_dia,
        fck=fck,
        fy=fy,
        bar_type=bar_type,
        stress_ratio=stress_ratio,
    )
    bend_angles = {
        "straight": 0,
        "bend_45": 45,
        "bend_90": 90,
        "bend_135": 135,
        "bend_180": 180,
        "u_hook_180": 180,
    }
    if arrangement not in bend_angles:
        raise ValueError(
            f"Unsupported tension-bar anchorage arrangement: {arrangement}"
        )
    anchorage_value_mm = tension_bend_credit_mm(bar_dia, bend_angles[arrangement])
    total_available_mm = available_straight_length_mm + anchorage_value_mm
    shortfall_mm = max(0.0, required_mm - total_available_mm)
    utilization_ratio = (
        required_mm / total_available_mm if total_available_mm > 0 else math.inf
    )
    return TensionBarAnchorageResultV1(
        arrangement=arrangement,
        required_development_length_mm=required_mm,
        available_straight_length_mm=available_straight_length_mm,
        anchorage_value_mm=anchorage_value_mm,
        total_available_development_length_mm=total_available_mm,
        shortfall_mm=shortfall_mm,
        utilization_ratio=utilization_ratio,
        is_adequate=total_available_mm >= required_mm,
        clause_refs=("26.2.1", "26.2.2.1"),
    )


@clause("26.2.1", "26.2.2.1")
def calculate_anchorage_length(
    bar_dia: float,
    fck: float,
    fy: float,
    available_length: float,
    bar_type: str = "deformed",
    use_hook: bool = True,
    hook_type: str = "180",
    stress_ratio: float = 0.87,
) -> dict:
    """
    Calculate anchorage arrangement combining straight + hook.

    When straight development length isn't available, this function
    determines if a hook can make up the difference.

    Args:
        bar_dia: Bar diameter (mm)
        fck: Concrete strength (N/mm²)
        fy: Steel yield strength (N/mm²)
        available_length: Available straight length (mm)
        bar_type: "deformed" or "plain"
        use_hook: If True, calculate hook to supplement
        hook_type: "90", "135", or "180"
        stress_ratio: σs/fy ratio (default 0.87)

    Returns:
        dict with:
            - required_ld: Required development length (mm)
            - available_straight: Provided straight length (mm)
            - shortfall: Gap between required and available (mm)
            - hook: HookDimensions if hook used, else None
            - total_provided: Total anchorage provided (mm)
            - is_adequate: True if total_provided >= required_ld
            - utilization: total_provided / required_ld ratio

    Reference:
        IS 456:2000, Clauses 26.2.1 and 26.2.2.1
    """
    straight = evaluate_tension_bar_anchorage_v1(
        bar_dia=bar_dia,
        fck=fck,
        fy=fy,
        available_straight_length_mm=available_length,
        arrangement="straight",
        bar_type=bar_type,
        stress_ratio=stress_ratio,
    )
    shortfall = max(0.0, straight.required_development_length_mm - available_length)

    if use_hook and not straight.is_adequate:
        hook = calculate_standard_hook(bar_dia, hook_type, bar_type)
        arrangement: Literal["bend_90", "bend_135", "u_hook_180"]
        if hook_type == "90":
            arrangement = "bend_90"
        elif hook_type == "135":
            arrangement = "bend_135"
        else:
            arrangement = "u_hook_180"
        evaluated = evaluate_tension_bar_anchorage_v1(
            bar_dia=bar_dia,
            fck=fck,
            fy=fy,
            available_straight_length_mm=available_length,
            arrangement=arrangement,
            bar_type=bar_type,
            stress_ratio=stress_ratio,
        )
    else:
        hook = None
        evaluated = straight
    utilization = (
        evaluated.total_available_development_length_mm
        / evaluated.required_development_length_mm
    )

    return {
        "required_ld": round(evaluated.required_development_length_mm, 0),
        "available_straight": round(available_length, 0),
        "shortfall": round(shortfall, 0),
        "hook": hook,
        "total_provided": round(evaluated.total_available_development_length_mm, 0),
        "is_adequate": evaluated.is_adequate,
        "utilization": round(utilization, 3),
    }


@clause("26.2.2.4(b)")
def calculate_stirrup_anchorage(
    stirrup_dia: float,
    is_seismic: bool = False,
) -> dict:
    """
    Calculate stirrup anchorage hook requirements per IS 456.

    Stirrups require hooks at ends to be properly anchored.

    Args:
        stirrup_dia: Stirrup bar diameter (mm)
        is_seismic: If True, use IS 13920 135° hook requirement

    Returns:
        dict with:
            - hook_type: "135" for seismic, "90" for regular
            - internal_radius: Bend radius (mm)
            - extension: Straight extension after bend (mm)
            - remarks: Code requirement notes

    Reference:
        IS 456:2000, Clause 26.2.2.4(b) (stirrup bends)
        IS 13920:2016, Clause 6.3.1 with Amendment 1 (seismic stirrups)
    """
    if stirrup_dia <= 0:
        raise MaterialError(
            positive_value_required("stirrup diameter", stirrup_dia, unit="mm"),
            details={"stirrup_dia": stirrup_dia, "minimum_exclusive": 0},
            clause_ref="Cl. 26.2.2.4(b)",
        )

    # Stirrups always use 2φ internal radius
    internal_radius = 2 * stirrup_dia

    if is_seismic:
        hook_type = "135"
        extension = link_tail_mm(stirrup_dia)
        remarks = "IS 13920 Cl 6.3.1 amended, 135° hook, 8d ≥ 75mm extension"
    else:
        hook_type = "90"
        extension = max(8 * stirrup_dia, 75)  # IS 456: 8d for 90° stirrup hook
        remarks = "IS 456 Cl 26.2.2.4(b): 90° hook, 8d extension"

    return {
        "hook_type": hook_type,
        "internal_radius": round(internal_radius, 0),
        "extension": extension if is_seismic else round(extension, 0),
        "remarks": remarks,
    }


@clause("26.2.2")
def ordinary_link_anchorage_limits(
    diameter_mm: float, angle_degrees: int
) -> tuple[float, float]:
    """Return minimum tangent tail and internal radius, in mm.

    IS 456 Cl. 26.2.2.4(b), ordinary secondary reinforcement only.
    The bend is made around a bar
    at least its own diameter; internal radius is half that mandrel diameter.
    These are acceptance limits, not a fabrication radius recommendation.
    """
    diameter_mm = require_positive_real(diameter_mm, "diameter_mm")
    factors = {90: 8, 135: 6, 180: 4}
    if type(angle_degrees) is not int or angle_degrees not in factors:
        raise ConfigurationError("Ordinary link angle must be 90, 135 or 180 degrees")
    return factors[angle_degrees] * diameter_mm, diameter_mm / 2


@clause("26.4")
def mild_exposure_limits(
    largest_bar_diameter_mm: float, cement_type: str
) -> dict[str, float]:
    """Normalized Tables 5/16 limits for reinforced concrete, 20 mm aggregate.

    IS 456 Table 5, Table 16, Cl. 26.4.1 and Amendment 6 Table 5 note.
    No cover reduction, aggregate adjustment or special exposure/fire claim.
    """
    diameter = require_positive_real(largest_bar_diameter_mm, "largest_bar_diameter_mm")
    reductions = {"ordinary_portland": 0.0, "portland_calcined_clay_limestone": 0.05}
    if cement_type not in reductions:
        raise ConfigurationError(
            "Unsupported cement type in the mild durability profile"
        )
    return {
        "minimum_cover_mm": max(20.0, diameter),
        "minimum_grade_nmm2": 20.0,
        "minimum_cement_kg_per_m3": 300.0,
        "maximum_cement_without_special_consideration_kg_per_m3": 450.0,
        "maximum_water_cement_ratio": 0.55 - reductions[cement_type],
    }


@dataclass
class AnchorageCheckResult:
    """Result of anchorage check at simple support.

    Attributes:
        is_adequate: True if anchorage is sufficient.
        ld_required: Development length required (mm).
        ld_available: Available development length at support (mm).
        m1_enhancement: Enhancement factor from Mu/Vu term.
        utilization: ld_required / ld_available (>1.0 fails).
        errors: List of issues found.
        warnings: List of warnings.
    """

    is_adequate: bool
    ld_required: float
    ld_available: float
    m1_enhancement: float
    utilization: float
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


@clause("26.2.3.3")
def check_anchorage_at_simple_support(
    bar_dia: float,
    fck: float,
    fy: float,
    vu_kn: float,
    support_width: float,
    cover: float = 40.0,
    bar_type: str = "deformed",
    has_standard_bend: bool = True,
) -> AnchorageCheckResult:
    """
    Check anchorage of bottom bars at simple supports per IS 456 Cl 26.2.3.3.

    At simple supports, the positive moment tension reinforcement shall be
    limited to a diameter such that Ld computed for fd does not exceed:

        Ld ≤ (M1/V) + Lo

    Where:
        M1 = Moment of resistance of the section (assuming all bars are stressed
             to fd = 0.87*fy). For a quick conservative check, use zero or
             compute from provided As.
        V = Shear force at the support (kN)
        Lo = Sum of anchorage beyond center of support:
             - Standard bend: covered straight to tangent plus 8φ, capped
               at half the width for this conservative estimate
             - For straight extension: support_width/2 - cover

    Args:
        bar_dia: Bottom bar diameter (mm).
        fck: Concrete strength (N/mm²).
        fy: Steel yield strength (N/mm²).
        vu_kn: Non-negative factored shear at support (kN). This conservative
            check takes no M1/V credit, including when shear is zero.
        support_width: Width of support (mm).
        cover: Clear cover at support (mm).
        bar_type: "plain" or "deformed".
        has_standard_bend: True if bar has 90° bend at support.

    Returns:
        AnchorageCheckResult with check status and details.

    Example:
        >>> result = check_anchorage_at_simple_support(
        ...     bar_dia=16, fck=25, fy=500, vu_kn=80,
        ...     support_width=230, cover=40
        ... )
        >>> result.is_adequate
        False
    """
    errors: list[str] = []
    warnings: list[str] = []

    # Validate inputs
    if bar_dia <= 0:
        errors.append(f"Invalid bar diameter: {bar_dia} mm must be > 0")
        return AnchorageCheckResult(
            is_adequate=False,
            ld_required=0.0,
            ld_available=0.0,
            m1_enhancement=0.0,
            utilization=0.0,
            errors=errors,
        )

    if vu_kn < 0:
        errors.append(f"Shear force must be >= 0, got {vu_kn} kN")
    if not math.isfinite(support_width) or support_width <= 0:
        errors.append("support_width must be finite and positive")
    if not math.isfinite(cover) or cover < 0:
        errors.append("cover must be finite and nonnegative")
    if errors:
        return AnchorageCheckResult(
            is_adequate=False,
            ld_required=0.0,
            ld_available=0.0,
            m1_enhancement=0.0,
            utilization=0.0,
            errors=errors,
        )

    # Calculate development length required
    ld_required = calculate_development_length_unrounded(bar_dia, fck, fy, bar_type)

    # A nominal 90° turn needs cover, its inside radius and a full bar
    # diameter between the tangent and the outside face. This width-only
    # screen assumes the standard return fits vertically. Physical paths
    # must use their own bend schedule and the actual M1/V evidence.
    tangent = support_width / 2 - cover
    if has_standard_bend:
        tangent -= get_min_bend_radius(bar_dia, bar_type) + bar_dia
    if tangent < 0:
        warnings.append(
            "Cover or bend geometry leaves no tangent beyond the support centre."
        )
        lo = 0.0
    else:
        # Retain the half-width ceiling of the conservative screen.
        # Only a resolved path can claim a larger equivalent extension.
        credit = tension_bend_credit_mm(bar_dia, 90) if has_standard_bend else 0.0
        lo = min(support_width / 2, tangent + credit)

    # For a conservative check, we assume M1/V contribution is zero
    # (This is the strictest interpretation)
    # In practice, M1 can be calculated from As_provided × 0.87 × fy × (d - 0.42*xu)
    m1_v_contribution = 0.0  # Conservative: no moment enhancement

    # Available anchorage length
    ld_available = m1_v_contribution + lo

    # M1/V enhancement factor (for reporting)
    m1_enhancement = m1_v_contribution / ld_required if ld_required > 0 else 0.0

    # Check utilization
    if ld_available > 0:
        utilization = ld_required / ld_available
    else:
        utilization = float("inf")
        errors.append("No available anchorage length")

    is_adequate = ld_required <= ld_available

    if not is_adequate and not errors:
        shortage = ld_required - ld_available
        suggestions = []
        if not has_standard_bend:
            suggestions.append("add 90° standard bend")
        suggestions.append("increase support width")
        suggestions.append("reduce bar diameter")
        errors.append(
            f"Anchorage insufficient by {shortage:.0f}mm. "
            f"Consider: {', '.join(suggestions)}"
        )

    return AnchorageCheckResult(
        is_adequate=is_adequate,
        ld_required=ld_required,
        ld_available=ld_available,
        m1_enhancement=m1_enhancement,
        utilization=utilization,
        errors=errors,
        warnings=warnings,
    )


# =============================================================================
# Bar Spacing (IS 456 Cl 26.3)
# =============================================================================


def calculate_bar_spacing(
    b: float, cover: float, stirrup_dia: float, bar_dia: float, bar_count: int
) -> float:
    """
    Calculate center-to-center spacing of bars.

    Args:
        b: Beam width (mm)
        cover: Clear cover (mm)
        stirrup_dia: Stirrup diameter (mm)
        bar_dia: Main bar diameter (mm)
        bar_count: Number of bars in layer

    Returns:
        Center-to-center spacing (mm)

    Raises:
        ConfigurationError: If bar_count <= 1

    Notes:
        Does not validate b/cover/stirrup_dia positivity; caller should enforce.
    """
    if bar_count <= 1:
        raise ConfigurationError(
            f"Bar count must be > 1 to calculate spacing (need at least 2 bars). Got bar_count={bar_count}. "
            "[IS 456 Cl. 26.3.2]",
            details={"bar_count": bar_count, "minimum": 2},
            suggestion="Provide at least 2 bars for spacing calculation",
            clause_ref="Cl. 26.3.2",
        )

    # Available width = b - 2*(cover + stirrup_dia) - bar_dia
    # For n bars, we have (n-1) spaces
    available = b - 2 * (cover + stirrup_dia) - bar_dia
    spacing = available / (bar_count - 1)

    return spacing


def check_min_spacing(
    spacing: float, bar_dia: float, agg_size: float = 20.0
) -> tuple[bool, str]:
    """
    Check horizontal spacing with the traditional 25 mm detailing floor.

    The public ``spacing`` input is centre-to-centre because it is normally the
    result of :func:`calculate_bar_spacing`.  Clause 26.3.2 applies the minimum
    to the clear distance, so this function first subtracts the bar diameter.

    Minimum clear spacing = max(bar_dia, agg_size + 5mm, 25mm)

    Args:
        spacing: Actual centre-to-centre spacing (mm)
        bar_dia: Bar diameter (mm)
        agg_size: Maximum aggregate size (mm)

    Returns:
        (is_valid, message)

    Reference:
        IS 456:2000, Clause 26.3.2
    """
    minimum = _minimum_is456_bar_clearance_mm(agg_size, bar_dia, vertical=False)
    return _check_clear_spacing(spacing, bar_dia, max(25.0, minimum))


def _check_clear_spacing(
    spacing: float, bar_dia: float, min_clear_spacing: float
) -> tuple[bool, str]:
    """Compare a same-diameter centre pitch with a directional clear limit."""
    clear_spacing = spacing - bar_dia

    if clear_spacing + 1e-9 >= min_clear_spacing:
        return (
            True,
            f"OK (clear {clear_spacing:g} mm, min {min_clear_spacing:g} mm)",
        )
    return (
        False,
        "FAIL: Clear spacing "
        f"{clear_spacing:g} mm from {spacing:g} mm c/c < min "
        f"{min_clear_spacing:g} mm",
    )


@clause("26.5.1.3")
def check_side_face_reinforcement(
    D: float, b: float, cover: float
) -> tuple[bool, float, float]:
    """
    Check if side-face reinforcement is required per IS 456 Cl 26.5.1.3.

    For beams with depth > 750 mm, side-face reinforcement is required
    to control thermal and shrinkage cracks.

    Requirements (IS 456 Cl 26.5.1.3):
    - Required when D > 750 mm
    - Total area: 0.1% of web area, distributed equally on two faces
    - Spacing: ≤ 300 mm or web thickness, whichever is less

    Args:
        D: Overall beam depth (mm)
        b: Beam width (mm)
        cover: Clear cover (mm)

    Returns:
        (is_required, area_per_face_mm2, max_spacing_mm)
        - is_required: True if D > 750 mm
        - area_per_face_mm2: Half of the required total area (0 if not required)
        - max_spacing_mm: Lesser of 300 mm and web thickness

    Reference:
        IS 456:2000, Clause 26.5.1.3
    """
    if D <= 0 or b <= 0 or cover < 0 or 2 * cover >= D:
        raise ValueError("D, b and cover must define a positive rectangular web.")

    required, area_per_face, max_spacing = _side_face_reinforcement_requirements(
        D=D, b=b, threshold=750.0
    )
    return required, round(area_per_face, 1), max_spacing


def _side_face_reinforcement_requirements(
    *, D: float, b: float, threshold: float
) -> tuple[bool, float, float]:
    """Return shared Cl 26.5.1.3 area and spacing requirements."""

    if D <= threshold:
        return False, 0.0, 0.0

    # For a rectangular beam the web area is b*D. Clause 26.5.1.3 sets
    # 0.1% total, shared equally between the two faces.
    area_per_face = 0.0005 * b * D
    return True, area_per_face, min(300.0, b)


def _create_torsion_detailing(
    *,
    b: float,
    D: float,
    cover: float,
    stirrup_dia: float,
    stirrup_legs: int,
    stirrups: list[StirrupArrangement],
    bottom_bars: list[BarArrangement],
    top_bars: list[BarArrangement],
    preferred_tension_bar_dia: float | None,
    preferred_compression_bar_dia: float | None,
    side_face_bar_dia: float | None,
    primary_required: float,
    opposite_required: float,
    max_stirrup_spacing: float,
    primary_tension_face: Literal["TOP", "BOTTOM"],
) -> TorsionDetailingResult:
    """Distribute designed torsion steel per IS 456 Cl 26.5.1.7."""

    if b > 450:
        raise ValueError(
            "TORSION_DETAILING_SECTION_UNSUPPORTED: b > 450 mm requires "
            "additional transverse/internal distribution not modeled by the "
            "two-legged rectangular-stirrup route."
        )
    if preferred_tension_bar_dia is None or preferred_compression_bar_dia is None:
        raise ValueError(
            "TORSION_CORNER_GEOMETRY_REQUIRED: explicit tension and opposite-face "
            "bar diameters are required."
        )
    if stirrup_legs != 2:
        raise ValueError(
            "TORSION_CLOSED_STIRRUPS_REQUIRED: use two-legged rectangular closed stirrups."
        )
    if max_stirrup_spacing <= 0:
        raise ValueError("torsion_max_stirrup_spacing must be > 0.")
    if any(item.spacing > max_stirrup_spacing + 1e-9 for item in stirrups):
        raise ValueError(
            "TORSION_STIRRUP_SPACING_EXCEEDED: selected spacing exceeds the "
            "calculated IS 456 torsion limit."
        )

    if primary_tension_face == "BOTTOM":
        primary_bars, opposite_bars = bottom_bars, top_bars
    else:
        primary_bars, opposite_bars = top_bars, bottom_bars
    for label, bars, required, selected_dia in (
        ("primary", primary_bars, primary_required, preferred_tension_bar_dia),
        (
            "opposite",
            opposite_bars,
            opposite_required,
            preferred_compression_bar_dia,
        ),
    ):
        if any(item.count < 2 for item in bars):
            raise ValueError(
                f"TORSION_CORNER_BARS_MISSING: {label} face needs corner bars."
            )
        if any(item.layers != 1 or item.diameter != selected_dia for item in bars):
            raise ValueError(
                "TORSION_CORNER_GEOMETRY_CONFLICT: selected bars changed the "
                "explicit single-layer corner-bar geometry used by strength design."
            )
        if any(item.area_provided + 1e-9 < required for item in bars):
            raise ValueError(
                f"TORSION_LONGITUDINAL_AREA_INADEQUATE: {label} face area is below demand."
            )

    side_face_bars: SideFaceArrangement | None = None
    if D > 450:
        if side_face_bar_dia is None:
            raise ValueError(
                "TORSION_SIDE_FACE_BAR_REQUIRED: side_face_bar_diameter_mm is "
                "required when D exceeds 450 mm."
            )
        if side_face_bar_dia not in STANDARD_BAR_DIAMETERS:
            raise ValueError(
                f"side_face_bar_dia must be one of {STANDARD_BAR_DIAMETERS}."
            )

        _, area_required_each_face, max_spacing = _side_face_reinforcement_requirements(
            D=D, b=b, threshold=450.0
        )
        bottom_dia = bottom_bars[0].diameter
        top_dia = top_bars[0].diameter
        corner_vertical_spacing = D - (
            2 * (cover + stirrup_dia) + (bottom_dia + top_dia) / 2
        )
        if corner_vertical_spacing <= 0:
            raise ValueError("torsion corner bars leave no positive side-face spacing.")

        bar_area = math.pi * side_face_bar_dia**2 / 4
        area_count = math.ceil(area_required_each_face / bar_area)
        spacing_count = max(0, math.ceil(corner_vertical_spacing / max_spacing) - 1)
        count_each_face = max(1, area_count, spacing_count)
        actual_spacing = corner_vertical_spacing / (count_each_face + 1)
        side_face_bars = SideFaceArrangement(
            count_each_face=count_each_face,
            diameter=side_face_bar_dia,
            area_required_each_face=round(area_required_each_face, 1),
            area_provided_each_face=round(count_each_face * bar_area, 1),
            spacing=round(actual_spacing, 1),
            max_spacing=max_spacing,
        )

    return TorsionDetailingResult(
        primary_area_required=primary_required,
        opposite_area_required=opposite_required,
        primary_tension_face=primary_tension_face,
        side_face_bars=side_face_bars,
        corner_bars_enclosed=True,
        full_span_corner_bars=True,
        closed_stirrups=True,
        max_stirrup_spacing=max_stirrup_spacing,
        clause_refs=("IS 456:2000 Cl 26.5.1.3", "IS 456:2000 Cl 26.5.1.7"),
    )


# =============================================================================
# Bar Arrangement
# =============================================================================


def select_bar_arrangement(
    ast_required: float,
    b: float,
    cover: float,
    stirrup_dia: float = 8.0,
    preferred_dia: float | None = None,
    max_layers: int = 2,
) -> BarArrangement:
    """
    Select a practical bar arrangement to provide required steel area.

    Args:
        ast_required: Required steel area (mm²)
        b: Beam width (mm)
        cover: Clear cover (mm)
        stirrup_dia: Stirrup diameter (mm)
        preferred_dia: Preferred bar diameter (mm), or None for auto-select
        max_layers: Maximum number of layers allowed

    Returns:
        BarArrangement with practical bar selection

    Notes:
        - Returns a deterministic fallback (2-12mm) for invalid inputs.
        - Tries preferred diameter first, then larger standard diameters.
        - Uses max_layers to satisfy spacing before increasing bar size.
        - Checks horizontal spacing in the fullest layer when it has a bar
          pair. If no arrangement meets the spacing check, returns the last
          checked arrangement for the caller to validate.
    """
    if ast_required <= 0:
        return BarArrangement(
            count=2, diameter=12, area_provided=226, spacing=0, layers=1
        )

    if b <= 0 or cover < 0 or stirrup_dia <= 0:
        # Keep behavior deterministic; callers can mark invalid if needed.
        return BarArrangement(
            count=2, diameter=12, area_provided=226, spacing=0, layers=1
        )

    # Auto-select diameter based on area
    if preferred_dia is None:
        if ast_required < 400:
            preferred_dia = 12
        elif ast_required < 1000:
            preferred_dia = 16
        elif ast_required < 2000:
            preferred_dia = 20
        else:
            preferred_dia = 25

    # Try to satisfy min-spacing by increasing layers and/or increasing diameter.
    # Deterministic order: start from preferred_dia, then larger standard diameters.
    start_dia = float(preferred_dia)
    dia_candidates = [start_dia] + [
        float(d) for d in STANDARD_BAR_DIAMETERS if float(d) > start_dia
    ]

    last_count = 2
    last_dia = float(dia_candidates[-1])
    last_spacing = 0.0
    last_layers = 1

    for dia in dia_candidates:
        dia = float(dia)
        bar_area = math.pi * (dia / 2) ** 2
        count_float = ast_required / bar_area
        count = max(2, math.ceil(count_float))  # Minimum 2 bars

        for layers in range(1, max_layers + 1):
            bars_per_layer = math.ceil(count / layers)
            if bars_per_layer < 2:
                # A single bar has no horizontal spacing to check, and this
                # selector has no vertical clearance check for that layout.
                break
            spacing = calculate_bar_spacing(b, cover, stirrup_dia, dia, bars_per_layer)
            is_valid, _ = check_min_spacing(spacing, dia)

            last_count = count
            last_dia = dia
            last_spacing = spacing
            last_layers = layers

            if is_valid:
                area_provided = count * bar_area
                return BarArrangement(
                    count=count,
                    diameter=dia,
                    area_provided=round(area_provided, 0),
                    spacing=spacing,
                    layers=layers,
                )

    # If we cannot satisfy spacing, return the best-effort arrangement deterministically.
    area_provided = last_count * (math.pi * (last_dia / 2) ** 2)
    return BarArrangement(
        count=last_count,
        diameter=last_dia,
        area_provided=round(area_provided, 0),
        spacing=last_spacing,
        layers=last_layers,
    )


# =============================================================================
# Stirrup Legs
# =============================================================================


def get_stirrup_legs(b: float) -> int:
    """
    Determine number of stirrup legs based on beam width.

    IS 456 Cl 26.5.1.5: If width > 450mm, use more legs.

    Args:
        b: Beam width (mm)

    Returns:
        Number of legs (2, 4, or 6)

    Notes:
        Width thresholds follow IS 456 Cl. 26.5.1.5 guidance.
    """
    if b <= 300:
        return 2
    elif b <= 450:
        return 2  # Can use 2 or 4
    elif b <= 600:
        return 4
    else:
        return 6


# =============================================================================
# Format Helpers
# =============================================================================


def format_bar_callout(count: int, diameter: float) -> str:
    """
    Format bar callout in standard notation.

    Examples: "3-16φ", "4-20φ + 2-16φ"

    Args:
        count: Number of bars
        diameter: Bar diameter (mm)

    Returns:
        Formatted string

    Notes:
        Diameter is formatted as an integer for standard callouts.
    """
    return f"{count}-{int(diameter)}φ"


def format_stirrup_callout(legs: int, diameter: float, spacing: float) -> str:
    """
    Format stirrup callout.

    Example: "2L-8φ@150 c/c"

    Args:
        legs: Number of legs
        diameter: Stirrup diameter (mm)
        spacing: Spacing (mm)

    Returns:
        Formatted string

    Notes:
        Diameter and spacing are formatted as integers for standard callouts.
    """
    return f"{legs}L-{int(diameter)}φ@{int(spacing)} c/c"


# =============================================================================
# Main Detailing Function
# =============================================================================


def create_beam_detailing(
    beam_id: str,
    story: str,
    b: float,
    D: float,
    span: float,
    cover: float,
    fck: float,
    fy: float,
    ast_start: float,
    ast_mid: float,
    ast_end: float,
    asc_start: float = 0,
    asc_mid: float = 0,
    asc_end: float = 0,
    stirrup_dia: float = 8,
    stirrup_spacing_start: float = 150,
    stirrup_spacing_mid: float = 200,
    stirrup_spacing_end: float = 150,
    is_seismic: bool = False,
    preferred_tension_bar_dia: float | None = None,
    preferred_compression_bar_dia: float | None = None,
    nominal_top_steel_ratio: float = 0.25,
    stirrup_legs: int | None = None,
    torsion_primary_required: float | None = None,
    torsion_opposite_required: float = 0.0,
    torsion_max_stirrup_spacing: float | None = None,
    side_face_bar_dia: float | None = None,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> BeamDetailingResult:
    """
    Create complete beam detailing from design output.

    Args:
        beam_id: Beam identifier
        story: Story identifier
        b: Beam width (mm)
        D: Beam depth (mm)
        span: Beam span length (mm)
        cover: Clear cover (mm)
        fck: Concrete strength (N/mm²)
        fy: Steel yield strength (N/mm²)
        ast_start: Required tension steel at start section (mm²)
        ast_mid: Required tension steel at mid section (mm²)
        ast_end: Required tension steel at end section (mm²)
        asc_start: Required compression steel at start section (mm²)
        asc_mid: Required compression steel at mid section (mm²)
        asc_end: Required compression steel at end section (mm²)
        stirrup_dia: Stirrup diameter (mm)
        stirrup_spacing_start: Stirrup spacing at start (mm)
        stirrup_spacing_mid: Stirrup spacing at mid (mm)
        stirrup_spacing_end: Stirrup spacing at end (mm)
        is_seismic: Apply IS 13920 requirements
        preferred_tension_bar_dia: First tension-bar diameter to try.
        preferred_compression_bar_dia: First top/compression diameter to try.
        nominal_top_steel_ratio: Explicit drafting ratio used only when Asc is zero.
        stirrup_legs: Explicit number of legs, or compatibility auto-selection.
        torsion_primary_required: Me1-face demand; ``None`` disables torsion detailing.
        torsion_opposite_required: Me2 opposite-face tension demand (mm²).
        torsion_max_stirrup_spacing: Calculated torsion spacing limit (mm).
        side_face_bar_dia: Explicit additional longitudinal side-face diameter.
        primary_tension_face: Physical face carrying the Ast/Me1 demand.

    Returns:
        BeamDetailingResult with complete detailing information

    Notes:
        - If Asc is not provided, uses 0.25 × Ast as a drafting heuristic.
        - Uses the maximum longitudinal bar diameter, including torsion side
          bars, for development and lap lengths.
        - Flags spacing violations via is_valid/remarks; does not raise.

    Limitations:
        - Rectangular beams only; flanged beam (T/L) detailing with slab
          interface reinforcement is not generated.
        - Three sections only (start, mid, end); does not generate
          curtailment schedules or bar cut-off points along the span.
        - Standard hook anchorage assumed; mechanical anchorage devices
          are not considered.
        - Seismic detailing (is_seismic=True) applies IS 13920 rules
          as simplified checks only; full capacity-based design is not
          performed.
        - Bar selection uses standard diameters (10, 12, 16, 20, 25, 32);
          bundled bars are not handled.
        - Does not verify constructability constraints such as bar bending
          schedules, congestion at beam-column joints, or rebar
          placement sequence.
    """
    beam_id = require_nonblank_string(beam_id, "beam_id")
    story = require_nonblank_string(story, "story")
    b = require_positive_real(b, "b")
    D = require_positive_real(D, "D")
    span = require_positive_real(span, "span")
    cover = require_positive_real(cover, "cover")
    fck = require_positive_real(fck, "fck")
    fy = require_positive_real(fy, "fy")
    ast_start = require_nonnegative_real(ast_start, "ast_start")
    ast_mid = require_nonnegative_real(ast_mid, "ast_mid")
    ast_end = require_nonnegative_real(ast_end, "ast_end")
    asc_start = require_nonnegative_real(asc_start, "asc_start")
    asc_mid = require_nonnegative_real(asc_mid, "asc_mid")
    asc_end = require_nonnegative_real(asc_end, "asc_end")
    stirrup_dia = require_positive_real(stirrup_dia, "stirrup_dia")
    stirrup_spacing_start = require_positive_real(
        stirrup_spacing_start, "stirrup_spacing_start"
    )
    stirrup_spacing_mid = require_positive_real(
        stirrup_spacing_mid, "stirrup_spacing_mid"
    )
    stirrup_spacing_end = require_positive_real(
        stirrup_spacing_end, "stirrup_spacing_end"
    )
    is_seismic = require_strict_bool(is_seismic, "is_seismic")
    if primary_tension_face not in ("TOP", "BOTTOM"):
        raise ValueError("primary_tension_face must be TOP or BOTTOM.")
    nominal_top_steel_ratio = require_positive_real(
        nominal_top_steel_ratio, "nominal_top_steel_ratio"
    )
    if nominal_top_steel_ratio > 1:
        raise ValueError("nominal_top_steel_ratio must be <= 1.")
    for name, value in (
        ("preferred_tension_bar_dia", preferred_tension_bar_dia),
        ("preferred_compression_bar_dia", preferred_compression_bar_dia),
    ):
        if value is not None:
            require_positive_real(value, name)
            if value not in STANDARD_BAR_DIAMETERS:
                raise ValueError(f"{name} must be one of {STANDARD_BAR_DIAMETERS}.")
    if stirrup_legs is not None:
        if isinstance(stirrup_legs, bool) or not isinstance(stirrup_legs, int):
            raise ValueError("stirrup_legs must be an integer.")
        if stirrup_legs < 2:
            raise ValueError("stirrup_legs must be >= 2.")
    if torsion_primary_required is not None:
        torsion_primary_required = require_nonnegative_real(
            torsion_primary_required, "torsion_primary_required"
        )
        torsion_opposite_required = require_nonnegative_real(
            torsion_opposite_required, "torsion_opposite_required"
        )
        if torsion_max_stirrup_spacing is None:
            raise ValueError(
                "torsion_max_stirrup_spacing is required for torsion detailing."
            )
        torsion_max_stirrup_spacing = require_positive_real(
            torsion_max_stirrup_spacing, "torsion_max_stirrup_spacing"
        )
    if side_face_bar_dia is not None:
        require_positive_real(side_face_bar_dia, "side_face_bar_dia")

    if not 15 <= fck <= 80:
        raise ValueError("fck must be between 15 and 80 N/mm².")
    if not 250 <= fy <= 550:
        raise ValueError("fy must be between 250 and 550 N/mm².")
    if b <= 2 * (cover + stirrup_dia):
        raise ValueError("b must leave positive clear width inside cover and stirrups.")
    if D <= 2 * (cover + stirrup_dia):
        raise ValueError("D must leave positive clear depth inside cover and stirrups.")

    assumption_notes: list[str] = []

    # Select physical top/bottom arrangements from logical primary/opposite demands.
    # If opposite steel (Asc) is absent, the explicit ratio remains a drafting aid.
    opposite_face = "Top" if primary_tension_face == "BOTTOM" else "Bottom"
    if asc_start <= 0 and ast_start > 0:
        assumption_notes.append(
            f"{opposite_face} steel at start used caller-selected {nominal_top_steel_ratio:g}×Ast "
            "(Asc was zero)."
        )
    if asc_mid <= 0 and ast_mid > 0:
        assumption_notes.append(
            f"{opposite_face} steel at mid used caller-selected {nominal_top_steel_ratio:g}×Ast "
            "(Asc was zero)."
        )
    if asc_end <= 0 and ast_end > 0:
        assumption_notes.append(
            f"{opposite_face} steel at end used caller-selected {nominal_top_steel_ratio:g}×Ast "
            "(Asc was zero)."
        )
    primary_demands = (ast_start, ast_mid, ast_end)
    opposite_demands = (
        asc_start if asc_start > 0 else ast_start * nominal_top_steel_ratio,
        asc_mid if asc_mid > 0 else ast_mid * nominal_top_steel_ratio,
        asc_end if asc_end > 0 else ast_end * nominal_top_steel_ratio,
    )
    bottom_demands: tuple[float, ...]
    top_demands: tuple[float, ...]
    if primary_tension_face == "BOTTOM":
        bottom_demands, top_demands = primary_demands, opposite_demands
        bottom_dia, top_dia = (
            preferred_tension_bar_dia,
            preferred_compression_bar_dia,
        )
    else:
        bottom_demands, top_demands = opposite_demands, primary_demands
        bottom_dia, top_dia = (
            preferred_compression_bar_dia,
            preferred_tension_bar_dia,
        )
    if is_seismic and (top_dia is None or bottom_dia is None):
        # Size automatic rows to the applicable minimum. Explicitly selected
        # bar trials are checked as supplied, without changing the proposal.
        minimum = check_face_steel(
            b_mm=b, D_mm=D, fck=fck, fy=fy, provided_mm2=0.0
        ).minimum_mm2
        if top_dia is None:
            top_demands = tuple(max(a, minimum) for a in top_demands)
        if bottom_dia is None:
            bottom_demands = tuple(max(a, minimum) for a in bottom_demands)
    top_start, top_mid, top_end = (
        select_bar_arrangement(required, b, cover, stirrup_dia, preferred_dia=top_dia)
        for required in top_demands
    )
    bot_start, bot_mid, bot_end = (
        select_bar_arrangement(
            required, b, cover, stirrup_dia, preferred_dia=bottom_dia
        )
        for required in bottom_demands
    )

    # Use max diameter for Ld
    max_dia = max(
        top_start.diameter,
        top_mid.diameter,
        top_end.diameter,
        bot_start.diameter,
        bot_mid.diameter,
        bot_end.diameter,
    )

    # Stirrup arrangements
    legs = stirrup_legs if stirrup_legs is not None else get_stirrup_legs(b)
    zone_length = span / 4  # Approximate zone lengths

    stirrups = [
        StirrupArrangement(stirrup_dia, legs, stirrup_spacing_start, zone_length),
        StirrupArrangement(stirrup_dia, legs, stirrup_spacing_mid, span / 2),
        StirrupArrangement(stirrup_dia, legs, stirrup_spacing_end, zone_length),
    ]

    torsion_detailing = None
    if torsion_primary_required is not None:
        assert torsion_max_stirrup_spacing is not None
        torsion_detailing = _create_torsion_detailing(
            b=b,
            D=D,
            cover=cover,
            stirrup_dia=stirrup_dia,
            stirrup_legs=legs,
            stirrups=stirrups,
            bottom_bars=[bot_start, bot_mid, bot_end],
            top_bars=[top_start, top_mid, top_end],
            preferred_tension_bar_dia=preferred_tension_bar_dia,
            preferred_compression_bar_dia=preferred_compression_bar_dia,
            side_face_bar_dia=side_face_bar_dia,
            primary_required=torsion_primary_required,
            opposite_required=torsion_opposite_required,
            max_stirrup_spacing=torsion_max_stirrup_spacing,
            primary_tension_face=primary_tension_face,
        )
        if torsion_detailing.side_face_bars is not None:
            max_dia = max(max_dia, torsion_detailing.side_face_bars.diameter)
        assumption_notes.append(
            f"Torsion primary steel was placed on the {primary_tension_face.lower()} "
            "face and longitudinal steel was distributed to the opposite "
            "and required side faces with corner bars enclosed by closed stirrups."
        )

    exact_ld_tension = calculate_development_length_unrounded(max_dia, fck, fy)
    ld_tension = float(math.ceil(exact_ld_tension))
    ld_compression = float(math.ceil(exact_ld_tension / COMPRESSION_BOND_FACTOR))
    lap_length = calculate_lap_length(max_dia, fck, fy, is_seismic=is_seismic)

    # Spacing sanity-check (horizontal clear spacing). Vertical layer clearance is not modeled.
    spacing_violations: list[str] = []
    for label, arr in [
        ("top_start", top_start),
        ("top_mid", top_mid),
        ("top_end", top_end),
        ("bot_start", bot_start),
        ("bot_mid", bot_mid),
        ("bot_end", bot_end),
    ]:
        ok, msg = check_min_spacing(arr.spacing, arr.diameter)
        if not ok:
            spacing_violations.append(f"{label}: {msg}")

    is_valid = len(spacing_violations) == 0
    remarks_parts: list[str] = []
    if is_valid:
        remarks_parts.append(
            "Row spacing checked" if is_seismic else "Detailing complete"
        )
    else:
        remarks_parts.append("Detailing has spacing violations")
        remarks_parts.extend(spacing_violations)
    remarks_parts.extend(assumption_notes)

    result = BeamDetailingResult(
        beam_id=beam_id,
        story=story,
        b=b,
        D=D,
        span=span,
        cover=cover,
        top_bars=[top_start, top_mid, top_end],
        bottom_bars=[bot_start, bot_mid, bot_end],
        stirrups=stirrups,
        ld_tension=ld_tension,
        ld_compression=ld_compression,
        lap_length=lap_length,
        is_valid=is_valid,
        remarks="; ".join(remarks_parts),
        torsion=torsion_detailing,
    )
    if is_seismic:
        from structural_lib.codes.is13920.beam_detailing import apply_seismic_detailing

        return apply_seismic_detailing(result, fck=fck, fy=fy)
    return result
