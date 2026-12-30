"""Physical D13C trials on separately pinned frame revisions."""

from __future__ import annotations

import json
import math
import runpy
from copy import deepcopy
from pathlib import Path

import pytest

from structural_lib.codes.is456.beam.connected_detail import (
    ExteriorReturn,
    check_return,
    link_detail,
)
from structural_lib.services.connected_beams import review_connected_beams_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/connected_beams.py"))
REFERENCE = runpy.run_path(str(ROOT / "docs/verification/check_g1_d13c_reference.py"))


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def test_independent_sections_stacks_supports_and_actual_bars(report):
    checked = REFERENCE["verify"](report)
    assert checked["numeric_comparisons"] == 2526
    assert checked["max_absolute"] < 1e-6
    for name, row in report["evidence"].items():
        assert row["connection_sha256"] == DEMO["PINS"][name]
        assert row["details"]["joint"]["pairs"]["X"]["bar_count"] == 12
        assert row["details"]["ties"]["max_step_mm"] == 100
        frame = report["results"]["frames"][name]
        assert len(frame["rows"]) == 36 and len(frame["columns"]) == 24
        for key, column in frame["columns"].items():
            case, member, end = key.split("/")
            if member == "C-B2-B0-L1" and end == "i":
                assert column["cut"] == frame["base"][case]
            assert column["torsion"] == ("HOLD" if column["cut"][5] else "ZERO")
        for v in frame["rows"].values():
            r = v["response"]
            if "steel_mpa" in r:
                assert len(r["steel_mpa"]) == 12
            else:
                assert r["combined_code"] == "HOLD"
                assert r["torsion_sides"] == (
                    "PASS" if name == "R2" else "NOT_TRIGGERED"
                )
    assert report["results"]["frames"]["R2"]["foundation_route"] == "HOLD_BASE_TORSION"


def test_each_bend_is_counted_once_and_confined_in_its_column(report):
    data = report["results"]["detail"]
    for key, s in data["ends"].items():
        assert s["original_straight"] == "FAIL" and s["result"] == "PASS"
        assert s["net_straight_mm"] == s["tail_mm"] + s["tangent_mm"] - 10 == 782
        assert s["tip_x_mm"] == (-135 if key == "A2" else 10135)
        assert s["top_tip_depth_mm"] == -918 and s["bottom_tip_depth_mm"] == 1468
        assert s["restraint_limit_kn"] > s["restraint_kn"] > 490
    assert data["main_cut_mm"] + 10 < 12000
    assert data["longitudinal_volume_mm3"] == pytest.approx(
        (8 * data["main_cut_mm"] * 16**2 + 4 * data["side_cut_mm"] * 8**2) * math.pi / 4
    )


def test_development_and_restraint_are_independent(report):
    detail = report["inputs"]["R1"]
    cage = DEMO["_Trial"].model_validate(detail["section"]).cage()

    def evaluate(**changes):
        return check_return(
            cage,
            ExteriorReturn(**{**detail["returns"][0], **changes}),
            centre_x_mm=0,
            outward=-1,
        )

    short = evaluate(tail_mm=694)
    assert short["net_straight_mm"] + short["bend_value_mm"] > 777
    assert short["development"] == "FAIL"
    assert evaluate(tail_mm=695)["result"] == "PASS"
    assert evaluate(inside_radius_mm=190)["bearing"] == "FAIL"
    assert evaluate(simultaneous_row_kn=None)["result"] == "HOLD"
    assert evaluate(tail_mm=550, simultaneous_row_kn=None)["result"] == "FAIL"
    assert evaluate(zone_mm=925)["geometry"] == "FAIL"
    assert evaluate(reach_mm=403)["geometry"] == "FAIL"
    for change in ({"angle_deg": 90}, {"tail_mm": 59}):
        assert (
            link_detail(cage, clear_mm=4550, **{**detail["links"], **change})[
                "link_detail"
            ]
            == "FAIL"
        )


def test_actual_slab_bars_and_holds_survive_combination(report):
    results = report["results"]
    assert len(results["alternatives"]) == 12
    opened = {k for k, v in results["alternatives"].items() if v["status"] == "HOLD"}
    assert not opened
    assert all(v["status"] == "FAIL" for v in results["alternatives"].values())
    assert {k for k, v in results["alternatives"].items() if v["revised_trial"]} == {
        "P1/J2/C2",
        "P3/J2/C2",
    }
    for revision in ("R1", "R2"):
        ties = report["evidence"][revision]["details"]["ties"]
        assert ties["status"] == "FAIL" and ties["straight_leg_status"] == "CLEAR"
        assert ties["gaps_mm"] == [2, 2, 2]
        clashes = ties["unavoidable_hook_clashes"]["Y"]
        assert [v["hook_depth_mm"] for v in clashes] == [88, 454]
        for case, gap in zip(clashes, (-10, -6), strict=True):
            assert [v["gap_mm"] for v in case["hands"]] == pytest.approx([gap, gap])

    assert all(not row["eligible"] for row in results["alternatives"].values())
    assert results["alternatives"]["P2/J1/C1"]["legacy_failures"] == ["P2", "J1", "C1"]
    assert results["selected"] is None
    p = results["panels"]
    assert p["P1"]["area_mm2_m"] < math.pi * 25 * 1000 / 150
    assert p["P3"]["crack_mm"] < p["P1"]["crack_mm"]
    assert p["P2"]["service"] == "HOLD" and p["P2"]["flexure"] == "FAIL"
    assert results["geometry"]["edge"]["P3"]["clear_mm"] == 2.5
    assert len(results["controls"]) == 14


def test_changed_schedule_and_missing_results_cannot_pass(report):
    args = DEMO["inputs"]("R2")
    altered = deepcopy(report["inputs"]["R2"])
    altered["returns"][1]["tail_mm"] = 400
    args["connection"] = DEMO["encode_packet"](altered)
    stopped = review_connected_beams_v1(**args)
    assert stopped["trace"] == "HOLD" and not stopped["frames"]
    args["connection_sha256"] = DEMO["digest"](args["connection"])
    updated = review_connected_beams_v1(**args)
    assert updated["failed"] == ["L1-C2", "column_ties"]
    assert updated["details"]["supports"]["L1-A2"]["result"] == "PASS"
    stale = deepcopy(report)
    stale["results"]["frames"]["R1"]["rows"] = report["results"]["frames"]["R2"]["rows"]
    with pytest.raises(ValueError):
        REFERENCE["verify"](stale)


def test_no_equilibrium_preserves_the_independent_anchorage_failure(monkeypatch):
    args = DEMO["inputs"]("R2")
    altered = json.loads(args["connection"])
    altered["returns"][1]["tail_mm"] = 400
    args["connection"] = DEMO["encode_packet"](altered)
    args["connection_sha256"] = DEMO["digest"](args["connection"])
    # Exercise both readers of an unresolved section on an otherwise valid
    # frame. The mechanics of a singular section are tested separately.
    for module in (
        "structural_lib.services.column_service_section",
        "structural_lib.codes.is456.beam.concurrent",
    ):
        monkeypatch.setattr(f"{module}.equilibrate_service_section", lambda **kw: None)
    result = review_connected_beams_v1(**args)
    assert result["member_status"] == "HOLD" and not result["eligible"]
    assert result["failed"] == ["L1-C2", "column_ties"]
    column = result["frames"]["columns"]["S0/C-B2-B0-L1/i"]
    assert column["concrete_mpa"] is None and column["service_status"] == "HOLD"
    assert column["service_issues"] == ["COLUMN.SERVICE_EQUILIBRIUM_HELD"]
    beam = result["frames"]["rows"]["S0/L1-X-2-AB/i_face"]["response"]
    assert beam["reason"] == "NO_SERVICE_EQUILIBRIUM"
    assert beam["stress_screen"] == beam["service_interaction"] == "HOLD"
    assert beam["deflection"] == beam["crack_width"] == "HOLD"


def test_matching_wrong_rows_do_not_establish_continuity(report):
    args = DEMO["inputs"]("R1")
    altered = deepcopy(report["inputs"]["R1"])
    plans = altered["joint"]["trials"]["J3-C2"]["schedules"]
    for member in altered["section"]["members"]:
        plans[member]["bars_mm"]["L1"]["centre_mm"][1] += 15

    def digest(data):
        return DEMO["digest"](DEMO["encode_packet"](data))

    altered["section"]["schedule_sha256"] = digest(altered["joint"])
    args.update(
        connection=DEMO["encode_packet"](altered), connection_sha256=digest(altered)
    )
    result = review_connected_beams_v1(**args)
    assert result["details"]["joint"]["straight_trial"] == "CLEAR"
    assert result["failed"] == ["through", "column_ties"]
    assert not result["details"]["lengths"]


def _at_origin(row, point):
    """Transport a global wrench from point (m) to the building origin."""
    x, y, z = point
    u, v, w, mx, my, mz = row
    return [u, v, w, mx + y * w - z * v, my + z * u - x * w, mz + x * v - y * u]


@pytest.mark.parametrize("rev,archive", [("R1", "03"), ("R2", "13")])
def test_six_ends_from_original_solver_rows_and_short_free_bodies(report, rev, archive):
    data = json.loads(
        (ROOT / f"docs/verification/g1-d{archive}/actions.json").read_bytes()
    )
    run = report["evidence"][rev]
    assert data["analysis_id"] == run["basis"]["analysis_id"]
    assert data["tuple"] == run["joint_components"]
    assert run["capture_sha256"] == DEMO["inputs"](rev)["expected_sha256"]
    schedule = run["details"]["joint"]
    assert schedule["node_id"] == "L1-B2"
    gravity = {"S0": 1, "S+": 1, "S-": 1, "U0": 1.5, "U+": 1.2, "U-": 1.2}
    assert schedule["actions"].keys() == data["rows"].keys() == gravity.keys()
    ends = {
        "L1-X-2-AB": "j",
        "L1-X-2-BC": "i",
        "L1-Y-B-12": "j",
        "L1-Y-B-23": "i",
        "C-B2-B0-L1": "j",
        "C-B2-L1-RF": "i",
    }
    for case, g in gravity.items():
        joint = schedule["actions"][case]
        assert joint["origin_mm"] == [5000, 4000, 3200]
        assert joint["nodal_on_joint"] == [0, 0, -18 * g, 0, 0, 0]
        assert joint["residual"] == pytest.approx([0] * 6, abs=1e-7)
        assert joint["ends"].keys() == ends.keys()
        forces = [joint["nodal_on_joint"]]
        for member, end in ends.items():
            leg = joint["ends"][member]
            sign = 1 if end == "i" else -1
            i = 0 if end == "i" else 6
            raw = data["rows"][case][member][i : i + 6]
            assert (leg["element_id"], leg["end"]) == (member, end)
            assert leg["station_side"] == ("after" if sign > 0 else "before")
            assert leg["joint_on_element"] == raw
            assert leg["element_on_joint"] == [-v for v in raw]
            assert leg["recovered_joint_on_element"] == pytest.approx(
                raw, abs=1e-7, rel=0
            )
            forces.append(leg["element_on_joint"])
            if member.startswith("C-"):
                assert leg["axis"] == "Z" and leg["offset_from_node_mm"] == 0
                assert leg["cut"] == [sign * q for q in raw]
                assert (
                    leg["cut"]
                    == report["results"]["frames"][rev]["columns"][
                        f"{case}/{member}/{end}"
                    ]["cut"]
                )
                continue
            # Independently start at the incident node, not the i end of every span.
            along_x = "-X-" in member
            arm = sign * (0.225 if along_x else 0.250)
            assert leg["offset_from_node_mm"] == pytest.approx(arm * 1000)
            offset = (-arm, 0, 0) if along_x else (0, -arm, 0)
            weight = (35 if along_x else 3) * g * abs(arm)
            assert leg["stub_downward_kn"] == pytest.approx(weight)
            assert leg["stub_first_moment_knm"] == pytest.approx(weight * arm / 2)
            stub = _at_origin([0, 0, -weight, 0, 0, 0], [q / 2 for q in offset])
            fx, fy, fz, mx, my, mz = [
                sign * (u + v)
                for u, v in zip(_at_origin(raw, offset), stub, strict=True)
            ]
            expected = (
                [fx, fz, -fy, mx, mz, -my] if along_x else [fy, fz, fx, my, mz, mx]
            )
            assert leg["cut"] == pytest.approx(expected, abs=1e-7, rel=0)
            if along_x:
                station = report["results"]["frames"][rev]["rows"][
                    f"{case}/{member}/{end}_face"
                ]
                assert station["cut"] == [leg["station_mm"], *leg["cut"]]
        for point in ((0, 0, 0), (5, 4, 3.2)):
            components = zip(*(_at_origin(row, point) for row in forces), strict=True)
            assert [math.fsum(col) for col in components] == pytest.approx(
                [0] * 6, abs=1e-7
            )


def test_bar_marks_section_indices_return_lengths_and_hook_witnesses(report):
    for run in report["evidence"].values():
        detail = run["details"]
        paths = {(p["axis"], p["bar_id"]): p for p in detail["joint"]["paths"]}
        assert len(paths) == 28
        assert {
            p["section_bar_index"] for (axis, _), p in paths.items() if axis == "X"
        } == set(range(12))
        for mark, section, index, cut, net in (
            ("X1-2", "top-2", 1, 9550 + 2 * (92 + 134 * math.pi + 700), 782),
            ("L1", "left-1", 8, 10370, 400),
        ):
            bar = paths["X", mark]
            assert bar["members"] == ["L1-X-2-AB", "L1-X-2-BC"]
            assert (bar["section_bar_id"], bar["section_bar_index"]) == (section, index)
            assert bar["cut_length_mm"] == pytest.approx(cut)
            assert set(bar["terminations"]) == {"L1-A2", "L1-C2"}
            for node, leg in bar["terminations"].items():
                assert leg["available_mm"] == net
                assert net >= bar["diameter_mm"] * 435 / (4 * 1.4 * 1.6)
                assert detail["supports"][node]["restraint_kn"] == pytest.approx(
                    math.sqrt(2) * 435 * math.pi * 16**2 / 1000
                )
        ties = detail["ties"]
        assert {p["tie_id"]: p["scheduled_bars"] for p in ties["restraints"]} == {
            "XT": ["C4", "C5"],
            "YT": ["C7", "C2"],
        }
        for mark in ("C2", "C7"):
            assert paths["Z", mark]["members"] == ["C-B2-B0-L1", "C-B2-L1-RF"]
        # The Y tie bends round the two middle bars. Its diagonal tail crosses
        # the inner Y bars at |x|=34 within the finite joint, in either hand.
        reach = 34 * math.sqrt(2) - 16
        y = 190 + (16 - reach) / math.sqrt(2)
        assert 0 < reach < 48 and 0 < y < 250
        for h, row, z in ((64, 1, 90), (430, 2, 460)):
            witness = next(
                w for w in ties["unavoidable_hook_clashes"]["Y"] if w["level_mm"] == h
            )
            for sign, hit in zip((-1, 1), witness["hands"], strict=True):
                mark = f"Y{row}-{3 if sign<0 else 2}"
                assert hit["hand"] == sign and hit["parts"] == ["YT", f"Y-{mark}"]
                assert paths["Y", mark]["start_mm"] == [-sign * 34, -250, -z]
                gap = abs(h + 24 - z) - (8 + 16) / 2
                assert hit["nominal_lower_mm"] <= gap <= hit["nominal_upper_mm"] < 0
        assert run["failed"] == ["column_ties"] and not run["eligible"]


def _reissue(detail, scope=None):
    args = DEMO["inputs"]("R2")
    encode = DEMO["encode_packet"]
    digest = DEMO["digest"]
    if scope:
        args["scope"] = encode(scope)
        detail["section"]["scope_sha256"] = args["scope_sha256"] = digest(args["scope"])
    joint = detail["joint"]
    joint["trials"]["J3-C2"]["column_trial_sha256"] = digest(encode(detail["column"]))
    detail["section"]["schedule_sha256"] = digest(encode(joint))
    args.update(connection=encode(detail), connection_sha256=digest(encode(detail)))
    return review_connected_beams_v1(**args)


@pytest.mark.parametrize("defect", ["weight", "y_face", "end", "case", "stack"])
def test_even_repinned_connection_requires_the_same_joint(defect):
    args = DEMO["inputs"]("R2")
    scope = json.loads(args["scope"])
    detail = json.loads(args["connection"])
    joint = detail["joint"]
    if defect == "weight":
        joint["unfactored_downward_kn"] *= 2
    elif defect == "y_face":
        scope["faces_mm"]["L1-Y-B-12"][1] += 100
    elif defect == "end":
        joint["incident_ends"]["L1-Y-B-12"] = "i"
    elif defect == "case":
        joint["cases"]["U+"]["step"] += 1
    else:
        detail["column"]["members"]["C-B2-B0-L1"]["j_node"] = "L1-A2"
    result = _reissue(detail, scope)
    assert result["trace"] == "HOLD" and not result["frames"] and not result["eligible"]


@pytest.mark.parametrize(
    "defect", ["missing", "terminated", "mismatch", "no_bars", "turn", "no_levels"]
)
def test_independent_return_failure_survives_incomplete_or_failed_interface(defect):
    detail = json.loads(DEMO["inputs"]("R2")["connection"])
    schedules = detail["joint"]["trials"]["J3-C2"]["schedules"]
    y = "L1-Y-B-12"
    detail["returns"][1]["tail_mm"] = 400
    if defect == "missing":
        del schedules[y]
    elif defect == "terminated":
        schedules[y]["continuation"] = "terminated"
    elif defect == "mismatch":
        schedules[y]["bars_mm"]["Y1-1"]["centre_mm"][0] += 10
    elif defect == "no_bars":
        del detail["links"]
        for row in schedules.values():
            row["bars_mm"] = {}
    elif defect == "turn":
        detail["returns"][1]["reach_mm"] = 200
    else:
        detail["tie_levels_mm"] = None
    result = _reissue(detail)
    assert (
        result["trace"] == "REVIEWED"
        and result["member_status"] == "HOLD"
        and not result["eligible"]
    )
    assert "L1-C2" in result["failed"] and result["trial_status"] == "FAIL"
    checks = result["details"]
    assert checks["supports"]["L1-C2"]["development"] == "FAIL"
    assert checks["supports"]["L1-A2"]["result"] == "PASS"
    assert checks["joint"]["actions"]["U0"]["nodal_on_joint"][2] == -27
    if defect == "turn":
        assert checks["supports"]["L1-C2"]["geometry"] == "FAIL"
        assert not checks["lengths"] and "column_ties" in result["failed"]
    elif defect == "no_levels":
        assert checks["ties"]["status"] == "HOLD"
    else:
        assert checks["ties"]["straight_leg_status"] == "HOLD"
        assert not checks["lengths"]
        assert checks["fit"] == (
            "FAIL" if defect in {"terminated", "mismatch"} else "HOLD"
        )


def test_tie_identity_and_different_crossing_diameters_follow_placed_steel(report):
    detail = deepcopy(report["inputs"]["R2"])
    for path in detail["column"]["reinforcement"]["cross_ties"]:
        path["tie_id"] = "link-" + path["tie_id"]
    detail["column"]["reinforcement"]["cross_ties"].reverse()
    schedules = detail["joint"]["trials"]["J3-C2"]["schedules"]
    for member in ("L1-Y-B-12", "L1-Y-B-23"):
        schedules[member]["bars_mm"]["Y1-1"]["diameter_mm"] = 14
    for member in detail["section"]["members"]:
        bars = schedules[member]["bars_mm"]
        bars["my_top"] = bars.pop("X1-2")
    run = _reissue(detail)
    assert run["failed"] == ["column_ties"]
    for key, value in run["frames"].items():
        assert value == report["results"]["frames"]["R2"][key]
    details = run["details"]
    assert (
        next(p for p in details["joint"]["paths"] if p["bar_id"] == "my_top")[
            "section_bar_id"
        ]
        == "top-2"
    )
    assert details["ties"]["gaps_mm"] == [2, 2, 2]
    assert all(
        hit["parts"][0] == "link-YT"
        for w in details["ties"]["unavoidable_hook_clashes"]["Y"]
        for hit in w["hands"]
    )


@pytest.mark.parametrize("missing", ["first", "restraint", "both"])
def test_missing_exterior_evidence_never_clears_an_independent_hook_conflict(missing):
    detail = json.loads(DEMO["inputs"]("R2")["connection"])
    detail["returns"][1]["tail_mm"] = 400
    del detail["links"]["tail_mm"]
    if missing == "first":
        detail["returns"][0] = None
    elif missing == "both":
        del detail["returns"]
    else:
        del detail["returns"][0]["simultaneous_row_kn"]
    result = _reissue(detail)
    assert result["trace"] == "REVIEWED" and result["trial_status"] == "FAIL"
    checks = result["details"]
    assert checks["supports"]["L1-A2"]["result"] == "HOLD"
    assert checks["links"]["link_detail"] == "HOLD"
    assert "column_ties" in result["failed"]
    assert ("L1-C2" in result["failed"]) == (missing != "both")
    if missing != "restraint":
        assert not checks["lengths"] and checks["ties"]["straight_leg_status"] == "HOLD"
    assert not result["eligible"]
