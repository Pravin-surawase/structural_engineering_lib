# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       helical
Description:  Helical reinforcement check for circular columns per IS 456:2000 Cl 39.4.
Traceability: Functions are decorated with @clause for IS 456 clause references.

Implements:
- Helical reinforcement adequacy check
- Enhancement factor (1.05) for axial capacity
- Pitch limits per IS 456 Cl 26.5.3.2

References:
    IS 456:2000, Cl. 39.4, 26.5.3.2
    SP:16:1980 Design Aids for Reinforced Concrete
    Pillai & Menon, "Reinforced Concrete Design", 3rd Ed., Ch. 13
"""

from __future__ import annotations

import math

from structural_lib.codes.is456.column._common import (
    _material_warnings,
    _require_finite_column_value,
)
from structural_lib.codes.is456.common.validation import validate_material_grades
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.data_types import HelicalReinforcementResult
from structural_lib.core.errors import DimensionError

__all__ = [
    "check_helical_reinforcement",
]

# ---------------------------------------------------------------------------
# IS 456 Cl 39.4: Enhancement factor for helical reinforcement
# ---------------------------------------------------------------------------
_HELICAL_ENHANCEMENT_FACTOR: float = 1.05

# ---------------------------------------------------------------------------
# IS 456 Cl 39.4: Helical ratio coefficient
# V_helix / V_core >= 0.36 × (Ag/Ac - 1) × fck/fy
# ---------------------------------------------------------------------------
_HELICAL_RATIO_COEFF: float = 0.36

# ---------------------------------------------------------------------------
# IS 456 Cl 26.5.3.2: Pitch limits for helical reinforcement
# ---------------------------------------------------------------------------
_MIN_PITCH_MM: float = 25.0  # Minimum pitch floor (mm)
_MIN_PITCH_BAR_FACTOR: float = 3.0  # Minimum pitch = 3 × bar diameter
_MAX_PITCH_MM: float = 75.0  # Maximum pitch ceiling (mm)
_MAX_PITCH_CORE_FACTOR: float = 6.0  # Maximum pitch = D_core / 6


def enhancement_pitch_limits(
    core_outside_mm: float, bar_diameter_mm: float
) -> tuple[float, float]:
    """Return the minimum and maximum pitch for an enhancement-eligible spiral."""
    return (
        max(_MIN_PITCH_MM, _MIN_PITCH_BAR_FACTOR * bar_diameter_mm),
        min(_MAX_PITCH_MM, core_outside_mm / _MAX_PITCH_CORE_FACTOR),
    )


def helical_ratio_strength(fy: float) -> float:
    """Cl. 39.4.1 caps the strength credited to the spiral at 415 N/mm²."""
    return min(fy, 415.0)


def minimum_helical_ratio(
    gross_area_mm2: float, core_area_mm2: float, fck: float, fy: float
) -> float:
    """Return the required volume ratio using the supplied helix grade."""
    validate_material_grades(fck, fy, clause_ref="Cl. 39.4.1")
    return (
        _HELICAL_RATIO_COEFF
        * (gross_area_mm2 / core_area_mm2 - 1.0)
        * fck
        / helical_ratio_strength(fy)
    )


def _spiral_volumes(
    gross_area_mm2: float,
    core_outside_mm: float,
    diameter_mm: float,
    pitch_mm: float,
    fck: float,
    fy: float,
) -> tuple[float, float, float]:
    """Cl. 39.4.1. Return developed turn length (mm) and both volume ratios."""
    axis_mm = core_outside_mm - diameter_mm
    turn_mm = math.hypot(math.pi * axis_mm, pitch_mm)
    core_area_mm2 = math.pi * core_outside_mm**2 / 4
    steel_volume_mm3 = (math.pi * diameter_mm**2 / 4) * turn_mm
    return (
        turn_mm,
        steel_volume_mm3 / (core_area_mm2 * pitch_mm),
        minimum_helical_ratio(gross_area_mm2, core_area_mm2, fck, fy),
    )


@clause("39.4")
def check_helical_reinforcement(
    D_mm: float,
    D_core_mm: float,
    fck: float,
    fy: float,
    d_helix_mm: float,
    pitch_mm: float,
    Pu_axial_kN: float,
) -> HelicalReinforcementResult:
    """Check helical reinforcement for circular column per IS 456 Cl 39.4.

    IS 456 Cl 39.4 permits a 1.05 enhancement factor on the short column
    axial capacity (Cl 39.3) when helical reinforcement meets the pitch limits
    and minimum ratio requirement:

        V_helix / V_core >= 0.36 × (Ag/Ac - 1) × fck/fy

    This enhancement applies ONLY to axial capacity, NOT to bending.

    Args:
        D_mm: Column outer diameter (mm). Must be > 0. Column must be circular.
        D_core_mm: Diameter at the spiral bar centreline (mm). The outside
            core is D_core_mm + d_helix_mm.
        fck: Supported concrete strength (15–80 N/mm²).
        fy: Helix yield strength (250–550 N/mm²), credited up to 415.
        d_helix_mm: Helix bar diameter (mm). Must be > 0.
        pitch_mm: Helix pitch (mm). Must be > 0.
        Pu_axial_kN: Short column axial capacity from Cl 39.3 (kN). Must be > 0.

    Returns:
        HelicalReinforcementResult with adequacy and the supplied axial capacity,
        increased by 5% when eligible.

    Raises:
        DimensionError: If geometric dimensions are invalid.
        MaterialError: If material properties are out of range.

    References:
        IS 456:2000, Cl. 39.4 (helical enhancement)
        IS 456:2000, Cl. 26.5.3.2 (pitch limits)
    """
    for name, value in (
        ("D_mm", D_mm),
        ("D_core_mm", D_core_mm),
        ("d_helix_mm", d_helix_mm),
        ("pitch_mm", pitch_mm),
        ("Pu_axial_kN", Pu_axial_kN),
    ):
        _require_finite_column_value(name, value, DimensionError, "Cl. 39.4")
        if value <= 0:
            raise DimensionError(
                f"{name} must be > 0, got {value}",
                details={name: value},
                clause_ref="Cl. 39.4",
            )
    core_outside_mm = D_core_mm + d_helix_mm
    if core_outside_mm >= D_mm or D_core_mm <= d_helix_mm:
        raise DimensionError(
            "D_core_mm + d_helix_mm must be < D_mm and the spiral must enclose a positive core.",
            clause_ref="Cl. 39.4.1",
        )

    _, helical_ratio_provided, helical_ratio_required = _spiral_volumes(
        math.pi * D_mm**2 / 4, core_outside_mm, d_helix_mm, pitch_mm, fck, fy
    )
    min_pitch_mm, max_pitch_mm = enhancement_pitch_limits(core_outside_mm, d_helix_mm)
    warnings = [
        f"Conditional axial screen only. Spiral axis {D_core_mm:g} mm, outside core {core_outside_mm:g} mm. "
        "Verify short-member applicability, longitudinal bars, cover, contact and end anchorage with check_circular_member."
    ]
    pitch_ok = min_pitch_mm <= pitch_mm <= max_pitch_mm

    if not pitch_ok:
        if pitch_mm < min_pitch_mm:
            warnings.append(
                f"Helix pitch {pitch_mm:.1f}mm is below minimum "
                f"{min_pitch_mm:.1f}mm per Cl 26.5.3.2"
            )
        if pitch_mm > max_pitch_mm:
            warnings.append(
                f"Helix pitch {pitch_mm:.1f}mm exceeds maximum "
                f"{max_pitch_mm:.1f}mm per Cl 26.5.3.2"
            )

    if d_helix_mm < 6:
        warnings.append("Helix diameter below 6 mm per Cl. 26.5.3.2(d).")
    warnings.extend(_material_warnings(fck))
    if fy != helical_ratio_strength(fy):
        warnings.append("Helical ratio credits at most 415 N/mm² per Cl. 39.4.1.")
    ratio_ok = helical_ratio_provided >= helical_ratio_required

    if not ratio_ok:
        warnings.append(
            f"Helical ratio {helical_ratio_provided:.4f} is below required "
            f"{helical_ratio_required:.4f} per Cl 39.4"
        )

    # ===========================================================
    # 5. Enhanced capacity
    # ===========================================================
    is_adequate = ratio_ok and pitch_ok and d_helix_mm >= 6

    # NaN/Inf guard
    if (
        math.isnan(helical_ratio_provided)
        or math.isinf(helical_ratio_provided)
        or math.isnan(helical_ratio_required)
        or math.isinf(helical_ratio_required)
    ):
        is_adequate = False
        warnings.append("Numerical issue in helical ratio calculation")

    factor = _HELICAL_ENHANCEMENT_FACTOR if is_adequate else 1.0
    capacity_kN = factor * Pu_axial_kN
    return HelicalReinforcementResult(
        is_adequate=is_adequate,
        enhancement_factor=factor,
        Pu_enhanced_kN=capacity_kN,
        helical_ratio_provided=helical_ratio_provided,
        helical_ratio_required=helical_ratio_required,
        pitch_mm=pitch_mm,
        min_pitch_mm=min_pitch_mm,
        max_pitch_mm=max_pitch_mm,
        pitch_ok=pitch_ok,
        D_core_mm=D_core_mm,
        warnings=tuple(warnings),
    )
