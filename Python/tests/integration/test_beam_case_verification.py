"""SE8B. One proposed layout, all simultaneous actions, current service inputs."""

import json
import math
from copy import deepcopy

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.inputs import (
    BeamGeometryInput,
    BeamInput,
    DetailingConfigInput,
    LoadCaseInput,
    MaterialsInput,
)
from structural_lib.services import api, beam_pipeline, job_runner, report

SECTION = {"b_mm": 300, "D_mm": 500, "d_mm": 444, "fck_nmm2": 25, "fy_nmm2": 500}


@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize(
    ("v", "pitch", "accepted"),
    [
        (120, None, True),
        (200, None, False),
        (200, 100, True),
        (200, 125, True),
        (300, None, False),
        (300, 75, False),
        (330, None, False),
    ],
)
def test_one_schedule_for_every_requested_pair(reverse, v, pitch, accepted):
    # IS 456:2000 Table 19 (M25), Cl 40.4. Credit all five continuous Ø16.
    pairs = [LoadCaseInput("M", 150, 60), LoadCaseInput("V", 45, v)]
    beam = BeamInput(
        "B",
        "L1",
        BeamGeometryInput(b_mm=300, D_mm=500, span_mm=5000, bar_dia_mm=16),
        MaterialsInput(fck_nmm2=25, fy_nmm2=500),
        load_cases=pairs[::-1] if reverse else pairs,
        detailing_config=DetailingConfigInput(
            stirrup_dia_mm=8,
            stirrup_spacing_start_mm=pitch or 150,
            stirrup_spacing_mid_mm=pitch or 200,
        ),
    )
    sizing = api.design_from_input(beam, include_detailing=False)
    assert sizing.is_ok is (v <= 200)
    combined = api.design_from_input(beam)
    assert combined.is_ok is combined.detailing.design_accepted is accepted
    rows = {row["case_id"]: row for row in combined.detailing.case_checks}
    assert {(r["mu_knm"], r["vu_kn"]) for r in rows.values()} == {(150, 60), (45, v)}
    concrete = (
        (0.57 + (100 * 5 * math.pi * 64 / (300 * 444) - 0.75) * 0.07 / 0.25)
        * 300
        * 444
        / 1000
    )
    for zone in rows["V"]["zones"]:
        resistance = concrete + 0.87 * 415 * 32 * math.pi * 444 / (
            zone["spacing_mm"] * 1000
        )
        assert zone["capacity_kn"] == pytest.approx(resistance, abs=1e-9)
        assert zone["shear_ok"] is (resistance >= v)
    assert len(combined.to_dict()["detailing"]["case_checks"]) == 2
    with pytest.raises(ValueError, match="multi-case"):
        api.build_detailing_input(combined.design, d_mm=444)
    assert all(len(r["physical_flexure"]) == 3 for r in rows.values())
    if accepted:
        assert len(api.compute_bbs(combined).items) == 9
        rows["V"]["vu_kn"] = 1
        with pytest.raises(InputContractError):
            api.compute_bbs(combined.detailing)
    else:
        assert "V:" in combined.remarks
        for value in (combined, combined.detailing, [combined.detailing]):
            with pytest.raises(InputContractError):
                api.compute_bbs(value)


def _saved(v):
    design = api.design_beam_is456(
        units="IS456",
        case_id="U",
        mu_knm=150,
        vu_kn=v,
        asv_mm2=32 * math.pi,
        stirrup_dia_mm=8,
        **SECTION
    )
    return api.build_detailing_input(design, d_mm=444)


@pytest.mark.parametrize("change", ["shear", "spacing", "area", "force", "service"])
def test_result_reuse_requires_recalculation(change):
    high, low = _saved(240), _saved(60)
    assert [s.spacing for s in api.compute_detailing(high)[0].stirrups] == [75] * 3
    row = high["beams"][0]
    if change == "shear":
        row["shear"] = low["beams"][0]["shear"]
    elif change == "spacing":
        row["shear"]["spacing"] = 300
    elif change == "area":
        row["flexure"]["ast_required_mm2"] -= 10
    elif change == "force":
        row["design_inputs"]["vu_kn"] = 60
    else:
        row["design_inputs"]["deflection_params"] = {"span_mm": 4000, "d_mm": 444}
    with pytest.raises(InputContractError):
        api.compute_detailing(high)
    with pytest.raises(InputContractError):
        api.compute_report(high, format="json")


def test_pipeline_restore_checks_calculation_and_service_flags():
    current = beam_pipeline.design_single_beam(
        units="IS456",
        beam_id="B",
        story="L1",
        span_mm=5000,
        cover_mm=40,
        mu_knm=150,
        vu_kn=240,
        include_detailing=False,
        include_serviceability=True,
        **SECTION
    )
    data = json.loads(json.dumps(current.to_dict()))
    assert beam_pipeline.BeamDesignOutput.from_dict(data).is_ok
    for key, field, value in [
        ("shear", "sv_required_mm", 300),
        ("serviceability", "deflection_ok", False),
        ("serviceability", "deflection_utilization", 0.25),
    ]:
        mixed = deepcopy(data)
        mixed[key][field] = value
        with pytest.raises(InputContractError):
            beam_pipeline.BeamDesignOutput.from_dict(mixed)


@pytest.mark.parametrize("span,passed", [(7000, True), (7000.01, False), (8000, False)])
def test_service_depth_and_required_coverage(span, passed):
    geometry = dict(SECTION, D_mm=400, d_mm=350)
    row = {"case_id": "G", "mu_knm": 80, "vu_kn": 60, "required_checks": ["deflection"]}
    params = {"span_mm": span, "support_condition": "simply_supported"}
    result = api.check_beam_is456(
        units="IS456", cases=[row], deflection_defaults=params, **geometry
    )
    assert result.is_ok is passed
    assert result.cases[0].deflection.computed["ld_ratio"] == pytest.approx(span / 350)
    for invalid in (None, {}, dict(params, d_mm=450)):
        with pytest.raises(ValueError, match="deflection"):
            api.check_compliance_report(
                cases=[dict(row, deflection_params=invalid)],
                deflection_defaults=params,
                **geometry
            )
    with pytest.raises(ValueError, match="required"):
        api.check_compliance_report(cases=[row], **geometry)
    assert (
        api.check_compliance_report(cases=[dict(row, required_checks=[])], **geometry)
        .cases[0]
        .deflection
        is None
    )


def test_crack_strain_and_limit_are_independent_of_report_path():
    section = dict(SECTION, D_mm=550, d_mm=502)
    c = {
        "exposure_class": "moderate",
        "acr_mm": math.hypot(48, 48) - 8,
        "cmin_mm": 40,
        "x_mm": 150,
        "epsilon_m": 0.0015,
        "fs_service_nmm2": 280,
    }
    row = {"case_id": "G", "mu_knm": 80, "vu_kn": 60}
    result = api.check_compliance_report(cases=[row], crack_width_defaults=c, **section)
    assert not result.is_ok
    assert result.cases[0].crack_width.computed["wcr_mm"] == pytest.approx(
        0.24510403022939192, abs=1e-12
    )
    assert result.cases[0].crack_width.computed["limit_mm"] == 0.2
    mild = dict(c, exposure_class="mild", fs_service_nmm2=400)
    assert api.check_compliance_report(
        cases=[row], crack_width_defaults=mild, **section
    ).is_ok
    assert not api.check_compliance_report(
        cases=[row], crack_width_defaults=dict(mild, limit_mm=0.2), **section
    ).is_ok
    for override in (
        {"fs_service_nmm2": 400.001},
        {"h_mm": 350},
        {"x_mm": 503},
        {"fs_service_nmm2": 150},
        {"fs_service_nmm2": None},
        {"epsilon_m": None},
    ):
        with pytest.raises(ValueError, match="crack_width"):
            api.check_compliance_report(
                cases=[dict(row, crack_width_params=override)],
                crack_width_defaults=mild,
                **section
            )
    with pytest.raises(ValueError, match="project"):
        api.check_compliance_report(
            cases=[dict(row, crack_width_params={"limit_mm": 0.3})],
            crack_width_defaults=dict(mild, limit_mm=0.15),
            **section
        )


def test_changed_report_rows_rejected_even_with_original_input_hash(tmp_path):
    job = {
        "schema_version": 1,
        "job_id": "B",
        "units": "IS456",
        "code": "IS456",
        "beam": dict(
            SECTION,
            required_checks=["deflection"],
            deflection_defaults={"span_mm": 5000},
        ),
        "cases": [{"case_id": "G", "mu_knm": 80, "vu_kn": 60}],
    }
    job_runner.run_job_is456(job=job, out_dir=tmp_path)
    assert report.load_report_data(tmp_path).is_ok
    path = tmp_path / "design/design_results.json"
    saved = json.loads(path.read_text())
    saved["cases"][0]["deflection"] = None
    path.write_text(json.dumps(saved))
    with pytest.raises(ValueError, match="recalculated"):
        report.load_report_data(tmp_path)
    del saved["job"]["job_input_id"]
    path.write_text(json.dumps(saved))
    with pytest.raises(ValueError, match="recalculated"):
        report.load_report_data(tmp_path)


def test_rebuild_saved_layout_before_reporting():
    design = beam_pipeline.design_single_beam(
        units="IS456",
        beam_id="B",
        story="L1",
        span_mm=5000,
        cover_mm=40,
        mu_knm=150,
        vu_kn=240,
        stirrup_spacing_start_mm=75,
        stirrup_spacing_mid_mm=75,
        stirrup_spacing_end_mm=75,
        **SECTION
    )
    original = design.to_dict()
    assert beam_pipeline.BeamDesignOutput.from_dict(original).is_ok
    for name, key, value in [("bottom_bars", "count", 2), ("stirrups", "spacing", 300)]:
        changed = deepcopy(original)
        changed["detailing"][name][1][key] = value
        with pytest.raises((ValueError, InputContractError)):
            beam_pipeline.BeamDesignOutput.from_dict(changed)


def test_case_coverage_and_project_exposure_cannot_be_erased():
    row = {"case_id": "A", "mu_knm": 45, "vu_kn": 60}
    with pytest.raises(ValueError, match="unique"):
        api.check_compliance_report(cases=[row, row], **SECTION)
    with pytest.raises(ValueError, match="project"):
        api.check_compliance_report(
            cases=[dict(row, crack_width_params={"exposure_class": "mild"})],
            crack_width_defaults={"exposure_class": "moderate"},
            **SECTION
        )
    with pytest.raises(ValueError, match="required"):
        beam_pipeline.design_multiple_beams(
            units="IS456", beams=[dict(SECTION, **row, required_checks=["crack_width"])]
        )
