# SPDX-License-Identifier: MIT
"""D09 signed stack, independent cages and incomplete or adverse controls."""

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.services.column_stack import review_column_stack_trial_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/column_stack.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d09_reference.py"))[
    "verify"
]
D07 = DEMO["D07"]
CAPTURE = D07["capture"]()
LOWER, UPPER = D07["SEGMENTS"]


def design(key="C2"):
    return json.loads(DEMO["trial"](key))


def run(spec, forces=None, *, refresh=True):
    """Only explicitly constructed controls receive a new trial and source pin."""
    blob = CAPTURE if forces is None else json.dumps(forces).encode()
    digest = sha256(blob).hexdigest()
    if refresh:
        spec["capture_sha256"] = digest
    trial = json.dumps(spec, sort_keys=True, separators=(",", ":")).encode()
    return review_column_stack_trial_v1(
        blob,
        current_basis=D07["CURRENT"],
        expected_sha256=digest,
        trial=trial,
        expected_trial_sha256=sha256(trial).hexdigest(),
    )


def row(review, member, case, end):
    return next(
        r
        for r in review["members"][member]["rows"]
        if (r["case_id"], r["end"]) == (case, end)
    )


def blocked(result):
    assert result["status"] == "BLOCKED" and result["issues"]
    assert result["member_status"] == "HOLD" and not result["members"]


def test_complete_installed_stack_agrees_with_the_independent_references():
    report = json.loads(json.dumps(DEMO["review"](), allow_nan=False))
    verified = VERIFY(report)
    assert verified["signed_rows_per_trial"] == 24 and verified["building"] == "HOLD"
    for values in verified["comparisons"].values():
        assert values["capacity_knm"]["count"] == values["shear_kn"]["count"] == 24
        assert values["section_ratio"]["count"] == values["shear_ratio"]["count"] == 12
        assert values["bar_strain"]["count"] == 96
    for m in (LOWER, UPPER):
        assert report["C1"]["members"][m]["trial_status"] == "FAIL"
        assert report["C2"]["members"][m]["trial_status"] == "PASS"
        assert all(
            rev["members"][m]["member_status"] == "HOLD" for rev in report.values()
        )
    old = row(report["C1"], UPPER, "U+", "j")
    new = row(report["C2"], UPPER, "U+", "j")
    assert old["row_id"] == new["row_id"]
    assert old["section"]["governing_ratio"] == pytest.approx(0.0855646561223)
    assert new["section"]["governing_ratio"] == pytest.approx(0.0872211065423)
    assert old["shear"]["status"] == "HOLD" and new["shear"]["status"] == "PASS"


def test_physical_faces_and_bar_names_survive_reversal_and_reordered_schedule():
    spec = design("C1")
    spec["bar_centres_xy_mm"] = dict(reversed(spec["bar_centres_xy_mm"].items()))
    result = run(spec)
    assert result["cage"]["slot_to_bar"]["C1"] == "C6"
    for m in (LOWER, UPPER):
        for end in "ij":
            plus, minus = (row(result, m, c, end)["section"] for c in ("U+", "U-"))
            assert plus["compression_faces"] == (
                {"x": "top", "y": "right"}
                if end == "i"
                else {"x": "bottom", "y": "left"}
            )
            assert all(
                plus["compression_faces"][k] != minus["compression_faces"][k]
                for k in "xy"
            )
            assert plus["governing_ratio"] == pytest.approx(minus["governing_ratio"])
            gravity = row(result, m, "U0", end)["section"]
            assert gravity["compression_faces"] == {"x": None, "y": None}
            assert gravity["interaction_ratio"] == 0 < gravity["governing_ratio"]
            assert gravity["governing_basis"] == "minimum_eccentricity_y"
    s = row(result, UPPER, "S+", "j")["service"]["state"]
    by_id = {b["bar"]["bar_id"]: b["bar"] for b in s["bars"]}
    assert (by_id["C1"]["x_from_left_mm"], by_id["C1"]["y_from_top_mm"]) == (55, 445)
    assert (by_id["C6"]["x_from_left_mm"], by_id["C6"]["y_from_top_mm"]) == (55, 55)


@pytest.mark.parametrize(
    "missing",
    ["hoop", "link", "bracing", "sway", "x", "y", "shear_basis", "service_limit"],
)
def test_unsupported_or_partial_evidence_never_approves_the_trial(missing):
    spec = design()
    leg = spec["members"][LOWER]
    if missing == "hoop":
        spec["reinforcement"]["tie"] = None
    elif missing == "link":
        spec["reinforcement"]["cross_ties"].pop()
    elif missing == "bracing":
        leg["braced"] = None
    elif missing == "sway":
        leg["braced"] = False
    elif missing in ("x", "y"):
        leg[missing] = None
    elif missing == "shear_basis":
        spec["two_plane_interaction_basis"] = None
    elif missing == "service_limit":
        spec["concrete_linear_limit_nmm2"] = 0.5
    result = run(spec)
    assert result["members"][LOWER]["trial_status"] == "HOLD"
    item = row(result, LOWER, "U+", "i")
    assert item["section"]["governing_ratio"] > 0
    if missing == "service_limit":
        assert row(result, LOWER, "S+", "i")["service"]["status"] == "HOLD"
    else:
        assert item["shear"]["status"] == "HOLD"


def test_independent_end_restraints_and_unsupported_length_do_not_move_the_physical_cut():
    spec = design()
    leg = spec["members"][LOWER]
    leg["trial_unsupported_length_mm"] = 2800
    leg["x"] = {"condition": "FIXED_FIXED", "basis": "restraint sensitivity X"}
    leg["y"] = {"condition": "FIXED_HINGED", "basis": "restraint sensitivity Y"}
    result = run(spec)
    planes = result["members"][LOWER]["axes"]
    assert (planes["x"]["effective_mm"], planes["y"]["effective_mm"]) == (1820, 2240)
    assert planes["x"]["slenderness"] == pytest.approx(1820 / 500)
    assert planes["y"]["slenderness"] == pytest.approx(2240 / 450)
    cut = row(result, LOWER, "U0", "j")
    assert cut["station_mm"] == 3200
    assert cut["section"]["minimum_eccentricity_x_mm"] == pytest.approx(
        2800 / 500 + 500 / 30
    )


@pytest.mark.parametrize("axis,depth", [("x", 500), ("y", 450)])
def test_exact_slender_boundary_routes_signed_ends_together_and_holds_short_shear(
    axis, depth
):
    spec = design()
    spec["members"][UPPER][axis] = {
        "condition": "SUPPLIED",
        "effective_mm": 12 * depth,
        "basis": "synthetic at limit",
    }
    result = run(spec)
    upper = result["members"][UPPER]
    assert upper["axes"][axis]["classification"] == "SLENDER"
    assert upper["trial_status"] == "HOLD"
    assert not result["members"][LOWER]["slender_checks"]
    for case in ("U0", "U+", "U-"):
        check = upper["slender_checks"][case]
        ends = [row(result, UPPER, case, end) for end in "ij"]
        assert check["source_row_ids"] == [r["row_id"] for r in ends]
        expected = ends[0]["cut"]["p_kn"] * (12**2) * depth / 2_000_000
        assert check["axes"][axis]["additional_moment_knm"] == pytest.approx(expected)
        assert check["axes"]["y" if axis == "x" else "x"]["additional_moment_knm"] == 0
        assert all(r["shear"]["status"] == "HOLD" for r in ends)
        assert all(
            r["station_mm"] is None
            for r in check["strength"]["evaluated"].values()
            if r["kind"] != "supplied_end"
        )


@pytest.mark.parametrize("factor", [0.4999, 1.01])
def test_outside_braced_limits_cannot_bypass_the_profile_on_two_short_axes(factor):
    spec = design()
    leg = spec["members"][LOWER]
    leg["y"] = {
        "condition": "SUPPLIED",
        "basis": "sensitivity",
        "effective_mm": factor * leg["trial_unsupported_length_mm"],
    }
    result = run(spec)["members"][LOWER]
    assert result["axes"]["y"]["status"] == result["trial_status"] == "HOLD"


@pytest.mark.parametrize("vx, expected", [(125, "HOLD"), (250, "FAIL")])
def test_unresolved_shared_hoop_retains_proved_component_failure(vx, expected):
    spec = design()
    spec["two_plane_interaction_basis"] = None
    forces = json.loads(CAPTURE)
    # Paired reactions close over the 3.2 m segment. Two Ø8 legs at 100 mm.
    forces["rows"]["U+"][LOWER] = [
        vx,
        -1,
        450,
        1.6,
        1.6 * vx,
        0,
        -vx,
        1,
        -450,
        1.6,
        1.6 * vx,
        0,
    ]
    shear = row(run(spec, forces), LOWER, "U+", "i")["shear"]
    assert shear["planes"][0]["capacity_kn"] == pytest.approx(211.67914904)
    assert shear["status"] == expected and shear["screen_ratio"] is None


@pytest.mark.parametrize("issue", ["missing", "pitch", "cover"])
def test_strength_overload_survives_concurrent_restraint_problems(issue):
    spec = design("C1" if issue == "cover" else "C2")
    if issue == "missing":
        spec["reinforcement"]["tie"] = None
    if issue == "pitch":
        spec["reinforcement"]["tie"]["spacing_mm"] = 350
    forces = json.loads(CAPTURE)
    pair = forces["rows"]["U+"][UPPER]
    pair[3] += 500
    pair[9] -= 500
    result = run(spec, forces)
    assert result["cage"]["status"] == ("HOLD" if issue == "missing" else "FAIL")
    assert result["members"][UPPER]["trial_status"] == "FAIL"
    for end in "ij":
        strength = row(result, UPPER, "U+", end)["section"]
        assert strength["status"] == "FAIL" and strength["governing_ratio"] > 1


@pytest.mark.parametrize("braced", [True, None])
def test_one_shared_hoop_cannot_be_credited_in_full_twice(braced):
    forces = json.loads(CAPTURE)
    # Exact 3.2 m end equilibrium. Neither plane fails individually.
    forces["rows"]["U+"][LOWER] = [
        125,
        -125,
        450,
        200,
        200,
        0,
        -125,
        125,
        -450,
        200,
        200,
        0,
    ]
    spec = design()
    spec["members"][LOWER]["braced"] = braced
    report = run(spec, forces)
    shear = row(report, LOWER, "U+", "i")["shear"]
    assert all(p["utilization"] < 1 for p in shear["planes"])
    assert shear["screen_ratio"] > 1 and shear["status"] == "FAIL"
    assert report["members"][LOWER]["trial_status"] == "FAIL"


def test_nonzero_torsion_is_retained_and_holds_only_the_affected_leg():
    forces = json.loads(CAPTURE)
    pair = forces["rows"]["U+"][LOWER]
    pair[5], pair[11] = 13, -13
    report = run(design(), forces)
    for end in "ij":
        item = row(report, LOWER, "U+", end)
        assert item["unsupported"] == "torsion_knm" and item["cut"]["torsion_knm"] == 13
    assert report["members"][LOWER]["trial_status"] == "HOLD"
    assert report["members"][UPPER]["trial_status"] == "PASS"


@pytest.mark.parametrize(
    "issue",
    [
        "member",
        "joint",
        "element",
        "missing_leg",
        "axes",
        "length",
        "duplicate_bar",
        "moved_bar",
        "wrong_cage",
        "condition",
        "analysis",
        "mixed_ends",
        "stale_capture",
    ],
)
def test_bad_binding_returns_no_partial_member_result(issue):
    spec = design()
    leg = spec["members"][UPPER]
    actions = json.loads(CAPTURE)
    if issue == "member":
        spec["members"]["other"] = spec["members"].pop(UPPER)
    elif issue == "joint":
        leg["i_node"] = "other"
    elif issue == "element":
        leg["element_id"] = LOWER
    elif issue == "missing_leg":
        del spec["members"][UPPER]
    elif issue == "axes":
        spec["section_axes"] = "x_left_y_top"
    elif issue == "length":
        leg["trial_unsupported_length_mm"] = 3201
    elif issue == "duplicate_bar":
        spec["bar_centres_xy_mm"]["C8"] = spec["bar_centres_xy_mm"]["C7"]
    elif issue == "moved_bar":
        spec["bar_centres_xy_mm"]["C1"][0] += 10
    elif issue == "wrong_cage":
        spec["reinforcement"]["bar_center_offset_mm"] = 55
    elif issue == "condition":
        leg["x"]["effective_mm"] = 2500
    elif issue == "analysis":
        actions["basis"]["analysis_id"] = "unreviewed"
    elif issue == "mixed_ends":
        actions["rows"]["U+"][UPPER][6:] = actions["rows"]["U-"][UPPER][6:]
    elif issue == "stale_capture":
        actions["rows"]["U+"][UPPER] = actions["rows"]["U-"][UPPER]
    blocked(run(spec, actions, refresh=issue != "stale_capture"))


def test_changed_trial_cannot_approve_its_own_revision():
    blocked(
        review_column_stack_trial_v1(
            CAPTURE,
            current_basis=D07["CURRENT"],
            expected_sha256=D07["CAPTURE_SHA256"],
            trial=DEMO["trial"]("C2"),
            expected_trial_sha256=DEMO["TRIAL_HASHES"]["C1"],
        )
    )


@pytest.mark.parametrize(
    "change",
    [
        "cut",
        "face",
        "bar",
        "capacity",
        "strain",
        "eff_length",
        "pitch",
        "credit",
        "governing",
        "status",
    ],
)
def test_independent_checker_refuses_altered_results(change):
    result = DEMO["review"]()
    trial = result["C1"]
    leg = trial["members"][UPPER]
    r = row(trial, UPPER, "U+", "j")
    if change == "cut":
        r["cut"]["vx_kn"] *= -1
    elif change == "face":
        r["section"]["compression_faces"]["y"] = "right"
    elif change == "bar":
        trial["cage"]["slot_to_bar"]["C1"] = "C1"
    elif change == "capacity":
        r["section"]["axes"]["y"]["capacity_knm"] += 0.2
    elif change == "strain":
        row(trial, LOWER, "S+", "j")["service"]["state"]["bars"][0]["strain"] += 1e-6
    elif change == "eff_length":
        leg["axes"]["x"]["effective_mm"] = 3200
    elif change == "pitch":
        r["shear"]["planes"][0]["pitch_mm"] *= 2
    elif change == "credit":
        r["shear"]["status"] = "PASS"
    elif change == "governing":
        leg["governing"]["section"].pop()
    elif change == "status":
        leg["member_status"] = "PASS"
    with pytest.raises(ValueError, match="mismatch"):
        VERIFY(result)
