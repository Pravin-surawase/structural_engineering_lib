"""CF1. Independent finite counts, strain bounds, force and moment checks."""

import itertools
import json
import math
from copy import deepcopy
from pathlib import Path

import pytest

from structural_lib.design import summarize
from structural_lib.design.is456 import combined_footing as cf

SOURCE = next(
    item["request"]
    for item in json.loads(
        (
            Path(__file__).parents[1]
            / "data/benchmark_vectors/family_review_inputs.json"
        ).read_text(encoding="utf-8")
    )["cases"]
    if item["journey_id"] == "is456.combined-footing.symmetric/v1"
)


def _request(p=675, fc=30, dia=20, pitch=60, *, outer=None):
    q = deepcopy(SOURCE)
    q["actions"].update(
        factored_axial_load_each_kn=p, service_axial_load_each_kn=p / 1.5
    )
    q["geometry_topology"].update(
        footing_width_mm=2600,
        left_column_center_x_mm=1100,
        right_column_center_x_mm=4900,
        overall_depth_mm=550,
        effective_depth_mm=450,
    )
    bars = q["materials_reinforcement"]
    bars.update(
        footing_concrete_grade_nmm2=fc,
        top_longitudinal_spacing_mm=140,
        bottom_longitudinal_spacing_mm=175,
        transverse_diameter_mm=dia,
        transverse_spacing_mm=pitch,
        available_transverse_anchorage_each_edge_mm=1000,
        available_dowel_development_into_footing_mm=490,
        dowel_diameter_mm=10,
        dowel_count_each=16,
    )
    if outer is not None:
        bars.update(
            top_longitudinal_bar_count=19,
            bottom_longitudinal_bar_count=16,
            transverse_bar_count=1 + math.ceil((5900 - dia) / pitch),
            top_longitudinal_effective_depth_mm=492,
            bottom_longitudinal_effective_depth_mm=492 - dia if outer == "Y" else 492,
            transverse_effective_depth_mm={
                "X": 484 - dia / 2,
                "Y": 500 - dia / 2,
                "counted": 450,
            }[outer],
        )
    return q


@pytest.mark.parametrize("outer", [None, "counted", "X", "Y"])
def test_168_source_cases_and_independent_optimistic_bound(outer):
    failures = flagged = 0
    for p, fc, dia, pitch in itertools.product(
        (600, 675, 750, 825), (25, 30), (12, 16, 20), (50, 55, 60, 65, 75, 100, 125)
    ):
        q = _request(p, fc, dia, pitch, outer=outer)
        out = cf.design(cf.load_json(json.dumps(q)))
        s = out.calculation.strength
        f = s.transverse_flexure
        layer = f.supplied_flexure
        depth = {None: 450, "counted": 450, "X": 484 - dia / 2, "Y": 500 - dia / 2}[
            outer
        ]
        n = 1 + math.ceil((5900 - dia) / pitch)
        periodic = math.pi * dia**2 * 250 / pitch
        discrete = n * math.pi * dia**2 / 24
        area = periodic if outer is None else discrete

        # Independent upper limit at minimum strain, where stress is fy / 1.15.
        def limit(d, fc=fc):
            xu = d * 0.0035 / (0.0055 + 500 / 230000)
            return 360 * fc * xu / (500 / 1.15)

        robust = min(periodic, discrete) > limit(500 - dia / 2)
        flagged += robust
        eligible = area <= limit(depth)
        assert not robust or not eligible
        assert f.provided_bar_count == (None if outer is None else n)
        assert f.provided_steel_area_mm2 == pytest.approx(area)
        assert f.effective_depth_mm == depth
        assert f.signed_moment_kn_m == pytest.approx(p / 7.8 * 1.05**2 / 2)
        assert (
            f.reinforcement_area_is_safe
            and f.bar_spacing_is_safe
            and f.anchorage_is_safe
        )
        assert layer.strain_passed is eligible
        assert f.is_safe is eligible
        assert out.is_ok is eligible
        assert s.actions.gross_service_bearing_within_allowable
        assert all(item.is_safe for item in s.load_transfer)
        assert all(item.is_safe_without_punching_reinforcement for item in s.punching)
        failures += not eligible
        x = layer.neutral_axis_mm
        force = 360 * fc * x
        assert abs(force - area * layer.steel_stress_n_per_mm2) < 1e-5
        assert (
            abs(layer.equilibrium_moment_kn_m - force * (depth - 0.42 * x) / 1e6) < 1e-7
        )
        if eligible:
            assert layer.resistance_kn_m == pytest.approx(layer.equilibrium_moment_kn_m)
            assert layer.moment_passed
        else:
            assert out.engineering_status.value == "FAIL"
            assert layer.moment_passed is None and layer.resistance_kn_m is None
            assert any("strain" in msg for msg in s.reasons)
    assert flagged == 24
    assert failures == (28 if outer in (None, "counted") else 24)


@pytest.mark.parametrize(
    "outer,dx,dy,x,strain,stress,capacity",
    [
        (None, 450, 450, 209.93154859, 0.00400244549, 433.01490196, None),
        ("counted", 492, 450, 208.14997134, 0.00406665970, 433.67690414, None),
        ("X", 492, 474, 208.68067143, 0.00444994567, 434.78260870, 870.74607696),
        ("Y", 472, 490, 208.68067143, 0.00471829827, 434.78260870, 906.80609698),
    ],
)
def test_drawing_changes_each_dependent_check(
    outer, dx, dy, x, strain, stress, capacity
):
    result = cf.design(cf.load(_request(outer=outer)))
    s = result.calculation.strength
    assert cf.design(cf.load(result.to_dict()["request"])).to_dict() == result.to_dict()
    f = s.transverse_flexure
    assert f.supplied_flexure.neutral_axis_mm == pytest.approx(x, abs=0.0001)
    assert f.supplied_flexure.tension_strain == pytest.approx(strain, abs=1e-8)
    assert f.supplied_flexure.steel_stress_n_per_mm2 == pytest.approx(
        stress, abs=0.0001
    )
    if capacity is not None:
        assert f.supplied_flexure.resistance_kn_m == pytest.approx(capacity, abs=0.0001)
    assert f.provided_bar_spacing_mm == 60
    assert s.top_longitudinal_flexure.signed_moment_kn_m == pytest.approx(-270)
    assert s.bottom_longitudinal_flexure.signed_moment_kn_m == pytest.approx(81.28125)
    dt = 492 if outer else 450
    assert s.actions.left_outer_one_way_shear.x_mm == 850 - dx
    assert s.actions.right_outer_one_way_shear.x_mm == 5150 + dx
    assert s.actions.left_inner_one_way_shear.x_mm == 1350 + dt
    assert s.actions.right_inner_one_way_shear.x_mm == 4650 - dt
    assert [r.effective_depth_mm for r in s.longitudinal_one_way_shear] == [
        dx,
        dt,
        dt,
        dx,
    ]
    shear = s.transverse_one_way_shear
    assert shear.effective_depth_mm == dy
    assert shear.tension_reinforcement_area_mm2 == f.provided_steel_area_mm2
    assert shear.factored_shear_demand_kn == pytest.approx(
        675 / 7.8 * (1.05 - dy / 1000)
    )
    dp = min(dx, dy)
    for perimeter in s.punching:
        assert perimeter.effective_depth_mm == dp
        assert perimeter.critical_perimeter_mm == 4 * (500 + dp)
        assert perimeter.factored_punching_shear_kn == pytest.approx(
            675 - 675 / 7.8 * (0.5 + dp / 1000) ** 2
        )


def test_count_and_positions_cannot_be_ignored_or_reused():
    q = _request(outer="X")
    saved = cf.design(cf.load(q))
    assert saved.is_safe
    r = q["materials_reinforcement"]
    for n, reason in [(98, "pitch"), (120, "strain"), (132, "clear")]:
        r["transverse_bar_count"] = n
        out = cf.design(cf.load(q))
        assert out.engineering_status.value == "FAIL"
        assert (
            out.envelope.result_identity.input_hash
            != saved.envelope.result_identity.input_hash
        )
        f = out.calculation.strength.transverse_flexure
        assert f.provided_steel_area_mm2 == pytest.approx(math.pi * 100 * n / 6)
        if reason == "pitch":
            assert not f.bar_spacing_is_safe
        if reason == "strain":
            assert not f.supplied_flexure.strain_passed
        if reason == "clear":
            assert not f.clear_spacing_is_safe
    r.pop("transverse_effective_depth_mm")
    with pytest.raises(cf.InputContractError, match="three bar counts"):
        cf.design(cf.load(q))


@pytest.mark.parametrize(
    "key,value",
    [
        ("top_longitudinal_effective_depth_mm", 493),  # through cover
        ("bottom_longitudinal_effective_depth_mm", 449),  # below approved depth
        ("transverse_effective_depth_mm", 475),  # 1 mm crossing overlap
    ],
)
def test_impossible_layers_fail_and_withhold_resistance(key, value):
    q = _request(outer="X")
    q["materials_reinforcement"][key] = value
    result = cf.design(cf.load(q))
    s = result.calculation.strength
    assert not s.placement.depths_fit and result.engineering_status.value == "FAIL"
    assert s.transverse_flexure.supplied_flexure.resistance_kn_m is None


def test_one_possible_order_holds_without_erasing_known_failure():
    q = _request(pitch=65)
    q["geometry_topology"]["effective_depth_mm"] = 473
    out = cf.design(cf.load(q))
    assert out.calculation.strength.placement.order_required
    assert out.engineering_status.value == "HOLD" and not out.is_safe
    q["geometry_topology"]["effective_depth_mm"] = 475
    out = cf.design(cf.load(q))
    assert (
        out.engineering_status.value == "FAIL"
        and not out.calculation.strength.placement.depths_fit
    )
    q["geometry_topology"]["effective_depth_mm"] = 473
    q["actions"]["allowable_gross_bearing_pressure_kn_per_m2"] = 50
    out = cf.design(cf.load(q))
    assert out.engineering_status.value == "FAIL"
    assert any("pressure" in r for r in out.calculation.strength.reasons)
    view = summarize(out)
    assert (
        view.failed_checks
        and "crossing_order" in view.open_checks
        and not view.eligible
    )
    regions = [r for r in view.checks if r.unit in ("kN·m", "kN·m/m")]
    assert [(r.face, r.direction, r.unit) for r in regions] == [
        ("top", "longitudinal", "kN·m"),
        ("bottom", "longitudinal", "kN·m"),
        ("bottom", "transverse", "kN·m/m"),
    ]
    assert regions[0].value < 0 < regions[1].value
    assert any("order" in r for r in out.calculation.strength.reasons)


@pytest.mark.parametrize("which", ["top_longitudinal", "bottom_longitudinal"])
def test_full_width_rows_cannot_escape_strain_check(which):
    q = _request(pitch=100)
    r = q["materials_reinforcement"]
    r[which + "_diameter_mm"] = 20
    r[which + "_spacing_mm"] = 50
    r["available_" + which + "_anchorage_each_end_mm"] = 950
    out = cf.design(cf.load(q))
    f = getattr(out.calculation.strength, which + "_flexure")
    assert f.reinforcement_area_is_safe and not f.supplied_flexure.strain_passed
    assert f.supplied_flexure.resistance_kn_m is None and not out.is_safe


def test_strength_can_fail_independently_of_strain():
    out = cf.design(cf.load(_request(dia=8, pitch=250)))
    f = out.calculation.strength.transverse_flexure
    assert f.supplied_flexure.strain_passed and not f.supplied_flexure.moment_passed
    assert f.supplied_flexure.resistance_kn_m < f.factored_moment_kn_m
    assert not f.reinforcement_area_is_safe and not out.is_safe


def test_signed_longitudinal_envelope_and_inner_cut_follow_the_tension_face():
    q = _request(pitch=100)
    g = q["geometry_topology"]
    g.update(left_column_center_x_mm=700, right_column_center_x_mm=5300)
    s = cf.design(cf.load(q)).calculation.strength
    assert s.actions.left_inner_column_face.moment_kn_m < 0
    assert s.bottom_longitudinal_flexure.factored_moment_kn_m == pytest.approx(
        675 * 0.45**2 / 6
    )
    g.update(left_column_center_x_mm=1600, right_column_center_x_mm=4400)
    s = cf.design(cf.load(q)).calculation.strength
    assert s.actions.inter_column_midpoint.moment_kn_m > 0
    assert s.top_longitudinal_flexure.supplied_flexure is None
    assert (
        s.longitudinal_one_way_shear[1].tension_reinforcement_area_mm2
        == s.bottom_longitudinal_flexure.provided_steel_area_mm2
    )


@pytest.mark.parametrize(
    "load,order,outer_ok,transverse_ok",
    [
        (1500, "longitudinal", True, True),
        (1700, "longitudinal", True, False),
        (1725, "transverse", False, True),
        (1800, "longitudinal", False, False),
    ],
)
def test_continuation_at_all_five_combined_cuts(load, order, outer_ok, transverse_ok):
    q = _request(p=load, dia=12, pitch=100)
    q["geometry_topology"].update(
        footing_length_mm=4800,
        footing_width_mm=2400,
        left_column_center_x_mm=1200,
        right_column_center_x_mm=3600,
    )
    q["actions"]["allowable_gross_bearing_pressure_kn_per_m2"] = 250
    q["materials_reinforcement"].update(
        bottom_outer_layer=order,
        available_bottom_longitudinal_anchorage_each_end_mm=800,
    )
    out = cf.measure(cf.load_json(json.dumps(q))).result
    s = out.calculation.strength
    lo, li, ri, ro = s.longitudinal_one_way_shear
    dx, dy = (492, 478) if order == "longitudinal" else (480, 494)
    q_net = load * 1000 / 2400**2
    for section, d, ok in (
        (lo, dx, outer_ok),
        (ro, dx, outer_ok),
        (s.transverse_one_way_shear, dy, transverse_ok),
    ):
        assert section.nominal_shear_stress_nmm2 == pytest.approx(q_net * (950 - d) / d)
        assert section.tension_reinforcement_percent > 0.15
        assert section.continuation_beyond_cut_mm < d
        assert section.credited_tension_reinforcement_percent == 0
        assert section.concrete_design_shear_strength_nmm2 == 0.29
        assert section.is_safe_without_shear_reinforcement is ok
    for section in (li, ri):
        assert section.continuation_beyond_cut_mm == 3300 - dx
        assert section.credited_tension_reinforcement_percent == pytest.approx(
            100 * 15 * 64 * math.pi / (2400 * dx)
        )
        assert section.is_safe_without_shear_reinforcement
    for section in s.punching:
        assert section.factored_punching_shear_kn == pytest.approx(
            load - q_net * (500 + min(dx, dy)) ** 2 / 1000
        )
    assert out.is_ok is (outer_ok and transverse_ok)
