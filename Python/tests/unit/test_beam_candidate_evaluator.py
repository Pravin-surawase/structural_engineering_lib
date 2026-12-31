# SPDX-License-Identifier: MIT
"""B1B signed, layer-aware candidate feasibility acceptance."""

from __future__ import annotations

import math
from dataclasses import replace

import pytest
from pydantic import TypeAdapter, ValidationError

from structural_lib import beam
from structural_lib.core.analysis_contracts import BeamActionRowV1
from structural_lib.services.beam_audit import canonical_beam_action_row_sha256_v1
from structural_lib.services.beam_candidate_evaluator import (
    BeamCandidateCheckEvidenceV2,
    BeamCandidateDefinitionDraftV2,
    beam_candidate_check_profile_id,
    build_beam_candidate_definition_v2,
    check_beam_candidate_composition_v2,
    evaluate_beam_candidate_v2,
)
from structural_lib.services.beam_project_contracts import (
    BeamLongitudinalLayerV1,
    BeamMemberReinforcementScheduleDraftV1,
    ProjectBeamCandidateCatalogueDraftV1,
    build_beam_member_reinforcement_schedule_v1,
    build_project_beam_candidate_catalogue_v1,
    build_project_beam_criteria_v1,
)
from structural_lib.services.contracts.beam import MemberIdentityV1
from structural_lib.services.contracts.beam_supplied_check import BeamSupportBasisV2
from tests.unit.test_beam_project_contracts import (
    _catalogue,
    _criteria_draft,
    _schedule_draft,
)


def _owners(
    *,
    reviewed: bool,
    allow_incomplete_shortlist: bool = False,
    crack_width_mandatory: bool = False,
    flexure_control: bool = False,
    mid_pitch_mm: float = 150.0,
):
    criteria_draft = _criteria_draft()
    criteria_draft = criteria_draft.model_copy(
        update={
            "stop_policy": criteria_draft.stop_policy.model_copy(
                update={"allow_incomplete_shortlist": allow_incomplete_shortlist}
            )
        }
    )
    if reviewed:
        criteria_draft = criteria_draft.model_copy(
            update={
                "criteria_status": "PROJECT_REVIEWED",
                "reviewed_by": "fixture:qualified-reviewer",
            }
        )
    if crack_width_mandatory:
        criteria_draft = criteria_draft.model_copy(
            update={
                "scope_dispositions": (
                    *criteria_draft.scope_dispositions,
                    ("crack_width", "MANDATORY"),
                )
            }
        )
    if flexure_control:
        # The zero-torsion control isolates the flexure verdict from the
        # torsion producer, which also checks the physical section.
        criteria_draft = criteria_draft.model_copy(
            update={
                "torsion_disposition": "NOT_APPLICABLE_WITH_BASIS",
                "excluded_effects": ("Zero torsion in the matched synthetic row.",),
                "mandatory_checks": tuple(
                    name
                    for name in criteria_draft.mandatory_checks
                    if name != "TORSION"
                ),
            }
        )
    criteria = build_project_beam_criteria_v1(criteria_draft)
    catalogue = _catalogue(criteria)
    if reviewed:
        catalogue_draft = ProjectBeamCandidateCatalogueDraftV1.model_validate(
            {
                **catalogue.model_dump(
                    mode="python", exclude={"schema_version", "catalogue_sha256"}
                ),
                "catalogue_status": "PROJECT_REVIEWED",
                "reviewed_by": "fixture:qualified-reviewer",
            }
        )
        if flexure_control:
            stock = catalogue_draft.longitudinal_stock
            catalogue_draft = catalogue_draft.model_copy(
                update={
                    "longitudinal_stock": (
                        *stock,
                        stock[-1].model_copy(update={"diameter_mm": 25.0}),
                    )
                }
            )
        catalogue = build_project_beam_candidate_catalogue_v1(
            catalogue_draft, criteria=criteria
        )
    schedule_draft = _schedule_draft(criteria, catalogue)
    schedule_draft = schedule_draft.model_copy(
        update={
            "transverse_zones": tuple(
                (
                    z.model_copy(update={"spacing_mm": mid_pitch_mm})
                    if z.zone_id == "MID"
                    else z
                )
                for z in schedule_draft.transverse_zones
            )
        }
    )
    if reviewed:
        schedule_draft = schedule_draft.model_copy(
            update={"schedule_status": "COMPLETE"}
        )
    schedule = build_beam_member_reinforcement_schedule_v1(
        schedule_draft, criteria=criteria, catalogue=catalogue
    )
    return criteria, catalogue, schedule


def _action_row(*, m3_knm: float = 100.0) -> BeamActionRowV1:
    row = BeamActionRowV1(
        row_id=f"row:{m3_knm:+g}",
        model_identity_sha256="1" * 64,
        baseline_sha256="2" * 64,
        catalogue_sha256="3" * 64,
        member_id="B1",
        source_frame_name="B1",
        station_id="B1@500",
        selection_id="selection:uls-1",
        selection_kind="COMBINATION",
        selection_name="ULS-1",
        output_case_name="ULS-1",
        object_name="B1",
        object_station_mm=500.0,
        element_name="B1-1",
        element_station_mm=500.0,
        step_type="Max",
        step_number=0.0,
        source_row_index=0,
        p_kn=0.0,
        v2_kn=20.0,
        v3_kn=0.0,
        t_knm=0.0,
        m2_knm=0.0,
        m3_knm=m3_knm,
        local_axis_basis="fixture retained ETABS local axes",
        row_sha256="0" * 64,
    )
    return row.model_copy(
        update={"row_sha256": canonical_beam_action_row_sha256_v1(row)}
    )


def _supplemental(*, service_status: str = "PASS"):
    return (
        BeamCandidateCheckEvidenceV2(
            check="TORSION",
            status="PASS",
            scenario_ids=("ULS-1",),
            source_references=("fixture:torsion-check",),
            basis="Fixture result from the maintained torsion owner.",
        ),
        BeamCandidateCheckEvidenceV2(
            check="SERVICEABILITY",
            status=service_status,
            scenario_ids=("SLS-1",),
            source_references=("fixture:serviceability-check",),
            basis="Fixture result from the maintained serviceability owner.",
        ),
        BeamCandidateCheckEvidenceV2(
            check="LAP",
            status="PASS",
            source_references=("fixture:lap-review",),
            basis="No lap occurs in the full-span fixture schedule.",
        ),
    )


def _candidate(
    *,
    reviewed: bool = True,
    m3_knm: float = 100.0,
    allow_incomplete_shortlist: bool = False,
    crack_width_mandatory: bool = False,
    flexure_control: bool = False,
    mid_pitch_mm: float = 150.0,
):
    criteria, catalogue, schedule = _owners(
        reviewed=reviewed,
        allow_incomplete_shortlist=allow_incomplete_shortlist,
        crack_width_mandatory=crack_width_mandatory,
        flexure_control=flexure_control,
        mid_pitch_mm=mid_pitch_mm,
    )
    row = _action_row(m3_knm=m3_knm)
    draft = BeamCandidateDefinitionDraftV2(
        candidate_id=f"candidate:{m3_knm:+g}",
        member_identity=MemberIdentityV1(
            member_id="B1", story="L1", case_id="selection:uls-1"
        ),
        action_row=row,
        strength_scenario_id="ULS-1",
        primary_tension_face="BOTTOM" if m3_knm >= 0 else "TOP",
        existing_property_id=schedule.existing_property_id,
        existing_property_sha256=(
            catalogue.existing_beam_properties[0].property_sha256
        ),
        criteria_sha256=criteria.criteria_sha256,
        catalogue_sha256=catalogue.catalogue_sha256,
        schedule=schedule,
        clear_cover_mm=40.0,
        nominal_max_aggregate_size_mm=20.0,
        support=BeamSupportBasisV2(
            start_width_mm=5000.0,
            end_width_mm=5000.0,
            source_reference="fixture:supports",
        ),
        service_scenario_ids=("SLS-1",),
        supplemental_checks=_supplemental(),
        has_standard_bend_at_start=True,
        has_standard_bend_at_end=True,
        side_face_disposition=schedule.side_face_disposition,
        source_references=("fixture:candidate",),
        limitations=("Software acceptance fixture only.",),
        strength_action_basis="static_concurrent",
    )
    candidate = build_beam_candidate_definition_v2(
        draft, criteria=criteria, catalogue=catalogue
    )
    return criteria, catalogue, candidate


def _bound_candidate(
    criteria,
    catalogue,
    candidate,
    *,
    include_crack_width=False,
    service_moment_knm=None,
):
    """Run the real supplemental producers for an explicit software fixture."""
    row = candidate.action_row
    schedule = candidate.schedule
    property_value = catalogue.existing_beam_properties[0]
    zone = next(
        zone
        for zone in schedule.transverse_zones
        if zone.start_mm <= row.object_station_mm < zone.end_mm
    )
    width, depth = property_value.width_t2_mm, property_value.depth_t3_mm
    inset = candidate.clear_cover_mm + zone.stirrup_diameter_mm / 2
    bars = []
    for layer in schedule.longitudinal_layers:
        face = beam.Face(layer.face.lower())
        diameter = layer.bar_diameter_mm
        cover = candidate.clear_cover_mm + zone.stirrup_diameter_mm + diameter / 2
        spacing = (width - 2 * cover) / (layer.bar_count - 1)
        bars.extend(
            beam.BarPosition(
                f"{face.value}-{index}",
                diameter,
                cover + index * spacing,
                cover if face is beam.Face.TOP else depth - cover,
                face,
            )
            for index in range(layer.bar_count)
        )
    service_row = row.model_copy(
        update={
            "selection_id": "selection:sls-1",
            "row_id": "row:sls-1",
            "selection_name": "SLS-1",
            "m3_knm": (
                row.m3_knm / 2 if service_moment_knm is None else service_moment_knm
            ),
        }
    )
    service_row = service_row.model_copy(
        update={"row_sha256": canonical_beam_action_row_sha256_v1(service_row)}
    )
    service_rows = (service_row,)
    scenario = candidate.strength_scenario_id
    torsion_profile = beam_candidate_check_profile_id(
        candidate,
        check="TORSION",
        scenario_id=scenario,
    )
    capacity = beam.FlexuralCapacityRequest(
        torsion_profile,
        beam.SectionKind.RECTANGULAR,
        width,
        depth,
        property_value.fck_nmm2,
        property_value.fy_longitudinal_nmm2,
        tuple(bars),
        beam.Face(candidate.primary_tension_face.lower()),
    )
    action = beam.ConcurrentActionRow(
        row.row_id,
        row.station_id,
        beam.ActionBasis(candidate.strength_action_basis),
        row.v2_kn,
        row.v3_kn,
        row.t_knm,
        row.m2_knm,
        row.m3_knm,
        row.row_sha256,
    )
    link = beam.TransverseLink(
        zone.zone_id,
        zone.stirrup_diameter_mm,
        zone.legs,
        zone.legs,
        zone.spacing_mm,
        zone.grade_nmm2,
        True,
        width - 2 * inset,
        depth - 2 * inset,
    )
    corner_ids = tuple(
        item.bar_id
        for item in bars
        if any(
            item.face == beam.Face(layer.face.lower())
            and item.bar_id.rsplit("-", 1)[1] in ("0", str(layer.bar_count - 1))
            for layer in schedule.longitudinal_layers
        )
    )
    torsion = beam.check_torsion(
        beam.TorsionCheckRequest(torsion_profile, action, capacity, link, corner_ids)
    )

    service_profile = beam_candidate_check_profile_id(
        candidate,
        check="SERVICEABILITY",
        scenario_id="SLS-1",
        service_action_rows=service_rows,
    )
    service = beam.check_deflection(
        beam.DeflectionCheckRequest(
            service_profile,
            beam.DeflectionMethod.CALCULATED_COMPONENTS,
            calculated=beam.CalculatedDeflectionBasis(
                "fixture:service-snapshot",
                (service_row.row_id,),
                (service_row.row_id,),
                "fixture:service-analysis",
                schedule.schedule_sha256,
                schedule.span_mm,
                8,
                5,
                1.2,
                1,
                90,
                4,
                28,
                1853,
                1825,
                60,
                150,
                "supplied-stiffness",
                "supplied-cracking",
                "supplied-creep",
                "supplied-shrinkage",
            ),
            total_limit=beam.DeflectionLimitRequest(
                service_profile, schedule.span_mm, beam.DeflectionCriterion.TOTAL_FINAL
            ),
            after_finishes_limit=beam.DeflectionLimitRequest(
                service_profile,
                schedule.span_mm,
                beam.DeflectionCriterion.AFTER_FINISHES,
            ),
        )
    )
    service_results = (service,)
    if include_crack_width:
        crack = beam.check_crack_width(
            beam.CrackWidthCheckRequest(
                service_profile,
                row.member_id,
                service_row.station_id,
                service_row.row_id,
                schedule.schedule_sha256,
                width,
                depth,
                150.0,
                beam.Face(candidate.primary_tension_face.lower()),
                tuple(bars),
                width / 2,
                200.0,
                property_value.fy_longitudinal_nmm2,
                200_000.0,
                0.0003,
                beam.CrackWidthLimitRequest(
                    service_profile, beam.ExposureClass.MODERATE, False
                ),
            )
        )
        service_results = (*service_results, crack)

    supplied = evaluate_beam_candidate_v2(
        candidate, criteria=criteria, catalogue=catalogue
    ).supplied_check
    lap_profile = beam_candidate_check_profile_id(candidate, check="LAP")
    paths = tuple(
        beam.LongitudinalBarPath(
            bar.bar_id,
            bar.bar_id,
            beam.ReinforcementRole(f"{bar.face.value}_longitudinal"),
            bar.diameter_mm,
            bar.layer,
            bar.x_from_left_mm,
            bar.y_from_top_mm,
            0,
            schedule.span_mm,
            0.87 * property_value.fy_longitudinal_nmm2,
        )
        for bar in bars
    )
    continuity = beam.check_laps_and_curtailment(
        beam.LapCurtailmentCheckRequest(
            lap_profile,
            row.member_id,
            "fixture:span",
            row.row_sha256,
            schedule.schedule_sha256,
            0,
            schedule.span_mm,
            supplied["effective_depth_resolution"]["d_mm"],
            property_value.fck_nmm2,
            property_value.fy_longitudinal_nmm2,
            beam.BarSurface(candidate.bar_type),
            paths,
            (
                beam.StationSteelDemand(
                    row.station_id,
                    row.object_station_mm,
                    beam.ReinforcementRole(
                        f"{candidate.primary_tension_face.lower()}_longitudinal"
                    ),
                    (
                        min(
                            supplied["longitudinal"]["ast_required_mm2"],
                            supplied["longitudinal"]["checks"]["tension_area"][
                                "provided_mm2"
                            ],
                        )
                        if supplied["longitudinal"]["checks"]["physical_flexure"][
                            "status"
                        ]
                        == "PASS"
                        else supplied["longitudinal"]["ast_required_mm2"]
                    ),
                    abs(row.v2_kn) * 1000,
                    (supplied["shear"]["total_capacity_kn"] or 0) * 1000,
                    row.row_id,
                ),
            ),
            (),
            (),
        )
    )
    mapping = {
        "TORSION": (torsion,),
        "SERVICEABILITY": service_results,
        "LAP": (continuity,),
    }
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        candidate.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(
        update={
            "supplemental_checks": tuple(
                evidence.model_copy(
                    update={
                        "source_references": tuple(
                            source.result_id for source in mapping[evidence.check]
                        )
                    }
                )
                for evidence in candidate.supplemental_checks
            ),
        }
    )
    return (
        build_beam_candidate_definition_v2(
            draft, criteria=criteria, catalogue=catalogue
        ),
        tuple(source for group in mapping.values() for source in group),
        service_rows,
    )


def test_candidate_recomputes_442_mm_depth_and_composes_maintained_check() -> None:
    criteria, catalogue, candidate = _candidate()
    candidate, sources, rows = _bound_candidate(criteria, catalogue, candidate)

    result = evaluate_beam_candidate_v2(
        candidate,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )

    assert result.verdict == "PASS"
    assert result.composition.effective_depth_mm == pytest.approx(442.0)
    assert result.supplied_check["effective_depth_resolution"]["d_mm"] == pytest.approx(
        442.0
    )
    assert result.supplied_check["request"]["section"]["d_mm"] is None
    assert result.supplied_check["primary_tension_face"] == "BOTTOM"
    assert {item.status for item in result.checks} == {"PASS"}
    physical = result.supplied_check["longitudinal"]["checks"]["physical_flexure"]
    flexure = next(item for item in result.checks if item.check == "FLEXURE")
    assert {
        candidate.action_row.row_id,
        candidate.action_row.row_sha256,
        candidate.existing_property_sha256,
        candidate.schedule.schedule_sha256,
        physical["input_hash"],
        physical["capacity_result_id"],
    } <= set(flexure.source_references)
    assert (
        result.supplied_check["request"]["source_provenance"]
        == f"beam-candidate:{candidate.candidate_sha256}"
    )
    assert (
        result.evaluation_sha256
        == evaluate_beam_candidate_v2(
            candidate,
            criteria=criteria,
            catalogue=catalogue,
            source_results=sources,
            service_action_rows=rows,
        ).evaluation_sha256
    )


@pytest.mark.parametrize(
    "gap",
    ["missing", "different_input", "unsupported", "different_request", "altered_shear"],
)
def test_unbound_physical_result_cannot_supply_a_candidate_pass(
    monkeypatch, gap: str
) -> None:
    from structural_lib.services import beam_candidate_evaluator as evaluator

    criteria, catalogue, candidate = _candidate()
    candidate, sources, rows = _bound_candidate(criteria, catalogue, candidate)
    check = evaluator.check_supplied_beam_v2

    def incomplete(request):
        if gap == "different_request":
            return check(request.model_copy(update={"correlation_id": "ANOTHER"}))
        result = check(request)
        if gap == "altered_shear":
            return replace(result, shear=replace(result.shear, utilization=0.0))
        checks = dict(result.longitudinal.checks)
        if gap == "missing":
            checks.pop("physical_flexure")
        else:
            physical = dict(checks["physical_flexure"])
            if gap == "different_input":
                physical["input_hash"] = "0" * 64
            else:
                physical["applicability"] = "not_applicable"
            checks["physical_flexure"] = physical
        return replace(result, longitudinal=replace(result.longitudinal, checks=checks))

    monkeypatch.setattr(evaluator, "check_supplied_beam_v2", incomplete)
    result = evaluate_beam_candidate_v2(
        candidate,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )
    assert (
        next(item.status for item in result.checks if item.check == "FLEXURE") == "HOLD"
    )
    assert result.verdict == "HOLD"
    assert result.supplied_check["status"] == "HOLD"
    assert result.supplied_check["shear"]["utilization"] is None
    assert "longitudinal" not in result.supplied_check


def test_authored_fixture_and_missing_mandatory_evidence_can_never_pass() -> None:
    criteria, catalogue, candidate = _candidate(reviewed=False)
    fixture_result = evaluate_beam_candidate_v2(
        candidate, criteria=criteria, catalogue=catalogue
    )
    assert fixture_result.verdict == "HOLD"
    assert fixture_result.fixture_evidence_held is True

    reviewed_criteria, reviewed_catalogue, reviewed = _candidate()
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        reviewed.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(
        update={
            "supplemental_checks": tuple(
                item
                for item in reviewed.supplemental_checks
                if item.check != "SERVICEABILITY"
            )
        }
    )
    missing = build_beam_candidate_definition_v2(
        draft, criteria=reviewed_criteria, catalogue=reviewed_catalogue
    )
    held = evaluate_beam_candidate_v2(
        missing, criteria=reviewed_criteria, catalogue=reviewed_catalogue
    )
    assert held.verdict == "HOLD"
    assert (
        next(item for item in held.checks if item.check == "SERVICEABILITY").owner
        == "B1B_BINDING"
    )


def test_reused_supplemental_source_results_hold_a_different_signed_candidate() -> None:
    criteria, catalogue, original = _candidate(m3_knm=100.0)
    original, sources, service_rows = _bound_candidate(criteria, catalogue, original)
    _, _, changed = _candidate(m3_knm=101.0)
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        changed.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(update={"supplemental_checks": original.supplemental_checks})
    changed = build_beam_candidate_definition_v2(
        draft, criteria=criteria, catalogue=catalogue
    )

    held = evaluate_beam_candidate_v2(
        changed,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=service_rows,
    )
    assert original.action_row.row_sha256 != changed.action_row.row_sha256
    assert held.verdict == "HOLD"
    outcomes = {item.check: item.status for item in held.checks}
    assert (
        outcomes["TORSION"] == outcomes["SERVICEABILITY"] == outcomes["LAP"] == "HOLD"
    )

    rebound, changed_sources, changed_rows = _bound_candidate(
        criteria, catalogue, changed
    )
    current = evaluate_beam_candidate_v2(
        rebound,
        criteria=criteria,
        catalogue=catalogue,
        source_results=changed_sources,
        service_action_rows=changed_rows,
    )
    assert current.verdict == "PASS"
    assert {item.result_id for item in sources}.isdisjoint(
        item.result_id for item in changed_sources
    )


def test_service_result_requires_the_sealed_scenario_rows() -> None:
    criteria, catalogue, original = _candidate()
    candidate, sources, _ = _bound_candidate(criteria, catalogue, original)
    result = evaluate_beam_candidate_v2(
        candidate, criteria=criteria, catalogue=catalogue, source_results=sources
    )

    checks = {item.check: item for item in result.checks}
    assert checks["TORSION"].status == checks["LAP"].status == "PASS"
    assert checks["SERVICEABILITY"].status == "HOLD"


def test_mandatory_crack_width_requires_a_matching_service_source() -> None:
    criteria, catalogue, original = _candidate(crack_width_mandatory=True)
    unchecked, sources, rows = _bound_candidate(criteria, catalogue, original)
    held = evaluate_beam_candidate_v2(
        unchecked,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )
    assert held.verdict == "HOLD"
    assert (
        next(item.status for item in held.checks if item.check == "SERVICEABILITY")
        == "HOLD"
    )

    checked, sources, rows = _bound_candidate(
        criteria,
        catalogue,
        original,
        include_crack_width=True,
    )
    result = evaluate_beam_candidate_v2(
        checked,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )
    assert result.verdict == "PASS"
    service = next(item for item in result.checks if item.check == "SERVICEABILITY")
    assert len(service.source_references) == 2


def test_supplemental_envelope_cannot_be_relabelled_after_calculation() -> None:
    criteria, catalogue, original = _candidate()
    candidate, (torsion, service, lap), service_rows = _bound_candidate(
        criteria, catalogue, original
    )
    inputs = torsion.to_dict()["effective_inputs"]
    inputs["action"]["value"]["v2_kn"] = 1.0
    relabelled = replace(torsion, effective_inputs=inputs)
    result = evaluate_beam_candidate_v2(
        candidate,
        criteria=criteria,
        catalogue=catalogue,
        source_results=(relabelled, service, lap),
        service_action_rows=service_rows,
    )

    assert result.verdict == "HOLD"
    assert (
        next(item.status for item in result.checks if item.check == "TORSION") == "HOLD"
    )


@pytest.mark.parametrize(
    "action_update",
    [{"v2_kn": 1.0}, {"action_basis": beam.ActionBasis.STAGED_STEP}],
)
def test_passing_torsion_result_with_the_same_profile_needs_the_exact_actions(
    action_update: dict[str, object],
) -> None:
    criteria, catalogue, original = _candidate()
    candidate, (torsion, service, lap), rows = _bound_candidate(
        criteria, catalogue, original
    )
    request = TypeAdapter(beam.TorsionCheckRequest).validate_python(
        {key: item["value"] for key, item in torsion.effective_inputs.items()}
    )
    changed = beam.check_torsion(
        replace(request, action=replace(request.action, **action_update))
    )
    assert changed.engineering == "pass"
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        candidate.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(
        update={
            "supplemental_checks": tuple(
                (
                    evidence.model_copy(
                        update={"source_references": (changed.result_id,)}
                    )
                    if evidence.check == "TORSION"
                    else evidence
                )
                for evidence in candidate.supplemental_checks
            )
        }
    )
    final = build_beam_candidate_definition_v2(
        draft, criteria=criteria, catalogue=catalogue
    )
    result = evaluate_beam_candidate_v2(
        final,
        criteria=criteria,
        catalogue=catalogue,
        source_results=(changed, service, lap),
        service_action_rows=rows,
    )

    assert result.verdict == "HOLD"
    assert (
        next(item.status for item in result.checks if item.check == "TORSION") == "HOLD"
    )


@pytest.mark.parametrize("action_basis", ["static_concurrent", "staged_step"])
def test_nonzero_torsion_accepts_a_checked_aligned_corner_cage(
    action_basis: str,
) -> None:
    criteria, catalogue, original = _candidate()
    row = original.action_row.model_copy(update={"t_knm": 1.0})
    row = row.model_copy(
        update={"row_sha256": canonical_beam_action_row_sha256_v1(row)}
    )
    schedule_draft = BeamMemberReinforcementScheduleDraftV1.model_validate(
        original.schedule.model_dump(
            mode="python", exclude={"schema_version", "schedule_sha256"}
        )
    ).model_copy(
        update={
            "longitudinal_layers": tuple(
                item.model_copy(update={"bar_diameter_mm": 20.0})
                for item in original.schedule.longitudinal_layers
            )
        }
    )
    schedule = build_beam_member_reinforcement_schedule_v1(
        schedule_draft, criteria=criteria, catalogue=catalogue
    )
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        original.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(
        update={
            "action_row": row,
            "schedule": schedule,
            "strength_action_basis": action_basis,
        }
    )
    aligned = build_beam_candidate_definition_v2(
        draft, criteria=criteria, catalogue=catalogue
    )
    candidate, sources, rows = _bound_candidate(criteria, catalogue, aligned)
    result = evaluate_beam_candidate_v2(
        candidate,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )

    assert result.verdict == "PASS"
    torsion = next(item for item in result.checks if item.check == "TORSION")
    assert torsion.source_references == (sources[0].result_id,)
    assert sources[0].effective_inputs["action"]["value"]["torsion_knm"] == 1


def test_signed_face_and_every_sealed_identity_fail_closed() -> None:
    criteria, catalogue, candidate = _candidate()
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        candidate.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    )
    with pytest.raises(ValueError, match="signed M3"):
        build_beam_candidate_definition_v2(
            draft.model_copy(update={"primary_tension_face": "TOP"}),
            criteria=criteria,
            catalogue=catalogue,
        )

    tampered_row = draft.action_row.model_copy(update={"m3_knm": 101.0})
    with pytest.raises(ValueError, match="action-row digest"):
        build_beam_candidate_definition_v2(
            draft.model_copy(update={"action_row": tampered_row}),
            criteria=criteria,
            catalogue=catalogue,
        )

    tampered = candidate.model_copy(update={"candidate_sha256": "f" * 64})
    with pytest.raises(ValidationError, match="candidate_sha256"):
        evaluate_beam_candidate_v2(tampered, criteria=criteria, catalogue=catalogue)


def test_independent_composition_recomputes_exact_schedule_quantities() -> None:
    _criteria, catalogue, candidate = _candidate()
    composition = check_beam_candidate_composition_v2(candidate, catalogue=catalogue)

    assert composition.status == "PASS"
    assert composition.bottom_area_mm2 == pytest.approx(4 * math.pi * 20**2 / 4)
    assert composition.top_area_mm2 == pytest.approx(3 * math.pi * 16**2 / 4)
    assert composition.stirrup_count == 41
    assert composition.total_steel_mass_kg == pytest.approx(
        composition.longitudinal_mass_kg + composition.transverse_mass_kg
    )
    assert composition.total_cost > 0
    assert composition == check_beam_candidate_composition_v2(
        candidate, catalogue=catalogue
    )


def test_untyped_multi_leg_link_geometry_holds_quantity_and_feasibility() -> None:
    criteria, catalogue, candidate = _candidate()
    schedule_draft = BeamMemberReinforcementScheduleDraftV1.model_validate(
        candidate.schedule.model_dump(
            mode="python", exclude={"schema_version", "schedule_sha256"}
        )
    ).model_copy(
        update={
            "schedule_id": "fixture:schedule-B1-four-leg",
            "transverse_zones": tuple(
                zone.model_copy(update={"legs": 4})
                for zone in candidate.schedule.transverse_zones
            ),
        }
    )
    schedule = build_beam_member_reinforcement_schedule_v1(
        schedule_draft, criteria=criteria, catalogue=catalogue
    )
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        candidate.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(update={"schedule": schedule})
    held_candidate = build_beam_candidate_definition_v2(
        draft, criteria=criteria, catalogue=catalogue
    )

    result = evaluate_beam_candidate_v2(
        held_candidate, criteria=criteria, catalogue=catalogue
    )

    assert result.verdict == "HOLD"
    assert result.composition.status == "HOLD"
    assert "multi-leg link geometry" in result.composition.issues[0]


def test_top_bottom_mirror_preserves_quantities_and_holds_top_anchorage() -> None:
    criteria, catalogue, positive = _candidate(m3_knm=100.0)
    positive, positive_sources, positive_rows = _bound_candidate(
        criteria, catalogue, positive
    )
    positive_result = evaluate_beam_candidate_v2(
        positive,
        criteria=criteria,
        catalogue=catalogue,
        source_results=positive_sources,
        service_action_rows=positive_rows,
    )
    schedule = positive.schedule
    mirrored_schedule_draft = BeamMemberReinforcementScheduleDraftV1.model_validate(
        schedule.model_dump(
            mode="python", exclude={"schema_version", "schedule_sha256"}
        )
    ).model_copy(
        update={
            "schedule_id": "fixture:schedule-B1-mirrored",
            "longitudinal_layers": tuple(
                BeamLongitudinalLayerV1(
                    face="TOP" if layer.face == "BOTTOM" else "BOTTOM",
                    bar_count=layer.bar_count,
                    bar_diameter_mm=layer.bar_diameter_mm,
                    grade_nmm2=layer.grade_nmm2,
                )
                for layer in schedule.longitudinal_layers
            ),
        }
    )
    mirrored_schedule = build_beam_member_reinforcement_schedule_v1(
        mirrored_schedule_draft, criteria=criteria, catalogue=catalogue
    )
    row = _action_row(m3_knm=-100.0)
    mirrored_draft = BeamCandidateDefinitionDraftV2.model_validate(
        positive.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(
        update={
            "candidate_id": "candidate:-100",
            "action_row": row,
            "primary_tension_face": "TOP",
            "schedule": mirrored_schedule,
            "side_face_disposition": mirrored_schedule.side_face_disposition,
        }
    )
    mirrored = build_beam_candidate_definition_v2(
        mirrored_draft, criteria=criteria, catalogue=catalogue
    )
    mirrored, mirrored_sources, mirrored_rows = _bound_candidate(
        criteria, catalogue, mirrored
    )
    mirrored_result = evaluate_beam_candidate_v2(
        mirrored,
        criteria=criteria,
        catalogue=catalogue,
        source_results=mirrored_sources,
        service_action_rows=mirrored_rows,
    )

    assert positive_result.verdict == "PASS"
    assert mirrored_result.verdict == "HOLD"
    mirrored_checks = {item.check: item.status for item in mirrored_result.checks}
    assert mirrored_checks["FLEXURE"] == mirrored_checks["SHEAR"] == "PASS"
    assert mirrored_checks["ANCHORAGE"] == mirrored_checks["SUPPORT"] == "HOLD"
    longitudinal = mirrored_result.supplied_check["longitudinal"]
    assert longitudinal["checks"]["start_anchorage"] is None
    assert longitudinal["checks"]["end_anchorage"] is None
    assert any(
        issue["code"] == "BEAM_TOP_TENSION_ANCHORAGE_NOT_EVALUATED"
        for issue in longitudinal["issues"]
    )
    assert mirrored_result.composition.effective_depth_mm == pytest.approx(
        positive_result.composition.effective_depth_mm
    )
    assert mirrored_result.composition.total_cost == pytest.approx(
        positive_result.composition.total_cost
    )
    assert mirrored_result.supplied_check["shear"]["utilization"] == pytest.approx(
        positive_result.supplied_check["shear"]["utilization"]
    )
    assert mirrored_result.supplied_check["longitudinal"]["ast_required_mm2"] == (
        pytest.approx(
            positive_result.supplied_check["longitudinal"]["ast_required_mm2"]
        )
    )


def test_stale_method_and_changed_price_require_fresh_candidate_evidence():
    criteria, catalogue, base = _candidate()
    candidate, (torsion, service, lap), rows = _bound_candidate(
        criteria, catalogue, base
    )
    old = replace(
        torsion,
        provenance=replace(
            torsion.provenance, method_revision_id="is456-torsion-check-wp02-v3"
        ),
    )
    result = evaluate_beam_candidate_v2(
        candidate,
        criteria=criteria,
        catalogue=catalogue,
        source_results=(old, service, lap),
        service_action_rows=rows,
    )
    assert result.verdict == "HOLD"
    assert next(c.status for c in result.checks if c.check == "TORSION") == "HOLD"
    draft = ProjectBeamCandidateCatalogueDraftV1.model_validate(
        catalogue.model_dump(
            mode="python", exclude={"schema_version", "catalogue_sha256"}
        )
    )
    revised = build_project_beam_candidate_catalogue_v1(
        draft.model_copy(
            update={
                "cost_basis": catalogue.cost_basis.model_copy(
                    update={
                        "transverse_steel_per_kg": 120.0,
                        "cost_revision": "rates-2",
                    }
                )
            }
        ),
        criteria=criteria,
    )
    with pytest.raises(ValueError, match="catalogue"):
        check_beam_candidate_composition_v2(candidate, catalogue=revised)


def test_nonzero_torsion_cannot_be_excluded_from_a_zero_torsion_control():
    criteria, catalogue, base = _candidate(flexure_control=True)
    row = base.action_row.model_copy(update={"t_knm": 1.0})
    row = row.model_copy(
        update={"row_sha256": canonical_beam_action_row_sha256_v1(row)}
    )
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        base.model_dump(mode="python", exclude={"schema_version", "candidate_sha256"})
    )
    trial = build_beam_candidate_definition_v2(
        draft.model_copy(update={"action_row": row}),
        criteria=criteria,
        catalogue=catalogue,
    )
    candidate, sources, rows = _bound_candidate(criteria, catalogue, trial)
    result = evaluate_beam_candidate_v2(
        candidate,
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )
    assert result.verdict == "HOLD"
