"""Verify the exact, expiring 0.35.0 dependency decision. No scanner exclusions."""

from __future__ import annotations

import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.request import Request, urlopen

from .release_qualification import sha256

# The owner decision is immutable. New scopes require separate review.
DECISIONS = {
    "0.35.0": (
        "library-0350-pillow-risk.json",
        "742538b2ef2fa7e9441ca4d60384f5215f0bc354a445b3f094414318f6d9500d",
    ),
}


def _pillow() -> dict[str, Any]:
    url = "https://pypi.org/pypi/pillow/json"
    with urlopen(
        Request(url, headers={"Cache-Control": "no-cache"}), timeout=30
    ) as response:
        return json.load(response)


def _verify_current(approval: dict[str, Any], now: datetime) -> None:
    start = datetime.fromisoformat(approval["recorded_at_utc"].replace("Z", "+00:00"))
    expiry = datetime.fromisoformat(approval["expires_at_utc"].replace("Z", "+00:00"))
    if not start <= now < expiry:
        raise ValueError("Pillow decision is not current")
    data = _pillow()
    expected = approval["pillow_registry"]
    fingerprint = hashlib.sha256(
        json.dumps(data["vulnerabilities"], sort_keys=True).encode()
    ).hexdigest()
    if (
        data["info"]["name"].lower() != expected["project"]
        or data["info"]["version"] != expected["version"]
        or data["last_serial"] != expected["last_serial"]
        or fingerprint != expected["advisory_sha256"]
    ):
        raise ValueError(
            "Pillow release or advisory changed. Review the available fix."
        )


def _verify_source(repo: Path, sources: dict[str, str]) -> None:
    actual = subprocess.check_output(
        ["git", "rev-parse", *(f"HEAD:{name}" for name in sources)],
        cwd=repo,
        text=True,
    ).splitlines()
    if (
        actual != list(sources.values())
        or subprocess.run(
            ["git", "diff", "--quiet", "HEAD", "--", *sources], cwd=repo, check=False
        ).returncode
    ):
        raise ValueError("Source changed after risk assessment")


def reviewed_risk(
    repo: Path,
    record: Path,
    version: str,
    findings: list[dict[str, Any]],
    inventory_sha256: str,
    lock_sha256: str,
) -> dict[str, Any] | None:
    if version not in DECISIONS:
        if findings:
            raise ValueError("Unresolved dependency findings block publication")
        return None
    filename, expected_digest = DECISIONS[version]
    path = record.with_name(filename)
    if sha256(path) != expected_digest:
        raise ValueError("Owner decision differs from the reviewed risk")
    approval = json.loads(path.read_bytes())
    if (
        approval["version"] != version
        or approval["decision"] != "ACCEPTED_RISK"
        or findings != approval["findings"]
        or any(f["fix_versions"] for f in findings)
    ):
        raise ValueError("Findings differ from the exact accepted risk")
    if (
        sha256(record) != approval["release_evidence_sha256"]
        or inventory_sha256 != approval["inventory_sha256"]
        or lock_sha256 != approval["lock_sha256"]
    ):
        raise ValueError("Dependency evidence changed after risk assessment")
    _verify_source(repo, approval["source_objects"])
    _verify_current(approval, datetime.now(timezone.utc))
    return approval
