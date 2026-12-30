"""Independent stiffness and concrete-strip targets for SE9A, not design approval."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.codes.is13920.joint_screen import horizontal_factor_gaps
from structural_lib.design.is13920.joint import review_connected_joints_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/roof_joints.py"))
# Independent 3-D stiffness with upper-node weights, followed by Gauss
# integration split at zero and plateau strains. Separate bracketed axial
# equilibrium for each physical leg. J5 beam comparison here is at P=0.
# X then Y, each U0,U+,U-. Only B1 and B3 change in the second baseline.
BASE = {
    "A1": [
        0.89991235654,
        0.8847244401,
        0.89078897236,
        1.16042905656,
        1.14035688735,
        1.14866109501,
    ],
    "A2": [
        0.93141957917,
        0.91171294126,
        0.91478894304,
        0.60000201486,
        0.58782312945,
        0.58980299031,
    ],
    "A3": [
        0.90011013602,
        0.88781947833,
        0.88801906365,
        1.16068408003,
        1.14459595764,
        1.14486924425,
    ],
    "B1": [
        0.4715748649,
        0.46067829327,
        0.46210757558,
        1.21433122813,
        1.18767278435,
        1.19117930662,
    ],
    "B2": [
        0.49166710083,
        0.47963997617,
        0.47963997617,
        0.633046984,
        0.61787490719,
        0.61787490719,
    ],
    "B3": [
        0.46896702205,
        0.45998857786,
        0.45855447161,
        1.20796727609,
        1.18597967457,
        1.18245718993,
    ],
    "C1": [
        0.9006140664,
        0.88842556688,
        0.88822603507,
        1.16133386766,
        1.14542583064,
        1.14515263517,
    ],
    "C2": [
        0.92532187503,
        0.90984827618,
        0.90676082809,
        0.59626806683,
        0.58662078326,
        0.58463004203,
    ],
    "C3": [
        0.8946940735,
        0.88658987358,
        0.88050872949,
        1.15370066687,
        1.14291210074,
        1.13457953656,
    ],
}
RETRY = {
    "B1": [
        0.54385576337,
        0.53527738689,
        0.53643835034,
        1.40470151119,
        1.38248666302,
        1.38543929186,
    ],
    "B3": [
        0.54185972675,
        0.53471716192,
        0.53355233068,
        1.39951827781,
        1.38106195406,
        1.37809985289,
    ],
}


@pytest.mark.parametrize("revision", ["20", "two_lines"])
def test_all_54_original_probes_in_both_senses(revision):
    r = DEMO["review"](revision, review_members=False)
    assert r["trace"] == "SCREENED" and r["member_checks"] == "NOT_EVALUATED"
    assert r["building_status"] == r["joint_status"] == "HOLD" and not r["eligible"]
    assert len(r["nodes"]) == 18
    assert r["combinations"]["horizontal_rank"] == 1
    assert r["combinations"]["seismic_coverage"] == "HOLD"
    assert len(r["combinations"]["orthogonal_example_missing"]) == 13
    for node, targets in (BASE if revision == "20" else BASE | RETRY).items():
        roof = r["nodes"]["RF-" + node]
        assert roof["column_legs"] == [f"C-{node}-L1-RF"]
        assert len(r["nodes"]["L1-" + node]["column_legs"]) == 2
        assert roof["applicability"] == "HOLD"
        assert all(max(row.values()) < 0.08 for row in roof["axial_over_fck"].values())
        for sign in "+-":
            ratios = [
                roof["directions"][p + sign]["cases"][k]["zero_beam_p_ratio"]
                for p in "XY"
                for k in ("U0", "U+", "U-")
            ]
            assert ratios == pytest.approx(targets, abs=1e-8)
    for metric in ("zero_beam_p_ratio", "concurrent_ratio"):
        flags = [(n, p, k) for n, p, k in r["below"][metric] if n.startswith("RF")]
        assert len(flags) == 36
        assert sum(p == "X" and n[3] != "B" for n, p, k in flags) == 18
        assert sum(p == "X" and n[3] == "B" for n, p, k in flags) == 9
        assert {n for n, p, k in flags if p == "Y"} == {"RF-A2", "RF-B2", "RF-C2"}
    assert r["lines"]["RF-X-2"]["side_detail"]["side_detail"] == "FAIL"


def test_concurrent_actions_distinct_from_extrema_and_physical_holds():
    r = DEMO["review"]()
    assert r["trace"] == "SCREENED" and r["member_checks"] == "SCREENED"
    assert not any(r["below"].values()) and not r["eligible"]
    d = r["nodes"]["RF-B2"]["directions"]["X+"]
    assert d["column_direction"] == "X-"
    assert d["envelope"]["column_cases"] == {"C-B2-L1-RF": "U+"}
    assert d["envelope"]["beam_case"] == "U0"
    assert d["envelope"]["ratio"] == pytest.approx(1.04643936793)
    assert d["cases"]["U+"]["concurrent_ratio"] == pytest.approx(1.05904891388)
    assert d["cases"]["U+"]["axial_kn"] == pytest.approx(
        {
            "C-B2-L1-RF": 198.995728829,
            "RF-X-2-AB": 28.285812129,
            "RF-X-2-BC": 24.082709374,
        }
    )
    a = r["nodes"]["L1-B2"]["directions"]["Y+"]["cases"]["U0"]
    assert a["axial_kn"] == pytest.approx(
        {
            "C-B2-B0-L1": 565.364672578,
            "C-B2-L1-RF": 248.744661036,
            "L1-Y-B-12": -2.669419902,
            "L1-Y-B-23": -2.656985020,
        }
    )
    # Strength sees each axial component from the same six-component row.
    node = r["nodes"]["L1-B2"]
    for case, action in node["actions"].items():
        assert len(action["ends"]) == 6
        if action["selector"]["design_use"] == "ultimate":
            for direction, plane in node["directions"].items():
                values = plane["cases"][case]["axial_kn"]
                assert values == {
                    m: leg["cut"][2 if leg["axis"] == "Z" else 0]
                    for m, leg in action["ends"].items()
                    if leg["axis"] in (direction[0], "Z")
                }
    cuts = [v for line in r["lines"].values() for v in line["rows"].values()]
    assert len(cuts) == 468
    assert sum(v["straight"] == "FAIL" for v in cuts) == 144
    ends = [
        v
        for s in r["stacks"].values()
        for m in s["members"].values()
        for v in m["rows"]
    ]
    assert len(ends) == 216
    assert (
        sum(
            "shear" in e
            and e["unsupported"] == "torsion_knm"
            and e["shear"]["status"] == "HOLD"
            for e in ends
        )
        == 108
    )


def test_web_steel_slab_direction_and_adjacent_nodes_invalidate_a_local_choice():
    def x(case, n="RF-B2", sense="+"):
        return case["nodes"][n]["directions"]["X" + sense]["envelope"]["ratio"]

    omit, full, slab, move = [
        DEMO["review"](name, review_members=False)
        for name in ("omit_web", "include_web", "slab", "trade")
    ]
    assert x(omit) == pytest.approx(1.064072042)
    assert x(full) == pytest.approx(0.891724258)
    assert x(slab, sense="-") == pytest.approx(0.982733662)
    assert x(slab, "RF-A1") == pytest.approx(1.199473823)
    assert x(slab, "RF-A1", "-") == pytest.approx(1.060741195)
    assert set(map(tuple, slab["below"]["envelope"])) == {
        ("RF-" + n, "X") for n in ("B1", "B2", "B3")
    }
    assert len(slab["below"]["concurrent_ratio"]) == 6
    assert x(move, "RF-B1") > 1.053071485 and x(move, "RF-B2") < 1
    assert x(move, "L1-B2") == pytest.approx(1.390596044)


def test_independent_horizontal_control_detects_duplicate_replacing_one_sign():
    factors = {"gravity": (1.5, 1.5, 0.0, 0.0)}
    for suffix, d, imposed, e in (
        ("DIL", 1.2, 1.2, 1.2),
        ("D", 1.5, 0.0, 1.5),
        ("lowD", 0.9, 0.0, 1.5),
    ):
        factors.update(
            {
                suffix + "+X": (d, imposed, e, 0.0),
                suffix + "-X": (d, imposed, -e, 0.0),
                suffix + "+Y": (d, imposed, 0.0, e),
                suffix + "-Y": (d, imposed, 0.0, -e),
            }
        )
    assert horizontal_factor_gaps(factors) == []
    factors["lowD-Y"] = factors["lowD+Y"]
    assert horizontal_factor_gaps(factors) == [(0.9, 0.0, 0.0, -1.5)]


@pytest.mark.parametrize(
    "fault",
    [
        "leg",
        "action",
        "topology",
        "case",
        "through",
        "revision",
        "centres",
        "pin",
        "slab",
    ],
)
def test_incomplete_or_stale_inputs_never_leave_partial_ratios(fault):
    scope, capture = map(json.loads, DEMO["FRAME"]["packets"]("R2"))
    trial = json.loads(DEMO["schedule"]("main12"))
    if fault == "action":
        del capture["rows"]["U+"]["RF-Y-B-12"]
    if fault == "leg":
        del trial["stacks"]["B2"]
    if fault == "topology":
        scope["roof_nodes"].append("L1-B2")
    if fault == "case":
        for obj in (
            scope["cases"],
            capture["cases"],
            capture["rows"],
            capture["reactions"],
        ):
            del obj["U-"]
    if fault == "through":
        trial["lines"]["RF-X-1"]["members"].reverse()
    if fault == "revision":
        trial["stacks"]["A1"]["reinforcement_revision"] = "OLD"
    if fault == "centres":
        trial["stacks"]["A2"]["bar_centres_xy_mm"]["C1"][0] += 1
    if fault == "slab":
        trial["lines"]["RF-X-2"]["extra_top_area_mm2"] = 80
    u, v = (json.dumps(z).encode() for z in (scope, capture))
    a, b = sha256(u).hexdigest(), sha256(v).hexdigest()
    trial.update(scope_sha256=a, capture_sha256=b)
    for stack in trial["stacks"].values():
        stack["capture_sha256"] = b
    q = json.dumps(trial).encode()
    r = review_connected_joints_v1(
        v,
        scope=u,
        scope_sha256=a,
        expected_sha256=b,
        trial=q,
        expected_trial_sha256="0" * 64 if fault == "pin" else sha256(q).hexdigest(),
        review_members=False,
    )
    assert r["trace"] == "BLOCKED" and not r["nodes"] and "issue" in r
    assert r["joint_status"] == "HOLD" and not r["eligible"]
