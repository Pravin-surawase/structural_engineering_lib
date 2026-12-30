"""F04. Independent checks of the original 1,980 ideal rectangular proposals."""

import math
from collections import Counter
from itertools import product

import pytest

from structural_lib import beam as section
from structural_lib.codes.is456.beam.flexure import (
    calculate_mu_lim,
    design_doubly_reinforced,
    design_flanged_beam,
    design_singly_reinforced,
)
from structural_lib.codes.is456.common.supplied_flexure import (
    OppositeLayer,
    check_supplied_layer,
)
from structural_lib.design import summarize
from structural_lib.design.is456 import beam


def _net_compression(x, cover, fc, fy):
    """Independent Fig 23 segment interpolation and Fig 21 displacement."""
    e = 0.0035 * (x - cover) / x
    assert e > 0
    plateau = fy * 20 / 23
    if fy == 250:
        steel = min(200000 * e, plateau)
    else:
        points = [(0, 0)]
        for percent, offset in (
            (80, 0),
            (85, 1),
            (90, 3),
            (95, 7),
            (97.5, 10),
            (100, 20),
        ):
            stress = percent * plateau / 100
            points.append((offset / 10000 + stress / 200000, stress))
        steel = plateau
        for (e0, s0), (e1, s1) in zip(points, points[1:], strict=False):
            if e <= e1:
                steel = ((e1 - e) * s0 + (e - e0) * s1) / (e1 - e0)
                break
    displaced = fc * 67 / 150 * (1 - max(0, 1 - 500 * e) ** 2)
    return steel - displaced


def test_all_archived_demands_balance_about_the_compression_face():
    geometries = (
        (230, 400, 350),
        (250, 500, 450),
        (300, 500, 450),
        (300, 600, 540),
        (400, 750, 680),
    )
    depths = (40, 50, 65)
    grades = {250: 0.53, 415: 0.48, 500: 0.46}
    fractions = (0, 0.05, 0.2, 0.5, 0.9, 0.99, 0.995, 1, 1.01, 1.2, 1.5)
    counts = Counter()
    for (b, h, d), dp, fc, fy, fraction in product(
        geometries, depths, (20, 25, 30, 40), grades, fractions
    ):
        # Retain the original demand, even when the strain limit moves.
        old_x = grades[fy] * d
        m = fraction * (0.36 * fc * b * old_x * (d - 0.42 * old_x) / 1e6)
        xmax = min(old_x, d * 805 / (1265 + fy))
        limit = 0.36 * fc * b * xmax * (d - 0.42 * xmax) / 1e6
        double = m > limit + 1e-10
        res = design_doubly_reinforced(b, d, dp, h, m, fc, fy)
        assert res == design_doubly_reinforced(b, d, dp, h, -m, fc, fy)
        assert res.xu_max == pytest.approx(xmax, abs=1e-9)
        assert res.Mu_lim == pytest.approx(limit, abs=1e-9)
        at, ac, x = res.Ast_required, res.Asc_required, res.xu
        assert (ac > 0) == double
        assert at >= 0.85 * b * d / fy
        assert 0.0035 * (d - x) / x >= 0.002 + fy / 230000 - 1e-14
        assert x <= xmax + 1e-9
        if double:
            assert x == pytest.approx(xmax, abs=1e-9)
        net = ac * _net_compression(x, dp, fc, fy) if ac else 0
        tension = at * fy * 20 / 23
        concrete = 0.36 * fc * b * x
        assert abs(tension - net - concrete) < 1e-6
        moment = (tension * d - net * dp - concrete * 0.42 * x) / 1e6
        if at == 0.85 * b * d / fy:
            assert moment >= m
        else:
            assert moment == pytest.approx(m, abs=1e-9)
        acceptable = max(at, ac) <= 0.04 * b * h
        assert res.is_safe == acceptable
        if not acceptable:
            assert "E_FLEXURE_003" in {error.code for error in res.errors}
            assert res.area_mm2 is None
        counts["rejected" if not acceptable else "double" if double else "single"] += 1
        supplied = check_supplied_layer(
            width_mm=b,
            d_mm=d,
            area_mm2=at,
            moment_kn_m=-m,
            fck_n_per_mm2=fc,
            fy_n_per_mm2=fy,
            opposite=OppositeLayer(ac, dp) if ac else None,
        )
        assert supplied.strain_passed and supplied.moment_passed
        assert supplied.neutral_axis_mm == pytest.approx(x, abs=1e-8)
        assert supplied.equilibrium_moment_kn_m == pytest.approx(moment, abs=1e-8)
    assert counts == {"single": 1260, "double": 705, "rejected": 15}


@pytest.mark.parametrize("fy", [250, 415, 450, 500, 550])
def test_both_sides_of_the_governing_depth(fy):
    tabulated = {250: 0.53, 415: 0.48, 500: 0.46}.get(fy, 700 / (1100 + 0.87 * fy))
    x = 450 * min(tabulated, 805 / (1265 + fy))
    m = 0.36 * 25 * 300 * x * (450 - 0.42 * x) / 1e6
    for change in (-1e-7, 0, 1e-7):
        demand = m + change
        single = design_singly_reinforced(300, 450, 500, demand, 25, fy)
        both = design_doubly_reinforced(300, 450, 50, 500, demand, 25, fy)
        assert both.is_safe and (both.Asc_required > 0) == (change > 0)
        if change <= 0:
            assert single == both
        else:
            assert not single.is_safe and single.errors[0].code == "E_FLEXURE_001"


def test_singly_only_request_cannot_claim_capacity_or_credit_an_unusable_row():
    m = 202.0
    assert 201.599193598 < m < calculate_mu_lim(300, 450, 25, 500)
    result = beam.required_steel(
        width_mm=300,
        depth_mm=500,
        effective_depth_mm=450,
        fck_nmm2=25,
        fy_nmm2=500,
        moment_magnitude_knm=m,
    )
    assert not result.is_safe and result.area_mm2 is None
    assert not summarize(result).eligible
    # d'=206 mm was below the rounded 207 mm axis but lies in tension here.
    rejected = design_doubly_reinforced(300, 450, 206, 500, m, 25, 500)
    assert not rejected.is_safe
    assert rejected.errors[0].code == "E_FLEXURE_004"
    assert rejected.Asc_required == 0
    assert design_doubly_reinforced(300, 450, 50, 500, m, 25, 500).Asc_required > 0


@pytest.mark.parametrize("face", [section.Face.BOTTOM, section.Face.TOP])
@pytest.mark.parametrize(
    "n,phi,opposite,x,moment,over,status",
    [
        (4, 20, False, 202.357014724, 199.428331053, False, "fail"),
        (3, 25, False, 232.137611112, 220.938352362, True, "fail"),
        (3, 25, True, 178.835241053, 243.983217038, False, "pass"),
    ],
)
def test_placed_bars_can_miss_moment_or_strain_despite_feasible_sizing(
    face, n, phi, opposite, x, moment, over, status
):
    # F04 independent steel interpolation and axial solve at fixed coordinates.
    # For the strain failure the equilibrium moment is diagnostic only.
    assert design_singly_reinforced(300, 450, 500, 201, 25, 500).is_safe
    bottom = face is section.Face.BOTTOM
    bars = tuple(
        section.BarPosition(
            f"T{i}", phi, 50 + i * 200 / (n - 1), 450 if bottom else 50, face
        )
        for i in range(n)
    )
    if opposite:
        other = section.Face.TOP if bottom else section.Face.BOTTOM
        bars += tuple(
            section.BarPosition(f"C{i}", 16, i, 50 if bottom else 450, other)
            for i in (50, 250)
        )
    request = section.FlexuralCapacityRequest(
        "F04", section.SectionKind.RECTANGULAR, 300, 500, 25, 500, bars, face
    )
    response = section.flexural_capacity(request).outputs
    assert response["over_reinforced"] is over
    assert response["equilibrium_neutral_axis_depth_mm"] == pytest.approx(x, abs=1e-8)
    assert response["equilibrium_moment_knm"] == pytest.approx(moment, abs=1e-8)
    if over:
        assert response["capacity_knm"] is None
    else:
        assert response["capacity_knm"] == response["equilibrium_moment_knm"]
    assert abs(response["force_residual_n"]) < 1e-6
    decision = section.check_flexure(
        section.FlexureCheckRequest(
            request, 201 if bottom else None, None if bottom else -201
        )
    )
    assert decision.engineering == status
    (checked,) = decision.outputs["checks"]
    if over:
        assert checked["utilization"] is checked["moment_pass"] is None
        assert checked["failure_codes"] == ["FLEXURE.OVER_REINFORCED"]
    else:
        assert checked["moment_pass"] is (moment >= 201)
        assert checked["utilization"] == pytest.approx(201 / moment)


@pytest.mark.parametrize("delta", [-1e-7, 0, 1e-7])
def test_flange_edge_selects_the_correct_lever_arm_even_at_force_equality(delta):
    # Four 20 mm bars. Choose bf to put x at, just below or just above Df.
    a = 400 * math.pi
    force = a * 415 * 20 / 23
    df = 60.0
    bf = force / (9 * df) * (1 + delta)
    if delta >= 0:
        x = df / (1 + delta)
        moment = force * (450 - 0.42 * x)
    else:
        x = (force - 11.25 * (bf - 300) * 0.65 * df) / (
            2700 + 11.25 * (bf - 300) * 0.15
        )
        yf = 0.15 * x + 0.65 * df
        moment = force * 450 - 2700 * x * 0.42 * x - (force - 2700 * x) * yf / 2
    m = moment / 1e6
    proposal = design_flanged_beam(300, bf, 450, df, 500, m, 25, 415)
    assert proposal.is_safe
    assert proposal.Ast_required == pytest.approx(a, abs=1e-8)
    assert proposal.xu == pytest.approx(x, abs=1e-9)
    bars = tuple(
        section.BarPosition(str(i), 20, 30 + 60 * i, 450, section.Face.BOTTOM)
        for i in range(4)
    )
    request = section.FlexuralCapacityRequest(
        "F04",
        section.SectionKind.T_BEAM,
        300,
        500,
        25,
        415,
        bars,
        section.Face.BOTTOM,
        bf,
        df,
    )
    assert section.flexural_capacity(request).outputs["capacity_knm"] == pytest.approx(
        m, abs=1e-9
    )
    for increment, status in [(0, "pass"), (1e-4, "fail")]:
        decision = section.check_flexure(
            section.FlexureCheckRequest(request, m + increment, None)
        )
        assert decision.engineering == status


@pytest.mark.parametrize("factor", [1 - 1e-8, 1, 1 + 1e-8])
def test_exact_area_ceiling_is_inclusive_after_inversion(factor):
    maximum = 0.04 * 300 * 550
    t = maximum * factor * 250 / 1.15
    m = t * (500 - 0.42 * t / (0.36 * 80 * 300)) / 1e6
    res = design_singly_reinforced(300, 500, 550, m, 80, 250)
    assert res.is_safe == (factor <= 1)
    assert res.Ast_required == pytest.approx(maximum * factor, abs=1e-8)
    if factor == 1:
        assert res.Ast_required == res.Ast_max


def test_flange_hand_ceiling_requires_a_real_solution_before_adding_steel():
    # Fe250 near the Df/x=0.43 switch. The G-2.2 cap is smaller than
    # the full flange moment at x=238.5. Invert the actual full-flange
    # equation for the first case. The second cap lies in the gap.
    df = 102.3165
    m = 317.06324751765874
    res = design_flanged_beam(300, 500, 450, df, 500, m, 25, 250)
    assert res.is_safe and res.Asc_required == 0
    assert res.xu == pytest.approx(238.4584830422233, abs=1e-9)
    assert res.Ast_required == pytest.approx(4020.630134384413, abs=1e-8)
    extra = design_flanged_beam(300, 500, 450, df, 500, m + 10, 25, 250)
    assert extra.is_safe and extra.xu == res.xu
    assert extra.Asc_required * (250 / 1.15 - 0.67 * 25 / 1.5) * 400 == pytest.approx(
        1e7, abs=1e-6
    )
    gap = design_flanged_beam(300, 500, 450, 102.543075, 500, 327, 25, 250)
    assert not gap.is_safe and gap.errors[0].code == "E_FLEXURE_005"
