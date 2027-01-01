"""Focused contracts for the rectangular-column check-and-review slice."""

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from fastapi_app.main import app
from fastapi_app.tests.conftest import unwrap

client = TestClient(app)
UNIFIED_ENDPOINT = "/api/v1/design/column"

BASE_REQUEST = {
    "Pu_kN": 800.0,
    "Mux_kNm": 120.0,
    "Muy_kNm": 40.0,
    "b_mm": 300.0,
    "D_mm": 450.0,
    "l_mm": 3000.0,
    "end_condition": "FIXED_FIXED",
    "fck": 25.0,
    "fy": 415.0,
    "Asc_mm2": 2400.0,
    "d_prime_mm": 50.0,
}

AXIS_REFERENCE = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "Python/tests/data/benchmark_vectors/column_strain_compatibility.json"
    ).read_text(encoding="utf-8")
)["consumers"]["long_column_axes"]


@pytest.mark.parametrize("axis", ["x", "y"])
def test_unified_slender_column_rejects_discarded_applied_moment(axis):
    response = client.post(
        UNIFIED_ENDPOINT,
        json={
            **BASE_REQUEST,
            "Pu_kN": 500,
            "Mux_kNm": 0,
            "Muy_kNm": 0,
            f"Mu{axis}_kNm": 400,
            "l_mm": 6000,
            "end_condition": "HINGED_HINGED",
            "M1x_kNm": 0,
            "M2x_kNm": 0,
            "M1y_kNm": 0,
            "M2y_kNm": 0,
        },
    )
    assert response.status_code == 422
    problem = response.json()["error"]
    assert problem["code"] == "INPUT_CONTRACT_INVALID"
    issue = problem["details"]["issues"][0]
    assert issue["code"] == "COLUMN_ACTION_CONFLICT"
    assert issue["path"] == f"Mu{axis}_kNm"
    assert issue["received"]["applied_kNm"] == 400


def test_unified_slender_column_consistent_demand_retains_fail():
    response = client.post(
        UNIFIED_ENDPOINT,
        json={
            **BASE_REQUEST,
            "Pu_kN": 500,
            "Mux_kNm": 400,
            "Muy_kNm": 0,
            "l_mm": 6000,
            "end_condition": "HINGED_HINGED",
            "M1x_kNm": 400,
            "M2x_kNm": 400,
            "M1y_kNm": 0,
            "M2y_kNm": 0,
        },
    )
    assert response.status_code == 200
    result = unwrap(response)
    assert result["Mux_design_kNm"] == 420 and not result["is_safe"]


def test_short_axial_capacity_route_remains_available():
    response = client.post(
        "/api/v1/design/column/axial",
        json={
            "fck": 25.0,
            "fy": 415.0,
            "Ag_mm2": 135000.0,
            "Asc_mm2": 2400.0,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["Pu_kN"] > 0.0
    assert data["is_safe"] is True


def test_short_uniaxial_route_reports_capacity_and_classification():
    response = client.post(
        "/api/v1/design/column/uniaxial",
        json={
            "Pu_kN": 1200.0,
            "Mu_kNm": 150.0,
            "b_mm": 300.0,
            "D_mm": 450.0,
            "le_mm": 3000.0,
            "fck": 25.0,
            "fy": 415.0,
            "Asc_mm2": 2700.0,
            "d_prime_mm": 50.0,
            "l_unsupported_mm": 3000.0,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["classification"] == "SHORT"
    assert data["Pu_cap_kN"] > 0.0
    assert data["Mu_cap_kNm"] > 0.0


def test_short_biaxial_unified_route_retains_review_fields():
    response = client.post(UNIFIED_ENDPOINT, json=BASE_REQUEST)

    assert response.status_code == 200
    data = unwrap(response)
    assert data["classification"] == "SHORT"
    assert data["classification_x"] == "SHORT"
    assert data["classification_y"] == "SHORT"
    assert data["governing_check"] == "biaxial"
    assert data["checks"]["biaxial"]["classification"] == "SHORT"
    assert data["checks"]["biaxial"]["clause_ref"] == "Cl. 39.6"
    assert data["clause_refs"] == [
        "Cl. 25.2",
        "Cl. 25.1.2",
        "Cl. 25.4",
        "Cl. 25.3.1",
        "Cl. 39.6",
    ]
    assert data["qualified_review_required"] is True
    assert data["review_status"] == "QUALIFIED_REVIEW_REQUIRED"
    assert data["result_envelope"]["engineering_status"] == (
        "PASS" if data["is_safe"] else "FAIL"
    )

    review_fields = {
        "Pu_kN",
        "Mux_applied_kNm",
        "Muy_applied_kNm",
        "Mux_design_kNm",
        "Muy_design_kNm",
        "Mux_min_kNm",
        "Muy_min_kNm",
        "emin_x_mm",
        "emin_y_mm",
        "le_x_mm",
        "le_y_mm",
        "slenderness_x",
        "slenderness_y",
        "classification_x",
        "classification_y",
        "governing_check",
        "checks",
        "is_safe",
        "warnings",
        "clause_refs",
    }
    assert review_fields.issubset(data)


def test_unified_project_route_rejects_missing_materials():
    request = dict(BASE_REQUEST)
    del request["fck"]
    del request["fy"]

    response = client.post(UNIFIED_ENDPOINT, json=request)

    assert response.status_code == 422
    missing_paths = {item["loc"][-1] for item in response.json()["error"]["details"]}
    assert missing_paths == {"fck", "fy"}


def test_slender_route_retains_additional_moments_and_axis_disposition():
    response = client.post(
        UNIFIED_ENDPOINT,
        json={
            **BASE_REQUEST,
            "l_mm": 6000.0,
            "end_condition": "HINGED_HINGED",
            "Mux_kNm": 80.0,
            "Muy_kNm": 60.0,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["classification"] == "SLENDER"
    assert data["classification_x"] == "SLENDER"
    assert data["classification_y"] == "SLENDER"
    assert data["governing_check"] == "long_column"
    assert data["Ma_x_kNm"] > 0.0
    assert data["Ma_y_kNm"] > 0.0
    assert data["checks"]["long_column"]["classification_x"] == "SLENDER"
    assert data["checks"]["long_column"]["clause_ref"] == "Cl. 39.7"


def test_inadequate_column_remains_an_explicit_failed_check():
    response = client.post(
        UNIFIED_ENDPOINT,
        json={**BASE_REQUEST, "Mux_kNm": 1000.0, "Muy_kNm": 800.0},
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["is_safe"] is False
    assert data["checks"]["biaxial"]["is_safe"] is False
    assert data["checks"]["biaxial"]["interaction_ratio"] > 1.0


@pytest.mark.parametrize(
    ("moment", "expected_design", "expected_ratio"),
    ((170.0, 206.17, 1.0501), (-170.0, 206.17, 1.0501), (165.0, 201.17, 1.0182)),
)
def test_long_column_http_preserves_independent_safety_reversals(
    moment, expected_design, expected_ratio
):
    # Independent Cl39.7 benchmark, frozen in column_strain_compatibility.json.
    response = client.post(
        "/api/v1/design/column/long-column",
        json={
            "Pu_kN": 1000,
            "M1x_kNm": moment,
            "M2x_kNm": moment,
            "M1y_kNm": 0,
            "M2y_kNm": 0,
            "b_mm": 300,
            "D_mm": 450,
            "lex_mm": 6300,
            "ley_mm": 3000,
            "fck": 25,
            "fy": 415,
            "Asc_mm2": 2700,
            "d_prime_mm": 50,
            "l_unsupported_mm": 6300,
            "braced": True,
        },
    )
    assert response.status_code == 200
    data = unwrap(response)
    assert data["classification_x"] == "SLENDER"
    assert data["classification_y"] == "SHORT"
    assert data["Pb_kN"] == 708.61
    assert data["k"] == 0.8201
    assert data["Mux_design_kNm"] == expected_design
    assert data["interaction_ratio"] == expected_ratio
    assert data["is_safe"] is False


@pytest.mark.parametrize("expected", AXIS_REFERENCE)
def test_http_long_and_additional_moment_use_independent_plane_factors(expected):
    section = expected["inputs"]
    common = {
        "Pu_kN": expected["Pu_kN"],
        "b_mm": section["width"],
        "D_mm": section["depth"],
        "fck": section["fck"],
        "fy": section["fy"],
        "Asc_mm2": section["steel_area"],
        "d_prime_mm": section["cover"],
        "lex_mm": expected["lex_mm"],
        "ley_mm": expected["ley_mm"],
    }
    request = {
        **common,
        **{
            name: expected[name]
            for name in (
                "M1x_kNm",
                "M2x_kNm",
                "M1y_kNm",
                "M2y_kNm",
                "braced",
                "l_unsupported_mm",
            )
        },
    }
    response = client.post("/api/v1/design/column/long-column", json=request)
    additional_response = client.post(
        "/api/v1/design/column/additional-moment", json=common
    )
    assert response.status_code == additional_response.status_code == 200
    data, additional = unwrap(response), unwrap(additional_response)
    for name in ("k_x", "k_y"):
        assert data[name] == pytest.approx(expected[name], abs=0.00005)
        assert additional[name] == pytest.approx(expected[name], abs=1e-12)
    for name in ("Pb_x_kN", "Pb_y_kN", "Max_reduced_kNm", "May_reduced_kNm"):
        assert data[name] == pytest.approx(expected[name], abs=0.005)
        assert additional[name] == pytest.approx(expected[name], abs=1e-8)
    for result in (data, additional):
        assert result["k"] == result["k_x"]
        assert result["Pb_kN"] == result["Pb_x_kN"]
        assert result["reduction_method"] == "IS456_39_7_1_1_PER_AXIS_V1"
    for name in ("Mux_design_kNm", "Muy_design_kNm"):
        assert data[name] == pytest.approx(expected[name], abs=0.005)
    assert data["interaction_ratio"] == pytest.approx(
        expected["interaction_ratio"], abs=0.00005
    )
    assert data["is_safe"] == expected["is_safe"]


# The long-column endpoint consumes signed end pairs and effective lengths.
LONG_SECTION = {
    key: BASE_REQUEST[key]
    for key in ("Pu_kN", "b_mm", "D_mm", "fck", "fy", "Asc_mm2", "d_prime_mm")
}


def test_long_column_http_rejects_reversed_end_moment_pair():
    response = client.post(
        "/api/v1/design/column/long-column",
        json={
            **LONG_SECTION,
            "M1x_kNm": 125,
            "M2x_kNm": 20,
            "M1y_kNm": 0,
            "M2y_kNm": 0,
            "lex_mm": 5200,
            "ley_mm": 5200,
            "l_unsupported_mm": 5200,
        },
    )
    assert response.status_code == 422
    assert "COLUMN_END_MOMENT_ORDER" in response.text
    assert "M2x_kNm" in response.text


def test_long_column_http_requires_boolean_bracing():
    response = client.post(
        "/api/v1/design/column/long-column",
        json={
            **LONG_SECTION,
            "M1x_kNm": -170,
            "M2x_kNm": 170,
            "lex_mm": 6000,
            "ley_mm": 2400,
            "l_unsupported_mm": 6000,
            "braced": "false",
        },
    )
    assert response.status_code == 422
    assert "braced" in response.text


def test_pure_bending_and_axial_overload_preserve_json_status():
    section = {
        "b_mm": 300,
        "D_mm": 400,
        "fck": 25,
        "fy": 415,
        "Asc_mm2": 1600,
        "d_prime_mm": 50,
    }
    for route, actions, field, reason, outcome_key, safe in (
        (
            "uniaxial",
            {"Pu_kN": 0, "Mu_kNm": 30, "le_mm": 2400},
            "eccentricity_mm",
            "PURE_BENDING_ECCENTRICITY_UNDEFINED",
            "ok",
            True,
        ),
        (
            "biaxial-check",
            # Above the 1628.88 kN nominal cap but below Puz.
            {"Pu_kN": 1700, "Mux_kNm": 0, "Muy_kNm": 0, "le_mm": 2400},
            "interaction_ratio",
            "UTILIZATION_NOT_EVALUATED",
            "is_safe",
            False,
        ),
        (
            "biaxial-check",
            {"Pu_kN": 2500, "Mux_kNm": 30, "Muy_kNm": 15, "le_mm": 2400},
            "interaction_ratio",
            "UTILIZATION_NOT_EVALUATED",
            "is_safe",
            False,
        ),
        (
            "long-column",
            {
                "Pu_kN": 2500,
                "M1x_kNm": 20,
                "M2x_kNm": 30,
                "M1y_kNm": 10,
                "M2y_kNm": 15,
                "lex_mm": 5200,
                "ley_mm": 5200,
                "l_unsupported_mm": 5200,
                "braced": True,
            },
            "interaction_ratio",
            "UTILIZATION_NOT_EVALUATED",
            "is_safe",
            False,
        ),
    ):
        response = client.post(
            f"{UNIFIED_ENDPOINT}/{route}", json={**section, **actions}
        )
        assert response.status_code == 200
        payload = unwrap(response)
        assert payload[outcome_key] is safe
        assert payload[field] is None
        assert payload["unavailable_values"][field]["code"] == reason


def test_physical_length_and_signed_station_outcomes_survive_transport():
    short = dict(
        BASE_REQUEST, Muy_kNm=0, M1x_kNm=120, M2x_kNm=-300, M1y_kNm=0, M2y_kNm=0
    )
    r = unwrap(client.post(UNIFIED_ENDPOINT, json=short))
    assert r["is_safe"] is False
    assert r["checks"]["basis"]["governing_station"] == "end_2"
    assert r["checks"]["basis"]["stations"][2]["mx_knm"] == -300
    excessive = dict(
        BASE_REQUEST,
        b_mm=250,
        D_mm=1000,
        l_mm=7100,
        Pu_kN=150,
        Mux_kNm=24,
        Muy_kNm=8,
        end_condition="FIXED_FREE",
        braced=False,
    )
    r = unwrap(client.post(UNIFIED_ENDPOINT, json=excessive))
    assert r["result_envelope"]["engineering_status"] == "FAIL"
    assert r["checks"]["unsupported_length"]["limit_mm"] == 6250
    assert r["Mux_design_kNm"] is None
    assert (
        client.post(
            UNIFIED_ENDPOINT, json=dict(short, l_unsupported_mm=1950)
        ).status_code
        == 422
    )


@pytest.mark.parametrize("fy, status", [(550.0, 200), (550.000001, 422), (600.0, 422)])
def test_axial_grade_boundary_matches_the_calculation(fy, status):
    response = client.post(
        f"{UNIFIED_ENDPOINT}/axial",
        json={"fck": 25.0, "fy": fy, "Ag_mm2": 135000.0, "Asc_mm2": 2400.0},
    )
    assert response.status_code == status


def test_curve_reports_the_balance_of_the_selected_steel_curve():
    response = client.post(
        f"{UNIFIED_ENDPOINT}/interaction-curve",
        json={
            "b_mm": 300,
            "D_mm": 500,
            "fck": 25,
            "fy": 250.25,
            "Asc_mm2": 3000,
            "d_prime_mm": 50,
        },
    )
    assert response.status_code == 200
    result = unwrap(response)
    assert result["Pu_bal_kN"] == 914.20
    assert result["Mu_bal_kNm"] == 227.02
