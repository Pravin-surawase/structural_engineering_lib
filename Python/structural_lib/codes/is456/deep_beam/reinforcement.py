# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Clause 29 positive tie, anchorage, and side-face reinforcement checks."""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from structural_lib.codes.is456.common.bond import (
    PLAIN_BOND_NMM2,
    bond_length_mm,
    tension_bond_nmm2,
)
from structural_lib.codes.is456.common.reinforcement import (
    _minimum_is456_bar_clearance_mm,
    design_steel_stress,
    max_steel_area,
    min_steel_area,
)
from structural_lib.codes.is456.deep_beam.geometry import (
    DeepBeamGeometryResult,
    resolve_simply_supported_deep_beam_geometry,
)
from structural_lib.codes.is456.deep_beam.models import (
    DeepBeamCheckStatus,
    DeepBeamContractError,
    DeepBeamReinforcementInput,
)
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.constants import GAMMA_S

__all__ = [
    "DeepBeamAnchorageResult",
    "DeepBeamPlacementResult",
    "DeepBeamReinforcementResult",
    "DeepBeamSideFaceDirectionResult",
    "DeepBeamTieResult",
    "check_simply_supported_deep_beam_reinforcement",
]


_SOURCE_REFS = (
    "IS 456:2000 Cl. 29.1(b), 29.2, 29.3.1, 29.3.4",
    "IS 456:2000 Cl. 26.2.1-26.2.1.1, 32.5-32.5.2",
    "IS 456:2000 Cl. 5.3.3, 26.3.2, 26.4, Table 16, 26.5.1.1, 36.4.2.1",
    "IS456-2000-A6",
    "IS456-AMD3-DEEP-SIDEFACE",
)


@dataclass(frozen=True)
class DeepBeamTieResult:
    """Required and caller-provided positive tension-tie steel."""

    force_status: DeepBeamCheckStatus
    required_force_kn: float
    provided_force_kn: float
    moment_resistance_knm: float
    minimum_area_mm2: float
    maximum_area_mm2: float
    effective_depth_mm: float | None
    hand_required_area_mm2: float
    required_area_mm2: float
    provided_area_mm2: float
    design_steel_stress_nmm2: float
    status: DeepBeamCheckStatus


@dataclass(frozen=True)
class DeepBeamPlacementResult:
    """Positive tie placement within the Clause 29.3.1 tension-face zone."""

    permitted_zone_depth_mm: float
    furthest_bar_distance_mm: float
    furthest_bar_edge_mm: float
    maximum_aligned_bar_count: int
    zone_status: DeepBeamCheckStatus
    packing_status: DeepBeamCheckStatus
    status: DeepBeamCheckStatus
    cover_status: DeepBeamCheckStatus | None = None
    side_space_status: DeepBeamCheckStatus | None = None
    horizontal_gap_status: DeepBeamCheckStatus | None = None
    vertical_gap_status: DeepBeamCheckStatus | None = None
    aligned_status: DeepBeamCheckStatus | None = None
    aggregate_status: DeepBeamCheckStatus | None = None
    horizontal_clear_gap_mm: float | None = None
    vertical_clear_gap_mm: float | None = None
    minimum_horizontal_gap_mm: float | None = None
    minimum_vertical_gap_mm: float | None = None


@dataclass(frozen=True)
class DeepBeamAnchorageResult:
    """Development length and both support-face embedment checks."""

    design_steel_stress_nmm2: float
    design_bond_stress_nmm2: float
    development_length_mm: float
    required_embedment_mm: float
    left_embedment_mm: float
    right_embedment_mm: float
    left_available_mm: float | None
    right_available_mm: float | None
    left_status: DeepBeamCheckStatus
    right_status: DeepBeamCheckStatus

    status: DeepBeamCheckStatus = field(init=False)

    def __post_init__(self) -> None:
        ok = self.left_status is self.right_status is DeepBeamCheckStatus.PASS
        object.__setattr__(self, "status", _status(ok))


@dataclass(frozen=True)
class DeepBeamSideFaceDirectionResult:
    """Minimum area and spacing check for one side-face direction."""

    minimum_ratio: float
    required_area_mm2_per_m: float
    provided_area_mm2_per_m: float
    provided_ratio: float
    required_face_grid_count: int
    provided_face_grid_count: int
    maximum_spacing_mm: float
    provided_spacing_mm: float
    area_status: DeepBeamCheckStatus
    spacing_status: DeepBeamCheckStatus
    clear_gap_mm: float
    minimum_clear_gap_mm: float
    gap_status: DeepBeamCheckStatus
    status: DeepBeamCheckStatus = field(init=False)

    def __post_init__(self) -> None:
        ok = (
            self.area_status
            is self.spacing_status
            is self.gap_status
            is DeepBeamCheckStatus.PASS
        )
        object.__setattr__(self, "status", _status(ok))


@dataclass(frozen=True)
class DeepBeamReinforcementResult:
    """Composed disposition for the bounded Clause 29 reinforcement route."""

    input: DeepBeamReinforcementInput
    geometry: DeepBeamGeometryResult
    positive_tie: DeepBeamTieResult
    placement: DeepBeamPlacementResult
    continuity_status: DeepBeamCheckStatus
    anchorage: DeepBeamAnchorageResult
    vertical_side_face: DeepBeamSideFaceDirectionResult
    horizontal_side_face: DeepBeamSideFaceDirectionResult
    external_bearing_nodal_prerequisite_satisfied: bool
    source_refs: tuple[str, ...]
    qualified_review_required: bool = True
    complete_engineering_approval: bool = False

    status: DeepBeamCheckStatus = field(init=False)
    shear_deemed_satisfied_within_clause_29_scope: bool = field(init=False)

    def __post_init__(self) -> None:
        checks = (
            self.positive_tie.status,
            self.placement.status,
            self.continuity_status,
            self.anchorage.status,
            self.vertical_side_face.status,
            self.horizontal_side_face.status,
        )
        status = DeepBeamCheckStatus.PASS
        if (
            DeepBeamCheckStatus.FAIL in checks
            or not self.external_bearing_nodal_prerequisite_satisfied
        ):
            status = DeepBeamCheckStatus.FAIL
        elif DeepBeamCheckStatus.HOLD in checks:
            status = DeepBeamCheckStatus.HOLD
        object.__setattr__(self, "status", status)
        object.__setattr__(
            self,
            "shear_deemed_satisfied_within_clause_29_scope",
            status is DeepBeamCheckStatus.PASS,
        )


def _status(condition: bool) -> DeepBeamCheckStatus:
    return DeepBeamCheckStatus.PASS if condition else DeepBeamCheckStatus.FAIL


def _tie(
    bars: DeepBeamReinforcementInput, geometry: DeepBeamGeometryResult
) -> DeepBeamTieResult:
    action = bars.action
    fy = action.steel_grade_nmm2
    stress = fy / GAMMA_S
    demand_n = action.factored_positive_moment_knm * 1_000_000 / geometry.lever_arm_mm
    required = demand_n / stress
    provided = bars.main_bar_count * math.pi * bars.main_bar_diameter_mm**2 / 4
    capacity_n = provided * stress
    section = action.geometry
    # With only the furthest centre, the smallest possible d establishes
    # a necessary minimum. No centroid or complete fit can be inferred.
    level = bars.furthest_main_bar_from_tension_face_mm
    if bars.tie_layout is not None:
        level = (
            math.fsum(y for _, y in bars.tie_layout.bar_centres_mm)
            / bars.main_bar_count
        )
    depth = section.overall_depth_mm - level
    minimum = min_steel_area(section.beam_width_mm, max(0.0, depth), fy)
    maximum = max_steel_area(section.beam_width_mm, section.overall_depth_mm)
    resistance = capacity_n * geometry.lever_arm_mm / 1_000_000
    force_ok = action.factored_positive_moment_knm <= resistance
    return DeepBeamTieResult(
        force_status=_status(force_ok),
        required_area_mm2=required,
        hand_required_area_mm2=demand_n / design_steel_stress(fy),
        provided_area_mm2=provided,
        minimum_area_mm2=minimum,
        maximum_area_mm2=maximum,
        effective_depth_mm=depth if bars.tie_layout else None,
        design_steel_stress_nmm2=stress,
        required_force_kn=demand_n / 1000,
        provided_force_kn=capacity_n / 1000,
        moment_resistance_knm=resistance,
        status=_status(minimum <= provided <= maximum and force_ok),
    )


def _spacing(values: list[float], diameter: float) -> float | None:
    coordinates = sorted(values)
    return min(
        (b - a - diameter for a, b in zip(coordinates, coordinates[1:], strict=False)),
        default=None,
    )


def _placement(
    bars: DeepBeamReinforcementInput, geometry: DeepBeamGeometryResult
) -> DeepBeamPlacementResult:
    """Check the ordinary aligned-row envelope, then the actual supplied centres."""
    b = geometry.input.beam_width_mm
    d = bars.main_bar_diameter_mm
    r = d / 2
    h = bars.furthest_main_bar_from_tension_face_mm
    zone = geometry.positive_reinforcement_zone_depth_mm
    # Necessary bound even with no side grids or aggregate allowance.
    # No special vibrating or bundling credit. Use the full bar envelope
    # for the zone check while keeping the input datum at the centre.
    cover_floor = max(d, 15.0 if d <= 12 else 20.0)
    columns = max(0, 1 + math.floor((b - 2 * cover_floor - d) / (2 * d)))
    rows = max(0, 1 + math.floor((h - cover_floor - r) / (d + max(15, d))))
    in_zone = h + r <= zone
    slots = rows * columns
    can_fit = slots >= bars.main_bar_count
    result = DeepBeamPlacementResult(
        permitted_zone_depth_mm=zone,
        furthest_bar_distance_mm=h,
        furthest_bar_edge_mm=h + r,
        zone_status=_status(in_zone),
        maximum_aligned_bar_count=slots,
        packing_status=_status(can_fit),
        status=(
            DeepBeamCheckStatus.HOLD
            if in_zone and can_fit
            else DeepBeamCheckStatus.FAIL
        ),
    )
    layout = bars.tie_layout
    if layout is None:
        return result
    aggregate = layout.maximum_aggregate_size_mm
    cover = layout.nominal_cover_mm
    horizontal = _minimum_is456_bar_clearance_mm(aggregate, d, vertical=False)
    vertical = _minimum_is456_bar_clearance_mm(aggregate, d, vertical=True)
    by_height: dict[float, list[float]] = {}
    for x, y in layout.bar_centres_mm:
        by_height.setdefault(y, []).append(x)
    # Occupied columns must align with a common full row. Repeated
    # coordinates are retained in each row to expose coincident bars.
    columns_x = {x for x, _ in layout.bar_centres_mm}
    aligned = any(set(row) == columns_x for row in by_height.values())
    h_gap = _spacing([*columns_x], d)
    v_gap = _spacing(list(by_height), d)
    if any(len(row) != len(set(row)) for row in by_height.values()):
        h_gap = -d
    cover_ok = (
        cover >= cover_floor
        and min(min(by_height), geometry.input.overall_depth_mm - h) - r >= cover
    )
    # Reserve the entire crossed side grid on each reinforced face.
    # The single-grid profile takes the grid on the left.
    grid = bars.vertical_side_bar_diameter_mm + bars.horizontal_side_bar_diameter_mm
    side_gap = max(horizontal, bars.horizontal_side_bar_diameter_mm)
    left = min(columns_x) - r - cover
    right = b - max(columns_x) - r - cover
    fits_sides = left >= grid + side_gap and right >= (
        grid + side_gap if bars.face_grid_count == 2 else 0
    )
    fits_aggregate = 4 * aggregate <= min(b, geometry.input.overall_depth_mm)
    fits_h = h_gap is None or h_gap >= horizontal
    fits_v = v_gap is None or v_gap >= vertical
    return replace(
        result,
        cover_status=_status(cover_ok),
        side_space_status=_status(fits_sides),
        aligned_status=_status(aligned),
        aggregate_status=_status(fits_aggregate),
        horizontal_gap_status=_status(fits_h),
        vertical_gap_status=_status(fits_v),
        horizontal_clear_gap_mm=h_gap,
        vertical_clear_gap_mm=v_gap,
        minimum_horizontal_gap_mm=horizontal,
        minimum_vertical_gap_mm=vertical,
        status=_status(
            all(
                (
                    can_fit,
                    in_zone,
                    cover_ok,
                    fits_sides,
                    aligned,
                    fits_h,
                    fits_v,
                    fits_aggregate,
                )
            )
        ),
    )


def _anchorage(bars: DeepBeamReinforcementInput) -> DeepBeamAnchorageResult:
    """Full-stress straight development measured from each inner support face."""
    action = bars.action
    bond = tension_bond_nmm2(
        PLAIN_BOND_NMM2[min(40, action.concrete_grade_nmm2)], deformed=True
    )
    stress = design_steel_stress(action.steel_grade_nmm2)
    diameter = bars.main_bar_diameter_mm
    development = bond_length_mm(diameter, stress, bond)
    required = bond_length_mm(diameter, stress, bond, percent=80)
    left, right = bars.left_support_embedment_mm, bars.right_support_embedment_mm
    layout = bars.tie_layout
    left_limit = right_limit = None
    if layout is not None:
        left_limit = layout.left_end_distance_mm - layout.nominal_cover_mm
        right_limit = layout.right_end_distance_mm - layout.nominal_cover_mm
    return DeepBeamAnchorageResult(
        design_steel_stress_nmm2=stress,
        design_bond_stress_nmm2=bond,
        development_length_mm=development,
        required_embedment_mm=required,
        left_embedment_mm=left,
        right_embedment_mm=right,
        left_available_mm=left_limit,
        right_available_mm=right_limit,
        left_status=_status(
            left >= required and (left_limit is None or left <= left_limit)
        ),
        right_status=_status(
            right >= required and (right_limit is None or right <= right_limit)
        ),
    )


def _side_face_result(
    *,
    minimum_ratio: float,
    vertical_bars: bool,
    aggregate: float,
    beam_width_mm: float,
    face_grid_count: int,
    bar_diameter_mm: float,
    bar_spacing_mm: float,
) -> DeepBeamSideFaceDirectionResult:
    gross_area_mm2_per_m = beam_width_mm * 1000.0
    required_area_mm2_per_m = minimum_ratio * gross_area_mm2_per_m
    one_bar_area_mm2 = math.pi * bar_diameter_mm**2 / 4.0
    provided_area_mm2_per_m = (
        face_grid_count * one_bar_area_mm2 * 1000.0 / bar_spacing_mm
    )
    maximum_spacing_mm = min(3.0 * beam_width_mm, 450.0)
    gap = bar_spacing_mm - bar_diameter_mm
    minimum_gap = _minimum_is456_bar_clearance_mm(
        aggregate, bar_diameter_mm, vertical=not vertical_bars
    )
    return DeepBeamSideFaceDirectionResult(
        clear_gap_mm=gap,
        minimum_clear_gap_mm=minimum_gap,
        gap_status=_status(gap >= minimum_gap),
        minimum_ratio=minimum_ratio,
        required_area_mm2_per_m=required_area_mm2_per_m,
        provided_area_mm2_per_m=provided_area_mm2_per_m,
        provided_ratio=provided_area_mm2_per_m / gross_area_mm2_per_m,
        required_face_grid_count=2 if beam_width_mm > 200.0 else 1,
        provided_face_grid_count=face_grid_count,
        maximum_spacing_mm=maximum_spacing_mm,
        provided_spacing_mm=bar_spacing_mm,
        area_status=_status(provided_area_mm2_per_m >= required_area_mm2_per_m),
        spacing_status=_status(bar_spacing_mm <= maximum_spacing_mm),
    )


@clause(
    "29.1",
    "29.2",
    "29.3.1",
    "29.3.4",
    "26.2.1",
    "26.2.1.1",
    "26.3.2",
    "26.4",
    "26.5.1.1",
    "32.5",
    "32.5.1",
    "32.5.2",
)
def check_simply_supported_deep_beam_reinforcement(
    reinforcement_input: DeepBeamReinforcementInput,
) -> DeepBeamReinforcementResult:
    """Check the caller-provided positive tie and side-face reinforcement.

    A vertical side-face ratio above one percent fails closed because the
    transverse-enclosure route remains outside this bounded implementation.
    """
    if not isinstance(reinforcement_input, DeepBeamReinforcementInput):
        raise DeepBeamContractError(
            "reinforcement_input must be a DeepBeamReinforcementInput"
        )

    action = reinforcement_input.action
    geometry = resolve_simply_supported_deep_beam_geometry(action.geometry)
    layout = reinforcement_input.tie_layout
    aggregate = layout.maximum_aggregate_size_mm if layout else 0.0
    vertical = _side_face_result(
        minimum_ratio=0.0012,
        vertical_bars=True,
        aggregate=aggregate,
        beam_width_mm=action.geometry.beam_width_mm,
        face_grid_count=reinforcement_input.face_grid_count,
        bar_diameter_mm=reinforcement_input.vertical_side_bar_diameter_mm,
        bar_spacing_mm=reinforcement_input.vertical_side_bar_spacing_mm,
    )
    if vertical.provided_ratio > 0.01:
        raise DeepBeamContractError(
            "vertical side-face reinforcement ratio above 0.01 requires the "
            "held transverse-enclosure route"
        )
    horizontal = _side_face_result(
        minimum_ratio=0.0020,
        vertical_bars=False,
        aggregate=aggregate,
        beam_width_mm=action.geometry.beam_width_mm,
        face_grid_count=reinforcement_input.face_grid_count,
        bar_diameter_mm=reinforcement_input.horizontal_side_bar_diameter_mm,
        bar_spacing_mm=reinforcement_input.horizontal_side_bar_spacing_mm,
    )

    return DeepBeamReinforcementResult(
        input=reinforcement_input,
        geometry=geometry,
        positive_tie=_tie(reinforcement_input, geometry),
        placement=_placement(reinforcement_input, geometry),
        continuity_status=_status(
            reinforcement_input.main_bars_continuous_between_supports
        ),
        anchorage=_anchorage(reinforcement_input),
        vertical_side_face=vertical,
        horizontal_side_face=horizontal,
        external_bearing_nodal_prerequisite_satisfied=(
            action.geometry.bearing_nodal_zone_verified
        ),
        source_refs=_SOURCE_REFS
        + (
            action.geometry.geometry_basis_reference,
            action.geometry.bearing_nodal_zone_reference,
            action.action_basis_reference,
            reinforcement_input.reinforcement_basis_reference,
        ),
    )
