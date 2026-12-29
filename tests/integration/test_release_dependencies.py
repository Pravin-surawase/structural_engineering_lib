"""Decision checks for the release inventory, strict scanner and hosted gates."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from _lib import release_dependencies as deps  # noqa: E402
from _lib import release_qualification as qualification  # noqa: E402
from _lib.release_retained import record_path  # noqa: E402


def installation():
    path = record_path(ROOT, "0.35.0")
    record = deps._read(path)
    data = deps._read(deps.inventory_path(path))
    extras = list(deps._read_project(ROOT)["optional-dependencies"])
    return record, data, extras


def test_original_23_environments_and_comparison_package():
    record, data, extras = installation()
    owners = deps.validate(record, data, extras)
    assert len(data["profiles"]) == 23
    assert owners["structural-lib-is456==0.25.0"] == {"baseline"}
    assert "structural-lib-is456==0.35.0" not in owners
    for name in ("pip", "setuptools", "pydantic"):
        assert set().union(
            *(uses for pin, uses in owners.items() if pin.startswith(name + "=="))
        ) == set(data["profiles"])
    assert set().union(
        *(uses for pin, uses in owners.items() if pin.startswith("pillow=="))
    ) == {"render", "pdf", "cad", "exports"}


@pytest.mark.parametrize(
    "fault", ["profile", "report", "failed", "tool", "sbom", "archive", "receipt"]
)
def test_stale_or_partial_inventory_is_never_release_evidence(fault):
    record, data, extras = installation()
    profiles = data["profiles"]
    if fault == "profile":
        del profiles["render"]
    elif fault == "report":
        profiles["pdf"]["report_sha256"] = ""
    elif fault == "failed":
        record["qualification"]["profiles"]["dxf"] = "FAIL"
    elif fault == "tool":
        rows = profiles["transport"]["installed"]
        del rows[next(k for k in rows if k.startswith("pip=="))]
    elif fault == "sbom":
        record["qualified_base_sbom"]["components"].pop()
    elif fault == "archive":
        key = "structural-lib-is456==0.35.0"
        profiles["sdist"]["installed"][key] = profiles["base"]["installed"][key]
    else:
        data["receipt_sha256"] = "a" * 64
    with pytest.raises(ValueError):
        deps.validate(record, data, extras)


def test_changed_optional_pin_fails_review_binding(tmp_path):
    record, data, extras = installation()
    path = record_path(tmp_path, record["version"])
    path.parent.mkdir(parents=True)
    deps._write(deps.inventory_path(path), data)
    deps.load_inventory(path, record, extras)
    packages = data["profiles"]["pdf"]["installed"]
    del packages[next(p for p in packages if p.startswith("pillow=="))]
    deps._write(deps.inventory_path(path), data)
    with pytest.raises(ValueError, match="changed after review"):
        deps.load_inventory(path, record, extras)


def test_tools_are_counted_and_unreported_environment_changes_fail(
    tmp_path, monkeypatch
):
    tools = {"name": "pip", "version": "23"}
    package = {"name": "a_lib", "version": "1"}
    for filename, row in (("bootstrap.json", tools), ("installation.json", package)):
        deps._write(
            tmp_path / filename,
            {
                "version": "1",
                "install": [
                    {
                        "metadata": row,
                        "download_info": {
                            "archive_info": {"hashes": {"sha256": "a" * 64}}
                        },
                    }
                ],
            },
        )
    final = [tools, dict(package, name="A-Lib")]
    monkeypatch.setattr(qualification, "_run", lambda *a, **kw: json.dumps(final))
    assert (
        len(qualification.installed_inventory(Path("python"), tmp_path, tmp_path, {}))
        == 2
    )
    final.append({"name": "unreported", "version": "1"})
    with pytest.raises(ValueError, match="final installed"):
        qualification.installed_inventory(Path("python"), tmp_path, tmp_path, {})


def test_multiple_resolutions_are_all_scanned_once():
    owners = {"tool==1": {"base"}, "tool==2": {"dev"}, "other==1": {"base", "dev"}}
    assert deps._batches(owners) == [{"other==1", "tool==1"}, {"tool==2"}]


def test_complete_scanner_evidence_is_required_even_with_no_findings():
    entry = {"name": "A_lib", "version": "1", "vulns": []}
    expected = {"a-lib==1"}
    assert deps.read_findings({"dependencies": [entry]}, expected, 0) == []
    for rows, status in [
        ([], 0),
        ([entry, entry], 0),
        ([dict(entry, version="2")], 0),
        ([dict(entry, skip_reason="unavailable")], 0),
        ([entry], 1),
    ]:
        with pytest.raises(ValueError):
            deps.read_findings({"dependencies": rows}, expected, status)


def test_scanner_exit_and_unmodified_findings_must_agree():
    finding = {"id": "CVE-TEST", "aliases": ["alias"], "fix_versions": ["2"]}
    raw = {"dependencies": [{"name": "a", "version": "1", "vulns": [finding]}]}
    assert deps.read_findings(raw, {"a==1"}, 1) == [dict(finding, package="a==1")]
    for status in (0, 2, -1):
        with pytest.raises(ValueError):
            deps.read_findings(raw, {"a==1"}, status)


def test_both_workflows_gate_on_same_profile_scanner():
    for file, job in (("nightly", "dependency-audit"), ("publish", "validate")):
        workflow = yaml.safe_load((ROOT / f".github/workflows/{file}.yml").read_text())
        steps = workflow["jobs"][job]["steps"]
        (gate,) = [
            s for s in steps if "scripts._lib.release_dependencies" in s.get("run", "")
        ]
        assert (
            gate["run"].strip().splitlines()[-1]
            == "python -m scripts._lib.release_dependencies --output dependency-audit"
        )
        assert not gate.get("continue-on-error")
        if file == "publish":
            assert gate.get("if") == "steps.version.outputs.execute == 'true'"
            assert "validate" in workflow["jobs"]["build"]["needs"]
        else:
            assert "dependency-audit" in workflow["jobs"]["summary"]["needs"]


@pytest.mark.parametrize("affected", [None, "lock", "installed"])
def test_each_full_audit_can_block_release_independently(
    affected, tmp_path, monkeypatch
):
    captured = []

    def fake_scan(pins, source, target, cache):
        is_lock = source.name == "requirements-lock.txt"
        captured.append(set(pins))
        target.parent.mkdir(parents=True, exist_ok=True)
        assert is_lock or "--hash=sha256:" in source.read_text()
        if affected == ("lock" if is_lock else "installed"):
            return [
                {
                    "package": next(iter(pins)),
                    "id": "CVE-unreviewed",
                    "aliases": [],
                    "fix_versions": [],
                }
            ]
        return []

    monkeypatch.setattr(deps, "_scan", fake_scan)
    if affected:
        with pytest.raises(ValueError, match="block publication"):
            deps.audit(ROOT, tmp_path)
    else:
        deps.audit(ROOT, tmp_path)
    result = deps._read(tmp_path / "dependency-audit.json")
    assert result["decision"] == ("HOLD" if affected else "CLEAN")
    assert len(result["profiles"]) == 23
    assert len(result["scope_decisions"]) == 24
    if affected == "lock":
        assert result["scope_decisions"]["base"] == "CLEAN"
        assert result["scope_decisions"]["repository-lock"] == "HOLD"
    if affected == "installed":
        assert result["scope_decisions"]["repository-lock"] == "CLEAN"
        assert "HOLD" in result["scope_decisions"].values()
    assert result["locked_count"] == len(captured[0])
    assert result["resolved_count"] == sum(map(len, captured[1:]))
    if affected:
        (item,) = result["findings"]
        assert item["id"] == "CVE-unreviewed"
        assert ("repository-lock" in item["profiles"]) == (affected == "lock")


def test_scanner_cannot_reuse_old_output_or_filter_advisories(tmp_path, monkeypatch):
    command = []
    source = tmp_path / "pins.txt"
    source.write_text("a==1\n")
    target = tmp_path / "report.json"
    deps._write(target, {"dependencies": [{"name": "a", "version": "1", "vulns": []}]})

    def broken(args, check):
        command.extend(args)
        return deps.subprocess.CompletedProcess(args, 1)

    monkeypatch.setattr(deps.subprocess, "run", broken)
    with pytest.raises(FileNotFoundError):
        deps._scan({"a==1"}, source, target, tmp_path)
    assert {"--strict", "--no-deps", "--disable-pip"} <= set(command)
    assert not any(arg.startswith("--ignore") for arg in command)
