"""Replay frozen COL04 cases through the public package and output renderers."""

from __future__ import annotations

import importlib
import json
import math
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from xml.etree import ElementTree

import pytest

from structural_lib import get_supported_is456_capability_document
from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import FreshnessStatus
from structural_lib.design.is456 import column

_ROOT = Path(__file__).resolve().parents[3]
_REFERENCE = json.loads(
    (_ROOT / "docs/verification/library-029-col04-slender-column.json").read_text()
)
_CASES = _REFERENCE["cases"]
_TOL = _REFERENCE["tolerances"]
_SVG_NS = {"s": "http://www.w3.org/2000/svg"}


def _approx(expected, tolerance):
    return pytest.approx(expected, abs=_TOL[tolerance], rel=0)


def _ray(actual, expected):
    for field in ("mx_knm", "my_knm", "capacity_knm"):
        assert actual[field] == _approx(expected[field], "moment_knm")
    assert actual["xu_mm"] == _approx(expected["xu_mm"], "xu_mm")
    for field in ("axial_residual_kn", "transverse_residual_knm"):
        assert abs(actual[field]) <= _TOL["residual_kn_or_knm"]


@pytest.mark.parametrize("case", tuple(_CASES))
def test_col04_against_frozen_references(case):
    row = _CASES[case]
    expected = row["expected"]
    if expected["member_status"] == "REJECT":
        for payload in (row["request"], json.dumps(row["request"])):
            with pytest.raises(InputContractError) as caught:
                column.load_slender_rectangular_member(payload)
            assert caught.value.issues[0].code == expected["issue"]
        return

    request = column.load_slender_rectangular_member(row["request"])
    assert column.load_slender_rectangular_member(request.model_dump_json()) == request
    result = column.check_slender_rectangular_member(request)
    calculation = result.calculation
    assert result.qualified_review_required
    assert result.engineering_status == expected["member_status"]
    assert calculation["restraint_status"] == expected["restraint_status"]
    assert calculation["strength_status"] == expected["strength_status"]
    assert calculation["basis"] == request.actions.basis
    assert calculation["combination_id"] == request.actions.combination_id
    assert calculation["analysis_revision"] == request.analysis_revision
    for axis, targets in expected["axes"].items():
        actual = calculation["axes"][axis]
        assert actual["classification"] == targets["classification"]
        assert actual["slenderness"] == _approx(targets["slenderness"], "ratio")
        for field in (
            "minimum_eccentricity_mm",
            "initial_moment_knm",
            "end_floor_knm",
            "additional_moment_knm",
        ):
            assert actual[field] == _approx(targets[field], "moment_knm")

    strength = calculation["strength"]
    if "issue" in expected:
        assert strength is None
        assert expected["issue"] in {issue.code for issue in result.issues}
    else:
        assert strength["puz_kn"] == _approx(expected["puz_kn"], "residual_kn_or_knm")
        assert strength["alpha_n"] == _approx(expected["alpha_n"], "ratio")
        assert strength["governing_id"] == expected["governing_id"]
        assert strength["governing_ratio"] == _approx(
            expected["governing_ratio"], "ratio"
        )
        for axis, ray in expected["capacities"].items():
            _ray(strength["axes"][axis], ray)
        assert strength["minimum_eccentricity_ratios"] == _approx(
            expected["minimum_eccentricity_ratios"], "ratio"
        )
        assert strength["evaluated"].keys() == expected["evaluated"].keys()
        for identifier, pair in expected["evaluated"].items():
            actual = strength["evaluated"][identifier]
            for field in ("mx_knm", "my_knm"):
                assert actual[field] == _approx(pair[field], "moment_knm")
            for field in ("ratio", "contour_ratio", "direct_ratio"):
                assert actual[field] == _approx(pair[field], "ratio")
            if "demand" in pair:
                _ray(actual["demand"], pair["demand"])
            if identifier.startswith("EQUIVALENT-"):
                assert actual["station_mm"] is None
                assert actual["kind"] == "equivalent_design_pair"

    payload = json.loads(json.dumps(result.to_dict(), allow_nan=False))
    input_hash = payload["envelope"]["result_identity"]["input_hash"]
    report = column.render_slender_rectangular_member_html(result)
    drawing = column.render_slender_rectangular_member_svg(result)
    assert drawing in report
    assert input_hash in drawing
    assert f"Engineering status {expected['member_status']}" in report
    svg = ElementTree.fromstring(drawing)
    bars = svg.findall("s:circle", _SVG_NS)
    assert len(bars) == len(calculation["cage"]["bars"])
    for circle, bar in zip(bars, calculation["cage"]["bars"], strict=True):
        assert circle.findtext("s:title", namespaces=_SVG_NS) == bar["bar_id"]
        assert float(circle.attrib["cx"]) == bar["x_from_left_mm"]
        assert float(circle.attrib["cy"]) == bar["y_from_top_mm"]
    assert [
        line.findtext("s:title", namespaces=_SVG_NS)
        for line in svg.findall("s:line", _SVG_NS)
    ] == [tie["tie_id"] for tie in calculation["cross_ties"]]


@pytest.mark.parametrize("case", ["overload", "mixed"])
@pytest.mark.parametrize("pitch", [350, None])
def test_slender_strength_is_independent_of_restraint(case, pitch):
    data = deepcopy(_CASES[case]["request"])
    expected = _CASES[case]["expected"]
    if pitch is None:
        data["reinforcement"].update(tie=None, cross_ties=[])
    else:
        data["reinforcement"]["tie"]["spacing_mm"] = pitch
    result = column.check_slender_rectangular_member(
        column.load_slender_rectangular_member(data)
    )
    calc = result.calculation
    assert calc["strength_status"] == expected["strength_status"]
    assert calc["strength"]["governing_ratio"] == _approx(
        expected["governing_ratio"], "ratio"
    )
    assert calc["restraint_status"] == ("HOLD" if pitch is None else "FAIL")
    assert result.engineering_status == (
        "HOLD" if pitch is None and case == "mixed" else "FAIL"
    )
    if case == "overload":
        assert "COLUMN.PM_STRENGTH" in {issue.code for issue in result.issues}
    drawing = column.render_slender_rectangular_member_svg(result)
    assert drawing.count("<circle ") == len(calc["longitudinal_bars"])


def test_slender_tie_failure_does_not_admit_a_stale_or_invalid_section():
    for case, issue in (
        ("stale_revision", "COLUMN.STALE_ANALYSIS"),
        ("overload", "COLUMN.BAR_FIT"),
    ):
        data = deepcopy(_CASES[case]["request"])
        data["reinforcement"]["tie"]["spacing_mm"] = 350
        if case == "overload":
            data["reinforcement"]["bar_center_offset_mm"] = data["geometry"]["b_mm"] / 2
        result = column.check_slender_rectangular_member(
            column.load_slender_rectangular_member(data)
        )
        assert issue in {i.code for i in result.issues}
        assert result.calculation["strength_status"] == "HOLD"
        assert result.calculation["strength"] is None


def test_physical_column_profiles_are_discoverable_and_resolve():
    capabilities = get_supported_is456_capability_document()["capabilities"]
    info = next(item for item in capabilities if item["capability_id"] == "column")
    profiles = {entry["loader"]: entry for entry in info["python_profiles"]}
    assert len(profiles) == len(info["python_profiles"])
    assert profiles.keys() == {
        "load_four_corner_member",
        "load_tied_rectangular_member",
        "load_positioned_rectangular_member",
        "load_slender_rectangular_member",
        "load_circular_member",
        "load_column_catalogue",
        "load_column_member_detailing",
        "load_slender_column_member_detailing",
        "load_positioned_column_member_detailing",
        "load_circular_column_detailing",
        "load_interaction_slice",
        "load_service_section",
    }
    for profile in profiles.values():
        module = importlib.import_module(profile["module"])
        assert profile["loader"] in module.__all__
        assert callable(getattr(module, profile["operation"]))
        assert (_ROOT / profile["example"]).is_file()
    profile = profiles["load_slender_rectangular_member"]
    module = importlib.import_module(profile["module"])
    request = getattr(module, profile["loader"])(_CASES["minor_slender"]["request"])
    assert request.schema_version == profile["request_schema"]
    result = getattr(module, profile["operation"])(request)
    assert result.workflow_id == profile["workflow_id"]
    assert result.engineering_status == "PASS"


@pytest.mark.parametrize("name", ["both_short", "mixed"])
def test_axis_specific_input_cannot_bypass_the_rectangular_member_checks(name):
    data = deepcopy(_CASES[name]["request"])
    load = column.load_slender_rectangular_member
    check = column.check_slender_rectangular_member
    member = load(data)
    result = check(member)
    assert result.is_ok
    bad = member.model_copy(
        update={"geometry": member.geometry.model_copy(update={"braced": False})}
    )
    for op in (load, check):
        with pytest.raises(InputContractError):
            op(bad)
    stale = replace(
        result,
        envelope=replace(result.envelope, freshness_status=FreshnessStatus.STALE),
    )
    for render in (
        column.render_slender_rectangular_member_svg,
        column.render_slender_rectangular_member_html,
    ):
        assert "STALE" in render(stale)
    result.calculation["cage"]["bars"][0]["diameter_mm"] = 99
    for render in (
        column.render_slender_rectangular_member_svg,
        column.render_slender_rectangular_member_html,
    ):
        with pytest.raises(InputContractError):
            render(result)
    g = data["geometry"]
    for axis in ("x", "y"):
        g[axis]["effective_length_mm"] = 3 * min(g["b_mm"], g["D_mm"])
    held = check(load(data))
    assert held.engineering_status == "HOLD"
    assert "COLUMN.PEDESTAL" in {i.code for i in held.issues}
    data["materials"]["fck_nmm2"] = 15
    failed = check(load(data))
    assert failed.engineering_status == "FAIL"
    assert "COLUMN.MINIMUM_GRADE" in {i.code for i in failed.issues}


@pytest.mark.parametrize("axis", ["x", "y"])
@pytest.mark.parametrize(
    "effective, expected",
    [(2999.999, "HOLD"), (3000, "PASS"), (6000, "PASS"), (6000.001, "HOLD")],
)
def test_braced_length_screen_uses_each_unsupported_interval(axis, effective, expected):
    data = deepcopy(_CASES["minor_slender"]["request"])
    data["geometry"][axis]["effective_length_mm"] = effective
    result = column.check_slender_rectangular_member(
        column.load_slender_rectangular_member(data)
    )
    assert result.engineering_status == expected
    assert ("COLUMN.BRACED_LENGTH_BASIS" in {i.code for i in result.issues}) == (
        expected == "HOLD"
    )


@pytest.mark.parametrize(
    "ends,initial,bounds",
    [
        ((-30, -60), 48, (-78,)),
        ((30, -60), 24, (-60, 60)),
        ((-60, 60), 24, (-60, 60)),
        ((0, 0), 0, (-30, 30)),
        ((0, -60), 36, (-66,)),
    ],
)
def test_minor_plane_signed_bounds_are_not_physical_stations(ends, initial, bounds):
    data = deepcopy(_CASES["minor_slender"]["request"])
    for end, value in zip(("end_a", "end_b"), ends, strict=True):
        data["actions"][end].update(mx_knm=0, my_knm=value)
    calc = column.check_slender_rectangular_member(
        column.load_slender_rectangular_member(data)
    ).calculation
    plane = calc["axes"]["y"]
    assert plane["initial_moment_knm"] == initial
    assert plane["additional_moment_knm"] == 30
    assert plane["component_options_knm"] == bounds
    assert [
        r["my_knm"] for r in calc["action_rows"].values() if r["station_mm"] is None
    ] == list(bounds)


def test_unconfirmed_load_profile_cannot_hide_a_known_end_failure():
    data = deepcopy(_CASES["overload"]["request"])
    data["actions"]["has_transverse_member_load"] = True
    result = column.check_slender_rectangular_member(
        column.load_slender_rectangular_member(data)
    )
    assert result.engineering_status == "FAIL"
    assert result.calculation["action_status"] == "HOLD"
    assert set(result.calculation["action_rows"]) == {"A", "B"}
    assert result.calculation["strength"]["complete"] is False


def _detailed_member():
    fixture = _ROOT / "docs/verification/library-029-col07-slender-member.json"
    return json.loads(fixture.read_text(encoding="utf-8"))["cases"][
        "slender_revised_cuts"
    ]["request"]


def _detail(data):
    request = column.load_slender_column_member_detailing(data)
    assert (
        column.load_slender_column_member_detailing(request.model_dump_json())
        == request
    )
    return column.check_column_member_detailing(request)


def test_exact_secant_solution_exposes_missing_interior_and_separate_end_statuses():
    data = _detailed_member()
    source = data["second_order"]
    # Pin-ended elastic beam-column. Solve M'' + P M/(EI) = 0 on each plane.
    for station, action in zip(source["stations"], data["actions"], strict=True):
        z = station["station_mm"]
        for field, moment, inertia in (
            ("mx_knm", -80, 300 * 400**3 / 12),
            ("my_knm", 48, 400 * 300**3 / 12),
        ):
            k = math.sqrt(500000 / (25000 * inertia))
            station[field] = action[field] = (
                moment * math.cos(k * (z - 3000)) / math.cos(k * 3000)
            )
    data["actions"].reverse()
    result = _detail(data)
    rows = result.calculation["actions"]
    assert [r["station_id"] for r in rows] == ["B", "MID", "A"]
    assert [r["section"]["status"] for r in rows] == ["PASS", "FAIL", "PASS"]
    assert [r["section"]["utilization"] for r in rows] == pytest.approx(
        [0.949062866, 1.032508294, 0.949062866], rel=0, abs=1e-7
    )
    assert result.calculation["governing_section"]["station_id"] == "MID"
    assert all(
        v["additional_moment_knm"] == 0
        for v in result.calculation["slender_member"]["calculation"]["axes"].values()
    )
    report = column.render_column_member_detailing_html(result)
    assert "3000 mm (MID)" in report and "No further local addition" in report
    assert "BBS withheld" in report
    source["required_station_ids"].remove("MID")
    # An undeclared but supplied overload still fails.
    assert _detail(data).engineering_status == "FAIL"
    source["stations"].pop(1)
    data["actions"].pop(1)
    held = _detail(data)
    assert held.engineering_status == "HOLD"
    assert "COLUMN.REQUIRED_STATIONS" in {i.code for i in held.issues}
    assert column.render_column_member_bbs_csv(held) is None
    source["stations"][0]["mx_knm"] = data["actions"][-1]["mx_knm"] = 180
    assert _detail(data).engineering_status == "FAIL"


def test_arbitrary_interior_station_and_stale_analysis():
    data = _detailed_member()
    # Unequal end moments. The critical region moves away from L/2.
    source = data["second_order"]
    source["required_station_ids"] = ["C", "B", "A"]
    source["stations"][1].update(station_id="C", station_mm=2929.6875)
    data["actions"][1].update(check_station_mm=2929.6875, vx_kn=-150)
    k = math.sqrt(500000 / (25000 * (400 * 300**3 / 12)))
    for station, action in zip(source["stations"], data["actions"], strict=True):
        z = station["station_mm"]
        station["mx_knm"] = action["mx_knm"] = 0
        station["my_knm"] = action["my_knm"] = (
            99 * math.sin(k * (6000 - z)) + 98 * math.sin(k * z)
        ) / math.sin(k * 6000)
    gov = _detail(data).calculation["governing_section"]
    assert gov["station_id"] == "C"
    assert gov["section"]["utilization"] == pytest.approx(1.06748918, abs=1e-7)
    data["basis"]["current_analysis_revision"] = "model-02"
    result = _detail(data)
    assert (
        result.calculation["slender_member"]["envelope"]["freshness_status"] == "STALE"
    )
    assert (
        result.envelope.overall_status == "STALE"
        and result.engineering_status == "HOLD"
    )
    assert result.calculation["governing_shear"] is None
    assert "governing_section" not in result.calculation
    assert column.render_column_member_bbs_csv(result) is None


def test_hinged_member_releases_and_physical_pitches_control_detailing():
    data = _detailed_member()
    data["reinforcement"]["tie"]["spacing_mm"] = 350
    result = _detail(data)
    assert result.is_ok
    assert (
        result.calculation["slender_member"]["request"]["reinforcement"]["tie"][
            "spacing_mm"
        ]
        == 120
    )
    data["restraint"]["y"]["effective_length_mm"] = 3900
    held = _detail(data)
    assert held.engineering_status == "HOLD" and held.calculation["bbs"] is None
    assert "COLUMN.BRACED_LENGTH_BASIS" in {issue.code for issue in held.issues}


@pytest.mark.parametrize("axis,b,d", [("x", 400, 240), ("y", 300, 340)])
def test_shear_on_both_sides_of_capacity_and_unresolved_combination(axis, b, d):
    data = _detailed_member()
    mid = data["actions"][1]
    capacity = (0.29 * 1.5 * b + 0.87 * 415 * math.pi * 8**2 / 2 / 120) * d / 1000
    for delta, status in [(-0.0001, "PASS"), (0.0001, "FAIL")]:
        mid[f"v{axis}_kn"] = -(capacity + delta)
        result = _detail(data)
        assert result.engineering_status == status
        assert result.calculation["governing_shear"]["shear"][
            "capacity_kn"
        ] == pytest.approx(capacity, abs=1e-7)
    mid["vy_kn" if axis == "x" else "vx_kn"] = 20
    failed = _detail(data)
    assert {"COLUMN.COMBINED_SHEAR", "COLUMN.SHEAR_CAPACITY"} <= {
        i.code for i in failed.issues
    }
    assert failed.engineering_status == "FAIL"
    assert failed.calculation["actions"][1]["shear"] is None
    assert column.render_column_member_bbs_csv(failed) is None
