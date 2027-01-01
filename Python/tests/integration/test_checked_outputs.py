"""F14. The original action, decision and review travel through each output."""

import csv
import io
import json
from dataclasses import replace

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import ReviewStatus
from structural_lib.design.is456 import beam, column
from structural_lib.design.is13920 import frame, joint
from structural_lib.reports import generate_html_report, generate_html_report_from_dict
from structural_lib.services import report
from structural_lib.services.calculation_report import CalculationReport
from tests.integration import (
    test_circular_column_detailing as circular,
)
from tests.integration import (
    test_column_member_detailing as rectangular,
)
from tests.integration import (
    test_ductile_exterior_joint_reference as exterior,
)
from tests.integration import (
    test_ductile_frame_cut_reference as cut,
)
from tests.integration import (
    test_ductile_interior_joint_reference as interior,
)
from tests.integration.test_canonical_beam_facade import _request


def _denied(result):
    return replace(
        result,
        envelope=replace(result.envelope, review_status=ReviewStatus.REVIEWED_REJECTED),
    )


def _old(result):
    identity = replace(
        result.envelope.result_identity, library_content_identity="a" * 64
    )
    return replace(result, envelope=replace(result.envelope, result_identity=identity))


@pytest.mark.parametrize("combined", [False, True])
def test_report_uses_current_decision_before_rendering(combined):
    request = _request(with_detailing=combined)
    result = (
        beam.design_and_detail(request, detailing_standard=beam.DetailingStandard.IS456)
        if combined
        else beam.design(request)
    )
    original = result.design if combined else result
    assert result.is_ok
    rendered = CalculationReport.from_design_result(result)
    saved = rendered.to_dict()
    saved["results"]["flexure"]["ast_required"] = 0
    assert rendered.results.flexure["ast_required"] > 0
    assert "PASS" in rendered.to_html()
    assert "PASS" in generate_html_report(result)
    for render in (generate_html_report, generate_html_report_from_dict):
        with pytest.raises(TypeError):
            render(saved)
    denied = (
        replace(result, detailing=_denied(result.detailing))
        if combined
        else _denied(result)
    )
    if combined:
        # A mixed-build combined object already fails at construction.
        with pytest.raises(InputContractError):
            _old(result)
    for changed in (denied,) if combined else (_old(result), denied):
        assert not changed.is_ok
        for render in (CalculationReport.from_design_result, generate_html_report):
            with pytest.raises(ValueError, match="after verification"):
                render(changed)
    original.calculation.flexure.Ast_required = 0
    for render in (CalculationReport.from_design_result, generate_html_report):
        with pytest.raises(ValueError, match="after verification"):
            render(result)
        with pytest.raises(InputContractError):
            render(original.calculation)
    assert CalculationReport.from_design_result(beam.design(request)).results.summary[
        "is_ok"
    ]


@pytest.mark.parametrize("shape", ["rectangular", "circular"])
def test_denied_schedules_and_drawings_are_withheld(shape):
    if shape == "rectangular":
        request = column.load_column_member_detailing(
            rectangular._CASES["continuous"]["request"]
        )
        result = column.check_column_member_detailing(request)
        renderers = (
            column.render_column_member_bbs_csv,
            column.render_column_member_detailing_svg,
            column.render_column_member_detailing_html,
        )
    else:
        request = column.load_circular_column_detailing(
            circular.CASES["tied"]["request"]
        )
        result = column.check_circular_column_detailing(request)
        renderers = (
            column.render_circular_detailing_bbs_csv,
            column.render_circular_detailing_svg,
            column.render_circular_detailing_html,
        )
    denied = _denied(result)
    assert denied.to_dict()["envelope"]["review_status"] == "REVIEWED_REJECTED"
    for render in renderers:
        assert render(result)
        with pytest.raises(InputContractError):
            render(denied)


@pytest.mark.parametrize("profile", ["interior", "exterior", "frame"])
def test_checked_cut_does_not_drop_a_changed_decision_or_an_extra_action(profile):
    if profile == "frame":
        loader, check = frame.load_frame, frame.check_frame
        request = loader(cut.ACTIONS.read_bytes())
        render = frame.render_frame_html
        exports = (frame.render_frame_svg, frame.render_frame_bbs_csv)
    else:
        loader, check = joint.load_joint, joint.check_joint
        request = (
            interior._request(interior._fixture())
            if profile == "interior"
            else exterior._request(json.loads(exterior.FIXTURE.read_bytes()))
        )
        render = joint.render_joint_html
        exports = (joint.render_joint_svg, joint.render_joint_bbs_csv)
    result = check(request)
    extra = request.model_copy(update={"extra_moment_knm": 42})
    for intake in (loader, check):
        with pytest.raises(InputContractError):
            intake(extra)
    for fn in exports:
        assert fn(result, current=extra) is None
        assert fn(result, current=request)
    if profile != "frame":
        with pytest.raises(InputContractError):
            render(result, current=extra)
    assert result.input_hash in render(result)
    changed = replace(
        result, _calculation_json=json.dumps(dict(result.calculation, status="FAIL"))
    )
    for invalid in (_denied(result), _old(result), changed):
        for fn in exports:
            assert fn(invalid, current=request) is None
        with pytest.raises(InputContractError):
            render(invalid)
        with pytest.raises(InputContractError):
            invalid.to_dict()
    assert check(loader(request)).to_dict() == result.to_dict()


def test_missing_utilization_cannot_become_zero_or_a_safe_margin():
    cases = [
        {"case_id": "zero", "utilizations": {"shear": 0.0, "flexure": 0.0}},
        {"case_id": "unknown", "shear": {"is_safe": True}},
        {"case_id": "measured", "utilizations": {"shear": 0.8, "flexure": 0.7}},
    ]
    data = report.ReportData(
        job_id="test",
        code="IS456",
        units="IS456",
        beam={},
        cases=[],
        results={"cases": cases},
    )
    critical = report.get_critical_set(data)
    assert [row.utilization for row in critical] == [None, 0.8, 0.0]
    rendered = list(csv.DictReader(io.StringIO(report.export_critical_csv(critical))))
    for field in ("flexure_util", "shear_util", "utilization"):
        assert rendered[0][field] == "Unavailable"
        assert rendered[2][field] == "0.0000"
    scores = {s.check: s.status for s in report.get_stability_scorecard(data)}
    assert (
        scores["shear_margin"] == "INFO" and scores["governing_utilization"] == "WARN"
    )


def test_held_report_reconciles_saved_summary_member_and_case():
    saved = {
        "beams": [
            {
                "beam_id": "B2",
                "is_ok": True,
                "result_envelope": {"overall_status": "HOLD"},
            }
        ],
        "summary": {"passed": 1, "held": 0, "pass_rate": 1.0},
    }
    data = json.loads(report.export_design_json(saved))
    assert (
        data["summary"]["passed"],
        data["summary"]["held"],
        data["summary"]["pass_rate"],
    ) == (0, 1, 0)
    member = data["beams"][0]
    assert member["result_envelope"]["overall_status"] == "HOLD"
    assert not member["is_ok"] and not member["cases"][0]["is_ok"]
    assert "Unavailable" in report.render_design_report_single(saved)


def test_estimated_torsion_links_and_both_side_bars_in_preview_and_drawing(tmp_path):
    ez = pytest.importorskip("ezdxf")
    from structural_lib.services import bbs, dxf_export
    from structural_lib.visualization.geometry_3d import beam_to_3d_geometry
    from tests.integration.test_w3_reinforcement_root_causes import _canonical_payload

    checked = beam.design_and_detail(beam.load(_canonical_payload()))
    layout = checked.detailing.detailing
    geometry = beam_to_3d_geometry(layout)
    # 300 x 500, cover 40, link 8, side bars 16. Midway between z=58 and z=444.
    assert [
        (r.start_point.y, r.start_point.z)
        for r in geometry.rebars
        if r.bar_type == "side"
    ] == [(-94, 251), (94, 251)]
    assert geometry.metadata["stationBasis"] == "zone_estimate"
    # Three independent schedule estimates of 750/75+1, 1500/75+1 and 750/75+1.
    assert len(geometry.stirrups) == 43
    path = dxf_export.generate_beam_dxf(layout, str(tmp_path / "side.dxf"))
    csv_file = bbs.export_bbs_to_csv(
        list(beam.bbs(checked).items), str(tmp_path / "side.csv")
    )
    assert dxf_export.compare_bbs_dxf_marks(csv_file, path)["ok"]
    msp = ez.readfile(path).modelspace()
    assert sorted(
        e.dxf.center.x for e in msp.query("CIRCLE") if e.dxf.center.y == 251
    ) == [3556, 3744, 4056, 4244]
    assert [e.dxf.start.x for e in msp.query('LINE[layer=="REBAR_STIRRUP"]')] == [
        s.position_x for s in geometry.stirrups
    ]


def test_grouping_preserves_mark_ownership_and_all_checked_stations(tmp_path):
    ez = pytest.importorskip("ezdxf")
    from structural_lib.services import bbs, dxf_export
    from structural_lib.visualization.geometry_3d import beam_to_3d_geometry
    from tests.integration.test_seismic_beam_decisions import _proposal

    layout = beam.design_and_detail(_proposal()).detailing.detailing
    twin = replace(layout, beam_id="B3")
    other = replace(
        beam.design_and_detail(_proposal(middle=120)).detailing.detailing, beam_id="B2"
    )
    assert len(dxf_export.group_similar_beams([layout, other, twin])) == 2
    table = dxf_export.generate_beam_schedule_table([layout, other, twin])
    assert [row["count"] for row in table] == [2, 1]
    assert "@125" in table[0]["stirrups"] and "@120" in table[1]["stirrups"]
    drawing = dxf_export.generate_multi_beam_dxf(
        [layout, twin],
        str(tmp_path / "group.dxf"),
        group_similar_beams_opt=True,
        include_beam_schedule=True,
    )
    assert layout.beam_id == "B1"
    schedule = bbs.generate_bbs_document([layout, twin])
    marks = bbs.export_bbs_to_csv(schedule.items, str(tmp_path / "group.csv"))
    comparison = dxf_export.compare_bbs_dxf_marks(marks, drawing)
    assert comparison["ok"] and comparison["summary"]["dxf_marks"] == 10
    msp = ez.readfile(drawing).modelspace()
    links = list(msp.query('LINE[layer=="REBAR_STIRRUP"]'))
    expected = (
        [50 + 93.8 * i for i in range(11)]
        + [988 + 3024 * i / 25 for i in range(1, 25)]
        + [4012 + 93.8 * i for i in range(11)]
    )
    assert [line.dxf.start.x for line in links] == pytest.approx(expected)
    assert all(e.dxf.end.x == e.dxf.start.x for e in links)
    left, mid, right = layout.stirrup_stations_by_zone_mm
    layout.stirrup_stations_by_zone_mm = (left[1:], mid, right)
    with pytest.raises(InputContractError):
        beam_to_3d_geometry(layout)


def test_saved_pitch_survives_cli_schedule_and_invalid_edits_cannot_disappear(tmp_path):
    from structural_lib import __main__ as cli
    from structural_lib.insights import SmartDesigner
    from structural_lib.services import api
    from structural_lib.services.beam_pipeline import BeamDesignOutput

    header = (
        "BeamID,Story,b,D,eff_d,Span,Cover,fck,fy,Mu,Vu,Stirrup_Dia,Stirrup_Spacing"
    )
    source = tmp_path / "design.csv"
    output = tmp_path / "results.json"
    summary = tmp_path / "results.csv"
    source.write_text(
        header
        + "\nB1,S1,300,500,444,4000,40,25,500,150,80,8,150\nB2,L4,300,500,457,5000,40,25,500,2000,75,8,150\n"
    )
    assert (
        cli.main(["design", str(source), "-o", str(output), "--summary", str(summary)])
        == 0
    )
    data = json.loads(output.read_bytes())
    good, bad = data["beams"]
    rows = list(csv.DictReader(io.StringIO(summary.read_text())))
    assert [(row["beam_id"], row["overall_status"]) for row in rows] == [
        ("B1", "PASS"),
        ("B2", "FAIL"),
    ]
    assert rows[1]["governing_utilization"] == ""
    assert bad["governing_utilization"] is None
    bad["result_envelope"]["result_identity"]["library_content_identity"] = "0" * 64
    with pytest.raises(ValueError, match="not current"):
        BeamDesignOutput.from_dict(bad)
    assert [z["spacing"] for z in good["detailing"]["stirrups"]] == [150] * 3
    current = {"beams": [good]}
    layout = api.compute_detailing(current)[0]
    assert [z.spacing for z in layout.stirrups] == [150] * 3
    assert api.compute_bbs(layout).items
    for units in (None, "inches"):
        for consume in (api.compute_detailing, report.export_design_json):
            with pytest.raises(ValueError):
                consume(dict(current, units=units))
    design = BeamDesignOutput.from_dict(good)
    check = SmartDesigner.analyze(
        design=design,
        span_mm=4000,
        mu_knm=150,
        vu_kn=700,
        include_cost=False,
        include_sensitivity=False,
    )
    assert check.summary.design_status == "HOLD"
    good["detailing"]["bottom_bars"][0]["count"] = 20
    for config in (None, {"stirrup_spacing_mm": 100}):
        with pytest.raises(ValueError, match="Saved reinforcement"):
            api.compute_detailing(current, config=config)
    schedule = tmp_path / "bars.csv"
    for invalid in [
        json.dumps(current),
        output.read_text().replace('"mu_knm":', '"mu_knm": 680, "mu_knm":', 1),
    ]:
        output.write_text(invalid)
        assert cli.main(["bbs", str(output), "-o", str(schedule)]) != 0
        assert not schedule.exists()
    assert cli.main(["validate", str(output), "--type", "results"]) != 0


def test_smart_flat_does_not_replace_missing_or_misspelled_loads(tmp_path):
    from structural_lib import __main__ as cli

    source = tmp_path / "raw.json"
    target = tmp_path / "smart.json"
    raw = {
        "b_mm": 300,
        "D_mm": 500,
        "d_mm": 444,
        "cover_mm": 40,
        "span_mm": 4000,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "mu_knm": 150,
        "vu_kn": 80,
    }
    args = [
        "smart",
        str(source),
        "--format",
        "json",
        "-o",
        str(target),
        "--no-cost",
        "--no-sensitivity",
    ]
    for wrong in (
        dict(raw, Mu=680),
        dict(raw, tu_knm=30),
        dict(raw, units="kips"),
        {k: v for k, v in raw.items() if k != "vu_kn"},
    ):
        source.write_text(json.dumps(wrong))
        assert cli.main(args) != 0 and not target.exists()
    source.write_text(json.dumps(raw))
    assert cli.main(args) == 0
    assert json.loads(target.read_text())["design_result"]["loads"]["mu_knm"] == 150


def test_drafting_uses_supplied_steel_and_never_invents_geometry():
    from structural_lib.services import api

    raw = {
        "beam_id": "B",
        "geometry": {"b_mm": 300, "D_mm": 500, "span_mm": 5000, "cover_mm": 25},
        "materials": {"fck": 25, "fy": 415},
        "reinforcement": {"ast_mm2": 1200, "asc_mm2": 0},
    }
    layout = api.compute_detailing({"beams": [raw]})[0]
    assert all(row.area_provided >= 1200 for row in layout.bottom_bars)
    del raw["geometry"]["span_mm"]
    with pytest.raises(ValueError, match="span_mm"):
        api.compute_detailing({"beams": [raw]})
