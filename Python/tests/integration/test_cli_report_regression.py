"""CLI regression tests for report/critical commands (fixture-based)."""

from __future__ import annotations

import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path

import pytest

# Path to tests/fixtures/ (two levels up from tests/integration/)
FIXTURES = Path(__file__).parent.parent / "fixtures"
REPORT_FIXTURES = FIXTURES / "report"
CLI_FIXTURES = FIXTURES / "cli"


def _run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def test_cli_report_from_design_results(tmp_path: Path) -> None:
    design_results = REPORT_FIXTURES / "design_results_1.json"
    out_html = tmp_path / "report.html"

    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "report",
            str(design_results),
            "--format",
            "html",
            "-o",
            str(out_html),
            "--batch-threshold",
            "80",
        ]
    )

    expected = (REPORT_FIXTURES / "report_single_1.html").read_text(encoding="utf-8")
    assert out_html.read_text(encoding="utf-8") == expected


def test_cli_report_keeps_colliding_batch_and_inline_beam_targets_distinct(
    tmp_path: Path,
) -> None:
    """Distinct same-story beam IDs must not overwrite generated report targets."""
    source = REPORT_FIXTURES / "design_results_1.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    template = payload["beams"][0]
    payload["beams"] = []
    for beam_id, mu_knm in (("B 1", 110), ("B_1", 120), ("B_1-2", 130)):
        beam = deepcopy(template)
        beam["beam_id"] = beam_id
        beam["loads"]["mu_knm"] = mu_knm
        payload["beams"].append(beam)
    payload["summary"] = {"total_beams": 3, "passed": 3, "failed": 0}

    design_results = tmp_path / "colliding-beams.json"
    design_results.write_text(json.dumps(payload), encoding="utf-8")
    package_dir = tmp_path / "package"
    inline_report = tmp_path / "inline.html"

    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "report",
            str(design_results),
            "--format",
            "html",
            "-o",
            str(package_dir),
            "--batch-threshold",
            "3",
        ]
    )
    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "report",
            str(design_results),
            "--format",
            "html",
            "-o",
            str(inline_report),
            "--batch-threshold",
            "4",
        ]
    )

    expected_slugs = ("G_B_1", "G_B_1-2", "G_B_1-2-2")
    package_index = (package_dir / "index.html").read_text(encoding="utf-8")
    assert {f"{slug}.html" for slug in expected_slugs} == {
        path.name for path in (package_dir / "beams").glob("*.html")
    }
    for slug, beam_id in zip(expected_slugs, ("B 1", "B_1", "B_1-2"), strict=True):
        assert f'href="beams/{slug}.html">G/{beam_id}</a>' in package_index
        detail = (package_dir / "beams" / f"{slug}.html").read_text(encoding="utf-8")
        assert f"<title>Beam Design Report - G/{beam_id}</title>" in detail

    inline_html = inline_report.read_text(encoding="utf-8")
    for slug in expected_slugs:
        assert inline_html.count(f'href="#beam-{slug}"') == 1
        assert inline_html.count(f'id="beam-{slug}"') == 1


@pytest.mark.parametrize("output_format", ("html", "json"))
@pytest.mark.parametrize(
    ("payload", "message"),
    (
        ({}, "Design results missing 'beams' array"),
        (
            {"beams": []},
            "Design results contain no beams. "
            "Run 'python -m structural_lib design' with at least one beam.",
        ),
    ),
)
def test_cli_report_refuses_missing_or_empty_beams(
    tmp_path: Path, output_format: str, payload: dict, message: str
) -> None:
    source = tmp_path / "design.json"
    source.write_text(json.dumps(payload), encoding="utf-8")
    fresh = tmp_path / "new" / f"report.{output_format}"
    existing = tmp_path / f"existing.{output_format}"
    previous = b"previous report contents\n"
    existing.write_bytes(previous)

    for output in (fresh, existing):
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "structural_lib",
                "report",
                str(source),
                "--format",
                output_format,
                "-o",
                str(output),
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 1
        assert result.stdout == ""
        assert f"Error: {message}" in result.stderr
        assert "Report written" not in result.stderr

    assert not fresh.parent.exists()
    assert existing.read_bytes() == previous


def test_cli_critical_from_job_output(tmp_path: Path) -> None:
    historical = CLI_FIXTURES / "job_out_min"
    out_csv = tmp_path / "critical.csv"
    stale = subprocess.run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "critical",
            str(historical),
            "-o",
            str(out_csv),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert stale.returncode and "recalculated" in stale.stderr
    assert not out_csv.exists()
    job_out = tmp_path / "recalculated"
    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "job",
            str(historical / "inputs/job.json"),
            "-o",
            str(job_out),
        ]
    )

    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "critical",
            str(job_out),
            "--top",
            "1",
            "--format",
            "csv",
            "-o",
            str(out_csv),
        ]
    )

    # The old 0.6/0.4 summary was synthetic. Use the same action pair and
    # independent M25 / Fe500 section ratios (strain limit and Table 20).
    ratio = 805 / (1265 + 500)
    bending = 120e6 / (0.36 * 25 * 230 * ratio * 450**2 * (1 - 0.42 * ratio))
    shear = 80000 / (230 * 450 * 3.1)
    header = (
        (CLI_FIXTURES / "critical_top1.csv").read_text(encoding="utf-8").splitlines()[0]
    )
    assert out_csv.read_text(encoding="utf-8") == (
        f"{header}\nC1,{max(bending,shear):.4f},{bending:.4f},{shear:.4f},TRUE,cases[0]\n"
    )


def test_cli_report_and_critical_preserve_unavailable_overload_reason(
    tmp_path: Path,
) -> None:
    """A real overload stays FAIL with its core unavailable-ratio reason."""
    job = {
        "schema_version": 1,
        "job_id": "unavailable-utilization",
        "code": "IS456",
        "units": "IS456",
        "beam": {
            "b_mm": 300.0,
            "D_mm": 500.0,
            "d_mm": 457.0,
            "fck_nmm2": 25.0,
            "fy_nmm2": 500.0,
            "d_dash_mm": 50.0,
            "asv_mm2": 100.0,
        },
        "cases": [{"case_id": "OVERLOAD", "mu_knm": 2000.0, "vu_kn": 75.0}],
    }
    job_path = tmp_path / "overload-job.json"
    output_dir = tmp_path / "job-output"
    report_json = tmp_path / "report.json"
    report_html = tmp_path / "report.html"
    critical_csv = tmp_path / "critical.csv"
    critical_html = tmp_path / "critical.html"
    job_path.write_text(json.dumps(job), encoding="utf-8")

    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "job",
            str(job_path),
            "-o",
            str(output_dir),
        ]
    )
    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "report",
            str(output_dir),
            "--format",
            "json",
            "-o",
            str(report_json),
        ]
    )
    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "report",
            str(output_dir),
            "--format",
            "html",
            "-o",
            str(report_html),
        ]
    )
    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "critical",
            str(output_dir),
            "--format",
            "csv",
            "-o",
            str(critical_csv),
        ]
    )
    _run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "critical",
            str(output_dir),
            "--format",
            "html",
            "-o",
            str(critical_html),
        ]
    )

    def reject_nonfinite(value: str) -> None:
        raise AssertionError(f"Non-finite JSON constant: {value}")

    payload = json.loads(
        report_json.read_text(encoding="utf-8"), parse_constant=reject_nonfinite
    )
    marker = payload["unavailable_utilizations"]["governing_utilization"]
    assert payload["is_ok"] is False
    assert payload["governing_utilization"] is None
    assert marker["code"] == "UTILIZATION_NOT_EVALUATED"
    assert marker["reason"]

    report_rendered = report_html.read_text(encoding="utf-8")
    assert "Unavailable" in report_rendered
    assert marker["reason"] in report_rendered

    case_marker = payload["cases"][0]["unavailable_utilizations"][
        "governing_utilization"
    ]
    assert case_marker["code"] == "UTILIZATION_NOT_EVALUATED"
    assert case_marker["reason"]
    for rendered in (
        critical_csv.read_text(encoding="utf-8"),
        critical_html.read_text(encoding="utf-8"),
    ):
        assert "Unavailable" in rendered
        assert case_marker["reason"] in rendered
        assert "Infinity" not in rendered
        assert "NaN" not in rendered
