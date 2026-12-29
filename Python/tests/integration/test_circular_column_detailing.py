"""Replay physical ring and spiral schedules and their eligibility controls."""

import csv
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

CASES = json.loads(
    (
        Path(__file__).resolve().parents[3]
        / "docs/verification/library-029-col07-circular-member.json"
    ).read_text()
)["cases"]


def test_circular_artifact_rejects_changed_rows_and_withholds_stale_exports():
    request = column.load_circular_column_detailing(CASES["tied"]["request"])
    result = column.check_circular_column_detailing(request)
    assert column.render_circular_detailing_bbs_csv(result)
    foreign = replace(
        result,
        envelope=replace(
            result.envelope,
            result_identity=replace(
                result.envelope.result_identity, library_content_identity="b" * 64
            ),
        ),
    )
    assert foreign.to_dict()["envelope"]["overall_status"] == "STALE"
    with pytest.raises(InputContractError, match="original checked request"):
        column.render_circular_detailing_bbs_csv(foreign)
    modified = deepcopy(result.calculation)
    modified["bbs"]["rows"][0]["cut_length_mm"] += 100
    with pytest.raises(InputContractError) as error:
        column.render_circular_detailing_bbs_csv(replace(result, calculation=modified))
    assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"

    stale = replace(
        result,
        envelope=replace(result.envelope, freshness_status=FreshnessStatus.STALE),
    )
    assert column.render_circular_detailing_bbs_csv(stale) is None
    assert column.render_circular_detailing_svg(stale) is None
    report = column.render_circular_detailing_html(stale)
    assert "STALE" in report and "BBS held" in report


@pytest.mark.parametrize("name", CASES)
def test_circular_detailing_quantities_and_artifacts(name):
    case = CASES[name]
    request = column.load_circular_column_detailing(case["request"])
    result = column.check_circular_column_detailing(request)
    expected = case["expected"]
    assert result.engineering_status.value == expected["status"]
    wire = result.to_dict()
    identity = wire["envelope"]["result_identity"]["input_hash"]
    assert [row["combination_id"] for row in wire["calculation"]["sections"]] == [
        "U1",
        "U2",
    ]
    report = column.render_circular_detailing_html(result)
    drawing = column.render_circular_detailing_svg(result)
    schedule = column.render_circular_detailing_bbs_csv(result)
    assert identity in report and "Qualified review required" in report
    if expected["status"] != "PASS":
        assert drawing is None and schedule is None
        return
    assert drawing is not None and schedule is not None
    assert identity in drawing and identity in schedule
    assert drawing in report
    xml = ElementTree.fromstring(drawing)
    tag = "line" if name == "tied" else "polyline"
    assert (
        len(xml.findall(f".//{{*}}{tag}[@data-mark]")) == expected["transverse_count"]
    )
    rows = list(csv.DictReader(StringIO(schedule)))
    assert sum(float(row["total_weight_kg"]) for row in rows) == pytest.approx(
        expected["mass_kg"]
    )
    transverse = [row for row in rows if row["role"] != "longitudinal"]
    assert len(transverse) == 1
    assert int(transverse[0]["quantity"]) == expected["transverse_count"]
    assert float(transverse[0]["cut_length_mm"]) == pytest.approx(expected["cut_mm"])
    main = [row for row in rows if row["role"] == "longitudinal"]
    assert len(main) == expected["longitudinal_count"]
    assert all(
        float(row["cut_length_mm"]) == expected["longitudinal_cut_mm"] for row in main
    )


@pytest.mark.parametrize(
    "name,limit,status",
    [
        ("tied", 70, "PASS"),
        ("tied", 75, "FAIL"),
        ("spiral", 55, "PASS"),
        ("spiral", 56, "FAIL"),
    ],
)
def test_circular_end_faces_obey_stricter_detail_clearance(name, limit, status):
    request = deepcopy(CASES[name]["request"])
    if name == "tied":
        request["placement"].update(first_station_mm=75, last_station_mm=2925)
        request["end_detail"]["max_end_hoop_offset_mm"] = 90
        start_actual = end_actual = 70
    else:
        request["placement"]["end_anchor_pitch_mm"] = 20
        start_actual, end_actual = 62.5, 55
    request["end_detail"]["end_face_clearance_mm"] = limit
    result = column.check_circular_column_detailing(
        column.load_circular_column_detailing(request)
    )
    assert result.engineering_status.value == status
    report = column.render_circular_detailing_html(result)
    assert "end_detail.end_face_clearance_mm" in report
    assert f"{start_actual:g} mm at the start" in report
    assert f"{end_actual:g} mm at the end" in report
    assert (column.render_circular_detailing_svg(result) is not None) == (
        status == "PASS"
    )
    assert (column.render_circular_detailing_bbs_csv(result) is not None) == (
        status == "PASS"
    )
    if status == "FAIL":
        assert result.calculation["transverse"] is None
        assert any(
            issue.code == "COLUMN.CIRCULAR_END_PLACEMENT"
            and issue.path == "end_detail.end_face_clearance_mm"
            for issue in result.issues
        )


@pytest.mark.parametrize(
    "grade,expected", [(15, "FAIL"), (20, "PASS"), (60, "PASS"), (65, "HOLD")]
)
def test_section_and_development_admit_supported_grades(grade, expected):
    raw = deepcopy(CASES["tied"]["request"])
    raw["materials"]["fck_nmm2"] = grade
    if grade == 20:
        # The original M30 projections are too short after reducing the grade.
        short = column.check_circular_column_detailing(
            column.load_circular_column_detailing(raw)
        )
        assert short.calculation["end_required_mm"] == pytest.approx(1132.8125)
        assert [issue.code for issue in short.issues] == ["COLUMN.END_DEVELOPMENT"]
        assert short.calculation["bbs"] is None
        raw["end_detail"].update(start_straight_mm=1300, end_straight_mm=1300)
    result = column.check_circular_column_detailing(
        column.load_circular_column_detailing(raw)
    )
    assert result.engineering_status.value == expected
    report = column.render_circular_detailing_html(result)
    if grade == 15:
        assert result.calculation["end_required_mm"] is None
        assert "COLUMN.MINIMUM_GRADE" in report and "development unavailable" in report
    assert bool(column.render_circular_detailing_bbs_csv(result)) == (
        expected == "PASS"
    )


@pytest.mark.parametrize("name,offset", [("tied", 75), ("spiral", 67.5)])
def test_offset_is_measured_to_actual_extremes_and_elevation_uses_checked_bars(
    name, offset
):
    raw = deepcopy(CASES[name]["request"])
    raw["end_detail"].update(end_hoop_offset_mm=offset, max_end_hoop_offset_mm=90)
    request = column.load_circular_column_detailing(raw)
    result = column.check_circular_column_detailing(request)
    assert tuple(result.calculation["transverse"]["end_offsets_mm"]) == (offset, offset)
    svg = ElementTree.fromstring(column.render_circular_detailing_svg(result))
    bars = svg.findall(".//{*}line[@class='longitudinal-projection']")
    assert len({line.attrib["data-bar-id"] for line in bars}) == 8
    assert sorted(float(line.attrib["x1"]) for line in bars) == pytest.approx(
        [76, 88.8873, 88.8873, 120, 120, 151.1127, 151.1127, 164], abs=0.0001
    )
    raw["end_detail"]["end_hoop_offset_mm"] = offset + 0.001
    failed = column.check_circular_column_detailing(
        column.load_circular_column_detailing(raw)
    )
    assert failed.engineering_status.value == "FAIL"
    assert column.render_circular_detailing_svg(failed) is None
    assert failed.calculation["bbs"] is None


@pytest.mark.parametrize(
    "pitch,expected,factor",
    [
        (15, "PASS", 1.05),
        (None, "HOLD", 1),
        (10.0003, "FAIL", 1),
        (10.0005, "PASS", 1.05),
    ],
)
def test_anchorage_controls_credit_between_tied_and_enhanced_capacities(
    pitch, expected, factor
):
    # Minimum 3D distances at the two tight pitches are 9.999909 and 10.000109 mm.
    raw = deepcopy(CASES["spiral"]["request"])
    raw["placement"]["start_anchor_pitch_mm"] = pitch
    for row in raw["actions"]:
        row.update(pu_kn=2800, mx_knm=0, my_knm=0)
    result = column.check_circular_column_detailing(
        column.load_circular_column_detailing(raw)
    )
    assert result.engineering_status.value == expected
    for row in result.calculation["sections"]:
        calc = row["checked_section"]["calculation"]
        assert calc["strength_status"] == expected
        assert calc["strength"]["enhancement_factor"] == factor
        assert calc["strength"]["axial_capacity_kn"] == pytest.approx(
            factor * 2720.3050787434
        )
    assert bool(result.calculation["bbs"]) == (expected == "PASS")


def test_duplicate_station_in_copied_model_cannot_issue_a_schedule():
    request = column.load_circular_column_detailing(CASES["tied"]["request"])
    duplicate = request.model_copy(update={"actions": (request.actions[0],) * 2})
    with pytest.raises(InputContractError):
        column.load_circular_column_detailing(duplicate)
    with pytest.raises(InputContractError):
        column.check_circular_column_detailing(duplicate)
