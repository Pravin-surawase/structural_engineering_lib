"""The exact-wheel acceptance matrix remains data-driven and executable."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from structural_lib.release_uat import run
from structural_lib.services import release_uat


def test_release_negative_matrix_and_public_examples_pass() -> None:
    receipt = run()

    assert receipt["status"] == "PASS"
    assert receipt["case_count"] == 29
    assert all(case["status"] == "PASS" for case in receipt["cases"])
    assert receipt["public_examples"] == {
        "maintained_beam_service": True,
        "python_readme_batch": True,
    }
    assert receipt["qualified_review_required"] is True
    assert receipt["professional_approval"] is False
    assert receipt["installation"] is None
    exercised = set(receipt["cli_commands_exercised"])
    assert (
        {"design", "bbs", "detail"} <= exercised <= {"design", "bbs", "detail", "dxf"}
    )
    inventory = receipt["advertised_entry_points"]
    assert inventory["schema_version"] == "advertised-entry-point-inventory/v2"
    assert inventory["entry_count"] == 29
    assert inventory["cli_entry_count"] == 16
    assert inventory["family_facade_entry_count"] == 13
    gravity = next(
        entry for entry in inventory["entries"] if entry["id"] == "cli.gravity-v1"
    )
    assert gravity == {
        "id": "cli.gravity-v1",
        "command": "gravity-v1",
        "classification": "calculation_entry",
        "acceptance": ["test_cli_emits_same_versioned_bundle_from_json_request"],
    }
    excel = next(
        entry for entry in inventory["entries"] if entry["id"] == "cli.excel-v1"
    )
    assert excel == {
        "id": "cli.excel-v1",
        "command": "excel-v1",
        "classification": "calculation_entry",
        "acceptance": ["test_cli_requires_preview_hash_and_matches_python_result"],
    }
    assert {
        entry["command"] for entry in inventory["entries"] if "command" in entry
    } == {
        "install-preflight",
        "capabilities",
        "gravity-v1",
        "excel-v1",
        "floor-review",
        "beam-v1",
        "design",
        "bbs",
        "detail",
        "dxf",
        "validate",
        "mark-diff",
        "smart",
        "job",
        "report",
        "critical",
    }
    family_entries = [
        entry for entry in inventory["entries"] if entry["id"].startswith("python.")
    ]
    assert len(family_entries) == 13
    assert all(entry["cookbook_path"].endswith(".md") for entry in family_entries)
    assert all(
        entry["acceptance"]
        == [
            "r0_exact_wheel_recipe",
            "r0_strict_field_contract_audit",
            "r0_finite_json_consumer",
        ]
        for entry in family_entries
    )


def test_optimized_cli_rejects_source_when_wheel_is_required(tmp_path: Path) -> None:
    receipt = tmp_path / "uat.json"
    result = subprocess.run(
        [
            sys.executable,
            "-O",
            "-m",
            "structural_lib.release_uat",
            "--require-installed-wheel",
            "--output",
            str(receipt),
        ],
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])},
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    assert "installed package" in result.stderr
    assert not receipt.exists()


def test_optimized_cli_rejects_failed_workflow_check(tmp_path: Path) -> None:
    receipt = tmp_path / "uat.json"
    script = """
import sys
from structural_lib.services import release_uat as uat

design = uat.design_project_beams_v1

def design_accepting_unknown_field(rows):
    if rows and "mystery_load_kn" in rows[0]:
        return design([{k: v for k, v in rows[0].items() if k != "mystery_load_kn"}])
    return design(rows)

uat.design_project_beams_v1 = design_accepting_unknown_field
raise SystemExit(uat.main(["--output", sys.argv[1]]))
"""
    result = subprocess.run(
        [sys.executable, "-O", "-c", script, str(receipt)],
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])},
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert result.returncode != 0
    assert "unknown_calculation_header" in result.stderr
    assert not receipt.exists()


def test_installed_check_requires_distribution_metadata(monkeypatch) -> None:
    package_origin = Path(release_uat.structural_lib.__file__).resolve()
    monkeypatch.setattr(
        release_uat.sysconfig,
        "get_paths",
        lambda: {"purelib": str(package_origin.parent)},
    )

    def missing_distribution(name: str) -> None:
        raise release_uat.metadata.PackageNotFoundError(name)

    monkeypatch.setattr(release_uat.metadata, "distribution", missing_distribution)

    with pytest.raises(AssertionError, match="Installed wheel metadata is missing"):
        run(require_installed_wheel=True)


def test_cli_requires_expected_archive_identity_before_writing_receipt(
    tmp_path: Path, monkeypatch
) -> None:
    receipt = tmp_path / "uat.json"
    monkeypatch.setattr(
        release_uat,
        "run",
        lambda **_options: {"installation": {"archive_sha256": "a" * 64}},
    )

    with pytest.raises(AssertionError, match="does not match the expected wheel"):
        release_uat.main(
            [
                "--require-installed-wheel",
                "--expected-wheel-sha256",
                "b" * 64,
                "--output",
                str(receipt),
            ]
        )
    assert not receipt.exists()
