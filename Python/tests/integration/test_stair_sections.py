"""SC1 synthetic strip. Expected values use the right free body and actual bars."""

import json
import math
from collections import Counter
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest

from structural_lib import (
    StraightFlightStaircaseInput,
    design_straight_flight_staircase_is456,
)
from structural_lib.design import summarize
from structural_lib.design.is456 import staircase

_CASE = (
    Path(__file__).resolve().parents[3] / "docs/verification/stair-sections-input.json"
)


def _case(thickness=150, pitch=150):
    q = json.loads(_CASE.read_text())
    q["geometry_topology"]["landing_thickness_mm"] = thickness
    m = q["materials_reinforcement"]
    m["main_bar_spacing_mm"] = pitch
    for end in ("lower_landing", "upper_landing"):
        m[end].update(effective_depth_mm=thickness - 26, main_bar_spacing_mm=pitch)
    return q


def _run(q):
    request = staircase.load_json(json.dumps(q))
    return staircase.design(request)


def test_audit_replay_with_and_without_declared_continuity():
    # Original 144 requests and separate drawings with 20 mm clear cover and
    # 650 mm net development. Neither assumes any bars from a missing input.
    original = Counter()
    detailed = Counter()
    layouts = [
        (750, 2160, 1500),
        (900, 2160, 1350),
        (1200, 2160, 1050),
        (750, 2430, 1200),
    ]
    for t, p, (lower_mm, w, u) in product(
        range(125, 251, 25), (100, 120, 125, 150, 175, 200), layouts
    ):
        q = _case(t, p)
        q["geometry_topology"].update(
            lower_landing_effective_length_mm=lower_mm,
            going_mm=w,
            upper_landing_effective_length_mm=u,
        )
        result = _run(q)
        detailed[result.engineering_status.value] += 1
        sections = result.calculation.design
        regions = result.calculation.actions.segments
        # Independent right reaction from the three original resultant loads.
        span_m = (lower_mm + w + u) / 1000
        a, b, c = lower_mm / 1000, w / 1000, u / 1000
        psi = 1.5 * (0.025 * t + 6)
        flight = 1.5 * (6.25 * math.hypot(160, 270) / 270 + 8)
        r = (
            0.25 * psi * a * a + flight * b * (a + b / 2) + psi * c * (span_m - c / 2)
        ) / span_m
        steel = math.pi * 36000 / p
        force = (415 / 1.15) * steel
        xu = force / 7200
        d = t - 26
        for row in (sections.lower_landing, sections.upper_landing):
            assert row is not None
            assert 7200 * row.provided_neutral_axis_mm == pytest.approx(
                steel * row.steel_stress_n_per_mm2, abs=1e-5
            )
            if xu > d * 0.0035 / (0.0055 + 415 / 230000):
                assert row.tension_strain < row.minimum_tension_strain
                assert row.provided_capacity_knm_per_m is None
                assert row.section_status.value == "FAIL"
            else:
                assert row.provided_neutral_axis_mm == pytest.approx(xu)
                assert row.provided_capacity_knm_per_m == pytest.approx(
                    force * (d - 0.42 * xu) / 1e6
                )
        assert regions[2].start_moment_knm_per_m == pytest.approx(
            r * c - psi * c**2 / 2
        )
        assert regions[2].start_shear_kn_per_m == pytest.approx(psi * c - r)
        for left, right in zip(regions[:2], regions[1:], strict=True):
            assert left.end_moment_knm_per_m == right.start_moment_knm_per_m
            assert left.end_shear_kn_per_m == right.start_shear_kn_per_m
        del (
            q["materials_reinforcement"]["lower_landing"],
            q["materials_reinforcement"]["upper_landing"],
        )
        saved = _run(q)
        original[saved.engineering_status.value] += 1
        assert saved.calculation.actions == result.calculation.actions
        if saved.engineering_status.value == "FAIL":
            assert result.engineering_status.value == "FAIL"
    assert original == {"HOLD": 104, "FAIL": 40}
    assert detailed == {"PASS": 16, "HOLD": 48, "FAIL": 80}


@pytest.mark.parametrize(
    ("t", "pitch", "demand", "strength", "status"),
    [
        (150, 150, 42.341775, 29.420500, "FAIL"),
        (150, 100, 42.341775, 40.891826, "FAIL"),
        (225, 150, 44.56415, 49.827193, "HOLD"),
        (250, 150, 45.30494, 56.629424, "PASS"),
    ],
)
def test_changed_landing_load_and_physical_section(t, pitch, demand, strength, status):
    result = _run(_case(t, pitch))
    d = result.calculation.design
    assert d.upper_landing.factored_moment_knm_per_m == pytest.approx(demand, abs=1e-5)
    assert d.upper_landing.provided_capacity_knm_per_m == pytest.approx(
        strength, abs=1e-5
    )
    assert result.engineering_status.value == status
    assert d.actual_span_to_depth_ratio == pytest.approx(4410 / (t - 26))
    assert not d.complete_engineering_design_approved
    if t == 150:
        assert d.factored_moment_knm_per_m == pytest.approx(48.846348)
        assert d.upper_landing.shear.tau_v_n_per_mm2 == pytest.approx(0.31610161)
        assert d.factored_shear_kn_per_m == pytest.approx(32.199433)
        assert d.upper_landing.factored_shear_kn_per_m == pytest.approx(39.1966)


def test_mirrored_shares_and_interior_landing_extreme():
    q = _case()
    q["geometry_topology"].update(
        lower_landing_effective_length_mm=1500, upper_landing_effective_length_mm=750
    )
    q["actions"].update(lower_landing_load_share=1, upper_landing_load_share=0.5)
    d = _run(q).calculation.design
    assert d.lower_landing.factored_moment_knm_per_m == pytest.approx(42.341775)
    assert d.lower_landing.section_status.value == "FAIL"
    assert d.upper_landing.section_status.value == "PASS"
    q = _case()
    q["geometry_topology"]["upper_landing_effective_length_mm"] = 5500
    r = _run(q).calculation
    assert r.actions.maximum_moment_location_mm == pytest.approx(3955.864166)
    assert r.design.upper_landing.factored_moment_knm_per_m == pytest.approx(145.075072)
    assert r.design.factored_moment_knm_per_m == pytest.approx(137.076426)


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"continuous_with_flight": False}, "HOLD"),
        ({"main_bar_spacing_mm": 140}, "HOLD"),
        ({"available_development_length_mm": None}, "HOLD"),
        ({"available_development_length_mm": 564.140625}, "PASS"),
        ({"available_development_length_mm": math.nextafter(564.140625, 0)}, "FAIL"),
        ({"effective_depth_mm": 246}, "FAIL"),
        ({"distribution_bar_spacing_mm": 301}, "FAIL"),
    ],
)
def test_local_bar_and_end_development_evidence(change, status):
    q = _case(250)
    q["materials_reinforcement"]["lower_landing"].update(change)
    r = _run(q)
    assert r.engineering_status.value == status
    assert r.calculation.design.is_strength_and_detailing_satisfied is (
        status == "PASS"
    )


def test_strength_failure_governs_even_with_one_missing_landing():
    q = _case()
    del q["materials_reinforcement"]["lower_landing"]
    q["geometry_topology"].update(
        going_mm=540,
        lower_landing_effective_length_mm=300,
        upper_landing_effective_length_mm=300,
    )
    q["actions"].update(upper_landing_superimposed_service_load_kn_per_m2=270)
    result = _run(q)
    d = result.calculation.design
    assert d.review_reasons
    assert result.engineering_status.value == "FAIL"
    assert [c.check_id for c in d.governing_checks if not c.passed] == [
        "upper_landing.INDIA-2C-SHEAR-01"
    ]


def _panel():
    q = _case(250, 120)
    q["geometry_topology"].update(going_mm=2700, upper_landing_effective_length_mm=550)
    return q


def test_sc02_2880_schedules_against_independent_cell_and_force_limits():
    q = _panel()
    counts = Counter()
    # Same mat in all three regions. Per-metre peak from the right cut on
    # the 4 m projected span. Shear, pitch ceilings, Ld and L/d have margin.
    peak = 43.53869225585336
    for dm, sm, dd, sd, cover in product(
        (12, 16, 20),
        (90, 120, 150, 180, 200),
        (8, 10, 12, 16),
        (15, 20, 25, 30, 40, 50, 100, 160),
        (5, 10, 15, 20, 25, 30),
    ):
        d = 250 - cover - dm / 2
        bars = {
            "effective_depth_mm": d,
            "main_bar_diameter_mm": dm,
            "main_bar_spacing_mm": sm,
            "distribution_bar_diameter_mm": dd,
            "distribution_bar_spacing_mm": sd,
        }
        end = dict(
            bars, continuous_with_flight=True, available_development_length_mm=1400
        )
        result = design_straight_flight_staircase_is456(
            StraightFlightStaircaseInput(
                case_id="SC02",
                load_basis_reference="SC02-4m",
                **q["geometry_topology"],
                **q["actions"],
                fck_n_per_mm2=20,
                fy_n_per_mm2=415,
                **bars,
                lower_landing=end,
                upper_landing=end,
            )
        )
        area = math.pi * (dm / 2) ** 2 * (1000 / sm)
        tension = area * (415 / 1.15)
        x = tension / 7200
        gap_ok = sd - dd >= dd
        cover_ok = cover >= (15 if dm == 12 else 20)
        strength = (
            x <= d * 0.0035 / (0.0055 + 415 / 230000)
            and tension * (d - 0.42 * x) >= peak * 1e6
        )
        ok = (
            cover_ok
            and gap_ok
            and strength
            and min(area, math.pi * (dd / 2) ** 2 * 1000 / sd) >= 300
        )
        assert result.status.value == ("PASS" if ok else "FAIL"), (bars, cover)
        counts[result.status.value] += 1
        flight = result.design
        assert flight.factored_moment_knm_per_m == pytest.approx(peak, abs=1e-7)
        for region in (flight, flight.lower_landing, flight.upper_landing):
            checks = {c.check_id: c.passed for c in region.section_checks}
            assert checks["INDIA-2C-DIST-FIT"] == gap_ok
            assert checks["INDIA-2C-MAIN-COVER"] == cover_ok
            assert region.effective_depth_mm == d
            assert 7200 * region.provided_neutral_axis_mm == pytest.approx(
                area * region.steel_stress_n_per_mm2, abs=1e-5
            )
    assert counts == {"PASS": 864, "FAIL": 2016}


@pytest.mark.parametrize("zone", ["lower_landing", "flight", "upper_landing"])
def test_actual_row_order_controls_strength_shear_and_service(zone):
    q = _panel()
    mat = q["materials_reinforcement"]
    bars = mat if zone == "flight" else mat[zone]

    def local(design):
        return design if zone == "flight" else getattr(design, zone)

    bars.update(clear_cover_mm=20, main_bars_outer=True, effective_depth_mm=None)
    outer = local(_run(q).calculation.design)
    bars["main_bars_outer"] = False
    inner_result = _run(q).calculation.design
    inner = local(inner_result)
    assert (outer.effective_depth_mm, inner.effective_depth_mm) == (224, 216)
    assert (
        outer.distribution_effective_depth_mm,
        inner.distribution_effective_depth_mm,
    ) == (214, 226)
    assert inner_result.actual_span_to_depth_ratio == pytest.approx(4000 / 216)
    assert inner.shear.tau_v_n_per_mm2 == pytest.approx(
        outer.shear.tau_v_n_per_mm2 * 224 / 216
    )
    assert (
        outer.provided_capacity_knm_per_m - inner.provided_capacity_knm_per_m
        == pytest.approx(8 * 300 * math.pi * 415 / 1.15e6)
    )
    bars["effective_depth_mm"] = 224
    with pytest.raises(staircase.InputContractError, match="conflicts"):
        _run(q)


@pytest.mark.parametrize(
    "end,pressure,needed",
    [("lower_landing", 438, 117.07867191), ("upper_landing", 216, 114.94471504)],
)
def test_support_extension_uses_local_reaction_and_does_not_reuse_net_length(
    end, pressure, needed
):
    q = _panel()
    q["geometry_topology"].update(
        going_mm=540,
        lower_landing_effective_length_mm=300,
        upper_landing_effective_length_mm=300,
    )
    q["actions"][end + "_superimposed_service_load_kn_per_m2"] = pressure
    mat = q["materials_reinforcement"]
    for bars in (mat, mat["lower_landing"], mat["upper_landing"]):
        bars.update(
            effective_depth_mm=222, main_bar_diameter_mm=16, main_bar_spacing_mm=250
        )
        if bars is not mat:
            bars["available_development_length_mm"] = 820
    for length, status in [
        (None, "HOLD"),
        (needed - 0.001, "FAIL"),
        (needed + 0.001, "PASS"),
    ]:
        mat[end]["anchorage_beyond_support_mm"] = length
        result = _run(q)
        assert result.engineering_status.value == status
        row = getattr(result.calculation.design, end)
        assert row.minimum_anchorage_beyond_support_mm == pytest.approx(
            needed, abs=1e-7
        )


def test_long_single_span_reduces_basic_limit_even_below_twenty():
    q = _panel()
    q["geometry_topology"].update(
        going_mm=9450,
        waist_thickness_mm=600,
        landing_thickness_mm=600,
        upper_landing_effective_length_mm=600,
    )
    mat = q["materials_reinforcement"]
    for bars in (mat, mat["lower_landing"], mat["upper_landing"]):
        bars.update(
            effective_depth_mm=555,
            main_bar_diameter_mm=25,
            main_bar_spacing_mm=145,
            distribution_bar_diameter_mm=12,
            distribution_bar_spacing_mm=150,
        )
        if bars is not mat:
            bars["available_development_length_mm"] = 1500
    result = _run(q)
    design = result.calculation.design
    assert design.actual_span_to_depth_ratio == pytest.approx(10800 / 555)
    assert design.basic_span_to_depth_limit == pytest.approx(20 / 1.08)
    assert summarize(result).status == "HOLD"


def test_hand_rounding_cannot_turn_a_strength_failure_into_a_pass():
    q = _panel()
    q["actions"]["ultimate_load_factor"] = 2.3927377913215797
    result = _run(q)
    design = result.calculation.design
    assert design.provided_capacity_knm_per_m == pytest.approx(69.43722878, abs=1e-7)
    assert design.factored_moment_knm_per_m == pytest.approx(69.451116, abs=1e-6)
    assert (
        design.ast_required_mm2_per_m
        < design.main_reinforcement_provided_mm2_per_m
        < design.main_reinforcement_required_mm2_per_m
    )
    assert summarize(result).status == "FAIL"


def test_copied_action_and_substituted_calculation_cannot_retain_a_pass():
    request = staircase.load(_panel())
    good = staircase.design(request)
    assert summarize(good).status == "PASS"
    other = _run(_case())
    assert summarize(replace(good, calculation=other.calculation)).status == "STALE"
    bad = request.model_copy(
        update={"actions": request.actions.model_copy(update={"point_load_kn": 55})}
    )
    with pytest.raises(staircase.InputContractError):
        staircase.design(bad)
