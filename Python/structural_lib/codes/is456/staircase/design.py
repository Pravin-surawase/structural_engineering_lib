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
from structural_lib.codes.is456.slab._flexure import (
    calculate_ast_from_rectangular_stress_block,
)
from structural_lib.codes.is456.slab.detailing import (
    ProvidedSlabBars,
    minimum_slab_reinforcement_mm2_per_m,
)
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
    positive_finite,
)
from structural_lib.codes.is456.traceability import clause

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
    "NPTEL-M9L20-EX9.1",
)
_LIMITATIONS = (
    "HOLD: distribution spacing uses a conservative scalar ceiling; physical horizontal/soffit spacing datum and drawings require qualified review.",
    "Full tensile development uses caller-supplied net anchorage lengths, plain Fe250 or deformed Fe415/500. Cover, bends, joint forces and bar paths require drawing review.",
    "Vertical actions on the horizontal projection screen one-way shear. Inclined axial interaction and local junction stresses remain outside scope.",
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
    """

    effective_depth_mm: float
    main_bar_diameter_mm: float
    main_bar_spacing_mm: float
    distribution_bar_diameter_mm: float
    distribution_bar_spacing_mm: float
    continuous_with_flight: bool | None = None
    available_development_length_mm: float | None = None

    def __post_init__(self) -> None:
        for name in (
            "effective_depth_mm",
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
        length = self.available_development_length_mm
        if length is not None:
            if (
                isinstance(length, bool)
                or not isinstance(length, (int, float))
                or not math.isfinite(length)
                or length < 0
            ):
                raise StaircaseContractError(
                    "available_development_length_mm must be finite and non-negative"
                )


@dataclass(frozen=True)
class StraightFlightDesignInput:
    """Accepted actions, material properties, depth, and supplied bars."""

    actions: StraightFlightActionResult
    effective_depth_mm: float
    fck_n_per_mm2: float
    fy_n_per_mm2: float
    main_bar_diameter_mm: float
    main_bar_spacing_mm: float
    distribution_bar_diameter_mm: float
    distribution_bar_spacing_mm: float
    lower_landing: StairLandingReinforcement | None = None
    upper_landing: StairLandingReinforcement | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.actions, StraightFlightActionResult):
            raise StaircaseContractError("actions must be a StraightFlightActionResult")
        for name, unit in (
            ("effective_depth_mm", "mm"),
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
                    bars.effective_depth_mm
                    >= self.actions.input.geometry.landing_thickness_mm
                ):
                    raise StaircaseContractError(
                        "landing effective_depth_mm must be less than landing_thickness_mm"
                    )
        waist_thickness = self.actions.input.geometry.waist_thickness_mm
        if self.effective_depth_mm >= waist_thickness:
            raise StaircaseContractError(
                "effective_depth_mm must be less than waist_thickness_mm"
            )
        if not 20.0 <= self.fck_n_per_mm2 <= 40.0:
            raise StaircaseContractError(
                "fck_n_per_mm2 must be within the combined flexure/shear domain of 20 to 40 N/mm2"
            )
        if not any(
            abs(self.fy_n_per_mm2 - grade) < 0.5 for grade in _SUPPORTED_FY_N_PER_MM2
        ):
            raise StaircaseContractError(
                "fy_n_per_mm2 must be one of 250, 415, or 500 N/mm2"
            )


@dataclass(frozen=True)
class StairSectionResult:
    """One per-metre section. Required and provided neutral axes are distinct."""

    segment: str
    overall_depth_mm: float
    effective_depth_mm: float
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
    # Enforce the unrounded tensile strain condition as well as the grade ratio.
    xu_max_over_d = min(materials.get_xu_max_d(fy), 0.0035 / (0.0055 + fy / 230000.0))
    limiting_moment_knm = (
        0.36
        * xu_max_over_d
        * (1.0 - 0.42 * xu_max_over_d)
        * design_input.fck_n_per_mm2
        * strip_width_mm
        * bars.effective_depth_mm
        * bars.effective_depth_mm
        / 1_000_000.0
    )
    flexure_capacity_satisfied = moment_knm_per_m <= limiting_moment_knm
    ast_required: float | None = None
    neutral_axis_depth: float | None = None
    if flexure_capacity_satisfied:
        ast_required, neutral_axis_depth = calculate_ast_from_rectangular_stress_block(
            b_mm=strip_width_mm,
            d_mm=bars.effective_depth_mm,
            factored_moment_knm=moment_knm_per_m,
            fck_n_per_mm2=design_input.fck_n_per_mm2,
            fy_n_per_mm2=design_input.fy_n_per_mm2,
        )

    minimum_reinforcement = minimum_slab_reinforcement_mm2_per_m(
        overall_depth_mm=thickness, fy_n_per_mm2=fy
    )
    main_required = (
        max(ast_required, minimum_reinforcement) if ast_required is not None else None
    )
    main_provided = ProvidedSlabBars(
        bars.main_bar_diameter_mm, bars.main_bar_spacing_mm
    ).area_mm2_per_m
    distribution_provided = ProvidedSlabBars(
        bars.distribution_bar_diameter_mm, bars.distribution_bar_spacing_mm
    ).area_mm2_per_m
    tension_n = 0.87 * fy * main_provided
    xu = tension_n / (0.36 * design_input.fck_n_per_mm2 * strip_width_mm)
    xu_limit = xu_max_over_d * bars.effective_depth_mm
    capacity = (
        tension_n * (bars.effective_depth_mm - 0.42 * xu) / 1e6
        if xu <= xu_limit
        else None
    )
    maximum_bar_diameter = thickness / 8.0
    maximum_main_spacing = min(3.0 * bars.effective_depth_mm, 300.0)
    # Apply the amended horizontal-distance maximum conservatively to the
    # supplied scalar; this calculation does not qualify its physical datum.
    maximum_distribution_spacing = min(5.0 * bars.effective_depth_mm, 300.0)
    shear_result = check_solid_slab_one_way_shear(
        SlabShearInput(
            factored_shear_kn=shear_kn_per_m,
            strip_width_mm=strip_width_mm,
            effective_depth_mm=bars.effective_depth_mm,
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
        bar_type="plain" if abs(fy - 250) < 0.5 else "deformed",
    )
    available = None
    continuous = None
    pending: list[str] = []
    if isinstance(bars, StairLandingReinforcement):
        available = bars.available_development_length_mm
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
        StaircaseDesignCheck("INDIA-2C-XU", xu, xu_limit, "mm", "<=", xu <= xu_limit),
        StaircaseDesignCheck(
            "INDIA-2C-CAPACITY",
            moment_knm_per_m,
            capacity,
            "kNm/m",
            "<=",
            capacity is not None and moment_knm_per_m <= capacity,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-DEPTH",
            bars.effective_depth_mm,
            thickness - bars.main_bar_diameter_mm / 2,
            "mm",
            "<",
            bars.effective_depth_mm < thickness - bars.main_bar_diameter_mm / 2,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-LAYERS",
            bars.main_bar_diameter_mm / 2 + bars.distribution_bar_diameter_mm,
            bars.effective_depth_mm,
            "mm",
            "<",
            bars.main_bar_diameter_mm / 2 + bars.distribution_bar_diameter_mm
            < bars.effective_depth_mm,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-MAIN-FIT",
            bars.main_bar_diameter_mm,
            bars.main_bar_spacing_mm,
            "mm",
            "<",
            bars.main_bar_diameter_mm < bars.main_bar_spacing_mm,
        ),
        StaircaseDesignCheck(
            "INDIA-2C-DIST-FIT",
            bars.distribution_bar_diameter_mm,
            bars.distribution_bar_spacing_mm,
            "mm",
            "<",
            bars.distribution_bar_diameter_mm < bars.distribution_bar_spacing_mm,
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
                available >= ld
                or math.isclose(available, ld, rel_tol=0, abs_tol=1e-10),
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
        effective_depth_mm=bars.effective_depth_mm,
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


@clause("23.2.1", "26.2.1", "26.3.3", "26.5.2.1", "26.5.2.2", "38.1", "40.1", "40.2")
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
    service_ok = ratio <= 20 and bottom is not None and top is not None
    service = (
        StaircaseServiceabilityStatus.BASIC_RATIO_SATISFIED
        if service_ok
        else StaircaseServiceabilityStatus.REVIEW_REQUIRED
    )
    failed = any(not c.passed for c in checks)
    checks.append(
        StaircaseDesignCheck("INDIA-2C-LD-01", ratio, 20.0, "ratio", "<=", ratio <= 20)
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
        basic_span_to_depth_limit=20.0,
        serviceability_status=service,
        governing_checks=tuple(checks),
        review_reasons=tuple(reasons),
        status=status,
        source_refs=_SOURCE_REFS,
        limitations=_LIMITATIONS,
    )
