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
from structural_lib.codes.is456.common.reinforcement import (
    max_steel_area,
    min_steel_area,
)
from structural_lib.codes.is456.common.stress_blocks import (
    beam_concrete_block,
    calculate_ast_from_rectangular_stress_block,
)
from structural_lib.codes.is456.common.supplied_flexure import OppositeLayer
from structural_lib.codes.is456.section_materials import flexural_strain_limit
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.constants import GAMMA_S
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


@clause("38.1", "38.1.1")
def calculate_mu_lim(b: float, d: float, fck: float, fy: float) -> float:
    """
    Calculate limiting moment of resistance for a rectangular section.

    This hand limit uses the tabulated ratio. Beam design also enforces
    the unrounded tensile strain at failure and reports its own Mu_lim.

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
        ValueError: For nonfinite inputs or positive strengths outside
            fck 15–80 or fy 250–550 N/mm².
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
        - Uses short-term xu_max/d ratios (Cl. 38.1); does not apply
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

    errors = validate_materials(fck, fy)
    if errors:
        raise ValueError(errors[0].message)
    xu_max_d = materials.get_xu_max_d(fy)

    # IS 456 Cl. 38.1: Mu_lim = 0.36 * (xu_max/d) * (1 - 0.42 * (xu_max/d)) * b * d^2 * fck
    k = 0.36 * xu_max_d * (1 - 0.42 * xu_max_d)

    mu_lim_nmm = k * fck * b * d * d

    return mu_lim_nmm / 1_000_000.0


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
        ValueError: For nonfinite inputs or positive strengths outside
            fck 15–80 or fy 250–550 N/mm².
        DimensionError: If b or d <= 0
        MaterialError: If fck or fy <= 0

    Notes:
        Hand calculation with 0.87fy and the tabulated axis limit. For
        ideal layers use design_singly_reinforced or design_doubly_reinforced.
        Check actual bars independently at their supplied depths.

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


def _area_limit_errors(ast: float, asc: float, maximum: float) -> list[DesignError]:
    """Keep the failing group visible when the caller changes the area basis."""
    errors = [E_FLEXURE_003] if ast > maximum else []
    if asc > maximum:
        errors.append(
            replace(
                E_FLEXURE_003,
                field="Asc",
                message="Asc exceeds the maximum compression reinforcement area (4% limit).",
                clause="Cl. 26.5.1.2",
            )
        )
    return errors


def _rejected(errors: list[DesignError]) -> FlexureResult:
    return FlexureResult(
        Mu_lim=0.0,
        Ast_required=0.0,
        pt_provided=0.0,
        section_type=DesignSectionType.UNDER_REINFORCED,
        xu=0.0,
        xu_max=0.0,
        is_safe=False,
        errors=errors,
    )


def _minimum_steel_axis(
    bw: float,
    bf: float,
    df: float,
    fck: float,
    tension_n: float,
) -> float | None:
    """Invert the piecewise linear concrete force for a minimum-area layer."""
    x = tension_n / (0.36 * fck * bf)
    if bf == bw or x <= df:
        return x
    web = 0.36 * fck * bw
    flange = 0.45 * fck * (bf - bw)
    x = (tension_n - flange * 0.65 * df) / (web + flange * 0.15)
    if x < df / 0.43:
        return x
    x = (tension_n - flange * df) / web
    return x if x >= df / 0.43 else None


def _size_section(
    bw: float,
    bf: float,
    df: float,
    d: float,
    d_total: float,
    mu_knm: float,
    fck: float,
    fy: float,
    d_dash: float | None,
) -> FlexureResult:
    """Size one ideal tension layer and, when needed, one developed opposite row.

    At the governing depth the tension steel has reached the Fig. 23
    plateau. Less steel moves the axis toward the compression face, so
    the same plateau applies throughout the admissible singly reinforced
    range. Actual bars at different depths still need a separate check.
    """
    demand = abs(mu_knm) * 1e6
    _, strain_depth = flexural_strain_limit(d, fy)
    limit = min(materials.get_xu_max_d(fy) * d, strain_depth)
    force, capacity = beam_concrete_block(bw, bf, df, d, limit, fck)
    ast_max = max_steel_area(bw, d_total)
    if errors := validate_finite_reals(mu_knm=demand, Mu_lim=capacity, Ast_max=ast_max):
        return _rejected(errors)

    def unavailable(error: DesignError) -> FlexureResult:
        gap = error == E_FLEXURE_005
        return FlexureResult(
            Mu_lim=capacity / 1e6,
            Ast_required=0.0,
            pt_provided=0.0,
            section_type=(
                DesignSectionType.UNDER_REINFORCED
                if gap
                else DesignSectionType.OVER_REINFORCED
            ),
            xu=0.0 if gap else xu,
            xu_max=limit,
            is_safe=False,
            errors=[error],
            clause_refs={"xu": "IS 456 Annex G-2.3"} if gap else {},
        )

    # G-2.2 can govern in a narrow band around the rounded 0.43 cutoff.
    # Locate its actual G-2.3 equilibrium before adding a steel couple.
    xu = limit
    if bf > bw and df < limit:
        hand_cap = calculate_mu_lim_flanged(bw, bf, d, df, fck, fy) * 1e6
        if hand_cap < capacity - 8 * math.ulp(capacity):
            capacity = hand_cap
            if demand >= capacity - 8 * math.ulp(capacity):
                root = _flanged_web_root(bw, bf, d, df, limit, fck, capacity)
                if root is None:
                    return unavailable(E_FLEXURE_005)
                xu = root
                force, _ = beam_concrete_block(bw, bf, df, d, xu, fck)

    fyd = fy / GAMMA_S
    ast_min = min_steel_area(bw, d, fy)
    asc = 0.0
    errors = []
    extra = demand - capacity
    # kN m to N mm and the concrete resultant can round in opposite directions.
    if extra > 8 * math.ulp(capacity):
        if d_dash is None:
            return unavailable(E_FLEXURE_001)
        if d_dash >= xu:
            return unavailable(E_FLEXURE_004)
        # The opposite row displaces concrete at its own strain. The
        # required extra couple acts between the two steel centroids.
        net_stress = OppositeLayer(1.0, d_dash).response(xu, fck, fy)[3]
        if net_stress <= 0:
            return unavailable(E_FLEXURE_004)
        couple_force = extra / (d - d_dash)
        asc = couple_force / net_stress
        force += couple_force
    elif extra < -8 * math.ulp(capacity):
        # G-2.1 includes x = Df. Force is continuous there, but the
        # rounded G-2.3 lever arm jumps. Resolve arithmetic equality
        # before selecting a branch, never across a real moment gap.
        edge = 0.36 * fck * bf * df * (d - 0.42 * df)
        if bf > bw and abs(demand - edge) <= 8 * math.ulp(edge):
            xu = df
        elif bf == bw or demand < edge:
            # Smaller root of M = C(d - 0.42x), rationalised for small M.
            q = demand / (0.36 * fck * bf)
            xu = 2.0 * q / (d + math.sqrt(d * d - 1.68 * q))
        else:
            root = _flanged_web_root(bw, bf, d, df, limit, fck, demand)
            if root is None:
                return unavailable(E_FLEXURE_005)
            xu = root
        force, _ = beam_concrete_block(bw, bf, df, d, xu, fck)

    ast = force / fyd
    if ast < ast_min:
        ast = ast_min
        axis = _minimum_steel_axis(bw, bf, df, fck, ast * fyd)
        if axis is None:
            return unavailable(E_FLEXURE_005)
        xu = axis
        errors.append(E_FLEXURE_002)
    # Preserve equality at the 4% ceiling through floating-point inversion.
    if abs(ast - ast_max) <= 8 * math.ulp(ast_max):
        ast = ast_max
    if abs(asc - ast_max) <= 8 * math.ulp(ast_max):
        asc = ast_max
    limits = _area_limit_errors(ast, asc, ast_max)
    refs = {
        "Mu_lim": "IS 456 Cl 38.1, Annex G-1.1",
        "Ast": "IS 456 Cl 38.1, Annex G-1.1",
        "tension_stress": "IS 456 Cl 38.1(e), Fig.23, fy/1.15",
        "xu_max_d": "IS 456 Cl 38.1(f), limiting depth and minimum strain",
        "Ast_min": "IS 456 Cl 26.5.1.1",
        "Ast_max": "IS 456 Cl 26.5.1.1(b) and 26.5.1.2",
    }
    if bf > bw:
        refs["bf"] = "IS 456 Cl 23.1.2"
        refs["Mu_lim"] = "IS 456 Cl 38.1, Annex G-2.1 to G-2.3"
        refs["xu"] = "IS 456 Annex G-2.1" if xu <= df else "IS 456 Annex G-2.3"
        refs["Ast"] = refs["xu"]
    if asc:
        refs["Ast"] += " and G-1.2"
        refs["Asc"] = "IS 456 Annex G-1.2"
        refs["fsc"] = "IS 456 Cl 38.1(e), Fig.23 representative curve; gamma_s=1.15"
        refs["fcc"] = "IS 456 Cl 38.1(c), Fig.21 at compression-bar strain; gamma_c=1.5"
    return FlexureResult(
        Mu_lim=capacity / 1e6,
        Ast_required=ast,
        Asc_required=asc,
        pt_provided=100.0 * ast / (bw * d),
        section_type=(
            DesignSectionType.OVER_REINFORCED
            if asc
            else DesignSectionType.UNDER_REINFORCED
        ),
        xu=xu,
        xu_max=limit,
        is_safe=not limits,
        errors=errors + limits,
        Ast_min=ast_min,
        Ast_max=ast_max,
        clause_refs=refs,
    )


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
        - Applies min steel (Cl. 26.5.1.1) and max steel (Cl. 26.5.1.1(b)) checks.
        - Uses fy/1.15 and checks the limiting tension strain. The raw
          0.87fy hand calculation is available via calculate_ast_required.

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
    errors = validate_dimensions(b, d, d_total)
    errors.extend(validate_finite_real(mu_knm, "mu_knm"))
    errors = errors or validate_materials(fck, fy)
    if errors:
        return _rejected(errors)
    return _size_section(b, b, 0.0, d, d_total, mu_knm, fck, fy, None)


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
        - Uses the lesser of the tabulated and strain-compatible limiting depths.
        - Tension steel is sized at fy/1.15. Verify the actual bars separately.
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
    errors = validate_dimensions(b, d, d_total)
    errors.extend(validate_finite_reals(mu_knm=mu_knm, d_dash=d_dash))
    errors = errors or validate_materials(fck, fy)
    if errors:
        return _rejected(errors)
    if d_dash <= 0:
        return _rejected([E_INPUT_010])
    return _size_section(b, b, 0.0, d, d_total, mu_knm, fck, fy, d_dash)


def _flanged_web_root(
    bw: float,
    bf: float,
    d: float,
    Df: float,
    xu_max: float,
    fck: float,
    moment_nmm: float,
) -> float | None:
    """Solve each G-2.3 branch without interpolating its rounded boundary gaps.

    With yf=a*xu+c, M=-A*xu**2+B*xu+C. The smaller root is
    2*(M-C)/(B+sqrt(B**2-4*A*(M-C))), avoiding cancellation.
    A candidate must obey its actual branch and satisfy the moment residual.
    The caller handles the limiting state.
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
        _, resistance = beam_concrete_block(bw, bf, Df, d, xu, fck)
        if math.isfinite(resistance) and abs(resistance - moment_nmm) <= tolerance_nmm:
            return xu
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
        Hand limit per G-2.2. Beam design additionally checks the strain
        limit and the actual G-2.3 block at the governing depth.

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
        - Uses bw for steel limits and steel percentage. The compression
          block depends on the actual neutral-axis depth, including at the limit.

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
        return _rejected(input_errors)
    if bf < bw:
        return _rejected([E_INPUT_015])
    if d_total <= d:
        return _rejected([E_INPUT_003])
    if Df >= d:
        return _rejected([E_INPUT_016])
    if d_dash <= 0:
        return _rejected([E_INPUT_010])
    if errors := validate_materials(fck, fy):
        return _rejected(errors)
    return _size_section(bw, bf, Df, d, d_total, mu_knm, fck, fy, d_dash)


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
