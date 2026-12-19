"""User-level replay of a fixed-cover edit, fixed centres and mismatched pricing."""

import math
import runpy
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest

from structural_lib import beam_optimization as opt
from structural_lib.design import summarize
from structural_lib.design.is456 import beam


@pytest.fixture
def examples(monkeypatch):
    folder = Path(__file__).resolve().parents[2] / "examples"
    monkeypatch.syspath_prepend(str(folder))
    return tuple(
        SimpleNamespace(**runpy.run_path(str(folder / filename)))
        for filename in ("supplied_beam_workflow.py", "candidate_ranking_workflow.py")
    )


@pytest.mark.parametrize(
    ("dia", "capacity", "delta", "width", "status"),
    [
        (8, 92.910260446, 13.623549675, 0.298288945, "PASS"),
        (16, 91.1135969, 14.155941122, 0.386750495, "FAIL"),
    ],
)
def test_placed_link_changes_the_whole_trial(
    examples, dia, capacity, delta, width, status
):
    demo, _ = examples
    radius = 2 * dia
    request = demo.service(demo.section(dia, radius))
    saved = beam.load_instantaneous_service(request.model_dump_json())
    result = demo.compare(saved, radius)
    assert result == demo.compare(request, radius)
    assert result["section_uls"] == result["instantaneous"] == status
    assert result["long_term"] == "HOLD"
    assert result["bars_outside_link"] == ()
    d = 550 - 34 - dia - 6
    assert result["bottom_depth_mm"] == d
    strength = beam.check_section(saved.member)
    assert [r.action.mu_knm for r in strength.rows] == [91.2091777363, -80]
    assert strength.flexural_sections["bottom"].outputs[
        "capacity_knm"
    ] == pytest.approx(capacity, abs=1e-6)
    assert strength.shear_sections["bottom"].outputs[
        "stirrup_capacity_kn"
    ] == pytest.approx(0.87 * 415 * math.pi * dia**2 / 2 * d / 150000)
    response = beam.check_instantaneous_service(request)
    assert result["deflection_mm"] == pytest.approx(delta)
    crack = response.calculation["instantaneous"]["sections"][0]["crack"]["outputs"]
    assert crack["calculated_crack_width_mm"] == pytest.approx(width)
    # Four quarter-circle bends, forty loops, seven six-metre bars.
    loop = 2 * (300 + 550 - 4 * (34 + dia / 2)) + (2 * math.pi - 8) * radius
    kg = 7850e-9 * math.pi / 4 * (6000 * (3 * 16**2 + 4 * 12**2) + 40 * loop * dia**2)
    assert result["scheduled_kg"] == pytest.approx(kg)
    assert list(map(float, result["trial_costs_inr"])) == [
        round(kg * rate + 0.99 * 6000 + 8.4 * 400, 2) for rate in (50, 72)
    ]
    # A round corner is tighter than a clear rectangular envelope.
    original = demo.compare(demo.service(demo.section(dia, None)), radius)
    assert set(original["bars_outside_link"]) == {"B1", "B4", "T1", "T3"}
    assert original["quantity_id"] != result["quantity_id"]


def test_fixed_centres_stale_service_and_missing_inventories(examples):
    demo, _ = examples
    old = demo.service(demo.section(8, None))
    data = old.model_dump(mode="json")
    data["member"]["link_diameter_mm"] = 16
    fixed = beam.load_instantaneous_service(data)
    uls = beam.check_section(fixed.member)
    assert "GEOMETRY.COVER" in {x.code for x in uls.geometry.diagnostics}
    assert uls.geometry.outputs["faces"]["bottom"]["effective_depth_mm"] == 502
    assert (
        beam.check_instantaneous_service(fixed).envelope.issues[0].code
        == "BEAM.SERVICE_GEOMETRY_HELD"
    )
    prior = beam.check_instantaneous_service(old)
    assert summarize(prior, current_request=fixed).status == "STALE"
    data = demo.service(demo.section(16, 32)).model_dump(mode="json")
    data["service_load"] = None
    missing = demo.compare(beam.load_instantaneous_service(data), 32)
    assert missing["section_uls"] == "FAIL"
    assert missing["instantaneous"] == "NOT_EVALUATED"
    assert missing["service_engineering"] == "HOLD"
    assert missing["service_issues"] == ["BEAM.SERVICE_LOAD_HELD"]
    for dia, expected in ((8, "HOLD"), (16, "FAIL")):
        data = demo.service(demo.section(dia, 2 * dia)).model_dump(mode="json")
        data["member"]["actions"].pop()
        partial = demo.compare(beam.load_instantaneous_service(data), 2 * dia)
        assert partial["section_uls"] == expected
        assert partial["missing_or_held_uls"] == ("combinations.U2.S1",)


def test_member_ranking_binds_checked_bars_to_priced_steel(examples):
    _, demo = examples
    wf = demo.build_ranking_workflow()
    candidate = next(
        c for c in wf.domain.candidates if c.physical.bottom_bar_diameter_mm == 20
    )
    good, actual = demo.evaluate_fixture(candidate)
    assert good.placement_id
    for bars, links in [(12, 8), (20, 12)]:
        other = demo.build_workflow(
            bar_diameter_mm=bars,
            link_diameter_mm=links,
            detail_revision=candidate.candidate_id,
            include_links=True,
        )
        incorrect = opt.bind_candidate_evaluation(
            candidate_id=candidate.candidate_id,
            analysis_revision_id=good.analysis_revision_id,
            member_result=actual.member,
            geometry_result=actual.geometry,
            flexure_result=actual.flexure,
            paths_result=other.paths,
            quantity_result=other.quantities,
            cost_result=other.cost,
        )
        assert not incorrect.placement_id
        for bad in (incorrect, replace(incorrect, placement_id=good.placement_id)):
            revised = replace(
                wf.request,
                evaluations=tuple(
                    bad if e.candidate_id == bad.candidate_id else e
                    for e in wf.evaluations
                ),
            )
            output = opt.optimize_beam(revised).outputs["optimization"]["ranking"]
            assert output["terminal_state"] == "evidence_incomplete"
            assert (
                not output["optimality_claimed"]
                and output["selected_candidate_id"] is None
            )
            assert any(
                "QUANTITY.PLACEMENT_UNVERIFIED" in x["reason_codes"]
                for x in output["exclusions"]
            )
    large = demo.build_ranking_workflow(link_diameter_mm=16)
    output = large.complete.outputs["optimization"]["ranking"]
    assert output["performance"]["engineering_fail_count"] == 3
    assert not output["selected_candidate_id"]
    assert all(e.link_conflicts for e in large.evaluations)
