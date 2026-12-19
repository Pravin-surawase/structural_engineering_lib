"""SE9B frozen screens and independent geometric witnesses. No fabrication acceptance."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from math import hypot, pi, sqrt
from pathlib import Path

import pytest

from structural_lib.codes.is13920.joint_paths import (
    _Path,
    clearance,
    ring,
    transverse_hook,
)
from structural_lib.design.is13920.joint import review_joint_routes_v1
from structural_lib.services.joint_routes import _generate, _Plan

DEMO = runpy.run_path(
    str(Path(__file__).resolve().parents[2] / "examples/g1_reference/joint_routes.py")
)


@pytest.fixture(scope="module")
def cases():
    # Production boundary, including member checks. No cached verdict input.
    result = DEMO["review"]()
    assert result["trace"] == "SCREENED" and result["building_status"] == "HOLD"
    assert not result["eligible"]
    connected = result["connected"]
    assert connected["member_checks"] == "SCREENED"
    assert sum(len(line["rows"]) for line in connected["lines"].values()) == 468
    cuts = [
        r
        for stack in connected["stacks"].values()
        for m in stack["members"].values()
        for r in m["rows"]
    ]
    assert (
        len(cuts) == 216
        and sum(
            r["unsupported"] == "torsion_knm" and r["design_use"] == "ultimate"
            for r in cuts
        )
        == 108
    )
    for variant in result["variants"].values():
        assert variant["trial_sha256"] == connected["trial_sha256"]
        assert len(variant["failed_nodes"]) == len(variant["nodes"]) == 18
        assert not variant["eligible"] and variant["status"] == "FAIL"
        for name, row in variant["nodes"].items():
            assert row["ends"] == connected["nodes"][name]["ends"]
            assert row["joint_shear"] == "HOLD" and row["blocked"]
            assert row["clearances"]["link_beam"]["status"] == "COLLISION"
    return {k: v["nodes"] for k, v in result["variants"].items()}


def bracket(check, value):
    assert check["nominal_lower_mm"] - 1e-6 <= value <= check["nominal_upper_mm"] + 1e-6


def test_original_and_splayed_screen_against_independent_segment_minima(cases):
    # Independent finite-segment projection and triple products on the
    # original bar walks, with finer angular sampling for the side offsets.
    for option, targets in {
        "straight": (-8, -8, 7.1172428, 28),
        "x_only": (7.1172428, 14, 7.1172428, 28),
        "reroute": (16, 18, 16, 28),
        "fan": (10.1, 25.05, 16, 28),
    }.items():
        for label, v in zip(("A1", "A2", "B1", "B2"), targets, strict=True):
            bracket(cases[option]["RF-" + label]["longitudinal_screen"], v)
    for key in ("RF-A2", "RF-C2"):
        trial = cases["fan"][key]
        bound = trial["vertical_lane_bound"]
        assert bound["minimum_mm"] == pytest.approx(259.589285714)
        assert bound["through_centres_mm"] == [121, 177, 273, 329]
        assert (bound["first_mm"], bound["second_min_mm"], bound["available_mm"]) == (
            366,
            403,
            396,
        )
        gap = trial["longitudinal_screen"]
        assert gap["nominal_lower_mm"] > 25 and gap["adverse_mm"] <= 22.55 + 1e-8
        assert gap["status"] == "TOLERANCE"
        assert trial["assembly"]["status"] == "FAIL"
        bracket(trial["assembly"]["witness"], -10)
    center = cases["straight"]["RF-B2"]
    assert center["longitudinal_screen"]["status"] == "CLEAR"
    assert center["status"] == "FAIL" and center["assembly"]["status"] == "HOLD"


def test_steel_development_and_closure_are_separate_checks(cases):
    a = cases["straight"]["RF-A2"]["beam_ends"]["X-top-1"]
    assert a["credit_mm"] == 96 and a["required_mm"] == pytest.approx(
        12 * 435 / (4 * 2.24) + 24
    )
    assert a["tail_mm"] == 257 and a["available_mm"] == 607 and a["length_ok"]
    assert a["bend"]["full_stress_bearing_mpa"] == pytest.approx(435 * pi / 8)
    assert a["bend"]["standard_bend_exemption"] == "HOLD"
    assert cases["fan"]["RF-A2"]["beam_ends"]["X-left-1"]["length_ok"] is None
    for n, d, straight, bent in (
        ("A1", 20, 490, 800),
        ("A2", 25, 487.5, 825),
        ("B2", 28, 486, 812),
    ):
        for name in ("straight", "reroute", "fan_y"):
            node = cases[name]["RF-" + n]
            end = node["column_ends"]
            assert end["required_mm"] == pytest.approx(435 * d / (4 * 2.24))
            assert end["available_mm"] == (straight if name == "straight" else bent)
            assert (
                end["full_tension_length_ok"] is False and end["demand_basis"] == "HOLD"
            )
            if name != "straight":
                bracket(node["clearances"]["column_column"], -d)
            assert cases[name]["L1-" + n]["column_ends"]["type"] == "through"
    assert (
        cases["straight"]["RF-A2"]["closures"]["hoop_closure"]["status"] == "COLLISION"
    )
    c = cases["x_only"]["RF-A2"]["closures"]["hoop_closure"]
    assert c["overlap_quadrant_gap_mm"] == 2 and c["adverse_mm"] == -2.5
    fan = cases["fan"]["RF-A2"]
    assert fan["closures"]["hoop_closure"]["status"] == "CLEAR"
    bracket(fan["clearances"]["link_beam"], 25 - sqrt(2) * 14 - 11)
    h = fan["confinement"]
    assert h["adverse_pitch_mm"] == 45 and h["pitch_ok"]
    assert h["required_ash_mm2"] == pytest.approx(
        0.18 * 45 * 234 * 25 / 415 * (450 * 500 / (370 * 420) - 1)
    )
    assert not h["area_ok"] and h["restraint"] == "HOLD"
    assert h["tail_ok"] and not h["tail_after_shortening_ok"]


def test_slab_crossing_and_y_bar_identity():
    packets = DEMO["packets"]("slab")
    frame = DEMO["ROOF"]["review"]("slab", review_members=False)
    frame["nodes"] = {"RF-B2": frame["nodes"]["RF-B2"]}
    plan = _Plan.model_validate(json.loads(packets["routes"]))
    row = _generate(frame, json.loads(packets["scope"]), plan, True)["fan"]["nodes"][
        "RF-B2"
    ]
    bracket(row["clearances"]["slab_steel"], -10)
    assert row["paths"]["Y-top-1"]["points_mm"][0][0] == 104
    assert row["paths"]["X-top-1"]["points_mm"][0][1] == -104
    assert not row["eligible"]


@pytest.mark.parametrize("hand", [-1, 1])
def test_independent_seven_and_eight_crossings(hand):
    for z, level, offset, d, expected in (
        (90, 88, 34, 16, -10),
        (460, 454, 34, 16, -6),
        (94, 88, 28, 12, -4),
        (456, 454, 28, 12, -8),
    ):
        assert 0 < offset * sqrt(2) - 16 < 48
        tie = transverse_hook("YT", "Y", 190, level, hand, 16, 48, 8)
        # Hand denotes the side of the long leg. The return crosses the
        # opposite bar after the 135 degree turn, on both hooked ends.
        assert max(hand * x for x, _, _ in tie.points) == pytest.approx(16)
        assert all(hand * tip[0] < -offset for tip in (tie.points[0], tie.points[-1]))
        near = _Path("leg side", d, [(hand * offset, -250, z), (hand * offset, 250, z)])
        assert (
            clearance([(tie, near)], target_mm=0, allocation_mm=0)["status"] == "CLEAR"
        )
        bar = _Path("Y", d, [(-hand * offset, -250, z), (-hand * offset, 250, z)])
        gap = clearance([(tie, bar)], target_mm=0, allocation_mm=0)
        bracket(gap, expected)
        assert gap["status"] == "COLLISION"
    link = ring("link", 115, 238, 10, 25, 100, 12, (hand, -1), 0, "X", 275)
    corner = _Path("X", 16, [(-50, hand * 102, 50), (50, hand * 102, 50)])
    bracket(
        clearance([(link, corner)], target_mm=0, allocation_mm=0),
        25 - hypot(12, 12) - 13,
    )


@pytest.mark.parametrize(
    "fault", ["plan", "trial", "actions", "scope", "saved", "anchor"]
)
def test_no_reuse_of_saved_results_or_unsupported_anchors(fault):
    values = DEMO["packets"]("main12")
    if fault in ("saved", "anchor"):
        plan = json.loads(values["routes"])
        if fault == "saved":
            plan["eligible"] = True
        else:
            plan["options"]["fan"]["column_turn"] = "unqualified_head"
        values["routes"] = json.dumps(plan).encode()
        values["expected_routes_sha256"] = sha256(values["routes"]).hexdigest()
    else:
        k = {
            "plan": "routes",
            "trial": "trial",
            "actions": "capture",
            "scope": "scope",
        }[fault]
        values[k] += b" "
        if fault == "trial":
            values["expected_trial_sha256"] = sha256(values[k]).hexdigest()
    result = review_joint_routes_v1(**values)
    assert result["trace"] == "BLOCKED" and not result["variants"]
    assert "connected" not in result and result["joint_status"] == "HOLD"
