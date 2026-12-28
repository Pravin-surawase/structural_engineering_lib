"""Physical column entry-point, independent reference and export verification."""

from __future__ import annotations

import json
import runpy
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import EngineeringStatus, FreshnessStatus
from structural_lib.design.is456 import column

ROOT = Path(__file__).resolve().parents[3]
EXAMPLE = ROOT / "Python/examples/four_corner_column_member.py"
BUILD_INPUT = runpy.run_path(str(EXAMPLE))["member_input"]
FIXTURE = json.loads(
    (ROOT / "docs/verification/library-027-four-corner-column.json").read_text(
        encoding="utf-8"
    )
)


@pytest.mark.parametrize("axis", ("x", "y"))
def test_physical_column_matches_independent_reference_and_section_layers(axis):
    request = column.load_four_corner_member(BUILD_INPUT(axis))
    assert column.load_four_corner_member(request.model_dump_json()) == request
    result = column.check_four_corner_member(request)
    expected = FIXTURE["axes"][axis]["expected"]
    cage, strength = result.calculation["cage"], result.calculation["strength"]
    assert result.engineering_status == "PASS"
    assert result.envelope.overall_status == "PASS"
    assert result.qualified_review_required
    for field in (
        "supplied_steel_area_mm2",
        "steel_ratio",
        "bar_centroid_offset_mm",
        "minimum_tie_diameter_mm",
        "maximum_tie_spacing_mm",
    ):
        assert cage[field] == pytest.approx(expected[field], abs=1e-8, rel=0)
    assert [(bar["x_from_left_mm"], bar["y_from_top_mm"]) for bar in cage["bars"]] == [
        (60, 60),
        (240, 60),
        (240, 340),
        (60, 340),
    ]
    tolerances = FIXTURE["owner_comparison_tolerances"]
    for field, reference in (
        ("utilization_ratio", "continuous_utilization"),
        ("Pu_cap_kN", "continuous_pu_capacity_kn"),
        ("Mu_cap_kNm", "continuous_mu_capacity_knm"),
    ):
        assert strength[field] == pytest.approx(
            expected[reference], abs=tolerances[field], rel=0
        )
    assert strength["e_min_mm"] == expected["minimum_eccentricity_mm"]
    assert result.calculation["effective_length_mm"] == expected["effective_length_mm"]

    # Rotate the actual four bars into the selected section depth coordinates.
    width, depth = (300, 400) if axis == "x" else (400, 300)
    coordinate = "y_from_top_mm" if axis == "x" else "x_from_left_mm"
    depths = sorted({bar[coordinate] for bar in cage["bars"]})
    section = column.layered_section_response(
        column.load_layered_section(
            {
                "b_mm": width,
                "D_mm": depth,
                "xu_mm": expected["xu_mm"],
                "fck_nmm2": 25,
                "fy_nmm2": 415,
                "layers": [
                    {"depth_from_top_mm": y, "count": 2, "diameter_mm": 20}
                    for y in depths
                ],
            }
        )
    )
    assert section.axial_kn == pytest.approx(
        expected["continuous_pu_capacity_kn"], abs=1e-6, rel=0
    )
    assert section.centroid_moment_knm == pytest.approx(
        expected["continuous_mu_capacity_knm"], abs=1e-6, rel=0
    )

    html = column.render_four_corner_member_html(result)
    payload = json.loads(json.dumps(result.to_dict(), allow_nan=False))
    assert payload["envelope"]["result_identity"]["input_hash"] in html
    for check in payload["calculation"]["checks"]:
        assert check["code"] in html
    for bar in cage["bars"]:
        assert f"<td>{bar['bar_id']}</td>" in html
    assert "<strong>Engineering status PASS</strong>" in html


@pytest.mark.parametrize(
    ("field", "value", "codes"),
    (
        ("corner_inset_mm", 0, {"COLUMN.TIE_ENCLOSURE"}),
        ("longitudinal_bar_diameter_mm", 12, {"COLUMN.STEEL_MIN"}),
        ("nominal_cover_mm", 180, {"COLUMN.BAR_CENTRES", "COLUMN.TIE_BEND_FIT"}),
    ),
)
def test_inadequate_physical_arrangement_is_a_failed_result(field, value, codes):
    payload = BUILD_INPUT()
    payload["reinforcement"][field] = value
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.engineering_status == "FAIL"
    assert codes <= {issue.code for issue in result.issues}


def test_long_face_is_checked_instead_of_average_perimeter_spacing():
    payload = BUILD_INPUT()
    payload["geometry"]["D_mm"] = 500
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.engineering_status == "FAIL"
    assert "COLUMN.PERIPHERAL_SPACING" in {issue.code for issue in result.issues}


@pytest.mark.parametrize(
    ("field", "value", "code"),
    (
        ("diameter_mm", 4, "COLUMN.TIE_DIAMETER"),
        ("spacing_mm", 350, "COLUMN.TIE_SPACING"),
        ("closed", False, "COLUMN.TIE_CLOSED"),
        ("hook_tail_mm", 47, "COLUMN.TIE_HOOK_TAIL"),
        ("hook_tail_mm", 2000, "COLUMN.TIE_HOOK_FIT"),
        ("hook_angle_deg", 90, "COLUMN.TIE_HOOK_ANGLE"),
        ("internal_bend_radius_mm", 15, "COLUMN.TIE_BEND_RADIUS"),
    ),
)
def test_actual_tie_decisions_survive_the_html_export(field, value, code):
    payload = BUILD_INPUT()
    payload["reinforcement"]["tie"][field] = value
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.engineering_status == "FAIL"
    assert code in {issue.code for issue in result.issues}
    html = column.render_four_corner_member_html(result)
    assert "<strong>Engineering status FAIL</strong>" in html
    assert code in html


def test_missing_tie_and_slender_scope_hold_capacity():
    payload = BUILD_INPUT()
    payload["reinforcement"]["tie"] = None
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.engineering_status == "HOLD"
    assert result.calculation["cage"] is None
    assert result.calculation["strength"] is None
    assert {issue.code for issue in result.issues} == {"COLUMN.TIE_REQUIRED"}
    assert "Engineering status HOLD" in column.render_four_corner_member_html(result)

    payload = BUILD_INPUT()
    payload["geometry"].update(
        unsupported_length_mm=6000, end_condition="HINGED_HINGED"
    )
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.engineering_status == "HOLD"
    assert result.calculation["strength"] is None
    assert "COLUMN.SHORT_PROFILE" in {issue.code for issue in result.issues}


def test_minimum_eccentricity_uses_the_actual_unsupported_length():
    payload = BUILD_INPUT()
    payload["actions"]["moment_knm"] = 0
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.calculation["strength"]["Mu_kNm"] == 10


@pytest.mark.parametrize(
    "change", ("nonfinite", "coercion", "unknown_field", "duplicate_key")
)
def test_public_loader_rejects_malformed_input(change):
    payload = BUILD_INPUT()
    if change == "nonfinite":
        payload["actions"]["pu_kn"] = float("nan")
    if change == "coercion":
        payload["geometry"]["braced"] = 1
    if change == "unknown_field":
        payload["reinforcement"]["bar_count"] = 6
    if change == "duplicate_key":
        payload = json.dumps(payload).replace(
            '"pu_kn": 500', '"pu_kn": 500, "pu_kn": 800'
        )
    with pytest.raises(InputContractError):
        column.load_four_corner_member(payload)


def test_example_writes_consistent_json_and_html_controls(tmp_path):
    completed = subprocess.run(
        [sys.executable, str(EXAMPLE), "--output-dir", str(tmp_path)],
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
    )
    summary = json.loads(completed.stdout)
    assert {key: value["status"] for key, value in summary.items()} == {
        "axis_x": "PASS",
        "axis_y": "PASS",
        "overload": "FAIL",
        "insufficient_tie": "FAIL",
        "missing_tie": "HOLD",
    }
    for name, expected in summary.items():
        payload = json.loads((tmp_path / f"{name}.json").read_text(encoding="utf-8"))
        html = (tmp_path / f"{name}.html").read_text(encoding="utf-8")
        assert payload["envelope"]["engineering_status"] == expected["status"]
        assert expected["input_hash"] in html
        for field in ("strength_status", "restraint_status", "governing_axis"):
            assert expected[field] == payload["calculation"][field]
        assert (
            expected["utilization"] == payload["calculation"]["governing_utilization"]
        )
        assert f"Engineering status {expected['status']}" in html


@pytest.mark.parametrize(
    ("fck", "moment", "expected"),
    [(60, 50, "PASS"), (60.000001, 50, "HOLD"), (80, 50, "HOLD"), (80, 500, "FAIL")],
)
def test_member_needs_evidence_above_m60_without_hiding_failures(fck, moment, expected):
    payload = BUILD_INPUT()
    payload["materials"]["fck_nmm2"] = fck
    payload["actions"]["moment_knm"] = moment
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.envelope.overall_status == expected
    assert result.calculation["strength"]["is_safe"] is (expected != "FAIL")
    html = column.render_four_corner_member_html(result)
    assert ("COLUMN.CONCRETE_PROFILE" in html) is (fck > 60)
    assert f"Engineering status {expected}" in html


@pytest.mark.parametrize("offset", (-1, 1))
def test_saved_cage_and_report_keep_nominal_limit_with_minimum_eccentricity(offset):
    payload = BUILD_INPUT()
    # Four 20 mm bars. The 20 mm design eccentricity reaches the
    # nominal ceiling before the raw section loses moment resistance.
    payload["actions"].update(pu_kn=1536.8415643178976 + offset, moment_knm=0)
    saved = column.load_four_corner_member(payload).model_dump_json()
    result = column.check_four_corner_member(column.load_four_corner_member(saved))
    status = "PASS" if offset < 0 else "FAIL"
    strength = result.calculation["strength"]
    assert (strength["Pu_cap_kN"], strength["Mu_cap_kNm"]) == (1536.84, 30.74)
    # Retain the original X transition, but the Y minimum already fails.
    assert not result.calculation["orthogonal_minimum"]["is_safe"]
    assert result.engineering_status == result.envelope.overall_status == "FAIL"
    assert (
        f"COLUMN.PM_STRENGTH</td><td>{status}<"
        in column.render_four_corner_member_html(result)
    )


@pytest.mark.parametrize(("p", "status"), [(1450, "PASS"), (1500, "FAIL")])
@pytest.mark.parametrize("axis", ["x", "y"])
def test_saved_corner_cage_checks_other_axis_even_when_selected_axis_passes(
    p, status, axis
):
    # Independent strip integration at 1500 kN gives 37.9852 and 26.6500 kNm.
    # Each 20 mm minimum requires 30 kNm. At 1450 the weak axis gives 31.9965.
    data = BUILD_INPUT(axis)
    data["actions"].update(pu_kn=p, moment_knm=5)
    if axis == "y":
        data["geometry"].update(b_mm=400, D_mm=300)
    request = column.load_four_corner_member(json.dumps(data))
    result = column.check_four_corner_member(request)
    report = column.render_four_corner_member_html(result)
    calc = result.to_dict()["calculation"]
    assert calc["strength"]["is_safe"]
    minimum = calc["orthogonal_minimum"]
    assert minimum["axis"] != axis and minimum["Mu_kNm"] == p * 0.02
    assert minimum["is_safe"] is (status == "PASS")
    assert calc["strength_status"] == status and calc["restraint_status"] == "PASS"
    assert calc["governing_axis"] == minimum["axis"]
    assert calc["governing_utilization"] == minimum["utilization_ratio"]
    assert f"Separate minimum</td><td>{minimum['axis'].upper()}" in report
    assert f"<td>{minimum['Mu_cap_kNm']}</td>" in report
    assert result.engineering_status == status
    assert f"COLUMN.ORTHOGONAL_MINIMUM</td><td>{status}<" in report


@pytest.mark.parametrize(
    ("diameter", "capacity", "verdict"), [(6, 1475.48, "PASS"), (8, 1473.61, "FAIL")]
)
def test_supplied_tie_moves_the_reinforcement_and_changes_the_weak_axis(
    diameter, capacity, verdict
):
    # Four discrete bar forces, net of concrete, with exact piecewise Simpson
    # integration. Solving M/N = 20 mm gives 1475.481258 and 1473.606105 kN.
    payload = BUILD_INPUT()
    payload["actions"].update(pu_kn=1474, moment_knm=0)
    payload["reinforcement"]["tie"]["diameter_mm"] = diameter
    result = column.check_four_corner_member(
        column.load_four_corner_member(json.dumps(payload))
    )
    calc = result.to_dict()["calculation"]
    assert calc["cage"]["bar_centroid_offset_mm"] == 52 + diameter
    assert calc["strength"]["is_safe"] and calc["restraint_status"] == "PASS"
    assert calc["orthogonal_minimum"]["Pu_cap_kN"] == capacity
    assert calc["governing_axis"] == "y"
    assert result.engineering_status == calc["strength_status"] == verdict
    assert (
        f"Governing axis Y · utilization {calc['governing_utilization']}"
        in column.render_four_corner_member_html(result)
    )


@pytest.mark.parametrize(
    ("load", "status"), [(1473.60609, "PASS"), (1473.60612, "FAIL")]
)
def test_rounded_weak_axis_unity_does_not_set_status(load, status):
    payload = BUILD_INPUT()
    payload["actions"].update(pu_kn=load, moment_knm=5)
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.calculation["governing_utilization"] == 1
    assert result.engineering_status == status


@pytest.mark.parametrize(
    ("inset", "pitch", "radius", "failure"),
    [
        (1.75735, 300, 16, "COLUMN.TIE_ENCLOSURE"),
        (1.75737, 300, 16, None),
        (2, 8, 4, None),
        (2, 7.999, 16, "COLUMN.TIE_LEVELS"),
        (2, 300, 3.999, "COLUMN.TIE_BEND_RADIUS"),
        (2.001, 300, 16, "COLUMN.PERIMETER_RESTRAINT_INSET"),
        (50, 300, 16, "COLUMN.PERIMETER_RESTRAINT_INSET"),
        (87, 300, 16, "COLUMN.BAR_FIT"),
    ],
)
def test_corner_restraint_and_bar_fit_have_different_strength_consequences(
    inset, pitch, radius, failure
):
    # Tangency at (16 - 10) * (1 - 1/sqrt(2)) = 1.757359... mm.
    payload = BUILD_INPUT()
    steel = payload["reinforcement"]
    steel.update(corner_inset_mm=inset, project_required_bend_radius_mm=0)
    steel["tie"].update(spacing_mm=pitch, internal_bend_radius_mm=radius)
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    calc = result.calculation
    assert (
        result.engineering_status
        == calc["restraint_status"]
        == ("FAIL" if failure else "PASS")
    )
    if failure:
        assert failure in {item.code for item in result.issues}
    if failure == "COLUMN.BAR_FIT":
        assert calc["strength"] is calc["orthogonal_minimum"] is None
        assert calc["strength_status"] == "HOLD"
    else:
        assert calc["strength_status"] == "PASS"


@pytest.mark.parametrize(
    ("length", "grade", "status"),
    [(900, 25, "HOLD"), (900.001, 20, "PASS"), (3000, 15, "FAIL"), (3600, 25, "HOLD")],
)
def test_physical_column_application_limits(length, grade, status):
    payload = BUILD_INPUT()
    payload["geometry"].update(
        end_condition="HINGED_HINGED", unsupported_length_mm=length
    )
    payload["materials"]["fck_nmm2"] = grade
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert result.engineering_status == result.calculation["strength_status"] == status
    if status == "HOLD":
        assert result.calculation["strength"] is None


def test_missing_tie_keeps_known_failures_without_inventing_bar_centres():
    payload = BUILD_INPUT()
    payload["reinforcement"].update(tie=None, nominal_cover_mm=20)
    payload["actions"]["pu_kn"] = 2200
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    calc = result.calculation
    assert (
        result.engineering_status
        == calc["strength_status"]
        == calc["restraint_status"]
        == "FAIL"
    )
    assert calc["strength"] is calc["cage"] is None
    assert {"COLUMN.AXIAL_CEILING", "COLUMN.COVER", "COLUMN.TIE_REQUIRED"} <= {
        i.code for i in result.issues
    }
    payload["reinforcement"].update(longitudinal_bar_diameter_mm=10)
    result = column.check_four_corner_member(column.load_four_corner_member(payload))
    assert {"COLUMN.BAR_DIAMETER", "COLUMN.STEEL_MIN"} <= {
        i.code for i in result.issues
    }


def test_copied_request_cannot_bypass_declared_axis_or_bracing():
    request = column.load_four_corner_member(BUILD_INPUT())
    invalid = request.actions.model_copy(update={"bending_axis": "z"})
    with pytest.raises(InputContractError):
        column.load_four_corner_member({**BUILD_INPUT(), "actions": invalid})
    with pytest.raises(InputContractError):
        column.check_four_corner_member(request.model_copy(update={"actions": invalid}))
    unbraced = request.geometry.model_copy(update={"braced": False})
    with pytest.raises(InputContractError):
        column.check_four_corner_member(
            request.model_copy(update={"geometry": unbraced})
        )


def test_changed_case_steel_or_verdict_cannot_reuse_a_checked_report():
    request = column.load_four_corner_member(BUILD_INPUT())
    result = column.check_four_corner_member(request)
    other = column.load_four_corner_member(BUILD_INPUT("y"))
    failed = column.check_four_corner_member(
        column.load_four_corner_member(
            {
                **BUILD_INPUT(),
                "actions": {"pu_kn": 1500, "moment_knm": 5, "bending_axis": "x"},
            }
        )
    )
    for invalid in (
        replace(result, request=other),
        replace(
            failed,
            envelope=replace(
                failed.envelope, engineering_status=EngineeringStatus.PASS
            ),
        ),
    ):
        assert not invalid.is_safe
        assert invalid.to_dict()["envelope"]["overall_status"] == "STALE"
        with pytest.raises(InputContractError):
            column.render_four_corner_member_html(invalid)
    stale = replace(
        result,
        envelope=replace(result.envelope, freshness_status=FreshnessStatus.STALE),
    )
    assert "Overall status STALE" in column.render_four_corner_member_html(stale)
    result.calculation["cage"]["bars"][0]["x_from_left_mm"] = 655
    assert not result.is_safe
    assert result.to_dict()["envelope"]["overall_status"] == "STALE"
    with pytest.raises(InputContractError):
        column.render_four_corner_member_html(result)
