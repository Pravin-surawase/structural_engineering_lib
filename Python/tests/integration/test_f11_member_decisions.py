"""Independent member limits and end-to-end decision controls for F11."""

import csv
import json
import math
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import ReviewStatus
from structural_lib.design import summarize
from structural_lib.design.is456 import beam
from structural_lib.services import api, beam_audit, beam_pipeline, job_runner
from tests.integration.test_beam_serviceability import typed_audit_request
from tests.integration.test_canonical_beam_facade import _request
from tests.unit.test_beam_audit import _request as strength_audit_request

SECTION = {
    "b_mm": 300,
    "D_mm": 500,
    "d_mm": 450,
    "fck_nmm2": 25,
    "fy_nmm2": 500,
    "pt_percent": 0.5,
}
LINKS = {"case_id": "links", "mu_knm": 40, "vu_kn": 200}
SIZING = {"case_id": "sizing", "mu_knm": 190, "vu_kn": 20}


@pytest.mark.parametrize("diameter", [6, 8, 10])
@pytest.mark.parametrize("grade", [250, 415, 500])
def test_closest_pitch_boundary(diameter, grade):
    # M25, pt=0.5%. Table 19, Table 20 and Cl 40.4. The 75 mm
    # floor belongs to the library's catalogue. Work in N and mm.
    pi = Decimal("3.141592653589793238462643383279502884197")
    area = pi * diameter**2 / 2
    steel = Decimal("0.87") * min(grade, 415) * area * 450 / 75
    maximum = (
        min(Decimal("3.1") * 300 * 450, Decimal("0.49") * 300 * 450 + steel) / 1000
    )
    for delta in (-1, 0, 1):
        demand = float(maximum + delta * Decimal("0.00001"))
        row = {**LINKS, "vu_kn": demand, "fy_transverse_nmm2": grade}
        report = api.check_beam_is456(
            units="IS456", cases=[row], **SECTION, asv_mm2=float(area)
        )
        assert report.is_ok is (delta <= 0)
        if delta > 0:
            assert report.cases[0].utilizations["shear"] > 1


def test_link_failure_governs_across_row_order_job_json_and_csv(tmp_path):
    section = {**SECTION, "asv_mm2": math.pi * 18}
    # Required link force 133.85 kN. At 75 mm these legs can add
    # 122.501379 kN. The web alone would show only 0.478.
    expected = (200 - 66.15) / (188.65137897848825 - 66.15)
    for cases in ([SIZING, LINKS], [LINKS, SIZING]):
        report = api.check_compliance_report(cases, **section)
        assert not report.is_ok and report.governing_case_id == "links"
        assert report.summary["governing_worst_check"] == "shear"
        assert report.governing_utilization == pytest.approx(expected, abs=1e-12)
    job = {
        "schema_version": 1,
        "job_id": "F11",
        "code": "IS456",
        "units": "IS456",
        "beam": section,
        "cases": [SIZING, LINKS],
    }
    assert (
        job_runner.run_job_is456(job=job, out_dir=tmp_path)["governing_case_id"]
        == "links"
    )
    design = tmp_path / "design"
    result = json.loads((design / "design_results.json").read_text())
    assert result["summary"]["governing_case_id"] == "links"
    with (design / "compliance_summary.csv").open(newline="") as stream:
        safe, failed = csv.DictReader(stream)
    assert safe["case_id"] == "sizing" and failed["case_id"] == "links"
    assert float(failed["util_shear"]) == pytest.approx(expected)
    with pytest.raises(ValueError, match="stirrup_legs"):
        job_runner.run_job_is456(
            job={**job, "beam": {**section, "stirrup_legs": 4}}, out_dir=tmp_path
        )
    assert json.loads((design / "design_results.json").read_text()) == result


@pytest.mark.parametrize(
    "extra",
    [
        {"asv_mm2": math.pi * 18},
        {"stirrup_dia_mm": 6, "stirrup_legs": 2},
        {"pt_percent": 0.25},
        {"mu_knm": True},
        {"vu_kn": -250},
        {"tu_knm": 90},
        {"required_checks": ["deflection"]},
    ],
)
def test_single_section_report_cannot_discard_row_basis(extra):
    for operation, args in (
        (api.check_beam_is456, {"units": "IS456"}),
        (api.check_compliance_report, {}),
    ):
        with pytest.raises(ValueError):
            operation(cases=[{**LINKS, **extra}], **SECTION, **args)


def test_multiple_beams_keep_supported_inputs_and_reject_unhandled_demands():
    row = {**SECTION, **LINKS}

    def run(**extra):
        return beam_pipeline.design_multiple_beams(
            units="IS456", beams=[{**row, **extra}], include_detailing=False
        )

    assert run(tu_knm=0).summary["passed"] == 1
    assert run(asv_mm2=18 * math.pi).summary["failed"] == 1
    for field, value in (
        ("tu_knm", 90),
        ("fy_transverse_nmm2", 250),
        ("mu_knm", True),
        ("axial_kn", 40),
    ):
        with pytest.raises(ValueError, match=field):
            run(**{field: value})


def test_composed_evidence_and_qualified_review_are_independent():
    request = _request(with_detailing=True)
    result = beam.design_and_detail(
        request, detailing_standard=beam.DetailingStandard.IS456
    )
    assert (
        result.is_ok
        and summarize(result).eligible
        and summarize(result).review_required
    )
    schedule = beam.bbs(result).summary
    assert (schedule.total_items, schedule.total_bars, schedule.total_weight_kg) == (
        9,
        46,
        146.29,
    )
    original = result.design
    detail = result.detailing
    rejected = replace(
        detail,
        envelope=replace(detail.envelope, review_status=ReviewStatus.REVIEWED_REJECTED),
    )
    combined = replace(result, detailing=rejected)
    assert combined.to_dict()["envelope"]["review_status"] == "REVIEWED_REJECTED"
    assert not combined.is_ok and not summarize(combined).eligible
    assert "review" in summarize(combined).open_checks
    with pytest.raises(InputContractError):
        beam.bbs(combined)
    bad = request.model_copy(
        update={"actions": request.actions.model_copy(update={"axial_kn": 230})}
    )
    for entry in (beam.load, beam.design):
        with pytest.raises(InputContractError):
            entry(bad)
    assert summarize(result, current_request=bad).status == "STALE"
    other = beam.design(
        request.model_copy(
            update={"actions": request.actions.model_copy(update={"mu_knm": 110.0})}
        )
    )
    assert other.is_ok
    mixed = replace(original, calculation=other.calculation)
    for changed in (
        mixed,
        replace(result, design=mixed),
        replace(detail, layout_sha256=None),
        replace(detail, physical_flexure=()),
    ):
        assert not changed.is_ok and summarize(changed).status == "STALE"
        assert (
            json.loads(api.compute_report(changed, format="json"))["envelope"][
                "overall_status"
            ]
            == "STALE"
        )
    original.calculation.flexure.Ast_required /= 2
    assert not result.is_ok and summarize(result).status == "STALE"
    with pytest.raises(InputContractError):
        beam.bbs(result)


@pytest.mark.parametrize("detailed", [False, True])
def test_saved_beam_replays_the_same_evidence_before_restore_or_export(detailed):
    result = beam_pipeline.design_single_beam(
        units="IS456",
        beam_id="B1",
        story="L1",
        span_mm=4000,
        cover_mm=40,
        mu_knm=100,
        vu_kn=80,
        include_detailing=detailed,
        include_serviceability=True,
        **{**SECTION, "d_mm": 444, "pt_percent": None},
    )
    saved = result.to_dict()
    assert beam_pipeline.BeamDesignOutput.from_dict(saved).is_ok
    assert api.compute_detailing({"beams": [saved]})[0].design_accepted
    for path, value in (
        ("result_envelope.review_status", "REVIEWED_REJECTED"),
        ("result_envelope.engineering_status", "HOLD"),
        ("result_envelope.result_identity.calculation_identity", "other"),
        ("design_inputs.axial_kn", 80),
        ("loads.tu_knm", 97),
        ("serviceability.deflection_ok", False),
        ("governing_check", "another"),
    ):
        changed = json.loads(json.dumps(saved))
        item = changed
        *parents, field = path.split(".")
        for key in parents:
            item = item[key]
        item[field] = value
        with pytest.raises(InputContractError):
            beam_pipeline.BeamDesignOutput.from_dict(changed)
        with pytest.raises(InputContractError):
            api.compute_detailing({"beams": [changed]})


@pytest.mark.parametrize(
    "key,name,load,check,render",
    [
        (
            "beam05-member-detailing",
            "continuous",
            beam.load_continuous_detailing,
            beam.check_continuous_detailing,
            beam.render_continuous_detailing_html,
        ),
        (
            "serv02-beam-history",
            "multilayer_history",
            beam.load_finite_service_history,
            beam.check_finite_service_history,
            beam.render_finite_service_history_html,
        ),
        (
            "flow02-beam-catalogue",
            None,
            beam.load_section_catalogue,
            beam.select_section_catalogue,
            beam.render_section_catalogue_html,
        ),
    ],
)
def test_member_artifacts_require_the_original_checked_output(
    key, name, load, check, render
):
    source = (
        Path(__file__).resolve().parents[3]
        / "docs"
        / "verification"
        / f"library-029-{key}.json"
    )
    saved = json.loads(source.read_text())
    request = load((saved["cases"][name] if name else saved)["request"])
    for entry in (load, check):
        with pytest.raises(InputContractError):
            entry(request.model_copy(update={"axial_kn": 50}))
    result = check(request)
    assert result.is_ok and render(result)
    assert not replace(result, _artifact_basis=None).is_ok
    data = result.calculation
    if "bbs" in data:
        rejected = replace(
            result,
            envelope=replace(
                result.envelope, review_status=ReviewStatus.REVIEWED_REJECTED
            ),
        )
        assert beam.render_continuous_detailing_bbs_csv(rejected) is None
        assert beam.render_continuous_detailing_svg(rejected) is None
        data["bbs"]["outputs"]["bbs"]["rows"][0]["scheduled_bar_count"] = 971
        assert beam.render_continuous_detailing_bbs_csv(result) is None
        assert beam.render_continuous_detailing_svg(result) is None
    elif "history" in data:
        data["history"] = None
    else:
        data["selected_id"] = "wrong"
    assert not result.is_ok and summarize(result).status == "STALE"
    assert result.to_dict()["envelope"]["overall_status"] == "STALE"
    with pytest.raises(InputContractError):
        render(result)


def _audit_case(request):
    inputs = beam_audit.build_beam_audit_inputs_v1(request).inputs
    return beam_audit.BeamAuditRowEvaluationRequestV1(
        row=inputs.rows[0],
        scenario_id=request.demand.scenario.scenario_id,
        context_sha256=inputs.inputs_sha256,
        require_serviceability=request.require_serviceability,
    )


def test_same_row_service_limit_changes_the_decision_and_cannot_be_substituted():
    case = _audit_case(typed_audit_request())
    canonical = case.row.canonical_request
    service = canonical.serviceability
    strict = service.model_copy(
        update={"crack_width": service.crack_width.model_copy(update={"limit_mm": 0.1})}
    )
    changed = case.row.model_copy(
        update={
            "serviceability_basis": case.row.serviceability_basis.model_copy(
                update={"value": strict}
            )
        }
    )
    assert beam_audit.evaluate_beam_audit_row_v1(case).verdict == "PASS"
    assert (
        beam_audit.evaluate_beam_audit_row_v1(
            case.model_copy(update={"row": changed})
        ).verdict
        == "BLOCKED"
    )
    both = changed.model_copy(
        update={
            "canonical_request": canonical.model_copy(update={"serviceability": strict})
        }
    )
    failed = beam_audit.evaluate_beam_audit_row_v1(
        case.model_copy(update={"row": both})
    )
    assert failed.verdict == "FAIL"
    assert failed.row.checks[-1].utilization.value == pytest.approx(1.6844919786096257)


def test_signed_moment_requires_a_face_and_failure_survives_unavailable_ratio():
    case = _audit_case(strength_audit_request())
    row = case.row
    canonical = row.canonical_request

    def evaluate(updated):
        return beam_audit.evaluate_beam_audit_row_v1(
            case.model_copy(update={"row": updated})
        )

    assert row.action.m3_knm != 0
    actions = canonical.actions.model_copy(update={"primary_tension_face": None})
    assert (
        evaluate(
            row.model_copy(
                update={
                    "tension_face": "ZERO_MOMENT",
                    "canonical_request": canonical.model_copy(
                        update={"actions": actions}
                    ),
                }
            )
        ).verdict
        == "BLOCKED"
    )
    action = row.action.model_copy(update={"m3_knm": 2000.0, "t_knm": 0.0})
    action = action.model_copy(
        update={"row_sha256": beam_audit.canonical_beam_action_row_sha256_v1(action)}
    )
    overload = canonical.model_copy(
        update={
            "actions": canonical.actions.model_copy(
                update={"mu_knm": 2000.0, "tu_knm": 0.0}
            ),
            "source_provenance": action.row_sha256,
            "calculation_basis": canonical.calculation_basis.model_copy(
                update={"pt_percent": None}
            ),
        }
    )
    failed = evaluate(
        row.model_copy(update={"action": action, "canonical_request": overload})
    )
    assert failed.verdict == "FAIL"
    assert failed.row.checks[0].outcome.value == "FAIL"
    assert failed.row.checks[1].utilization.state == "UNAVAILABLE"
    assert failed.row.checks[1].utilization.reason_code == "UTILIZATION_NOT_EVALUATED"
    assert json.loads(failed.model_dump_json())["verdict"] == "FAIL"
