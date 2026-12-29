# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Structural design checks for the bounded straight-flight waist slab."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum

from structural_lib.codes.is456 import materials
from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
)
from structural_lib.codes.is456.common.reinforcement import (
    _minimum_is456_bar_clearance_mm,
)
from structural_lib.codes.is456.common.stress_blocks import (
    concrete_compressive_force,
    concrete_moment_capacity,
)
from structural_lib.codes.is456.common.supplied_flexure import check_supplied_layer
from structural_lib.codes.is456.slab._flexure import (
    calculate_ast_from_rectangular_stress_block,
)
from structural_lib.codes.is456.slab.detailing import (
    _placed_depth_mm,
    minimum_slab_reinforcement_mm2_per_m,
)
from structural_lib.codes.is456.slab.serviceability import _basic_span_depth_limit
from structural_lib.codes.is456.slab.shear import (
    SlabShearInput,
    SlabShearResult,
    check_solid_slab_one_way_shear,
)
from structural_lib.codes.is456.staircase.actions import (
    StairSegmentActions,
    StraightFlightActionResult,
    analyze_straight_flight_actions,
)
from structural_lib.codes.is456.staircase.models import (
    StaircaseContractError,
    nonnegative_finite,
    positive_finite,
)
from structural_lib.codes.is456.traceability import clause
from structural_lib.core.constants import GAMMA_S

__all__ = [
    "StairLandingReinforcement",
    "StairSectionResult",
    "StaircaseDesignCheck",
    "StaircaseDesignStatus",
    "StaircaseServiceabilityStatus",
    "StraightFlightDesignInput",
    "StraightFlightDesignResult",
    "design_straight_flight_staircase",
]


_SUPPORTED_FY_N_PER_MM2 = (250.0, 415.0, 500.0)
_SOURCE_REFS = (
    "IS 456:2000 Cl. 23.2.1, 26.2.1, 26.3.3, 26.5.2.1, 26.5.2.2, 38.1, 40.1 and 40.2",
    "IS 456:2000 Cl. 26.3.3(b)(2), Amendment 3 (August 2007)",
    "IS 456:2000 Table 19 and Table 20",
    "IS 456:2000 Cl. 5.3.3, 26.2.3.3, 26.3.2, 26.4, Table 16 and Fig. 23",
    "NPTEL-M9L20-EX9.1",
)
_LIMITATIONS = (
    "HOLD: distribution spacing uses a conservative scalar ceiling; physical horizontal/soffit spacing datum and drawings require qualified review.",
    "Full tensile development uses caller-supplied net anchorage lengths, plain Fe250 or deformed Fe415/500. Cover, bends, joint forces and bar paths require drawing review.",
    "Vertical actions on the horizontal projection screen one-way shear. Inclined axial interaction and local junction stresses remain outside scope.",
    "The clearance screen uses local in-plane pitch for both rows. Project exposure and aggregate access need separate evidence.",
    "Simple supports use the landing resistance and reaction without enhancement. Only declared anchorage beyond the support centre earns extra credit.",
    "HOLD: modification factors and direct deflection are not calculated.",
    "HOLD: crack width, development-length layout, landing torsion, and automatic bar selection are not implemented.",
    "HOLD: load generation, combinations, patterns, continuity, moment redistribution, and seismic behavior are not inferred.",
    "REVIEW LIMITATION: software verification is not professional design approval.",
)


class StaircaseDesignStatus(StrEnum):
    """Aggregate bounded design disposition."""

    PASS = "PASS"  # nosec B105 - engineering disposition, not a credential
    REVIEW_REQUIRED = "REVIEW_REQUIRED"
    FAIL = "FAIL"


class StaircaseServiceabilityStatus(StrEnum):
    """Basic simply-supported L/d disposition without invented modifiers."""

    BASIC_RATIO_SATISFIED = "basic_ratio_satisfied"
    REVIEW_REQUIRED = "review_required"


@dataclass(frozen=True)
class StaircaseDesignCheck:
    """One explicit comparison with retained units."""

    check_id: str
    actual: float
    limit: float | None
    unit: str
    comparison: str
    passed: bool


@dataclass(frozen=True)
class StairLandingReinforcement:
    """One landing schedule. Length is the least usable main-bar development
    from the required cuts through this junction and at the outer support.
    A declared continuous run must match the flight diameter and pitch.
    anchorage_beyond_support_mm is separate usable credit beyond the
    support centre. Never infer it from available_development_length_mm.
    """

    effective_depth_mm: float | None
    main_bar_diameter_mm: float
    main_bar_spacing_mm: float
    distribution_bar_diameter_mm: float
    distribution_bar_spacing_mm: float
    continuous_with_flight: bool | None = None
    available_development_length_mm: float | None = None
    clear_cover_mm: float | None = None
    main_bars_outer: bool | None = None
    anchorage_beyond_support_mm: float | None = None

    def __post_init__(self) -> None:
        if self.effective_depth_mm is not None:
            positive_finite(self.effective_depth_mm, "effective_depth_mm", "mm")
        for name in (
            "main_bar_diameter_mm",
            "main_bar_spacing_mm",
            "distribution_bar_diameter_mm",
            "distribution_bar_spacing_mm",
        ):
            object.__setattr__(
                self, name, positive_finite(getattr(self, name), name, "mm")
            )
        if self.continuous_with_flight is not None and not isinstance(
            self.continuous_with_flight, bool
        ):
            raise StaircaseContractError(
                "continuous_with_flight must be boolean when supplied"
            )
        for field in ("available_development_length_mm", "anchorage_beyond_support_mm"):
            value = getattr(self, field)
            if value is not None:
                object.__setattr__(self, field, nonnegative_finite(value, field, "mm"))


@dataclass(frozen=True)
class StraightFlightDesignInput:
    """Accepted actions, material properties, depth, and supplied bars."""

    actions: StraightFlightActionResult
    effective_depth_mm: float | None
    fck_n_per_mm2: float
    fy_n_per_mm2: float
    main_bar_diameter_mm: float
    main_bar_spacing_mm: float
    distribution_bar_diameter_mm: float
    distribution_bar_spacing_mm: float
    lower_landing: StairLandingReinforcement | None = None
    upper_landing: StairLandingReinforcement | None = None
    clear_cover_mm: float | None = None
    main_bars_outer: bool | None = None
    maximum_aggregate_size_mm: float | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.actions, StraightFlightActionResult):
            raise StaircaseContractError("actions must be a StraightFlightActionResult")
        for name in ("effective_depth_mm", "maximum_aggregate_size_mm"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, positive_finite(value, name, "mm"))
        for name, unit in (
            ("fck_n_per_mm2", "N/mm2"),
            ("fy_n_per_mm2", "N/mm2"),
            ("main_bar_diameter_mm", "mm"),
            ("main_bar_spacing_mm", "mm"),
            ("distribution_bar_diameter_mm", "mm"),
            ("distribution_bar_spacing_mm", "mm"),
        ):
            object.__setattr__(
                self,
                name,
                positive_finite(getattr(self, name), name, unit),
            )
        for bars in (self.lower_landing, self.upper_landing):
            if bars is not None:
                if not isinstance(bars, StairLandingReinforcement):
                    raise StaircaseContractError(
                        "expected a StairLandingReinforcement for each supplied landing"
                    )
                if (
                    bars.effective_depth_mm is not None
                    and bars.effective_depth_mm
                    >= self.actions.input.geometry.landing_thickness_mm
                ):
                    raise StaircaseContractError(
                        "landing effective_depth_mm must be less than landing_thickness_mm"
                    )
        waist_thickness = self.actions.input.geometry.waist_thickness_mm
        if (
            self.effective_depth_mm is not None
            and self.effective_depth_mm >= waist_thickness
        ):
            raise StaircaseContractError(
                "effective_depth_mm must be less than waist_thickness_mm"
            )
        if not 20.0 <= self.fck_n_per_mm2 <= 40.0:
            raise StaircaseContractError(
                "fck_n_per_mm2 must be within the combined flexure/shear domain of 20 to 40 N/mm2"
            )
        if self.fy_n_per_mm2 not in _SUPPORTED_FY_N_PER_MM2:
            raise StaircaseContractError(
                "fy_n_per_mm2 must be one of 250, 415, or 500 N/mm2"
            )


@dataclass(frozen=True)
class StairSectionResult:
    """One per-metre section. Required and provided neutral axes are distinct."""

    segment: str
    overall_depth_mm: float
    effective_depth_mm: float
    clear_cover_mm: float
    main_bars_outer: bool
    distribution_effective_depth_mm: float
    tension_strain: float
    minimum_tension_strain: float
    steel_stress_n_per_mm2: float
    force_residual_n_per_m: float
    equilibrium_moment_knm_per_m: float
    minimum_anchorage_beyond_support_mm: float | None
    anchorage_beyond_support_mm: float | None
    provided_neutral_axis_mm: float
    limiting_neutral_axis_mm: float
    provided_capacity_knm_per_m: float | None
    required_development_length_mm: float
    available_development_length_mm: float | None
    continuous_with_flight: bool | None
    section_checks: tuple[StaircaseDesignCheck, ...]
    section_status: StaircaseDesignStatus
    section_review_reasons: tuple[str, ...]
    design_strip_width_mm: float
    factored_moment_knm_per_m: float
    factored_shear_kn_per_m: float
    limiting_moment_knm_per_m: float
    ast_required_mm2_per_m: float | None
    neutral_axis_depth_mm: float | None
    minimum_reinforcement_mm2_per_m: float
    main_reinforcement_required_mm2_per_m: float | None
    main_reinforcement_provided_mm2_per_m: float
    distribution_reinforcement_required_mm2_per_m: float
    distribution_reinforcement_provided_mm2_per_m: float
    maximum_bar_diameter_mm: float
    maximum_main_bar_spacing_mm: float
    maximum_distribution_bar_spacing_mm: float
    shear: SlabShearResult


@dataclass(frozen=True)
class StraightFlightDesignResult(StairSectionResult):
    """The existing scalar design fields describe the flight. Status covers all three sections."""

    input: StraightFlightDesignInput
    lower_landing: StairSectionResult | None
    upper_landing: StairSectionResult | None
    review_reasons: tuple[str, ...]
    actual_span_to_depth_ratio: float
    basic_span_to_depth_limit: float
    serviceability_status: StaircaseServiceabilityStatus
    governing_checks: tuple[StaircaseDesignCheck, ...]
    status: StaircaseDesignStatus
    source_refs: tuple[str, ...]
    limitations: tuple[str, ...]
    complete_engineering_design_approved: bool = False

    @property
    def is_strength_and_detailing_satisfied(self) -> bool:
        """Return whether every non-serviceability comparison passed."""
        return self.status != StaircaseDesignStatus.FAIL and not self.review_reasons


def _resolve_depth(
    thickness: float, bars: StraightFlightDesignInput | StairLandingReinforcement
) -> float:
    """Use the physical centroid once for flexure, shear, detailing and L/d."""
    cover, outer = bars.clear_cover_mm, bars.main_bars_outer
    d = bars.effective_depth_mm
    if (cover is None) != (outer is None):
        raise StaircaseContractError(
            "Supply clear_cover_mm and main_bars_outer together"
        )
    if cover is not None:
        if not isinstance(outer, bool):
            raise StaircaseContractError("main_bars_outer must be boolean")
        placed = _placed_depth_mm(
            thickness,
            positive_finite(cover, "clear_cover_mm", "mm"),
            bars.main_bar_diameter_mm,
            0 if outer else bars.distribution_bar_diameter_mm,
        )
        if d is not None and not math.isclose(placed, d, abs_tol=1e-8, rel_tol=0):
            raise StaircaseContractError(
                "effective_depth_mm conflicts with the placed main row"
            )
        return positive_finite(placed, "placed effective_depth_mm", "mm")
    if d is None:
        raise StaircaseContractError(
            "Give effective_depth_mm or clear cover and bar order"
        )
    return d


def _placement_checks(
    bars: StraightFlightDesignInput | StairLandingReinforcement,
    thickness: float,
    d: float,
    aggregate: float | None,
) -> tuple[float, float, list[StaircaseDesignCheck]]:
    """Two touching rows. A depth alone establishes only the favourable outer-main screen."""
    main, dist = bars.main_bar_diameter_mm, bars.distribution_bar_diameter_mm
    outer = bars.main_bars_outer is not False
    crossing = d - (main + dist) / 2 if outer else d + (main + dist) / 2
    clear_cover = thickness - (d + main / 2 if outer else crossing + dist / 2)
    # Table 16 permits a mild-exposure reduction for main bars up to 12 mm.
    # Both faces must protect each bar at least to its own diameter.
    floor = 15.0 if main <= 12 else 20.0
    checks = []
    for name, dia, depth, pitch in (
        ("MAIN", main, d, bars.main_bar_spacing_mm),
        ("DIST", dist, crossing, bars.distribution_bar_spacing_mm),
    ):
        available = min(depth, thickness - depth) - dia / 2
        minimum = max(floor, dia)
        checks.append(
            StaircaseDesignCheck(
                f"INDIA-2C-{name}-COVER",
                available,
                minimum,
                "mm",
                ">=",
                available >= minimum,
            )
        )
        # Conservative ordinary main-bar gap screen also applied to transverse
        # rows. Use actual in-plane pitch, never centre distance as clear gap.
        gap = pitch - dia
        required = _minimum_is456_bar_clearance_mm(aggregate or 0, dia, vertical=False)
        checks.append(
            StaircaseDesignCheck(
                f"INDIA-2C-{name}-FIT", gap, required, "mm", ">=", gap >= required
            )
        )
    if aggregate is not None:
        checks.append(
            StaircaseDesignCheck(
                "INDIA-2C-AGGREGATE",
                aggregate,
                thickness / 4,
                "mm",
                "<=",
                aggregate <= thickness / 4,
            )
        )
    return clear_cover, crossing, checks


def _area_per_m(diameter: float, pitch: float) -> float:
    """Nominal steel even for a failed pitch. Physical fit remains a separate check."""
    return math.pi * diameter**2 * 250 / pitch


def _section(
    design_input: StraightFlightDesignInput,
    segment: StairSegmentActions,
    bars: StraightFlightDesignInput | StairLandingReinforcement,
    thickness: float,
) -> StairSectionResult:
    """Compare a closed interval of the action diagram with its own bars."""
    strip_width_mm = 1000.0
    moment_knm_per_m = segment.maximum_factored_moment_knm_per_m
    shear_kn_per_m = abs(segment.governing_shear_signed_kn_per_m)
    fy = design_input.fy_n_per_mm2
    d = _resolve_depth(thickness, bars)
    cover, distribution_depth, fit = _placement_checks(
        bars, thickness, d, design_input.maximum_aggregate_size_mm
    )
    main_provided = _area_per_m(bars.main_bar_diameter_mm, bars.main_bar_spacing_mm)
    distribution_provided = _area_per_m(
        bars.distribution_bar_diameter_mm, bars.distribution_bar_spacing_mm
    )
    # Solve the supplied layer on the actual stress-strain curve, including
    # non-yielding rows. Never credit the nominal yield force on a brittle section.
    layer = check_supplied_layer(
        width_mm=strip_width_mm,
        d_mm=d,
        area_mm2=main_provided,
        moment_kn_m=moment_knm_per_m,
        fck_n_per_mm2=design_input.fck_n_per_mm2,
        fy_n_per_mm2=fy,
    )
    xu = layer.neutral_axis_mm
    xu_limit = min(materials.get_xu_max_d(fy) * d, layer.limiting_neutral_axis_mm)
    eligible = layer.strain_passed and (
        xu <= xu_limit or math.isclose(xu, xu_limit, rel_tol=1e-12)
    )
    capacity = layer.resistance_kn_m if eligible else None
    limiting_moment_knm = (
        concrete_moment_capacity(
            design_input.fck_n_per_mm2, strip_width_mm, xu_limit, d
        )
        / 1e6
    )
    flexure_capacity_satisfied = moment_knm_per_m <= limiting_moment_knm
    minimum_reinforcement = minimum_slab_reinforcement_mm2_per_m(
        overall_depth_mm=thickness, fy_n_per_mm2=fy
    )
    ast_required = neutral_axis_depth = main_required = None
    if flexure_capacity_satisfied:
        # Retain the 0.87 fy textbook estimate separately from the actual
        # main steel requirement, which balances the same block at fy / γs.
        ast_required, neutral_axis_depth = calculate_ast_from_rectangular_stress_block(
            b_mm=strip_width_mm,
            d_mm=d,
            factored_moment_knm=moment_knm_per_m,
            fck_n_per_mm2=design_input.fck_n_per_mm2,
            fy_n_per_mm2=fy,
        )
        compression = concrete_compressive_force(
            design_input.fck_n_per_mm2, strip_width_mm, neutral_axis_depth
        )
        main_required = max(compression / (fy / GAMMA_S), minimum_reinforcement)
    maximum_bar_diameter = thickness / 8.0
    maximum_main_spacing = min(3 * d, 300.0)
    maximum_distribution_spacing = min(5 * d, 300.0)
    shear_result = check_solid_slab_one_way_shear(
        SlabShearInput(
            factored_shear_kn=shear_kn_per_m,
            strip_width_mm=strip_width_mm,
            effective_depth_mm=d,
            overall_depth_mm=thickness,
            fck_n_per_mm2=design_input.fck_n_per_mm2,
            tension_reinforcement_mm2=main_provided,
            uniformly_distributed_load_only=True,
            beam_or_wall_supported=True,
        )
    )
    ld = calculate_development_length_unrounded(
        bars.main_bar_diameter_mm,
        design_input.fck_n_per_mm2,
        fy,
        bar_type="plain" if fy == 250 else "deformed",
    )
    available = None
    continuous = None
    extension = required_extension = None
    pending: list[str] = []
    if isinstance(bars, StairLandingReinforcement):
        available = bars.available_development_length_mm
        extension = bars.anchorage_beyond_support_mm
        if capacity is not None:
            # Cl. 26.2.3.3(c). Only the actual end cut and the steel
            # at that support participate. kN m/m over kN/m gives m.
            reaction = abs(
                segment.start_shear_kn_per_m
                if segment.segment == "lower_landing"
                else segment.end_shear_kn_per_m
            )
            required_extension = max(0.0, ld - 1000 * capacity / reaction)
            if required_extension > 0 and extension is None:
                pending.append(
                    f"{segment.segment} anchorage beyond support centre unconfirmed"
                )
        continuous = bars.continuous_with_flight
        if continuous is not True:
            pending.append(f"{segment.segment} continuous main run unconfirmed")
        if (
            bars.main_bar_diameter_mm != design_input.main_bar_diameter_mm
            or bars.main_bar_spacing_mm != design_input.main_bar_spacing_mm
        ):
            pending.append(
                f"{segment.segment} changed main bars require a separate transfer check"
            )
        if available is None:
            pending.append(f"{segment.segment} usable development length missing")
    main_steel_satisfied = main_required is not None and main_provided >= main_required
    checks: tuple[StaircaseDesignCheck, ...] = (
        StaircaseDesignCheck(
            "INDIA-2C-MU-01",
            moment_knm_per_m,
            limiting_moment_knm,
            "kNm/m",
            "<=",
            flexure_capacity_satisfied,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-MAIN-STEEL-01",
            main_provided,
            main_required,
            "mm2/m",
            ">=",
            main_steel_satisfied,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-DIST-STEEL-01",
            distribution_provided,
            minimum_reinforcement,
            "mm2/m",
            ">=",
            distribution_provided >= minimum_reinforcement,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-MAIN-DIA-01",
            bars.main_bar_diameter_mm,
            maximum_bar_diameter,
            "mm",
            "<=",
            bars.main_bar_diameter_mm <= maximum_bar_diameter,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-DIST-DIA-01",
            bars.distribution_bar_diameter_mm,
            maximum_bar_diameter,
            "mm",
            "<=",
            bars.distribution_bar_diameter_mm <= maximum_bar_diameter,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-MAIN-SPACING-01",
            bars.main_bar_spacing_mm,
            maximum_main_spacing,
            "mm",
            "<=",
            bars.main_bar_spacing_mm <= maximum_main_spacing,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-DIST-SPACING-01",
            bars.distribution_bar_spacing_mm,
            maximum_distribution_spacing,
            "mm",
            "<=",
            bars.distribution_bar_spacing_mm <= maximum_distribution_spacing,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-SHEAR-01",
            shear_result.tau_v_n_per_mm2,
            shear_result.design_tau_c_n_per_mm2,
            "N/mm2",
            "<=",
            shear_result.is_safe_without_shear_reinforcement,
        ),
        StaircaseDesignCheck("INDIA-2C-XU", xu, xu_limit, "mm", "<=", eligible),
        StaircaseDesignCheck(
            "INDIA-2C-CAPACITY",
            moment_knm_per_m,
            capacity,
            "kNm/m",
            "<=",
            capacity is not None and layer.moment_passed is True,
        ),
        *fit,
    )
    if required_extension is not None and extension is not None:
        checks += (
            StaircaseDesignCheck(
                "INDIA-2C-SUPPORT-ANCHORAGE",
                extension,
                required_extension,
                "mm",
                ">=",
                extension >= required_extension,
            ),
        )
    if available is not None:
        checks += (
            StaircaseDesignCheck(
                "INDIA-2C-DEVELOPMENT",
                available,
                ld,
                "mm",
                ">=",
                available >= ld,
            ),
        )
    status = (
        StaircaseDesignStatus.REVIEW_REQUIRED if pending else StaircaseDesignStatus.PASS
    )
    if any(not check.passed for check in checks):
        status = StaircaseDesignStatus.FAIL
    return StairSectionResult(
        segment=segment.segment,
        overall_depth_mm=thickness,
        effective_depth_mm=d,
        clear_cover_mm=cover,
        main_bars_outer=bars.main_bars_outer is not False,
        distribution_effective_depth_mm=distribution_depth,
        tension_strain=layer.tension_strain,
        minimum_tension_strain=layer.minimum_tension_strain,
        steel_stress_n_per_mm2=layer.steel_stress_n_per_mm2,
        force_residual_n_per_m=layer.force_residual_n,
        equilibrium_moment_knm_per_m=layer.equilibrium_moment_kn_m,
        minimum_anchorage_beyond_support_mm=required_extension,
        anchorage_beyond_support_mm=extension,
        provided_neutral_axis_mm=xu,
        limiting_neutral_axis_mm=xu_limit,
        provided_capacity_knm_per_m=capacity,
        required_development_length_mm=ld,
        available_development_length_mm=available,
        continuous_with_flight=continuous,
        section_checks=checks,
        section_status=status,
        section_review_reasons=tuple(pending),
        design_strip_width_mm=strip_width_mm,
        factored_moment_knm_per_m=moment_knm_per_m,
        factored_shear_kn_per_m=shear_kn_per_m,
        limiting_moment_knm_per_m=limiting_moment_knm,
        ast_required_mm2_per_m=ast_required,
        neutral_axis_depth_mm=neutral_axis_depth,
        minimum_reinforcement_mm2_per_m=minimum_reinforcement,
        main_reinforcement_required_mm2_per_m=main_required,
        main_reinforcement_provided_mm2_per_m=main_provided,
        distribution_reinforcement_required_mm2_per_m=minimum_reinforcement,
        distribution_reinforcement_provided_mm2_per_m=distribution_provided,
        maximum_bar_diameter_mm=maximum_bar_diameter,
        maximum_main_bar_spacing_mm=maximum_main_spacing,
        maximum_distribution_bar_spacing_mm=maximum_distribution_spacing,
        shear=shear_result,
    )


@clause(
    "23.2.1",
    "26.2.1",
    "26.2.3.3",
    "26.3.2",
    "26.4",
    "5.3",
    "26.3.3",
    "26.5.2.1",
    "26.5.2.2",
    "38.1",
    "40.1",
    "40.2",
)
def design_straight_flight_staircase(
    design_input: StraightFlightDesignInput,
) -> StraightFlightDesignResult:
    """Check both sides of every section change on one supported span."""
    if not isinstance(design_input, StraightFlightDesignInput):
        raise StaircaseContractError("design_input must be a StraightFlightDesignInput")
    actions = design_input.actions
    if actions != analyze_straight_flight_actions(actions.input):
        raise StaircaseContractError("actions are inconsistent with retained inputs")
    geometry = actions.input.geometry
    lower, waist, upper = actions.segments
    flight = _section(design_input, waist, design_input, geometry.waist_thickness_mm)
    reasons: list[str] = []
    checks = list(flight.section_checks)
    depths = [flight.effective_depth_mm]

    def landing(
        segment: StairSegmentActions, bars: StairLandingReinforcement | None
    ) -> StairSectionResult | None:
        name = segment.segment
        if bars is None:
            reasons.append(f"{name} reinforcement and depth missing")
            return None
        row = _section(design_input, segment, bars, geometry.landing_thickness_mm)
        depths.append(row.effective_depth_mm)
        reasons.extend(row.section_review_reasons)
        checks.extend(
            replace(check, check_id=f"{name}.{check.check_id}")
            for check in row.section_checks
        )
        return row

    bottom = landing(lower, design_input.lower_landing)
    top = landing(upper, design_input.upper_landing)
    # One span, no fictitious supports at the changes of slope. Use the
    # shallowest known d as a conservative screen. Unknown sections stay held.
    ratio = actions.geometry.effective_span_mm / min(depths)
    limit = _basic_span_depth_limit(20.0, actions.geometry.effective_span_mm)
    service_ok = ratio <= limit and bottom is not None and top is not None
    service = (
        StaircaseServiceabilityStatus.BASIC_RATIO_SATISFIED
        if service_ok
        else StaircaseServiceabilityStatus.REVIEW_REQUIRED
    )
    failed = any(not c.passed for c in checks)
    checks.append(
        StaircaseDesignCheck(
            "INDIA-2C-LD-01", ratio, limit, "ratio", "<=", ratio <= limit
        )
    )
    status = StaircaseDesignStatus.PASS
    if failed:
        status = StaircaseDesignStatus.FAIL
    elif reasons or not service_ok:
        status = StaircaseDesignStatus.REVIEW_REQUIRED
    return StraightFlightDesignResult(
        **vars(flight),
        input=design_input,
        lower_landing=bottom,
        upper_landing=top,
        actual_span_to_depth_ratio=ratio,
        basic_span_to_depth_limit=limit,
        serviceability_status=service,
        governing_checks=tuple(checks),
        review_reasons=tuple(reasons),
        status=status,
        source_refs=_SOURCE_REFS,
        limitations=_LIMITATIONS,
    )
