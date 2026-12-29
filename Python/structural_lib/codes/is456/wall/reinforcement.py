# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Clause 32.5 minimum reinforcement checks for the bounded wall case."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from structural_lib.codes.is456.common.reinforcement import (
    _minimum_is456_bar_clearance_mm,
)
from structural_lib.codes.is456.traceability import clause
from structural_lib.codes.is456.wall.models import (
    WallAxialStatus,
    WallContractError,
    WallReinforcementInput,
    WallReinforcementKind,
)

__all__ = [
    "WallDirectionalReinforcementResult",
    "WallReinforcementResult",
    "check_wall_minimum_reinforcement",
]


_SOURCE_REFS = (
    "IS 456:2000 Cl. 32.5-32.5.2",
    "IS456-2000-A6",
    "IS 456:2000 Cl. 5.3.3, 26.3.2, 26.4 and Table 16",
)


@dataclass(frozen=True)
class WallDirectionalReinforcementResult:
    """Required and caller-provided reinforcement for one wall direction."""

    minimum_ratio: float
    required_area_mm2_per_m: float
    provided_area_mm2_per_m: float
    provided_ratio: float
    maximum_spacing_mm: float
    provided_spacing_mm: float
    area_status: WallAxialStatus
    spacing_status: WallAxialStatus

    clear_spacing_mm: float
    minimum_clear_spacing_mm: float
    clear_spacing_status: WallAxialStatus
    status: WallAxialStatus = field(init=False)

    def __post_init__(self) -> None:
        checks = self.area_status, self.spacing_status, self.clear_spacing_status
        object.__setattr__(self, "status", _status(WallAxialStatus.FAIL not in checks))


@dataclass(frozen=True)
class WallReinforcementResult:
    """Clause 32.5 one-grid minimum-reinforcement disposition.

    grid_status covers the section envelope (thickness, cover and aggregate).
    Use status for the full check including both directions and enclosure.
    """

    input: WallReinforcementInput
    vertical: WallDirectionalReinforcementResult
    horizontal: WallDirectionalReinforcementResult
    transverse_enclosure_required: bool
    source_refs: tuple[str, ...]

    minimum_nominal_cover_mm: float
    minimum_grid_thickness_mm: float
    maximum_allowed_aggregate_size_mm: float
    thickness_status: WallAxialStatus
    cover_status: WallAxialStatus | None
    aggregate_status: WallAxialStatus | None
    grid_status: WallAxialStatus = field(init=False)
    status: WallAxialStatus = field(init=False)

    def __post_init__(self) -> None:
        envelope = self.thickness_status, self.cover_status, self.aggregate_status
        object.__setattr__(
            self, "grid_status", _status(WallAxialStatus.FAIL not in envelope)
        )
        checks = self.vertical.status, self.horizontal.status, self.grid_status
        passed = (
            WallAxialStatus.FAIL not in checks
            and not self.transverse_enclosure_required
        )
        object.__setattr__(self, "status", _status(passed))


def _status(passed: bool) -> WallAxialStatus:
    return WallAxialStatus.PASS if passed else WallAxialStatus.FAIL


def _provided_area_mm2_per_m(diameter_mm: float, spacing_mm: float) -> float:
    return math.pi * diameter_mm**2 / 4.0 * 1000.0 / spacing_mm


def _direction_result(
    *,
    minimum_ratio: float,
    wall_thickness_mm: float,
    bar_diameter_mm: float,
    bar_spacing_mm: float,
    maximum_aggregate_size_mm: float | None,
    vertical_gap: bool,
) -> WallDirectionalReinforcementResult:
    gross_area_mm2_per_m = wall_thickness_mm * 1000.0
    required_area_mm2_per_m = minimum_ratio * gross_area_mm2_per_m
    provided_area_mm2_per_m = _provided_area_mm2_per_m(
        bar_diameter_mm,
        bar_spacing_mm,
    )
    provided_ratio = provided_area_mm2_per_m / gross_area_mm2_per_m
    maximum_spacing_mm = min(3.0 * wall_thickness_mm, 450.0)
    # Even with no aggregate declared, the diameter and row limits apply.
    # The axis of a clear gap is perpendicular to the parallel bars.
    clear = bar_spacing_mm - bar_diameter_mm
    minimum_clear = _minimum_is456_bar_clearance_mm(
        maximum_aggregate_size_mm or 0.0, bar_diameter_mm, vertical=vertical_gap
    )
    return WallDirectionalReinforcementResult(
        minimum_ratio=minimum_ratio,
        required_area_mm2_per_m=required_area_mm2_per_m,
        provided_area_mm2_per_m=provided_area_mm2_per_m,
        provided_ratio=provided_ratio,
        maximum_spacing_mm=maximum_spacing_mm,
        provided_spacing_mm=bar_spacing_mm,
        area_status=_status(provided_area_mm2_per_m >= required_area_mm2_per_m),
        spacing_status=_status(bar_spacing_mm <= maximum_spacing_mm),
        clear_spacing_mm=clear,
        minimum_clear_spacing_mm=minimum_clear,
        clear_spacing_status=_status(clear >= minimum_clear),
    )


@clause("32.5", "32.5.1", "32.5.2", "26.3.2", "26.4", "5.3")
def check_wall_minimum_reinforcement(
    reinforcement_input: WallReinforcementInput,
) -> WallReinforcementResult:
    """Check caller-provided wall steel against Clause 32.5 minimums.

    The nominal screen assumes one grid of ordinary, unbundled parallel
    bars in each direction. The two directions touch at their crossings.
    Without project cover and aggregate, only necessary bounds are checked.
    Above 1% vertical steel, require explicit evidence for the second
    enclosure exemption. This workflow cannot design transverse ties.
    """
    if not isinstance(reinforcement_input, WallReinforcementInput):
        raise WallContractError("reinforcement_input must be a WallReinforcementInput")

    if reinforcement_input.reinforcement_kind in {
        WallReinforcementKind.DEFORMED_415_OR_GREATER,
        WallReinforcementKind.WELDED_WIRE_FABRIC,
    }:
        vertical_minimum_ratio = 0.0012
        horizontal_minimum_ratio = 0.0020
    else:
        vertical_minimum_ratio = 0.0015
        horizontal_minimum_ratio = 0.0025

    thickness_mm = reinforcement_input.geometry.wall_thickness_mm
    vertical = _direction_result(
        minimum_ratio=vertical_minimum_ratio,
        wall_thickness_mm=thickness_mm,
        bar_diameter_mm=reinforcement_input.vertical_bar_diameter_mm,
        bar_spacing_mm=reinforcement_input.vertical_bar_spacing_mm,
        maximum_aggregate_size_mm=reinforcement_input.maximum_aggregate_size_mm,
        vertical_gap=False,
    )
    horizontal = _direction_result(
        minimum_ratio=horizontal_minimum_ratio,
        wall_thickness_mm=thickness_mm,
        bar_diameter_mm=reinforcement_input.horizontal_bar_diameter_mm,
        bar_spacing_mm=reinforcement_input.horizontal_bar_spacing_mm,
        maximum_aggregate_size_mm=reinforcement_input.maximum_aggregate_size_mm,
        vertical_gap=True,
    )
    transverse_enclosure_required = (
        vertical.provided_ratio > 0.01
        and reinforcement_input.vertical_steel_not_required_for_compression is not True
    )

    # A common nominal cover protects both outer rows. The most favourable
    # Table 16 cover is only a lower bound. Exposure and fire are caller checks.
    v = reinforcement_input.vertical_bar_diameter_mm
    h = reinforcement_input.horizontal_bar_diameter_mm
    largest = max(v, h)
    minimum_cover = 15.0 if largest <= 12.0 else max(20.0, largest)
    cover = reinforcement_input.nominal_cover_mm
    aggregate = reinforcement_input.maximum_aggregate_size_mm
    required_thickness = 2 * max(minimum_cover, cover or 0.0) + v + h
    max_aggregate = thickness_mm / 4
    return WallReinforcementResult(
        input=reinforcement_input,
        vertical=vertical,
        horizontal=horizontal,
        minimum_nominal_cover_mm=minimum_cover,
        minimum_grid_thickness_mm=required_thickness,
        maximum_allowed_aggregate_size_mm=max_aggregate,
        thickness_status=_status(thickness_mm >= required_thickness),
        cover_status=None if cover is None else _status(cover >= minimum_cover),
        aggregate_status=(
            None if aggregate is None else _status(aggregate <= max_aggregate)
        ),
        transverse_enclosure_required=transverse_enclosure_required,
        source_refs=_SOURCE_REFS + (reinforcement_input.reinforcement_basis_reference,),
    )
