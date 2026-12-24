"""F03 regression controls from piecewise Gauss integration and independent roots."""

from __future__ import annotations

import math

import pytest

from structural_lib.codes.is456.column.biaxial import biaxial_bending_check
from structural_lib.codes.is456.column.uniaxial import (
    _pm_envelope_point,
    design_short_column_uniaxial,
    pm_interaction_curve,
)
from structural_lib.codes.is456.common.supplied_flexure import (
    OppositeLayer,
    check_supplied_layer,
)

# mm, MPa, mm². Two equal rows at 50 and 450 mm.
_COLUMN = (300, 500, 1800, 25, 415, 3000, 50)
_NOMINAL_KN = 2304.15


@pytest.mark.parametrize("intervals", (10, 50, 200))
def test_zero_force_intercept_is_independent_of_plot_resolution(intervals):
    chart = pm_interaction_curve(300, 500, 25, 415, 3000, 50, n_points=intervals)
    # At xu=75.1484674883 mm gross concrete, near row (net) and far row
    # give 203795.486831 + 337508.860995 - 541304.347826 N.
    assert chart.Mu_0_kNm == pytest.approx(220.341022156355, abs=1e-8)
    assert chart.Pu_0_kN == _NOMINAL_KN
    assert chart.points[-1] == (_NOMINAL_KN, 0.0)
    pure = design_short_column_uniaxial(0, chart.Mu_0_kNm, *_COLUMN)
    assert pure.is_safe and pure.Pu_cap_kN == 0 and pure.Mu_cap_kNm == 220.34


def test_near_surface_neutral_axis_keeps_both_tension_forces():
    x = 5e-7
    p, m = _pm_envelope_point(x, 300, 500, 25, 415, 1500, 50)
    gross = (0.67 * 25 / 1.5) * 300 * x * 17 / 21
    assert p * 1000 == pytest.approx(gross - 3000 * 415 / 1.15, abs=1e-6)
    assert m * 1e6 == pytest.approx(gross * (250 - x * 99 / 238), abs=1e-6)


@pytest.mark.parametrize(
    "p", (_NOMINAL_KN - 0.01, _NOMINAL_KN, _NOMINAL_KN + 0.01, 2400)
)
def test_axial_ceiling_also_applies_without_bending(p):
    uni = design_short_column_uniaxial(p, 0, *_COLUMN)
    bi = biaxial_bending_check(p, 0, 0, *_COLUMN)
    assert (uni.Pu_cap_kN, uni.Mu_cap_kNm) == (_NOMINAL_KN, 0)
    assert uni.is_safe == bi.is_safe == (p <= _NOMINAL_KN)
    assert bi.Puz_kN == 2587.5
    if p > _NOMINAL_KN:
        assert math.isinf(bi.interaction_ratio)
        assert (
            "nominal"
            in bi.to_dict()["unavailable_values"]["interaction_ratio"]["reason"]
        )


def test_ceiling_retains_the_concurrent_moment_on_the_load_ray():
    # At P0 the integrated plane still resists 75.584 kN m. The design
    # ceiling cuts a ray with e=20 mm before it reaches that plane.
    result = design_short_column_uniaxial(2400, 0, *_COLUMN, l_unsupported_mm=1600)
    assert result.Mu_kNm == 48
    assert (result.Pu_cap_kN, result.Mu_cap_kNm) == (_NOMINAL_KN, 46.08)
    assert not result.is_safe
    fixed = biaxial_bending_check(_NOMINAL_KN, 75.584, 0, *_COLUMN)
    assert fixed.Mux1_kNm == 75.58
    assert not fixed.is_safe


@pytest.mark.parametrize("share", (1, 0.6))
@pytest.mark.parametrize("factor", (0.99999, 1.0, 1.00001))
def test_biaxial_decision_at_full_compression_uses_fixed_force_on_both_axes(
    share, factor
):
    # At P=5192.604 kN the two plane depths are 474.007257512 and
    # 416.775734594 mm. Alpha=2 and each layer displaces compressed concrete.
    mx = 158.78338824107468 * math.sqrt(share) * factor
    my = 139.69771608124768 * math.sqrt(1 - share) * factor
    result = biaxial_bending_check(5192.604, mx, my, 400, 450, 1800, 60, 250, 7200, 75)
    assert (result.Mux1_kNm, result.Muy1_kNm) == (158.78, 139.70)
    assert result.interaction_ratio == 1.0
    assert result.is_safe is (factor <= 1.0)


@pytest.mark.parametrize(
    ("depth", "force_n", "capacity"),
    (
        (None, 0, 57.915),
        (49, 1795.588355873, 57.901929349),
        (50, 0, 57.915),
        (51, -1813.759700599, 57.930812102),
    ),
)
def test_opposite_row_crosses_zero_without_clamping_steel_or_counting_tension_concrete(
    depth, force_n, capacity
):
    opposite = OppositeLayer(400, depth) if depth else None
    # Select the yielding tension area so the single-row solution is x=50.
    result = check_supplied_layer(
        width_mm=300,
        d_mm=450,
        area_mm2=135000 * 1.15 / 415,
        moment_kn_m=-capacity,
        fck_n_per_mm2=25,
        fy_n_per_mm2=415,
        opposite=opposite,
    )
    x = result.neutral_axis_mm
    assert abs(result.force_residual_n) < 1e-4
    assert result.equilibrium_moment_kn_m == pytest.approx(capacity, abs=1e-6)
    if opposite:
        _, _, displaced, net = opposite.response(x, 25, 415)
        assert net == pytest.approx(force_n, abs=1e-4)
        assert displaced == pytest.approx(0.26378574259 if depth == 49 else 0, abs=1e-8)
    # Moment about the top face, independent of the production lever arms.
    top = 135000 * 450 - 0.36 * 25 * 300 * x * (0.42 * x) - force_n * (depth or 0)
    assert top / 1e6 == pytest.approx(capacity, abs=1e-6)
