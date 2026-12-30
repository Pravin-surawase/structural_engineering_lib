# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Strength and detailing checks for the bounded property-line strap."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum

from structural_lib.codes.is456.beam.detailing import get_bond_stress
from structural_lib.codes.is456.common.bond import bond_length_mm
from structural_lib.codes.is456.common.reinforcement import (
    max_steel_area,
    min_steel_area,
)
from structural_lib.codes.is456.common.stress_blocks import (
    calculate_ast_from_rectangular_stress_block,
    concrete_compressive_force,
    concrete_moment_capacity,
)
from structural_lib.codes.is456.common.supplied_flexure import (
    SuppliedLayerResistance,
    check_supplied_layer,
)
from structural_lib.codes.is456.strap_footing.analysis import (
    StrapFootingAnalysisResult,
    StrapFootingMomentRegion,
    StrapFootingTensionFace,
    analyze_property_line_strap_footing,
)
from structural_lib.codes.is456.strap_footing.models import (
    StrapFootingContractError,
    StrapFootingDesignInput,
)
from structural_lib.codes.is456.strap_footing.placement import (
    StrapFootingPlacementResult,
    resolve_placement,
)
from structural_lib.codes.is456.tables import get_tc_max_value, get_tc_value
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.constants import GAMMA_S

__all__ = [
    "StrapFootingDesignDisposition",
    "StrapFootingFlexureResult",
    "StrapFootingShearResult",
    "StrapFootingSideFaceResult",
    "StrapFootingStrengthResult",
    "check_property_line_strap_footing_strength",
]


_SOURCE_REFS = (
    "IS456-2000-A5:sha256:964e270593392a0dea28b8c7c9ff1e0e730bbea912f8a903e8a86c7bb34d9264",
    "IS456-AMD6-2024:sha256:4fc24999d133d6197088d6998da4ac4020f08bfd24c7bbcf9c24e8aa1a388881",
    "NPTEL-AFE-C3-STRAP Section 3.6.1 and Fig. 3.2",
    "INDIA-2-STRAP-HAND-01",
)
_CLAUSE_REFS = (
    "IS 456:2000 Cl. 23.0, 26.2.1, 26.2.1.1, 26.3.2 and 26.4",
    "IS 456:2000 Cl. 26.5.1.1, 26.5.1.3, 26.5.1.5 and 26.5.1.6",
    "IS 456:2000 Cl. 26.4.2.2, 38.1(f), Fig. 23 and Annex G-1.1",
    "IS 456:2000 Cl. 40.1, 40.2 and 40.4; Tables 19 and 20",
)
_LIMITATIONS = (
    "Only the G0-frozen property-line two-footing equal-pressure system is represented.",
    "Footing slabs, transfer regions, soil capacity, settlement and connections remain externally verified.",
    "No coated, bundled, spliced, curtailed or automatically selected reinforcement.",
    "Positioned rows are continuous and uniformly spaced across the inside of the link. No opposite or side steel credit.",
    "Supplied row centres govern each face. Without them only the approved common depth and necessary fit bounds are checked.",
    "The cross-section screen excludes link bends, closures and erection tolerances. Never use capacities for an invalid depth or arrangement.",
    "Check shear on each side of a moment reversal with the local tension row. Service deflection and cracking are outside this check.",
    "Vertical closed stirrups and straight anchorage into both footings only. Runs must fit before the far cover.",
    "Pad punching, obstruction-free embedment and load transfer require separate evidence.",
    "Qualified engineering review is required; software output is not professional approval.",
)
_SIDE_FACE_RATIO_TOTAL = 0.001
_SIDE_FACE_DEPTH_THRESHOLD_MM = 750.0
_MAX_SIDE_FACE_SPACING_MM = 300.0


class StrapFootingDesignDisposition(StrEnum):
    """Aggregate outcomes admitted by the bounded strength workflow."""

    PASS = "PASS"  # nosec B105 - engineering disposition, not a credential
    FAIL = "FAIL"


@dataclass(frozen=True)
class StrapFootingFlexureResult:
    """Independent section and end checks for each primary row.

    The legacy governing tension face identifies the absolute peak demand.
    The controlling face ranks failed rows first, then moment utilization.
    A missing capacity leaves equilibrium available for diagnosis only.
    """

    governing_tension_face: StrapFootingTensionFace
    controlling_face: StrapFootingTensionFace
    top_moment_signed_kn_m: float
    bottom_moment_signed_kn_m: float
    top_supplied_flexure: SuppliedLayerResistance
    bottom_supplied_flexure: SuppliedLayerResistance
    top_moment_utilization: float | None
    bottom_moment_utilization: float | None
    maximum_steel_each_face_mm2: float
    exterior_anchorage_maximum_mm: float
    interior_anchorage_maximum_mm: float
    top_anchorage_exterior_is_safe: bool
    top_anchorage_interior_is_safe: bool
    bottom_anchorage_exterior_is_safe: bool
    bottom_anchorage_interior_is_safe: bool
    factored_moment_demand_kn_m: float
    top_moment_demand_kn_m: float
    top_moment_x_mm: float | None
    bottom_moment_demand_kn_m: float
    bottom_moment_x_mm: float | None
    top_maximum_effective_depth_mm: float
    bottom_maximum_effective_depth_mm: float
    top_effective_depth_is_possible: bool
    bottom_effective_depth_is_possible: bool
    top_moment_capacity_is_safe: bool
    bottom_moment_capacity_is_safe: bool
    limiting_singly_reinforced_moment_kn_m: float
    top_limiting_moment_kn_m: float
    bottom_limiting_moment_kn_m: float
    top_minimum_steel_mm2: float
    bottom_minimum_steel_mm2: float
    exact_flexural_steel_required_mm2: float | None
    exact_neutral_axis_depth_mm: float | None
    beam_minimum_steel_required_mm2: float
    top_steel_required_mm2: float | None
    bottom_steel_required_mm2: float | None
    top_steel_provided_mm2: float
    bottom_steel_provided_mm2: float
    top_neutral_axis_depth_mm: float
    bottom_neutral_axis_depth_mm: float
    top_moment_capacity_kn_m: float | None
    bottom_moment_capacity_kn_m: float | None
    top_clear_spacing_mm: float
    bottom_clear_spacing_mm: float
    minimum_top_clear_spacing_mm: float
    minimum_bottom_clear_spacing_mm: float
    nominal_cover_mm: float
    required_nominal_cover_mm: float
    tension_design_bond_stress_nmm2: float
    top_development_length_required_mm: float
    bottom_development_length_required_mm: float
    top_anchorage_exterior_available_mm: float
    top_anchorage_interior_available_mm: float
    bottom_anchorage_exterior_available_mm: float
    bottom_anchorage_interior_available_mm: float
    singly_reinforced_capacity_is_sufficient: bool
    top_area_is_safe: bool
    bottom_area_is_safe: bool
    top_section_is_under_reinforced: bool
    bottom_section_is_under_reinforced: bool
    top_clear_spacing_is_safe: bool
    bottom_clear_spacing_is_safe: bool
    nominal_cover_is_safe: bool
    top_anchorage_is_safe: bool
    bottom_anchorage_is_safe: bool
    is_safe: bool


@dataclass(frozen=True)
class StrapFootingSideFaceResult:
    """Side-face steel and vertical spacing check for the deep strap web."""

    required: bool
    required_total_area_mm2: float
    required_area_each_face_mm2: float
    provided_area_each_face_mm2: float
    provided_total_area_mm2: float
    provided_vertical_spacing_mm: float
    row_fit_is_possible: bool
    maximum_vertical_spacing_mm: float
    area_is_safe: bool
    spacing_is_safe: bool
    is_safe: bool


@dataclass(frozen=True)
class StrapFootingShearResult:
    """Table 19/20 shear and supplied vertical-stirrup check."""

    tension_face: StrapFootingTensionFace
    shear_x_mm: float
    shear_signed_kn: float
    shear_reserve_kn: float
    effective_depth_mm: float
    effective_depth_is_possible: bool
    factored_shear_demand_kn: float
    tension_reinforcement_area_mm2: float
    tension_reinforcement_percent: float
    table_19_lookup_reinforcement_percent: float
    nominal_shear_stress_nmm2: float
    concrete_design_shear_strength_nmm2: float
    maximum_design_shear_stress_nmm2: float
    concrete_shear_capacity_kn: float
    stirrup_carried_shear_required_kn: float
    stirrup_area_provided_mm2: float
    minimum_stirrup_area_at_provided_spacing_mm2: float
    stirrup_shear_capacity_provided_kn: float
    provided_stirrup_spacing_mm: float
    maximum_stirrup_spacing_mm: float
    maximum_stress_is_safe: bool
    minimum_stirrup_area_is_safe: bool
    stirrup_strength_is_safe: bool
    stirrup_spacing_is_safe: bool
    is_safe: bool


@dataclass(frozen=True)
class StrapFootingStrengthResult:
    """Composed service, strength and detailing disposition.

    ``shear`` is the limiting regional check. The absolute peak shear is
    in ``actions.factored_clear_strap``. All regions must pass independently.
    """

    input: StrapFootingDesignInput
    actions: StrapFootingAnalysisResult
    placement: StrapFootingPlacementResult
    flexure: StrapFootingFlexureResult
    side_face: StrapFootingSideFaceResult
    shear: StrapFootingShearResult
    shear_checks: tuple[StrapFootingShearResult, ...]
    disposition: StrapFootingDesignDisposition
    reasons: tuple[str, ...]
    clause_refs: tuple[str, ...]
    source_refs: tuple[str, ...]
    limitations: tuple[str, ...]
    qualified_review_required: bool = True
    complete_engineering_approval: bool = False

    @property
    def is_safe_within_supported_scope(self) -> bool:
        """Return whether every represented comparison passes."""

        return self.disposition is StrapFootingDesignDisposition.PASS


def _bar_area_mm2(diameter_mm: float) -> float:
    return math.pi * diameter_mm**2 / 4.0


@dataclass(frozen=True)
class _FaceCheck:
    face: StrapFootingTensionFace
    moment: float
    layer: SuppliedLayerResistance
    limit: float
    axis: float | None
    exact: float | None
    minimum: float
    required: float | None
    provided: float
    area_ok: bool
    clear: float
    min_clear: float
    development: float
    exterior_ok: bool
    interior_ok: bool

    @property
    def safe(self) -> bool:
        return (
            self.area_ok
            and self.layer.moment_passed is True
            and self.exterior_ok
            and self.interior_ok
        )

    @property
    def ratio(self) -> float | None:
        resistance = self.layer.resistance_kn_m
        return None if resistance is None else abs(self.moment) / resistance


def _check_flexure(
    footing_input: StrapFootingDesignInput,
    actions: StrapFootingAnalysisResult,
    placement: StrapFootingPlacementResult,
) -> StrapFootingFlexureResult:
    geometry = footing_input.analysis.geometry
    material = footing_input.material
    steel = footing_input.reinforcement
    width = geometry.strap_width_mm
    fck = material.strap_concrete_grade_nmm2
    fy = material.steel_grade_nmm2
    span = actions.factored_clear_strap
    maximum = max_steel_area(width, geometry.strap_overall_depth_mm)
    bond = get_bond_stress(fck, "deformed")
    # Straight bars start at the pad face. Even with unobstructed pads a
    # claimed run cannot extend through the far concrete cover (26.4.2.2).
    end_cover = max(50.0, steel.nominal_cover_mm)
    exterior_max = geometry.exterior_footing_length_mm - end_cover
    interior_max = geometry.interior_footing_length_mm - end_cover
    inset = steel.nominal_cover_mm + steel.stirrup_diameter_mm

    def check(
        face: StrapFootingTensionFace,
        moment: float,
        depth: float,
        depth_ok: bool,
        count: int,
        diameter: float,
        exterior: float,
        interior: float,
    ) -> _FaceCheck:
        provided = count * _bar_area_mm2(diameter)
        clear = (width - 2 * inset - count * diameter) / (count - 1)
        min_clear = max(diameter, steel.maximum_aggregate_size_mm + 5.0, 25.0)
        layer = check_supplied_layer(
            width_mm=width,
            d_mm=depth,
            area_mm2=provided,
            moment_kn_m=moment,
            fck_n_per_mm2=fck,
            fy_n_per_mm2=fy,
        )
        if not (
            depth_ok
            and placement.fits_inside_links
            and placement.clear_gaps_are_adequate
            and clear >= min_clear
        ):
            # The equilibrium is diagnostic. Do not expose a usable capacity
            # or a demand comparison for steel that cannot occupy this row.
            layer = replace(layer, resistance_kn_m=None, moment_passed=None)

        minimum = min_steel_area(width, depth, fy)
        limit = (
            concrete_moment_capacity(fck, width, layer.limiting_neutral_axis_mm, depth)
            / 1e6
        )
        axis = exact = None
        required: float | None = minimum
        demand = abs(moment)
        if demand > limit and not math.isclose(demand, limit, rel_tol=1e-12):
            required = None
        elif demand:
            # Invert the same concrete block. Size on the Fig. 23 plateau
            # reached at the limiting tension strain, as in the supplied check.
            _, axis = calculate_ast_from_rectangular_stress_block(
                b_mm=width,
                d_mm=depth,
                factored_moment_knm=demand,
                fck_n_per_mm2=fck,
                fy_n_per_mm2=fy,
            )
            exact = concrete_compressive_force(fck, width, axis) / (fy / GAMMA_S)
            required = max(minimum, exact)
        area_ok = (
            required is not None
            and provided <= maximum
            and (
                provided >= required or math.isclose(provided, required, rel_tol=1e-12)
            )
        )
        development = bond_length_mm(diameter, 0.87 * fy, bond)
        return _FaceCheck(
            face=face,
            moment=moment,
            layer=layer,
            limit=limit,
            axis=axis,
            exact=exact,
            minimum=minimum,
            required=required,
            provided=provided,
            area_ok=area_ok,
            clear=clear,
            min_clear=min_clear,
            development=development,
            exterior_ok=development <= exterior <= exterior_max,
            interior_ok=development <= interior <= interior_max,
        )

    top = check(
        StrapFootingTensionFace.TOP,
        min(0.0, span.minimum_moment_kn_m),
        placement.top_effective_depth_mm,
        placement.top_depth_is_possible,
        steel.top_bar_count,
        steel.top_bar_diameter_mm,
        steel.available_top_anchorage_exterior_mm,
        steel.available_top_anchorage_interior_mm,
    )
    bottom = check(
        StrapFootingTensionFace.BOTTOM,
        max(0.0, span.maximum_moment_kn_m),
        placement.bottom_effective_depth_mm,
        placement.bottom_depth_is_possible,
        steel.bottom_bar_count,
        steel.bottom_bar_diameter_mm,
        steel.available_bottom_anchorage_exterior_mm,
        steel.available_bottom_anchorage_interior_mm,
    )
    # Preserve legacy absolute-peak fields. A smaller demand may govern the
    # supplied section. Surface failures before ranking comparable ratios.
    peak = top if span.governing_tension_face is StrapFootingTensionFace.TOP else bottom
    control = max(
        (top, bottom),
        key=lambda row: (
            not row.safe,
            row.ratio is None,
            row.ratio or 0.0,
            abs(row.moment),
        ),
    )
    cover_safe = steel.nominal_cover_mm >= max(
        steel.required_nominal_cover_mm, steel.stirrup_diameter_mm
    ) and inset >= max(
        steel.top_bar_diameter_mm,
        steel.bottom_bar_diameter_mm,
        steel.side_face_bar_diameter_mm,
    )
    return StrapFootingFlexureResult(
        governing_tension_face=span.governing_tension_face,
        controlling_face=control.face,
        factored_moment_demand_kn_m=span.governing_moment_demand_kn_m,
        top_moment_signed_kn_m=top.moment,
        bottom_moment_signed_kn_m=bottom.moment,
        top_moment_demand_kn_m=abs(top.moment),
        top_moment_x_mm=span.minimum_moment_x_mm if top.moment else None,
        bottom_moment_demand_kn_m=bottom.moment,
        bottom_moment_x_mm=span.maximum_moment_x_mm if bottom.moment else None,
        top_maximum_effective_depth_mm=placement.top_maximum_effective_depth_mm,
        bottom_maximum_effective_depth_mm=placement.bottom_maximum_effective_depth_mm,
        top_effective_depth_is_possible=placement.top_depth_is_possible,
        bottom_effective_depth_is_possible=placement.bottom_depth_is_possible,
        top_moment_capacity_is_safe=top.layer.moment_passed is True,
        bottom_moment_capacity_is_safe=bottom.layer.moment_passed is True,
        limiting_singly_reinforced_moment_kn_m=peak.limit,
        top_limiting_moment_kn_m=top.limit,
        bottom_limiting_moment_kn_m=bottom.limit,
        top_minimum_steel_mm2=top.minimum,
        bottom_minimum_steel_mm2=bottom.minimum,
        maximum_steel_each_face_mm2=maximum,
        exact_flexural_steel_required_mm2=peak.exact,
        exact_neutral_axis_depth_mm=peak.axis,
        beam_minimum_steel_required_mm2=peak.minimum,
        top_steel_required_mm2=top.required,
        bottom_steel_required_mm2=bottom.required,
        top_steel_provided_mm2=top.provided,
        bottom_steel_provided_mm2=bottom.provided,
        top_supplied_flexure=top.layer,
        bottom_supplied_flexure=bottom.layer,
        top_neutral_axis_depth_mm=top.layer.neutral_axis_mm,
        bottom_neutral_axis_depth_mm=bottom.layer.neutral_axis_mm,
        top_moment_capacity_kn_m=top.layer.resistance_kn_m,
        bottom_moment_capacity_kn_m=bottom.layer.resistance_kn_m,
        top_moment_utilization=top.ratio,
        bottom_moment_utilization=bottom.ratio,
        top_clear_spacing_mm=top.clear,
        bottom_clear_spacing_mm=bottom.clear,
        minimum_top_clear_spacing_mm=top.min_clear,
        minimum_bottom_clear_spacing_mm=bottom.min_clear,
        nominal_cover_mm=steel.nominal_cover_mm,
        required_nominal_cover_mm=steel.required_nominal_cover_mm,
        tension_design_bond_stress_nmm2=bond,
        top_development_length_required_mm=top.development,
        bottom_development_length_required_mm=bottom.development,
        top_anchorage_exterior_available_mm=steel.available_top_anchorage_exterior_mm,
        top_anchorage_interior_available_mm=steel.available_top_anchorage_interior_mm,
        bottom_anchorage_exterior_available_mm=steel.available_bottom_anchorage_exterior_mm,
        bottom_anchorage_interior_available_mm=steel.available_bottom_anchorage_interior_mm,
        exterior_anchorage_maximum_mm=exterior_max,
        interior_anchorage_maximum_mm=interior_max,
        top_anchorage_exterior_is_safe=top.exterior_ok,
        top_anchorage_interior_is_safe=top.interior_ok,
        bottom_anchorage_exterior_is_safe=bottom.exterior_ok,
        bottom_anchorage_interior_is_safe=bottom.interior_ok,
        singly_reinforced_capacity_is_sufficient=top.required is not None
        and bottom.required is not None,
        top_area_is_safe=top.area_ok,
        bottom_area_is_safe=bottom.area_ok,
        top_section_is_under_reinforced=top.layer.strain_passed,
        bottom_section_is_under_reinforced=bottom.layer.strain_passed,
        top_clear_spacing_is_safe=top.clear >= top.min_clear,
        bottom_clear_spacing_is_safe=bottom.clear >= bottom.min_clear,
        nominal_cover_is_safe=cover_safe,
        top_anchorage_is_safe=top.exterior_ok and top.interior_ok,
        bottom_anchorage_is_safe=bottom.exterior_ok and bottom.interior_ok,
        is_safe=top.safe and bottom.safe and cover_safe,
    )


def _check_side_face(
    footing_input: StrapFootingDesignInput,
    placement: StrapFootingPlacementResult,
) -> StrapFootingSideFaceResult:
    geometry = footing_input.analysis.geometry
    reinforcement = footing_input.reinforcement
    required = geometry.strap_overall_depth_mm > _SIDE_FACE_DEPTH_THRESHOLD_MM
    required_total = (
        _SIDE_FACE_RATIO_TOTAL
        * geometry.strap_width_mm
        * geometry.strap_overall_depth_mm
        if required
        else 0.0
    )
    required_each = required_total / 2.0
    provided_each = reinforcement.side_face_bar_count_each_face * _bar_area_mm2(
        reinforcement.side_face_bar_diameter_mm
    )
    area_safe = provided_each >= required_each
    maximum_pitch = min(_MAX_SIDE_FACE_SPACING_MM, geometry.strap_width_mm)
    # Also limit uncovered end intervals when actual row centres are known.
    greatest_pitch = (
        placement.largest_positioned_pitch_mm
        or reinforcement.side_face_vertical_spacing_mm
    )
    # The two minimum approved depths bound the main-row separation from
    # below, even when no drawing is available. Both end intervals must fit.
    separation = 2 * placement.declared_depth_mm - geometry.strap_overall_depth_mm
    spread = (
        reinforcement.side_face_bar_count_each_face - 1
    ) * reinforcement.side_face_vertical_spacing_mm
    spacing_safe = not required or (
        greatest_pitch <= maximum_pitch and separation <= spread + 2 * maximum_pitch
    )
    row_fit = placement.fits_inside_links and placement.clear_gaps_are_adequate
    return StrapFootingSideFaceResult(
        row_fit_is_possible=row_fit,
        required=required,
        required_total_area_mm2=required_total,
        required_area_each_face_mm2=required_each,
        provided_area_each_face_mm2=provided_each,
        provided_total_area_mm2=2.0 * provided_each,
        provided_vertical_spacing_mm=reinforcement.side_face_vertical_spacing_mm,
        maximum_vertical_spacing_mm=(maximum_pitch if required else 0.0),
        area_is_safe=area_safe,
        spacing_is_safe=spacing_safe,
        is_safe=area_safe and spacing_safe and row_fit,
    )


def _check_shear(
    footing_input: StrapFootingDesignInput,
    region: StrapFootingMomentRegion,
    flexure: StrapFootingFlexureResult,
    placement: StrapFootingPlacementResult,
) -> StrapFootingShearResult:
    geometry = footing_input.analysis.geometry
    material = footing_input.material
    reinforcement = footing_input.reinforcement
    width = geometry.strap_width_mm
    if region.tension_face is StrapFootingTensionFace.TOP:
        depth = placement.top_effective_depth_mm
        depth_ok = placement.top_depth_is_possible
        tension_area = flexure.top_steel_provided_mm2
    elif region.tension_face is StrapFootingTensionFace.BOTTOM:
        depth = placement.bottom_effective_depth_mm
        depth_ok = placement.bottom_depth_is_possible
        tension_area = flexure.bottom_steel_provided_mm2
    else:
        depth = min(
            placement.top_effective_depth_mm, placement.bottom_effective_depth_mm
        )
        depth_ok = (
            placement.top_depth_is_possible and placement.bottom_depth_is_possible
        )
        tension_area = 0.0
    # Keep the arithmetic for diagnosis, but a missing physical row cannot pass.
    fit = placement.fits_inside_links and placement.clear_gaps_are_adequate
    if region.tension_face is StrapFootingTensionFace.TOP:
        fit = fit and flexure.top_clear_spacing_is_safe
    elif region.tension_face is StrapFootingTensionFace.BOTTOM:
        fit = fit and flexure.bottom_clear_spacing_is_safe
    # Cl. 40.4 and 26.5.1.6 cap vertical-stirrup design strength at 415.
    # Longitudinal steel retains its supplied grade in the flexure check.
    fy = min(material.steel_grade_nmm2, 415.0)
    fck = material.strap_concrete_grade_nmm2
    demand = abs(region.shear_signed_kn)
    steel_percent = 100.0 * tension_area / (width * depth)
    lookup_percent = min(max(steel_percent, 0.15), 3.0)
    tau_v = demand * 1000.0 / (width * depth)
    tau_c = get_tc_value(fck, lookup_percent) if tension_area else 0.0
    tau_c_max = get_tc_max_value(fck)
    concrete_capacity = tau_c * width * depth / 1000.0
    required_stirrup_shear = max(demand - concrete_capacity, 0.0)
    stirrup_area = reinforcement.stirrup_leg_count * _bar_area_mm2(
        reinforcement.stirrup_diameter_mm
    )
    minimum_area = 0.4 * width * reinforcement.stirrup_spacing_mm / (0.87 * fy)
    provided_capacity = (
        0.87 * fy * stirrup_area * depth / reinforcement.stirrup_spacing_mm / 1000.0
    )
    maximum_spacing = min(0.75 * depth, 300.0)
    maximum_safe = tau_v <= tau_c_max
    minimum_safe = stirrup_area >= minimum_area
    strength_safe = provided_capacity >= required_stirrup_shear
    spacing_safe = reinforcement.stirrup_spacing_mm <= maximum_spacing
    return StrapFootingShearResult(
        tension_face=region.tension_face,
        shear_x_mm=region.shear_x_mm,
        effective_depth_mm=depth,
        effective_depth_is_possible=depth_ok,
        shear_signed_kn=region.shear_signed_kn,
        shear_reserve_kn=min(
            tau_c_max * width * depth / 1000.0, concrete_capacity + provided_capacity
        )
        - demand,
        factored_shear_demand_kn=demand,
        tension_reinforcement_area_mm2=tension_area,
        tension_reinforcement_percent=steel_percent,
        table_19_lookup_reinforcement_percent=lookup_percent,
        nominal_shear_stress_nmm2=tau_v,
        concrete_design_shear_strength_nmm2=tau_c,
        maximum_design_shear_stress_nmm2=tau_c_max,
        concrete_shear_capacity_kn=concrete_capacity,
        stirrup_carried_shear_required_kn=required_stirrup_shear,
        stirrup_area_provided_mm2=stirrup_area,
        minimum_stirrup_area_at_provided_spacing_mm2=minimum_area,
        stirrup_shear_capacity_provided_kn=provided_capacity,
        provided_stirrup_spacing_mm=reinforcement.stirrup_spacing_mm,
        maximum_stirrup_spacing_mm=maximum_spacing,
        maximum_stress_is_safe=maximum_safe,
        minimum_stirrup_area_is_safe=minimum_safe,
        stirrup_strength_is_safe=strength_safe,
        stirrup_spacing_is_safe=spacing_safe,
        is_safe=all(
            (depth_ok, fit, maximum_safe, minimum_safe, strength_safe, spacing_safe)
        ),
    )


@clause(
    "23.0",
    "26.2.1",
    "26.2.1.1",
    "26.3.2",
    "26.4",
    "26.4.2.2",
    "26.5.1.1",
    "26.5.1.3",
    "26.5.1.5",
    "26.5.1.6",
    "38.1",
    "G-1.1",
    "40.1",
    "40.2",
    "40.4",
)
def check_property_line_strap_footing_strength(
    footing_input: StrapFootingDesignInput,
) -> StrapFootingStrengthResult:
    """Check the G0-frozen strap reinforcement and detailing schedule.

    Valid but inadequate provision returns ``FAIL``. Inputs outside the frozen
    geometry, action, material, or detailing contract raise the typed contract
    error without producing a disposition.
    """

    if not isinstance(footing_input, StrapFootingDesignInput):
        raise StrapFootingContractError(
            "footing_input must be a StrapFootingDesignInput"
        )
    actions = analyze_property_line_strap_footing(footing_input.analysis)
    placement = resolve_placement(footing_input)
    flexure = _check_flexure(footing_input, actions, placement)
    side_face = _check_side_face(footing_input, placement)
    checks = tuple(
        _check_shear(footing_input, region, flexure, placement)
        for region in actions.factored_clear_strap.regions
    )
    shear = min(checks, key=lambda check: (check.is_safe, check.shear_reserve_kn))
    shear_safe = all(check.is_safe for check in checks)
    reasons: list[str] = []
    if not actions.gross_service_bearing_within_allowable:
        reasons.append("Approved gross service bearing pressure is exceeded.")
    if not placement.fits_inside_links:
        reasons.append("The longitudinal or side rows cannot fit inside the links.")
    if not placement.clear_gaps_are_adequate:
        reasons.append("Clear gaps between the main or side rows are inadequate.")
    if not flexure.is_safe:
        reasons.append("Supplied longitudinal flexure/detailing is inadequate.")
        for face, possible, area, layer, clear, anchor in (
            (
                "Top",
                flexure.top_effective_depth_is_possible,
                flexure.top_area_is_safe,
                flexure.top_supplied_flexure,
                flexure.top_clear_spacing_is_safe,
                flexure.top_anchorage_is_safe,
            ),
            (
                "Bottom",
                flexure.bottom_effective_depth_is_possible,
                flexure.bottom_area_is_safe,
                flexure.bottom_supplied_flexure,
                flexure.bottom_clear_spacing_is_safe,
                flexure.bottom_anchorage_is_safe,
            ),
        ):
            if not possible:
                reasons.append(
                    f"{face} row depth conflicts with the approved depth or the link envelope."
                )
            if not clear:
                reasons.append(f"{face} row lacks horizontal clearance.")
            if not layer.strain_passed:
                reasons.append(f"{face} row tension strain is below the minimum.")
            if not area or layer.moment_passed is False:
                reasons.append(
                    f"{face} row fails the required steel or usable moment capacity check."
                )
            if not anchor:
                reasons.append(
                    f"{face} row lacks valid straight anchorage at one or both ends. Check development and covered pad length."
                )
    if not side_face.area_is_safe or not side_face.spacing_is_safe:
        reasons.append("Supplied side-face area or vertical spacing is inadequate.")
    for check in checks:
        if not check.effective_depth_is_possible:
            reasons.append(
                f"Shear resistance for {check.tension_face.value} tension has an invalid depth."
            )
        elif not check.is_safe:
            reasons.append(
                f"Shear check fails in the {check.tension_face.value} tension region at x={check.shear_x_mm:.3f} mm."
            )
    if not reasons:
        reasons.append(
            "Every represented service, strength and detailing check passes."
        )
    disposition = (
        StrapFootingDesignDisposition.PASS
        if actions.gross_service_bearing_within_allowable
        and flexure.is_safe
        and side_face.is_safe
        and shear_safe
        else StrapFootingDesignDisposition.FAIL
    )
    return StrapFootingStrengthResult(
        input=footing_input,
        actions=actions,
        placement=placement,
        flexure=flexure,
        side_face=side_face,
        shear=shear,
        shear_checks=checks,
        disposition=disposition,
        reasons=tuple(reasons),
        clause_refs=_CLAUSE_REFS,
        source_refs=_SOURCE_REFS
        + (
            footing_input.material.material_basis_reference,
            footing_input.reinforcement.detailing_basis_reference,
            footing_input.reinforcement.durability_basis_reference,
        ),
        limitations=_LIMITATIONS,
    )
