"""D12E. Resolve only the named synthetic fixed-base connection."""

from __future__ import annotations

import json
import runpy
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.services.pad_connection import review_pad_connection_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/pad_resistance.py"))
CHECK = runpy.run_path(str(ROOT / "docs/verification/check_g1_d12e_reference.py"))


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def edited(*, case="F2", field, update, repin=True):
    data = DEMO["inputs"](case)
    evidence = json.loads(data["resistance"])
    if update is None:
        del evidence[field]
    else:
        evidence[field].update(update)
    data["resistance"] = DEMO["encode"](evidence)
    if repin:
        data["expected_resistance_sha256"] = sha256(data["resistance"]).hexdigest()
    return review_pad_connection_v1(**data)


def test_independent_targets_and_negative_controls(report):
    checked = CHECK["verify"](report)
    assert checked["signed_cases"]["count"] == 150
    assert checked["controls"]["count"] == 12
    assert checked["resistance_and_detail"]["count"] == 31
    assert checked["outcomes"]["F2"] == "PASS"
    assert report["connection"]["resistance_sha256"] == DEMO["PINS"]["F2"]
    assert report["controls"]["F1"]["dimensions"]["thickness_mm"] == 500
    assert report["connection"]["dimensions"]["thickness_mm"] == 1150


def test_stability_combination_is_neither_service_nor_factored(report):
    a = report["connection"]
    south, north = (a["checks"]["sliding"]["cases"][k] for k in ("S-", "S+"))
    assert north["normal_kn"] == pytest.approx(
        0.9 * (278.862592032 + 3 * 3 * 1.15 * 25)
    )
    assert north["normal_kn"] < 0.9 * a["cases"]["S+"]["required_ground_resultant"][2]
    for j in (0, 1, 3, 4):
        assert north["ground_resultant"][j] == pytest.approx(
            -south["ground_resultant"][j]
        )
    weak = report["controls"]["base"]
    assert weak["checks"]["sliding"]["cases"]["S+"]["uniform_traction"] == "PASS"
    assert weak["checks"]["sliding"]["cases"]["S+"]["factor"] < 1.4
    assert weak["failed"] == ["sliding"]


def test_friction_and_absolute_joint_ceiling_are_independent(report):
    assert report["controls"]["joint"]["cases"]["S+"]["resistance"]["joint"] == "PASS"
    low = edited(field="joint", update={"design_mu": 0.038})
    assert low["cases"]["S+"]["resistance"]["joint"] == "PASS"
    assert low["cases"]["U+"]["resistance"]["joint"] == "FAIL"
    assert low["connection_status"] == "FAIL"
    assert low["checks"]["sliding"]["status"] == "PASS"


@pytest.mark.parametrize("field", ["joint", "ground", "frame", "zone", "faces"])
def test_omission_never_earns_capacity(field):
    v = edited(field=field, update=None)
    assert v["connection_status"] == "HOLD"
    assert v["missing_inputs"] == [field]
    assert v["holds"]


@pytest.mark.parametrize(
    "field,change",
    [
        ("ground", {"friction": -0.2}),
        ("frame", {"support_id": "F-A2"}),
        ("frame", {"analysis_id": "stale"}),
        ("frame", {"clear_height_mm": 3000}),
        ("frame", {"permanent_b2_kn": 450}),
        ("frame", {"storey_height_mm": 3000}),
        ("frame", {"storey_shear_xy_kn": [36]}),
        ("frame", {"max_drift_xy_mm": [0, 0]}),
    ],
)
def test_invalid_or_unbound_resistance_is_blocked(field, change):
    r = edited(field=field, update=change)
    assert r["status"] == "BLOCKED" and r["connection_status"] == "HOLD" and r["issues"]


def test_digest_is_independent_of_detail_and_input_bytes():
    r = edited(field="joint", update={"design_mu": 0.1}, repin=False)
    assert r["status"] == "BLOCKED"
    good = DEMO["inputs"]()
    for k in ("resistance", "expected_resistance_sha256"):
        assert (
            review_pad_connection_v1(**{s: d for s, d in good.items() if s != k})[
                "status"
            ]
            == "BLOCKED"
        )
    other = DEMO["inputs"]("F1")
    assert (
        review_pad_connection_v1(
            **dict(
                good,
                resistance=other["resistance"],
                expected_resistance_sha256=other["expected_resistance_sha256"],
            )
        )["status"]
        == "BLOCKED"
    )


def test_unsupported_sway_and_inadequate_anchorage_remain_separate(report):
    v = edited(case="short", field="frame", update={"max_drift_xy_mm": [0.22, 2]})
    assert v["connection_status"] == "FAIL" and "restraint" in v["holds"]
    assert v["checks"]["anchorage"]["status"] == "FAIL"
    assert (
        report["controls"]["mixed"]["failed"]
        and report["controls"]["mixed"]["missing_inputs"]
    )


def test_smaller_declared_permanent_part_reduces_sliding_normal():
    v = edited(case="F1", field="frame", update={"permanent_b2_kn": 0.1})
    # A reduced case that still has full contact must use the reduced normal.
    slide = v["checks"]["sliding"]["cases"]["S+"]
    assert slide["normal_kn"] == pytest.approx(0.9 * (72 + 0.1))
    assert slide["minimum_kpa"] > 0


@pytest.mark.parametrize(
    "depths", [[-350, -150, -50], [-350, -250, -150, -10], [-350, -250, -250, -50]]
)
def test_link_extension_checks_all_stations(depths):
    assert (
        edited(field="zone", update={"footing_hoops_z_mm": depths})["checks"][
            "confinement"
        ]["status"]
        == "FAIL"
    )


@pytest.mark.parametrize(
    "corruption",
    ["sliding", "reversal", "unknown", "anchor", "failure", "approval", "clash"],
)
def test_independent_comparison_rejects_changed_outcomes(report, corruption):
    wrong = deepcopy(report)
    f = wrong["connection"]
    if corruption == "sliding":
        f["checks"]["sliding"]["cases"]["S+"]["normal_kn"] += 1
    elif corruption == "reversal":
        f["cases"]["U-"]["balance"]["cut"] = f["cases"]["U+"]["balance"]["cut"]
    elif corruption == "unknown":
        wrong["controls"]["missing"]["connection_status"] = "PASS"
    elif corruption == "anchor":
        f["checks"]["anchorage"]["embedded_mm"] = 370
    elif corruption == "failure":
        wrong["controls"]["mixed"]["failed"] = []
    elif corruption == "clash":
        wrong["controls"]["clash"]["checks"]["nominal_faces"]["upper_link_gap_mm"] = 30
    else:
        f["building"] = "PASS"
    with pytest.raises(ValueError):
        CHECK["verify"](wrong)
