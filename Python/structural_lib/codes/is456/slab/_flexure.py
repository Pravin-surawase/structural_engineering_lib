# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Shared rectangular stress-block arithmetic for bounded slab flexure slices."""

from __future__ import annotations

from dataclasses import dataclass

from structural_lib.codes.is456 import materials
from structural_lib.codes.is456.common.stress_blocks import (
    calculate_ast_from_rectangular_stress_block as _calculate_ast_from_rectangular_stress_block,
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


@dataclass(frozen=True)
class _StripSizing:
    """One signed cut per metre. Overload removes sizing, never the action."""

    region_id: str
    signed_moment_knm_per_m: float
    effective_depth_mm: float
    limiting_moment_knm_per_m: float
    ast_required_mm2_per_m: float | None
    neutral_axis_mm: float | None

    @property
    def utilization(self) -> float:
        return abs(self.signed_moment_knm_per_m) / self.limiting_moment_knm_per_m


def _size_strip(
    region_id: str, moment_knm_per_m: float, depth_mm: float, fck: float, fy: float
) -> _StripSizing:
    limit = rectangular_limiting_moment_knm(
        b_mm=1000.0, d_mm=depth_mm, fck_n_per_mm2=fck, fy_n_per_mm2=fy
    )
    area = xu = None
    if moment_knm_per_m == 0:
        area = xu = 0.0
    elif abs(moment_knm_per_m) <= limit:
        area, xu = calculate_ast_from_rectangular_stress_block(
            b_mm=1000.0,
            d_mm=depth_mm,
            factored_moment_knm=abs(moment_knm_per_m),
            fck_n_per_mm2=fck,
            fy_n_per_mm2=fy,
        )
    return _StripSizing(region_id, moment_knm_per_m, depth_mm, limit, area, xu)
