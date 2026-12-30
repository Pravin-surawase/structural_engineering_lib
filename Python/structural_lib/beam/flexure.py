"""IS 456 WP01 flexural capacity and supplied-member check operations."""

from __future__ import annotations

import math
from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TypedDict

from structural_lib.codes.is456.common.reinforcement import (
    max_steel_area,
    min_steel_area,
)
from structural_lib.codes.is456.common.stress_blocks import beam_concrete_block
from structural_lib.codes.is456.common.supplied_flexure import (
    _admissible_resistance,
    _moment_passed,
)
from structural_lib.codes.is456.section_materials import (
    ULTIMATE_CONCRETE_STRAIN,
    flexural_strain_limit,
    section_concrete_stress,
    section_steel_stress,
)
from structural_lib.core.validation import validate_finite_real, validate_materials

from .reinforcement import BarPosition, Face, _bar_gap_mm, _inside_rectangle
from .semantics import (
    ApplicabilityState,
    Diagnostic,
    EngineeringState,
    ExecutionState,
    OperationResult,
    Provenance,
    completed_result,
    effective_inputs,
    not_applicable_result,
    partial_result,
    rejected_result,
)

FLEXURAL_CAPACITY_OPERATION = "is456.beam.flexural_capacity/v1"
FLEXURE_CHECK_OPERATION = "is456.beam.flexure.check/v1"
CODE_DATA_REVISION = "is456-wp01-v1"


class _BarResponse(TypedDict):
    bar_id: str
    face: Face
    layer: int
    depth_from_compression_face_mm: float
    area_mm2: float
    strain: float
    steel_stress_n_per_mm2: float
    displaced_concrete_stress_n_per_mm2: float
    net_force_n: float


class SectionKind(StrEnum):
    RECTANGULAR = "rectangular"
    T_BEAM = "t_beam"
    L_BEAM = "l_beam"


@dataclass(frozen=True)
class FlexuralCapacityRequest:
    """Physical bar positions and material basis for one tension face.

    Dimensions are in mm and strengths in N/mm². Flanged sections require the
    effective flange width and thickness. The profile covers flexure at zero
    axial force. Rectangular bars use web-local coordinates. Flange bars
    need a separate physical outline check by the supplying workflow.
    Cover, link clearance and detailing require separate checks.
    """

    profile_id: str
    section_kind: SectionKind
    web_width_mm: float
    depth_mm: float
    concrete_strength_n_per_mm2: float
    steel_yield_strength_n_per_mm2: float
    bars: tuple[BarPosition, ...]
    tension_face: Face
    flange_width_mm: float | None = None
    flange_thickness_mm: float | None = None
    axial_force_kn: float = 0.0
    code_data_revision_id: str = CODE_DATA_REVISION


@dataclass(frozen=True)
class FlexureCheckRequest:
    """Apply one or both signed factored moments in kN·m to the supplied section."""

    capacity: FlexuralCapacityRequest
    positive_design_moment_knm: float | None = None
    negative_design_moment_knm: float | None = None


@dataclass(frozen=True)
class _BarDepth:
    """A longitudinal bar resolved from a layer, with no horizontal position."""

    bar_id: str
    diameter_mm: float
    y_from_top_mm: float
    face: Face
    layer: int


@dataclass(frozen=True)
class _RectangularDepthSection:
    """Internal flexure basis for supplied layers at zero axial force."""

    profile_id: str
    web_width_mm: float
    depth_mm: float
    concrete_strength_n_per_mm2: float
    steel_yield_strength_n_per_mm2: float
    bars: tuple[_BarDepth, ...]
    tension_face: Face
    section_kind = SectionKind.RECTANGULAR
    flange_width_mm = None
    flange_thickness_mm = None
    axial_force_kn = 0.0
    code_data_revision_id = CODE_DATA_REVISION


_Section = FlexuralCapacityRequest | _RectangularDepthSection


def _provenance(revision: str, method: str) -> Provenance:
    return Provenance(
        revision,
        method,
        ("IS 456:2000 38.1, Fig 21-23 and Annex G; per-bar section profile",),
    )


def _diagnostic(
    operation: str,
    code: str,
    message: str,
    field: str,
    remediation: str,
    *,
    severity: str = "error",
) -> Diagnostic:
    return Diagnostic(
        code,
        severity,
        message,
        operation,
        field,
        "is456-flexure",
        remediation,
    )


def _inputs(request: _Section) -> dict[str, dict[str, object]]:
    return effective_inputs(
        profile_id=request.profile_id,
        section_kind=request.section_kind,
        web_width_mm=request.web_width_mm,
        depth_mm=request.depth_mm,
        concrete_strength_n_per_mm2=request.concrete_strength_n_per_mm2,
        steel_yield_strength_n_per_mm2=request.steel_yield_strength_n_per_mm2,
        bars=request.bars,
        tension_face=request.tension_face,
        flange_width_mm=request.flange_width_mm,
        flange_thickness_mm=request.flange_thickness_mm,
        axial_force_kn=request.axial_force_kn,
        code_data_revision_id=request.code_data_revision_id,
    )


def _numeric_issues(operation: str, values: dict[str, object]) -> list[Diagnostic]:
    issues: list[Diagnostic] = []
    for field, value in values.items():
        if not isinstance(value, (int, float)) or validate_finite_real(value, field):
            issues.append(
                _diagnostic(
                    operation,
                    "INPUT.RANGE",
                    "A finite real number is required.",
                    field,
                    "Supply a number in the declared unit.",
                )
            )
    return issues


def _capacity_input_issues(request: _Section, operation: str) -> list[Diagnostic]:
    values: dict[str, object] = {
        "web_width_mm": request.web_width_mm,
        "depth_mm": request.depth_mm,
        "concrete_strength_n_per_mm2": request.concrete_strength_n_per_mm2,
        "steel_yield_strength_n_per_mm2": request.steel_yield_strength_n_per_mm2,
        "axial_force_kn": request.axial_force_kn,
    }
    if request.flange_width_mm is not None:
        values["flange_width_mm"] = request.flange_width_mm
    if request.flange_thickness_mm is not None:
        values["flange_thickness_mm"] = request.flange_thickness_mm
    enum_fields = {
        "section_kind": (request.section_kind, SectionKind),
        "tension_face": (request.tension_face, Face),
    }
    bars: tuple[BarPosition | _BarDepth, ...] = request.bars or ()
    for index, bar in enumerate(bars):
        values[f"bars[{index}].diameter_mm"] = bar.diameter_mm
        if isinstance(request, FlexuralCapacityRequest):
            values[f"bars[{index}].x_from_left_mm"] = getattr(
                bar, "x_from_left_mm", None
            )
        values[f"bars[{index}].y_from_top_mm"] = bar.y_from_top_mm
        enum_fields[f"bars[{index}].face"] = (bar.face, Face)
    issues = _numeric_issues(operation, values)
    issues.extend(
        _diagnostic(
            operation,
            "INPUT.TYPE",
            f"An explicit {expected.__name__} value is required.",
            field,
            f"Use a member of {expected.__name__}.",
        )
        for field, (value, expected) in enum_fields.items()
        if not isinstance(value, expected)
    )
    return issues


def _bar_issue(request: _Section) -> Diagnostic | None:
    """Only count distinct bars. Depth-only layers have no lateral coordinates."""
    ids: set[str] = set()
    bars: tuple[BarPosition | _BarDepth, ...] = request.bars
    for index, bar in enumerate(bars):
        location = f"bars[{index}]"
        if (
            not isinstance(bar.bar_id, str)
            or not bar.bar_id.strip()
            or bar.bar_id in ids
        ):
            return _diagnostic(
                FLEXURAL_CAPACITY_OPERATION,
                "INPUT.CONFLICT",
                "Every physical bar needs a distinct nonblank identifier.",
                f"{location}.bar_id",
                "Supply each bar exactly once.",
            )
        ids.add(bar.bar_id)
        radius = bar.diameter_mm / 2
        if (
            bar.diameter_mm <= 0
            or not radius <= bar.y_from_top_mm <= request.depth_mm - radius
        ):
            return _diagnostic(
                FLEXURAL_CAPACITY_OPERATION,
                "INPUT.RANGE",
                "The full bar diameter must fit within the section depth.",
                location,
                "Check diameter and depth from the top in mm.",
            )
        if isinstance(request, FlexuralCapacityRequest):
            actual = request.bars[index]
            if (
                request.section_kind is SectionKind.RECTANGULAR
                and not _inside_rectangle(
                    actual, request.web_width_mm, request.depth_mm, 0.0
                )
            ):
                return _diagnostic(
                    FLEXURAL_CAPACITY_OPERATION,
                    "INPUT.RANGE",
                    "The bar extends outside the rectangular section.",
                    location,
                    "Use coordinates measured from the left and top edges.",
                )
            for other in request.bars[:index]:
                if _bar_gap_mm(actual, other) < -1e-9:
                    return _diagnostic(
                        FLEXURAL_CAPACITY_OPERATION,
                        "INPUT.CONFLICT",
                        f"The bar overlaps {other.bar_id} at the same section.",
                        location,
                        "Supply distinct, non-overlapping bar positions.",
                    )
    return None


def _bar_area(bar: BarPosition | _BarDepth) -> float:
    return math.pi * bar.diameter_mm**2 / 4.0


def _depth_from_compression_face(
    depth_mm: float,
    tension_face: Face,
    bars: tuple[BarPosition | _BarDepth, ...],
) -> float:
    area = sum(_bar_area(bar) for bar in bars)
    y_from_top = sum(_bar_area(bar) * bar.y_from_top_mm for bar in bars) / area
    return y_from_top if tension_face is Face.BOTTOM else depth_mm - y_from_top


def _concrete_block(
    request: _Section,
    x_mm: float,
    d_mm: float,
) -> tuple[float, float, bool]:
    """Return concrete compression force N, moment Nmm, flange-used state."""

    fck = request.concrete_strength_n_per_mm2
    bw = request.web_width_mm
    compression_at_top = request.tension_face is Face.BOTTOM
    flanged = request.section_kind is not SectionKind.RECTANGULAR and compression_at_top
    bf = (request.flange_width_mm or 0.0) if flanged else bw
    df = request.flange_thickness_mm or 0.0
    force, moment = beam_concrete_block(bw, bf, df, d_mm, x_mm, fck)
    return force, moment, flanged


def _bar_responses(
    request: _Section,
    x_mm: float,
) -> list[_BarResponse]:
    responses: list[_BarResponse] = []
    for bar in request.bars:
        depth = (
            bar.y_from_top_mm
            if request.tension_face is Face.BOTTOM
            else request.depth_mm - bar.y_from_top_mm
        )
        strain = ULTIMATE_CONCRETE_STRAIN * (1 - depth / x_mm)
        steel_stress = section_steel_stress(
            strain, request.steel_yield_strength_n_per_mm2
        )
        concrete_stress = section_concrete_stress(
            strain, request.concrete_strength_n_per_mm2
        )
        area = _bar_area(bar)
        responses.append(
            {
                "bar_id": bar.bar_id,
                "face": bar.face,
                "layer": bar.layer,
                "depth_from_compression_face_mm": depth,
                "area_mm2": area,
                "strain": strain,
                "steel_stress_n_per_mm2": steel_stress,
                "displaced_concrete_stress_n_per_mm2": concrete_stress,
                "net_force_n": area * (steel_stress - concrete_stress),
            }
        )
    return responses


def flexural_capacity(request: FlexuralCapacityRequest) -> OperationResult:
    """Return resistance, equilibrium and per-bar outputs for the selected face.

    The equilibrium moment is diagnostic. A failed tensile strain check
    leaves capacity_knm and its capacity depth unavailable.
    Invalid numeric inputs and physical face values return a rejected-input
    result with field-specific diagnostics and empty outputs.
    """
    return _flexural_capacity(request)


def _flexural_capacity(request: _Section) -> OperationResult:
    """Solve the same per-bar equilibrium for exact positions and layer depths."""
    provenance = _provenance(
        request.code_data_revision_id, "is456-flexural-capacity-wp01-v4"
    )
    invalid = _capacity_input_issues(request, FLEXURAL_CAPACITY_OPERATION)
    if invalid:
        return rejected_result(
            FLEXURAL_CAPACITY_OPERATION,
            effective_inputs(profile_id=request.profile_id),
            invalid,
            provenance=provenance,
        )
    inputs = _inputs(request)
    numeric = {
        "web_width_mm": request.web_width_mm,
        "depth_mm": request.depth_mm,
        "concrete_strength_n_per_mm2": request.concrete_strength_n_per_mm2,
        "steel_yield_strength_n_per_mm2": request.steel_yield_strength_n_per_mm2,
    }
    bad = next((field for field, value in numeric.items() if value <= 0), None)
    if bad or not request.bars:
        field = bad or "bars"
        return rejected_result(
            FLEXURAL_CAPACITY_OPERATION,
            inputs,
            (
                _diagnostic(
                    FLEXURAL_CAPACITY_OPERATION,
                    "INPUT.REQUIRED" if not request.bars else "INPUT.RANGE",
                    "Section, materials, and actual reinforcement must be finite and positive.",
                    field,
                    "Supply the complete supported capacity request.",
                ),
            ),
            provenance=provenance,
        )
    if abs(request.axial_force_kn) > 1e-12:
        return not_applicable_result(
            FLEXURAL_CAPACITY_OPERATION,
            inputs,
            _diagnostic(
                FLEXURAL_CAPACITY_OPERATION,
                "PROFILE.UNSUPPORTED",
                "The WP01 flexure profile excludes axial-force interaction.",
                "axial_force_kn",
                "Use a profile that implements axial-flexural interaction.",
                severity="information",
            ),
            provenance=provenance,
        )
    if request.section_kind is not SectionKind.RECTANGULAR:
        bf = request.flange_width_mm
        df = request.flange_thickness_mm
        if (
            bf is None
            or df is None
            or bf < request.web_width_mm
            or not 0 < df < request.depth_mm
        ):
            return rejected_result(
                FLEXURAL_CAPACITY_OPERATION,
                inputs,
                (
                    _diagnostic(
                        FLEXURAL_CAPACITY_OPERATION,
                        "INPUT.RANGE",
                        "A flanged section requires an eligible flange width and thickness.",
                        "flange_width_mm",
                        "Supply bf >= bw and 0 < Df < D.",
                    ),
                ),
                provenance=provenance,
            )
    fy = request.steel_yield_strength_n_per_mm2
    errors = validate_materials(request.concrete_strength_n_per_mm2, fy)
    if errors:
        error = errors[0]
        return not_applicable_result(
            FLEXURAL_CAPACITY_OPERATION,
            inputs,
            _diagnostic(
                FLEXURAL_CAPACITY_OPERATION,
                "PROFILE.UNSUPPORTED",
                error.message,
                (
                    "concrete_strength_n_per_mm2"
                    if error.field == "fck"
                    else "steel_yield_strength_n_per_mm2"
                ),
                error.recovery or "Use a supported material profile.",
                severity="information",
            ),
            provenance=provenance,
        )
    issue = _bar_issue(request)
    if issue:
        return rejected_result(
            FLEXURAL_CAPACITY_OPERATION, inputs, (issue,), provenance=provenance
        )
    tension = tuple(bar for bar in request.bars if bar.face is request.tension_face)
    compression_face = Face.TOP if request.tension_face is Face.BOTTOM else Face.BOTTOM
    compression = tuple(bar for bar in request.bars if bar.face is compression_face)
    if not tension:
        return rejected_result(
            FLEXURAL_CAPACITY_OPERATION,
            inputs,
            (
                _diagnostic(
                    FLEXURAL_CAPACITY_OPERATION,
                    "AXIS.UNRESOLVED",
                    "The requested tension face has no actual bars.",
                    "tension_face",
                    "Assign bars to the physical tension face.",
                ),
            ),
            provenance=provenance,
        )
    ast = sum(_bar_area(bar) for bar in tension)
    asc = sum(_bar_area(bar) for bar in compression)
    d_mm = _depth_from_compression_face(request.depth_mm, request.tension_face, tension)
    d_prime_mm = (
        _depth_from_compression_face(
            request.depth_mm, request.tension_face, compression
        )
        if compression
        else None
    )
    if (
        d_mm <= 0
        or d_mm >= request.depth_mm
        or (d_prime_mm is not None and d_prime_mm >= d_mm)
    ):
        return rejected_result(
            FLEXURAL_CAPACITY_OPERATION,
            inputs,
            (
                _diagnostic(
                    FLEXURAL_CAPACITY_OPERATION,
                    "AXIS.UNRESOLVED",
                    "Bar coordinates do not resolve valid tension and compression depths.",
                    "bars",
                    "Correct the physical face and y-coordinate assignments.",
                ),
            ),
            provenance=provenance,
        )

    def residual(x_mm: float) -> float:
        concrete_force, _, _ = _concrete_block(request, x_mm, d_mm)
        return concrete_force + math.fsum(
            float(row["net_force_n"]) for row in _bar_responses(request, x_mm)
        )

    low = 1e-9
    high = request.depth_mm
    if residual(high) < 0:
        return not_applicable_result(
            FLEXURAL_CAPACITY_OPERATION,
            inputs,
            _diagnostic(
                FLEXURAL_CAPACITY_OPERATION,
                "PROFILE.UNSUPPORTED",
                "Supplied tension force cannot equilibrate inside the supported section depth.",
                "bars",
                "Revise the arrangement or use a fuller strain-compatibility profile.",
                severity="information",
            ),
            provenance=provenance,
        )
    for _ in range(100):
        mid = (low + high) / 2.0
        if residual(mid) >= 0:
            high = mid
        else:
            low = mid
    equilibrium_x = (low + high) / 2.0
    flange_depth = request.flange_thickness_mm
    web_compression = (
        request.section_kind is not SectionKind.RECTANGULAR
        and request.tension_face is Face.BOTTOM
        and flange_depth is not None
        and high > flange_depth
    )
    if web_compression and flange_depth is not None:
        # At x = Df the force is continuous but the rounded moment jumps.
        # A root a few floating-point steps high must not credit the longer
        # web lever arm when the flange face itself balances the forces.
        if math.isclose(high, flange_depth, rel_tol=1e-12):
            edge_force, _, _ = _concrete_block(request, flange_depth, d_mm)
            if abs(residual(flange_depth)) <= 8 * math.ulp(edge_force):
                equilibrium_x = flange_depth
                web_compression = False
    if web_compression:
        provenance = _provenance(
            request.code_data_revision_id, "is456-flexural-capacity-flanged-web-v2"
        )
        # The upper endpoint preserves the full flange branch at the cutoff.
        equilibrium_x = high
        concrete_force, _, _ = _concrete_block(request, equilibrium_x, d_mm)
        if abs(residual(equilibrium_x)) > max(1e-6, 1e-12 * concrete_force):
            return not_applicable_result(
                FLEXURAL_CAPACITY_OPERATION,
                inputs,
                _diagnostic(
                    FLEXURAL_CAPACITY_OPERATION,
                    "FLEXURE.FLANGE_FORCE_GAP",
                    "The rounded Annex G branches cannot equilibrate the supplied steel at the flange stress-block cutoff.",
                    "flange_thickness_mm",
                    "Use a verified section model that integrates the concrete stress distribution.",
                    severity="information",
                ),
                provenance=provenance,
            )
    extreme_depth = max(
        (
            bar.y_from_top_mm
            if request.tension_face is Face.BOTTOM
            else request.depth_mm - bar.y_from_top_mm
        )
        for bar in request.bars
    )
    minimum_tension_strain, xu_max = flexural_strain_limit(extreme_depth, fy)
    used_x = equilibrium_x
    concrete_force, concrete_moment, uses_flange = _concrete_block(
        request, used_x, d_mm
    )
    responses = _bar_responses(request, used_x)
    steel_moment = math.fsum(
        float(row["net_force_n"])
        * (d_mm - float(row["depth_from_compression_face_mm"]))
        for row in responses
    )
    compression_force = math.fsum(
        max(0.0, float(row["net_force_n"])) for row in responses
    )
    equilibrium_moment = (concrete_moment + steel_moment) / 1_000_000.0
    tension_strain = max(-float(row["strain"]) for row in responses)
    capacity_knm = _admissible_resistance(
        equilibrium_moment, tension_strain, minimum_tension_strain
    )
    over_reinforced = capacity_knm is None
    max_area = max_steel_area(request.web_width_mm, request.depth_mm)
    min_area = min_steel_area(request.web_width_mm, d_mm, fy)
    diagnostics: list[Diagnostic] = []
    if over_reinforced:
        diagnostics.append(
            _diagnostic(
                FLEXURAL_CAPACITY_OPERATION,
                "FLEXURE.OVER_REINFORCED",
                f"{request.tension_face.value.title()} tension strain {tension_strain:.9g} "
                f"is below {minimum_tension_strain:.9g} (IS 456 Cl. 38.1(f)). "
                "The equilibrium moment is diagnostic only.",
                "bars",
                "Revise the supplied longitudinal reinforcement or section.",
            )
        )
    return completed_result(
        FLEXURAL_CAPACITY_OPERATION,
        inputs,
        {
            "tension_face": request.tension_face,
            "equilibrium_moment_knm": equilibrium_moment,
            "capacity_knm": capacity_knm,
            "equilibrium_neutral_axis_depth_mm": equilibrium_x,
            "limiting_neutral_axis_depth_mm": xu_max,
            "capacity_neutral_axis_depth_mm": (
                used_x if capacity_knm is not None else None
            ),
            "effective_depth_mm": d_mm,
            "compression_steel_depth_mm": d_prime_mm,
            "tension_steel_area_mm2": ast,
            "compression_steel_area_mm2": asc,
            "minimum_tension_steel_area_mm2": min_area,
            "maximum_tension_steel_area_mm2": max_area,
            "maximum_compression_steel_area_mm2": max_area,
            # Compatibility alias: this is a per-group limit, not a sum limit.
            "maximum_total_steel_area_mm2": max_area,
            "concrete_compression_force_n": concrete_force,
            "compression_steel_force_n": compression_force,
            "bar_responses": responses,
            "force_residual_n": residual(used_x),
            "maximum_tension_strain": tension_strain,
            "minimum_tension_strain": minimum_tension_strain,
            "extreme_tension_depth_mm": extreme_depth,
            "over_reinforced": over_reinforced,
            "uses_compression_flange": uses_flange,
        },
        engineering=EngineeringState.FAIL if over_reinforced else EngineeringState.PASS,
        diagnostics=diagnostics,
        provenance=provenance,
    )


@dataclass(frozen=True)
class _FlexureDecision:
    capacity_knm: float | None
    utilization: float | None
    minimum_steel_pass: bool
    maximum_steel_pass: bool
    moment_pass: bool | None
    diagnostics: tuple[Diagnostic, ...]

    @property
    def passed(self) -> bool:
        return (
            self.minimum_steel_pass
            and self.maximum_steel_pass
            and self.moment_pass is True
        )


def _flexure_decision(
    capacity: OperationResult,
    demand_knm: float,
) -> _FlexureDecision | None:
    """Preserve independent provision failures even without an admissible moment."""
    if (
        capacity.execution is not ExecutionState.COMPLETED
        or capacity.applicability is not ApplicabilityState.APPLICABLE
        or capacity.engineering is EngineeringState.NOT_EVALUATED
    ):
        return None
    output = capacity.outputs
    ast = float(output["tension_steel_area_mm2"])
    asc = float(output["compression_steel_area_mm2"])
    minimum_ok = ast + 1e-9 >= float(output["minimum_tension_steel_area_mm2"])
    # IS 456:2000 26.5.1.1(b) and 26.5.1.2 limit each group separately.
    maximum_ok = (
        ast <= float(output["maximum_tension_steel_area_mm2"]) + 1e-9
        and asc <= float(output["maximum_compression_steel_area_mm2"]) + 1e-9
    )
    resistance = (
        output["capacity_knm"]
        if capacity.engineering is EngineeringState.PASS
        else None
    )
    utilization = (
        abs(demand_knm) / resistance
        if resistance is not None and resistance > 0
        else None
    )
    moment_ok = _moment_passed(demand_knm, resistance)
    diagnostics = list(capacity.diagnostics)
    if not minimum_ok or not maximum_ok:
        diagnostics.append(
            _diagnostic(
                FLEXURE_CHECK_OPERATION,
                "FLEXURE.STEEL_LIMIT",
                "The physical section violates a longitudinal steel area limit.",
                "reinforcement",
                "Check minimum tension and maximum steel on each face.",
            )
        )
    if moment_ok is False:
        diagnostics.append(
            _diagnostic(
                FLEXURE_CHECK_OPERATION,
                "FLEXURE.MOMENT_EXCEEDED",
                "The factored moment exceeds the supplied section resistance.",
                "actions.mu_knm",
                "Revise the section or reinforcement.",
            )
        )
    return _FlexureDecision(
        resistance, utilization, minimum_ok, maximum_ok, moment_ok, tuple(diagnostics)
    )


def check_flexure(request: FlexureCheckRequest) -> OperationResult:
    """Evaluate supplied steel and resistance against one or both signed moments.

    The positive moment uses bottom tension and the negative moment uses top
    tension. Explicit zero is a supplied moment. Omit a direction with None.
    If only one supplied direction can be evaluated, retain that check and
    any failure. An incomplete result cannot establish a pass.
    """
    base = request.capacity
    provenance = _provenance(base.code_data_revision_id, "is456-flexure-check-wp01-v4")
    moments = {
        "positive_design_moment_knm": request.positive_design_moment_knm,
        "negative_design_moment_knm": request.negative_design_moment_knm,
    }
    invalid = _numeric_issues(
        FLEXURE_CHECK_OPERATION,
        {field: value for field, value in moments.items() if value is not None},
    )
    invalid.extend(_capacity_input_issues(base, FLEXURE_CHECK_OPERATION))
    if invalid:
        return rejected_result(
            FLEXURE_CHECK_OPERATION,
            effective_inputs(profile_id=base.profile_id),
            invalid,
            provenance=provenance,
        )
    operation_inputs = effective_inputs(
        capacity_request=base,
        **moments,
    )
    demands: list[tuple[str, Face, float]] = []
    if request.positive_design_moment_knm is not None:
        value = request.positive_design_moment_knm
        if value < 0:
            return rejected_result(
                FLEXURE_CHECK_OPERATION,
                operation_inputs,
                (
                    _diagnostic(
                        FLEXURE_CHECK_OPERATION,
                        "INPUT.RANGE",
                        "Positive design moment must be finite and nonnegative.",
                        "positive_design_moment_knm",
                        "Supply the positive-moment magnitude in kNm.",
                    ),
                ),
                provenance=provenance,
            )
        demands.append(("positive", Face.BOTTOM, value))
    if request.negative_design_moment_knm is not None:
        value = request.negative_design_moment_knm
        if value > 0:
            return rejected_result(
                FLEXURE_CHECK_OPERATION,
                operation_inputs,
                (
                    _diagnostic(
                        FLEXURE_CHECK_OPERATION,
                        "INPUT.RANGE",
                        "Negative design moment must be finite and nonpositive.",
                        "negative_design_moment_knm",
                        "Supply the signed negative moment in kNm.",
                    ),
                ),
                provenance=provenance,
            )
        demands.append(("negative", Face.TOP, abs(value)))
    if not demands:
        return rejected_result(
            FLEXURE_CHECK_OPERATION,
            operation_inputs,
            (
                _diagnostic(
                    FLEXURE_CHECK_OPERATION,
                    "INPUT.REQUIRED",
                    "At least one signed bending demand is required.",
                    "design_moment",
                    "Supply a positive and/or negative design moment.",
                ),
            ),
            provenance=provenance,
        )
    checks: list[dict[str, object]] = []
    utilizations: list[float] = []
    diagnostics: list[Diagnostic] = []
    any_rejected = False
    failed = False
    for sign, face, demand in demands:
        capacity = flexural_capacity(replace(base, tension_face=face))
        decision = _flexure_decision(capacity, demand)
        if decision is None:
            diagnostics.extend(capacity.diagnostics)
            any_rejected |= capacity.execution is ExecutionState.REJECTED_INPUT
            continue
        diagnostics.extend(decision.diagnostics)
        utilization = decision.utilization
        if utilization is not None:
            utilizations.append(utilization)
        passed = decision.passed
        failed |= not passed
        checks.append(
            {
                "sign": sign,
                "tension_face": face,
                "demand_knm": demand,
                "equilibrium_moment_knm": capacity.outputs["equilibrium_moment_knm"],
                "capacity_knm": decision.capacity_knm,
                "moment_pass": decision.moment_pass,
                "failure_codes": [item.code for item in decision.diagnostics],
                "utilization": utilization,
                "minimum_steel_pass": decision.minimum_steel_pass,
                "maximum_steel_pass": decision.maximum_steel_pass,
                "capacity_result_id": capacity.result_id,
                "engineering": "pass" if passed else "fail",
            }
        )
        if not passed:
            diagnostics.append(
                _diagnostic(
                    FLEXURE_CHECK_OPERATION,
                    "FLEXURE.FAIL",
                    f"The {sign} bending check does not satisfy every capacity and reinforcement criterion.",
                    f"{sign}_design_moment_knm",
                    "Revise the section or actual reinforcement.",
                )
            )
    if not checks:
        if any_rejected:
            return rejected_result(
                FLEXURE_CHECK_OPERATION,
                operation_inputs,
                diagnostics,
                provenance=provenance,
            )
        return not_applicable_result(
            FLEXURE_CHECK_OPERATION,
            operation_inputs,
            diagnostics[0],
            provenance=provenance,
        )
    outputs = {
        "checks": checks,
        "governing_utilization": (
            max(utilizations, default=None)
            if len(utilizations) == len(demands)
            else None
        ),
    }
    if len(checks) != len(demands):
        return partial_result(
            FLEXURE_CHECK_OPERATION,
            operation_inputs,
            outputs,
            diagnostics,
            provenance=provenance,
            known_failure=failed,
        )
    return completed_result(
        FLEXURE_CHECK_OPERATION,
        operation_inputs,
        outputs,
        engineering=EngineeringState.FAIL if failed else EngineeringState.PASS,
        diagnostics=diagnostics,
        provenance=provenance,
    )


__all__ = [
    "CODE_DATA_REVISION",
    "FLEXURAL_CAPACITY_OPERATION",
    "FLEXURE_CHECK_OPERATION",
    "FlexuralCapacityRequest",
    "FlexureCheckRequest",
    "SectionKind",
    "check_flexure",
    "flexural_capacity",
]
