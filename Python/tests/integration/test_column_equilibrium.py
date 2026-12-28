"""SE9 regression witnesses for physical supports, concurrent actions and placed bars."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

import pytest

from structural_lib import api
from structural_lib.codes.is456.column.positioned_biaxial import (
    PositionedColumnBar,
    positioned_biaxial_strength,
)
from structural_lib.core.errors import DimensionError, InputContractError
from structural_lib.design.is456 import column
from structural_lib.design.is13920 import joint

ROOT = Path(__file__).resolve().parents[3]
BASE = {
    "Pu_kN": 800,
    "Mux_kNm": 120,
    "Muy_kNm": 0,
    "b_mm": 300,
    "D_mm": 450,
    "l_mm": 3000,
    "end_condition": "FIXED_FIXED",
    "fck_nmm2": 25,
    "fy_nmm2": 415,
    "Asc_mm2": 2400,
    "d_prime_mm": 50,
}


def check(**kwargs):
    return api.design_column_is456(**(BASE | kwargs))


@pytest.mark.parametrize("length", [3599, 3600, 3601])
def test_larger_signed_end_survives_short_slender_transition(length):
    res = check(
        l_mm=length,
        end_condition="HINGED_HINGED",
        M1x_kNm=120,
        M2x_kNm=-300,
        M1y_kNm=0,
        M2y_kNm=0,
    )
    assert res["classification"] == ("SHORT" if length < 3600 else "SLENDER")
    assert not res["is_safe"] and res["Mux_design_kNm"] >= 300
    assert res["result_envelope"]["engineering_status"] == "FAIL"


def test_short_stations_never_mix_peak_components_or_lose_interior_demand():
    res = check(Mux_kNm=15, Muy_kNm=10, M1x_kNm=-150, M1y_kNm=5, M2x_kNm=10, M2y_kNm=90)
    basis = res["checks"]["basis"]
    assert [(r["mx_knm"], r["my_knm"]) for r in basis["stations"]] == [
        (15, 10),
        (-150, 5),
        (10, 90),
    ]
    assert res["is_safe"] and not check(Mux_kNm=150, Muy_kNm=90)["is_safe"]
    assert basis["member_acceptance"] == "NOT_EVALUATED"
    interior = check(Mux_kNm=300, M1x_kNm=2, M2x_kNm=5)
    assert (
        not interior["is_safe"]
        and interior["checks"]["basis"]["governing_station"] == "applied"
    )
    with pytest.raises(InputContractError):
        check(Muy_kNm=20, M1x_kNm=150)


def test_single_station_owners_cannot_bypass_known_physical_length():
    args = {
        "Pu_kN": 150,
        "b_mm": 300,
        "D_mm": 450,
        "le_mm": 3000,
        "fck_nmm2": 25,
        "fy_nmm2": 415,
        "Asc_mm2": 2400,
        "d_prime_mm": 50,
        "l_unsupported_mm": 18001,
    }
    with pytest.raises(DimensionError, match="25.3.1"):
        api.biaxial_bending_check_is456(Mux_kNm=20, Muy_kNm=10, **args)
    with pytest.raises(DimensionError, match="25.3.1"):
        api.design_short_column_uniaxial_is456(Mu_kNm=20, **args)


def test_physical_length_drives_eccentricity_and_effective_length_drives_slenderness():
    args = {"l_mm": 3200, "Pu_kN": 1880, "Mux_kNm": 5, "Muy_kNm": 40}
    r = check(**args)
    assert (r["le_x_mm"], r["emin_x_mm"], r["emin_y_mm"]) == (2080, 21.4, 20)
    assert r["checks"]["biaxial"].interaction_ratio == pytest.approx(
        1.034953, abs=0.005
    )
    assert not r["is_safe"]
    with pytest.raises(InputContractError) as err:
        check(**args, l_unsupported_mm=2080)
    assert err.value.issues[0].code == "COLUMN_LENGTH_CONFLICT"
    with pytest.raises(InputContractError) as err:
        check(end_condition="FIXED_FREE", braced=True)
    assert err.value.issues[0].code == "COLUMN_RESTRAINT_CONFLICT"


@pytest.mark.parametrize(
    "width,depth,condition,limit",
    [
        (300, 400, "FIXED_FIXED", 18000),
        (250, 1000, "FIXED_FREE", 6250),
        (1000, 250, "FIXED_FREE", 6250),
    ],
)
def test_unsupported_limit_precedes_capacity_in_both_orientations(
    width, depth, condition, limit
):
    for length in (limit - 1, limit, limit + 1):
        r = check(
            Pu_kN=150,
            Mux_kNm=20,
            Muy_kNm=10,
            b_mm=width,
            D_mm=depth,
            l_mm=length,
            braced=condition == "FIXED_FIXED",
            end_condition=condition,
        )
        evidence = r["checks"]["unsupported_length"]
        assert evidence["limit_mm"] == limit
        assert evidence["is_safe"] == (length <= limit)
        if length > limit:
            assert r["governing_check"] == "unsupported_length"
            assert r["Mux_design_kNm"] is None and not r["is_safe"]
            assert "long_column" not in r["checks"]
        else:
            assert "long_column" in r["checks"]


@pytest.mark.parametrize(
    "p,x,y,contour,direct",
    [
        (1200, 200, 160, 1.182672898, 1.119616541),
        (500, 140, 140, 1.091380851, 0.903097753),
    ],
)
def test_c2_physical_perimeter_compared_to_independent_strip_equilibrium(
    p, x, y, contour, direct
):
    trial = json.loads(
        runpy.run_path(str(ROOT / "Python/examples/g1_reference/column_stack.py"))[
            "trial"
        ]("C2")
    )
    member = column.check_tied_rectangular_member(
        column.load_tied_rectangular_member(
            {
                "identity": {"family_id": "column", "case_id": "SE9-C2"},
                "materials": trial["materials"],
                "reinforcement": trial["reinforcement"],
                "geometry": {
                    "b_mm": 450,
                    "D_mm": 500,
                    "braced": True,
                    "end_condition": "HINGED_HINGED",
                    "unsupported_length_mm": 3200,
                },
                "actions": {
                    "pu_kn": p,
                    "mx_knm": x,
                    "my_knm": y,
                    "check_station_mm": 0,
                },
            }
        )
    )
    assert member.engineering_status.value == "FAIL"
    assert member.calculation["strength"]["interaction_ratio"] == pytest.approx(
        contour, abs=1e-6
    )
    # Three bars on each extreme face, one at mid-depth on each side.
    placed = tuple(
        PositionedColumnBar(str(i), a, b, 20, "C2")
        for i, (a, b) in enumerate(
            (a, b)
            for a in (60, 225, 390)
            for b in (60, 250, 440)
            if (a, b) != (225, 250)
        )
    )
    r = positioned_biaxial_strength(
        b_mm=450,
        D_mm=500,
        pu_kn=p,
        mx_knm=x,
        my_knm=y,
        unsupported_length_mm=3200,
        fck_nmm2=25,
        fy_nmm2=500,
        bars=placed,
    )
    assert r.contour_ratio == pytest.approx(contour, abs=1e-6)
    assert r.direct_ratio == pytest.approx(direct, abs=1e-6)
    assert r.governing_ratio > 1
    if p == 1200:
        screen = check(
            Pu_kN=p,
            Mux_kNm=x,
            Muy_kNm=y,
            b_mm=450,
            D_mm=500,
            l_mm=3200,
            fy_nmm2=500,
            d_prime_mm=60,
            Asc_mm2=r.steel_area_mm2,
        )
        assert (
            screen["is_safe"]
            and screen["checks"]["basis"]["placed_cage"] == "NOT_EVALUATED"
        )


@pytest.mark.parametrize(
    "name,upper,plane",
    [("duct01-interior", 2440, 2470), ("duct02-exterior", 3529, 3600)],
)
def test_joint_uses_independent_lower_cut_and_every_transfer_term(name, upper, plane):
    a = json.loads(
        (ROOT / f"docs/verification/library-030-{name}-joint.json").read_text()
    )["request"]
    if name == "duct02-exterior":
        a["schema_version"] = "ductile-exterior-joint/v1"
    a["applicability_reference"] = "SE9 declared regular non-roof specimen"
    v = a["directions"]["Y+"][0]

    def status():
        return joint.check_joint(joint.load_joint(a)).status

    v.update(upper_axial_compression_kn=upper, lower_axial_compression_kn=plane)
    assert status() == "PASS"
    for field in (
        "lower_axial_compression_kn",
        "orthogonal_downward_reaction_kn",
        "direct_nodal_downward_load_kn",
    ):
        original = v.pop(field)
        assert status() == "HOLD"
        v[field] = original
    v["orthogonal_downward_reaction_kn"] = 274.3705747723
    assert status() == "HOLD"
    v["lower_axial_compression_kn"] = plane + 274.3705747723
    assert status() == "FAIL"
    v.update(
        upper_axial_compression_kn=248.7446610364,
        lower_axial_compression_kn=565.3646725779,
        beam_on_joint_downward_shear_kn={"minus": 8, "plus": 7.2494367692},
        direct_nodal_downward_load_kn=27,
    )
    assert status() != "HOLD"
    v["direct_nodal_downward_load_kn"] = 0
    assert status() == "HOLD"


@pytest.mark.parametrize("sign", (-1, 1))
def test_slender_missing_signed_end_cannot_invent_reverse_curvature(sign):
    # At 7200 mm a missing first end used to make +70 fail and -70 pass.
    params = {
        "l_mm": 7200,
        "end_condition": "HINGED_HINGED",
        "Mux_kNm": 70,
        "M2x_kNm": 70 * sign,
    }
    with pytest.raises(InputContractError) as exc:
        check(**params)
    assert exc.value.issues[0].code == "COLUMN_END_INCOMPLETE"
    same = check(**params, M1x_kNm=70 * sign)
    reverse = check(**params, M1x_kNm=-70 * sign)
    assert not same["is_safe"] and same["Mux_design_kNm"] == 113.27
    assert reverse["is_safe"] and reverse["Mux_design_kNm"] == 71.27


@pytest.mark.parametrize("length", [3599.999, 3600, 5400])
def test_short_uniaxial_result_requires_two_short_axes(length):
    result = api.design_short_column_uniaxial_is456(
        800, 120, 300, 450, length, 25, 415, 2400, 50, length
    )
    assert result.utilization_ratio < 1
    assert result.is_safe is (length < 3600)
    assert result.classification.name == ("SHORT" if length < 3600 else "SLENDER")


def test_invalid_lengths_never_turn_into_zero_additions_or_a_valid_class():
    for value in (float("nan"), float("inf"), True):
        with pytest.raises(DimensionError):
            api.min_eccentricity_is456(value, 450)
        with pytest.raises(DimensionError):
            api.classify_column_is456(3000, value)
        # The public unit guard catches +infinity before core validation.
        expected = ValueError if value == float("inf") else DimensionError
        with pytest.raises(expected):
            api.calculate_additional_moment_is456(
                800, 300, 450, value, 3600, 25, 415, 2400, 50
            )


def test_slender_pure_bending_is_still_checked_by_the_long_route():
    res = check(l_mm=7200, end_condition="HINGED_HINGED", Pu_kN=0, Mux_kNm=20)
    assert (
        res["is_safe"] and res["checks"]["long_column"].governing_check == "uniaxial_x"
    )
