# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""job_runner

Minimal batch/job runner for automation workflows.

Design constraints:
- Deterministic outputs (no timestamps in file contents).
- Explicit units at the boundary.
- No ETABS/Excel dependencies: purely file-in/file-out.

v1 scope:
- One beam per job file.
- Multiple cases/combos per job.
- Outputs: JSON + CSV in a stable folder layout.
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Any

from structural_lib.beam.semantics import semantic_hash
from structural_lib.codes.is456 import compliance
from structural_lib.core.data_types import BeamGeometry, JobSpec
from structural_lib.core.inputs import _unique_json_object

from . import beam_pipeline

_JOB_OUTPUT_LOCK = ".structlib-job-publication"
_JOB_INPUT = "inputs/job.json"
_JOB_CSV = "design/compliance_summary.csv"


class _JobOutputRecoveryError(OSError):
    """Preserve staged and previous bytes when a replacement cannot be rolled back."""


def load_job_json(path: str | Path) -> JobSpec:
    """Load a job file (JSON)."""

    p = Path(path)
    data = json.loads(
        p.read_text(encoding="utf-8"), object_pairs_hook=_unique_json_object
    )
    if not isinstance(data, dict):
        raise ValueError("job.json must contain a JSON object at top level")
    return data  # type: ignore[return-value]


def _validate_serviceability_defaults(beam: Mapping[str, Any]) -> None:
    for field in ("deflection_defaults", "crack_width_defaults"):
        value = beam.get(field)
        if value is not None and not isinstance(value, dict):
            raise ValueError(f"beam.{field} must be an object or null.")


def load_job_spec(path: str | Path) -> JobSpec:
    """Load and validate a job spec file, returning the beam geometry and metadata.

    This is used by both job_runner and report modules to load job.json.

    Args:
        path: Path to job.json file

    Returns:
        JobSpec with validated job spec containing:
        - job_id: str
        - schema_version: int
        - code: str
        - units: str (validated)
        - beam: BeamGeometry with geometry (b_mm, D_mm, d_mm, fck_nmm2, fy_nmm2, etc.)
        - cases: list of LoadCase

    Raises:
        FileNotFoundError: If job.json doesn't exist
        ValueError: If job.json is malformed or missing required fields
    """
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"Job file not found: {path}")

    job = load_job_json(p)

    # Validate schema_version
    schema_version = job.get("schema_version")
    if schema_version is None:
        raise ValueError(
            "Missing required field 'schema_version' in job file. Expected: 1."
        )
    try:
        schema_version_int = int(schema_version)
    except (ValueError, TypeError):
        raise ValueError(
            f"Invalid schema_version: '{schema_version}'. Expected integer (currently supported: 1)."
        ) from None
    if schema_version_int != 1:
        raise ValueError(
            f"Unsupported schema_version: {schema_version_int}. Currently supported: 1."
        )

    # Validate code
    code = str(job.get("code", "") or "")
    if not code:
        raise ValueError("Missing required field 'code' in job file.")

    # Validate job_id
    job_id = str(job.get("job_id", "") or "")
    if job_id.strip() == "":
        raise ValueError("job_id is required")

    # Validate beam
    beam = job.get("beam")
    if not isinstance(beam, dict):
        raise ValueError("beam must be an object")
    _validate_serviceability_defaults(beam)

    # Validate cases
    cases = job.get("cases")
    if not isinstance(cases, list):
        raise ValueError("cases must be an array")

    # Validate units
    units_input = str(job.get("units", "") or "")
    try:
        units = beam_pipeline.validate_units(units_input)
    except beam_pipeline.UnitsValidationError as e:
        raise ValueError(f"units validation failed: {e}") from e

    if code.upper() == "IS456" and (
        any(
            beam.get(k) is not None
            for k in ("required_checks", "deflection_defaults", "crack_width_defaults")
        )
        or any(
            isinstance(row, dict)
            and any(
                k in row
                for k in ("required_checks", "deflection_params", "crack_width_params")
            )
            for row in cases
        )
    ):
        _calculate_job_report(job, units)
    return {
        "job_id": job_id,
        "schema_version": schema_version_int,
        "code": code,
        "units": units,
        "beam": beam,
        "cases": cases,
    }


def _write_json(path: Path, payload: Any) -> None:
    path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _fmt_cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "TRUE" if v else "FALSE"
    if isinstance(v, float):
        # repr() is deterministic across supported CPython versions.
        return repr(v)
    return str(v)


def _write_csv(
    path: Path, rows: Iterable[Mapping[str, Any]], fieldnames: list[str]
) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: _fmt_cell(r.get(k)) for k in fieldnames})


def _assert_job_output_available(out_root: Path) -> None:
    if (out_root / _JOB_OUTPUT_LOCK).exists():
        raise ValueError(
            f"Job output publication is active or interrupted in {out_root}."
        )


def _publish_job_files(out_root: Path, staging: Path, files: list[str]) -> None:
    staged = staging / "new"
    previous = staging / "previous"
    for name in files:
        target = out_root / name
        if target.is_symlink() or (target.exists() and not target.is_file()):
            raise ValueError(f"Job output must be a regular file: {target}")
        if target.exists():
            # Preserve the old writer's refusal to overwrite a read-only file.
            with target.open("r+b"):
                pass
            backup = previous / name
            backup.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(target, backup)
            shutil.copymode(target, staged / name)
            with backup.open("r+b") as stream:
                os.fsync(stream.fileno())
        with (staged / name).open("r+b") as stream:
            os.fsync(stream.fileno())

    try:
        for name in files:
            (staged / name).replace(out_root / name)
    except BaseException:
        try:
            for name in reversed(files):
                if (staged / name).exists():
                    continue
                target = out_root / name
                backup = previous / name
                if backup.exists():
                    backup.replace(target)
                else:
                    target.unlink()
        except BaseException as rollback_error:
            raise _JobOutputRecoveryError(
                f"Job output publication could not be restored. "
                f"Retained recovery files in {staging}."
            ) from rollback_error
        raise


def _write_job_outputs(
    out_root: Path,
    json_outputs: Mapping[str, Any],
    rows: list[dict[str, Any]],
    fieldnames: list[str],
    *,
    job_input_id: str,
) -> None:
    out_root.mkdir(parents=True, exist_ok=True)
    lock_path = out_root / _JOB_OUTPUT_LOCK
    try:
        lock = lock_path.open("x", encoding="utf-8")
    except FileExistsError as exc:
        raise ValueError(
            f"Job output publication is active or interrupted in {out_root}."
        ) from exc

    staging: Path | None = None
    recovery_required = False
    try:
        with lock:
            staging = Path(tempfile.mkdtemp(prefix=".structlib-job-", dir=out_root))
            lock.write(staging.name + "\n")
        default_input = out_root / _JOB_INPUT
        if _JOB_INPUT not in json_outputs and default_input.exists():
            existing_input_id = semantic_hash(
                "job_input_id", load_job_json(default_input)
            )
            if existing_input_id != job_input_id:
                raise ValueError(
                    "copy_inputs=False would leave a different inputs/job.json. "
                    "Use a fresh output directory or copy the current input."
                )

        for directory in ("inputs", "parsed", "design", "deliverables", "logs"):
            (out_root / directory).mkdir(exist_ok=True)
        for name, payload in json_outputs.items():
            staged_file = staging / "new" / name
            staged_file.parent.mkdir(parents=True, exist_ok=True)
            _write_json(staged_file, payload)
        _write_csv(staging / "new" / _JOB_CSV, rows, fieldnames)
        _publish_job_files(out_root, staging, [*json_outputs, _JOB_CSV])
    except _JobOutputRecoveryError:
        recovery_required = True
        raise
    finally:
        if not recovery_required:
            try:
                if staging is not None:
                    shutil.rmtree(staging)
            finally:
                lock_path.unlink()


def _calculate_job_report(
    job: Mapping[str, Any], units: str
) -> compliance.ComplianceReport:
    """Use the identical calculation for fresh jobs and retained result verification."""
    beam = job["beam"]
    cases = job["cases"]
    # Legacy job files may carry a cover for display. No other section or
    # link assumption can be discarded when projecting to the report.
    extra = (
        beam.keys()
        - BeamGeometry.__annotations__.keys()
        - {"cover_mm", "beam_id", "story"}
    )
    if extra:
        raise ValueError(
            f"Unsupported job beam fields {sorted(extra)}. Supply the maintained common section and case inputs."
        )
    for row in cases:
        if not isinstance(row, dict):
            raise ValueError("Each case must be a mapping.")
        for source in (beam.get("deflection_defaults"), row.get("deflection_params")):
            if (
                isinstance(source, dict)
                and "span_mm" in beam
                and source.get("span_mm", beam["span_mm"]) != beam["span_mm"]
            ):
                raise ValueError("Service span_mm must match the job beam span_mm.")
    required = beam.get("required_checks", [])
    if not isinstance(required, list):
        raise ValueError("beam.required_checks must be an array.")
    if required:
        cases = [
            {**row, "required_checks": [*required, *row.get("required_checks", [])]}
            for row in cases
        ]
    # Import the owning beam API only at the call boundary. The public
    # services.api facade imports this runner, so a module-level facade import
    # would create a reverse, partially initialized dependency.
    from .beam_api import check_beam_is456

    return check_beam_is456(
        units=units,
        cases=cases,
        b_mm=beam["b_mm"],
        D_mm=beam["D_mm"],
        d_mm=beam["d_mm"],
        fck_nmm2=beam["fck_nmm2"],
        fy_nmm2=beam["fy_nmm2"],
        d_dash_mm=beam.get("d_dash_mm", 50.0),
        asv_mm2=beam.get("asv_mm2", 100.0),
        pt_percent=beam.get("pt_percent"),
        deflection_defaults=beam.get("deflection_defaults"),
        crack_width_defaults=beam.get("crack_width_defaults"),
    )


def run_job_is456(
    *,
    job: JobSpec,
    out_dir: str | Path,
    copy_inputs: bool = True,
) -> dict[str, Any]:
    """Run a single-beam IS456 job and write outputs.

    Copy the input snapshot by default. With copy_inputs=False, an existing
    input snapshot must match the job. The writer stages the new outputs and
    restores prior files if publication fails.

    Returns a small run summary (useful for callers/tests).
    """

    schema_version = job.get("schema_version")
    if schema_version is None:
        raise ValueError(
            "Missing required field 'schema_version' in job file. Expected: 1."
        )
    try:
        schema_version_int = int(schema_version)
    except (ValueError, TypeError):
        raise ValueError(
            f"Invalid schema_version: '{schema_version}'. Expected integer (currently supported: 1)."
        ) from None
    if schema_version_int != 1:
        raise ValueError(
            f"Unsupported schema_version: {schema_version_int}. Currently supported: 1."
        )

    code = str(job.get("code", "") or "")
    if code != "IS456":
        raise ValueError(f"v1 runner supports only code='IS456'. Got: '{code}'.")

    units_input = str(job.get("units", "") or "")

    # Validate units at application boundary (TASK-061)
    # Use canonical units in all downstream outputs
    try:
        units = beam_pipeline.validate_units(units_input)
    except beam_pipeline.UnitsValidationError as e:
        raise ValueError(f"units validation failed: {e}") from e

    job_id = str(job.get("job_id", "") or "")
    if job_id.strip() == "":
        raise ValueError("job_id is required")

    beam = job.get("beam")
    if not isinstance(beam, dict):
        raise ValueError("beam must be an object")
    _validate_serviceability_defaults(beam)

    cases = job.get("cases")
    if not isinstance(cases, list):
        raise ValueError("cases must be an array")

    report = _calculate_job_report(job, units)

    # Canonical machine output
    job_input_id = semantic_hash("job_input_id", job)
    design_results = compliance.report_to_dict(report)
    design_results["job"] = {
        "job_id": job_id,
        "schema_version": schema_version,
        "code": code,
        "units": units,
        "job_input_id": job_input_id,
    }
    # Keep the existing CSV columns while sharing JSON's ratio projection.
    rows = []
    for case in design_results["cases"]:
        utilizations = case["utilizations"]
        reasons = case.get("unavailable_utilizations", {})
        remarks = " | ".join(
            part
            for part in (
                case["remarks"],
                *(f"{field}: {record['reason']}" for field, record in reasons.items()),
            )
            if part
        )
        rows.append(
            {
                "job_id": job_id,
                "case_id": case["case_id"],
                "is_ok": case["is_ok"],
                "governing_utilization": case["governing_utilization"],
                "util_flexure": utilizations.get("flexure"),
                "util_shear": utilizations.get("shear"),
                "util_deflection": utilizations.get("deflection"),
                "util_crack_width": utilizations.get("crack_width"),
                "remarks": remarks,
            }
        )

    fieldnames = [
        "job_id",
        "case_id",
        "is_ok",
        "governing_utilization",
        "util_flexure",
        "util_shear",
        "util_deflection",
        "util_crack_width",
        "remarks",
    ]

    out_root = Path(out_dir)
    json_outputs = {
        "parsed/beam.json": beam,
        "parsed/cases.json": cases,
        "design/design_results.json": design_results,
    }
    if copy_inputs:
        json_outputs[_JOB_INPUT] = job
    _write_job_outputs(
        out_root,
        json_outputs,
        rows,
        fieldnames,
        job_input_id=job_input_id,
    )

    # Small return summary
    return {
        "job_id": job_id,
        "out_dir": str(out_root),
        "is_ok": report.is_ok,
        "governing_case_id": report.governing_case_id,
        "governing_utilization": report.governing_utilization,
        "num_cases": len(report.cases),
    }


def run_job(
    *,
    job_path: str | Path,
    out_dir: str | Path,
) -> dict[str, Any]:
    """Dispatch job runner based on job['code']."""

    job = load_job_json(job_path)
    code = str(job.get("code", "") or "").strip()
    if code == "IS456":
        return run_job_is456(job=job, out_dir=out_dir)

    if not code:
        raise ValueError(
            "Missing required field 'code' in job file. Currently supported: 'IS456'."
        )
    raise ValueError(f"Unsupported code: '{code}'. Currently supported: 'IS456'.")
