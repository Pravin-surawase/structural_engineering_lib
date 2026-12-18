"""S06 coverage, D07 and D08 signs, D13 ownership and scope controls."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.services.building_loads import reconcile_building_loads_v1

ROOT = Path(__file__).resolve().parents[3]
EXAMPLES = ROOT / "Python/examples/g1_reference"
DEMO = runpy.run_path(str(EXAMPLES / "building_loads.py"))
CHECK = runpy.run_path(str(ROOT / "docs/verification/check_g1_d13_reference.py"))


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def test_reference_from_opposite_end_and_external_seat(report):
    stats = CHECK["verify"](report)
    assert stats["numeric_comparisons"] == 9790
    assert stats["negative_controls"] == 14
    new = report["models"]["R2"]
    assert new["stair_seats"]["lower"]["destination"] == "STAIR-BASE"
    assert len(new["support_units"]) == 10
    assert report["models"]["R1"]["stair_seats"] == {}
    for case in new["cases"].values():
        low, high = case["stair"]["reactions_kn"]
        assert case["weights_kn"]["stair_upper"] == pytest.approx(high)
        assert case["total_gravity_kn"] == pytest.approx(
            case["frame_reaction_kn"][2] + low
        )
        assert len(case["mz_outside_zero_torsion_scope"]) == 9
    assert new["cases"]["U+"]["supports"]["F-B2"][5] == pytest.approx(-0.0547415852)
    assert (
        "F-B2"
        not in report["models"]["R1"]["cases"]["U+"]["mz_outside_zero_torsion_scope"]
    )


@pytest.mark.parametrize("revision", ["R1", "R2"])
def test_every_s06_item_and_concurrent_station(revision, report):
    inventory = runpy.run_path(str(EXAMPLES / "inventory.py"))["build_inventory"](
        json.loads((EXAMPLES / "reference.json").read_bytes())
    )
    result = report["models"][revision]
    assert result["inventory"] == sorted(inventory["members"])
    for case in result["cases"].values():
        assert set(case["residuals"]) == inventory["node_xyz_mm"].keys()
        assert max(abs(x) for row in case["residuals"].values() for x in row) < 1e-7
        for beam, cuts in case["beams"].items():
            assert cuts.keys() == {"i_face", "j_face", "zero_shear"}
            assert abs(cuts["zero_shear"][2]) < 1e-7
            assert all(
                (v[1] < 0 if beam.startswith("L1") else v[1] > 0) for v in cuts.values()
            )


def test_prior_d07_and_d08_conventions(report):
    old = report["models"]["R1"]
    columns = runpy.run_path(str(EXAMPLES / "column_actions.py"))["review"]()["rows"]
    assert len(columns) == 24
    for row in columns:
        pair = old["cases"][row["case_id"]]["columns"][row["member_id"]]
        assert pair[int(row["end"] == "j")] == [
            row["cut"][key] for key in old["column_components"]
        ]
    rows = DEMO["OLD"]["review"]()["rows"]
    assert len(rows) == 36
    for row in rows:
        station = "zero_shear" if row["station"] == "sagging" else row["station"]
        beam = old["cases"][row["case_id"]]["beams"][row["member_id"]]
        expected = [row["station_mm"]] + [
            row["cut"][key] for key in old["beam_components"][1:]
        ]
        assert beam[station] == pytest.approx(expected, abs=1e-7, rel=1e-9)


@pytest.mark.parametrize(
    "defect,code",
    [
        ("load_twice", "DUPLICATE_LOAD"),
        ("weight_in_frame", "LOAD_PATH"),
        ("extra_case", "CAPTURE"),
        ("lost_member", "CAPTURE"),
        ("mixed_units", "CAPTURE"),
        ("factor", "CAPTURE"),
        ("wrong_joint", "CAPTURE"),
        ("wrong_seat_force", "STAIR_SUPPORT"),
        ("wrong_column", "LOAD_PATH"),
        ("rotated", "CAPTURE"),
        ("stale_scope", "SCOPE"),
    ],
)
def test_reissued_export_still_checked_against_separate_schedule(defect, code):
    scope, raw = DEMO["packets"]("R2")
    d = json.loads(raw)
    if defect == "load_twice":
        d["nodal"].append(dict(d["nodal"][0], row_id="again"))
    elif defect == "weight_in_frame":
        d["nodal"].append(dict(d["nodal"][0], row_id="pad", kind="footing"))
    elif defect == "extra_case":
        d["reactions"]["E"] = d["reactions"]["U+"]
    elif defect == "lost_member":
        del d["rows"]["U-"]["C-C3-L1-RF"]
    elif defect == "mixed_units":
        d["components"][0] = "Fx_N"
    elif defect == "factor":
        d["cases"]["U+"]["factors"]["roof_lateral"] = -1.2
    elif defect == "wrong_joint":
        d["members"]["RF-X-1-AB"]["j_node"] = "RF-C1"
    elif defect == "wrong_seat_force":
        d["stair_seats"]["lower"]["reaction_kn"] += 0.1
    elif defect == "wrong_column":
        d["nodal"][0]["destination"] = "L1-B2"
    elif defect == "rotated":
        d["rows"]["U-"]["RF-Y-B-12"][4] += 1
    else:
        scope = DEMO["packets"]("R1")[0]
    blob = DEMO["encode"](d)
    result = reconcile_building_loads_v1(
        blob,
        scope=scope,
        scope_sha256=DEMO["PINS"]["R2"][0],
        expected_sha256=sha256(blob).hexdigest(),
    )
    assert result["trace"] == result["building_status"] == "HOLD"
    assert result["cases"] == {}
    assert result["issue"]["code"] == code


def test_unnamed_stair_cannot_supply_a_frame_load():
    scope, raw = DEMO["packets"]("R2")
    data = json.loads(scope)
    del data["stair"]["request"]["identity_source"]["identity"]["member_id"]
    revised = DEMO["encode"](data)
    result = reconcile_building_loads_v1(
        raw,
        scope=revised,
        scope_sha256=sha256(revised).hexdigest(),
        expected_sha256=DEMO["PINS"]["R2"][1],
    )
    assert result["issue"]["code"] == "STAIR_SUPPORT"
    assert result["trace"] == "HOLD" and not result["cases"]
