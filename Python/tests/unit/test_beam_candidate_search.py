# SPDX-License-Identifier: MIT
"""B2 deterministic search and route-convergence acceptance."""

from __future__ import annotations

import json

import pytest
from pydantic import ValidationError

from structural_lib.services.beam_audit import canonical_beam_action_row_sha256_v1
from structural_lib.services.beam_candidate_evaluator import (
    BeamCandidateDefinitionDraftV2,
    build_beam_candidate_definition_v2,
    evaluate_beam_candidate_v2,
)
from structural_lib.services.beam_candidate_search import (
    BeamCandidateSearchDomainDraftV1,
    BeamCandidateSearchRequestV1,
    BeamCandidateSearchResultV1,
    _digest,
    build_beam_candidate_search_domain_v1,
    search_beam_candidates_v1,
)
from structural_lib.services.beam_project_contracts import (
    BeamLongitudinalLayerV1,
    BeamMemberReinforcementScheduleDraftV1,
    build_beam_member_reinforcement_schedule_v1,
)
from tests.unit.test_beam_candidate_evaluator import _bound_candidate, _candidate


def _variant(
    criteria,
    catalogue,
    candidate,
    *,
    candidate_id: str,
    tension_count: int,
    tension_diameter_mm: float = 20.0,
    legs: int = 2,
):
    schedule_draft = BeamMemberReinforcementScheduleDraftV1.model_validate(
        candidate.schedule.model_dump(
            mode="python", exclude={"schema_version", "schedule_sha256"}
        )
    )
    layers = tuple(
        BeamLongitudinalLayerV1(
            face=layer.face,
            bar_count=(
                tension_count
                if layer.face == candidate.primary_tension_face
                else layer.bar_count
            ),
            bar_diameter_mm=(
                tension_diameter_mm
                if layer.face == candidate.primary_tension_face
                else layer.bar_diameter_mm
            ),
            grade_nmm2=layer.grade_nmm2,
        )
        for layer in candidate.schedule.longitudinal_layers
    )
    schedule = build_beam_member_reinforcement_schedule_v1(
        schedule_draft.model_copy(
            update={
                "schedule_id": f"fixture:schedule:{candidate_id}",
                "longitudinal_layers": layers,
                "transverse_zones": tuple(
                    zone.model_copy(update={"legs": legs})
                    for zone in schedule_draft.transverse_zones
                ),
            }
        ),
        criteria=criteria,
        catalogue=catalogue,
    )
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        candidate.model_dump(
            mode="python", exclude={"schema_version", "candidate_sha256"}
        )
    ).model_copy(
        update={
            "candidate_id": candidate_id,
            "schedule": schedule,
            "side_face_disposition": schedule.side_face_disposition,
        }
    )
    return build_beam_candidate_definition_v2(
        draft, criteria=criteria, catalogue=catalogue
    )


def _domain(criteria, catalogue, candidates):
    return build_beam_candidate_search_domain_v1(
        BeamCandidateSearchDomainDraftV1(
            domain_id="fixture:search-domain",
            criteria_sha256=criteria.criteria_sha256,
            catalogue_sha256=catalogue.catalogue_sha256,
            candidates=tuple(candidates),
            source_references=("fixture:candidate-generator",),
            limitations=("Finite software acceptance fixture.",),
        ),
        criteria=criteria,
        catalogue=catalogue,
    )


def _search(criteria, catalogue, domain, *, maximum: int, bind_sources: bool = True):
    sources = ()
    rows = ()
    if bind_sources:
        prepared = tuple(
            _bound_candidate(criteria, catalogue, candidate)
            for candidate in domain.candidates
        )
        domain = _domain(criteria, catalogue, tuple(item[0] for item in prepared))
        sources = tuple(source for item in prepared for source in item[1])
        by_digest = {row.row_sha256: row for item in prepared for row in item[2]}
        rows = tuple(by_digest.values())
    return search_beam_candidates_v1(
        BeamCandidateSearchRequestV1(
            search_id="fixture:search-1",
            domain=domain,
            maximum_generated_candidates=maximum,
            maximum_evaluated_candidates=maximum,
        ),
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )


def test_held_link_geometry_never_becomes_a_numeric_price_or_mass() -> None:
    criteria, catalogue, base = _candidate()
    unknown = _variant(
        criteria,
        catalogue,
        base,
        candidate_id="missing-paths",
        tension_count=4,
        legs=4,
    )
    domain = _domain(criteria, catalogue, (unknown,))
    result = _search(criteria, catalogue, domain, maximum=1, bind_sources=False)
    quantities = result.evaluations[0].composition
    assert quantities.status == "HOLD"
    assert quantities.longitudinal_mass_kg > 0
    assert quantities.transverse_mass_kg is quantities.stirrup_count is None
    assert quantities.total_cost is quantities.total_steel_mass_kg is None
    assert quantities.congestion_score is quantities.bar_mark_count is None
    assert result.direct[0].total_cost is result.direct[0].steel_mass_kg is None
    assert not result.cost_ranked and not result.pareto_front
    assert (
        BeamCandidateSearchResultV1.model_validate_json(
            result.model_dump_json(), strict=False
        )
        == result
    )


def test_complete_search_is_order_independent_and_routes_one_b1b_identity() -> None:
    criteria, catalogue, base = _candidate()
    heavier = _variant(
        criteria,
        catalogue,
        base,
        candidate_id="candidate:heavier",
        tension_count=5,
    )
    forward = _domain(criteria, catalogue, (base, heavier))
    reverse = _domain(criteria, catalogue, (heavier, base))

    assert forward == reverse
    result = _search(criteria, catalogue, forward, maximum=2)
    repeated = _search(criteria, catalogue, reverse, maximum=2)

    assert result == repeated
    assert result.budget.terminal_state == "COMPLETE_ENUMERATION"
    assert result.budget.generated_count == 2
    assert result.budget.evaluated_count == 2
    assert result.budget.accepted_count == 2
    assert result.budget.pruned_count == 0
    assert result.optimality_claimed is True
    assert result.pareto_complete is True
    assert result.infeasible_claimed is False
    assert result.provisional_shortlist is False
    assert result.cost_ranked[0].candidate_id == base.candidate_id
    assert {item.candidate_id for item in result.pareto_front} == {base.candidate_id}

    direct = {item.candidate_sha256: item for item in result.direct}
    for projection in (*result.cost_ranked, *result.pareto_front):
        source = direct[projection.candidate_sha256]
        assert projection.evaluation_sha256 == source.evaluation_sha256
        assert projection.verdict == source.verdict == "PASS"


def test_physical_failure_stays_in_evidence_and_out_of_both_ranked_exports() -> None:
    criteria, catalogue, control = _candidate(m3_knm=150, flexure_control=True)
    over = _variant(
        criteria,
        catalogue,
        control,
        candidate_id="four-25",
        tension_count=4,
        tension_diameter_mm=25.0,
    )
    result = _search(
        criteria, catalogue, _domain(criteria, catalogue, (control, over)), maximum=2
    )
    exported = json.loads(result.model_dump_json())
    assert result.budget.accepted_count == 1
    assert {row["candidate_id"]: row["verdict"] for row in exported["direct"]} == {
        control.candidate_id: "PASS",
        over.candidate_id: "FAIL",
    }
    failed = next(
        row
        for row in exported["evaluations"]
        if row["candidate_id"] == over.candidate_id
    )
    checks = failed["supplied_check"]["longitudinal"]["checks"]
    assert (
        checks["tension_area"]["is_adequate"]
        and checks["compression_area"]["is_adequate"]
    )
    assert checks["physical_flexure"]["over_reinforced"] is True
    assert [
        (item["check"], item["status"])
        for item in failed["checks"]
        if item["status"] != "PASS"
    ] == [("FLEXURE", "FAIL")]
    for route in ("cost_ranked", "pareto_front"):
        assert [item["candidate_id"] for item in exported[route]] == [
            control.candidate_id
        ]
    assert (
        BeamCandidateSearchResultV1.model_validate_json(
            result.model_dump_json(), strict=False
        )
        == result
    )

    # A consistent outer checksum cannot promote a failed direct row to a ranking.
    payload = result.model_dump(mode="python", exclude={"result_sha256"})
    rejected = next(item for item in result.direct if item.verdict == "FAIL")
    payload["cost_ranked"] = (rejected.model_copy(update={"route": "COST"}),)
    with pytest.raises(ValidationError, match="rankings require passing"):
        BeamCandidateSearchResultV1.model_validate(
            {**payload, "result_sha256": _digest(payload)}
        )


def test_budget_exhaustion_never_claims_optimum_pareto_or_infeasibility() -> None:
    criteria, catalogue, base = _candidate()
    heavier = _variant(
        criteria,
        catalogue,
        base,
        candidate_id="candidate:heavier",
        tension_count=5,
    )
    result = _search(
        criteria,
        catalogue,
        _domain(criteria, catalogue, (base, heavier)),
        maximum=1,
    )

    assert result.budget.terminal_state == "BUDGET_EXHAUSTED_INCOMPLETE"
    assert result.budget.enumeration_complete is False
    assert result.budget.generated_count == 1
    assert result.budget.evaluated_count == 1
    assert result.optimality_claimed is False
    assert result.pareto_complete is False
    assert result.infeasible_claimed is False
    assert result.provisional_shortlist is False
    assert result.cost_ranked == result.pareto_front == ()
    assert len(result.direct) == 1


def test_allowed_incomplete_shortlist_is_explicitly_provisional() -> None:
    criteria, catalogue, base = _candidate(allow_incomplete_shortlist=True)
    heavier = _variant(
        criteria,
        catalogue,
        base,
        candidate_id="candidate:heavier",
        tension_count=5,
    )
    result = _search(
        criteria,
        catalogue,
        _domain(criteria, catalogue, (base, heavier)),
        maximum=1,
    )

    assert result.budget.terminal_state == "BUDGET_EXHAUSTED_INCOMPLETE"
    assert result.provisional_shortlist is True
    assert result.cost_ranked and result.pareto_front
    assert result.optimality_claimed is result.pareto_complete is False
    assert result.cost_ranked[0].evaluation_sha256 == (
        result.direct[0].evaluation_sha256
    )


def test_no_feasible_claim_requires_complete_failed_enumeration() -> None:
    criteria, catalogue, base = _candidate()
    failing = _variant(
        criteria,
        catalogue,
        base,
        candidate_id="candidate:insufficient",
        tension_count=2,
        tension_diameter_mm=16.0,
    )
    evaluation = evaluate_beam_candidate_v2(
        failing, criteria=criteria, catalogue=catalogue
    )
    assert evaluation.verdict == "FAIL"

    result = _search(
        criteria,
        catalogue,
        _domain(criteria, catalogue, (failing,)),
        maximum=1,
    )

    assert result.budget.terminal_state == "NO_FEASIBLE_CANDIDATE"
    assert result.budget.enumeration_complete is True
    assert result.infeasible_claimed is True
    assert result.optimality_claimed is result.pareto_complete is False
    assert result.cost_ranked == result.pareto_front == ()


def test_failed_shear_section_remains_visible_without_a_utilization() -> None:
    criteria, catalogue, base = _candidate()
    row = base.action_row.model_copy(update={"v2_kn": 1000.0})
    row = row.model_copy(
        update={"row_sha256": canonical_beam_action_row_sha256_v1(row)}
    )
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        base.model_dump(mode="python", exclude={"schema_version", "candidate_sha256"})
    )
    candidate = build_beam_candidate_definition_v2(
        draft.model_copy(
            update={"candidate_id": "candidate:shear-over-limit", "action_row": row}
        ),
        criteria=criteria,
        catalogue=catalogue,
    )
    result = _search(
        criteria, catalogue, _domain(criteria, catalogue, (candidate,)), maximum=1
    )

    (evaluation,) = result.evaluations
    (projection,) = result.direct
    assert projection.verdict == "FAIL"
    assert projection.maximum_utilization is None
    assert projection.evaluation_sha256 == evaluation.evaluation_sha256
    assert evaluation.supplied_check["shear"]["utilization"] is None
    assert result.budget.terminal_state == "NO_FEASIBLE_CANDIDATE"
    assert result.cost_ranked == result.pareto_front == ()


def test_complete_fixture_hold_blocks_every_search_claim() -> None:
    criteria, catalogue, held = _candidate(reviewed=False)
    result = _search(
        criteria,
        catalogue,
        _domain(criteria, catalogue, (held,)),
        maximum=1,
    )

    assert result.evaluations[0].verdict == "HOLD"
    assert result.budget.terminal_state == "BLOCKED_MANDATORY_CHECK"
    assert result.budget.enumeration_complete is True
    assert result.optimality_claimed is False
    assert result.pareto_complete is False
    assert result.infeasible_claimed is False


def test_search_never_ranks_a_candidate_with_reused_supplemental_results() -> None:
    criteria, catalogue, base = _candidate()
    reviewed, sources, rows = _bound_candidate(criteria, catalogue, base)
    changed = _variant(
        criteria,
        catalogue,
        reviewed,
        candidate_id="candidate:borrowed-evidence",
        tension_count=5,
    )
    result = search_beam_candidates_v1(
        BeamCandidateSearchRequestV1(
            search_id="fixture:reused-evidence",
            domain=_domain(criteria, catalogue, (reviewed, changed)),
            maximum_generated_candidates=2,
            maximum_evaluated_candidates=2,
        ),
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )

    assert result.budget.terminal_state == "BLOCKED_MANDATORY_CHECK"
    assert not result.optimality_claimed
    assert {item.candidate_id: item.verdict for item in result.direct} == {
        reviewed.candidate_id: "PASS",
        changed.candidate_id: "HOLD",
    }
    assert {item.candidate_id for item in result.cost_ranked} == {reviewed.candidate_id}
    assert {item.candidate_id for item in result.pareto_front} == {
        reviewed.candidate_id
    }


def test_search_withholds_rankings_across_different_signed_demands() -> None:
    criteria, catalogue, normal = _candidate()
    _, _, lower = _candidate(m3_knm=60)
    low = _variant(
        criteria, catalogue, lower, candidate_id="different-demand", tension_count=3
    )
    normal, normal_sources, rows = _bound_candidate(
        criteria, catalogue, normal, service_moment_knm=50.0
    )
    low, low_sources, low_rows = _bound_candidate(
        criteria, catalogue, low, service_moment_knm=50.0
    )
    assert rows == low_rows
    result = search_beam_candidates_v1(
        BeamCandidateSearchRequestV1(
            search_id="fixture:mixed-demand",
            domain=_domain(criteria, catalogue, (normal, low)),
            maximum_generated_candidates=2,
            maximum_evaluated_candidates=2,
        ),
        criteria=criteria,
        catalogue=catalogue,
        source_results=normal_sources + low_sources,
        service_action_rows=rows,
    )

    assert {item.candidate_id: item.verdict for item in result.direct} == {
        normal.candidate_id: "PASS",
        low.candidate_id: "PASS",
    }
    assert result.budget.enumeration_complete
    assert result.budget.terminal_state == "BLOCKED_COMPARISON_BASIS"
    assert result.cost_ranked == result.pareto_front == ()
    assert not result.optimality_claimed
    assert not result.pareto_complete
    assert not result.infeasible_claimed


def test_one_held_candidate_keeps_complete_domain_ranking_provisional() -> None:
    criteria, catalogue, base = _candidate()
    held_draft = BeamCandidateDefinitionDraftV2.model_validate(
        base.model_dump(mode="python", exclude={"schema_version", "candidate_sha256"})
    ).model_copy(
        update={
            "candidate_id": "candidate:missing-service-evidence",
            "supplemental_checks": tuple(
                item
                for item in base.supplemental_checks
                if item.check != "SERVICEABILITY"
            ),
        }
    )
    held = build_beam_candidate_definition_v2(
        held_draft, criteria=criteria, catalogue=catalogue
    )
    result = _search(
        criteria,
        catalogue,
        _domain(criteria, catalogue, (base, held)),
        maximum=2,
    )

    assert result.budget.terminal_state == "BLOCKED_MANDATORY_CHECK"
    assert result.budget.enumeration_complete is True
    assert result.provisional_shortlist is True
    assert {item.candidate_id for item in result.cost_ranked} == {base.candidate_id}
    assert result.optimality_claimed is result.pareto_complete is False


def test_domain_and_search_budget_digests_fail_closed() -> None:
    criteria, catalogue, candidate = _candidate()
    domain = _domain(criteria, catalogue, (candidate,))
    tampered_domain = domain.model_copy(update={"domain_sha256": "f" * 64})
    with pytest.raises(ValidationError, match="domain_sha256"):
        _search(criteria, catalogue, tampered_domain, maximum=1, bind_sources=False)

    with pytest.raises(ValidationError, match="evaluated bound"):
        BeamCandidateSearchRequestV1(
            search_id="fixture:invalid-budget",
            domain=domain,
            maximum_generated_candidates=1,
            maximum_evaluated_candidates=2,
        )


def test_complete_search_keeps_both_equal_cost_alternatives_below_seed():
    criteria, catalogue, base = _candidate(m3_knm=139, flexure_control=True)
    alternatives = [
        _variant(
            criteria,
            catalogue,
            base,
            candidate_id=name,
            tension_count=4,
            tension_diameter_mm=16.0,
        )
        for name in ("a", "b")
    ]
    search = _search(
        criteria,
        catalogue,
        _domain(criteria, catalogue, [base, *alternatives]),
        maximum=3,
    )
    assert search.optimality_claimed
    assert {p.candidate_id for p in search.pareto_front} == {"a", "b"}
    assert search.cost_ranked[-1].candidate_id == base.candidate_id
    # 4Ø16 at d=444 with 3Ø16 opposite at 56. No Ast seed ratio.
    for p in search.cost_ranked[:2]:
        assert p.maximum_utilization == pytest.approx(
            139 / 140.44763274744565, abs=1e-9
        )
        assert p.total_cost == search.cost_ranked[0].total_cost


def test_cheaper_underdetailed_zone_excluded_even_away_from_the_action_station():
    criteria, catalogue, base = _candidate()
    _, _, wide = _candidate(mid_pitch_mm=200)
    draft = BeamCandidateDefinitionDraftV2.model_validate(
        wide.model_dump(mode="python", exclude={"schema_version", "candidate_sha256"})
    )
    wide = build_beam_candidate_definition_v2(
        draft.model_copy(update={"candidate_id": "wide"}),
        criteria=criteria,
        catalogue=catalogue,
    )
    search = _search(
        criteria, catalogue, _domain(criteria, catalogue, (wide, base)), maximum=2
    )
    assert [p.candidate_id for p in search.cost_ranked] == [base.candidate_id]
    failed = next(r for r in search.evaluations if r.candidate_id == "wide")
    assert failed.supplied_check["shear"]["status"] == "PASS"
    assert failed.verdict == "FAIL"
    assert failed.composition.total_cost < search.cost_ranked[0].total_cost
    assert failed.composition.stirrup_count == 36
    assert (
        "MID" in failed.composition.issues[0]
        and "182.212" in failed.composition.issues[0]
    )
    assert next(c.status for c in failed.checks if c.check == "DETAILING") == "FAIL"
