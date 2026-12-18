# SPDX-License-Identifier: MIT
"""Independent B2 transfer, reversed actions, physical paths and missing evidence."""

from __future__ import annotations

import json
import runpy
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
)
from structural_lib.codes.is456.footing.column_connection import (
    compression_state,
    connection_cut,
    traction_screen,
)
from structural_lib.codes.is456.footing.contact import transfer_to_pad
from structural_lib.codes.is456.footing.fixed_pad import FixedPadSection
from structural_lib.services.pad_connection import review_pad_connection_v1

ROOT = Path(__file__).resolve().parents[3]
DEMO = runpy.run_path(str(ROOT / "Python/examples/g1_reference/pad_connection.py"))
VERIFY = runpy.run_path(str(ROOT / "docs/verification/check_g1_d12d_reference.py"))[
    "verify"
]


@pytest.fixture(scope="module")
def report():
    return json.loads(json.dumps(DEMO["review"](), allow_nan=False))


def trial(**changes):
    inputs = DEMO["inputs"]()
    encoded = DEMO["encode"](dict(json.loads(inputs["detail"]), **changes))
    return review_pad_connection_v1(
        **dict(
            inputs, detail=encoded, expected_detail_sha256=sha256(encoded).hexdigest()
        )
    )


def test_iit_kharagpur_lesson_29_problem_one_compression_transfer():
    # Published continuation example p. 9. Resolve the printed 270.8 mm to
    # half the final unit. This axial stress allocation is NOT used for B2.
    stress = 0.87 * 415 * (2250 - 1440) / 2250
    ld = calculate_development_length_unrounded(
        20, 20, 415, stress_ratio=stress / 415, in_compression=True
    )
    assert abs(stress - 129.978) <= 0.0005
    assert abs(ld - 270.8) <= 0.05
    assert ld < 610 - 50 - 3 * 16


def test_independent_six_actions_and_original_failure(report):
    result = VERIFY(report)
    assert result["connection"]["count"] == 314
    assert report["connection"]["layout"]["full_stress_footing"] == "FAIL"
    assert report["connection"]["demand_development"] == "PASS"
    assert report["connection"]["connection_status"] == "HOLD"
    for k in ("U+", "U-"):
        row = report["connection"]["cases"][k]
        assert row["balance"]["maximum_mpa"] < report["prior_sensitivity"][k]
        assert row["column_shear_ratio"] == pytest.approx(0.04593052606171892)
        assert row["lateral"]["resistance"] == "HOLD"


def witness(force):
    # Square 2 m pad with a square 1 m punching perimeter. Top is 200 mm
    # above its centroid and the base is 300 mm below.
    p = FixedPadSection(2000, 500, 600, 600, 25, 500, 80, 20, 150)
    contact = transfer_to_pad(
        reaction=force,
        joint_mm=(0, 0, 0),
        underside_mm=(0, 0, -500),
        x_mm=2000,
        y_mm=2000,
        thickness_mm=500,
        density_kn_m3=25,
        overburden_kpa=0,
        gravity_factor=1,
    )
    return p, contact


def test_closed_form_orthogonal_forces_located_at_both_surfaces():
    p, t = witness((12, -16, 400, 12, -16, 0))
    assert t.required_ground_resultant == (12, -16, 450, 20, -10, 0)
    r = connection_cut(p, t, uniform_base_shear=True)
    # Uniform tangential tractions leave 3/4 outside. The inner normal
    # pressure moment is 1/16 of the total. The horizontal forces add a
    # signed 300 mm lever from the base to the cut centroid.
    assert r["cut"] == pytest.approx([9, -12, 300, 15.15, -12.075, 0])
    assert r["direct_mpa"] == pytest.approx(0.1875)
    assert r["maximum_mpa"] == pytest.approx(0.20791875)
    assert r["shear_couple_knm"] == pytest.approx([6.06, -4.83])
    assert r["flexure_couple_knm"] == pytest.approx([9.09, -7.245])
    assert r["closure_kn_knm"] == pytest.approx([0] * 6, abs=1e-12)


def test_missing_traction_blocks_even_when_horizontal_force_cancels_underside_bending():
    p, t = witness((10, 0, 400, 0, -5, 0))
    assert t.required_ground_resultant[3:5] == (0, 0)
    assert connection_cut(p, t, uniform_base_shear=False) == {
        "status": "HOLD",
        "reason": "NO_LATERAL_PATH",
    }
    r = connection_cut(p, t, uniform_base_shear=True)
    assert r["cut"][4] == pytest.approx(-2.25)
    assert r["maximum_mpa"] > r["direct_mpa"]


def test_joint_and_ground_limits_use_resultant_not_separate_components():
    p, t = witness((12, -16, 400, 12, -16, 0))
    r = connection_cut(p, t, uniform_base_shear=True)
    # Synthetic 1 MPa and 100 kPa minimum normal pressures. Either
    # horizontal component alone would be less than 0.05 at the top.
    check = traction_screen(r, 1, 100, 0.05)
    assert check["top_ratio"] == pytest.approx(1 / 18)
    assert check["base_ratio"] == pytest.approx(0.05)
    assert check["status"] == "FAIL"
    assert traction_screen(r, 1, 100, 0.06)["status"] == "PASS"
    assert traction_screen(r, 1, 100, None)["status"] == "HOLD"
    low = trial(trial_friction=0.02)
    assert low["cases"]["U+"]["lateral"]["status"] == "FAIL"
    assert "U+.lateral_trial" in low["failed"]
    assert low["demand_development"] == "PASS"
    assert trial(lateral_basis=None)["demand_development"] == "HOLD"
    high = trial(trial_friction=0.05)["cases"]["U+"]
    assert (
        high["lateral"]["status"] == "PASS" and high["lateral"]["resistance"] == "HOLD"
    )


@pytest.mark.parametrize(
    "force", [(0, 0, 400, 0, 0, 2), (0, 0, 400, 0, 180, 0), (0, 0, -20, 0, 0, 0)]
)
def test_no_credit_for_torsion_contact_loss_or_uplift(force):
    assert connection_cut(*witness(force), uniform_base_shear=True)["status"] == "HOLD"


def test_no_compression_credit_when_section_loses_compression(report):
    centres = report["connection"]["layout"]["bar_centres_xy_mm"]
    p = FixedPadSection(2400, 500, 450, 500, 25, 500, 60, 16, 150)
    for n, mx in ((400, 100), (8000, 0), (-1, 0)):
        r = compression_state(p, centres, 20, n, mx, 0)
        assert r["status"] == "HOLD" and "bar_mpa" not in r


@pytest.mark.parametrize(
    ("change", "failure"),
    [
        ({"embed_mm": 90}, "U0.development"),
        ({"embed_mm": 445}, "COVER"),
        ({"embed_mm": 420}, "MESH_CLEARANCE"),
        ({"clear_height_mm": 850}, "COLUMN_SIDE_DEVELOPMENT"),
        ({"first_hoop_mm": 95}, "TIE_ZONE"),
    ],
)
def test_development_cannot_overrule_physical_fit(change, failure):
    r = trial(**change)
    assert failure in r["failed"]
    assert r["demand_development"] == "FAIL"


@pytest.mark.parametrize(
    "field", ["column_capture", "column_trial", "mesh", "detail", "request"]
)
def test_changed_source_cannot_keep_old_approval(field):
    inputs = DEMO["inputs"]()
    inputs[field] += b" "
    r = review_pad_connection_v1(**inputs)
    assert r["status"] == "BLOCKED" and not r["cases"]


def test_no_mix_of_cage_or_lap_method_even_with_new_hash():
    for change in (
        {"column_id": "C-B2-L1-RF"},
        {"arrangement": "LAPPED"},
        {"trial_sha256": DEMO["D09"]["TRIAL_HASHES"]["C1"]},
        {"mesh_sha256": DEMO["D12"]["MESH_SHA256"]},
    ):
        assert trial(**change)["status"] == "BLOCKED"


@pytest.mark.parametrize(
    "issue",
    [
        "reaction",
        "axes",
        "scalar",
        "development",
        "cage",
        "missing",
        "trial",
        "pressure_only",
    ],
)
def test_independent_checker_rejects_wrong_physics_and_promotions(report, issue):
    r = deepcopy(report)
    c = r["connection"]
    rows = c["cases"]
    x = rows["U+"]
    if issue == "reaction":
        x["column_row_id"] = rows["U-"]["column_row_id"]
    if issue == "axes":
        x["balance"]["cut"][3:5] = reversed(x["balance"]["cut"][3:5])
    if issue == "scalar":
        x["balance"]["unbalanced_mpa"] = [0] * 4
    if issue == "development":
        x["compression"]["required_mm"] = 0
    if issue == "cage":
        c["layout"]["least_gap_mm"] = 80
    if issue == "missing":
        r["missing_lateral"]["U+"] = x["balance"]
    if issue == "trial":
        r["original_dowels"]["status"] = "PASS"
    if issue == "pressure_only":
        x["balance"]["maximum_mpa"] = r["prior_sensitivity"]["U+"]
    with pytest.raises(ValueError, match="Connection comparison"):
        VERIFY(r)
