# SPDX-License-Identifier: MIT
"""Verify generated reinforcement against the design basis and physical actions."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, replace
from typing import Any, Literal

from structural_lib.beam.reinforcement import Face
from structural_lib.codes.is456 import compliance
from structural_lib.codes.is456.beam import shear
from structural_lib.codes.is456.beam.detailing import BeamDetailingResult
from structural_lib.codes.is13920.beam_detailing import SeismicBeamDetailing
from structural_lib.core.data_types import ComplianceCaseResult, ComplianceReport
from structural_lib.core.errors import InputContractError, InputIssueV1
from structural_lib.core.result_contract import (
    CalculationStatus,
    EngineeringStatus,
    FreshnessStatus,
    IntakeStatus,
    OverallStatus,
    ReviewStatus,
    StructuralIssueV1,
)
from structural_lib.core.version import matches_current_build
from structural_lib.services.beam_reinforcement import (
    LongitudinalBarLayersV1,
    _evaluate_physical_flexure,
)
from structural_lib.services.evidence import (
    BEAM_RESULT_CONTRACT_VERSION,
    _sha256_json,
    build_beam_evidence_envelope,
    normalize_beam_design_inputs,
)


def _require_matching_design_inputs(
    params: dict[str, Any], inputs: dict[str, Any]
) -> None:
    """Keep serialized geometry and materials tied to the consumed design basis."""
    issues = []
    for name, source in (
        ("b", "b_mm"),
        ("D", "D_mm"),
        ("d", "d_mm"),
        ("fck", "fck_nmm2"),
        ("fy", "fy_nmm2"),
    ):
        expected = inputs.get(source)
        if (
            not isinstance(expected, (int, float))
            or isinstance(expected, bool)
            or not math.isfinite(expected)
            or not math.isclose(params[name], expected, rel_tol=1e-9, abs_tol=1e-6)
        ):
            issues.append(
                InputIssueV1(
                    code="DETAILING_DESIGN_BASIS_MISMATCH",
                    path=f"design_inputs.{source}",
                    message=f"Detailing {source} must match the original strength input.",
                    received=params[name],
                    suggestion="Use the original geometry/materials or rerun strength design for the revised member.",
                )
            )
    if issues:
        raise InputContractError(issues)


def _accepted_envelope(envelope: object) -> bool:
    """A successful calculation cannot override a stale basis or rejected review."""
    return (
        isinstance(envelope, dict)
        and envelope.get("intake_status") == IntakeStatus.VALID
        and envelope.get("calculation_status") == CalculationStatus.COMPLETED
        and envelope.get("freshness_status") == FreshnessStatus.CURRENT
        and envelope.get("engineering_status") == EngineeringStatus.PASS
        and envelope.get("overall_status") == OverallStatus.PASS
        and envelope.get("review_status")
        in (ReviewStatus.QUALIFIED_REVIEW_REQUIRED, ReviewStatus.REVIEWED_ACCEPTED)
    )


def _replay_accepted_beam(beam: dict[str, Any]) -> ComplianceCaseResult:
    """Recompute decision-bearing outputs, including both saved shear schemas."""
    inputs = beam["design_inputs"]
    envelope = beam.get("result_envelope") or {}
    identity = envelope.get("result_identity") or {}
    normalized = normalize_beam_design_inputs(inputs)

    def reject(path: str) -> None:
        raise InputContractError(
            (
                InputIssueV1(
                    code="DETAILING_DESIGN_BASIS_MISMATCH",
                    path=path,
                    message="Saved beam results disagree with the current calculation for the original inputs.",
                    suggestion="Recalculate the complete design before reuse.",
                ),
            )
        )

    if not _accepted_envelope(envelope):
        reject("result_envelope")
    if not isinstance(identity, dict):
        reject("result_envelope.result_identity")
    if not matches_current_build(
        identity.get("library_version"), identity.get("library_content_identity")
    ):
        reject("result_envelope.result_identity.library_content_identity")
    if "member_case_ids" in inputs:
        reject("design_inputs.member_case_ids")
    # Only fields emitted by the design owner may be projected for replay.
    if inputs.keys() - normalized.keys():
        reject("design_inputs")
    loads = beam.get("loads")
    if (
        not isinstance(loads, dict)
        or loads.keys() - {"case_id", "mu_knm", "vu_kn", "tu_knm"}
        or any(
            loads.get(key) != normalized[key] for key in ("case_id", "mu_knm", "vu_kn")
        )
        or loads.get("tu_knm", 0) != normalized["tu_knm"]
    ):
        reject("loads")
    if normalized["include_serviceability"] != any(
        inputs.get(name) is not None
        for name in ("deflection_params", "crack_width_params")
    ):
        reject("design_inputs.include_serviceability")
    if inputs.get("deflection_params") is not None and (
        inputs["deflection_params"].get("span_mm") != beam["geometry"].get("span_mm")
    ):
        reject("geometry.span_mm")
    # Only normalized, consumed values can enter the calculation.
    args = {
        k: v
        for k, v in normalized.items()
        if k not in ("workflow", "units", "include_serviceability")
    }
    replay = compliance.check_compliance_case(**args)
    if not replay.is_ok or beam.get("failed_checks"):
        reject("is_ok")
    evidence = build_beam_evidence_envelope(
        inputs=inputs,
        is_ok=replay.is_ok,
        governing_utilization=replay.governing_utilization,
        utilizations=replay.utilizations,
    )
    if (
        identity.get("contract_version") != BEAM_RESULT_CONTRACT_VERSION
        or identity.get("input_hash") != evidence["normalized_input_hash"]
        or identity.get("calculation_identity") != evidence["calculation_identity"]
    ):
        reject("result_envelope.result_identity")
    if "governing_check" in beam and beam["governing_check"] != max(
        replay.utilizations, key=replay.utilizations.__getitem__
    ):
        reject("governing_check")
    flex, sh = replay.flexure, replay.shear
    checks: dict[str, dict[str, Any]] = {
        "flexure": {
            "ast_required_mm2": flex.Ast_required,
            "asc_required_mm2": flex.Asc_required,
            "xu_mm": flex.xu,
            "xu_max_mm": flex.xu_max,
            "mu_lim_knm": flex.Mu_lim,
            "xu_d_ratio": flex.xu / normalized["d_mm"],
            "is_safe": flex.is_safe,
            "utilization": replay.utilizations.get("flexure", 0.0),
        },
        "shear": {
            "tau_v": sh.tau_v,
            "tau_c": sh.tau_c,
            "tau_c_max": sh.tau_c_max,
            "Vus": sh.Vus,
            "spacing": sh.spacing,
            "sv_required_mm": sh.spacing,
            "tau_v_nmm2": sh.tau_v,
            "tau_c_nmm2": sh.tau_c,
            "tau_c_max_nmm2": sh.tau_c_max,
            "vus_kn": sh.Vus,
            "is_safe": sh.is_safe,
            "utilization": replay.utilizations.get("shear", 0.0),
        },
    }
    if not {"ast_required_mm2", "asc_required_mm2"} <= beam["flexure"].keys():
        reject("flexure")
    if not {"spacing", "sv_required_mm"}.intersection(beam["shear"]):
        reject("shear")
    if "serviceability" in beam:
        if not isinstance(beam["serviceability"], dict):
            reject("serviceability")
        checks["serviceability"] = {}
        for name, result in (
            ("deflection", replay.deflection),
            ("crack_width", replay.crack_width),
        ):
            checks["serviceability"].update(
                {
                    name + "_ok": result.is_ok if result else None,
                    name + "_status": "ok" if result else "not_run",
                    name + "_utilization": replay.utilizations.get(name),
                }
            )
            if (
                result
                and not {name + "_ok", name + "_status", name + "_utilization"}
                <= beam["serviceability"].keys()
            ):
                reject("serviceability." + name)
    for group, fields in checks.items():
        for key, expected in fields.items():
            if key in beam[group] and beam[group][key] != expected:
                reject(group + "." + key)
    if (
        beam.get("governing_utilization", replay.governing_utilization)
        != replay.governing_utilization
    ):
        reject("governing_utilization")
    return replay


def _serialized_detailing_basis(
    beam: dict[str, Any], params: dict[str, Any]
) -> tuple[dict[str, Any], float] | None:
    """Admit a design-derived schedule, or identify a standalone steel-only input.

    A steel-only drafting request has no source design outcome. Once design
    evidence is present, missing basis or rejected checks cannot become defaults.
    """
    if not any(
        key in beam for key in ("design_inputs", "shear", "is_ok", "result_envelope")
    ):
        return None

    envelope = beam.get("result_envelope") or {}
    shear = beam.get("shear") or {}
    layout = beam.get("detailing") or {}
    if (
        beam.get("is_ok") is not True
        or not _accepted_envelope(envelope)
        or shear.get("is_safe") is not True
        or beam.get("flexure", {}).get("is_safe") is not True
        or not isinstance(layout, dict)
        or (layout.get("is_valid") is not None and layout["is_valid"] is not True)
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="beam.is_ok",
                    message="Generated detailing requires a current passing source design and any retained layout must be free of a recorded failure.",
                    suggestion="Rerun the design for the active inputs and resolve failed checks before generating a schedule.",
                ),
            )
        )

    inputs = beam.get("design_inputs")
    if not isinstance(inputs, dict) or not inputs:
        raise InputContractError(
            (
                InputIssueV1(
                    code="DETAILING_DESIGN_BASIS_MISSING",
                    path="design_inputs",
                    message="The original strength inputs are required for generated detailing.",
                    suggestion="Regenerate legacy design results with the current design API or CLI.",
                ),
            )
        )
    _require_matching_design_inputs(params, inputs)
    deflection = inputs.get("deflection_params") or {}
    bar_dependent_serviceability = inputs.get("crack_width_params") is not None or any(
        deflection.get(name) not in (None, 1.0)
        for name in ("mf_tension_steel", "mf_compression_steel", "mf_flanged")
    )
    if inputs.get("tu_knm", 0) != 0 or bar_dependent_serviceability:
        raise InputContractError(
            (
                InputIssueV1(
                    code="DETAILING_DESIGN_SCOPE_UNSUPPORTED",
                    path="design_inputs",
                    message="This serialized drafting route cannot bind torsion, supplied crack strains or reinforcement-dependent serviceability factors to newly generated bars.",
                    suggestion="Use the canonical beam facade within its documented detailing scope.",
                ),
            )
        )
    # The existing unmodified span/depth screen needs geometry, not bar-revision
    # evidence. Preserve that CLI journey only for the same checked span/depth.
    if deflection and any(
        not isinstance(value, (float, int))
        or not math.isclose(value, params[target], rel_tol=1e-9, abs_tol=1e-6)
        for value, target in (
            (deflection["span_mm"], "span"),
            (deflection.get("d_mm", inputs["d_mm"]), "d"),
        )
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="DETAILING_DESIGN_BASIS_MISMATCH",
                    path="design_inputs.deflection_params",
                    message="Detailing must use the span and depth evaluated by the span/depth screen.",
                    suggestion="Rerun the design with the intended geometry.",
                ),
            )
        )
    spacing = shear.get("spacing", shear.get("sv_required_mm"))
    issues = []
    for path, value in (
        ("design_inputs.asv_mm2", inputs.get("asv_mm2")),
        ("design_inputs.d_dash_mm", inputs.get("d_dash_mm")),
        ("shear.spacing", spacing),
    ):
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or value <= 0
        ):
            issues.append(
                InputIssueV1(
                    code="DETAILING_DESIGN_BASIS_MISSING",
                    path=path,
                    message="A positive finite strength-basis value is required.",
                    received=value,
                    suggestion="Regenerate the complete result with the current design API or CLI.",
                )
            )
    if issues:
        raise InputContractError(issues)
    assert isinstance(spacing, (int, float))
    replay = _replay_accepted_beam(beam)
    return inputs, replay.shear.spacing


def _generated_depth_issues(
    detailing: BeamDetailingResult,
    *,
    d_mm: float,
    d_dash_mm: float,
    compression_required_mm2: float,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> list[InputIssueV1]:
    """Collect missing or mismatched strength depths for the generated bars.

    The legacy arrangement records a layer count without row positions. Only
    single-layer strength-bearing faces have a recoverable centroid. Nominal
    opposite-face steel does not determine d_dash when no compression is used.
    This check does not change the supplied depths or redesign the member.
    """
    primary = "top_bars" if primary_tension_face == "TOP" else "bottom_bars"
    opposite = "bottom_bars" if primary_tension_face == "TOP" else "top_bars"
    faces = [(primary, "d_mm", d_mm)]
    if compression_required_mm2 > 0:
        faces.append((opposite, "d_dash_mm", d_dash_mm))

    issues: list[InputIssueV1] = []
    for face, depth_name, design_depth in faces:
        for index, (bars, stirrups) in enumerate(
            zip(getattr(detailing, face), detailing.stirrups, strict=True)
        ):
            path = f"detailing.{face}[{index}]"
            if bars.layers != 1:
                issues.append(
                    InputIssueV1(
                        code="DETAILING_EFFECTIVE_DEPTH_UNVERIFIED",
                        path=path,
                        message="Generated multiple-layer bars have no row positions to verify the strength depth.",
                        received=bars.layers,
                        suggestion="Use a compatible single-layer layout or the supplied-reinforcement route with explicit layer positions.",
                    )
                )
                continue
            centroid_cover = detailing.cover + stirrups.diameter + bars.diameter / 2
            physical_depth = (
                detailing.D - centroid_cover if depth_name == "d_mm" else centroid_cover
            )
            if not math.isclose(
                design_depth, physical_depth, rel_tol=1e-9, abs_tol=1e-6
            ):
                issues.append(
                    InputIssueV1(
                        code="DETAILING_EFFECTIVE_DEPTH_MISMATCH",
                        path=f"{path}.{depth_name}",
                        message=f"Strength {depth_name}={design_depth:g} mm does not match the generated bar centroid ({physical_depth:g} mm).",
                        received=design_depth,
                        constraint=f"{depth_name} must equal {physical_depth:g} mm for this generated layout",
                        suggestion="Reconcile the section depth, clear cover, link and longitudinal bar sizes, then rerun design and detailing.",
                    )
                )
    return issues


def _require_generated_detailing_shear(
    detailing: BeamDetailingResult,
    *,
    assumed_asv_mm2: float,
    maximum_spacing_mm: float,
    d_mm: float,
    flexural_ast_mm2: float,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> None:
    """Bind longitudinal bars and stirrups to the accepted shear-design basis.

    Table 19 concrete strength depends on the tension steel as well as b*d.
    Preserve the calculation owner's explicit percentage/area or its fallback
    to flexure-required steel. Depth is verified by the companion depth check.
    Generated bars must supply that basis in every zone; generated stirrups
    must supply the assumed leg area and respect the calculated spacing limit.
    This validator does not redesign the member or alter the schedule.
    """
    issues: list[InputIssueV1] = []
    assumed_ast_mm2 = (
        pt_percent * detailing.b * d_mm / 100
        if pt_percent is not None
        else ast_mm2_for_shear if ast_mm2_for_shear is not None else flexural_ast_mm2
    )
    face = "top_bars" if primary_tension_face == "TOP" else "bottom_bars"
    for index, bars in enumerate(getattr(detailing, face)):
        # area_provided is rounded for presentation; use the physical bars.
        actual_ast_mm2 = bars.count * math.pi * bars.diameter**2 / 4
        if actual_ast_mm2 + 1e-6 < assumed_ast_mm2:
            issues.append(
                InputIssueV1(
                    code="DETAILING_SHEAR_LONGITUDINAL_AREA_MISMATCH",
                    path=f"detailing.{face}[{index}].area_mm2",
                    message=(
                        f"Generated tension steel={actual_ast_mm2:g} mm² is below "
                        f"the concrete shear-strength basis Ast={assumed_ast_mm2:g} mm²."
                    ),
                    received=actual_ast_mm2,
                    constraint=f"area_mm2 must be at least {assumed_ast_mm2:g} mm²",
                    suggestion=(
                        "Rerun design using the generated longitudinal steel (or omit "
                        "the optional shear-steel basis to use flexure-required steel), "
                        "then select spacing at or below the revised shear limit."
                    ),
                )
            )
    issues.extend(
        _generated_stirrup_issues(detailing, assumed_asv_mm2, maximum_spacing_mm)
    )
    if issues:
        raise InputContractError(issues)


def _generated_stirrup_issues(
    detailing: BeamDetailingResult, assumed_asv_mm2: float, maximum_spacing_mm: float
) -> list[InputIssueV1]:
    issues: list[InputIssueV1] = []
    for index, stirrup in enumerate(detailing.stirrups):
        path = f"detailing.stirrups[{index}]"
        actual_asv_mm2 = stirrup.legs * math.pi * stirrup.diameter**2 / 4
        if actual_asv_mm2 + 1e-6 < assumed_asv_mm2:
            issues.append(
                InputIssueV1(
                    code="DETAILING_SHEAR_AREA_MISMATCH",
                    path=f"{path}.area_mm2",
                    message=(
                        f"Generated stirrup area={actual_asv_mm2:g} mm² is below "
                        f"the required Asv={assumed_asv_mm2:g} mm²."
                    ),
                    received=actual_asv_mm2,
                    constraint=f"area_mm2 must be at least {assumed_asv_mm2:g} mm²",
                    suggestion=(
                        "Rerun strength design with the generated stirrup area or select "
                        "stirrups that provide the assumed Asv."
                    ),
                )
            )
        if stirrup.spacing > maximum_spacing_mm + 1e-6:
            issues.append(
                InputIssueV1(
                    code="DETAILING_SHEAR_SPACING_EXCEEDED",
                    path=f"{path}.spacing_mm",
                    message=(
                        f"Generated stirrup spacing={stirrup.spacing:g} mm exceeds "
                        f"the shear-design limit={maximum_spacing_mm:g} mm."
                        if maximum_spacing_mm > 0
                        else "No supported pitch was established for the generated stirrups."
                    ),
                    received=stirrup.spacing,
                    constraint=(
                        f"spacing_mm must not exceed {maximum_spacing_mm:g} mm"
                        if maximum_spacing_mm > 0
                        else "A feasible spacing is required"
                    ),
                    suggestion=(
                        "Use spacing at or below the calculated shear limit, then rerun "
                        "design and detailing."
                        if maximum_spacing_mm > 0
                        else "Rerun strength design with adequate bars before selecting spacing."
                    ),
                )
            )
    return issues


@dataclass(frozen=True)
class _GeneratedDetailingCheck:
    detailing: BeamDetailingResult
    engineering_status: EngineeringStatus
    physical_flexure: tuple[dict[str, Any], ...] = ()
    issues: tuple[StructuralIssueV1, ...] = ()
    held: bool = False


def _layout_hash(detailing: BeamDetailingResult) -> str:
    # Project mark qualification may prefix the label with the story. A change
    # to any physical input (including individual stirrup stations) needs replay.
    values = asdict(detailing)
    if not detailing.case_checks:
        values.pop("case_checks")
        values.pop("beam_id")
        values.pop("story")
    for name in ("verified_layout_sha256", "remarks"):
        values.pop(name)
    return _sha256_json(values)


def _physical_flexure_evidence(
    detailing: BeamDetailingResult,
    *,
    moment_knm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
    opposite_moment_knm: float = 0.0,
) -> tuple[list[dict[str, Any]], list[StructuralIssueV1], bool]:
    """Keep physical bending evidence independent of the transverse verdict."""
    primary = Face[primary_tension_face]
    actions = [(primary, moment_knm)]
    if opposite_moment_knm > 0:
        actions.append(
            (Face.BOTTOM if primary is Face.TOP else Face.TOP, opposite_moment_knm)
        )
    input_hash = _sha256_json(
        {
            "layout": asdict(detailing),
            "actions": actions,
            "fck_nmm2": fck_nmm2,
            "fy_nmm2": fy_nmm2,
        }
    )
    evidence: list[dict[str, Any]] = []
    issues: list[StructuralIssueV1] = []
    held = False
    for zone, top, bottom, link in zip(
        ("start", "mid", "end"),
        detailing.top_bars,
        detailing.bottom_bars,
        detailing.stirrups,
        strict=True,
    ):
        path = f"detailing.{zone}"
        if top.layers != 1 or bottom.layers != 1:
            held = True
            issues.append(
                StructuralIssueV1(
                    code="DETAILING_EFFECTIVE_DEPTH_UNVERIFIED",
                    path=path,
                    message="Physical flexure needs explicit layer positions on both faces.",
                )
            )
            continue
        layers = {
            Face.TOP: LongitudinalBarLayersV1(top.diameter, (top.count,)),
            Face.BOTTOM: LongitudinalBarLayersV1(bottom.diameter, (bottom.count,)),
        }
        for face, moment in actions:
            opposite = Face.BOTTOM if face is Face.TOP else Face.TOP
            check, diagnostics = _evaluate_physical_flexure(
                tension=layers[face],
                compression=layers[opposite],
                profile_id="beam-generated-detailing/v1",
                input_hash=input_hash,
                face=face,
                moment_knm=moment,
                width_mm=detailing.b,
                depth_mm=detailing.D,
                fck_nmm2=fck_nmm2,
                fy_nmm2=fy_nmm2,
                cover_mm=detailing.cover,
                stirrup_dia_mm=link.diameter,
            )
            evidence.append({"zone": zone, **check})
            if check["status"] == "PASS":
                continue
            held |= check["status"] == "HOLD"
            issues.extend(
                StructuralIssueV1(
                    code=item["code"],
                    path=f"{path}.{face.value}_bars",
                    message=item["message"],
                )
                for item in diagnostics
            )
    return evidence, issues, held


def _verify_generated_detailing(
    detailing: BeamDetailingResult,
    *,
    strength_passed: bool,
    d_mm: float,
    d_dash_mm: float,
    compression_required_mm2: float,
    assumed_asv_mm2: float,
    maximum_spacing_mm: float,
    flexural_ast_mm2: float,
    moment_knm: float,
    shear_kn: float | None = None,
    fck_nmm2: float,
    fy_nmm2: float,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
    opposite_moment_knm: float = 0.0,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
) -> _GeneratedDetailingCheck:
    """Bind sizing, shear and actual cage resistance before accepting a design.

    The three drafting zones receive the same supplied action. They are not
    three independently analysed stations. An opposite torsion action reverses
    the faces of the very same cage.
    """
    depth_issues = (
        _generated_depth_issues(
            detailing,
            d_mm=d_mm,
            d_dash_mm=d_dash_mm,
            compression_required_mm2=compression_required_mm2,
            primary_tension_face=primary_tension_face,
        )
        if strength_passed
        else []
    )
    if isinstance(detailing, SeismicBeamDetailing):
        # A failed seismic prerequisite must not hide an independently
        # measurable strength failure (or turn it into a missing-input hold).
        check = detailing.seismic
        seismic_issues = [
            StructuralIssueV1(
                code=item.code, path=f"detailing.{item.path}", message=item.message
            )
            for item in check.issues
        ]
        failed_detail = any(not item.missing for item in check.issues)
        if shear_kn is None:
            seismic_issues.append(
                StructuralIssueV1(
                    code="SEISMIC_SHEAR_REQUIRED",
                    path="actions.vu_kn",
                    message="Recheck the submitted shear against the installed links.",
                )
            )
        else:
            for i, resistance in enumerate(check.link_resistance_kn):
                if resistance < abs(shear_kn):
                    failed_detail = True
                    seismic_issues.append(
                        StructuralIssueV1(
                            code="SEISMIC_LINK_SHEAR",
                            path=f"detailing.stirrups[{i}]",
                            message=f"Links alone provide {resistance:g} kN against {abs(shear_kn):g} kN (IS 13920 Cl. 6.3.4).",
                        )
                    )
        if seismic_issues:
            measured, diagnostics, _ = _physical_flexure_evidence(
                detailing,
                moment_knm=moment_knm,
                fck_nmm2=fck_nmm2,
                fy_nmm2=fy_nmm2,
                primary_tension_face=primary_tension_face,
                opposite_moment_knm=opposite_moment_knm,
            )
            links = _generated_stirrup_issues(
                detailing, assumed_asv_mm2, maximum_spacing_mm
            )
            seismic_issues.extend(
                StructuralIssueV1(code=x.code, path=x.path, message=x.message)
                for x in [*depth_issues, *links]
            )
            seismic_issues.extend(diagnostics)
            failure = (
                not strength_passed
                or failed_detail
                or bool(links)
                or any(row["status"] == "FAIL" for row in measured)
            )
            return _GeneratedDetailingCheck(
                replace(
                    detailing,
                    design_accepted=False,
                    is_valid=False,
                    remarks=" ".join(
                        [
                            detailing.remarks,
                            *(
                                issue.message
                                for issue in seismic_issues
                                if issue.message not in detailing.remarks
                            ),
                        ]
                    ),
                ),
                EngineeringStatus.FAIL if failure else EngineeringStatus.HOLD,
                tuple(measured),
                tuple(seismic_issues),
                held=not failure,
            )
    # Missing row positions make the basis unknowable. A measurable depth
    # discrepancy can be reported alongside an already failed spacing check.
    if depth_issues and (
        detailing.is_valid
        or any(
            issue.code == "DETAILING_EFFECTIVE_DEPTH_UNVERIFIED"
            for issue in depth_issues
        )
    ):
        raise InputContractError(depth_issues)
    if not strength_passed or not detailing.is_valid:
        # A failed strength calculation does not cancel an explicit layout
        # constraint. Report an inconsistent area together with the pitch
        # failure. A coherent but insufficient layout stays a strength FAIL.
        link_issues = _generated_stirrup_issues(
            detailing, assumed_asv_mm2, maximum_spacing_mm
        )
        if any(issue.code == "DETAILING_SHEAR_AREA_MISMATCH" for issue in link_issues):
            raise InputContractError(link_issues)
        # Preserve drafting validity separately. An extracted layout must
        # retain the design rejection even after losing its enclosing result.
        failures = (
            [
                StructuralIssueV1(
                    code="BEAM_DETAILING_CHECK_FAILED",
                    path="detailing",
                    message=detailing.remarks,
                )
            ]
            if not detailing.is_valid
            else []
        )
        failures.extend(
            StructuralIssueV1(code=item.code, path=item.path, message=item.message)
            for item in depth_issues
        )
        return _GeneratedDetailingCheck(
            replace(detailing, design_accepted=False),
            EngineeringStatus.FAIL,
            issues=tuple(failures),
        )
    _require_generated_detailing_shear(
        detailing,
        assumed_asv_mm2=assumed_asv_mm2,
        maximum_spacing_mm=maximum_spacing_mm,
        d_mm=d_mm,
        flexural_ast_mm2=flexural_ast_mm2,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
        primary_tension_face=primary_tension_face,
    )
    evidence, issues, held = _physical_flexure_evidence(
        detailing,
        moment_knm=moment_knm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        primary_tension_face=primary_tension_face,
        opposite_moment_knm=opposite_moment_knm,
    )
    failed = any(row["status"] == "FAIL" for row in evidence)
    if held or failed:
        reasons = dict.fromkeys(f"{issue.code} {issue.message}" for issue in issues)
        remarks = " ".join([detailing.remarks, *reasons]).strip()
        detailing = replace(
            detailing, is_valid=False, design_accepted=False, remarks=remarks
        )
    else:
        detailing = replace(detailing, design_accepted=True)
        detailing.verified_layout_sha256 = _layout_hash(detailing)
    return _GeneratedDetailingCheck(
        detailing,
        (
            EngineeringStatus.FAIL
            if failed
            else EngineeringStatus.HOLD if held else EngineeringStatus.PASS
        ),
        tuple(evidence),
        tuple(issues),
        held,
    )


def _check_case_layout(
    detailing: BeamDetailingResult,
    report: ComplianceReport,
    *,
    d_mm: float,
    d_dash_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    assumed_asv_mm2: float,
) -> BeamDetailingResult:
    """Verify one uniform gravity proposal for each concurrent M/V pair.

    BeamInput supplies unsigned, bottom-tension actions without station data.
    Apply every pair to all three zones. Credit only the continuous tension
    bars of the common proposal, using their actual area for Table 19.
    """
    records: list[dict[str, object]] = []
    failures: list[str] = []
    for row in report.cases:
        zones: list[dict[str, object]] = []
        pitches = []
        for zone, bars, link in zip(
            ("start", "mid", "end"),
            detailing.bottom_bars,
            detailing.stirrups,
            strict=True,
        ):
            area = link.legs * math.pi * link.diameter**2 / 4
            steel = bars.count * math.pi * bars.diameter**2 / 4
            result = shear.design_shear(
                vu_kn=row.Vu_kn,
                b=detailing.b,
                d=d_mm,
                fck=fck_nmm2,
                fy=fy_nmm2,
                asv=area,
                pt=100 * steel / (detailing.b * d_mm),
            )
            resistance = min(
                result.tau_c_max * detailing.b * d_mm / 1000,
                result.tau_c * detailing.b * d_mm / 1000
                + shear.shear_reinforcement_component_kn(
                    area, fy_nmm2, d_mm, 90, link.spacing
                ),
            )
            if (
                isinstance(detailing, SeismicBeamDetailing)
                and detailing.seismic.link_resistance_kn
            ):
                resistance = min(
                    resistance, detailing.seismic.link_resistance_kn[len(zones)]
                )
            pitches.append(result.spacing)
            zones.append(
                {
                    "zone": zone,
                    "spacing_mm": link.spacing,
                    "selected_limit_mm": result.spacing,
                    "capacity_kn": resistance,
                    "asv_mm2": area,
                    "ast_mm2": steel,
                    "shear_ok": result.is_safe
                    and link.spacing <= result.spacing
                    and (
                        resistance >= row.Vu_kn
                        or math.isclose(
                            resistance, row.Vu_kn, rel_tol=4 * math.ulp(1.0)
                        )
                    ),
                }
            )
        # The proposal has identical bar groups throughout. Preserve the existing
        # effective-depth, installed-area and actual-position flexure checks.
        shear_ok = all(zone["shear_ok"] for zone in zones)
        verified = _verify_generated_detailing(
            detailing,
            strength_passed=row.is_ok and shear_ok,
            d_mm=d_mm,
            d_dash_mm=d_dash_mm,
            compression_required_mm2=row.flexure.Asc_required,
            assumed_asv_mm2=assumed_asv_mm2,
            maximum_spacing_mm=min(pitches),
            flexural_ast_mm2=row.flexure.Ast_required,
            moment_knm=row.Mu_knm,
            shear_kn=row.Vu_kn,
            fck_nmm2=fck_nmm2,
            fy_nmm2=fy_nmm2,
        )
        ok = verified.engineering_status == EngineeringStatus.PASS
        physical = verified.physical_flexure
        extra_issues: list[StructuralIssueV1] = []
        if (
            not physical
            and not ok
            and detailing.is_valid
            and not (row.is_ok and shear_ok)
        ):
            # A rejected link arrangement still has a measurable bending capacity.
            measured, extra_issues, _ = _physical_flexure_evidence(
                detailing,
                moment_knm=row.Mu_knm,
                fck_nmm2=fck_nmm2,
                fy_nmm2=fy_nmm2,
            )
            physical = tuple(measured)
        reasons = [
            *row.failed_checks,
            *(["provided stirrup spacing"] if not shear_ok else []),
            *(issue.message for issue in verified.issues),
            *(issue.message for issue in extra_issues),
        ]
        records.append(
            {
                "case_id": row.case_id,
                "mu_knm": row.Mu_knm,
                "vu_kn": row.Vu_kn,
                "sizing_ok": row.is_ok,
                "zones": zones,
                "physical_flexure": physical,
                "status": verified.engineering_status.value,
                "reasons": reasons,
            }
        )
        if not ok:
            failures.append(
                f"{row.case_id}: {', '.join(reasons) or 'layout unverified'}"
            )
    accepted = bool(records) and report.is_ok and not failures
    checked = replace(
        detailing,
        is_valid=detailing.is_valid and accepted,
        design_accepted=accepted,
        case_checks=tuple(records),
        remarks=" ".join([detailing.remarks, *failures]).strip(),
    )
    if accepted:
        checked.verified_layout_sha256 = _layout_hash(checked)
    return checked
