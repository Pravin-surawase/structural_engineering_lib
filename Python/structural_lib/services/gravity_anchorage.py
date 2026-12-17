# SPDX-License-Identifier: MIT
"""Bind submitted gravity beam ends to the existing physical anchorage check."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import Any

from structural_lib.beam.detailing import (
    AnchorageBend,
    AnchorageCheckRequest,
    AnchorageDirection,
    AnchorageLocation,
    AnchoragePath,
    BarSurface,
    DevelopmentLengthRequest,
    SimpleSupportAnchorageEvidence,
    StressState,
    check_anchorage,
)
from structural_lib.beam.reinforcement import Face
from structural_lib.core.building_gravity import (
    GravityLoadCaseV1,
    GravityMemberV1,
    GravitySupportIdealizationV1,
    _canonical_hash,
)
from structural_lib.core.gravity_workflow import (
    GravityBeamDesignBasisV1,
    GravityMemberActionV1,
    GravityPhysicalAnchorageV1,
    GravitySupportFaceV1,
)
from structural_lib.services.beam_reinforcement import (
    BeamReinforcementEvaluationV1,
    SuppliedBeamReinforcementV1,
    _layer_centres_from_face_mm,
)
from structural_lib.services.gravity_loads import (
    GravityLedgerStageV1,
    GravityLoadLedgerV1,
)
from structural_lib.services.supplied_beam_check import _bar_depths

_PROFILE = "gravity-physical-anchorage/v1"


def _bound_support_pass(
    checks: dict[str, Any], evidence: GravityPhysicalAnchorageV1 | None, input_hash: str
) -> bool:
    """Do not let the simplified screen stand in for an explicitly selected path."""
    if evidence is None:
        return "anchorage_method" not in checks
    if (
        evidence.input_hash != input_hash
        or checks.get("anchorage_method") != _PROFILE
        or checks.get("anchorage_input_hash")
        != _canonical_hash(evidence.model_dump(mode="json"))
    ):
        return False
    for key, support in (("start", evidence.start), ("end", evidence.end)):
        end = checks.get(f"{key}_anchorage") or {}
        if (
            not support
            or end.get("support_id") != support.support_id
            or end.get("anchorage_input_hash") != checks["anchorage_input_hash"]
            or not end.get("result_id")
            or end.get("status") != "PASS"
            or not end.get("checks")
            or any(not row["passed"] for row in end["checks"])
            or {row["bar_id"] for row in end["checks"]}
            != {b.bar_id for b in evidence.bars}
        ):
            return False
    return True


def _hold(code: str) -> dict[str, Any]:
    return {"status": "HOLD", "reason": code, "is_adequate": None}


def _check_end(
    *,
    evidence: GravityPhysicalAnchorageV1,
    support: GravitySupportFaceV1 | None,
    support_id: str,
    centre: float,
    width: float,
    start: bool,
    requires_bend: bool,
    bar_depths: dict[str, float],
    cover_mm: float,
    development: DevelopmentLengthRequest,
    capacity_knm: float,
    ledger: GravityLoadLedgerV1,
    factors: dict[GravityLoadCaseV1, float],
) -> dict[str, Any]:
    if support is None:
        return _hold("MISSING_SUPPORT_FACE")
    direction = (
        AnchorageDirection.DECREASING_X if start else AnchorageDirection.INCREASING_X
    )
    sign = -1 if start else 1
    face = centre - sign * width / 2
    if (
        support.support_id != support_id
        or abs(support.centre_x_mm - centre) > 1e-9
        or abs(support.near_face_x_mm - face) > 1e-9
    ):
        return _hold("SUPPORT_GEOMETRY_MISMATCH")
    bend = support.bend
    bent = support.anchorage_type == "BEND_90"
    if requires_bend != bent or bent != (bend is not None):
        return _hold("BEND_EVIDENCE_MISMATCH")
    # Use this end's reactions, never the member's maximum-shear envelope.
    reactions = [
        r
        for r in ledger.entries
        if r.stage is GravityLedgerStageV1.BEAM_REACTION
        and r.source_id == evidence.beam_id
        and r.destination_id == support_id
    ]
    if {r.case_id for r in reactions} != set(factors):
        return _hold("MISSING_SUPPORT_REACTION")
    shear_kn = math.fsum(r.magnitude_kn * factors[r.case_id] for r in reactions)
    if shear_kn <= 0:
        return _hold("ZERO_SUPPORT_SHEAR")
    simple = SimpleSupportAnchorageEvidence(
        moment_resistance_nmm=capacity_knm * 1e6,
        support_shear_n=shear_kn * 1000,
        action_row_ids=(evidence.action_id, *(r.entry_id for r in reactions)),
    )
    diameter = development.bar_diameter_mm
    paths = []
    for bar in sorted(evidence.bars, key=lambda b: b.bar_id):
        tangent = bar.start_x_mm if start else bar.end_x_mm
        if (
            bar.start_x_mm > face
            or bar.end_x_mm < face
            or bar.start_x_mm >= bar.end_x_mm
        ):
            return _hold("PATH_DOES_NOT_SPAN_FACE")
        # The submitted extent ends at the tangent, not the outside of the bend.
        outer_reach = sign * (tangent - centre)
        if bend:
            radius = bend.internal_radius_mm + diameter / 2
            outer_reach += radius + diameter / 2
            if bar_depths[bar.bar_id] - radius - bend.vertical_extension_mm < cover_mm:
                return _hold("BEND_OUTSIDE_SECTION")
        if outer_reach > width / 2 - cover_mm + 1e-9:
            return _hold("PATH_OUTSIDE_SUPPORT")
        paths.append(
            AnchoragePath(
                bar_id=bar.bar_id,
                critical_section_id=f"{support_id}:near-face",
                location=AnchorageLocation.SIMPLE_SUPPORT,
                direction=direction,
                path_start_x_mm=bar.start_x_mm,
                path_end_x_mm=bar.end_x_mm,
                critical_section_x_mm=face,
                support_id=support_id,
                support_near_face_x_mm=face,
                support_centre_x_mm=centre,
                bends=(
                    (AnchorageBend(bend.bend_id, bend.angle_degrees),) if bend else ()
                ),
                bend_schedule_reference=bend.schedule_reference if bend else None,
                development=development,
                simple_support_evidence=simple,
            )
        )
    result = check_anchorage(
        AnchorageCheckRequest(
            profile_id=_PROFILE,
            member_id=evidence.beam_id,
            reinforcement_revision_id=evidence.reinforcement_revision,
            paths=tuple(paths),
        )
    )
    passed = result.outputs.get("passed")
    if not isinstance(passed, bool):
        return _hold("PHYSICAL_ANCHORAGE_NOT_EVALUATED")
    return {
        "status": "PASS" if passed else "FAIL",
        "is_adequate": passed,
        "support_id": support_id,
        "support_shear_kn": shear_kn,
        "action_row_ids": list(simple.action_row_ids),
        "result_id": result.result_id,
        "method_revision_id": result.provenance.method_revision_id,
        "code_data_revision_id": result.provenance.code_data_revision_id,
        "checks": result.outputs["checks"],
        "utilization": result.outputs["governing_utilization"],
    }


def _with_physical_anchorage(
    evaluation: BeamReinforcementEvaluationV1,
    *,
    evidence: GravityPhysicalAnchorageV1,
    basis: GravityBeamDesignBasisV1,
    member: GravityMemberV1,
    supplied: SuppliedBeamReinforcementV1,
    action: GravityMemberActionV1,
    ledger: GravityLoadLedgerV1,
    factors: dict[GravityLoadCaseV1, float],
    support_ids: tuple[str, ...],
    start_width: float | None,
    end_width: float | None,
    span_mm: float,
    cover_mm: float,
    depth_mm: float,
    fck_nmm2: float,
) -> BeamReinforcementEvaluationV1:
    """Compose a single selected method with area, spacing and physical flexure."""
    physical = evaluation.checks["physical_flexure"]
    assert isinstance(physical, dict)
    layers = supplied.tension
    centres = _layer_centres_from_face_mm(
        layers, cover_mm=cover_mm, stirrup_dia_mm=basis.stirrup_dia_mm
    )
    depths = {
        b.bar_id: b.y_from_top_mm
        for b in _bar_depths(layers, centres, Face.BOTTOM, depth_mm)
    }
    reason = None
    if (
        evidence.beam_id != member.id
        or evidence.action_id != action.action_id
        or evidence.input_hash != physical["input_hash"]
        or evidence.reinforcement_revision != supplied.source_reference
    ):
        reason = "STALE_SUPPORT_EVIDENCE"
    elif (
        member.support_idealization
        != GravitySupportIdealizationV1.BEAM_SIMPLY_SUPPORTED
        or evidence.tension_face != "BOTTOM"
        or action.state != "FACTORED"
        or physical["tension_face"] != "bottom"
        or physical["status"] != "PASS"
    ):
        reason = "UNSUPPORTED_SUPPORT_BASIS"
    elif not action.shear_kn:
        reason = "ZERO_SUPPORT_SHEAR"
    elif (
        len(evidence.bars) != len(depths)
        or {p.bar_id for p in evidence.bars} != depths.keys()
    ):
        reason = "INCOMPLETE_BAR_PATHS"
    elif any(
        r.stage is GravityLedgerStageV1.BEAM_POINT
        and r.destination_id == member.id
        and r.point_position_mm in (0.0, span_mm)
        for r in ledger.entries
    ):
        # A point load directly on the node bypasses the beam shear diagram.
        reason = "DIRECT_SUPPORT_POINT_LOAD"

    if reason or start_width is None or end_width is None or len(support_ids) != 2:
        ends = {
            key: _hold(reason or "SUPPORT_GEOMETRY_NOT_RESOLVED")
            for key in ("start", "end")
        }
    else:
        development = DevelopmentLengthRequest(
            _PROFILE,
            layers.diameter_mm,
            0.87 * basis.fy_nmm2,
            basis.fy_nmm2,
            fck_nmm2,
            BarSurface(supplied.bar_type),
            StressState.TENSION,
        )
        ends = {
            key: _check_end(
                evidence=evidence,
                support=support,
                support_id=support_id,
                centre=centre,
                width=width,
                start=key == "start",
                requires_bend=bent,
                bar_depths=depths,
                cover_mm=cover_mm,
                development=development,
                capacity_knm=physical["capacity_knm"],
                ledger=ledger,
                factors=factors,
            )
            for key, support, support_id, centre, width, bent in (
                (
                    "start",
                    evidence.start,
                    support_ids[0],
                    0.0,
                    start_width,
                    supplied.has_standard_bend_at_start,
                ),
                (
                    "end",
                    evidence.end,
                    support_ids[1],
                    span_mm,
                    end_width,
                    supplied.has_standard_bend_at_end,
                ),
            )
        }
    checks = dict(evaluation.checks)
    checks["anchorage_method"] = _PROFILE
    checks["anchorage_input_hash"] = _canonical_hash(evidence.model_dump(mode="json"))
    issues = list(evaluation.issues)
    failed = bool(checks["has_known_failure"])
    pending = evaluation.status == "HOLD"
    for key, verdict in ends.items():
        verdict["anchorage_input_hash"] = checks["anchorage_input_hash"]
        checks[f"{key}_anchorage"] = verdict
        if verdict["status"] == "PASS":
            continue
        incomplete = verdict["status"] == "HOLD"
        pending |= incomplete
        failed |= not incomplete
        code = verdict.get("reason", "ANCHORAGE_DEFICIT")
        issues.append(
            {
                "code": f"BEAM_{key.upper()}_{code}",
                "message": f"Physical anchorage at {key} support: {code}.",
            }
        )
    checks["has_known_failure"] = failed
    checks["detailing_status"] = "HOLD" if pending else "FAIL" if failed else "PASS"
    return replace(
        evaluation,
        status="HOLD" if pending else "FAIL" if failed else "PASS",
        checks=checks,
        issues=tuple(issues),
        provenance={
            **evaluation.provenance,
            "physical_anchorage": evidence.source_reference,
        },
    )
