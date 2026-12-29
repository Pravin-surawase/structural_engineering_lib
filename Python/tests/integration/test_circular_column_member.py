"""Replay independent circular tied and spiral cases through the public API."""

from __future__ import annotations

import importlib
import json
from copy import deepcopy
from math import cos, pi, sin
from pathlib import Path
from xml.etree import ElementTree

import pytest

from structural_lib import get_supported_is456_capability_document
from structural_lib.core.errors import InputContractError
from structural_lib.design.is456 import column

_ROOT = Path(__file__).resolve().parents[3]
_REFERENCE = json.loads(
    (_ROOT / "docs/verification/library-029-col05-circular-column.json").read_text()
)
_CASES = _REFERENCE["cases"]
_TOL = _REFERENCE["tolerances"]
_NS = {"s": "http://www.w3.org/2000/svg"}


def _ray(actual, expected):
    for key in ("capacity_knm", "mx_knm", "my_knm"):
        assert actual[key] == pytest.approx(
            expected[key], abs=_TOL["moment_knm"], rel=0
        )
    assert actual["xu_mm"] == pytest.approx(expected["xu_mm"], abs=_TOL["xu_mm"], rel=0)
    assert (
        abs((actual["normal_deg"] - expected["normal_deg"] + 180) % 360 - 180)
        <= _TOL["normal_deg"]
    )
    for key in ("axial_residual_kn", "transverse_residual_knm"):
        assert abs(actual[key]) <= _TOL["residual_kn_or_knm"]


@pytest.mark.parametrize("case", tuple(_CASES))
def test_circular_member_frozen_cases(case):
    row = _CASES[case]
    request = column.load_circular_member(row["request"])
    assert request == column.load_circular_member(request.model_dump_json())
    result = column.check_circular_member(request)
    calc = result.calculation
    expected = row["expected"]
    assert result.qualified_review_required
    assert result.engineering_status == expected["member_status"]
    for key in ("strength_status", "restraint_status", "spiral_enhancement_eligible"):
        assert calc[key] == expected[key]
    for key in (
        "gross_area_mm2",
        "steel_area_mm2",
        "gross_inertia_mm4",
        "minimum_eccentricity_mm",
        "puz_kn",
    ):
        assert calc[key] == pytest.approx(expected[key], rel=1e-10)
    assert calc["detail"] == pytest.approx(expected["detail"], rel=1e-10)

    strength = calc["strength"]
    if "strength" in expected:
        wanted = expected["strength"]
        assert strength["method"] == wanted["method"]
        assert strength["enhancement_factor"] == wanted["enhancement_factor"]
        assert strength["governing_ratio"] == pytest.approx(
            wanted["governing_ratio"], abs=_TOL["ratio"], rel=0
        )
        if wanted["method"] == "short_axial":
            for key in ("axial_capacity_kn", "tied_axial_capacity_kn"):
                assert strength[key] == pytest.approx(wanted[key], abs=0.01, rel=0)
        else:
            for key in ("contour_ratio", "direct_ratio", "alpha_n"):
                assert strength[key] == pytest.approx(
                    wanted[key], abs=_TOL["ratio"], rel=0
                )
            assert strength["minimum_eccentricity_ratios"] == pytest.approx(
                wanted["minimum_eccentricity_ratios"], abs=_TOL["ratio"], rel=0
            )
            for axis, ray in wanted["axes"].items():
                _ray(strength["axes"][axis], ray)
            if "demand" in wanted:
                _ray(strength["demand"], wanted["demand"])
            else:
                assert strength["demand"] is None
    else:
        assert strength is None

    drawing = column.render_circular_member_svg(result)
    report = column.render_circular_member_html(result)
    payload = json.loads(json.dumps(result.to_dict(), allow_nan=False))
    assert payload["envelope"]["result_identity"]["input_hash"] in drawing
    assert drawing in report
    assert f"Engineering status {expected['member_status']}" in report
    svg = ElementTree.fromstring(drawing)
    steel = request.reinforcement
    centre = request.geometry.diameter_mm / 2
    circles = svg.findall("s:circle", _NS)
    assert float(circles[0].attrib["r"]) == centre
    bar_circles = circles[1:]
    if steel.transverse is not None:
        hoop, *bar_circles = bar_circles
        assert steel.transverse.tie_id in hoop.findtext("s:title", namespaces=_NS)
        assert (
            2 * float(hoop.attrib["r"])
            == expected["detail"]["transverse_centreline_diameter_mm"]
        )
    assert len(bar_circles) == steel.bar_count
    for i, circle in enumerate(bar_circles):
        angle = steel.first_bar_angle_deg * pi / 180 + 2 * pi * i / steel.bar_count
        assert circle.findtext("s:title", namespaces=_NS) == f"B{i + 1:02d}"
        assert float(circle.attrib["cx"]) == pytest.approx(
            centre + steel.ring_radius_mm * cos(angle)
        )
        assert float(circle.attrib["cy"]) == pytest.approx(
            centre + steel.ring_radius_mm * sin(angle)
        )


def test_outside_longitudinal_bar_rejected():
    request = deepcopy(_CASES["tied"]["request"])
    request["reinforcement"]["ring_radius_mm"] = 220
    with pytest.raises(InputContractError):
        column.load_circular_member(request)


def test_circular_profile_resolves_from_capability_document():
    doc = get_supported_is456_capability_document()
    capability = next(
        item for item in doc["capabilities"] if item["capability_id"] == "column"
    )
    profile = next(
        item
        for item in capability["python_profiles"]
        if item["operation"] == "check_circular_member"
    )
    module = importlib.import_module(profile["module"])
    assert (_ROOT / profile["example"]).is_file()
    request = getattr(module, profile["loader"])(_CASES["spiral"]["request"])
    assert request.schema_version == profile["request_schema"]
    result = getattr(module, profile["operation"])(request)
    assert result.workflow_id == profile["workflow_id"]
    assert result.engineering_status == "PASS"


@pytest.mark.parametrize(
    "pitch,turns,offset,status,factor",
    [
        (40, 1.5, 0, "PASS", 1.05),
        (45, 1.5, 0, "FAIL", 1.0),
        (40, None, 0, "HOLD", 1.0),
        (40, 1, 0, "FAIL", 1.0),
        (40, 1.5, -4, "FAIL", 1.0),
        (45, None, 0, "FAIL", 1.0),
    ],
)
def test_cl02_axial_credit_requires_anchored_contacting_spiral(
    pitch, turns, offset, status, factor
):
    data = deepcopy(_CASES["spiral"]["request"])
    data["actions"].update(mx_knm=0, my_knm=0)
    steel = data["reinforcement"]
    steel["ring_radius_mm"] = 167 + offset
    steel["transverse"].update(diameter_mm=8, pitch_mm=pitch, end_extra_turns=turns)
    request = column.load_circular_member(json.dumps(data))
    result = column.check_circular_member(request)
    calc = result.calculation
    assert result.engineering_status == status
    assert calc["spiral_enhancement_eligible"] is (factor > 1)
    assert calc["strength"]["enhancement_factor"] == factor
    base = (12 * (pi * 225**2 - 800 * pi) + 0.67 * 500 * 800 * pi) / 1000
    assert calc["strength"]["axial_capacity_kn"] == pytest.approx(
        base * factor, abs=1e-9
    )
    assert f"Applied spiral factor {factor:g}" in column.render_circular_member_html(
        result
    )
    if turns is None:
        assert "COLUMN.SPIRAL_END_ANCHORAGE_EVIDENCE" in {e.code for e in result.issues}


@pytest.mark.parametrize(
    ("length", "method"), [(3750, "short_axial"), (3750.01, "fixed_compression")]
)
def test_eligible_spiral_does_not_enhance_interaction(length, method):
    data = deepcopy(_CASES["spiral"]["request"])
    data["actions"].update(mx_knm=0, my_knm=0)
    data["geometry"]["unsupported_length_mm"] = length
    data["reinforcement"]["transverse"]["pitch_mm"] = 40
    calc = column.check_circular_member(column.load_circular_member(data)).calculation
    assert calc["spiral_enhancement_eligible"]
    assert calc["strength"]["method"] == method
    assert calc["strength"]["enhancement_factor"] == (
        1.05 if method == "short_axial" else 1
    )


@pytest.mark.parametrize(
    "length,expected",
    [(1350, "HOLD"), (1350.01, "PASS"), (5399.99, "PASS"), (5400, "HOLD")],
)
def test_short_column_interval_uses_effective_length(length, expected):
    raw = deepcopy(_CASES["tied"]["request"])
    raw["actions"]["check_station_mm"] = 1000
    raw["geometry"]["unsupported_length_mm"] = length
    result = column.check_circular_member(column.load_circular_member(raw))
    assert result.engineering_status.value == expected
    assert (result.calculation["strength"] is not None) == (expected == "PASS")


@pytest.mark.parametrize(
    "count,bar,diameter,boundary", [(16, 25, 500, 0.04), (20, 28, 1400, 0.008)]
)
def test_circular_steel_fraction_boundaries(count, bar, diameter, boundary):
    raw = deepcopy(_CASES["tied"]["request"])
    raw["actions"].update(mx_knm=0, my_knm=0)
    for d in (diameter - 0.001, diameter, diameter + 0.001):
        raw["geometry"].update(diameter_mm=d, unsupported_length_mm=6 * d)
        raw["reinforcement"].update(
            bar_count=count, bar_diameter_mm=bar, ring_radius_mm=d / 2 - 50 - bar / 2
        )
        result = column.check_circular_member(column.load_circular_member(raw))
        if d == diameter:
            assert result.calculation["steel_ratio"] == boundary
        expected = 0.008 <= count * bar**2 / d**2 <= 0.04
        assert result.engineering_status.value == ("PASS" if expected else "FAIL")


@pytest.mark.parametrize("radius,status", [(169, "HOLD"), (169.01, "FAIL")])
def test_room_for_minimum_transverse_steel_without_a_submitted_ring(radius, status):
    raw = deepcopy(_CASES["missing_transverse"]["request"])
    raw["reinforcement"]["ring_radius_mm"] = radius
    result = column.check_circular_member(column.load_circular_member(raw))
    assert result.engineering_status.value == status
    assert any(i.code == "COLUMN.MINIMUM_HOOP_ROOM" for i in result.issues) == (
        status == "FAIL"
    )


def test_section_revalidates_typed_input_and_binds_geometry_and_strength():
    request = column.load_circular_member(_CASES["tied"]["request"])
    unbraced = request.model_copy(
        update={"geometry": request.geometry.model_copy(update={"braced": False})}
    )
    with pytest.raises(InputContractError):
        column.load_circular_member(unbraced)
    with pytest.raises(InputContractError):
        column.check_circular_member(unbraced)
    result = column.check_circular_member(request)
    result.calculation["bars"][0]["x_from_left_mm"] -= 75
    with pytest.raises(InputContractError):
        column.render_circular_member_svg(result)
    result = column.check_circular_member(request)
    result.calculation["strength"]["governing_ratio"] = 0.01
    with pytest.raises(InputContractError):
        column.render_circular_member_html(result)
