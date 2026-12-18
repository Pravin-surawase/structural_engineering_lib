# SPDX-License-Identifier: MIT
"""Paired column design, source identity and Session 4 numerical controls."""

from __future__ import annotations

import json
import shutil
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.services.floor_column import review_paired_column_v1
from structural_lib.services.floor_review import review_floor_v1

PYTHON = Path(__file__).resolve().parents[2]
PAIRED = PYTHON / "examples/floor_review/etabs-paired"
D04 = PYTHON.parent / "docs/verification/g1-d04"
CURRENT = {
    "model_id": "SYNTHETIC-L2-GRAVITY",
    "model_sha256": "a" * 64,
    "analysis_revision": "L2-RUN-014",
    "section_stiffness_connectivity_revision": "L2-MODEL-010",
}


def _read(path):
    return json.loads(path.read_bytes())


def _write(path, data):
    path.write_text(json.dumps(data), encoding="utf-8")


def _digest(path):
    return sha256(path.read_bytes()).hexdigest()


def _review(folder, *, current=CURRENT, member="L2/C1"):
    return review_paired_column_v1(
        folder / "packet.json",
        member_id=member,
        current_basis=current,
        design_path=folder / "c1-trial.json",
    )


def _blocked(review):
    column = review["column"]
    assert column["binding_status"] == "BLOCKED"
    assert column["checks_status"] == "NOT_EVALUATED"
    assert column["member_status"] == "HOLD"
    assert column["issues"] and not column["rows"]
    assert column["max_strength_ratio"] is None


def _strength(row, name):
    reference = _read(D04 / "evidence/independent.json")
    target = reference["c1"][name]
    tolerance = reference["tolerance"]
    request = row["result"]["request"]
    actual = request["actions"]
    assert [actual[k] for k in ("pu_kn", "mx_knm", "my_knm")] == target["inputs"]
    assert actual["check_station_mm"] == row["source"]["object_station_mm"]
    calc = row["result"]["calculation"]
    assert calc["strength_status"] == target["strength"]
    assert calc["strength"]["governing_ratio"] == pytest.approx(
        target["governing"], abs=tolerance["interaction_ratio"], rel=0
    )
    for axis in ("x", "y"):
        for field in ("xu_mm", "capacity_knm", "axial_residual_kn"):
            assert calc["strength"]["axes"][axis][field] == pytest.approx(
                target["axes"][axis][field], abs=tolerance[field], rel=0
            )


def test_trial_matches_d04_without_replacing_floor_or_selecting_max_axial():
    review = json.loads(json.dumps(_review(PAIRED), allow_nan=False))
    floor = review["floor"]
    assert floor == review_floor_v1(
        PAIRED / "packet.json", profile="etabs-paired", evaluate=True
    )
    b1, b2, c1 = floor["members"]
    assert b1["evaluation"]["engineering_status"] == "PASS"
    assert b2["evaluation"]["engineering_status"] == "FAIL"
    assert b2["evaluation"]["governing"]["hogging"]["source_row_id"].endswith(":13")
    assert c1["evaluation"]["reason"] == "COLUMN_INTAKE_ONLY"
    assert c1["evaluation"]["engineering_status"] == "NOT_EVALUATED"
    trial = _read(D04 / "inputs/trial-c1.json")
    column = review["column"]
    assert review["engineering_approval"] == "UNREVIEWED"
    assert column["binding_status"] == "BOUND" and not column["issues"]
    assert column["checks_status"] == "PASS" and column["member_status"] == "HOLD"
    assert column["design"]["scope"] == trial["status"]
    assert column["design"]["section"] == trial["uls"]
    assert column["design"]["service"] == trial["service"]
    assert column["design_sha256"] == _digest(PAIRED / "c1-trial.json")
    assert [row["source"] for row in column["rows"]] == c1["signed_actions"]
    for i, row in enumerate(column["rows"], 4):
        source = row["source"]
        assert (
            source["source_row_id"]
            == f"column:{_digest(PAIRED / 'column-forces.csv')}:{i}"
        )
        assert [source[k] for k in ("v2_n", "v3_n", "t_nmm")] == [
            32000,
            -18000,
            1250000,
        ]
        identity = row["result"]["identity"]
        assert (
            identity["member_id"] == "L2/C1"
            and identity["case_id"] == source["load_case_id"]
        )
        assert (
            identity["source_reference"]
            == f"design:{column['design_sha256']} | {source['source_row_id']}"
        )
    g1, g2, service = column["rows"]
    _strength(g1, "ULS-G1")
    _strength(g2, "ULS-G2")
    assert column["max_strength_ratio"]["row_id"] == g2["source"]["row_id"]
    assert service["result"]["request"]["actions"] == {
        "p_kn": 400,
        "mx_knm": -23,
        "my_knm": -18.75,
    }
    state = service["result"]["calculation"]["section_state"]
    # Frozen service replay only. The independent reference qualifies ULS.
    assert state["max_concrete_compression_nmm2"] == pytest.approx(
        8.573234, abs=5e-7, rel=0
    )
    assert max(abs(v) for v in state["residual_actions"].values()) < 1e-6


@pytest.mark.parametrize("field", list(CURRENT))
def test_stale_self_consistent_pair_and_wrong_design_basis(tmp_path, field):
    changed = {**CURRENT, field: "b" * 64 if field == "model_sha256" else "other"}
    _blocked(_review(PAIRED, current=changed))
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    path = folder / "c1-trial.json"
    design = _read(path)
    design["binding"]["basis"] = changed
    _write(path, design)
    _blocked(_review(folder))
    _blocked(_review(folder, current=changed))


@pytest.mark.parametrize(
    "change",
    [
        "packet_sha256",
        "capture_id",
        "member_id",
        "object_id",
        "analysis_element_id",
        "axis_id",
        "missing",
        "duplicate",
        "wrong_row",
        "case",
        "use",
        "station",
        "actions",
        "length",
    ],
)
def test_design_cannot_replace_a_row_or_supply_actions(tmp_path, change):
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    path = folder / "c1-trial.json"
    design = _read(path)
    binding = design["binding"]
    rows = binding["rows"]
    if change == "missing":
        rows.pop()
    elif change == "duplicate":
        rows[-1] = rows[0]
    elif change == "wrong_row":
        rows[0]["row_id"], rows[1]["row_id"] = rows[1]["row_id"], rows[0]["row_id"]
    elif change == "case":
        rows[0]["load_case_id"] = "ULS-G2"
    elif change == "use":
        rows[0]["design_use"] = "service"
    elif change == "station":
        rows[0]["object_station_mm"] = 501
    elif change == "actions":
        design["section"]["actions"] = {"pu_kn": 1}
    elif change == "length":
        design["section"]["geometry"]["unsupported_length_mm"] = 2000
    else:
        binding[change] = "f" * 64 if change == "packet_sha256" else "different"
    _write(path, design)
    _blocked(_review(folder))


def test_wrong_target_missing_design_and_revised_bar_coordinates(tmp_path):
    _blocked(_review(PAIRED, member="L2/B1"))
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    path = folder / "c1-trial.json"
    design = _read(path)
    design["section"]["reinforcement"]["bar_center_offset_mm"] = 59
    design["binding"]["rows"].reverse()
    _write(path, design)
    review = _review(folder)
    g1, _, service = review["column"]["rows"]
    bars = g1["result"]["calculation"]["longitudinal_bars"]
    assert bars[0]["x_from_left_mm"] == 59
    assert service["result"]["request"]["bars"] == [
        {**{k: v for k, v in bar.items() if k != "area_mm2"}, "row": "outer"}
        for bar in bars
    ]
    assert review["column"]["design_sha256"] != _digest(PAIRED / "c1-trial.json")
    _blocked(
        review_paired_column_v1(
            folder / "packet.json",
            member_id="L2/C1",
            current_basis=CURRENT,
            design_path=folder / "missing.json",
        )
    )


def _new_capture(folder, packet, design, lines):
    """Create a separate synthetic capture. Preserve the previously pinned rows."""
    csv = folder / "column-forces.csv"
    csv.write_text("\n".join(lines) + "\n", encoding="utf-8")
    packet["column_table"]["sha256"] = _digest(csv)
    _write(folder / "packet.json", packet)
    design["binding"]["packet_sha256"] = _digest(folder / "packet.json")
    _write(folder / "c1-trial.json", design)


@pytest.mark.parametrize("index", range(6, 12), ids=["P", "V2", "V3", "T", "M2", "M3"])
def test_changed_signed_component_blocked_even_with_fresh_file_hashes(tmp_path, index):
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    lines = (folder / "column-forces.csv").read_text().splitlines()
    cells = lines[3].split(",")
    cells[index] = "-499" if index == 6 else str(-float(cells[index]))
    lines[3] = ",".join(cells)
    _new_capture(
        folder, _read(folder / "packet.json"), _read(folder / "c1-trial.json"), lines
    )
    review = _review(folder)
    assert review["floor"]["intake_status"] == "ACCEPTED"
    _blocked(review)


@pytest.mark.parametrize(
    "change",
    [
        "mixed_capture",
        "missing",
        "duplicate",
        "stale",
        "rotated",
        "outside_story",
        "envelope",
        "purpose",
    ],
)
def test_source_refusals_do_not_fall_back_to_diagnostic_rows(tmp_path, change):
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    packet = _read(folder / "packet.json")
    design = _read(folder / "c1-trial.json")
    lines = (folder / "column-forces.csv").read_text().splitlines()
    if change == "mixed_capture":
        packet["column_table"]["capture_id"] = "different"
    elif change == "missing":
        lines.pop()
    elif change == "duplicate":
        lines.append(lines[-1])
    elif change == "rotated":
        packet["members"][-1].update(e2=[0, 1, 0], e3=[-1, 0, 0])
    elif change == "outside_story":
        packet["review_story"] = "L3"
    elif change == "envelope":
        packet["combinations"][0]["source_type"] = "Envelope"
    elif change == "purpose":
        packet["combinations"][0]["design_use"] = "service"
    _new_capture(folder, packet, design, lines)
    if change == "stale":
        (folder / "column-forces.csv").write_text(
            "\n".join(lines[:-1]), encoding="utf-8"
        )
    review = _review(folder)
    if change in ("rotated", "purpose"):
        assert review["floor"]["intake_status"] == "ACCEPTED"
    else:
        assert review["floor"]["intake_status"] != "ACCEPTED"
    _blocked(review)


@pytest.mark.parametrize(
    "pitch,restraint", [(150, "PASS"), (350, "FAIL"), (None, "HOLD")]
)
def test_rebound_overload_keeps_each_station_and_combination(
    tmp_path, pitch, restraint
):
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    packet = _read(folder / "packet.json")
    design = _read(folder / "c1-trial.json")
    lines = (folder / "column-forces.csv").read_text().splitlines()
    # Same cases at a second station. Only the new G1 is overloaded.
    packet["members"][-1]["required_stations_mm"].append(1500)
    lines += [
        "L2,C1,201,ULS-G1,Combination,1500,-500,32,-18,1.25,-150,100,2001,1500,",
        "L2,C1,201,ULS-G2,Combination,1500,-450,32,-18,1.25,23,-18.75,2001,1500,",
        "L2,C1,201,SLS-G1,Combination,1500,-400,32,-18,1.25,-23,18.75,2001,1500,",
    ]
    _new_capture(folder, packet, design, lines)
    _blocked(_review(folder))
    # Explicitly select this new source inventory for a distinct synthetic trial.
    floor = review_floor_v1(folder / "packet.json", profile="etabs-paired")
    refs = design["binding"]["rows"]
    design["binding"]["rows"] = [
        {k: row[k] for k in refs[0]} for row in floor["members"][-1]["signed_actions"]
    ]
    design["design_revision"] = f"overload-{pitch}"
    steel = design["section"]["reinforcement"]
    if pitch is None:
        steel.update(tie=None, cross_ties=[])
        design["service"] = None
    else:
        steel["tie"]["spacing_mm"] = pitch
    _write(folder / "c1-trial.json", design)
    column = _review(folder)["column"]
    assert column["binding_status"] == "BOUND"
    g1, g2, sls, overload, reverse, _ = column["rows"]
    _strength(g1, "ULS-G1")
    _strength(g2, "ULS-G2")
    _strength(overload, "CONTROL")
    assert overload["result"]["calculation"]["restraint_status"] == restraint
    assert (
        overload["status"]
        == column["checks_status"]
        == column["member_status"]
        == "FAIL"
    )
    assert column["max_strength_ratio"]["source_row_id"].endswith(":7")
    assert column["max_strength_ratio"]["object_station_mm"] == 1500
    assert reverse["result"]["request"]["actions"] == {
        "pu_kn": 450,
        "mx_knm": 23,
        "my_knm": 18.75,
        "check_station_mm": 1500,
    }
    if pitch is None:
        assert g1["status"] == sls["status"] == "HOLD"
        assert sls["result"] is None and len(column["issues"]) == 2


def test_same_label_on_another_story_does_not_supply_c1_actions(tmp_path):
    folder = shutil.copytree(PAIRED, tmp_path / "case")
    packet = _read(folder / "packet.json")
    design = _read(folder / "c1-trial.json")
    lines = (folder / "column-forces.csv").read_text().splitlines()
    other = {
        **packet["members"][-1],
        "story": "L3",
        "object_id": "301",
        "axis_id": "301-AXES",
        "analysis_element_id": "3001",
        "i_mm": [0, 0, 6000],
        "j_mm": [0, 0, 9000],
    }
    packet["members"].insert(0, other)
    other_rows = [
        line.replace("L2,C1,201", "L3,C1,301")
        .replace(",2001,", ",3001,")
        .replace("-23,", "-150,")
        for line in lines[3:]
    ]
    _new_capture(folder, packet, design, lines[:3] + other_rows + lines[3:])
    floor = review_floor_v1(folder / "packet.json", profile="etabs-paired")
    target = next(m for m in floor["members"] if m["member_id"] == "L2/C1")
    refs = design["binding"]["rows"]
    design["binding"]["rows"] = [
        {k: row[k] for k in refs[0]} for row in target["signed_actions"]
    ]
    design["service"]["concrete_linear_limit_nmm2"] = 5
    _write(folder / "c1-trial.json", design)
    column = _review(folder)["column"]
    assert column["checks_status"] == "HOLD"
    g1, g2, sls = column["rows"]
    assert sls["status"] == "HOLD"
    assert g1["source"]["source_row_id"].endswith(":7")
    _strength(g1, "ULS-G1")
    _strength(g2, "ULS-G2")
    design["binding"].update(
        member_id="L3/C1",
        object_id="301",
        axis_id="301-AXES",
        analysis_element_id="3001",
    )
    design["binding"]["rows"] = [
        {k: row[k] for k in refs[0]} for row in floor["members"][0]["signed_actions"]
    ]
    _write(folder / "c1-trial.json", design)
    _blocked(_review(folder, member="L3/C1"))
