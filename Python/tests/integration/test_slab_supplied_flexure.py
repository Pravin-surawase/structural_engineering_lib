"""IS 456 Cl. 38.1(f) and Figs 22/23. Tested forces use N and moments use kN m/m.

The physical tension law uses fy / 1.15. The sizing approximation 0.87 fy
does not establish ductility. No compression steel or axial force is assumed.
"""

import itertools
import json
import math
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.codes.is456.slab import SlabContractError
from structural_lib.codes.is456.slab.one_way_detailing import (
    check_simply_supported_one_way_slab_detailing,
)
from structural_lib.design import summarize
from structural_lib.design.is456 import slab
from structural_lib.services.slab_api import design_one_way_slab_is456

INPUTS = {
    case["journey_id"]: case["request"]
    for case in json.loads(
        (
            Path(__file__).parents[1]
            / "data/benchmark_vectors/family_review_inputs.json"
        ).read_text(encoding="utf-8")
    )["cases"]
}


def _strip(spacing, **changes):
    args = {
        "bars": slab.ProvidedSlabBars(12, spacing),
        "thickness_mm": 150,
        "clear_cover_mm": 20,
        "fck_n_per_mm2": 20,
        "fy_n_per_mm2": 500,
        "moment_knm_per_m": 9.8,
    }
    return slab.check_strip(**{**args, **changes})


@pytest.mark.parametrize(
    "pitch, x, stress, equilibrium, ductile",
    [
        (100, 66.2550515617, 421.792758434, 45.8779608974, False),
        (125, 54.6363939755, 434.782608696, 39.7523226244, True),
    ],
)
def test_equilibrium_against_independent_strain_roots(
    pitch, x, stress, equilibrium, ductile
):
    # Eliminate x between equilibrium and compatibility. On each linear
    # segment of Fig 23 solve (m*eps + c)(eps + .0035) = .0035*.36*fck*b*d/As.
    for sign, face in [(1, "bottom"), (-1, "top")]:
        r = _strip(pitch, moment_knm_per_m=sign * 9.8)
        assert r.tension_face == face and r.effective_depth_mm == 124
        assert r.neutral_axis_mm == pytest.approx(x, abs=1e-8)
        assert r.tension_strain == pytest.approx(0.0035 * (124 / x - 1), abs=1e-11)
        assert r.limiting_neutral_axis_mm == pytest.approx(56.5552407932)
        assert r.steel_stress_n_per_mm2 == pytest.approx(stress, abs=1e-7)
        assert r.equilibrium_moment_knm_per_m == pytest.approx(equilibrium, abs=1e-7)
        assert r.strain_passed is ductile
        assert r.is_adequate is ductile
        if ductile:
            assert r.resistance_knm_per_m == r.equilibrium_moment_knm_per_m
        else:
            assert r.resistance_knm_per_m is None and r.moment_passed is None


@pytest.mark.parametrize("grade", [250, 415, 500])
def test_limiting_strain_equality_and_both_sides(grade):
    x = 124 * 0.0035 / (0.0055 + grade / 230000)
    area = 0.36 * 20 * 1000 * x / (grade / 1.15)
    pitch = math.pi * 36 * 1000 / area
    for factor, passed in [(1 - 1e-6, False), (1, True), (1 + 1e-6, True)]:
        assert _strip(pitch * factor, fy_n_per_mm2=grade).strain_passed is passed


@pytest.mark.parametrize("kind", ["one_way", "continuous_one_way", "two_way"])
def test_72_saved_layouts_per_family(kind):
    key = "is456.slab." + kind.replace("_", "-") + "/v1"
    failed = 0
    for fc, fy, dia, pitch in itertools.product(
        (20, 25, 30), (415, 500), (10, 12, 16), (100, 125, 200, 250)
    ):
        payload = deepcopy(INPUTS[key])
        payload["materials"].update(fck_nmm2=fc, fy_nmm2=fy)
        geometry, bars = payload["geometry"], payload["reinforcement"]
        if kind == "one_way":
            d, m = 130 - dia / 2, 10 * 2.8**2 / 8
            geometry.update(short_effective_span_mm=2800, effective_depth_mm=d)
            bars.update(main_bar_diameter_mm=dia, main_bar_spacing_mm=pitch)
        elif kind == "continuous_one_way":
            d, m = 130, (7.5 / 12 + 2.5 / 10) * 3**2
            bars.update(positive_bar_diameter_mm=dia, positive_bar_spacing_mm=pitch)
        else:
            d, m = 140 - dia / 2, 12.3025
            geometry.update(
                x_effective_span_mm=3500,
                y_effective_span_mm=5000,
                d_x_mm=d,
                d_y_mm=d - (dia + 12) / 2,
                x_max_edge="discontinuous",
                y_max_edge="discontinuous",
                corner_lift_condition="free_to_lift",
            )
            payload["actions"]["factored_area_load_kn_per_m2"] = 10
            bars.update(
                x_positive_bar_diameter_mm=dia,
                x_positive_bar_spacing_mm=pitch,
                y_positive_bar_diameter_mm=12,
                y_positive_bar_spacing_mm=200,
            )
        request = getattr(slab, "load_" + kind + "_json")(json.dumps(payload))
        result = getattr(slab, "design_" + kind)(request)
        calc = result.calculation
        if kind == "one_way":
            actual = calc.reinforcement.detailing.supplied_flexure
        elif kind == "continuous_one_way":
            actual = calc.positive_reinforcement.supplied_flexure
            assert calc.negative_reinforcement.supplied_flexure.tension_face == "top"
            assert calc.distribution_reinforcement.supplied_flexure is None
        else:
            actual = calc.panel.x_positive.reinforcement.supplied_flexure
            assert (
                calc.panel.y_positive.reinforcement.supplied_flexure.effective_depth_mm
                == geometry["d_y_mm"]
            )
            assert calc.panel.x_negative.reinforcement.supplied_flexure is None
        assert actual.moment_knm_per_m == pytest.approx(m)
        area = math.pi * dia**2 * 250 / pitch
        xlim = 0.0035 * d / (0.0055 + fy / 230000)
        permissible = area * (fy / 1.15) <= 0.36 * fc * 1000 * xlim
        assert actual.strain_passed is permissible
        assert actual.is_adequate is permissible
        assert result.engineering_status.value == ("PASS" if permissible else "FAIL")
        failed += not permissible
        concrete = 0.36 * fc * 1000 * actual.neutral_axis_mm
        assert area * actual.steel_stress_n_per_mm2 == pytest.approx(concrete, abs=1e-5)
        assert concrete * (d - 0.42 * actual.neutral_axis_mm) / 1e6 == pytest.approx(
            actual.equilibrium_moment_knm_per_m, abs=1e-8
        )
    assert failed == 13


@pytest.mark.parametrize("width", [500, 1000, 1500])
def test_strip_width_and_stale_sizing(width):
    design = design_one_way_slab_is456(
        short_effective_span_mm=2800,
        long_effective_span_mm=7500,
        strip_width_mm=width,
        thickness_mm=150,
        d_mm=124,
        factored_area_load_kn_per_m2=10,
        fck_n_per_mm2=20,
        fy_n_per_mm2=500,
        main_bar_diameter_mm=12,
        main_bar_spacing_mm=100,
        distribution_bar_diameter_mm=8,
        distribution_bar_spacing_mm=250,
    )
    detail = design.detailing
    assert detail and detail.result_envelope.engineering_status.value == "FAIL"
    assert detail.supplied_flexure.moment_knm_per_m == pytest.approx(9.8)
    assert detail.main_reinforcement_provided_mm2 == pytest.approx(
        math.pi * 36 * width / 100
    )
    edited = replace(detail.input, main_bar_spacing_mm=125)
    assert check_simply_supported_one_way_slab_detailing(edited).is_detailing_adequate
    for changes in [
        {"ast_required_mm2": 1},
        {"factored_moment_knm": 1},
        {"input": replace(design.flexure.input, d_mm=120)},
    ]:
        stale = replace(design.flexure, **changes)
        with pytest.raises(SlabContractError, match="current sizing inputs"):
            check_simply_supported_one_way_slab_detailing(
                replace(edited, flexure_result=stale)
            )


def test_depth_evidence_strength_and_invalid_layer():
    assert not _strip(125, moment_knm_per_m=40).moment_passed
    assert _strip(125, effective_depth_mm=124).is_adequate
    for invalid in [
        {"effective_depth_mm": 126},
        {"clear_cover_mm": None},
        {"clear_cover_mm": -1},
        {"clear_cover_mm": 145},
        {"moment_knm_per_m": math.nan},
        {"moment_knm_per_m": 0},
        {"fy_n_per_mm2": 600},
        {"fck_n_per_mm2": 1},
        {"thickness_mm": True},
    ]:
        with pytest.raises(SlabContractError):
            _strip(125, **invalid)


@pytest.mark.parametrize("count, resistance", [(33, 25.8015064), (40, 30.6650881)])
def test_g1_y_strips_singly_reinforced_uls_only(count, resistance):
    result = slab.check_strip(
        bars=slab.ProvidedSlabBars(10, 5000 / count),
        thickness_mm=150,
        clear_cover_mm=20,
        fck_n_per_mm2=25,
        fy_n_per_mm2=500,
        moment_knm_per_m=12 * 4**2 / 8,
    )
    assert result.resistance_knm_per_m == pytest.approx(resistance, abs=1e-7)
    assert result.is_adequate


def _placed(kind):
    q = deepcopy(INPUTS["is456.slab." + kind.replace("_", "-") + "/v1"])
    q["materials"].update(fck_nmm2=20, fy_nmm2=500)
    g, r = q["geometry"], q["reinforcement"]
    if kind == "two_way":
        del g["d_x_mm"], g["d_y_mm"]
        g.update(
            x_effective_span_mm=3500,
            y_effective_span_mm=3500,
            x_min_edge="continuous",
            y_min_edge="continuous",
            bar_layout={
                "bottom_clear_cover_mm": 20,
                "bottom_outer_direction": "x",
                "top_clear_cover_mm": 25,
                "top_outer_direction": "y",
            },
        )
        q["actions"]["factored_area_load_kn_per_m2"] = 10
        r.update(
            x_positive_bar_diameter_mm=12,
            x_positive_bar_spacing_mm=125,
            y_positive_bar_diameter_mm=12,
            x_negative_bar_diameter_mm=12,
            x_negative_bar_spacing_mm=125,
        )
    else:
        del g["effective_depth_mm"]
        g["bar_layout"] = {
            "bottom_clear_cover_mm": 20,
            "bottom_outer_direction": "main",
        }
        if kind == "one_way":
            g.update(short_effective_span_mm=2800, strip_width_mm=1250)
            r.update(main_bar_diameter_mm=12, main_bar_spacing_mm=125)
        else:
            g["bar_layout"].update(top_clear_cover_mm=25, top_outer_direction="main")
            r.update(
                positive_bar_diameter_mm=12,
                positive_bar_spacing_mm=125,
                negative_bar_diameter_mm=12,
                negative_bar_spacing_mm=125,
                distribution_bar_diameter_mm=12,
            )
    return q


def _actions(payload):
    q = deepcopy(payload)
    actions = q.pop("actions")
    basis = {"kind": "builtin"}
    if "number_of_spans" in q["geometry"]:
        kind = "continuous_one_way"
        for key in (
            "substantially_uniform_load_acknowledged",
            "redistribution_applied",
        ):
            q[key] = actions.pop(key)
        actions.pop("factored_dead_and_fixed_imposed_load_kn_per_m2")
        basis.update(actions)
    else:
        kind = "two_way_panel"
    return slab.load_action_set(
        dict(
            q,
            kind=kind,
            geometry_revision="G1",
            reinforcement_revision="R1",
            required_row_ids=["U"],
            rows=[
                {
                    "row_id": "U",
                    "factored_area_load_kn_per_m2": 10,
                    "coefficient_basis": basis,
                }
            ],
        )
    )


def test_crossing_and_pitch_at_constant_cover_and_nonunit_strip_width():
    q = _placed("one_way")
    previous = slab.design_one_way(slab.load_one_way(q))
    assert previous.is_ok
    q["geometry"]["bar_layout"]["bottom_outer_direction"] = "distribution"
    request = slab.load_one_way(q)
    assert summarize(previous, current_request=request).status == "STALE"
    result = slab.design_one_way(request)
    c = result.calculation
    cut = c.reinforcement.detailing.supplied_flexure
    assert cut == _strip(
        125, crossing_diameter_mm=8, moment_knm_per_m=cut.moment_knm_per_m
    )
    assert cut.moment_knm_per_m == pytest.approx(9.8)
    assert cut.effective_depth_mm == 116
    assert cut.neutral_axis_mm == pytest.approx(54.3689773725, abs=1e-7)
    assert cut.resistance_knm_per_m is None
    assert c.serviceability.actual_span_depth_ratio == pytest.approx(2800 / 116)
    assert not c.serviceability.is_satisfied
    assert summarize(result).checks[0].width_mm == 1250
    q["reinforcement"]["main_bar_spacing_mm"] = 200
    changed = slab.design_one_way(slab.load_one_way(q)).calculation
    assert changed.reinforcement.detailing.supplied_flexure.strain_passed
    assert not changed.serviceability.is_satisfied
    q["reinforcement"]["main_bar_diameter_mm"] = 10
    assert (
        slab.design_one_way(
            slab.load_one_way(q)
        ).calculation.reinforcement.detailing.supplied_flexure.effective_depth_mm
        == 117
    )


def test_continuous_top_only_reversal_propagates_to_strength_and_rows():
    q = _placed("continuous_one_way")
    first = slab.design_continuous_one_way(slab.load_continuous_one_way(q))
    initial = slab.check_action_set(_actions(q))
    assert first.is_ok and initial.is_ok
    q["geometry"]["bar_layout"]["top_outer_direction"] = "distribution"
    request = slab.load_continuous_one_way_json(json.dumps(q))
    result = slab.design_continuous_one_way(request)
    rows = _actions(q)
    action = slab.check_action_set(rows)
    assert summarize(initial, current_request=rows).status == "STALE"
    assert summarize(first, current_request=request).status == "STALE"
    assert (
        slab.design_continuous_one_way(
            slab.load_continuous_one_way_json(request.model_dump_json())
        ).to_dict()
        == result.to_dict()
    )
    c = result.calculation
    assert c == action.calculation.rows["U"].owner_result
    # The local bottom row is unchanged. Its gap to the upper parallel
    # layer reduces by exactly one distribution diameter when the top flips.
    before = first.calculation.positive_reinforcement
    after = c.positive_reinforcement
    assert before.clearances[-1].available_mm == 91
    assert after.clearances[-1].available_mm == 79
    assert after == replace(
        before, clearances=(*before.clearances[:-1], after.clearances[-1])
    )
    assert (
        c.flexure.negative_support.ast_required_mm2_per_m
        > first.calculation.flexure.negative_support.ast_required_mm2_per_m
    )
    assert c.shear.tau_v_n_per_mm2 == pytest.approx(12.375 / 117)
    assert c.serviceability.actual_span_depth_ratio == pytest.approx(3000 / 134)
    top = c.negative_reinforcement.supplied_flexure
    assert top.tension_face == "top" and top.moment_knm_per_m == pytest.approx(-9.25)
    assert top.effective_depth_mm == 117
    assert top.neutral_axis_mm == pytest.approx(54.4396993335, abs=1e-7)
    assert top.steel_stress_n_per_mm2 == pytest.approx(433.2173624682, abs=1e-7)
    assert top.tension_strain == pytest.approx(0.004022084159417, abs=1e-11)
    assert top.resistance_knm_per_m is None
    assert result.engineering_status == action.engineering_status == "FAIL"
    checks = {v.check: v for v in summarize(action).checks}
    strain = checks["U.negative_support.supplied_strain"]
    assert (strain.status, strain.face, strain.width_mm, strain.effective_depth_mm) == (
        "FAIL",
        "top",
        1000,
        117,
    )
    assert (
        strain.value == top.tension_strain
        and strain.limit == top.minimum_tension_strain
    )
    assert checks["U.negative_support.supplied_resistance"].status == "HOLD"
    q["reinforcement"]["distribution_bar_diameter_mm"] = 8
    repaired = slab.design_continuous_one_way(slab.load_continuous_one_way(q))
    assert (
        repaired.calculation.negative_reinforcement.supplied_flexure.effective_depth_mm
        == 121
    )
    assert repaired.is_ok


def test_independent_orders_both_panel_faces_and_signed_action_limits():
    q = _placed("two_way")
    for bottom, top, depths in (
        ("x", "y", (134, 121, 122, 131)),
        ("y", "x", (122, 129, 134, 119)),
    ):
        q["geometry"]["bar_layout"].update(
            bottom_outer_direction=bottom, top_outer_direction=top
        )
        single = slab.design_two_way(slab.load_two_way(q))
        result = slab.check_action_set(_actions(q))
        row = result.calculation.rows["U"]
        assert row.owner_result == single.calculation
        panel = single.calculation.panel
        for key, d in zip(
            ("x_positive", "x_negative", "y_positive", "y_negative"),
            depths,
            strict=True,
        ):
            region = getattr(panel, key)
            cut = region.reinforcement.supplied_flexure
            assert cut.effective_depth_mm == d
            assert cut.moment_knm_per_m == pytest.approx(
                -3.92 if "negative" in key else 2.94
            )
            assert row.signed_moments_knm_per_m[key] == cut.moment_knm_per_m
            assert cut.neutral_axis_mm == pytest.approx(
                cut.provided_mm2_per_m * 500 / 1.15 / 7200, abs=1e-7
            )
            assert cut.tension_strain == pytest.approx(
                0.0035 * (d / cut.neutral_axis_mm - 1)
            )
            assert row.checks[key + ".section_flexure"].limit == pytest.approx(
                0.36 * 20 * 0.46 * d * (d - 0.42 * 0.46 * d) / 1000
            )
        assert panel.shear.tau_v_n_per_mm2 == pytest.approx(17.5 / min(depths))
        assert (
            single.calculation.serviceability.actual_span_depth_ratio
            == pytest.approx(3500 / 122)
        )
    del q["reinforcement"]["y_negative_bar_spacing_mm"]
    with pytest.raises(slab.InputContractError):
        _actions(q)


def test_placed_requests_do_not_guess_or_override_missing_or_conflicting_data():
    q = _placed("continuous_one_way")
    g = q["geometry"]
    for edit in ({"effective_depth_mm": 130}, {"thickness_mm": 90}):
        with pytest.raises(slab.InputContractError):
            slab.design_continuous_one_way(
                slab.load_continuous_one_way({**q, "geometry": {**g, **edit}})
            )
    for choice in ("x", None):
        g["bar_layout"]["top_outer_direction"] = choice
        with pytest.raises(slab.InputContractError):
            _actions(q)
    del g["bar_layout"]["top_outer_direction"]
    with pytest.raises(slab.InputContractError):
        slab.load_continuous_one_way(q)
    for edit in (
        {"effective_depth_mm": 124},
        {"clear_cover_mm": None},
        {"crossing_diameter_mm": -8},
    ):
        with pytest.raises(SlabContractError):
            _strip(125, **{"crossing_diameter_mm": 8, **edit})


@pytest.mark.parametrize("kind", ["one_way", "continuous_one_way"])
@pytest.mark.parametrize("outer,main_depth", [("main", 56), ("distribution", 48)])
def test_distribution_pitch_preserves_both_placed_depths(kind, outer, main_depth):
    # 80 mm slab, 20 mm cover, touching Ø8 rows. Retain the shallower
    # 5d cap for distribution in both orders without changing main d.
    q = _placed(kind)
    q["materials"]["fy_nmm2"] = 415
    g, r = q["geometry"], q["reinforcement"]
    g.update(short_effective_span_mm=950, long_effective_span_mm=2600, thickness_mm=80)
    g["bar_layout"].update(bottom_outer_direction=outer)
    if kind == "continuous_one_way":
        # Use 13 mm on the other face to isolate the 5d limit. The original
        # 20/20 arrangement has an independent 8 mm parallel gap failure.
        g["bar_layout"].update(top_clear_cover_mm=13, top_outer_direction=outer)
    for row in (["main"] if kind == "one_way" else ["positive", "negative"]):
        r[row + "_bar_diameter_mm"] = 8
        r[row + "_bar_spacing_mm"] = 140
    r["distribution_bar_diameter_mm"] = 8
    for pitch, expected in [(240, "PASS"), (240.00001, "FAIL")]:
        r["distribution_bar_spacing_mm"] = pitch
        request = getattr(slab, "load_" + kind + "_json")(json.dumps(q))
        result = getattr(slab, "design_" + kind)(request)
        assert result.engineering_status == expected
        assert summarize(result, current_request=request).status == expected
        c = result.calculation
        assert c.serviceability.actual_span_depth_ratio == pytest.approx(
            950 / main_depth
        )
        if kind == "one_way":
            detail = c.reinforcement.detailing
            assert detail.input.d_distribution_mm == 104 - main_depth
            assert detail.maximum_distribution_spacing_mm == 240
            assert detail.supplied_flexure.effective_depth_mm == main_depth
            assert c.shear.tau_v_n_per_mm2 == pytest.approx(4.75 / main_depth)
        else:
            assert c.distribution_reinforcement.maximum_spacing_mm == 240
            assert slab.check_action_set(_actions(q)).engineering_status == expected


def test_one_way_declared_distribution_bars_cannot_overlap():
    q = deepcopy(INPUTS["is456.slab.one-way/v1"])
    q["reinforcement"].update(
        distribution_bar_diameter_mm=8, distribution_bar_spacing_mm=4
    )
    with pytest.raises(slab.InputContractError, match="overlap"):
        slab.design_one_way(slab.load_one_way(q))


def test_basic_long_span_limit_and_separate_explicit_reviewed_limit():
    q = deepcopy(INPUTS["is456.slab.one-way/v1"])
    q["geometry"].update(
        short_effective_span_mm=11000,
        long_effective_span_mm=24000,
        thickness_mm=600,
        effective_depth_mm=560,
    )
    q["actions"]["factored_area_load_kn_per_m2"] = 4
    q["serviceability_evidence"].update(
        reviewed_base_span_depth_limit=20, reviewed_aggregate_modification_factor=1
    )
    c = slab.design_one_way(slab.load_one_way(q)).calculation
    assert c.reinforcement.detailing.basic_span_to_depth_limit == pytest.approx(
        200 / 11
    )
    assert c.reinforcement.detailing.serviceability_escalation
    assert c.serviceability.reviewed_modified_span_depth_limit == 20


@pytest.mark.parametrize("width", [500, 1250])
@pytest.mark.parametrize("kind", ["one_way", "continuous_one_way"])
def test_overload_preserves_physical_width_and_per_metre_cuts(kind, width):
    q = _placed(kind)
    q["geometry"]["strip_width_mm"] = width
    if kind == "one_way":
        q["actions"]["factored_area_load_kn_per_m2"] = 125
        result = slab.design_one_way(slab.load_one_way(q))
        # q L²/8
        moments = [122.5]
    else:
        q["actions"]["factored_dead_and_fixed_imposed_load_kn_per_m2"] = 122.5
        result = slab.design_continuous_one_way(slab.load_continuous_one_way(q))
        # 3 m span, 122.5 fixed and 2.5 movable, both factored in kN/m²
        moments = [94.125, -112.75]
    total, *checks = summarize(result).checks
    assert total.status == "FAIL"
    assert total.width_mm == width and total.unit == "kN·m"
    assert total.value == pytest.approx(moments[-1] * width / 1000)
    cuts = [check for check in checks if check.check.endswith(".supplied")]
    assert [check.value for check in cuts] == pytest.approx(moments)
    assert all(c.width_mm == width and c.unit == "kN·m/m" for c in cuts)


def test_sl01_original_180_layouts_replay_after_saving():
    # B01. The bending and service checks all pass. Separate-bar spacing
    # and the main centroid limit are independent of the steel area.
    q = deepcopy(INPUTS["is456.slab.one-way/v1"])
    q["geometry"].update(
        short_effective_span_mm=3000,
        long_effective_span_mm=7500,
        thickness_mm=150,
        strip_width_mm=1000,
    )
    q["materials"].update(fck_nmm2=20, fy_nmm2=415)
    q["actions"]["factored_area_load_kn_per_m2"] = 10
    q["serviceability_evidence"].update(
        reviewed_base_span_depth_limit=20,
        reviewed_aggregate_modification_factor=1.2,
    )
    counts = {"PASS": 0, "FAIL": 0, "INVALID": 0}
    for d, phi, pitch in itertools.product(
        (125, 130, 135, 136, 140, 144),
        (8, 10, 12),
        (6, 8, 10, 15, 20, 25, 35, 150, 250, 300),
    ):
        q["geometry"]["effective_depth_mm"] = d
        q["reinforcement"].update(
            main_bar_diameter_mm=10,
            main_bar_spacing_mm=250,
            distribution_bar_diameter_mm=phi,
            distribution_bar_spacing_mm=pitch,
        )
        req = slab.load_one_way_json(json.dumps(q))
        if pitch < phi:
            with pytest.raises(slab.InputContractError, match="overlap"):
                slab.design_one_way(req)
            counts["INVALID"] += 1
            continue
        out = slab.design_one_way(req)
        c = out.calculation
        detail = c.reinforcement.detailing
        assert detail.supplied_flexure.is_adequate
        assert (
            c.serviceability.is_satisfied
            and c.shear.is_safe_without_shear_reinforcement
        )
        if d == 125:
            assert c.reinforcement.flexure.ast_required_mm2 == pytest.approx(
                260.7266304, abs=1e-7
            )
            assert detail.supplied_flexure.resistance_knm_per_m == pytest.approx(
                13.42156369, abs=1e-8
            )
        expected = set()
        if d > 135:
            expected.add("P8-MAIN-COVER-01")
        if pitch < 2 * phi:
            expected.add("P8-DIST-CLEAR-SPACING-01")
        if phi == 8 and pitch == 300:
            expected.add("P8-DIST-STEEL-01")
        view = summarize(out)
        assert set(view.failed_checks) == expected
        assert view.status == ("FAIL" if expected else "PASS")
        counts[view.status] += 1
    assert counts == {"PASS": 48, "FAIL": 96, "INVALID": 36}


@pytest.mark.parametrize("delta", [-0.001, 0, 0.001])
@pytest.mark.parametrize("role,phi", [("main", 10), ("distribution", 8)])
def test_sl01_crossing_contact_distinct_from_parallel_rows_and_cover(delta, role, phi):
    q = _placed("one_way")
    q["geometry"]["bar_layout"].update(
        bottom_outer_direction=role, bottom_clear_cover_mm=phi + delta
    )
    q["reinforcement"].update(main_bar_diameter_mm=10, distribution_bar_diameter_mm=8)
    q["reinforcement"][role + "_bar_spacing_mm"] = 2 * phi + delta
    out = slab.design_one_way(slab.load_one_way(q))
    detail = out.calculation.reinforcement.detailing
    checks = {c.check_id: c for c in detail.governing_checks}
    for key in ("COVER", "CLEAR-SPACING"):
        check = checks[f"P8-{role[:4].upper()}-{key}-01"]
        assert check.actual == pytest.approx(phi + delta)
        assert check.limit == phi and check.passed == (delta >= 0)
    assert abs(
        detail.input.d_distribution_mm - detail.supplied_flexure.effective_depth_mm
    ) == pytest.approx(9)


@pytest.mark.parametrize("top_cover", [20, 13.001, 13, 12.999])
@pytest.mark.parametrize(
    "outer,inner", [("main", "distribution"), ("distribution", "positive_midspan")]
)
def test_parallel_gap_is_measured_between_same_direction_surfaces(
    top_cover, outer, inner
):
    q = _placed("continuous_one_way")
    g, r = q["geometry"], q["reinforcement"]
    g.update(short_effective_span_mm=950, long_effective_span_mm=2600, thickness_mm=80)
    g["bar_layout"].update(
        top_clear_cover_mm=top_cover,
        top_outer_direction=outer,
        bottom_outer_direction=outer,
    )
    q["materials"]["fy_nmm2"] = 415
    for name in ("positive", "negative", "distribution"):
        r[name + "_bar_diameter_mm"] = 8
        r[name + "_bar_spacing_mm"] = 140
    expected = "PASS" if top_cover <= 13 else "FAIL"
    single = slab.design_continuous_one_way(slab.load_continuous_one_way(q))
    out = slab.check_action_set(_actions(q))
    assert single.engineering_status == out.engineering_status == expected
    view = summarize(out)
    c = next(check for check in view.checks if check.check == f"U.{inner}.parallel_gap")
    assert c.status == expected and c.unit == "mm" and c.limit == 15
    assert c.value == pytest.approx(80 - 20 - 4 * 8 - top_cover)


def test_continuous_distribution_cover_checks_both_faces_even_when_depth_cap_governs_elsewhere():
    q = _placed("continuous_one_way")
    q["geometry"]["bar_layout"].update(
        top_outer_direction="distribution", top_clear_cover_mm=11
    )
    out = slab.design_continuous_one_way(slab.load_continuous_one_way(q))
    assert "continuous_distribution.cover" in summarize(out).failed_checks
    check = (
        slab.check_action_set(_actions(q))
        .calculation.rows["U"]
        .checks["distribution.cover"]
    )
    assert (check.status, check.demand, check.limit) == ("FAIL", 12, 11)
