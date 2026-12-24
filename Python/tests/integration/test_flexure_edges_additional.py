import pytest

from structural_lib import flexure


def _has_error_with_message_containing(errors, text: str) -> bool:
    """Check if any error message contains the given text (case-insensitive)."""
    return any(text.lower() in e.message.lower() for e in errors)


def _get_all_error_messages(errors) -> str:
    """Combine all error messages into one string for checking."""
    return " ".join(e.message for e in errors)


def test_design_singly_reinforced_applies_minimum_steel_message():
    b, d, d_total = 230, 450, 500
    fck, fy = 25, 500

    res = flexure.design_singly_reinforced(b, d, d_total, mu_knm=1.0, fck=fck, fy=fy)
    assert res.is_safe is True
    assert res.ast_required > 0
    assert _has_error_with_message_containing(res.errors, "Minimum")


def test_calculate_ast_required_returns_minus_one_when_over_reinforced():
    b, d = 230, 450
    fck, fy = 20, 415
    mu_lim = flexure.calculate_mu_lim(b, d, fck, fy)

    ast = flexure.calculate_ast_required(b, d, mu_lim * 1.01, fck, fy)
    assert ast == -1.0


def test_calculate_ast_required_at_mu_lim_is_finite():
    # Regression guard: avoid math-domain errors near the limit.
    b, d = 230, 450
    fck, fy = 20, 415
    mu_lim = flexure.calculate_mu_lim(b, d, fck, fy)

    ast = flexure.calculate_ast_required(b, d, mu_lim, fck, fy)
    assert ast > 0
    assert ast != float("inf")


def test_design_doubly_reinforced_invalid_geometry_guard():
    # Force denom <= 0 by setting d' ~= xu_max so strain_sc ~ 0 => fsc <= fcc.
    b, d, d_total = 230, 450, 500
    fck, fy = 25, 415

    mu_lim = flexure.calculate_mu_lim(b, d, fck, fy)
    mu = mu_lim * 1.5

    xu_max = flexure.materials.get_xu_max_d(fy) * d
    d_dash_bad = xu_max  # makes strain_sc = 0

    res = flexure.design_doubly_reinforced(b, d, d_dash_bad, d_total, mu, fck, fy)
    assert res.is_safe is False
    assert res.ast_required == 0.0
    # Error is now in errors list, check for d_dash related message
    assert len(res.errors) > 0
    assert _has_error_with_message_containing(res.errors, "d'")


def test_design_doubly_reinforced_invalid_when_d_dash_exceeds_d():
    b, d, d_total = 230, 450, 500
    fck, fy = 25, 415

    mu_lim = flexure.calculate_mu_lim(b, d, fck, fy)
    mu = mu_lim * 1.5

    res = flexure.design_doubly_reinforced(
        b, d, d_dash=d + 10.0, d_total=d_total, mu_knm=mu, fck=fck, fy=fy
    )
    assert res.is_safe is False
    # Error is now in errors list, check for d_dash related message
    assert len(res.errors) > 0
    assert _has_error_with_message_containing(res.errors, "d'")


def test_design_doubly_reinforced_flags_when_total_ast_exceeds_max():
    # Pick a small section so the 4% bD limit is low and easy to exceed.
    b, d, d_total = 80, 200, 220
    fck, fy = 20, 415

    mu_lim = flexure.calculate_mu_lim(b, d, fck, fy)
    # Increase demand until we deterministically hit the max-steel check.
    res = None
    for factor in [3.0, 5.0, 7.0, 10.0, 15.0, 20.0, 30.0]:
        res = flexure.design_doubly_reinforced(
            b=b,
            d=d,
            d_dash=25.0,
            d_total=d_total,
            mu_knm=mu_lim * factor,
            fck=fck,
            fy=fy,
        )
        # Check errors list for max-related messages
        if res.is_safe is False and _has_error_with_message_containing(
            res.errors, "max"
        ):
            break

    assert res is not None
    assert res.is_safe is False
    assert _has_error_with_message_containing(res.errors, "max")


def test_design_in_flange_uses_web_for_minimum_reinforcement():
    bw, bf = 300, 900
    d, Df, d_total = 450, 100, 500
    fck, fy = 25, 500

    mu = 10.0  # small => NA in flange

    flanged = flexure.design_flanged_beam(
        bw=bw,
        bf=bf,
        d=d,
        Df=Df,
        d_total=d_total,
        mu_knm=mu,
        fck=fck,
        fy=fy,
    )
    rect = flexure.design_singly_reinforced(
        b=bf, d=d, d_total=d_total, mu_knm=mu, fck=fck, fy=fy
    )

    assert flanged.section_type == rect.section_type
    assert flanged.ast_required == pytest.approx(0.85 * bw * d / fy)
    assert rect.ast_required == pytest.approx(0.85 * bf * d / fy)
    assert flanged.xu == pytest.approx(
        flanged.ast_required * fy / 1.15 / (0.36 * fck * bf)
    )


def test_calculate_mu_lim_flanged_clamps_yf_to_df_near_boundary():
    # Choose d slightly below 5*Df so Df/d > 0.2, and set parameters so yf would exceed Df before clamping.
    bw, bf = 300, 900
    d, Df = 490, 100
    fck, fy = 25, 415

    mu_lim_t = flexure.calculate_mu_lim_flanged(
        bw=bw, bf=bf, d=d, Df=Df, fck=fck, fy=fy
    )
    assert mu_lim_t > 0


def test_design_flanged_beam_bisection_breaks_on_exact_target():
    # Craft a target Mu exactly equal to moment at the first bisection mid-point.
    bw, bf = 300, 900
    d, Df, d_total = 450, 120, 500
    fck, fy = 25, 415

    # Ensure we land in the singly-reinforced T-beam branch: mu_capacity_at_df < Mu <= mu_lim_t
    xu_max = flexure.materials.get_xu_max_d(fy) * d
    low = Df
    high = xu_max
    mid = (low + high) / 2.0

    # Independently form the G-2.3 ordinary state at the selected depth.
    if (Df / mid) <= 0.43:
        yf_val = Df
    else:
        yf_val = 0.15 * mid + 0.65 * Df
        if yf_val > Df:
            yf_val = Df

    c_web = 0.36 * fck * bw * mid
    m_web = c_web * (d - 0.42 * mid)
    c_flange_val = 0.45 * fck * (bf - bw) * yf_val
    m_flange = c_flange_val * (d - yf_val / 2.0)
    mu_target_knm = (m_web + m_flange) / 1000000.0

    # Nudge if needed to avoid the NA-in-flange path.
    mu_capacity_at_df_knm = (0.36 * fck * bf * Df * (d - 0.42 * Df)) / 1000000.0
    if mu_target_knm <= mu_capacity_at_df_knm:
        mu_target_knm = mu_capacity_at_df_knm * 1.05

    mu_lim_t = flexure.calculate_mu_lim_flanged(
        bw=bw, bf=bf, d=d, Df=Df, fck=fck, fy=fy
    )
    assert mu_target_knm < mu_lim_t

    res = flexure.design_flanged_beam(
        bw=bw,
        bf=bf,
        d=d,
        Df=Df,
        d_total=d_total,
        mu_knm=mu_target_knm,
        fck=fck,
        fy=fy,
    )

    # The supported depth must satisfy demand, irrespective of root algorithm.
    assert res.xu == pytest.approx(mid)


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), -float("inf")])
def test_rectangular_flexure_rejects_nonfinite_input_before_calculation(bad_value):
    from structural_lib.services.excel_bridge import IS456_AstRequired

    section = {"b": 300, "d": 450, "fck": 25, "fy": 500}
    for name in section:
        with pytest.raises(ValueError, match=rf"{name} must be a finite real number"):
            flexure.calculate_mu_lim(**{**section, name: bad_value})
    with pytest.raises(ValueError, match="mu_knm must be a finite real number"):
        flexure.calculate_ast_required(**section, mu_knm=bad_value)
    assert IS456_AstRequired(300, 450, bad_value, 25, 500).startswith("Error:")

    for field in ("mu_knm", "d_dash"):
        inputs = {**section, "d_total": 500, "mu_knm": 300, "d_dash": 50}
        result = flexure.design_doubly_reinforced(**{**inputs, field: bad_value})
        assert result.is_safe is False
        assert result.Ast_required == result.Asc_required == 0.0
        assert [(issue.code, issue.field) for issue in result.errors] == [
            ("E_INPUT_017", field)
        ]


def test_finite_rectangular_flexure_keeps_signed_moment_symmetry():
    section = {"b": 300, "d": 450, "fck": 25, "fy": 500}
    for moment in (-120, 120):
        assert flexure.calculate_ast_required(
            **section, mu_knm=moment
        ) == pytest.approx(683.2176592509271)
    for moment in (-300, 300):
        result = flexure.design_doubly_reinforced(
            **section, d_dash=50, d_total=500, mu_knm=moment
        )
        assert result.is_safe and result.Ast_required > 0 and result.Asc_required > 0
