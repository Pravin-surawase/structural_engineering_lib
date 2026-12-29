"""Decision checks for the release inventory, strict scanner and hosted gates."""

from __future__ import annotations

import datetime
import hashlib
import io
import json
import sys
import urllib.request
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
from _lib import release_dependencies as deps  # noqa: E402
from _lib import release_qualification as qualification  # noqa: E402
from _lib import release_risk as risk  # noqa: E402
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
    monkeypatch.setattr(risk, "DECISIONS", {})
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


def decision():
    return deps._read(
        record_path(ROOT, "0.35.0").with_name("library-0350-pillow-risk.json")
    )


def test_exact_risk_preserves_both_findings_and_other_clean_scopes(
    tmp_path, monkeypatch
):
    approved = decision()
    issue = dict(approved["findings"][0])
    del issue["profiles"]
    monkeypatch.setattr(deps, "_scan", lambda *args: [issue.copy()])
    monkeypatch.setattr(risk, "_verify_source", lambda *args: None)
    monkeypatch.setattr(risk, "_verify_current", lambda *args: None)
    # Exercise this archived decision even after future lock updates.
    digest = deps.sha256
    monkeypatch.setattr(
        deps,
        "sha256",
        lambda p: (
            approved["lock_sha256"] if p.name == "requirements-lock.txt" else digest(p)
        ),
    )
    deps.audit(ROOT, tmp_path)
    result = deps._read(tmp_path / "dependency-audit.json")
    assert result["decision"] == "ACCEPTED_RISK"
    assert result["findings"] == approved["findings"]
    assert result["expires_at_utc"] == approved["expires_at_utc"]
    scopes = result["scope_decisions"]
    assert {s for s in scopes if scopes[s] == "ACCEPTED_RISK"} == {
        "repository-lock",
        "cad",
        "exports",
        "pdf",
        "render",
    }
    assert list(scopes.values()).count("CLEAN") == 19
    issue["fix_versions"] = ["13.1.0"]
    with pytest.raises(ValueError, match="exact accepted risk"):
        deps.audit(ROOT, tmp_path)
    held = deps._read(tmp_path / "dependency-audit.json")
    assert held["decision"] == "HOLD"
    assert held["findings"][0]["fix_versions"] == ["13.1.0"]


@pytest.mark.parametrize(
    "change",
    [
        "added",
        "missing",
        "cleared",
        "alias",
        "scope",
        "package",
        "version",
        "lock",
        "inventory",
        "record",
        "decision",
    ],
)
def test_a_changed_risk_stops_before_registry_access(tmp_path, monkeypatch, change):
    approval = decision()
    version = approval["version"]
    record = record_path(ROOT, version)
    rows = approval["findings"]
    inventory, lock = approval["inventory_sha256"], approval["lock_sha256"]
    if change == "added":
        rows.append(dict(rows[0], id="other"))
    elif change == "missing":
        rows.pop(0)
    elif change == "cleared":
        rows.clear()
    elif change == "alias":
        rows[0]["aliases"].clear()
    elif change == "scope":
        rows[1]["profiles"].append("base")
    elif change == "package":
        rows[1]["package"] = "pillow==13.0.1"
    elif change == "version":
        version = "0.35.1"
    elif change == "lock":
        lock = "1" * 64
    elif change == "inventory":
        inventory = "1" * 64
    else:
        for path in (record, record.with_name(risk.DECISIONS[version][0])):
            suffix = b" " if (change == "record") == (path == record) else b""
            (tmp_path / path.name).write_bytes(path.read_bytes() + suffix)
        record = tmp_path / record.name
    monkeypatch.setattr(
        risk, "_pillow", lambda: pytest.fail("unexpected registry request")
    )
    with pytest.raises(ValueError):
        risk.reviewed_risk(ROOT, record, version, rows, inventory, lock)


def test_source_change_invalidates_review():
    with pytest.raises(ValueError, match="Source changed"):
        risk._verify_source(ROOT, {"Python": "0" * 40})


def registry_fixture():
    approval = decision()
    expected = approval["pillow_registry"]
    data = {
        "info": {"name": "pillow", "version": "13.0.0"},
        "last_serial": expected["last_serial"],
        "vulnerabilities": [{"id": "sample"}],
    }
    expected["advisory_sha256"] = hashlib.sha256(
        json.dumps(data["vulnerabilities"], sort_keys=True).encode()
    ).hexdigest()
    return approval, data


def test_decision_expires_or_stops_on_registry_or_advisory_change(monkeypatch):
    approval, data = registry_fixture()
    monkeypatch.setattr(risk, "_pillow", lambda: data)
    start = datetime.datetime.fromisoformat(approval["recorded_at_utc"])
    end = datetime.datetime.fromisoformat(approval["expires_at_utc"])
    tick = datetime.timedelta(microseconds=1)
    for when in (start, end - tick):
        risk._verify_current(approval, when)
    for when in (start - tick, end):
        with pytest.raises(ValueError, match="not current"):
            risk._verify_current(approval, when)
    for changed in (
        dict(data, last_serial=data["last_serial"] + 1),
        dict(data, info={"name": "pillow", "version": "13.1.0"}),
        dict(data, vulnerabilities=[]),
    ):
        monkeypatch.setattr(risk, "_pillow", lambda: changed)
        with pytest.raises(ValueError, match="changed"):
            risk._verify_current(approval, start)

    def unavailable(*args, **kwargs):
        raise OSError("registry unavailable")

    monkeypatch.undo()
    monkeypatch.setattr(risk, "urlopen", unavailable)
    with pytest.raises(OSError, match="registry unavailable"):
        risk._verify_current(approval, start)


def test_both_registry_uploads_verify_files_decision_and_live_state(
    tmp_path, monkeypatch
):
    workflow = yaml.safe_load((ROOT / ".github/workflows/publish.yml").read_text())
    guards = []
    for target in ("testpypi", "pypi"):
        steps = workflow["jobs"]["publish-" + target]["steps"]
        assert steps[-1]["uses"].startswith("pypa/gh-action-pypi-publish@")
        guards.append(steps[-2]["run"])
    assert guards[0] == guards[1]
    guard = compile("\n".join(guards[0].splitlines()[1:-1]), "publish.yml", "exec")
    monkeypatch.chdir(tmp_path)
    approval, data = registry_fixture()

    class Clock(datetime.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(approval["recorded_at_utc"])

    monkeypatch.setattr(datetime, "datetime", Clock)
    monkeypatch.setattr(
        urllib.request,
        "urlopen",
        lambda *a, **kw: io.BytesIO(json.dumps(data).encode()),
    )
    monkeypatch.setenv("RELEASE_VERSION", approval["version"])
    dist = tmp_path / "dist"
    assets = tmp_path / "release-assets"
    dist.mkdir()
    assets.mkdir()
    raw = assets / "dependency-decision.json"
    deps._write(raw, approval)
    for name in ("candidate.whl", "candidate.tar.gz"):
        (dist / name).write_text(name)
    manifest = {
        "package_version": approval["version"],
        "artifacts": [
            {"filename": f.name, "sha256": deps.sha256(f)} for f in dist.iterdir()
        ],
        "retained_qualification": {"evidence_sha256": {raw.name: deps.sha256(raw)}},
    }
    deps._write(assets / "artifact-manifest.json", manifest)
    exec(guard, {})
    data["last_serial"] += 1
    with pytest.raises(SystemExit, match="no longer current"):
        exec(guard, {})
    data["last_serial"] -= 1
    approval["recorded_at_utc"] = approval["expires_at_utc"]
    with pytest.raises(SystemExit, match="no longer current"):
        exec(guard, {})
    raw.write_bytes(raw.read_bytes() + b" ")
    with pytest.raises(SystemExit, match="decision changed"):
        exec(guard, {})
    (dist / "candidate.whl").write_text("changed")
    with pytest.raises(SystemExit, match="Distributions differ"):
        exec(guard, {})
