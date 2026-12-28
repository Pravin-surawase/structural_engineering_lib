# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       uniaxial
Description:  Short column design under uniaxial bending per IS 456:2000 Cl 39.5.
Traceability: Functions are decorated with @clause for IS 456 clause references.

Implements:
- P-M interaction envelope generation (Cl 39.5)
- Short column uniaxial bending capacity check
- Radial utilization ratio for (Pu, Mu) against the interaction envelope

References:
    IS 456:2000, Cl. 39.5
    IS 456:2000, Cl. 38.1(c), Fig. 21, Cl. 39.1
    Pillai & Menon, "Reinforced Concrete Design", 3rd Ed.
"""

from __future__ import annotations

import math
import warnings as _warnings_mod
from numbers import Integral

from structural_lib.codes.is456.column._common import (
    _material_warnings,
    _require_finite_column_value,
)
from structural_lib.codes.is456.column._strain_compatibility import (
    COLUMN_SECTION_METHOD,
    concrete_stress_at_strain,
    extreme_compression_strain,
    rectangular_concrete_resultants,
)
from structural_lib.codes.is456.column.axial import (
    classify_column,
    min_eccentricity,
    require_unsupported_length,
    short_axial_capacity,
)
from structural_lib.codes.is456.common.constants import (
    COLUMN_AXIAL_EMIN_FACTOR,
    EPSILON_CU,
)
from structural_lib.codes.is456.common.validation import validate_material_grades
from structural_lib.codes.is456.section_materials import (
    section_steel_stress,
    steel_plateau_strain,
)
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.data_types import (
    ColumnClassification,
    ColumnUniaxialResult,
    PMInteractionResult,
)
from structural_lib.core.errors import (
    CalculationError,
    DimensionError,
)

__all__ = [
    "design_short_column_uniaxial",
    "pm_interaction_curve",
]


# Only for round-off in solved dimensionless ratios, never display rounding.
_RATIO_ROUNDOFF = 1e-12


def _pm_envelope_point(
    xu: float,
    b_mm: float,
    D_mm: float,
    fck: float,
    fy: float,
    Asc_half_mm2: float,
    d_prime_mm: float,
) -> tuple[float, float]:
    """Compute one (Pu, Mu) point on the P-M interaction envelope.

    Forces and moments are returned in kN and kNm respectively.

    Args:
        xu: Neutral axis depth from compression face (mm).
        b_mm: Column width (mm).
        D_mm: Column depth in bending direction (mm).
        fck: Concrete strength (N/mm2).
        fy: Steel yield strength (N/mm2).
        Asc_half_mm2: Area of steel on ONE face (mm2).
        d_prime_mm: Cover to centroid of steel from nearest face (mm).

    Returns:
        (Pu_kN, Mu_kNm) -- one point on the interaction envelope.
    """
    if xu <= 0 or math.isnan(xu):
        raise ValueError("Neutral-axis depth must be positive.")
    d_eff = D_mm - d_prime_mm  # Depth to tension steel centroid

    # IS 456 Cl. 38.1(c), Fig. 21, 39.1: one consistent integrated design curve.
    Cc_N, Mc_Nmm = rectangular_concrete_resultants(xu, b_mm, D_mm, fck)

    # Preserve the prescribed strain plane even when both rows are in tension.
    eps_max = extreme_compression_strain(xu, D_mm)
    eps_sc = eps_max * (1.0 - d_prime_mm / xu)
    eps_st = eps_max * (1.0 - d_eff / xu)

    f_sc = section_steel_stress(eps_sc, fy)
    # The gross concrete integral includes the bar area: subtract its local stress.
    f_sc_net = f_sc - concrete_stress_at_strain(eps_sc, fck)
    F_sc_N = f_sc_net * Asc_half_mm2

    f_st = section_steel_stress(eps_st, fy)
    f_st_net = f_st - concrete_stress_at_strain(eps_st, fck)
    F_st_N = f_st_net * Asc_half_mm2

    # --- Axial force: Pu = Cc + F_sc + F_st ---
    Pu_N = Cc_N + F_sc_N + F_st_N

    # --- Moment about centroid (D/2 from comp. face) ---
    mid = D_mm / 2.0
    Mu_Nmm = Mc_Nmm + F_sc_N * (mid - d_prime_mm) + F_st_N * (mid - d_eff)

    # Convert to kN, kNm
    Pu_kN = Pu_N / 1000.0
    Mu_kNm = Mu_Nmm / 1e6

    return Pu_kN, Mu_kNm


def _equilibrium_capacity(
    b_mm: float,
    D_mm: float,
    fck: float,
    fy: float,
    Asc_mm2: float,
    d_prime_mm: float,
    *,
    axial_kn: float,
    limit_kn: float,
    ray_moment_knm: float | None = None,
) -> tuple[float, float]:
    """Solve a validated symmetric section at fixed P or along a load ray.

    Use u = xu/(D+xu) to bracket all positive depths. The limits are two
    tensile rows and uniform compression. At fixed P solve N=P. On a ray
    solve N*Mu=M*Pu, stopping first at the nominal design ceiling if it
    governs. The ceiling limits admissible loads, not the raw strain plane.
    """
    if ray_moment_knm == 0.0 and axial_kn > 0.0:
        return limit_kn, 0.0
    # With zero axial load, pure bending is just a fixed-P solve at zero.
    if axial_kn == 0.0:
        ray_moment_knm = None
    if ray_moment_knm is not None:
        scale_knm = max(ray_moment_knm, axial_kn * D_mm / 1000.0)
        p_weight = ray_moment_knm / scale_knm
        m_weight = axial_kn / scale_knm

    lo, hi = 0.0, 1.0
    for _ in range(64):
        u = (lo + hi) / 2.0
        if u == lo or u == hi:
            break
        p, m = _pm_envelope_point(
            D_mm * u / (1.0 - u), b_mm, D_mm, fck, fy, Asc_mm2 / 2, d_prime_mm
        )
        residual_kn = p - axial_kn
        if ray_moment_knm is not None:
            ray_kn = p * p_weight - m * m_weight
            residual_kn = max(p - limit_kn, ray_kn)
        if abs(residual_kn) <= 1e-14 * limit_kn:
            if not math.isfinite(m) or m <= 0.0:
                break
            if ray_moment_knm is None:
                return axial_kn, m
            if p - limit_kn >= ray_kn or p >= limit_kn:
                return limit_kn, limit_kn * (p_weight / m_weight)
            return m * m_weight / p_weight, m
        if residual_kn < 0.0:
            lo = u
        else:
            hi = u
    raise CalculationError(
        "No equilibrated P-M capacity found for the section.",
        details={"Pu_kN": axial_kn, "Mu_kNm": ray_moment_knm, "limit_kN": limit_kn},
        clause_ref="Cl. 39.5",
    )


@clause("39.5")
def design_short_column_uniaxial(
    Pu_kN: float,
    Mu_kNm: float,
    b_mm: float,
    D_mm: float,
    le_mm: float,
    fck: float,
    fy: float,
    Asc_mm2: float,
    d_prime_mm: float,
    l_unsupported_mm: float | None = None,
) -> ColumnUniaxialResult:
    """Check short column under uniaxial bending per IS 456 Cl 39.5.

    Solves section equilibrium on the applied load ray, limited by the
    nominal axial ceiling of the design envelope. For zero load the two
    capacities are the separate pure axial and pure bending intercepts.

    Reinforcement is assumed symmetrical: Asc_mm2 / 2 on each face, placed
    at d_prime_mm from the nearest face.

    Args:
        Pu_kN: Applied factored axial load (kN). Must be >= 0.
        Mu_kNm: Applied factored moment about the bending axis (kNm).
            Must be >= 0 (sign convention: always positive).
        b_mm: Column width perpendicular to bending axis (mm). Must be > 0.
        D_mm: Column depth in the direction of bending (mm). Must be > 0.
        le_mm: Effective length of column (mm). Must be > 0.
        fck: Characteristic compressive strength of concrete (N/mm2).
            IS 456 range: 15-80.
        fy: Characteristic yield strength of steel (N/mm2).
            IS 456 range: 250-550.
        Asc_mm2: Total area of longitudinal reinforcement (mm2).
            Must be 0.8–4.0% of the gross section and is assumed
            symmetrically placed (half on each face).
        d_prime_mm: Distance from nearest face to centroid of steel (mm).
            Must be > 0 and < D_mm / 2.
        l_unsupported_mm: Unsupported length (mm) for minimum eccentricity
            computation per Cl 25.4. If None, minimum eccentricity check
            is skipped.

    Returns:
        ColumnUniaxialResult with capacity, utilization, and safety status.

    Raises:
        DimensionError: If geometric dimensions are invalid.
        MaterialError: If material properties are out of range.
        CalculationError: If numerical issues are encountered.

    References:
        IS 456:2000, Cl. 39.5 (P-M interaction)
        IS 456:2000, Cl. 25.4 (minimum eccentricity)
        IS 456:2000, Cl. 25.1.2 (column classification)
        IS 456:2000 Fig. 21 integrated design curve and Cl. 39.1 strain domain

    Limitations:
        - Short columns only (le/D < 12 per Cl. 25.1.2); if the column
          is slender about either axis, is_safe is false. Additional
          moment due to P-delta is NOT applied—use the ``long_column``
          module (Cl. 39.7) for slender columns.
        - Rectangular sections only; circular column interaction curves
          require a different stress-block integration.
        - Uniaxial bending only (moment about one axis); for biaxial
          bending use the ``biaxial`` module (Cl. 39.6, Bresler's
          equation).
        - Symmetrical reinforcement assumed (Asc/2 on each face); for
          asymmetric steel layouts, the interaction curve must be
          generated separately.
        - Two layers of steel only (tension face + compression face);
          intermediate bars along the depth are not considered.
        - Supported grades are 15–80 N/mm² concrete and 250–550 N/mm² steel.
          Above M60 verify the design parameters per Table 2, Note 2.
    """
    # ===========================================================
    # 1. Input validation
    # ===========================================================
    for name, value, clause_ref in (
        ("b_mm", b_mm, "Cl. 39.5"),
        ("D_mm", D_mm, "Cl. 39.5"),
        ("le_mm", le_mm, "Cl. 25.1.2"),
        ("d_prime_mm", d_prime_mm, "Cl. 26.4"),
        ("Pu_kN", Pu_kN, "Cl. 39.5"),
        ("Mu_kNm", Mu_kNm, "Cl. 39.5"),
        ("Asc_mm2", Asc_mm2, "Cl. 26.5.3.1"),
    ):
        _require_finite_column_value(name, value, DimensionError, clause_ref)
    if l_unsupported_mm is not None:
        _require_finite_column_value(
            "l_unsupported_mm",
            l_unsupported_mm,
            DimensionError,
            "Cl. 25.4",
        )
    validate_material_grades(fck, fy, clause_ref="Cl. 39.5")
    warnings = _material_warnings(fck)

    # --- Dimensions ---
    if b_mm <= 0:
        raise DimensionError(
            f"Column width b_mm must be > 0, got {b_mm}",
            details={"b_mm": b_mm},
            clause_ref="Cl. 39.5",
        )
    if D_mm <= 0:
        raise DimensionError(
            f"Column depth D_mm must be > 0, got {D_mm}",
            details={"D_mm": D_mm},
            clause_ref="Cl. 39.5",
        )
    if b_mm < 200:
        _warnings_mod.warn(
            f"Column width b_mm={b_mm}mm is below recommended minimum 200mm. "
            "Impractically small column sections may not be constructible.",
            stacklevel=2,
        )
    if D_mm < 200:
        _warnings_mod.warn(
            f"Column depth D_mm={D_mm}mm is below recommended minimum 200mm. "
            "Impractically small column sections may not be constructible.",
            stacklevel=2,
        )
    if le_mm <= 0:
        raise DimensionError(
            f"Effective length le_mm must be > 0, got {le_mm}",
            details={"le_mm": le_mm},
            clause_ref="Cl. 25.1.2",
        )
    if d_prime_mm <= 0 or d_prime_mm >= D_mm / 2.0:
        raise DimensionError(
            f"Cover d_prime_mm must be > 0 and < D/2={D_mm / 2.0}, got {d_prime_mm}",
            details={"d_prime_mm": d_prime_mm, "D_mm": D_mm},
            clause_ref="Cl. 26.4",
        )

    # --- Loads ---
    if Pu_kN < 0:
        raise DimensionError(
            f"Axial load Pu_kN must be >= 0 for compression member, got {Pu_kN}",
            details={"Pu_kN": Pu_kN},
            clause_ref="Cl. 39.5",
        )
    if Mu_kNm < 0:
        raise DimensionError(
            f"Moment Mu_kNm must be >= 0, got {Mu_kNm}",
            details={"Mu_kNm": Mu_kNm},
            clause_ref="Cl. 39.5",
        )

    # --- Steel area ---
    Ag_mm2 = b_mm * D_mm
    if Asc_mm2 < 0:
        raise DimensionError(
            f"Total steel area Asc_mm2 must be >= 0, got {Asc_mm2}",
            details={"Asc_mm2": Asc_mm2},
            clause_ref="Cl. 26.5.3.1",
        )
    limit_kn = short_axial_capacity(fck, fy, Ag_mm2, Asc_mm2).Pu_kN

    # ===========================================================
    # 2. Column classification
    # ===========================================================
    if l_unsupported_mm is not None:
        require_unsupported_length(l_unsupported_mm, b_mm, D_mm)
    # A single supplied effective length applies in both planes. A strong-axis
    # section result cannot clear an unchecked slender weak axis.
    classification = classify_column(le_mm, min(b_mm, D_mm))
    if classification == ColumnClassification.SLENDER:
        warnings.append(
            "Column classified as slender on at least one axis. "
            "Additional moment per Cl 39.7 required. "
            "This function does NOT apply the slenderness moment."
        )

    # ===========================================================
    # 3. Eccentricity and minimum eccentricity check
    # ===========================================================
    e_min_mm: float | None = None
    Mu_design_kNm = Mu_kNm

    if l_unsupported_mm is not None:
        # IS 456 Cl 25.4: e_min = max(l/500 + D/30, 20)
        e_min_mm = min_eccentricity(l_unsupported_mm, D_mm)
        # IS 456 Cl 25.4: minimum design moment = Pu * e_min
        Mu_emin_kNm = Pu_kN * e_min_mm / 1000.0
        if Mu_design_kNm < Mu_emin_kNm:
            Mu_design_kNm = Mu_emin_kNm
            warnings.append(
                f"Applied moment amplified from {Mu_kNm:.2f} to "
                f"{Mu_design_kNm:.2f} kNm to satisfy "
                f"e_min={e_min_mm:.1f}mm per Cl 25.4"
            )

    # Compute actual eccentricity
    if Pu_kN == 0:
        # Pure bending case
        eccentricity_mm = float("inf")
    else:
        # IS 456: e = M / P (kNm / kN = m, multiply by 1000 for mm)
        eccentricity_mm = Mu_design_kNm / Pu_kN * 1000.0

    # Small eccentricity warning
    if (
        math.isfinite(eccentricity_mm)
        and eccentricity_mm < COLUMN_AXIAL_EMIN_FACTOR * D_mm
    ):
        warnings.append(
            f"Eccentricity {eccentricity_mm:.1f}mm < "
            f"0.05*D={COLUMN_AXIAL_EMIN_FACTOR * D_mm:.1f}mm. "
            "Pure axial formula (Cl 39.3) may be more appropriate."
        )

    # ===========================================================
    # 4. Check the actual design ray before presentation rounding.
    # ===========================================================
    best_P_cap, best_M_cap = _equilibrium_capacity(
        b_mm,
        D_mm,
        fck,
        fy,
        Asc_mm2,
        d_prime_mm,
        axial_kn=Pu_kN,
        limit_kn=limit_kn,
        ray_moment_knm=Mu_design_kNm,
    )
    if Pu_kN == 0.0 and Mu_design_kNm == 0.0:
        best_P_cap = limit_kn
        eccentricity_mm = 0.0
        utilization = 0.0
    elif Pu_kN * D_mm / 1000.0 >= Mu_design_kNm:
        utilization = Pu_kN / best_P_cap
    else:
        utilization = Mu_design_kNm / best_M_cap

    utilization_ratio = round(utilization, 4)
    section_ok = Pu_kN <= limit_kn and utilization <= 1.0 + _RATIO_ROUNDOFF
    is_safe = section_ok and classification == ColumnClassification.SHORT

    # Determine governing check description
    if Pu_kN == 0.0 and Mu_design_kNm == 0.0 and is_safe:
        governing = "No load applied"
    elif not section_ok:
        governing = "P-M interaction envelope exceeded (Cl 39.5)"
    elif classification == ColumnClassification.SLENDER:
        governing = "Slenderness: additional moment not applied (Cl 39.7)"
    elif e_min_mm is not None and Mu_kNm < Pu_kN * e_min_mm / 1000.0:
        governing = "Minimum eccentricity governs (Cl 25.4)"
    else:
        governing = "P-M interaction check (Cl 39.5)"

    eccentricity_out = (
        round(eccentricity_mm, 1) if math.isfinite(eccentricity_mm) else eccentricity_mm
    )

    return ColumnUniaxialResult(
        Pu_kN=Pu_kN,
        Mu_kNm=Mu_design_kNm,
        Pu_cap_kN=round(best_P_cap, 2),
        Mu_cap_kNm=round(abs(best_M_cap), 2),
        utilization_ratio=utilization_ratio,
        eccentricity_mm=eccentricity_out,
        e_min_mm=round(e_min_mm, 1) if e_min_mm is not None else None,
        is_safe=is_safe,
        classification=classification,
        governing_check=governing,
        clause_ref="Cl. 39.5",
        warnings=tuple(warnings),
        method=COLUMN_SECTION_METHOD,
    )


# ---------------------------------------------------------------------------
# P-M interaction curve generation
# ---------------------------------------------------------------------------


@clause("39.5")
def pm_interaction_curve(
    b_mm: float,
    D_mm: float,
    fck: float,
    fy: float,
    Asc_mm2: float,
    d_prime_mm: float,
    n_points: int = 50,
) -> PMInteractionResult:
    """Generate the P-M interaction curve for a rectangular column section.

    Sweeps the neutral axis depth from near-zero to 3×D to produce
    (Pu, Mu) envelope points. Also computes the pure axial capacity,
    balanced point, and pure bending intercept. Samples are for plotting.
    Strength checks and the zero-force intercept are independent of n_points.

    Reinforcement is assumed symmetrical: Asc_mm2 / 2 on each face,
    placed at d_prime_mm from the nearest face.

    Args:
        b_mm: Column width perpendicular to bending axis (mm). Must be > 0.
        D_mm: Column depth in the direction of bending (mm). Must be > 0.
        fck: Characteristic compressive strength of concrete (N/mm²).
            IS 456 range: 15–80.
        fy: Characteristic yield strength of steel (N/mm²).
            IS 456 range: 250–550.
        Asc_mm2: Total area of longitudinal reinforcement (mm²).
            Must be 0.8–4.0% of the gross section.
        d_prime_mm: Distance from nearest face to centroid of steel (mm).
            Must be > 0 and < D_mm / 2.
        n_points: Number of envelope points to generate (default 50).
            Must be >= 10.

    Returns:
        PMInteractionResult with envelope points and key capacities.

    Raises:
        DimensionError: If geometric dimensions are invalid.
        MaterialError: If material properties are out of range.

    References:
        IS 456:2000, Cl. 39.5 (P-M interaction)
        IS 456:2000, Cl. 39.3 (pure axial capacity)
        IS 456:2000 Fig. 21 integrated design curve and Cl. 39.1 strain domain

    Limitations:
        - Rectangular sections only; circular columns require polar
          integration of the stress block.
        - Symmetrical reinforcement assumed (Asc/2 on each face);
          asymmetric arrangements produce a different envelope.
        - Two layers of steel only (tension + compression face);
          intermediate bars along the depth are not modelled.
        - Does not include slenderness effects; the envelope is for
          the cross-section only—P-delta amplification for slender
          columns must be applied externally (Cl. 39.7).
        - The low-depth samples can have negative axial force around
          the zero-axial crossing. They do not define a complete tension envelope.
        - Supported grades are 15–80 N/mm² concrete and 250–550 N/mm² steel.
          Above M60 verify the design parameters per Table 2, Note 2.
    """
    # ===========================================================
    # 1. Input validation
    # ===========================================================
    for name, value in (
        ("b_mm", b_mm),
        ("D_mm", D_mm),
        ("Asc_mm2", Asc_mm2),
        ("d_prime_mm", d_prime_mm),
    ):
        _require_finite_column_value(name, value, DimensionError, "Cl. 39.5")
    validate_material_grades(fck, fy, clause_ref="Cl. 39.5")
    warnings = _material_warnings(fck)

    # --- Dimensions ---
    if b_mm <= 0:
        raise DimensionError(
            f"Column width b_mm must be > 0, got {b_mm}",
            details={"b_mm": b_mm},
            clause_ref="Cl. 39.5",
        )
    if D_mm <= 0:
        raise DimensionError(
            f"Column depth D_mm must be > 0, got {D_mm}",
            details={"D_mm": D_mm},
            clause_ref="Cl. 39.5",
        )
    if d_prime_mm <= 0 or d_prime_mm >= D_mm / 2.0:
        raise DimensionError(
            f"Cover d_prime_mm must be > 0 and < D/2={D_mm / 2.0}, got {d_prime_mm}",
            details={"d_prime_mm": d_prime_mm, "D_mm": D_mm},
            clause_ref="Cl. 26.4",
        )

    # --- Steel area ---
    if Asc_mm2 <= 0:
        raise DimensionError(
            f"Total steel area Asc_mm2 must be > 0, got {Asc_mm2}",
            details={"Asc_mm2": Asc_mm2},
            clause_ref="Cl. 26.5.3.1",
        )
    Ag_mm2 = b_mm * D_mm
    Pu_0_kN = short_axial_capacity(fck, fy, Ag_mm2, Asc_mm2).Pu_kN

    # --- n_points ---
    if (
        isinstance(n_points, bool)
        or not isinstance(n_points, Integral)
        or n_points < 10
    ):
        raise ValueError(f"n_points must be an integer >= 10, got {n_points}")
    n_points = int(n_points)

    # ===========================================================
    # 2. Generate P-M interaction envelope
    # ===========================================================
    # IS 456 Cl 39.5: sweep xu from near-zero to 3*D
    Asc_half = Asc_mm2 / 2.0
    xu_min = 0.01 * D_mm
    xu_max_sweep = 3.0 * D_mm

    envelope_P: list[float] = []
    envelope_M: list[float] = []

    for i in range(n_points + 1):
        xu = xu_min + (xu_max_sweep - xu_min) * i / n_points
        p_pt, m_pt = _pm_envelope_point(xu, b_mm, D_mm, fck, fy, Asc_half, d_prime_mm)
        envelope_P.append(p_pt)
        # IS 456 Cl 39.5: moment is always positive (absolute)
        envelope_M.append(abs(m_pt))

    # ===========================================================
    # 3. Retain the historical plotting convention at the nominal cap.
    # ===========================================================
    for i in range(len(envelope_P)):
        if envelope_P[i] > Pu_0_kN:
            envelope_P[i] = Pu_0_kN
            envelope_M[i] = 0.0

    # Ensure pure axial point (Pu_0, 0) is included
    if not envelope_P or envelope_P[-1] != Pu_0_kN or envelope_M[-1] != 0.0:
        envelope_P.append(Pu_0_kN)
        envelope_M.append(0.0)

    # ===========================================================
    # 4. Balanced point detection
    # ===========================================================
    # Balance here means first attainment of the Fig. 23 design plateau.
    # The flexural strain limit and Cl. 39.7.1.1 Pb have different definitions.
    d_eff = D_mm - d_prime_mm
    eps_sy = steel_plateau_strain(fy)
    xu_bal = d_eff * EPSILON_CU / (EPSILON_CU + eps_sy)
    Pu_bal_kN, Mu_bal_kNm = _pm_envelope_point(
        xu_bal, b_mm, D_mm, fck, fy, Asc_half, d_prime_mm
    )
    Mu_bal_kNm = abs(Mu_bal_kNm)

    # ===========================================================
    # 5. Pure bending point (Mu_0) — where Pu crosses zero
    # ===========================================================
    _, Mu_0_kNm = _equilibrium_capacity(
        b_mm, D_mm, fck, fy, Asc_mm2, d_prime_mm, axial_kn=0.0, limit_kn=Pu_0_kN
    )

    # ===========================================================
    # 6. Build result
    # ===========================================================
    return PMInteractionResult(
        points=tuple((p, m) for p, m in zip(envelope_P, envelope_M, strict=True)),
        Pu_0_kN=Pu_0_kN,
        Mu_0_kNm=Mu_0_kNm,
        Pu_bal_kN=Pu_bal_kN,
        Mu_bal_kNm=Mu_bal_kNm,
        fck=fck,
        fy=fy,
        b_mm=b_mm,
        D_mm=D_mm,
        Asc_mm2=Asc_mm2,
        d_prime_mm=d_prime_mm,
        warnings=tuple(warnings),
        method=COLUMN_SECTION_METHOD,
    )
