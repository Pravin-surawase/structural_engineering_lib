"""F14. A saved request must be replayable. A result must remain bound."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.core.inputs import BeamInput
from structural_lib.core.models import BeamBatchInput
from structural_lib.core.result_contract import adapt_legacy_result_status
from structural_lib.design.is456 import beam
from structural_lib.services.batch import design_project_beams_v1
from structural_lib.services.project_beam import (
    PROJECT_BEAM_SCHEMA_VERSION,
    validate_project_beam_design_input_v1,
)
from structural_lib.services.serialization import (
    load_batch_input,
    save_batch_input,
    to_transport_value,
)


def test_saved_failure_keeps_review_issue_and_scope():
    payload = {
        "intake_status": "VALID",
        "calculation_status": "COMPLETED",
        "engineering_status": "FAIL",
        "review_status": "REVIEWED_REJECTED",
        "issues": [
            {"path": "stations[1]", "code": "SHEAR", "message": "Over capacity"}
        ],
        "serviceability_escalation": "Missing finish date",
    }
    projected = adapt_legacy_result_status(payload).to_dict()
    for key, value in payload.items():
        assert projected[key] == value
    partial = adapt_legacy_result_status(dict(payload, intake_status=None))
    assert partial.engineering_status == "FAIL"
    assert partial.issues[0].path == "stations[1]"
    assert partial.intake_status == "PARTIAL"
    broken = dict(payload, issues=[None], engineering_status="PASS")
    assert adapt_legacy_result_status(broken).overall_status == "HOLD"


def test_saved_beam_keeps_torsion_origin_and_rejects_reassigned_governing_row():
    source = (
        Path(__file__).resolve().parents[3]
        / "docs/verification/library-029-beam01-flow01.json"
    )
    raw = json.loads(source.read_bytes())["cases"]["two_span"]["request"]
    assert "tu_knm" not in raw["actions"][0]
    result = beam.check_continuous(beam.load_continuous(raw))
    saved = to_transport_value(result)
    assert saved == json.loads(json.dumps(result.to_dict()))
    assert saved["rows"][0]["torsion_basis"] == "assumed_zero"
    assert "_artifact_basis" not in saved
    for field in ("input_hash", "calculation_identity", "library_content_identity"):
        incomplete = result.result_envelope.to_dict()
        incomplete["result_identity"][field] = None
        assert adapt_legacy_result_status(incomplete).overall_status == "STALE"
    result.governing_rows["shear"] = "OTHER"
    with pytest.raises(InputContractError):
        to_transport_value([result])


def test_geometry_batch_serialization_recomputes_derived_fields(tmp_path):
    batch = BeamBatchInput.model_validate(
        {
            "beams": [
                {
                    "id": "B1",
                    "label": "Beam",
                    "story": "L1",
                    "point1": {"x": 0, "y": 0, "z": 0},
                    "point2": {"x": 3, "y": 4, "z": 0},
                    "section": {"width_mm": 300, "depth_mm": 500},
                }
            ],
            "forces": [{"id": "B1", "load_case": "ULS", "mu_knm": 120, "vu_kn": 60}],
        }
    )
    data = to_transport_value(batch)
    assert BeamBatchInput.model_validate(data) == batch
    assert "length_m" not in data["beams"][0]
    assert "effective_depth_mm" not in data["beams"][0]["section"]
    path = tmp_path / "frame.json"
    save_batch_input(batch, path)
    assert json.loads(path.read_bytes())["batch"] == data
    assert load_batch_input(path).beams[0].length_m == 5


@pytest.mark.parametrize("derived", [True, False])
def test_batch_replay_separates_inputs_from_edited_results(derived):
    raw = {
        "member_id": "B1",
        "schema_version": PROJECT_BEAM_SCHEMA_VERSION,
        "b_mm": 300,
        "D_mm": 500,
        "mu_knm": 150,
        "vu_kn": 65,
        "fy_nmm2": 500,
        "fck_nmm2": 25,
    }
    if derived:
        raw["effective_depth_basis"] = {
            "clear_cover_mm": 32,
            "stirrup_diameter_mm": 8,
            "tension_bar_diameter_mm": 16,
        }
    else:
        raw["d_mm"] = 452
    req = validate_project_beam_design_input_v1(raw).value
    assert req is not None and req.resolved_d_mm == 452
    saved = to_transport_value(req)
    assert saved == raw
    assert validate_project_beam_design_input_v1(saved).value == req
    batch = design_project_beams_v1([req])
    doc = to_transport_value(batch)
    assert doc == batch.to_dict()
    assert doc["members"][0]["result_envelope"]["overall_status"] == "PASS"
    with pytest.raises(InputContractError):
        to_transport_value(replace(batch, members=()))
    row = batch.members[0]
    if derived:
        row.calculation["evidence"]["library_content_identity"] = "0" * 64
    else:
        row.calculation["flexure"]["ast_required"] = 0
    for result in (row, batch):
        with pytest.raises(InputContractError):
            to_transport_value(result)
    assert design_project_beams_v1([saved]).summary.passed == 1


def test_magnitude_only_input_does_not_drop_ambiguous_actions():
    base = {
        "beam_id": "B1",
        "story": "L1",
        "b": 300,
        "D": 500,
        "span": 5000,
        "fck": 25,
        "fy": 500,
    }
    raw = dict(base, mu_knm=80, vu_kn=65)
    for edit in (
        {"Mu": 600},
        {"pu_kn": 900},
        {"loads": {"mu": 0, "vu": 0}},
        {"Tu": 220},
    ):
        with pytest.raises(ValueError):
            BeamInput.from_dict(dict(raw, **edit))
    with pytest.raises(ValueError, match="Duplicate JSON field"):
        BeamInput.from_json(
            json.dumps(raw).replace('"mu_knm": 80', '"mu_knm": 600, "mu_knm": 80')
        )
    cases = [{"case_id": "A", "Mu": 80, "Vu": 65}, {"case_id": "B", "Mu": 0, "Vu": 120}]
    with pytest.raises(ValueError, match="Conflicting aliases"):
        BeamInput.from_dict(dict(base, cases=cases, load_cases=cases[:1]))
    for supplied in (dict(raw, Mu=80.0, Tu=0), dict(base, cases=cases)):
        value = BeamInput.from_dict(supplied)
        assert BeamInput.from_json(json.dumps(to_transport_value(value))) == value
