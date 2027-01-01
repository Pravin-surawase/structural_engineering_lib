"""
Tests for import router extended endpoints.

Covers:
- GET /api/v1/import/formats
- POST /api/v1/import/csv/text
"""

from codecs import BOM_UTF8
from hashlib import sha256

import pytest
from fastapi.testclient import TestClient

from fastapi_app.main import app
from fastapi_app.tests.conftest import unwrap
from structural_lib.services.batch import design_project_beams_v1


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# =============================================================================
# Supported Formats
# =============================================================================


class TestImportFormats:
    """Tests for GET /api/v1/import/formats."""

    def test_formats_endpoint(self, client):
        """Formats endpoint returns supported formats."""
        resp = client.get("/api/v1/import/formats")
        assert resp.status_code == 200
        data = unwrap(resp)
        assert "formats" in data
        assert len(data["formats"]) >= 3  # ETABS, SAFE, STAAD, Generic
        format_names = [f["name"] for f in data["formats"]]
        assert "ETABS" in format_names
        assert "Generic" in format_names

    def test_formats_have_indicators(self, client):
        """Each format has indicators for auto-detection."""
        resp = client.get("/api/v1/import/formats")
        data = unwrap(resp)
        for fmt in data["formats"]:
            assert "name" in fmt
            assert "indicators" in fmt
            assert "columns" in fmt

    def test_advertised_generic_example_passes_strict_import(self, client):
        data = unwrap(client.get("/api/v1/import/formats"))
        generic = next(fmt for fmt in data["formats"] if fmt["name"] == "Generic")

        response = client.post(
            "/api/v1/import/csv",
            params={"format_hint": "generic"},
            data={
                "fck_mpa": 25,
                "fy_mpa": 500,
                "cover_mm": 40,
                "stirrup_diameter_mm": 8,
                "tension_bar_diameter_mm": 16,
            },
            files={"file": ("beams.csv", generic["example"], "text/csv")},
        )

        assert response.status_code == 200, response.text
        (beam,) = unwrap(response)["beams"]
        assert (beam["span_mm"], beam["mu_knm"], beam["vu_kn"]) == (6000, 150, 80)


# =============================================================================
# CSV Text Import
# =============================================================================


class TestCSVTextImport:
    """Tests for POST /api/v1/import/csv/text."""

    def test_csv_text_generic(self, client):
        """Import generic CSV from text content."""
        csv_content = (
            "beam_id,b_mm,D_mm,span_mm,mu_knm,vu_kn,fck,fy,cover_mm\n"
            "B1,300,500,5000,150,80,25,500,40\n"
            "B2,250,450,4500,120,60,25,500,40\n"
        )
        resp = client.post(
            "/api/v1/import/csv/text",
            params={
                "csv_text": csv_content,
                "format_hint": "generic",
                "fck_mpa": 25,
                "fy_mpa": 500,
                "cover_mm": 40,
                "stirrup_diameter_mm": 8,
                "tension_bar_diameter_mm": 16,
            },
        )
        assert resp.status_code == 200
        data = unwrap(resp)
        assert data["beam_count"] >= 1

    def test_csv_text_empty(self, client):
        """Empty CSV text."""
        resp = client.post(
            "/api/v1/import/csv/text",
            params={
                "csv_text": "",
                "format_hint": "auto",
                "fck_mpa": 25,
                "fy_mpa": 500,
                "cover_mm": 40,
                "stirrup_diameter_mm": 8,
                "tension_bar_diameter_mm": 16,
            },
        )
        # Empty CSV should fail gracefully
        assert resp.status_code in (200, 422)


def test_csv_upload_ledger_hashes_the_original_bom_bytes(client):
    defaults = {
        "fck_mpa": 25,
        "fy_mpa": 500,
        "cover_mm": 40,
        "stirrup_diameter_mm": 8,
        "tension_bar_diameter_mm": 16,
    }
    geometry_header = b"beam_id,b_mm,D_mm,span_mm,fck,fy,cover_mm"
    geometry_row = b"B1,300,500,5000,25,500,40"
    combined = (
        BOM_UTF8
        + geometry_header
        + b",mu_knm,vu_kn\r\n"
        + geometry_row
        + b",150,80\r\n"
    )
    geometry = BOM_UTF8 + geometry_header + b"\r\n" + geometry_row + b"\r\n"
    forces = BOM_UTF8 + b"beam_id,mu_knm,vu_kn\r\nB1,150,80\r\n"

    single = client.post(
        "/api/v1/import/csv",
        params={"format_hint": "generic"},
        data=defaults,
        files={"file": ("beams.csv", combined, "text/csv")},
    )
    dual = client.post(
        "/api/v1/import/dual-csv",
        params={"format_hint": "generic"},
        data=defaults,
        files={
            "geometry_file": ("geometry.csv", geometry, "text/csv"),
            "forces_file": ("forces.csv", forces, "text/csv"),
        },
    )

    assert single.status_code == 200, single.text
    assert dual.status_code == 200, dual.text
    single_data = unwrap(single)
    dual_data = unwrap(dual)
    single_hash = sha256(combined).hexdigest()
    geometry_hash = sha256(geometry).hexdigest()
    forces_hash = sha256(forces).hexdigest()
    assert (
        single_data["normalization_ledger"]["geometry_artifact"]["sha256"]
        == single_hash
    )
    assert (
        dual_data["normalization_ledger"]["geometry_artifact"]["sha256"]
        == geometry_hash
    )
    assert dual_data["normalization_ledger"]["forces_artifact"]["sha256"] == forces_hash
    (single_beam,) = single_data["beams"]
    (dual_beam,) = dual_data["beams"]
    assert single_beam["source_metadata"]["artifact_sha256"] == single_hash
    assert dual_beam["source_metadata"]["geometry_artifact_sha256"] == geometry_hash
    assert dual_beam["source_metadata"]["forces_artifact_sha256"] == forces_hash
    for beam in (single_beam, dual_beam):
        assert (beam["span_mm"], beam["mu_knm"], beam["vu_kn"]) == (5000, 150, 80)


def test_non_utf8_csv_is_a_source_issue(client):
    response = client.post(
        "/api/v1/import/csv",
        params={"format_hint": "generic"},
        data={
            "fck_mpa": 25,
            "fy_mpa": 500,
            "cover_mm": 40,
            "stirrup_diameter_mm": 8,
            "tension_bar_diameter_mm": 16,
        },
        files={"file": ("beams.csv", b"beam_id\nB\x96\n", "text/csv")},
    )

    assert response.status_code == 422, response.text
    body = response.json()
    assert body["data"] is None
    (issue,) = body["error"]["details"]["issues"]
    assert issue["code"] == "import.adapter_parse_error"
    assert issue["path"] == "combined.source"
    assert "well-formed UTF-8 CSV" in issue["message"]


@pytest.mark.parametrize("transport", ["file", "text", "dual"])
def test_imported_depth_reaches_project_design(client, transport):
    geometry_header = "beam_id,b_mm,D_mm, d_mm ,span_mm,fck,fy,cover_mm"
    geometry_values = "B1,300,500,470,6000,25,500,40"
    combined = f"{geometry_header},mu_knm,vu_kn\n{geometry_values},100,70\n"
    defaults = {
        "fck_mpa": 25,
        "fy_mpa": 500,
        "cover_mm": 40,
        "stirrup_diameter_mm": 8,
        "tension_bar_diameter_mm": 16,
    }
    if transport == "text":
        response = client.post(
            "/api/v1/import/csv/text",
            params={
                **defaults,
                "csv_text": combined,
                "format_hint": "generic",
            },
        )
    elif transport == "file":
        response = client.post(
            "/api/v1/import/csv",
            data={
                **defaults,
                "format_hint": "generic",
            },
            files={"file": ("beams.csv", combined, "text/csv")},
        )
    else:
        response = client.post(
            "/api/v1/import/dual-csv",
            params={"format_hint": "generic"},
            data=defaults,
            files={
                "geometry_file": (
                    "geometry.csv",
                    f"{geometry_header}\n{geometry_values}\n",
                    "text/csv",
                ),
                "forces_file": (
                    "forces.csv",
                    "beam_id,mu_knm,vu_kn\nB1,100,70\n",
                    "text/csv",
                ),
            },
        )
    assert response.status_code == 200, response.text
    beam = unwrap(response)["beams"][0]
    assert beam["depth_mm"] == 500
    assert beam["d_mm"] == 470
    assert beam["source_metadata"]["d_mm"] == 470
    assert "effective_depth_basis" not in beam["source_metadata"]
    request = {
        "schema_version": "project-beam-design/v1",
        "member_id": beam["source_id"],
        "b_mm": beam["width_mm"],
        "D_mm": beam["depth_mm"],
        "d_mm": beam["d_mm"],
        "fck_nmm2": beam["fck_mpa"],
        "fy_nmm2": beam["fy_mpa"],
        "mu_knm": beam["mu_knm"],
        "vu_kn": beam["vu_kn"],
    }
    response = client.post("/api/v1/import/project-beams", json=[request])
    assert response.status_code == 200, response.text
    actual = unwrap(response)["members"][0]
    expected = design_project_beams_v1([request]).to_dict()["members"][0]
    assert actual["input"]["d_mm"] == 470
    assert actual["calculation"]["flexure"] == expected["calculation"]["flexure"]


def test_invalid_source_depth_returns_no_importable_beams(client):
    response = client.post(
        "/api/v1/import/csv/text",
        params={
            "csv_text": (
                "beam_id,b_mm,D_mm,d_mm,fck,fy,cover_mm,span_mm,mu_knm,vu_kn\n"
                "B1,300,500,470,25,500,40,5000,100,70\n"
                "B2,300,500,500,25,500,40,5000,100,70\n"
            ),
            "format_hint": "generic",
            "fck_mpa": 25,
            "fy_mpa": 500,
            "cover_mm": 40,
            "stirrup_diameter_mm": 8,
            "tension_bar_diameter_mm": 16,
        },
    )
    assert response.status_code == 422
    assert "CSV row 3" in response.text


@pytest.mark.parametrize(("force_id", "status"), [("101", 200), ("202", 422)])
def test_etabs_dual_csv_checks_explicit_source_ids(client, force_id, status):
    response = client.post(
        "/api/v1/import/dual-csv",
        params={"format_hint": "etabs"},
        data={
            "fck_mpa": 25,
            "fy_mpa": 500,
            "cover_mm": 40,
            "stirrup_diameter_mm": 8,
            "tension_bar_diameter_mm": 16,
        },
        files={
            "geometry_file": (
                "geometry.csv",
                "Story,Label,UniqueName,ObjType,AnalSect,XI,YI,ZI,XJ,YJ,ZJ\n"
                "Ground,B1,101,Beam,B300X500,0,0,0,5,0,0\n",
                "text/csv",
            ),
            "forces_file": (
                "forces.csv",
                "Story,Label,UniqueName,Output Case,Station,M3,V2\n"
                f"Ground,B1,{force_id},ULS,0,80,40\n",
                "text/csv",
            ),
        },
    )
    assert response.status_code == status, response.text
    if status == 200:
        (beam,) = unwrap(response)["beams"]
        assert (beam["source_id"], beam["mu_knm"], beam["vu_kn"]) == ("101", 80, 40)
    else:
        body = response.json()
        assert body["data"] is None
        (issue,) = body["error"]["details"]["issues"]
        assert issue["code"] == "import.source_id_mismatch"
        assert issue["path"] == "forces.rows[2].unique_name"


@pytest.mark.parametrize("dual", [False, True])
def test_import_preview_rejects_conflicting_bars_or_axial_and_keeps_signs(client, dual):
    geometry = (
        "BeamID,Story,b,D,Span_m,fck,fy,Cover,Stirrup_Dia,tension_bar_diameter_mm"
    )
    values = "B1,L1,300,500,4.5,25,500,40,12,32"

    def send(axial, link, bar):
        if dual:
            files = {
                "geometry_file": ("g.csv", f"{geometry}\n{values}\n", "text/csv"),
                "forces_file": (
                    "f.csv",
                    f"BeamID,Story,Mu,Vu,Pu\nB1,L1,-115,45,{axial}\n",
                    "text/csv",
                ),
            }
        else:
            files = {
                "file": (
                    "one.csv",
                    f"{geometry},Mu,Vu,Pu\n{values},-115,45,{axial}\n",
                    "text/csv",
                )
            }
        return client.post(
            "/api/v1/import/" + ("dual-csv" if dual else "csv"),
            params={"format_hint": "generic"},
            data={
                "fck_mpa": 25,
                "fy_mpa": 500,
                "cover_mm": 40,
                "stirrup_diameter_mm": link,
                "tension_bar_diameter_mm": bar,
            },
            files=files,
        )

    for trial in [(-20, 12, 32), (0, 8, 32), (0, 12, 16)]:
        response = send(*trial)
        assert response.status_code == 422
        assert response.json()["data"] is None
    (row,) = unwrap(send(0, 12, 32))["beams"]
    source = row["source_metadata"]
    assert source["force_envelope"]["moment_signed_knm"] == -115
    assert source["effective_depth_basis"] == {
        "clear_cover_mm": 40,
        "stirrup_diameter_mm": 12,
        "tension_bar_diameter_mm": 32,
    }
