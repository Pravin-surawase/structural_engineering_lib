"""A saved design must retain its strength basis through schedules and exports."""

import json
import math
from copy import deepcopy

import pytest

from structural_lib import __main__ as cli
from structural_lib import api
from structural_lib.core.errors import InputContractError
from structural_lib.services.beam_pipeline import design_single_beam


def _design(**overrides):
    return api.design_beam_is456(
        **{
            "units": "IS456",
            "case_id": "ULS-2",
            "mu_knm": 100,
            "vu_kn": 200,
            "b_mm": 300,
            "D_mm": 500,
            "d_mm": 444,
            "fck_nmm2": 25,
            "fy_nmm2": 500,
            **overrides,
        }
    )


def _document(**overrides):
    result = _design(**overrides)
    return api.build_detailing_input(
        result, beam_id="B1", d_mm=result.design_inputs["d_mm"]
    )


def _codes(error):
    return {issue.code for issue in error.value.issues}


def test_round_trip_high_shear_design_uses_calculated_spacing_and_exports(tmp_path):
    document = json.loads(json.dumps(_document()))
    row = document["beams"][0]
    assert row["loads"]["case_id"] == "ULS-2"
    assert row["design_inputs"]["asv_mm2"] == 100
    assert row["result_envelope"]["engineering_status"] == "PASS"
    assert row["shear"]["spacing"] == 100

    details = api.compute_detailing(document)
    assert [s.spacing for s in details[0].stirrups] == [100, 100, 100]
    assert all(2 * math.pi * s.diameter**2 / 4 >= 100 for s in details[0].stirrups)
    schedule = api.compute_bbs(details)
    assert len(schedule.items) == 9
    low_shear = api.compute_bbs(api.compute_detailing(_document(vu_kn=80)))
    assert schedule.summary.total_weight_kg > low_shear.summary.total_weight_kg
    destination = api.export_bbs(schedule, tmp_path / "schedule.json", fmt="json")
    saved = json.loads(destination.read_text(encoding="utf-8"))
    assert len(saved["items"]) == 9
    assert saved["summary"]["total_weight_kg"] == schedule.summary.total_weight_kg


@pytest.mark.parametrize("digest", [None, "a" * 64])
def test_serialized_design_cannot_reuse_results_across_builds(digest):
    document = json.loads(json.dumps(_document()))
    identity = document["beams"][0]["result_envelope"]["result_identity"]
    assert len(identity.pop("library_content_identity")) == 64
    if digest:
        identity["library_content_identity"] = digest
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_DESIGN_BASIS_MISMATCH"}
    assert (
        error.value.issues[0].path
        == "result_envelope.result_identity.library_content_identity"
    )


def test_adapter_copies_source_inputs_and_envelope():
    result = _design()
    document = api.build_detailing_input(result, d_mm=444)
    document["beams"][0]["design_inputs"]["asv_mm2"] = 1
    document["beams"][0]["result_envelope"]["result_identity"]["input_hash"] = "changed"
    assert result.design_inputs["asv_mm2"] == 100
    assert result.result_envelope["result_identity"]["input_hash"] != "changed"


@pytest.mark.parametrize("vu_kn", [300, 500])
def test_failed_shear_remains_reportable_but_cannot_generate_detailing(vu_kn):
    document = _document(vu_kn=vu_kn)
    assert not document["beams"][0]["is_ok"]
    assert api.compute_report(document, format="json")
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"CONSUMER_RESULT_NOT_ACCEPTED"}


def test_failed_combined_design_cannot_generate_bbs():
    result = api.design_and_detail_beam_is456(
        units="IS456",
        beam_id="B1",
        story="GF",
        span_mm=4000,
        mu_knm=100,
        vu_kn=500,
        b_mm=300,
        D_mm=500,
        d_mm=444,
    )
    assert not result.is_ok and result.detailing.is_valid
    for source in (result, result.detailing):
        with pytest.raises(InputContractError) as error:
            api.compute_bbs(source)
        assert _codes(error) == {"CONSUMER_RESULT_NOT_ACCEPTED"}


def test_explicit_spacing_is_rejected_instead_of_silently_reduced():
    document = _document()
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document, config={"stirrup_spacing_mid_mm": 200})
    assert _codes(error) == {"DETAILING_SHEAR_SPACING_EXCEEDED"}
    assert document["beams"][0]["shear"]["spacing"] == 100


@pytest.mark.parametrize("basis", [{"pt_percent": 3.0}, {"ast_mm2_for_shear": 3996}])
def test_serialized_design_cannot_discard_its_longitudinal_shear_basis(basis):
    document = json.loads(json.dumps(_document(**basis)))
    assert document["beams"][0]["is_ok"]
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_SHEAR_LONGITUDINAL_AREA_MISMATCH"}


def test_serialized_depth_cannot_change_the_original_strength_basis():
    document = _document()
    document["beams"][0]["geometry"]["d_mm"] = 460
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_DESIGN_BASIS_MISMATCH"}


@pytest.mark.parametrize("also_change_design_inputs", [False, True])
def test_saved_result_cannot_supply_a_schedule_for_edited_actions(
    also_change_design_inputs,
):
    document = _document(vu_kn=80)
    row = document["beams"][0]
    row["loads"]["mu_knm"] = 250
    if also_change_design_inputs:
        row["design_inputs"]["mu_knm"] = 250
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_DESIGN_BASIS_MISMATCH"}
    assert error.value.issues[0].path == (
        "result_envelope.result_identity" if also_change_design_inputs else "loads"
    )


def test_adapter_rejects_changed_material_before_downstream_consumption():
    with pytest.raises(InputContractError) as error:
        api.build_detailing_input(_design(), d_mm=444, fck_nmm2=30)
    assert _codes(error) == {"DETAILING_DESIGN_BASIS_MISMATCH"}


def test_generated_depth_must_match_even_when_design_itself_passes():
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(_document(d_mm=460, vu_kn=80))
    assert _codes(error) == {"DETAILING_EFFECTIVE_DEPTH_MISMATCH"}


def test_selected_link_cannot_change_after_design():
    document = _document(stirrup_dia_mm=8, stirrup_legs=2)
    assert all(
        s.legs == 2 and s.diameter == 8
        for s in api.compute_detailing(document)[0].stirrups
    )
    for config in ({"stirrup_legs": 4}, {"stirrup_dia_mm": 10}):
        with pytest.raises(ValueError, match="Rerun strength design"):
            api.compute_detailing(document, config=config)


def test_smaller_links_cannot_replace_assumed_shear_area():
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(
            _document(d_mm=446),
            config={"stirrup_dia_mm": 6, "stirrup_spacing_mm": 75},
        )
    assert _codes(error) == {"DETAILING_SHEAR_AREA_MISMATCH"}


def test_legacy_design_without_original_inputs_requires_regeneration():
    document = _document()
    document["beams"][0].pop("design_inputs")
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_DESIGN_BASIS_MISSING"}


def test_pipeline_serialization_carries_basis_for_later_detailing():
    result = design_single_beam(
        units="IS456",
        beam_id="B1",
        story="GF",
        span_mm=4000,
        mu_knm=100,
        vu_kn=200,
        b_mm=300,
        D_mm=500,
        d_mm=444,
        cover_mm=40,
        fck_nmm2=25,
        fy_nmm2=500,
        include_detailing=False,
    )
    document = json.loads(json.dumps({"beams": [result.to_dict()]}))
    details = api.compute_detailing(document)
    assert [s.spacing for s in details[0].stirrups] == [100, 100, 100]


def test_unmodified_span_depth_screen_retains_complete_workflow():
    params = {"span_mm": 4000, "d_mm": 444, "support_condition": "SIMPLY_SUPPORTED"}
    document = _document(deflection_params=params)
    assert api.compute_bbs(api.compute_detailing(document)).items


def test_span_depth_screen_cannot_certify_a_changed_drafting_span():
    document = _document(
        deflection_params={
            "span_mm": 4000,
            "d_mm": 444,
            "support_condition": "SIMPLY_SUPPORTED",
        }
    )
    document["beams"][0]["geometry"]["span_mm"] = 6000
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_DESIGN_BASIS_MISMATCH"}


def test_supplied_steel_factor_is_not_promoted_to_generated_bar_acceptance():
    document = _document(
        deflection_params={
            "span_mm": 4000,
            "d_mm": 444,
            "support_condition": "SIMPLY_SUPPORTED",
            "mf_tension_steel": 1.5,
        }
    )
    with pytest.raises(InputContractError) as error:
        api.compute_detailing(document)
    assert _codes(error) == {"DETAILING_DESIGN_SCOPE_UNSUPPORTED"}


@pytest.mark.parametrize(
    "command,suffix", [("bbs", "csv"), ("detail", "json"), ("dxf", "dxf")]
)
def test_cli_mixed_project_does_not_write_partial_artifact(
    command, suffix, tmp_path, capsys
):
    if command == "dxf":
        pytest.importorskip("ezdxf")
    document = _document()
    document["beams"].extend(_document(vu_kn=500)["beams"])
    source = tmp_path / "design.json"
    source.write_text(json.dumps(document), encoding="utf-8")
    output = tmp_path / f"output.{suffix}"
    assert cli.main([command, str(source), "-o", str(output)]) != 0
    assert not output.exists()
    assert "CONSUMER_RESULT_NOT_ACCEPTED" in capsys.readouterr().err


@pytest.mark.parametrize(
    "changes",
    [
        {"freshness_status": "STALE", "overall_status": "STALE"},
        {"freshness_status": "STALE"},
        {"calculation_status": "NOT_EVALUATED", "overall_status": "NOT_EVALUATED"},
    ],
)
def test_cli_bbs_rejects_a_noncurrent_or_unevaluated_saved_design(
    changes, tmp_path, capsys
):
    document = _document()
    document["beams"][0]["result_envelope"].update(changes)
    source = tmp_path / "design.json"
    source.write_text(json.dumps(document), encoding="utf-8")
    output = tmp_path / "schedule.json"
    assert cli.main(["bbs", str(source), "-o", str(output)]) != 0
    assert not output.exists()
    assert "CONSUMER_RESULT_NOT_ACCEPTED" in capsys.readouterr().err


def test_dxf_uses_same_high_shear_schedule_as_bbs(tmp_path, monkeypatch):
    pytest.importorskip("ezdxf")
    document = _document()
    source = tmp_path / "design.json"
    source.write_text(json.dumps(document), encoding="utf-8")
    observed = []
    original = api.compute_dxf

    def capture(details, *args, **kwargs):
        observed.extend(deepcopy(details[0].stirrups))
        return original(details, *args, **kwargs)

    monkeypatch.setattr(cli.api, "compute_dxf", capture)
    output = tmp_path / "beam.dxf"
    assert cli.main(["dxf", str(source), "-o", str(output)]) == 0
    assert output.stat().st_size > 0
    assert [s.spacing for s in observed] == [100, 100, 100]


def test_serialized_four_leg_layout_cannot_be_downgraded_to_one_hoop():
    document = _document(vu_kn=80)
    zones = [{"legs": 4, "diameter": 8, "spacing": 150} for _ in range(3)]
    document["beams"][0]["detailing"] = {"is_valid": True, "stirrups": zones}
    details = api.compute_detailing(document)
    assert [link.legs for link in details[0].stirrups] == [4, 4, 4]
    with pytest.raises(InputContractError) as error:
        api.compute_bbs(details)
    assert _codes(error) == {"STIRRUP_PATH_REQUIRED"}
    with pytest.raises(ValueError, match="Stirrup legs"):
        api.compute_detailing(document, config={"stirrup_legs": 2})
    zones[1]["legs"] = 2
    with pytest.raises(ValueError, match="Stirrup legs"):
        api.compute_detailing(document)
