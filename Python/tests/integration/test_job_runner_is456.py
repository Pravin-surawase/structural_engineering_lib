import csv
import json
from pathlib import Path

import pytest

from structural_lib import api
from structural_lib.__main__ import main
from structural_lib.services import job_runner, report


def _write_job(path: Path, job: dict) -> None:
    path.write_text(json.dumps(job, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def test_job_runner_writes_expected_outputs(tmp_path: Path):
    job = {
        "schema_version": 1,
        "job_id": "job_test_001",
        "code": "IS456",
        "units": "IS456",
        "beam": {
            "b_mm": 300.0,
            "D_mm": 500.0,
            "d_mm": 450.0,
            "d_dash_mm": 50.0,
            "fck_nmm2": 25.0,
            "fy_nmm2": 500.0,
            "asv_mm2": 100.0,
            "pt_percent": None,
        },
        "cases": [
            {"case_id": "C1", "mu_knm": 80.0, "vu_kn": 60.0},
            {"case_id": "C2", "mu_knm": 120.0, "vu_kn": 200.0},
        ],
    }

    job_path = tmp_path / "job.json"
    out_dir = tmp_path / "out"
    _write_job(job_path, job)

    summary = job_runner.run_job(job_path=job_path, out_dir=out_dir)
    assert summary["job_id"] == "job_test_001"
    assert summary["num_cases"] == 2

    # Folder layout
    assert (out_dir / "inputs" / "job.json").exists()
    assert (out_dir / "parsed" / "beam.json").exists()
    assert (out_dir / "parsed" / "cases.json").exists()
    assert (out_dir / "design" / "design_results.json").exists()
    assert (out_dir / "design" / "compliance_summary.csv").exists()
    assert (out_dir / "deliverables").is_dir()
    assert (out_dir / "logs").is_dir()

    # design_results.json should match the engine output (core truth)
    expected_report = api.check_beam_is456(
        units="IS456",
        cases=job["cases"],
        b_mm=job["beam"]["b_mm"],
        D_mm=job["beam"]["D_mm"],
        d_mm=job["beam"]["d_mm"],
        fck_nmm2=job["beam"]["fck_nmm2"],
        fy_nmm2=job["beam"]["fy_nmm2"],
        d_dash_mm=job["beam"]["d_dash_mm"],
        asv_mm2=job["beam"]["asv_mm2"],
    )

    payload = json.loads(
        (out_dir / "design" / "design_results.json").read_text(encoding="utf-8")
    )
    assert payload["summary"] == expected_report.summary
    assert payload["job"]["job_id"] == "job_test_001"


def test_job_runner_is_deterministic_for_same_inputs(tmp_path: Path):
    job = {
        "schema_version": 1,
        "job_id": "job_test_002",
        "code": "IS456",
        "units": "IS456",
        "beam": {
            "b_mm": 300.0,
            "D_mm": 500.0,
            "d_mm": 450.0,
            "d_dash_mm": 50.0,
            "fck_nmm2": 25.0,
            "fy_nmm2": 500.0,
            "asv_mm2": 100.0,
            "pt_percent": None,
        },
        "cases": [
            {"case_id": "C1", "mu_knm": 80.0, "vu_kn": 60.0},
            {"case_id": "C2", "mu_knm": 120.0, "vu_kn": 200.0},
        ],
    }

    job_path = tmp_path / "job.json"
    _write_job(job_path, job)

    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"

    job_runner.run_job(job_path=job_path, out_dir=out1)
    job_runner.run_job(job_path=job_path, out_dir=out2)

    p1 = (out1 / "design" / "design_results.json").read_text(encoding="utf-8")
    p2 = (out2 / "design" / "design_results.json").read_text(encoding="utf-8")
    assert p1 == p2

    c1 = (out1 / "design" / "compliance_summary.csv").read_text(encoding="utf-8")
    c2 = (out2 / "design" / "compliance_summary.csv").read_text(encoding="utf-8")
    assert c1 == c2


def test_job_runner_rejects_unknown_code(tmp_path: Path):
    job = {
        "schema_version": 1,
        "job_id": "job_test_003",
        "code": "ACI318",
        "units": "ACI",
        "beam": {},
        "cases": [],
    }
    job_path = tmp_path / "job.json"
    _write_job(job_path, job)

    with pytest.raises(ValueError, match="Unsupported code"):
        job_runner.run_job(job_path=job_path, out_dir=tmp_path / "out")


# ============================================================================
# Q-013: Edge cases for malformed JSON
# ============================================================================


def test_job_runner_rejects_missing_job_id(tmp_path: Path):
    """Q-013: Missing job_id should raise ValueError."""
    job = {
        "schema_version": 1,
        "code": "IS456",
        "units": "IS456",
        # job_id missing
        "beam": {"b_mm": 230},
        "cases": [],
    }
    job_path = tmp_path / "job.json"
    _write_job(job_path, job)

    with pytest.raises(ValueError, match="job_id"):
        job_runner.run_job(job_path=job_path, out_dir=tmp_path / "out")


def test_job_runner_rejects_beam_not_dict(tmp_path: Path):
    """Q-013: beam must be a dict."""
    job = {
        "schema_version": 1,
        "code": "IS456",
        "units": "IS456",
        "job_id": "test",
        "beam": "not_a_dict",
        "cases": [],
    }
    job_path = tmp_path / "job.json"
    _write_job(job_path, job)

    with pytest.raises(ValueError, match="beam must be an object"):
        job_runner.run_job(job_path=job_path, out_dir=tmp_path / "out")


def test_job_runner_rejects_cases_not_list(tmp_path: Path):
    """Q-013: cases must be a list."""
    job = {
        "schema_version": 1,
        "code": "IS456",
        "units": "IS456",
        "job_id": "test",
        "beam": {"b_mm": 230},
        "cases": "not_a_list",
    }
    job_path = tmp_path / "job.json"
    _write_job(job_path, job)

    with pytest.raises(ValueError, match="cases must be an array"):
        job_runner.run_job(job_path=job_path, out_dir=tmp_path / "out")


@pytest.fixture
def serviceability_job():
    return {
        "schema_version": 1,
        "job_id": "serviceability-defaults",
        "code": "IS456",
        "units": "IS456",
        "beam": {
            "b_mm": 300,
            "D_mm": 500,
            "d_mm": 450,
            "fck_nmm2": 25,
            "fy_nmm2": 415,
        },
        "cases": [{"case_id": "C1", "mu_knm": 80, "vu_kn": 60}],
    }


_GENERATED_JOB_FILES = (
    "inputs/job.json",
    "parsed/beam.json",
    "parsed/cases.json",
    "design/design_results.json",
    "design/compliance_summary.csv",
)


@pytest.mark.parametrize("phase", ["staging", "publication"])
def test_job_output_failure_preserves_entire_previous_generation(
    serviceability_job, tmp_path, monkeypatch, phase
):
    out = tmp_path / "out"
    job_runner.run_job_is456(job=serviceability_job, out_dir=out)
    preserved = out / "deliverables/notes.txt"
    preserved.write_text("Reviewed elsewhere", encoding="utf-8")
    job_log = out / "logs/run.log"
    job_log.write_text("Kept separately", encoding="utf-8")
    original = {name: (out / name).read_bytes() for name in _GENERATED_JOB_FILES}
    retry = {
        **serviceability_job,
        "job_id": "retry-job",
        "beam": {**serviceability_job["beam"], "b_mm": 350},
        "cases": [{"case_id": "C2", "mu_knm": 100, "vu_kn": 90}],
    }

    with monkeypatch.context() as scope:
        if phase == "staging":

            def reject_csv(*_args, **_kwargs):
                raise PermissionError("injected output failure")

            scope.setattr(job_runner, "_write_csv", reject_csv)
        else:
            replace = Path.replace

            def reject_csv_publish(path, destination):
                if Path(destination) == out / "design/compliance_summary.csv":
                    raise PermissionError("injected output failure")
                return replace(path, destination)

            scope.setattr(Path, "replace", reject_csv_publish)

        with pytest.raises(PermissionError, match="injected output failure"):
            job_runner.run_job_is456(job=retry, out_dir=out)

    assert original == {
        name: (out / name).read_bytes() for name in _GENERATED_JOB_FILES
    }
    assert report.load_report_data(out).job_id == serviceability_job["job_id"]

    job_runner.run_job_is456(job=retry, out_dir=out)
    data = report.load_report_data(out)
    assert data.job_id == "retry-job"
    assert data.governing_case_id == "C2"
    assert preserved.read_text(encoding="utf-8") == "Reviewed elsewhere"
    assert job_log.read_text(encoding="utf-8") == "Kept separately"


def test_job_no_copy_cannot_leave_a_stale_default_job(serviceability_job, tmp_path):
    out = tmp_path / "out"
    job_runner.run_job_is456(job=serviceability_job, out_dir=out)
    original = {name: (out / name).read_bytes() for name in _GENERATED_JOB_FILES}
    mismatched = {**serviceability_job, "job_id": "different-job"}

    with pytest.raises(ValueError, match="copy_inputs=False"):
        job_runner.run_job_is456(job=mismatched, out_dir=out, copy_inputs=False)

    job_runner.run_job_is456(job=serviceability_job, out_dir=out, copy_inputs=False)
    assert original == {
        name: (out / name).read_bytes() for name in _GENERATED_JOB_FILES
    }


def test_fresh_job_no_copy_preserves_explicit_cli_input(
    serviceability_job, tmp_path, capsys
):
    out = tmp_path / "out"
    original = tmp_path / "original.json"
    _write_job(original, serviceability_job)
    job_runner.run_job_is456(job=serviceability_job, out_dir=out, copy_inputs=False)
    assert not (out / "inputs/job.json").exists()

    for operation, output_format in (("report", "json"), ("critical", "csv")):
        assert main([operation, str(out), f"--format={output_format}"]) == 1
        assert "Job file not found" in capsys.readouterr().err
        assert (
            main(
                [
                    operation,
                    str(out),
                    f"--format={output_format}",
                    "--job",
                    str(original),
                ]
            )
            == 0
        )
        assert capsys.readouterr().out


def test_job_publication_holds_competing_writers_and_paired_readers(
    serviceability_job,
    tmp_path,
    monkeypatch,
):
    out = tmp_path / "out"
    job_runner.run_job_is456(job=serviceability_job, out_dir=out)
    write_csv = job_runner._write_csv
    observed = False

    def observe_while_locked(*args, **kwargs):
        nonlocal observed
        if not observed:
            observed = True
            with pytest.raises(ValueError, match="Job output.*publication"):
                job_runner.run_job_is456(job=serviceability_job, out_dir=out)
            with pytest.raises(ValueError, match="Job output.*publication"):
                report.load_report_data(out)
        return write_csv(*args, **kwargs)

    monkeypatch.setattr(job_runner, "_write_csv", observe_while_locked)
    job_runner.run_job_is456(job=serviceability_job, out_dir=out)
    assert observed
    assert report.load_report_data(out).job_id == serviceability_job["job_id"]


def test_incomplete_rollback_keeps_recovery_bytes_and_holds_readers(
    serviceability_job,
    tmp_path,
    monkeypatch,
):
    out = tmp_path / "out"
    job_runner.run_job_is456(job=serviceability_job, out_dir=out)
    retry = {**serviceability_job, "job_id": "retry-job"}
    original_input = (out / "inputs/job.json").read_bytes()
    replace = Path.replace

    def refuse_publish_and_restore(path, destination):
        if Path(destination) == out / "design/compliance_summary.csv":
            raise PermissionError("publication failure")
        if "previous" in path.parts and path.name == "job.json":
            raise PermissionError("restore failure")
        return replace(path, destination)

    monkeypatch.setattr(Path, "replace", refuse_publish_and_restore)
    with pytest.raises(OSError, match="Retained recovery files"):
        job_runner.run_job_is456(job=retry, out_dir=out)

    marker = out / ".structlib-job-publication"
    recovery = out / marker.read_text(encoding="utf-8").strip()
    assert (recovery / "previous/inputs/job.json").read_bytes() == original_input
    with pytest.raises(ValueError, match="Job output.*publication"):
        report.load_report_data(out)


@pytest.mark.parametrize("field", ["deflection_defaults", "crack_width_defaults"])
@pytest.mark.parametrize("value", [[], 5, "default"])
def test_invalid_serviceability_default_rejects_before_writing(
    serviceability_job, field, value, tmp_path, capsys
):
    serviceability_job["beam"][field] = value
    path = tmp_path / "job.json"
    _write_job(path, serviceability_job)
    out = tmp_path / "out"
    with pytest.raises(ValueError, match=rf"beam\.{field} must be an object or null"):
        job_runner.run_job_is456(job=serviceability_job, out_dir=out)
    assert not out.exists()
    assert not api.validate_job_spec(path).ok
    assert main(["job", str(path), "-o", str(out)]) == 1
    assert f"beam.{field} must be an object or null" in capsys.readouterr().err
    assert not out.exists()


@pytest.mark.parametrize(
    ("check", "default"),
    [
        (
            "deflection",
            {"span_mm": 5000, "d_mm": 450, "support_condition": "CANTILEVER"},
        ),
        (
            "crack_width",
            {
                "acr_mm": 50,
                "cmin_mm": 25,
                "h_mm": 500,
                "x_mm": 150,
                "epsilon_m": 0.0016,
                "fs_service_nmm2": 300,
                "limit_mm": 0.2,
            },
        ),
    ],
)
def test_job_preserves_valid_null_and_case_serviceability_settings(
    serviceability_job, check, default, tmp_path
):
    field = f"{check}_defaults"
    beam = serviceability_job["beam"]
    case = serviceability_job["cases"][0]
    overrides = (
        {"support_condition": "SIMPLY_SUPPORTED"}
        if check == "deflection"
        else {"epsilon_m": 0.001, "fs_service_nmm2": 200}
    )
    for name, expected_ok in (
        ("omitted", True),
        ("null", True),
        ("valid", False),
        ("override", True),
        ("invalid_case", False),
    ):
        if name == "null":
            beam[field] = None
        elif name == "valid":
            beam[field] = default
        elif name == "override":
            case[f"{check}_params"] = {**default, **overrides}
        elif name == "invalid_case":
            case[f"{check}_params"] = [default]

        out = tmp_path / name
        if name == "invalid_case":
            with pytest.raises(ValueError, match=f"{check}_params"):
                job_runner.run_job_is456(job=serviceability_job, out_dir=out)
            assert not out.exists()
            continue
        summary = job_runner.run_job_is456(job=serviceability_job, out_dir=out)
        (row,) = json.loads((out / "design/design_results.json").read_text())["cases"]
        assert summary["is_ok"] == expected_ok
        assert row["failed_checks"] == ([] if expected_ok else [check])
        if name in ("omitted", "null"):
            assert row[check] is None
        else:
            assert row[check]["is_ok"] == expected_ok


def test_job_csv_preserves_unavailable_ratio_and_its_reason(tmp_path: Path):
    job = {
        "schema_version": 1,
        "job_id": "unavailable-ratio",
        "code": "IS456",
        "units": "IS456",
        "beam": {
            "b_mm": 300,
            "D_mm": 500,
            "d_mm": 457,
            "d_dash_mm": 43,
            "fck_nmm2": 25,
            "fy_nmm2": 500,
        },
        "cases": [
            {"case_id": "nominal", "mu_knm": 150, "vu_kn": 75},
            {"case_id": "overload", "mu_knm": 2000, "vu_kn": 75},
        ],
    }
    summary = job_runner.run_job_is456(job=job, out_dir=tmp_path)
    design_dir = tmp_path / "design"
    payload = json.loads((design_dir / "design_results.json").read_text())
    with (design_dir / "compliance_summary.csv").open(newline="") as stream:
        finite, failed = csv.DictReader(stream)
    assert not summary["is_ok"] and summary["governing_case_id"] == "overload"
    assert finite["case_id"] == "nominal"
    assert float(finite["util_shear"]) == pytest.approx(
        payload["cases"][0]["utilizations"]["shear"]
    )
    assert failed["case_id"] == "overload"
    assert failed["governing_utilization"] == failed["util_shear"] == ""
    assert (
        payload["cases"][1]["unavailable_utilizations"]["utilizations.shear"]["reason"]
        in failed["remarks"]
    )
