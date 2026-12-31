# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Rebar arrangement optimizer (deterministic).

This module provides a deterministic, bounded search that converts a required
steel area (Ast) into a preliminary bar arrangement under simple spacing rules.

Design goals:
- Deterministic: same inputs -> same result
- Explicit units: all lengths in mm, areas in mm^2
- No hidden defaults: constraints are parameters

Note: This is intentionally "Level A" constructability. It currently checks
horizontal bar spacing using the same helper functions used by the detailing
module.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, cast

from structural_lib.codes.is456.beam.detailing import (
    STANDARD_BAR_DIAMETERS,
    BarArrangement,
    calculate_bar_spacing,
    check_min_spacing,
)
from structural_lib.core.data_types import OptimizerChecks

Objective = Literal["min_area", "min_bar_count", "max_spacing"]


@dataclass(frozen=True)
class RebarOptimizerResult:
    is_feasible: bool
    arrangement: BarArrangement | None
    objective: Objective
    candidates_considered: int
    checks: OptimizerChecks
    remarks: str


def _bar_area_mm2(dia_mm: float) -> float:
    return math.pi * (dia_mm / 2.0) ** 2


def _spacing_ok(
    *,
    b_mm: float,
    cover_mm: float,
    stirrup_dia_mm: float,
    bar_dia_mm: float,
    bars_in_layer: int,
    agg_size_mm: float,
) -> tuple[bool, float, str]:
    try:
        spacing = calculate_bar_spacing(
            b_mm, cover_mm, stirrup_dia_mm, bar_dia_mm, bars_in_layer
        )
    except ValueError as e:
        return False, 0.0, str(e)

    ok, msg = check_min_spacing(spacing, bar_dia_mm, agg_size_mm)
    return ok, float(spacing), msg


def optimize_bar_arrangement(
    *,
    ast_required_mm2: float,
    b_mm: float,
    cover_mm: float,
    stirrup_dia_mm: float = 8.0,
    allowed_dia_mm: Iterable[float] | None = None,
    max_layers: int = 2,
    objective: Objective = "min_area",
    agg_size_mm: float = 20.0,
    min_total_bars: int = 2,
    max_bars_per_layer: int | None = None,
) -> RebarOptimizerResult:
    """Find a feasible bar arrangement.

    Args:
        ast_required_mm2: Required Ast in mm^2.
        b_mm: Beam width in mm.
        cover_mm: Clear cover in mm.
        stirrup_dia_mm: Stirrup diameter in mm.
        allowed_dia_mm: Iterable of allowable main bar diameters in mm.
        max_layers: Maximum layers. Balance counts with at least two bars per layer.
        objective: Selection objective.
        agg_size_mm: Maximum aggregate size in mm (for min spacing check).
        min_total_bars: Minimum total bars to provide.
        max_bars_per_layer: Optional hard cap on bars per layer.

    Returns:
        RebarOptimizerResult with either a feasible BarArrangement or a structured
        failure.
    """

    if b_mm <= 0 or cover_mm < 0 or stirrup_dia_mm <= 0:
        return RebarOptimizerResult(
            is_feasible=False,
            arrangement=None,
            objective=objective,
            candidates_considered=0,
            checks={
                "inputs": {
                    "b_mm": b_mm,
                    "cover_mm": cover_mm,
                    "stirrup_dia_mm": stirrup_dia_mm,
                }
            },
            remarks="Invalid geometry inputs.",
        )

    if max_layers < 1:
        return RebarOptimizerResult(
            is_feasible=False,
            arrangement=None,
            objective=objective,
            candidates_considered=0,
            checks={"inputs": {"max_layers": max_layers}},
            remarks="max_layers must be >= 1.",
        )

    # Preserve the nominal default. Even zero demand must use available
    # stock and fit inside the links.
    if ast_required_mm2 <= 0 and allowed_dia_mm is None:
        allowed_dia_mm = (12.0,)

    diameters: list[float] = (
        list(allowed_dia_mm)
        if allowed_dia_mm is not None
        else list(STANDARD_BAR_DIAMETERS)
    )
    diameters = sorted({float(d) for d in diameters})

    candidates_considered = 0
    feasible: list[
        tuple[tuple[float, float, float, float, float], BarArrangement, OptimizerChecks]
    ] = []

    for dia_mm in diameters:
        if not math.isfinite(dia_mm) or dia_mm <= 0:
            continue

        bar_area = _bar_area_mm2(dia_mm)
        for layers in range(1, max_layers + 1):
            # Each declared layer must fit the supplied-layer contract.
            # More bars can only add area and reduce (or tie) the minimum
            # pitch, so one count per diameter and layer count suffices.
            count_needed = max(
                min_total_bars, 2 * layers, math.ceil(ast_required_mm2 / bar_area)
            )
            bars_per_layer = math.ceil(count_needed / layers)

            if max_bars_per_layer is not None and bars_per_layer > max_bars_per_layer:
                candidates_considered += 1
                continue

            ok, spacing_mm, spacing_msg = _spacing_ok(
                b_mm=b_mm,
                cover_mm=cover_mm,
                stirrup_dia_mm=stirrup_dia_mm,
                bar_dia_mm=dia_mm,
                bars_in_layer=bars_per_layer,
                agg_size_mm=agg_size_mm,
            )
            candidates_considered += 1

            if not ok:
                continue

            area_provided = count_needed * bar_area
            arrangement = BarArrangement(
                count=count_needed,
                diameter=float(dia_mm),
                area_provided=area_provided,
                spacing=spacing_mm,
                layers=layers,
            )

            # Deterministic scoring with explicit tie-breakers.
            # Keep a stable score shape for type-checking and reproducibility.
            if objective == "min_area":
                score = (
                    float(area_provided),
                    float(layers),
                    float(count_needed),
                    float(dia_mm),
                    0.0,
                )
            elif objective == "min_bar_count":
                score = (
                    float(count_needed),
                    float(layers),
                    float(area_provided),
                    float(dia_mm),
                    0.0,
                )
            elif objective == "max_spacing":
                score = (
                    -float(spacing_mm),
                    float(area_provided),
                    float(layers),
                    float(count_needed),
                    float(dia_mm),
                )
            else:
                raise ValueError(f"Unknown objective: {objective}")

            checks = cast(
                OptimizerChecks,
                {
                    "inputs": {
                        "ast_required_mm2": ast_required_mm2,
                        "b_mm": b_mm,
                        "cover_mm": cover_mm,
                        "stirrup_dia_mm": stirrup_dia_mm,
                        "agg_size_mm": agg_size_mm,
                        "max_layers": max_layers,
                        "min_total_bars": min_total_bars,
                        "max_bars_per_layer": max_bars_per_layer,
                    },
                    "candidate": {
                        "bar_dia_mm": float(dia_mm),
                        "count": int(count_needed),
                        "layers": int(layers),
                        "bars_per_layer": int(bars_per_layer),
                        "spacing_mm": float(spacing_mm),
                        "spacing_check": spacing_msg,
                    },
                },
            )

            feasible.append((score, arrangement, checks))

    if not feasible:
        return RebarOptimizerResult(
            is_feasible=False,
            arrangement=None,
            objective=objective,
            candidates_considered=candidates_considered,
            checks=cast(
                OptimizerChecks,
                {
                    "inputs": {
                        "ast_required_mm2": ast_required_mm2,
                        "b_mm": b_mm,
                        "cover_mm": cover_mm,
                        "stirrup_dia_mm": stirrup_dia_mm,
                        "agg_size_mm": agg_size_mm,
                        "max_layers": max_layers,
                        "min_total_bars": min_total_bars,
                        "max_bars_per_layer": max_bars_per_layer,
                    },
                    "candidate": {},  # No candidate when not feasible
                },
            ),
            remarks=(
                "No feasible bar layout found within constraints "
                f"(candidates_considered={candidates_considered})."
            ),
        )

    feasible.sort(key=lambda item: item[0])
    best_score, best_arrangement, best_checks = feasible[0]

    # Small, stable explanation payload.
    best_checks["selection"] = {
        "objective": objective,
        "score": best_score,
        "candidates_considered": candidates_considered,
        "feasible_candidates": len(feasible),
    }

    return RebarOptimizerResult(
        is_feasible=True,
        arrangement=best_arrangement,
        objective=objective,
        candidates_considered=candidates_considered,
        checks=best_checks,
        remarks="OK",
    )
