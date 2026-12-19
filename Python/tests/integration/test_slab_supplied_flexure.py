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
