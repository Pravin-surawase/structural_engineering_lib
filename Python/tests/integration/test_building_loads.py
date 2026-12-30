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


def test_se9_column_gravity_and_both_beam_planes(report):
    from structural_lib.services.connected_beams import project_stack

    scope, raw = map(json.loads, DEMO["packets"]("R2"))
    node = report["models"]["R2"]
    assert node["column_weight_application"] == "upper_node"
    joint = node["cases"]["U0"]["joint_vertical_kn"]["L1-B2"]
    assert joint == pytest.approx(
        {
            "upper_column": 248.7446610364,
            "x_beams": 274.3705747723,
            "y_beams": 15.2494367692,
            "direct_nodal": 27,
            "lower_column": 565.3646725779,
            "residual": 0,
        },
        abs=1e-7,
    )

    # Independent SE9 uniform-weight solution. In this regular equal-height
    # frame each level sees spatially uniform axial shortening from column
    # gravity. The i cuts are unchanged and each j cut loses g * 18 kN.
    # This fixture identity must never be used to convert arbitrary exports.
    columns = sorted(scope["members"].keys() - scope["faces_mm"].keys())
    top = next(r for r in raw["nodal"] if r["kind"] == "column")
    raw["nodal"] = [r for r in raw["nodal"] if r["kind"] != "column"]
    assert scope.pop("column_top_kn") == 18
    scope["column_member_kn_m"] = dict.fromkeys(columns, 5.625)
    for name in columns:
        raw["lines"].append(
            {
                "row_id": "W-" + name,
                "kind": "column",
                "source": name,
                "destination": name,
                "start_mm": 0,
                "end_mm": 3200,
                "kn_m": 5.625,
            }
        )
    for case, members in raw["rows"].items():
        for name in columns:
            members[name][8] += (
                18 * raw["cases"][case]["factors"][scope["gravity_factor"]]
            )
    raw["basis"].update(
        analysis_id="G1-SE9-UNIFORM",
        load_revision="SE9-UDL",
        source_sha256=sha256(json.dumps(raw["rows"]).encode()).hexdigest(),
        basis_sha256=sha256(json.dumps(raw["lines"]).encode()).hexdigest(),
    )
    scope["basis"] = raw["basis"]

    def evaluate():
        a, b = (json.dumps(d).encode() for d in (scope, raw))
        return reconcile_building_loads_v1(
            b,
            scope=a,
            scope_sha256=sha256(a).hexdigest(),
            expected_sha256=sha256(b).hexdigest(),
        )

    member = evaluate()
    assert member["trace"] == "RECONCILED"
    assert member["column_weight_application"] == "uniform_member"
    assert member["building_status"] == "HOLD"
    case = member["cases"]["U0"]
    assert case["weights_kn"]["column"] == pytest.approx(486)
    assert case["joint_vertical_kn"]["L1-B2"]["direct_nodal"] == 0
    for name, expected in (
        ("C-B2-B0-L1", (565.36467258, 538.36467258)),
        ("C-B2-L1-RF", (248.74466104, 221.74466104)),
    ):
        assert [end[2] for end in case["columns"][name]] == pytest.approx(
            expected, abs=1e-7
        )
        assert case["column_self_weight"][name]["p_i_minus_p_j_kn"] == pytest.approx(27)
        assert node["cases"]["U0"]["column_self_weight"][name][
            "p_i_minus_p_j_kn"
        ] == pytest.approx(0, abs=1e-7)
    with pytest.raises(ValueError, match="nodal-only"):
        project_stack(raw, columns[:2])
    raw["nodal"].append(top)
    assert evaluate()["issue"]["code"] == "LOAD_PATH"
    raw["nodal"].pop()
    lost = raw["lines"].pop()
    assert evaluate()["issue"]["code"] == "LOAD_PATH"
    raw["lines"].append(lost)
    pair = raw["rows"]["U0"]["C-B2-B0-L1"]
    pair[8] -= 27
    assert evaluate()["cases"] == {}
    pair[8] += 27
    pair[:] = pair[6:] + pair[:6]
    assert evaluate()["cases"] == {}


def _reissued(scope, capture):
    schedule, data = map(DEMO["encode"], (scope, capture))
    return reconcile_building_loads_v1(
        data,
        scope=schedule,
        scope_sha256=sha256(schedule).hexdigest(),
        expected_sha256=sha256(data).hexdigest(),
    )


@pytest.mark.parametrize(
    "fault,code",
    [
        ("split_panel", "DUPLICATE_LOAD"),
        ("wrong_level", "GEOMETRY"),
        ("roof_twice", "LOAD_PATH"),
        ("lost_support", "CAPTURE"),
    ],
)
def test_balanced_totals_do_not_establish_physical_ownership(fault, code):
    s, d = map(json.loads, DEMO["packets"]("R2"))
    panel = s["panels"]["L1-P-A1"]
    if fault == "split_panel":
        # No change to the load on any beam or any support reaction.
        panel["pressure_kpa"] /= 2
        s["panels"]["alias"] = panel
        for row in list(d["lines"]):
            if row["source"] == "L1-P-A1":
                row["kn_m"] /= 2
                d["lines"].append(
                    dict(row, source="alias", row_id="copy" + row["row_id"])
                )
    elif fault == "wrong_level":
        panel["level"] = "RF"
    elif fault == "roof_twice":
        s["roof_nodes"].append(s["roof_nodes"][0])
    else:
        del s["bases"]["F-B2"]
    result = _reissued(s, d)
    assert result["trace"] == "HOLD" and not result["cases"]
    assert result["issue"]["code"] == code


def test_one_panel_increment_through_both_spans_and_both_column_segments(report):
    reference = ROOT / "docs/verification/g1-d13/panel-increment.json"
    assert (
        sha256(reference.read_bytes()).hexdigest()
        == "2ba988c35e382c52599743f01597d42b6b47a8584b7ee72437b4b2aa1423ebd9"
    )
    delta = json.loads(reference.read_bytes())
    s, d = map(json.loads, DEMO["packets"]("R2"))
    s["panels"]["L1-P-A1"]["pressure_kpa"] += 1
    for row in d["lines"]:
        if row["source"] == "L1-P-A1":
            row["kn_m"] += 2
    # New load assignment against old results must fail even with new pins.
    assert _reissued(s, d)["trace"] == "HOLD"
    for name, case in d["cases"].items():
        g = case["factors"][s["gravity_factor"]]
        for member, change in delta.items():
            target = d["reactions" if member in s["bases"] else "rows"][name][member]
            for i, dv in enumerate(change):
                target[i] += g * dv
    old = s["basis"]
    s["basis"] = dict(
        old,
        model_revision=3,
        analysis_id="P1+1",
        load_revision="P1+1",
        source_sha256=sha256(DEMO["encode"]([d["rows"], d["reactions"]])).hexdigest(),
        basis_sha256=sha256(DEMO["encode"](d["lines"])).hexdigest(),
    )
    assert _reissued(s, d)["trace"] == "HOLD"
    d["basis"] = s["basis"]
    revised = _reissued(s, d)
    assert revised["trace"] == "RECONCILED" and revised["building_status"] == "HOLD"
    assert len(revised["cases"]) == 6
    for name, case in revised["cases"].items():
        g = case["selector"]["factors"][s["gravity_factor"]]
        original = report["models"]["R2"]["cases"][name]
        assert case["total_gravity_kn"] - original["total_gravity_kn"] == pytest.approx(
            20 * g
        )
        assert case["weights_kn"]["RF"] == original["weights_kn"]["RF"]
        for m, w in (("L1-X-2-AB", 2), ("L1-X-2-BC", 0)):
            # Reconstruct the change from the opposite end at the B2 face.
            label, x = ("j_face", 4.775) if w else ("i_face", 0.225)
            arm = 5 - x
            fx, fy, fz, mx, my, mz = delta[m][6:]
            expected = [
                -fx,
                w * arm - fz,
                fy,
                -mx,
                -mz - fy * arm,
                my - fz * arm + w * arm**2 / 2,
            ]
            before = original["beams"][m][label][1:]
            now = case["beams"][m][label][1:]
            assert [
                (a - b) / g for a, b in zip(now, before, strict=True)
            ] == pytest.approx(expected, rel=1e-9, abs=1e-7)
        for m in ("C-B2-B0-L1", "C-B2-L1-RF"):
            for j, sign in enumerate((1, -1)):
                before = original["columns"][m][j]
                now = case["columns"][m][j]
                assert [
                    (a - b) / g for a, b in zip(now, before, strict=True)
                ] == pytest.approx(
                    [sign * v for v in delta[m][6 * j : 6 * j + 6]], abs=1e-7, rel=1e-9
                )
        support = case["supports"]["F-B2"]
        assert support == case["columns"]["C-B2-B0-L1"][0]
        assert support[2] - original["supports"]["F-B2"][2] == pytest.approx(
            g * 5.11066713607, abs=1e-7
        )
        assert max(map(abs, case["residuals"]["L1-B2"])) < 1e-7


@pytest.mark.parametrize("component", range(7))
def test_balanced_raw_capture_cannot_hide_a_damaged_design_cut(monkeypatch, component):
    from structural_lib.services import building_loads

    original = building_loads.beam_stations

    def changed(*args, **kwargs):
        stations = original(*args, **kwargs)
        if args[1] == "Y":
            stations["j_face"][component] += 0.05
        return stations

    monkeypatch.setattr(building_loads, "beam_stations", changed)
    result = _reissued(*map(json.loads, DEMO["packets"]("R2")))
    assert result["issue"]["code"] == "CUT_TRANSFER"
    assert result["trace"] == "HOLD" and not result["cases"]


def test_partial_load_between_node_and_face_has_its_own_moment_arm():
    from structural_lib.core.frame_equilibrium import beam_face_to_end

    # +Y beam. Last 0.4 m carries 0.2 m at 10 kN/m and 0.1 m at 20.
    # Gravity first moment about end j is -0.6 - 0.1 kNm.
    end, weight, first = beam_face_to_end(
        [3600, 1, 2, 3, 4, 5, 6],
        "Y",
        "j",
        4000,
        [(3.2, 3.8, 10), (3.9, 4, 20), (0, 0.5, 100)],
    )
    assert weight == pytest.approx(4)
    assert first == pytest.approx(-0.7)
    assert end == pytest.approx([-3, -1, 2, -5.9, -4, -6.2])
