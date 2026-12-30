"""Independent G+1 section targets and outcome-changing concurrency controls."""

import json
import runpy
from copy import deepcopy
from hashlib import sha256
from math import pi
from pathlib import Path

import pytest

from structural_lib.codes.is456.beam.concurrent import (
    ThroughCage,
    screen_concurrent_section,
)
from structural_lib.services.concurrent_beams import review_concurrent_beams_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/concurrent_beams.py"))
CHECK = runpy.run_path(str(ROOT / "docs/verification/check_g1_d13b_reference.py"))


def _r2_cases():
    reference = runpy.run_path(
        str(ROOT / "docs/verification/check_g1_d13_reference.py")
    )
    return reference["expected"]()["models"]["R2"]["cases"]


def _screen(cage, actions):
    p, v2, v3, t, m2, m3 = actions
    return screen_concurrent_section(
        cage,
        design_use="service",
        p_kn=p,
        v2_kn=v2,
        v3_kn=v3,
        t_knm=t,
        m2_knm=m2,
        m3_knm=m3,
        service_steel_mpa=300,
        service_concrete_mpa=11.25,
    )


def _service_layout(member, study):
    xs = tuple(46 + 208 * i / 3 for i in range(4))
    top, sides = 48, (150, 225, 325, 400)
    if study == "three_templates":
        sides = (175, 375)  # X1
        if "-Y-" in member:
            xs, top, sides = (46, 122, 178, 254), 94, (200, 350)  # Y4
        elif member.startswith(("L1-X-1", "L1-X-2")):
            xs = (46, 84, 122, 178, 216, 254)  # X2
    cage = ThroughCage(300, 550, xs, top, 12, 10, 150, sides, 8)
    # Independent coordinates and bar areas for the D13B strip integrator.
    bars = [
        (0.5 - y / 550, 0.5 - x / 300, 36 * pi) for y in (top, 550 - top) for x in xs
    ] + [(0.5 - y / 550, 0.5 - x / 300, 16 * pi) for y in sides for x in (44, 256)]
    return cage, bars


@pytest.mark.parametrize("study", ["balanced", "three_templates"])
def test_r2_service_studies_close_each_signed_section(study):
    cases = _r2_cases()
    checked = 0
    for case in ("S0", "S+", "S-"):
        for member, cuts in cases[case]["beams"].items():
            cage, bars = _service_layout(member, study)
            for station in ("i_face", "zero_shear", "j_face"):
                key = (study, case, member, station)
                _, *actions = cuts[station]
                p, _, _, _, m2, m3 = actions
                result = _screen(cage, actions)
                expected = CHECK["service_response"](bars, p, -m3, m2)
                assert (
                    result["stress_screen"] == expected["stress_screen"] == "PASS"
                ), key
                assert result["crack_width"] == result["deflection"] == "HOLD"
                assert result["service_interaction"] == "HOLD"
                steel = result["steel_mpa"]
                assert steel == pytest.approx(expected["steel_mpa"], abs=1e-6), key
                assert result["concrete_mpa"] == pytest.approx(
                    expected["concrete_mpa"], abs=1e-6
                ), key
                # Recover the *returned* strain plane from the four corner bars.
                # Integrate independently of both the solver and its residual.
                n = len(cage.x_mm)
                a = (steel[0] + steel[2 * n - 1]) / 400000
                v = (steel[0] - steel[n]) / (400000 * bars[0][0])
                u = (steel[0] - steel[n - 1]) / (400000 * bars[0][1])
                actions = CHECK["integrate"](bars, a, v, u, True)
                assert actions == pytest.approx((p, -m3, m2), rel=0, abs=1e-7), key
                checked += 1
    assert checked == 216


def test_recovered_y4_tension_ray_can_still_fail_the_steel_screen():
    member = "L1-Y-B-12"
    cases = _r2_cases()
    _, *row = cases["S0"]["beams"][member]["zero_shear"]
    cage, bars = _service_layout(member, "three_templates")
    # Scale the same six actions together. Only the steel limit is exceeded.
    actions = [24 * value for value in row]
    p, _, _, _, m2, m3 = actions
    expected = CHECK["service_response"](bars, p, -m3, m2)
    result = _screen(cage, actions)
    assert result["steel_mpa"] == pytest.approx(expected["steel_mpa"], abs=1e-6)
    assert max(map(abs, result["steel_mpa"])) > 300
    assert result["concrete_mpa"] < 11.25
    assert result["stress_screen"] == expected["stress_screen"] == "FAIL"
    assert result["service_interaction"] == "HOLD"


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def test_independent_strips_and_far_end_frame(report):
    stats = CHECK["verify"](report)
    assert stats["numeric_comparisons"] == 4285
    assert stats["max_absolute"] < 1e-6
    assert len(report["d08_row_ids"]) == 36
    for name, run in report["results"]["runs"].items():
        assert not run["eligible"] and run["beam_status"] == "HOLD"
        assert report["provenance"][name]["trial_sha256"] == DEMO["TRIAL_PINS"][name]
        for row in run["rows"].values():
            p, v2, v3, t, m2, m3 = row["actions"]
            assert p < 0
            if name.startswith("R2"):
                assert v3 and t and m2
            else:
                assert (v3, t, m2) == (0, 0, 0)
            if row["side"] == "continuous":
                assert abs(v2) < 1e-8 and m3 < 0
            else:
                assert m3 > 0
            r = row["response"]
            # Recover the signed resultant on the rectangular trial cell.
            q = r["flow_n_mm"]
            width = 200 if name.endswith("B1") else 204
            assert (q["left"] + q["right"]) * 450 == pytest.approx(v2 * 1000)
            assert (q["top"] + q["bottom"]) * width == pytest.approx(v3 * 1000)
            assert (
                q["right"] - q["left"] + q["top"] - q["bottom"]
            ) * 225 * width == pytest.approx(t * 1e6)
            if row["design_use"] == "service":
                assert (
                    r["deflection"]
                    == r["crack_width"]
                    == r["service_interaction"]
                    == "HOLD"
                )
            else:
                assert r["combined_code"] == "HOLD"
                assert r["actual"]["p_kn"] == pytest.approx(p, abs=1e-6)
                assert r["actual"]["mx_knm"] * m3 < 0
                if t:
                    assert r["actual"]["my_knm"] * m2 > 0
                    assert r["torsion_sides"] == "FAIL"
                    assert r["equivalent"]["utilization"] > r["actual"]["utilization"]


def test_uniaxial_limits_and_reversal(report):
    for limits in report["results"]["wp01"].values():
        assert limits["top"] == pytest.approx(limits["bottom"])
        assert limits["integrated_top"] == pytest.approx(-limits["integrated_bottom"])
        # Rounded rectangular block and fully integrated Fig 21 differ measurably.
        assert 0.07 < limits["integrated_bottom"] - limits["bottom"] < 0.09
    probes = report["results"]["probes"]
    x, c, reverse, mirror = (
        probes[k]["actual"]
        for k in ("tension", "compression", "reverse", "minor_mirror")
    )
    assert x["mx_knm"] < c["mx_knm"]
    assert x["mx_knm"] == pytest.approx(-reverse["mx_knm"])
    assert x["mx_knm"] == pytest.approx(mirror["mx_knm"])
    assert x["my_knm"] == pytest.approx(-mirror["my_knm"])
    q = probes["tension"]["flow_n_mm"]
    assert q["left"] == pytest.approx(probes["minor_mirror"]["flow_n_mm"]["right"])


def test_overload_and_unsupported_are_distinct(report):
    p = report["results"]["probes"]
    assert p["flexure_fail"]["actual"]["result"] == "FAIL"
    assert p["v2_fail"]["web"] == p["v3_fail"]["web"] == "FAIL"
    assert p["links_shared"]["links"] == "FAIL"
    assert p["links_shared"]["web"] == "PASS"
    torque = p["torque_fail"]
    assert torque["links"] == torque["wall_trial"] == "FAIL"
    assert torque["opposite"]["mx_knm"] > 0 > torque["equivalent"]["mx_knm"]
    assert p["service_fail"]["stress_screen"] == "FAIL"
    unknown = report["unsupported_probe"]
    assert unknown["actual"] == {"result": "HOLD", "reason": "NO_SIGNED_RAY"}
    assert unknown["equivalent"]["mx_knm"] * unknown["opposite"]["mx_knm"] < 0
    assert unknown["combined_code"] == "HOLD"


def test_through_length_is_not_end_anchorage(report):
    for name, run in report["results"]["runs"].items():
        assert run["anchorage"] == "HOLD"
        assert run["joint_trial"] == ("FAIL" if name.endswith("B1") else "CLEAR")
        for member, inner, outer in (
            ("AB", "j_face", "i_face"),
            ("BC", "i_face", "j_face"),
        ):
            base = "U0/L1-X-2-" + member + "/"
            into = run["rows"][base + inner]
            out = run["rows"][base + outer]
            assert (
                out["available_mm"]
                == 410
                < run["development_mm"]
                < into["available_mm"]
            )
            assert out["straight"] == "FAIL" and into["straight"] == "PASS"


def revised(changes):
    args = DEMO["inputs"]("R2", "B1")
    trial = DEMO["FRAME"]["encode"]({**json.loads(args["trial"]), **changes})
    return {**args, "trial": trial, "trial_sha256": sha256(trial).hexdigest()}


@pytest.mark.parametrize(
    "change",
    [
        {"members": list(reversed(DEMO["MEMBERS"]))},
        {"members": ["L1-X-2-AB", "L1-Y-B-23"]},
        {"x_mm": [50, 150, 251]},
        {"link_mm": None},
        {"profile": "open"},
    ],
)
def test_reissued_incompatible_trial_cannot_supply_a_partial_result(change):
    result = review_concurrent_beams_v1(**revised(change))
    assert result["trace"] == "HOLD" and result["rows"] == {} and not result["eligible"]


def test_stale_analysis_and_relabelled_reinforcement():
    old = DEMO["inputs"]("R1", "B1")
    current = DEMO["inputs"]("R2", "B1")
    for changed in (
        {"trial": old["trial"], "trial_sha256": old["trial_sha256"]},
        {"capture": old["capture"]},
        {"scope": old["scope"]},
        {"trial": DEMO["trial"]("R2", "B2")},
    ):
        result = review_concurrent_beams_v1(**{**current, **changed})
        assert result["trace"] == "HOLD" and not result["rows"]


def test_y_rotation_keeps_local_signs_with_an_explicit_new_trial():
    members = ["L1-Y-B-12", "L1-Y-B-23"]
    item = review_concurrent_beams_v1(
        **revised({"members": members, "beam_revision": "Y-test"})
    )
    assert item["local_axes"] == ["+Y", "+Z", "+X"]
    for case, data in _r2_cases().items():
        for member in members:
            for label, cut in data["beams"][member].items():
                row = item["rows"][f"{case}/{member}/{label}"]
                assert [row["station_mm"], *row["actions"]] == pytest.approx(
                    cut, rel=0, abs=1e-8
                )
    assert item["beam_status"] == "HOLD"


def test_reference_detects_small_torque_loss_and_case_mixing(report):
    for index in (0, 3):
        edited = deepcopy(report)
        rows = edited["results"]["runs"]["R2-B2"]["rows"]
        cut = rows["U0/L1-X-2-AB/j_face"]["actions"]
        cut[index] = 0 if index else rows["U-/L1-X-2-AB/j_face"]["actions"][0]
        with pytest.raises(ValueError, match="actions"):
            CHECK["verify"](edited)


def test_two_span_review_includes_stair_patch_boundaries():
    member = "L1-X-1-AB"
    item = review_concurrent_beams_v1(
        **revised({"members": [member, "L1-X-1-BC"], "beam_revision": "stair"})
    )
    assert item["trace"] == "RECONCILED" and len(item["rows"]) == 48
    archive = ROOT / "docs/verification/g1-d13/actions.json"
    # Equilibrate the piece to the right of the cut using the archived j end.
    row = json.loads(archive.read_bytes())["rows"]["U0"][member]
    for label, x in enumerate((1.9, 3.1), 1):
        cut = item["rows"][f"U0/{member}/load_break_{label}"]
        assert cut["station_mm"] == pytest.approx(1000 * x)
        length, loaded = 5 - x, 3.1 - x
        uniform, stair = 1.5 * 19, 1.5 * 53.808522738205156
        shear = -row[8] + uniform * length + stair * loaded
        moment = (
            row[10] - row[8] * length + (uniform * length**2 + stair * loaded**2) / 2
        )
        assert cut["actions"][1] == pytest.approx(shear, abs=1e-7)
        assert cut["actions"][5] == pytest.approx(moment, abs=1e-7)
    assert not item["eligible"]
