# SPDX-License-Identifier: MIT
"""Directional demand, source binding, reversal and incomplete connected traces."""

from __future__ import annotations

import json
import runpy
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.codes.is456.footing.contact import transfer_to_pad
from structural_lib.codes.is456.footing.fixed_pad import (
    FixedPadSection,
    check_fixed_mesh,
    check_fixed_pad,
    straight_transfer_trial,
)
from structural_lib.codes.is456.footing.one_way_shear import (
    footing_one_way_shear,
    footing_one_way_shear_directions,
)
from structural_lib.services.fixed_pad import review_fixed_pad_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/connected_pad.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d12_reference.py"))[
    "verify"
]

PAD = FixedPadSection(2400, 500, 450, 500, 25, 500, 60, 16, 150)
PU = 573.127562960487


def contact(p=PAD, force=(0, 0, PU, 0, 0, 0), dx=0):
    return transfer_to_pad(
        reaction=force,
        joint_mm=(dx, 0, 0),
        underside_mm=(0, 0, -p.thickness_mm),
        x_mm=p.side_mm,
        y_mm=p.side_mm,
        thickness_mm=p.thickness_mm,
        density_kn_m3=25,
        overburden_kpa=0,
        gravity_factor=1.5,
    )


def test_d04_reproducer_and_both_actual_sections():
    shared = {
        "Pu_kN": PU,
        "L_mm": 2400,
        "B_mm": 2400,
        "a_mm": 450,
        "b_mm": 500,
        "fck": 25,
    }
    # D04 retried the common-depth envelope at Y's depth and still got X.
    legacy = [footing_one_way_shear(**shared, d_mm=d) for d in (432, 416)]
    assert [v.governing_direction for v in legacy] == ["L", "L"]
    assert legacy[1].Vu_kN == pytest.approx(133.49096153954676)
    pair = footing_one_way_shear_directions(**shared, d_L_mm=432, d_B_mm=416)
    assert pair.along_length.Vu_kN == pytest.approx(54.02921296658757 * 2.4)
    assert pair.along_breadth.Vu_kN == pytest.approx(53.13370114946182 * 2.4)
    assert pair.governing.governing_direction == "B" and pair.governing.d_mm == 416
    actual = check_fixed_pad(PAD, contact())
    assert actual["governing_shear"] == ["Y"]
    assert actual["punching"]["maximum_mpa"] == pytest.approx(
        0.3231923642896683, abs=1e-10
    )
    assert actual["punching"]["depth_mm"] == 424


def test_breadth_failure_remains_visible_and_transposes_with_rectangular_pad():
    # 2 by 3 m, 140 kPa. 300 mm effective depth in Y. 1.05 m shear length.
    a = {
        "Pu_kN": 840,
        "L_mm": 2000,
        "B_mm": 3000,
        "a_mm": 500,
        "b_mm": 300,
        "fck": 25,
        "d_L_mm": 400,
        "d_B_mm": 300,
    }
    first = footing_one_way_shear_directions(**a)
    assert first.along_length.is_safe
    assert first.along_breadth.Vu_kN == pytest.approx(294)
    assert first.governing.tau_v_nmm2 == pytest.approx(0.49)
    assert not first.governing.is_safe and first.governing.governing_direction == "B"
    second = footing_one_way_shear_directions(
        Pu_kN=840,
        L_mm=3000,
        B_mm=2000,
        a_mm=300,
        b_mm=500,
        fck=25,
        d_L_mm=300,
        d_B_mm=400,
    )
    assert second.governing.governing_direction == "L"
    assert second.along_length.Vu_kN == first.along_breadth.Vu_kN
    assert second.along_breadth.Vu_kN == first.along_length.Vu_kN


def test_actual_steel_and_missing_punching_perimeter():
    p = replace(PAD, column_x_mm=2100)
    r = check_fixed_pad(p, contact(p))
    assert r["punching"]["status"] == r["status"] == "HOLD"
    assert "maximum_mpa" not in r["punching"]
    assert r["axes"]["X"]["sides"]["+"]["shear_kn_m"] == 0
    weak = replace(PAD, diameter_mm=8, pitch_mm=300)
    bad = check_fixed_pad(weak, contact(weak))
    assert bad["status"] == "FAIL" and "X+.flexure" in bad["failed"]
    heavy = check_fixed_pad(PAD, contact(force=(0, 0, 3000, 0, 0, 0)))
    assert "punching" in heavy["failed"] and "Y-.shear" in heavy["failed"]


@pytest.mark.parametrize(
    "force,offset",
    [
        ((0, 0, PU, 0, 270, 0), 0),  # contact lost
        ((0, 0, PU, 0, PU * 0.41, 0), 0),  # gross contact, local net uplift
        ((0, 0, PU, 0, 0, 1), 0),
        ((0, 0, PU, 0, 0, 0), 10),
        ((0, 0, -1, 0, 0, 0), 0),
    ],
)
def test_no_axial_fallback_or_clipping(force, offset):
    r = check_fixed_pad(PAD, contact(force=force, dx=offset))
    assert r["status"] == "HOLD" and "axes" not in r


def test_reverse_one_axis_preserve_orthogonal_cut_and_do_not_approve_punching():
    plus, minus = [
        check_fixed_pad(PAD, contact(force=(0, 0, PU, 16, m, 0))) for m in (-30, 30)
    ]
    assert plus["axes"]["X"]["sides"]["+"] == minus["axes"]["X"]["sides"]["-"]
    assert plus["axes"]["Y"] == minus["axes"]["Y"]
    assert plus["punching"]["critical_corners"] == ["+X +Y"]
    assert minus["punching"]["critical_corners"] == ["-X +Y"]
    assert minus["punching"]["maximum_mpa"] > minus["punching"]["direct_mpa"]
    assert plus["status"] == plus["punching"]["status"] == "HOLD"
    failed = check_fixed_pad(PAD, contact(force=(0, 0, 3000, 0, 30, 0)))
    assert failed["status"] == "FAIL" and "punching" in failed["failed"]


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def test_independent_cases_and_connected_trace(report):
    comparison = VERIFY(report)
    assert comparison["structural"]["count"] == 96
    assert comparison["connected"]["count"] == 90
    assert comparison["incomplete"] == "BLOCKED"


@pytest.mark.parametrize(
    "problem", ["twice", "stale", "clip", "dowel", "omission", "mask"]
)
def test_reference_rejects_false_success(report, problem):
    wrong = deepcopy(report)
    pad = wrong["pad"]
    axes = pad["cases"]["U0"]["strength"]["axes"]
    if problem == "twice":
        axes["Y"] = axes["X"]
    elif problem == "stale":
        pad["cases"]["U+"]["reaction_id"] = pad["cases"]["U-"]["reaction_id"]
    elif problem == "clip":
        punch = pad["cases"]["U+"]["strength"]["punching"]
        punch["corners_mpa"] = [punch["direct_mpa"]] * 4
    elif problem == "dowel":
        pad["straight_dowel_trial"]["status"] = "PASS"
    elif problem == "omission":
        wrong["missing_upper_column"]["status"] = "TRACED"
    else:
        wrong["complete"]["panels"]["P2"] = "PASS"
    with pytest.raises(ValueError, match="D12"):
        VERIFY(wrong)


def rerun(change_request=None, change_mesh=None, repin=True):
    capture = DEMO["D07"]
    request = json.loads(DEMO["D11"]["request"]())
    if change_request:
        change_request(request)
    encoded = DEMO["D11"]["encode"](request)
    digest = sha256(encoded).hexdigest()
    layout = json.loads(DEMO["mesh"]())
    layout["request_sha256"] = digest
    if change_mesh:
        change_mesh(layout)
    steel = DEMO["D11"]["encode"](layout)
    return review_fixed_pad_v1(
        capture["capture"](),
        current_basis=DEMO["CURRENT"],
        expected_column_sha256=capture["CAPTURE_SHA256"],
        request=encoded,
        expected_request_sha256=digest,
        mesh=steel,
        expected_mesh_sha256=(
            sha256(steel).hexdigest() if repin else DEMO["MESH_SHA256"]
        ),
    )


@pytest.mark.parametrize(
    "change",
    [
        {"unit_id": "OTHER"},
        {"revision": "F2"},
        {"request_sha256": "0" * 64},
        {"layout": "Y_LOWER"},
        {"diameter_mm": 0},
        {"pitch_mm": 10},
    ],
)
def test_unbound_or_incompatible_mesh_is_blocked(change):
    out = rerun(change_mesh=lambda m: m.update(change))
    assert out["status"] == "BLOCKED" and not out["cases"] and out["issues"]


def test_unpinned_revision_missing_soil_and_wrong_geometry():
    assert (
        rerun(change_mesh=lambda m: m.update(pitch_mm=180), repin=False)["status"]
        == "BLOCKED"
    )
    assert rerun(lambda r: r["foundation"].update(x_mm=2600))["status"] == "BLOCKED"
    missing = rerun(lambda r: r["foundation"].update(soil=None))
    assert missing["transfer"]["pair"]["status"] == "HOLD"
    assert all(
        case["strength"]["reasons"] == ["NO_SOIL_BASIS"]
        for case in missing["cases"].values()
    )


def test_inadequate_mesh_and_service_failure_survive_trial_hold():
    r = rerun(
        lambda r: r["foundation"]["soil"].update(limit_kpa=80),
        lambda m: m.update(diameter_mm=8, pitch_mm=300),
    )
    assert r["foundation_status"] == "HOLD"
    assert {"S+.service", "S-.service", "mesh.MINIMUM_STEEL", "U0.Y+.flexure"}.issubset(
        r["failed"]
    )
    assert r["cases"]["U0"]["strength"]["status"] == "FAIL"
    assert r["straight_dowel_trial"]["status"] == "FAIL"


def test_dowel_count_and_real_straight_length():
    r = straight_transfer_trial(PAD, bar_count=3, diameter_mm=16)
    assert "COUNT_OR_AREA" in r["failed"]
    short = check_fixed_mesh(replace(PAD, side_mm=1800))
    assert {"X_ANCHORAGE", "Y_ANCHORAGE"}.issubset(short["failed"])


def test_connection_requires_untouched_end_components_and_current_basis(report):
    line = DEMO["D08"]["review"]()
    columns = DEMO["D09"]["review"]()
    joint = DEMO["D10"]["review"]()
    line["loads"]["U+"]["members"]["L1-Y-B-12"]["source_pair"][7] *= -1
    broken = DEMO["connect"](line, columns, joint, report["pad"])
    assert broken["status"] == "BLOCKED" and "L1-Y-B-12" in broken["issues"][0]
    columns["C1"]["basis"] = {}
    broken = DEMO["connect"](line, columns, joint, report["pad"])
    assert broken["status"] == "BLOCKED" and "C1" in broken["issues"][0]


@pytest.mark.parametrize(
    "h,load,failed", [(520, 1525, {"X", "Y"}), (565, 1825, {"X"}), (550, 1500, set())]
)
def test_fixed_pad_checks_both_full_width_sides_at_each_cut(h, load, failed):
    p = FixedPadSection(2400, h, 450, 500, 25, 500, 50, 12, 120)
    r = check_fixed_pad(p, contact(p, (0, 0, load, 0, 0, 0)))
    assert check_fixed_mesh(p)["geometric_screen"] == "PASS"
    assert r["status"] == ("FAIL" if failed else "PASS")
    for axis, depth, projection in (("X", h - 56, 975), ("Y", h - 68, 950)):
        a = r["axes"][axis]
        assert a["continuation_beyond_cut_mm"] == projection - depth - 50
        assert a["credited_pt_percent"] == 0 < a["pt_percent"]
        for section in a["sides"].values():
            assert section["shear_ratio"] == pytest.approx(
                load / 5760 * (projection / depth - 1) / 0.29
            )
            assert section["shear"] == ("FAIL" if axis in failed else "PASS")
    assert r["punching"]["status"] == "PASS"


def test_table_19_credit_changes_at_exact_continuation_limit():
    # X projection 975 mm, nominal end cover 50. Equal 462.5 mm runs.
    for delta in (-1e-6, 0, 1e-6):
        p = FixedPadSection(2400, 518.5 + delta, 450, 500, 25, 500, 50, 12, 120)
        a = check_fixed_pad(p, contact(p, (0, 0, 1550, 0, 0, 0)))["axes"]["X"]
        assert a["credited_pt_percent"] == (0 if delta > 0 else a["pt_percent"])
        assert (a["tau_c_mpa"] > 0.29) is (delta <= 0)


def test_direct_punching_threshold_and_incomplete_perimeter():
    from structural_lib.codes.is456.footing.punching_shear import footing_punching_shear

    # 2 m square, 500 x 500 column, d=500. 75% of P crosses 4 m perimeter.
    for delta in (-1e-6, 1e-6):
        result = footing_punching_shear(
            2500 / 0.75 + delta, 2000, 2000, 500, 500, 500, 25
        )
        assert result.is_safe is (delta < 0)
        assert result.tau_c_nmm2 == 1.25
    edge = footing_punching_shear(1000, 2000, 1000, 500, 500, 500, 25)
    assert not edge.is_applicable and not edge.is_safe
