# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Coefficient-method actions and flexure for continuous one-way slab strips."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

from structural_lib.codes.is456 import materials
from structural_lib.codes.is456.slab._flexure import (
    _size_strip,
    _StripSizing,
)
from structural_lib.codes.is456.slab.built_in_coefficients import (
    _check_continuous_basis,
)
from structural_lib.codes.is456.slab.classification import (
    classify_solid_rectangular_slab,
)
from structural_lib.codes.is456.slab.coefficients import (
    OneWayContinuousCoefficientSet,
)
from structural_lib.codes.is456.slab.models import (
    SlabCapacityFailureResult,
    SlabClassification,
    SlabContractError,
    SolidRectangularSlabGeometry,
    slab_capacity_failure,
)
from structural_lib.codes.is456.traceability import clause

__all__ = [
    "ContinuousOneWaySlabActionResult",
    "ContinuousOneWaySlabInput",
    "ContinuousOneWaySlabResult",
    "ContinuousSlabCapacityExceededError",
    "design_continuous_one_way_slab_flexure",
]


def _positive(value: float, name: str, unit: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise SlabContractError(f"{name} must be a real value in {unit}")
    normalized = float(value)
    if not math.isfinite(normalized) or normalized <= 0.0:
        raise SlabContractError(f"{name} must be finite and positive in {unit}")
    return normalized


@dataclass(frozen=True)
class ContinuousOneWaySlabInput:
    geometry: SolidRectangularSlabGeometry
    d_mm: float
    factored_area_load_kn_per_m2: float
    fck_n_per_mm2: float
    fy_n_per_mm2: float
    coefficients: OneWayContinuousCoefficientSet
    number_of_spans: int
    maximum_span_variation_percent: float
    uniform_cross_section_acknowledged: bool
    substantially_uniform_load_acknowledged: bool
    redistribution_applied: bool

    def __post_init__(self) -> None:
        if not isinstance(self.geometry, SolidRectangularSlabGeometry):
            raise SlabContractError("geometry must be SolidRectangularSlabGeometry")
        if not isinstance(self.coefficients, OneWayContinuousCoefficientSet):
            raise SlabContractError(
                "coefficients must be OneWayContinuousCoefficientSet"
            )
        for name, unit in (
            ("d_mm", "mm"),
            ("factored_area_load_kn_per_m2", "kN/m2"),
            ("fck_n_per_mm2", "N/mm2"),
            ("fy_n_per_mm2", "N/mm2"),
        ):
            object.__setattr__(self, name, _positive(getattr(self, name), name, unit))
        if self.d_mm >= self.geometry.thickness_mm:
            raise SlabContractError("d_mm must be less than slab thickness")
        if not isinstance(self.number_of_spans, int) or isinstance(
            self.number_of_spans, bool
        ):
            raise SlabContractError("number_of_spans must be an integer")
        if self.number_of_spans < 3:
            raise SlabContractError("coefficient method requires at least three spans")
        _check_continuous_basis(
            self.coefficients, self.number_of_spans, self.factored_area_load_kn_per_m2
        )
        variation = self.maximum_span_variation_percent
        if isinstance(variation, bool) or not isinstance(variation, Real):
            raise SlabContractError(
                "maximum_span_variation_percent must be a real percentage"
            )
        variation = float(variation)
        if not math.isfinite(variation) or variation < 0.0 or variation > 15.0:
            raise SlabContractError(
                "maximum_span_variation_percent must be between 0 and 15"
            )
        object.__setattr__(self, "maximum_span_variation_percent", variation)
        if self.uniform_cross_section_acknowledged is not True:
            raise SlabContractError(
                "uniform_cross_section_acknowledged must be explicitly True"
            )
        if self.substantially_uniform_load_acknowledged is not True:
            raise SlabContractError(
                "substantially_uniform_load_acknowledged must be explicitly True"
            )
        if self.redistribution_applied is not False:
            raise SlabContractError(
                "redistribution_applied must be explicitly False for coefficient actions"
            )
        if not 20.0 <= self.fck_n_per_mm2 <= 80.0:
            raise SlabContractError("fck_n_per_mm2 must be between 20 and 80")
        try:
            materials.get_xu_max_d(self.fy_n_per_mm2)
        except Exception as exc:
            raise SlabContractError("fy_n_per_mm2 must be 250, 415, or 500") from exc

    @property
    def support_depth_mm(self) -> float:
        return self.d_mm


@dataclass(frozen=True)
class _PlacedContinuousInput(ContinuousOneWaySlabInput):
    """Preserve the distinct support centroid when replaying a placed strip."""

    d_negative_mm: float
    d_distribution_mm: float
    d_top_distribution_mm: float

    @property
    def support_depth_mm(self) -> float:
        return self.d_negative_mm


@dataclass(frozen=True)
class ContinuousOneWaySlabActionResult:
    action_id: str
    location: str
    coefficient: float
    factored_moment_knm_per_m: float
    ast_required_mm2_per_m: float
    neutral_axis_depth_mm: float
    limiting_moment_knm_per_m: float


@dataclass(frozen=True)
class ContinuousOneWaySlabResult:
    input: ContinuousOneWaySlabInput
    line_load_kn_per_m: float
    positive_midspan: ContinuousOneWaySlabActionResult
    negative_support: ContinuousOneWaySlabActionResult
    factored_shear_kn_per_m: float
    coefficient_correctness_verified_by_library: bool
    complete_engineering_design_approved: bool
    source_refs: tuple[str, ...]


class ContinuousSlabCapacityExceededError(SlabContractError):
    """A calculated capacity failure raised by the scalar continuous slab API."""

    def __init__(self, result: SlabCapacityFailureResult) -> None:
        self.result = result
        super().__init__(
            f"{result.governing_region} exceeds singly reinforced rectangular capacity"
        )


def _continuous_actions(
    design_input: ContinuousOneWaySlabInput,
) -> tuple[_StripSizing, _StripSizing, float]:
    if not isinstance(design_input, ContinuousOneWaySlabInput):
        raise SlabContractError("design_input must be ContinuousOneWaySlabInput")
    classification = classify_solid_rectangular_slab(design_input.geometry)
    if classification.classification is not SlabClassification.ONE_WAY:
        raise SlabContractError(
            "continuous one-way route requires Ly/Lx greater than 2"
        )
    load = design_input.factored_area_load_kn_per_m2
    span_m = design_input.geometry.short_effective_span_mm / 1000.0
    coefficients = design_input.coefficients
    fck, fy = design_input.fck_n_per_mm2, design_input.fy_n_per_mm2
    return (
        _size_strip(
            "continuous_positive_midspan",
            coefficients.positive_midspan * load * span_m**2,
            design_input.d_mm,
            fck,
            fy,
        ),
        _size_strip(
            "continuous_negative_support",
            -coefficients.negative_support * load * span_m**2,
            design_input.support_depth_mm,
            fck,
            fy,
        ),
        coefficients.shear_support * load * span_m,
    )


def _continuous_flexure(
    design_input: ContinuousOneWaySlabInput,
    positive: _StripSizing,
    negative: _StripSizing,
    shear_kn_per_m: float,
) -> ContinuousOneWaySlabResult:
    strip_width_m = (design_input.geometry.strip_width_mm or 1000.0) / 1000.0
    source_refs = (
        "IS 456:2000 Cl. 22.5",
        design_input.coefficients.source_reference,
        design_input.coefficients.qualified_acceptance_reference,
    )
    overloaded = [
        cut for cut in (positive, negative) if cut.ast_required_mm2_per_m is None
    ]
    if overloaded:
        governing = max(overloaded, key=lambda row: row.utilization)
        raise ContinuousSlabCapacityExceededError(
            slab_capacity_failure(
                component="continuous_one_way_slab_flexure",
                governing_region=governing.region_id,
                factored_moment_knm=abs(governing.signed_moment_knm_per_m)
                * strip_width_m,
                limiting_moment_knm=governing.limiting_moment_knm_per_m * strip_width_m,
                clause_refs=("IS 456:2000 Cl. 24.1", "IS 456:2000 Cl. 38.1"),
                source_refs=source_refs,
            )
        )

    def action(
        cut: _StripSizing, location: str, coefficient: float
    ) -> ContinuousOneWaySlabActionResult:
        assert (
            cut.ast_required_mm2_per_m is not None and cut.neutral_axis_mm is not None
        )
        return ContinuousOneWaySlabActionResult(
            action_id=cut.region_id,
            location=location,
            coefficient=coefficient,
            factored_moment_knm_per_m=abs(cut.signed_moment_knm_per_m),
            ast_required_mm2_per_m=cut.ast_required_mm2_per_m,
            neutral_axis_depth_mm=cut.neutral_axis_mm,
            limiting_moment_knm_per_m=cut.limiting_moment_knm_per_m,
        )

    return ContinuousOneWaySlabResult(
        input=design_input,
        line_load_kn_per_m=design_input.factored_area_load_kn_per_m2 * strip_width_m,
        positive_midspan=action(
            positive, "midspan_bottom", design_input.coefficients.positive_midspan
        ),
        negative_support=action(
            negative,
            "continuous_support_top",
            design_input.coefficients.negative_support,
        ),
        factored_shear_kn_per_m=shear_kn_per_m,
        coefficient_correctness_verified_by_library=(
            design_input.coefficients.verified_by_library
        ),
        complete_engineering_design_approved=False,
        source_refs=source_refs,
    )


@clause("24.1", "38.1")
def design_continuous_one_way_slab_flexure(
    design_input: ContinuousOneWaySlabInput,
) -> ContinuousOneWaySlabResult:
    """Produce labeled coefficient actions without redistribution or inference."""
    return _continuous_flexure(design_input, *_continuous_actions(design_input))
