"""Canonical Python/FastAPI v2 parity tests for LIB-PRO-013 B0."""

from __future__ import annotations

import json
import math

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.design.is456 import beam


def _payload() -> dict:
    return {
        "identity": {"member_id": "B1", "story": "GF", "case_id": "ULS-1"},
        "section": {"span_mm": 5000, "b_mm": 300, "D_mm": 550, "d_mm": 500},
        "materials": {"fck_nmm2": 25, "fy_nmm2": 500},
        "actions": {"mu_knm": 150, "vu_kn": 80, "tu_knm": 0},
        "calculation_basis": {"d_dash_mm": 50, "asv_mm2": 32 * math.pi},
    }


def test_v2_matches_canonical_python_result(client):
    payload = _payload()
    payload["detailing"] = {
        "standard": "IS456",
        "clear_cover_mm": 40,
        "tension_bar_diameter_mm": 20,
        "compression_bar_diameter_mm": 16,
        "nominal_top_steel_ratio": 0.25,
        "stirrup_diameter_mm": 8,
        "stirrup_legs": 2,
        "stirrup_spacing_support_mm": 150,
        "stirrup_spacing_mid_mm": 200,
    }
    python_result = beam.design(beam.load(payload)).to_dict()

    response = client.post("/api/v2/design/beam", json=payload)

    assert response.status_code == 200
    assert response.json() == python_result
    assert response.json()["envelope"]["overall_status"] == "PASS"


def test_v2_overloaded_beam_is_inspectable_fail_not_server_error(client):
    payload = _payload()
    payload["section"].update(D_mm=500, d_mm=457)
    payload["calculation_basis"].update(d_dash_mm=43)
    payload["actions"].update(mu_knm=2000, vu_kn=75)
    expected = beam.design(beam.load(payload)).to_dict()

    response = client.post("/api/v2/design/beam", json=payload)

    assert response.status_code == 200
    result = response.json()
    assert result == expected
    assert result["envelope"]["overall_status"] == "FAIL"
    assert result["calculation"]["governing_utilization"] is None
    assert result["calculation"]["utilizations"]["shear"] is None
    assert result["calculation"]["failed_checks"]
    assert json.loads(json.dumps(result, allow_nan=False)) == result


def test_v2_rejects_duplicate_actions_before_design(client):
    raw = json.dumps(_payload()).replace('"vu_kn": 80', '"vu_kn": 500, "vu_kn": 80')
    response = client.post(
        "/api/v2/design/beam", content=raw, headers={"Content-Type": "application/json"}
    )
    assert response.status_code == 422
    issue = response.json()["error"]["details"]["issues"][0]
    assert issue["code"] == "DUPLICATE_JSON_KEY"
    assert issue["path"] == "actions.vu_kn"


def test_v2_rejects_invalid_input_with_canonical_code_and_path(client):
    payload = _payload()
    payload["actions"]["mu_knm"] = "150"

    response = client.post("/api/v2/design/beam", json=payload)

    assert response.status_code == 422
    problem = response.json()["error"]
    assert problem["schema_version"] == "structural-problem/v1"
    assert problem["code"] == "INPUT_CONTRACT_INVALID"
    assert problem["details"]["issues"][0]["path"] == "actions.mu_knm"
    assert problem["details"]["issues"][0]["code"] == "INPUT_TYPE_INVALID"


@pytest.mark.parametrize(
    ("materials", "path", "code"),
    [
        ({"fck_nmm2": 14}, "materials.fck_nmm2", "INPUT_OUT_OF_RANGE"),
        (
            {"fck_nmm2": 14, "fy_transverse_nmm2": 415},
            "materials.fck_nmm2",
            "INPUT_OUT_OF_RANGE",
        ),
        (
            {"fy_transverse_nmm2": None},
            "materials.fy_transverse_nmm2",
            "INPUT_TYPE_INVALID",
        ),
        (
            {"fy_transverse_nmm2": 415, "unrecognized": 1},
            "materials.unrecognized",
            "EXTRA_FIELD_FORBIDDEN",
        ),
    ],
)
def test_v2_reports_errors_for_the_supplied_material_variant(
    client, materials, path, code
):
    payload = _payload()
    payload["materials"].update(materials)

    with pytest.raises(InputContractError) as caught:
        beam.load(payload)

    response = client.post("/api/v2/design/beam", json=payload)
    assert response.status_code == 422
    issues = response.json()["error"]["details"]["issues"]
    assert issues == [issue.to_dict() for issue in caught.value.issues]
    assert [(issue["path"], issue["code"]) for issue in issues] == [(path, code)]


@pytest.mark.parametrize("percentage", [0.14, 3.01])
def test_v2_rejects_explicit_shear_percentage_outside_table_19(client, percentage):
    payload = _payload()
    payload["calculation_basis"]["pt_percent"] = percentage

    response = client.post("/api/v2/design/beam", json=payload)

    assert response.status_code == 422
    issues = response.json()["error"]["details"]["issues"]
    assert [(issue["path"], issue["code"]) for issue in issues] == [
        ("calculation_basis.pt_percent", "INPUT_OUT_OF_RANGE"),
    ]


def test_v2_openapi_exposes_nested_canonical_request(client):
    schema = client.get("/openapi.json").json()
    operation = schema["paths"]["/api/v2/design/beam"]["post"]

    assert operation["requestBody"]["content"]["application/json"]["schema"] == {
        "$ref": "#/components/schemas/BeamDesignInputV1"
    }
    request_schema = schema["components"]["schemas"]["BeamDesignInputV1"]
    assert set(request_schema["required"]) == {
        "identity",
        "section",
        "materials",
        "actions",
        "calculation_basis",
    }


def test_v2_preserves_centroid_and_transverse_grade_through_calculation(client):
    payload = _payload()
    payload["section"].pop("d_mm")
    payload["section"]["effective_depth_basis"] = {"centroid_cover_mm": 40}
    payload["materials"]["fy_transverse_nmm2"] = 415
    expected = beam.design(beam.load(payload)).to_dict()
    response = client.post("/api/v2/design/beam", json=payload)
    assert response.status_code == 200
    assert response.json() == expected
    assert response.json()["calculation"]["effective_depth_resolution"]["d_mm"] == 510


def test_v2_typed_service_checks_match_python_and_propagate_failure(client):
    payload = _payload()
    payload["serviceability"] = {
        "schema_version": "beam-serviceability-checks/v1",
        "basis": {
            "member_id": "B1",
            "service_case_id": "SLS-1",
            "station_mm": 1500,
            "tension_face": "BOTTOM",
            "b_mm": 300,
            "h_mm": 550,
            "d_mm": 500,
            "reinforcement_reference": "synthetic:bars-r1",
            "service_load_reference": "synthetic:service-analysis",
            "source_reference": "synthetic:calculation",
            "source_sha256": "a" * 64,
        },
        "deflection": {
            "method": "IS456_SPAN_DEPTH",
            "effective_span_mm": 5000,
            "support_condition": "SIMPLY_SUPPORTED",
            "mf_tension_steel": 1.2,
            "mf_compression_steel": 1.1,
            "span_support_reference": "synthetic:span",
            "modification_factors_reference": "synthetic:figures-4-5",
        },
        "crack_width": {
            "method": "IS456_ANNEX_F_TENSION_SURFACE",
            "exposure_class": "VERY_SEVERE",
            "cracking_harmful": True,
            "limit_mm": 0.1,
            "limit_reference": "synthetic:aggressive-exposure",
            "acr_mm": 60,
            "cmin_mm": 40,
            "x_mm": 150,
            "epsilon_m": 0.001,
            "fs_service_nmm2": 200,
            "es_nmm2": 200000,
            "strain_geometry_reference": "synthetic:section-analysis",
        },
    }
    response = client.post("/api/v2/design/beam", json=payload)
    assert response.status_code == 200
    assert response.json() == beam.check(beam.load(payload)).to_dict()
    assert response.json()["envelope"]["overall_status"] == "FAIL"
    assert "crack_width" in response.json()["calculation"]["failed_checks"]
    del payload["serviceability"]["crack_width"]["epsilon_m"]
    assert client.post("/api/v2/design/beam", json=payload).status_code == 422
