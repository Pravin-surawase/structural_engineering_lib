# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Report generation module for beam design results.

This module generates human-readable reports from job outputs.

Design constraints:
- Deterministic outputs (same input → same output)
- stdlib only (no external dependencies)
- Explicit error handling for missing/malformed inputs

Usage:
    from structural_lib import report

    # Load from job output folder
    data = report.load_report_data("./output/")

    # Generate JSON summary
    json_output = report.export_json(data)

    # Generate HTML report
    html_output = report.export_html(data)

    # Get critical set (sorted by utilization)
    critical = report.get_critical_set(data, top=10)
    csv_output = report.export_critical_csv(critical)
    html_table = report.export_critical_html(critical)
"""

from __future__ import annotations

import csv
import html
import io
import json
import math
import re
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from dataclasses import field as _field
from pathlib import Path
from typing import Any

from structural_lib.beam.semantics import semantic_hash
from structural_lib.codes.is13920 import beam as ductile
from structural_lib.core.data_types import BeamGeometry, DesignSectionType, LoadCase
from structural_lib.core.inputs import _unique_json_object
from structural_lib.core.result_contract import (
    OverallStatus,
    adapt_legacy_result_status,
)

from . import report_svg
from .job_runner import _assert_job_output_available, _calculate_job_report

# Utilization thresholds for scorecard warnings
UTILIZATION_WARNING_THRESHOLD = 0.9

_REPORT_CSS = """
/* Professional Structural Engineering Report Styles */
* { box-sizing: border-box; }

body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
    margin: 0;
    padding: 24px;
    font-size: 14px;
    line-height: 1.6;
    color: #2c3e50;
    background: #ffffff;
    max-width: 1100px;
    margin: 0 auto;
}

/* Print styles */
@media print {
    body { padding: 0; font-size: 12px; max-width: none; }
    .section, .beam-section { break-inside: avoid; }
}

/* Typography */
h1 {
    margin: 0 0 20px;
    font-size: 26px;
    font-weight: 700;
    color: #1a365d;
    border-bottom: 3px solid #3182ce;
    padding-bottom: 12px;
}

h2 {
    margin: 24px 0 16px;
    font-size: 18px;
    font-weight: 600;
    color: #2d3748;
    border-left: 4px solid #3182ce;
    padding-left: 12px;
    background: linear-gradient(90deg, #ebf8ff 0%, transparent 100%);
    padding: 8px 12px;
    margin-left: -12px;
}

/* Summary header */
.summary {
    background: linear-gradient(135deg, #f7fafc 0%, #edf2f7 100%);
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    padding: 20px;
    margin-bottom: 24px;
}

.summary p {
    margin: 6px 0;
    font-size: 14px;
}

.summary strong {
    color: #4a5568;
    min-width: 160px;
    display: inline-block;
}

/* Status badges */
.status-pass {
    color: #22543d;
    background: #c6f6d5;
    padding: 4px 12px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 13px;
}

.status-fail {
    color: #742a2a;
    background: #fed7d7;
    padding: 4px 12px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 13px;
}

.status-warn {
    color: #744210;
    background: #fefcbf;
    padding: 4px 12px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 13px;
}

/* Sections */
.section {
    margin: 24px 0;
    padding: 20px;
    background: #ffffff;
    border: 1px solid #e2e8f0;
    border-radius: 8px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.05);
}

.beam-section {
    margin-top: 32px;
    padding-top: 24px;
    border-top: 2px solid #e2e8f0;
}

/* Tables */
.index-table, .sanity-table, .scorecard-table, .units-table {
    border-collapse: collapse;
    width: 100%;
    max-width: 900px;
    font-size: 13px;
}

.index-table th, .index-table td,
.sanity-table th, .sanity-table td,
.scorecard-table th, .scorecard-table td,
.units-table th, .units-table td {
    padding: 10px 14px;
    text-align: left;
    border: 1px solid #e2e8f0;
}

.index-table th, .sanity-table th, .scorecard-table th, .units-table th {
    background: #2d3748;
    color: #ffffff;
    font-weight: 600;
    text-transform: uppercase;
    font-size: 11px;
    letter-spacing: 0.5px;
}

.index-table tr:nth-child(even),
.sanity-table tr:nth-child(even),
.scorecard-table tr:nth-child(even),
.units-table tr:nth-child(even) {
    background: #f7fafc;
}

.index-table tr:hover,
.sanity-table tr:hover,
.scorecard-table tr:hover,
.units-table tr:hover {
    background: #ebf8ff;
}

.index-table a {
    color: #3182ce;
    text-decoration: none;
    font-weight: 500;
}

.index-table a:hover {
    text-decoration: underline;
}

/* Status cells */
.sanity-ok, .scorecard-ok, .units-ok {
    background: #f0fff4 !important;
    color: #22543d;
}

.sanity-warn, .scorecard-warn, .units-warn {
    background: #fffbeb !important;
    color: #744210;
}

/* SVG container */
.svg-wrap {
    border: 1px solid #e2e8f0;
    border-radius: 6px;
    padding: 16px;
    display: inline-block;
    background: #fafafa;
}

.svg-legend {
    font-size: 12px;
    color: #718096;
    margin-top: 8px;
    font-style: italic;
}

.svg-legend span {
    margin-right: 16px;
}

/* Code reference styling */
.code-ref {
    background: #edf2f7;
    padding: 2px 8px;
    border-radius: 4px;
    font-family: "SF Mono", Monaco, "Consolas", monospace;
    font-size: 12px;
    color: #4a5568;
}

/* Footer */
.footer {
    margin-top: 40px;
    padding-top: 16px;
    border-top: 1px solid #e2e8f0;
    text-align: center;
    font-size: 12px;
    color: #a0aec0;
}

/* Keep a member's short status sections with its calculation tables in print. */
@media print {
    .section { padding: 12px 16px; margin: 16px 0; box-shadow: none; }
    .summary { padding: 12px 16px; }
    h2 { margin-top: 12px; margin-bottom: 12px; padding: 6px 10px; }
    .sanity-table th, .sanity-table td,
    .scorecard-table th, .scorecard-table td,
    .units-table th, .units-table td { padding: 5px 8px; }
}
"""


@dataclass(frozen=True)
class ReportSteelZone:
    """Required and provided steel from one serialized detailing zone."""

    name: str
    tension_required_mm2: float | None
    tension_provided_mm2: float | None
    compression_required_mm2: float | None
    compression_provided_mm2: float | None

    def to_dict(self) -> dict[str, float | None | str]:
        """Return the reviewable report representation for one zone."""
        return {
            "zone": self.name,
            "tension_required_mm2": self.tension_required_mm2,
            "tension_provided_mm2": self.tension_provided_mm2,
            "compression_required_mm2": self.compression_required_mm2,
            "compression_provided_mm2": self.compression_provided_mm2,
        }


@dataclass
class ReportData:
    """Container for report input data.

    Combines job spec (geometry/materials) with design results.
    """

    job_id: str
    code: str
    units: str
    beam: BeamGeometry
    cases: list[LoadCase]
    results: dict[str, Any]

    # Computed fields
    is_ok: bool = False
    governing_case_id: str = ""
    governing_utilization: float | None = None
    evidence: dict[str, Any] | None = None
    steel_zones: tuple[ReportSteelZone, ...] = ()
    result_envelope: dict[str, Any] | None = None
    detailing_status: str | None = None
    detailing_remarks: str = ""


@dataclass
class CriticalCase:
    """A single case entry for critical set output.

    Attributes:
        case_id: Load case identifier
        utilization: Governing ratio (0.0 to 1.0+), or None if unavailable
        flexure_util: Flexure utilization ratio
        shear_util: Shear utilization ratio
        is_ok: Whether design passes all checks
        json_path: Source path in results JSON for traceability
    """

    case_id: str
    utilization: float | None
    flexure_util: float | None
    shear_util: float | None
    is_ok: bool
    json_path: str = ""
    unavailable_utilizations: dict[str, Any] = _field(default_factory=dict)


@dataclass
class SanityCheck:
    """A single input sanity check result."""

    field: str
    value: float | None
    status: str
    message: str
    json_path: str


@dataclass
class ScorecardItem:
    """A single stability scorecard item."""

    check: str
    status: str
    message: str
    json_path: str


@dataclass
class UnitsAlert:
    """A single units sentinel alert."""

    field: str
    status: str
    message: str
    json_path: str


def load_report_data(
    output_dir: str | Path,
    *,
    job_path: str | Path | None = None,
    results_path: str | Path | None = None,
) -> ReportData:
    """Load report data from job output folder.

    Args:
        output_dir: Path to job output folder (e.g., "./output/")
        job_path: Override path to job.json (default: output_dir/inputs/job.json)
        results_path: Override path to design_results.json
                     (default: output_dir/design/design_results.json)

    Returns:
        ReportData with combined job spec and design results

    Raises:
        FileNotFoundError: If required files are missing
        ValueError: If files are malformed or the job and results disagree
    """
    out_root = Path(output_dir)
    _assert_job_output_available(out_root)

    # Resolve paths
    job_file = Path(job_path) if job_path else out_root / "inputs" / "job.json"
    results_file = (
        Path(results_path)
        if results_path
        else out_root / "design" / "design_results.json"
    )

    # Load job spec
    if not job_file.exists():
        raise FileNotFoundError(f"Job file not found: {job_file}")

    try:
        job_text = job_file.read_text(encoding="utf-8")
        job = json.loads(job_text, object_pairs_hook=_unique_json_object)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in job file: {e}") from e

    if not isinstance(job, dict):
        raise ValueError("Job file must contain a JSON object")

    # Validate required job fields
    beam = job.get("beam")
    if not isinstance(beam, dict):
        raise ValueError("Job file missing 'beam' object")

    cases = job.get("cases")
    if not isinstance(cases, list):
        raise ValueError("Job file missing 'cases' array")

    # Load design results
    if not results_file.exists():
        raise FileNotFoundError(f"Results file not found: {results_file}")

    try:
        results_text = results_file.read_text(encoding="utf-8")
        results = json.loads(results_text, object_pairs_hook=_unique_json_object)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in results file: {e}") from e

    if not isinstance(results, dict):
        raise ValueError("Results file must contain a JSON object")

    _assert_job_output_available(out_root)

    # Extract job metadata (prefer from results, fallback to job file)
    job_meta = _safe_dict(results.get("job"))
    if (
        job.get("job_id")
        and job_meta.get("job_id")
        and (str(job["job_id"]) != str(job_meta["job_id"]))
    ):
        raise ValueError("Job ID does not match the selected design results.")
    job_input_id = job_meta.get("job_input_id")
    if "job_input_id" in job_meta and job_input_id != semantic_hash(
        "job_input_id", job
    ):
        raise ValueError("Job inputs do not match the selected design results.")

    # A missing identity must not turn a current job into an unchecked report.
    # Historical display-only files used Mu_kNm/Vu_kN instead of these keys.
    if job_input_id is not None or any(
        isinstance(row, dict) and ("mu_knm" in row or "vu_kn" in row) for row in cases
    ):
        from structural_lib.codes.is456.compliance import report_to_dict

        expected = report_to_dict(_calculate_job_report(job, job["units"]))
        if any(results.get(k) != v for k, v in expected.items()):
            raise ValueError(
                "Saved report does not match the recalculated job cases and checks."
            )

    job_id = str(job_meta.get("job_id", job.get("job_id", "")))
    code = str(job_meta.get("code", job.get("code", "")))
    units = str(job_meta.get("units", job.get("units", "")))

    return ReportData(
        job_id=job_id,
        code=code,
        units=units,
        beam=beam,  # type: ignore[arg-type]  # Loaded from JSON, structurally compatible
        cases=cases,
        results=results,
        is_ok=results.get("is_ok") is True,
        governing_case_id=str(results.get("governing_case_id", "")),
        governing_utilization=_report_utilization(results.get("governing_utilization")),
        evidence={"job_input_id": job_input_id} if job_input_id is not None else None,
    )


def _safe_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _safe_dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _report_utilization(value: Any) -> float | None:
    """Keep unavailable ratios out of numeric report displays and rankings."""
    number = None if isinstance(value, bool) else _safe_float(value)
    return number if number is not None and math.isfinite(number) else None


def _utilization_rank(value: float | None) -> tuple[bool, float]:
    # An unevaluated case needs review before any numerically ranked case.
    return value is None, value if value is not None else 0.0


def _utilization_text(
    value: float | None, marker: Any = None, *, percent: bool = True
) -> str:
    if value is not None:
        return f"{value:.2%}" if percent else f"{value:.4f}"
    reason = _safe_dict(marker).get("reason")
    return f"Unavailable: {reason}" if reason else "Unavailable"


def _make_sanity_check(
    *,
    field: str,
    value: float | None,
    status: str,
    message: str,
    json_path: str,
) -> SanityCheck:
    return SanityCheck(
        field=field,
        value=value,
        status=status,
        message=message,
        json_path=json_path,
    )


def get_input_sanity(data: ReportData) -> list[SanityCheck]:
    """Evaluate input sanity checks for geometry/material inputs."""
    beam = data.beam or {}

    b_mm = _safe_float(beam.get("b_mm"))
    D_mm = _safe_float(beam.get("D_mm"))
    d_mm = _safe_float(beam.get("d_mm"))
    d_dash_mm = _safe_float(beam.get("d_dash_mm"))
    fck_nmm2 = _safe_float(beam.get("fck_nmm2"))
    fy_nmm2 = _safe_float(beam.get("fy_nmm2"))
    asv_mm2 = _safe_float(beam.get("asv_mm2"))

    checks: list[SanityCheck] = []

    def check_positive(field: str, value: float | None, json_path: str) -> None:
        if value is None:
            checks.append(
                _make_sanity_check(
                    field=field,
                    value=None,
                    status="WARN",
                    message="missing value",
                    json_path=json_path,
                )
            )
            return
        if value <= 0:
            checks.append(
                _make_sanity_check(
                    field=field,
                    value=value,
                    status="WARN",
                    message="must be > 0",
                    json_path=json_path,
                )
            )
        else:
            checks.append(
                _make_sanity_check(
                    field=field,
                    value=value,
                    status="OK",
                    message="within expected range",
                    json_path=json_path,
                )
            )

    check_positive("b_mm", b_mm, "beam.b_mm")
    check_positive("D_mm", D_mm, "beam.D_mm")

    # d_mm should be > 0 and <= D_mm
    if d_mm is None:
        checks.append(
            _make_sanity_check(
                field="d_mm",
                value=None,
                status="WARN",
                message="missing value",
                json_path="beam.d_mm",
            )
        )
    elif d_mm <= 0:
        checks.append(
            _make_sanity_check(
                field="d_mm",
                value=d_mm,
                status="WARN",
                message="must be > 0",
                json_path="beam.d_mm",
            )
        )
    elif D_mm is None:
        checks.append(
            _make_sanity_check(
                field="d_mm",
                value=d_mm,
                status="WARN",
                message="cannot compare to D_mm (missing D_mm)",
                json_path="beam.d_mm",
            )
        )
    elif d_mm > D_mm:
        checks.append(
            _make_sanity_check(
                field="d_mm",
                value=d_mm,
                status="ERROR",
                message="d_mm must be < D_mm (d > D is physically impossible)",
                json_path="beam.d_mm",
            )
        )
    else:
        checks.append(
            _make_sanity_check(
                field="d_mm",
                value=d_mm,
                status="OK",
                message="within expected range",
                json_path="beam.d_mm",
            )
        )

    # b/D ratio sanity (b_over_D)
    if b_mm is None or D_mm is None or D_mm == 0:
        checks.append(
            _make_sanity_check(
                field="b_over_D",
                value=None,
                status="WARN",
                message="cannot compute b/D ratio",
                json_path="beam.b_mm",
            )
        )
    else:
        ratio = b_mm / D_mm
        if ratio < 0.2 or ratio > 1.0:
            checks.append(
                _make_sanity_check(
                    field="b_over_D",
                    value=ratio,
                    status="WARN",
                    message="b/D ratio outside expected range (0.20 to 1.00)",
                    json_path="beam.b_mm",
                )
            )
        else:
            checks.append(
                _make_sanity_check(
                    field="b_over_D",
                    value=ratio,
                    status="OK",
                    message="b/D ratio within expected range",
                    json_path="beam.b_mm",
                )
            )

    # Material strengths
    if fck_nmm2 is None:
        checks.append(
            _make_sanity_check(
                field="fck_nmm2",
                value=None,
                status="WARN",
                message="missing value",
                json_path="beam.fck_nmm2",
            )
        )
    elif fck_nmm2 < 15 or fck_nmm2 > 60:
        checks.append(
            _make_sanity_check(
                field="fck_nmm2",
                value=fck_nmm2,
                status="WARN",
                message="outside expected range (15 to 60)",
                json_path="beam.fck_nmm2",
            )
        )
    else:
        checks.append(
            _make_sanity_check(
                field="fck_nmm2",
                value=fck_nmm2,
                status="OK",
                message="within expected range",
                json_path="beam.fck_nmm2",
            )
        )

    if fy_nmm2 is None:
        checks.append(
            _make_sanity_check(
                field="fy_nmm2",
                value=None,
                status="WARN",
                message="missing value",
                json_path="beam.fy_nmm2",
            )
        )
    elif fy_nmm2 < 250 or fy_nmm2 > 600:
        checks.append(
            _make_sanity_check(
                field="fy_nmm2",
                value=fy_nmm2,
                status="WARN",
                message="outside expected range (250 to 600)",
                json_path="beam.fy_nmm2",
            )
        )
    else:
        checks.append(
            _make_sanity_check(
                field="fy_nmm2",
                value=fy_nmm2,
                status="OK",
                message="within expected range",
                json_path="beam.fy_nmm2",
            )
        )

    # d_dash_mm should be > 0 and < d_mm (if provided)
    if d_dash_mm is None:
        checks.append(
            _make_sanity_check(
                field="d_dash_mm",
                value=None,
                status="WARN",
                message="missing value",
                json_path="beam.d_dash_mm",
            )
        )
    elif d_dash_mm <= 0:
        checks.append(
            _make_sanity_check(
                field="d_dash_mm",
                value=d_dash_mm,
                status="WARN",
                message="must be > 0",
                json_path="beam.d_dash_mm",
            )
        )
    elif d_mm is not None and d_dash_mm >= d_mm:
        checks.append(
            _make_sanity_check(
                field="d_dash_mm",
                value=d_dash_mm,
                status="WARN",
                message="d_dash_mm should be < d_mm",
                json_path="beam.d_dash_mm",
            )
        )
    else:
        checks.append(
            _make_sanity_check(
                field="d_dash_mm",
                value=d_dash_mm,
                status="OK",
                message="within expected range",
                json_path="beam.d_dash_mm",
            )
        )

    # asv_mm2 (shear reinforcement area)
    if asv_mm2 is None:
        checks.append(
            _make_sanity_check(
                field="asv_mm2",
                value=None,
                status="WARN",
                message="missing value",
                json_path="beam.asv_mm2",
            )
        )
    elif asv_mm2 <= 0:
        checks.append(
            _make_sanity_check(
                field="asv_mm2",
                value=asv_mm2,
                status="WARN",
                message="must be > 0",
                json_path="beam.asv_mm2",
            )
        )
    else:
        checks.append(
            _make_sanity_check(
                field="asv_mm2",
                value=asv_mm2,
                status="OK",
                message="within expected range",
                json_path="beam.asv_mm2",
            )
        )

    return checks


def _case_utilization(case: dict[str, Any]) -> float | None:
    if "governing_utilization" in case:
        return _report_utilization(case["governing_utilization"])
    utils = case.get("utilizations", {})
    if isinstance(utils, dict) and utils:
        values = [_report_utilization(value) for value in utils.values()]
        if any(value is None for value in values):
            return None
        return max(value for value in values if value is not None)
    return None


def _select_governing_case(data: ReportData) -> tuple[dict[str, Any] | None, int]:
    cases_data = data.results.get("cases", [])
    if not isinstance(cases_data, list) or not cases_data:
        return None, -1

    if data.governing_case_id:
        for idx, case in enumerate(cases_data):
            if str(case.get("case_id", "")) == data.governing_case_id:
                return case, idx

    # Fallback: pick highest utilization (tie -> first)
    best_idx = 0
    best_util = _case_utilization(cases_data[0])
    for idx, case in enumerate(cases_data[1:], start=1):
        util = _case_utilization(case)
        if _utilization_rank(util) > _utilization_rank(best_util):
            best_util = util
            best_idx = idx
    return cases_data[best_idx], best_idx


def _face_steel_advisories(
    data: ReportData, case_idx: int, has_percentage: bool
) -> list[ScorecardItem]:
    """Screen installed rows without changing an ordinary IS 456 verdict.

    pt_provided is an effective-depth percentage. A percentage alone cannot
    establish the area on both physical faces of all three drafting zones.
    """
    checks: list[tuple[str, ductile.BeamFaceSteel]] = []
    b = _safe_float(data.beam.get("b_mm"))
    depth = _safe_float(data.beam.get("D_mm"))
    fck = _safe_float(data.beam.get("fck_nmm2"))
    fy = _safe_float(data.beam.get("fy_nmm2"))
    if (
        data.detailing_status == "ACCEPTED"
        and b
        and depth
        and fck
        and fy
        and all(math.isfinite(v) and v > 0 for v in (b, depth, fck, fy))
    ):
        for zone in data.steel_zones:
            for name, area in (
                ("bottom", zone.tension_provided_mm2),
                ("top", zone.compression_provided_mm2),
            ):
                if area is None or not math.isfinite(area) or area < 0:
                    continue
                checks.append(
                    (
                        f"{zone.name} {name}",
                        ductile.check_face_steel(
                            b_mm=b, D_mm=depth, fck=fck, fy=fy, provided_mm2=area
                        ),
                    )
                )
    result = []
    for minimum in (True, False):
        key = "min_ductility" if minimum else "max_ductility"
        if not checks:
            message = (
                "IS 13920 face areas unverified. Need an accepted layout and gross section."
                if data.steel_zones or has_percentage
                else "missing pt_provided/fck/fy"
            )
            result.append(
                ScorecardItem(
                    key, "INFO", message, f"cases[{case_idx}].flexure.pt_provided"
                )
            )
            continue
        issues = [
            f"{name} {face.provided_mm2:.2f} mm²"
            for name, face in checks
            if not (face.minimum_ok if minimum else face.maximum_ok)
        ]
        label = "minimum" if minimum else "maximum"
        limit = checks[0][1].minimum_mm2 if minimum else checks[0][1].maximum_mm2
        message = f"IS 13920 advisory, gross b × D face {label} {limit:.2f} mm². "
        if issues:
            status = "WARN"
            message += "Outside limit at " + ", ".join(issues)
        elif len(checks) != 6:
            status = "INFO"
            message += "Incomplete face areas."
        else:
            status = "OK"
            message += "Both faces within this limit in all three zones."
        result.append(ScorecardItem(key, status, message, "steel_zones"))
    return result


def get_stability_scorecard(data: ReportData) -> list[ScorecardItem]:
    """Generate stability scorecard flags from governing case results."""
    case, case_idx = _select_governing_case(data)
    items: list[ScorecardItem] = []

    if case is None:
        missing = "no cases available"
        items.extend(
            [
                ScorecardItem("over_reinforced", "INFO", missing, "cases[]"),
                ScorecardItem("min_ductility", "INFO", missing, "cases[]"),
                ScorecardItem("max_ductility", "INFO", missing, "cases[]"),
                ScorecardItem("shear_margin", "INFO", missing, "cases[]"),
                ScorecardItem(
                    "governing_utilization", "INFO", missing, "governing_utilization"
                ),
            ]
        )
        return items

    flexure = case.get("flexure", {}) if isinstance(case.get("flexure"), dict) else {}
    shear = case.get("shear", {}) if isinstance(case.get("shear"), dict) else {}

    raw_section_type = flexure.get("section_type")
    section_type = next(
        (
            kind.name
            for kind in DesignSectionType
            if raw_section_type in (kind.value, kind.name)
        ),
        str(raw_section_type or ""),
    )
    section_path = f"cases[{case_idx}].flexure.section_type"
    asc_required = _safe_float(flexure.get("Asc_required"))
    compression_steel_design = (
        flexure.get("is_safe") is True and (asc_required or 0) > 0
    )
    if not section_type:
        items.append(
            ScorecardItem(
                "over_reinforced",
                "INFO",
                "section_type missing",
                section_path,
            )
        )
    elif section_type == "OVER_REINFORCED":
        items.append(
            ScorecardItem(
                "over_reinforced",
                "INFO" if compression_steel_design else "WARN",
                (
                    "Compression reinforcement required"
                    if compression_steel_design
                    else "over-reinforced section"
                ),
                (
                    f"cases[{case_idx}].flexure.Asc_required"
                    if compression_steel_design
                    else section_path
                ),
            )
        )
    elif section_type == "BALANCED":
        items.append(
            ScorecardItem(
                "over_reinforced",
                "WARN",
                "balanced section (low ductility margin)",
                section_path,
            )
        )
    else:
        items.append(
            ScorecardItem(
                "over_reinforced",
                "OK",
                "under-reinforced section",
                section_path,
            )
        )

    items.extend(
        _face_steel_advisories(data, case_idx, flexure.get("pt_provided") is not None)
    )

    shear_path = f"cases[{case_idx}].shear.is_safe"
    shear_safe = shear.get("is_safe")
    shear_util = _report_utilization(_safe_dict(case.get("utilizations")).get("shear"))

    if type(shear_safe) is not bool:
        items.append(
            ScorecardItem(
                "shear_margin",
                "INFO",
                "shear result missing",
                shear_path,
            )
        )
    elif not bool(shear_safe):
        items.append(
            ScorecardItem(
                "shear_margin",
                "WARN",
                "shear check failed",
                shear_path,
            )
        )
    elif shear_util is None:
        items.append(
            ScorecardItem(
                "shear_margin",
                "INFO",
                "shear utilization unavailable",
                f"cases[{case_idx}].utilizations.shear",
            )
        )
    elif shear_util >= UTILIZATION_WARNING_THRESHOLD:
        items.append(
            ScorecardItem(
                "shear_margin",
                "WARN",
                "shear utilization high (>= 0.90)",
                f"cases[{case_idx}].utilizations.shear",
            )
        )
    else:
        items.append(
            ScorecardItem(
                "shear_margin",
                "OK",
                "shear margin OK",
                shear_path,
            )
        )

    if data.governing_utilization is None:
        marker = _safe_dict(data.results.get("unavailable_utilizations")).get(
            "governing_utilization"
        )
        items.append(
            ScorecardItem(
                "governing_utilization",
                "WARN",
                _utilization_text(None, marker),
                "governing_utilization",
            )
        )
    elif data.governing_utilization >= UTILIZATION_WARNING_THRESHOLD:
        items.append(
            ScorecardItem(
                "governing_utilization",
                "WARN",
                "overall utilization high (>= 0.90)",
                "governing_utilization",
            )
        )
    else:
        items.append(
            ScorecardItem(
                "governing_utilization",
                "OK",
                "overall utilization OK",
                "governing_utilization",
            )
        )

    return items


def get_units_sentinel(data: ReportData) -> list[UnitsAlert]:
    """Flag likely unit mismatches based on magnitude heuristics."""
    cases_data = data.results.get("cases", [])
    if not isinstance(cases_data, list) or not cases_data:
        return []

    alerts: list[UnitsAlert] = []

    mu_values = []
    vu_values = []
    for idx, case in enumerate(cases_data):
        if not isinstance(case, dict):
            continue
        mu_val = _safe_float(case.get("mu_knm"))
        vu_val = _safe_float(case.get("vu_kn"))
        if mu_val is not None:
            mu_values.append((idx, mu_val))
        if vu_val is not None:
            vu_values.append((idx, vu_val))

    # Only evaluate when values exist
    for idx, value in mu_values:
        if value < 5.0:
            alerts.append(
                UnitsAlert(
                    field="mu_knm",
                    status="WARN",
                    message=f"mu_knm unusually small ({value:.2f}); check units",
                    json_path=f"cases[{idx}].mu_knm",
                )
            )
        elif value > 1.0e5:
            alerts.append(
                UnitsAlert(
                    field="mu_knm",
                    status="WARN",
                    message=f"mu_knm unusually large ({value:.2f}); check units",
                    json_path=f"cases[{idx}].mu_knm",
                )
            )

    for idx, value in vu_values:
        if value < 5.0:
            alerts.append(
                UnitsAlert(
                    field="vu_kn",
                    status="WARN",
                    message=f"vu_kn unusually small ({value:.2f}); check units",
                    json_path=f"cases[{idx}].vu_kn",
                )
            )
        elif value > 1.0e4:
            alerts.append(
                UnitsAlert(
                    field="vu_kn",
                    status="WARN",
                    message=f"vu_kn unusually large ({value:.2f}); check units",
                    json_path=f"cases[{idx}].vu_kn",
                )
            )

    return alerts


def export_json(data: ReportData, *, indent: int = 2) -> str:
    """Export report data as JSON string.

    Args:
        data: ReportData to export
        indent: JSON indentation (default: 2)

    Returns:
        JSON string with sorted keys for determinism
    """
    input_sanity = [
        {
            "field": item.field,
            "value": item.value,
            "status": item.status,
            "message": item.message,
            "json_path": item.json_path,
        }
        for item in get_input_sanity(data)
    ]
    stability_scorecard = [
        {
            "check": item.check,
            "status": item.status,
            "message": item.message,
            "json_path": item.json_path,
        }
        for item in get_stability_scorecard(data)
    ]
    units_sentinel = [
        {
            "field": item.field,
            "status": item.status,
            "message": item.message,
            "json_path": item.json_path,
        }
        for item in get_units_sentinel(data)
    ]
    output = {
        "job_id": data.job_id,
        "code": data.code,
        "units": data.units,
        "is_ok": _report_overall_status(data.is_ok, data.result_envelope)
        is OverallStatus.PASS,
        "governing_case_id": data.governing_case_id,
        "governing_utilization": data.governing_utilization,
        "beam": data.beam,
        "cases": data.results.get("cases", []),
        "summary": data.results.get("summary", {}),
        "input_sanity": input_sanity,
        "stability_scorecard": stability_scorecard,
        "units_sentinel": units_sentinel,
    }
    if data.evidence is not None:
        output["evidence"] = data.evidence
    if data.result_envelope is not None:
        output["result_envelope"] = data.result_envelope
    if data.steel_zones:
        output["steel_zones"] = [zone.to_dict() for zone in data.steel_zones]
        output["detailing_status"] = data.detailing_status
        if data.detailing_remarks:
            output["detailing_remarks"] = data.detailing_remarks
    if data.results.get("unavailable_utilizations"):
        output["unavailable_utilizations"] = data.results["unavailable_utilizations"]
    return json.dumps(
        output, indent=indent, sort_keys=True, ensure_ascii=False, allow_nan=False
    )


def _format_sanity_value(item: SanityCheck) -> str:
    if item.value is None:
        return "NA"
    if item.field == "b_over_D":
        return f"{item.value:.3f}"
    if item.field in ("fck_nmm2", "fy_nmm2"):
        return f"{item.value:.0f}"
    if item.field.endswith("_mm") or item.field.endswith("_mm2"):
        return f"{item.value:.1f}"
    return f"{item.value:.2f}"


def _render_sanity_table(items: list[SanityCheck]) -> str:
    rows = []
    for item in items:
        status_class = "ok" if item.status == "OK" else "warn"
        value = _format_sanity_value(item)
        message = html.escape(item.message)
        field = html.escape(item.field)
        json_path = html.escape(item.json_path)
        rows.append(
            f"""        <tr class="sanity-{status_class}" data-source="{json_path}">
            <td>{field}</td>
            <td>{value}</td>
            <td>{item.status}</td>
            <td>{message}</td>
        </tr>"""
        )

    rows_joined = "\n".join(rows)
    return f"""<table class="sanity-table">
        <thead>
            <tr>
                <th>Field</th>
                <th>Value</th>
                <th>Status</th>
                <th>Notes</th>
            </tr>
        </thead>
        <tbody>
{rows_joined}
        </tbody>
    </table>"""


def _render_scorecard_table(items: list[ScorecardItem]) -> str:
    rows = []
    for item in items:
        status_class = "ok" if item.status == "OK" else "warn"
        message = html.escape(item.message)
        check = html.escape(item.check)
        json_path = html.escape(item.json_path)
        rows.append(
            f"""        <tr class="scorecard-{status_class}" data-source="{json_path}">
            <td>{check}</td>
            <td>{item.status}</td>
            <td>{message}</td>
        </tr>"""
        )

    rows_joined = "\n".join(rows)
    return f"""<table class="scorecard-table">
        <thead>
            <tr>
                <th>Check</th>
                <th>Status</th>
                <th>Notes</th>
            </tr>
        </thead>
        <tbody>
{rows_joined}
        </tbody>
    </table>"""


def _render_units_table(items: list[UnitsAlert]) -> str:
    if not items:
        return "<p>No unit anomalies detected.</p>"

    rows = []
    for item in items:
        status_class = "ok" if item.status == "OK" else "warn"
        message = html.escape(item.message)
        field = html.escape(item.field)
        json_path = html.escape(item.json_path)
        rows.append(
            f"""        <tr class="units-{status_class}" data-source="{json_path}">
            <td>{field}</td>
            <td>{item.status}</td>
            <td>{message}</td>
        </tr>"""
        )

    rows_joined = "\n".join(rows)
    return f"""<table class="units-table">
        <thead>
            <tr>
                <th>Field</th>
                <th>Status</th>
                <th>Notes</th>
            </tr>
        </thead>
        <tbody>
{rows_joined}
        </tbody>
    </table>"""


def _wrap_html(title: str, body_html: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{html.escape(title)}</title>
    <style>{_REPORT_CSS}</style>
</head>
<body>
{body_html}
</body>
</html>
"""


def _report_number(value: Any) -> str:
    number = _safe_float(value)
    return (
        f"{number:,.2f}"
        if number is not None and math.isfinite(number)
        else "Unavailable"
    )


def _render_cli_beam_evidence(data: ReportData) -> str:
    load_basis = _safe_dict(data.results.get("summary")).get("load_basis")
    if data.result_envelope is None and not data.steel_zones and not load_basis:
        return ""
    envelope = data.result_envelope or {}
    status = html.escape(str(envelope.get("engineering_status") or "Unavailable"))
    freshness = html.escape(str(envelope.get("freshness_status") or "Unavailable"))
    review = html.escape(
        str(envelope.get("review_status") or "Unavailable").replace("_", " ")
    )
    detailing = ""
    if data.detailing_status is not None:
        layout_status = html.escape(data.detailing_status.replace("_", " "))
        remarks = html.escape(data.detailing_remarks)
        details = f" <em>{remarks}</em>" if remarks else ""
        detailing = (
            f"\n    <p><strong>Detailing status:</strong> {layout_status}.{details}</p>"
        )
    torsion_head = "<th>Torsion (kN·m)</th>" if load_basis else ""
    loads = "".join(
        f"<tr><td>{html.escape(str(case.get('case_id', '')))}</td>"
        f"<td>{_report_number(case.get('mu_knm'))}</td>"
        f"<td>{_report_number(case.get('vu_kn'))}</td>"
        + (f"<td>{_report_number(dict(case).get('tu_knm'))}</td>" if load_basis else "")
        + "</tr>"
        for case in data.cases
    )
    steel = "".join(
        f"<tr><th scope='row'>{zone.name}</th>"
        f"<td>{_report_number(zone.tension_required_mm2)}</td>"
        f"<td>{_report_number(zone.tension_provided_mm2)}</td>"
        f"<td>{_report_number(zone.compression_required_mm2)}</td>"
        f"<td>{_report_number(zone.compression_provided_mm2)}</td></tr>"
        for zone in data.steel_zones
    )
    review_heading = "Factored Actions and Review" if envelope else "Factored Actions"
    review_evidence = (
        f"<p><strong>Engineering status:</strong> {status}</p>"
        f"<p><strong>Evidence freshness:</strong> {freshness}</p>"
        f"<p><strong>Review status:</strong> {review}</p>"
        if envelope
        else ""
    )
    basis_text = f"<p>{html.escape(str(load_basis))}</p>" if load_basis else ""
    actions_section = f"""
<div class="section">
    <h2>{review_heading}</h2>
    {basis_text}
    {review_evidence}
    <table class="sanity-table">
        <thead><tr><th>Case</th><th>Moment (kN·m)</th><th>Shear (kN)</th>{torsion_head}</tr></thead>
        <tbody>{loads}</tbody>
    </table>
</div>"""
    if load_basis and not data.steel_zones and not envelope:
        return actions_section
    return actions_section + f"""
<div class="section">
    <h2>Required and Provided Steel by Zone</h2>
    {detailing}
    <table class="sanity-table">
        <thead><tr><th>Zone</th><th>Tension required (mm²)</th><th>Tension provided (mm²)</th>
            <th>Compression required (mm²)</th><th>Compression provided (mm²)</th></tr></thead>
        <tbody>{steel}</tbody>
    </table>
</div>"""


def _report_overall_status(
    is_ok: bool, envelope: Mapping[str, Any] | None
) -> OverallStatus:
    if envelope is None:
        return OverallStatus.PASS if is_ok else OverallStatus.FAIL
    supplied_status = envelope.get("overall_status")
    if not isinstance(supplied_status, str):
        return OverallStatus.HOLD
    try:
        status = OverallStatus(supplied_status)
        if status is OverallStatus.PASS:
            current = adapt_legacy_result_status(envelope)
            if current.overall_status is not OverallStatus.PASS:
                return current.overall_status
            if not is_ok or current.review_status == "REVIEWED_REJECTED":
                return OverallStatus.HOLD
        return status
    except ValueError:
        return OverallStatus.HOLD


def _render_report_sections(data: ReportData) -> str:
    overall = _report_overall_status(data.is_ok, data.result_envelope)
    status, status_class = {
        OverallStatus.PASS: ("✓ PASS", "status-pass"),
        OverallStatus.FAIL: ("✗ FAIL", "status-fail"),
    }.get(overall, (overall.value.replace("_", " "), "status-warn"))
    limit_note = ""
    if (
        overall is OverallStatus.PASS
        and data.governing_utilization is not None
        and data.governing_utilization >= 0.9
    ):
        limit_note = (
            "\n    <p><strong>Limit status:</strong> "
            '<span class="status-warn">Near limit (>= 0.90)</span></p>'
        )
    job_id = html.escape(data.job_id)
    code = html.escape(data.code)
    utilization = html.escape(
        _utilization_text(
            data.governing_utilization,
            _safe_dict(data.results.get("unavailable_utilizations")).get(
                "governing_utilization"
            ),
        )
    )
    svg = report_svg.render_section_svg_from_beam(data.beam)
    sanity_table = _render_sanity_table(get_input_sanity(data))
    scorecard_table = _render_scorecard_table(get_stability_scorecard(data))
    units_table = _render_units_table(get_units_sentinel(data))
    evidence_section = ""
    if data.evidence is not None:
        evidence_json = html.escape(
            json.dumps(data.evidence, indent=2, sort_keys=True, ensure_ascii=False)
        )
        evidence_section = f"""
<div class="section">
    <h2>Evidence Identity</h2>
    <pre>{evidence_json}</pre>
    <p><em>This metadata is software evidence, not professional design approval.</em></p>
</div>"""

    return f"""<div class="summary">
    <p><strong>Job ID:</strong> {job_id}</p>
    <p><strong>Code:</strong> {code}</p>
    <p><strong>Status:</strong> <span class="{status_class}">{status}</span></p>
    <p><strong>Governing Utilization:</strong> {utilization}</p>{limit_note}
</div>{_render_cli_beam_evidence(data)}
<div class="section">
    <h2>Cross-Section SVG</h2>
    <div class="svg-wrap">{svg}</div>
    <div class="svg-legend"><span>d = effective depth</span><span>d&#39; = compression cover</span></div>
    <p class="svg-legend">Calculation-depth schematic; bar symbols do not specify a physical bar count or arrangement.</p>
</div>
<div class="section">
    <h2>Input Sanity Heatmap</h2>
    {sanity_table}
</div>
<div class="section">
    <h2>Stability Scorecard</h2>
    {scorecard_table}
</div>
<div class="section">
    <h2>Units Sentinel</h2>
    {units_table}
</div>{evidence_section}"""


def _render_beam_section(
    data: ReportData, *, heading: str, section_id: str | None = None
) -> str:
    anchor = f' id="{section_id}"' if section_id else ""
    return f"""<section class="beam-section"{anchor}>
    <h2>{html.escape(heading)}</h2>
    {_render_report_sections(data)}
</section>"""


def export_html(data: ReportData) -> str:
    """Export report data as HTML string (Phase 1 visuals)."""
    body = f"""<h1>Beam Design Report</h1>
{_render_report_sections(data)}
<p><em>Generated by structural_lib report.</em></p>"""
    return _wrap_html(f"Beam Design Report - {data.job_id}", body)


def export_pdf(data: ReportData) -> bytes:
    """Export report data as PDF bytes via WeasyPrint.

    Converts the HTML report to PDF for formal submission workflows.
    Requires weasyprint>=60.0 (optional dependency).
    """
    try:
        import weasyprint  # noqa: F811
    except ImportError as e:
        raise ImportError(
            "weasyprint is required for PDF export. "
            "Install with: pip install weasyprint>=60.0"
        ) from e

    html_content = export_html(data)
    pdf_doc: bytes = weasyprint.HTML(string=html_content).write_pdf()
    return pdf_doc


# =============================================================================
# Design Results Reporting (V08)
# =============================================================================


def load_design_results(path: str | Path) -> dict[str, Any]:
    """Load design results JSON (multi-beam output)."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Design results file not found: {p}")

    try:
        payload = json.loads(
            p.read_text(encoding="utf-8"), object_pairs_hook=_unique_json_object
        )
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in design results: {e}") from e

    if not isinstance(payload, dict):
        raise ValueError("Design results must contain a JSON object")
    beams = payload.get("beams")
    if not isinstance(beams, list):
        raise ValueError("Design results missing 'beams' array")
    if not beams:
        raise ValueError(
            "Design results contain no beams. "
            "Run 'python -m structural_lib design' with at least one beam."
        )
    return payload


def _safe_slug(value: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", value.strip())
    slug = slug.strip("_")
    return slug or "beam"


def _build_beam_index(beams: list[dict[str, Any]]) -> list[dict[str, Any]]:
    used_slugs: set[str] = set()
    indexed: list[dict[str, Any]] = []

    for idx, beam in enumerate(beams):
        beam_id = str(beam.get("beam_id", "") or f"Beam_{idx + 1}")
        story = str(beam.get("story", "") or "")
        label = f"{story}/{beam_id}" if story else beam_id

        base_slug = _safe_slug(label)
        slug = base_slug
        suffix = 2
        # Filesystem names are case-insensitive on the supported macOS and
        # Windows defaults, so reserve each generated filename case-insensitively.
        while slug.casefold() in used_slugs:
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        used_slugs.add(slug.casefold())

        indexed.append({"beam": beam, "label": label, "slug": slug})

    return indexed


def _provided_steel_mm2(bars: Any, zone: int) -> float | None:
    if not isinstance(bars, list) or zone >= len(bars):
        return None
    bar = _safe_dict(bars[zone])
    count = _safe_float(bar.get("count"))
    diameter = _safe_float(bar.get("diameter"))
    if (
        count is None
        or diameter is None
        or not math.isfinite(diameter)
        or not count.is_integer()
        or count <= 0
        or diameter <= 0
    ):
        return None
    return count * math.pi * diameter**2 / 4


def _beam_report_data_from_design(
    beam: dict[str, Any], *, code: str, units: str
) -> ReportData:
    passed = _design_report_beam_status(beam) is OverallStatus.PASS
    # Preserve the original restore gate even for a forged or superseded PASS.
    reported = _safe_dict(beam.get("result_envelope")).get("overall_status")
    if (reported == "PASS" or passed) and (
        "design_inputs" in beam
        or beam.get("result_envelope")
        or "schema_version" in beam
    ):
        if "schema_version" in beam or "serviceability" in beam:
            from .beam_pipeline import BeamDesignOutput

            BeamDesignOutput.from_dict(beam)
        else:
            # build_detailing_input uses the compact strength-result schema.
            from .beam_api import _extract_beam_params_from_schema
            from .beam_detailing_binding import _serialized_detailing_basis

            _serialized_detailing_basis(beam, _extract_beam_params_from_schema(beam))
    geometry: dict[str, Any] = _safe_dict(beam.get("geometry"))
    materials: dict[str, Any] = _safe_dict(beam.get("materials"))
    loads: dict[str, Any] = _safe_dict(beam.get("loads"))
    flexure: dict[str, Any] = _safe_dict(beam.get("flexure"))
    shear: dict[str, Any] = _safe_dict(beam.get("shear"))
    serviceability: dict[str, Any] = _safe_dict(beam.get("serviceability"))

    beam_id = str(beam.get("beam_id", "") or "")
    story = str(beam.get("story", "") or "")
    job_id = f"{story}/{beam_id}" if story else beam_id

    beam_info = {
        **geometry,
        **materials,
        "beam_id": beam_id,
        "story": story,
    }
    design_inputs = _safe_dict(beam.get("design_inputs"))
    if "asv_mm2" in design_inputs:
        beam_info["asv_mm2"] = design_inputs["asv_mm2"]

    source_unavailable = _safe_dict(beam.get("unavailable_utilizations"))
    utilizations: dict[str, float | None] = {}
    case_unavailable: dict[str, Any] = {}
    for name, value, source_path in (
        ("flexure", flexure.get("utilization"), "flexure.utilization"),
        ("shear", shear.get("utilization"), "shear.utilization"),
        (
            "deflection",
            serviceability.get("deflection_utilization"),
            "serviceability.deflection_utilization",
        ),
        (
            "crack_width",
            serviceability.get("crack_width_utilization"),
            "serviceability.crack_width_utilization",
        ),
    ):
        util = _report_utilization(value)
        if util is not None or source_path in source_unavailable:
            utilizations[name] = util
        if source_path in source_unavailable:
            case_unavailable[f"utilizations.{name}"] = source_unavailable[source_path]

    raw_envelope = beam.get("result_envelope")
    envelope = (
        dict(raw_envelope)
        if isinstance(raw_envelope, Mapping) and raw_envelope
        else None
    )
    detailing_value = beam.get("detailing")
    detailing = _safe_dict(detailing_value)
    detailing_status: str | None = None
    detailing_remarks = ""
    if isinstance(detailing_value, Mapping):
        validity = detailing.get("is_valid")
        if validity is False or beam.get("is_ok") is False:
            detailing_status = "REJECTED"
        elif (
            validity is True
            and passed
            and envelope
            and envelope.get("engineering_status") == "PASS"
            and envelope.get("freshness_status") == "CURRENT"
            and envelope.get("overall_status") == "PASS"
        ):
            detailing_status = "ACCEPTED"
        else:
            detailing_status = "UNVERIFIED"
        detailing_remarks = str(detailing.get("remarks") or "")
    ast_required = _safe_float(flexure.get("ast_required_mm2"))
    asc_required = _safe_float(flexure.get("asc_required_mm2"))
    steel_zones = (
        tuple(
            ReportSteelZone(
                name,
                ast_required,
                (
                    _provided_steel_mm2(detailing.get("bottom_bars"), index)
                    if detailing_status == "ACCEPTED"
                    else None
                ),
                asc_required,
                (
                    _provided_steel_mm2(detailing.get("top_bars"), index)
                    if detailing_status == "ACCEPTED"
                    else None
                ),
            )
            for index, name in enumerate(("Start", "Midspan", "End"))
        )
        if detailing_status is not None or envelope is not None
        else ()
    )
    b_mm = _safe_float(geometry.get("b_mm"))
    d_mm = _safe_float(geometry.get("d_mm"))
    ast_provided = steel_zones[1].tension_provided_mm2 if len(steel_zones) > 1 else None
    pt_provided = (
        100.0 * ast_provided / (b_mm * d_mm)
        if ast_provided is not None and b_mm and d_mm
        else None
    )

    case_id = str(loads.get("case_id", "") or beam_id or "CASE_1")
    governing_util = (
        _report_utilization(beam["governing_utilization"])
        if "governing_utilization" in beam
        else _case_utilization({"utilizations": utilizations})
    )
    if "governing_utilization" in source_unavailable:
        case_unavailable["governing_utilization"] = source_unavailable[
            "governing_utilization"
        ]

    case = {
        "case_id": case_id,
        "mu_knm": loads.get("mu_knm"),
        "vu_kn": loads.get("vu_kn"),
        "is_ok": passed,
        "governing_utilization": governing_util,
        "utilizations": utilizations,
        "flexure": {
            "section_type": flexure.get("section_type"),
            "pt_provided": pt_provided,
        },
        "shear": {"is_safe": shear.get("is_safe")},
    }

    results = {
        "is_ok": passed,
        "governing_case_id": case_id,
        "governing_utilization": governing_util,
        "cases": [case],
        "summary": {},
    }
    if case_unavailable:
        case["unavailable_utilizations"] = case_unavailable
    if "governing_utilization" in source_unavailable:
        results["unavailable_utilizations"] = {
            "governing_utilization": source_unavailable["governing_utilization"]
        }

    return ReportData(
        job_id=job_id,
        code=code,
        units=units,
        beam=beam_info,  # type: ignore[arg-type]  # Constructed from beam dict, structurally compatible
        cases=[case],  # type: ignore[list-item]  # Constructed case dict, structurally compatible
        results=results,
        is_ok=passed,
        governing_case_id=case_id,
        governing_utilization=governing_util,
        steel_zones=steel_zones,
        result_envelope=envelope,
        detailing_status=detailing_status,
        detailing_remarks=detailing_remarks,
    )


def _design_report_summary(
    design_results: dict[str, Any], beams: list[dict[str, Any]]
) -> dict[str, Any]:
    statuses = [_design_report_beam_status(beam) for beam in beams]
    passed = statuses.count(OverallStatus.PASS)
    failed = statuses.count(OverallStatus.FAIL)
    summary = {
        **_safe_dict(design_results.get("summary")),
        "total_beams": len(beams),
        "passed": passed,
        "failed": failed,
    }
    if "held" in summary:
        summary["held"] = statuses.count(OverallStatus.HOLD)
    if "pass_rate" in summary:
        summary["pass_rate"] = passed / len(beams) if beams else 0.0
    other = len(beams) - passed - failed
    summary.pop("other", None)
    if other:
        summary["other"] = other
    return summary


def _design_report_beam_status(beam: dict[str, Any]) -> OverallStatus:
    envelope = beam.get("result_envelope")
    return _report_overall_status(
        beam.get("is_ok") is True,
        envelope if isinstance(envelope, Mapping) and envelope else None,
    )


def _render_design_report_counts(summary: dict[str, Any]) -> str:
    counts = (
        f"<strong>Total beams:</strong> {summary['total_beams']} | "
        f"<strong>Passed:</strong> {summary['passed']} | "
        f"<strong>Failed:</strong> {summary['failed']}"
    )
    if "other" in summary:
        counts += f" | <strong>Other statuses:</strong> {summary['other']}"
    return counts


def export_design_json(design_results: dict[str, Any], *, indent: int = 2) -> str:
    """Export report JSON for multi-beam design results."""
    from .beam_pipeline import _check_pipeline_metadata

    _check_pipeline_metadata(design_results)
    beams = design_results.get("beams", [])
    code = str(design_results.get("code", "") or "")
    units = str(design_results.get("units", "") or "")
    summary = _design_report_summary(design_results, beams)

    beam_reports = []
    for beam in beams:
        data = _beam_report_data_from_design(beam, code=code, units=units)
        beam_reports.append(json.loads(export_json(data)))

    output = {
        "code": code,
        "units": units,
        "summary": summary,
        "beams": beam_reports,
    }
    return json.dumps(
        output, indent=indent, sort_keys=True, ensure_ascii=False, allow_nan=False
    )


def _render_batch_index_table(
    indexed: list[dict[str, Any]],
    *,
    link_prefix: str,
    link_suffix: str = "",
) -> str:
    rows = []
    for item in indexed:
        beam = item["beam"]
        label = html.escape(item["label"])
        slug = item["slug"]
        util = html.escape(
            _utilization_text(
                _report_utilization(beam.get("governing_utilization")),
                _safe_dict(beam.get("unavailable_utilizations")).get(
                    "governing_utilization"
                ),
            )
        )
        overall = _design_report_beam_status(beam)
        status = overall.value.replace("_", " ")
        status_class = {
            OverallStatus.PASS: "status-pass",
            OverallStatus.FAIL: "status-fail",
        }.get(overall, "status-warn")
        rows.append(f"""        <tr>
            <td><a href="{link_prefix}{slug}{link_suffix}">{label}</a></td>
            <td class="{status_class}">{status}</td>
            <td>{util}</td>
        </tr>""")

    rows_joined = "\n".join(rows)
    return f"""<table class="index-table">
        <thead>
            <tr>
                <th>Beam</th>
                <th>Status</th>
                <th>Governing Utilization</th>
            </tr>
        </thead>
        <tbody>
{rows_joined}
        </tbody>
    </table>"""


def render_design_report_single(
    design_results: dict[str, Any],
    *,
    batch_threshold: int = 80,
) -> str:
    """Render a single HTML report for multi-beam results."""
    from .beam_pipeline import _check_pipeline_metadata

    _check_pipeline_metadata(design_results)
    beams = design_results.get("beams", [])
    code = str(design_results.get("code", "") or "")
    units = str(design_results.get("units", "") or "")

    indexed = _build_beam_index(beams)
    index_table = _render_batch_index_table(
        indexed, link_prefix="#beam-", link_suffix=""
    )

    sections = []
    for item in indexed:
        data = _beam_report_data_from_design(item["beam"], code=code, units=units)
        sections.append(
            _render_beam_section(
                data,
                heading=item["label"],
                section_id=f"beam-{item['slug']}",
            )
        )

    counts = _render_design_report_counts(_design_report_summary(design_results, beams))

    body = f"""<h1>Beam Design Report (Batch)</h1>
<div class="summary">
    <p><strong>Code:</strong> {html.escape(code)}</p>
    <p><strong>Units:</strong> {html.escape(units)}</p>
    <p>{counts}</p>
</div>
<div class="section">
    <h2>Beam Index</h2>
    {index_table}
</div>
{"".join(sections)}"""

    return _wrap_html("Beam Design Report (Batch)", body)


def write_design_report_package(
    design_results: dict[str, Any],
    *,
    output_path: Path,
    batch_threshold: int = 80,
) -> list[Path]:
    """Write HTML report package for multi-beam results."""
    from .beam_pipeline import _check_pipeline_metadata

    _check_pipeline_metadata(design_results)
    beams = design_results.get("beams", [])
    indexed = _build_beam_index(beams)
    code = str(design_results.get("code", "") or "")
    units = str(design_results.get("units", "") or "")

    if len(beams) < batch_threshold:
        html_output = render_design_report_single(
            design_results, batch_threshold=batch_threshold
        )
        if output_path.suffix.lower() in {".html", ".htm"}:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(html_output, encoding="utf-8")
            return [output_path]

        output_path.mkdir(parents=True, exist_ok=True)
        index_path = output_path / "index.html"
        index_path.write_text(html_output, encoding="utf-8")
        return [index_path]

    # Folder output with index + per-beam pages
    out_dir = output_path
    if output_path.suffix.lower() in {".html", ".htm"}:
        out_dir = output_path.parent / output_path.stem

    out_dir.mkdir(parents=True, exist_ok=True)
    beams_dir = out_dir / "beams"
    beams_dir.mkdir(parents=True, exist_ok=True)

    index_table = _render_batch_index_table(
        indexed, link_prefix="beams/", link_suffix=".html"
    )
    counts = _render_design_report_counts(_design_report_summary(design_results, beams))

    index_body = f"""<h1>Beam Design Report (Batch)</h1>
<div class="summary">
    <p><strong>Code:</strong> {html.escape(code)}</p>
    <p><strong>Units:</strong> {html.escape(units)}</p>
    <p>{counts}</p>
</div>
<div class="section">
    <h2>Beam Index</h2>
    {index_table}
</div>"""

    index_path = out_dir / "index.html"
    beam_paths = [beams_dir / f"{item['slug']}.html" for item in indexed]
    for destination in [index_path, *beam_paths]:
        if destination.is_dir():
            raise IsADirectoryError(f"Report destination is a directory: {destination}")

    # Finish rendering before changing any existing report page. Publish the
    # index last so it only links to pages already written.
    with tempfile.TemporaryDirectory(dir=out_dir, prefix=".report-") as staging:
        stage = Path(staging)
        for item, beam_path in zip(indexed, beam_paths, strict=True):
            data = _beam_report_data_from_design(item["beam"], code=code, units=units)
            (stage / beam_path.name).write_text(export_html(data), encoding="utf-8")
        staged_index = stage / "index"
        staged_index.write_text(
            _wrap_html("Beam Design Report (Batch)", index_body), encoding="utf-8"
        )
        for beam_path in beam_paths:
            (stage / beam_path.name).replace(beam_path)
        staged_index.replace(index_path)

    return [index_path, *beam_paths]


# =============================================================================
# Critical Set Functions (V03)
# =============================================================================


def get_critical_set(
    data: ReportData,
    *,
    top: int | None = None,
) -> list[CriticalCase]:
    """List unevaluated cases first, then finite ratios in descending order.

    Args:
        data: ReportData containing design results
        top: Limit to top N cases (None = all cases)

    Returns:
        CriticalCase entries in review priority order
    """
    cases_data = data.results.get("cases", [])
    critical_cases: list[CriticalCase] = []

    for idx, case in enumerate(cases_data):
        if not isinstance(case, dict):
            continue

        case_id = str(case.get("case_id", f"case_{idx}"))

        # Extract utilization values
        utils = case.get("utilizations", {})
        if not isinstance(utils, dict):
            utils = {}

        # Governing utilization (max of flexure and shear)
        flexure_util = _report_utilization(utils.get("flexure"))
        shear_util = _report_utilization(utils.get("shear"))
        governing_util = _case_utilization(case)

        is_ok = _design_report_beam_status(case) is OverallStatus.PASS
        json_path = f"cases[{idx}]"

        critical_cases.append(
            CriticalCase(
                case_id=case_id,
                utilization=governing_util,
                flexure_util=flexure_util,
                shear_util=shear_util,
                is_ok=is_ok,
                json_path=json_path,
                unavailable_utilizations=_safe_dict(
                    case.get("unavailable_utilizations")
                ),
            )
        )

    # Sort by utilization descending (highest first)
    critical_cases.sort(key=lambda c: _utilization_rank(c.utilization), reverse=True)

    # Apply top N filter
    if top is not None and top > 0:
        critical_cases = critical_cases[:top]

    return critical_cases


def export_critical_csv(cases: list[CriticalCase]) -> str:
    """Export critical set as CSV string.

    Args:
        cases: List of CriticalCase (already sorted)

    Returns:
        CSV string with header row
    """
    output = io.StringIO()
    fieldnames = [
        "case_id",
        "utilization",
        "flexure_util",
        "shear_util",
        "is_ok",
        "json_path",
    ]

    writer = csv.DictWriter(output, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()

    for case in cases:
        writer.writerow(
            {
                "case_id": case.case_id,
                "utilization": _utilization_text(
                    case.utilization,
                    case.unavailable_utilizations.get("governing_utilization"),
                    percent=False,
                ),
                "flexure_util": _utilization_text(
                    case.flexure_util,
                    case.unavailable_utilizations.get("utilizations.flexure"),
                    percent=False,
                ),
                "shear_util": _utilization_text(
                    case.shear_util,
                    case.unavailable_utilizations.get("utilizations.shear"),
                    percent=False,
                ),
                "is_ok": "TRUE" if case.is_ok else "FALSE",
                "json_path": case.json_path,
            }
        )

    return output.getvalue()


def export_critical_html(
    cases: list[CriticalCase],
    *,
    title: str = "Critical Set - Utilization Summary",
) -> str:
    """Export critical set as HTML table with utilization bars.

    Args:
        cases: List of CriticalCase (already sorted)
        title: Table title

    Returns:
        HTML string with styled table
    """
    # Build table rows
    rows_html = []
    for case in cases:
        # Utilization bar width (cap at 100% for display)
        bar_width = (
            min(case.utilization * 100, 100) if case.utilization is not None else 0
        )
        bar_color = "#28a745" if case.is_ok else "#dc3545"  # green or red
        bar = (
            f'<div class="util-bar" style="width: {bar_width:.1f}%; background: {bar_color};"></div>'
            if case.utilization is not None
            else ""
        )
        utilization = html.escape(
            _utilization_text(
                case.utilization,
                case.unavailable_utilizations.get("governing_utilization"),
            )
        )
        flexure = html.escape(
            _utilization_text(
                case.flexure_util,
                case.unavailable_utilizations.get("utilizations.flexure"),
            )
        )
        shear = html.escape(
            _utilization_text(
                case.shear_util,
                case.unavailable_utilizations.get("utilizations.shear"),
            )
        )

        status_badge = (
            '<span class="badge pass">✓ PASS</span>'
            if case.is_ok
            else '<span class="badge fail">✗ FAIL</span>'
        )

        row = f"""        <tr data-source="{case.json_path}">
            <td>{case.case_id}</td>
            <td>
                <div class="util-bar-container">
                    {bar}
                    <span class="util-value">{utilization}</span>
                </div>
            </td>
            <td>{flexure}</td>
            <td>{shear}</td>
            <td>{status_badge}</td>
        </tr>"""
        rows_html.append(row)

    rows_joined = "\n".join(rows_html)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 20px; }}
        h1 {{ color: #333; }}
        table {{ border-collapse: collapse; width: 100%; max-width: 900px; }}
        th, td {{ border: 1px solid #ddd; padding: 8px 12px; text-align: left; }}
        th {{ background: #f5f5f5; font-weight: 600; }}
        tr:hover {{ background: #f9f9f9; }}
        .util-bar-container {{ position: relative; width: 120px; height: 20px; background: #eee; border-radius: 3px; }}
        .util-bar {{ height: 100%; border-radius: 3px; }}
        .util-value {{ position: absolute; top: 0; left: 0; right: 0; text-align: center; line-height: 20px; font-size: 12px; font-weight: 500; }}
        .badge {{ padding: 2px 8px; border-radius: 3px; font-size: 12px; font-weight: 500; }}
        .badge.pass {{ background: #d4edda; color: #155724; }}
        .badge.fail {{ background: #f8d7da; color: #721c24; }}
    </style>
</head>
<body>
    <h1>{title}</h1>
    <table>
        <thead>
            <tr>
                <th>Case ID</th>
                <th>Utilization</th>
                <th>Flexure</th>
                <th>Shear</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>
{rows_joined}
        </tbody>
    </table>
</body>
</html>
"""
