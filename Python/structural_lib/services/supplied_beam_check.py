"""Canonical V2 supplied-reinforcement beam check."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, replace
from typing import Any, Literal

from structural_lib.beam.flexure import (
    _BarDepth,
    _flexural_capacity,
    _flexure_decision,
    _RectangularDepthSection,
)
from structural_lib.beam.reinforcement import Face
from structural_lib.codes.is456.beam.shear import (
    _exact_vertical_stirrup_limit_mm,
    shear_reinforcement_component_kn,
)
from structural_lib.core.data_types import FlexureResult, ShearResult
from structural_lib.core.result_contract import (
    CalculationStatus,
    EngineeringStatus,
    IntakeStatus,
    ResultIdentityV1,
    StructuralIssueV1,
    StructuralResultEnvelopeV2,
)
from structural_lib.core.version import get_runtime_version
from structural_lib.services.beam_api import check_beam_is456
from structural_lib.services.beam_reinforcement import (
    BeamReinforcementEvaluationV1,
    BeamReinforcementSelectionConstraintsV1,
    LongitudinalBarLayersV1,
    SuppliedBeamReinforcementV1,
    _arrangement_payload,
    _evaluate_reinforcement,
    _layer_centres_from_face_mm,
    _weighted_centroid_from_face_mm,
)
from structural_lib.services.contracts.beam_supplied_check import (
    BEAM_SUPPLIED_CHECK_SCHEMA_VERSION,
    BeamSuppliedCheckRequestV2,
)

__all__ = [
    "BEAM_SUPPLIED_CHECK_RESULT_SCHEMA_VERSION",
    "BeamSuppliedCheckResultV2",
    "BeamSuppliedShearEvaluationV2",
    "check_supplied_beam_v2",
]


BEAM_SUPPLIED_CHECK_RESULT_SCHEMA_VERSION = "beam-supplied-check-result/v2"
BeamSuppliedTerminalStatus = Literal["PASS", "FAIL", "HOLD", "ERROR"]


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


def _with_physical_flexure(
    longitudinal: BeamReinforcementEvaluationV1,
    *,
    supplied: SuppliedBeamReinforcementV1,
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
) -> BeamReinforcementEvaluationV1:
    """Combine the supplied layers with the moment magnitude for this action."""
    opposite = Face.BOTTOM if face is Face.TOP else Face.TOP
    tension_centres = _layer_centres_from_face_mm(
        supplied.tension, cover_mm=cover_mm, stirrup_dia_mm=stirrup_dia_mm
    )
    if compression_centres_mm is None:
        compression_centres_mm = _layer_centres_from_face_mm(
            supplied.compression_or_hanger,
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
            bars=_bar_depths(supplied.tension, tension_centres, face, depth_mm)
            + _bar_depths(
                supplied.compression_or_hanger,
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
        "capacity_knm": capacity.outputs.get("capacity_knm"),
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
        {"code": item.code, "path": "reinforcement", "message": item.message}
        for item in capacity.diagnostics
    ]
    if decision is not None:
        if not decision.minimum_steel_pass or not decision.maximum_steel_pass:
            issues.append(
                {
                    "code": "FLEXURE.STEEL_LIMIT",
                    "path": "reinforcement",
                    "message": "The physical section violates a longitudinal steel area limit.",
                }
            )
        if not decision.moment_pass:
            issues.append(
                {
                    "code": "FLEXURE.MOMENT_EXCEEDED",
                    "path": "actions.mu_knm",
                    "message": "The factored moment exceeds the supplied section resistance.",
                }
            )
    # An unevaluated compression depth is a gap, not a measured discrepancy.
    failed = (
        longitudinal.status == "FAIL"
        or evidence["status"] == "FAIL"
        or any(
            isinstance(check, dict)
            and check.get("is_adequate") is False
            and not (key == "compression_depth" and check.get("design_mm") is None)
            for key, check in longitudinal.checks.items()
        )
    )
    missing_demand = longitudinal.checks.get("flexural_demand_evaluated") is False
    partial = longitudinal.status == "HOLD" or decision is None
    return replace(
        longitudinal,
        status="HOLD" if partial else "FAIL" if failed else "PASS",
        checks={
            **longitudinal.checks,
            "detailing_status": "HOLD" if missing_demand else longitudinal.status,
            "physical_flexure": evidence,
            "has_known_failure": failed,
        },
        issues=(*longitudinal.issues, *issues),
    )


def _bound_flexure_status(
    physical: object, *, input_hash: str, face: str, moment_knm: float
) -> Literal["PASS", "FAIL", "HOLD"]:
    """Read a physical decision only for the action and section that produced it."""
    if (
        not isinstance(physical, dict)
        or physical.get("execution") != "completed"
        or physical.get("applicability") != "applicable"
        or not physical.get("capacity_result_id")
        or physical.get("input_hash") != input_hash
        or physical.get("tension_face") != face.lower()
        or physical.get("signed_moment_knm")
        != (-moment_knm if face == "TOP" else moment_knm)
    ):
        return "HOLD"
    if physical.get("status") == "FAIL":
        return "FAIL"
    return "PASS" if physical.get("status") == "PASS" else "HOLD"


def _input_hash(request: BeamSuppliedCheckRequestV2) -> str:
    payload = json.dumps(
        request.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class BeamSuppliedShearEvaluationV2:
    """Check the exact stirrup area and spacing against the calculated demand."""

    status: Literal["PASS", "FAIL"]
    required_vus_kn: float | None
    concrete_capacity_kn: float | None
    provided_stirrup_capacity_kn: float
    total_capacity_kn: float | None
    provided_asv_mm2: float
    provided_spacing_mm: float
    maximum_permitted_spacing_mm: float | None
    spacing_is_adequate: bool | None
    capacity_is_adequate: bool | None
    section_shear_is_adequate: bool
    utilization: float | None
    issues: tuple[dict[str, str], ...]

    def to_dict(self) -> dict[str, Any]:
        """Return the versioned JSON-safe shear-check payload."""

        return {
            "schema_version": "beam-supplied-shear-check/v2",
            "status": self.status,
            "required_Vus_kn": self.required_vus_kn,
            "concrete_capacity_kn": self.concrete_capacity_kn,
            "provided_stirrup_capacity_kn": self.provided_stirrup_capacity_kn,
            "total_capacity_kn": self.total_capacity_kn,
            "provided_asv_mm2": self.provided_asv_mm2,
            "provided_spacing_mm": self.provided_spacing_mm,
            "maximum_permitted_spacing_mm": self.maximum_permitted_spacing_mm,
            "spacing_is_adequate": self.spacing_is_adequate,
            "capacity_is_adequate": self.capacity_is_adequate,
            "section_shear_is_adequate": self.section_shear_is_adequate,
            "utilization": self.utilization,
            "issues": list(self.issues),
            "clause_refs": {
                "shear_strength": "IS 456:2000 Cl 40",
                "stirrup_design": "IS 456:2000 Cl 40.4",
                "maximum_spacing": "IS 456:2000 Cl 26.5.1.5",
                "minimum_shear_reinforcement": "IS 456:2000 Cl 26.5.1.6",
            },
        }


@dataclass(frozen=True)
class BeamSuppliedCheckResultV2:
    """One terminal, correlated result for the V2 supplied-beam check."""

    correlation_id: str
    status: BeamSuppliedTerminalStatus
    request: BeamSuppliedCheckRequestV2
    effective_depth_resolution: dict[str, Any]
    d_dash_used_mm: float
    longitudinal: BeamReinforcementEvaluationV1
    shear: BeamSuppliedShearEvaluationV2
    result_envelope: StructuralResultEnvelopeV2
    limitations: tuple[str, ...]
    schema_version: str = BEAM_SUPPLIED_CHECK_RESULT_SCHEMA_VERSION

    def to_dict(self) -> dict[str, Any]:
        """Return the stable Python/REST/WebSocket representation."""

        return {
            "schema_version": self.schema_version,
            "correlation_id": self.correlation_id,
            "status": self.status,
            "identity": self.request.identity.model_dump(mode="json"),
            "primary_tension_face": self.request.actions.primary_tension_face,
            "request": self.request.model_dump(mode="json"),
            "effective_depth_resolution": self.effective_depth_resolution,
            "d_dash_used_mm": self.d_dash_used_mm,
            "longitudinal": self.longitudinal.to_dict(),
            "shear": self.shear.to_dict(),
            "result_envelope": self.result_envelope.to_dict(),
            "limitations": list(self.limitations),
        }


def _evaluate_shear(
    request: BeamSuppliedCheckRequestV2,
    *,
    d_mm: float,
    shear_result: ShearResult,
) -> BeamSuppliedShearEvaluationV2:
    reinforcement = request.reinforcement
    asv_mm2 = reinforcement.asv_mm2
    spacing_mm = reinforcement.stirrup_spacing_mm
    fy_nmm2 = request.materials.fy_transverse_nmm2
    provided_capacity_kn = shear_reinforcement_component_kn(
        area_mm2=asv_mm2,
        fy_nmm2=fy_nmm2,
        d_mm=d_mm,
        angle_deg=90.0,
        spacing_mm=spacing_mm,
    )
    section_ok = shear_result.is_safe or any(
        error.code == "SHEAR_SPACING_NOT_CONSTRUCTIBLE" for error in shear_result.errors
    )
    if not section_ok:
        issues = tuple(
            {
                "code": (
                    "BEAM_SECTION_SHEAR_CAPACITY_EXCEEDED"
                    if error.code == "E_SHEAR_001"
                    else error.code
                ),
                "path": (
                    "reinforcement.tension"
                    if error.code == "E_SHEAR_006"
                    else "actions.vu_kn"
                ),
                "message": error.message,
            }
            for error in shear_result.errors
        )
        return BeamSuppliedShearEvaluationV2(
            status="FAIL",
            required_vus_kn=None,
            concrete_capacity_kn=None,
            provided_stirrup_capacity_kn=provided_capacity_kn,
            total_capacity_kn=None,
            provided_asv_mm2=asv_mm2,
            provided_spacing_mm=spacing_mm,
            maximum_permitted_spacing_mm=None,
            spacing_is_adequate=None,
            capacity_is_adequate=None,
            section_shear_is_adequate=False,
            utilization=None,
            issues=issues,
        )
    width_mm = request.section.b_mm
    stress_to_force = width_mm * d_mm / 1000.0
    concrete_capacity_kn = shear_result.tau_c * stress_to_force
    total_capacity_kn = min(
        concrete_capacity_kn + provided_capacity_kn,
        shear_result.tau_c_max * stress_to_force,
    )
    required_spacing_mm = _exact_vertical_stirrup_limit_mm(
        width_mm, d_mm, asv_mm2, fy_nmm2, shear_result.Vus
    )
    spacing_ok = spacing_mm <= required_spacing_mm + 1e-9
    capacity_ok = shear_result.Vus <= provided_capacity_kn + 1e-9
    link_issues: list[dict[str, str]] = []
    if not spacing_ok:
        link_issues.append(
            {
                "code": "BEAM_STIRRUP_SPACING_INADEQUATE",
                "path": "reinforcement.stirrup_spacing_mm",
                "message": "The supplied stirrup spacing exceeds the calculated maximum.",
            }
        )
    if not capacity_ok:
        link_issues.append(
            {
                "code": "BEAM_STIRRUP_CAPACITY_INADEQUATE",
                "path": "reinforcement",
                "message": "The supplied stirrup area and spacing do not provide the required Vus.",
            }
        )
    return BeamSuppliedShearEvaluationV2(
        status="PASS" if spacing_ok and capacity_ok else "FAIL",
        required_vus_kn=shear_result.Vus,
        concrete_capacity_kn=concrete_capacity_kn,
        provided_stirrup_capacity_kn=provided_capacity_kn,
        total_capacity_kn=total_capacity_kn,
        provided_asv_mm2=asv_mm2,
        provided_spacing_mm=spacing_mm,
        maximum_permitted_spacing_mm=required_spacing_mm,
        spacing_is_adequate=spacing_ok,
        capacity_is_adequate=capacity_ok,
        section_shear_is_adequate=True,
        utilization=request.actions.vu_kn / total_capacity_kn,
        issues=tuple(link_issues),
    )


def _evaluate_longitudinal(
    *,
    profile_id: str,
    input_hash: str,
    face: Face,
    moment_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_design_mm: float,
    d_dash_design_mm: float | None,
    cover_mm: float,
    stirrup_dia_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    support_width_start_mm: float | None,
    support_width_end_mm: float | None,
    support_width_source_reference: str | None,
    selection: BeamReinforcementSelectionConstraintsV1,
    flexure: FlexureResult,
    supplied: SuppliedBeamReinforcementV1 | None,
    compression_centres_mm: tuple[float, ...] | None = None,
    use_width_screen: bool = True,
) -> BeamReinforcementEvaluationV1:
    """Use the same physical layers for design-demand and resistance checks."""
    if not flexure.is_safe and flexure.Ast_required <= 0:
        # The design result has no valid steel demand for the bar evaluator.
        evaluation = BeamReinforcementEvaluationV1(
            status="FAIL",
            ast_required_mm2=flexure.Ast_required,
            asc_required_mm2=flexure.Asc_required,
            recommended_tension=None,
            supplied_tension=(
                _arrangement_payload(supplied.tension) if supplied else None
            ),
            supplied_compression_or_hanger=(
                _arrangement_payload(supplied.compression_or_hanger)
                if supplied
                else None
            ),
            checks={
                "supply_complete": supplied is not None,
                "flexural_demand_evaluated": False,
            },
            issues=tuple(
                {
                    "code": error.code,
                    "path": (
                        "reinforcement.compression_or_hanger"
                        if error.field == "d_dash"
                        else "actions.mu_knm"
                    ),
                    "message": error.message,
                }
                for error in flexure.errors
            ),
            clause_refs=flexure.clause_refs,
            provenance={
                "selection_constraints": selection.source_reference,
                "supplied_reinforcement": (
                    supplied.source_reference if supplied else None
                ),
                "support_width": support_width_source_reference,
            },
            limitations=(
                "No bar adequacy or anchorage result without a valid flexural demand.",
            ),
        )
    else:
        evaluation = _evaluate_reinforcement(
            use_width_screen=use_width_screen,
            ast_required_mm2=flexure.Ast_required,
            asc_required_mm2=flexure.Asc_required,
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
    if supplied is None:
        return evaluation
    return _with_physical_flexure(
        evaluation,
        supplied=supplied,
        profile_id=profile_id,
        input_hash=input_hash,
        face=face,
        moment_knm=moment_knm,
        width_mm=b_mm,
        depth_mm=D_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        compression_centres_mm=compression_centres_mm,
    )


def _longitudinal_issues(
    request: BeamSuppliedCheckRequestV2, result: BeamReinforcementEvaluationV1
) -> tuple[dict[str, str], ...]:
    """Keep support gaps visible even when design demand could not be computed."""
    if request.actions.primary_tension_face == "TOP":
        return (
            {
                "code": "BEAM_TOP_TENSION_ANCHORAGE_NOT_EVALUATED",
                "path": "actions.primary_tension_face",
                "message": "Top-tension bars require a signed support and anchorage check.",
            },
            *(
                issue
                for issue in result.issues
                if issue["code"] != "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED"
            ),
        )
    if (
        request.support is None
        and result.checks.get("flexural_demand_evaluated") is False
    ):
        return (
            *result.issues,
            {
                "code": "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED",
                "path": "support",
                "message": "Both support widths and their source reference are required for anchorage evaluation.",
            },
        )
    return result.issues


def check_supplied_beam_v2(
    request: BeamSuppliedCheckRequestV2,
) -> BeamSuppliedCheckResultV2:
    """Check exact supplied bars and stirrups for one factored beam case.

    The declared depth controls design demand. Physical resistance and the
    limiting neutral axis use every supplied layer at its actual depth.
    A software ``PASS`` remains subject to qualified review.
    """

    if not isinstance(request, BeamSuppliedCheckRequestV2):
        raise TypeError("request must be BeamSuppliedCheckRequestV2")
    depth_resolution = request.section.resolve_effective_depth()
    reinforcement = request.reinforcement
    supplied = reinforcement.to_service()
    compression_centres_mm = _layer_centres_from_face_mm(
        supplied.compression_or_hanger,
        cover_mm=reinforcement.clear_cover_mm,
        stirrup_dia_mm=reinforcement.stirrup_diameter_mm,
    )
    compression_centroid_mm = _weighted_centroid_from_face_mm(
        supplied.compression_or_hanger, compression_centres_mm
    )
    report = check_beam_is456(
        units="IS456",
        cases=[
            {
                "case_id": request.identity.case_id,
                "mu_knm": request.actions.mu_knm,
                "vu_kn": request.actions.vu_kn,
                "ast_mm2_for_shear": supplied.tension.area_provided_mm2,
                "fy_transverse_nmm2": request.materials.fy_transverse_nmm2,
            }
        ],
        b_mm=request.section.b_mm,
        D_mm=request.section.D_mm,
        d_mm=depth_resolution.d_mm,
        fck_nmm2=request.materials.fck_nmm2,
        fy_nmm2=request.materials.fy_nmm2,
        d_dash_mm=compression_centroid_mm,
        asv_mm2=reinforcement.asv_mm2,
    )
    if len(report.cases) != 1:
        raise RuntimeError("supplied beam check did not return exactly one case")
    calculation = report.cases[0]
    input_hash = _input_hash(request)
    face = Face(request.actions.primary_tension_face.lower())
    support = request.support if face is Face.BOTTOM else None
    longitudinal = _evaluate_longitudinal(
        profile_id=request.schema_version,
        input_hash=input_hash,
        face=face,
        moment_knm=request.actions.mu_knm,
        vu_kn=request.actions.vu_kn,
        b_mm=request.section.b_mm,
        D_mm=request.section.D_mm,
        d_design_mm=depth_resolution.d_mm,
        d_dash_design_mm=compression_centroid_mm,
        fck_nmm2=request.materials.fck_nmm2,
        fy_nmm2=request.materials.fy_nmm2,
        cover_mm=reinforcement.clear_cover_mm,
        stirrup_dia_mm=reinforcement.stirrup_diameter_mm,
        support_width_start_mm=support.start_width_mm if support else None,
        support_width_end_mm=support.end_width_mm if support else None,
        support_width_source_reference=support.source_reference if support else None,
        selection=request.selection.to_service(),
        flexure=calculation.flexure,
        supplied=supplied,
        compression_centres_mm=compression_centres_mm,
    )
    if support is None:
        longitudinal = replace(
            longitudinal,
            status="HOLD",
            issues=_longitudinal_issues(request, longitudinal),
        )
    shear = _evaluate_shear(
        request, d_mm=depth_resolution.d_mm, shear_result=calculation.shear
    )

    status: BeamSuppliedTerminalStatus
    failed = longitudinal.checks["has_known_failure"] or shear.status == "FAIL"
    status = "HOLD" if longitudinal.status == "HOLD" else "FAIL" if failed else "PASS"
    engineering_status = EngineeringStatus.FAIL if failed else EngineeringStatus(status)
    issues = tuple(
        StructuralIssueV1(
            code=issue["code"],
            path=issue.get("path", "reinforcement"),
            message=issue["message"],
        )
        for issue in (*longitudinal.issues, *shear.issues)
    )
    envelope = StructuralResultEnvelopeV2(
        intake_status=(
            IntakeStatus.PARTIAL if status == "HOLD" else IntakeStatus.VALID
        ),
        calculation_status=CalculationStatus.COMPLETED,
        engineering_status=engineering_status,
        issues=issues,
        result_identity=ResultIdentityV1(
            contract_version=BEAM_SUPPLIED_CHECK_SCHEMA_VERSION,
            library_version=get_runtime_version(),
            input_hash=input_hash,
            calculation_identity="is456-supplied-rectangular-beam-check/v2-physical-flexure-1",
        ),
    )
    return BeamSuppliedCheckResultV2(
        correlation_id=request.correlation_id,
        status=status,
        request=request,
        effective_depth_resolution=depth_resolution.to_dict(),
        d_dash_used_mm=compression_centroid_mm,
        longitudinal=longitudinal,
        shear=shear,
        result_envelope=envelope,
        limitations=(
            "One ordinary solid rectangular beam and one factored action case only.",
            "Torsion, serviceability, seismic capacity design, curtailment, laps, and construction sequencing are outside this check.",
            "A software PASS is not professional approval; qualified review remains required.",
        ),
    )
