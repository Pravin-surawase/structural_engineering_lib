"""Reassess the archived proposals with current whole-schedule checks."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pydantic import TypeAdapter

from structural_lib.beam.semantics import OperationResult
from structural_lib.core.analysis_contracts import BeamActionRowV1
from structural_lib.services.beam_candidate_evaluator import BeamCandidateDefinitionV2
from structural_lib.services.beam_candidate_search import (
    BeamCandidateSearchDomainDraftV1,
    BeamCandidateSearchRequestV1,
    build_beam_candidate_search_domain_v1,
    search_beam_candidates_v1,
)
from structural_lib.services.beam_project_contracts import (
    ProjectBeamCandidateCatalogueV1,
    ProjectBeamCriteriaV1,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fixture",
        type=Path,
        default=Path(__file__).resolve().parents[2]
        / "docs/verification/library-032-beam-candidate-source-evidence.json",
    )
    inputs = json.loads(parser.parse_args().fixture.read_text(encoding="utf-8"))
    # Restore wire arrays and timestamps to typed fields before digest validation.
    criteria = ProjectBeamCriteriaV1.model_validate_json(
        json.dumps(inputs["criteria"]), strict=False
    )
    catalogue = ProjectBeamCandidateCatalogueV1.model_validate_json(
        json.dumps(inputs["catalogue"]), strict=False
    )
    candidates = TypeAdapter(tuple[BeamCandidateDefinitionV2, ...]).validate_json(
        json.dumps(inputs["candidates"]), strict=False
    )
    sources = TypeAdapter(tuple[OperationResult, ...]).validate_json(
        json.dumps(inputs["source_results"])
    )
    rows = TypeAdapter(tuple[BeamActionRowV1, ...]).validate_json(
        json.dumps(inputs["service_action_rows"]), strict=False
    )
    domain = build_beam_candidate_search_domain_v1(
        BeamCandidateSearchDomainDraftV1(
            domain_id="source-binding-example",
            criteria_sha256=criteria.criteria_sha256,
            catalogue_sha256=catalogue.catalogue_sha256,
            candidates=candidates,
            source_references=("library-032-beam-candidate-source-evidence.json",),
            limitations=("Synthetic software qualification fixture.",),
        ),
        criteria=criteria,
        catalogue=catalogue,
    )
    search = search_beam_candidates_v1(
        BeamCandidateSearchRequestV1(
            search_id="verify-supplemental-results",
            domain=domain,
            maximum_generated_candidates=len(candidates),
            maximum_evaluated_candidates=len(candidates),
        ),
        criteria=criteria,
        catalogue=catalogue,
        source_results=sources,
        service_action_rows=rows,
    )
    verdicts = {entry.candidate_id: entry.verdict for entry in search.direct}
    # 2 legs of Ø8 Fe250 in a 300 mm web allow only 182.21 mm.
    # The archived mid-zone pitch is 200 mm in both alternatives.
    assert verdicts == {"candidate:+100": "FAIL", "candidate:borrowed-evidence": "FAIL"}
    assert search.budget.terminal_state == "BLOCKED_COMPARISON_BASIS"
    for result in search.evaluations:
        assert any("MID" in issue for issue in result.composition.issues)
        assert (
            next(item.status for item in result.checks if item.check == "TORSION")
            == "HOLD"
        )
    assert not search.cost_ranked and not search.pareto_front
    assert not search.optimality_claimed
    print(json.dumps(verdicts, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
