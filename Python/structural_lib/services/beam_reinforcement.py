# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Evaluate explicitly supplied longitudinal reinforcement for rectangular beams.

This service deliberately keeps three different truths separate:

* flexural design calculates required ``Ast``/``Asc``;
* the maintained optimizer can recommend a preliminary arrangement; and
* only caller-supplied, source-referenced bars can receive a detailing result.

All dimensions are millimetres, steel areas are mm2, stresses are N/mm2, and
support shear is kN.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any, Literal

from structural_lib.beam.flexure import (
    _BarDepth,
    _flexural_capacity,
    _flexure_decision,
    _RectangularDepthSection,
)
from structural_lib.beam.reinforcement import Face
from structural_lib.codes.is456.beam.detailing import (
    AnchorageCheckResult,
    _check_clear_spacing,
    _side_face_reinforcement_requirements,
    calculate_bar_spacing,
    check_anchorage_at_simple_support,
)
from structural_lib.codes.is456.common.reinforcement import (
    _minimum_is456_bar_clearance_mm,
    max_steel_area,
)
from structural_lib.services.rebar_optimizer import Objective, optimize_bar_arrangement

__all__ = [
    "BeamReinforcementEvaluationV1",
    "BeamReinforcementSelectionConstraintsV1",
    "LongitudinalBarLayersV1",
    "SuppliedBeamReinforcementV1",
    "evaluate_supplied_beam_reinforcement_v1",
]

ReinforcementStatus = Literal["PASS", "FAIL", "HOLD"]


def _finite_positive(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite positive real number")
    if not math.isfinite(float(value)) or value <= 0:
        raise ValueError(f"{name} must be a finite positive real number")


def _finite_non_negative(name: str, value: float) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite non-negative real number")
    if not math.isfinite(float(value)) or value < 0:
        raise ValueError(f"{name} must be a finite non-negative real number")


@dataclass(frozen=True)
class LongitudinalBarLayersV1:
    """One bar diameter arranged in explicit layers from the tension face inward."""

    diameter_mm: float
    bars_per_layer: tuple[int, ...]
    vertical_center_spacings_mm: tuple[float, ...] = ()

    def __post_init__(self) -> None:
        _finite_positive("diameter_mm", self.diameter_mm)
        if not isinstance(self.bars_per_layer, tuple) or not isinstance(
            self.vertical_center_spacings_mm, tuple
        ):
            raise ValueError("bar layers and spacings must be immutable tuples")
        if not self.bars_per_layer or any(
            isinstance(count, bool) or not isinstance(count, int) or count < 2
            for count in self.bars_per_layer
        ):
            raise ValueError("bars_per_layer must contain at least two bars per layer")
        if len(self.vertical_center_spacings_mm) != len(self.bars_per_layer) - 1:
            raise ValueError(
                "vertical_center_spacings_mm must contain one value between layers"
            )
        for spacing in self.vertical_center_spacings_mm:
            _finite_positive("vertical_center_spacings_mm", spacing)

    @property
    def count(self) -> int:
        return sum(self.bars_per_layer)

    @property
    def layers(self) -> int:
        return len(self.bars_per_layer)

    @property
    def area_provided_mm2(self) -> float:
        return self.count * math.pi * self.diameter_mm**2 / 4.0


@dataclass(frozen=True)
class BeamReinforcementSelectionConstraintsV1:
    """Explicit bounded inputs for the preliminary bar recommendation."""

    permitted_diameters_mm: tuple[float, ...]
    maximum_layers: int
    maximum_bars_per_layer: int
    nominal_max_aggregate_size_mm: float
    effective_depth_tolerance_mm: float
    objective: Objective
    source_reference: str

    def __post_init__(self) -> None:
        if not isinstance(self.permitted_diameters_mm, tuple) or not (
            self.permitted_diameters_mm
        ):
            raise ValueError("permitted_diameters_mm must not be empty")
        for diameter in self.permitted_diameters_mm:
            _finite_positive("permitted_diameters_mm", diameter)
        normalized = tuple(float(value) for value in self.permitted_diameters_mm)
        if normalized != tuple(sorted(set(normalized))):
            raise ValueError(
                "permitted_diameters_mm must be unique and strictly increasing"
            )
        for name, value in (
            ("maximum_layers", self.maximum_layers),
            ("maximum_bars_per_layer", self.maximum_bars_per_layer),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError(f"{name} must be a positive integer")
        _finite_positive(
            "nominal_max_aggregate_size_mm", self.nominal_max_aggregate_size_mm
        )
        _finite_non_negative(
            "effective_depth_tolerance_mm", self.effective_depth_tolerance_mm
        )
        if self.objective not in {"min_area", "min_bar_count", "max_spacing"}:
            raise ValueError(f"unsupported reinforcement objective: {self.objective}")
        if not isinstance(self.source_reference, str) or not (
            self.source_reference.strip()
        ):
            raise ValueError("selection source_reference must not be empty")


@dataclass(frozen=True)
class SuppliedBeamReinforcementV1:
    """Exact supplied tension/top-bar layers and anchorage arrangement."""

    tension: LongitudinalBarLayersV1
    compression_or_hanger: LongitudinalBarLayersV1
    bar_type: Literal["deformed", "plain"]
    has_standard_bend_at_start: bool
    has_standard_bend_at_end: bool
    source_reference: str

    def __post_init__(self) -> None:
        if not isinstance(self.tension, LongitudinalBarLayersV1) or not isinstance(
            self.compression_or_hanger, LongitudinalBarLayersV1
        ):
            raise ValueError("supplied tension and top bars must be layer contracts")
        if self.bar_type not in {"deformed", "plain"}:
            raise ValueError("bar_type must be 'deformed' or 'plain'")
        if not isinstance(self.has_standard_bend_at_start, bool) or not isinstance(
            self.has_standard_bend_at_end, bool
        ):
            raise ValueError("support bend flags must be boolean")
        if not isinstance(self.source_reference, str) or not (
            self.source_reference.strip()
        ):
            raise ValueError(
                "supplied reinforcement source_reference must not be empty"
            )


@dataclass(frozen=True)
class BeamReinforcementEvaluationV1:
    """Bounded supplied-reinforcement result; not a professional approval."""

    status: ReinforcementStatus
    ast_required_mm2: float
    asc_required_mm2: float
    recommended_tension: dict[str, object] | None
    supplied_tension: dict[str, object] | None
    supplied_compression_or_hanger: dict[str, object] | None
    checks: dict[str, object]
    issues: tuple[dict[str, str], ...]
    clause_refs: dict[str, str]
    provenance: dict[str, str | None]
    limitations: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": "beam-reinforcement-evaluation/v1",
            "status": self.status,
            "ast_required_mm2": self.ast_required_mm2,
            "asc_required_mm2": self.asc_required_mm2,
            "recommended_tension": self.recommended_tension,
            "supplied_tension": self.supplied_tension,
            "supplied_compression_or_hanger": (self.supplied_compression_or_hanger),
            "checks": self.checks,
            "issues": list(self.issues),
            "clause_refs": self.clause_refs,
            "provenance": self.provenance,
            "limitations": list(self.limitations),
            "qualified_review_required": True,
        }


def _issue(code: str, message: str) -> dict[str, str]:
    return {"code": code, "message": message}


def _missing_side_steel(web_depth_mm: float, width_mm: float) -> dict[str, str] | None:
    """Both supplied beam profiles only describe top and bottom steel."""
    required, area, pitch = _side_face_reinforcement_requirements(
        D=web_depth_mm, b=width_mm, threshold=750.0
    )
    if not required:
        return None
    return _issue(
        "BEAM.SIDE_FACE_REINFORCEMENT_HELD",
        f"IS 456 Cl 26.5.1.3 requires {area:g} mm² per web face at spacing up to {pitch:g} mm. Side bars are unverified.",
    )


def _arrangement_payload(arrangement: LongitudinalBarLayersV1) -> dict[str, object]:
    return {
        "diameter_mm": arrangement.diameter_mm,
        "bars_per_layer": list(arrangement.bars_per_layer),
        "vertical_center_spacings_mm": list(arrangement.vertical_center_spacings_mm),
        "count": arrangement.count,
        "layers": arrangement.layers,
        "area_provided_mm2": arrangement.area_provided_mm2,
    }


def _recommendation(
    *,
    ast_required_mm2: float,
    b_mm: float,
    cover_mm: float,
    stirrup_dia_mm: float,
    selection: BeamReinforcementSelectionConstraintsV1,
) -> tuple[dict[str, object] | None, bool]:
    result = optimize_bar_arrangement(
        ast_required_mm2=ast_required_mm2,
        b_mm=b_mm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        allowed_dia_mm=selection.permitted_diameters_mm,
        max_layers=selection.maximum_layers,
        objective=selection.objective,
        agg_size_mm=selection.nominal_max_aggregate_size_mm,
        min_total_bars=2,
        max_bars_per_layer=selection.maximum_bars_per_layer,
    )
    if not result.is_feasible or result.arrangement is None:
        return None, False
    arrangement = result.arrangement
    spacing_mm = arrangement.spacing if math.isfinite(arrangement.spacing) else None
    return (
        {
            "status": "PRELIMINARY_RECOMMENDATION_NOT_SUPPLIED_DETAILING",
            "count": arrangement.count,
            "diameter_mm": arrangement.diameter,
            "area_provided_mm2": (
                arrangement.count * math.pi * arrangement.diameter**2 / 4.0
            ),
            "horizontal_center_spacing_mm": spacing_mm,
            "layers": arrangement.layers,
            "objective": result.objective,
            "candidates_considered": result.candidates_considered,
            "limitations": [
                "Layer-by-layer distribution, vertical spacing, effective-depth identity, and anchorage remain to be supplied and checked."
            ],
        },
        True,
    )


def _spacing_checks(
    *,
    arrangement: LongitudinalBarLayersV1,
    b_mm: float,
    cover_mm: float,
    stirrup_dia_mm: float,
    aggregate_size_mm: float,
) -> dict[str, object]:
    """Screen a nominal aligned layout. Counts do not certify site positions."""
    dia = arrangement.diameter_mm
    horizontal_limit = _minimum_is456_bar_clearance_mm(
        aggregate_size_mm, dia, vertical=False
    )
    vertical_limit = _minimum_is456_bar_clearance_mm(
        aggregate_size_mm, dia, vertical=True
    )
    # Spread each row over a subset of the fullest row's axes, including
    # both end bars. Use its shortest interval, even if the gaps are unequal.
    fullest = max(arrangement.bars_per_layer)
    pitch = calculate_bar_spacing(b_mm, cover_mm, stirrup_dia_mm, dia, fullest)
    horizontal: list[dict[str, object]] = []
    for index, bar_count in enumerate(arrangement.bars_per_layer, start=1):
        center_spacing = pitch * ((fullest - 1) // (bar_count - 1))
        ok, message = _check_clear_spacing(center_spacing, dia, horizontal_limit)
        horizontal.append(
            {
                "layer": index,
                "bar_count": bar_count,
                "center_spacing_mm": center_spacing,
                "minimum_clear_spacing_mm": horizontal_limit,
                "clear_spacing_mm": center_spacing - arrangement.diameter_mm,
                "is_adequate": ok,
                "message": message,
            }
        )
    vertical: list[dict[str, object]] = []
    for index, center_spacing in enumerate(
        arrangement.vertical_center_spacings_mm, start=1
    ):
        ok, message = _check_clear_spacing(center_spacing, dia, vertical_limit)
        vertical.append(
            {
                "between_layers": [index, index + 1],
                "center_spacing_mm": center_spacing,
                "minimum_clear_spacing_mm": vertical_limit,
                "clear_spacing_mm": center_spacing - arrangement.diameter_mm,
                "is_adequate": ok,
                "message": message,
            }
        )
    return {
        "horizontal": horizontal,
        "vertical": vertical,
        "is_adequate": all(bool(item["is_adequate"]) for item in horizontal)
        and all(bool(item["is_adequate"]) for item in vertical),
    }


def _layer_centres_from_face_mm(
    arrangement: LongitudinalBarLayersV1,
    *,
    cover_mm: float,
    stirrup_dia_mm: float,
) -> tuple[float, ...]:
    centres = [cover_mm + stirrup_dia_mm + arrangement.diameter_mm / 2.0]
    for spacing in arrangement.vertical_center_spacings_mm:
        centres.append(centres[-1] + spacing)
    return tuple(centres)


def _bar_depths(
    arrangement: LongitudinalBarLayersV1,
    centres_mm: tuple[float, ...],
    face: Face,
    depth_mm: float,
) -> tuple[_BarDepth, ...]:
    """Expand the declared layers inward from their physical face."""
    return tuple(
        _BarDepth(
            bar_id=f"{face.value}-{layer}-{index}",
            diameter_mm=arrangement.diameter_mm,
            y_from_top_mm=centre if face is Face.TOP else depth_mm - centre,
            face=face,
            layer=layer,
        )
        for layer, (count, centre) in enumerate(
            zip(arrangement.bars_per_layer, centres_mm, strict=True), start=1
        )
        for index in range(1, count + 1)
    )


def _evaluate_physical_flexure(
    *,
    tension: LongitudinalBarLayersV1,
    compression: LongitudinalBarLayersV1,
    profile_id: str,
    input_hash: str,
    face: Face,
    moment_knm: float,
    width_mm: float,
    depth_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    cover_mm: float,
    stirrup_dia_mm: float,
    compression_centres_mm: tuple[float, ...] | None = None,
) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Check the actual bars on both faces with the section equilibrium owner."""
    opposite = Face.BOTTOM if face is Face.TOP else Face.TOP
    tension_centres = _layer_centres_from_face_mm(
        tension, cover_mm=cover_mm, stirrup_dia_mm=stirrup_dia_mm
    )
    if compression_centres_mm is None:
        compression_centres_mm = _layer_centres_from_face_mm(
            compression,
            cover_mm=cover_mm,
            stirrup_dia_mm=stirrup_dia_mm,
        )
    capacity = _flexural_capacity(
        _RectangularDepthSection(
            profile_id=profile_id,
            web_width_mm=width_mm,
            depth_mm=depth_mm,
            concrete_strength_n_per_mm2=fck_nmm2,
            steel_yield_strength_n_per_mm2=fy_nmm2,
            bars=_bar_depths(tension, tension_centres, face, depth_mm)
            + _bar_depths(
                compression,
                compression_centres_mm,
                opposite,
                depth_mm,
            ),
            tension_face=face,
        )
    )
    signed_moment = -moment_knm if face is Face.TOP else moment_knm
    decision = _flexure_decision(capacity, signed_moment)
    evidence: dict[str, Any] = {
        "status": "HOLD" if decision is None else "PASS" if decision.passed else "FAIL",
        "execution": capacity.execution.value,
        "applicability": capacity.applicability.value,
        "tension_face": face.value,
        "signed_moment_knm": signed_moment,
        "input_hash": input_hash,
        "capacity_result_id": capacity.result_id,
        "method_revision_id": capacity.provenance.method_revision_id,
        "code_data_revision_id": capacity.provenance.code_data_revision_id,
        "source_references": list(capacity.provenance.source_references),
        "equilibrium_moment_knm": capacity.outputs.get("equilibrium_moment_knm"),
        "capacity_knm": decision.capacity_knm if decision else None,
        "maximum_tension_strain": capacity.outputs.get("maximum_tension_strain"),
        "minimum_tension_strain": capacity.outputs.get("minimum_tension_strain"),
        "effective_depth_mm": capacity.outputs.get("effective_depth_mm"),
        "compression_steel_depth_mm": capacity.outputs.get(
            "compression_steel_depth_mm"
        ),
        "over_reinforced": capacity.outputs.get("over_reinforced"),
        "equilibrium_neutral_axis_depth_mm": capacity.outputs.get(
            "equilibrium_neutral_axis_depth_mm"
        ),
        "limiting_neutral_axis_depth_mm": capacity.outputs.get(
            "limiting_neutral_axis_depth_mm"
        ),
        "utilization": decision.utilization if decision else None,
        "minimum_steel_pass": decision.minimum_steel_pass if decision else None,
        "maximum_steel_pass": decision.maximum_steel_pass if decision else None,
        "moment_pass": decision.moment_pass if decision else None,
    }
    issues = [
        {
            "code": item.code,
            "path": (
                "actions.mu_knm"
                if item.code == "FLEXURE.MOMENT_EXCEEDED"
                else "reinforcement"
            ),
            "message": item.message,
        }
        for item in (decision.diagnostics if decision else capacity.diagnostics)
    ]
    return evidence, issues


def _weighted_centroid_from_face_mm(
    arrangement: LongitudinalBarLayersV1, centres_mm: tuple[float, ...]
) -> float:
    return (
        math.fsum(
            count * centre
            for count, centre in zip(
                arrangement.bars_per_layer, centres_mm, strict=True
            )
        )
        / arrangement.count
    )


@dataclass(frozen=True)
class _PlacedLayers:
    tension_centres_mm: tuple[float, ...]
    compression_centres_mm: tuple[float, ...]
    centroid_cover_mm: float
    compression_depth_mm: float


def _placed_layers(
    supplied: SuppliedBeamReinforcementV1, cover_mm: float, stirrup_dia_mm: float
) -> _PlacedLayers:
    """One source for both centroids, including unequal numbers of bars per layer."""
    tension = _layer_centres_from_face_mm(
        supplied.tension, cover_mm=cover_mm, stirrup_dia_mm=stirrup_dia_mm
    )
    compression = _layer_centres_from_face_mm(
        supplied.compression_or_hanger, cover_mm=cover_mm, stirrup_dia_mm=stirrup_dia_mm
    )
    return _PlacedLayers(
        tension,
        compression,
        _weighted_centroid_from_face_mm(supplied.tension, tension),
        _weighted_centroid_from_face_mm(supplied.compression_or_hanger, compression),
    )


def _anchorage_payload(result: AnchorageCheckResult) -> dict[str, object]:
    return {
        "is_adequate": result.is_adequate,
        "ld_required_mm": result.ld_required,
        "ld_available_mm": result.ld_available,
        "m1_enhancement": result.m1_enhancement,
        "utilization": result.utilization,
        "errors": list(result.errors),
        "warnings": list(result.warnings),
    }


def evaluate_supplied_beam_reinforcement_v1(
    *,
    ast_required_mm2: float,
    asc_required_mm2: float,
    b_mm: float,
    D_mm: float,
    d_design_mm: float,
    d_dash_design_mm: float | None,
    cover_mm: float,
    stirrup_dia_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    vu_kn: float,
    support_width_start_mm: float | None,
    support_width_end_mm: float | None,
    support_width_source_reference: str | None,
    selection: BeamReinforcementSelectionConstraintsV1,
    supplied: SuppliedBeamReinforcementV1 | None,
) -> BeamReinforcementEvaluationV1:
    """Check detailing and areas against caller-provided steel demands.

    This function has no moment input. Use beam.check_supplied for a physical
    flexure decision on a supplied rectangular beam.
    """

    return _evaluate_reinforcement(
        use_width_screen=True,
        ast_required_mm2=ast_required_mm2,
        asc_required_mm2=asc_required_mm2,
        b_mm=b_mm,
        D_mm=D_mm,
        d_design_mm=d_design_mm,
        d_dash_design_mm=d_dash_design_mm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        vu_kn=vu_kn,
        support_width_start_mm=support_width_start_mm,
        support_width_end_mm=support_width_end_mm,
        support_width_source_reference=support_width_source_reference,
        selection=selection,
        supplied=supplied,
    )


def _evaluate_reinforcement(
    *,
    use_width_screen: bool,
    physical_status: ReinforcementStatus | None = None,
    ast_required_mm2: float,
    asc_required_mm2: float,
    b_mm: float,
    D_mm: float,
    d_design_mm: float,
    d_dash_design_mm: float | None,
    cover_mm: float,
    stirrup_dia_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    vu_kn: float,
    support_width_start_mm: float | None,
    support_width_end_mm: float | None,
    support_width_source_reference: str | None,
    selection: BeamReinforcementSelectionConstraintsV1,
    supplied: SuppliedBeamReinforcementV1 | None,
) -> BeamReinforcementEvaluationV1:
    """Evaluate bar groups before composing the selected support method."""
    if not isinstance(selection, BeamReinforcementSelectionConstraintsV1):
        raise TypeError("selection must be BeamReinforcementSelectionConstraintsV1")
    if supplied is not None and not isinstance(supplied, SuppliedBeamReinforcementV1):
        raise TypeError("supplied must be SuppliedBeamReinforcementV1 or None")
    for name, value in (
        ("ast_required_mm2", ast_required_mm2),
        ("b_mm", b_mm),
        ("D_mm", D_mm),
        ("d_design_mm", d_design_mm),
        ("cover_mm", cover_mm),
        ("stirrup_dia_mm", stirrup_dia_mm),
        ("fck_nmm2", fck_nmm2),
        ("fy_nmm2", fy_nmm2),
    ):
        _finite_positive(name, value)
    _finite_non_negative("asc_required_mm2", asc_required_mm2)
    _finite_non_negative("vu_kn", vu_kn)
    if not 0 < d_design_mm < D_mm:
        raise ValueError("d_design_mm must lie within the overall depth")
    if d_dash_design_mm is not None:
        _finite_positive("d_dash_design_mm", d_dash_design_mm)
        if d_dash_design_mm >= D_mm:
            raise ValueError("d_dash_design_mm must lie within the overall depth")
    if support_width_start_mm is not None:
        _finite_positive("support_width_start_mm", support_width_start_mm)
    if support_width_end_mm is not None:
        _finite_positive("support_width_end_mm", support_width_end_mm)
    if supplied is not None and any(
        diameter not in selection.permitted_diameters_mm
        for diameter in (
            supplied.tension.diameter_mm,
            supplied.compression_or_hanger.diameter_mm,
        )
    ):
        raise ValueError("supplied bar diameters must be in permitted_diameters_mm")
    if supplied is not None:
        for name, arrangement in (
            ("tension", supplied.tension),
            ("compression_or_hanger", supplied.compression_or_hanger),
        ):
            if arrangement.layers > selection.maximum_layers:
                raise ValueError(f"{name} layers exceed maximum_layers")
            if max(arrangement.bars_per_layer) > selection.maximum_bars_per_layer:
                raise ValueError(f"{name} bars per layer exceed the explicit maximum")

    recommendation, recommendation_feasible = _recommendation(
        ast_required_mm2=ast_required_mm2,
        b_mm=b_mm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        selection=selection,
    )
    base_provenance = {
        "selection_constraints": selection.source_reference,
        "supplied_reinforcement": (
            supplied.source_reference if supplied is not None else None
        ),
        "support_width": support_width_source_reference,
    }
    limitations = (
        "Rectangular, non-bundled bars of one diameter per tension/top group only.",
        "Layer counts assume aligned subsets of the fullest row. Horizontal pitches are minima. Verify actual axes separately.",
        "No curtailment, lap location, joint congestion, construction sequence, or seismic capacity-design claim.",
        (
            "Anchorage uses the maintained conservative simple-support check with zero M1/V enhancement."
            if use_width_screen
            else "Physical anchorage checks the submitted bottom bar paths. No cage fit or joint approval."
        ),
        "Qualified structural-engineering review remains required.",
    )
    clause_refs = {
        "minimum_clear_spacing": "IS 456:2000 Cl 26.3.2",
        "longitudinal_reinforcement": "IS 456:2000 Cl 26.5.1",
        "maximum_tension_reinforcement": "IS 456:2000 Cl 26.5.1.1(b)",
        "maximum_compression_reinforcement": "IS 456:2000 Cl 26.5.1.2",
        "development_length": "IS 456:2000 Cl 26.2.1/26.2.1.1",
        "simple_support_anchorage": "IS 456:2000 Cl 26.2.3.3",
    }
    if supplied is None:
        missing_supply_issues = [
            _issue(
                "BEAM_SUPPLIED_REINFORCEMENT_NOT_SUPPLIED",
                "Required steel was calculated, but no source-referenced longitudinal bar arrangement was supplied.",
            )
        ]
        if not recommendation_feasible:
            missing_supply_issues.append(
                _issue(
                    "BEAM_REINFORCEMENT_RECOMMENDATION_INFEASIBLE",
                    "No preliminary tension-bar recommendation satisfies the explicit selection constraints.",
                )
            )
        return BeamReinforcementEvaluationV1(
            status="HOLD",
            ast_required_mm2=ast_required_mm2,
            asc_required_mm2=asc_required_mm2,
            recommended_tension=recommendation,
            supplied_tension=None,
            supplied_compression_or_hanger=None,
            checks={"supply_complete": False, "has_known_failure": False},
            issues=tuple(missing_supply_issues),
            clause_refs=clause_refs,
            provenance=base_provenance,
            limitations=limitations,
        )

    tension = supplied.tension
    compression = supplied.compression_or_hanger
    tension_spacing = _spacing_checks(
        arrangement=tension,
        b_mm=b_mm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        aggregate_size_mm=selection.nominal_max_aggregate_size_mm,
    )
    compression_spacing = _spacing_checks(
        arrangement=compression,
        b_mm=b_mm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        aggregate_size_mm=selection.nominal_max_aggregate_size_mm,
    )

    placed = _placed_layers(supplied, cover_mm, stirrup_dia_mm)
    tension_centres = placed.tension_centres_mm
    compression_centres = placed.compression_centres_mm
    d_supplied_mm = D_mm - placed.centroid_cover_mm
    d_difference_mm = abs(d_supplied_mm - d_design_mm)
    d_ok = d_difference_mm <= selection.effective_depth_tolerance_mm
    d_dash_supplied_mm = placed.compression_depth_mm
    d_dash_difference_mm = (
        abs(d_dash_supplied_mm - d_dash_design_mm)
        if asc_required_mm2 > 0 and d_dash_design_mm is not None
        else None
    )
    d_dash_ok = asc_required_mm2 <= 0 or (
        d_dash_difference_mm is not None
        and d_dash_difference_mm <= selection.effective_depth_tolerance_mm
    )
    compression_depth_complete = asc_required_mm2 <= 0 or d_dash_design_mm is not None
    group_clear_spacing_mm = (
        D_mm
        - (tension_centres[-1] + tension.diameter_mm / 2.0)
        - (compression_centres[-1] + compression.diameter_mm / 2.0)
    )
    group_min_clear_spacing_mm = _minimum_is456_bar_clearance_mm(
        selection.nominal_max_aggregate_size_mm,
        max(tension.diameter_mm, compression.diameter_mm),
        vertical=True,
    )
    group_clear_ok = group_clear_spacing_mm + 1e-9 >= group_min_clear_spacing_mm

    tension_area_ok = tension.area_provided_mm2 + 1e-9 >= ast_required_mm2
    compression_area_ok = compression.area_provided_mm2 + 1e-9 >= asc_required_mm2
    maximum_area_mm2 = max_steel_area(b_mm, D_mm)
    tension_maximum_ok = tension.area_provided_mm2 <= maximum_area_mm2
    compression_maximum_ok = compression.area_provided_mm2 <= maximum_area_mm2
    support_complete = (
        support_width_start_mm is not None
        and support_width_end_mm is not None
        and support_width_source_reference is not None
        and support_width_source_reference.strip() != ""
    )
    start_anchorage: AnchorageCheckResult | None = None
    end_anchorage: AnchorageCheckResult | None = None
    if use_width_screen and support_complete:
        assert support_width_start_mm is not None
        assert support_width_end_mm is not None
        start_anchorage = check_anchorage_at_simple_support(
            bar_dia=tension.diameter_mm,
            fck=fck_nmm2,
            fy=fy_nmm2,
            vu_kn=vu_kn,
            support_width=support_width_start_mm,
            cover=cover_mm,
            bar_type=supplied.bar_type,
            has_standard_bend=supplied.has_standard_bend_at_start,
        )
        end_anchorage = check_anchorage_at_simple_support(
            bar_dia=tension.diameter_mm,
            fck=fck_nmm2,
            fy=fy_nmm2,
            vu_kn=vu_kn,
            support_width=support_width_end_mm,
            cover=cover_mm,
            bar_type=supplied.bar_type,
            has_standard_bend=supplied.has_standard_bend_at_end,
        )

    issues: list[dict[str, str]] = []
    gaps: list[dict[str, str]] = []
    if side_steel := _missing_side_steel(D_mm, b_mm):
        gaps.append(side_steel)
    # Caller-specified areas remain binding. A sizing pair generated from
    # a moment is only one solution. Use the independently solved section
    # for that demand and retain the area comparison as a diagnostic.
    check_seed_shortfall = physical_status in (None, "FAIL")
    if check_seed_shortfall and not tension_area_ok:
        issues.append(
            _issue(
                "BEAM_TENSION_REINFORCEMENT_AREA_INSUFFICIENT",
                "Supplied tension-bar area is below calculated Ast.",
            )
        )
    if check_seed_shortfall and not compression_area_ok:
        issues.append(
            _issue(
                "BEAM_COMPRESSION_REINFORCEMENT_AREA_INSUFFICIENT",
                "Supplied compression-bar area is below calculated Asc.",
            )
        )
    if not tension_maximum_ok:
        issues.append(
            _issue(
                "BEAM_TENSION_REINFORCEMENT_AREA_EXCESSIVE",
                "Supplied tension-bar area exceeds the maximum 4% of bD.",
            )
        )
    if not compression_maximum_ok:
        issues.append(
            _issue(
                "BEAM_COMPRESSION_REINFORCEMENT_AREA_EXCESSIVE",
                "Supplied compression/top-bar area exceeds the maximum 4% of bD.",
            )
        )
    if not bool(tension_spacing["is_adequate"]):
        issues.append(
            _issue(
                "BEAM_TENSION_BAR_SPACING_INADEQUATE",
                "Supplied tension-bar horizontal or vertical spacing is inadequate.",
            )
        )
    if not bool(compression_spacing["is_adequate"]):
        issues.append(
            _issue(
                "BEAM_COMPRESSION_BAR_SPACING_INADEQUATE",
                "Supplied top-bar horizontal or vertical spacing is inadequate.",
            )
        )
    if not d_ok:
        issues.append(
            _issue(
                "BEAM_SUPPLIED_EFFECTIVE_DEPTH_MISMATCH",
                "The supplied tension-layer centroid does not match the design effective depth within tolerance.",
            )
        )
    if not d_dash_ok:
        if compression_depth_complete:
            issues.append(
                _issue(
                    "BEAM_SUPPLIED_COMPRESSION_DEPTH_MISMATCH",
                    "The supplied compression-layer centroid does not match the design compression depth within tolerance.",
                )
            )
        else:
            gaps.append(
                _issue(
                    "BEAM_COMPRESSION_DEPTH_BASIS_NOT_SUPPLIED",
                    "Calculated compression reinforcement requires a supplied design compression-depth basis.",
                )
            )
    if not group_clear_ok:
        issues.append(
            _issue(
                "BEAM_LONGITUDINAL_GROUP_CLEARANCE_INADEQUATE",
                "Tension and top reinforcement groups do not retain the required clear vertical separation.",
            )
        )
    if use_width_screen and not support_complete:
        gaps.append(
            _issue(
                "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED",
                "Both support widths and their source reference are required for anchorage evaluation.",
            )
        )
    else:
        if start_anchorage is not None and not start_anchorage.is_adequate:
            issues.append(
                _issue(
                    "BEAM_START_SUPPORT_ANCHORAGE_INADEQUATE",
                    "Supplied tension bars fail the maintained start-support anchorage check.",
                )
            )
        if end_anchorage is not None and not end_anchorage.is_adequate:
            issues.append(
                _issue(
                    "BEAM_END_SUPPORT_ANCHORAGE_INADEQUATE",
                    "Supplied tension bars fail the maintained end-support anchorage check.",
                )
            )

    status: ReinforcementStatus
    if gaps:
        status = "HOLD"
    elif issues:
        status = "FAIL"
    else:
        status = "PASS"
    return BeamReinforcementEvaluationV1(
        status=status,
        ast_required_mm2=ast_required_mm2,
        asc_required_mm2=asc_required_mm2,
        recommended_tension=recommendation,
        supplied_tension=_arrangement_payload(tension),
        supplied_compression_or_hanger=_arrangement_payload(compression),
        checks={
            "supply_complete": True,
            "has_known_failure": bool(issues),
            "area_basis": (
                "SUPPLIED_REQUIREMENT"
                if physical_status is None
                else "SIZING_REFERENCE"
            ),
            "tension_area": {
                "required_mm2": ast_required_mm2,
                "provided_mm2": tension.area_provided_mm2,
                "maximum_mm2": maximum_area_mm2,
                "is_within_maximum": tension_maximum_ok,
                "meets_reference": tension_area_ok,
                "is_adequate": (tension_area_ok or physical_status == "PASS")
                and tension_maximum_ok,
            },
            "compression_area": {
                "required_mm2": asc_required_mm2,
                "provided_mm2": compression.area_provided_mm2,
                "maximum_mm2": maximum_area_mm2,
                "is_within_maximum": compression_maximum_ok,
                "meets_reference": compression_area_ok,
                "is_adequate": (compression_area_ok or physical_status == "PASS")
                and compression_maximum_ok,
            },
            "tension_spacing": tension_spacing,
            "compression_spacing": compression_spacing,
            "effective_depth": {
                "design_mm": d_design_mm,
                "supplied_centroid_mm": d_supplied_mm,
                "absolute_difference_mm": d_difference_mm,
                "tolerance_mm": selection.effective_depth_tolerance_mm,
                "is_adequate": d_ok,
            },
            "compression_depth": {
                "design_mm": d_dash_design_mm,
                "supplied_centroid_mm": d_dash_supplied_mm,
                "absolute_difference_mm": d_dash_difference_mm,
                "tolerance_mm": selection.effective_depth_tolerance_mm,
                "is_adequate": d_dash_ok,
                "required": asc_required_mm2 > 0,
            },
            "between_groups_clearance": {
                "clear_spacing_mm": group_clear_spacing_mm,
                "minimum_clear_spacing_mm": group_min_clear_spacing_mm,
                "is_adequate": group_clear_ok,
            },
            "start_anchorage": (
                _anchorage_payload(start_anchorage)
                if start_anchorage is not None
                else None
            ),
            "end_anchorage": (
                _anchorage_payload(end_anchorage) if end_anchorage is not None else None
            ),
        },
        issues=(*issues, *gaps),
        clause_refs=clause_refs,
        provenance=base_provenance,
        limitations=limitations,
    )
