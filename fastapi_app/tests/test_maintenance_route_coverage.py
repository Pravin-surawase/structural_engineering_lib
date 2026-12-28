"""Direct contract coverage for routes identified by the MAINT-004 parity audit."""

import pytest
from fastapi.testclient import TestClient

from fastapi_app.tests.conftest import unwrap


def test_column_classify_route(client: TestClient):
    response = client.post(
        "/api/v1/design/column/classify",
        json={"le_mm": 3000.0, "D_mm": 400.0},
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data == {"classification": "SHORT", "slenderness_ratio": 7.5}


def test_column_eccentricity_route(client: TestClient):
    response = client.post(
        "/api/v1/design/column/eccentricity",
        json={"l_unsupported_mm": 3000.0, "D_mm": 400.0},
    )

    assert response.status_code == 200
    assert unwrap(response)["e_min_mm"] == 20.0


def test_column_axial_route(client: TestClient):
    response = client.post(
        "/api/v1/design/column/axial",
        json={
            "fck": 25.0,
            "fy": 415.0,
            "Ag_mm2": 120000.0,
            "Asc_mm2": 2400.0,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["Pu_kN"] == pytest.approx(1843.32)
    assert data["steel_ratio"] == pytest.approx(0.02)
    assert data["is_safe"] is True


def test_long_column_route(client: TestClient):
    response = client.post(
        "/api/v1/design/column/long-column",
        json={
            "Pu_kN": 1000.0,
            "M1x_kNm": 20.0,
            "M2x_kNm": 50.0,
            "M1y_kNm": 10.0,
            "M2y_kNm": 30.0,
            "b_mm": 300.0,
            "D_mm": 450.0,
            "lex_mm": 6000.0,
            "ley_mm": 5000.0,
            "l_unsupported_mm": 6000.0,
            "fck": 25.0,
            "fy": 415.0,
            "Asc_mm2": 3000.0,
            "d_prime_mm": 50.0,
            "braced": True,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["is_slender_x"] is True
    assert data["is_slender_y"] is True
    assert data["governing_check"] == "biaxial"
    assert data["interaction_ratio"] < 1.0


@pytest.mark.parametrize(
    ("diameter", "pitch", "pitch_ok", "adequate", "factor", "capacity"),
    [
        (10, 50, True, True, 1.05, 2100),
        (10, 85, False, False, 1.0, 2000),
        (8, 50, True, False, 1.0, 2000),
    ],
)
def test_helical_check_route(
    client: TestClient, diameter, pitch, pitch_ok, adequate, factor, capacity
):
    response = client.post(
        "/api/v1/design/column/helical-check",
        json={
            "D_mm": 450.0,
            "D_core_mm": 350.0,
            "fck": 25.0,
            "fy": 415.0,
            "d_helix_mm": diameter,
            "pitch_mm": pitch,
            "Pu_axial_kN": 2000.0,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["pitch_ok"] is pitch_ok
    assert data["is_adequate"] is adequate
    assert data["enhancement_factor"] == pytest.approx(factor)
    assert data["Pu_enhanced_kN"] == pytest.approx(capacity)
    assert data["clause_ref"] == "Cl. 39.4"


@pytest.mark.parametrize(
    "variant,status", [("original", "FAIL"), ("missing", "HOLD"), ("split", "PASS")]
)
def test_column_ductile_detailing_route(client: TestClient, variant, status):
    layout = dict(
        core_width_mm=320,
        core_depth_mm=420,
        link_diameter_mm=8,
        largest_longitudinal_mm=20,
        cross_tie_x_mm=[160],
        cross_tie_y_mm=[210],
        engagement_reference="CL01 engaged and alternated",
    )
    original = variant == "original"
    response = client.post(
        "/api/v1/design/column/ductile-detailing",
        json={
            "b_mm": 400.0,
            "D_mm": 500.0,
            "clear_height_mm": 3000.0,
            "bar_dia_mm": 20.0,
            "fck": 25.0,
            "fy": 415.0,
            "Ag_mm2": 200000.0,
            "Ak_mm2": 134400.0,
            "h_mm": 420.0 if original else 214.0,
            "provided_confining_spacing_mm": 100.0 if original else 40.0,
            "provided_confining_length_mm": 500.0,
            "provided_ash_mm2": 223.0 if original else 50.26548245743669,
            **({"link_layout": layout} if variant == "split" else {}),
            "is_is13920_applicable": True,
            "applicability_basis": "Project seismic design basis",
            "is_rectangular_section": True,
        },
    )

    assert response.status_code == 200
    data = unwrap(response)
    assert data["is_geometry_valid"] is True
    assert data["is_compliant"] is (status == "PASS")
    assert data["confinement_status"] == data["layout_status"] == status
    assert data["longitudinal_reinforcement_status"].startswith("NOT_EVALUATED")
    assert data["governing_ash_expression"] == "0.18_CORE_RATIO"
    assert bool(data["errors"]) is (status != "PASS")


def test_column_ductile_detailing_route_requires_explicit_confinement(
    client: TestClient,
):
    response = client.post(
        "/api/v1/design/column/ductile-detailing",
        json={
            "b_mm": 400.0,
            "D_mm": 500.0,
            "clear_height_mm": 3000.0,
            "bar_dia_mm": 20.0,
            "fck": 25.0,
            "fy": 415.0,
        },
    )
    assert response.status_code == 422


def test_column_ductile_detailing_route_rejects_unproven_applicability(
    client: TestClient,
):
    response = client.post(
        "/api/v1/design/column/ductile-detailing",
        json={
            "b_mm": 400.0,
            "D_mm": 500.0,
            "clear_height_mm": 3000.0,
            "bar_dia_mm": 20.0,
            "fck": 25.0,
            "fy": 415.0,
            "Ag_mm2": 200000.0,
            "Ak_mm2": 134400.0,
            "h_mm": 420.0,
            "provided_confining_spacing_mm": 100.0,
            "provided_confining_length_mm": 500.0,
            "provided_ash_mm2": 223.0,
            "is_is13920_applicable": False,
            "applicability_basis": "Not established",
            "is_rectangular_section": True,
        },
    )
    assert response.status_code == 422


def _valid_rebar_payload() -> dict:
    return {
        "beam": {"width": 300.0, "depth": 500.0, "cover": 40.0, "span": 5000.0},
        "config": {
            "bar_count": 3,
            "bar_dia": 16.0,
            "stirrup_dia": 8.0,
            "layers": 1,
        },
    }


def test_rebar_validate_route(client: TestClient):
    response = client.post("/api/v1/rebar/validate", json=_valid_rebar_payload())

    assert response.status_code == 200
    data = unwrap(response)
    assert data["success"] is True
    assert data["validation"]["ok"] is True
    assert data["validation"]["details"]["spacing_mm"] == pytest.approx(94.0)


def test_rebar_apply_route(client: TestClient):
    response = client.post("/api/v1/rebar/apply", json=_valid_rebar_payload())

    assert response.status_code == 200
    data = unwrap(response)
    assert data["success"] is True
    assert data["ast_provided_mm2"] == pytest.approx(603.2)
    assert len(data["geometry"]["rebars"]) == 3
    assert data["geometry"]["stirrups"]


def test_f10_incomplete_curvature_and_slender_admission_survive_http(
    client: TestClient,
):
    common = dict(
        Pu_kN=800, b_mm=300, D_mm=450, fck=25, fy=415, Asc_mm2=2400, d_prime_mm=50
    )
    path = "/api/v1/design/column"
    weak = client.post(
        path + "/uniaxial",
        json=dict(common, Mu_kNm=120, le_mm=3600, l_unsupported_mm=3600),
    )
    assert weak.status_code == 200
    data = unwrap(weak)
    assert not data["ok"] and data["classification"] == "SLENDER"
    for sign in (-1, 1):
        params = dict(common, M2x_kNm=sign * 70)
        for url, values in [
            (path, dict(l_mm=7200, end_condition="HINGED_HINGED", Mux_kNm=70)),
            (
                path + "/long-column",
                dict(lex_mm=7200, ley_mm=7200, l_unsupported_mm=7200),
            ),
        ]:
            assert client.post(url, json=dict(params, **values)).status_code == 422


@pytest.mark.parametrize(("pitch", "ok"), [(40, True), (45, False)])
def test_cl02_public_axis_to_outside_core(client: TestClient, pitch, ok):
    response = client.post(
        "/api/v1/design/column/helical-check",
        json=dict(
            D_mm=450,
            D_core_mm=362,
            fck=30,
            fy=500,
            d_helix_mm=8,
            pitch_mm=pitch,
            Pu_axial_kN=2000,
        ),
    )
    assert response.status_code == 200
    data = unwrap(response)
    assert data["helical_ratio_required"] == pytest.approx(
        0.012470275550705375, abs=1e-12
    )
    assert data["is_adequate"] == ok
    assert data["Pu_enhanced_kN"] == (2100 if ok else 2000)
