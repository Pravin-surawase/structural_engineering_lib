# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       slenderness
Description:  Additional moment for slender columns per IS 456:2000 Cl 39.7.1.
Traceability: Functions are decorated with @clause for IS 456 clause references.

Implements:
- Additional eccentricity due to slenderness (Cl 39.7.1)
- k-factor reduction (Cl 39.7.1.1)

References:
    IS 456:2000, Cl. 39.7.1, 39.7.1.1
    SP:16:1980 Design Aids for Reinforced Concrete
    Pillai & Menon, "Reinforced Concrete Design", 3rd Ed., Ch. 13
"""

from __future__ import annotations

from structural_lib.codes.is456.column._common import (
    _calculate_puz,
    _material_warnings,
    _require_column_steel_ratio,
    _require_finite_column_value,
)
from structural_lib.codes.is456.column.uniaxial import _pm_envelope_point
from structural_lib.codes.is456.common.constants import (
    EPSILON_CU,
    SHORT_COLUMN_SLENDERNESS_LIMIT,
)
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.data_types import AdditionalMomentResult
from structural_lib.core.errors import DimensionError, MaterialError
from structural_lib.core.validation import validate_materials

__all__ = [
    "calculate_additional_moment",
]

# IS 456 Cl 39.7.1: eadd denominator constant
_EADD_DENOMINATOR: float = 2000.0

# IS 456 Cl 39.7.1.1 specifies this tensile strain independently of steel yield.
_PB_TENSION_STRAIN: float = 0.002
_REDUCTION_METHOD: str = "IS456_39_7_1_1_PER_AXIS_V1"


def _balanced_load_for_additional_moment(
    b_mm: float,
    D_mm: float,
    fck: float,
    fy: float,
    Asc_mm2: float,
    d_prime_mm: float,
) -> float:
    """Return Cl 39.7.1.1 Pb (kN) for the supported symmetric two-face section.

    Plane sections give xu = (D-d')*0.0035/(0.0035+0.002). Evaluate axial
    equilibrium with the selected section profile, including displaced concrete.
    This is distinct from the public P-M curve's yield-balanced point. Callers
    validate positive dimensions/materials before entering this helper.
    """
    if d_prime_mm <= 0 or d_prime_mm >= D_mm / 2.0:
        raise DimensionError(
            f"Cover d_prime_mm must be > 0 and < D/2={D_mm / 2.0}, got {d_prime_mm}",
            details={"d_prime_mm": d_prime_mm, "D_mm": D_mm},
            clause_ref="Cl. 26.4",
        )
    if Asc_mm2 <= 0:
        raise DimensionError(
            f"Total steel area Asc_mm2 must be > 0, got {Asc_mm2}",
            details={"Asc_mm2": Asc_mm2},
            clause_ref="Cl. 26.5.3.1",
        )
    _require_column_steel_ratio(b_mm * D_mm, Asc_mm2)
    xu = (D_mm - d_prime_mm) * EPSILON_CU / (EPSILON_CU + _PB_TENSION_STRAIN)
    axial_kn, _ = _pm_envelope_point(xu, b_mm, D_mm, fck, fy, Asc_mm2 / 2.0, d_prime_mm)
    return axial_kn


def _additional_moment_reduction(pu_kn: float, puz_kn: float, pb_kn: float) -> float:
    """Cl 39.7.1.1 reduction for one prescribed bending-plane state."""
    if pu_kn > puz_kn:
        return 0.0
    if abs(pu_kn) < 1e-6 or abs(puz_kn - pb_kn) < 1e-6:
        return 1.0
    return max(0.0, min(1.0, (puz_kn - pu_kn) / (puz_kn - pb_kn)))


def _additional_eccentricity(le_mm: float, D_mm: float) -> float:
    """Calculate additional eccentricity per IS 456 Cl 39.7.1.

    Formula: eadd = D × (le/D)² / 2000 = le² / (2000 × D)

    Args:
        le_mm: Effective length (mm).
        D_mm: Lateral dimension in plane of bending (mm).

    Returns:
        Additional eccentricity in mm.
    """
    return (le_mm * le_mm) / (_EADD_DENOMINATOR * D_mm)


@clause("39.7.1")
def calculate_additional_moment(
    Pu_kN: float,
    b_mm: float,
    D_mm: float,
    lex_mm: float,
    ley_mm: float,
    fck: float,
    fy: float,
    Asc_mm2: float,
    d_prime_mm: float,
) -> AdditionalMomentResult:
    """Calculate additional moment for slender columns per IS 456 Cl 39.7.1.

    For slender columns (le/D >= 12), the code requires an additional
    moment Ma = Pu × eadd to account for P-delta effects, where:

        eadd = D × (le/D)² / 2000

    The additional moment may be reduced by factor k per Cl 39.7.1.1:

        k = (Puz - Pu) / (Puz - Pb) ≤ 1.0

    Args:
        Pu_kN: Factored axial load (kN). Must be >= 0.
        b_mm: Column width — y-axis dimension (mm). Must be > 0.
        D_mm: Column depth — x-axis dimension (mm). Must be > 0.
        lex_mm: Effective length about x-axis (mm). Must be > 0.
        ley_mm: Effective length about y-axis (mm). Must be > 0.
        fck: Concrete characteristic strength (N/mm²). Supported range 15–80.
        fy: Steel yield strength (N/mm²). Supported range 250–550.
        Asc_mm2: Total longitudinal steel area (mm²). Must be >= 0.
        d_prime_mm: Cover to centroid of reinforcement (mm). Must be >= 0.

    Returns:
        AdditionalMomentResult with additional eccentricities, moments,
        plane-specific k-factors and reduced moments for both axes. Legacy
        ``k`` and ``Pb_kN`` are x-plane aliases; use ``k_y`` for the y-plane.

    Raises:
        MaterialError: If material properties are out of range.
        DimensionError: If any dimension is non-positive or Pu is negative.

    References:
        IS 456:2000, Cl. 39.7.1, 39.7.1.1
    """
    # --- Input validation ---
    for name, value in (
        ("Pu_kN", Pu_kN),
        ("b_mm", b_mm),
        ("D_mm", D_mm),
        ("lex_mm", lex_mm),
        ("ley_mm", ley_mm),
        ("Asc_mm2", Asc_mm2),
        ("d_prime_mm", d_prime_mm),
    ):
        _require_finite_column_value(name, value, DimensionError, "Cl. 39.7.1")
    if Pu_kN < 0:
        raise DimensionError("Pu_kN must be >= 0 (compression)")
    if b_mm <= 0:
        raise DimensionError("b_mm must be > 0")
    if D_mm <= 0:
        raise DimensionError("D_mm must be > 0")
    if lex_mm <= 0:
        raise DimensionError("lex_mm must be > 0")
    if ley_mm <= 0:
        raise DimensionError("ley_mm must be > 0")
    material_errors = validate_materials(fck, fy)
    if material_errors:
        # Preserve this helper's historical nonpositive-input exception.
        error = material_errors[0]
        if error.code in ("E_INPUT_004", "E_INPUT_005"):
            raise DimensionError(error.message)
        raise MaterialError(error.message, clause_ref="Cl. 39.7.1")
    if Asc_mm2 < 0:
        raise DimensionError("Asc_mm2 must be >= 0")
    if d_prime_mm < 0:
        raise DimensionError("d_prime_mm must be >= 0")

    warnings = _material_warnings(fck)

    # --- Slenderness classification per axis ---
    slenderness_ratio_x = lex_mm / D_mm
    slenderness_ratio_y = ley_mm / b_mm

    is_slender_x = slenderness_ratio_x >= SHORT_COLUMN_SLENDERNESS_LIMIT
    is_slender_y = slenderness_ratio_y >= SHORT_COLUMN_SLENDERNESS_LIMIT

    # An effective length alone cannot establish the physical limit in 25.3.
    for label, ratio in (
        ("le_x/D", slenderness_ratio_x),
        ("le_y/b", slenderness_ratio_y),
    ):
        if ratio >= 40:
            warnings.append(
                f"High effective slenderness {label} = {ratio:.1f}. "
                "Verify stability and the separate unsupported length limits."
            )

    # --- Additional eccentricity and moment per axis ---
    # IS 456 Cl 39.7.1: eadd = D × (le/D)² / 2000
    if is_slender_x:
        eadd_x_mm = _additional_eccentricity(lex_mm, D_mm)
        max_kNm = Pu_kN * eadd_x_mm / 1000.0  # noqa: N806
    else:
        eadd_x_mm = 0.0
        max_kNm = 0.0  # noqa: N806

    if is_slender_y:
        eadd_y_mm = _additional_eccentricity(ley_mm, b_mm)
        may_kNm = Pu_kN * eadd_y_mm / 1000.0  # noqa: N806
    else:
        eadd_y_mm = 0.0
        may_kNm = 0.0  # noqa: N806

    # --- k-factor reduction per Cl 39.7.1.1 ---
    # k = (Puz - Pu) / (Puz - Pb), clamped to [0, 1.0]
    puz_kN = _calculate_puz(b_mm, D_mm, fck, fy, Asc_mm2)  # noqa: N806

    # Cl 39.7.1.1 uses epsilon_t=0.002, not the yield-balanced public P-M point.
    pb_kN = _balanced_load_for_additional_moment(  # noqa: N806
        b_mm=b_mm,
        D_mm=D_mm,
        fck=fck,
        fy=fy,
        Asc_mm2=Asc_mm2,
        d_prime_mm=d_prime_mm,
    )
    pb_y_kn = _balanced_load_for_additional_moment(
        b_mm=D_mm,
        D_mm=b_mm,
        fck=fck,
        fy=fy,
        Asc_mm2=Asc_mm2,
        d_prime_mm=d_prime_mm,
    )

    # k-factor calculation
    if Pu_kN > puz_kN:
        warnings.append(
            f"Pu ({Pu_kN:.1f} kN) exceeds Puz ({puz_kN:.1f} kN) "
            "— section may be overloaded"
        )
    k = _additional_moment_reduction(Pu_kN, puz_kN, pb_kN)
    k_y = _additional_moment_reduction(Pu_kN, puz_kN, pb_y_kn)

    # Reduced additional moments
    max_reduced_kNm = k * max_kNm  # noqa: N806
    may_reduced_kNm = k_y * may_kNm  # noqa: N806

    return AdditionalMomentResult(
        eadd_x_mm=eadd_x_mm,
        Max_kNm=max_kNm,
        slenderness_ratio_x=slenderness_ratio_x,
        is_slender_x=is_slender_x,
        eadd_y_mm=eadd_y_mm,
        May_kNm=may_kNm,
        slenderness_ratio_y=slenderness_ratio_y,
        is_slender_y=is_slender_y,
        k=k,
        Max_reduced_kNm=max_reduced_kNm,
        May_reduced_kNm=may_reduced_kNm,
        Puz_kN=puz_kN,
        Pb_kN=pb_kN,
        Pu_kN=Pu_kN,
        b_mm=b_mm,
        D_mm=D_mm,
        lex_mm=lex_mm,
        ley_mm=ley_mm,
        warnings=tuple(warnings),
        k_x=k,
        k_y=k_y,
        Pb_x_kN=pb_kN,
        Pb_y_kN=pb_y_kn,
        reduction_method=_REDUCTION_METHOD,
    )
