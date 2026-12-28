# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""IS 456:2000 — Footing one-way shear check per Cl. 34.2.4.1(a).

Critical section: at distance d from the face of the column.
Retain both full-width sections. The common-depth API returns their envelope.
Uses FACTORED loads for structural design.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from structural_lib.codes.is456.footing._common import (
    net_upward_pressure_nmm2,
    require_finite_real,
    validate_footing_inputs,
)
from structural_lib.codes.is456.tables import _get_tc_value_for_derived_reinforcement
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.data_types import FootingOneWayShearResult
from structural_lib.core.errors import ValidationError


def _shear_area_floor(
    qu: float, cant_mm: float, d_mm: float, width_mm: float, fck: float
) -> float | None:
    """Invert monotone Table 19. None means even the last row fails.

    This is a bound for grid generation. Always check the selected integers
    and the length of steel continuing beyond the actual cut separately.
    """
    demand = qu * max(0.0, cant_mm - d_mm) / d_mm
    if demand <= _get_tc_value_for_derived_reinforcement(fck, 0.0):
        return 0.0
    low, high = 0.15, 3.0
    if demand > _get_tc_value_for_derived_reinforcement(fck, high):
        return None
    for _ in range(48):
        mid = (low + high) / 2
        if _get_tc_value_for_derived_reinforcement(fck, mid) < demand:
            low = mid
        else:
            high = mid
    return high * width_mm * d_mm / 100


def _section(
    qu: float,
    cant_mm: float,
    d_mm: float,
    width_mm: float,
    fck: float,
    pt: float,
    direction: str,
) -> FootingOneWayShearResult:
    """One full-width section. qu is the mean net N/mm² outside this cut."""
    tau_c = _get_tc_value_for_derived_reinforcement(fck, pt)
    length = max(0.0, cant_mm - d_mm)
    vu_n = qu * width_mm * length
    tau_v = vu_n / (width_mm * d_mm)
    warnings = []
    if length == 0:
        warnings.append(
            f"{direction}-direction: cantilever {cant_mm:.0f}mm ≤ "
            f"d={d_mm:.0f}mm — one-way shear automatically satisfied"
        )
    elif tau_v > tau_c:
        warnings.append(
            f"{direction}-direction: τv={tau_v:.3f} N/mm² exceeds "
            f"τc={tau_c:.3f} N/mm². Increase footing depth."
        )
    return FootingOneWayShearResult(
        tau_v_nmm2=tau_v,
        tau_c_nmm2=tau_c,
        Vu_kN=vu_n / 1000,
        d_mm=d_mm,
        critical_section_mm=d_mm,
        utilization_ratio=tau_v / tau_c,
        is_safe=tau_v <= tau_c,
        governing_direction=direction,
        warnings=tuple(warnings),
    )


@clause("34.2.4.1")
def footing_one_way_shear(
    Pu_kN: float,
    L_mm: float,
    B_mm: float,
    d_mm: float,
    a_mm: float,
    b_mm: float,
    fck: float,
    pt: float = 0.15,
    *,
    pt_L_percent: float | None = None,
    pt_B_percent: float | None = None,
) -> FootingOneWayShearResult:
    """Check one-way shear at distance d from column face per IS 456 Cl 34.2.4.1(a).

    Checks BOTH directions independently:
    - L-direction: cant = (L-a)/2, Lv = cant - d, Vu = qu × B × Lv
    - B-direction: cant = (B-b)/2, Lv = cant - d, Vu = qu × L × Lv

    Reports the governing (worse utilization) direction. Use
    footing_one_way_shear_directions for distinct depths or both results.
    is_safe is True only if BOTH directions pass.

    Args:
        Pu_kN: Factored axial load (kN)
        L_mm: Footing length (mm)
        B_mm: Footing width (mm)
        d_mm: Effective depth (mm)
        a_mm: Column dimension parallel to L (mm)
        b_mm: Column dimension parallel to B (mm)
        fck: Characteristic concrete strength (N/mm²)
        pt: Eligible continuing steel for Table 19 (default lower row 0.15%).
        pt_L_percent: L-direction steel percentage for Table 19 lookup;
            defaults to ``pt`` when omitted.
        pt_B_percent: B-direction steel percentage for Table 19 lookup;
            defaults to ``pt`` when omitted.

    Returns:
        FootingOneWayShearResult with governing direction info

    Raises:
        DimensionError: If geometry is invalid
        ValidationError: If material properties are invalid

    Limitations:
        - Isolated footings only; continuous footings require different
          critical section definitions.
        - Uniform pressure distribution assumed (concentric load); does
          not handle eccentric or trapezoidal pressure.
        - Shear reinforcement is NOT designed; if τv > τc the only
          remedy is to increase footing depth (shear reinforcement is
          impractical in footings per standard practice).
        - Table 19 τc values valid for fck = 15–40 N/mm² only.
        - Does not consider enhanced shear strength near supports
          (Cl. 40.3); footing cantilever behaviour differs from beams.
    """
    return footing_one_way_shear_directions(
        Pu_kN=Pu_kN,
        L_mm=L_mm,
        B_mm=B_mm,
        d_L_mm=d_mm,
        d_B_mm=d_mm,
        a_mm=a_mm,
        b_mm=b_mm,
        fck=fck,
        pt=pt,
        pt_L_percent=pt_L_percent,
        pt_B_percent=pt_B_percent,
    ).governing


@dataclass(frozen=True)
class FootingShearDirections:
    """Both full-width sections before reduction to the legacy envelope."""

    along_length: FootingOneWayShearResult
    along_breadth: FootingOneWayShearResult

    @property
    def governing(self) -> FootingOneWayShearResult:
        length, breadth = self.along_length, self.along_breadth
        worst = max((length, breadth), key=lambda row: row.utilization_ratio)
        return replace(
            worst,
            is_safe=length.is_safe and breadth.is_safe,
            warnings=length.warnings + breadth.warnings,
        )


@clause("34.2.4.1")
def footing_one_way_shear_directions(
    *,
    Pu_kN: float,
    L_mm: float,
    B_mm: float,
    d_L_mm: float,
    d_B_mm: float,
    a_mm: float,
    b_mm: float,
    fck: float,
    pt: float = 0.15,
    pt_L_percent: float | None = None,
    pt_B_percent: float | None = None,
) -> FootingShearDirections:
    """Uniform net loading at two cuts with independent depths and widths.

    Each supplied pt is the eligible percentage after the Table 19
    continuation check. This numerical API has no bar path evidence.
    """
    for d_mm in (d_L_mm, d_B_mm):
        validate_footing_inputs(L_mm, B_mm, d_mm, a_mm, b_mm)
    require_finite_real("fck", fck)
    require_finite_real("pt", pt)
    if pt_L_percent is not None:
        require_finite_real("pt_L_percent", pt_L_percent)
    if pt_B_percent is not None:
        require_finite_real("pt_B_percent", pt_B_percent)

    if fck <= 0:
        raise ValidationError(
            "Concrete strength must be positive",
            details={"fck": fck},
        )
    for name, value in (
        ("pt", pt),
        ("pt_L_percent", pt_L_percent),
        ("pt_B_percent", pt_B_percent),
    ):
        if value is not None and value < 0:
            raise ValidationError(
                f"{name} must be non-negative",
                details={name: value},
            )

    qu = net_upward_pressure_nmm2(Pu_kN, L_mm, B_mm)

    return FootingShearDirections(
        _section(
            qu,
            (L_mm - a_mm) / 2,
            d_L_mm,
            B_mm,
            fck,
            pt if pt_L_percent is None else pt_L_percent,
            "L",
        ),
        _section(
            qu,
            (B_mm - b_mm) / 2,
            d_B_mm,
            L_mm,
            fck,
            pt if pt_B_percent is None else pt_B_percent,
            "B",
        ),
    )
