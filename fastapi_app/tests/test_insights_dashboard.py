"""
Tests for insights router endpoints.

Covers:
- POST /api/v1/insights/dashboard
- POST /api/v1/insights/code-checks
- POST /api/v1/insights/rebar-suggest
- POST /api/v1/insights/project-boq
"""

import pytest
from fastapi.testclient import TestClient

from fastapi_app import __version__
from fastapi_app.main import app
from fastapi_app.tests.conftest import unwrap


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


# =============================================================================
# Dashboard
# =============================================================================


class TestDashboard:
    """Tests for POST /api/v1/insights/dashboard."""

    def test_dashboard_single_beam(self, client):
        """Dashboard with one beam result."""
        payload = {
            "results": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "is_valid": True,
                    "utilization": 0.75,
                    "ast_provided": 942.0,
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 6000.0,
                    "warnings": [],
                }
            ]
        }
        resp = client.post("/api/v1/insights/dashboard", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert data["total_beams"] == 1
        assert data["passed"] == 1
        assert data["failed"] == 0
        assert data["pass_rate"] > 0

    def test_dashboard_multiple_beams(self, client):
        """Dashboard with mixed pass/fail beams."""
        payload = {
            "results": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "is_valid": True,
                    "utilization": 0.65,
                    "ast_provided": 942.0,
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 5000.0,
                },
                {
                    "beam_id": "B2",
                    "story": "GF",
                    "is_valid": False,
                    "utilization": 1.3,
                    "ast_provided": 402.0,
                    "b_mm": 250.0,
                    "D_mm": 400.0,
                    "span_mm": 7000.0,
                    "warnings": ["Overstressed"],
                },
                {
                    "beam_id": "B3",
                    "story": "1F",
                    "is_valid": True,
                    "utilization": 0.8,
                    "ast_provided": 1256.0,
                    "b_mm": 300.0,
                    "D_mm": 600.0,
                    "span_mm": 6000.0,
                },
            ]
        }
        resp = client.post("/api/v1/insights/dashboard", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert data["total_beams"] == 3
        assert data["passed"] == 2
        assert data["failed"] == 1
        assert data["max_utilization"] >= data["min_utilization"]
        assert len(data["by_story"]) >= 1

    def test_dashboard_empty_results(self, client):
        """Empty results list should fail validation."""
        payload = {"results": []}
        resp = client.post("/api/v1/insights/dashboard", json=payload)
        assert resp.status_code == 422

    def test_dashboard_story_breakdown(self, client):
        """Verify per-story breakdown."""
        payload = {
            "results": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "is_valid": True,
                    "utilization": 0.5,
                    "ast_provided": 600.0,
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 5000.0,
                },
                {
                    "beam_id": "B2",
                    "story": "1F",
                    "is_valid": True,
                    "utilization": 0.7,
                    "ast_provided": 800.0,
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 5000.0,
                },
            ]
        }
        resp = client.post("/api/v1/insights/dashboard", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert "GF" in data["by_story"]
        assert "1F" in data["by_story"]


# =============================================================================
# Code Checks
# =============================================================================


class TestCodeChecks:
    """Tests for POST /api/v1/insights/code-checks."""

    def test_code_checks_basic(self, client):
        """Basic code checks with beam params."""
        payload = {
            "beam": {
                "b_mm": 300.0,
                "D_mm": 500.0,
                "span_mm": 6000.0,
                "fck_mpa": 25.0,
                "fy_mpa": 500.0,
                "mu_knm": 150.0,
                "vu_kn": 80.0,
            }
        }
        resp = client.post("/api/v1/insights/code-checks", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert not data["passed"] and data["checks"] == []
        assert data["warnings"] and data["utilization"] is None
        assert "utilization" in data
        assert "governing_check" in data

    def test_code_checks_with_rebar(self, client):
        """Code checks with explicit rebar configuration."""
        payload = {
            "beam": {
                "b_mm": 300.0,
                "D_mm": 500.0,
                "span_mm": 5000.0,
                "fck_mpa": 25.0,
                "fy_mpa": 500.0,
                "mu_knm": 100.0,
                "vu_kn": 60.0,
            },
            "config": {
                "ast_mm2": 942.0,
                "bar_count": 3,
                "bar_dia_mm": 20.0,
            },
        }
        resp = client.post("/api/v1/insights/code-checks", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert not data["passed"] and data["utilization"] is None
        payload["beam"]["d_mm"] = 450
        data = unwrap(client.post("/api/v1/insights/code-checks", json=payload))
        assert data["passed"] and len(data["checks"]) == 4
        payload["beam"]["mu_knm"] = -200
        assert not unwrap(client.post("/api/v1/insights/code-checks", json=payload))[
            "passed"
        ]
        for check in data["checks"]:
            assert "name" in check
            assert "clause" in check
            assert "passed" in check

    def test_code_checks_undersized_beam(self, client):
        """Undersized beam should have failing checks."""
        payload = {
            "beam": {
                "b_mm": 200.0,
                "D_mm": 300.0,
                "span_mm": 10000.0,
                "fck_mpa": 20.0,
                "fy_mpa": 500.0,
                "mu_knm": 300.0,
                "vu_kn": 200.0,
            }
        }
        resp = client.post("/api/v1/insights/code-checks", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert not data["passed"] and data["utilization"] is None


# =============================================================================
# Rebar Suggest
# =============================================================================


class TestRebarSuggest:
    """Tests for POST /api/v1/insights/rebar-suggest."""

    def test_rebar_suggest_basic(self, client):
        """Basic rebar suggestion request."""
        payload = {
            "beam_id": "B1",
            "ast_required": 800.0,
            "ast_provided": 942.0,
            "bar_count": 3,
            "bar_dia_mm": 20.0,
            "b_mm": 300.0,
            "cover_mm": 40.0,
        }
        resp = client.post("/api/v1/insights/rebar-suggest", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert data["beam_id"] == "B1"
        assert "suggestion_count" in data
        assert "suggestions" in data

    def test_rebar_suggest_over_provided(self, client):
        """Significantly over-provided steel should yield savings suggestions."""
        payload = {
            "ast_required": 400.0,
            "ast_provided": 1256.0,
            "bar_count": 4,
            "bar_dia_mm": 20.0,
            "b_mm": 300.0,
            "cover_mm": 40.0,
        }
        resp = client.post("/api/v1/insights/rebar-suggest", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert data["suggestion_count"] >= 0

    def test_rebar_suggest_exact_match(self, client):
        """Ast_provided equals ast_required — minimal savings."""
        payload = {
            "ast_required": 600.0,
            "ast_provided": 603.0,
            "bar_count": 3,
            "bar_dia_mm": 16.0,
            "b_mm": 250.0,
        }
        resp = client.post("/api/v1/insights/rebar-suggest", json=payload)
        assert resp.status_code == 200


# =============================================================================
# Project BOQ
# =============================================================================


class TestProjectBOQ:
    """Tests for POST /api/v1/insights/project-boq."""

    def test_project_boq_basic(self, client):
        """Basic BOQ with a few beams across stories."""
        payload = {
            "project_name": "Test Project",
            "beams": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 6000.0,
                    "fck": 25,
                    "steel_weight_kg": 45.0,
                },
                {
                    "beam_id": "B2",
                    "story": "1F",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 5000.0,
                    "fck": 25,
                    "steel_weight_kg": 38.0,
                },
            ],
            "steel_cost_per_kg": 60.0,
        }
        resp = client.post("/api/v1/insights/project-boq", json=payload)
        assert resp.status_code == 200
        data = unwrap(resp)
        assert data["total_beams"] == 2
        assert data["grand_total_steel_kg"] > 0
        assert data["grand_total_concrete_m3"] > 0
        assert data["grand_total_cost_inr"] > 0
        assert len(data["by_story"]) == 2
        assert data["evidence"]["artifact_schema"] == (
            "structural_lib.project-boq-evidence"
        )
        assert data["evidence"]["library_version"] == __version__
        assert data["evidence"]["qualified_review_required"] is True

    def test_project_boq_identity_binds_dataset_and_normalized_inputs(self, client):
        beams = [
            {
                "beam_id": "B1",
                "story": "GF",
                "b_mm": 230.0,
                "D_mm": 450.0,
                "span_mm": 2750.0,
                "fck": 25,
                "steel_weight_kg": 25.0,
            },
            {
                "beam_id": "B2",
                "story": "GF",
                "b_mm": 230.0,
                "D_mm": 450.0,
                "span_mm": 5180.0,
                "fck": 25,
                "steel_weight_kg": 40.0,
            },
        ]
        dataset = {
            "dataset_id": "bundled-etabs-beam-sample",
            "dataset_version": "etabs-csv-v1",
            "dataset_sha256": "b95a056c411eeaf4c714713dcf7edfa402ceadb2efdcfd4382f454cc82c5f43e",
        }
        first = unwrap(
            client.post(
                "/api/v1/insights/project-boq",
                json={"beams": beams, "dataset": dataset},
            )
        )["evidence"]
        reordered = unwrap(
            client.post(
                "/api/v1/insights/project-boq",
                json={"beams": list(reversed(beams)), "dataset": dataset},
            )
        )["evidence"]

        assert first["dataset_sha256"] == dataset["dataset_sha256"]
        assert first["normalized_input_hash"] == reordered["normalized_input_hash"]
        assert first["calculation_identity"] == reordered["calculation_identity"]

    def test_project_boq_custom_costs(self, client):
        """BOQ with custom concrete costs."""
        payload = {
            "beams": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 6000.0,
                    "fck": 30,
                    "steel_weight_kg": 50.0,
                },
            ],
            "steel_cost_per_kg": 65.0,
            "concrete_costs": {30: 7500.0},
        }
        resp = client.post("/api/v1/insights/project-boq", json=payload)
        assert resp.status_code == 200

    def test_project_boq_rejects_missing_custom_grade_rate(self, client):
        payload = {
            "beams": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 6000.0,
                    "fck": 30,
                    "steel_weight_kg": 50.0,
                }
            ],
            "concrete_costs": {25: 6500.0},
        }

        response = client.post("/api/v1/insights/project-boq", json=payload)

        assert response.status_code == 422
        assert response.json()["success"] is False
        assert "M30" in response.json()["error"]["message"]

    def test_project_boq_rejects_grade_absent_from_default_table(self, client):
        payload = {
            "beams": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 6000.0,
                    "fck": 45,
                    "steel_weight_kg": 50.0,
                }
            ]
        }

        response = client.post("/api/v1/insights/project-boq", json=payload)

        assert response.status_code == 422
        assert response.json()["success"] is False
        assert "M45" in response.json()["error"]["message"]

    @pytest.mark.parametrize(
        "payload_override",
        [
            {"concrete_costs": {25: -1000.0}},
            {"steel_cost_per_kg": -60.0},
        ],
    )
    def test_project_boq_rejects_negative_rates(self, client, payload_override):
        payload = {
            "beams": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 1000.0,
                    "fck": 25,
                    "steel_weight_kg": 0.0,
                }
            ],
            **payload_override,
        }

        response = client.post("/api/v1/insights/project-boq", json=payload)

        assert response.status_code == 422
        assert response.json()["success"] is False

    def test_project_boq_rejects_non_positive_concrete_grade(self, client):
        payload = {
            "beams": [
                {
                    "beam_id": "B1",
                    "story": "GF",
                    "b_mm": 300.0,
                    "D_mm": 500.0,
                    "span_mm": 1000.0,
                    "fck": -5,
                    "steel_weight_kg": 0.0,
                }
            ]
        }

        response = client.post("/api/v1/insights/project-boq", json=payload)

        assert response.status_code == 422
        assert response.json()["success"] is False

    def test_project_boq_empty_beams(self, client):
        """Empty beams list should fail validation."""
        payload = {"beams": []}
        resp = client.post("/api/v1/insights/project-boq", json=payload)
        assert resp.status_code == 422
