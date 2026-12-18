# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       shear
Description:  Shear design and analysis functions
"""

import math

from structural_lib.core.data_types import ShearResult, StirrupDesign
from structural_lib.core.error_messages import positive_value_required
from structural_lib.core.errors import (
    E_INPUT_001,
    E_INPUT_002,
    E_INPUT_008,
    E_INPUT_009,
    E_SHEAR_001,
    E_SHEAR_003,
    E_SHEAR_004,
    E_SHEAR_005,
    E_SHEAR_006,
    DesignError,
    DimensionError,
    Severity,
)
from structural_lib.core.validation import (
    require_finite_real,
    validate_finite_reals,
    validate_materials,
)

from .. import tables
from ..traceability import clause

__all__ = [
    "calculate_tv",
    "design_shear",
    "enhanced_shear_strength",
    "round_to_practical_spacing",
    "select_stirrup_diameter",
    "STANDARD_STIRRUP_DIAMETERS",
    "STANDARD_STIRRUP_SPACINGS",
]


# Standard stirrup spacings used in construction (mm)
# These are practical values that are easy to mark and maintain on site
STANDARD_STIRRUP_SPACINGS = [75, 100, 125, 150, 175, 200, 225, 250, 275, 300]

# Standard stirrup diameters (mm) per IS 456 and SP 34 practice
# 6mm: Light shear, small beams
# 8mm: Normal shear, typical beams (most common)
# 10mm: Moderate shear, medium beams
# 12mm: High shear, large beams
STANDARD_STIRRUP_DIAMETERS = [6, 8, 10, 12]


@clause("40.4")
def shear_reinforcement_component_kn(
    area_mm2: float,
    fy_nmm2: float,
    d_mm: float,
    angle_deg: float,
    spacing_mm: float | None,
) -> float:
    """Return the raw contribution for one validated group, before any limits."""
    alpha = math.radians(angle_deg)
    design_force_kn = 0.87 * min(fy_nmm2, 415.0) * (area_mm2 / 1000.0)
    if spacing_mm is None:
        return design_force_kn * math.sin(alpha)
    return design_force_kn * (d_mm / spacing_mm) * (math.sin(alpha) + math.cos(alpha))


def _minimum_vertical_stirrup_pitch_mm(
    b_mm: float, asv_mm2: float, fy_nmm2: float
) -> float:
    return 0.87 * min(fy_nmm2, 415.0) * asv_mm2 / (0.4 * b_mm)


def _exact_vertical_stirrup_limit_mm(
    b_mm: float, d_mm: float, asv_mm2: float, fy_nmm2: float, required_vus_kn: float
) -> float:
    steel = 0.87 * min(fy_nmm2, 415.0) * asv_mm2
    limit = min(
        0.75 * d_mm, 300.0, _minimum_vertical_stirrup_pitch_mm(b_mm, asv_mm2, fy_nmm2)
    )
    if required_vus_kn > 0:
        limit = min(limit, steel * d_mm / (1000.0 * required_vus_kn))
    return limit


def _stirrup_area_mm2(diameter_mm: float, legs: int) -> float:
    require_finite_real(diameter_mm, "stirrup_dia_mm")
    if diameter_mm <= 0:
        raise ValueError("stirrup_dia_mm must be positive")
    if type(legs) is not int or not 2 <= legs <= 6:
        raise ValueError("stirrup_legs must be an integer from 2 through 6")
    return legs * math.pi * diameter_mm**2 / 4


def _resolve_stirrup_area_mm2(
    area_mm2: float | None, diameter_mm: float | None, legs: int | None, torsion: bool
) -> float:
    if area_mm2 is not None:
        require_finite_real(area_mm2, "asv_mm2")
    if diameter_mm is None and legs is None and not torsion:
        # Historical area-only designs do not prescribe a particular link.
        return 100.0 if area_mm2 is None else area_mm2
    if torsion and legs not in (None, 2):
        raise ValueError("Torsion requires a two-legged closed stirrup")
    actual = _stirrup_area_mm2(
        8.0 if diameter_mm is None else diameter_mm,
        2 if legs is None else legs,
    )
    # Existing spreadsheets label two 8 mm legs as 100 mm². Accept that
    # specific shorthand, but never use a rounded area for the resistance.
    legacy_2l8 = area_mm2 == 100 and diameter_mm in (None, 8) and legs in (None, 2)
    if (
        area_mm2 is not None
        and not legacy_2l8
        and not math.isclose(area_mm2, actual, rel_tol=1e-9, abs_tol=1e-9)
    ):
        raise ValueError(
            "asv_mm2 must match the area of the selected stirrup diameter and legs"
        )
    return actual


def _select_vertical_stirrups(
    *,
    b_mm: float,
    d_mm: float,
    area_mm2: float,
    fy_nmm2: float,
    vu_kn: float,
    tau_c: float,
    tau_c_max: float,
    closed_link: tuple[float, float] | None = None,
    diameter_mm: float | None = None,
) -> StirrupDesign:
    """Check one supplied area at a practical vertical pitch, using Ve for torsion.

    The optional pair is the unrounded Cl 41.4.3 rate (mm²/mm) and the
    Cl 26.5.1.7 geometric ceiling (mm). The ordinary Cl 40.4 and minimum
    steel checks retain their own grade cap even for a higher grade hoop.
    """
    shear_fy = min(fy_nmm2, 415.0)
    design_stress = 0.87 * shear_fy
    concrete_kn = tau_c * b_mm * d_mm / 1000.0
    required_kn = max(0.0, abs(vu_kn) - concrete_kn)
    shear_rate = required_kn * 1000 / (design_stress * d_mm)
    minimum_rate = 0.4 * b_mm / design_stress
    shear_limit = _exact_vertical_stirrup_limit_mm(
        b_mm, d_mm, area_mm2, fy_nmm2, required_kn
    )
    geometry = min(0.75 * d_mm, 300.0)
    torsion_limit = None
    torsion_rate = None
    if closed_link is not None:
        torsion_rate, closed_limit = closed_link
        geometry = min(geometry, closed_limit)
        torsion_limit = (
            min(geometry, area_mm2 / torsion_rate) if torsion_rate else geometry
        )

    required = max(minimum_rate, shear_rate, torsion_rate or 0.0)

    # Algebraically equal products and quotients can differ by a few ulps
    # at a catalogue boundary. This only covers floating-point evaluation.
    def meets(have: float, need: float) -> bool:
        return have >= need or math.isclose(have, need, rel_tol=4 * math.ulp(1.0))

    spacing = 0.0
    provided = capacity = None
    for candidate in reversed(STANDARD_STIRRUP_SPACINGS):
        if not meets(geometry, candidate):
            continue
        # Check the actual steel and section capacity. Never round a sub-75
        # requirement up to the first supported spacing.
        rate = area_mm2 / candidate
        steel_kn = shear_reinforcement_component_kn(
            area_mm2, fy_nmm2, d_mm, 90.0, candidate
        )
        resistance = min(concrete_kn + steel_kn, tau_c_max * b_mm * d_mm / 1000)
        if meets(rate, required) and meets(resistance, abs(vu_kn)):
            spacing, provided, capacity = float(candidate), rate, resistance
            break
    return StirrupDesign(
        area_mm2=area_mm2,
        fy_nmm2=fy_nmm2,
        shear_fy_nmm2=shear_fy,
        shear_rate_mm2_per_mm=shear_rate,
        minimum_rate_mm2_per_mm=minimum_rate,
        torsion_rate_mm2_per_mm=torsion_rate,
        required_rate_mm2_per_mm=required,
        shear_limit_mm=shear_limit,
        torsion_limit_mm=torsion_limit,
        geometric_limit_mm=geometry,
        spacing_mm=spacing,
        provided_rate_mm2_per_mm=provided,
        shear_capacity_kn=capacity,
        diameter_mm=diameter_mm,
        legs=2 if closed_link is not None else None,
    )


def round_to_practical_spacing(spacing_mm: float, round_down: bool = True) -> float:
    """
    Round calculated stirrup spacing to practical construction values.

    Stirrup spacings in practice are rounded to standard values that are
    easy to mark and maintain on site. This function rounds to the nearest
    standard value from: 75, 100, 125, 150, 175, 200, 225, 250, 275, 300 mm.

    Args:
        spacing_mm: Calculated spacing in mm.
        round_down: If True, round down (conservative). If False, round to nearest.

    Returns:
        Practical spacing value in mm.

    Example:
        >>> round_to_practical_spacing(241.3)
        225.0
        >>> round_to_practical_spacing(241.3, round_down=False)
        250.0
    """
    if spacing_mm <= 0:
        return 0.0

    if spacing_mm <= STANDARD_STIRRUP_SPACINGS[0]:
        return float(STANDARD_STIRRUP_SPACINGS[0])

    if spacing_mm >= STANDARD_STIRRUP_SPACINGS[-1]:
        return float(STANDARD_STIRRUP_SPACINGS[-1])

    if round_down:
        # Find the largest standard spacing that is <= calculated spacing
        for s in reversed(STANDARD_STIRRUP_SPACINGS):
            if s <= spacing_mm:
                return float(s)
        return float(STANDARD_STIRRUP_SPACINGS[0])
    else:
        # Find the nearest standard spacing
        closest = STANDARD_STIRRUP_SPACINGS[0]
        min_diff = abs(spacing_mm - closest)
        for s in STANDARD_STIRRUP_SPACINGS[1:]:
            diff = abs(spacing_mm - s)
            if diff < min_diff:
                min_diff = diff
                closest = s
        return float(closest)


def select_stirrup_diameter(
    vu_kn: float,
    b_mm: float,
    d_mm: float,
    fck: float,
    main_bar_dia: float = 16.0,
    num_legs: int = 2,
) -> int:
    """
    Select appropriate stirrup diameter based on shear demand.

    Selection criteria (IS 456 + SP 34 practice):
    - 6mm: Light shear (tv < 0.4 N/mm²), narrow beams (b < 200mm)
    - 8mm: Normal shear (tv < 0.8 N/mm²), typical beams (default)
    - 10mm: Moderate shear (tv < 1.5 N/mm²), medium-large beams
    - 12mm: High shear (tv >= 1.5 N/mm²), large beams (b >= 400mm)

    Also considers:
    - Main bar diameter (stirrup should be >= main_bar/4 per IS 456)
    - Beam width (larger beams use larger stirrups)
    - Number of legs (more legs allow smaller diameter for same demand)

    Args:
        vu_kn: Factored shear force (kN).
        b_mm: Beam width (mm).
        d_mm: Effective depth (mm).
        fck: Concrete strength (N/mm²).
        main_bar_dia: Main reinforcement bar diameter (mm).
        num_legs: Number of stirrup legs.

    Returns:
        Recommended stirrup diameter (mm): 6, 8, 10, or 12.

    Example:
        >>> select_stirrup_diameter(80, 300, 450, 25, 16)
        8
        >>> select_stirrup_diameter(200, 500, 700, 30, 25)
        12
    """
    import math

    # Calculate nominal shear stress
    if b_mm <= 0 or d_mm <= 0:
        return 8  # Default

    tv = (abs(vu_kn) * 1000.0) / (b_mm * d_mm)  # kN → N / (mm × mm) = N/mm²

    # Adjust effective demand for multi-leg stirrups
    # More legs means each pair of legs carries less shear, allowing smaller diameter
    effective_tv = tv * (2.0 / num_legs) if num_legs > 2 else tv

    # Minimum stirrup diameter per IS 456 Cl. 26.5.1.8
    # Stirrup diameter should not be less than main_bar / 4
    min_dia_from_main = math.ceil(main_bar_dia / 4)
    min_dia = max(6, min_dia_from_main)

    # Selection based on shear stress and beam size
    if effective_tv < 0.4:
        # Light shear - use minimum practical size
        if b_mm < 200:
            selected = 6
        else:
            selected = 8
    elif effective_tv < 0.8:
        # Normal shear - standard 8mm for most cases
        if b_mm >= 400:
            selected = 10
        else:
            selected = 8
    elif effective_tv < 1.5:
        # Moderate shear
        if b_mm >= 400 or d_mm >= 600:
            selected = 10
        else:
            selected = 8
    else:
        # High shear - use larger stirrups
        if b_mm >= 400:
            selected = 12
        else:
            selected = 10

    # Ensure minimum diameter constraint
    selected = max(selected, min_dia)

    # Ensure it's a standard size
    if selected not in STANDARD_STIRRUP_DIAMETERS:
        # Round up to next standard size
        for std in STANDARD_STIRRUP_DIAMETERS:
            if std >= selected:
                selected = std
                break

    return selected


@clause("40.1")
def calculate_tv(vu_kn: float, b: float, d: float) -> float:
    """
    Calculate nominal shear stress (tv).

    Args:
        vu_kn: Factored shear force (kN).
        b: Beam width (mm).
        d: Effective depth (mm).

    Returns:
        Nominal shear stress tv (N/mm²).

    Raises:
        ValueError: If an input is not a finite real number.
        DimensionError: If b or d <= 0.

    Limitations:
        - For rectangular and flanged beam sections only; for circular
          sections, tv calculation differs (not covered by IS 456 Cl. 40.1).
        - Does not account for variable-depth beams where the inclined
          compression chord affects shear (Cl. 40.1.1).
    """
    vu_kn = require_finite_real(vu_kn, "vu_kn")
    b = require_finite_real(b, "b")
    d = require_finite_real(d, "d")
    if b <= 0:
        raise DimensionError(
            positive_value_required("beam width b", b, unit="mm"),
            details={"b": b, "minimum_exclusive": 0},
            clause_ref="Cl. 40.1",
        )
    if d <= 0:
        raise DimensionError(
            positive_value_required("effective depth d", d, unit="mm"),
            details={"d": d, "minimum_exclusive": 0},
            clause_ref="Cl. 40.1",
        )

    return (abs(vu_kn) * 1000.0) / (b * d)  # kN → N / (mm × mm) = N/mm²


@clause("40.5.1")
def enhanced_shear_strength(
    fck: float,
    pt: float,
    d_mm: float,
    av_mm: float,
) -> float:
    """Enhanced design shear strength for sections close to supports (IS 456 Cl 40.5.1).

    When a concentrated load is applied within 2d of the face of a support,
    the design shear strength τc may be enhanced to τc' = (2d/av) × τc,
    subject to τc' ≤ τc,max.

    The caller must establish concentrated-load applicability, check shear
    stress at the support face, and verify the anchorage provisions of Cl 40.5.

    Args:
        fck: Characteristic concrete strength (N/mm²).
        pt: Tension steel percentage (%).
        d_mm: Effective depth (mm). Must be > 0.
        av_mm: Distance from face of support to nearest edge of
            concentrated load (mm). Must be > 0.

    Returns:
        Enhanced shear strength τc' (N/mm²). If av ≥ 2d, returns base τc.

    Raises:
        DimensionError: If d_mm ≤ 0 or av_mm ≤ 0.
        ValueError: If an input is not finite or the Table 19 domain is exceeded.

    Limitations:
        - Concentrated loads only; enhancement does NOT apply to
          distributed loads even if they act close to supports.
        - Not applicable to deep beams (Cl. 29) which have different
          shear behaviour.
        - Base τc from Table 19 is valid for fck = 15–40 N/mm² only.
    """
    d_mm = require_finite_real(d_mm, "d_mm")
    av_mm = require_finite_real(av_mm, "av_mm")
    if d_mm <= 0:
        raise DimensionError(
            positive_value_required("effective depth d", d_mm, unit="mm"),
            details={"d_mm": d_mm, "minimum_exclusive": 0},
            clause_ref="Cl. 40.5.1",
        )
    if av_mm <= 0:
        raise DimensionError(
            E_SHEAR_005.message,
            details={"av_mm": av_mm, "minimum": 0},
            clause_ref="Cl. 40.5.1",
        )

    # IS 456 Table 19 base concrete shear strength.
    tc = tables.get_tc_value(fck, pt)

    # IS 456 Table 20 maximum shear stress.
    tc_max = tables.get_tc_max_value(fck)

    # If av >= 2d, no enhancement applies — return base τc
    if av_mm >= 2.0 * d_mm:
        return tc

    # IS 456 Cl 40.5.1: τc' = (2d / av) × τc
    enhancement_factor = (2.0 * d_mm) / av_mm
    tc_prime = enhancement_factor * tc

    # Cap the returned strength at the Table 20 stress limit.
    return min(tc_prime, tc_max)


def _require_consistent_shear_steel_basis(
    *,
    b_mm: float,
    d_mm: float,
    pt_percent: float | None,
    ast_mm2_for_shear: float | None,
) -> None:
    """Reject competing longitudinal-steel descriptions before Table 19 lookup.

    Callers validate finite inputs first. Both descriptions may be retained for
    compatibility only when pt = 100 Ast / (b d), within relative tolerance 1e-9.
    """
    if pt_percent is not None and ast_mm2_for_shear is not None:
        area_from_percentage = pt_percent * b_mm * d_mm / 100
        if not math.isclose(
            area_from_percentage, ast_mm2_for_shear, rel_tol=1e-9, abs_tol=1e-6
        ):
            raise ValueError(
                "pt_percent and ast_mm2_for_shear conflict: supply one shear-steel "
                "basis, or matching values with pt_percent = 100 * Ast / (b * d)."
            )


@clause("40.1", "40.2", "40.4", "40.5.1", "26.5.1.5", "26.5.1.6")
def design_shear(
    vu_kn: float,
    b: float,
    d: float,
    fck: float,
    fy: float,
    asv: float,
    pt: float,
    av_mm: float | None = None,
) -> ShearResult:
    """
    Main Shear Design Function

    Args:
        vu_kn: Factored shear (kN)
        b: Beam width (mm)
        d: Effective depth (mm)
        fck: Concrete strength (N/mm^2)
        fy: Steel yield strength (N/mm^2)
        asv: Area of shear reinforcement legs (mm^2)
        pt: Tension steel percentage for Table 19 lookup (%)
        av_mm: Distance from face of support to nearest edge of
            concentrated load (mm). Must be positive when supplied. If less
            than 2d, the near-support enhancement is used. Optional.

    Returns:
        ShearResult with nominal stress, design spacing, and pass/fail status.

    Notes:
        - Uses IS 456 Table 19/20 values for tc and tc_max via lookup helpers.
        - Returns structured errors instead of raising for validation failures.
        - Applies max spacing limits per Cl. 26.5.1.5.
        - See Cl. 40.5 for the applicability of the optional near-support check.

    Limitations:
        - Does not handle deep beams (span/depth < 2.0); deep beam shear
          design requires Cl. 29 provisions.
        - Does not handle punching (two-way) shear; for slabs and footings
          use the footing punching shear module (Cl. 31.6).
        - Vertical stirrups only; inclined bars or bent-up bars
          (Cl. 40.4(b)) are not considered.
        - Does not consider torsion-shear interaction; for combined
          torsion and shear use ``design_torsion`` (Cl. 41).
        - Concrete shear strength τc from Table 19 is valid for
          fck = 15–40 N/mm² and pt = 0.15–3.0% only; inputs outside
          either table domain return a structured unsafe result.
        - Assumes uniform beam cross-section; haunched beams or
          variable-depth members are not handled.
    """
    # Input validation with structured errors.  Relational checks alone are
    # insufficient because every comparison with NaN is false.
    finite_inputs: dict[str, object] = {
        "vu_kn": vu_kn,
        "b": b,
        "d": d,
        "fck": fck,
        "fy": fy,
        "asv": asv,
        "pt": pt,
    }
    if av_mm is not None:
        finite_inputs["av_mm"] = av_mm
    input_errors = validate_finite_reals(**finite_inputs)
    if input_errors:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=tuple(input_errors),
        )

    if b <= 0:
        input_errors.append(E_INPUT_001)
    if d <= 0:
        input_errors.append(E_INPUT_002)
    if av_mm is not None and av_mm <= 0:
        input_errors.append(E_SHEAR_005)

    if input_errors:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=tuple(input_errors),
        )

    material_errors = validate_materials(fck, fy)

    if material_errors:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=tuple(material_errors),
        )

    if asv <= 0:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=(E_INPUT_008,),
        )

    if pt < 0:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=(E_INPUT_009,),
        )

    if fck < 15 or fck > 40:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=(E_SHEAR_004,),
        )

    if not 0.15 <= pt <= 3.0:
        return ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=(E_SHEAR_006,),
        )

    # 1. Calculate Tv
    tv = calculate_tv(vu_kn, b, d)

    # 2. Get Tc_max
    tc_max = tables.get_tc_max_value(fck)

    # Check Safety
    if tv > tc_max:
        return ShearResult(
            tau_v=tv,
            tau_c=0.0,
            tau_c_max=tc_max,
            Vus=0.0,
            spacing=0.0,
            is_safe=False,
            errors=(E_SHEAR_001,),
        )

    # 3. Get Tc (with optional Cl. 40.5.1 enhancement)
    tc = tables.get_tc_value(fck, pt)
    concrete_shear_clause = "IS 456 Table 19"

    if av_mm is not None and av_mm < 2 * d:
        # IS 456 Cl 40.5.1: Enhanced shear strength near supports
        tc = enhanced_shear_strength(fck, pt, d, av_mm)
        concrete_shear_clause += " and Cl 40.5.1"

    # Cl. 40.4 and 26.5.1.6 limit the strength used for stirrup design.
    # Validate the supplied grade above; do not clamp invalid material inputs.
    # 4. Calculate Vus and Spacing
    vu_n = abs(vu_kn) * 1000.0
    vc_n = tc * b * d
    design_errors = []

    if tv <= tc:
        # Nominal shear < Design strength
        vus = 0.0
        design_errors.append(E_SHEAR_003)

    else:
        # Design for shear
        vus = (vu_n - vc_n) / 1000.0  # N → kN
    links = _select_vertical_stirrups(
        b_mm=b,
        d_mm=d,
        area_mm2=asv,
        fy_nmm2=fy,
        vu_kn=vu_kn,
        tau_c=tc,
        tau_c_max=tc_max,
    )
    if not links.spacing_mm:
        return ShearResult(
            tau_v=tv,
            tau_c=tc,
            tau_c_max=tc_max,
            Vus=vus,
            stirrups=links,
            spacing=0.0,
            is_safe=False,
            errors=(
                DesignError(
                    code="SHEAR_SPACING_NOT_CONSTRUCTIBLE",
                    severity=Severity.ERROR,
                    message="Required spacing is below the supported 75 mm minimum; choose larger stirrup area or redesign.",
                    field="asv",
                    clause="Cl. 40.4; Cl. 26.5.1.5",
                ),
            ),
        )

    return ShearResult(
        tau_v=tv,
        tau_c=tc,
        tau_c_max=tc_max,
        Vus=vus,
        stirrups=links,
        spacing=links.spacing_mm,
        is_safe=True,
        errors=tuple(design_errors),
        clause_refs={
            "tau_v": "IS 456 Cl 40.1",
            "tau_c": concrete_shear_clause,
            "tau_c_max": "IS 456 Table 20",
            "Asv": "IS 456 Cl 40.4",
            "sv_max": "IS 456 Cl 26.5.1.5",
            "sv_min": "IS 456 Cl 26.5.1.6",
        },
    )
