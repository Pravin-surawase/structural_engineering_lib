"""Independent IS 13920:2016 checks on the physical beam, joint and report paths."""

from __future__ import annotations

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.codes.is456.beam.detailing import create_beam_detailing
from structural_lib.codes.is13920.beam import check_face_steel
from structural_lib.core.errors import InputContractError
from structural_lib.core.inputs import (
    BeamGeometryInput,
    BeamInput,
    DetailingConfigInput,
    LoadCaseInput,
    MaterialsInput,
)
from structural_lib.design.is456 import beam
from structural_lib.design.is13920 import joint
from structural_lib.services import api, bbs, report
from structural_lib.services._report_projection import (
    project_beam_report,
    report_evidence_html,
)
from structural_lib.services.beam_pipeline import design_single_beam
from structural_lib.services.excel_integration import (
    BeamDesignData,
    process_single_beam,
)
from structural_lib.visualization.geometry_3d import beam_to_3d_geometry


def _proposal(
    *,
    pitch=96,
    middle=125,
    bottom=20,
    top=16,
    link=8,
    legs=2,
    standard="IS13920",
    vu=80,
):
    options = beam.BeamDetailingOptionsV1(
        standard=beam.DetailingStandard(standard),
        clear_cover_mm=40,
        tension_bar_diameter_mm=bottom,
        compression_bar_diameter_mm=top,
        nominal_top_steel_ratio=0.25,
        stirrup_diameter_mm=link,
        stirrup_legs=legs,
        stirrup_spacing_support_mm=pitch,
        stirrup_spacing_mid_mm=middle,
    )
    return beam.input(
        member_id="B1",
        story="GF",
        case_id="ULS-1",
        span_mm=5000,
        b_mm=300,
        D_mm=550,
        d_mm=510 - link - bottom / 2,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=150,
        vu_kn=vu,
        d_dash_mm=40 + link + top / 2,
        asv_mm2=math.pi * legs * link**2 / 4,
        detailing=options,
    )


@pytest.mark.parametrize(
    "area,low,high",
    [
        (395.999, False, True),
        (396, True, True),
        (396.001, True, True),
        (4124.999, True, True),
        (4125, True, True),
        (4125.001, True, False),
    ],
)
def test_gross_face_limits_are_inclusive(area, low, high):
    # M25/Fe500, bD=165000 mm². The thresholds are 0.24% and 2.5%.
    face = check_face_steel(b_mm=300, D_mm=550, fck=25, fy=500, provided_mm2=area)
    assert (face.minimum_mm2, face.maximum_mm2) == (396, 4125)
    assert (face.minimum_ok, face.maximum_ok) == (low, high)


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"pitch": 97}, "SEISMIC_LINK_PITCH"),
        ({"pitch": 150}, "SEISMIC_LINK_PITCH"),
        ({"middle": 246.1}, "SEISMIC_LINK_PITCH"),
        ({"link": 6}, "SEISMIC_LINK_DIAMETER"),
        ({"top": 12, "pitch": 72}, "SEISMIC_FACE_AREA"),
        ({"top": 12, "pitch": 73}, "SEISMIC_LINK_PITCH"),
        ({"top": 10, "pitch": 60}, "SEISMIC_FACE_BARS"),
        ({"middle": 200, "vu": 100}, "SEISMIC_LINK_SHEAR"),
    ],
)
def test_invalid_seismic_layout_blocks_all_schedule_inputs(change, reason):
    result = beam.design_and_detail(_proposal(**change))
    detail = result.detailing
    assert result.design.is_ok and not result.is_ok
    assert detail.engineering_status.value == "FAIL"
    assert reason in {issue.code for issue in result.issues}
    assert len(detail.physical_flexure) == 3
    assert detail.detailing.design_accepted is False
    for value in (result, detail):
        with pytest.raises(InputContractError):
            beam.bbs(value)
    with pytest.raises((InputContractError, ValueError)):
        bbs.generate_bbs_from_detailing(detail.detailing)
    projection = project_beam_report(result)
    assert projection["results"]["summary"]["engineering_status"] == "FAIL"
    assert reason in report_evidence_html(projection)


def test_actual_bars_stations_hooks_and_identity_follow_the_same_decision():
    result = beam.design_and_detail(_proposal())
    layout = result.detailing.detailing
    assert result.is_ok
    check = layout.seismic
    # d=492/494 mm for the two signs. 2 × 494 extends to 988 mm.
    assert check.end_pitch_limit_mm == 96
    assert check.middle_pitch_limit_mm == 246
    assert check.end_length_mm == 988
    assert check.link_resistance_kn[1] == pytest.approx(
        0.87 * 415 * 32 * math.pi * 492 / 125000
    )
    start, mid, end = layout.stirrup_stations_by_zone_mm
    assert (start[0], start[-1], end[0], end[-1]) == (50, 988, 4012, 4950)
    assert [len(start), len(mid), len(end)] == [11, 24, 11]
    stations = start + mid + end
    for left, right in zip(stations, stations[1:], strict=False):
        assert 8 < right - left <= (96 if left < 988 or right > 4012 else 125)
    preview = beam_to_3d_geometry(layout)
    assert tuple(s.position_x for s in preview.stirrups) == stations
    assert {s.hook_type for s in preview.stirrups} == {"135"}
    items = beam.bbs(result).items
    assert [(s.location, s.zone, s.no_of_bars) for s in items] == [
        ("bottom", "full", 3),
        ("top", "full", 2),
        ("stirrup", "start", 11),
        ("stirrup", "mid", 24),
        ("stirrup", "end", 11),
    ]
    assert all(s.hook_length_mm == 75 and s.bend_angle == 135 for s in items[2:])
    assert "end_pitch_limit_mm" in report_evidence_html(project_beam_report(result))
    layout.stirrup_stations_by_zone_mm = (start[1:], mid, end)
    assert (
        not result.is_ok and result.to_dict()["envelope"]["freshness_status"] == "STALE"
    )
    with pytest.raises(InputContractError):
        beam.bbs(result)
    with pytest.raises(InputContractError):
        bbs.generate_bbs_from_detailing(layout)
    with pytest.raises(ValueError, match="changed"):
        project_beam_report(result)


def test_ordinary_case_and_missing_hoop_geometry_are_distinct():
    ordinary = beam.design_and_detail(_proposal(pitch=150, top=12, standard="IS456"))
    assert ordinary.is_ok and len(beam.bbs(ordinary).items) == 9
    held = beam.design_and_detail(_proposal(legs=4))
    assert not held.is_ok and held.engineering_status.value == "HOLD"
    assert "SEISMIC_LINK_PATH_REQUIRED" in {issue.code for issue in held.issues}
    with pytest.raises(InputContractError):
        beam.bbs(held)
    failed = beam.design_and_detail(_proposal(legs=4, pitch=150))
    assert failed.engineering_status.value == "FAIL"


def test_support_balance_and_continuity_use_physical_zones():
    layout = create_beam_detailing(
        "B",
        "L",
        400,
        600,
        6000,
        35,
        25,
        500,
        510,
        510,
        510,
        2600,
        510,
        510,
        preferred_tension_bar_dia=20,
        preferred_compression_bar_dia=25,
        is_seismic=True,
        stirrup_spacing_start=90,
        stirrup_spacing_end=90,
    )
    assert not layout.is_valid
    assert "SEISMIC_SUPPORT_STEEL" in layout.remarks
    assert "SEISMIC_CONTINUITY" in layout.remarks


def test_multiple_actions_cannot_reuse_the_ordinary_link_capacity():
    spec = BeamInput(
        beam_id="B",
        story="1",
        geometry=BeamGeometryInput(
            b_mm=300, D_mm=500, span_mm=5000, bar_dia_mm=16, stirrup_dia_mm=8
        ),
        materials=MaterialsInput.m25_fe500(),
        load_cases=[
            LoadCaseInput("A", mu_knm=100, vu_kn=50),
            LoadCaseInput("B", mu_knm=100, vu_kn=100),
        ],
        detailing_config=DetailingConfigInput.seismic(),
    )
    response = api.design_from_input(spec)
    rows = response.detailing.case_checks
    assert [row["status"] for row in rows] == ["PASS", "FAIL"]
    assert rows[1]["zones"][1]["shear_ok"] is False
    assert not response.is_ok
    with pytest.raises(InputContractError):
        api.compute_bbs(response)


def test_spreadsheet_cannot_issue_a_rejected_seismic_layout(tmp_path):
    row = BeamDesignData(
        beam_id="B1",
        story="GF",
        b=300,
        D=550,
        d=492,
        span=5000,
        cover=40,
        fck=25,
        fy=500,
        Mu=150,
        Vu=80,
        Ast_req=800,
        Asc_req=400,
        stirrup_dia=8,
        stirrup_spacing=150,
        status="OK",
    )
    result = process_single_beam(row, str(tmp_path), is_seismic=True)
    assert not result.success and "SEISMIC_LINK_PITCH" in result.error
    assert result.dxf_path is None and not list(tmp_path.iterdir())


def _joint_request():
    source = (
        Path(__file__).parents[3]
        / "docs/verification/library-030-duct01-interior-joint.json"
    )
    raw = json.loads(source.read_bytes())["request"]
    raw.update(
        beam_bar_mm=20,
        beam_width_mm=560,
        column_width_mm=560,
        joint_depth_mm=900,
        beam_axis_across_column_mm=[x + 5 for x in raw["beam_axis_across_column_mm"]],
        joint_hoop_centres_mm=[18, 150, 250, 350, 450, 550, 650, 750, 882],
        applicability_reference="Synthetic face area control",
    )
    return raw


def test_joint_fails_even_when_both_effective_ratios_would_pass():
    raw = _joint_request()
    request = joint.load_joint(raw)
    result = joint.check_joint(request)
    assert result.status == "FAIL"
    assert [k for k, v in result.calculation["checks"].items() if not v] == [
        "beam_flexural_prerequisite"
    ]
    for plane, d in (("X", 838), ("Y", 795)):
        face = result.calculation["beam_section_by_plane"][plane]["steel_per_face"]
        assert face["provided_mm2"] == pytest.approx(400 * math.pi)
        assert 400 * math.pi / (560 * d) > 0.24 * math.sqrt(30) / 500
        assert face["minimum_mm2"] == pytest.approx(1325.050411116498)
        assert not face["minimum_ok"] and face["maximum_ok"]
    assert joint.render_joint_bbs_csv(result, current=request) is None
    assert joint.render_joint_svg(result, current=request) is None
    html = joint.render_joint_html(result, current=request)
    assert "1325.05" in html and "1256.64" in html and "FAIL" in html
    absent = joint.load_joint(dict(raw, applicability_reference=None))
    assert joint.check_joint(absent).status == "HOLD"


@pytest.mark.parametrize("width,bottom_below", [(250, False), (280, True)])
def test_report_keeps_strength_and_screens_each_installed_face(width, bottom_below):
    output = design_single_beam(
        units="IS456",
        beam_id="B1",
        story="L1",
        b_mm=width,
        D_mm=550,
        d_mm=496,
        span_mm=5000,
        cover_mm=40,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=50,
        vu_kn=50,
        stirrup_dia_mm=8,
    )
    assert output.is_ok
    data = report._beam_report_data_from_design(
        output.to_dict(), code="IS456", units="IS456"
    )
    payload = json.loads(report.export_json(data))
    score = {v["check"]: v for v in payload["stability_scorecard"]}
    warning = score["min_ductility"]
    assert warning["status"] == "WARN" and "top 226.19" in warning["message"]
    assert ("bottom 339.29" in warning["message"]) == bottom_below
    assert f"{width*550*0.0024:.2f}" in warning["message"]
    assert warning["message"] in report.render_design_report_single(
        {"code": "IS456", "units": "IS456", "beams": [output.to_dict()]}
    )
    assert score["max_ductility"]["status"] == "OK" and payload["is_ok"]
    missing = replace(data, steel_zones=())
    assert all(
        s.status == "INFO"
        for s in report.get_stability_scorecard(missing)
        if "ductility" in s.check
    )
