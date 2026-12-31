"""
Integration Tests for FastAPI Endpoints.

Tests all API endpoints using FastAPI TestClient.
"""

import json
import math

import pytest
from fastapi import status

from fastapi_app.tests.conftest import unwrap


def _project_beam(
    member_id: str,
    *,
    b_mm: float = 300,
    D_mm: float = 500,
    d_mm: float = 435,
    mu_knm: float = 150,
    vu_kn: float = 80,
    fck_nmm2: float = 25,
) -> dict:
    """Return one complete canonical project-beam request."""

    return {
        "schema_version": "project-beam-design/v1",
        "member_id": member_id,
        "b_mm": b_mm,
        "D_mm": D_mm,
        "d_mm": d_mm,
        "mu_knm": mu_knm,
        "vu_kn": vu_kn,
        "fck_nmm2": fck_nmm2,
        "fy_nmm2": 500,
    }


class TestHealthEndpoints:
    """Tests for health check endpoints."""

    def test_root_endpoint(self, client):
        """Test root endpoint returns API info."""
        response = client.get("/")
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert data["status"] == "operational"
        assert "version" in data
        assert "documentation" in data
        assert data["documentation"]["swagger_ui"] == "/docs"

    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/health")
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data
        assert "timestamp" in data
        assert "uptime_seconds" in data
        assert data["uptime_seconds"] >= 0

    def test_readiness_check(self, client):
        """Test readiness check endpoint."""
        response = client.get("/health/ready")
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert "ready" in data
        assert "checks" in data
        assert isinstance(data["checks"], dict)

    def test_system_info(self, client):
        """Test system info endpoint."""
        response = client.get("/health/info")
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert "python_version" in data
        assert "platform" in data
        assert "api_version" in data


class TestDesignEndpoints:
    """Tests for beam design endpoints."""

    def test_design_beam_basic(self, client, sample_beam_design_request):
        """Test basic beam design calculation."""
        response = client.post("/api/v1/design/beam", json=sample_beam_design_request)
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "flexure" in data
        assert "ast_total" in data
        assert data["ast_total"] > 0

    def test_doubly_reinforced_design_uses_compliance_utilization(self, client):
        """A valid doubly reinforced design must not be reported as >100% unsafe."""
        response = client.post(
            "/api/v1/design/beam",
            json={
                "width": 230,
                "depth": 450,
                "moment": 178.912,
                "shear": 186.183,
                "fck": 25,
                "fy": 500,
                "clear_cover": 40,
                "stirrup_dia_mm": 8,
                "main_bar_dia_mm": 20,
            },
        )
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["success"] is True
        assert data["asc_total"] > 0
        assert 0 < data["utilization_ratio"] <= 1.0
        assert any("Doubly reinforced" in item for item in data["warnings"])

    def test_design_and_report_share_beam_evidence_identity(self, client):
        """The report carries the design route's normalized identity metadata."""
        design_payload = {
            "width": 300,
            "depth": 500,
            "moment": 120,
            "shear": 80,
            "fck": 25,
            "fy": 500,
            "clear_cover": 25,
            "stirrup_dia_mm": 8,
            "main_bar_dia_mm": 20,
        }
        design_response = client.post("/api/v1/design/beam", json=design_payload)
        assert design_response.status_code == status.HTTP_200_OK
        design = unwrap(design_response)
        evidence = design["evidence"]

        report_response = client.post(
            "/api/v1/export/report",
            json={
                **design_payload,
                "beam_id": "B1",
                "ast_required": design["ast_total"],
                "ast_provided": design["ast_total"],
                "utilization": evidence["exact_utilization"],
                "governing_check": evidence["governing_check"],
                "calculation_identity": evidence["calculation_identity"],
                "is_safe": evidence["status"] == "PASS",
                "format": "json",
            },
        )
        assert report_response.status_code == status.HTTP_200_OK
        report_evidence = report_response.json()["evidence"]

        for field in (
            "artifact_schema",
            "artifact_schema_version",
            "library_version",
            "code_edition",
            "code_amendment_identity",
            "capability_id",
            "unit_system",
            "normalized_input_hash",
            "calculation_identity",
            "exact_utilization",
            "utilization_disposition",
            "margin",
            "status",
            "qualified_review_required",
        ):
            assert report_evidence[field] == evidence[field]
        assert report_evidence["qualified_review_required"] is True

    def test_unsafe_beam_evidence_is_explicitly_failed(self, client):
        payload = {
            "width": 230,
            "depth": 450,
            "moment": 600,
            "shear": 186,
            "fck": 25,
            "fy": 500,
            "clear_cover": 40,
            "stirrup_dia_mm": 8,
            "main_bar_dia_mm": 20,
        }
        response = client.post(
            "/api/v1/design/beam",
            json=payload,
        )
        assert response.status_code == status.HTTP_200_OK
        evidence = unwrap(response)["evidence"]

        assert evidence["support_status"] == "SUPPORTED"
        assert evidence["status"] == "FAIL"
        assert evidence["exact_utilization"] is None
        assert evidence["utilization_disposition"] == "UNBOUNDED_FAILURE"
        assert evidence["qualified_review_required"] is True

        report_response = client.post(
            "/api/v1/export/report",
            json={
                **payload,
                "beam_id": "B-UNSAFE",
                "ast_required": 1,
                "ast_provided": 1,
                "utilization": 2.0,
                "exact_utilization": evidence["exact_utilization"],
                "governing_check": evidence["governing_check"],
                "calculation_identity": evidence["calculation_identity"],
                "is_safe": False,
                "format": "json",
            },
        )
        assert report_response.status_code == status.HTTP_200_OK
        report_evidence = report_response.json()["evidence"]
        assert (
            report_evidence["normalized_input_hash"]
            == evidence["normalized_input_hash"]
        )
        assert (
            report_evidence["calculation_identity"] == evidence["calculation_identity"]
        )
        assert report_evidence["status"] == "FAIL"

    def test_report_evidence_ignores_client_safety_claims(self, client):
        payload = {
            "width": 300,
            "depth": 500,
            "moment": 120,
            "shear": 80,
            "fck": 25,
            "fy": 500,
            "clear_cover": 25,
            "stirrup_dia_mm": 8,
            "main_bar_dia_mm": 20,
        }
        design = unwrap(client.post("/api/v1/design/beam", json=payload))
        report = client.post(
            "/api/v1/export/report",
            json={
                **payload,
                "beam_id": "B-CLIENT-CLAIM",
                "ast_required": design["ast_total"],
                "ast_provided": design["ast_total"],
                "utilization": 2.0,
                "exact_utilization": 9.0,
                "governing_check": "client_claim",
                "calculation_identity": design["evidence"]["calculation_identity"],
                "is_safe": False,
                "format": "json",
            },
        )

        assert report.status_code == status.HTTP_200_OK
        evidence = report.json()["evidence"]
        assert evidence["status"] == "PASS"
        assert evidence["exact_utilization"] == pytest.approx(
            design["evidence"]["exact_utilization"]
        )
        assert evidence["governing_check"] == design["evidence"]["governing_check"]

    def test_design_beam_validation_error(self, client):
        """Test validation error for invalid request."""
        invalid_request = {
            "width": -100,  # Invalid: negative width
            "depth": 500,
            "moment": 150,
        }

        response = client.post("/api/v1/design/beam", json=invalid_request)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_design_beam_depth_ratio_validation(self, client):
        """Test depth/width ratio validation."""
        request = {
            "width": 100,
            "depth": 1000,  # Ratio = 10, exceeds limit of 6
            "moment": 50,
        }

        response = client.post("/api/v1/design/beam", json=request)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_check_beam(self, client, sample_beam_check_request):
        """The REST route returns the canonical supplied-beam V2 result."""
        response = client.post(
            "/api/v1/design/beam/check", json=sample_beam_check_request
        )
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert data["schema_version"] == "beam-supplied-check-result/v2"
        assert data["correlation_id"] == "REST-B1-ULS-1"
        assert data["status"] == "PASS"
        assert data["effective_depth_resolution"]["d_mm"] == 442.0
        assert data["result_envelope"]["engineering_status"] == "PASS"
        assert data["longitudinal"]["checks"]["compression_area"]["is_adequate"] is True
        assert data["shear"]["provided_spacing_mm"] == 150.0

    def test_check_beam_rejects_legacy_flat_payload(self, client):
        """An incompatible V1 payload is rejected before calculation."""

        response = client.post(
            "/api/v1/design/beam/check",
            json={
                "width": 300,
                "depth": 500,
                "moment": 100,
                "shear": 60,
                "ast_provided": 1256,
                "asc_provided": 0,
                "stirrup_area": 100.5,
                "stirrup_spacing": 150,
                "fck": 25,
                "fy": 500,
                "clear_cover": 40,
                "effective_depth": 442,
            },
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        body = response.json()
        assert body["success"] is False
        assert body["data"] is None
        assert body["error"]["schema_version"] == "structural-problem/v1"

    def test_get_design_limits(self, client):
        """Test get design limits endpoint."""
        response = client.get("/api/v1/design/limits")
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "concrete" in data
        assert "steel" in data
        assert "reinforcement" in data
        assert "clear_cover" in data

    def test_torsion_design_basic(self, client):
        """Test torsion design per IS 456 Cl 41."""
        request = {
            "effective_depth": 450,
            "corner_bar_centres_mm": [200, 400],
            "d_opposite_mm": 450,
            "width": 300,
            "depth": 500,
            "torsion": 10,
            "moment": 120,
            "shear": 80,
            "fck": 25,
            "fy": 500,
        }
        response = client.post("/api/v1/design/beam/torsion", json=request)
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert data["is_safe"] is True
        assert data["ve_kn"] > 0
        assert data["me_knm"] > 0
        assert data["stirrup_spacing"] > 0
        assert data["al_torsion"] > 0
        assert data["requires_closed_stirrups"] is True

    def test_torsion_design_unsafe_section(self, client):
        """Test torsion design with very high torsion → unsafe."""
        request = {
            "effective_depth": 250,
            "corner_bar_centres_mm": [64, 214],
            "d_opposite_mm": 250,
            "width": 150,
            "depth": 300,
            "torsion": 100,
            "moment": 200,
            "shear": 200,
            "fck": 20,
            "fy": 415,
        }
        response = client.post("/api/v1/design/beam/torsion", json=request)
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert data["is_safe"] is False
        assert data["tv_equiv"] > data["tc_max"]

    def test_torsion_design_validation(self, client):
        """Test torsion validation — torsion must be > 0."""
        request = {
            "width": 300,
            "depth": 500,
            "torsion": -5,
            "moment": 100,
        }
        response = client.post("/api/v1/design/beam/torsion", json=request)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_torsion_request_geometry_is_required_in_openapi_and_at_runtime(
        self, client
    ):
        spec = client.get("/openapi.json").json()
        schema = spec["components"]["schemas"]["TorsionDesignRequest"]
        basis = {
            "effective_depth": 450,
            "corner_bar_centres_mm": [200, 400],
            "d_opposite_mm": 450,
        }
        assert basis.keys() <= set(schema["required"])
        request = {"width": 300, "depth": 500, "torsion": 10, "moment": 120, **basis}
        for field in basis:
            incomplete = {key: value for key, value in request.items() if key != field}
            assert (
                client.post("/api/v1/design/beam/torsion", json=incomplete).status_code
                == 422
            )
            assert (
                client.post(
                    "/api/v1/design/beam/torsion", json={**request, field: None}
                ).status_code
                == 422
            )
        assert (
            client.post("/api/v1/design/beam/torsion", json=request).status_code == 200
        )


class TestDetailingEndpoints:
    """Tests for beam detailing endpoints."""

    def test_detail_beam(self, client, sample_detailing_request):
        """Test beam detailing calculation."""
        response = client.post("/api/v1/detailing/beam", json=sample_detailing_request)
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "tension_bars" in data
        assert "ast_provided" in data
        assert data["stirrups"]["spacing"] == 100

    @pytest.mark.parametrize(
        ("fck", "tension_mm", "compression_mm"),
        [
            (20, 1132.8125, 543.75),
            (25, 970.9821428571429, 466.07142857142856),
            (30, 906.25, 435.0),
        ],
    )
    def test_detailing_lengths_follow_selected_bars_and_concrete(
        self, client, sample_detailing_request, fck, tension_mm, compression_mm
    ):
        request = {
            **sample_detailing_request,
            "fck": fck,
            "asc_required": 300.0,
            "preferred_bar_dia": [20],
        }
        response = client.post("/api/v1/detailing/beam", json=request)

        assert response.status_code == 200
        result = unwrap(response)
        assert result["success"] is True
        assert {bar["bar_diameter"] for bar in result["tension_bars"]} == {20}
        assert {bar["bar_diameter"] for bar in result["compression_bars"]} == {12}
        assert result["ld_tension"] == pytest.approx(tension_mm)
        assert result["anchorage_length"] == pytest.approx(tension_mm)
        assert result["ld_compression"] == pytest.approx(compression_mm)
        assert result["ast_provided"] == pytest.approx(3 * math.pi * 20**2 / 4)
        assert result["asc_provided"] == pytest.approx(3 * math.pi * 12**2 / 4)

    def test_detailing_preserves_zero_compression_development(
        self, client, sample_detailing_request
    ):
        response = client.post(
            "/api/v1/detailing/beam",
            json={**sample_detailing_request, "fck": 30, "asc_required": 0},
        )
        assert response.status_code == 200
        result = unwrap(response)
        assert result["compression_bars"] == []
        assert result["asc_provided"] == result["ld_compression"] == 0
        assert result["ld_tension"] == pytest.approx(725.0)

    @pytest.mark.parametrize(("max_layers", "valid"), [(1, False), (2, True)])
    def test_detailing_projects_actual_layers_and_reports_excess(
        self, client, sample_detailing_request, max_layers, valid
    ):
        request = {
            **sample_detailing_request,
            "width": 230,
            "clear_cover": 40,
            "ast_required": 2000,
            "max_layers": max_layers,
            "preferred_bar_dia": [25],
        }
        response = client.post("/api/v1/detailing/beam", json=request)

        assert response.status_code == 200
        result = unwrap(response)
        assert result["success"] is valid
        assert [(bar["layer"], bar["bar_count"]) for bar in result["tension_bars"]] == [
            (1, 3),
            (2, 2),
        ]
        assert result["tension_bars"][0]["spacing"] == pytest.approx(29.5)
        assert result["ast_provided"] == pytest.approx(5 * math.pi * 25**2 / 4)
        assert bool(result["warnings"]) is (not valid)

    def test_detailing_reports_insufficient_link_provision(
        self, client, sample_detailing_request
    ):
        response = client.post(
            "/api/v1/detailing/beam",
            json={**sample_detailing_request, "asv_required": 1.2},
        )
        assert response.status_code == 200
        result = unwrap(response)
        assert result["success"] is False
        assert result["stirrups"]["area_per_meter"] == pytest.approx(
            2 * math.pi * 8**2 / 4 * 10
        )
        assert "Selected links provide less than asv_required." in result["warnings"]

    def test_get_bar_areas(self, client):
        """Test get bar areas endpoint."""
        response = client.get("/api/v1/detailing/bar-areas")
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "bars" in data
        assert "T16" in data["bars"]
        assert data["bars"]["T16"]["diameter_mm"] == 16

    def test_development_length(self, client):
        """Test development length calculation."""
        response = client.get(
            "/api/v1/detailing/development-length/16",
            params={"fck": 25.0, "fy": 500.0, "bar_type": "deformed"},
        )
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert data["bar_diameter"] == 16
        assert "ld" in data
        assert data["ld"] > 0


class TestImportEndpoints:
    """Tests for CSV import endpoints."""

    def test_dual_csv_import(self, client):
        """Test dual CSV import endpoint."""
        geometry_csv = (
            "BeamID,Story,b (mm),D (mm),Span (mm),fck,fy,Cover (mm)\n"
            "B1,GF,300,500,5000,25,500,40\n"
        )
        forces_csv = "BeamID,Story,Mu (kN-m),Vu (kN)\nB1,GF,150,80\n"

        files = {
            "geometry_file": (
                "geometry.csv",
                geometry_csv.encode("utf-8"),
                "text/csv",
            ),
            "forces_file": (
                "forces.csv",
                forces_csv.encode("utf-8"),
                "text/csv",
            ),
        }
        response = client.post(
            "/api/v1/import/dual-csv?format_hint=generic",
            files=files,
            data={
                "fck_mpa": "25",
                "fy_mpa": "500",
                "cover_mm": "40",
                "stirrup_diameter_mm": "8",
                "tension_bar_diameter_mm": "16",
            },
        )
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert data["beam_count"] == 1
        assert data["beams"][0]["point1"] is not None
        source_metadata = data["beams"][0]["source_metadata"]
        assert len(source_metadata["geometry_artifact_sha256"]) == 64
        assert len(source_metadata["forces_artifact_sha256"]) == 64
        assert len(source_metadata["normalization_ledger_hash"]) == 64
        assert source_metadata["effective_depth_basis"] == {
            "clear_cover_mm": 40.0,
            "stirrup_diameter_mm": 8,
            "tension_bar_diameter_mm": 16.0,
        }

    def test_dual_csv_response_shape(self, client):
        """Dual CSV response must have exact keys matching TS DualCSVImportResponse."""
        geometry_csv = "BeamID,Story,b (mm),D (mm),Span (mm),fck,fy,Cover (mm)\nB1,GF,300,500,5000,25,500,40\n"
        forces_csv = "BeamID,Story,Mu (kN-m),Vu (kN)\nB1,GF,150,80\n"
        files = {
            "geometry_file": ("g.csv", geometry_csv.encode(), "text/csv"),
            "forces_file": ("f.csv", forces_csv.encode(), "text/csv"),
        }
        response = client.post(
            "/api/v1/import/dual-csv?format_hint=generic",
            files=files,
            data={
                "fck_mpa": "25",
                "fy_mpa": "500",
                "cover_mm": "40",
                "stirrup_diameter_mm": "8",
                "tension_bar_diameter_mm": "16",
            },
        )
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        expected_keys = {
            "success",
            "message",
            "beam_count",
            "beams",
            "format_detected",
            "warnings",
            "unmatched_beams",
            "unmatched_forces",
            "normalization_ledger",
            "issues",
        }
        assert set(data.keys()) == expected_keys
        assert data["normalization_ledger"]["totals"]["source_rows"] == 2
        assert data["issues"] == []

    def test_single_csv_import(self, client):
        """Test single CSV import endpoint."""
        csv_content = (
            "BeamID,Story,b (mm),D (mm),Span (mm),Mu (kN-m),Vu (kN),fck,fy,Cover (mm)\n"
            "B1,GF,300,500,5000,150,80,25,500,40\n"
            "B2,1F,250,450,4000,100,60,25,500,40\n"
        )
        files = {"file": ("beams.csv", csv_content.encode("utf-8"), "text/csv")}
        response = client.post(
            "/api/v1/import/csv?format_hint=generic",
            files=files,
            data={
                "fck_mpa": "25",
                "fy_mpa": "500",
                "cover_mm": "40",
                "stirrup_diameter_mm": "8",
                "tension_bar_diameter_mm": "16",
            },
        )
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert data["beam_count"] == 2
        assert len(data["beams"]) == 2

    def test_single_csv_response_shape(self, client):
        """Single CSV response must NOT have column_mapping, must have format_detected."""
        csv_content = "BeamID,Story,b (mm),D (mm),Span (mm),Mu (kN-m),Vu (kN),fck,fy,Cover (mm)\nB1,GF,300,500,5000,150,80,25,500,40\n"
        files = {"file": ("beams.csv", csv_content.encode(), "text/csv")}
        response = client.post(
            "/api/v1/import/csv?format_hint=generic",
            files=files,
            data={
                "fck_mpa": "25",
                "fy_mpa": "500",
                "cover_mm": "40",
                "stirrup_diameter_mm": "8",
                "tension_bar_diameter_mm": "16",
            },
        )
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        expected_keys = {
            "success",
            "message",
            "beam_count",
            "beams",
            "format_detected",
            "warnings",
            "normalization_ledger",
            "issues",
        }
        assert set(data.keys()) == expected_keys
        assert "column_mapping" not in data

    def test_single_csv_beam_fields(self, client):
        """Each beam in CSV response must have all fields for store mapping."""
        csv_content = "BeamID,Story,b (mm),D (mm),Span (mm),Mu (kN-m),Vu (kN),fck,fy,Cover (mm)\nB1,GF,300,500,5000,150,80,25,500,40\n"
        files = {"file": ("beams.csv", csv_content.encode(), "text/csv")}
        response = client.post(
            "/api/v1/import/csv?format_hint=generic",
            files=files,
            data={
                "fck_mpa": "25",
                "fy_mpa": "500",
                "cover_mm": "40",
                "stirrup_diameter_mm": "8",
                "tension_bar_diameter_mm": "16",
            },
        )
        beam = unwrap(response)["beams"][0]
        required = [
            "id",
            "source_id",
            "width_mm",
            "depth_mm",
            "span_mm",
            "mu_knm",
            "vu_kn",
            "fck_mpa",
            "fy_mpa",
            "cover_mm",
        ]
        for field in required:
            assert field in beam, f"Missing field: {field}"
        assert beam["source_id"] == "B1"

    def test_sample_data_endpoint(self, client):
        """Test sample data endpoint returns beams with 3D positions."""
        response = client.get("/api/v1/import/sample")
        # May be 404 if CSV files not present in test environment
        if response.status_code == status.HTTP_404_NOT_FOUND:
            return  # Skip — sample CSVs not available in CI
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["beam_count"] > 0
        assert len(data["beams"]) == data["beam_count"]

    def test_sample_data_response_shape(self, client):
        """Sample data response must match TS SampleDataResponse interface."""
        response = client.get("/api/v1/import/sample")
        if response.status_code == status.HTTP_404_NOT_FOUND:
            return
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        expected_keys = {
            "success",
            "message",
            "beam_count",
            "beams",
            "format_detected",
            "warnings",
            "dataset",
        }
        assert set(data.keys()) == expected_keys
        assert data["dataset"] == {
            "dataset_id": "bundled-etabs-beam-sample",
            "dataset_version": "etabs-csv-v1",
            "dataset_sha256": "b95a056c411eeaf4c714713dcf7edfa402ceadb2efdcfd4382f454cc82c5f43e",
            "hash_algorithm": "sha256-framed-files-v1",
            "source_files": ["beam_forces.csv", "frames_geometry.csv"],
            "beam_count": data["beam_count"],
        }

    def test_sample_data_beam_has_3d(self, client):
        """Each sample beam must have point1/point2 for 3D visualization."""
        response = client.get("/api/v1/import/sample")
        if response.status_code == status.HTTP_404_NOT_FOUND:
            return
        data = unwrap(response)
        for beam in data["beams"]:
            assert "point1" in beam, f"Beam {beam['id']} missing point1"
            assert "point2" in beam, f"Beam {beam['id']} missing point2"
            assert beam["point1"] is not None
            required = [
                "id",
                "source_id",
                "story",
                "width_mm",
                "depth_mm",
                "span_mm",
                "mu_knm",
                "vu_kn",
                "fck_mpa",
                "fy_mpa",
                "cover_mm",
            ]
            for field in required:
                assert field in beam, f"Beam {beam['id']} missing {field}"
            assert beam["source_id"]

    def test_batch_design(self, client):
        """Canonical project endpoint returns accounted results."""
        beams = [
            _project_beam("B1"),
            _project_beam(
                "B2",
                b_mm=250,
                D_mm=450,
                d_mm=385,
                mu_knm=100,
                vu_kn=60,
                fck_nmm2=30,
            ),
        ]
        response = client.post("/api/v1/import/project-beams", json=beams)
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["summary"]["total"] == 2
        assert data["summary"]["evaluated"] == 2
        assert len(data["members"]) == 2

    def test_batch_design_response_shape(self, client):
        """Canonical response separates members from the batch summary."""
        response = client.post(
            "/api/v1/import/project-beams", json=[_project_beam("B1")]
        )
        body = response.json()
        assert body["success"] is True
        data = body["data"]
        expected_keys = {"schema_version", "members", "summary"}
        assert set(data.keys()) == expected_keys
        assert data["schema_version"] == "project-beam-result/v1"
        assert data["summary"]["qualified_review_required"] is True

    def test_batch_design_result_shape(self, client):
        """Each canonical member exposes orthogonal status axes."""
        response = client.post(
            "/api/v1/import/project-beams", json=[_project_beam("B1")]
        )
        result = unwrap(response)["members"][0]
        expected_keys = {
            "schema_version",
            "index",
            "member_id",
            "intake_status",
            "calculation_status",
            "engineering_status",
            "review_status",
            "overall_status",
            "qualified_review_required",
            "result_envelope",
            "issues",
            "input",
            "calculation",
        }
        assert set(result.keys()) == expected_keys
        assert result["intake_status"] == "VALID"
        assert result["calculation_status"] == "COMPLETED"
        assert result["qualified_review_required"] is True
        calculation = result["calculation"]
        assert calculation["evidence"]["status"] == "PASS"
        assert calculation["evidence"]["support_status"] == "SUPPORTED"
        assert calculation["evidence"]["calculation_identity"]
        assert calculation["flexure"]["ast_required"] > 0
        assert 0 < calculation["utilization_ratio"] < 5

    def test_batch_design_values(self, client):
        """Batch design must return meaningful design values."""
        response = client.post(
            "/api/v1/import/project-beams", json=[_project_beam("B1")]
        )
        result = unwrap(response)["members"][0]
        assert result["engineering_status"] == "PASS"
        assert result["calculation"]["is_safe"] is True
        assert result["calculation"]["shear"]["stirrup_spacing"] > 0

    def test_batch_doubly_reinforced_result_is_safety_consistent(self, client):
        """Batch status and utilization must agree for doubly reinforced beams."""
        response = client.post(
            "/api/v1/import/project-beams",
            json=[
                _project_beam(
                    "B15_1",
                    b_mm=230,
                    D_mm=450,
                    d_mm=385,
                    mu_knm=178.912,
                    vu_kn=186.183,
                )
            ],
        )
        assert response.status_code == status.HTTP_200_OK
        result = unwrap(response)["members"][0]
        calculation = result["calculation"]
        assert result["calculation_status"] == "COMPLETED"
        assert calculation["is_safe"] is True
        assert calculation["flexure"]["asc_required"] > 0
        assert 0 < calculation["utilization_ratio"] <= 1.0

    def test_compatibility_batch_blocks_missing_effective_depth(self, client):
        """Deprecated aliases delegate but never restore the old depth default."""
        response = client.post(
            "/api/v1/import/batch-design",
            json=[
                {
                    "id": "B-NO-DEPTH",
                    "width_mm": 300,
                    "depth_mm": 500,
                    "mu_knm": 150,
                    "vu_kn": 80,
                    "fck_mpa": 25,
                    "fy_mpa": 500,
                }
            ],
        )
        data = unwrap(response)
        assert response.headers["deprecation"] == "true"
        assert data["results"] == []
        assert data["summary"]["overall_status"] == "BLOCKED"
        assert any(
            issue["code"] == "PROJECT_BEAM_REQUIRED_FIELD" and issue["path"] == "d_mm"
            for issue in data["errors"][0]["issues"]
        )


class TestOptimizationEndpoints:
    """Tests for cost optimization endpoints."""

    def test_optimize_beam_cost(self, client, sample_optimization_request):
        """Test beam cost optimization."""
        response = client.post(
            "/api/v1/optimization/beam/cost",
            json=sample_optimization_request,
        )
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert "optimal" in data
        assert data["optimal"]["width"] > 0
        assert data["optimal"]["depth"] > 0
        assert data["optimal"]["effective_depth"] > 0
        assert data["optimal"]["ast_required"] > 0
        assert data["optimal"]["steel_weight"] > 0
        assert data["optimal"]["fck"] == sample_optimization_request["fck"]
        assert data["optimal"]["fy"] == sample_optimization_request["fy"]
        assert 0 < data["optimal"]["utilization"] <= 1
        assert 0 <= data["optimal"]["shear_utilization"] <= 1
        assert 0 <= data["optimal"]["stirrup_utilization"] <= 1
        assert data["optimal"]["is_safe"] is True
        assert data["optimal"]["code_edition"] == "IS 456:2000"
        assert data["optimal"]["clause_refs"]["flexure.Ast"].startswith("IS 456")
        assert data["optimal"]["clause_refs"]["shear.tau_v"] == "IS 456 Cl 40.1"
        assert "stirrup mass excluded" in data["optimal"]["quantity_basis"]
        assert "cost_breakdown" in data["optimal"]
        assert data["optimal"]["depth"] - data["optimal"]["effective_depth"] == 41
        assert data["optimal"]["effective_depth_deduction"] == 41
        assert data["optimal"]["clear_cover"] == 25
        assert data["optimal"]["main_bar_diameter"] == 16
        assert data["optimal"]["stirrup_diameter"] == 8
        assert data["optimal"]["stirrup_legs"] == 2
        assert data["optimal"]["shear_reinforcement_area"] == pytest.approx(
            2 * math.pi * 8**2 / 4
        )
        assert (
            len(data["alternatives"]) <= sample_optimization_request["max_alternatives"]
        )

        span_m = sample_optimization_request["span_length"] / 1000
        assert len(data["trials"]) == data["total_combinations_evaluated"]
        assert (
            sum(t["failure_reason"] is None for t in data["trials"])
            == data["valid_solutions_found"]
        )
        costs = data["optimal"]["cost_breakdown"]
        assert (
            costs["currency"] == sample_optimization_request["cost_params"]["currency"]
        )
        assert (
            costs["location_factor"]
            == sample_optimization_request["cost_params"]["location_factor"]
        )
        assert costs["labor_adjustment"] >= 0
        assert costs["concrete_cost"] == pytest.approx(
            data["optimal"]["concrete_volume"]
            * span_m
            * sample_optimization_request["cost_params"]["concrete_cost"],
            abs=0.01,
        )
        assert costs["steel_cost"] == pytest.approx(
            data["optimal"]["steel_weight_total"]
            * sample_optimization_request["cost_params"]["steel_cost"],
            abs=0.01,
        )
        assert costs["formwork_cost"] == pytest.approx(
            data["optimal"]["formwork_area"]
            * span_m
            * sample_optimization_request["cost_params"]["formwork_cost"],
            abs=0.01,
        )
        assert costs["cost_per_meter"] == pytest.approx(costs["total_cost"] / span_m)
        assert costs["total_cost"] == pytest.approx(
            (
                costs["concrete_cost"]
                + costs["steel_cost"]
                + costs["formwork_cost"]
                + costs["labor_adjustment"]
            )
            * costs["location_factor"],
            abs=0.02,
        )

    def test_optimize_beam_cost_applies_materials_and_grid(
        self, client, sample_optimization_request
    ):
        """Material identity and explicit bounds must reach the candidate search."""
        request = {
            **sample_optimization_request,
            "fck": 40,
            "fy": 415,
            "max_alternatives": 6,
            "cost_params": {
                **sample_optimization_request["cost_params"],
                "congestion_threshold_pt": 0.1,
                "congestion_multiplier": 1.5,
                "location_factor": 1.1,
            },
            "constraints": {
                **sample_optimization_request["constraints"],
                "min_width": 300,
                "max_width": 300,
                "min_depth": 500,
                "max_depth": 800,
                "min_utilization": 0.5,
            },
        }
        response = client.post("/api/v1/optimization/beam/cost", json=request)
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["optimal"]["width"] == 300
        assert 500 <= data["optimal"]["depth"] <= 800
        assert data["optimal"]["fck"] == 40
        assert data["optimal"]["fy"] == 415
        assert data["optimal"]["ast_required"] > 0
        assert data["optimal"]["steel_weight_total"] > 0
        assert data["optimal"]["stirrup_spacing"] > 0
        assert data["optimal"]["cost_breakdown"]["labor_adjustment"] > 0
        assert data["optimal"]["cost_breakdown"]["location_factor"] == 1.1

    def test_optimize_beam_cost_rejects_unsupported_objective(
        self, client, sample_optimization_request
    ):
        request = {**sample_optimization_request, "optimize_for": "depth"}
        response = client.post("/api/v1/optimization/beam/cost", json=request)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_optimize_beam_cost_rejects_impossible_shear(
        self, client, sample_optimization_request
    ):
        request = {**sample_optimization_request, "shear": 1000.0}
        response = client.post("/api/v1/optimization/beam/cost", json=request)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert response.json()["error"]["code"] == "OPTIMIZATION_INFEASIBLE"
        rows = response.json()["error"]["details"]["trials"]
        assert rows and all(
            r["failure_reason"] and r["total_cost"] is None for r in rows
        )

    def test_optimize_beam_cost_requires_project_basis(
        self, client, sample_optimization_request
    ):
        request = {
            key: value
            for key, value in sample_optimization_request.items()
            if key != "clear_cover"
        }
        response = client.post("/api/v1/optimization/beam/cost", json=request)
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

        request_with_unknown = {
            **sample_optimization_request,
            "unsupported_project_input": 1.0,
        }
        response = client.post(
            "/api/v1/optimization/beam/cost", json=request_with_unknown
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_get_cost_rates(self, client):
        """Test get cost rates endpoint."""
        response = client.get("/api/v1/optimization/cost-rates")
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "materials" in data
        assert "concrete" in data["materials"]
        assert "steel" in data["materials"]


class TestAnalysisEndpoints:
    """Tests for smart analysis endpoints."""

    def test_smart_analyze_beam(self, client, sample_analysis_request):
        """Test smart beam analysis."""
        response = client.post(
            "/api/v1/analysis/beam/smart",
            json=sample_analysis_request,
        )
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "design_summary" in data
        assert "all_checks_passed" in data
        assert data["design_summary"]["effective_depth_mm"] == 450.0
        assert data["design_summary"]["span_mm"] == 5000.0
        assert data["design_summary"]["governing_utilization"] >= 0.0
        assert data["design_summary"]["capacity_margin"] == pytest.approx(
            max(0.0, 1.0 - data["design_summary"]["governing_utilization"])
        )
        assert {check["description"] for check in data["code_checks"]} == {
            "Flexure capacity check",
            "Shear capacity check",
        }
        assert 0.0 <= data["scores"]["overall_score"] <= 1.0
        assert data["cost_analysis"]["current_cost"] > 0
        assert data["cost_analysis"]["optimal_cost"] > 0
        assert "estimated_steel" not in data["cost_analysis"]

    def test_smart_analysis_requires_explicit_depth_and_span(
        self, client, sample_analysis_request
    ):
        for missing in ("effective_depth", "span_length"):
            payload = dict(sample_analysis_request)
            payload.pop(missing)

            response = client.post("/api/v1/analysis/beam/smart", json=payload)

            assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
            assert missing in response.text

    def test_smart_analysis_preserves_canonical_fail_disposition(
        self, client, sample_analysis_request
    ):
        payload = {**sample_analysis_request, "shear": 600.0}

        response = client.post("/api/v1/analysis/beam/smart", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["design_summary"]["design_status"] == "FAIL"
        assert data["design_summary"]["governing_utilization"] > 1.0
        assert data["design_summary"]["capacity_margin"] == 0.0
        assert data["all_checks_passed"] is False
        assert data["cost_analysis"] is None
        assert data["warnings"] == [
            "Cost optimization unavailable: no candidate satisfies the explicit "
            "engineering basis."
        ]

    def test_smart_analysis_projects_unavailable_overload_utilization(self, client):
        """An admitted overloaded FAIL remains JSON-safe and explainable."""
        payload = {
            "width": 300.0,
            "depth": 500.0,
            "effective_depth": 457.0,
            "span_length": 5000.0,
            "moment": 2000.0,
            "shear": 75.0,
            "fck": 25.0,
            "fy": 500.0,
        }

        response = client.post("/api/v1/analysis/beam/smart", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        summary = data["design_summary"]
        assert summary["design_status"] == "FAIL"
        assert summary["governing_utilization"] is None
        marker = summary["unavailable_utilizations"]["governing_utilization"]
        assert marker["code"] == "UTILIZATION_NOT_EVALUATED"
        assert marker["reason"]
        assert any(check["calculated_value"] is None for check in data["code_checks"])
        unavailable_check = next(
            check for check in data["code_checks"] if check["calculated_value"] is None
        )
        assert unavailable_check["unavailable"]["code"] == ("UTILIZATION_NOT_EVALUATED")
        assert "Table 19" in unavailable_check["unavailable"]["reason"]
        assert json.dumps(data, allow_nan=False)

        hidden = client.post(
            "/api/v1/analysis/beam/smart",
            json={**payload, "include_code_checks": False},
        )
        assert hidden.status_code == status.HTTP_200_OK
        hidden_data = unwrap(hidden)
        assert hidden_data["code_checks"] == []
        assert hidden_data["design_summary"]["unavailable_utilizations"] == (
            summary["unavailable_utilizations"]
        )

    def test_smart_analysis_hides_checks_without_changing_disposition(
        self, client, sample_analysis_request
    ):
        payload = {
            **sample_analysis_request,
            "shear": 600.0,
            "include_code_checks": False,
        }

        response = client.post("/api/v1/analysis/beam/smart", json=payload)

        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["code_checks"] == []
        assert data["all_checks_passed"] is False
        assert data["cost_analysis"] is None
        assert data["warnings"] == [
            "Cost optimization unavailable: no candidate satisfies the explicit "
            "engineering basis."
        ]

    def test_get_code_clauses(self, client):
        """Test get code clauses endpoint."""
        response = client.get("/api/v1/analysis/code-clauses")
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "flexure" in data
        assert "shear" in data
        assert "detailing" in data

    def test_load_analysis_udl(self, client):
        """Test simple load analysis with UDL on SS beam."""
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 6000,
                "support_condition": "simply_supported",
                "loads": [{"load_type": "udl", "magnitude": 20.0}],
                "num_points": 51,
            },
        )
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["span_mm"] == 6000
        assert len(data["positions_mm"]) == 51
        assert len(data["bmd_knm"]) == 51
        assert len(data["sfd_kn"]) == 51
        # wL²/8 = 20*(6)²/8 = 90 kN·m
        assert abs(data["max_bm_knm"] - 90.0) < 1.0
        # wL/2 = 20*6/2 = 60 kN
        assert abs(data["max_sf_kn"] - 60.0) < 1.0
        assert len(data["critical_points"]) > 0

    def test_load_analysis_point_load(self, client):
        """Test load analysis with point load at midspan."""
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 6000,
                "support_condition": "simply_supported",
                "loads": [
                    {"load_type": "point", "magnitude": 50.0, "position_mm": 3000}
                ],
            },
        )
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        # PL/4 = 50*6/4 = 75 kN·m
        assert abs(data["max_bm_knm"] - 75.0) < 1.0
        # P/2 = 25 kN
        assert abs(data["max_sf_kn"] - 25.0) < 1.0

    def test_load_analysis_cantilever(self, client):
        """Test cantilever beam with UDL."""
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 3000,
                "support_condition": "cantilever",
                "loads": [{"load_type": "udl", "magnitude": 15.0}],
            },
        )
        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        # wL²/2 = 15*(3)²/2 = 67.5 kN·m (hogging = negative)
        assert data["min_bm_knm"] < -60

    def test_load_analysis_validation(self, client):
        """Test load analysis validation — empty loads."""
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 6000,
                "support_condition": "simply_supported",
                "loads": [],
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_load_analysis_rejects_point_outside_span(self, client):
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 6000,
                "support_condition": "simply_supported",
                "loads": [
                    {"load_type": "point", "magnitude": 50.0, "position_mm": 7000}
                ],
            },
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_load_analysis_reports_exact_off_grid_point_extremum(self, client):
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 6000,
                "support_condition": "simply_supported",
                "loads": [
                    {"load_type": "point", "magnitude": 100.0, "position_mm": 2345}
                ],
                "num_points": 11,
            },
        )

        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        expected = 100.0 * (6.0 - 2.345) / 6.0 * 2.345
        assert data["max_bm_knm"] == pytest.approx(expected)
        assert 2345.0 in data["positions_mm"]

    def test_load_analysis_honors_partial_udl_bounds(self, client):
        response = client.post(
            "/api/v1/analysis/loads/simple",
            json={
                "span_mm": 6000,
                "support_condition": "simply_supported",
                "loads": [
                    {
                        "load_type": "udl",
                        "magnitude": 20.0,
                        "position_mm": 1000,
                        "end_position_mm": 3000,
                    }
                ],
                "num_points": 11,
            },
        )

        assert response.status_code == status.HTTP_200_OK
        data = unwrap(response)
        assert data["max_bm_knm"] == pytest.approx(44.4444444444)
        assert data["max_sf_kn"] == pytest.approx(26.6666666667)
        assert data["min_sf_kn"] == pytest.approx(-13.3333333333)


class TestExportEndpoints:
    """Tests for export endpoints (BBS, DXF, Report)."""

    def _report_payload(self, client, fmt="html"):
        payload = {
            "beam_id": "TEST-1",
            "width": 300,
            "depth": 500,
            "fck": 25,
            "fy": 500,
            "moment": 120,
            "shear": 80,
            "ast_required": 900,
            "ast_provided": 942,
            "utilization": 0.85,
            "is_safe": True,
            "format": fmt,
        }
        design = unwrap(
            client.post(
                "/api/v1/design/beam",
                json={
                    "width": payload["width"],
                    "depth": payload["depth"],
                    "moment": payload["moment"],
                    "shear": payload["shear"],
                    "fck": payload["fck"],
                    "fy": payload["fy"],
                    "clear_cover": 25,
                    "stirrup_dia_mm": 8,
                    "main_bar_dia_mm": 20,
                },
            )
        )
        return {
            **payload,
            "calculation_identity": design["evidence"]["calculation_identity"],
        }

    def test_export_report_html(self, client):
        """Test HTML report export."""
        response = client.post(
            "/api/v1/export/report", json=self._report_payload(client, "html")
        )
        assert response.status_code == status.HTTP_200_OK
        assert "text/html" in response.headers["content-type"]
        assert len(response.content) > 100

    def test_export_report_json(self, client):
        """Test JSON report export."""
        response = client.post(
            "/api/v1/export/report", json=self._report_payload(client, "json")
        )
        assert response.status_code == status.HTTP_200_OK
        assert "application/json" in response.headers["content-type"]

    def test_export_report_pdf(self, client):
        """Test PDF report export (requires weasyprint)."""
        response = client.post(
            "/api/v1/export/report", json=self._report_payload(client, "pdf")
        )
        # Accepts either 200 (weasyprint installed) or 503 (not installed)
        if response.status_code == status.HTTP_200_OK:
            assert "application/pdf" in response.headers["content-type"]
            # PDF files start with %PDF
            assert response.content[:5] == b"%PDF-"
        else:
            assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE

    def test_export_report_invalid_format(self, client):
        """Test invalid format is rejected."""
        response = client.post(
            "/api/v1/export/report", json=self._report_payload(client, "docx")
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


class TestGeometryEndpoints:
    """Tests for 3D geometry endpoints."""

    def test_generate_beam_geometry(self, client, sample_geometry_request):
        """Test beam geometry generation."""
        response = client.post(
            "/api/v1/geometry/beam/3d",
            json=sample_geometry_request,
        )
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "components" in data
        assert "bounding_box" in data
        assert "center" in data
        assert len(data["center"]) == 3
        assert "total_vertices" in data
        assert "total_faces" in data

    def test_generate_beam_geometry_minimal(self, client):
        """Test minimal geometry request (no reinforcement)."""
        minimal_request = {
            "width": 300.0,
            "depth": 500.0,
            "length": 2000.0,
            "include_rebars": False,
            "include_stirrups": False,
        }

        response = client.post("/api/v1/geometry/beam/3d", json=minimal_request)
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert len(data["components"]) >= 1  # At least beam body

    def test_get_materials(self, client):
        """Test get materials endpoint."""
        response = client.get("/api/v1/geometry/materials")
        assert response.status_code == status.HTTP_200_OK

        data = unwrap(response)
        assert "concrete" in data
        assert "steel" in data
        assert "color" in data["concrete"]


class TestOpenAPIDocumentation:
    """Tests for OpenAPI documentation endpoints."""

    def test_openapi_json(self, client):
        """Test OpenAPI JSON endpoint."""
        response = client.get("/openapi.json")
        assert response.status_code == status.HTTP_200_OK

        data = response.json()
        assert "openapi" in data
        assert "info" in data
        assert "paths" in data
        assert data["info"]["title"] == "Structural Engineering API"

    def test_swagger_ui(self, client):
        """Test Swagger UI is accessible."""
        response = client.get("/docs")
        assert response.status_code == status.HTTP_200_OK
        assert "text/html" in response.headers["content-type"]

    def test_redoc(self, client):
        """Test ReDoc is accessible."""
        response = client.get("/redoc")
        assert response.status_code == status.HTTP_200_OK
        assert "text/html" in response.headers["content-type"]


class TestCORSHeaders:
    """Tests for CORS configuration."""

    def test_cors_preflight(self, client):
        """Test CORS preflight request."""
        response = client.options(
            "/api/v1/design/beam",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
            },
        )
        # FastAPI handles OPTIONS automatically with CORS middleware
        assert response.status_code in [status.HTTP_200_OK, status.HTTP_204_NO_CONTENT]

    def test_cors_response_headers(self, client):
        """Test CORS headers in response."""
        response = client.get(
            "/health",
            headers={"Origin": "http://localhost:3000"},
        )
        assert response.status_code == status.HTTP_200_OK

        # Check CORS headers are present
        assert "access-control-allow-origin" in response.headers


# ===========================================================================
# UX-01: Cross-field depth validation (d < D)
# ===========================================================================


class TestDepthValidationUX01:
    """UX-01: Pydantic model_validators reject effective_depth >= depth."""

    def test_beam_design_rejects_effective_depth_gt_depth(self, client):
        """UX-01: BeamDesignRequest rejects effective_depth > depth."""
        response = client.post(
            "/api/v1/design/beam",
            json={
                "width": 230,
                "depth": 400,
                "effective_depth": 500,  # > depth
                "corner_bar_centres_mm": [200, 300],
                "d_opposite_mm": 350,
                "moment": 100,
                "shear": 50,
                "fck": 25,
                "fy": 500,
                "clear_cover": 25,
                "stirrup_dia_mm": 8,
                "main_bar_dia_mm": 20,
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_beam_design_rejects_effective_depth_eq_depth(self, client):
        """UX-01: BeamDesignRequest rejects effective_depth == depth."""
        response = client.post(
            "/api/v1/design/beam",
            json={
                "width": 230,
                "depth": 400,
                "effective_depth": 400,  # == depth
                "moment": 100,
                "shear": 50,
                "fck": 25,
                "fy": 500,
                "clear_cover": 25,
                "stirrup_dia_mm": 8,
                "main_bar_dia_mm": 20,
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_beam_design_accepts_valid_effective_depth(self, client):
        """UX-01: BeamDesignRequest accepts effective_depth < depth."""
        response = client.post(
            "/api/v1/design/beam",
            json={
                "width": 300,
                "depth": 500,
                "effective_depth": 450,
                "moment": 100,
                "shear": 50,
                "fck": 25,
                "fy": 500,
                "clear_cover": 25,
                "stirrup_dia_mm": 8,
                "main_bar_dia_mm": 20,
            },
        )
        assert response.status_code == status.HTTP_200_OK

    def test_torsion_design_rejects_effective_depth_gt_depth(self, client):
        """UX-01: TorsionDesignRequest rejects effective_depth > depth."""
        response = client.post(
            "/api/v1/design/beam/torsion",
            json={
                "width": 300,
                "depth": 400,
                "effective_depth": 500,  # > depth
                "torsion": 10,
                "moment": 100,
                "shear": 50,
                "fck": 25,
                "fy": 500,
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    def test_ductility_check_rejects_d_gte_D(self, client):
        """UX-01: DuctilityCheckRequest rejects d >= D."""
        response = client.post(
            "/api/v1/design/beam/ductility-check",
            json={
                "b": 300,
                "D": 400,
                "d": 500,  # > D
                "fck": 25,
                "fy": 415,
                "min_long_bar_dia": 12,
            },
        )
        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
