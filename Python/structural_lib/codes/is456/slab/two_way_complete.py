# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Complete bounded two-way panel arithmetic using reviewed external coefficients."""

from __future__ import annotations

import math
from dataclasses import dataclass

from structural_lib.codes.is456.slab._flexure import (
    _size_strip,
    _StripSizing,
)
from structural_lib.codes.is456.slab.built_in_coefficients import (
    resolve_builtin_two_way_panel_coefficients,
)
from structural_lib.codes.is456.slab.coefficients import TwoWayPanelCoefficientSet
from structural_lib.codes.is456.slab.detailing import (
    DISTRIBUTION_SPACING_SOURCE_REF,
    ProvidedSlabBars,
    SlabReinforcementRegionResult,
    _check_supplied_strips,
    _CheckedSlabFailure,
    _CheckedStrip,
    _maximum_slab_bar_diameter_mm,
    _row_clearances,
    _SlabClearance,
    check_slab_reinforcement_region,
)
from structural_lib.codes.is456.slab.models import (
    SlabCapacityFailureResult,
    SlabContractError,
    slab_capacity_failure,
)
from structural_lib.codes.is456.slab.shear import (
    SlabShearResult,
)
from structural_lib.codes.is456.slab.topology import (
    CornerTorsionClass,
    OrientedSlabPanelGeometry,
    SlabCorner,
    SlabEdgeContinuity,
    SlabSupportTopology,
)
from structural_lib.codes.is456.traceability import clause

__all__ = [
    "TwoWayCornerTorsionResult",
    "TwoWayMomentRegionResult",
    "TwoWayPanelDesignInput",
    "TwoWayPanelDesignResult",
    "TwoWayStripDistribution",
    "design_two_way_slab_panel",
]


@dataclass(frozen=True)
class TwoWayPanelDesignInput:
    geometry: OrientedSlabPanelGeometry
    support_topology: SlabSupportTopology
    coefficients: TwoWayPanelCoefficientSet
    factored_area_load_kn_per_m2: float
    d_x_mm: float
    d_y_mm: float
    fck_n_per_mm2: float
    fy_n_per_mm2: float
    x_positive_bars: ProvidedSlabBars
    x_negative_bars: ProvidedSlabBars
    y_positive_bars: ProvidedSlabBars
    y_negative_bars: ProvidedSlabBars
    edge_strip_bars: ProvidedSlabBars
    torsion_bars_each_layer: ProvidedSlabBars

    def __post_init__(self) -> None:
        if not isinstance(self.geometry, OrientedSlabPanelGeometry):
            raise SlabContractError("geometry must be OrientedSlabPanelGeometry")
        if self.geometry.span_ratio_ly_lx > 2.0:
            raise SlabContractError("two-way panel requires Ly/Lx no greater than 2")
        if not isinstance(self.support_topology, SlabSupportTopology):
            raise SlabContractError("support_topology must be SlabSupportTopology")
        if not isinstance(self.coefficients, TwoWayPanelCoefficientSet):
            raise SlabContractError("coefficients must be TwoWayPanelCoefficientSet")
        if self.coefficients.support_topology_kind is not self.support_topology.kind:
            raise SlabContractError(
                "coefficient support_topology_kind must match the physical edge topology"
            )
        if self.coefficients.verified_by_library:
            if self.coefficients != resolve_builtin_two_way_panel_coefficients(
                geometry=self.geometry, topology=self.support_topology
            ):
                raise SlabContractError(
                    "Table 26/27 record does not match the spans and edge conditions"
                )
        else:
            # Both pairs can have the same topology name with the axes swapped.
            t = self.support_topology
            for axis, edges, alpha in (
                ("x", (t.x_min, t.x_max), self.coefficients.alpha_x_negative),
                ("y", (t.y_min, t.y_max), self.coefficients.alpha_y_negative),
            ):
                if (SlabEdgeContinuity.CONTINUOUS in edges) != (alpha > 0):
                    raise SlabContractError(
                        f"alpha_{axis}_negative must be positive exactly when a {axis} support is continuous"
                    )
        for name in (
            "factored_area_load_kn_per_m2",
            "d_x_mm",
            "d_y_mm",
            "fck_n_per_mm2",
            "fy_n_per_mm2",
        ):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SlabContractError(f"{name} must be a real value")
            normalized = float(value)
            if not math.isfinite(normalized) or normalized <= 0.0:
                raise SlabContractError(f"{name} must be finite and positive")
            object.__setattr__(self, name, normalized)
        if (
            self.d_x_mm >= self.geometry.thickness_mm
            or self.d_y_mm >= self.geometry.thickness_mm
        ):
            raise SlabContractError(
                "directional effective depths must be less than thickness"
            )
        if not 20.0 <= self.fck_n_per_mm2 <= 40.0:
            raise SlabContractError(
                "complete two-way route supports fck_n_per_mm2 from 20 to 40 because shear is included"
            )
        if not any(abs(self.fy_n_per_mm2 - grade) < 0.5 for grade in (250, 415, 500)):
            raise SlabContractError("fy_n_per_mm2 must be 250, 415, or 500")
        for name in (
            "x_positive_bars",
            "x_negative_bars",
            "y_positive_bars",
            "y_negative_bars",
            "edge_strip_bars",
            "torsion_bars_each_layer",
        ):
            if not isinstance(getattr(self, name), ProvidedSlabBars):
                raise SlabContractError(f"{name} must be ProvidedSlabBars")

    @property
    def support_depths_mm(self) -> tuple[float, float]:
        return self.d_x_mm, self.d_y_mm


@dataclass(frozen=True)
class _PlacedPanelInput(TwoWayPanelDesignInput):
    """Retain independent X and Y support depths without altering declared inputs."""

    d_x_negative_mm: float
    d_y_negative_mm: float

    @property
    def support_depths_mm(self) -> tuple[float, float]:
        return self.d_x_negative_mm, self.d_y_negative_mm


@dataclass(frozen=True)
class TwoWayMomentRegionResult:
    region_id: str
    coefficient: float
    factored_moment_knm_per_m: float
    ast_required_mm2_per_m: float
    neutral_axis_depth_mm: float
    reinforcement: SlabReinforcementRegionResult


@dataclass(frozen=True)
class TwoWayStripDistribution:
    x_moment_middle_strip_width_mm: float
    x_moment_edge_strip_width_each_mm: float
    y_moment_middle_strip_width_mm: float
    y_moment_edge_strip_width_each_mm: float
    moment_redistribution_applied: bool


@dataclass(frozen=True)
class TwoWayCornerTorsionResult:
    corner: SlabCorner
    torsion_class: CornerTorsionClass
    zone_extent_from_each_edge_mm: float
    required_each_of_four_layers_mm2_per_m: float
    provided_each_layer_mm2_per_m: float
    is_adequate: bool
    area_passed: bool | None = None
    diameter_passed: bool | None = None
    bar_diameter_mm: float | None = None
    maximum_diameter_mm: float | None = None
    diameter_source_ref: str | None = None
    physical_coverage_status: str = "NOT_APPLICABLE"
    clearances: tuple[_SlabClearance, ...] = ()


@dataclass(frozen=True)
class TwoWayPanelDesignResult:
    input: TwoWayPanelDesignInput
    x_negative: TwoWayMomentRegionResult
    x_positive: TwoWayMomentRegionResult
    y_negative: TwoWayMomentRegionResult
    y_positive: TwoWayMomentRegionResult
    strip_distribution: TwoWayStripDistribution
    edge_strip_reinforcement: SlabReinforcementRegionResult
    corner_torsion: tuple[TwoWayCornerTorsionResult, ...]
    shear: SlabShearResult
    coefficient_correctness_verified_by_library: bool
    complete_engineering_design_approved: bool
    serviceability_dependency: str
    punching_shear_disposition: str
    held_scope: tuple[str, ...]
    source_refs: tuple[str, ...] = ()

    @property
    def provided_reinforcement_is_adequate(self) -> bool:
        return self.nominal_reinforcement_is_adequate and all(
            corner.physical_coverage_status != "HOLD" for corner in self.corner_torsion
        )

    @property
    def nominal_reinforcement_is_adequate(self) -> bool:
        """Check supplied bar areas and dimensions before physical coverage."""
        return (
            all(
                region.reinforcement.is_adequate
                for region in (
                    self.x_negative,
                    self.x_positive,
                    self.y_negative,
                    self.y_positive,
                )
            )
            and self.edge_strip_reinforcement.is_adequate
            and all(corner.is_adequate for corner in self.corner_torsion)
        )


def _moment_region(row: _CheckedStrip, coefficient: float) -> TwoWayMomentRegionResult:
    cut = row.sizing
    assert cut.ast_required_mm2_per_m is not None and cut.neutral_axis_mm is not None
    return TwoWayMomentRegionResult(
        region_id=cut.region_id,
        coefficient=coefficient,
        factored_moment_knm_per_m=abs(cut.signed_moment_knm_per_m),
        ast_required_mm2_per_m=cut.ast_required_mm2_per_m,
        neutral_axis_depth_mm=cut.neutral_axis_mm,
        reinforcement=row.reinforcement,
    )


def _support_shear_demand_kn_per_m(design_input: TwoWayPanelDesignInput) -> float:
    short_span_m = design_input.geometry.x_effective_span_mm / 1000.0
    return design_input.factored_area_load_kn_per_m2 * short_span_m / 2.0


@clause("24.4", "40.2")
def design_two_way_slab_panel(
    design_input: TwoWayPanelDesignInput,
) -> TwoWayPanelDesignResult | SlabCapacityFailureResult:
    """Design common physical topologies without bundling coefficient tables."""
    if not isinstance(design_input, TwoWayPanelDesignInput):
        raise SlabContractError("design_input must be TwoWayPanelDesignInput")
    coefficients = design_input.coefficients
    load = design_input.factored_area_load_kn_per_m2
    short_span_m = design_input.geometry.x_effective_span_mm / 1000.0
    fck = design_input.fck_n_per_mm2
    fy = design_input.fy_n_per_mm2
    thickness = design_input.geometry.thickness_mm
    source_refs = (
        "IS 456:2000 Cl. 24.4",
        "IS 456:2000 Cl. 38.1",
        DISTRIBUTION_SPACING_SOURCE_REF,
        design_input.coefficients.source_reference,
        design_input.coefficients.qualified_acceptance_reference,
    )
    top_x, top_y = design_input.support_depths_mm
    demand = _support_shear_demand_kn_per_m(design_input)

    def cut(
        name: str, alpha: float, depth: float, bars: ProvidedSlabBars
    ) -> tuple[_StripSizing, ProvidedSlabBars]:
        return _size_strip(name, alpha * load * short_span_m**2, depth, fck, fy), bars

    strips, shear = _check_supplied_strips(
        cut(
            "x_negative_continuous_edge",
            -coefficients.alpha_x_negative,
            top_x,
            design_input.x_negative_bars,
        ),
        cut(
            "x_positive_middle_strip",
            coefficients.alpha_x_positive,
            design_input.d_x_mm,
            design_input.x_positive_bars,
        ),
        cut(
            "y_negative_continuous_edge",
            -coefficients.alpha_y_negative,
            top_y,
            design_input.y_negative_bars,
        ),
        cut(
            "y_positive_middle_strip",
            coefficients.alpha_y_positive,
            design_input.d_y_mm,
            design_input.y_positive_bars,
        ),
        shear_kn_per_m=demand,
        thickness_mm=thickness,
        fck=fck,
        fy=fy,
        opposite_pairs=(
            ((0, 1), (2, 3)) if isinstance(design_input, _PlacedPanelInput) else ()
        ),
    )
    overloaded = [
        row.sizing for row in strips if row.sizing.ast_required_mm2_per_m is None
    ]
    if overloaded:
        governing = max(overloaded, key=lambda row: row.utilization)
        failure = slab_capacity_failure(
            component="two_way_slab_panel_flexure",
            governing_region=governing.region_id,
            factored_moment_knm=abs(governing.signed_moment_knm_per_m),
            limiting_moment_knm=governing.limiting_moment_knm_per_m,
            clause_refs=("IS 456:2000 Cl. 24.4", "IS 456:2000 Cl. 38.1"),
            source_refs=source_refs,
        )
        return _CheckedSlabFailure(
            **vars(failure), strips=strips, factored_shear_kn_per_m=demand, shear=shear
        )
    x_negative = _moment_region(strips[0], coefficients.alpha_x_negative)
    x_positive = _moment_region(strips[1], coefficients.alpha_x_positive)
    y_negative = _moment_region(strips[2], coefficients.alpha_y_negative)
    y_positive = _moment_region(strips[3], coefficients.alpha_y_positive)
    edge_strip = check_slab_reinforcement_region(
        region_id="edge_strips_minimum_reinforcement",
        required_for_moment_mm2_per_m=0.0,
        bars=design_input.edge_strip_bars,
        overall_depth_mm=design_input.geometry.thickness_mm,
        effective_depth_mm=min(design_input.d_x_mm, design_input.d_y_mm),
        fy_n_per_mm2=design_input.fy_n_per_mm2,
        distribution_only=True,
    )
    max_positive_ast = max(
        x_positive.ast_required_mm2_per_m, y_positive.ast_required_mm2_per_m
    )
    torsion_zone = design_input.geometry.x_effective_span_mm / 5.0
    bars = design_input.torsion_bars_each_layer
    maximum_torsion_diameter = _maximum_slab_bar_diameter_mm(
        design_input.geometry.thickness_mm
    )
    corner_results = []
    factor_by_class = {
        CornerTorsionClass.FULL: 0.75,
        CornerTorsionClass.HALF: 0.375,
        CornerTorsionClass.NONE: 0.0,
        CornerTorsionClass.NOT_APPLICABLE_FREE_TO_LIFT: 0.0,
    }
    for corner in SlabCorner:
        torsion_class = design_input.support_topology.corner_torsion_class(corner)
        factor = factor_by_class[torsion_class]
        required = factor * max_positive_ast
        area_passed = bars.area_mm2_per_m >= required if factor else None
        diameter_passed = (
            bars.diameter_mm <= maximum_torsion_diameter if factor else None
        )
        clearances = _row_clearances(bars, thickness) if factor else ()
        corner_results.append(
            TwoWayCornerTorsionResult(
                corner=corner,
                torsion_class=torsion_class,
                zone_extent_from_each_edge_mm=torsion_zone,
                required_each_of_four_layers_mm2_per_m=required,
                provided_each_layer_mm2_per_m=bars.area_mm2_per_m,
                is_adequate=area_passed is not False
                and diameter_passed is not False
                and all(c.passed for c in clearances),
                clearances=clearances,
                area_passed=area_passed,
                diameter_passed=diameter_passed,
                bar_diameter_mm=bars.diameter_mm if factor else None,
                maximum_diameter_mm=maximum_torsion_diameter if factor else None,
                diameter_source_ref="IS 456:2000 Cl. 26.5.2.2" if factor else None,
                physical_coverage_status="HOLD" if factor else "NOT_APPLICABLE",
            )
        )
    return TwoWayPanelDesignResult(
        input=design_input,
        x_negative=x_negative,
        x_positive=x_positive,
        y_negative=y_negative,
        y_positive=y_positive,
        strip_distribution=TwoWayStripDistribution(
            x_moment_middle_strip_width_mm=0.75
            * design_input.geometry.y_effective_span_mm,
            x_moment_edge_strip_width_each_mm=0.125
            * design_input.geometry.y_effective_span_mm,
            y_moment_middle_strip_width_mm=0.75
            * design_input.geometry.x_effective_span_mm,
            y_moment_edge_strip_width_each_mm=0.125
            * design_input.geometry.x_effective_span_mm,
            moment_redistribution_applied=False,
        ),
        edge_strip_reinforcement=edge_strip,
        corner_torsion=tuple(corner_results),
        shear=shear,
        source_refs=source_refs + shear.source_refs,
        coefficient_correctness_verified_by_library=coefficients.verified_by_library,
        complete_engineering_design_approved=False,
        serviceability_dependency=(
            "Run check_slab_span_depth_serviceability with an approved limit carrier."
        ),
        punching_shear_disposition=(
            "not_applicable_to_supported_beam_or_wall_supported_udl_panel"
        ),
        held_scope=(
            "Direct deflection and crack-width calculations are held.",
            "Automatic slab shear reinforcement design is held.",
            "Openings, concentrated loads, irregular geometry, and FEM are held.",
            "Flat slabs, drops, column strips, and punching shear require separate approval.",
        ),
    )
