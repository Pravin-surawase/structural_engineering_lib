# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Frozen public-facade coverage for supplied slab action rows (SL06)."""

from __future__ import annotations

import json
import runpy
from dataclasses import replace
from math import pi
from pathlib import Path

import pytest

from structural_lib.design import summarize
from structural_lib.design.is456 import slab

ROOT = Path(__file__).resolve().parents[3]
FIXTURE = json.loads(
    (ROOT / "docs/verification/library-030-sl06-actions.json").read_text()
)
EXAMPLE = runpy.run_path(
    str(ROOT / "Python/examples/slab_supplied_action_references.py")
)
request_payload = EXAMPLE["request_payload"]
TOLERANCES = FIXTURE["absolute_tolerances"]


def _value(value: object) -> object:
    """Accept the public enum values without depending on their enum class."""
    return getattr(value, "value", value)


def _request(specimen_name: str, route_name: str, scenario: str = "baseline"):
    payload = request_payload(FIXTURE, specimen_name, route_name, scenario)
    return slab.load_action_set(payload)


def _assert_governors(calculation, expected: dict[str, object]) -> None:
    expected = {
        **expected,
        **{
            check_id.replace(".torsion_area_per_layer", ".torsion_bar_diameter"): min(
                calculation.rows
            )
            for check_id, row_id in expected.items()
            if check_id.endswith(".torsion_area_per_layer") and row_id is not None
        },
        **{
            check_id.replace(
                ".torsion_area_per_layer", ".torsion_physical_coverage"
            ): None
            for check_id, row_id in expected.items()
            if check_id.endswith(".torsion_area_per_layer") and row_id is not None
        },
    }
    # The same placed layer is present for all rows. Strain is a tie.
    # In these fixtures the maximum demand also governs actual resistance.
    for key, row_id in list(expected.items()):
        if key.endswith(".section_flexure"):
            region = key.removesuffix(".section_flexure")
            expected[f"{region}.supplied_strain"] = min(calculation.rows)
            expected[f"{region}.supplied_resistance"] = row_id
        if key.endswith(".spacing"):
            expected[key.removesuffix(".spacing") + ".clear_spacing"] = min(
                calculation.rows
            )
        if key.endswith(".section_flexure"):
            expected[key.removesuffix(".section_flexure") + ".cover"] = min(
                calculation.rows
            )
        if key.endswith(".torsion_bar_diameter"):
            expected[key.removesuffix(".torsion_bar_diameter") + ".clear_spacing"] = (
                min(calculation.rows)
            )
    assert calculation.governing_ids == expected
    assert set(calculation.governing_rows) == set(expected)
    for check_id, row_id in expected.items():
        governing_row = calculation.governing_rows[check_id]
        if row_id is None:
            assert governing_row is None
        else:
            assert governing_row is calculation.rows[row_id]


def _check_tolerance(check_id: str) -> float:
    if ".area" in check_id or "torsion_area" in check_id:
        return TOLERANCES["reinforcement_mm2_per_m"]
    if check_id.endswith((".diameter", ".spacing", "reviewed_span_depth")):
        return TOLERANCES["length_mm"]
    return TOLERANCES["actions_knm_per_m_or_kn_per_m"]


def _assert_row(
    row, expected: dict[str, object], *, service_held: bool = False
) -> None:
    assert row.signed_moments_knm_per_m == pytest.approx(
        expected["actions"]["signed_moments_knm_per_m"],
        abs=TOLERANCES["actions_knm_per_m_or_kn_per_m"],
        rel=0,
    )
    assert row.support_shear_magnitude_kn_per_m == pytest.approx(
        expected["actions"]["support_shear_magnitude_kn_per_m"],
        abs=TOLERANCES["actions_knm_per_m_or_kn_per_m"],
        rel=0,
    )
    added_corner_checks = {
        check_id.replace(".torsion_area_per_layer", ".torsion_bar_diameter")
        for check_id, frozen in expected["checks"].items()
        if check_id.endswith(".torsion_area_per_layer")
        and frozen["status"] != "NOT_APPLICABLE"
    }
    physical_coverage_checks = {
        check_id.replace(".torsion_area_per_layer", ".torsion_physical_coverage")
        for check_id, frozen in expected["checks"].items()
        if check_id.endswith(".torsion_area_per_layer")
        and frozen["status"] != "NOT_APPLICABLE"
    }
    placed_checks = set()
    for region, moment in expected["actions"]["signed_moments_knm_per_m"].items():
        strain = f"{region}.supplied_strain"
        resistance = f"{region}.supplied_resistance"
        placed_checks.update((strain, resistance))
        assert row.checks[strain].status == "PASS"
        assert row.checks[strain].demand == pytest.approx(0.002 + 415 / 230000)
        assert row.checks[resistance].demand == pytest.approx(abs(moment))
        # The two B04 support failures also lack resistance with the actual bars.
        assert (
            row.checks[resistance].status
            == expected["checks"][f"{region}.area"]["status"]
        )
    for key, frozen_check in expected["checks"].items():
        if key.endswith(".spacing"):
            name = key.removesuffix(".spacing")
            diameter = expected["checks"][name + ".diameter"]["demand"]
            gap = row.checks[name + ".clear_spacing"]
            assert gap.status == "PASS" and gap.demand == diameter
            assert gap.limit == pytest.approx(frozen_check["demand"] - diameter)
            placed_checks.add(name + ".clear_spacing")
        if key.endswith(".section_flexure"):
            name = key.removesuffix(".section_flexure")
            assert row.checks[name + ".cover"].status == "PASS"
            placed_checks.add(name + ".cover")
    for key in added_corner_checks:
        gap_name = key.removesuffix(".torsion_bar_diameter") + ".clear_spacing"
        assert row.checks[gap_name].status == "PASS"
        placed_checks.add(gap_name)
    assert set(row.checks) == (
        set(expected["checks"])
        | added_corner_checks
        | physical_coverage_checks
        | placed_checks
    )
    for check_id in added_corner_checks:
        actual = row.checks[check_id]
        b04 = FIXTURE["specimens"]["B04"]
        assert actual.demand == b04["reinforcement_inputs"]["torsion_bar_diameter_mm"]
        assert (
            actual.limit
            == b04["geometry_material_and_support_inputs"]["thickness_mm"] / 8
        )
        assert _value(actual.status) == "PASS"
    for check_id in physical_coverage_checks:
        actual = row.checks[check_id]
        assert actual.demand is None
        assert actual.limit is None
        assert actual.utilization is None
        assert _value(actual.status) == "HOLD"
    for check_id, frozen in expected["checks"].items():
        actual = row.checks[check_id]
        if service_held and check_id == "reviewed_span_depth":
            assert actual.demand is None
            assert actual.limit is None
            assert actual.utilization is None
            assert _value(actual.status) == "HOLD"
            continue
        tolerance = _check_tolerance(check_id)
        assert actual.demand == pytest.approx(frozen["demand"], abs=tolerance, rel=0)
        assert actual.limit == pytest.approx(frozen["limit"], abs=tolerance, rel=0)
        if frozen["utilization"] is None:
            assert actual.utilization is None
        else:
            assert actual.utilization == pytest.approx(
                frozen["utilization"], abs=TOLERANCES["utilization"], rel=0
            )
        assert _value(actual.status) == frozen["status"]
    expected_uls = (
        "HOLD"
        if physical_coverage_checks and expected["uls_status"] == "PASS"
        else expected["uls_status"]
    )
    assert _value(row.uls) == expected_uls
    assert _value(row.reviewed_service) == (
        "HOLD" if service_held else expected["reviewed_service_status"]
    )


def _held_torsion_status(specimen_name: str, status: str) -> str:
    return "HOLD" if specimen_name == "B04" and status == "PASS" else status


@pytest.mark.parametrize("route_name", ("external", "builtin"))
def test_b04_action_sets_report_oversized_corner_bars_separately(route_name):
    payload = request_payload(FIXTURE, "B04", route_name, "baseline")
    payload["reinforcement"]["torsion_bar_diameter_mm"] = 25
    result = slab.check_action_set(slab.load_action_set(payload))
    assert _value(result.engineering_status) == "FAIL"
    for row in result.calculation.rows.values():
        for corner in ("x_min_y_min", "x_min_y_max", "x_max_y_min"):
            diameter = row.checks[f"{corner}.torsion_bar_diameter"]
            assert diameter.demand == 25
            assert diameter.limit == 20
            assert diameter.utilization == 1.25
            assert _value(diameter.status) == "FAIL"
            assert (
                _value(row.checks[f"{corner}.torsion_area_per_layer"].status) == "PASS"
            )
        assert "x_max_y_max.torsion_bar_diameter" not in row.checks
    assert result.calculation.governing_ids["x_min_y_min.torsion_bar_diameter"] == "A"


def _assert_row_provenance(specimen_name: str, route_name: str, row) -> None:
    """The normalized row retains the selected coefficient provenance."""
    coefficients = row.coefficients
    route = FIXTURE["specimens"][specimen_name]["coefficient_routes"][route_name]
    assert coefficients is not None
    assert coefficients.verified_by_library is route["verified_by_library"]
    if route_name == "builtin":
        assert coefficients.table_id == route["table_id"]
        if "case_id" in route:
            assert coefficients.case_id == route["case_id"]
    else:
        assert (
            coefficients.source_reference
            == route["inputs"]["coefficient_source_reference"]
        )


def _assert_normalized_rows(specimen_name: str, route_name: str, calculation) -> None:
    """All control routes retain row identity, actions, checks and provenance."""
    for row_id, row in calculation.rows.items():
        assert row.input.row_id == row_id
        assert row.input.coefficient_basis is not None
        assert isinstance(row.signed_moments_knm_per_m, dict)
        assert row.support_shear_magnitude_kn_per_m >= 0
        assert row.checks
        assert row.owner_result is not None
        for check in row.checks.values():
            if _value(check.status) != "HOLD":
                assert check.demand is not None
                assert check.limit is not None
            assert _value(check.status) in {"PASS", "FAIL", "HOLD", "NOT_APPLICABLE"}
        _assert_row_provenance(specimen_name, route_name, row)


@pytest.mark.parametrize("specimen_name", ("B02", "B04"))
@pytest.mark.parametrize("route_name", ("external", "builtin"))
def test_baseline_rows_are_lossless_and_frozen(
    specimen_name: str, route_name: str
) -> None:
    specimen = FIXTURE["specimens"][specimen_name]
    envelope = slab.check_action_set(_request(specimen_name, route_name))
    result = envelope.calculation

    assert set(result.rows) == set(specimen["rows"])
    for row_id, frozen in specimen["rows"].items():
        row = result.rows[row_id]
        assert row.input.row_id == row_id
        assert row.input.factored_area_load_kn_per_m2 == pytest.approx(
            frozen["input"]["factored_area_load_kn_per_m2"]
        )
        assert row.input.coefficient_basis is not None
        _assert_row(row, frozen["expected"])
        _assert_row_provenance(specimen_name, route_name, row)

    expected_status = specimen["expected_status"]
    assert _value(result.coverage) == expected_status["coverage"]
    assert _value(result.uls) == _held_torsion_status(
        specimen_name, expected_status["uls"]
    )
    assert _value(result.reviewed_service) == expected_status["reviewed_service"]
    assert _value(envelope.engineering_status) == _held_torsion_status(
        specimen_name, expected_status["engineering"]
    )
    assert result.missing_required_row_ids == ()
    _assert_governors(result, specimen["expected_governing_ids"])


@pytest.mark.parametrize("specimen_name", ("B02", "B04"))
@pytest.mark.parametrize("route_name", ("external", "builtin"))
@pytest.mark.parametrize("scenario", ("reordered", "exact_tie"))
def test_row_order_and_tie_controls_have_frozen_governors(
    specimen_name: str, route_name: str, scenario: str
) -> None:
    control = FIXTURE["specimens"][specimen_name]["controls"][scenario]
    envelope = slab.check_action_set(_request(specimen_name, route_name, scenario))
    result = envelope.calculation

    _assert_normalized_rows(specimen_name, route_name, result)
    specimen = FIXTURE["specimens"][specimen_name]
    for row_id, row in result.rows.items():
        expected = specimen["rows"]["A" if scenario == "exact_tie" else row_id][
            "expected"
        ]
        _assert_row(row, expected)
    assert _value(result.coverage) == control["coverage"]
    _assert_governors(result, control["expected_governing_ids"])


@pytest.mark.parametrize("specimen_name", ("B02", "B04"))
@pytest.mark.parametrize("route_name", ("external", "builtin"))
def test_duplicate_row_ids_are_rejected_at_load(
    specimen_name: str, route_name: str
) -> None:
    with pytest.raises(slab.InputContractError):
        _request(specimen_name, route_name, "duplicate_id")


@pytest.mark.parametrize("specimen_name", ("B02", "B04"))
@pytest.mark.parametrize("route_name", ("external", "builtin"))
def test_missing_required_row_retains_available_evaluation(
    specimen_name: str, route_name: str
) -> None:
    control = FIXTURE["specimens"][specimen_name]["controls"]["missing_B"]
    envelope = slab.check_action_set(_request(specimen_name, route_name, "missing_B"))
    result = envelope.calculation

    _assert_normalized_rows(specimen_name, route_name, result)
    view = summarize(envelope)
    assert view.status == "HOLD" and not view.eligible
    assert "rows.B" in view.open_checks
    assert view.governing == {k: v for k, v in result.governing_ids.items() if v}
    assert bool(view.failed_checks) == (
        result.uls == "FAIL" or result.reviewed_service == "FAIL"
    )
    assert set(result.rows) == {"A"}
    assert _value(result.coverage) == control["coverage"]
    assert result.missing_required_row_ids == tuple(control["missing_required_row_ids"])
    assert _value(result.uls) == _held_torsion_status(
        specimen_name, control["available_uls"]
    )
    assert _value(result.reviewed_service) == control["available_reviewed_service"]
    assert _value(envelope.engineering_status) == _held_torsion_status(
        specimen_name, control["engineering"]
    )
    _assert_governors(result, control["available_governing_ids"])
    _assert_row(
        result.rows["A"], FIXTURE["specimens"][specimen_name]["rows"]["A"]["expected"]
    )


@pytest.mark.parametrize("specimen_name", ("B02", "B04"))
@pytest.mark.parametrize("route_name", ("external", "builtin"))
def test_missing_shared_service_basis_holds_service_without_losing_uls(
    specimen_name: str, route_name: str
) -> None:
    specimen = FIXTURE["specimens"][specimen_name]
    control = specimen["controls"]["missing_shared_service_basis"]
    envelope = slab.check_action_set(
        _request(specimen_name, route_name, "missing_shared_service_basis")
    )
    result = envelope.calculation

    _assert_normalized_rows(specimen_name, route_name, result)
    assert _value(result.uls) == control["uls"]
    assert _value(result.reviewed_service) == control["reviewed_service"]
    assert _value(envelope.engineering_status) == control["engineering"]
    _assert_governors(result, control["expected_governing_ids"])
    for row_id, frozen in specimen["rows"].items():
        row = result.rows[row_id]
        _assert_row(row, frozen["expected"], service_held=True)
        assert _value(row.uls) == _held_torsion_status(
            specimen_name, frozen["expected"]["uls_status"]
        )
        assert _value(row.reviewed_service) == "HOLD"


@pytest.mark.parametrize("route", ["builtin", "external"])
@pytest.mark.parametrize(
    "case, prefix, region",
    [
        ("B02", "positive", "positive_midspan"),
        ("B02", "negative", "negative_support"),
        ("B04", "x_positive", "x_positive"),
        ("B04", "y_positive", "y_positive"),
        ("B04", "x_negative", "x_negative"),
        ("B04", "y_negative", "y_negative"),
    ],
)
def test_strain_failure_survives_missing_rows_and_unchecked_coverage(
    case, prefix, region, route
):
    payload = request_payload(FIXTURE, case, route, "missing_B")
    payload["reinforcement"][prefix + "_bar_diameter_mm"] = 16
    payload["reinforcement"][prefix + "_bar_spacing_mm"] = 100
    out = slab.check_action_set(slab.load_action_set(payload))
    assert out.engineering_status.value == "FAIL"
    assert out.calculation.uls.value == "FAIL"
    assert out.calculation.coverage == "HOLD"
    row = out.calculation.rows["A"]
    assert row.checks[f"{region}.area"].status == "PASS"
    assert row.checks[f"{region}.supplied_strain"].status == "FAIL"
    assert row.checks[f"{region}.supplied_resistance"].status == "HOLD"
    assert row.checks[f"{region}.supplied_resistance"].limit is None
    assert out.calculation.governing_ids[f"{region}.supplied_strain"] == "A"
    assert out.calculation.governing_ids[f"{region}.supplied_resistance"] is None
    assert any(
        f"{region}.supplied_strain" in issue.path for issue in out.envelope.issues
    )


@pytest.mark.parametrize("specimen", ["B02", "B04"])
def test_copied_row_cannot_overwrite_failure(specimen):
    request = _request(specimen, "builtin")
    overloaded = request.rows[0].model_copy(
        update={"factored_area_load_kn_per_m2": 100}
    )
    invalid = request.model_copy(update={"rows": (overloaded, *request.rows)})
    for operation in (slab.load_action_set, slab.check_action_set):
        with pytest.raises(slab.InputContractError, match="duplicate"):
            operation(invalid)


@pytest.mark.parametrize(
    "specimen, moments, shear",
    [
        ("B02", {"positive_midspan": 75, "negative_support": -90}, 120),
        (
            "B04",
            {
                "x_negative": -120,
                "x_positive": 89.6,
                "y_negative": -75.2,
                "y_positive": 56,
            },
            200,
        ),
    ],
)
@pytest.mark.parametrize("reviewed", [True, False])
def test_overload_keeps_concurrent_actions_steel_shear_and_service(
    specimen, moments, shear, reviewed
):
    payload = request_payload(FIXTURE, specimen, "builtin")
    payload["rows"][1]["factored_area_load_kn_per_m2"] = 100
    if reviewed:
        payload["serviceability_evidence"].update(
            reviewed_base_span_depth_limit=10, reviewed_aggregate_modification_factor=1
        )
    else:
        del payload["serviceability_evidence"]
    result = slab.check_action_set(slab.load_action_set(payload))
    c = result.calculation
    row = c.rows["B"]
    assert row.uls == result.engineering_status == "FAIL"
    assert row.signed_moments_knm_per_m == pytest.approx(moments)
    assert row.support_shear_magnitude_kn_per_m == pytest.approx(shear)
    assert row.checks["support_shear"].status == "FAIL"
    assert c.governing_ids["support_shear"] == "B"
    assert row.reviewed_service == ("FAIL" if reviewed else "HOLD")
    summary = {check.check: check for check in summarize(result).checks}
    for key, demand in moments.items():
        assert row.checks[key + ".section_flexure"].status == "FAIL"
        assert row.checks[key + ".area"].demand is None
        assert c.governing_ids[key + ".supplied_resistance"] == "B"
        actual = summary["B." + key + ".supplied_resistance"]
        assert actual.status == "FAIL"
        assert actual.value == pytest.approx(demand)
        assert actual.face == ("top" if demand < 0 else "bottom")


@pytest.mark.parametrize("placed", [False, True])
@pytest.mark.parametrize(
    "load,passed", [(113.749, True), (113.75, True), (113.751, False), (125, False)]
)
def test_running_support_steel_governs_panel_shear(placed, load, passed):
    # IS 456 Cl. 40.2.1.1. M20 with 8@275 on top, pt=0.14623%.
    # The 150 mm slab reaches 1.30 x 0.28 MPa at 45.5 kN/m.
    p = request_payload(FIXTURE, "B04", "builtin")
    p.update(rows=p["rows"][:1], required_row_ids=["A"])
    p["rows"][0]["factored_area_load_kn_per_m2"] = load
    g = p["geometry"]
    g.update(
        x_effective_span_mm=800,
        y_effective_span_mm=1200,
        thickness_mm=150,
        x_min_edge="continuous",
        y_min_edge="continuous",
        d_x_mm=125,
        d_y_mm=125,
    )
    if placed:
        del g["d_x_mm"], g["d_y_mm"]
        g["bar_layout"] = {
            "bottom_clear_cover_mm": 13,
            "top_clear_cover_mm": 13,
            "bottom_outer_direction": "x",
            "top_outer_direction": "x",
        }
    for axis in ("x", "y"):
        for sign, spacing in (("positive", 80), ("negative", 275)):
            p["reinforcement"][f"{axis}_{sign}_bar_diameter_mm"] = 8
            p["reinforcement"][f"{axis}_{sign}_bar_spacing_mm"] = spacing
    result = slab.check_action_set(slab.load_action_set(p))
    shear = result.calculation.rows["A"].owner_result.panel.shear
    assert shear.tension_steel_percentage == pytest.approx(16 * pi * 1000 / 275 / 1250)
    assert shear.design_tau_c_n_per_mm2 == pytest.approx(0.364)
    assert shear.tau_v_n_per_mm2 == pytest.approx(load * 0.4 / 125)
    assert shear.is_safe_without_shear_reinforcement is passed
    assert result.engineering_status == ("PASS" if passed else "FAIL")


def test_locations_and_spans_must_describe_one_run():
    p = request_payload(FIXTURE, "B02", "builtin")
    g = p["geometry"]
    g.update(short_effective_span_mm=7500, long_effective_span_mm=3000)
    basis = p["rows"][0]["coefficient_basis"]
    basis.update(negative_location="other_interior_support_negative")
    with pytest.raises(slab.InputContractError, match="four spans"):
        slab.check_action_set(slab.load_action_set(p))
    basis.update(
        negative_location="next_to_end_support_negative",
        shear_location="other_interior_support",
    )
    with pytest.raises(slab.InputContractError, match="four spans"):
        slab.check_action_set(slab.load_action_set(p))
    g["number_of_spans"] = 4
    r = slab.check_action_set(slab.load_action_set(p)).calculation.rows["A"]
    assert r.checks["reviewed_span_depth"].demand == pytest.approx(3000 / 115)
    assert r.signed_moments_knm_per_m == pytest.approx(
        {"positive_midspan": 7.5, "negative_support": -9}
    )
    assert r.support_shear_magnitude_kn_per_m == pytest.approx(15)


def test_external_negative_axis_and_builtin_records_follow_physical_panel():
    p = request_payload(FIXTURE, "B04", "external")
    p["rows"][0]["coefficient_basis"]["alpha_x_negative"] = 0
    with pytest.raises(slab.InputContractError, match="alpha_x_negative"):
        slab.check_action_set(slab.load_action_set(p))
    obj = slab.check_action_set(_request("B04", "builtin"))
    section = obj.calculation.rows["A"].owner_result.panel.input
    with pytest.raises(ValueError, match="26/27"):
        replace(section, geometry=replace(section.geometry, y_effective_span_mm=7200))
    with pytest.raises(ValueError, match="26/27"):
        replace(
            section, coefficients=replace(section.coefficients, alpha_y_positive=0.001)
        )


def test_changed_load_invalidates_equivalent_coefficients_and_changed_result_is_stale():
    obj = slab.check_action_set(_request("B02", "builtin"))
    section = obj.calculation.rows["A"].owner_result.flexure.input
    with pytest.raises(ValueError, match="12/13"):
        replace(section, factored_area_load_kn_per_m2=11)
    other = replace(obj, calculation=replace(obj.calculation, rows={}))
    assert not other.is_ok
    assert summarize(other).status == "STALE"


@pytest.mark.parametrize("delta", [-0.001, 0, 0.001])
def test_sl01_edge_and_corner_fit_survives_missing_coverage(delta):
    payload = request_payload(FIXTURE, "B04", "builtin", "missing_B")
    for name in ("torsion", "edge_strip"):
        payload["reinforcement"][name + "_bar_diameter_mm"] = 8
        payload["reinforcement"][name + "_bar_spacing_mm"] = 16 + delta
    out = slab.check_action_set(slab.load_action_set(payload))
    assert out.calculation.coverage == "HOLD"
    checks = out.calculation.rows["A"].checks
    for name in ("edge_strips", "x_min_y_min"):
        gap = checks[name + ".clear_spacing"]
        assert gap.demand == 8 and gap.limit == pytest.approx(8 + delta)
        assert gap.status == ("PASS" if delta >= 0 else "FAIL")
    assert checks["x_min_y_min.torsion_physical_coverage"].status == "HOLD"
    assert "x_max_y_max.clear_spacing" not in checks
    if delta < 0:
        assert out.engineering_status == "FAIL"
        assert "A.x_min_y_min.clear_spacing" in summarize(out).failed_checks
