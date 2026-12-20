"""
Tests for unified CLI entrypoint (__main__.py).

Tests cover all subcommands: design, bbs, dxf, and job.
"""

import csv
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from structural_lib import __main__ as cli_main

_STRICT_CLI_HEADERS = [
    "BeamID",
    "Story",
    "b",
    "D",
    "eff_d",
    "Span",
    "Cover",
    "fck",
    "fy",
    "Mu",
    "Vu",
    "Stirrup_Dia",
    "Stirrup_Spacing",
]
_STRICT_CLI_ROW = ["B1", "S1", 300, 500, 450, 4000, 40, 25, 500, 150, 80, 8, 150]


def _write_cli_csv(path: Path, rows: list[list[object]], headers=None) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers or _STRICT_CLI_HEADERS)
        writer.writerows(rows)


def test_capabilities_json_matches_python_contract(capsys):
    """CLI discovery must serialize the canonical Python document unchanged."""
    rc = cli_main.main(["capabilities", "--json"])

    assert rc == 0
    assert json.loads(capsys.readouterr().out) == (
        cli_main.api.get_supported_is456_capability_document()
    )


@pytest.fixture
def sample_csv_file(tmp_path):
    """Create a sample CSV file for testing design command."""
    csv_path = tmp_path / "beams.csv"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "BeamID",
                "Story",
                "b",
                "D",
                "eff_d",
                "Span",
                "Cover",
                "fck",
                "fy",
                "Mu",
                "Vu",
                "Stirrup_Dia",
                "Stirrup_Spacing",
            ]
        )
        writer.writerow(
            [
                "B1",
                "Story1",
                "300",
                "500",
                "444",
                "4000",
                "40",
                "25",
                "500",
                "150",
                "100",
                "8",
                "150",
            ]
        )
        writer.writerow(
            [
                "B2",
                "Story1",
                "300",
                "450",
                "394",
                "3000",
                "40",
                "25",
                "500",
                "100",
                "80",
                "8",
                "175",
            ]
        )

    return csv_path


@pytest.fixture
def sample_json_beams_file(tmp_path):
    """Create a sample JSON file for testing design command."""
    json_path = tmp_path / "beams.json"

    data = {
        "schema_version": "cli-beam-design-input/v1",
        "beams": [
            {
                "beam_id": "B1",
                "story": "Story1",
                "b": 300,
                "D": 500,
                "d": 444,
                "span": 4000,
                "cover": 40,
                "fck": 25,
                "fy": 500,
                "Mu": 150,
                "Vu": 100,
                "stirrup_dia": 8,
                "stirrup_spacing": 150,
            }
        ],
    }

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    return json_path


@pytest.fixture
def sample_design_results_file(tmp_path):
    """Create a sample design results JSON for testing bbs and dxf commands."""
    results_path = tmp_path / "design_results.json"

    from structural_lib.services.beam_pipeline import design_single_beam

    result = design_single_beam(
        units="IS456",
        beam_id="B1",
        story="Story1",
        b_mm=300,
        D_mm=500,
        d_mm=444,
        span_mm=4000,
        cover_mm=40,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=150,
        vu_kn=100,
    )
    data = {
        "schema_version": 1,
        "code": "IS456",
        "units": "IS456",
        "beams": [result.to_dict()],
    }

    with results_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    return results_path


@pytest.fixture
def sample_job_file(tmp_path):
    """Create a sample job JSON for testing job command."""
    job_path = tmp_path / "job.json"

    data = {
        "schema_version": 1,
        "job_id": "test_job_001",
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
            {"case_id": "DL+LL", "mu_knm": 80.0, "vu_kn": 60.0},
            {"case_id": "1.5(DL+LL)", "mu_knm": 120.0, "vu_kn": 200.0},
        ],
    }

    with job_path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    return job_path


# =============================================================================
# Main CLI Tests
# =============================================================================


def test_cli_help():
    """Test main CLI help output."""
    with pytest.raises(SystemExit) as exc:
        cli_main.main(["--help"])
    assert exc.value.code == 0


def test_smart_uses_nested_pipeline_result_without_substituting_defaults(tmp_path):
    """Smart analysis must retain the design result's nested engineering basis."""
    from structural_lib.services.beam_pipeline import (
        BeamDesignOutput,
        design_single_beam,
    )

    produced = design_single_beam(
        units="IS456",
        beam_id="B-NESTED",
        story="Level-4",
        b_mm=300.0,
        D_mm=500.0,
        d_mm=444.0,
        span_mm=4321.0,
        cover_mm=40.0,
        fck_nmm2=30.0,
        fy_nmm2=415.0,
        mu_knm=125.0,
        vu_kn=75.0,
    )
    beam = produced.to_dict()
    assert BeamDesignOutput.from_dict(beam).to_dict() == beam
    payload = {"schema_version": 1, "code": "IS456", "units": "IS456", "beams": [beam]}
    result_path = tmp_path / "nested-result.json"
    output_path = tmp_path / "smart.json"
    result_path.write_text(json.dumps(payload), encoding="utf-8")

    rc = cli_main.main(
        [
            "smart",
            str(result_path),
            "--format",
            "json",
            "--no-cost",
            "--no-suggestions",
            "--no-sensitivity",
            "--no-constructability",
            "-o",
            str(output_path),
        ]
    )

    assert rc == 0
    design = json.loads(output_path.read_text(encoding="utf-8"))["design_result"]
    assert design["beam_id"] == "B-NESTED"
    assert design["story"] == "Level-4"
    assert design["geometry"]["d_mm"] == 444.0
    assert design["geometry"]["cover_mm"] == 40.0
    assert design["geometry"]["span_mm"] == 4321.0
    assert design["materials"] == {"fck_nmm2": 30.0, "fy_nmm2": 415.0}
    assert design["loads"]["mu_knm"] == 125.0
    assert design["loads"]["vu_kn"] == 75.0
    assert design["design_inputs"]["case_id"] == beam["design_inputs"]["case_id"]
    assert design["design_inputs"]["cover_mm"] == beam["design_inputs"]["cover_mm"]
    assert (
        design["result_envelope"]["result_identity"]
        == beam["result_envelope"]["result_identity"]
    )
    assert design["effective_depth_resolution"]["d_mm"] == 444.0
    assert design["detailing"] == beam["detailing"]


def test_smart_accepts_standalone_pipeline_result(tmp_path):
    """A current single-beam pipeline document is not raw parameter input."""
    from structural_lib.services.beam_pipeline import design_single_beam

    beam = design_single_beam(
        units="IS456",
        beam_id="B-STANDALONE",
        story="Level-2",
        b_mm=300.0,
        D_mm=500.0,
        d_mm=444.0,
        span_mm=4321.0,
        cover_mm=40.0,
        fck_nmm2=30.0,
        fy_nmm2=415.0,
        mu_knm=125.0,
        vu_kn=75.0,
    ).to_dict()
    result_path = tmp_path / "standalone-result.json"
    output_path = tmp_path / "smart.json"
    result_path.write_text(json.dumps(beam), encoding="utf-8")

    rc = cli_main.main(
        [
            "smart",
            str(result_path),
            "--format",
            "json",
            "--no-cost",
            "--no-suggestions",
            "--no-sensitivity",
            "--no-constructability",
            "-o",
            str(output_path),
        ]
    )

    assert rc == 0
    design = json.loads(output_path.read_text(encoding="utf-8"))["design_result"]
    assert design["beam_id"] == "B-STANDALONE"
    assert design["geometry"]["d_mm"] == 444.0


def test_smart_rejects_incomplete_standalone_pipeline_marker(tmp_path, capsys):
    """A malformed standalone result must not fall through to raw defaults."""
    result_path = tmp_path / "incomplete-result.json"
    result_path.write_text(json.dumps({"geometry": {}}), encoding="utf-8")

    rc = cli_main.main(["smart", str(result_path), "--no-cost"])

    assert rc == 1
    assert "Unsupported pipeline result schema_version" in capsys.readouterr().err


def test_smart_rejects_result_with_contradictory_design_inputs(
    sample_design_results_file, tmp_path, capsys
):
    """Smart must not analyze a result whose replay input conflicts with geometry."""
    payload = json.loads(sample_design_results_file.read_text(encoding="utf-8"))
    payload["beams"][0]["design_inputs"]["d_mm"] = 450.0
    result_path = tmp_path / "contradictory-result.json"
    result_path.write_text(json.dumps(payload), encoding="utf-8")

    rc = cli_main.main(["smart", str(result_path), "--no-cost"])

    assert rc == 1
    assert "design_inputs 'd_mm' disagrees" in capsys.readouterr().err


def test_smart_restores_only_marked_unavailable_utilizations(tmp_path):
    """The FAIL transport marker restores the native sentinel without defaults."""
    from structural_lib.services.beam_pipeline import (
        BeamDesignOutput,
        design_single_beam,
    )

    beam = design_single_beam(
        units="IS456",
        beam_id="B-FAIL",
        story="Level-2",
        b_mm=300.0,
        D_mm=500.0,
        d_mm=444.0,
        span_mm=4321.0,
        cover_mm=40.0,
        fck_nmm2=30.0,
        fy_nmm2=415.0,
        mu_knm=125.0,
        vu_kn=600.0,
    ).to_dict()
    assert beam["is_ok"] is False
    beam["governing_utilization"] = None
    beam["shear"]["utilization"] = None
    beam["unavailable_utilizations"] = {
        "governing_utilization": {
            "code": "UTILIZATION_NOT_EVALUATED",
            "reason": "At least one governing check has no evaluated utilization.",
        },
        "shear.utilization": {
            "code": "UTILIZATION_NOT_EVALUATED",
            "reason": "Shear check could not establish a finite utilization.",
        },
    }

    restored = BeamDesignOutput.from_dict(beam)

    assert math.isinf(restored.governing_utilization)
    assert math.isinf(restored.shear.utilization)


def test_smart_rejects_governing_marker_without_marked_component(tmp_path):
    """A governing unavailable marker cannot stand in for a failed component."""
    from structural_lib.services.beam_pipeline import (
        BeamDesignOutput,
        design_single_beam,
    )

    beam = design_single_beam(
        units="IS456",
        beam_id="B-GOVERNING",
        story="Level-2",
        b_mm=300.0,
        D_mm=500.0,
        d_mm=444.0,
        span_mm=4321.0,
        cover_mm=40.0,
        fck_nmm2=30.0,
        fy_nmm2=415.0,
        mu_knm=125.0,
        vu_kn=600.0,
    ).to_dict()
    beam["governing_utilization"] = None
    beam["unavailable_utilizations"] = {
        "governing_utilization": {
            "code": "UTILIZATION_NOT_EVALUATED",
            "reason": "At least one governing check has no evaluated utilization.",
        }
    }

    with pytest.raises(ValueError, match="needs a marked unavailable component"):
        BeamDesignOutput.from_dict(beam)


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda beam: beam.pop("geometry"), "missing required field 'geometry'"),
        (
            lambda beam: beam.update({"schema_version": 99}),
            "Unsupported pipeline result schema_version",
        ),
        (
            lambda beam: beam["detailing"].update(is_valid=False),
            "contradicts its failed detailing",
        ),
        (
            lambda beam: beam.update(is_ok="true"),
            "'is_ok' must be a Boolean",
        ),
    ],
)
def test_smart_rejects_incomplete_or_unsupported_pipeline_result(
    sample_design_results_file, tmp_path, capsys, mutate, expected
):
    """Pipeline-result intake must reject absent facts instead of adding defaults."""
    payload = json.loads(sample_design_results_file.read_text(encoding="utf-8"))
    mutate(payload["beams"][0])
    result_path = tmp_path / "invalid-result.json"
    result_path.write_text(json.dumps(payload), encoding="utf-8")

    rc = cli_main.main(["smart", str(result_path), "--no-cost"])

    assert rc == 1
    assert expected in capsys.readouterr().err


def test_smart_default_workflow_preserves_real_overloaded_result(tmp_path):
    from structural_lib.services.beam_pipeline import design_single_beam

    design = design_single_beam(
        units="IS456",
        beam_id="OVERLOADED",
        story="L4",
        case_id="ULS-7",
        b_mm=300.0,
        D_mm=500.0,
        d_mm=457.0,
        span_mm=4321.0,
        cover_mm=25.0,
        fck_nmm2=25.0,
        fy_nmm2=500.0,
        mu_knm=2000.0,
        vu_kn=75.0,
        d_dash_mm=43.0,
        include_detailing=False,
    )
    source = design.to_dict()
    input_path, output_path = tmp_path / "failed.json", tmp_path / "smart.json"
    input_path.write_text(json.dumps(source, allow_nan=False), encoding="utf-8")

    assert (
        cli_main.main(
            [
                "smart",
                str(input_path),
                "--format",
                "json",
                "-o",
                str(output_path),
            ]
        )
        == 0
    )
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert json.loads(json.dumps(payload, allow_nan=False)) == payload
    assert payload["design_result"] == source
    assert payload["summary"]["design_status"] == "FAIL"
    assert payload["summary"]["governing_utilization"] is None
    assert payload["metadata"]["unavailable_analyses"]["sensitivity"]["code"] == (
        "UTILIZATION_NOT_EVALUATED"
    )


def test_cli_requires_command():
    """Test that CLI requires a subcommand."""
    with pytest.raises(SystemExit):
        cli_main.main([])


# =============================================================================
# Design Command Tests
# =============================================================================


def test_design_missing_args_exit_code():
    """Missing required args should exit with code 2 (argparse)."""
    with pytest.raises(SystemExit) as exc:
        cli_main.main(["design"])
    assert exc.value.code == 2


def test_cli_catches_pipeline_unit_errors(
    sample_csv_file, tmp_path, monkeypatch, capsys
):
    from structural_lib.core.validation import validate_units

    def reject_units(*args, **kwargs):
        validate_units("invalid-units")

    monkeypatch.setattr(cli_main.cli_design, "design_cli_project_v1", reject_units)
    output = tmp_path / "rejected.json"
    assert cli_main.main(["design", str(sample_csv_file), "-o", str(output)]) == 1
    err = capsys.readouterr().err
    assert "Units error:" in err and "invalid-units" in err
    assert "Traceback" not in err
    assert not output.exists()


def test_cli_detail_uses_pipeline_schema_default(tmp_path, monkeypatch):
    from structural_lib.services.beam_pipeline import SCHEMA_VERSION

    source = tmp_path / "input.json"
    source.write_text("{}", encoding="utf-8")
    output = tmp_path / "details.json"
    # Isolate the CLI writer from the calculation's separate input contract.
    monkeypatch.setattr(cli_main.api, "compute_detailing", lambda _: [])
    assert cli_main.main(["detail", str(source), "-o", str(output)]) == 0
    assert (
        json.loads(output.read_text(encoding="utf-8"))["schema_version"]
        == SCHEMA_VERSION
    )


def test_design_from_csv(sample_csv_file, tmp_path):
    """Test design command with CSV input."""
    output_file = tmp_path / "results.json"

    rc = cli_main.main(["design", str(sample_csv_file), "-o", str(output_file)])

    assert rc == 0
    assert output_file.exists()

    # Verify output content
    with output_file.open("r") as f:
        data = json.load(f)

    assert data["schema_version"] == 1
    assert data["code"] == "IS456"
    assert len(data["beams"]) == 2
    assert data["beams"][0]["beam_id"] == "B1"
    assert data["beams"][1]["beam_id"] == "B2"
    assert "flexure" in data["beams"][0]
    assert "shear" in data["beams"][0]
    assert "detailing" in data["beams"][0]


def test_design_units_conversion_boundary(tmp_path):
    """Design output should reflect kN/kN-m inputs at the CLI boundary."""
    csv_path = tmp_path / "units_boundary.csv"
    output_file = tmp_path / "results.json"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "BeamID",
                "Story",
                "b",
                "D",
                "eff_d",
                "Span",
                "Cover",
                "fck",
                "fy",
                "Mu",
                "Vu",
                "Stirrup_Dia",
                "Stirrup_Spacing",
            ]
        )
        writer.writerow(
            [
                "B1",
                "S1",
                "200",
                "450",
                "396",
                "4000",
                "40",
                "25",
                "500",
                "50",
                "80",
                "8",
                "150",
            ]
        )

    rc = cli_main.main(["design", str(csv_path), "-o", str(output_file)])

    assert rc == 0
    assert output_file.exists()

    payload = json.loads(output_file.read_text(encoding="utf-8"))
    beam = payload["beams"][0]

    assert beam["loads"]["mu_knm"] == 50.0
    assert beam["loads"]["vu_kn"] == 80.0
    assert beam["shear"]["tau_v_nmm2"] == pytest.approx(
        1.0101010101010102, rel=0.0, abs=1e-6
    )


def test_design_rejects_generated_depth_mismatch(tmp_path, capsys):
    """A CLI design+BBS artifact must bind strength depth to generated bars."""
    input_path = tmp_path / "unbound-depth.csv"
    output_path = tmp_path / "result.json"
    _write_cli_csv(
        input_path,
        [["B1", "S1", 300, 500, 460, 4000, 40, 25, 500, 150, 100, 8, 150]],
    )

    rc = cli_main.main(["design", str(input_path), "-o", str(output_path)])

    captured = capsys.readouterr()
    assert rc != 0
    assert not output_path.exists()
    assert "DETAILING_EFFECTIVE_DEPTH_MISMATCH" in captured.err


@pytest.mark.parametrize(
    ("case_name", "headers", "rows", "expected_code"),
    [
        (
            "malformed_only",
            _STRICT_CLI_HEADERS,
            [["B1", "S1", "BAD", 500, 450, 4000, 40, 25, 500, 150, 80, 8, 150]],
            "import.malformed_number",
        ),
        (
            "mixed_validity",
            _STRICT_CLI_HEADERS,
            [
                _STRICT_CLI_ROW,
                ["B2", "S1", "BAD", 500, 450, 4000, 40, 25, 500, 150, 80, 8, 150],
            ],
            "import.malformed_number",
        ),
        ("empty", _STRICT_CLI_HEADERS, [], "import.adapter_row_loss"),
        (
            "missing_depth_basis",
            [header for header in _STRICT_CLI_HEADERS if header != "eff_d"],
            [["B1", "S1", 300, 500, 4000, 40, 25, 500, 150, 80, 8, 150]],
            "CLI_DESIGN_REQUIRED_DEPTH_BASIS",
        ),
        (
            "unknown_field",
            [*_STRICT_CLI_HEADERS, "mystery"],
            [[*_STRICT_CLI_ROW, "value"]],
            "CLI_DESIGN_UNKNOWN_FIELD",
        ),
        (
            "duplicate_identity",
            _STRICT_CLI_HEADERS,
            [_STRICT_CLI_ROW, _STRICT_CLI_ROW],
            "import.duplicate_record_id",
        ),
    ],
)
def test_design_blocked_csv_never_calculates_or_writes_partial_output(
    case_name, headers, rows, expected_code, tmp_path, monkeypatch, capsys
):
    input_path = tmp_path / f"{case_name}.csv"
    output_path = tmp_path / "result.json"
    _write_cli_csv(input_path, rows, headers)
    calls = 0

    def forbidden_calculation(**_kwargs):
        nonlocal calls
        calls += 1
        raise AssertionError("calculation must not run for blocked CLI input")

    monkeypatch.setattr(
        cli_main.cli_design.beam_pipeline,
        "design_single_beam",
        forbidden_calculation,
    )

    rc = cli_main.main(["design", str(input_path), "-o", str(output_path)])
    captured = capsys.readouterr()

    assert rc != 0
    assert calls == 0
    assert not output_path.exists()
    assert captured.out == ""
    assert expected_code in captured.err
    assert "Design complete" not in captured.err


def test_design_non_finite_json_blocks_before_calculation(
    tmp_path, monkeypatch, capsys
):
    input_path = tmp_path / "nonfinite.json"
    output_path = tmp_path / "result.json"
    input_path.write_text(
        '{"schema_version":"cli-beam-design-input/v1","beams":['
        '{"beam_id":"B1","story":"S1","b":300,"D":500,"d":NaN,'
        '"span":4000,"cover":40,"fck":25,"fy":500,"Mu":150,"Vu":80,'
        '"stirrup_dia":8,"stirrup_spacing":150}]}',
        encoding="utf-8",
    )

    monkeypatch.setattr(
        cli_main.cli_design.beam_pipeline,
        "design_single_beam",
        lambda **_kwargs: pytest.fail("calculation ran for non-finite input"),
    )

    rc = cli_main.main(["design", str(input_path), "-o", str(output_path)])
    captured = capsys.readouterr()

    assert rc != 0
    assert not output_path.exists()
    assert captured.out == ""
    assert "CLI_DESIGN_MALFORMED_JSON" in captured.err


def test_design_duplicate_json_key_is_rejected(tmp_path, capsys):
    input_path = tmp_path / "duplicate-key.json"
    input_path.write_text(
        '{"schema_version":"cli-beam-design-input/v1","beams":[],"beams":[]}',
        encoding="utf-8",
    )

    rc = cli_main.main(["design", str(input_path)])
    captured = capsys.readouterr()

    assert rc != 0
    assert captured.out == ""
    assert "CLI_DESIGN_DUPLICATE_JSON_KEY" in captured.err


def test_design_auto_format_blocks_ambiguous_adapter(tmp_path, capsys):
    input_path = tmp_path / "ambiguous.csv"
    _write_cli_csv(
        input_path,
        [["S1", "B1", 300, 500, 450, 4000, 40, 25, 500, 150, 80, 8, 150]],
        [
            "Story",
            "Label",
            "b",
            "D",
            "eff_d",
            "Span",
            "Cover",
            "fck",
            "fy",
            "Mu",
            "Vu",
            "Stirrup_Dia",
            "Stirrup_Spacing",
        ],
    )

    rc = cli_main.main(["design", str(input_path), "--input-format", "auto"])
    captured = capsys.readouterr()

    assert rc != 0
    assert captured.out == ""
    assert "import.ambiguous_format" in captured.err


def test_design_complete_depth_basis_derives_effective_depth(tmp_path):
    input_path = tmp_path / "derived-depth.csv"
    output_path = tmp_path / "result.json"
    headers = [header for header in _STRICT_CLI_HEADERS if header != "eff_d"] + [
        "tension_bar_diameter_mm"
    ]
    _write_cli_csv(
        input_path,
        [["B1", "S1", 300, 500, 4000, 40, 25, 500, 150, 80, 8, 150, 16]],
        headers,
    )

    rc = cli_main.main(["design", str(input_path), "-o", str(output_path)])

    assert rc == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["beams"][0]["geometry"]["d_mm"] == 444.0


def test_cli_retains_derived_bar_diameter_and_report_evidence(tmp_path, capsys):
    source = tmp_path / "derived-20.csv"
    design = tmp_path / "design.json"
    detail = tmp_path / "detail.json"
    bbs = tmp_path / "bbs.csv"
    report = tmp_path / "report.html"
    headers = [header for header in _STRICT_CLI_HEADERS if header != "eff_d"] + [
        "tension_bar_diameter_mm"
    ]
    _write_cli_csv(
        source,
        [["B1", "S1", 300, 550, 6000, 40, 25, 500, 160, 90, 8, 150, 20]],
        headers,
    )
    assert cli_main.main(["design", str(source), "-o", str(design)]) == 0
    payload = json.loads(design.read_text())
    beam = payload["beams"][0]
    assert beam["geometry"]["d_mm"] == 492
    assert {bar["diameter"] for bar in beam["detailing"]["bottom_bars"]} == {20}
    assert cli_main.main(["detail", str(design), "-o", str(detail)]) == 0
    detailed = json.loads(detail.read_text())["beams"][0]
    assert {bar["diameter_mm"] for bar in detailed["bottom_bars"]} == {20}
    assert cli_main.main(["bbs", str(design), "-o", str(bbs)]) == 0
    schedule = list(csv.DictReader(bbs.read_text().splitlines()))
    assert len([row for row in schedule if "-B-" in row["bar_mark"]]) == 3
    assert all(
        float(row["diameter_mm"]) == 20 for row in schedule if "-B-" in row["bar_mark"]
    )
    assert (
        cli_main.main(["report", str(design), "--format", "html", "-o", str(report)])
        == 0
    )
    contents = report.read_text()
    assert "QUALIFIED REVIEW REQUIRED" in contents
    assert "Engineering status:</strong> PASS" in contents
    assert "Detailing status:</strong> ACCEPTED" in contents
    assert "<td>S1_B1</td><td>160.00</td><td>90.00</td>" in contents
    assert "Required and Provided Steel by Zone" in contents
    report_json = tmp_path / "report.json"
    assert cli_main.main(["report", str(design), "-o", str(report_json)]) == 0
    report_beam = json.loads(report_json.read_text(encoding="utf-8"))["beams"][0]
    assert report_beam["result_envelope"] == beam["result_envelope"]
    assert report_beam["detailing_status"] == "ACCEPTED"
    for name, bar in zip(
        ("Start", "Midspan", "End"), detailed["bottom_bars"], strict=True
    ):
        required = beam["flexure"]["ast_required_mm2"]
        provided = bar["count"] * math.pi * bar["diameter_mm"] ** 2 / 4
        zone = next(zone for zone in report_beam["steel_zones"] if zone["zone"] == name)
        assert zone["tension_required_mm2"] == required
        assert zone["tension_provided_mm2"] == pytest.approx(provided)
        assert (
            f"<th scope='row'>{name}</th><td>{required:,.2f}</td><td>{provided:,.2f}</td>"
            in contents
        )

    beam["effective_depth_resolution"]["effective_depth_basis"][
        "tension_bar_diameter_mm"
    ] = 16
    design.write_text(json.dumps(payload))
    assert cli_main.main(["detail", str(design), "-o", str(detail)]) != 0
    assert "DETAILING_EFFECTIVE_DEPTH_MISMATCH" in capsys.readouterr().err


def test_design_depth_boundary_keeps_canonical_engineering_failure(tmp_path):
    input_path = tmp_path / "depth-boundary.json"
    output_path = tmp_path / "result.json"
    input_path.write_text(
        json.dumps(
            {
                "schema_version": "cli-beam-design-input/v1",
                "beams": [
                    {
                        "member_id": "B-BOUNDARY",
                        "story": "L1",
                        "b_mm": 300.0,
                        "D_mm": 500.0,
                        "span_mm": 5000.0,
                        "clear_cover_mm": 40.0,
                        "stirrup_diameter_mm": 8.0,
                        "stirrup_spacing_mm": 150.0,
                        "tension_bar_diameter_mm": 18.0,
                        "mu_knm": 150.0,
                        "vu_kn": 420.0,
                        "fck_nmm2": 25.0,
                        "fy_nmm2": 500.0,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    rc = cli_main.main(["design", str(input_path), "-o", str(output_path)])

    assert rc == 0
    beam = json.loads(output_path.read_text(encoding="utf-8"))["beams"][0]
    assert beam["geometry"]["d_mm"] == 443.0
    assert beam["effective_depth_resolution"]["source"] == "DERIVED"
    assert beam["result_envelope"]["engineering_status"] == "FAIL"
    assert beam["result_envelope"]["overall_status"] == "FAIL"


def test_design_with_deflection(sample_csv_file, tmp_path):
    """Deflection flag should populate serviceability fields."""
    output_file = tmp_path / "results.json"

    rc = cli_main.main(
        ["design", str(sample_csv_file), "-o", str(output_file), "--deflection"]
    )

    assert rc == 0
    assert output_file.exists()

    with output_file.open("r") as f:
        data = json.load(f)

    svc = data["beams"][0]["serviceability"]
    assert svc["deflection_status"] in {"ok", "fail"}
    assert svc["deflection_ok"] is not None


@pytest.mark.parametrize("collision", ["input", "summary", "insights"])
def test_design_rejects_overlapping_paths(sample_csv_file, tmp_path, capsys, collision):
    output = tmp_path / "design.json"
    output.write_text("earlier result", encoding="utf-8")
    source = sample_csv_file.read_bytes()
    command = ["design", str(sample_csv_file)]
    if collision == "input":
        command += ["-o", str(sample_csv_file)]
    elif collision == "summary":
        command += ["-o", str(output), "--summary", str(output)]
    else:
        insights = tmp_path / "design_insights.json"
        command += ["-o", str(output), "--insights", "--summary", str(insights)]

    assert cli_main.main(command) == 2
    captured = capsys.readouterr()
    assert "Use distinct paths" in captured.err
    assert not captured.out
    assert sample_csv_file.read_bytes() == source
    assert output.read_text(encoding="utf-8") == "earlier result"


def test_design_summary_csv(sample_csv_file, tmp_path):
    """Summary CSV should be written when requested."""
    output_file = tmp_path / "results.json"
    summary_file = tmp_path / "summary.csv"

    rc = cli_main.main(
        [
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
            "--summary",
            str(summary_file),
        ]
    )

    assert rc == 0
    assert summary_file.exists()

    with summary_file.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) == 2
    assert "beam_id" in rows[0]
    assert "governing_utilization" in rows[0]


def test_design_summary_default_path(sample_csv_file, tmp_path, monkeypatch):
    """Summary CSV should default to CWD when no path provided."""
    monkeypatch.chdir(tmp_path)

    rc = cli_main.main(["design", str(sample_csv_file), "--summary"])

    assert rc == 0
    summary_path = tmp_path / "design_summary.csv"
    assert summary_path.exists()


def test_design_summary_csv_default_path(sample_csv_file, tmp_path):
    """Summary CSV with default path (next to output file)."""
    output_file = tmp_path / "results.json"

    rc = cli_main.main(
        [
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
            "--summary",
        ]
    )

    assert rc == 0
    default_summary = tmp_path / "design_summary.csv"
    assert default_summary.exists()


def test_design_with_crack_width_params(sample_csv_file, tmp_path):
    """Crack width params should populate serviceability fields."""
    output_file = tmp_path / "results.json"
    params_file = tmp_path / "crack_width.json"
    params_file.write_text(
        json.dumps(
            {
                "acr_mm": 120.0,
                "cmin_mm": 25.0,
                "h_mm": 500.0,
                "x_mm": 200.0,
                "epsilon_m": 0.001,
                "fs_service_nmm2": 200,
            }
        )
    )

    rc = cli_main.main(
        [
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
            "--crack-width-params",
            str(params_file),
        ]
    )

    # A single 500 mm crack section must not silently apply to the 450 mm beam.
    assert rc != 0 and not output_file.exists()
    with sample_csv_file.open() as source:
        records = list(csv.reader(source))
    with sample_csv_file.open("w", newline="") as target:
        csv.writer(target).writerows(records[:2])
    rc = cli_main.main(
        [
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
            "--crack-width-params",
            str(params_file),
        ]
    )
    assert rc == 0
    assert output_file.exists()

    with output_file.open("r") as f:
        data = json.load(f)

    svc = data["beams"][0]["serviceability"]
    assert svc["crack_width_status"] in {"ok", "fail"}
    assert svc["crack_width_ok"] is not None


def test_design_crack_width_params_not_found(sample_csv_file, tmp_path):
    """Error when crack width params file does not exist."""
    output_file = tmp_path / "results.json"

    rc = cli_main.main(
        [
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
            "--crack-width-params",
            str(tmp_path / "nonexistent.json"),
        ]
    )

    assert rc == 1


def test_design_crack_width_params_invalid(sample_csv_file, tmp_path):
    """Error when crack width params is not a JSON object."""
    output_file = tmp_path / "results.json"
    params_file = tmp_path / "invalid.json"
    params_file.write_text('["not", "an", "object"]')

    rc = cli_main.main(
        [
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
            "--crack-width-params",
            str(params_file),
        ]
    )

    assert rc == 1


def test_design_from_json(sample_json_beams_file, tmp_path):
    """Test design command with JSON input."""
    output_file = tmp_path / "results.json"

    rc = cli_main.main(["design", str(sample_json_beams_file), "-o", str(output_file)])

    assert rc == 0
    assert output_file.exists()

    with output_file.open("r") as f:
        data = json.load(f)

    assert len(data["beams"]) == 1
    assert data["beams"][0]["beam_id"] == "B1"


def test_design_missing_input():
    """Test design command with missing input file."""
    rc = cli_main.main(["design", "nonexistent.csv", "-o", "output.json"])

    assert rc == 1


def test_design_unsupported_format(tmp_path):
    """Test design command with unsupported file format."""
    bad_file = tmp_path / "data.txt"
    bad_file.write_text("some data")

    rc = cli_main.main(["design", str(bad_file), "-o", str(tmp_path / "output.json")])

    assert rc == 2


def test_design_stdout_output(sample_csv_file, capsys):
    """Test design command output to stdout."""
    rc = cli_main.main(["design", str(sample_csv_file)])

    assert rc == 0

    captured = capsys.readouterr()
    # Verify JSON was printed to stdout
    data = json.loads(captured.out)
    assert "beams" in data
    assert len(data["beams"]) == 2


# =============================================================================
# BBS Command Tests
# =============================================================================


def test_bbs_to_csv(sample_design_results_file, tmp_path):
    """Test bbs command with CSV output."""
    output_file = tmp_path / "bbs.csv"

    rc = cli_main.main(["bbs", str(sample_design_results_file), "-o", str(output_file)])

    assert rc == 0
    assert output_file.exists()

    # Verify CSV content
    with output_file.open("r") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    assert len(rows) > 0
    # Check expected columns
    assert "bar_mark" in rows[0]
    assert "member_id" in rows[0]
    assert "diameter_mm" in rows[0]
    assert "cut_length_mm" in rows[0]
    assert "total_weight_kg" in rows[0]


def test_bbs_to_json(sample_design_results_file, tmp_path):
    """Test bbs command with JSON output."""
    output_file = tmp_path / "bbs.json"

    rc = cli_main.main(["bbs", str(sample_design_results_file), "-o", str(output_file)])

    assert rc == 0
    assert output_file.exists()

    # Verify JSON content
    with output_file.open("r") as f:
        data = json.load(f)

    assert "items" in data
    assert "summary" in data
    assert len(data["items"]) > 0


def test_bbs_stdout_output(sample_design_results_file, capsys):
    """Test bbs command output to stdout."""
    rc = cli_main.main(["bbs", str(sample_design_results_file)])

    assert rc == 0

    captured = capsys.readouterr()
    # Verify CSV was printed
    lines = captured.out.strip().split("\n")
    assert len(lines) > 1  # Header + data rows
    assert "bar_mark" in lines[0]


def test_bbs_missing_input():
    """Test bbs command with missing input file."""
    rc = cli_main.main(["bbs", "nonexistent.json", "-o", "bbs.csv"])

    assert rc == 1


def test_bbs_empty_beams(tmp_path):
    """Test bbs command with empty beams array."""
    empty_file = tmp_path / "empty.json"
    empty_file.write_text('{"beams": []}')

    rc = cli_main.main(["bbs", str(empty_file), "-o", str(tmp_path / "bbs.csv")])

    assert rc == 1


# =============================================================================
# Detail Command Tests
# =============================================================================


def test_detail_to_json(sample_design_results_file, tmp_path):
    """Test detail command with JSON output."""
    output_file = tmp_path / "detail.json"

    rc = cli_main.main(
        ["detail", str(sample_design_results_file), "-o", str(output_file)]
    )

    assert rc == 0
    assert output_file.exists()

    data = json.loads(output_file.read_text(encoding="utf-8"))
    assert data["beams"]
    assert data["beams"][0]["beam_id"] == "B1"


def test_detail_missing_input():
    """Test detail command with missing input file."""
    rc = cli_main.main(["detail", "nonexistent.json"])

    assert rc == 1


# =============================================================================
# DXF Command Tests
# =============================================================================


def test_dxf_requires_output():
    """Test dxf command requires output argument."""
    with pytest.raises(SystemExit):
        cli_main.main(["dxf", "input.json"])


def test_dxf_missing_input(tmp_path):
    """Test dxf command with missing input file."""
    rc = cli_main.main(["dxf", "nonexistent.json", "-o", str(tmp_path / "output.dxf")])

    assert rc == 1


def test_dxf_generation(sample_design_results_file, tmp_path):
    """Test dxf command with valid input."""
    # Import to check if ezdxf is available
    from structural_lib.services import dxf_export

    if not dxf_export.EZDXF_AVAILABLE:
        pytest.skip("ezdxf not installed")

    output_file = tmp_path / "beam.dxf"

    rc = cli_main.main(["dxf", str(sample_design_results_file), "-o", str(output_file)])

    assert rc == 0
    assert output_file.exists()
    assert output_file.stat().st_size > 0
    doc = dxf_export.ezdxf.readfile(output_file)
    texts = {entity.dxf.text for entity in doc.modelspace().query("TEXT")}
    assert "REINFORCEMENT LAYOUT - REVIEW ONLY" in texts
    assert "PROJECT APPROVAL: NONE RECORDED" in texts


@pytest.mark.parametrize("title_block", [False, True])
def test_combined_cli_artifacts_qualify_repeated_member_ids(tmp_path, title_block):
    """Combined BBS/DXF artifacts keep stories distinct for repeated labels."""
    from structural_lib.services import dxf_export

    if not dxf_export.EZDXF_AVAILABLE:
        pytest.skip("ezdxf not installed")

    source = tmp_path / "repeated.csv"
    design = tmp_path / "design.json"
    schedule = tmp_path / "schedule.csv"
    drawing = tmp_path / "drawing.dxf"
    diff = tmp_path / "mark-diff.json"
    _write_cli_csv(
        source,
        [
            ["B1", "S1", 300, 550, 6000, 40, 25, 500, 160, 90, 8, 150, 20],
            ["B1", "S2", 300, 550, 4500, 40, 25, 500, 160, 90, 8, 150, 20],
        ],
        headers=[header for header in _STRICT_CLI_HEADERS if header != "eff_d"]
        + ["tension_bar_diameter_mm"],
    )

    assert cli_main.main(["design", str(source), "-o", str(design)]) == 0
    assert cli_main.main(["bbs", str(design), "-o", str(schedule)]) == 0
    rows = list(csv.DictReader(schedule.read_text(encoding="utf-8").splitlines()))
    data_rows = [row for row in rows if row["member_id"]]
    marks = {row["bar_mark"] for row in data_rows}
    assert {row["member_id"] for row in data_rows} == {"S1_B1", "S2_B1"}
    assert len(marks) == 18
    assert all(mark.startswith(("S1-B1-", "S2-B1-")) for mark in marks)

    drawing_args = ["dxf", str(design), "-o", str(drawing)]
    if title_block:
        drawing_args.append("--title-block")
    assert cli_main.main(drawing_args) == 0
    doc = dxf_export.ezdxf.readfile(drawing)
    texts = [entity.dxf.text for entity in doc.modelspace().query("TEXT")]
    assert texts.count("REINFORCEMENT LAYOUT - REVIEW ONLY") == 1
    assert texts.count("PROJECT APPROVAL: NONE RECORDED") == 1
    assert (
        cli_main.main(
            [
                "mark-diff",
                "--bbs",
                str(schedule),
                "--dxf",
                str(drawing),
                "--format",
                "json",
                "-o",
                str(diff),
            ]
        )
        == 0
    )
    assert json.loads(diff.read_text(encoding="utf-8"))["summary"] == {
        "beams_checked": 2,
        "bbs_marks": 18,
        "dxf_marks": 18,
        "missing_in_dxf": 0,
        "extra_in_dxf": 0,
    }


def test_dxf_title_block(sample_design_results_file, tmp_path):
    """Title block option should create BORDER layer and title text."""
    from structural_lib.services import dxf_export

    if not dxf_export.EZDXF_AVAILABLE:
        pytest.skip("ezdxf not installed")

    output_file = tmp_path / "beam_title.dxf"

    rc = cli_main.main(
        [
            "dxf",
            str(sample_design_results_file),
            "-o",
            str(output_file),
            "--title-block",
            "--title",
            "Beam Sheet",
        ]
    )

    assert rc == 0
    assert output_file.exists()

    doc = dxf_export.ezdxf.readfile(str(output_file))
    assert "BORDER" in doc.layers

    texts = [e.dxf.text for e in doc.modelspace().query("TEXT")]
    assert any("Beam Sheet" in text for text in texts)
    assert "REINFORCEMENT LAYOUT - REVIEW ONLY" in texts
    assert "PROJECT APPROVAL: NONE RECORDED" in texts


def test_dxf_without_ezdxf(sample_design_results_file, tmp_path, monkeypatch):
    """Test dxf command when ezdxf is not available."""
    from structural_lib.services import dxf_export

    # Mock ezdxf as unavailable
    monkeypatch.setattr(dxf_export, "EZDXF_AVAILABLE", False)

    rc = cli_main.main(
        ["dxf", str(sample_design_results_file), "-o", str(tmp_path / "output.dxf")]
    )

    assert rc == 1


def test_mark_diff_missing_bbs(tmp_path):
    """Test mark-diff command with missing BBS file."""
    dxf_path = tmp_path / "drawings.dxf"
    dxf_path.write_text("", encoding="utf-8")

    rc = cli_main.main(
        ["mark-diff", "--bbs", str(tmp_path / "missing.csv"), "--dxf", str(dxf_path)]
    )

    assert rc == 1


def test_mark_diff_missing_dxf(tmp_path):
    """Test mark-diff command with missing DXF file."""
    bbs_path = tmp_path / "schedule.csv"
    bbs_path.write_text("", encoding="utf-8")

    rc = cli_main.main(
        ["mark-diff", "--bbs", str(bbs_path), "--dxf", str(tmp_path / "missing.dxf")]
    )

    assert rc == 1


def test_mark_diff_without_ezdxf(tmp_path, monkeypatch):
    """Test mark-diff command when ezdxf is not installed."""
    from structural_lib.services import dxf_export

    bbs_path = tmp_path / "schedule.csv"
    dxf_path = tmp_path / "drawings.dxf"
    bbs_path.write_text("", encoding="utf-8")
    dxf_path.write_text("", encoding="utf-8")

    monkeypatch.setattr(dxf_export, "EZDXF_AVAILABLE", False)

    rc = cli_main.main(["mark-diff", "--bbs", str(bbs_path), "--dxf", str(dxf_path)])

    assert rc == 1


def test_mark_diff_json_output(tmp_path, monkeypatch):
    """Test mark-diff command JSON output."""
    from structural_lib.services import dxf_export

    bbs_path = tmp_path / "schedule.csv"
    dxf_path = tmp_path / "drawings.dxf"
    out_path = tmp_path / "mark_diff.json"
    bbs_path.write_text("", encoding="utf-8")
    dxf_path.write_text("", encoding="utf-8")

    def _fake_compare(_bbs, _dxf):
        return {"ok": True, "summary": {"beams_checked": 1}}

    monkeypatch.setattr(dxf_export, "EZDXF_AVAILABLE", True)
    monkeypatch.setattr(dxf_export, "compare_bbs_dxf_marks", _fake_compare)

    rc = cli_main.main(
        [
            "mark-diff",
            "--bbs",
            str(bbs_path),
            "--dxf",
            str(dxf_path),
            "--format",
            "json",
            "-o",
            str(out_path),
        ]
    )

    assert rc == 0
    payload = json.loads(out_path.read_text(encoding="utf-8"))
    assert payload["ok"] is True


def test_mark_diff_text_fail(tmp_path, monkeypatch, capsys):
    """Test mark-diff command text output on failure."""
    from structural_lib.services import dxf_export

    bbs_path = tmp_path / "schedule.csv"
    dxf_path = tmp_path / "drawings.dxf"
    bbs_path.write_text("", encoding="utf-8")
    dxf_path.write_text("", encoding="utf-8")

    def _fake_compare(_bbs, _dxf):
        return {"ok": False, "summary": {"beams_checked": 0}}

    monkeypatch.setattr(dxf_export, "EZDXF_AVAILABLE", True)
    monkeypatch.setattr(dxf_export, "compare_bbs_dxf_marks", _fake_compare)

    rc = cli_main.main(["mark-diff", "--bbs", str(bbs_path), "--dxf", str(dxf_path)])

    assert rc == 2
    output = capsys.readouterr().out
    assert "FAIL" in output


# =============================================================================
# Job Command Tests
# =============================================================================


def test_job_requires_output():
    """Test job command requires output argument."""
    with pytest.raises(SystemExit):
        cli_main.main(["job", "job.json"])


def test_job_missing_input(tmp_path):
    """Test job command with missing input file."""
    rc = cli_main.main(["job", "nonexistent.json", "-o", str(tmp_path / "output")])

    assert rc == 1


def test_job_execution(sample_job_file, tmp_path):
    """Test job command with valid job file."""
    output_dir = tmp_path / "job_output"

    rc = cli_main.main(["job", str(sample_job_file), "-o", str(output_dir)])

    assert rc == 0
    assert output_dir.exists()

    # Check that job runner created expected outputs
    # Job runner creates subfolders like design/, deliverables/, etc.
    csv_files = list(output_dir.rglob("*.csv"))
    json_files = list(output_dir.rglob("*.json"))

    # Should have at least some output files
    assert len(csv_files) > 0 or len(json_files) > 0


def test_failed_job_rerun_preserves_the_previous_inputs_and_results(
    sample_job_file, tmp_path, capsys
):
    output_dir = tmp_path / "job_output"
    assert cli_main.main(["job", str(sample_job_file), "-o", str(output_dir)]) == 0
    original = {
        path.relative_to(output_dir): path.read_bytes()
        for path in output_dir.rglob("*")
        if path.is_file()
    }
    invalid_job = json.loads(sample_job_file.read_text(encoding="utf-8"))
    invalid_job["job_id"] = "rejected-rerun"
    invalid_job["beam"]["b_mm"] = None
    invalid_file = tmp_path / "invalid_job.json"
    invalid_file.write_text(json.dumps(invalid_job), encoding="utf-8")

    assert cli_main.main(["job", str(invalid_file), "-o", str(output_dir)]) == 1
    assert {name: (output_dir / name).read_bytes() for name in original} == original
    capsys.readouterr()
    assert cli_main.main(["report", str(output_dir)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["job_id"] != invalid_job["job_id"]
    assert payload["beam"]["b_mm"] is not None


def test_validate_job_auto(sample_job_file):
    """Validate job.json with auto detection."""
    rc = cli_main.main(["validate", str(sample_job_file)])
    assert rc == 0


def test_validate_results_auto(sample_design_results_file):
    """Validate results.json with auto detection."""
    rc = cli_main.main(["validate", str(sample_design_results_file)])
    assert rc == 0


def test_validate_missing_input(tmp_path):
    """Validate command with missing input file."""
    rc = cli_main.main(["validate", str(tmp_path / "missing.json")])
    assert rc == 1


def test_validate_auto_unknown_type(tmp_path):
    """Validate command with unknown JSON type."""
    path = tmp_path / "unknown.json"
    path.write_text(json.dumps({"foo": 1}), encoding="utf-8")

    rc = cli_main.main(["validate", str(path)])
    assert rc == 1


def test_validate_json_output(sample_job_file, tmp_path):
    """Validate job.json and write JSON report to file."""
    output_path = tmp_path / "validation.json"

    rc = cli_main.main(
        ["validate", str(sample_job_file), "--format", "json", "-o", str(output_path)]
    )

    assert rc == 0
    payload = json.loads(output_path.read_text(encoding="utf-8"))
    assert payload["ok"] is True


def test_validate_results_errors_output(tmp_path, capsys):
    """Validate results.json with errors and capture text output."""
    path = tmp_path / "bad_results.json"
    path.write_text(
        json.dumps({"schema_version": 1, "code": "IS456", "beams": []}, indent=2),
        encoding="utf-8",
    )

    rc = cli_main.main(["validate", str(path), "--type", "results"])

    assert rc == 2
    output = capsys.readouterr().out
    assert "Errors:" in output


# =============================================================================
# Report Command Tests
# =============================================================================


@pytest.fixture
def sample_job_output_dir(tmp_path, sample_job_file):
    """Create a job output folder by running the job command."""
    output_dir = tmp_path / "job_output_for_report"
    rc = cli_main.main(["job", str(sample_job_file), "-o", str(output_dir)])
    assert rc == 0
    assert output_dir.exists()
    return output_dir


def test_report_missing_output_dir(tmp_path):
    """Test report command with missing output directory."""
    rc = cli_main.main(["report", str(tmp_path / "nonexistent_dir")])
    assert rc == 1


def test_report_json_to_stdout(sample_job_output_dir, capsys):
    """Test report command outputs JSON to stdout."""
    rc = cli_main.main(["report", str(sample_job_output_dir), "--format=json"])
    assert rc == 0

    captured = capsys.readouterr()
    # Should be valid JSON
    output = json.loads(captured.out)
    assert "job_id" in output
    assert "is_ok" in output


def test_report_json_to_file(sample_job_output_dir, tmp_path):
    """Test report command writes JSON to file."""
    out_file = tmp_path / "report.json"
    rc = cli_main.main(
        ["report", str(sample_job_output_dir), "--format=json", "-o", str(out_file)]
    )
    assert rc == 0
    assert out_file.exists()

    with out_file.open("r", encoding="utf-8") as f:
        data = json.load(f)
    assert "job_id" in data


def test_report_html_format(sample_job_output_dir, capsys):
    """Test report command with HTML format."""
    rc = cli_main.main(["report", str(sample_job_output_dir), "--format=html"])
    assert rc == 0

    captured = capsys.readouterr()
    assert "<!DOCTYPE html>" in captured.out
    assert "Beam Design Report" in captured.out


def test_report_html_to_file(sample_job_output_dir, tmp_path):
    """Test report command writes HTML to file."""
    out_file = tmp_path / "report.html"
    rc = cli_main.main(
        ["report", str(sample_job_output_dir), "--format=html", "-o", str(out_file)]
    )
    assert rc == 0
    assert out_file.exists()

    content = out_file.read_text(encoding="utf-8")
    assert "<!DOCTYPE html>" in content


def test_report_default_format_is_json(sample_job_output_dir, capsys):
    """Test that default format is JSON."""
    rc = cli_main.main(["report", str(sample_job_output_dir)])
    assert rc == 0

    captured = capsys.readouterr()
    # Should be valid JSON (default format)
    output = json.loads(captured.out)
    assert isinstance(output, dict)


@pytest.mark.parametrize("command", ["report", "critical"])
def test_job_readers_reject_a_different_input_with_the_same_id(
    command, sample_job_output_dir, tmp_path, capsys
):
    source = sample_job_output_dir / "inputs" / "job.json"
    job = json.loads(source.read_text(encoding="utf-8"))
    override = tmp_path / "override.json"
    override.write_text(json.dumps(job), encoding="utf-8")
    command_args = [command, str(sample_job_output_dir), "--job", str(override)]
    assert cli_main.main(command_args) == 0
    capsys.readouterr()

    job["beam"]["b_mm"] = 23
    override.write_text(json.dumps(job), encoding="utf-8")
    target = tmp_path / "report-output"
    target.write_text("earlier report", encoding="utf-8")
    assert cli_main.main([*command_args, "-o", str(target)]) == 1
    captured = capsys.readouterr()
    assert "Job inputs do not match" in captured.err
    assert not captured.out
    assert target.read_text(encoding="utf-8") == "earlier report"


# =============================================================================
# Critical Command Tests (V03)
# =============================================================================


def test_critical_missing_output_dir(tmp_path):
    """Test critical command with missing output directory."""
    rc = cli_main.main(["critical", str(tmp_path / "nonexistent_dir")])
    assert rc == 1


def test_critical_csv_to_stdout(sample_job_output_dir, capsys):
    """Test critical command outputs CSV to stdout."""
    rc = cli_main.main(["critical", str(sample_job_output_dir), "--format=csv"])
    assert rc == 0

    captured = capsys.readouterr()
    # Should have CSV header and data
    assert "case_id" in captured.out
    assert "utilization" in captured.out


def test_critical_csv_to_file(sample_job_output_dir, tmp_path):
    """Test critical command writes CSV to file."""
    out_file = tmp_path / "critical.csv"
    rc = cli_main.main(
        ["critical", str(sample_job_output_dir), "--format=csv", "-o", str(out_file)]
    )
    assert rc == 0
    assert out_file.exists()

    content = out_file.read_text(encoding="utf-8")
    assert "case_id" in content


def test_critical_html_format(sample_job_output_dir, capsys):
    """Test critical command with HTML format."""
    rc = cli_main.main(["critical", str(sample_job_output_dir), "--format=html"])
    assert rc == 0

    captured = capsys.readouterr()
    assert "<!DOCTYPE html>" in captured.out
    assert "Critical Set" in captured.out


def test_critical_top_filter(sample_job_output_dir, capsys):
    """Test critical command with --top filter."""
    rc = cli_main.main(
        ["critical", str(sample_job_output_dir), "--top=1", "--format=csv"]
    )
    assert rc == 0

    captured = capsys.readouterr()
    lines = captured.out.strip().split("\n")
    # Header + 1 data row
    assert len(lines) == 2


def test_critical_default_format_is_csv(sample_job_output_dir, capsys):
    """Test that default format is CSV."""
    rc = cli_main.main(["critical", str(sample_job_output_dir)])
    assert rc == 0

    captured = capsys.readouterr()
    # Should be CSV (default format)
    assert "case_id" in captured.out
    assert "utilization" in captured.out


# =============================================================================
# Integration Tests
# =============================================================================


def test_full_workflow_csv_to_bbs(sample_csv_file, tmp_path):
    """Test full workflow: CSV -> design -> BBS."""
    design_output = tmp_path / "design.json"
    bbs_output = tmp_path / "bbs.csv"

    # Step 1: Design
    rc1 = cli_main.main(["design", str(sample_csv_file), "-o", str(design_output)])
    assert rc1 == 0
    assert design_output.exists()

    # Step 2: BBS
    rc2 = cli_main.main(["bbs", str(design_output), "-o", str(bbs_output)])
    assert rc2 == 0
    assert bbs_output.exists()


def test_full_workflow_csv_to_detail(sample_csv_file, tmp_path):
    """Retained detail consumer accepts the versioned design artifact."""
    design_output = tmp_path / "design.json"
    detail_output = tmp_path / "detail.json"

    assert (
        cli_main.main(["design", str(sample_csv_file), "-o", str(design_output)]) == 0
    )
    assert cli_main.main(["detail", str(design_output), "-o", str(detail_output)]) == 0
    assert json.loads(detail_output.read_text(encoding="utf-8"))["beams"]


def test_full_workflow_csv_to_dxf(sample_csv_file, tmp_path):
    """Test full workflow: CSV -> design -> DXF."""
    from structural_lib.services import dxf_export

    if not dxf_export.EZDXF_AVAILABLE:
        pytest.skip("ezdxf not installed")

    design_output = tmp_path / "design.json"
    dxf_output = tmp_path / "drawings.dxf"

    # Step 1: Design
    rc1 = cli_main.main(["design", str(sample_csv_file), "-o", str(design_output)])
    assert rc1 == 0

    # Step 2: DXF
    rc2 = cli_main.main(["dxf", str(design_output), "-o", str(dxf_output)])
    assert rc2 == 0
    assert dxf_output.exists()


# =============================================================================
# Module Execution Tests
# =============================================================================


def test_module_execution_with_subprocess(sample_csv_file, tmp_path):
    """Test that module can be executed with python -m."""
    output_file = tmp_path / "results.json"

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "structural_lib",
            "design",
            str(sample_csv_file),
            "-o",
            str(output_file),
        ],
        cwd=Path(__file__).parent.parent,  # Run from Python/ directory
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert output_file.exists()


def test_help_via_subprocess():
    """Test help output via subprocess."""
    result = subprocess.run(
        [sys.executable, "-m", "structural_lib", "--help"],
        cwd=Path(__file__).parent.parent,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "Available commands" in result.stdout
    assert "design" in result.stdout
    assert "bbs" in result.stdout
    assert "dxf" in result.stdout
    assert "job" in result.stdout
    assert "report" in result.stdout
    assert "critical" in result.stdout


# =============================================================================
# End-to-End Integration Tests (CSV/JSON → detailing → outputs)
# =============================================================================


def test_integration_design_output_has_detailing(sample_csv_file, tmp_path):
    """Test that design output includes detailing information."""
    output_file = tmp_path / "results.json"

    rc = cli_main.main(["design", str(sample_csv_file), "-o", str(output_file)])
    assert rc == 0

    with output_file.open("r") as f:
        data = json.load(f)

    for beam in data["beams"]:
        det = beam.get("detailing", {})
        # Check detailing fields are present and populated
        assert "bottom_bars" in det
        assert "top_bars" in det
        assert "stirrups" in det
        # Schema v1 uses _mm suffix for lengths
        assert "ld_tension_mm" in det or "ld_tension" in det
        assert "lap_length_mm" in det or "lap_length" in det
        # Check they have actual values
        assert len(det["bottom_bars"]) > 0
        ld = det.get("ld_tension_mm") or det.get("ld_tension", 0)
        lap = det.get("lap_length_mm") or det.get("lap_length", 0)
        assert ld > 0
        assert lap > 0


def test_integration_bbs_has_all_bar_types(sample_csv_file, tmp_path):
    """Test that BBS output includes main bars and stirrups."""
    design_output = tmp_path / "design.json"
    bbs_output = tmp_path / "bbs.csv"

    # Design first
    rc1 = cli_main.main(["design", str(sample_csv_file), "-o", str(design_output)])
    assert rc1 == 0

    # Generate BBS
    rc2 = cli_main.main(["bbs", str(design_output), "-o", str(bbs_output)])
    assert rc2 == 0

    # Check BBS content
    with bbs_output.open("r") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    # Should have multiple bar types
    locations = {row["location"] for row in rows}
    assert len(locations) >= 2  # At least bottom + stirrup or top + stirrup


def test_integration_multi_beam_workflow(tmp_path):
    """Test complete workflow with multiple beams of different sizes."""
    # Create CSV with diverse beams
    csv_path = tmp_path / "multi_beams.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "BeamID",
                "Story",
                "b",
                "D",
                "eff_d",
                "Span",
                "Cover",
                "fck",
                "fy",
                "Mu",
                "Vu",
                "Stirrup_Dia",
                "Stirrup_Spacing",
            ]
        )
        # Small beam
        writer.writerow(
            [
                "B1",
                "GF",
                "230",
                "400",
                "344",
                "3000",
                "40",
                "25",
                "500",
                "75",
                "50",
                "8",
                "150",
            ]
        )
        # Medium beam
        writer.writerow(
            [
                "B2",
                "1F",
                "300",
                "500",
                "444",
                "4000",
                "40",
                "25",
                "500",
                "150",
                "100",
                "8",
                "150",
            ]
        )
        # Large beam
        writer.writerow(
            [
                "B3",
                "1F",
                "400",
                "700",
                "630",
                "6000",
                "50",
                "30",
                "500",
                "300",
                "200",
                "10",
                "100",
            ]
        )

    design_output = tmp_path / "design.json"
    bbs_output = tmp_path / "bbs.csv"

    # Step 1: Design all beams
    rc1 = cli_main.main(["design", str(csv_path), "-o", str(design_output)])
    assert rc1 == 0

    with design_output.open("r") as f:
        data = json.load(f)
    assert len(data["beams"]) == 3

    # Step 2: Generate BBS
    rc2 = cli_main.main(["bbs", str(design_output), "-o", str(bbs_output)])
    assert rc2 == 0

    with bbs_output.open("r") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    # Check all beams are in BBS
    member_ids = {row["member_id"] for row in rows}
    assert "B1" in member_ids
    assert "B2" in member_ids
    assert "B3" in member_ids


class TestExtractBeamParamsFromSchema:
    """Tests for _extract_beam_params_from_schema helper function."""

    def test_handles_detailing_none(self):
        """Should handle explicit null detailing without crashing."""
        # Simulates JSON with "detailing": null
        beam = {
            "beam_id": "B1",
            "story": "Story1",
            "geometry": {"b_mm": 300, "D_mm": 500, "d_mm": 450},
            "materials": {"fck_nmm2": 25, "fy_nmm2": 500},
            "flexure": {"ast_required_mm2": 1000},
            "detailing": None,  # Explicit null
        }

        params = cli_main._extract_beam_params_from_schema(beam)

        # Should not crash, detailing should be empty dict
        assert params["detailing"] == {}
        assert params["ld_tension"] is None
        assert params["lap_length"] is None

    def test_handles_detailing_missing(self):
        """Should handle missing detailing key."""
        beam = {
            "beam_id": "B1",
            "story": "Story1",
            "geometry": {"b_mm": 300, "D_mm": 500, "d_mm": 450},
            "materials": {"fck_nmm2": 25, "fy_nmm2": 500},
            "flexure": {"ast_required_mm2": 1000},
            # No detailing key
        }

        params = cli_main._extract_beam_params_from_schema(beam)
        assert params["detailing"] == {}

    def test_handles_geometry_null(self):
        """Should handle null geometry without crashing."""
        beam = {
            "beam_id": "B1",
            "story": "Story1",
            "geometry": None,
            "materials": None,
            "flexure": None,
            "detailing": None,
        }

        params = cli_main._extract_beam_params_from_schema(beam)

        # Should use defaults
        assert params["b"] == 300.0
        assert params["D"] == 500.0
        assert params["fck"] == 25.0
