"""CF1 and F1–F2. Rebuild physical rows and compare only eligible quantities."""

import math
import runpy
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.design import summarize
from structural_lib.design.is456 import combined_footing as cf
from structural_lib.design.is456 import isolated_footing as iso

pytestmark = pytest.mark.repo_only
example = runpy.run_path(
    str(Path(__file__).parents[2] / "examples/supplied_footing_workflow.py")
)
combined = example["combined_request"]
isolated = example["isolated_request"]
rates = iso.FootingRates(
    reference="F2", currency="INR", concrete_per_m3=4000, steel_per_kg=80
)


def mass(n, diameter, length):
    return n * math.pi * (diameter / 2000) ** 2 * (length / 1000) * 7850


@pytest.mark.parametrize(
    "outer,phi,pitch,n,dx,dy,passes",
    [
        ("longitudinal", 20, 60, 99, 492, 474, True),
        ("transverse", 20, 60, 99, 472, 490, True),
        ("longitudinal", 16, 60, 100, 492, 476, True),
        ("longitudinal", 20, 55, 108, 492, 474, False),
    ],
)
def test_cf1_rebuilds_rows_and_prices_the_finite_width_once(
    outer, phi, pitch, n, dx, dy, passes
):
    request = combined(outer=outer, diameter_mm=phi, pitch_mm=pitch)
    pad = cf.measure(cf.load_json(request.model_dump_json()), rates=rates)
    assert pad.result.request == request
    assert pad.eligible is passes
    assert pad.dowel_kg is None
    strength = pad.result.calculation.strength
    assert strength.placement.punching_depth_mm == min(dx, dy)
    assert [(bar.count, bar.effective_depth_mm) for bar in pad.rows] == [
        (19, 492),
        (16, dx),
        (n, dy),
    ]
    assert pad.rows[-1].spacing_mm == pytest.approx((5900 - phi) / (n - 1))
    steel = mass(35, 16, 5900) + mass(n, phi, 2500)
    assert pad.mat_steel_kg == pytest.approx(steel)
    assert pad.concrete_m3 == pytest.approx(8.58)
    layer = strength.transverse_flexure.supplied_flexure
    assert layer.strain_passed is passes
    if passes:
        assert pad.cost == pytest.approx(4000 * 8.58 + 80 * steel)
    else:
        assert pad.cost is None and layer.resistance_kn_m is None


def test_cf1_preserves_submitted_centres_and_disallows_conflicting_sources():
    q = combined().model_dump(mode="json")
    bars = q["materials_reinforcement"]
    bars.update(
        top_longitudinal_bar_count=19,
        bottom_longitudinal_bar_count=16,
        transverse_bar_count=99,
        top_longitudinal_effective_depth_mm=492,
        bottom_longitudinal_effective_depth_mm=492,
        transverse_effective_depth_mm=450,
    )
    with pytest.raises(InputContractError):
        cf.measure(cf.load(q))
    del bars["bottom_outer_layer"]
    measured = cf.measure(cf.load(q), rates=rates)
    assert measured.rows[-1].effective_depth_mm == 450
    assert measured.result.engineering_status.value == "FAIL" and measured.cost is None
    assert summarize(measured.result, current_request=combined()).status == "STALE"
    q = combined(pitch_mm=100).model_dump(mode="json")
    del q["materials_reinforcement"]["bottom_outer_layer"]
    periodic = cf.measure(cf.load(q), rates=rates)
    assert periodic.result.is_ok and periodic.rows == ()
    assert periodic.mat_steel_kg is None and periodic.cost is None


@pytest.mark.parametrize(
    "width,dia,declared,available,passes",
    [
        (2300, 10, 1000, 850, False),
        (2600, 20, 1000, 1000, False),
        (2600, 10, 1000, 1000, True),
        (2600, 10, 900, 900, False),
    ],
)
def test_anchorage_cannot_exceed_the_covered_run_or_the_declaration(
    width, dia, declared, available, passes
):
    q = combined(pitch_mm=100).model_dump(mode="json")
    q["geometry_topology"]["footing_width_mm"] = width
    q["materials_reinforcement"].update(
        dowel_diameter_mm=dia,
        available_dowel_development_into_footing_mm=1000,
        available_transverse_anchorage_each_edge_mm=declared,
    )
    pad = cf.measure(cf.load(q), rates=rates)
    strength = pad.result.calculation.strength
    assert (
        strength.transverse_flexure.available_straight_anchorage_each_end_mm
        == available
    )
    assert (
        strength.transverse_flexure.required_tension_development_length_mm
        == pytest.approx(906.25)
    )
    for transfer in strength.load_transfer:
        assert transfer.available_development_into_footing_mm == 500
        assert transfer.required_development_into_footing_mm == pytest.approx(
            dia * 435 / 12
        )
    assert (pad.cost is not None) is passes


def test_f2_cost_uses_the_selected_depth_and_actual_mat_with_explicit_rates():
    request = isolated()
    basic = iso.measure(request)
    assert basic.eligible and basic.cost is None
    assert basic.thickness_mm == 585
    assert basic.dowel_kg == pytest.approx(mass(12, 12, 440 + 570))
    for concrete, depth, n, dia in [(4000, 615, 26, 12), (8000, 585, 11, 20)]:
        quote = iso.FootingRates(
            reference="F2", currency="INR", concrete_per_m3=concrete, steel_per_kg=80
        )
        search = iso.compare_depths(request, rates=quote)
        assert [row.thickness_mm for row in search.trials] == list(range(585, 666, 5))
        best = search.best
        assert best is not None and best.thickness_mm == depth
        assert best.mat_steel_kg == pytest.approx(mass(2 * n, dia, 2900))
        assert best.cost == pytest.approx(
            9 * depth / 1000 * concrete + 80 * mass(2 * n, dia, 2900)
        )
        assert best.cost == min(row.cost for row in search.trials)
        assert (
            iso.load_json(best.result.request.model_dump_json()) == best.result.request
        )
        assert summarize(best.result, current_request=request).status == "STALE"
        assert summarize(best.result).status == "PASS"
        checks = {r.check: r for r in summarize(best.result).checks}
        assert checks["bottom.B.strain"].effective_depth_mm == depth - 50 - dia * 1.5
        assert checks["dowel_path.column"].value == 570
        assert checks["dowel_path.footing"].value == 440


@pytest.mark.parametrize("length,status", [(None, "HOLD"), (270, "FAIL")])
def test_changed_or_missing_dowel_path_keeps_the_trial_without_a_winner(length, status):
    q = isolated().model_dump(mode="json")
    q["geometry_topology"]["maximum_overall_thickness_mm"] = 590
    bars = q["materials_reinforcement"]
    if length is None:
        bars["dowel_path"] = None
    else:
        bars["dowel_path"]["footing_straight_mm"] = length
    request = iso.load(q)
    comparison = iso.compare_depths(request, rates=rates)
    assert len(comparison.trials) == 2 and comparison.best is None
    for trial in comparison.trials:
        assert trial.result.engineering_status.value == status
        assert trial.dowel_kg is None and trial.cost is None
        assert summarize(trial.result).status == status


def test_changed_calculation_rates_and_missing_approval_cannot_authorize_cost():
    pad = cf.measure(combined(), rates=rates)
    other = cf.design(combined(outer="transverse"))
    with pytest.raises(InputContractError):
        replace(pad, result=replace(pad.result, calculation=other.calculation))
    with pytest.raises(ValueError):
        replace(pad, rates=rates.model_copy(update={"steel_per_kg": -1.0}))
    q = isolated().model_dump(mode="json")
    q["evidence_review"]["allowable_soil_pressure_is_externally_approved"] = False
    with pytest.raises(InputContractError):
        iso.load(q)
    q["evidence_review"]["allowable_soil_pressure_is_externally_approved"] = True
    q["identity_source"]["allowable_soil_pressure_origin"] = "assumed"
    held = iso.measure(iso.load(q), rates=rates)
    assert not held.eligible and held.cost is None
    assert held.result.engineering_status.value == "HOLD"


def test_rejected_trial_depth_is_visible_but_cannot_replace_the_selected_mat():
    q = isolated().model_dump(mode="json")
    q["geometry_topology"].update(
        minimum_overall_thickness_mm=500,
        maximum_overall_thickness_mm=550,
        thickness_increment_mm=25,
    )
    request = iso.load(q)
    search = iso.compare_depths(request, rates=rates)
    shallow, short_path, valid = search.trials
    assert [trial.thickness_mm for trial in search.trials] == [500, 525, 550]
    assert shallow.result.calculation.selected_overall_thickness_mm is None
    assert shallow.rows == () and shallow.cost is None
    assert short_path.result.calculation.dowel_path_check.status == "FAIL"
    assert short_path.cost is None
    assert search.best is valid
    selected = iso.measure(request, rates=rates)
    assert selected.thickness_mm == 550
    assert selected.rows == valid.rows
    assert selected.cost == valid.cost


@pytest.mark.parametrize("outer", ["longitudinal", "transverse"])
def test_cf1_reconstructed_edge_pitch_is_idempotent_at_a_whole_gap_count(outer):
    # With 50 mm cover and Ø12 the bar centres span 5888 mm. Dividing
    # by the installed pitch again gives 55.00000000000001 on binary64.
    exact = 5888 / 55
    for pitch, n in [
        (math.nextafter(exact, 0), 57),
        (exact, 56),
        (math.nextafter(exact, math.inf), 56),
    ]:
        q = combined(outer=outer, diameter_mm=12, pitch_mm=pitch)
        result = cf.measure(cf.load_json(q.model_dump_json()), rates=rates)
        row = result.rows[2]
        assert row.count == n
        assert row.spacing_mm == 5888 / (n - 1) <= pitch < 5888 / (n - 2)
        cut = result.result.calculation.strength.transverse_flexure
        assert cut.provided_steel_area_mm2 == pytest.approx(n * math.pi * 36 / 6)
        kg = mass(35, 16, 5900) + mass(n, 12, 2500)
        assert result.mat_steel_kg == pytest.approx(kg)
        assert result.cost == pytest.approx(8.58 * 4000 + 80 * kg)
