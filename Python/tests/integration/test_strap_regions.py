"""ST1 references from right-hand cuts and independently equilibrated physical rows."""

from __future__ import annotations

import math
import runpy
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.design.is456 import strap_footing
from structural_lib.services.design_summary import summarize

# The example reads its audited request from docs/verification.
pytestmark = pytest.mark.repo_only

DEMO = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "examples/strap_signed_regions.py")
)


def _design(data):
    result = strap_footing.design(strap_footing.load(data))
    assert result.calculation.status == result.engineering_status
    assert result.calculation.strength.qualified_review_required
    assert not result.calculation.strength.complete_engineering_approval
    return result.calculation.strength


def _trial(length_m, xc, w, n=2):
    # Right pad 1,200 kN at length_m+3.65, left pad 900 kN at 1.2.
    # Solve for columns from moment equilibrium about the exterior column.
    req = DEMO["request"](n)
    req["geometry_topology"].update(
        exterior_column_center_x_mm=xc * 1000,
        interior_column_center_x_mm=(length_m + 3.65) * 1000,
    )
    p2 = (
        900 * (1.2 - xc)
        + 1200 * (length_m + 3.65 - xc)
        - w * length_m * (2.4 + length_m / 2 - xc)
    ) / (length_m + 3.65 - xc)
    for case, factor in (("service", 2 / 3), ("factored", 1.0)):
        req["actions"].update(
            {
                case + "_exterior_column_load_kn": (2100 - w * length_m - p2) * factor,
                case + "_interior_column_load_kn": p2 * factor,
                case + "_clear_strap_line_load_kn_per_m": w * factor,
            }
        )
    return req


def test_same_gravity_case_checks_both_signed_regions_and_their_steel():
    result = _design(DEMO["request"](2))
    assert result.disposition == "FAIL"
    for case, factor in (("service", 2 / 3), ("factored", 1)):
        a = getattr(result.actions, case + "_clear_strap")
        assert a.load_case == case and a.governing_tension_face == "top"
        neg, pos = a.regions
        assert (neg.tension_face, pos.tension_face) == ("top", "bottom")
        assert (
            a.minimum_moment_kn_m
            == neg.moment_signed_kn_m
            == pytest.approx(-198.16071428571428 * factor)
        )
        assert (
            a.maximum_moment_kn_m
            == pos.moment_signed_kn_m
            == pytest.approx(175.99198250728864 * factor)
        )
        assert a.minimum_moment_x_mm == neg.moment_x_mm == 2400
        assert (
            a.maximum_moment_x_mm == pos.moment_x_mm == pytest.approx(8369.387755102041)
        )
        assert neg.end_x_mm == pos.start_x_mm == pytest.approx(4275.350482290476)
        assert pos.shear_x_mm == pos.start_x_mm
        assert pos.shear_signed_kn == pytest.approx(85.97478272904286 * factor)
        assert a.interior_face_moment_kn_m == pytest.approx(79.55357142857143 * factor)
    f = result.flexure
    assert f.top_moment_capacity_is_safe and f.top_area_is_safe
    assert f.top_steel_required_mm2 == pytest.approx(1010.123844235313)
    assert f.bottom_steel_required_mm2 == pytest.approx(885.285940435196)
    assert f.bottom_steel_provided_mm2 == pytest.approx(128 * math.pi)
    assert not f.bottom_area_is_safe and not f.bottom_moment_capacity_is_safe
    assert f.bottom_moment_capacity_kn_m == pytest.approx(84.021809472134)
    # Favourable pure-bending bound about the compression edge, even
    # crediting all rows at 0.87 fy in tension.
    bound = 435 * math.pi * (128 * 532 + 500 * 70 + 32 * (175 + 425)) / 1e6
    assert bound == pytest.approx(167.1288335960865)
    assert bound < f.bottom_moment_demand_kn_m
    assert f.bottom_moment_x_mm == pytest.approx(8369.387755102041)
    assert f.top_moment_x_mm == 2400
    assert (
        result.shear_checks[1].tension_reinforcement_area_mm2
        == f.bottom_steel_provided_mm2
    )


@pytest.mark.parametrize(
    ("n", "bottom", "top", "status", "placed"),
    [
        (2, 111.618286968243, 333.407350688868, "FAIL", "fail"),
        (3, 152.178598495599, 337.409705667992, "FAIL", "fail"),
        (4, 192.660395582713, 340.264673329344, "FAIL", "pass"),
        (5, 232.988381461094, 342.203040872106, "PASS", "pass"),
    ],
)
def test_positioned_comparison_cannot_override_single_row_check(
    n, bottom, top, status, placed
):
    # Independently solve zero axial resultant at 0.0035 edge strain.
    # Use net steel force and take moments about the compression edge.
    row = DEMO["review"](n)
    assert row["strap"]["envelope"]["engineering_status"] == status
    section = row["positioned_section_only"]
    assert section["engineering"] == placed
    checks = {q["sign"]: q for q in section["outputs"]["checks"]}
    assert checks["positive"]["capacity_knm"] == pytest.approx(bottom, abs=1e-7)
    assert checks["negative"]["capacity_knm"] == pytest.approx(top, abs=1e-7)
    assert checks["negative"]["engineering"] == "pass"
    assert not row["construction_approval"]


def test_larger_positive_moment_does_not_hide_top_failure():
    req = _trial(8, 0.85, 21, 5)
    req["materials_reinforcement"]["top_bar_count"] = 2
    result = _design(req)
    f = result.flexure
    assert result.disposition == "FAIL" and f.governing_tension_face == "bottom"
    assert f.bottom_moment_capacity_is_safe and not f.top_moment_capacity_is_safe
    assert f.top_moment_demand_kn_m == pytest.approx(143.20833333333)
    assert f.top_steel_required_mm2 == pytest.approx(707.061297421372)
    assert f.top_moment_capacity_kn_m == pytest.approx(128.298941754)


def test_lower_shear_on_other_face_can_govern_at_the_inflection():
    req = _trial(1.6, 0.624, 189)
    req["geometry_topology"].update(strap_width_mm=440, strap_effective_depth_mm=525)
    req["materials_reinforcement"].update(
        top_bar_diameter_mm=25, stirrup_spacing_mm=300
    )
    result = _design(req)
    assert result.flexure.is_safe and result.disposition == "FAIL"
    top, bottom = result.shear_checks
    assert top.factored_shear_demand_kn == pytest.approx(246.07003891050584)
    assert top.is_safe and top.shear_reserve_kn == pytest.approx(8.526148714962)
    assert result.shear == bottom and not bottom.is_safe
    assert bottom.shear_x_mm == pytest.approx(2788.757783657843)
    assert bottom.factored_shear_demand_kn == pytest.approx(172.59481779917354)
    assert (
        bottom.concrete_shear_capacity_kn + bottom.stirrup_shear_capacity_provided_kn
        == pytest.approx(170.68871118588655)
    )
    assert (
        result.actions.factored_clear_strap.governing_shear_demand_kn
        == top.factored_shear_demand_kn
    )
    req["materials_reinforcement"]["stirrup_spacing_mm"] = 250
    assert _design(req).disposition == "PASS"


@pytest.mark.parametrize(
    ("w", "face"), [(0, "top"), (32, "top"), (120, "bottom"), (130, "bottom")]
)
def test_no_artificial_opposite_demand_at_a_zero_or_single_sign(w, face):
    result = _design(_trial(5, 0.4, w, 4))
    span = result.actions.factored_clear_strap
    assert len(span.regions) == len(result.shear_checks) == 1
    assert span.regions[0].tension_face == face
    if w == 32:
        assert span.maximum_moment_kn_m == span.interior_face_moment_kn_m == 0
    if w == 120:
        assert span.minimum_moment_kn_m == span.exterior_face_moment_kn_m == 0
    other = "bottom" if face == "top" else "top"
    f = result.flexure
    assert getattr(f, other + "_moment_x_mm") is None
    assert getattr(f, other + "_moment_demand_kn_m") == 0
    assert (
        getattr(f, other + "_steel_required_mm2") == f.beam_minimum_steel_required_mm2
    )
    assert getattr(f, face + "_steel_required_mm2") is None


def test_revised_schedule_rechecks_anchorage_fit_and_service_bearing():
    req = DEMO["request"](5)
    assert _design(req).disposition == "PASS"
    req["materials_reinforcement"]["available_bottom_anchorage_interior_mm"] = 700
    result = _design(req)
    assert result.disposition == "FAIL" and not result.flexure.bottom_anchorage_is_safe
    assert result.flexure.bottom_moment_capacity_is_safe
    req = DEMO["request"](5)
    req["geometry_topology"]["strap_effective_depth_mm"] = 531
    result = _design(req)
    assert (
        result.disposition == "FAIL"
        and not result.flexure.top_effective_depth_is_possible
    )
    assert result.flexure.bottom_effective_depth_is_possible
    req = DEMO["request"](5)
    req["actions"]["allowable_gross_bearing_pressure_kn_per_m2"] = 100
    assert _design(req).disposition == "FAIL"


def test_actual_rows_drive_signed_faces_and_shear_after_json_reload():
    saved = strap_footing.load(DEMO["drawn_request"](4)).model_dump_json()
    loaded = strap_footing.load_json(saved)
    s = strap_footing.design(loaded).calculation.strength
    assert s.disposition == "FAIL" and s.placement.rows_supplied
    assert [v.effective_depth_mm for v in s.shear_checks] == [530, 532]
    assert s.flexure.top_moment_capacity_kn_m == pytest.approx(310.140840181)
    assert s.flexure.bottom_moment_capacity_kn_m == pytest.approx(172.440310653)
    assert s.flexure.bottom_steel_required_mm2 == pytest.approx(822.263604955)
    assert s.shear_checks[1].concrete_shear_capacity_kn == pytest.approx(86.5088814)
    assert s.shear_checks[1].stirrup_shear_capacity_provided_kn == pytest.approx(
        201.1442396
    )
    data = loaded.model_dump()
    bars = data["materials_reinforcement"]
    bars.update(
        top_bar_count=4,
        top_bar_diameter_mm=16,
        bottom_bar_count=5,
        bottom_bar_diameter_mm=20,
        top_row_from_top_mm=68,
        bottom_row_from_top_mm=530,
    )
    swapped = _design(data)
    assert swapped.actions == s.actions
    assert [v.effective_depth_mm for v in swapped.shear_checks] == [532, 530]
    assert not swapped.flexure.top_moment_capacity_is_safe
    assert swapped.flexure.bottom_moment_capacity_is_safe
    assert swapped.flexure.top_moment_capacity_kn_m == pytest.approx(
        s.flexure.bottom_moment_capacity_kn_m
    )
    assert swapped.flexure.bottom_development_length_required_mm == pytest.approx(
        906.25
    )
    bars["top_bar_count"] = 5
    assert _design(data).disposition == "PASS"
    bars["available_bottom_anchorage_interior_mm"] = 900
    assert not _design(data).flexure.bottom_anchorage_is_safe
    assert _design(data).disposition == "FAIL"


@pytest.mark.parametrize(
    "change",
    [
        {"nominal_cover_mm": 51},
        {"stirrup_diameter_mm": 12},
        {"top_row_from_top_mm": 101},
        {"bottom_row_from_top_mm": 499},
        {"first_side_row_from_top_mm": 103.99},
        {"first_side_row_from_top_mm": 265},
        {"side_face_vertical_spacing_mm": 20},
        {"top_bar_count": 6},
    ],
)
def test_saved_pass_does_not_survive_incompatible_cage_changes(change):
    req = DEMO["drawn_request"](5)
    bars = req["materials_reinforcement"]
    if "first_side_row_from_top_mm" in change:
        bars["first_side_row_from_top_mm"] = 104
    assert _design(req).disposition == "PASS"
    bars.update(change)
    assert _design(req).disposition == "FAIL"


def test_deeper_inactive_bottom_row_can_fail_minimum_steel():
    request = _trial(5, 0.4, 0)
    request["geometry_topology"]["strap_width_mm"] = 460
    for field in request["actions"]:
        if field.endswith("column_load_kn"):
            request["actions"][field] *= 65 / 150
    assert _design(request).disposition == "PASS"
    request["materials_reinforcement"].update(
        top_row_from_top_mm=70,
        bottom_row_from_top_mm=532,
        first_side_row_from_top_mm=175,
    )
    revised = _design(request)
    assert revised.flexure.bottom_moment_demand_kn_m == 0
    assert revised.flexure.bottom_minimum_steel_mm2 == pytest.approx(416.024)
    assert not revised.flexure.bottom_area_is_safe and revised.disposition == "FAIL"


def test_strain_limit_and_maximum_spacing_follow_their_own_depth():
    req = DEMO["request"](4)
    for field in req["actions"]:
        if field.endswith(("column_load_kn", "line_load_kn_per_m")):
            req["actions"][field] *= 2 / 3
    req["geometry_topology"].update(
        strap_overall_depth_mm=480, strap_effective_depth_mm=380
    )
    bars = req["materials_reinforcement"]
    bars.update(
        top_row_from_top_mm=90,
        bottom_row_from_top_mm=410,
        first_side_row_from_top_mm=190,
        side_face_vertical_spacing_mm=110,
        stirrup_spacing_mm=292.5,
        top_bar_count=4,
    )
    assert _design(req).disposition == "PASS"
    bars["top_row_from_top_mm"] = 91
    result = _design(req)
    assert result.disposition == "FAIL"
    assert [v.maximum_stirrup_spacing_mm for v in result.shear_checks] == [291.75, 300]
    assert (
        result.shear_checks[1].is_safe
        and not result.shear_checks[0].stirrup_spacing_is_safe
    )
    bars.update(top_row_from_top_mm=83, top_bar_count=5, stirrup_spacing_mm=250)
    assert _design(req).disposition == "PASS"
    # At 394 mm the old 0.46d check passed with insufficient tension strain.
    for y in (84, 86, 88):
        bars["top_row_from_top_mm"] = y
        s = _design(req)
        layer = s.flexure.top_supplied_flexure
        assert layer.tension_strain < 0.002 + 500 / 230000
        assert layer.resistance_kn_m is layer.moment_passed is None
        assert s.flexure.top_moment_utilization is None
        assert abs(layer.force_residual_n) < 1e-5
        assert s.disposition == "FAIL"
        assert (
            s.flexure.top_area_is_safe and not s.flexure.top_section_is_under_reinforced
        )


@pytest.mark.parametrize(("drawn", "passes"), [(False, 109), (True, 124)])
def test_st1_grid_from_right_free_body_and_developed_tension_rows(drawn, passes):
    # All rows in this grid reach the plateau and satisfy minimum steel.
    # The two pad reactions are 6 and 8 m² at 150 kPa net factored pressure.
    good = 0
    for length in range(5, 11):
        for xc in (0.4, 0.55, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1, 1.05):
            for count in range(2, 6):
                data = _trial(length, xc, 21, count)
                bars = data["materials_reinforcement"]
                if drawn:
                    bars.update(
                        top_row_from_top_mm=70,
                        bottom_row_from_top_mm=532,
                        first_side_row_from_top_mm=175,
                    )
                s = _design(data)
                p2 = data["actions"]["factored_interior_column_load_kn"]
                # z runs from the right pad face back to the left face, in m.
                z = max(0, min(length, (1200 - p2) / 21))
                moments = [
                    (1200 - p2) * (1.25 + i) - 10.5 * i * i for i in (0, z, length)
                ]
                demands = (min(0, *moments), max(0, *moments))
                ok = True
                for f, m, n, dia, d in [
                    ("top", demands[0], 5, 20, 530 if drawn else 500),
                    ("bottom", demands[1], count, 16, 532 if drawn else 500),
                ]:
                    force = n * math.pi * (dia / 2) ** 2 * 500 / 1.15
                    x = force / (0.36 * 30 * 350)
                    assert 0.0035 * (d / x - 1) > 0.002 + 500 / 230000
                    resistance = force * (d - 0.42 * x) * 1e-6
                    assert getattr(
                        s.flexure, f + "_moment_signed_kn_m"
                    ) == pytest.approx(m, abs=1e-8)
                    assert getattr(
                        s.flexure, f + "_moment_capacity_kn_m"
                    ) == pytest.approx(resistance, abs=1e-7)
                    ok &= abs(m) <= resistance
                assert s.is_safe_within_supported_scope == ok
                good += ok
    assert good == passes


def test_public_decision_preserves_the_failed_face_and_rejects_stale_evidence():
    q = strap_footing.load(DEMO["drawn_request"](4))
    failed = strap_footing.design(strap_footing.load_json(q.model_dump_json()))
    view = summarize(failed)
    assert (
        view.governing["peak_moment"] == "top" and view.governing["flexure"] == "bottom"
    )
    rows = {c.check: c for c in view.checks}
    assert rows["top.moment"].value == pytest.approx(-198.1607142857)
    assert rows["bottom.moment"].effective_depth_mm == 532
    assert rows["bottom.moment"].flexure_utilization == pytest.approx(1.02059652897)
    assert {"bottom.area", "bottom.moment"} <= set(view.failed_checks)
    assert not view.eligible
    passed = strap_footing.design(strap_footing.load(DEMO["drawn_request"](5)))
    assert summarize(passed).eligible
    assert summarize(passed, current_request=q).status == "STALE"
    swapped = replace(passed, calculation=failed.calculation)
    assert not swapped.is_ok and summarize(swapped).status == "STALE"
    bad = q.model_copy(
        update={"actions": q.actions.model_copy(update={"horizontal_kn": 13})}
    )
    for operation in (strap_footing.load, strap_footing.design):
        with pytest.raises(strap_footing.InputContractError):
            operation(bad)


@pytest.mark.parametrize("fy", [415, 500])
def test_strain_boundary_keeps_equilibrium_and_withholds_invalid_capacity(fy):
    data = _trial(9, 0.75, 21, 4)
    for field in data["actions"]:
        if field.endswith(("column_load_kn", "line_load_kn_per_m")):
            data["actions"][field] *= 0.35
    x = 5 * math.pi * 100 * fy / (1.15 * 0.36 * 30 * 350)
    d = x * (1 + (0.002 + fy / 230000) / 0.0035)
    for shift in (-1e-5, 0, 1e-5):
        data["geometry_topology"].update(
            strap_overall_depth_mm=d + 85 + shift, strap_effective_depth_mm=d - 5
        )
        data["materials_reinforcement"].update(
            steel_grade_nmm2=fy,
            top_row_from_top_mm=85,
            bottom_row_from_top_mm=d + 17 + shift,
            first_side_row_from_top_mm=150,
            side_face_vertical_spacing_mm=100,
            stirrup_spacing_mm=180,
        )
        result = strap_footing.design(strap_footing.load(data))
        row = result.calculation.strength.flexure.top_supplied_flexure
        assert abs(row.force_residual_n) < 1e-5
        assert row.strain_passed == (shift >= 0)
        if shift < 0:
            view = summarize(result)
            assert (
                "top.strain" in view.failed_checks and "top.moment" in view.open_checks
            )
            assert view.status == "FAIL" and not view.eligible
        else:
            assert row.neutral_axis_mm == pytest.approx(x, abs=1e-8)
            assert result.is_ok
