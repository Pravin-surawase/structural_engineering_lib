"""Replay frozen COL07 actions, tie levels and artifact identity."""

from __future__ import annotations

import csv
import importlib
import json
from copy import deepcopy
from dataclasses import replace
from io import StringIO
from pathlib import Path
from xml.etree import ElementTree

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import FreshnessStatus
from structural_lib.design.is456 import column
from structural_lib.services.capabilities import get_supported_is456_capability_document

_REFERENCE = (
    Path(__file__).resolve().parents[3]
    / "docs/verification/library-029-col07-column-member.json"
)
_CASES = json.loads(_REFERENCE.read_text())["cases"]
_TWO_PLANE_CASES = json.loads(
    _REFERENCE.with_name("library-030-col07-two-plane-shear.json").read_text()
)["cases"]


@pytest.mark.parametrize("fault", ["wide", "missing", "grid", "outside"])
def test_d04_section_failure_survives_unusable_hoop_grid(fault):
    data = deepcopy(_CASES["continuous"]["request"])
    action = data["actions"][0]
    action.update(mx_knm=-150, my_knm=-100, check_station_mm=500)
    data["actions"] = [action]
    if fault == "wide":
        # 1,680 mm field zone with exactly four excessive intervals.
        data["tie_zones"][1]["pitch_mm"] = 420
        action["check_station_mm"] = 1080
    elif fault == "missing":
        data["reinforcement"].update(tie=None, cross_ties=[])
    elif fault == "grid":
        data["tie_zones"][0]["pitch_mm"] = 350
    else:
        action["check_station_mm"] = 10
    result = column.check_column_member_detailing(
        column.load_column_member_detailing(data)
    )
    calc = result.to_dict()["calculation"]
    (row,) = calc["actions"]
    assert row["action"] == action
    assert result.engineering_status == "FAIL"
    assert row["section"]["strength_status"] == "FAIL"
    assert row["section"]["restraint_status"] == ("FAIL" if fault == "wide" else "HOLD")
    assert row["section"]["utilization"] == pytest.approx(
        1.9540097496054143, rel=0, abs=1e-4
    )
    statuses = {c["code"]: c["status"] for c in calc["checks"]}
    assert statuses["COLUMN.PM_STRENGTH"] == "FAIL"
    if fault == "missing":
        assert statuses["COLUMN.TIE_REQUIRED"] == "HOLD"
    elif fault == "wide":
        assert statuses["COLUMN.TIE_SPACING"] == "FAIL"
    else:
        assert statuses["COLUMN.SHEAR_ZONE_REQUIRED"] == "HOLD"
    assert row["shear"] is None
    assert calc["bbs"] is None
    assert column.render_column_member_bbs_csv(result) is None
    assert "Strength FAIL · 1.95401" in column.render_column_member_detailing_html(
        result
    )


def test_checked_artifact_requires_bound_member_and_current_schedule():
    request = column.load_column_member_detailing(_CASES["continuous"]["request"])
    result = column.check_column_member_detailing(request)
    assert column.render_column_member_bbs_csv(result)
    other_member = request.identity.model_copy(update={"member_id": "OTHER"})
    unrelated = replace(
        result, request=request.model_copy(update={"identity": other_member})
    )
    with pytest.raises(InputContractError) as error:
        column.render_column_member_bbs_csv(unrelated)
    assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"

    stale = replace(
        result,
        envelope=replace(result.envelope, freshness_status=FreshnessStatus.STALE),
    )
    assert column.render_column_member_bbs_csv(stale) is None
    report = column.render_column_member_detailing_html(stale)
    assert "STALE" in report and "BBS withheld" in report


@pytest.mark.parametrize("name", tuple(_CASES))
def test_column_detailing_reference(name):
    case = _CASES[name]
    reference = case["expected"]
    request = column.load_column_member_detailing(json.dumps(case["request"]))
    result = column.check_column_member_detailing(request)
    assert result.engineering_status.value == reference["status"]
    assert result.qualified_review_required
    if reference["issue"]:
        assert reference["issue"] in {issue.code for issue in result.issues}

    payload = result.to_dict()
    calc = payload["calculation"]
    assert calc["end_required_mm"] == pytest.approx(reference["end_required_mm"])
    assert calc["lap_required_mm"] == pytest.approx(reference["lap_required_mm"])
    assert calc["hoop_stations_mm"] == reference["hoop_stations_mm"]
    rows = [row for row in calc["actions"] if row["shear"] is not None]
    assert len(rows) == len(reference["shear_rows"])
    for actual, expected in zip(rows, reference["shear_rows"], strict=True):
        assert actual["station_mm"] == expected["station_mm"]
        for key, value in expected.items():
            if key != "station_mm":
                assert actual["shear"][key] == pytest.approx(value, abs=1e-8)
        assert actual["action"] in case["request"]["actions"]
    if name == "continuous":
        governing = calc["governing_shear"]
        assert governing["combination_id"] == "U1"
        assert governing["station_mm"] == 150
        assert governing["shear"]["credited_hoop_id"] == "H"
    if name == "lap_numeric_pass":
        check = next(c for c in calc["checks"] if c["code"] == "COLUMN.LAP_LENGTH")
        assert check["status"] == "PASS"
        assert check["actual_mm"] == 700
        assert calc["laps"][0]["bar_ids"] == ["C1", "C2"]

    input_hash = payload["envelope"]["result_identity"]["input_hash"]
    report = column.render_column_member_detailing_html(result)
    svg = column.render_column_member_detailing_svg(result)
    rendered_csv = column.render_column_member_bbs_csv(result)
    if name == "combined_shear":
        assert svg is None
        assert "Checked drawing withheld" in report
        assert rendered_csv is None
        assert "COLUMN.COMBINED_SHEAR" in {issue.code for issue in result.issues}
        return
    assert svg in report
    for output in (report, svg):
        for token in (
            input_hash,
            request.identity.member_id,
            request.basis.analysis_revision,
            request.basis.detailing_revision,
            reference["status"],
        ):
            assert token in output
    root = ElementTree.fromstring(svg)
    ns = {"svg": "http://www.w3.org/2000/svg"}
    projected = {}
    for line in root.findall(".//svg:line[@data-bar-id]", ns):
        projected.setdefault(line.attrib["data-bar-id"], []).append(
            float(line.attrib["data-station-mm"])
        )
    assert projected == {
        bar["bar_id"]: bar["stations_mm"] for bar in calc["transverse"]
    }
    if not reference["bbs_available"]:
        assert rendered_csv is None
        assert calc["bbs"] is None
        return
    bbs = calc["bbs"]
    assert bbs["quantity"] == reference["bbs_quantity"]
    assert bbs["total_length_mm"] == pytest.approx(reference["bbs_length_mm"])
    assert bbs["total_weight_kg"] == pytest.approx(reference["bbs_weight_kg"])
    csv_rows = list(csv.DictReader(StringIO(rendered_csv)))
    assert len(csv_rows) == len(bbs["rows"])
    assert sum(int(row["quantity"]) for row in csv_rows) == bbs["quantity"]
    for row in csv_rows:
        assert row["member_id"] == request.identity.member_id
        assert row["input_hash"] == input_hash
        assert row["analysis_revision"] == request.basis.analysis_revision
        assert row["detailing_revision"] == request.basis.detailing_revision
        assert row["bar_id"] in report
        if row["role"] != "longitudinal":
            assert int(row["quantity"]) == len(projected[row["bar_id"]])


@pytest.mark.parametrize("name", _TWO_PLANE_CASES)
def test_two_plane_shear_reference_and_checked_outputs(name):
    case = _TWO_PLANE_CASES[name]
    expected = case["expected"]
    request = column.load_column_member_detailing(case["request"])
    result = column.check_column_member_detailing(request)
    wire = result.to_dict()
    calculation = wire["calculation"]
    report = column.render_column_member_detailing_html(result)
    drawing = column.render_column_member_detailing_svg(result)
    schedule = column.render_column_member_bbs_csv(result)

    assert result.engineering_status.value == expected["status"]
    assert f"Column member detailing · {expected['status']}" in report
    assert (drawing is not None) is expected["checked_drawing_available"]
    assert (schedule is not None) is expected["bbs_available"]
    if expected["issue"]:
        assert expected["issue"] in {issue.code for issue in result.issues}
        assert expected["issue"] in report
    if not expected["checked_drawing_available"]:
        assert "Checked drawing withheld" in report
        assert "<svg" not in report
    if not expected["bbs_available"]:
        assert "BBS withheld" in report
        assert calculation["bbs"] is None

    rows = [row for row in calculation["actions"] if row["shear"] is not None]
    if not expected["evaluated_shear_rows"]:
        assert rows == []
        assert calculation["governing_shear"] is None
        return

    assert len(rows) == 1
    shear = rows[0]["shear"]
    assert shear["direction"] == "xy"
    assert shear["status"] == expected["status"]
    assert (
        shear["interaction_basis"]
        == case["request"]["basis"]["two_plane_interaction_basis"]
    )
    assert shear["interaction_limit"] == pytest.approx(
        expected["governing_action"]["interaction_limit"]
    )
    assert shear["interaction_utilization"] == pytest.approx(
        expected["governing_action"]["interaction_utilization"]
    )
    assert shear["utilization"] == pytest.approx(shear["interaction_utilization"])
    assert shear["governing_check"] == expected["governing_action"]["check"]
    assert {(plane["direction"], plane["demand_kn"]) for plane in shear["planes"]} == {
        (plane["direction"], plane["signed_demand_kn"])
        for plane in expected["evaluated_shear_rows"]
    }
    expected_by_direction = {
        plane["direction"]: plane for plane in expected["evaluated_shear_rows"]
    }
    for plane in shear["planes"]:
        reference = expected_by_direction[plane["direction"]]
        assert plane["status"] == ("PASS" if reference["utilization"] <= 1 else "FAIL")
        for actual_key, expected_key in (
            ("demand_kn", "signed_demand_kn"),
            ("width_mm", "web_width_mm"),
            ("d_mm", "d_mm"),
            ("pitch_mm", "pitch_mm"),
            ("pitch_limit_mm", "pitch_limit_mm"),
            ("base_concrete_stress_nmm2", "table_19_tc_nmm2"),
            ("concrete_crushing_stress_nmm2", "table_20_tc_max_nmm2"),
            ("effective_hoop_area_mm2", "effective_hoop_area_mm2"),
            ("capacity_kn", "capacity_kn"),
            ("utilization", "utilization"),
        ):
            assert plane[actual_key] == pytest.approx(reference[expected_key])
        assert plane["link_spacing_pass"] is reference["link_spacing_pass"]
        assert plane["governing_check"] == "COLUMN.SHEAR_CAPACITY"

    governing = calculation["governing_shear"]
    assert governing["combination_id"] == expected["governing_action"]["combination_id"]
    assert governing["station_mm"] == expected["governing_action"]["station_mm"]
    assert governing["shear"] == shear
    assert "shared hoop interaction" in report.lower()
    assert f"{shear['interaction_utilization']:.4f}" in report
    if expected["status"] != "PASS":
        return

    assert drawing is not None and "Shared-hoop interaction" in drawing
    assert drawing in report
    assert schedule is not None
    bbs = calculation["bbs"]
    physical = expected["physical_bbs_reference"]
    assert bbs["quantity"] == physical["bbs_quantity"] == 83
    assert bbs["total_length_mm"] == pytest.approx(physical["bbs_length_mm"])
    assert bbs["total_length_mm"] == pytest.approx(88850)
    assert bbs["total_weight_kg"] == pytest.approx(physical["bbs_weight_kg"])
    assert bbs["total_weight_kg"] == pytest.approx(112.949681, abs=1e-6)
    csv_rows = list(csv.DictReader(StringIO(schedule)))
    hoop = next(row for row in csv_rows if row["bar_id"] == "H")
    assert float(hoop["cut_length_mm"]) == pytest.approx(physical["hoop_cut_mm"])
    svg = ElementTree.fromstring(drawing)
    assert [
        float(line.attrib["data-station-mm"])
        for line in svg.iter()
        if line.attrib.get("data-bar-id") == "H"
    ] == physical["hoop_stations_mm"]


@pytest.mark.parametrize("pitch,status", [(120, "PASS"), (140, "FAIL")])
@pytest.mark.parametrize("two_plane", [False, True])
def test_actual_shear_zone_requires_minimum_hoop_steel(pitch, status, two_plane):
    request = deepcopy(
        _TWO_PLANE_CASES["two_plane_pass"]["request"]
        if two_plane
        else _CASES["six_bar_omit_x_face_midpoints"]["request"]
    )
    request["tie_fy_nmm2"] = 250
    request["tie_zones"][1]["pitch_mm"] = pitch
    request["actions"] = [
        {
            "combination_id": "U1",
            "check_station_mm": 1500,
            "pu_kn": 500,
            "mx_knm": 30,
            "my_knm": 21,
            "vx_kn": -40 if two_plane else -70,
            "vy_kn": 30 if two_plane else 0,
        }
    ]
    result = column.check_column_member_detailing(
        column.load_column_member_detailing(request)
    )
    calculation = result.calculation
    assert result.engineering_status.value == status
    shear = calculation["governing_shear"]["shear"]
    plane_x = shear["planes"][0] if two_plane else shear
    assert plane_x["direction"] == "x"
    assert plane_x["pitch_mm"] == pitch
    assert plane_x["utilization"] < 1
    assert plane_x["minimum_shear_reinforcement_pitch_limit_mm"] == pytest.approx(
        136.65928043
    )
    assert plane_x["geometric_pitch_limit_mm"] == 180
    if two_plane:
        assert shear["planes"][1]["link_spacing_pass"]
        assert (shear["interaction_utilization"] is not None) == (status == "PASS")
    report = column.render_column_member_detailing_html(result)
    assert "136.659 mm" in report
    assert (column.render_column_member_detailing_svg(result) is not None) == (
        status == "PASS"
    )
    assert (column.render_column_member_bbs_csv(result) is not None) == (
        status == "PASS"
    )
    if status == "FAIL":
        assert shear["governing_check"] == "COLUMN.SHEAR_MINIMUM_REINFORCEMENT"
        assert "COLUMN.SHEAR_MINIMUM_REINFORCEMENT" in {
            issue.code for issue in result.issues
        }
        assert "<svg" not in report
        if two_plane:
            assert "Interaction withheld because a link pitch check failed" in report


def test_member_detailing_capability_resolves():
    document = get_supported_is456_capability_document()
    column_info = next(
        row for row in document["capabilities"] if row["capability_id"] == "column"
    )
    profile = next(
        row
        for row in column_info["python_profiles"]
        if row["operation"] == "check_column_member_detailing"
    )
    module = importlib.import_module(profile["module"])
    request = getattr(module, profile["loader"])(_CASES["continuous"]["request"])
    assert request.schema_version == profile["request_schema"]
    assert (
        getattr(module, profile["operation"])(request).workflow_id
        == profile["workflow_id"]
    )


_MIXED_CASES = json.loads(
    _REFERENCE.with_name("library-029-col07-mixed-member.json").read_text()
)["cases"]


@pytest.mark.parametrize("name", _MIXED_CASES)
def test_positioned_mixed_member_quantities_and_outputs(name):
    fixture = _MIXED_CASES[name]
    request = column.load_positioned_column_member_detailing(fixture["request"])
    result = column.check_column_member_detailing(request)
    expected = fixture["expected"]
    assert result.engineering_status.value == expected["status"]
    identity = result.to_dict()["envelope"]["result_identity"]["input_hash"]
    drawing = column.render_column_member_detailing_svg(result)
    assert identity in drawing
    report = column.render_column_member_detailing_html(result)
    assert drawing in report and identity in report
    bbs = column.render_column_member_bbs_csv(result)
    if expected["status"] != "PASS":
        assert bbs is None
        return
    assert bbs is not None and identity in bbs
    calculation = result.to_dict()["calculation"]
    assert calculation["hoop_stations_mm"] == expected["hoop_stations_mm"]
    assert calculation["end_required_mm"] == pytest.approx(expected["end_required_mm"])
    for row, reference in zip(calculation["actions"], expected["shear"], strict=True):
        assert row["section"]["status"] == "PASS"
        for key, value in reference.items():
            assert row["shear"][key] == pytest.approx(value)
    rows = list(csv.DictReader(StringIO(bbs)))
    lengths = {
        row["bar_id"]: float(row["cut_length_mm"])
        for row in rows
        if row["role"] == "cross_tie"
    }
    assert lengths == pytest.approx(expected["cross_tie_cut_mm"])
    for key in ("quantity", "total_length_mm", "total_weight_kg"):
        assert calculation["bbs"][key] == pytest.approx(expected[key])
    assert len([row for row in rows if row["role"] == "longitudinal"]) == 12
    assert len(ElementTree.fromstring(drawing).findall(".//{*}circle")) == 12


def test_mixed_column_cage_requires_all_four_corner_bars():
    payload = deepcopy(_MIXED_CASES["mixed_continuous"]["request"])
    bars = payload["reinforcement"]["bars"]
    corner = next(bar for bar in bars if bar["bar_id"] == "C4")
    corner["y_from_top_mm"] = 360
    request = column.load_positioned_column_member_detailing(payload)
    result = column.check_column_member_detailing(request)

    assert result.engineering_status.value == "FAIL"
    assert {issue.code for issue in result.issues} == {"COLUMN.PERIMETER_RESTRAINT"}
    assert column.render_column_member_bbs_csv(result) is None
    drawing = column.render_column_member_detailing_svg(result)
    assert drawing is not None
    assert "FAIL" in ElementTree.fromstring(drawing).find("{*}title").text


_SLENDER_CASES = json.loads(
    _REFERENCE.with_name("library-029-col07-slender-member.json").read_text()
)["cases"]


@pytest.mark.parametrize("name", _SLENDER_CASES)
def test_slender_member_action_binding_and_schedule(name):
    case = _SLENDER_CASES[name]
    expected = case["expected"]
    request = column.load_slender_column_member_detailing(case["request"])
    result = column.check_column_member_detailing(request)
    assert result.engineering_status.value == expected["status"]
    wire = result.to_dict()
    calculation = wire["calculation"]
    identity = wire["envelope"]["result_identity"]["input_hash"]
    report = column.render_column_member_detailing_html(result)
    drawing = column.render_column_member_detailing_svg(result)
    schedule = column.render_column_member_bbs_csv(result)
    assert identity in report and identity in drawing and drawing in report
    if name == "slender":
        assert "COLUMN.TRANSVERSE_CUT_LENGTH" in {i.code for i in result.issues}
        assert "375.398 mm" in report and "475.398 mm" in report
    if name == "stale_analysis":
        assert wire["envelope"]["freshness_status"] == "STALE"
    if name == "unmatched_second_order":
        assert calculation["slender_member"] is None
    if "shear" in expected:
        actual = calculation["actions"][1]["shear"]
        if expected["shear"] is None:
            assert actual is None
            assert "COLUMN.COMBINED_SHEAR" in {issue.code for issue in result.issues}
        else:
            assert actual is not None
            assert actual["credited_hoop_id"] == "HOOP"
            for key, value in expected["shear"].items():
                assert actual[key] == (
                    pytest.approx(value) if isinstance(value, (int, float)) else value
                )
            assert "Governing supplied shear: U1 at 3000 mm" in report
    if expected["status"] != "PASS":
        assert schedule is None
        return
    assert schedule is not None and identity in schedule
    assert calculation["hoop_stations_mm"] == expected["hoop_stations_mm"]
    strength = calculation["slender_member"]["calculation"]["strength"]
    assert strength["governing_id"] == expected["governing_id"]
    assert strength["governing_ratio"] == pytest.approx(
        expected["governing_ratio"], rel=1e-4
    )
    assert calculation["bbs"]["quantity"] == expected["quantity"]
    assert calculation["bbs"]["total_length_mm"] == pytest.approx(
        expected["total_length_mm"]
    )
    assert calculation["bbs"]["total_weight_kg"] == pytest.approx(expected["mass_kg"])


def _station(member):
    action = member["actions"][0]
    return {
        **{
            k: member[k] for k in ("identity", "geometry", "materials", "reinforcement")
        },
        "actions": {
            k: action[k] for k in ("pu_kn", "mx_knm", "my_knm", "check_station_mm")
        },
    }


@pytest.mark.parametrize("positioned", [False, True])
def test_rectangular_scope_and_report_are_bound_to_the_checked_station(positioned):
    if positioned:
        member = deepcopy(_MIXED_CASES["mixed_continuous"]["request"])
        load = column.load_positioned_rectangular_member
        check = column.check_positioned_rectangular_member
        render = column.render_positioned_rectangular_member_html
        detail = column.load_positioned_column_member_detailing
    else:
        member = deepcopy(_CASES["continuous"]["request"])
        load = column.load_tied_rectangular_member
        check = column.check_tied_rectangular_member
        render = column.render_tied_rectangular_member_html
        detail = column.load_column_member_detailing
    data = _station(member)
    for loader, calculate, payload in (
        (load, check, data),
        (detail, column.check_column_member_detailing, member),
    ):
        good = loader(payload)
        bad = good.model_copy(
            update={"geometry": good.geometry.model_copy(update={"braced": False})}
        )
        for fn in (loader, calculate):
            with pytest.raises(InputContractError):
                fn(bad)
    result = check(load(data))
    assert result.is_ok
    stale = replace(
        result,
        envelope=replace(result.envelope, freshness_status=FreshnessStatus.STALE),
    )
    assert "STALE" in render(stale)
    result.calculation["cage"]["bars"][0]["diameter_mm"] = 99
    with pytest.raises(InputContractError):
        render(result)

    short = deepcopy(data)
    b = short["geometry"]["b_mm"]
    for length, status in (
        (3 * b, "HOLD"),
        (3 * b + 0.01, "PASS"),
        (12 * b - 0.01, "PASS"),
        (12 * b, "HOLD"),
    ):
        short["geometry"].update(
            end_condition="HINGED_HINGED", unsupported_length_mm=length
        )
        assert check(load(short)).engineering_status == status
    no_hoop = deepcopy(data)
    steel = no_hoop["reinforcement"]
    steel.update(tie=None, cross_ties=[])
    for offset, status in ((56, "HOLD"), (55.99, "FAIL")):
        # 40 mm cover + at least 6 mm of hoop + 10 mm bar radius.
        if positioned:
            steel["bars"][0]["x_from_left_mm"] = offset
        else:
            steel["bar_center_offset_mm"] = offset
        unsupported = check(load(no_hoop))
        assert unsupported.engineering_status == status
        assert ("COLUMN.MINIMUM_HOOP_ROOM" in {i.code for i in unsupported.issues}) == (
            offset < 56
        )
    member["materials"]["fck_nmm2"] = 15
    assert check(load(data)).engineering_status == "FAIL"
    failed = column.check_column_member_detailing(detail(member))
    assert failed.engineering_status == "FAIL"
    assert (
        "development required unavailable"
        in column.render_column_member_detailing_html(failed)
    )
    assert column.render_column_member_bbs_csv(failed) is None


@pytest.mark.parametrize(
    "change,ratio",
    [
        ({}, 0.35714470265),
        ({"y_from_top_mm": 345}, 0.36141079532),
        ({"diameter_mm": 20}, 0.35087003276),
    ],
)
def test_actual_positions_control_strength_independently_of_missing_link(change, ratio):
    # Independent force integration at Pu=800, Mx=75, My=-45. Vary only I2.
    data = _station(deepcopy(_MIXED_CASES["mixed_continuous"]["request"]))
    steel = data["reinforcement"]
    bar = next(bar for bar in steel["bars"] if bar["bar_id"] == "I2")
    bar.update(change)
    for status in ("PASS", "HOLD"):
        if status == "HOLD":
            steel["cross_ties"].pop()
        result = column.check_positioned_rectangular_member(
            column.load_positioned_rectangular_member(data)
        )
        assert result.engineering_status == status
        calc = result.calculation
        assert calc["strength_status"] == "PASS"
        assert calc["restraint_status"] == status
        assert calc["strength"]["governing_ratio"] == pytest.approx(ratio, abs=1e-7)


def test_known_placement_failures_survive_missing_hoop_and_overlap_is_signed():
    data = _station(deepcopy(_MIXED_CASES["mixed_continuous"]["request"]))
    steel = data["reinforcement"]

    def check():
        return column.check_positioned_rectangular_member(
            column.load_positioned_rectangular_member(data)
        )

    # X1 tip gap = span + sqrt(2)*(centreline radius - tail) - diameter.
    for delta, status in ((-0.001, "PASS"), (0.001, "FAIL")):
        steel["cross_ties"][2].update(
            hook_side="negative", hook_tail_mm=15 + 320 / 2**0.5 + delta
        )
        result = check()
        assert result.engineering_status == status
        assert (
            "COLUMN.CROSS_TIE_TAIL_CLEARANCE" in {i.code for i in result.issues}
        ) == (delta > 0)
    steel["tie"] = None
    steel["bars"][-1].update(x_from_left_mm=295, y_from_top_mm=455, diameter_mm=10)
    result = check()
    assert result.engineering_status == "FAIL"
    assert {"COLUMN.TIE_REQUIRED", "COLUMN.BAR_DIAMETER", "COLUMN.CLEAR_SPACING"} <= {
        i.code for i in result.issues
    }


@pytest.mark.parametrize(
    "index,key,sign,d,limit",
    [
        (
            1,
            "vx_kn",
            -1,
            450 - (2 * 20**2 * 62 + 16**2 * 60) / (2 * 20**2 + 16**2),
            219.694228264,
        ),
        (
            0,
            "vy_kn",
            1,
            550 - (20**2 * 62 + 16**2 * 60) / (20**2 + 16**2),
            361.608520798,
        ),
    ],
)
def test_mixed_outer_face_centroid_controls_shear_and_schedule(
    index, key, sign, d, limit
):
    data = deepcopy(_MIXED_CASES["mixed_continuous"]["request"])
    data["actions"] = [data["actions"][index]]
    for delta, status in ((-0.0001, "PASS"), (0.0001, "FAIL")):
        data["actions"][0][key] = sign * (limit + delta)
        result = column.check_column_member_detailing(
            column.load_positioned_column_member_detailing(data)
        )
        assert result.engineering_status == status
        shear = result.calculation["governing_shear"]["shear"]
        assert shear["d_mm"] == pytest.approx(d, abs=1e-8)
        assert shear["capacity_kn"] == pytest.approx(limit, abs=1e-7)
        assert (column.render_column_member_bbs_csv(result) is not None) == (
            status == "PASS"
        )


def test_unsupported_simultaneous_shear_preserves_individual_overload():
    data = deepcopy(_MIXED_CASES["mixed_continuous"]["request"])
    data["actions"][0]["vx_kn"] = -400
    result = column.check_column_member_detailing(
        column.load_positioned_column_member_detailing(data)
    )
    assert result.engineering_status == "FAIL"
    assert {"COLUMN.COMBINED_SHEAR", "COLUMN.SHEAR_CAPACITY"} <= {
        i.code for i in result.issues
    }
    assert column.render_column_member_bbs_csv(result) is None


@pytest.mark.parametrize("mark,cut", [("H", 1040), ("XT", 190), ("YT", 290)])
def test_supplied_cuts_must_include_returns(mark, cut):
    data = deepcopy(_CASES["continuous"]["request"])
    data["transverse_cut_schedule"]["cut_lengths_mm"][mark] = cut
    result = column.check_column_member_detailing(
        column.load_column_member_detailing(data)
    )
    assert result.engineering_status == "FAIL"
    assert f"{mark} supplies {cut} mm" in column.render_column_member_detailing_html(
        result
    )
    assert column.render_column_member_bbs_csv(result) is None
