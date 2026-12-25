# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""One physical slab section per supplied layout for single and multiple loads."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from functools import partial

from structural_lib.codes.is456.slab.built_in_coefficients import (
    resolve_builtin_two_way_panel_coefficients,
)
from structural_lib.codes.is456.slab.coefficients import (
    OneWayContinuousCoefficientSet,
    TwoWayPanelCoefficientSet,
)
from structural_lib.codes.is456.slab.detailing import (
    ProvidedSlabBars,
    _crossed_depths_mm,
    _mat_depths_mm,
)
from structural_lib.codes.is456.slab.models import (
    SlabCapacityFailureResult,
    SolidRectangularSlabGeometry,
)
from structural_lib.codes.is456.slab.one_way import OneWaySlabFlexureInput
from structural_lib.codes.is456.slab.one_way_continuous import (
    ContinuousOneWaySlabInput,
    ContinuousSlabCapacityExceededError,
    _PlacedContinuousInput,
)
from structural_lib.codes.is456.slab.serviceability import (
    SlabServiceabilityInput,
    SlabServiceabilityResult,
    check_slab_span_depth_serviceability,
)
from structural_lib.codes.is456.slab.shear import validate_slab_shear_concrete_grade
from structural_lib.codes.is456.slab.topology import (
    CornerLiftCondition,
    OrientedSlabPanelGeometry,
    SlabEdgeContinuity,
    SlabSupportTopology,
    SlabSupportTopologyKind,
)
from structural_lib.codes.is456.slab.two_way_complete import (
    TwoWayPanelDesignInput,
    _PlacedPanelInput,
    design_two_way_slab_panel,
)
from structural_lib.services.contracts.family_f1 import (
    ContinuousOneWaySlabInputV1,
    OneWaySlabInputV1,
    SlabServiceabilityEvidenceV1,
    TwoWaySlabInputV1,
)
from structural_lib.services.contracts.slab_action_set import (
    BuiltinTwoWaySlabCoefficientBasisV1,
    ContinuousOneWaySlabActionSetInputV1,
    ExternalTwoWaySlabCoefficientBasisV1,
    TwoWaySlabActionSetInputV1,
)
from structural_lib.services.slab_api import (
    CompleteOneWaySlabDesignResult,
    ContinuousOneWaySlabDesignResult,
    TwoWaySlabPanelWorkflowResult,
    _check_continuous_one_way_slab_strength,
    _complete_one_way_slab,
    _ContinuousOneWaySlabStrengthResult,
    _one_way_reinforcement,
)


def _reviewed_service(
    evidence: SlabServiceabilityEvidenceV1 | None, span_mm: float, depth_mm: float
) -> SlabServiceabilityResult | None:
    if evidence is None:
        return None
    return check_slab_span_depth_serviceability(
        SlabServiceabilityInput(
            effective_span_mm=span_mm,
            effective_depth_mm=depth_mm,
            reviewed_base_span_depth_limit=evidence.reviewed_base_span_depth_limit,
            reviewed_aggregate_modification_factor=evidence.reviewed_aggregate_modification_factor,
            limit_source_reference=evidence.serviceability_limit_source_reference,
            limit_source_is_approved=evidence.serviceability_limit_source_is_approved,
            qualified_acceptance_reference=evidence.qualified_serviceability_acceptance_reference,
            qualified_acceptance_acknowledged=evidence.qualified_serviceability_acceptance_acknowledged,
        )
    )


_PLACED_SCOPE = (
    "Two touching straight rows per declared face. No opposite steel credit. "
    "Check cover, clearances, anchorage and local edge and corner steel separately."
)


def _one_way_section(request: OneWaySlabInputV1) -> CompleteOneWaySlabDesignResult:
    g, r, mat = request.geometry, request.reinforcement, request.materials
    distribution_depth = None
    if g.bar_layout is None:
        assert g.effective_depth_mm is not None
        depth = g.effective_depth_mm
    else:
        depth, distribution_depth = _crossed_depths_mm(
            thickness_mm=g.thickness_mm,
            cover_mm=g.bar_layout.bottom_clear_cover_mm,
            first=ProvidedSlabBars(r.main_bar_diameter_mm, r.main_bar_spacing_mm),
            second=ProvidedSlabBars(
                r.distribution_bar_diameter_mm, r.distribution_bar_spacing_mm
            ),
            first_outer=g.bar_layout.bottom_outer_direction == "main",
        )
    section = OneWaySlabFlexureInput(
        geometry=SolidRectangularSlabGeometry(
            g.short_effective_span_mm,
            g.long_effective_span_mm,
            g.thickness_mm,
            g.strip_width_mm,
        ),
        d_mm=depth,
        factored_area_load_kn_per_m2=request.actions.factored_area_load_kn_per_m2,
        fck_n_per_mm2=validate_slab_shear_concrete_grade(mat.fck_nmm2),
        fy_n_per_mm2=mat.fy_nmm2,
    )
    reinforcement = _one_way_reinforcement(
        section,
        r.main_bar_diameter_mm,
        r.main_bar_spacing_mm,
        r.distribution_bar_diameter_mm,
        r.distribution_bar_spacing_mm,
        d_distribution_mm=distribution_depth,
    )
    return _complete_one_way_slab(
        reinforcement, **request.serviceability_evidence.model_dump(mode="python")
    )


def _continuous_section(
    request: ContinuousOneWaySlabInputV1 | ContinuousOneWaySlabActionSetInputV1,
    load: float,
    coefficients: OneWayContinuousCoefficientSet,
) -> ContinuousOneWaySlabDesignResult | _ContinuousOneWaySlabStrengthResult:
    g, mat, r = request.geometry, request.materials, request.reinforcement
    basis = (
        request.actions if isinstance(request, ContinuousOneWaySlabInputV1) else request
    )
    bottom = ProvidedSlabBars(r.positive_bar_diameter_mm, r.positive_bar_spacing_mm)
    top = ProvidedSlabBars(r.negative_bar_diameter_mm, r.negative_bar_spacing_mm)
    distribution = ProvidedSlabBars(
        r.distribution_bar_diameter_mm, r.distribution_bar_spacing_mm
    )
    layout = g.bar_layout
    build: Callable[..., ContinuousOneWaySlabInput]
    if layout is None:
        assert g.effective_depth_mm is not None
        depth = g.effective_depth_mm
        build = ContinuousOneWaySlabInput
    else:
        (depth, dist_bottom), (support, dist_top) = _mat_depths_mm(
            bottom=(bottom, distribution),
            top=(top, distribution),
            thickness_mm=g.thickness_mm,
            bottom_cover_mm=layout.bottom_clear_cover_mm,
            top_cover_mm=layout.top_clear_cover_mm,
            bottom_first_outer=layout.bottom_outer_direction == "main",
            top_first_outer=layout.top_outer_direction == "main",
        )
        build = partial(
            _PlacedContinuousInput,
            d_negative_mm=support,
            d_distribution_mm=min(dist_bottom, dist_top),
        )
    data = build(
        geometry=SolidRectangularSlabGeometry(
            g.short_effective_span_mm,
            g.long_effective_span_mm,
            g.thickness_mm,
            g.strip_width_mm,
        ),
        d_mm=depth,
        factored_area_load_kn_per_m2=load,
        fck_n_per_mm2=mat.fck_nmm2,
        fy_n_per_mm2=mat.fy_nmm2,
        coefficients=coefficients,
        number_of_spans=g.number_of_spans,
        maximum_span_variation_percent=g.maximum_span_variation_percent,
        uniform_cross_section_acknowledged=g.uniform_cross_section_acknowledged,
        substantially_uniform_load_acknowledged=basis.substantially_uniform_load_acknowledged,
        redistribution_applied=basis.redistribution_applied,
    )
    try:
        strength = _check_continuous_one_way_slab_strength(
            data, bottom, top, distribution
        )
    except ContinuousSlabCapacityExceededError as error:
        if not coefficients.case_id:
            raise
        raise ContinuousSlabCapacityExceededError(
            replace(
                error.result,
                source_refs=(*error.result.source_refs, coefficients.case_id),
            )
        ) from error
    service = _reviewed_service(
        request.serviceability_evidence, g.short_effective_span_mm, depth
    )
    if service is None:
        return strength
    return ContinuousOneWaySlabDesignResult(
        flexure=strength.flexure,
        positive_reinforcement=strength.positive_reinforcement,
        negative_reinforcement=strength.negative_reinforcement,
        distribution_reinforcement=strength.distribution_reinforcement,
        shear=strength.shear,
        serviceability=service,
        punching_shear_disposition=strength.shear.punching_shear_disposition,
    )


def _panel_section(
    request: TwoWaySlabInputV1 | TwoWaySlabActionSetInputV1,
    load: float,
    basis: (
        ExternalTwoWaySlabCoefficientBasisV1
        | BuiltinTwoWaySlabCoefficientBasisV1
        | None
    ) = None,
) -> tuple[TwoWayPanelCoefficientSet, TwoWaySlabPanelWorkflowResult]:
    g, mat, r = request.geometry, request.materials, request.reinforcement
    geometry = OrientedSlabPanelGeometry(
        g.x_effective_span_mm, g.y_effective_span_mm, g.thickness_mm
    )
    topology = SlabSupportTopology(
        x_min=SlabEdgeContinuity(g.x_min_edge),
        x_max=SlabEdgeContinuity(g.x_max_edge),
        y_min=SlabEdgeContinuity(g.y_min_edge),
        y_max=SlabEdgeContinuity(g.y_max_edge),
        corner_lift_condition=CornerLiftCondition(g.corner_lift_condition),
    )
    if basis is None or isinstance(basis, BuiltinTwoWaySlabCoefficientBasisV1):
        coefficients = resolve_builtin_two_way_panel_coefficients(
            geometry=geometry, topology=topology
        )
    else:
        coefficients = TwoWayPanelCoefficientSet(
            support_topology_kind=SlabSupportTopologyKind(basis.support_topology_kind),
            alpha_x_negative=basis.alpha_x_negative,
            alpha_x_positive=basis.alpha_x_positive,
            alpha_y_negative=basis.alpha_y_negative,
            alpha_y_positive=basis.alpha_y_positive,
            source_reference=basis.coefficient_source_reference,
            source_is_approved=basis.coefficient_source_is_approved,
            qualified_acceptance_reference=basis.qualified_coefficient_acceptance_reference,
            qualified_acceptance_acknowledged=basis.qualified_coefficient_acceptance_acknowledged,
        )

    xb = ProvidedSlabBars(r.x_positive_bar_diameter_mm, r.x_positive_bar_spacing_mm)
    yb = ProvidedSlabBars(r.y_positive_bar_diameter_mm, r.y_positive_bar_spacing_mm)
    xt = ProvidedSlabBars(r.x_negative_bar_diameter_mm, r.x_negative_bar_spacing_mm)
    yt = ProvidedSlabBars(r.y_negative_bar_diameter_mm, r.y_negative_bar_spacing_mm)
    layout = g.bar_layout
    build: Callable[..., TwoWayPanelDesignInput]
    if layout is None:
        assert g.d_x_mm is not None and g.d_y_mm is not None
        dx, dy = g.d_x_mm, g.d_y_mm
        build = TwoWayPanelDesignInput
    else:
        (dx, dy), (tx, ty) = _mat_depths_mm(
            bottom=(xb, yb),
            top=(xt, yt),
            thickness_mm=g.thickness_mm,
            bottom_cover_mm=layout.bottom_clear_cover_mm,
            top_cover_mm=layout.top_clear_cover_mm,
            bottom_first_outer=layout.bottom_outer_direction == "x",
            top_first_outer=layout.top_outer_direction == "x",
        )
        build = partial(_PlacedPanelInput, d_x_negative_mm=tx, d_y_negative_mm=ty)
    panel = design_two_way_slab_panel(
        build(
            geometry=geometry,
            support_topology=topology,
            coefficients=coefficients,
            factored_area_load_kn_per_m2=load,
            d_x_mm=dx,
            d_y_mm=dy,
            fck_n_per_mm2=mat.fck_nmm2,
            fy_n_per_mm2=mat.fy_nmm2,
            x_positive_bars=xb,
            y_positive_bars=yb,
            x_negative_bars=xt,
            y_negative_bars=yt,
            edge_strip_bars=ProvidedSlabBars(
                r.edge_strip_bar_diameter_mm, r.edge_strip_bar_spacing_mm
            ),
            torsion_bars_each_layer=ProvidedSlabBars(
                r.torsion_bar_diameter_mm, r.torsion_bar_spacing_mm
            ),
        )
    )
    service = None
    if isinstance(panel, SlabCapacityFailureResult):
        if coefficients.case_id:
            panel = replace(
                panel, source_refs=(*panel.source_refs, coefficients.case_id)
            )
    else:
        service = _reviewed_service(
            request.serviceability_evidence, g.x_effective_span_mm, min(dx, dy)
        )
        if service is not None:
            panel = replace(
                panel,
                serviceability_dependency="evaluated_by_composed_workflow_with_reviewed_limit_carrier",
            )
    return coefficients, TwoWaySlabPanelWorkflowResult(
        panel=panel, serviceability=service
    )
