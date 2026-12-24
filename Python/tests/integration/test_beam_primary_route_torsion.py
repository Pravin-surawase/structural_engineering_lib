"""Focused contract tests for primary-route beam torsion integration."""

from dataclasses import asdict

import pytest

from structural_lib.services.api import design_beam_is456


@pytest.fixture
def ordinary_beam() -> dict[str, float | str]:
    return {
        "units": "IS456",
        "mu_knm": 150.0,
        "vu_kn": 75.0,
        "b_mm": 300.0,
        "D_mm": 500.0,
        "d_mm": 457.0,
        "fck_nmm2": 25.0,
        "fy_nmm2": 500.0,
        "d_dash_mm": 43.0,
        "torsion_corner_bar_centres_mm": (214.0, 414.0),
    }


def test_zero_torsion_preserves_primary_service_result(
    ordinary_beam: dict[str, float | str],
) -> None:
    implicit_zero = design_beam_is456(**ordinary_beam)
    explicit_zero = design_beam_is456(**ordinary_beam, tu_knm=0.0)

    assert asdict(explicit_zero) == asdict(implicit_zero)
    assert explicit_zero.flexure.Ast_required == pytest.approx(865.8813122374237)
    assert explicit_zero.shear.tau_v == pytest.approx(0.5470459518599562)
    assert explicit_zero.torsion is None
    assert explicit_zero.Me_knm is None
    assert explicit_zero.Ve_kn is None


def test_safe_torsion_drives_primary_equivalent_action_design(
    ordinary_beam: dict[str, float | str],
) -> None:
    zero = design_beam_is456(**ordinary_beam)
    result = design_beam_is456(
        **ordinary_beam,
        tu_knm=10.0,
        cover_mm=25.0,
        stirrup_dia_mm=8.0,
    )

    assert result.is_ok is True
    assert result.torsion is not None
    assert result.Me_knm == pytest.approx(165.68627450980392)
    assert result.Ve_kn == pytest.approx(128.33333333333334)
    assert result.flexure.Ast_required > zero.flexure.Ast_required
    assert result.shear.tau_v == pytest.approx(result.Ve_kn * 1000 / (300.0 * 457.0))
    assert result.torsion.Asv_total > 0
    assert result.torsion.Al_torsion > 0
    assert result.torsion.requires_closed_stirrups is True
    assert result.torsion.clause_refs["Ve"] == "IS 456 Cl 41.3.1"
    assert "torsion" in result.utilizations


def test_unsafe_torsion_fails_combined_primary_result() -> None:
    result = design_beam_is456(
        units="IS456",
        mu_knm=300.0,
        vu_kn=200.0,
        tu_knm=100.0,
        b_mm=200.0,
        D_mm=400.0,
        d_mm=350.0,
        fck_nmm2=20.0,
        fy_nmm2=500.0,
        d_dash_mm=50.0,
        cover_mm=40.0,
        torsion_corner_bar_centres_mm=(84.0, 284.0),
        stirrup_dia_mm=8.0,
    )

    assert result.is_ok is False
    assert result.torsion is not None
    assert result.torsion.is_safe is False
    assert any(item.startswith("torsion (") for item in result.failed_checks)
    assert any(error.code == "E_TORSION_001" for error in result.torsion.errors)
    assert result.torsion.clause_refs["tau_ve"] == "IS 456 Cl 41.3.1"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"fck_nmm2": 50.0}, "fck_nmm2 from 15 to 40"),
        ({"fy_nmm2": 550.0}, "fy_nmm2 <= 500"),
        ({"cover_mm": None}, "cover_mm is required"),
    ],
)
def test_primary_torsion_fails_closed_outside_documented_scope(
    ordinary_beam: dict[str, float | str],
    overrides: dict[str, float | None],
    message: str,
) -> None:
    inputs = {**ordinary_beam, "tu_knm": 10.0, "cover_mm": 25.0, **overrides}

    with pytest.raises(ValueError, match=message):
        design_beam_is456(**inputs)


def test_service_contract_returns_existing_serviceability_results(
    ordinary_beam: dict[str, float | str],
) -> None:
    result = design_beam_is456(
        **ordinary_beam,
        deflection_params={
            "span_mm": 5000.0,
            "d_mm": 457.0,
            "support_condition": "simply_supported",
        },
        crack_width_params={
            "exposure_class": "moderate",
            "acr_mm": 40.0,
            "cmin_mm": 25.0,
            "h_mm": 500.0,
            "x_mm": 150.0,
            "fs_service_nmm2": 180.0,
            "epsilon_m": 0.0009,
        },
    )

    assert result.deflection is not None
    assert result.deflection.is_ok is True
    assert result.deflection.computed["ld_ratio"] == pytest.approx(5000 / 457)
    assert result.crack_width is not None
    assert result.crack_width.is_ok is True
    assert result.crack_width.computed["wcr_mm"] == pytest.approx(0.09947368421052633)


# SE8A / F04. Independent M25 equilibrium at fy/1.15, then Table 19 interpolation.
# 300 x 500, 32 mm clear cover, Ø20 corner bars, single layer on both faces.
@pytest.mark.parametrize(
    "dia,fy,link_fy,legs,m,v,t,tc,pitch",
    [
        (8, 500, None, 2, 195, 210, 0.5, 0.6144721953173848, 125),
        (8, 500, 415, 2, 195, 210, 0.5, 0.6144721953173848, 125),
        (6, 415, None, 2, 120, 130, 0, 0.5232713655078676, 150),
        (6, 415, 250, 2, 160, 130, 0.5, 0.5974540346246902, 75),
        (6, 500, None, 2, 195, 250, 5, 0.6234109175564346, 0),
        (8, 500, 250, 4, 160, 210, 0, 0.5563207593261467, 125),
        (8, 500, 415, 4, 160, 210, 0, 0.5563207593261467, 225),
    ],
)
def test_se8a_pitch_matches_physical_link(dia, fy, link_fy, legs, m, v, t, tc, pitch):
    from math import pi

    from structural_lib.services._report_projection import project_beam_report
    from structural_lib.services.project_beam import EffectiveDepthBasisV1

    result = design_beam_is456(
        units="IS456",
        b_mm=300,
        D_mm=500,
        d_mm=None,
        effective_depth_basis=EffectiveDepthBasisV1(
            clear_cover_mm=32, stirrup_diameter_mm=dia, tension_bar_diameter_mm=20
        ),
        fck_nmm2=25,
        fy_nmm2=fy,
        fy_transverse_nmm2=link_fy,
        stirrup_legs=legs,
        mu_knm=m,
        vu_kn=v,
        tu_knm=t,
        d_dash_mm=42 + dia,
        cover_mm=32,
        torsion_corner_bar_centres_mm=(216 - 2 * dia, 416 - 2 * dia) if t else None,
    )
    links = result.shear.stirrups
    assert links is not None
    assert result.design_inputs["asv_mm2"] == pytest.approx(legs * pi * dia**2 / 4)
    assert links.area_mm2 == result.design_inputs["asv_mm2"]
    assert links.diameter_mm == dia and links.legs == legs
    assert links.fy_nmm2 == (link_fy or fy)
    assert links.shear_fy_nmm2 == min(link_fy or fy, 415)
    assert result.shear.tau_c == pytest.approx(tc, abs=1e-10)
    assert result.shear.spacing == links.spacing_mm == pitch
    assert result.is_ok is bool(pitch)
    reported = project_beam_report(result)["results"]["shear"]
    assert reported["spacing"] == pitch
    assert reported["stirrups"] == asdict(links)
    if t:
        assert result.torsion.stirrup_spacing == pitch
        assert result.torsion.is_safe is bool(pitch)
        direct = (t * 1e6 / (216 - 2 * dia) + v * 1000 / 2.5) / (
            (416 - 2 * dia) * 0.87 * (link_fy or fy)
        )
        assert links.required_rate_mm2_per_mm >= direct - 1e-12
        assert links.torsion_limit_mm is not None
    if pitch:
        d = 458 - dia
        resistance = tc * 300 * d / 1000 + 0.87 * min(
            415, link_fy or fy
        ) * legs * pi * dia**2 * d / (4000 * pitch)
        assert links.shear_capacity_kn == pytest.approx(resistance)
        assert resistance >= v + 1.6 * t / 0.3
        assert links.provided_rate_mm2_per_mm >= links.required_rate_mm2_per_mm
    else:
        assert links.provided_rate_mm2_per_mm is None
        assert (
            links.shear_capacity_kn is None and reported["proposed_link_basis"] is None
        )
        assert "SHEAR_SPACING_NOT_CONSTRUCTIBLE" in {
            e.code for e in result.shear.errors
        }


def test_se8a_grade_limits_and_standalone_equivalent_shear():
    from math import pi

    from structural_lib.services.api import design_torsion

    a = design_torsion(
        tu_knm=0.5,
        vu_kn=210,
        mu_knm=195,
        b=300,
        D=500,
        d=450,
        fck=25,
        fy=500,
        cover=32,
        stirrup_dia=8,
        pt=0.9083750814499351,
        corner_bar_centres_mm=(200, 400),
        d_opposite_mm=450,
    )
    assert a.is_safe and a.stirrup_spacing == 125
    assert a.stirrups.shear_limit_mm == pytest.approx(125.903846786)
    assert a.stirrups.torsion_limit_mm == pytest.approx(151.69138167)
    assert a.stirrups.geometric_limit_mm == 164
    assert a.Asv_total == pytest.approx(0.79847413308627)
    assert 32 * pi / 150 < a.Asv_total <= 32 * pi / 125


@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("sv", [75, 100])
def test_exact_shear_boundary_and_small_increase(sign, sv):
    from math import pi

    from structural_lib.codes.is456.beam.shear import design_shear

    # M25 at 1%. Fe250, two Ø6 legs. No shear enhancement.
    v = 0.64 * 300 * 450 / 1000 + 0.87 * 250 * 18 * pi * 450 / sv / 1000

    def check(delta):
        return design_shear(sign * (v + delta), 300, 450, 25, 250, 18 * pi, 1.0)

    assert check(0).spacing == sv
    assert check(-1e-6).spacing == sv
    assert check(1e-6).spacing == (0 if sv == 75 else 75)
    assert check(1e-6).is_safe is (sv != 75)


def test_typed_beam_inherits_the_link_used_for_depth():
    from math import pi

    from structural_lib.core.inputs import (
        BeamGeometryInput,
        BeamInput,
        DetailingConfigInput,
        LoadsInput,
        MaterialsInput,
    )
    from structural_lib.services.api import design_from_input

    beam = BeamInput(
        beam_id="B",
        story="L1",
        geometry=BeamGeometryInput(b_mm=300, D_mm=500, span_mm=5000, stirrup_dia_mm=6),
        materials=MaterialsInput(fck_nmm2=25, fy_nmm2=415),
        loads=LoadsInput(mu_knm=120, vu_kn=130),
    )
    data = beam.to_dict()
    del data["detailing_config"]
    for item in (beam, BeamInput.from_dict(data)):
        link = design_from_input(item, include_detailing=False).cases[0].shear.stirrups
        assert link.area_mm2 == 18 * pi
    beam.detailing_config = DetailingConfigInput(stirrup_dia_mm=8)
    with pytest.raises(ValueError, match="same stirrup diameter"):
        design_from_input(beam)


def test_historical_two_leg_label_cannot_override_the_physical_area(ordinary_beam):
    from math import pi

    result = design_beam_is456(**ordinary_beam, stirrup_dia_mm=8, asv_mm2=100)
    assert result.shear.stirrups.area_mm2 == result.design_inputs["asv_mm2"] == 32 * pi
    assert (
        design_beam_is456(**ordinary_beam, asv_mm2=100).shear.stirrups.area_mm2 == 100
    )


def test_reject_conflicting_physical_inputs_and_negative_torsion(ordinary_beam):
    for overrides, field in [
        ({"stirrup_dia_mm": 6, "asv_mm2": 100}, "asv_mm2"),
        ({"stirrup_legs": True}, "stirrup_legs"),
        ({"stirrup_legs": 4, "tu_knm": 10, "cover_mm": 25}, "two-legged"),
        ({"tu_knm": -10}, "tu_knm"),
    ]:
        with pytest.raises(ValueError, match=field):
            design_beam_is456(**ordinary_beam, **overrides)
