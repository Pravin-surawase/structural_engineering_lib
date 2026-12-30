# SPDX-License-Identifier: MIT
"""Exercise the six-member joint on source and installed builds."""

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.services.interior_joint import review_interior_joint_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/interior_joint.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d10_reference.py"))[
    "verify"
]
BEAMS = DEMO["D08"]["capture"]()
COLUMNS = DEMO["D07"]["capture"]()
TRIALS = {k: DEMO["D09"]["trial"](k) for k in ("C1", "C2")}
JOINT = DEMO["joint_input"]()
WEST, EAST = "L1-X-2-AB", "L1-X-2-BC"
SOUTH, NORTH = "L1-Y-B-12", "L1-Y-B-23"
LOWER, UPPER = "C-B2-B0-L1", "C-B2-L1-RF"
MEMBERS = (WEST, EAST, SOUTH, NORTH, LOWER, UPPER)


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def run(
    *, joint=None, floor=None, columns=None, current=None, trials=None, pinned=False
):
    """Allow deliberate new synthetic captures so tests also reach physical controls."""
    j = json.loads(JOINT) if joint is None else joint
    f = encode(floor) if floor is not None else BEAMS
    c = encode(columns) if columns is not None else COLUMNS
    ts = TRIALS.copy() if trials is None else trials
    if not pinned:
        j.update(beam_sha256=digest(f), column_sha256=digest(c))
        if c != COLUMNS:
            for k, raw in ts.items():
                ts[k] = encode({**json.loads(raw), "capture_sha256": digest(c)})
            for item in j["trials"].values():
                item["column_trial_sha256"] = digest(ts[item["column_revision"]])
    raw = encode(j)
    return review_interior_joint_v1(
        f,
        c,
        current_basis=current or DEMO["CURRENT"],
        expected_beam_sha256=digest(BEAMS if pinned else f),
        expected_column_sha256=digest(COLUMNS if pinned else c),
        joint=raw,
        expected_joint_sha256=digest(JOINT if pinned else raw),
        column_trials=ts,
    )


def blocked(result):
    assert result["status"] == "BLOCKED" and result["issues"]
    assert result["joint_status"] == result["equilibrium"] == "HOLD"
    assert not result["cases"] and not result["trials"]


def test_joint_matches_independent_cases_and_remote_end_balance():
    result = DEMO["review"]()
    evidence = VERIFY(result)
    assert evidence["end_rows"] == evidence["balance_components"] == 36
    assert evidence["comparisons"]["frozen"]["direct"] == {
        "count": 216,
        "max_abs_error": 0,
    }
    assert evidence["comparisons"]["frozen"]["from_far_end"]["max_abs_error"] < 1e-7
    cases = result["cases"]
    assert cases["U0"]["nodal_on_joint"] == [0, 0, -27, 0, 0, 0]
    assert sum(
        r["element_on_joint"][2] for r in cases["U0"]["ends"].values()
    ) == pytest.approx(27)
    # D08 support-face moment is a different quantity at a different point.
    assert cases["U0"]["ends"][WEST]["element_on_joint"][4] == pytest.approx(
        -117.496535, abs=1e-6
    )
    assert cases["U+"]["ends"][UPPER]["element_on_joint"][3] == pytest.approx(
        -7.519817, abs=1e-6
    )
    assert cases["U-"]["ends"][UPPER]["element_on_joint"][3] == pytest.approx(
        7.519817, abs=1e-6
    )
    assert result["joint_status"] == "HOLD"


def test_matching_through_paths_do_not_establish_joint_acceptance():
    result = DEMO["review"]()
    for c in ("C1", "C2"):
        before, after = (result["trials"][f"{key}-{c}"] for key in ("J1", "J2"))
        assert before["straight_trial"] == "FAIL" and after["straight_trial"] == "CLEAR"
        assert (
            before["pairs"]["Z"]["bar_count"] == after["pairs"]["Z"]["bar_count"] == 8
        )
        assert after["pairs"]["X"]["through_area_mm2"] / before["pairs"]["X"][
            "through_area_mm2"
        ] == pytest.approx(64 / 75)
        assert after["changed_beam_steel"]
        assert after["column_cage_status"] == ("FAIL" if c == "C1" else "PASS")
        assert before["joint_status"] == after["joint_status"] == "HOLD"
    points = [
        next(p for p in result["trials"][k]["paths"] if p["bar_id"] == "C1")["start_mm"]
        for k in ("J2-C1", "J2-C2")
    ]
    assert points == [[-170, -195, -550], [-165, -190, -550]]


@pytest.mark.parametrize("missing", MEMBERS)
def test_all_six_ends_are_required_even_for_zero_components(missing):
    f, c = json.loads(BEAMS), json.loads(COLUMNS)
    record = c if missing in (UPPER, LOWER) else f
    del record["rows"]["U0"][missing]
    blocked(run(floor=f, columns=c))


@pytest.mark.parametrize(
    "case",
    [
        "different_step",
        "factor",
        "service",
        "lost_case",
        "analysis",
        "source",
        "split_node",
        "physical_gap",
        "wrong_end",
        "duplicate",
        "axes",
        "sign",
        "face",
        "stale_raw",
        "joint_revision",
        "column_trial",
    ],
)
def test_wrong_or_stale_cut_never_produces_partial_results(case):
    f, c, j = json.loads(BEAMS), json.loads(COLUMNS), json.loads(JOINT)
    ts = TRIALS.copy()
    current = DEMO["CURRENT"].copy()
    if case == "different_step":
        c["cases"]["S+"]["step"] = 2
    elif case == "factor":
        f["cases"]["U+"]["factors"]["roof_lateral"] *= -1
    elif case == "service":
        c["cases"]["S+"]["design_use"] = "ultimate"
    elif case == "lost_case":
        for d in (f, c):
            del d["cases"]["U-"], d["rows"]["U-"]
    elif case == "analysis":
        current["analysis_id"] = "ELASTIC-G1-R2"
    elif case == "source":
        c["source"] = "other analysis"
    elif case == "split_node":
        c["members"][UPPER]["i_node"] = "other"
    elif case == "physical_gap":
        for m in c["members"].values():
            for key in ("i_mm", "j_mm"):
                m[key][0] += 10
    elif case == "wrong_end":
        j["incident_ends"][EAST] = "j"
    elif case == "duplicate":
        c["members"][UPPER]["element_id"] = WEST
    elif case == "axes":
        f["axes"] = "local"
    elif case == "sign":
        c["convention"] = "element_on_joint"
    elif case == "face":
        f["rows"]["U0"][WEST][10] = 88.028
    elif case == "stale_raw":
        f["rows"]["U+"][WEST] = f["rows"]["U-"][WEST]
    elif case == "joint_revision":
        j["trials"]["J1-C1"]["joint_revision"] = "replacement"
    elif case == "column_trial":
        ts["C2"] = ts["C1"]
    blocked(
        run(
            floor=f,
            columns=c,
            joint=j,
            trials=ts,
            current=current,
            pinned=case in ("stale_raw", "joint_revision"),
        )
    )


@pytest.mark.parametrize("member", [WEST, UPPER])
def test_normalizes_declared_units_before_reversing_all_six_components(member):
    f, c = json.loads(BEAMS), json.loads(COLUMNS)
    d = f if member == WEST else c
    d["components"] = ["Fx_N", "Fy_N", "Fz_N", "Mx_Nmm", "My_Nmm", "Mz_Nmm"]
    for case in d["rows"].values():
        for name, pair in case.items():
            case[name] = [
                v * (1000 if i % 6 < 3 else 1_000_000) for i, v in enumerate(pair)
            ]
    item = run(floor=f, columns=c)
    assert item["equilibrium"] == "PASS"
    end = item["cases"]["U+"]["ends"][member]
    assert end["source_components"] == d["components"]
    expected = DEMO["review"]()["cases"]["U+"]["ends"][member]
    assert end["element_on_joint"] == pytest.approx(expected["element_on_joint"])


def test_double_nodal_weight_cannot_balance():
    j = json.loads(JOINT)
    j["unfactored_downward_kn"] *= 2
    result = run(joint=j)
    assert result["equilibrium"] == "FAIL" and result["joint_status"] == "HOLD"
    assert result["cases"]["U0"]["residual"] == pytest.approx(
        [0, 0, -27, 0, 0, 0], abs=1e-7
    )
    assert result["cases"]["S-"]["residual"][2] == pytest.approx(-18)


@pytest.mark.parametrize("k", range(6))
def test_balanced_member_can_still_break_any_one_joint_equation(k):
    c = json.loads(COLUMNS)
    pair = c["rows"]["U+"][UPPER]
    pair[k] += 1
    pair[k + 6] -= 1
    # Maintain end equilibrium about i while changing one nodal component.
    if k == 0:
        pair[10] += 3.2
    if k == 1:
        pair[9] -= 3.2
    result = run(columns=c)
    assert (
        result["equilibrium"] == "FAIL"
        and result["cases"]["U-"]["equilibrium"] == "PASS"
    )
    assert result["cases"]["U+"]["residual"] == pytest.approx(
        [-1 if i == k else 0 for i in range(6)], abs=1e-7
    )
    assert result["trials"]["J1-C1"]["straight_trial"] == "FAIL"


@pytest.mark.parametrize("member", MEMBERS)
def test_each_opposed_leg_requires_an_explicit_matching_path(member):
    j = json.loads(JOINT)
    schedule = j["trials"]["J2-C2"]["schedules"][member]
    next(iter(schedule["bars_mm"].values()))["centre_mm"][0] += 1
    result = run(joint=j)
    assert result["equilibrium"] == "PASS"
    assert result["trials"]["J2-C2"]["straight_trial"] == "FAIL"
    assert result["trials"]["J2-C1"]["straight_trial"] == "CLEAR"


@pytest.mark.parametrize(
    ("issue", "status"),
    [
        ("no_schedule", "HOLD"),
        ("unconfirmed", "HOLD"),
        ("swapped", "HOLD"),
        ("stale_cage", "HOLD"),
        ("changed_columns", "HOLD"),
        ("terminated", "FAIL"),
        ("terminated_missing", "FAIL"),
        ("stale_termination", "HOLD"),
        ("diameter", "FAIL"),
        ("missing_bar", "FAIL"),
    ],
)
def test_schedules_cannot_borrow_continuity_from_the_other_side(issue, status):
    j = json.loads(JOINT)
    rows = j["trials"]["J2-C2"]["schedules"]
    if issue == "no_schedule":
        del rows[UPPER]
    elif issue == "unconfirmed":
        rows[SOUTH]["continuation"] = "unknown"
    elif issue == "swapped":
        rows[UPPER], rows[LOWER] = rows[LOWER], rows[UPPER]
    elif issue == "stale_cage":
        rows[EAST]["revision"] = "B1"
    elif issue == "changed_columns":
        for key in (LOWER, UPPER):
            rows[key]["bars_mm"] = j["trials"]["J2-C1"]["schedules"][key]["bars_mm"]
    elif issue == "terminated":
        rows[EAST]["continuation"] = "terminated"
    elif issue in ("terminated_missing", "stale_termination"):
        del rows[WEST]
        rows[EAST]["continuation"] = "terminated"
        if issue == "stale_termination":
            rows[EAST]["revision"] = "B1"
    elif issue == "diameter":
        rows[WEST]["bars_mm"]["X1-2"]["diameter_mm"] = 20
    elif issue == "missing_bar":
        del rows[NORTH]["bars_mm"]["Y1-3"]
    result = run(joint=j)
    assert result["equilibrium"] == "PASS"
    trial = result["trials"]["J2-C2"]
    assert (
        trial["issues"]
        and trial["straight_trial"] == status
        and trial["joint_status"] == "HOLD"
    )


def test_crossing_beams_can_clash_even_if_vertical_bars_are_clear():
    j = json.loads(JOINT)
    rows = j["trials"]["J2-C2"]["schedules"]
    for key in (NORTH, SOUTH):
        rows[key]["bars_mm"]["Y1-1"]["centre_mm"][1] = 50
    result = run(joint=j)["trials"]["J2-C2"]
    assert result["clearances"]["beam_column"]["minimum_gap_mm"] == 16
    assert result["clearances"]["crossing_beams"]["minimum_gap_mm"] == pytest.approx(
        -16, abs=1e-7
    )
    assert result["straight_trial"] == "FAIL"


@pytest.mark.parametrize(
    "change",
    [
        "signed",
        "lost",
        "load",
        "balance",
        "face",
        "mark",
        "lost_hit",
        "shifted",
        "gap",
        "approval",
        "credit",
    ],
)
def test_independent_comparison_rejects_wrong_results(change):
    result = DEMO["review"]()
    case = result["cases"]["U+"]
    trial = result["trials"]["J1-C1"]
    if change == "signed":
        case["ends"][WEST]["element_on_joint"][4] *= -1
    elif change == "lost":
        del case["ends"][UPPER]
    elif change == "load":
        case["nodal_on_joint"][2] = 0
    elif change == "balance":
        case["residual"][0] = 1
    elif change == "face":
        case["ends"][WEST]["end"] = "i"
    elif change == "mark":
        trial["paths"][0]["members"].reverse()
    elif change == "lost_hit":
        trial["clearances"]["beam_column"]["intersections"].pop()
    elif change == "shifted":
        result["trials"]["J2-C2"]["paths"] = result["trials"]["J2-C1"]["paths"]
    elif change == "gap":
        trial["clearances"]["beam_column"]["minimum_gap_mm"] = 0
    elif change == "approval":
        result["joint_status"] = "PASS"
    elif change == "credit":
        result["trials"]["J2-C1"]["column_cage_status"] = "PASS"
    with pytest.raises(ValueError, match="Joint reference mismatch"):
        VERIFY(result)
