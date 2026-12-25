# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Pravin Surawase
"""Positions of straight, full-length rows in a symmetric combined footing."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from structural_lib.codes.is456.combined_footing.models import (
    CombinedFootingContractError,
    CombinedFootingDesignInput,
    CombinedFootingGeometryInput,
    CombinedFootingReinforcementInput,
)
from structural_lib.codes.is456.common.reinforcement import (
    _minimum_is456_bar_clearance_mm,
)


@dataclass(frozen=True)
class CombinedFootingPlacement:
    """Common approved design depth or three actual tension-layer depths."""

    basis: str
    declared_depth_mm: float
    top_longitudinal_depth_mm: float
    bottom_longitudinal_depth_mm: float
    transverse_depth_mm: float
    punching_depth_mm: float
    bottom_outer_layer: str | None
    crossing_clear_gap_mm: float | None
    longitudinal_outer_possible: bool
    transverse_outer_possible: bool
    depths_fit: bool
    order_required: bool


def _covered_span_mm(width: float, cover: float, diameter: float) -> float:
    span = width - 2 * cover - diameter
    if span <= 0:
        raise CombinedFootingContractError(
            "no distance between covered edge bar centres"
        )
    return span


def _uniform_rows(
    g: CombinedFootingGeometryInput, r: CombinedFootingReinforcementInput, outer: str
) -> CombinedFootingReinforcementInput:
    """Lay out straight rows at cover from three maximum centre pitches."""
    if (
        outer not in ("longitudinal", "transverse")
        or r.top_longitudinal_bar_count is not None
    ):
        raise CombinedFootingContractError(
            "Choose a bottom outer layer or supply explicit counts and depths, never both"
        )
    cover = r.nominal_cover_mm

    def count(width: float, phi: float, pitch: float) -> int:
        span = _covered_span_mm(width, cover, phi)
        # Check the installed pitch directly. Dividing by a pitch reconstructed
        # from an exact number of spaces can round the quotient above an integer.
        gaps = max(1, math.floor(span / pitch))
        if span / gaps > pitch:
            gaps += 1
        return gaps + 1

    t, x, y = (
        r.top_longitudinal_diameter_mm,
        r.bottom_longitudinal_diameter_mm,
        r.transverse_diameter_mm,
    )
    h = g.overall_depth_mm - cover
    return replace(
        r,
        top_longitudinal_bar_count=count(
            g.footing_width_mm, t, r.top_longitudinal_spacing_mm
        ),
        bottom_longitudinal_bar_count=count(
            g.footing_width_mm, x, r.bottom_longitudinal_spacing_mm
        ),
        transverse_bar_count=count(g.footing_length_mm, y, r.transverse_spacing_mm),
        top_longitudinal_effective_depth_mm=h - t / 2,
        bottom_longitudinal_effective_depth_mm=h
        - x / 2
        - (y if outer == "transverse" else 0),
        transverse_effective_depth_mm=h - y / 2 - (x if outer == "longitudinal" else 0),
    )


def resolve_placement(footing: CombinedFootingDesignInput) -> CombinedFootingPlacement:
    """Validate nominal cover, parallel rows and the crossing of bottom bars.

    A common approved depth is a lower bound, never a claim that the
    perpendicular bars occupy the same plane. Test both stack orders. For a
    schedule, each effective depth is measured from its compression face.
    """
    g, r = footing.analysis.geometry, footing.reinforcement
    h, common = g.overall_depth_mm, g.effective_depth_mm
    cover = r.nominal_cover_mm
    t = r.top_longitudinal_diameter_mm
    x = r.bottom_longitudinal_diameter_mm
    y = r.transverse_diameter_mm
    vertical = _minimum_is456_bar_clearance_mm(
        r.aggregate_size_mm, max(t, x), vertical=True
    )
    top_max = h - cover - t / 2
    x_max = h - cover - x / 2
    y_max = h - cover - y / 2
    # At the outer cover limits the opposite layers are farthest apart.
    free = h - 2 * cover - t - x - y
    x_outer = (
        free >= 0 and free + y >= vertical and common <= min(top_max, x_max, y_max - x)
    )
    y_outer = free >= vertical and common <= min(top_max, x_max - y, y_max)
    dt, dx, dy = (
        r.top_longitudinal_effective_depth_mm,
        r.bottom_longitudinal_effective_depth_mm,
        r.transverse_effective_depth_mm,
    )
    outer = None
    gap = None
    if dt is None or dx is None or dy is None:
        basis = "approved_common_depth_periodic"
        dt = dx = dy = common
        fit = x_outer or y_outer
        order_required = x_outer != y_outer
    else:
        basis = "finite_uniform_rows"
        if max(dt, dx, dy) >= h:
            raise CombinedFootingContractError(
                "row centroids must lie inside the footing"
            )
        outer = "longitudinal" if dx > dy else "transverse" if dy > dx else None
        gap = abs(dx - dy) - (x + y) / 2
        # z below the top face is h-d for top steel and d for bottom steel.
        z_top = h - dt
        fit = (
            common <= dt <= top_max
            and common <= dx <= x_max
            and common <= dy <= y_max
            and gap >= 0
            and dx - z_top - (t + x) / 2 >= vertical
            and dy - z_top - (t + y) / 2 >= 0
        )
        order_required = False

    return CombinedFootingPlacement(
        basis=basis,
        declared_depth_mm=common,
        top_longitudinal_depth_mm=dt,
        bottom_longitudinal_depth_mm=dx,
        transverse_depth_mm=dy,
        # Conservative square perimeter at the shallower bottom layer.
        punching_depth_mm=min(dx, dy),
        bottom_outer_layer=outer,
        crossing_clear_gap_mm=gap,
        longitudinal_outer_possible=x_outer,
        transverse_outer_possible=y_outer,
        depths_fit=fit,
        order_required=order_required,
    )
