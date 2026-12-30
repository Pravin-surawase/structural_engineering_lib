# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Bounded flexure, provided bars, and serviceability for flat slabs."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from numbers import Real
from typing import Literal

from structural_lib.codes.is456 import materials
from structural_lib.codes.is456.common.supplied_flexure import OppositeLayer
from structural_lib.codes.is456.flat_slab.geometry import (
    FlatSlabDirection,
    FlatSlabDirectionGeometry,
)
from structural_lib.codes.is456.flat_slab.models import (
    FlatSlabContractError,
    FlatSlabPanelInput,
)
from structural_lib.codes.is456.flat_slab.moments import (
    FlatSlabDirectionMoments,
    FlatSlabMomentResult,
    calculate_regular_interior_flat_slab_moments,
)
from structural_lib.codes.is456.slab._flexure import (
    calculate_ast_from_rectangular_stress_block,
)
from structural_lib.codes.is456.slab.detailing import (
    _FIT_SCOPE,
    ProvidedSlabBars,
    SlabReinforcementRegionResult,
    _check_strip_layers,
    _parallel_gap,
    _placed_depth_mm,
    _SlabClearance,
    check_slab_reinforcement_region,
)
from structural_lib.codes.is456.slab.models import SlabContractError
from structural_lib.codes.is456.slab.serviceability import (
    SlabServiceabilityInput,
    SlabServiceabilityResult,
    _basic_span_depth_limit,
    check_slab_span_depth_serviceability,
)
from structural_lib.codes.is456.traceability import clause

__all__ = [
    "FlatSlabBarLayout",
    "FlatSlabDetailingInput",
    "FlatSlabDirectionDetailingInput",
    "FlatSlabDirectionReinforcementResult",
    "FlatSlabRegionReinforcementResult",
    "FlatSlabReinforcementResult",
    "design_regular_interior_flat_slab_reinforcement",
]


_SOURCE_REFS = (
    "IS 456:2000 Cl. 23.2.1, 26.3.3, 26.5.2.1, 31.2.1, "
    "31.7.1, 31.7.2, 31.7.3, 38.1; Figure 16",
    "IS456-2000-A6",
    "INDIA-2-FLAT-G0-NO-DROP-STRAIGHT-BAR-BOUNDARY",
)
_BASE_CONTINUOUS_SPAN_DEPTH_LIMIT = 26.0
_FLAT_SLAB_SPAN_DEPTH_FACTOR = 0.9
_SUPPORT_TOP_EXTENSION_FACTOR = 0.30


def _positive_finite(value: float, field_name: str, unit: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise FlatSlabContractError(f"{field_name} must be a real value in {unit}")
    normalized = float(value)
    if not math.isfinite(normalized) or normalized <= 0.0:
        raise FlatSlabContractError(
            f"{field_name} must be finite and positive in {unit}"
        )
    return normalized


def _non_blank(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FlatSlabContractError(f"{field_name} must be a non-blank string")
    return value.strip()


@dataclass(frozen=True)
class FlatSlabBarLayout:
    """Two straight crossing rows per face, outermost row against clear cover.

    The inner row clears the largest perpendicular bar on that face. No
    additional gap, offsets or local changes of order are assumed.
    """

    top_clear_cover_mm: float
    bottom_clear_cover_mm: float
    top_outer_direction: Literal["x", "y"]
    bottom_outer_direction: Literal["x", "y"]
    bottom_development_and_restraint_reference: str | None = None

    def __post_init__(self) -> None:
        for name in ("top_clear_cover_mm", "bottom_clear_cover_mm"):
            object.__setattr__(
                self, name, _positive_finite(getattr(self, name), name, "mm")
            )
        for name in ("top_outer_direction", "bottom_outer_direction"):
            if getattr(self, name) not in ("x", "y"):
                raise FlatSlabContractError(f"{name} must be x or y")
        if self.bottom_development_and_restraint_reference is not None:
            name = "bottom_development_and_restraint_reference"
            object.__setattr__(
                self,
                name,
                _non_blank(self.bottom_development_and_restraint_reference, name),
            )


@dataclass(frozen=True)
class FlatSlabDirectionDetailingInput:
    """Caller-provided straight bars and support-top extension in one direction."""

    column_strip_negative_bars: ProvidedSlabBars
    column_strip_positive_bars: ProvidedSlabBars
    middle_strip_negative_bars: ProvidedSlabBars
    middle_strip_positive_bars: ProvidedSlabBars
    support_top_extension_from_face_mm: float

    def __post_init__(self) -> None:
        for name in (
            "column_strip_negative_bars",
            "column_strip_positive_bars",
            "middle_strip_negative_bars",
            "middle_strip_positive_bars",
        ):
            if not isinstance(getattr(self, name), ProvidedSlabBars):
                raise FlatSlabContractError(f"{name} must be a ProvidedSlabBars")
        object.__setattr__(
            self,
            "support_top_extension_from_face_mm",
            _positive_finite(
                self.support_top_extension_from_face_mm,
                "support_top_extension_from_face_mm",
                "mm",
            ),
        )


@dataclass(frozen=True)
class FlatSlabDetailingInput:
    """Bounded FLAT-C input with explicit bars and retained review evidence."""

    panel: FlatSlabPanelInput
    x: FlatSlabDirectionDetailingInput
    y: FlatSlabDirectionDetailingInput
    straight_bars_only: bool
    all_bottom_bars_continuous: bool
    splices_present: bool
    detailing_basis_reference: str
    serviceability_acceptance_reference: str
    serviceability_acceptance_acknowledged: bool
    bar_layout: FlatSlabBarLayout | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.panel, FlatSlabPanelInput):
            raise FlatSlabContractError("panel must be a FlatSlabPanelInput")
        for name in ("x", "y"):
            if not isinstance(getattr(self, name), FlatSlabDirectionDetailingInput):
                raise FlatSlabContractError(
                    f"{name} must be a FlatSlabDirectionDetailingInput"
                )
        if self.bar_layout is not None:
            layout = self.bar_layout
            if not isinstance(layout, FlatSlabBarLayout):
                raise FlatSlabContractError("bar_layout must be a FlatSlabBarLayout")
            occupied = (
                layout.top_clear_cover_mm
                + layout.bottom_clear_cover_mm
                + sum(
                    _largest_bar_mm(row, face)
                    for row in (self.x, self.y)
                    for face in ("negative", "positive")
                )
            )
            if occupied >= self.panel.geometry.overall_depth_mm:
                raise FlatSlabContractError(
                    "opposing bar mats must fit inside the slab with a clear gap"
                )
        if self.straight_bars_only is not True:
            raise FlatSlabContractError("straight_bars_only must be explicitly True")
        if self.all_bottom_bars_continuous is not True:
            raise FlatSlabContractError(
                "all_bottom_bars_continuous must be explicitly True"
            )
        if self.splices_present is not False:
            raise FlatSlabContractError("splices_present must be explicitly False")
        if self.serviceability_acceptance_acknowledged is not True:
            raise FlatSlabContractError(
                "serviceability_acceptance_acknowledged must be explicitly True"
            )
        object.__setattr__(
            self,
            "detailing_basis_reference",
            _non_blank(self.detailing_basis_reference, "detailing_basis_reference"),
        )
        object.__setattr__(
            self,
            "serviceability_acceptance_reference",
            _non_blank(
                self.serviceability_acceptance_reference,
                "serviceability_acceptance_reference",
            ),
        )


@dataclass(frozen=True)
class FlatSlabRegionReinforcementResult:
    """Sizing values are separate from provided_check.supplied_flexure."""

    region_id: str
    factored_moment_knm: float
    strip_width_mm: float
    ast_required_total_mm2: float | None
    ast_required_mm2_per_m: float | None
    neutral_axis_depth_mm: float | None
    limiting_neutral_axis_depth_mm: float
    limiting_moment_knm: float
    provided_check: SlabReinforcementRegionResult
    flat_slab_maximum_spacing_mm: float
    flat_slab_spacing_passed: bool
    signed_moment_knm: float
    effective_depth_mm: float
    opposite_basis: str
    opposite_area_mm2_per_m: float | None
    opposite_depth_mm: float | None
    opposite_strain: float | None
    opposite_steel_stress_n_per_mm2: float | None
    displaced_concrete_stress_n_per_mm2: float | None
    opposite_net_force_n_per_m: float | None
    status: Literal["PASS", "FAIL", "HOLD"]

    @property
    def is_adequate(self) -> bool:
        return self.status == "PASS"


@dataclass(frozen=True)
class FlatSlabDirectionReinforcementResult:
    """Four design regions and support-top extension in one direction."""

    direction: FlatSlabDirection
    column_strip_negative: FlatSlabRegionReinforcementResult
    column_strip_positive: FlatSlabRegionReinforcementResult
    middle_strip_negative: FlatSlabRegionReinforcementResult
    middle_strip_positive: FlatSlabRegionReinforcementResult
    required_support_top_extension_from_face_mm: float
    provided_support_top_extension_from_face_mm: float
    support_top_extension_passed: bool

    @property
    def regions(self) -> tuple[FlatSlabRegionReinforcementResult, ...]:
        return (
            self.column_strip_negative,
            self.column_strip_positive,
            self.middle_strip_negative,
            self.middle_strip_positive,
        )

    @property
    def is_adequate(self) -> bool:
        return self.support_top_extension_passed and all(
            region.is_adequate for region in self.regions
        )

    @property
    def has_failure(self) -> bool:
        return not self.support_top_extension_passed or any(
            r.status == "FAIL" for r in self.regions
        )


@dataclass(frozen=True)
class FlatSlabReinforcementResult:
    """Both-direction FLAT-C flexure/detailing and reviewed L/d comparison."""

    input: FlatSlabDetailingInput
    moments: FlatSlabMomentResult
    x: FlatSlabDirectionReinforcementResult
    y: FlatSlabDirectionReinforcementResult
    x_serviceability: SlabServiceabilityResult
    y_serviceability: SlabServiceabilityResult
    punching_effective_depth_mm: float
    direct_deflection_status: str
    crack_width_status: str
    source_refs: tuple[str, ...]
    limitations: tuple[str, ...]

    @property
    def is_reinforcement_and_detailing_adequate(self) -> bool:
        return self.x.is_adequate and self.y.is_adequate

    @property
    def is_span_depth_satisfied(self) -> bool:
        return self.x_serviceability.is_satisfied and self.y_serviceability.is_satisfied


def _largest_bar_mm(row: FlatSlabDirectionDetailingInput, face: str) -> float:
    if face == "negative":
        return max(
            row.column_strip_negative_bars.diameter_mm,
            row.middle_strip_negative_bars.diameter_mm,
        )
    return max(
        row.column_strip_positive_bars.diameter_mm,
        row.middle_strip_positive_bars.diameter_mm,
    )


def _design_region(
    *,
    region_id: str,
    signed_moment_knm: float,
    strip_width_mm: float,
    bars: ProvidedSlabBars,
    overall_depth_mm: float,
    effective_depth_mm: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
    opposite_basis: str,
    bottom: OppositeLayer | None,
    gap: _SlabClearance | None,
) -> FlatSlabRegionReinforcementResult:
    factored_moment_knm = abs(signed_moment_knm)
    limiting_neutral_axis_depth_mm = (
        materials.get_xu_max_d(fy_n_per_mm2) * effective_depth_mm
    )
    limiting_moment_knm = (
        0.36
        * fck_n_per_mm2
        * strip_width_mm
        * limiting_neutral_axis_depth_mm
        * (effective_depth_mm - 0.42 * limiting_neutral_axis_depth_mm)
        / 1e6
    )
    # Sizing stays singly reinforced. Retain all other results on overload.
    ast_required_total_mm2 = neutral_axis_depth_mm = ast_required_mm2_per_m = None
    width_m = strip_width_mm / 1000.0
    credited = bottom if opposite_basis == "developed_bottom" else None
    try:
        if factored_moment_knm <= limiting_moment_knm:
            ast_required_total_mm2, neutral_axis_depth_mm = (
                calculate_ast_from_rectangular_stress_block(
                    b_mm=strip_width_mm,
                    d_mm=effective_depth_mm,
                    factored_moment_knm=factored_moment_knm,
                    fck_n_per_mm2=fck_n_per_mm2,
                    fy_n_per_mm2=fy_n_per_mm2,
                )
            )
            ast_required_mm2_per_m = ast_required_total_mm2 / width_m
        provided_check = check_slab_reinforcement_region(
            region_id=region_id,
            required_for_moment_mm2_per_m=ast_required_mm2_per_m,
            bars=bars,
            overall_depth_mm=overall_depth_mm,
            effective_depth_mm=effective_depth_mm,
            fy_n_per_mm2=fy_n_per_mm2,
        )
        supplied = _check_strip_layers(
            bars=bars,
            moment_knm_per_m=signed_moment_knm / width_m,
            thickness_mm=overall_depth_mm,
            effective_depth_mm=effective_depth_mm,
            fck_n_per_mm2=fck_n_per_mm2,
            fy_n_per_mm2=fy_n_per_mm2,
            opposite=credited,
        )
    except SlabContractError as exc:
        raise FlatSlabContractError(str(exc)) from exc

    flat_slab_maximum_spacing_mm = 2.0 * overall_depth_mm
    spacing_passed = bars.spacing_mm <= flat_slab_maximum_spacing_mm
    held = opposite_basis in ("bottom_evidence_held", "top_extent_held")
    if gap is not None:
        provided_check = replace(
            provided_check, clearances=(*provided_check.clearances, gap)
        )
    failed = not provided_check.is_adequate or not spacing_passed
    if held:
        # A wholly yielded compression row with zero concrete displacement
        # bounds all possible beneficial contributions of this bottom area.
        if bottom is not None:
            upper = (
                0.36
                * fck_n_per_mm2
                * 1000
                * supplied.limiting_neutral_axis_mm
                / (fy_n_per_mm2 / 1.15)
                + bottom.area_mm2
            )
            failed |= supplied.provided_mm2_per_m > upper * (1.0 + 3e-12)
        supplied = replace(supplied, resistance_knm_per_m=None, moment_passed=None)
    else:
        failed |= not supplied.is_adequate
    strain = steel = concrete = force = None
    if credited is not None:
        strain, steel, concrete, force = credited.response(
            supplied.neutral_axis_mm, fck_n_per_mm2, fy_n_per_mm2
        )
    return FlatSlabRegionReinforcementResult(
        region_id=region_id,
        factored_moment_knm=factored_moment_knm,
        signed_moment_knm=signed_moment_knm,
        strip_width_mm=strip_width_mm,
        effective_depth_mm=effective_depth_mm,
        ast_required_total_mm2=ast_required_total_mm2,
        ast_required_mm2_per_m=ast_required_mm2_per_m,
        neutral_axis_depth_mm=neutral_axis_depth_mm,
        limiting_neutral_axis_depth_mm=limiting_neutral_axis_depth_mm,
        limiting_moment_knm=limiting_moment_knm,
        provided_check=replace(provided_check, supplied_flexure=supplied),
        flat_slab_maximum_spacing_mm=flat_slab_maximum_spacing_mm,
        flat_slab_spacing_passed=spacing_passed,
        opposite_basis=opposite_basis,
        opposite_area_mm2_per_m=bottom.area_mm2 if bottom is not None else None,
        opposite_depth_mm=bottom.depth_mm if bottom is not None else None,
        opposite_strain=strain,
        opposite_steel_stress_n_per_mm2=steel,
        displaced_concrete_stress_n_per_mm2=concrete,
        opposite_net_force_n_per_m=force,
        status="FAIL" if failed else "HOLD" if held else "PASS",
    )


def _design_direction(
    *,
    moments: FlatSlabDirectionMoments,
    geometry: FlatSlabDirectionGeometry,
    detailing: FlatSlabDirectionDetailingInput,
    crossing: FlatSlabDirectionDetailingInput,
    design: FlatSlabDetailingInput,
) -> FlatSlabDirectionReinforcementResult:
    panel = design.panel
    layout = design.bar_layout
    thickness = panel.geometry.overall_depth_mm
    axis = moments.direction.value

    def strip(
        name: str,
        width: float,
        top: ProvidedSlabBars,
        bottom: ProvidedSlabBars,
        negative: float,
        positive: float,
    ) -> tuple[FlatSlabRegionReinforcementResult, FlatSlabRegionReinforcementResult]:
        top_d = bottom_d = panel.geometry.conservative_effective_depth_mm
        support_basis = span_basis = "declared_single_layer"
        other = None
        gap = None
        if layout is not None:
            top_d = _placed_depth_mm(
                thickness,
                layout.top_clear_cover_mm,
                top.diameter_mm,
                (
                    0
                    if layout.top_outer_direction == axis
                    else _largest_bar_mm(crossing, "negative")
                ),
            )
            bottom_d = _placed_depth_mm(
                thickness,
                layout.bottom_clear_cover_mm,
                bottom.diameter_mm,
                (
                    0
                    if layout.bottom_outer_direction == axis
                    else _largest_bar_mm(crossing, "positive")
                ),
            )
            gap = _parallel_gap(
                thickness, top.diameter_mm, bottom.diameter_mm, top_d, bottom_d
            )
            # Only the continuous bottom row of this same strip crosses the support.
            other = OppositeLayer(bottom.area_mm2_per_m, thickness - bottom_d)
            support_basis = (
                "developed_bottom"
                if layout.bottom_development_and_restraint_reference
                else "bottom_evidence_held"
            )
            span_basis = (
                "top_extent_held"
                if 2 * detailing.support_top_extension_from_face_mm
                >= geometry.face_to_face_clear_span_mm
                else "top_terminated"
            )
        common = {
            "strip_width_mm": width,
            "overall_depth_mm": thickness,
            "fck_n_per_mm2": panel.material.concrete_grade_nmm2,
            "fy_n_per_mm2": panel.material.steel_grade_nmm2,
        }
        return (
            _design_region(
                region_id=f"{axis}.{name}_negative",
                signed_moment_knm=-negative,
                bars=top,
                effective_depth_mm=top_d,
                opposite_basis=support_basis,
                bottom=other,
                gap=gap,
                **common,
            ),
            _design_region(
                region_id=f"{axis}.{name}_positive",
                signed_moment_knm=positive,
                bars=bottom,
                effective_depth_mm=bottom_d,
                opposite_basis=span_basis,
                bottom=None,
                gap=gap,
                **common,
            ),
        )

    column_negative, column_positive = strip(
        "column_strip",
        geometry.column_strip_total_width_mm,
        detailing.column_strip_negative_bars,
        detailing.column_strip_positive_bars,
        moments.column_strip_negative_moment_knm,
        moments.column_strip_positive_moment_knm,
    )
    middle_negative, middle_positive = strip(
        "middle_strip",
        geometry.middle_strip_width_mm,
        detailing.middle_strip_negative_bars,
        detailing.middle_strip_positive_bars,
        moments.middle_strip_negative_moment_knm,
        moments.middle_strip_positive_moment_knm,
    )
    required_extension = (
        _SUPPORT_TOP_EXTENSION_FACTOR * geometry.governing_clear_span_mm
    )
    return FlatSlabDirectionReinforcementResult(
        direction=moments.direction,
        column_strip_negative=column_negative,
        column_strip_positive=column_positive,
        middle_strip_negative=middle_negative,
        middle_strip_positive=middle_positive,
        required_support_top_extension_from_face_mm=required_extension,
        provided_support_top_extension_from_face_mm=(
            detailing.support_top_extension_from_face_mm
        ),
        support_top_extension_passed=(
            detailing.support_top_extension_from_face_mm >= required_extension
        ),
    )


def _serviceability(
    *,
    effective_span_mm: float,
    effective_depth_mm: float,
    acceptance_reference: str,
) -> SlabServiceabilityResult:
    try:
        return check_slab_span_depth_serviceability(
            SlabServiceabilityInput(
                effective_span_mm=effective_span_mm,
                effective_depth_mm=effective_depth_mm,
                reviewed_base_span_depth_limit=_basic_span_depth_limit(
                    _BASE_CONTINUOUS_SPAN_DEPTH_LIMIT, effective_span_mm
                ),
                reviewed_aggregate_modification_factor=(_FLAT_SLAB_SPAN_DEPTH_FACTOR),
                limit_source_reference=(
                    "IS 456:2000 Cl. 23.2.1 and 31.2.1; " "INDIA-2-FLAT-G0-NO-DROP"
                ),
                limit_source_is_approved=True,
                qualified_acceptance_reference=acceptance_reference,
                qualified_acceptance_acknowledged=True,
            )
        )
    except SlabContractError as exc:
        raise FlatSlabContractError(str(exc)) from exc


@clause(
    "23.2.1",
    "26.3.3",
    "26.5.2.1",
    "31.2.1",
    "31.7.1",
    "31.7.2",
    "31.7.3",
    "Figure 16",
    "38.1",
)
def design_regular_interior_flat_slab_reinforcement(
    design_input: FlatSlabDetailingInput,
) -> FlatSlabReinforcementResult:
    """Design/check FLAT-C regions and reviewed L/d for the frozen panel."""
    if not isinstance(design_input, FlatSlabDetailingInput):
        raise FlatSlabContractError("design_input must be a FlatSlabDetailingInput")

    moments = calculate_regular_interior_flat_slab_moments(design_input.panel)
    geometry = moments.geometry
    panel_geometry = design_input.panel.geometry
    x = _design_direction(
        moments=moments.x,
        geometry=geometry.x,
        detailing=design_input.x,
        crossing=design_input.y,
        design=design_input,
    )
    y = _design_direction(
        moments=moments.y,
        geometry=geometry.y,
        detailing=design_input.y,
        crossing=design_input.x,
        design=design_input,
    )
    # Never increase a reviewed global depth. A shallower physical row governs.
    declared = panel_geometry.conservative_effective_depth_mm
    layout = design_input.bar_layout
    evidence = layout.bottom_development_and_restraint_reference if layout else None
    x_serviceability = _serviceability(
        effective_span_mm=geometry.x.centre_to_centre_span_mm,
        effective_depth_mm=min(declared, *(r.effective_depth_mm for r in x.regions)),
        acceptance_reference=design_input.serviceability_acceptance_reference,
    )
    y_serviceability = _serviceability(
        effective_span_mm=geometry.y.centre_to_centre_span_mm,
        effective_depth_mm=min(declared, *(r.effective_depth_mm for r in y.regions)),
        acceptance_reference=design_input.serviceability_acceptance_reference,
    )
    return FlatSlabReinforcementResult(
        input=design_input,
        moments=moments,
        x=x,
        y=y,
        x_serviceability=x_serviceability,
        y_serviceability=y_serviceability,
        punching_effective_depth_mm=min(
            declared,
            x.column_strip_negative.effective_depth_mm,
            y.column_strip_negative.effective_depth_mm,
        ),
        direct_deflection_status=x_serviceability.direct_deflection_status,
        crack_width_status=x_serviceability.crack_width_status,
        source_refs=_SOURCE_REFS
        + ("IS 456:2000 Cl. 38.1(f), Figs 21-23, Annex G",)
        + ((evidence,) if evidence else ())
        + (
            design_input.detailing_basis_reference,
            design_input.serviceability_acceptance_reference,
        ),
        limitations=(
            _FIT_SCOPE,
            (
                "Periodic areas at the declared depth exclude opposite steel and physical placement."
                if layout is None
                else "Straight crossed rows use the stated covers. Support interaction requires reviewed bottom development and restraint. Top steel reaching midspan requires separate review."
            ),
            "Direct deflection and crack-width calculations remain held.",
            "Bar selection, bends, splices, anchorage, and congestion design remain held.",
            "Only the no-drop equal-span square interior-panel Figure 16 boundary is admitted.",
            "Punching is a separate composed-workflow check; moment transfer remains held.",
        ),
    )
