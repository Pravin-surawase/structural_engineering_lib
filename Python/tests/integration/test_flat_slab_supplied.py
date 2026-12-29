"""FS1. Original 3 x 3 x 7 experiment and independently frozen strip solutions."""

import json
import math
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.design import summarize
from structural_lib.design.is456 import flat_slab as fs

SOURCE = next(
    item["request"]
    for item in json.loads(
        (
            Path(__file__).parents[1]
            / "data/benchmark_vectors/family_review_inputs.json"
        ).read_text(encoding="utf-8")
    )["cases"]
    if item["journey_id"] == "is456.flat-slab.regular-interior/v1"
)

# Independent strain-coordinate secant solutions in mm. Per (diameter,pitch)
# the entries represent declared d, X outer and Y outer. See FS1 evidence.
X_MM = {
    (12, 50): (91.060656626, 77.149793988, 78.166373762),
    (12, 60): (75.883880521, 62.541317484, 64.673895442),
    (12, 75): (60.707104417, 48.776647983, 52.595545978),
    (12, 80): (56.912910391, 45.815634821, 49.743372734),
    (12, 100): (45.530328313, 37.464406995, 41.684057318),
    (12, 120): (37.941940261, 32.425495316, 36.785667293),
    (12, 150): (30.353552209, 27.882552918, 32.397865654),
    (16, 50): (148.106150784, 143.266209573, 141.407066129),
    (16, 60): (131.622392228, 120.364502793, 120.434697222),
    (16, 75): (107.923741186, 93.701569829, 94.324186111),
    (16, 80): (101.178507362, 87.066908496, 87.825044804),
    (16, 100): (80.942805890, 67.344717479, 68.897852430),
    (16, 120): (67.452338241, 54.682305751, 57.841773546),
    (16, 150): (53.961870593, 43.569564089, 47.579149399),
    (20, 50): (174.892042988, 182.021789501, 175.809948066),
    (20, 60): (167.413597257, 169.145123659, 165.234294083),
    (20, 75): (151.857956813, 147.299053443, 145.125049996),
    (20, 80): (145.975109056, 139.978224438, 138.648697948),
    (20, 100): (124.531196807, 112.013743531, 112.492049066),
    (20, 120): (105.394278502, 91.211717113, 91.883074715),
    (20, 150): (84.315422802, 70.568908197, 71.931200862),
}


def _request(span=5000, diameter=16, pitch=60, outer="x"):
    q = deepcopy(SOURCE)
    q["geometry_topology"].update(
        centre_to_centre_span_x_mm=span,
        centre_to_centre_span_y_mm=span,
        conservative_effective_depth_mm=250,
    )
    q["actions"]["factored_support_reaction_kn"] = 19.5 * (span / 1000) ** 2
    m = q["materials_reinforcement"]
    m["x"]["column_strip_negative_bars"].update(diameter_mm=diameter, spacing_mm=pitch)
    if outer:
        m["bar_layout"] = {
            "top_clear_cover_mm": 20,
            "bottom_clear_cover_mm": 20,
            "top_outer_direction": outer,
            "bottom_outer_direction": outer,
            "bottom_development_and_restraint_reference": "FS1-SYNTHETIC-CONTINUOUS-BOTTOM",
        }
    return q


@pytest.mark.parametrize("span", [5000, 5500, 5800])
def test_both_faces_both_axes_and_independent_neutral_axes(span):
    m0 = 19.5 * span * (span - 500) ** 2 / 8e9
    width = span / 2
    minimum = 0.002 + 500 / 230000
    for index, outer in enumerate((None, "x", "y")):
        results = Counter()
        for (dia, pitch), solutions in X_MM.items():
            q = _request(span, dia, pitch, outer)
            result = fs.design(fs.load(q))
            a = result.calculation.reinforcement
            d = 250 if outer is None else 280 - dia / 2 - (12 if outer == "y" else 0)
            limit = 0.0035 * d / (0.0035 + minimum)
            expected = "FAIL" if solutions[index] > limit else "PASS"
            results[expected] += 1
            assert result.engineering_status.value == expected
            assert (
                a.is_span_depth_satisfied
                and result.calculation.punching.is_adequate_without_punching_reinforcement
            )
            top = a.x.column_strip_negative
            assert top.effective_depth_mm == d and top.status == expected
            assert top.provided_check.area_passed and top.provided_check.spacing_passed
            actual = top.provided_check.supplied_flexure
            assert actual.neutral_axis_mm == pytest.approx(
                solutions[index], rel=0, abs=1e-7
            )
            assert actual.limiting_neutral_axis_mm == pytest.approx(limit)
            assert actual.strain_passed == (expected == "PASS")
            assert (actual.resistance_knm_per_m is None) == (expected == "FAIL")
            if outer == "x":
                assert (expected == "FAIL") == (
                    (dia, pitch) in {(16, 50), (20, 50), (20, 60), (20, 75), (20, 80)}
                )
            for axis in (a.x, a.y):
                for r, factor in zip(
                    axis.regions, (-0.4875, 0.21, -0.1625, 0.14), strict=True
                ):
                    z = r.provided_check.supplied_flexure
                    assert r.strip_width_mm == width
                    assert r.signed_moment_knm == pytest.approx(factor * m0)
                    assert z.moment_knm_per_m == pytest.approx(
                        factor * m0 * 1000 / width
                    )
                    assert z.tension_face == ("top" if factor < 0 else "bottom")
                    if r is not top:
                        assert r.is_adequate
                    assert z.tension_strain == pytest.approx(
                        0.0035 * (r.effective_depth_mm / z.neutral_axis_mm - 1)
                    )
                    c = 10800 * z.neutral_axis_mm
                    op = r.opposite_net_force_n_per_m or 0
                    assert (
                        abs(c + op - z.provided_mm2_per_m * z.steel_stress_n_per_mm2)
                        < 1e-5
                    )
                    check = c * (
                        r.effective_depth_mm - 0.42 * z.neutral_axis_mm
                    ) + op * (r.effective_depth_mm - (r.opposite_depth_mm or 0))
                    assert z.equilibrium_moment_knm_per_m == pytest.approx(
                        check / 1e6, abs=1e-7
                    )
        assert results["FAIL"] == (7, 5, 6)[index]


def test_negative_opposite_stress_displacement_and_no_span_credit():
    q = _request()
    res = fs.design(fs.load(q))
    a = res.calculation.reinforcement
    col = a.x.column_strip_negative
    assert col.opposite_depth_mm == 25
    assert col.displaced_concrete_stress_n_per_mm2 == pytest.approx(13.4)
    assert col.opposite_net_force_n_per_m == pytest.approx(157033.875849)
    middle = a.y.middle_strip_negative
    assert middle.opposite_depth_mm == 35 and middle.opposite_strain < 0
    assert middle.displaced_concrete_stress_n_per_mm2 == 0
    assert middle.opposite_net_force_n_per_m == pytest.approx(-103713.160263)
    assert a.y.column_strip_positive.opposite_area_mm2_per_m is None
    saved = res.to_dict()["request"]
    assert fs.design(fs.load_json(json.dumps(saved))).to_dict() == res.to_dict()
    # Toggle just the top mat in a saved request. Bottom positions are unchanged.
    saved["materials_reinforcement"]["bar_layout"]["top_outer_direction"] = "y"
    revised = fs.design(fs.load(saved))
    assert revised.engineering_status.value == "FAIL"
    assert (
        revised.calculation.reinforcement.x.column_strip_negative.opposite_depth_mm
        == 25
    )


@pytest.mark.parametrize("direction", ["x", "y"])
@pytest.mark.parametrize("strip", ["column", "middle"])
@pytest.mark.parametrize("face", ["negative", "positive"])
def test_each_slot_governs_and_takes_its_own_bars(direction, strip, face):
    q = _request(diameter=12, pitch=150)
    slot = f"{strip}_strip_{face}"
    bars = q["materials_reinforcement"][direction][slot + "_bars"]
    bars.update(diameter_mm=20, spacing_mm=50)
    result = fs.design(fs.load(q))
    region = getattr(getattr(result.calculation.reinforcement, direction), slot)
    assert result.engineering_status.value == region.status == "FAIL"
    assert region.provided_check.supplied_flexure.strain_passed is False
    assert region.provided_check.supplied_flexure.resistance_knm_per_m is None
    assert not region.provided_check.is_adequate and not region.is_adequate


def test_missing_evidence_preserves_proven_failures():
    q = _request()
    m = q["materials_reinforcement"]
    del m["bar_layout"]["bottom_development_and_restraint_reference"]
    r = fs.design(fs.load(q))
    assert r.engineering_status.value == "HOLD"
    x = r.calculation.reinforcement.x.column_strip_negative
    held = summarize(r)
    assert not held.eligible and not held.failed_checks
    assert "x.column_strip_negative" in held.open_checks
    rows = [item for item in held.checks if item.unit == "kN·m/m"]
    assert len(rows) == 8 and {item.direction for item in rows} == {"X", "Y"}
    assert {item.face for item in rows} == {"top", "bottom"}
    assert x.opposite_net_force_n_per_m is None
    assert x.provided_check.supplied_flexure.resistance_knm_per_m is None
    m["x"]["column_strip_negative_bars"]["spacing_mm"] = 50
    assert fs.design(fs.load(q)).engineering_status.value == "FAIL"
    m["x"]["column_strip_negative_bars"]["spacing_mm"] = 60
    m["y"]["support_top_extension_from_face_mm"] = 1300
    assert fs.design(fs.load(q)).engineering_status.value == "FAIL"
    m["y"]["support_top_extension_from_face_mm"] = 1650
    m["x"]["column_strip_positive_bars"]["spacing_mm"] = 350
    assert fs.design(fs.load(q)).engineering_status.value == "FAIL"


def test_position_recomputes_reviewed_depths_and_keeps_punching_on_overload():
    q = _request(5800)
    m = q["materials_reinforcement"]
    m["bar_layout"]["top_clear_cover_mm"] = 60
    a = fs.design(fs.load(q)).calculation
    assert a.reinforcement.punching_effective_depth_mm == 218
    assert a.punching.critical_perimeter_mm == 4 * (500 + 218)
    assert a.reinforcement.y_serviceability.actual_span_depth_ratio == pytest.approx(
        5800 / 218
    )
    assert not a.reinforcement.is_span_depth_satisfied
    del m["bar_layout"]["bottom_development_and_restraint_reference"]
    q["actions"].update(
        service_dead_load_kn_per_m2=100.0,
        factored_uniform_load_kn_per_m2=156.0,
        factored_support_reaction_kn=156 * 5.8**2,
    )
    failed = fs.design(fs.load(q)).calculation
    assert (
        failed.status.value == "FAIL"
        and not failed.punching.is_adequate_without_punching_reinforcement
    )
    assert failed.reinforcement.y.column_strip_negative.ast_required_total_mm2 is None


def test_support_width_and_reaching_midspan_are_distinct_from_grid_span():
    q = _request()
    q["geometry_topology"].update(column_width_x_mm=2000, column_width_y_mm=2000)
    r = fs.design(fs.load(q))
    a = r.calculation.reinforcement
    assert a.moments.x.total_static_moment_knm == pytest.approx(19.5 * 5 * 3.25**2 / 8)
    assert a.x.column_strip_negative.strip_width_mm == 2500
    assert a.x.column_strip_positive.status == "HOLD"
    assert r.engineering_status.value == "HOLD"


def test_layout_is_not_inferred_and_cannot_double_count_actions():
    for field, value in (("top_clear_cover_mm", 270), ("bottom_outer_direction", "z")):
        q = _request()
        q["materials_reinforcement"]["bar_layout"][field] = value
        with pytest.raises(fs.InputContractError):
            fs.design(fs.load(q))
    q = _request()
    q["actions"]["column_strip_negative_moment_knm"] = 25.0
    with pytest.raises(fs.InputContractError):
        fs.load(q)
    q = _request()
    q["geometry_topology"]["columns_offset_from_grid"] = True
    with pytest.raises(fs.InputContractError):
        fs.load(q)


def test_sizing_rounding_cannot_accept_a_shortfall():
    q = _request(5800, 12, 150, None)
    # Choose the continuous pitch giving exactly the rounded 0.87 fy sizing area.
    width = 2900
    m = 19.5 * 5.8 * 5.3**2 / 8 * 0.4875
    x = (250 - math.sqrt(250**2 - 1.68 * m * 1e6 / (10.8 * width))) / 0.84
    required = 10.8 * 1000 * x / 435
    q["materials_reinforcement"]["x"]["column_strip_negative_bars"]["spacing_mm"] = (
        math.pi * 36 * 1000 / (1.0001 * required)
    )
    r = fs.design(fs.load(q)).calculation
    top = r.reinforcement.x.column_strip_negative.provided_check
    assert top.area_passed and top.supplied_flexure.strain_passed
    assert top.supplied_flexure.moment_passed is False and r.status.value == "FAIL"


@pytest.mark.parametrize(
    "top,bottom,d,opposite_d,x,status",
    [
        ("x", "y", 272, 35, 120.80712294732, "PASS"),
        ("y", "x", 260, 25, 120.06388260118, "FAIL"),
    ],
)
def test_mixed_orders_preserve_opposite_centroid_and_strip_width(
    top, bottom, d, opposite_d, x, status
):
    q = _request()
    original = fs.design(fs.load(q))
    q["materials_reinforcement"]["bar_layout"].update(
        top_outer_direction=top, bottom_outer_direction=bottom
    )
    request = fs.load_json(json.dumps(q))
    assert summarize(original, current_request=request).status == "STALE"
    result = fs.design(request)
    region = result.calculation.reinforcement.x.column_strip_negative
    cut = region.provided_check.supplied_flexure
    assert (cut.tension_face, cut.effective_depth_mm, region.opposite_depth_mm) == (
        "top",
        d,
        opposite_d,
    )
    assert cut.neutral_axis_mm == pytest.approx(x, abs=1e-7)
    assert cut.tension_strain == pytest.approx(0.0035 * (d / x - 1), abs=1e-10)
    assert region.strip_width_mm == 2500
    assert result.engineering_status == region.status == status
    assert (cut.resistance_knm_per_m is None) == (status == "FAIL")


def test_mixed_cover_and_largest_crossing_propagate_to_service_and_punching():
    q = _request(diameter=12, pitch=50)
    m = q["materials_reinforcement"]
    m["bar_layout"].update(
        top_clear_cover_mm=42, bottom_clear_cover_mm=45, bottom_outer_direction="y"
    )
    m["y"]["middle_strip_positive_bars"].update(diameter_mm=16, spacing_mm=180)
    c = fs.design(fs.load_json(json.dumps(q))).calculation
    a = c.reinforcement
    # Bottom X clears the largest crossing Ø16, including in the column strip.
    assert a.x.column_strip_positive.effective_depth_mm == 300 - 45 - 16 - 5
    assert a.x.column_strip_negative.opposite_depth_mm == 66
    assert (
        a.x.column_strip_negative.provided_check.supplied_flexure.neutral_axis_mm
        == pytest.approx(85.55487461, abs=1e-7)
    )
    assert a.x_serviceability.actual_span_depth_ratio == pytest.approx(5000 / 234)
    assert a.y_serviceability.actual_span_depth_ratio == pytest.approx(5000 / 240)
    assert a.punching_effective_depth_mm == 240
    assert c.punching.critical_perimeter_mm == 4 * (500 + 240)
    assert c.punching.punching_shear_force_kn == pytest.approx(19.5 * (25 - 0.74**2))


def test_extension_is_a_separate_summary_decision_and_bound_to_result():
    payload = _request(diameter=12, pitch=50, outer=None)
    m = payload["materials_reinforcement"]
    m["x"]["support_top_extension_from_face_mm"] = 1350
    original = fs.design(fs.load(payload))
    assert original.engineering_status == "PASS"
    m["x"]["support_top_extension_from_face_mm"] = 1349
    short = fs.design(fs.load(payload))
    view = summarize(short)
    assert view.failed_checks == ("x.support_top_extension",)
    c = next(item for item in view.checks if item.check == "x.support_top_extension")
    assert (c.face, c.direction, c.value, c.limit, c.unit) == (
        "top",
        "X",
        1349,
        1350,
        "mm",
    )
    stale = replace(original, calculation=short.calculation)
    assert not stale.is_ok and summarize(stale).status == "STALE"


@pytest.mark.parametrize("span", [9999, 10000, 10001, 11000])
def test_no_drop_long_span_reduction_is_applied_once(span):
    # Cl. 23.2.1(b) and 31.2.1. No other modification factors claimed.
    q = _request(span=span, outer=None)
    q["geometry_topology"].update(
        column_width_x_mm=1000,
        column_width_y_mm=1000,
        overall_depth_mm=540,
        conservative_effective_depth_mm=480,
    )
    q["actions"].update(
        service_dead_load_kn_per_m2=14,
        service_live_load_kn_per_m2=2,
        factored_uniform_load_kn_per_m2=24,
        factored_support_reaction_kn=24 * (span / 1000) ** 2,
    )
    for axis in "xy":
        r = q["materials_reinforcement"][axis]
        for name in (
            "column_strip_negative",
            "column_strip_positive",
            "middle_strip_negative",
            "middle_strip_positive",
        ):
            dia, pitch = (20, 125) if name == "column_strip_negative" else (16, 175)
            r[name + "_bars"] = {"diameter_mm": dia, "spacing_mm": pitch}
        r["support_top_extension_from_face_mm"] = 3400
    obj = fs.design(fs.load(q))
    c = obj.calculation
    assert c.punching.is_adequate_without_punching_reinforcement
    for service in (c.reinforcement.x_serviceability, c.reinforcement.y_serviceability):
        assert service.actual_span_depth_ratio == pytest.approx(span / 480)
        assert service.reviewed_modified_span_depth_limit == pytest.approx(
            23.4 * min(1, 10000 / span)
        )
    assert obj.engineering_status == ("FAIL" if span == 11000 else "PASS")
