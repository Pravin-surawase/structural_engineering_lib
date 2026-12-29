"""Audit resolved, qualified installations and the separate repository lock.

The retained inventory is a projection of reviewed pip reports, not a fresh
resolution. Only the two candidate files are private inputs to the audit.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
import tomllib
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .release_qualification import TOOLS, distribution_target, required_profiles, sha256
from .release_risk import reviewed_risk

PROJECT = "structural-lib-is456"
SCHEMA = "release-installations/v1"
Json = dict[str, Any]


def _check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def _read_project(repo: Path) -> Json:
    return tomllib.loads((repo / "Python/pyproject.toml").read_text())["project"]


def _read(path: Path) -> Json:
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, data: Json) -> None:
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _pin(name: str, version: str) -> str:
    _check(bool(re.fullmatch(r"[\w.-]+", name)), "Invalid distribution name")
    _check(bool(re.fullmatch(r"[\w.!+-]+", version)), f"Invalid version for {name}")
    key = re.sub(r"[-_.]+", "-", name.lower())
    return f"{key}=={version}"


def _digest(value: str) -> str:
    _check(bool(re.fullmatch("[0-9a-f]{64}", value)), "Missing or invalid SHA-256")
    return value


def _pins(rows: list[Json]) -> dict[str, str]:
    pins = {
        _pin(r["name"], r["version"]): _digest(r["archive_hashes"]["sha256"])
        for r in rows
    }
    _check(len({p.split("==")[0] for p in pins}) == len(rows), "Duplicate package")
    return pins


def _identity(record: Json) -> Json:
    return {
        "schema": SCHEMA,
        "version": record["version"],
        "python_tree": record["python_tree_sha"],
        "package_payload_sha256": _digest(record["package_payload_sha256"]),
        "receipt_sha256": _digest(record["qualification"]["receipt_sha256"]),
        "archives": {r["filename"]: _digest(r["sha256"]) for r in record["artifacts"]},
    }


def capture(record: Json, receipt: Path) -> Json:
    """Cross-check each raw installer report, including any repeated profiles."""
    data = _identity(record)
    _check(sha256(receipt) == data["receipt_sha256"], "Wrong qualification receipt")
    q = _read(receipt)
    _check(
        q["status"] == "PASS" and q["frozen_python_tree"] == data["python_tree"],
        "Unqualified receipt or changed Python tree",
    )
    pair = q["artifact_identity"]
    _check(
        pair["version"] == record["version"]
        and pair["package_payload_sha256"] == record["package_payload_sha256"]
        and {Path(pair[t]["path"]).name: pair[t]["sha256"] for t in ("wheel", "sdist")}
        == data["archives"],
        "Receipt does not identify both retained files",
    )
    data["tools_sha256"] = sha256(TOOLS)
    data["profiles"] = {}
    for name, profile in q["profiles"].items():
        _check(
            profile["status"] == "PASS"
            and profile["profile_scope"] == name
            and profile["frozen_python_tree"] == data["python_tree"],
            f"Invalid profile {name}",
        )
        folder = profile.get("output_directory", name)
        path = receipt.parent / "installed-outputs" / folder / "installation.json"
        report = _read(path)
        setup = path.with_name("bootstrap.json")
        tools = _read(setup)
        _check(report["version"] == tools["version"] == "1", "Unsupported pip report")
        _check(
            tools["environment"] == report["environment"],
            "Different install environments",
        )
        _check(
            profile["verification_inputs_sha256"]["scripts/release-tools.txt"]
            == data["tools_sha256"],
            "Release tools changed after qualification",
        )
        installed = _pins(
            [
                {
                    "name": item["metadata"]["name"],
                    "version": item["metadata"]["version"],
                    "archive_hashes": item["download_info"]["archive_info"]["hashes"],
                }
                for item in tools["install"] + report["install"]
            ]
        )
        _check(
            installed == _pins(profile["installed_distributions"]),
            f"Installer report differs from qualified {name}",
        )
        env = report["environment"]
        data["profiles"][name] = {
            "report_sha256": sha256(path),
            "bootstrap_sha256": sha256(setup),
            "platform": [
                env[key]
                for key in (
                    "platform_system",
                    "platform_machine",
                    "python_full_version",
                )
            ],
            "installed": installed,
        }
    return data


def validate(record: Json, inventory: Json, extras: list[str]) -> dict[str, set[str]]:
    """Return exactly which profiles installed each public package version."""
    expected = set(required_profiles(record["version"], extras))
    profiles = inventory["profiles"]
    _check(
        record["qualification"]["status"] == "PASS"
        and record["qualification"]["profiles"] == dict.fromkeys(expected, "PASS")
        and set(profiles) == expected,
        "Missing, extra or failed installation profiles",
    )
    _check(
        {k: v for k, v in inventory.items() if k != "profiles"}
        == {**_identity(record), "tools_sha256": sha256(TOOLS)},
        "Stale dependency inventory",
    )
    archives = inventory["archives"]
    wheel, sdist = [
        next(Path(f) for f in archives if f.endswith(ext))
        for ext in (".whl", ".tar.gz")
    ]
    tools = dict(
        line.split(" --hash=sha256:")
        for line in TOOLS.read_text().splitlines()
        if line and not line.startswith("#")
    )
    owners: dict[str, set[str]] = defaultdict(set)
    for name, row in profiles.items():
        _digest(row["report_sha256"])
        _digest(row["bootstrap_sha256"])
        installed = row["installed"]
        _check(
            tools.items() <= installed.items(),
            f"Missing or changed release tools in {name}",
        )

        candidate = _pin(PROJECT, "0.25.0" if name == "baseline" else record["version"])
        _check(
            candidate in installed and len(installed) > 1,
            f"Missing installation for {name}",
        )
        if name != "baseline":
            source = distribution_target(name, wheel, sdist)
            _check(
                installed[candidate] == archives[source],
                f"Wrong distribution for {name}",
            )
        names = set()
        for pin, digest in installed.items():
            _digest(digest)
            package, version = pin.split("==")
            _check(
                _pin(package, version) == pin and package not in names,
                f"Invalid or duplicate pin in {name}",
            )
            names.add(package)
            if name == "baseline" or pin != candidate:
                owners[pin].add(name)
    sbom = record["qualified_base_sbom"]["components"]
    _check(
        {_pin(item["name"], item["version"]) for item in sbom}
        == set(profiles["base"]["installed"]),
        "Base SBOM differs from installation",
    )
    core = {pin.split("==")[0] for pin in profiles["base"]["installed"]} - {PROJECT}
    for name, row in profiles.items():
        if name != "baseline":
            _check(
                core <= {pin.split("==")[0] for pin in row["installed"]},
                f"Missing base dependency in {name}",
            )
    return dict(owners)


def inventory_path(record_path: Path) -> Path:
    return record_path.with_name(
        record_path.name.replace("-release-artifacts", "-dependencies")
    )


def load_inventory(
    record_path: Path, record: Json, extras: list[str]
) -> tuple[Json, dict[str, set[str]]]:
    path = inventory_path(record_path)
    _check(
        sha256(path) == record["qualification"]["dependency_inventory_sha256"],
        "Dependency inventory changed after review",
    )
    data = _read(path)
    return data, validate(record, data, extras)


def _lock_pins(path: Path) -> set[str]:
    pins = set()
    for raw in path.read_text().splitlines():
        line = raw.partition("#")[0].strip()
        if line:
            name, version = line.split("==")
            pins.add(_pin(name, version))
    _check(bool(pins), "Empty repository lock")
    return pins


def read_findings(report: Json, expected: set[str], status: int) -> list[Json]:
    """A failed scanner is never a successful or reviewable audit."""
    seen = set()
    findings = []
    for row in report["dependencies"]:
        _check(
            "skip_reason" not in row and isinstance(row.get("vulns"), list),
            "Skipped or incomplete dependency",
        )
        pin = _pin(row["name"], row["version"])
        _check(pin not in seen, f"Duplicate audit result for {pin}")
        seen.add(pin)
        for item in row["vulns"]:
            findings.append(
                {
                    "package": pin,
                    "id": item["id"],
                    "aliases": sorted(item["aliases"]),
                    "fix_versions": item["fix_versions"],
                }
            )
    _check(seen == expected, f"Audit coverage mismatch: {sorted(seen ^ expected)}")
    _check(
        status == int(bool(findings)), "Scanner exit status inconsistent with findings"
    )
    return findings


def _scan(pins: set[str], source: Path, target: Path, cache: Path) -> list[Json]:
    target.parent.mkdir(parents=True, exist_ok=True)
    # The inputs already enumerate every package. Auditing exact pins directly
    # prevents resolver filtering of platform-specific or preinstalled packages.
    # Never read an earlier report on failure. Preserve unfiltered scanner output.
    with tempfile.TemporaryDirectory() as temp:
        raw = Path(temp) / "report.json"
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "pip_audit",
                "--strict",
                "--no-deps",
                "--disable-pip",
                "--requirement",
                str(source),
                "--format",
                "json",
                "--output",
                str(raw),
                "--aliases",
                "on",
                "--progress-spinner",
                "off",
                "--cache-dir",
                str(cache),
            ],
            check=False,
        )
        target.write_bytes(raw.read_bytes())
    return read_findings(_read(target), pins, result.returncode)


def _batches(owners: dict[str, set[str]]) -> list[set[str]]:
    # Different extras can legitimately resolve different versions of a name.
    groups: dict[str, list[str]] = defaultdict(list)
    for pin in sorted(owners):
        groups[pin.partition("==")[0]].append(pin)
    return [
        {pins[i] for pins in groups.values() if i < len(pins)}
        for i in range(max(map(len, groups.values())))
    ]


def audit(repo: Path, output: Path) -> None:
    from .release_retained import record_path

    project = _read_project(repo)
    version = project["version"]
    output.mkdir(parents=True, exist_ok=True)
    summary = output / "dependency-audit.json"
    _write(summary, {"version": version, "decision": "INCOMPLETE"})
    path = record_path(repo, version)
    record = _read(path)
    _check(
        record["version"] == version
        and record["schema_version"] == "qualified-release-artifacts/v1",
        "Release version mismatch",
    )
    extras = list(project["optional-dependencies"])
    lock = repo / "requirements-lock.txt"
    pins = _lock_pins(lock)
    with tempfile.TemporaryDirectory() as scratch:
        cache = Path(scratch)
        findings = _scan(pins, lock, output / "pip-audit-report.json", cache)
        for item in findings:
            item["profiles"] = ["repository-lock"]
        inv, owners = load_inventory(path, record, extras)
        for index, batch in enumerate(_batches(owners), 1):
            name = f"installed-{index}"
            source = output / (name + ".txt")
            lines = []
            for pin in sorted(batch):
                hashes = {
                    inv["profiles"][name]["installed"][pin] for name in owners[pin]
                }
                lines.append(
                    pin + "".join(" --hash=sha256:" + h for h in sorted(hashes))
                )
            source.write_text("\n".join(lines) + "\n")
            issues = _scan(batch, source, output / (name + ".json"), cache)
            for item in issues:
                item["profiles"] = sorted(owners[item["package"]])
            findings.extend(issues)
    profiles = {
        name: sorted(p for p, names in owners.items() if name in names)
        for name in inv["profiles"]
    }
    affected = {name for issue in findings for name in issue["profiles"]}
    report = {
        "version": version,
        "scope_decisions": {
            name: "HOLD" if name in affected else "CLEAN"
            for name in ["repository-lock", *profiles]
        },
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "inventory_sha256": sha256(inventory_path(path)),
        "lock_sha256": sha256(lock),
        "locked_count": len(pins),
        "resolved_count": len(owners),
        "scan_count_by_profile": {p: len(items) for p, items in profiles.items()},
        "different_from_lock": sorted(owners.keys() - pins),
        "profiles": profiles,
        "findings": findings,
        "decision": "HOLD" if findings else "CLEAN",
    }
    _write(summary, {**report, "decision": "HOLD" if findings else "INCOMPLETE"})
    print(
        f"Audited {len(pins)} locked pins and {len(owners)} released package versions across {len(profiles)} profiles."
    )
    for issue in findings:
        print(issue["package"], issue["id"], ", ".join(issue["profiles"]))
    # Write the unmodified result first. An invalid or stale decision stays on hold.
    approval = reviewed_risk(
        repo, path, version, findings, report["inventory_sha256"], report["lock_sha256"]
    )
    if approval is not None:
        report["decision"] = approval["decision"]
        report["expires_at_utc"] = approval["expires_at_utc"]
        for scope in affected:
            report["scope_decisions"][scope] = approval["decision"]
        print(
            "ACCEPTED_RISK for the listed findings only until",
            approval["expires_at_utc"],
        )
    _write(summary, report)


def main() -> None:
    from .release_retained import record_path

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", type=Path, metavar="QUALIFICATION_JSON")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    if args.capture:
        project = _read_project(repo)
        record = _read(record_path(repo, project["version"]))
        data = capture(record, args.capture)
        validate(record, data, list(project["optional-dependencies"]))
        _write(args.output, data)
        print(f"Inventory SHA-256 {sha256(args.output)}")
    else:
        audit(repo, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as exc:
        sys.exit(f"Dependency check stopped: {exc}")
