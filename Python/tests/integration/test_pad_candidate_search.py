"""R1 F2 search evidence and outcome-changing finite-quantity controls."""

from __future__ import annotations

import json
import math
import runpy
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.codes.is456.footing.contact import transfer_to_pad
from structural_lib.codes.is456.footing.fixed_pad import (
    FixedPadSection,
    check_fixed_mesh,
    check_fixed_pad,
)
from structural_lib.services.pad_connection import review_pad_connection_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/pad_search.py"))
CHECK = runpy.run_path(str(ROOT / "docs/verification/check_g1_d13a_reference.py"))
F2 = DEMO["F2"]
search = DEMO["search"]


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def test_independent_search_and_full_replays(report):
    verified = CHECK["verify"](report)
    assert verified["numeric_comparisons"] == 3373 + 5 * 3 * 2 * 2
    fine = report["fine"]
    assert fine["counts"] == {"ELIGIBLE": 5, "REJECTED": 99, "HOLD": 0}
    rows = fine["candidates"]
    assert (
        sum("NOMINAL_STRIP_AREA_NOT_DELIVERED" in r["failed"] for r in rows.values())
        == 85
    )
    assert sum(r["full_review"] for r in rows.values()) == 5
    assert all(r["failed"] for r in rows.values() if not r["full_review"])
    for field in ("mesh_sha256", "detail_sha256", "resistance_sha256"):
        assert len({r[field] for r in rows.values()}) == 104
    assert fine["source"] == DEMO["PINS"]
    assert fine["reviews"]["20@150"]["connection"] == json.loads(
        json.dumps(review_pad_connection_v1(**F2["inputs"]()))
    )
    assert report["coarse"]["selected"] == "20@200"
    assert fine["minimum_ties"] == ["20@215", "20@220"]
    assert fine["selected"] == "20@215"
    assert fine["bottom_saving_percent"] == pytest.approx(30)
    for k in fine["minimum_ties"]:
        assert rows[k]["bottom_length_m"] == 80.64
        assert rows[k]["bottom_mass_kg"] == pytest.approx(198.870355)
        for key, v in fine["reviews"][k]["pad"]["cases"].items():
            if key in {"U+", "U-"}:
                assert v["strength"]["status"] == "HOLD"
                assert (
                    v["strength"]["punching"]["model"] == "NORMAL_PRESSURE_SENSITIVITY"
                )
                assert (
                    fine["reviews"][k]["connection"]["cases"][key]["punching"] == "PASS"
                )


def test_finite_width_can_reverse_flexure_verdict():
    # Sensitivity load, separate from the unchanged F2 actions.
    p = FixedPadSection(3000, 1150, 450, 500, 25, 500, 60, 20, 210)
    load = transfer_to_pad(
        reaction=(0, 0, 7500, 0, 0, 0),
        joint_mm=(0, 0, 0),
        underside_mm=(0, 0, -1150),
        x_mm=3000,
        y_mm=3000,
        thickness_mm=1150,
        density_kn_m3=25,
        overburden_kpa=0,
        gravity_factor=1.5,
    )
    mesh = check_fixed_mesh(p)
    assert mesh["bars_per_axis"] == 14
    assert mesh["failed"] == ["NOMINAL_STRIP_AREA_NOT_DELIVERED"]
    result = check_fixed_pad(p, load)
    x, y = result["axes"]["X"], result["axes"]["Y"]
    assert x["steel_mm2_m"] == y["steel_mm2_m"] == pytest.approx(14 * 100 * math.pi / 3)
    assert x["resistance_knm_m"] == pytest.approx(669.782669)
    assert x["sides"]["+"]["moment_knm_m"] == pytest.approx(677.34375)
    # Pitch alone would imply 683.056449 kN.m/m, falsely clearing X.
    assert x["sides"]["+"]["flexure"] == "FAIL"
    assert y["sides"]["+"]["flexure"] == "PASS"
    assert result["status"] == "FAIL"


def test_quantity_order_and_repetition_cannot_change_selection(report):
    original = F2["inputs"]()
    baseline = deepcopy(original)
    reversed_run = search(
        baseline, [25, 20, 16, 12, 20], list(reversed(DEMO["PITCHES"]))
    )
    assert json.loads(json.dumps(reversed_run)) == report["fine"]
    assert baseline == original
    other = search(baseline, [25, 20], [225, 218, 217, 215])
    assert other["minimum_ties"] == ["20@215", "20@217", "20@218"]
    assert other["search_sha256"] != report["fine"]["search_sha256"]


def test_holds_and_failures_survive_ranking(report):
    def sample(name):
        return report["reasons"][name]["candidates"]["20@215"]

    assert "nominal_faces" in sample("clash")["failed"]
    assert "anchorage" in sample("short")["failed"]
    assert "ground" in sample("missing")["holds"]
    assert "ground" in sample("mixed")["holds"]
    assert "U+.joint" in sample("mixed")["failed"]
    assert report["reasons"]["stale_model"]["candidates"] == {}
    assert report["reasons"]["stale_mesh"]["candidates"] == {}
    assert "Y_ANCHORAGE" in report["fine"]["candidates"]["25@150"]["failed"]


@pytest.mark.parametrize(
    "source",
    ["mesh", "column_trial", "request", "resistance", "column_capture", "detail"],
)
def test_baseline_must_be_bound_before_minting_a_draft(source):
    base = F2["inputs"]()
    base[source] += b" "
    result = search(base, [20], [215])
    assert result["status"] == "BLOCKED" and result["issues"]
    assert result["selected"] is None and not result["candidates"]


def test_repair_valid_but_inadequate_baseline_and_check_direct_spacing():
    base = F2["inputs"]()

    def update(name, **changes):
        raw = F2["encode"]({**json.loads(base[name]), **changes})
        base[name] = raw
        digest = sha256(raw).hexdigest()
        base["expected_" + name + "_sha256"] = digest
        return digest

    mesh = update("mesh", pitch_mm=40)
    detail = update("detail", mesh_sha256=mesh)
    update("resistance", detail_sha256=detail)
    assert "BOTTOM_BAR_SPACING" in review_pad_connection_v1(**base)["failed"]
    result = search(base, [20], [40, 215])
    assert "BOTTOM_BAR_SPACING" in result["candidates"]["20@40"]["failed"]
    assert result["selected"] == "20@215"
    assert result["baseline_connection"] == "FAIL"


def test_replay_rejects_relabelled_winner(report):
    result = deepcopy(report["fine"])
    result["reviews"]["20@215"]["documents"] = result["reviews"]["20@220"]["documents"]
    with pytest.raises(ValueError, match="Changed mesh"):
        DEMO["replay"](result, "20@215")
