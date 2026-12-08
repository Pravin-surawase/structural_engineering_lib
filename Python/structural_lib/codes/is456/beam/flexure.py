# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       flexure
Description:  Flexural design and analysis functions per IS 456:2000

Traceability: Functions are decorated with @clause for IS 456 clause references.
"""

from __future__ import annotations

import math
from dataclasses import replace
from numbers import Integral

from structural_lib.codes.is456 import materials
from structural_lib.codes.is456.common.stress_blocks import (
    calculate_ast_from_rectangular_stress_block,
)
from structural_lib.codes.is456.section_materials import section_concrete_stress
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.data_types import BeamType, DesignSectionType, FlexureResult
from structural_lib.core.error_messages import (
    dimension_negative,
    dimension_relationship_invalid,
    positive_value_required,
)
from structural_lib.core.errors import (
    E_FLEXURE_001,
    E_FLEXURE_002,
    E_FLEXURE_003,
    E_FLEXURE_004,
    E_FLEXURE_005,
    E_INPUT_002,
    E_INPUT_003,
    E_INPUT_010,
    E_INPUT_012,
    E_INPUT_013,
    E_INPUT_014,
    E_INPUT_015,
    E_INPUT_016,
    ConfigurationError,
    DesignError,
    DimensionError,
    E_INPUT_003a,
    MaterialError,
    Severity,
)
from structural_lib.core.validation import (
    require_finite_real,
    validate_dimensions,
    validate_finite_real,
    validate_finite_reals,
    validate_materials,
)

__all__ = [
    "calculate_mu_lim",
    "calculate_effective_flange_width",
    "calculate_ast_required",
    "design_singly_reinforced",
    "design_doubly_reinforced",
    "calculate_mu_lim_flanged",
    "design_flanged_beam",
    "calculate_effective_depth_multilayer",
]


def _maximum_longitudinal_area_mm2(b_mm: float, D_mm: float) -> float:
    """Maximum area per group for validated rectangular dimensions in mm.

    IS 456:2000 Cl 26.5.1.1(b) (tension) and 26.5.1.2 (compression).
    Required-design and supplied-bar checks use the same gross-section limit.
    """
    return 0.04 * b_mm * D_mm


@clause("38.1", "38.1.1")
def calculate_mu_lim(b: float, d: float, fck: float, fy: float) -> float:
    """
    Calculate limiting moment of resistance for a rectangular section.

    Uses IS 456 Cl. 38.1:
    Mu_lim = 0.36 * (xu_max/d) * (1 - 0.42 * (xu_max/d)) * b * d^2 * fck

    Args:
        b: Beam width (mm).
        d: Effective depth (mm).
        fck: Concrete compressive strength (N/mm²).
        fy: Steel yield strength (N/mm²).

    Returns:
        Limiting moment capacity (kN·m).

    Raises:
        ValueError: If any input is not a finite real number.
        DimensionError: If b or d <= 0
        MaterialError: If fck or fy <= 0

    Limitations:
        - Rectangular sections only; for flanged sections use
          ``calculate_mu_lim_flanged`` (Cl. 23.1.2).
        - Does not include axial load interaction; for beam-columns
          use the column modules (Cl. 39.5).
        - Assumes IS 456 parabolic-rectangular stress block; not valid
          for high-strength concrete beyond fck = 80 N/mm² (outside
          IS 456:2000 scope).
        - Uses short-term xu_max/d ratios (Table J); does not apply
          creep-adjusted neutral axis depth.
    """
    for field_name, value in (("b", b), ("d", d), ("fck", fck), ("fy", fy)):
        require_finite_real(value, field_name)

    if b <= 0:
        raise DimensionError(
            positive_value_required("beam width b", b, unit="mm"),
            details={"b": b, "minimum_exclusive": 0},
            clause_ref="Cl. 38.1",
        )
    if d <= 0:
        raise DimensionError(
            positive_value_required("effective depth d", d, unit="mm"),
            details={"d": d, "minimum_exclusive": 0},
            clause_ref="Cl. 38.1",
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

    xu_max_d = materials.get_xu_max_d(fy)

    # IS 456 Cl. 38.1: Mu_lim = 0.36 * (xu_max/d) * (1 - 0.42 * (xu_max/d)) * b * d^2 * fck
    k = 0.36 * xu_max_d * (1 - 0.42 * xu_max_d)

    mu_lim_nmm = k * fck * b * d * d

    return mu_lim_nmm / 1000000.0  # Convert back to kN-m


@clause("23.1.2")
def calculate_effective_flange_width(
    *,
    bw_mm: float,
    span_mm: float,
    df_mm: float,
    flange_overhang_left_mm: float,
    flange_overhang_right_mm: float,
    beam_type: BeamType | str,
) -> float:
    """
    Calculate effective flange width (IS 456 Cl 23.1.2).

    Args:
        bw_mm: Web width (mm).
        span_mm: Distance between zero-moment points (mm).
        df_mm: Flange thickness (mm).
        flange_overhang_left_mm: Flange overhang beyond web on left (mm).
        flange_overhang_right_mm: Flange overhang beyond web on right (mm).
        beam_type: BeamType.FLANGED_T or BeamType.FLANGED_L, or aliases such
            as "T" and "L". A rectangular section is allowed with zero overhangs.

    Returns:
        Effective flange width (mm).

    Notes:
        - Uses IS 456 limits:
          T-beam: bf <= bw + span/6 + 6*df
          L-beam: bf <= bw + span/12 + 3*df
        - The effective width is min(geometric width, code limit).

    Raises:
        ValueError: If an input is not a finite real number.
        DimensionError: If dimensions are invalid.
        ConfigurationError: If beam_type is unsupported or a rectangular
            section has overhangs.
    """
    for name, value in (
        ("bw_mm", bw_mm),
        ("span_mm", span_mm),
        ("df_mm", df_mm),
        ("flange_overhang_left_mm", flange_overhang_left_mm),
        ("flange_overhang_right_mm", flange_overhang_right_mm),
    ):
        require_finite_real(value, name)

    if bw_mm <= 0 or span_mm <= 0 or df_mm <= 0:
        raise DimensionError(
            "Web width (bw_mm), span (span_mm), and flange thickness (df_mm) must all be > 0. "
            f"Got bw_mm={bw_mm}, span_mm={span_mm}, df_mm={df_mm}. [IS 456 Cl. 23.1.2]",
            details={"bw_mm": bw_mm, "span_mm": span_mm, "df_mm": df_mm},
            clause_ref="Cl. 23.1.2",
        )
    if flange_overhang_left_mm < 0 or flange_overhang_right_mm < 0:
        raise DimensionError(
            dimension_negative(
                "flange overhang",
                min(flange_overhang_left_mm, flange_overhang_right_mm),
            ),
            details={
                "flange_overhang_left_mm": flange_overhang_left_mm,
                "flange_overhang_right_mm": flange_overhang_right_mm,
            },
            clause_ref="Cl. 23.1.2",
        )

    if isinstance(beam_type, BeamType):
        beam_type_normalized = beam_type
    elif isinstance(beam_type, str):
        bt = beam_type.strip().upper()
        if bt in ("T", "FLANGED_T", "T_BEAM"):
            beam_type_normalized = BeamType.FLANGED_T
        elif bt in ("L", "FLANGED_L", "L_BEAM"):
            beam_type_normalized = BeamType.FLANGED_L
        elif bt in ("RECTANGULAR", "RECT", "R"):
            beam_type_normalized = BeamType.RECTANGULAR
        else:
            raise ConfigurationError(
                f"Invalid beam_type '{beam_type}'. Must be 'T', 'L', 'RECTANGULAR', or corresponding BeamType enum. "
                "[IS 456 Cl. 23.1.2]",
                details={
                    "beam_type": beam_type,
                    "allowed": [
                        "T",
                        "L",
                        "RECTANGULAR",
                        "BeamType.FLANGED_T",
                        "BeamType.FLANGED_L",
                    ],
                },
                clause_ref="Cl. 23.1.2",
            )
    else:
        raise ConfigurationError(
            f"beam_type must be a string or BeamType enum, got {type(beam_type).__name__}. [IS 456 Cl. 23.1.2]",
            details={"beam_type": beam_type, "type": type(beam_type).__name__},
            clause_ref="Cl. 23.1.2",
        )

    bf_geom = bw_mm + flange_overhang_left_mm + flange_overhang_right_mm
    if bf_geom < bw_mm:
        raise DimensionError(
            dimension_relationship_invalid(
                "flange width bf_geom",
                bf_geom,
                "web width bw_mm",
                bw_mm,
                "must be greater than or equal to",
            ),
            details={"bf_geom": bf_geom, "bw_mm": bw_mm},
            clause_ref="Cl. 23.1.2",
        )

    if beam_type_normalized == BeamType.RECTANGULAR:
        if flange_overhang_left_mm > 0 or flange_overhang_right_mm > 0:
            raise ConfigurationError(
                f"Rectangular beam cannot have flange overhangs. Got left={flange_overhang_left_mm}mm, "
                f"right={flange_overhang_right_mm}mm. [IS 456 Cl. 23.1.2]",
                details={
                    "beam_type": "RECTANGULAR",
                    "flange_overhang_left_mm": flange_overhang_left_mm,
                    "flange_overhang_right_mm": flange_overhang_right_mm,
                },
                clause_ref="Cl. 23.1.2",
            )
        return bw_mm

    if beam_type_normalized == BeamType.FLANGED_T:
        bf_limit = bw_mm + (span_mm / 6.0) + (6.0 * df_mm)
    elif beam_type_normalized == BeamType.FLANGED_L:
        bf_limit = bw_mm + (span_mm / 12.0) + (3.0 * df_mm)
    else:
        raise ConfigurationError(
            f"beam_type must be FLANGED_T or FLANGED_L for flanged beams, got {beam_type_normalized}. "
            "[IS 456 Cl. 23.1.2]",
            details={"beam_type": beam_type_normalized},
            clause_ref="Cl. 23.1.2",
        )

    return min(bf_geom, bf_limit)


@clause("38.1", "G-1.1")
def calculate_ast_required(
    b: float, d: float, mu_knm: float, fck: float, fy: float
) -> float:
    """
    Calculate required tension steel for a singly reinforced section.

    Args:
        b: Beam width (mm).
        d: Effective depth (mm).
        mu_knm: Factored bending moment (kN·m).
        fck: Concrete compressive strength (N/mm²).
        fy: Steel yield strength (N/mm²).

    Returns:
        Required steel area (mm²). Returns -1.0 if Mu exceeds Mu_lim.

    Raises:
        ValueError: If any input is not a finite real number.
        DimensionError: If b or d <= 0
        MaterialError: If fck or fy <= 0

    Notes:
        This is a formula-based helper and does not apply min/max steel checks.

    Limitations:
        - Rectangular sections only (Cl. 38.1).
        - Returns raw Ast without min/max steel enforcement (Cl. 26.5.1);
          caller must apply limits separately.
        - Does not account for compression steel; returns -1.0 when moment
          exceeds singly reinforced capacity—use ``design_doubly_reinforced``
          for over-reinforced cases.
    """
    require_finite_real(mu_knm, "mu_knm")
    mu_lim_knm = calculate_mu_lim(b, d, fck, fy)

    if abs(mu_knm) > mu_lim_knm:
        return -1.0

    ast_required, _ = calculate_ast_from_rectangular_stress_block(
        b_mm=b,
        d_mm=d,
        factored_moment_knm=mu_knm,
        fck_n_per_mm2=fck,
        fy_n_per_mm2=fy,
    )
    return ast_required


@clause("38.1", "G-1.1")
def design_singly_reinforced(
    b: float, d: float, d_total: float, mu_knm: float, fck: float, fy: float
) -> FlexureResult:
    """
    Design a singly reinforced rectangular beam section.

    Args:
        b: Beam width (mm).
        d: Effective depth (mm).
        d_total: Overall depth (mm).
        mu_knm: Factored bending moment (kN·m).
        fck: Concrete compressive strength (N/mm²).
        fy: Steel yield strength (N/mm²).

    Returns:
        FlexureResult with mu_lim, ast_required, pt_provided, and safety status.

    Notes:
        - Applies min steel (Cl. 26.5.1.1) and max steel (Cl. 26.5.1.2) checks.
        - Returns structured validation errors using validation utilities.

    Limitations:
        - Rectangular sections only; for T-beam/L-beam flanged sections use
          ``design_flanged_beam`` (Cl. 23.1.2).
        - No axial load consideration; for beam-columns with combined axial
          and bending use the column uniaxial/biaxial modules (Cl. 39.5/39.6).
        - Does not check lateral stability of narrow beams (Cl. 23.3,
          L/b > 60 or L/b > 250b/d).
        - Valid for fck ≤ 80 N/mm²; high-strength concrete beyond IS 456
          scope is not addressed.
        - Assumes short-term loading; does not apply creep reduction on
          xu_max/d (Annex C).
        - Single layer of tension reinforcement assumed; for multi-layer
          arrangements use ``calculate_effective_depth_multilayer`` to
          compute an adjusted effective depth.
    """
    # Input validation with structured errors using validation utilities
    input_errors = validate_dimensions(b, d, d_total)
    input_errors.extend(validate_finite_real(mu_knm, "mu_knm"))

    if input_errors:
        # Build specific error message based on which fields failed
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=input_errors,
        )

    # Material validation
    material_errors = validate_materials(fck, fy)

    if material_errors:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=material_errors,
        )

    mu_lim = calculate_mu_lim(b, d, fck, fy)
    xu_max = materials.get_xu_max_d(fy) * d

    # Check if Doubly Reinforced Needed
    if abs(mu_knm) > mu_lim:
        return FlexureResult(
            Mu_lim=mu_lim,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.OVER_REINFORCED,
            xu=xu_max,
            xu_max=xu_max,
            is_safe=False,
            errors=[E_FLEXURE_001],
        )

    # Singly Reinforced
    ast_calc = calculate_ast_required(b, d, mu_knm, fck, fy)

    # Check Minimum Steel (Cl. 26.5.1.1)
    ast_min = 0.85 * b * d / fy

    design_errors = []
    if ast_calc < ast_min:
        ast_final = ast_min
        design_errors.append(E_FLEXURE_002)
    else:
        ast_final = ast_calc

    is_safe = True
    # Check Maximum Steel (Cl. 26.5.1.2)
    ast_max = _maximum_longitudinal_area_mm2(b, d_total)
    if ast_final > ast_max:
        is_safe = False
        design_errors.append(E_FLEXURE_003)

    # Calculate Pt
    pt_provided = (ast_final * 100.0) / (b * d)

    # Calculate actual Xu
    xu = (0.87 * fy * ast_final) / (0.36 * fck * b)

    return FlexureResult(
        Mu_lim=mu_lim,
        Ast_required=ast_final,
        pt_provided=pt_provided,
        section_type=DesignSectionType.UNDER_REINFORCED,
        xu=xu,
        xu_max=xu_max,
        is_safe=is_safe,
        errors=design_errors,
        Ast_min=ast_min,
        Ast_max=ast_max,
        clause_refs={
            "Mu_lim": "IS 456 Cl 38.1, Annex G-1.1",
            "Ast": "IS 456 Cl 38.1, Annex G-1.1",
            "xu_max_d": "IS 456 Table J",
            "Ast_min": "IS 456 Cl 26.5.1.1",
            "Ast_max": "IS 456 Cl 26.5.1.2",
        },
    )


@clause("38.1", "G-1.1", "G-1.2")
def design_doubly_reinforced(
    b: float,
    d: float,
    d_dash: float,
    d_total: float,
    mu_knm: float,
    fck: float,
    fy: float,
) -> FlexureResult:
    """
    Design a beam that can be singly or doubly reinforced.
    If Mu > Mu_lim, calculates Asc and additional Ast.

    Args:
        b: Beam width (mm).
        d: Effective depth (mm).
        d_dash: Compression steel depth d' (mm).
        d_total: Overall depth (mm).
        mu_knm: Factored bending moment (kN·m).
        fck: Concrete compressive strength (N/mm²).
        fy: Steel yield strength (N/mm²).

    Returns:
        FlexureResult including asc_required for doubly reinforced cases.

    Notes:
        - Uses limiting depth xu_max from IS 456.
        - Applies max steel checks for Ast and Asc (4% of bD).

    Limitations:
        - Rectangular sections only; for doubly reinforced flanged beams
          use ``design_flanged_beam`` which handles T-beam doubly reinforced
          cases internally (Cl. 23.1.2, Annex G-2.2).
        - No axial load consideration (Cl. 39.5).
        - Compression steel stress derived from strain compatibility at
          xu_max; does not iterate for exact neutral axis when steel is
          in the strain-hardening range.
        - Does not check lateral stability of the compression flange
          (Cl. 23.3).
        - Valid for fck ≤ 80 N/mm² (IS 456 scope).
        - Assumes short-term loading; no creep reduction on xu_max/d.
    """
    # Input validation using validation utilities
    input_errors = validate_dimensions(b, d, d_total)

    input_errors.extend(validate_finite_reals(mu_knm=mu_knm, d_dash=d_dash))

    if input_errors:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=input_errors,
        )

    # Material validation
    material_errors = validate_materials(fck, fy)

    if material_errors:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=material_errors,
        )

    if d_dash <= 0:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=[E_INPUT_010],
        )

    mu_lim = calculate_mu_lim(b, d, fck, fy)
    xu_max = materials.get_xu_max_d(fy) * d
    mu_abs = abs(mu_knm)

    # Case 1: Singly Reinforced (Mu <= Mu_lim)
    if mu_abs <= mu_lim:
        res = design_singly_reinforced(b, d, d_total, mu_knm, fck, fy)
        # Ensure asc_required is 0 (default in dataclass, but explicit is good)
        res.Asc_required = 0.0
        return res

    # Case 2: Doubly Reinforced (Mu > Mu_lim)
    # 1. Calculate Mu2 (Excess moment)
    mu2_knm = mu_abs - mu_lim
    mu2_nmm = mu2_knm * 1000000.0

    # Basic geometry guards: compression steel must be within the effective depth
    # and within the compression zone used for strain calculations.
    if d_dash >= d or d_dash >= xu_max:
        return FlexureResult(
            Mu_lim=mu_lim,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.OVER_REINFORCED,
            xu=xu_max,
            xu_max=xu_max,
            is_safe=False,
            errors=[E_FLEXURE_004],
        )

    # 2. Calculate Strain in Compression Steel
    # strain_sc = 0.0035 * (1 - d'/xu_max)
    strain_sc = 0.0035 * (1.0 - d_dash / xu_max)

    # 3. Calculate Stress in Compression Steel (fsc)
    fsc = materials.get_steel_stress(strain_sc, fy)

    # G-1.2 subtracts concrete at the actual compression-bar strain. A fixed
    # peak overstates displaced concrete below Fig. 21's .002 plateau.
    # This local design curve remains separate from the normative .36/.42 block.
    fcc = section_concrete_stress(strain_sc, fck)

    # 5. Calculate Asc
    # Mu2 = Asc * (fsc - fcc) * (d - d')
    denom = (fsc - fcc) * (d - d_dash)
    if denom <= 0:
        return FlexureResult(
            Mu_lim=mu_lim,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.OVER_REINFORCED,
            xu=xu_max,
            xu_max=xu_max,
            is_safe=False,
            errors=[E_FLEXURE_004],
        )

    asc = mu2_nmm / denom

    # 6. Calculate Total Ast
    # Ast1 (for Mu_lim)
    ast1 = calculate_ast_required(b, d, mu_lim, fck, fy)

    # Ast2 (for Mu2)
    # Ast2 * 0.87 * fy = Asc * (fsc - fcc)
    ast2 = (asc * (fsc - fcc)) / (0.87 * fy)

    ast_total = ast1 + ast2

    # 7. Check Max Steel (Cl. 26.5.1.2) - 4% bD
    ast_max = _maximum_longitudinal_area_mm2(b, d_total)
    is_safe = True
    design_errors = []

    if ast_total > ast_max:
        is_safe = False
        design_errors.append(E_FLEXURE_003)

    # Note: We should also check Asc max limit (4% bD), but usually Ast controls.
    if asc > ast_max:
        is_safe = False
        if not any(err.code == E_FLEXURE_003.code for err in design_errors):
            design_errors.append(E_FLEXURE_003)

    # Calculate Pt
    pt_provided = (ast_total * 100.0) / (b * d)

    ast_min = 0.85 * b * d / fy

    return FlexureResult(
        Mu_lim=mu_lim,
        Ast_required=ast_total,
        pt_provided=pt_provided,
        section_type=DesignSectionType.OVER_REINFORCED,  # Technically "Doubly Reinforced" is a better name, but using existing enum
        xu=xu_max,  # For doubly reinforced, we design at limiting depth
        xu_max=xu_max,
        is_safe=is_safe,
        Asc_required=asc,
        errors=design_errors,
        Ast_min=ast_min,
        Ast_max=ast_max,
        clause_refs={
            "Mu_lim": "IS 456 Cl 38.1, Annex G-1.1",
            "Ast": "IS 456 Cl 38.1, Annex G-1.1 and G-1.2",
            "Asc": "IS 456 Annex G-1.2",
            "fsc": "IS 456 Cl 38.1(e), Fig.23 representative curve; gamma_s=1.15",
            "fcc": "IS 456 Cl 38.1(c), Fig.21 at compression-bar strain; gamma_c=1.5",
            "xu_max_d": "IS 456 Table J",
            "Ast_min": "IS 456 Cl 26.5.1.1",
            "Ast_max": "IS 456 Cl 26.5.1.2",
        },
    )


def _flanged_web_root(
    bw: float,
    bf: float,
    d: float,
    Df: float,
    xu_max: float,
    fck: float,
    moment_nmm: float,
) -> tuple[float, float] | None:
    """Solve each G-2.3 branch without interpolating its rounded boundary gaps.

    With yf=a*xu+c, M=-A*xu**2+B*xu+C. The smaller root is
    2*(M-C)/(B+sqrt(B**2-4*A*(M-C))), avoiding cancellation.
    A candidate must obey its actual branch and satisfy the moment residual.
    The separate G-2.2 limiting state is handled by the caller.
    """
    boundary = Df / 0.43
    web_factor = 0.36 * fck * bw
    flange_factor = 0.45 * fck * (bf - bw)
    tolerance_nmm = max(1e-6, 1e-12 * abs(moment_nmm))
    for a, c in ((0.15, 0.65 * Df), (0.0, Df)):
        quadratic = 0.42 * web_factor + 0.5 * flange_factor * a * a
        linear = web_factor * d + flange_factor * a * (d - c)
        constant = flange_factor * c * (d - 0.5 * c)
        demand = moment_nmm - constant
        discriminant = linear * linear - 4.0 * quadratic * demand
        if demand <= 0.0 or discriminant < 0.0:
            continue
        xu = 2.0 * demand / (linear + math.sqrt(discriminant))
        if a == 0.0 and abs(xu - boundary) <= 4.0 * math.ulp(boundary):
            xu = boundary
        if not Df < xu < xu_max:
            continue
        if (a > 0.0 and xu >= boundary) or (a == 0.0 and xu < boundary):
            continue
        yf = Df if xu >= boundary else min(0.15 * xu + 0.65 * Df, Df)
        resistance = web_factor * xu * (d - 0.42 * xu)
        resistance += flange_factor * yf * (d - yf / 2.0)
        if math.isfinite(resistance) and abs(resistance - moment_nmm) <= tolerance_nmm:
            return xu, yf
    return None


@clause("38.1", "G-2.1", "G-2.2", "G-2.2.1")
def calculate_mu_lim_flanged(
    bw: float, bf: float, d: float, Df: float, fck: float, fy: float
) -> float:
    """
    Calculate limiting moment of resistance for a flanged (T/L) section.

    Args:
        bw: Web width (mm).
        bf: Flange width (mm).
        d: Effective depth (mm).
        Df: Flange thickness (mm).
        fck: Concrete compressive strength (N/mm²).
        fy: Steel yield strength (N/mm²).

    Returns:
        Limiting moment capacity (kN·m).

    Notes:
        Uses web contribution + flange contribution per IS 456 Cl. 23.1.2.

    Raises:
        ValueError: If inputs are non-finite or the flange thickness is nonpositive.
        DimensionError: If either width or the effective depth is nonpositive,
            or the effective flange is narrower than the web.
        MaterialError: If material strengths are nonpositive.

    Limitations:
        - T-beam and L-beam sections only; for rectangular sections use
          ``calculate_mu_lim`` (Cl. 38.1).
        - Flange must be in compression (sagging moment); does not handle
          hogging moment where the flange is in tension.
        - Effective flange width must be pre-computed by the caller using
          ``calculate_effective_flange_width`` (Cl. 23.1.2).
        - Does not include axial load interaction (Cl. 39.5).
        - Valid for fck ≤ 80 N/mm² (IS 456 scope).
    """
    for name, value in (("bw", bw), ("bf", bf), ("d", d), ("Df", Df), ("fy", fy)):
        require_finite_real(value, name)
    if Df <= 0:
        raise ValueError("Df must be > 0.")
    if bw <= 0 or bf < bw:
        raise DimensionError(
            "Require positive web width and flange width at least as wide as the web.",
            details={"bw": bw, "bf": bf},
            clause_ref="Annex G-2",
        )
    mu_web_knm = calculate_mu_lim(bw, d, fck, fy)
    xu_max = materials.get_xu_max_d(fy) * d

    if xu_max <= Df:
        # The whole limiting compression zone lies in the flange (G-2.1).
        return calculate_mu_lim(bf, d, fck, fy)

    # Check Df/d ratio for yf
    if (Df / d) <= 0.2:
        yf = Df
    else:
        yf = 0.15 * xu_max + 0.65 * Df
        # yf should not exceed Df
        if yf > Df:
            yf = Df

    # Flange contribution
    # C_flange = 0.45 * fck * (bf - bw) * yf
    # M_flange = C_flange * (d - yf/2)
    c_flange = 0.45 * fck * (bf - bw) * yf
    m_flange_nmm = c_flange * (d - yf / 2.0)
    m_flange_knm = m_flange_nmm / 1000000.0

    return mu_web_knm + m_flange_knm


@clause("38.1", "23.1.2", "G-2.1", "G-2.2", "G-2.2.1", "G-2.3")
def design_flanged_beam(
    bw: float,
    bf: float,
    d: float,
    Df: float,
    d_total: float,
    mu_knm: float,
    fck: float,
    fy: float,
    d_dash: float = 50.0,
) -> FlexureResult:
    """
    Design a Flanged Beam (T-Beam).
    Handles:
    1. Neutral axis in flange (Rectangular design)
    2. Neutral axis in web (Singly Reinforced T-Beam)
    3. Doubly Reinforced T-Beam (if Mu > Mu_lim_T)

    Args:
        bw: Web width (mm).
        bf: Flange width (mm).
        d: Effective depth (mm).
        Df: Flange thickness (mm).
        d_total: Overall depth (mm).
        mu_knm: Nonnegative factored sagging moment (kN·m).
        fck: Concrete compressive strength (N/mm²).
        fy: Steel yield strength (N/mm²).
        d_dash: Compression steel depth d' (mm), default 50 mm.

    Returns:
        FlexureResult with flanged beam design outputs and errors.

    Notes:
        - Uses IS 456 Cl. 23.1.2 and Cl. 38.1 limits.
        - Applies min/max steel checks and returns structured errors.

    Limitations:
        - Applicable to sagging moment (flange in compression) only; for
          hogging at supports, the flange is in tension and the section
          behaves as a rectangular beam of width bw—use
          ``design_singly_reinforced`` with b=bw.
        - Effective flange width bf must be pre-computed per Cl. 23.1.2;
          this function does not verify span or slab geometry.
        - No axial load consideration (Cl. 39.5).
        - Does not check lateral stability (Cl. 23.3).
        - Assumes monolithic construction with slab; precast composite
          sections with shear connectors are outside scope.
        - Material domain is 15–80 N/mm² concrete and 250–550 N/mm² steel.
    """
    input_errors = validate_finite_reals(
        bw=bw, bf=bf, d=d, Df=Df, d_total=d_total, mu_knm=mu_knm, d_dash=d_dash
    )
    if not input_errors:
        if bw <= 0:
            input_errors.append(E_INPUT_012)
        if bf <= 0:
            input_errors.append(E_INPUT_013)
        if d <= 0:
            input_errors.append(E_INPUT_002)
        if Df <= 0:
            input_errors.append(E_INPUT_014)
        if d_total <= 0:
            input_errors.append(E_INPUT_003a)
        if mu_knm < 0:
            input_errors.append(
                DesignError(
                    code="FLANGED_MOMENT_SCOPE_HOLD",
                    severity=Severity.ERROR,
                    message="The flanged design requires nonnegative sagging moment.",
                    field="mu_knm",
                    recovery="Use a signed section check with the web in compression for hogging.",
                )
            )
        elif not math.isfinite(mu_knm * 1_000_000.0):
            input_errors.append(
                DesignError(
                    code="E_INPUT_017",
                    severity=Severity.ERROR,
                    message="The supplied moment exceeds the supported numeric range.",
                    field="mu_knm",
                    recovery="Check the supplied demand and kN·m units.",
                )
            )

    if input_errors:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=input_errors,
        )

    if bf < bw:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=[E_INPUT_015],
        )

    if d_total <= d:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=[E_INPUT_003],
        )

    if Df >= d:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=[E_INPUT_016],
        )

    material_errors = validate_materials(fck, fy)
    if material_errors:
        return FlexureResult(
            Mu_lim=0.0,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=DesignSectionType.UNDER_REINFORCED,
            xu=0.0,
            xu_max=0.0,
            is_safe=False,
            errors=material_errors,
        )

    mu_target_nmm = mu_knm * 1000000.0
    tolerance_nmm = max(1e-6, 1e-12 * mu_target_nmm)
    xu_max = materials.get_xu_max_d(fy) * d
    mu_lim_t = calculate_mu_lim_flanged(bw, bf, d, Df, fck, fy)

    if xu_max <= Df:
        # G-2.1: the limiting concrete block remains wholly in the flange.
        if mu_knm <= mu_lim_t:
            return design_singly_reinforced(bf, d, d_total, mu_knm, fck, fy)
        rectangular = design_doubly_reinforced(bf, d, d_dash, d_total, mu_knm, fck, fy)
        # Retain the existing flanged doubly-reinforced bw*D cap; changing that
        # convention to gross T-section area is a separate qualification.
        ast_max = 0.04 * bw * d_total
        errors = list(rectangular.errors)
        over_max = max(rectangular.Ast_required, rectangular.Asc_required) > ast_max
        if over_max and not any(error.code == E_FLEXURE_003.code for error in errors):
            errors.append(E_FLEXURE_003)
        return replace(
            rectangular,
            Ast_max=ast_max,
            is_safe=rectangular.is_safe and not over_max,
            errors=errors,
        )

    # 1. Check if Neutral Axis is in Flange
    # Calculate capacity assuming xu = Df
    # M_capacity_at_Df = 0.36 fck bf Df (d - 0.42 Df)
    # Note: We use bf here because if xu <= Df, the whole width bf is in compression
    mu_capacity_at_df_nmm = 0.36 * fck * bf * Df * (d - 0.42 * Df)
    mu_capacity_at_df = mu_capacity_at_df_nmm / 1000000.0

    if mu_knm <= mu_capacity_at_df:
        # Neutral axis in flange. Design as rectangular beam with width bf
        return design_singly_reinforced(bf, d, d_total, mu_knm, fck, fy)

    # 2. Neutral Axis in Web (xu > Df)
    # Check if Doubly Reinforced T-beam is needed
    if mu_target_nmm - mu_lim_t * 1000000.0 > tolerance_nmm:
        # Doubly Reinforced T-Beam

        # Calculate Flange Contribution at Limiting Depth
        if (Df / d) <= 0.2:
            yf = Df
        else:
            yf = 0.15 * xu_max + 0.65 * Df
            if yf > Df:
                yf = Df

        c_flange = 0.45 * fck * (bf - bw) * yf
        m_flange_nmm = c_flange * (d - yf / 2.0)
        m_flange_knm = m_flange_nmm / 1000000.0

        # Remaining moment to be taken by Web (as Doubly Reinforced Rectangular)
        mu_web_target = mu_knm - m_flange_knm

        # Design Web
        web_result = design_doubly_reinforced(
            bw, d, d_dash, d_total, mu_web_target, fck, fy
        )

        # Combine results
        ast_flange = c_flange / (0.87 * fy)
        total_ast = web_result.Ast_required + ast_flange

        # Recalculate Pt based on bw (standard practice for T-beams is usually bw, but sometimes bf...
        # IS 456 Cl 26.5.1.1 refers to bw for min steel. For max steel it refers to gross area?
        # Let's stick to bw for consistency with web design, or maybe provide both?
        # For now, using bw * d for percentage is safer/conservative for shear checks etc.)
        pt_provided = (total_ast * 100.0) / (bw * d)

        # Re-check max steel for the combined T-beam steel.
        # Keep consistent with rectangular design checks: 4% of bD (bw * d_total).
        ast_max = 0.04 * bw * d_total
        is_safe = web_result.is_safe
        design_errors = list(web_result.errors)
        if total_ast > ast_max:
            is_safe = False
            if not any(err.code == E_FLEXURE_003.code for err in design_errors):
                design_errors.append(E_FLEXURE_003)
        if web_result.Asc_required > ast_max:
            is_safe = False
            if not any(err.code == E_FLEXURE_003.code for err in design_errors):
                design_errors.append(E_FLEXURE_003)

        ast_min = 0.85 * bw * d / fy

        return FlexureResult(
            Mu_lim=mu_lim_t,
            Ast_required=total_ast,
            pt_provided=pt_provided,
            section_type=DesignSectionType.OVER_REINFORCED,
            xu=xu_max,
            xu_max=xu_max,
            is_safe=is_safe,
            Asc_required=web_result.Asc_required,
            errors=design_errors,
            Ast_min=ast_min,
            Ast_max=ast_max,
            clause_refs={
                "Mu_lim": "IS 456 Cl 38.1, Annex G-1.1",
                "Ast": "IS 456 Cl 38.1, Annex G-1.1, G-1.2 and G-2.2",
                "Asc": "IS 456 Annex G-1.2 and G-2.2",
                "xu_max_d": "IS 456 Table J",
                "Ast_min": "IS 456 Cl 26.5.1.1",
                "Ast_max": "IS 456 Cl 26.5.1.2",
                "bf": "IS 456 Cl 23.1.2",
            },
        )

    # 3. Singly reinforced web state per G-2.3; G-2.2 defines its separate cap.
    at_limiting_depth = abs(mu_target_nmm - mu_lim_t * 1000000.0) <= tolerance_nmm
    if at_limiting_depth:
        xu_sol = xu_max
        if (Df / d) <= 0.2:
            yf_sol = Df
        else:
            yf_sol = min(0.15 * xu_max + 0.65 * Df, Df)
    else:
        solution = _flanged_web_root(bw, bf, d, Df, xu_max, fck, mu_target_nmm)
        if solution is None:
            return FlexureResult(
                Mu_lim=mu_lim_t,
                Ast_required=0.0,
                pt_provided=0.0,
                section_type=DesignSectionType.UNDER_REINFORCED,
                xu=0.0,
                xu_max=xu_max,
                is_safe=False,
                errors=[E_FLEXURE_005],
                clause_refs={
                    "xu": "IS 456 Annex G-2.3",
                    "Mu_lim": "IS 456 Annex G-2.2",
                },
            )
        xu_sol, yf_sol = solution

    c_total = (0.36 * fck * bw * xu_sol) + (0.45 * fck * (bf - bw) * yf_sol)
    ast_required = c_total / (0.87 * fy)

    # Check Min/Max Steel
    # Min steel: Cl 26.5.1.1 (a) for beams: As/bd = 0.85/fy. b is bw.
    ast_min = 0.85 * bw * d / fy

    design_errors = []
    if ast_required < ast_min:
        ast_final = ast_min
        design_errors.append(E_FLEXURE_002)
    else:
        ast_final = ast_required

    # Max steel: 4% of gross area. Gross area approx bw*D + (bf-bw)*Df?
    # Or just 4% bD? Code says "4 percent of the gross cross-sectional area".
    # We'll approximate gross area as bw * d_total + (bf - bw) * Df
    area_gross = (bw * d_total) + ((bf - bw) * Df)
    ast_max = 0.04 * area_gross

    is_safe = True
    if ast_final > ast_max:
        is_safe = False
        if not any(err.code == E_FLEXURE_003.code for err in design_errors):
            design_errors.append(E_FLEXURE_003)

    pt_provided = (ast_final * 100.0) / (bw * d)

    return FlexureResult(
        Mu_lim=mu_lim_t,
        Ast_required=ast_final,
        pt_provided=pt_provided,
        section_type=DesignSectionType.UNDER_REINFORCED,  # or BALANCED if close
        xu=xu_sol,
        xu_max=xu_max,
        is_safe=is_safe,
        Asc_required=0.0,
        errors=design_errors,
        Ast_min=ast_min,
        Ast_max=ast_max,
        clause_refs={
            "Mu_lim": "IS 456 Cl 38.1, Annex G-2.2",
            "Ast": (
                "IS 456 Cl 38.1, Annex G-2.2"
                if at_limiting_depth
                else "IS 456 Cl 38.1, Annex G-2.3"
            ),
            "xu": "IS 456 Annex G-2.2" if at_limiting_depth else "IS 456 Annex G-2.3",
            "xu_max_d": "IS 456 Table J",
            "Ast_min": "IS 456 Cl 26.5.1.1",
            "Ast_max": "IS 456 Cl 26.5.1.2",
            "bf": "IS 456 Cl 23.1.2",
        },
    )


def calculate_effective_depth_multilayer(
    D_mm: float,
    layers: list[tuple[float, int, float]],
) -> float:
    """Calculate effective depth for multi-layer rebar arrangement.

    The effective depth is measured from the compression face to the
    centroid of the tension reinforcement group.

    d = D - (Σ Asi × di) / (Σ Asi)

    where di is the distance from bottom face for each layer.

    Args:
        D_mm: Overall beam depth (mm).
        layers: List of (bar_dia_mm, count, distance_from_bottom_mm) tuples.
            Each layer has a positive diameter, a positive integer count,
            and a centre from the bottom at or above zero and below D_mm.

    Returns:
        Effective depth (mm).

    Raises:
        ValueError: If the overall depth or a layer is invalid.
    """
    if require_finite_real(D_mm, "D_mm") <= 0:
        raise ValueError("D_mm must be > 0.")
    if not layers:
        raise ValueError("At least one rebar layer required")

    total_area = 0.0
    weighted_dist = 0.0
    for bar_dia, count, dist in layers:
        if require_finite_real(bar_dia, "bar_dia_mm") <= 0:
            raise ValueError("bar_dia_mm must be > 0.")
        if isinstance(count, bool) or not isinstance(count, Integral) or count <= 0:
            raise ValueError(
                "Total reinforcement area must be positive. Each layer needs a positive integer count."
            )
        if not 0 <= require_finite_real(dist, "distance_from_bottom_mm") < D_mm:
            raise ValueError(
                "Effective depth must be positive. Each layer centre must be within the section depth."
            )
        # IS 456: area of circular bar = π/4 × d²
        area = count * math.pi / 4 * bar_dia**2
        total_area += area
        weighted_dist += area * dist

    if total_area <= 0:
        raise ValueError("Total reinforcement area must be positive")

    centroid = weighted_dist / total_area
    d = D_mm - centroid

    if d <= 0:
        raise ValueError(
            f"Effective depth must be positive: D={D_mm}mm, "
            f"centroid from bottom={centroid:.1f}mm"
        )

    return d
