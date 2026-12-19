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
