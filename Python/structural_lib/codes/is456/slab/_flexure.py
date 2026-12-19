# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Shared rectangular stress-block arithmetic for bounded slab flexure slices."""

from __future__ import annotations

from structural_lib.codes.is456 import materials
from structural_lib.codes.is456.common.stress_blocks import (
    calculate_ast_from_rectangular_stress_block as _calculate_ast_from_rectangular_stress_block,
)
from structural_lib.codes.is456.section_materials import (
    ULTIMATE_CONCRETE_STRAIN,
    section_steel_stress,
)
from structural_lib.codes.is456.slab.models import SlabContractError


def rectangular_limiting_moment_knm(
    *, b_mm: float, d_mm: float, fck_n_per_mm2: float, fy_n_per_mm2: float
) -> float:
    """Return the singly reinforced slab limit under the rectangular stress block."""
    xu_max_over_d = materials.get_xu_max_d(fy_n_per_mm2)
    return (
        0.36
        * xu_max_over_d
        * (1.0 - 0.42 * xu_max_over_d)
        * fck_n_per_mm2
        * b_mm
        * d_mm**2
        / 1_000_000.0
    )


def calculate_ast_from_rectangular_stress_block(
    *,
    b_mm: float,
    d_mm: float,
    factored_moment_knm: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
) -> tuple[float, float]:
    """Solve the canonical P7 rectangular stress-block quadratic.

    All terms use N and mm after the input moment is converted from kN m to
    N mm.  The smaller physical root is returned as ``(Ast_mm2, xu_mm)``.
    Capacity against the applicable limiting neutral-axis ratio remains the
    responsibility of each caller because it is directional for two-way slabs.
    """
    try:
        return _calculate_ast_from_rectangular_stress_block(
            b_mm=b_mm,
            d_mm=d_mm,
            factored_moment_knm=factored_moment_knm,
            fck_n_per_mm2=fck_n_per_mm2,
            fy_n_per_mm2=fy_n_per_mm2,
        )
    except ValueError as exc:
        raise SlabContractError(
            "factored moment is outside the P7 rectangular stress-block domain"
        ) from exc


def supplied_layer_equilibrium(
    *, d_mm: float, area_mm2_per_m: float, fck_n_per_mm2: float, fy_n_per_mm2: float
) -> tuple[float, float, float, float]:
    """Return x, tensile strain, steel stress and force residual for a 1 m strip.

    At ultimate concrete strain, block compression increases with x while
    steel tension decreases. Bracket between the compression edge and the
    supplied centroid. Do not assume yielding on the compression-controlled side.
    """
    compression_per_mm = 0.36 * fck_n_per_mm2 * 1000.0
    low, high = 0.0, d_mm
    for _ in range(64):
        x = (low + high) / 2.0
        strain = ULTIMATE_CONCRETE_STRAIN * (d_mm - x) / x
        stress = section_steel_stress(strain, fy_n_per_mm2)
        residual = compression_per_mm * x - area_mm2_per_m * stress
        if abs(residual) <= 1e-12 * compression_per_mm * x:
            return x, strain, stress, residual
        if residual > 0.0:
            high = x
        else:
            low = x
    raise SlabContractError("supplied strip did not reach force equilibrium")
