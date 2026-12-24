# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Tests for the calculation_report module (TASK-277).

Tests cover:
- ProjectInfo creation and defaults
- InputSection and ResultSection data classes
- CalculationReport creation and serialization
- HTML, JSON, and Markdown export
- Report generation convenience function
"""

from __future__ import annotations

import json
import math
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from structural_lib import api
from structural_lib.core.data_types import DesignSectionType, ShearResult
from structural_lib.design.is456 import beam
from structural_lib.reports import generate_html_report
from structural_lib.services.api_results import DesignAndDetailResult
from structural_lib.services.calculation_report import (
    CalculationReport,
    InputSection,
    ProjectInfo,
    ResultSection,
    _format_number,
    generate_calculation_report,
)

# =============================================================================
# Test Fixture Dataclasses (replaces MagicMock — TE-3)
# =============================================================================


@dataclass
class _FlexureFixture:
    """Explicit fixture for flexure results — replaces MagicMock (TE-3)."""

    Ast_required: float
    section_type: DesignSectionType = DesignSectionType.UNDER_REINFORCED
    pt_provided: float = 0.0


@dataclass
class _DesignFixture:
    """Explicit fixture for design (ComplianceCaseResult-like) objects."""

    flexure: _FlexureFixture
    shear: ShearResult
    Vu_kn: float


# =============================================================================
# Fixtures
# =============================================================================


def _design_for_report(fy_nmm2, mu_knm, vu_kn, primary_tension_face=None):
    return beam.design(
        beam.input(
            member_id="QA-B1",
            case_id="QA-ULS",
            story="L1",
            span_mm=5000,
            b_mm=230,
            D_mm=450,
            d_mm=386,
            d_dash_mm=47,
            fck_nmm2=25,
            fy_nmm2=fy_nmm2,
            fy_transverse_nmm2=415,
            mu_knm=mu_knm,
            vu_kn=vu_kn,
            primary_tension_face=primary_tension_face,
            asv_mm2=2 * math.pi * 10**2 / 4,
            ast_mm2_for_shear=1130.973355,
        )
    )


@pytest.mark.parametrize("fy_nmm2, ratio", [(415, 805 / 1680), (500, 805 / 1765)])
@pytest.mark.parametrize("mu_knm", [100, 200])
def test_detailed_flexure_report_projects_the_calculated_branch(fy_nmm2, ratio, mu_knm):
    pytest.importorskip("jinja2")
    result = _design_for_report(fy_nmm2, mu_knm, 93.75)
    core = result.calculation.flexure
    report = generate_calculation_report(result)
    flexure = report.to_dict()["results"]["flexure"]
    assert flexure["xu_lim_ratio"] == pytest.approx(ratio)
    assert flexure["mu_lim_knm"] == pytest.approx(core.Mu_lim)
    assert flexure["asc_required"] == pytest.approx(core.Asc_required)
    above_limit = mu_knm > core.Mu_lim
    assert (flexure["asc_required"] > 0) is above_limit
    if (fy_nmm2, mu_knm) == (500, 200):
        assert flexure["mu_lim_knm"] == pytest.approx(113.722121701, abs=1e-6)
        assert flexure["asc_required"] == pytest.approx(647.029827857, abs=1e-6)

    html = generate_html_report(result, template="detailed")
    summary = html.split('id="checked-summary">', 1)[1].split("</section>", 1)[0]
    trace = html.split('id="flexure">', 1)[1].split("</section>", 1)[0]
    assert "230 × 450 mm" in summary and "d = 386 mm" in summary
    assert "QA-ULS" in summary and f"{mu_knm:.2f} kN·m" in summary
    assert "Governing check" in summary and "Not supplied." in summary
    assert f"x<sub>u,lim</sub>/d = {ratio:.3f}" in trace
    assert f"M<sub>u,lim</sub> = {core.Mu_lim:.2f} kN·m" in trace
    assert f"A<sub>sc,required</sub> = {core.Asc_required:.2f} mm²" in trace
    assert ("Compression reinforcement required" in trace) is above_limit
    assert ("Singly reinforced</strong>" in trace) is not above_limit
    assert "OVER_REINFORCED" not in trace
    assert "Required compression steel" in report.to_html()


@pytest.mark.parametrize("primary_tension_face", ["TOP", "BOTTOM", None])
def test_detailed_flexure_report_preserves_the_supplied_tension_face(
    primary_tension_face,
):
    pytest.importorskip("jinja2")
    result = _design_for_report(415, 100, 93.75, primary_tension_face)
    report = generate_calculation_report(result)
    assert (
        report.to_dict()["results"]["flexure"]["primary_tension_face"]
        == primary_tension_face
    )

    html = generate_html_report(result, template="detailed")
    trace = html.split('id="flexure">', 1)[1].split("</section>", 1)[0]
    assert "Primary tension face" in trace
    assert f"<strong>{primary_tension_face or 'Unavailable'}</strong>" in trace


@pytest.mark.parametrize("vu_kn, required_kn", [(93.75, 31.26442632), (30, 0)])
def test_shear_report_distinguishes_required_force_from_proposed_links(
    tmp_path, vu_kn, required_kn
):
    result = _design_for_report(415, 117.1875, vu_kn)
    report = generate_calculation_report(result)
    shear = report.to_dict()["results"]["shear"]
    assert shear["vus_required_kn"] == pytest.approx(required_kn, abs=1e-6)
    assert shear["spacing"] == 275
    assert shear["proposed_link_capacity_kn"] == pytest.approx(79.6052726)
    assert shear["proposed_link_basis"] == {
        "leg_area_mm2": pytest.approx(157.079633),
        "fy_nmm2": 415,
        "design_fy_nmm2": 415,
        "d_mm": 386,
        "pitch_mm": 275,
    }
    for output in (
        report.to_html(),
        report.export_markdown(tmp_path / "report.md").read_text(),
    ):
        assert "Required stirrup contribution" in output
        assert "Proposed link capacity at recommended pitch" in output
        assert "79.61" in output
        assert "Stirrup Capacity" not in output


@pytest.fixture
def sample_project_info() -> dict[str, str]:
    """Sample project information."""
    return {
        "project_name": "Tower A Design",
        "project_number": "PRJ-2026-001",
        "client_name": "ABC Builders",
        "engineer_name": "John Doe",
        "checker_name": "Jane Smith",
        "revision": "B",
    }


@pytest.fixture
def sample_input_section() -> InputSection:
    """Sample input section with geometry and materials."""
    return InputSection(
        geometry={
            "beam_id": "B1",
            "story": "GF",
            "b_mm": 300,
            "D_mm": 500,
            "d_mm": 460,
            "span_mm": 6000,
            "cover_mm": 40,
        },
        materials={"fck_nmm2": 25, "fy_nmm2": 500},
        loads=[{"case": "DL+LL", "mu_knm": 150, "vu_kn": 100}],
        detailing={"stirrup_dia_mm": 8, "spacing_mm": 150},
    )


@pytest.fixture
def sample_result_section() -> ResultSection:
    """Sample result section with flexure and shear."""
    return ResultSection(
        flexure={
            "ast_required": 942.48,
            "ast_provided": 1017.88,
            "beam_type": "singly reinforced",
        },
        shear={
            "Vu_kn": 100,
            "tau_v": 1.45,
            "tau_c": 0.36,
            "tau_c_max": 2.8,
            "Vus": 50,
            "spacing": 150,
            "is_safe": True,
        },
        serviceability={"deflection_ratio": 0.85, "crack_width_mm": 0.25},
        detailing={"main_bars": "3-20φ", "stirrups": "8φ@150 c/c"},
        summary={"is_ok": True, "summary": "Design satisfies all IS 456 requirements."},
    )


@pytest.fixture
def mock_design_result(
    sample_input_section, sample_result_section
) -> DesignAndDetailResult:
    """Design result with real objects — no MagicMock (TE-3)."""
    flexure = _FlexureFixture(Ast_required=942.48)
    shear = ShearResult(
        tau_v=1.45,
        tau_c=0.36,
        tau_c_max=2.8,
        Vus=50.0,
        spacing=150.0,
        is_safe=True,
    )
    design = _DesignFixture(flexure=flexure, shear=shear, Vu_kn=100.0)

    return DesignAndDetailResult(
        beam_id="B1",
        story="GF",
        design=design,
        detailing=None,
        geometry=sample_input_section.geometry,
        materials=sample_input_section.materials,
        is_ok=True,
    )


@pytest.fixture
def combined_report_source():
    return api.design_and_detail_beam_is456(
        units="IS456",
        beam_id="B1",
        story="GF",
        span_mm=6000,
        b_mm=300,
        D_mm=500,
        d_mm=444,
        cover_mm=40,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=150,
        vu_kn=100,
    )


@pytest.mark.parametrize("output_format", ["json", "html", "markdown"])
def test_public_report_exports_actual_steel(
    combined_report_source, output_format, tmp_path
):
    result = combined_report_source
    assert result.is_ok is True
    path = tmp_path / "reports" / f"beam.{output_format}"
    report = api.generate_calculation_report(
        result, output_path=path, output_format=output_format
    )
    content = path.read_text(encoding="utf-8")
    assert report.report_id in content
    retained_flexure = {
        "ast_required": pytest.approx(900.5667160811244),
        "ast_provided": None,
        "section_type": "UNDER_REINFORCED",
        "is_safe": True,
        "beam_type": None,
    }
    assert {name: report.results.flexure[name] for name in retained_flexure} == (
        retained_flexure
    )
    assert report.results.shear["Vu_kn"] == result.design.Vu_kn
    assert report.results.shear["spacing"] == result.design.shear.spacing
    assert report.results.detailing["status"] == "available"
    assert report.results.detailing["is_valid"] is True
    for face in ("top", "bottom"):
        arrangements = getattr(result.detailing, f"{face}_bars")
        rows = report.results.detailing[f"{face}_bars"]
        assert [row["zone"] for row in rows] == ["start", "mid", "end"]
        for row, bar in zip(rows, arrangements, strict=True):
            assert row["count"] == bar.count
            assert row["diameter_mm"] == bar.diameter
            assert row["area_provided_mm2"] == bar.area_provided
            assert row["spacing_mm"] == bar.spacing
            assert row["layers"] == bar.layers
    if output_format == "json":
        assert json.loads(content) == report.to_dict()
        return
    assert "Required tension steel" in content
    assert "900.57" in content
    assert "Singly reinforced" in content
    assert "Area provided (mm²)" in content
    for zone in ("start", "mid", "end"):
        for cells in (
            ("Top", zone, 2, 12, 226, 192, 1),
            ("Bottom", zone, 5, 16, 1005, 47, 1),
        ):
            if output_format == "html":
                assert "".join(f"<td>{cell}</td>" for cell in cells) in content
            else:
                assert "| " + " | ".join(str(cell) for cell in cells) + " |" in content


@pytest.mark.parametrize("output_format", ["json", "html", "markdown"])
def test_public_design_only_report_explains_absent_detailing(output_format, tmp_path):
    result = api.design_beam_is456(
        units="IS456",
        b_mm=300,
        D_mm=500,
        d_mm=444,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=150,
        vu_kn=100,
    )
    path = tmp_path / f"design.{output_format}"
    report = api.generate_calculation_report(
        result, output_path=path, output_format=output_format
    )
    content = path.read_text(encoding="utf-8")
    assert report.results.flexure["ast_required"] == result.flexure.Ast_required
    assert report.results.flexure["pt_provided"] == result.flexure.pt_provided
    assert report.results.flexure["ast_provided"] is None
    assert report.results.summary["is_ok"] is True
    assert report.results.detailing == {
        "status": "unavailable",
        "reason": "design_only",
    }
    if output_format == "json":
        assert json.loads(content) == report.to_dict()
    else:
        assert (
            "Bar layout unavailable. This result contains design checks only."
            in content
        )
        assert "PASS" in content


def test_combined_report_without_detailing(combined_report_source, tmp_path):
    result = replace(combined_report_source, detailing=None)
    report = api.generate_calculation_report(result)
    assert report.results.detailing == {
        "status": "unavailable",
        "reason": "missing_detailing",
    }
    assert report.results.flexure["ast_provided"] is None
    for path in (
        report.export_html(tmp_path / "beam.html"),
        report.export_markdown(tmp_path / "beam.md"),
    ):
        assert "The combined result has no detailing record." in path.read_text(
            encoding="utf-8"
        )


def test_partial_invalid_detailing_keeps_distinct_zone_rows(
    combined_report_source, tmp_path
):
    result = combined_report_source
    start = result.detailing.top_bars[0]
    middle = replace(start, count=1, area_provided=113, spacing=0)
    detail = replace(result.detailing, top_bars=[start, middle], is_valid=False)
    report = api.generate_calculation_report(
        replace(result, detailing=detail, is_ok=False)
    )
    parsed = json.loads(report.to_json())["results"]
    assert parsed["detailing"]["is_valid"] is False
    assert parsed["summary"]["is_ok"] is False
    assert [
        (r["zone"], r["area_provided_mm2"]) for r in parsed["detailing"]["top_bars"]
    ] == [("start", 226), ("mid", 113)]
    markdown = report.export_markdown(tmp_path / "beam.md").read_text(encoding="utf-8")
    assert "| Top | mid | 1 | 12 | 113 | 0 | 1 |" in markdown
    assert (
        "Recorded detailing is invalid. Bar rows unavailable for Top end." in markdown
    )
    assert "FAIL" in markdown


def test_direct_legacy_report_still_renders_scalar(sample_result_section, tmp_path):
    report = CalculationReport(
        report_id="legacy",
        project_info=ProjectInfo(),
        beam_id="B1",
        story="GF",
        inputs=InputSection(),
        results=sample_result_section,
    )
    for path in (
        report.export_html(tmp_path / "beam.html"),
        report.export_markdown(tmp_path / "beam.md"),
    ):
        content = path.read_text(encoding="utf-8")
        assert "1017.88" in content
        assert "singly reinforced" in content


# =============================================================================
# Test ProjectInfo
# =============================================================================


class TestProjectInfo:
    """Tests for ProjectInfo dataclass."""

    def test_default_values(self):
        """Test ProjectInfo with default values."""
        info = ProjectInfo()
        assert info.project_name == "Untitled Project"
        assert info.project_number == ""
        assert info.revision == "A"
        assert info.date != ""  # Auto-set to current date

    def test_custom_values(self, sample_project_info):
        """Test ProjectInfo with custom values."""
        info = ProjectInfo(**sample_project_info)
        assert info.project_name == "Tower A Design"
        assert info.project_number == "PRJ-2026-001"
        assert info.client_name == "ABC Builders"
        assert info.engineer_name == "John Doe"
        assert info.checker_name == "Jane Smith"
        assert info.revision == "B"

    def test_date_auto_set(self):
        """Test that date is auto-set if not provided."""
        info = ProjectInfo(project_name="Test")
        assert len(info.date) == 10  # YYYY-MM-DD format
        assert "-" in info.date

    def test_date_preserved(self):
        """Test that provided date is preserved."""
        info = ProjectInfo(project_name="Test", date="2026-01-15")
        assert info.date == "2026-01-15"


# =============================================================================
# Test InputSection
# =============================================================================


class TestInputSection:
    """Tests for InputSection dataclass."""

    def test_default_empty(self):
        """Test InputSection with default empty values."""
        section = InputSection()
        assert section.geometry == {}
        assert section.materials == {}
        assert section.loads == []
        assert section.detailing == {}

    def test_populated_section(self, sample_input_section):
        """Test fully populated InputSection."""
        assert sample_input_section.geometry["b_mm"] == 300
        assert sample_input_section.materials["fck_nmm2"] == 25
        assert len(sample_input_section.loads) == 1
        assert sample_input_section.detailing["stirrup_dia_mm"] == 8


# =============================================================================
# Test ResultSection
# =============================================================================


class TestResultSection:
    """Tests for ResultSection dataclass."""

    def test_default_empty(self):
        """Test ResultSection with default empty values."""
        section = ResultSection()
        assert section.flexure == {}
        assert section.shear == {}
        assert section.serviceability == {}
        assert section.detailing == {}
        assert section.summary == {}

    def test_populated_section(self, sample_result_section):
        """Test fully populated ResultSection."""
        assert sample_result_section.flexure["ast_required"] == 942.48
        assert sample_result_section.shear["Vu_kn"] == 100
        assert sample_result_section.shear["is_safe"] is True
        assert sample_result_section.summary["is_ok"] is True


# =============================================================================
# Test CalculationReport
# =============================================================================


class TestCalculationReport:
    """Tests for CalculationReport class."""

    def test_basic_creation(self):
        """Test creating a basic report."""
        report = CalculationReport(
            report_id="CALC-B1-GF-001",
            project_info=ProjectInfo(),
            beam_id="B1",
            story="GF",
            inputs=InputSection(),
            results=ResultSection(),
        )
        assert report.report_id == "CALC-B1-GF-001"
        assert report.beam_id == "B1"
        assert report.story == "GF"
        assert report.generated_at != ""

    def test_from_design_result(self, mock_design_result, sample_project_info):
        """Test creating report from design result."""
        report = CalculationReport.from_design_result(
            result=mock_design_result,
            beam_id="B2",
            story="1F",
            project_info=sample_project_info,
        )
        assert "B2" in report.report_id
        assert report.beam_id == "B2"
        assert report.story == "1F"
        assert report.project_info.project_name == "Tower A Design"

    def test_from_design_result_extracts_geometry(self, mock_design_result):
        """Test that geometry is correctly extracted."""
        report = CalculationReport.from_design_result(
            result=mock_design_result, beam_id="B1"
        )
        assert report.inputs.geometry["b_mm"] == 300
        assert report.inputs.geometry["D_mm"] == 500
        assert report.inputs.geometry["d_mm"] == 460

    def test_from_design_result_extracts_flexure(self, mock_design_result):
        """Test that flexure results are correctly extracted."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        assert report.results.flexure["ast_required"] == 942.48
        assert report.results.flexure["ast_provided"] is None
        assert report.results.flexure["section_type"] == "UNDER_REINFORCED"

    def test_from_design_result_extracts_shear(self, mock_design_result):
        """Test that shear results are correctly extracted."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        assert report.results.shear["Vu_kn"] == 100.0
        assert report.results.shear["tau_v"] == 1.45
        assert report.results.shear["tau_c"] == 0.36
        assert report.results.shear["is_safe"] is True

    def test_to_dict(self, mock_design_result, sample_project_info):
        """Test serializing report to dictionary."""
        report = CalculationReport.from_design_result(
            result=mock_design_result, project_info=sample_project_info
        )
        data = report.to_dict()

        assert "report_id" in data
        assert "generated_at" in data
        assert "project_info" in data
        assert data["project_info"]["project_name"] == "Tower A Design"
        assert "inputs" in data
        assert "results" in data

    def test_to_json(self, mock_design_result):
        """Test serializing report to JSON."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        json_str = report.to_json()

        # Should be valid JSON
        parsed = json.loads(json_str)
        assert "report_id" in parsed
        assert "beam_id" in parsed

    def test_code_references_and_notes(self, mock_design_result):
        """Test adding code references and notes."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        report.code_references = [
            "IS 456:2000 Cl. 26.5.1.1",
            "IS 456:2000 Cl. 40.4",
        ]
        report.notes = ["Assumed seismic zone III", "Clear span used for calculations"]

        data = report.to_dict()
        assert len(data["code_references"]) == 2
        assert len(data["notes"]) == 2

    def test_verification_hash(self, mock_design_result):
        """Test adding verification hash."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        report.verification_hash = "abc123def456" * 4  # 48 char hash

        data = report.to_dict()
        assert len(data["verification_hash"]) > 0


# =============================================================================
# Test Export Functions
# =============================================================================


class TestExportFunctions:
    """Tests for report export functions."""

    def test_export_json(self, mock_design_result):
        """Test exporting report to JSON file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(result=mock_design_result)
            path = Path(tmpdir) / "test_report.json"
            result_path = report.export_json(path)

            assert result_path.exists()
            assert result_path.suffix == ".json"

            # Verify content
            with open(result_path) as f:
                data = json.load(f)
            assert "report_id" in data
            assert "beam_id" in data

    def test_export_json_creates_directories(self, mock_design_result):
        """Test that export creates parent directories."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(result=mock_design_result)
            path = Path(tmpdir) / "subdir" / "nested" / "report.json"
            result_path = report.export_json(path)

            assert result_path.exists()
            assert result_path.parent.exists()

    def test_export_html(self, mock_design_result, sample_project_info):
        """Test exporting report to HTML file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(
                result=mock_design_result, project_info=sample_project_info
            )
            path = Path(tmpdir) / "test_report.html"
            result_path = report.export_html(path)

            assert result_path.exists()
            assert result_path.suffix == ".html"

            content = result_path.read_text()
            assert "<!DOCTYPE html>" in content
            assert "Tower A Design" in content
            assert "B1" in content
            assert "IS 456:2000" in content

    def test_export_html_contains_structure(self, mock_design_result):
        """Test that HTML contains expected structure."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(result=mock_design_result)
            path = Path(tmpdir) / "report.html"
            report.export_html(path)

            content = path.read_text()
            # Check for major sections
            assert "<style>" in content
            assert "Input Data" in content
            assert "Design Results" in content
            assert "Flexure" in content
            assert "Shear" in content
            assert "DESIGN STATUS" in content

    def test_export_html_status_pass(self, mock_design_result):
        """Test that PASS status is shown correctly."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(result=mock_design_result)
            path = Path(tmpdir) / "report.html"
            report.export_html(path)

            content = path.read_text()
            assert "PASS" in content
            assert "status-pass" in content

    def test_export_html_status_fail(self, mock_design_result):
        """Test that FAIL status is shown correctly."""
        mock_design_result.is_ok = False

        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(result=mock_design_result)
            path = Path(tmpdir) / "report.html"
            report.export_html(path)

            content = path.read_text()
            assert "FAIL" in content
            assert "status-fail" in content

    def test_export_html_unsafe_shear_overrides_summary_pass(self, mock_design_result):
        """Section safety is authoritative over a stale overall PASS."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        report.results.shear["is_safe"] = False
        report.results.summary["is_ok"] = True

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.html"
            report.export_html(path)

            content = path.read_text()
            assert 'Shear Check</td><td class="status-fail">FAIL' in content
            assert 'DESIGN STATUS: <span class="status-fail">FAIL' in content

    def test_export_html_missing_shear_status_is_not_evaluated(
        self, mock_design_result
    ):
        """A missing required shear status cannot render as PASS."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        report.results.shear.pop("is_safe")
        report.results.summary["is_ok"] = True

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.html"
            report.export_html(path)

            content = path.read_text()
            assert 'Shear Check</td><td class="status-fail">NOT EVALUATED' in content
            assert 'DESIGN STATUS: <span class="status-fail">NOT EVALUATED' in content

    def test_export_markdown(self, mock_design_result, sample_project_info):
        """Test exporting report to Markdown file."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(
                result=mock_design_result, project_info=sample_project_info
            )
            path = Path(tmpdir) / "test_report.md"
            result_path = report.export_markdown(path)

            assert result_path.exists()
            assert result_path.suffix == ".md"

            content = result_path.read_text(encoding="utf-8")
            assert "# Calculation Report:" in content
            assert "Tower A Design" in content
            assert "## 1. Input Data" in content
            assert "## 2. Design Results" in content
            assert "✅ PASS" in content

    def test_export_markdown_tables(self, mock_design_result):
        """Test that Markdown contains proper tables."""
        with tempfile.TemporaryDirectory() as tmpdir:
            report = CalculationReport.from_design_result(result=mock_design_result)
            path = Path(tmpdir) / "report.md"
            report.export_markdown(path)

            content = path.read_text()
            # Check for table structure
            assert "| Parameter | Value | Units |" in content
            assert "|-----------|-------|-------|" in content


# =============================================================================
# Test Convenience Function
# =============================================================================


class TestGenerateCalculationReport:
    """Tests for the generate_calculation_report convenience function."""

    def test_basic_generation(self, mock_design_result):
        """Test basic report generation without export."""
        report = generate_calculation_report(
            result=mock_design_result, beam_id="B1", story="GF"
        )
        assert isinstance(report, CalculationReport)
        assert report.beam_id == "B1"
        assert report.story == "GF"

    def test_with_project_info(self, mock_design_result, sample_project_info):
        """Test generation with project info."""
        report = generate_calculation_report(
            result=mock_design_result, project_info=sample_project_info
        )
        assert report.project_info.project_name == "Tower A Design"

    def test_with_html_export(self, mock_design_result):
        """Test generation with HTML export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.html"
            report = generate_calculation_report(
                result=mock_design_result,
                output_path=path,
                output_format="html",
            )
            assert path.exists()
            assert report is not None

    def test_with_json_export(self, mock_design_result):
        """Test generation with JSON export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.json"
            _report = generate_calculation_report(
                result=mock_design_result,
                output_path=path,
                output_format="json",
            )
            assert path.exists()

    def test_with_markdown_export(self, mock_design_result):
        """Test generation with Markdown export."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.md"
            _report = generate_calculation_report(
                result=mock_design_result,
                output_path=path,
                output_format="markdown",
            )
            assert path.exists()

    def test_invalid_format(self, mock_design_result):
        """Test that invalid format raises error."""
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.txt"
            with pytest.raises(ValueError, match="Unknown format"):
                generate_calculation_report(
                    result=mock_design_result,
                    output_path=path,
                    output_format="txt",
                )


# =============================================================================
# Test Helper Functions
# =============================================================================


class TestFormatNumber:
    """Tests for the _format_number helper."""

    def test_none_returns_na(self):
        """Test that None returns 'N/A'."""
        assert _format_number(None) == "N/A"

    def test_integer_no_decimals(self):
        """Test that whole numbers have no decimals."""
        assert _format_number(100) == "100"
        assert _format_number(100.0) == "100"

    def test_decimal_two_places(self):
        """Test that decimals are formatted to 2 places."""
        assert _format_number(123.456) == "123.46"
        assert _format_number(0.1) == "0.10"

    def test_string_passthrough(self):
        """Test that strings are passed through."""
        assert _format_number("N/A") == "N/A"
        assert _format_number("text") == "text"


# =============================================================================
# Test Edge Cases
# =============================================================================


class TestEdgeCases:
    """Tests for edge cases and error handling."""

    def test_empty_result(self):
        """Test handling of minimal/empty result."""
        flexure = _FlexureFixture(Ast_required=0)
        shear = ShearResult(
            tau_v=0.0,
            tau_c=0.0,
            tau_c_max=0.0,
            Vus=0.0,
            spacing=0.0,
            is_safe=True,
        )
        design = _DesignFixture(flexure=flexure, shear=shear, Vu_kn=0.0)
        result = DesignAndDetailResult(
            beam_id="B1",
            story="GF",
            design=design,
            detailing=None,
            geometry={},
            materials={},
            is_ok=True,
        )

        report = CalculationReport.from_design_result(result=result)
        # Should not raise
        json_str = report.to_json()
        assert json_str is not None

    def test_result_without_design(self):
        """Test handling of compliance result (without .design)."""

        @dataclass
        class MockFlexure:
            Ast_required: float = 500.0
            pt_provided: float = 0.5

        @dataclass
        class MockShear:
            spacing: float = 150.0
            is_safe: bool = True

        @dataclass
        class MockResult:
            flexure: MockFlexure
            shear: MockShear
            is_ok: bool = True

        result = MockResult(
            flexure=MockFlexure(),
            shear=MockShear(),
            is_ok=True,
        )

        # Should handle this case
        report = CalculationReport.from_design_result(result=result)
        assert report.results.flexure["ast_required"] == 500.0

    def test_special_characters_escaped_in_html(self, mock_design_result):
        """Test that special characters are escaped in HTML."""
        report = CalculationReport.from_design_result(
            result=mock_design_result,
            project_info={"project_name": "<script>alert('XSS')</script>"},
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "report.html"
            report.export_html(path)

            content = path.read_text()
            # Should be escaped
            assert "<script>" not in content
            assert "&lt;script&gt;" in content

    def test_verification_hash_in_exports(self, mock_design_result):
        """Test that verification hash appears in exports."""
        report = CalculationReport.from_design_result(result=mock_design_result)
        report.verification_hash = "a" * 64

        with tempfile.TemporaryDirectory() as tmpdir:
            # HTML
            html_path = Path(tmpdir) / "report.html"
            report.export_html(html_path)
            assert "aaaa" in html_path.read_text()

            # Markdown
            md_path = Path(tmpdir) / "report.md"
            report.export_markdown(md_path)
            assert "aaaa" in md_path.read_text()


# =============================================================================
# Test with Real Objects
# =============================================================================


class TestWithRealObjects:
    """Tests using real dataclass objects instead of MagicMock."""

    def test_from_design_result_real_shear(self):
        """Verify from_design_result works with real dataclass objects."""
        flexure = _FlexureFixture(Ast_required=942.48)
        shear = ShearResult(
            tau_v=1.45,
            tau_c=0.36,
            tau_c_max=2.8,
            Vus=50.0,
            spacing=150.0,
            is_safe=True,
        )
        design = _DesignFixture(flexure=flexure, shear=shear, Vu_kn=100.0)
        result = DesignAndDetailResult(
            beam_id="B1",
            story="GF",
            design=design,
            detailing=None,
            geometry={
                "b_mm": 300,
                "D_mm": 500,
                "d_mm": 460,
                "span_mm": 6000,
                "cover_mm": 40,
            },
            materials={"fck_nmm2": 25, "fy_nmm2": 500},
            is_ok=True,
        )

        report = CalculationReport.from_design_result(result=result, beam_id="B1")

        # Verify shear extraction uses real fields
        assert report.results.shear["Vu_kn"] == 100.0
        assert report.results.shear["tau_v"] == 1.45
        assert report.results.shear["tau_c"] == 0.36
        assert report.results.shear["tau_c_max"] == 2.8
        assert report.results.shear["Vus"] == 50.0
        assert report.results.shear["spacing"] == 150.0
        assert report.results.shear["is_safe"] is True

        # Verify flexure extraction
        assert report.results.flexure["ast_required"] == 942.48
