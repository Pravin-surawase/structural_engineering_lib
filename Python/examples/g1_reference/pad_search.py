"""Search the D12E R1/F2 bottom grid. Recheck each finalist as a supplied layout."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

from structural_lib.services.fixed_pad import review_fixed_pad_v1
from structural_lib.services.pad_candidate_search import select_fixed_pad_mesh_v1
from structural_lib.services.pad_connection import review_pad_connection_v1

F2 = runpy.run_path(str(Path(__file__).with_name("pad_resistance.py")))
DIAMETERS = [12, 16, 20, 25]
PITCHES = list(range(100, 226, 5))
PINS = {
    "expected_column_sha256": "1399e3ae19ef933ad9ab0935bb368bc1690fc8582fe5a2e8f5e8260ec770e386",
    "expected_request_sha256": "befee4405ad3c03c3483d0c0883ff8efbdeefe20bf56b9d99debfde542763e3f",
    "expected_trial_sha256": "1dadabcde1496ca21a5e8cf9c3a3d250cefa6e95682d813dac7e095fd1f0d631",
    "expected_mesh_sha256": "78af195dc5ac102745ca12b8c4925fb61dbfd4f70f23ca7e5436053f25d25d7b",
    "expected_detail_sha256": "34ffc2d4631d4e372ecea6fefe160e38b6b91f4755d424df42a3827ccfcc8288",
    "expected_resistance_sha256": "553894b8d5c51f0a5b012156119cc9eb27f193d19f1c251bf2d29d4c68c284d1",
}


def search(baseline, diameters, pitches):
    return select_fixed_pad_mesh_v1(
        baseline=baseline,
        diameters_mm=diameters,
        pitches_mm=pitches,
        steel_density_kg_m3=7850,
    )


def replay(result, key):
    """Reconstruct candidate documents from the original, independent of returned bytes."""
    base = F2["inputs"]()
    row = result["candidates"][key]
    d, p = row["diameter_mm"], row["pitch_mm"]
    suffix = f"M{d}-{p}"
    saved = result["reviews"][key]
    for name in ("mesh", "detail", "resistance"):
        doc = json.loads(base[name])
        if (d, p) != (20, 150):
            if name == "mesh":
                doc.update(diameter_mm=d, pitch_mm=p)
            if name == "detail":
                doc.update(
                    trial_id="F2-" + suffix, mesh_sha256=base["expected_mesh_sha256"]
                )
            if name == "resistance":
                doc.update(
                    revision="D12E-F2-" + suffix,
                    detail_sha256=base["expected_detail_sha256"],
                )
        raw = F2["encode"](doc)
        digest = sha256(raw).hexdigest()
        if digest != row[name + "_sha256"] or raw != saved["documents"][name].encode():
            raise ValueError(f"Changed {name} for {key}")
        base[name] = raw
        base["expected_" + name + "_sha256"] = digest
    pad = review_fixed_pad_v1(
        **{
            k: base[k]
            for k in (
                "column_capture",
                "current_basis",
                "expected_column_sha256",
                "request",
                "expected_request_sha256",
                "mesh",
                "expected_mesh_sha256",
            )
        }
    )
    connection = review_pad_connection_v1(**base)
    for k, reviewed in (("pad", pad), ("connection", connection)):
        if F2["encode"](reviewed) != F2["encode"](saved[k]):
            raise ValueError(f"Changed {k} review for {key}")


def review():
    baseline = F2["inputs"]()
    if any(baseline[k] != v for k, v in PINS.items()):
        raise ValueError("Use the original R1 F2 benchmark.")
    fine = search(baseline, DIAMETERS, PITCHES)
    coarse = search(baseline, DIAMETERS, PITCHES[::5])
    for result in (fine, coarse):
        if result["status"] != "SELECTED":
            raise ValueError(result["issues"])
        for key in result["ranked"]:
            replay(result, key)

    controls = {}
    reasons = {}

    def blocked(name, base, ds=None, ps=None):
        attempt = search(base, ds or [20], ps or [215, 220])
        if (
            attempt["selected"] is not None
            or attempt["ranked"]
            or attempt["minimum_ties"]
        ):
            raise ValueError(f"Invalid selection for {name}")
        controls[name] = attempt["status"]
        reasons[name] = {
            "issues": attempt["issues"],
            "candidates": attempt["candidates"],
        }

    for name in ("missing", "mixed", "clash", "short"):
        blocked(name, F2["inputs"](name))
    blocked("all_rejected", baseline, [12, 25], [150, 225])
    missing = {k: v for k, v in baseline.items() if "resistance" not in k}
    blocked("missing_resistance", missing)
    stale = baseline.copy()
    stale["mesh"] = fine["reviews"][fine["selected"]]["documents"]["mesh"].encode()
    blocked("stale_mesh", stale)
    stale = baseline.copy()
    stale["current_basis"] = {**baseline["current_basis"], "model_revision": 2}
    blocked("stale_model", stale)
    return {"fine": fine, "coarse": coarse, "controls": controls, "reasons": reasons}


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, allow_nan=False))
