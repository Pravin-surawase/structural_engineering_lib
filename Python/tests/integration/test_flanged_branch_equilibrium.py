"""Independent known-depth Annex G branch and demand-equilibrium regressions."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from structural_lib.codes.is456.beam.flexure import (
    calculate_mu_lim_flanged,
    design_doubly_reinforced,
    design_flanged_beam,
)
from structural_lib.services.api import design_flanged_beam_is456

_REFERENCE = json.loads(
    (
        Path(__file__).resolve().parents[1]
        / "data/benchmark_vectors/flanged_branch_reference.json"
    ).read_text(encoding="utf-8")
)


def service_inputs(case):
    section = case["inputs"]
    return {
        "units": "IS456",
        "beam_type": "T",
        "moment_region": "sagging",
        "load_case_basis": "single_factored_case",
        "mu_knm": case["mu_knm"],
        "vu_kn": 0,
        "bw_mm": section["bw"],
        "D_mm": section["d_total"],
        "d_mm": section["d"],
        "span_mm": 6000,
        "flange_thickness_mm": section["Df"],
        "flange_overhang_left_mm": (section["bf"] - section["bw"]) / 2,
        "flange_overhang_right_mm": (section["bf"] - section["bw"]) / 2,
        "fck_nmm2": section["fck"],
        "fy_nmm2": section["fy"],
    }


def test_flange_limiting_capacity_rejects_negative_flange_thickness():
    with pytest.raises(ValueError, match="Df must be > 0"):
        calculate_mu_lim_flanged(bw=300, bf=800, d=500, Df=-25, fck=25, fy=500)


@pytest.mark.parametrize("case", _REFERENCE["cases"], ids=lambda c: c["id"])
def test_flange_state_matches_independent_force_and_moment(case):
    section, expected = case["inputs"], case["expected"]
    result = design_flanged_beam(**section, mu_knm=case["mu_knm"])
    web_limit = 0.04 * section["bw"] * section["d_total"]
    assert result.Ast_max == web_limit
    assert result.is_safe == (expected["Ast_required"] <= web_limit)
    if not result.is_safe:
        assert [error.code for error in result.errors] == ["E_FLEXURE_003"]
    assert result.xu == pytest.approx(expected["xu"], abs=1e-9)
    assert result.xu <= result.xu_max
    assert result.Ast_required == pytest.approx(expected["Ast_required"], abs=1e-8)
    assert result.Asc_required == 0
    assert calculate_mu_lim_flanged(
        **{k: v for k, v in section.items() if k != "d_total"}
    ) == pytest.approx(expected["hand_limit"], abs=1e-9)
    assert result.Mu_lim == pytest.approx(expected["Mu_lim"], abs=1e-9)
    if section["bf"] > section["bw"]:
        assert result.clause_refs["xu"] == (
            "IS 456 Annex G-2.1" if expected["yf"] is None else "IS 456 Annex G-2.3"
        )
    if expected["yf"] is None:
        concrete_force = 0.36 * section["fck"] * section["bf"] * result.xu
        moment = concrete_force * (section["d"] - 0.42 * result.xu)
    else:
        web = 0.36 * section["fck"] * section["bw"] * result.xu
        flange = (
            0.45 * section["fck"] * (section["bf"] - section["bw"]) * expected["yf"]
        )
        concrete_force = web + flange
        moment = web * (section["d"] - 0.42 * result.xu)
        moment += flange * (section["d"] - expected["yf"] / 2)
    assert moment == pytest.approx(case["mu_knm"] * 1e6, abs=1e-6, rel=1e-12)
    assert section["fy"] / 1.15 * result.Ast_required == pytest.approx(
        concrete_force, abs=1e-6, rel=1e-12
    )
    if section["bf"] > section["bw"]:
        service = design_flanged_beam_is456(**service_inputs(case))
        assert service.bf_effective_mm == section["bf"]
        assert service.design.flexure == result
        # A valid flexural state can exceed the separate Table 19 lookup
        # domain. Retain that consumer failure instead of clamping pt.
        independent_pt = expected["Ast_required"] * 100 / (section["bw"] * section["d"])
        if not result.is_safe:
            assert not service.is_ok
            assert any(
                check.startswith("flexure") for check in service.design.failed_checks
            )
        elif 0.15 <= independent_pt <= 3.0:
            assert service.is_ok
        else:
            assert not service.is_ok
            assert any(
                "Table 19 range" in check for check in service.design.failed_checks
            )


@pytest.mark.parametrize("case", _REFERENCE["unsupported"], ids=lambda c: c["id"])
def test_rounded_branch_gap_cannot_be_reported_as_a_converged_safe_design(case):
    assert case["gap_knm"] > 0
    result = design_flanged_beam(**case["inputs"], mu_knm=case["mu_knm"])
    assert not result.is_safe
    assert result.Ast_required == result.xu == 0
    assert [e.code for e in result.errors] == ["E_FLEXURE_005"]
    assert result.clause_refs["xu"] == "IS 456 Annex G-2.3"
    service = design_flanged_beam_is456(**service_inputs(case))
    assert not service.is_ok
    assert service.design.flexure == result
    assert any(check.startswith("flexure") for check in service.design.failed_checks)


@pytest.mark.parametrize(
    ("field", "value", "code"),
    [
        ("mu_knm", -256.49463375, "FLANGED_MOMENT_SCOPE_HOLD"),
        ("mu_knm", float("inf"), "E_INPUT_017"),
        ("mu_knm", 1e308, "E_INPUT_017"),
        ("mu_knm", 10**400, "E_INPUT_017"),
        ("Df", float("nan"), "E_INPUT_017"),
        ("fck", 81.0, "E_INPUT_018"),
        ("fy", 600.0, "E_INPUT_019"),
    ],
)
def test_flanged_design_rejects_out_of_profile_inputs(field, value, code):
    verified = next(
        case for case in _REFERENCE["cases"] if case["id"] == "anchor-xu-80"
    )
    inputs = {**verified["inputs"], "mu_knm": verified["mu_knm"]}
    inputs[field] = value

    result = design_flanged_beam(**inputs)

    assert not result.is_safe
    assert result.xu == result.Ast_required == result.Mu_lim == 0
    assert [(error.code, error.field) for error in result.errors] == [(code, field)]


@pytest.mark.parametrize("df", (216.0, 225.0, 280.0))
def test_flange_containing_the_limit_uses_rectangular_compression_with_retained_cap(df):
    # G-2.1 defines the concrete geometry; this checks reuse of the unchanged
    # rectangular compression-steel routine, not an independent steel-law oracle.
    capacity = 0.36 * 25 * 600 * 215.625 * (450 - 0.42 * 215.625) / 1e6
    moment = 1.05 * capacity
    result = design_flanged_beam(300, 600, 450, df, 500, moment, 25, 415)
    rectangular = design_doubly_reinforced(600, 450, 50, 500, moment, 25, 415)
    assert result.is_safe
    assert result.Mu_lim == pytest.approx(capacity, abs=1e-9)
    assert result.xu == result.xu_max == 215.625
    assert result.Ast_required == rectangular.Ast_required
    assert result.Asc_required == rectangular.Asc_required > 0
    assert result.Ast_max == 0.04 * 300 * 500


def test_old_limiting_gap_now_requires_an_equilibrated_opposite_row():
    case = _REFERENCE["above_supplied_limit"]
    s = case["inputs"]
    result = design_flanged_beam(**s, mu_knm=case["mu_knm"])
    assert result.is_safe and result.Asc_required > 0
    x = 450 * 805 / 1765
    assert result.xu == pytest.approx(x, abs=1e-9)
    yf = 0.15 * x + 0.65 * 90
    web = 0.36 * 25 * 230 * x
    flange = 0.45 * 25 * 770 * yf
    couple = result.Ast_required * 500 / 1.15 - web - flange
    assert couple > 0
    m = web * (450 - 0.42 * x) + flange * (450 - yf / 2) + couple * (450 - 50)
    assert m / 1e6 == pytest.approx(case["mu_knm"], abs=1e-9)


@pytest.mark.parametrize("df", [4, 20, 150, 300])
def test_flange_minimum_uses_web_but_axis_balances_the_real_compression_block(df):
    result = design_flanged_beam(300, 600, 450, df, 500, 0, 25, 415)
    assert result.is_safe
    assert result.Ast_required == result.Ast_min == 0.85 * 300 * 450 / 415
    assert result.Ast_max == 6000
    assert result.pt_provided == pytest.approx(85 / 415)
    x = result.xu
    force = 0.36 * 25 * 600 * x
    if x > df:
        yf = df if df / x <= 0.43 else 0.15 * x + 0.65 * df
        force = 0.36 * 25 * 300 * x + 0.45 * 25 * 300 * yf
    assert force == pytest.approx(result.Ast_min * 415 / 1.15, abs=1e-6)
