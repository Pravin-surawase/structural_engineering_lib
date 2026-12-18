"""LIB-PRO-013 B0 canonical beam contract and consumer evidence."""

from __future__ import annotations

import json
import math
import subprocess
import sys
from dataclasses import replace
from inspect import Parameter, signature
from typing import get_type_hints

import pytest

from structural_lib.__main__ import main as cli_main
from structural_lib.core.errors import CalculationError, InputContractError
from structural_lib.core.result_contract import EngineeringStatus, FreshnessStatus
from structural_lib.design.is456 import beam
from structural_lib.services.api import (
    compute_bbs,
    compute_dxf,
    compute_report,
    design_beam_is456,
    export_bbs,
)
from structural_lib.services.bbs import generate_bbs_document


def _detailing() -> beam.BeamDetailingOptionsV1:
    return beam.BeamDetailingOptionsV1(
        standard=beam.DetailingStandard.IS456,
        clear_cover_mm=40,
        tension_bar_diameter_mm=20,
        compression_bar_diameter_mm=16,
        nominal_top_steel_ratio=0.25,
        stirrup_diameter_mm=8,
        stirrup_legs=2,
        stirrup_spacing_support_mm=150,
        stirrup_spacing_mid_mm=200,
    )


def _request(*, with_detailing: bool = False) -> beam.BeamDesignInputV1:
    detailing = _detailing() if with_detailing else None
    return beam.input(
        member_id="B1",
        story="GF",
        case_id="ULS-1",
        span_mm=5000,
        b_mm=300,
        D_mm=550,
        d_mm=492 if with_detailing else 500,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=150,
        vu_kn=80,
        d_dash_mm=56 if with_detailing else 50,
        asv_mm2=detailing.asv_mm2 if detailing is not None else 100,
        detailing=detailing,
    )


def test_strength_only_span_keyword_is_required_and_nullable() -> None:
    span = signature(beam.input).parameters["span_mm"]
    assert span.kind == Parameter.KEYWORD_ONLY
    assert span.default is Parameter.empty
    assert get_type_hints(beam.input)["span_mm"] == (float | None)

    data = _request().model_dump(mode="json")
    arguments = {
        **data["identity"],
        **data["section"],
        **data["materials"],
        **data["actions"],
        **data["calculation_basis"],
    }
    arguments.pop("span_mm")
    with pytest.raises(TypeError, match="span_mm"):
        beam.input(**arguments)

    request = beam.input(**arguments, span_mm=None)
    assert request.section.span_mm is None
    assert beam.design(request).engineering_status.value == "PASS"
    data["section"].pop("span_mm")
    assert beam.load(data) == request

    with pytest.raises(InputContractError) as error:
        beam.input(**arguments, span_mm=0)
    assert (error.value.issues[0].code, error.value.issues[0].path) == (
        "INPUT_OUT_OF_RANGE",
        "section.span_mm",
    )

    options = _detailing()
    arguments["asv_mm2"] = options.asv_mm2
    with pytest.raises(InputContractError, match="section.span_mm is required"):
        beam.input(**arguments, span_mm=None, detailing=options)


def test_typed_beam_does_not_load_project_or_output_adapters() -> None:
    script = """
import json
import sys

from structural_lib.design.is456 import beam

request = beam.load_json(sys.stdin.read())
assert beam.design(request).engineering_status.value == "PASS"
excluded = (
    "fastapi_app", "openpyxl", "ezdxf", "comtypes",
    "structural_lib.__main__",
    "structural_lib.codes.is13920.column",
    "structural_lib.codes.is13920.joint",
    "structural_lib.codes.is456.column",
    "structural_lib.codes.is456.combined_footing",
    "structural_lib.codes.is456.footing",
    "structural_lib.codes.is456.slab",
    "structural_lib.codes.is456.strap_footing",
    "structural_lib.reporting", "structural_lib.visualization",
    "structural_lib.services._physical_dxf",
    "structural_lib.services.beam_pipeline",
    "structural_lib.services.calculation_report",
    "structural_lib.services.cli_design",
    "structural_lib.services.combined_footing_api",
    "structural_lib.services.dxf_export",
    "structural_lib.services.etabs_import",
    "structural_lib.services.etabs_live_bridge",
    "structural_lib.services.excel_workbench",
    "structural_lib.services.floor_review",
    "structural_lib.services.job_runner",
    "structural_lib.services.report",
    "structural_lib.services.strap_footing_api",
)
loaded = sorted(
    name for name in sys.modules
    if any(name == owner or name.startswith(owner + ".") for owner in excluded)
)
print(json.dumps(loaded))
"""
    child = subprocess.run(
        [sys.executable, "-c", script],
        input=_request().model_dump_json(),
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(child.stdout) == []


@pytest.mark.parametrize(
    ("path", "value", "code"),
    [
        ("actions.mu_knm", "150", "INPUT_TYPE_INVALID"),
        ("actions.vu_kn", True, "INPUT_TYPE_INVALID"),
        ("actions.mu_knm", math.inf, "INPUT_NOT_FINITE"),
        ("actions.mu_knm", -1, "INPUT_OUT_OF_RANGE"),
        ("identity.member_id", "", "IDENTITY_INVALID"),
    ],
)
def test_strict_nested_request_raises_only_library_input_errors(path, value, code):
    payload = _request().model_dump(mode="python")
    owner, field = path.split(".")
    payload[owner][field] = value

    with pytest.raises(InputContractError) as exc_info:
        beam.load(payload)

    assert exc_info.value.issues[0].path == path
    assert exc_info.value.issues[0].code == code


def test_extra_fields_and_invalid_enum_do_not_expose_pydantic_errors():
    payload = _request(with_detailing=True).model_dump(mode="python")
    payload["unexpected"] = 1
    payload["detailing"]["standard"] = "DEFAULT"

    with pytest.raises(InputContractError) as exc_info:
        beam.load(payload)

    assert {issue.code for issue in exc_info.value.issues} == {
        "ENUM_VALUE_INVALID",
        "EXTRA_FIELD_FORBIDDEN",
    }


def test_advertised_beam_fields_have_machine_readable_validation_dimensions():
    contracts = {item.path: item for item in beam.BEAM_FIELD_CONTRACTS}

    assert "identity.member_id" in contracts
    assert "actions.mu_knm" in contracts
    assert "actions.primary_tension_face" in contracts
    assert "detailing.stirrup_spacing_support_mm" in contracts
    assert "detailing.side_face_bar_diameter_mm" in contracts
    assert (
        "side_face_bar_diameter_mm"
        not in _request(with_detailing=True).model_dump()["detailing"]
    )
    assert "primary_tension_face" not in _request().model_dump()["actions"]
    assert all(item.dimensions for item in contracts.values())
    assert len(contracts) == len(beam.BEAM_FIELD_CONTRACTS)


def test_canonical_and_compatibility_strength_results_are_numerically_identical():
    canonical = beam.design(_request())
    compatibility = design_beam_is456(
        units="IS456",
        case_id="ULS-1",
        mu_knm=150,
        vu_kn=80,
        b_mm=300,
        D_mm=550,
        d_mm=500,
        fck_nmm2=25,
        fy_nmm2=500,
        d_dash_mm=50,
        asv_mm2=100,
    )

    assert canonical.calculation.flexure.Ast_required == pytest.approx(
        compatibility.flexure.Ast_required
    )
    assert canonical.calculation.shear.spacing == pytest.approx(
        compatibility.shear.spacing
    )
    assert canonical.engineering_status.value == "PASS"
    assert canonical.to_dict()["envelope"]["overall_status"] == "PASS"


def test_explicit_detailing_and_combined_result_have_identical_bbs_accounting():
    request = _request(with_detailing=True)
    combined = beam.design_and_detail(
        request, detailing_standard=beam.DetailingStandard.IS456
    )

    from_combined = beam.bbs(combined)
    from_detailing = beam.bbs(combined.detailing)

    assert len(from_combined.items) == 9
    assert from_combined.items == from_detailing.items
    assert from_combined.summary == from_detailing.summary
    assert from_combined.total_weight_kg > 0
    # The request already contains the standard: the extra keyword is optional.
    assert beam.bbs(beam.design_and_detail(request)) == from_combined
    assert beam.bbs(beam.detail(beam.design(request))) == from_detailing


def test_bbs_qualifies_repeated_labels_with_their_story() -> None:
    request = _request(with_detailing=True)
    detailings = [
        beam.design_and_detail(
            request.model_copy(
                update={
                    "identity": request.identity.model_copy(update={"story": story})
                }
            ),
            detailing_standard=beam.DetailingStandard.IS456,
        ).detailing
        for story in ("S1", "S2")
    ]
    assert all(item.is_ok for item in detailings)

    schedule = beam.bbs(detailings)
    expected = generate_bbs_document([item.detailing for item in detailings])

    assert schedule.member_ids == ("S1_B1", "S2_B1")
    assert schedule.items == tuple(expected.items)
    assert schedule.summary == expected.summary
    assert len({item.bar_mark for item in schedule.items}) == len(schedule.items) == 18
    assert all(item.detailing.beam_id == "B1" for item in detailings)

    with pytest.raises(InputContractError, match="bar-mark identity"):
        beam.bbs([detailings[0], detailings[0]])


def test_combined_result_rejects_detailing_for_a_different_action():
    request = _request(with_detailing=True)
    changed = request.model_dump(mode="python")
    changed["actions"]["mu_knm"] += 1
    original = beam.design_and_detail(request)
    replacement = beam.design_and_detail(beam.load(changed))
    assert original.is_ok and replacement.is_ok
    assert original.identity == replacement.identity
    with pytest.raises(InputContractError) as error:
        replace(original, detailing=replacement.detailing)
    assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"


@pytest.mark.parametrize(
    "axes",
    [
        {"freshness_status": FreshnessStatus.STALE},
        {"engineering_status": EngineeringStatus.HOLD},
    ],
)
def test_unaccepted_detailing_stays_out_of_artifacts(tmp_path, axes):
    result = beam.design_and_detail(_request(with_detailing=True))
    design = replace(result.design, envelope=replace(result.design.envelope, **axes))
    with pytest.raises(InputContractError) as error:
        beam.detail(design)
    assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"

    child = replace(
        result.detailing, envelope=replace(result.detailing.envelope, **axes)
    )
    combined = replace(result, envelope=replace(result.envelope, **axes))
    with pytest.raises(InputContractError) as error:
        replace(result, detailing=child)
    assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"
    for source in (child, combined):
        with pytest.raises(InputContractError) as error:
            beam.bbs(source)
        assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"
        with pytest.raises(InputContractError) as error:
            compute_bbs(source)
        assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"
        with pytest.raises(InputContractError) as error:
            compute_dxf(source, tmp_path / "beam.dxf")
        assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"
    assert not (tmp_path / "beam.dxf").exists()
    assert (
        json.loads(compute_report(combined, format="json"))["envelope"][
            "overall_status"
        ]
        == combined.envelope.overall_status.value
    )


def test_shear_percentage_and_area_must_describe_the_same_reinforcement():
    payload = _request().model_dump(mode="python")
    payload["calculation_basis"].update(pt_percent=3.0, ast_mm2_for_shear=600)
    with pytest.raises(InputContractError) as error:
        beam.load(payload)
    assert error.value.issues[0].path == "calculation_basis"
    assert error.value.issues[0].code == "CROSS_FIELD_CONTRACT_INVALID"

    payload["calculation_basis"]["pt_percent"] = 0.4  # 100 * 600 / (300 * 500)
    both = beam.design(beam.load(payload))
    payload["calculation_basis"]["pt_percent"] = None
    area_only = beam.design(beam.load(payload))
    assert both.calculation.shear == area_only.calculation.shear


def test_bbs_rejects_unaccepted_result_type_before_generating_items():
    design_result = beam.design(_request())

    with pytest.raises(InputContractError) as exc_info:
        beam.bbs(design_result)  # type: ignore[arg-type]

    assert exc_info.value.issues[0].code == "CONSUMER_TYPE_INVALID"


def test_engineering_fail_remains_a_result_and_cannot_generate_bbs():
    detailing = _detailing()
    request = beam.input(
        member_id="B-FAIL",
        story="GF",
        case_id="ULS-FAIL",
        span_mm=5000,
        b_mm=300,
        D_mm=550,
        d_mm=500,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=2000,
        vu_kn=80,
        d_dash_mm=50,
        asv_mm2=detailing.asv_mm2,
        detailing=detailing,
    )
    result = beam.design_and_detail(
        request, detailing_standard=beam.DetailingStandard.IS456
    )

    assert result.engineering_status.value == "FAIL"
    with pytest.raises(InputContractError) as exc_info:
        beam.bbs(result)
    assert exc_info.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"


def test_passing_strength_retains_the_generated_detailing_failure():
    payload = _request(with_detailing=True).model_dump(mode="python")
    payload["section"]["b_mm"] = 125
    payload["actions"].update(mu_knm=10, vu_kn=30)
    payload["detailing"].update(
        compression_bar_diameter_mm=20,
        stirrup_spacing_support_mm=100,
        stirrup_spacing_mid_mm=100,
    )
    payload["calculation_basis"]["d_dash_mm"] = 58
    result = beam.design_and_detail(beam.load(payload))
    assert result.design.is_ok
    assert result.engineering_status is EngineeringStatus.FAIL
    assert not result.detailing.detailing.is_valid
    report = json.loads(compute_report(result, format="json"))
    issue = report["envelope"]["issues"][0]
    assert issue["code"] == "BEAM_DETAILING_CHECK_FAILED"
    assert issue["path"] == "detailing"
    assert "spacing violations" in issue["message"]
    with pytest.raises(InputContractError) as error:
        beam.bbs(result)
    assert error.value.issues[0].code == "CONSUMER_RESULT_NOT_ACCEPTED"


def test_unsupported_serviceability_is_a_distinct_hold_issue():
    payload = _request().model_dump(mode="python")
    payload["serviceability"] = {
        "deflection_params": {"span_mm": 5000},
        "crack_width_params": None,
    }

    with pytest.raises(InputContractError) as exc_info:
        beam.load(payload)

    assert exc_info.value.issues[0].path == "serviceability"
    assert exc_info.value.issues[0].code == "SERVICEABILITY_SCOPE_HOLD"


def test_internal_calculation_errors_are_not_converted_to_intake_or_pass(
    monkeypatch,
):
    import structural_lib.services.beam_api as beam_api

    def fail_calculation(**_):
        raise CalculationError("controlled internal failure")

    monkeypatch.setattr(beam_api, "_design_beam_is456_calculation", fail_calculation)
    with pytest.raises(CalculationError, match="controlled internal failure"):
        beam.design(_request())


def test_overloaded_beam_keeps_finite_fail_across_python_transport_and_cli(
    tmp_path,
    capsys,
):
    """Execute the published failing recipe through its actual public consumers."""
    from structural_lib.services.serialization import to_transport_value

    payload = _request().model_dump(mode="json")
    payload["section"].update(D_mm=500, d_mm=457)
    payload["calculation_basis"].update(d_dash_mm=43)
    payload["actions"].update(mu_knm=2000, vu_kn=75)
    result = beam.design(beam.load(payload))
    encoded = result.to_dict()

    assert result.engineering_status.value == "FAIL"
    assert encoded["envelope"]["intake_status"] == "VALID"
    assert encoded["envelope"]["calculation_status"] == "COMPLETED"
    assert encoded["envelope"]["qualified_review_required"] is True
    assert encoded["envelope"]["overall_status"] == "FAIL"
    assert encoded["calculation"]["governing_utilization"] is None
    assert encoded["calculation"]["utilizations"]["shear"] is None
    assert (
        encoded["calculation"]["unavailable_utilizations"]["utilizations.shear"]["code"]
        == "UTILIZATION_NOT_EVALUATED"
    )
    assert to_transport_value(result)["calculation"] == encoded["calculation"]
    assert json.loads(json.dumps(encoded, allow_nan=False)) == encoded

    request_path = tmp_path / "overloaded.json"
    request_path.write_text(json.dumps(payload), encoding="utf-8")
    assert cli_main(["beam-v1", str(request_path)]) == 0
    assert json.loads(capsys.readouterr().out) == encoded


_SHEAR_BOUNDARY_INPUTS = {
    "units": "IS456",
    "case_id": "R02-A2-PT",
    "b_mm": 300,
    "D_mm": 500,
    "d_mm": 450,
    "d_dash_mm": 50,
    "mu_knm": 120,
    "vu_kn": 100,
    "fck_nmm2": 25,
    "fy_nmm2": 500,
    "asv_mm2": 100,
}


@pytest.mark.parametrize(
    ("overrides", "source"),
    [
        ({"ast_mm2_for_shear": 4200}, "ast_mm2_for_shear"),
        ({"mu_knm": 700}, "flexure-required steel"),
    ],
)
def test_derived_shear_percentage_failure_preserves_value_and_source(overrides, source):
    result = design_beam_is456(**(_SHEAR_BOUNDARY_INPUTS | overrides))
    area = overrides.get("ast_mm2_for_shear", result.flexure.Ast_required)
    derived_pt = 100 * area / (300 * 450)
    assert derived_pt > 3
    assert result.flexure.is_safe is True
    assert result.is_ok is False
    assert result.shear.is_safe is False
    assert result.shear.tau_c == 0
    assert [(issue.code, issue.field) for issue in result.shear.errors] == [
        ("E_SHEAR_006", "pt")
    ]
    message = result.shear.errors[0].message
    assert f"{derived_pt}%" in message
    assert source in message
    assert "0.15" in message and "3.0%" in message

    encoded = result.to_dict()
    assert encoded["result_envelope"]["overall_status"] == "FAIL"
    assert encoded["utilizations"]["shear"] is None
    assert encoded["shear"]["errors"][0]["message"] == message
    assert (
        message in encoded["unavailable_utilizations"]["utilizations.shear"]["reason"]
    )
    payload = _request().model_dump(mode="json")
    payload["section"].update(b_mm=300, D_mm=500, d_mm=450)
    payload["actions"].update(mu_knm=overrides.get("mu_knm", 120), vu_kn=100)
    payload["calculation_basis"].update(
        d_dash_mm=50, asv_mm2=100, ast_mm2_for_shear=overrides.get("ast_mm2_for_shear")
    )
    canonical = beam.design(beam.load(payload)).to_dict()
    assert canonical["envelope"]["overall_status"] == "FAIL"
    assert message in canonical["envelope"]["issues"][0]["message"]
    assert json.loads(json.dumps(canonical, allow_nan=False)) == canonical


@pytest.mark.parametrize(
    ("overrides", "tau_c", "code"),
    [
        ({"ast_mm2_for_shear": 4050}, 0.92, "E_SHEAR_003"),
        ({"pt_percent": 3.0}, 0.92, "E_SHEAR_003"),
        ({"pt_percent": 3.1}, None, None),
        ({"pt_percent": 0.5}, 0.49, None),
        ({"ast_mm2_for_shear": 4050, "vu_kn": 450}, 0.0, "E_SHEAR_001"),
    ],
)
def test_ordinary_shear_percentage_controls(overrides, tau_c, code):
    if tau_c is None:
        with pytest.raises(ValueError, match="pt_percent must be within"):
            design_beam_is456(**(_SHEAR_BOUNDARY_INPUTS | overrides))
        return

    result = design_beam_is456(**(_SHEAR_BOUNDARY_INPUTS | overrides))
    assert result.shear.tau_c == pytest.approx(tau_c)
    assert result.is_ok is (code != "E_SHEAR_001")
    assert result.shear.is_safe is result.is_ok
    assert result.shear.spacing == (300 if result.is_ok else 0)
    assert [error.code for error in result.shear.errors] == ([code] if code else [])


def test_detailing_requires_explicit_options_and_matching_standard():
    design_result = beam.design(_request())
    with pytest.raises(InputContractError) as exc_info:
        beam.detail(design_result, detailing_standard=beam.DetailingStandard.IS456)
    assert exc_info.value.issues[0].path == "request.detailing"

    request = _request(with_detailing=True)
    with pytest.raises(InputContractError) as conflict:
        beam.design_and_detail(
            request, detailing_standard=beam.DetailingStandard.IS13920
        )
    assert conflict.value.issues[0].code == "DETAILING_STANDARD_CONFLICT"


def test_cross_field_design_and_detailing_choices_must_reconcile():
    payload = _request(with_detailing=True).model_dump(mode="python")
    payload["calculation_basis"]["asv_mm2"] = 100

    with pytest.raises(InputContractError) as stirrup_conflict:
        beam.load(payload)
    assert stirrup_conflict.value.issues[0].path == "detailing"
    assert stirrup_conflict.value.issues[0].code == "CROSS_FIELD_CONTRACT_INVALID"

    payload = _request(with_detailing=True).model_dump(mode="python")
    payload["section"]["d_mm"] = None
    payload["section"]["effective_depth_basis"] = {
        "clear_cover_mm": 35,
        "stirrup_diameter_mm": 8,
        "tension_bar_diameter_mm": 20,
    }
    with pytest.raises(InputContractError) as depth_conflict:
        beam.load(payload)
    assert depth_conflict.value.issues[0].path == "detailing"
    assert depth_conflict.value.issues[0].code == "CROSS_FIELD_CONTRACT_INVALID"


def test_canonical_cli_preserves_result_and_problem_contracts(tmp_path, capsys):
    request_path = tmp_path / "beam.json"
    request_path.write_text(
        json.dumps(_request(with_detailing=True).model_dump(mode="json")),
        encoding="utf-8",
    )

    assert cli_main(["beam-v1", str(request_path), "--mode", "bbs"]) == 0
    accepted = json.loads(capsys.readouterr().out)
    assert accepted["schema_version"] == "beam-bbs-result/v1"
    assert accepted["summary"]["total_items"] == 9

    invalid = _request().model_dump(mode="json")
    invalid["actions"]["mu_knm"] = "150"
    request_path.write_text(json.dumps(invalid), encoding="utf-8")
    assert cli_main(["beam-v1", str(request_path)]) == 2
    problem = json.loads(capsys.readouterr().err)
    assert problem["schema_version"] == "structural-problem/v1"
    assert problem["details"]["issues"][0]["path"] == "actions.mu_knm"


@pytest.mark.parametrize(
    ("actions", "code"),
    [
        ('"vu_kn": 500, "vu_kn": 75', "DUPLICATE_JSON_KEY"),
        ('"vu_kn": NaN', "INPUT_NOT_FINITE"),
    ],
)
def test_json_loaders_and_cli_reject_ambiguous_actions(tmp_path, capsys, actions, code):
    raw = '{"actions": {' + actions + "}}"
    with pytest.raises(InputContractError) as error:
        beam.load_json(raw)
    assert error.value.issues[0].code == code
    assert error.value.issues[0].path == "actions.vu_kn"

    request_path = tmp_path / "beam.json"
    request_path.write_text(raw, encoding="utf-8")
    assert cli_main(["beam-v1", str(request_path)]) == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert json.loads(captured.err)["details"] == error.value.to_problem()["details"]


@pytest.mark.parametrize("raw", [b"{", b"\xff"])
def test_json_syntax_and_encoding_use_library_errors(tmp_path, capsys, raw):
    with pytest.raises(InputContractError) as error:
        beam.load_json(raw)
    assert error.value.issues[0].code == "INPUT_JSON_INVALID"
    request_path = tmp_path / "beam.json"
    request_path.write_bytes(raw)
    assert cli_main(["beam-v1", str(request_path)]) == 2
    assert json.loads(capsys.readouterr().err)["code"] == "INPUT_JSON_INVALID"


def test_report_and_export_adapters_accept_named_canonical_results(tmp_path):
    request = _request(with_detailing=True)
    combined = beam.design_and_detail(
        request, detailing_standard=beam.DetailingStandard.IS456
    )
    canonical_bbs = beam.bbs(combined)

    compatibility_document = compute_bbs(combined)
    assert compatibility_document.items == list(canonical_bbs.items)
    assert (
        compatibility_document.summary.total_weight_kg
        == canonical_bbs.summary.total_weight_kg
    )
    assert compatibility_document.summary.total_bars == canonical_bbs.summary.total_bars

    report_payload = json.loads(compute_report(combined, format="json"))
    assert report_payload["schema_version"] == "beam-design-and-detail-result/v1"
    assert report_payload["envelope"]["overall_status"] == "PASS"

    export_path = tmp_path / "canonical-bbs.json"
    assert export_bbs(canonical_bbs, export_path, fmt="json") == export_path
    exported = json.loads(export_path.read_text(encoding="utf-8"))
    assert exported["schema_version"] == "beam-bbs-result/v1"
    assert exported["summary"]["total_items"] == 9

    with pytest.raises(InputContractError):
        compute_report(combined, format="html")
    with pytest.raises(InputContractError):
        export_bbs(canonical_bbs, tmp_path / "bad.bin", fmt="binary")
    with pytest.raises(InputContractError):
        export_bbs(canonical_bbs, tmp_path / "bad.json", fmt="binary")


def test_compatibility_bbs_rejects_empty_and_mixed_consumer_inputs():
    with pytest.raises(InputContractError) as empty:
        compute_bbs([])
    assert empty.value.issues[0].code == "COLLECTION_EMPTY"

    with pytest.raises(InputContractError) as mixed:
        compute_bbs([object()])
    assert mixed.value.issues[0].code == "CONSUMER_TYPE_INVALID"


def test_changed_calculation_cannot_authorize_typed_detailing():
    design = beam.design(_request(with_detailing=True))
    design.calculation.shear = replace(
        design.calculation.shear, spacing=design.calculation.shear.spacing + 25
    )
    with pytest.raises(InputContractError, match="current request"):
        beam.detail(design)
