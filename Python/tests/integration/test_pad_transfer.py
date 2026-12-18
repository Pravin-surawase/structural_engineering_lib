# SPDX-License-Identifier: MIT
"""Preserve reaction identity and signs all the way to a fixed pad."""

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.codes.is456.footing.contact import transfer_to_pad
from structural_lib.core.analysis_contracts import JointReactionRowV1
from structural_lib.services.pad_transfer import review_pad_transfer_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/pad_transfer.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d11_reference.py"))[
    "verify"
]
COL = DEMO["D07"]["capture"]()
REQUEST = DEMO["request"]()
FIELDS = ("f1_kn", "f2_kn", "f3_kn", "m1_knm", "m2_knm", "m3_knm")


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def digest(raw):
    return sha256(raw).hexdigest()


def reseal(row):
    row["row_sha256"] = digest(
        encode({k: v for k, v in row.items() if k != "row_sha256"})
    )


def run(spec, *, columns=COL, current=None, pin=False):
    raw = encode(spec)
    return review_pad_transfer_v1(
        columns,
        current_basis=current or DEMO["CURRENT"],
        expected_column_sha256=digest(columns),
        request=raw,
        expected_request_sha256=digest(REQUEST if pin else raw),
    )


def blocked(result):
    assert result["status"] == "BLOCKED" and result["issues"]
    assert result["pair"] is None and not result["cases"]
    assert result["foundation_status"] == "HOLD"


def manufactured(values):
    """Issue a separate balanced 3.2 m lower element and matching test reaction."""
    c = json.loads(COL)
    spec = json.loads(REQUEST)
    fx, fy, fz, mx, my, mz = values
    c["rows"]["U0"]["C-B2-B0-L1"] = [
        *values,
        -fx,
        -fy,
        -fz,
        -mx - 3.2 * fy,
        -my + 3.2 * fx,
        -mz,
    ]
    row = spec["reactions"]["U0"]
    row.update(zip(FIELDS, map(float, values), strict=True))
    reseal(row)
    raw = encode(c)
    spec["column_sha256"] = digest(raw)
    return run(spec, columns=raw)


def test_original_six_cases_recover_pressure_equilibrium_and_only_gravity_routes_as_concentric():
    result = DEMO["review"]()
    assert result == json.loads(encode(result))
    evidence = VERIFY(result)
    assert evidence["pressure_corners"]["count"] == 24
    assert evidence["pressure_equilibrium"]["count"] == 18
    assert evidence["comparisons"]["frozen"]["reaction"] == {
        "count": 36,
        "max_abs_error": 0.0,
    }
    cases = result["cases"]
    for name, row in cases.items():
        reaction = JointReactionRowV1.model_validate(row["reaction"])
        assert reaction.joint_id == "B0-B2" and reaction.element_name == "F-B2"
        assert (row["method"] == "CONCENTRIC_FIXED_PAD") == name.endswith("0")
        assert row["structural_status"] == "HOLD"
    a, b = (cases[k]["transfer"] for k in ("S+", "S-"))
    assert a["on_pad_at_joint"] == pytest.approx(
        [4.806809, 3.605025, -382.085042, -6.912542, 9.220986, 0], abs=1e-6
    )
    assert a["on_pad_at_underside"][3:] == pytest.approx(
        [-8.715055, 11.624390, 0], abs=1e-6
    )
    assert a["trial_corners_kpa"] == pytest.approx(b["trial_corners_kpa"][::-1])
    assert {r["case_id"]: r["corners"] for r in result["governing_service"]} == {
        "S+": ["+X +Y"],
        "S-": ["-X -Y"],
    }
    assert cases["U0"]["transfer"]["pad_weight_kn"] == 108
    assert result["pair"]["inputs"]["ultimate_net_kpa"] == pytest.approx(99.501313014)
    assert cases["U0"]["transfer"]["mean_gross_kpa"] == pytest.approx(118.251313014)
    assert result["foundation_status"] == "HOLD"


@pytest.mark.parametrize("case", ["S+", "S-", "U+", "U-"])
def test_mixed_or_eccentric_pair_cannot_receive_axial_design_inputs(case):
    spec = json.loads(REQUEST)
    spec["service_case" if case.startswith("S") else "ultimate_case"] = case
    result = run(spec)
    assert result["pair"]["status"] == "HOLD" and result["pair"]["inputs"] is None
    assert result["cases"][case]["method"] == "ECCENTRIC_FULL_CONTACT"


@pytest.mark.parametrize("field", FIELDS)
def test_reaction_must_match_every_column_component_even_with_fresh_row_hash(field):
    spec = json.loads(REQUEST)
    r = spec["reactions"]["S+"]
    r[field] += 1.0
    reseal(r)
    blocked(run(spec))


@pytest.mark.parametrize(
    "issue",
    [
        "sign",
        "unit",
        "axis",
        "wrong_joint",
        "wrong_support",
        "wrong_id",
        "shared",
        "wrong_column",
        "load_revision",
        "current",
        "stale_pad",
        "stale_row",
        "stale_capture",
        "step",
        "factor",
        "index",
        "lost",
        "mix",
        "weight_twice",
        "missing_owner",
        "backfill_twice",
        "missing_backfill",
        "unknown_soil_basis",
        "wrong_level",
        "different_datum",
        "outside",
        "wrong_case_use",
        "wrong_system",
    ],
)
def test_bad_provenance_cannot_reach_any_method(issue):
    d = json.loads(REQUEST)
    r = d["reactions"]["S+"]
    p = d["foundation"]
    current = DEMO["CURRENT"].copy()
    if issue == "sign":
        d["convention"] = "frame_on_pad"
    elif issue == "unit":
        r["moment_unit"] = "N.mm"
    elif issue == "axis":
        r["coordinate_system"] = "JOINT_LOCAL"
    elif issue == "wrong_joint":
        r["joint_id"] = "B0-B1"
    elif issue == "wrong_support":
        p["support_ids"] = ["F-A2"]
    elif issue == "wrong_id":
        p["unit_id"] = d["support_id"]
    elif issue == "shared":
        p["support_ids"].append("F-A1")
    elif issue == "wrong_column":
        d["column_id"] = "C-B2-L1-RF"
    elif issue == "load_revision":
        d["basis"]["load_revision"] = "old"
    elif issue == "current":
        current["analysis_id"] = "replaced"
    elif issue == "stale_pad":
        p["revision"] = "F2"
    elif issue == "stale_row":
        r["evidence_reference"] = "reused"
    elif issue == "stale_capture":
        d["column_sha256"] = "0" * 64
    elif issue == "step":
        r["step_number"] = 2.0
    elif issue == "factor":
        d["cases"]["U0"]["factors"]["all_gravity_including_pad"] = 1.0
    elif issue == "index":
        r["source_row_index"] = d["reactions"]["U0"]["source_row_index"]
    elif issue == "lost":
        del d["reactions"]["U-"]
    elif issue == "mix":
        d["reactions"]["S+"] = d["reactions"]["S-"]
    elif issue == "weight_twice":
        r["f3_kn"] += 72
    elif issue == "missing_owner":
        del d["ownership"]["pad_weight"]
    elif issue == "backfill_twice":
        d["ownership"]["overburden_kpa"] = 12
    elif issue == "missing_backfill":
        del d["ownership"]["overburden_kpa"]
    elif issue == "unknown_soil_basis":
        p["soil"]["basis"] = "net"
    elif issue == "wrong_level":
        d["joint_mm"][2] += 50
    elif issue == "different_datum":
        p["underside_mm"][2] = -450
    elif issue == "outside":
        p["underside_mm"][0] += 1100
    elif issue == "wrong_case_use":
        d["service_case"] = "U0"
    elif issue == "wrong_system":
        p["kind"] = "strap"
    if issue != "stale_row":
        reseal(r)
    blocked(run(d, current=current, pin=issue == "stale_pad"))


def test_missing_soil_retains_the_actions_and_withholds_eligibility():
    d = json.loads(REQUEST)
    del d["foundation"]["soil"]
    result = run(d)
    assert result["service_screen"] == "HOLD" and result["pair"]["inputs"] is None
    for row in result["cases"].values():
        assert row["method"] == "HOLD" and "NO_SOIL_BASIS" in row["holds"]
        assert row["reaction"]["f3_kn"] > 0


def test_only_service_pressures_set_the_screen_and_failures_are_retained():
    d = json.loads(REQUEST)
    d["foundation"]["soil"]["limit_kpa"] = 90
    assert run(d)["service_screen"] == "PASS"  # U0 gross exceeds 90
    d["foundation"]["soil"]["limit_kpa"] = 80
    result = run(d)
    assert result["service_screen"] == "FAIL"
    assert result["cases"]["S0"]["service_screen"]["status"] == "PASS"
    assert result["cases"]["S-"]["service_screen"]["status"] == "FAIL"
    assert result["cases"]["U+"]["service_screen"] == {"status": "NOT_APPLICABLE"}
    assert result["foundation_status"] == "HOLD"
    d["foundation"]["soil"]["limit_kpa"] = 70
    assert run(d)["pair"]["inputs"] is None


def test_uniform_backfill_is_added_once_and_cancels_from_axial_structural_pressure():
    d = json.loads(REQUEST)
    d["ownership"].update(
        overburden="uniform_at_contact_only",
        overburden_kpa=10,
        reference="synthetic separate cover",
    )
    result = run(d)
    assert result["cases"]["U0"]["transfer"]["overburden_kn"] == pytest.approx(86.4)
    assert result["pair"]["inputs"]["service_gross_kn"] == pytest.approx(
        511.685042, abs=1e-6
    )
    assert result["pair"]["inputs"]["ultimate_net_kpa"] == pytest.approx(99.501313014)


def test_offset_transfers_vertical_force_and_in_plane_actions_including_torsion():
    d = json.loads(REQUEST)
    d["foundation"]["underside_mm"] = [4900, 4050, -500]
    result = run(d)
    assert result["pair"]["inputs"] is None
    r = result["cases"]["S0"]
    assert r["method"] == "ECCENTRIC_FULL_CONTACT"
    assert r["transfer"]["required_ground_resultant"][3:] == pytest.approx(
        [-19.1042521, -38.2085042, 0]
    )
    r = result["cases"]["S+"]
    assert r["transfer"]["required_ground_resultant"][5] == pytest.approx(
        -0.600843, abs=1e-6
    )
    assert r["method"] == "HOLD" and "TORSION_UNSUPPORTED" in r["holds"]


def test_individual_kern_checks_alone_miss_loss_of_biaxial_contact():
    d = json.loads(REQUEST)
    d["foundation"]["underside_mm"] = [4700, 3700, -500]
    result = run(d)
    row = result["cases"]["S0"]
    transfer = row["transfer"]
    assert max(transfer["eccentricity_xy_mm"]) < 400
    assert min(transfer["trial_corners_kpa"]) < 0
    assert row["method"] == "HOLD" and row["service_screen"]["status"] == "HOLD"
    assert not transfer["full_contact"] and result["pair"]["inputs"] is None


@pytest.mark.parametrize(
    "values",
    [
        [0, 0, 400, 1e-9, 0, 0],
        [0, 0, 400, 0, -30, 0],
        [10, 0, 400, 0, -5, 0],
        [0, 0, 400, 0, 0, 3],
        [0, 0, -30, 0, 0, 0],
        [0, 0, -200, 0, 0, 0],
    ],
)
def test_no_concentric_shortcut_for_tiny_moment_cancelled_moment_torsion_or_uplift(
    values,
):
    result = manufactured(values)
    transfer = result["cases"]["U0"]["transfer"]
    assert not transfer["concentric"] and result["pair"]["inputs"] is None
    if values[0]:
        assert transfer["required_ground_resultant"][4] == 0
        assert result["cases"]["U0"]["lateral_resistance"] == "HOLD"
    if values[-1] or values[2] < 0:
        assert result["cases"]["U0"]["method"] == "HOLD"
    if values[2] < -108:
        assert transfer["trial_corners_kpa"] is None


def test_independent_rectangular_case_with_all_six_components():
    # 2 m x 3 m, 60 kN body weight. 600 kN total, +30 and -40 kN.m.
    s = transfer_to_pad(
        reaction=(10, -5, 540, 28, -44, 7),
        joint_mm=(0, 0, 0),
        underside_mm=(0, 0, -400),
        x_mm=2000,
        y_mm=3000,
        thickness_mm=400,
        density_kn_m3=25,
        overburden_kpa=0,
        gravity_factor=1,
    )
    assert s.required_ground_resultant == pytest.approx((10, -5, 600, 30, -40, 7))
    assert s.trial_corners_kpa == pytest.approx((70, 90, 110, 130))
    assert s.on_pad_at_underside == pytest.approx((-10, 5, -540, -30, 40, -7))
    assert not s.concentric


def test_exact_zero_corner_never_enters_full_contact():
    # N=400 kN including 40 kN weight. Mx / N = 2/6 m.
    s = transfer_to_pad(
        reaction=(0, 0, 360, 400 / 3, 0, 0),
        joint_mm=(0, 0, 0),
        underside_mm=(0, 0, -400),
        x_mm=2000,
        y_mm=2000,
        thickness_mm=400,
        density_kn_m3=25,
        overburden_kpa=0,
        gravity_factor=1,
    )
    assert min(s.trial_corners_kpa) == pytest.approx(0)
    assert not s.full_contact


@pytest.mark.parametrize(
    "issue",
    [
        "sign",
        "offset",
        "leg",
        "load",
        "pressure",
        "method",
        "pair",
        "step",
        "corner",
        "screen",
        "approval",
    ],
)
def test_independent_reference_rejects_changed_results(issue):
    result = json.loads(encode(DEMO["review"]()))
    r = result["cases"]["S+"]
    if issue == "sign":
        r["transfer"]["on_pad_at_joint"][3] *= -1
    elif issue == "offset":
        r["transfer"]["arm_mm"][2] = 0
    elif issue == "leg":
        r["column_row_id"] = result["cases"]["S-"]["column_row_id"]
    elif issue == "load":
        r["transfer"]["pad_weight_kn"] *= 2
    elif issue == "pressure":
        r["transfer"]["trial_corners_kpa"].reverse()
    elif issue == "method":
        r["method"] = "CONCENTRIC_FIXED_PAD"
    elif issue == "pair":
        result["pair"]["inputs"]["ultimate_net_kpa"] = 118.2513
    elif issue == "step":
        r["reaction"]["step_number"] = 2
    elif issue == "corner":
        result["governing_service"][0]["corners"] = []
    elif issue == "screen":
        result["cases"]["U+"]["service_screen"] = {"status": "PASS"}
    elif issue == "approval":
        result["foundation_status"] = "PASS"
    with pytest.raises(ValueError, match="Pad comparison mismatch"):
        VERIFY(result)
