# SPDX-License-Identifier: MIT
"""Prove the source binding, opposite-end statics and conversion independently."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.services.column_end_actions import reconcile_column_end_actions_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/column_actions.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d07_reference.py"))[
    "verify"
]
CURRENT = DEMO["CURRENT"]
CAPTURE = DEMO["capture"]()
LOWER, UPPER = "C-B2-B0-L1", "C-B2-L1-RF"
COMPONENTS = ("vx_kn", "vy_kn", "p_kn", "mx_knm", "my_knm", "torsion_knm")


def _synthetic(data):
    """Deliberately admit a new test packet to exercise checks beyond its hash."""
    blob = json.dumps(data, allow_nan=False).encode()
    return reconcile_column_end_actions_v1(
        blob, current_basis=data["basis"], expected_sha256=sha256(blob).hexdigest()
    )


def _blocked(result):
    assert result["status"] == "BLOCKED" and result["issues"]
    assert result["rows"] == []
    assert result["engineering_status"] == "NOT_EVALUATED"
    assert result["member_status"] == "HOLD"


def test_both_ends_match_independent_opposite_joint_and_frozen_section_inputs():
    review = json.loads(json.dumps(DEMO["review"](), allow_nan=False))
    check = VERIFY(review)
    assert check["end_rows"] == 24 and check["building"] == "HOLD"
    comparison = check["comparisons"]["frozen"]
    assert comparison["raw"] == {"count": 144, "max_abs_error": 0}
    assert (
        comparison["cut"]["count"] == 144 and comparison["cut"]["max_abs_error"] < 1e-7
    )
    # Distinct faces of the same physical joint, under exactly the same selector.
    rows = {(r["case_id"], r["member_id"], r["end"]): r for r in review["rows"]}
    below, above = rows["U+", LOWER, "j"], rows["U+", UPPER, "i"]
    assert below["node_id"] == above["node_id"] == "L1-B2"
    assert (below["station_side"], above["station_side"]) == ("before", "after")
    assert below["row_id"] != above["row_id"]
    assert below["cut"]["p_kn"] == pytest.approx(458.50205036839, abs=1e-7, rel=0)
    assert above["cut"]["p_kn"] == pytest.approx(206.33020215582, abs=1e-7, rel=0)
    for member in (LOWER, UPPER):
        for end in ("i", "j"):
            for use in ("U", "S"):
                plus, minus = (
                    rows[use + side, member, end]["cut"] for side in ("+", "-")
                )
                for key in COMPONENTS:
                    assert plus[key] == pytest.approx(
                        minus[key] if key == "p_kn" else -minus[key], abs=1e-7, rel=0
                    )


def test_alternate_units_preserve_the_same_six_physical_actions_for_all_ends():
    packet = json.loads(CAPTURE)
    packet["components"] = ["Fx_N", "Fy_N", "Fz_N", "Mx_Nmm", "My_Nmm", "Mz_Nmm"]
    for case in packet["rows"].values():
        for key, values in case.items():
            case[key] = [
                v * (1000 if k % 6 < 3 else 1_000_000) for k, v in enumerate(values)
            ]
    alternate = _synthetic(packet)
    assert alternate["status"] == "RECONCILED"
    for normal, scaled in zip(DEMO["review"]()["rows"], alternate["rows"], strict=True):
        for name in (
            "member_id",
            "case_id",
            "node_id",
            "station_mm",
            "end",
            "station_side",
            "step",
        ):
            assert normal[name] == scaled[name]
        assert normal["row_id"] != scaled["row_id"]
        assert scaled["cut"] == pytest.approx(normal["cut"], abs=1e-10, rel=0)
        assert scaled["source"]["Fz_N"] == normal["source"]["Fz_kN"] * 1000


def _torsion():
    # Independent 3.2 m vertical free body. About i, Fj contributes
    # (-35.2,-22.4,0) kN.m. The two end couples cancel that transfer.
    data = json.loads(CAPTURE)
    data["source"] = "Synthetic six-component end couple"
    data["basis"].update(
        model_id="CONTROL",
        analysis_id="STATIC-1",
        load_revision="TEST-1",
        model_sha256=sha256(b"3.2 m upright test member").hexdigest(),
        basis_sha256=sha256(b"synthetic tip force and couple").hexdigest(),
    )
    data["members"] = {LOWER: data["members"][LOWER]}
    data["cases"] = {"T": {"step": 1, "design_use": "service", "factors": {"tip": 1}}}
    data["rows"] = {
        "T": {LOWER: [7, -11, 130, 17, -29, 13, -7, 11, -130, 18.2, 51.4, -13]}
    }
    data["basis"]["source_sha256"] = sha256(
        json.dumps(data["rows"]).encode()
    ).hexdigest()
    return data


def test_nonzero_torsion_and_both_signed_bending_components_have_a_physical_face():
    result = _synthetic(_torsion())
    assert result["status"] == "RECONCILED"
    i, j = result["rows"]
    assert i["source"]["Mz_kNm"] == 13 and j["source"]["Mz_kNm"] == -13
    assert [i["cut"][k] for k in COMPONENTS] == [7, -11, 130, 17, -29, 13]
    assert [j["cut"][k] for k in COMPONENTS] == [7, -11, 130, -18.2, -51.4, 13]
    data = _torsion()
    data["components"] = ["Fx_N", "Fy_N", "Fz_N", "Mx_Nmm", "My_Nmm", "Mz_Nmm"]
    data["rows"]["T"][LOWER] = [
        7000,
        -11000,
        130000,
        17000000,
        -29000000,
        13000000,
        -7000,
        11000,
        -130000,
        18200000,
        51400000,
        -13000000,
    ]
    assert [r["cut"] for r in _synthetic(data)["rows"]] == [i["cut"], j["cut"]]


@pytest.mark.parametrize("index", range(12))
def test_each_individual_end_sign_error_breaks_equilibrium(index):
    data = _torsion()
    data["rows"]["T"][LOWER][index] *= -1
    result = _synthetic(data)
    _blocked(result)
    assert "equilibrium" in result["issues"][0]["message"]


@pytest.mark.parametrize("field", list(CURRENT))
def test_each_stale_source_identity_blocks_all_cuts(field):
    stale = {
        **CURRENT,
        field: (
            2
            if field == "model_revision"
            else "c" * 64 if field.endswith("sha256") else "other"
        ),
    }
    _blocked(
        reconcile_column_end_actions_v1(
            CAPTURE, current_basis=stale, expected_sha256=DEMO["CAPTURE_SHA256"]
        )
    )


@pytest.mark.parametrize(
    "change",
    [
        "axes",
        "mixed_units",
        "order",
        "convention",
        "envelope",
        "interior_load",
        "reversed_member",
        "shifted_joint",
        "repeated_element",
        "missing_case",
        "missing_segment",
        "unexpected_row",
        "missing_end",
        "extra_component",
        "mixed_case",
        "mixed_segment",
        "mislabeled_moments",
        "step",
        "boolean",
    ],
)
def test_withhold_entire_result_on_invalid_even_last_pair(change):
    packet = json.loads(CAPTURE)
    row = packet["rows"]["U-"][UPPER]
    segment = packet["members"][UPPER]
    if change == "axes":
        packet["axes"] = "local_123"
    elif change == "mixed_units":
        packet["components"][2] = "Fz_N"
    elif change == "order":
        packet["components"][:2] = ["Fy_kN", "Fx_kN"]
    elif change == "convention":
        packet["convention"] = "element_on_joint"
    elif change == "envelope":
        packet["action_basis"] = "component_envelope"
    elif change == "interior_load":
        packet["member_loading"] = "distributed"
    elif change == "reversed_member":
        segment["i_mm"], segment["j_mm"] = segment["j_mm"], segment["i_mm"]
    elif change == "shifted_joint":
        segment["i_mm"][2] += 1
    elif change == "repeated_element":
        segment["element_id"] = LOWER
    elif change == "missing_case":
        del packet["rows"]["U-"]
    elif change == "missing_segment":
        del packet["rows"]["U-"][UPPER]
    elif change == "unexpected_row":
        packet["rows"]["U-"]["F-B2"] = row
    elif change == "missing_end":
        del row[6:]
    elif change == "extra_component":
        row.append(0)
    elif change == "mixed_case":
        row[6:] = packet["rows"]["U+"][UPPER][6:]
    elif change == "mixed_segment":
        row[:6] = packet["rows"]["U-"][LOWER][:6]
    elif change == "mislabeled_moments":
        for k in (3, 4, 5, 9, 10, 11):
            row[k] *= 1000
    elif change == "step":
        packet["cases"]["U-"]["step"] = 0
    else:
        row[0] = False
    _blocked(_synthetic(packet))


def test_duplicate_json_case_and_nonfinite_component_are_never_interpreted():
    for blob in (
        CAPTURE.replace(b'"rows":{', b'"rows":{"U-":{},', 1),
        CAPTURE.replace(b"206.33020215582", b"NaN", 1),
    ):
        assert blob != CAPTURE
        _blocked(
            reconcile_column_end_actions_v1(
                blob, current_basis=CURRENT, expected_sha256=sha256(blob).hexdigest()
            )
        )


def test_balanced_but_wrong_pair_cannot_pass_the_frozen_source():
    packet = json.loads(CAPTURE)
    packet["rows"]["U+"][LOWER] = packet["rows"]["U-"][LOWER]
    # Statics alone cannot identify a complete, balanced pair from the wrong case.
    assert _synthetic(packet)["status"] == "RECONCILED"
    changed = json.dumps(packet, sort_keys=True, separators=(",", ":")).encode()
    _blocked(
        reconcile_column_end_actions_v1(
            changed, current_basis=CURRENT, expected_sha256=DEMO["CAPTURE_SHA256"]
        )
    )


@pytest.mark.parametrize(
    "change",
    [
        *COMPONENTS,
        "station_side",
        "source",
        "step",
        "case",
        "factors",
        "missing",
        "duplicate",
    ],
)
def test_independent_checker_refuses_changed_output(change):
    result = DEMO["review"]()
    row = next(
        r
        for r in result["rows"]
        if (r["case_id"], r["member_id"], r["end"]) == ("S+", UPPER, "j")
    )
    if change in COMPONENTS:
        row["cut"][change] = -row["cut"][change] if change != "torsion_knm" else 0.01
    elif change == "source":
        row["source"]["Fy_kN"] *= -1
    elif change == "station_side":
        row["station_side"] = "after"
    elif change == "step":
        row["step"] = 2
    elif change == "case":
        row["case_id"] = "U-"
    elif change == "factors":
        row["factors"]["roof_lateral"] = -1
    elif change == "missing":
        result["rows"].pop()
    else:
        result["rows"].append(row)
    with pytest.raises(ValueError, match="Column reference mismatch"):
        VERIFY(result)
