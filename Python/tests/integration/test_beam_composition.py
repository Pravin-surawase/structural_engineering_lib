# SPDX-License-Identifier: MIT
"""Pinned G+1 through bars, links, clear concrete and independent stock control."""

import json
import math
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.design.is13920.joint import measure_connected_beams_v1

DEMO = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "examples/g1_reference/beam_takeoff.py")
)


def test_measured_trial_preserves_all_failures_and_holds():
    result = DEMO["run"]()
    assert result["measurement"] == "MEASURED" and not result["eligible"]
    review = result["review"]
    assert review["trace"] == "SCREENED" and review["building_status"] == "HOLD"
    assert len(review["nodes"]) == 18
    assert len(result["lines"]) == len(review["lines"]) == 12
    assert len(result["straight_failures"]) == 144
    members = set()
    cuts = 0
    kg = stock = concrete = form = 0.0
    links = 0
    for key, line in result["lines"].items():
        x = "-X-" in key
        check = review["lines"][key]
        assert check["beam_status"] == "HOLD" and not check["eligible"]
        assert check["local_axes"] == (["+X", "+Z", "-Y"] if x else ["+Y", "+Z", "+X"])
        members.update(line["members"])
        cuts += len(check["rows"])
        for row in check["rows"].values():
            assert row["member"] in line["members"] and len(row["actions"]) == 6
            if row["design_use"] == "service":
                assert (
                    row["response"]["crack_width"]
                    == row["response"]["deflection"]
                    == "HOLD"
                )
            else:
                assert row["response"]["combined_code"] == "HOLD"
        bbs = line["bbs"]
        q = line["quantities"]
        assert (
            bbs["detail_revision_id"] == q["detail_revision_id"] == result["detail_id"]
        )
        assert q["bbs_result_id"] == line["bbs_result_id"]
        assert all(
            p["quantity_result_id"] == line["quantity_result_id"]
            for p in line["prices"]
        )
        assert len(bbs["link_zones"]) == 2
        assert [z["zone_id"] for z in bbs["link_zones"]] == line["members"]
        rows = {r["bar_mark"]: r for r in bbs["rows"]}
        n = 6 if key in ("L1-X-1", "L1-X-2") else 4
        assert (
            rows["top"]["scheduled_bar_count"]
            == rows["bottom"]["scheduled_bar_count"]
            == n
        )
        assert (
            rows["left"]["scheduled_bar_count"]
            == rows["right"]["scheduled_bar_count"]
            == 2
        )
        run = 10370 if x else 8420
        assert line["end_mm"] - line["start_mm"] == run
        for mark in ("top", "bottom", "left", "right"):
            assert rows[mark]["fabrication_cut_length_each_mm"] == run
        link = rows["link"]
        assert link["scheduled_bar_count"] == (62 if x else 48)
        links += link["scheduled_bar_count"]
        assert [
            s["bend_angle_degrees"] for s in link["dimensions"] if s["bend_radius_mm"]
        ] == pytest.approx([135, 90, 90, 90, 135])
        # Five arcs, two straight tails. Only the two clear spans own concrete.
        link_length = (1612 if x else 1428) + 11 * (3 * math.pi - 8)
        assert link["fabrication_cut_length_each_mm"] == pytest.approx(link_length)
        volume_term = (2 * n * 12**2 + 4 * 8**2) * run + link[
            "scheduled_bar_count"
        ] * 10**2 * link_length
        assert q["steel_scheduled_mass_kg"] == pytest.approx(
            volume_term * math.pi / 4 * 7.85e-6
        )
        assert bbs["stock_length_mm"] == pytest.approx(
            bbs["scheduled_cut_length_mm"] + sum(q["waste"].values())
        )
        stock += q["steel_stock_mass_kg"]
        kg += q["steel_scheduled_mass_kg"]
        concrete += q["concrete_volume_m3"]
        form += q["formwork_area_m2"]
    assert (len(members), cuts, links) == (24, 468, 660)
    assert (kg, stock, concrete, form) == pytest.approx(
        (1681.98442856, 2001.13294512, 15.939, 135.24)
    )
    assert [v["total_decimal"] for v in result["totals"]] == ["295514.20", "318492.84"]


@pytest.mark.parametrize("fault", ["link", "member", "revision", "force"])
def test_no_schedule_or_price_from_reused_or_incomplete_evidence(fault):
    scope, capture = DEMO["FRAME"]["FRAME"]["packets"]("R2")
    trial = json.loads(DEMO["fixed_layout"]())
    line = trial["lines"]["RF-X-1"]
    if fault == "link":
        line["link_mm"] = 12
    elif fault == "member":
        del trial["lines"]["RF-X-1"]
    elif fault == "revision":
        line["beam_revision"] = "unrelated"
    else:
        frame = json.loads(capture)
        del frame["rows"]["S+"]["RF-X-1-AB"]
        capture = json.dumps(frame).encode()
    raw = json.dumps(trial, sort_keys=True, separators=(",", ":")).encode()
    pin = sha256(raw).hexdigest() if fault in ("member", "revision") else DEMO["FIXED"]
    out = measure_connected_beams_v1(
        capture,
        scope=scope,
        scope_sha256=DEMO["FRAME"]["PINS"][0],
        expected_sha256=DEMO["FRAME"]["PINS"][1],
        trial=raw,
        expected_trial_sha256=pin,
        stock=DEMO["STOCK"],
        first_link_mm=25,
        link_centreline_radius_mm=11,
        link_tail_mm=100,
        rates=(DEMO["prices"](),),
    )
    assert out["measurement"] == "BLOCKED" and not out["eligible"]
    assert not out["lines"] and not out["totals"]
    assert out["review"]["issue"]
