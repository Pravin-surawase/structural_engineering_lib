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


def test_saved_radius_controls_physical_fit_service_and_link_takeoff(examples):
    demo, _ = examples
    request = demo.service(demo.section(8, 16))
    saved = beam.load_instantaneous_service(request.model_dump_json())
    assert saved.member.link_centreline_radius_mm == 16
    result = beam.check_section(saved.member)
    html = beam.render_section_html(result)
    assert "16.000 mm" in html and "Fe415" in html and "150.000 mm" in html
    with pytest.raises(ValueError, match="link radius"):
        demo.compare(saved, 32)
    # The first top centre (54,50) is tangent. Moving it 4 mm toward the
    # edge still fits the rectangular cover envelope but cuts the bend.
    payload = saved.model_dump(mode="json")
    payload["member"]["bars"][0]["x_from_left_mm"] = 50
    crossed = beam.load_instantaneous_service(payload)
    failed = beam.check_section(crossed.member)
    assert failed.ultimate_status == "FAIL"
    assert "GEOMETRY.LINK_BEND" in {issue.code for issue in failed.geometry.diagnostics}
    assert beam.check_instantaneous_service(crossed).engineering_status == "HOLD"
    assert demo.compare(crossed, 16)["bars_outside_link"] == ("T1",)
    del payload["member"]["link_centreline_radius_mm"]
    old = beam.load_instantaneous_service(payload)
    assert old.model_dump(mode="json") == payload
    assert summarize(result, current_request=old.member).status == "STALE"
    assert "unspecified" in beam.render_section_html(beam.check_section(old.member))


@pytest.mark.parametrize(
    "span,expected", [(1555.799, 12), (1555.8, 13), (1555.801, 13)]
)
def test_decimal_pitch_on_inclusive_schedule_boundary(examples, span, expected):
    demo, _ = examples
    member = demo.section(8, 16).model_copy(update={"link_spacing_mm": 123.4})
    takeoff = beam.StraightBeam.from_section(member, span_mm=span).measure(
        project_basis_id="teaching",
        criteria_revision_id="criteria",
        topology_revision_id="revision",
        physical_span_id="AB",
        stock=demo.construction.CuttingStockPolicy("stock", "r1", (12000,), 3, 500),
        first_link_mm=75,
        link_centreline_radius_mm=16,
        rates=(demo.teaching_rates(),),
    )
    assert takeoff.bbs.outputs["bbs"]["link_zones"][0]["count"] == expected
    loop = 2 * (850 - 4 * 38) + (2 * math.pi - 8) * 16
    kg = (
        7850e-9
        * math.pi
        / 4
        * (span * (3 * 16**2 + 4 * 12**2) + expected * loop * 8**2)
    )
    assert takeoff.quantities.outputs["quantities"][
        "steel_scheduled_mass_kg"
    ] == pytest.approx(kg)
    assert (
        takeoff.prices[0].outputs["cost"]["quantity_result_id"]
        == takeoff.quantities.result_id
    )


@pytest.mark.parametrize(
    "moment,shear,expected", [(70, 50, "HOLD"), (170, 50, "FAIL"), (70, -310, "FAIL")]
)
def test_unsupported_torque_keeps_signed_independent_failures(
    examples, moment, shear, expected
):
    demo, _ = examples
    p = demo.section(8, 16).model_dump(mode="json")
    p["actions"][0].update(mu_knm=moment, vu_kn=shear, tu_knm=-1)
    result = beam.check_section(beam.load_section(p))
    view = summarize(result)
    assert view.status == result.rows[0].section_status == expected
    assert view.open_checks == ("actions.A",)
    assert ("actions.A" in view.failed_checks) == (expected == "FAIL")
    assert view.checks[0].shear_kn == shear
    assert view.checks[0].shear_utilization == pytest.approx(
        abs(shear) / 179.63521813023
    )
    assert "BEAM_ACTION_SCOPE_HELD" in beam.render_section_html(result)


@pytest.mark.parametrize("depth,status", [(750, "PASS"), (751, "HOLD")])
def test_rectangular_cut_requires_missing_web_face_evidence(examples, depth, status):
    demo, _ = examples
    p = demo.section(8, 16).model_dump(mode="json")
    p["depth_mm"] = depth
    for bar in p["bars"]:
        if bar["face"] == "bottom":
            bar["y_from_top_mm"] = depth - 48
    result = beam.check_section(beam.load_section(p))
    assert result.ultimate_status == status
    if depth > 750:
        assert "BEAM.SIDE_FACE_REINFORCEMENT_HELD" in beam.render_section_html(result)


def test_invalid_nested_edits_cannot_bypass_the_public_boundary(examples):
    demo, _ = examples
    original = demo.section(8, 16)
    a, b = original.actions
    for edit in (
        {"link_spacing_mm": 7},
        {"actions": (a, b.model_copy(update={"row_id": "A"}))},
        {"actions": (a.model_copy(update={"axial_kn": -230}), b)},
    ):
        invalid = original.model_copy(update=edit)
        with pytest.raises(beam.InputContractError):
            beam.check_section(invalid)
        with pytest.raises(beam.InputContractError):
            beam.StraightBeam.from_section(invalid, span_mm=6000)
        with pytest.raises(beam.InputContractError):
            beam.check_instantaneous_service(
                demo.service(original).model_copy(update={"member": invalid})
            )


def test_service_source_and_checked_projections(examples):
    demo, _ = examples
    request = demo.service(demo.section(8, 16))
    for invalid in (
        {"span_mm": 1199},
        {
            "service_load": request.service_load.model_copy(
                update={"combination_id": "U2"}
            )
        },
    ):
        result = beam.check_instantaneous_service(request.model_copy(update=invalid))
        assert (
            result.engineering_status == "HOLD"
            and result.calculation["instantaneous"] is None
        )
    service = beam.check_instantaneous_service(request)
    strength = beam.check_section(request.member)
    assert [c.value for c in summarize(service).checks] == pytest.approx(
        [13.623549675, 0.298288945]
    )
    html = beam.render_instantaneous_service_html(service)
    assert "Crack limit 0.3 mm" in html and "297.148" in html
    for altered in (
        replace(strength, ultimate_status="FAIL"),
        replace(strength, rows=strength.rows[:1]),
    ):
        assert summarize(altered).status == "STALE"
        with pytest.raises(beam.InputContractError):
            beam.render_section_html(altered)
    service.calculation["instantaneous"]["deflection_mm"] = 99
    strength.flexural_sections["bottom"].outputs["capacity_knm"] = 999
    assert summarize(service).status == summarize(strength).status == "STALE"
    assert service.to_dict()["envelope"]["freshness_status"] == "STALE"
    with pytest.raises(beam.InputContractError):
        beam.render_instantaneous_service_html(service)
    with pytest.raises(beam.InputContractError):
        strength.to_dict()


@pytest.mark.parametrize(
    "peak,limit,expected",
    [(399.99, 24, "FAIL"), (400.01, 24, "HOLD"), (410, 15, "FAIL")],
)
def test_outer_layer_controls_annex_f_and_independent_deflection_survives(
    examples, peak, limit, expected
):
    demo, _ = examples
    p = demo.service(demo.section(8, 16)).model_dump(mode="json")
    bars = p["member"]["bars"]
    for a, b in zip(bars[3:5], bars[5:], strict=True):
        b.update(x_from_left_mm=a["x_from_left_mm"], y_from_top_mm=402, layer=2)
    # Cracked transformed section with 3 x 16 at 50 and two pairs of
    # 12 at 402 and 502. Solve the first moment with n=8 and n-1=7.
    x, inertia = 87.8629591460255, 562809572.4417466
    p["service_load"]["uniform_load_kn_per_m"] = peak * inertia / ((502 - x) * 6000**2)
    p["instantaneous_deflection_limit_mm"] = limit
    result = beam.check_instantaneous_service(beam.load_instantaneous_service(p))
    section = result.calculation["instantaneous"]["sections"][0]
    assert section["neutral_axis_mm"] == pytest.approx(x)
    assert section["cracked_inertia_mm4"] == pytest.approx(inertia)
    assert peak * (452 - x) / (502 - x) < 400
    assert result.engineering_status == expected
    crack = section["crack"]
    assert crack["engineering"] == ("fail" if peak < 400 else "not_evaluated")
    if peak > 400:
        assert "BEAM.SERVICE_CRACK_HELD" in {issue.code for issue in result.issues}
        assert "calculated_crack_width_mm" not in crack["outputs"]
        assert "HOLD" in beam.render_instantaneous_service_html(result)
    if limit == 15:
        assert "instantaneous.deflection" in summarize(result).failed_checks


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("case", ["M+", "M-", "V", "deflection", "crack"])
def test_decisions_cross_unrounded_limits(examples, case, sign):
    # Independent net bar equilibrium, Table 19, and transformed Icr.
    demo, _ = examples
    p = demo.service(demo.section(8, 16)).model_dump(mode="json")
    a, b = p["member"]["actions"]
    if case == "M+":
        a["mu_knm"] = 92.91026044608 + sign * 1e-6
    elif case == "M-":
        b["mu_knm"] = -(122.14846101225 + sign * 1e-6)
    elif case == "V":
        a["vu_kn"] = -(179.63521813023 + sign * 1e-6)
    elif case == "deflection":
        p["instantaneous_deflection_limit_mm"] = 13.62354967456 - sign * 1e-7
    else:
        p["crack_width_limit_mm"] = 0.29828894459 - sign * 1e-8
    request = beam.load_instantaneous_service(p)
    service = beam.check_instantaneous_service(request)
    strength = beam.check_section(request.member)
    sls = case in {"deflection", "crack"}
    assert summarize(service).status == ("FAIL" if sign > 0 and sls else "PASS")
    assert summarize(strength).status == ("FAIL" if sign > 0 and not sls else "PASS")


def test_legacy_torsion_assumption_survives_copy_save_and_recheck(examples):
    demo, _ = examples
    explicit = demo.section(8, 16)
    payload = explicit.model_dump(mode="json")
    del payload["actions"][0]["tu_knm"]
    omitted = beam.load_section(payload)
    saved = omitted.model_dump_json()
    implicit = beam.check_section(omitted)
    measured = beam.check_section(explicit)
    assert implicit.ultimate_status == measured.ultimate_status == "PASS"
    assert (
        implicit.result_envelope.result_identity.input_hash
        != measured.result_envelope.result_identity.input_hash
    )
    for loaded in (
        beam.load_section(saved),
        beam.load_section(omitted.model_copy(deep=True)),
    ):
        assert "tu_knm" not in loaded.model_dump()["actions"][0]
        assert loaded.actions[0].tu_knm == 0
        assert loaded.actions[0].supplied_torsion_knm is None
        assert beam.check_section(loaded).to_dict() == implicit.to_dict()
        assert summarize(measured, current_request=loaded).status == "STALE"
    assert summarize(implicit, current_request=explicit).status == "STALE"
    assert summarize(implicit).checks[0].torsion_knm is None
    assert summarize(measured).checks[0].torsion_knm == 0
    assert [row["torsion_basis"] for row in implicit.to_dict()["rows"]] == [
        "assumed_zero",
        "supplied",
    ]
    assert "Assumed zero (omitted)" in beam.render_section_html(implicit)
    assert "Assumed zero (omitted)" not in beam.render_section_html(measured)
    assert "tu_knm" not in demo.service(omitted).model_dump()["member"]["actions"][0]
    service = beam.check_instantaneous_service(demo.service(omitted))
    assert summarize(service, current_request=demo.service(explicit)).status == "STALE"
    a, b = omitted.actions
    restored = omitted.model_copy(
        update={"actions": (a.model_copy(update={"tu_knm": 0}), b)}
    )
    assert beam.check_section(restored).to_dict() == measured.to_dict()
    for invalid in (None, False, "0"):
        payload["actions"][0]["tu_knm"] = invalid
        with pytest.raises(beam.InputContractError):
            beam.load_section(payload)
