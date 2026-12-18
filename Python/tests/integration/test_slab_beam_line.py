# SPDX-License-Identifier: MIT
"""Physical ownership, signed cuts and refusal controls for a supplied frame."""

import json
import runpy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.design.is456 import beam
from structural_lib.services.slab_beam_line import reconcile_slab_beam_line_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/slab_beam_line.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d08_reference.py"))[
    "verify"
]
BLOB = DEMO["capture"]()
AB, BC = "L1-X-2-AB", "L1-X-2-BC"
A1 = "L1-P-A1"


def synthetic(packet):
    """Admit a separate control to test statics and ownership beyond the digest."""
    blob = json.dumps(packet, allow_nan=False).encode()
    return reconcile_slab_beam_line_v1(
        blob, current_basis=packet["basis"], expected_sha256=sha256(blob).hexdigest()
    )


def blocked(result):
    assert result["status"] == "BLOCKED" and result["issues"]
    assert result["panel_status"] == result["beam_status"] == "HOLD"
    assert not result["loads"] and not result["rows"] and not result["governing"]


def test_full_trace_matches_frozen_signed_rows_and_keeps_failures():
    review = json.loads(json.dumps(DEMO["review"](), allow_nan=False))
    match = VERIFY(review)["comparisons"]["frozen"]
    assert match["raw"] == {"count": 864, "max_abs_error": 0}
    assert match["cut"]["count"] == 216 and match["cut"]["max_abs_error"] < 1e-7
    assert match["station_mm"]["count"] == 36
    assert [v["flexure_only"] for v in review["strip"]["revisions"].values()] == [
        "PASS",
        "FAIL",
        "PASS",
    ]
    members = review["loads"]["U0"]["members"]
    assert members[AB]["panels_kn_m"] == {A1: 24, "L1-P-A2": 24}
    assert members[BC]["panels_kn_m"] == {"L1-P-B1": 24, "L1-P-B2": 24}
    assert members["L1-X-1-AB"]["panels_kn_m"] == {A1: 24}
    assert members["L1-Y-B-12"]["panels_kn_m"] == {}
    assert members[AB]["vertical_ends_kn"] == members[BC]["vertical_ends_kn"] == 262.5
    critical = review["governing"]["ultimate"]
    left, right = [
        r for r in review["rows"] if r["row_id"] in critical["vertical_shear"]
    ]
    assert [left["line_station_mm"], right["line_station_mm"]] == [4775, 5225]
    assert [left["cut"]["v2_kn"], right["cut"]["v2_kn"]] == pytest.approx(
        [-125.063972879, 125.063972879]
    )
    assert left["mu_sagging_positive_knm"] == pytest.approx(-88.028234755)
    assert all(r["other_actions"]["p_kn"] < 0 for r in review["rows"])
    assert (
        "pu_kn"
        not in beam.BeamSectionCheckRequestV1.model_json_schema()["$defs"][
            "BeamContinuousActionV1"
        ]["properties"]
    )


def test_unequal_strips_load_only_their_own_bearings_independent_of_boundary_order():
    # Separate simply supported edge pairs. The first row of bays spans 3 m.
    # A1 carries 10 kPa, so each edge gets 15 kN/m, but M = 11.25 kN.m/m.
    packet = json.loads(BLOB)
    packet["panels"][A1]["pressure_kn_m2"] = 10
    for p in packet["panels"].values():
        p["boundary"].reverse()
    packet["cases"] = {"S0": packet["cases"]["S0"]}
    packet["rows"] = {"S0": {}}
    x_loads = {
        "L1-X-1-AB": 18,
        "L1-X-1-BC": 15,
        AB: 34,
        BC: 31,
        "L1-X-3-AB": 19,
        "L1-X-3-BC": 19,
    }
    for name, m in packet["members"].items():
        for end in ("i_mm", "j_mm"):
            if m[end][1] == 0:
                m[end][1] = 1000
        weight = (
            x_loads[name] * 5
            if name in x_loads
            else 3 * (3 if name.endswith("12") else 4)
        )
        packet["rows"]["S0"][name] = [0, 0, weight / 2, 0, 0, 0] * 2
    result = synthetic(packet)
    loads = result["loads"]["S0"]
    assert loads["panels"][A1] == {
        "total_kn": 150,
        "per_edge_kn_m": 15,
        "strip_knm_m": 11.25,
    }
    assert loads["members"][AB]["panels_kn_m"] == {A1: 15, "L1-P-A2": 16}
    assert loads["members"][BC]["total_kn_m"] == 31
    peak = next(
        r for r in result["rows"] if r["member_id"] == AB and r["station"] == "sagging"
    )
    assert peak["station_mm"] == 2500 and peak["mu_sagging_positive_knm"] == 106.25


def test_alternate_force_units_preserve_every_cut_and_governing_selection():
    packet = json.loads(BLOB)
    packet["components"] = ["Fx_N", "Fy_N", "Fz_N", "Mx_Nmm", "My_Nmm", "Mz_Nmm"]
    for members in packet["rows"].values():
        for name, pair in members.items():
            members[name] = [
                v * (1000 if k % 6 < 3 else 1_000_000) for k, v in enumerate(pair)
            ]
    scaled = synthetic(packet)
    original = DEMO["review"]()
    assert (
        scaled["loads"]["U0"]["members"][AB]["source_pair"] == packet["rows"]["U0"][AB]
    )
    for x, y in zip(original["rows"], scaled["rows"], strict=True):
        assert x["cut"] == pytest.approx(y["cut"], abs=1e-9)
        assert x["station_mm"] == pytest.approx(y["station_mm"], abs=1e-7)
    for result in (original, scaled):
        selection = result["governing"]["ultimate"]["hogging"]
        assert [
            (r["case_id"], r["member_id"], r["station"])
            for r in result["rows"]
            if r["row_id"] in selection
        ] == [("U0", AB, "j_face"), ("U0", BC, "i_face")]


def coupled():
    # Exact equilibrium at L=5 m and w=35 kN/m. Nonzero out-of-plane shear,
    # bending and torsion are absent in the symmetric reference.
    packet = json.loads(BLOB)
    packet["rows"]["S0"][AB] = [11, -2, 70, 7, -50, 3, -11, 2, 105, -7, 137.5, -13]
    return packet


def test_nonzero_components_survive_at_their_actual_stations():
    rows = [
        r
        for r in synthetic(coupled())["rows"]
        if r["case_id"] == "S0" and r["member_id"] == AB
    ]
    assert rows[1]["station_mm"] == 2000
    assert rows[1]["cut"] == {
        "p_kn": 11,
        "v2_kn": 0,
        "v3_kn": 2,
        "t_knm": 7,
        "m2_knm": 7,
        "m3_knm": -20,
    }
    for r, moment in zip(rows, [3.45, 7, 12.55], strict=True):
        assert r["other_actions"] == pytest.approx(
            {"p_kn": 11, "v3_kn": 2, "t_knm": 7, "m2_knm": moment}
        )
        assert r["engineering_status"] == "NOT_EVALUATED"


@pytest.mark.parametrize("index", range(12))
def test_reversing_each_individual_component_breaks_equilibrium(index):
    packet = coupled()
    packet["rows"]["S0"][AB][index] *= -1
    result = synthetic(packet)
    blocked(result)
    assert "equilibrium" in result["issues"][0]["message"]


@pytest.mark.parametrize(
    "bad",
    [
        "extra_panel",
        "repeated_footprint",
        "duplicate_boundary",
        "foreign_edge",
        "aliased_beam",
        "line_order",
        "disconnected",
        "missing_pair",
        "missing_case",
        "missing_far_end",
        "mixed_end",
        "add_again",
        "pressure",
        "beam_weight",
        "gravity",
        "axes",
        "unit",
        "double_reaction",
        "transverse_reaction",
        "offset",
        "peak_in_column",
    ],
)
def test_cannot_release_partial_rows_or_apply_included_loads_again(bad):
    packet = json.loads(BLOB)
    panels = packet["panels"]
    span = packet["members"][AB]
    rows = packet["rows"]["U0"]
    if bad == "extra_panel":
        panels["copy"] = panels[A1]
    elif bad == "repeated_footprint":
        panels["L1-P-A2"] = panels[A1]
    elif bad == "duplicate_boundary":
        panels[A1]["boundary"][0] = AB
    elif bad == "foreign_edge":
        panels[A1]["boundary"][2] = BC
    elif bad == "aliased_beam":
        span["element_id"] = BC
    elif bad == "line_order":
        packet["line"].reverse()
    elif bad == "disconnected":
        span["j_node"] = "other"
    elif bad == "missing_pair":
        del rows["L1-X-1-AB"]
    elif bad == "missing_case":
        del packet["rows"]["U-"]
    elif bad == "missing_far_end":
        del rows[BC][6:]
    elif bad == "mixed_end":
        rows[AB][6:] = rows[BC][6:]
    elif bad == "add_again":
        packet["member_loading"] = "additional_slab_loads"
    elif bad == "pressure":
        panels[A1]["pressure_kn_m2"] *= 2
    elif bad == "beam_weight":
        packet["net_beam_kn_m"] *= 2
    elif bad == "gravity":
        packet["cases"]["U0"]["factors"]["all_gravity_including_pad"] = 1
    elif bad == "axes":
        packet["axes"] = "local_123"
    elif bad == "unit":
        packet["components"][3] = "Mx_Nmm"
    elif bad in ("double_reaction", "transverse_reaction"):
        pair = rows[AB if bad == "double_reaction" else "L1-Y-B-12"]
        # A1 at U0 already delivers 120 kN per X edge. A balanced extra
        # pair would satisfy moment equilibrium about midspan in isolation.
        pair[2] += 60
        pair[8] += 60
    elif bad == "offset":
        span["j_mm"][2] += 1
    elif bad == "peak_in_column":
        packet["support_width_x_mm"] = 4900
    blocked(synthetic(packet))


@pytest.mark.parametrize(
    "change", ["model_revision", "analysis_id", "load_revision", "source_sha256"]
)
def test_stale_revision_is_blocked(change):
    other = {
        **DEMO["CURRENT"],
        change: {"model_revision": 2, "source_sha256": "e" * 64}.get(change, "old"),
    }
    blocked(
        reconcile_slab_beam_line_v1(
            BLOB, current_basis=other, expected_sha256=DEMO["CAPTURE_SHA256"]
        )
    )


@pytest.mark.parametrize("selection", ["pair", "panel", "cage"])
def test_balanced_relabelled_source_cannot_pass_bound_capture(selection):
    packet = json.loads(BLOB)
    if selection == "pair":
        packet["rows"]["U+"][AB] = packet["rows"]["U-"][AB]
    elif selection == "panel":
        p = packet["panels"]
        p[A1], p["L1-P-B1"] = p["L1-P-B1"], p[A1]
    else:
        packet["reinforcement_revision"] = "B2"
    assert synthetic(packet)["status"] == "RECONCILED"
    changed = json.dumps(packet, sort_keys=True, separators=(",", ":")).encode()
    blocked(
        reconcile_slab_beam_line_v1(
            changed,
            current_basis=DEMO["CURRENT"],
            expected_sha256=DEMO["CAPTURE_SHA256"],
        )
    )


@pytest.mark.parametrize(
    "change",
    [
        "sign",
        "missing",
        "service",
        "sides",
        "peak",
        "edge",
        "double",
        "p2",
        "axial",
        "tie",
    ],
)
def test_independent_checker_detects_altered_report(change):
    review = DEMO["review"]()
    row = review["rows"][0]
    if change == "sign":
        row["cut"]["v2_kn"] *= -1
    elif change == "missing":
        review["rows"].pop()
    elif change == "service":
        row["design_use"] = "ultimate"
    elif change == "sides":
        row["station_side"] = "before"
    elif change == "peak":
        review["rows"][1]["station_mm"] = 2500
    elif change == "edge":
        review["layout"][A1]["bearing_edges"][1] = BC
    elif change == "double":
        review["loads"]["U0"]["members"][AB]["total_kn_m"] += 24
    elif change == "p2":
        review["strip"]["revisions"]["P2"]["flexure_only"] = "PASS"
    elif change == "axial":
        row["other_actions"] = {}
    elif change == "tie":
        review["governing"]["ultimate"]["hogging"].pop()
    with pytest.raises(ValueError, match="mismatch"):
        VERIFY(review)


def test_separate_supported_beam_control_keeps_the_real_support_shear_failure():
    # This axial-free specimen has its own reinforcement and anchorage. Never
    # substitute these data or an axial-free projection for either frame span.
    fixture = json.loads(
        (ROOT / "docs/verification/library-029-beam01-flow01.json").read_bytes()
    )
    request = fixture["cases"]["strength_failure"]["request"]
    result = beam.check_continuous(beam.load_continuous(request))
    critical = next(
        r for r in result.rows if r.action.row_id == result.governing_rows["shear"]
    )
    assert critical.action.row_id == "U2:B-RIGHT-FACE" and critical.action.vu_kn == 200
    assert critical.shear_utilization == pytest.approx(
        200 / fixture["section"]["shear_capacity_kn"]
    )
    assert critical.section_status == result.ultimate_status == "FAIL"
    assert result.serviceability_status == "HOLD"
