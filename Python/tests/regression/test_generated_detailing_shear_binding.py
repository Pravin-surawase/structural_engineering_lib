"""Generated stirrups must bind to the accepted shear-design basis."""

import math

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.design.is456 import beam
from structural_lib.services.api import compute_bbs, design_and_detail_beam_is456
from structural_lib.services.beam_pipeline import design_single_beam

_ASV_2L8 = 2 * math.pi * 8**2 / 4


def _canonical_request(*, spacing_mm: float) -> beam.BeamDesignInputV1:
    options = beam.BeamDetailingOptionsV1(
        standard=beam.DetailingStandard.IS456,
        clear_cover_mm=40,
        tension_bar_diameter_mm=16,
        compression_bar_diameter_mm=12,
        nominal_top_steel_ratio=0.25,
        stirrup_diameter_mm=8,
        stirrup_legs=2,
        stirrup_spacing_support_mm=spacing_mm,
        stirrup_spacing_mid_mm=spacing_mm,
    )
    return beam.input(
        member_id="B-SHEAR",
        story="GF",
        case_id="ULS-1",
        span_mm=5000,
        b_mm=300,
        D_mm=500,
        d_mm=444,
        d_dash_mm=54,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=150,
        vu_kn=200,
        asv_mm2=options.asv_mm2,
        detailing=options,
    )


def _compatibility_params(*, asv_mm2: float, stirrup_dia_mm: float, spacing_mm: float):
    return {
        "units": "IS456",
        "beam_id": "B-SHEAR",
        "story": "GF",
        "span_mm": 5000,
        "b_mm": 300,
        "D_mm": 500,
        "d_mm": 446 if stirrup_dia_mm == 6 else 444,
        "d_dash_mm": 50,
        "cover_mm": 40,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "mu_knm": 150,
        "vu_kn": 200,
        "asv_mm2": asv_mm2,
        "stirrup_dia_mm": stirrup_dia_mm,
        "stirrup_spacing_support_mm": spacing_mm,
        "stirrup_spacing_mid_mm": spacing_mm,
    }


def _joint_result(
    route: str, *, asv_mm2: float, stirrup_dia_mm: float, spacing_mm: float
):
    if route == "canonical":
        return beam.design_and_detail(
            _canonical_request(spacing_mm=spacing_mm),
            detailing_standard=beam.DetailingStandard.IS456,
        )
    params = _compatibility_params(
        asv_mm2=asv_mm2,
        stirrup_dia_mm=stirrup_dia_mm,
        spacing_mm=spacing_mm,
    )
    if route == "compatibility":
        return design_and_detail_beam_is456(**params)
    pipeline_params = {
        **params,
        "stirrup_spacing_start_mm": params["stirrup_spacing_support_mm"],
        "stirrup_spacing_end_mm": params["stirrup_spacing_mid_mm"],
    }
    pipeline_params.pop("stirrup_spacing_support_mm")
    return design_single_beam(**pipeline_params)


@pytest.mark.parametrize("route", ["canonical", "compatibility", "pipeline"])
def test_joint_producers_reject_overspaced_generated_stirrups(route: str):
    with pytest.raises(InputContractError) as error:
        _joint_result(
            route,
            asv_mm2=_ASV_2L8,
            stirrup_dia_mm=8,
            spacing_mm=300,
        )

    issues = error.value.issues
    assert {issue.code for issue in issues} == {"DETAILING_SHEAR_SPACING_EXCEEDED"}
    assert {issue.path for issue in issues} == {
        "detailing.stirrups[0].spacing_mm",
        "detailing.stirrups[1].spacing_mm",
        "detailing.stirrups[2].spacing_mm",
    }
    assert all(
        issue.constraint == "spacing_mm must not exceed 125 mm" for issue in issues
    )


@pytest.mark.parametrize("route", ["compatibility", "pipeline"])
def test_joint_producers_allow_conservative_default_asv(route: str):
    result = _joint_result(
        route,
        asv_mm2=100.0,
        stirrup_dia_mm=8,
        spacing_mm=125,
    )

    assert result.is_ok


@pytest.mark.parametrize("route", ["canonical", "compatibility", "pipeline"])
def test_coherent_generated_stirrups_reach_passing_joint_result(route: str):
    result = _joint_result(
        route,
        asv_mm2=_ASV_2L8,
        stirrup_dia_mm=8,
        spacing_mm=125,
    )

    assert result.is_ok
    if route == "canonical":
        assert len(beam.bbs(result).items) == 9
    elif route == "compatibility":
        assert len(compute_bbs(result).items) == 9
    else:
        assert result.detailing.stirrups[0]["callout"] == "2L-8φ@125"


def test_compatibility_rejects_underarea_even_with_closer_spacing():
    with pytest.raises(InputContractError) as error:
        _joint_result(
            "compatibility",
            asv_mm2=100.0,
            stirrup_dia_mm=6,
            spacing_mm=75,
        )

    # Even 75 mm is insufficient for the actual 2L6 at 200 kN.
    assert {issue.code for issue in error.value.issues} == {
        "DETAILING_SHEAR_AREA_MISMATCH",
        "DETAILING_SHEAR_SPACING_EXCEEDED",
    }
    issues = [
        issue
        for issue in error.value.issues
        if issue.code == "DETAILING_SHEAR_AREA_MISMATCH"
    ]
    assert {issue.path for issue in issues} == {
        "detailing.stirrups[0].area_mm2",
        "detailing.stirrups[1].area_mm2",
        "detailing.stirrups[2].area_mm2",
    }
    assert all("Rerun strength design" in (issue.suggestion or "") for issue in issues)


def test_minimum_area_still_binds_if_the_physical_pitch_alone_works():
    params = _compatibility_params(asv_mm2=100, stirrup_dia_mm=6, spacing_mm=75)
    with pytest.raises(InputContractError) as error:
        design_and_detail_beam_is456(**(params | {"vu_kn": 160}))
    assert {issue.code for issue in error.value.issues} == {
        "DETAILING_SHEAR_AREA_MISMATCH"
    }


def test_compatibility_rejects_original_underarea_overspacing_reproducer():
    with pytest.raises(InputContractError) as error:
        _joint_result(
            "compatibility",
            asv_mm2=2 * _ASV_2L8,
            stirrup_dia_mm=6,
            spacing_mm=300,
        )

    assert {issue.code for issue in error.value.issues} == {
        "DETAILING_SHEAR_AREA_MISMATCH",
        "DETAILING_SHEAR_SPACING_EXCEEDED",
    }


@pytest.mark.parametrize("face", ["TOP", "BOTTOM"])
@pytest.mark.parametrize("basis", [{"pt_percent": 3.0}, {"ast_mm2_for_shear": 3996}])
def test_generated_tension_bars_must_supply_the_concrete_shear_basis(face, basis):
    payload = _canonical_request(spacing_mm=200).model_dump(mode="python")
    payload["actions"]["primary_tension_face"] = face
    payload["calculation_basis"].update(basis)
    request = beam.load(payload)
    assert beam.design(request).is_ok

    with pytest.raises(InputContractError) as error:
        beam.design_and_detail(request)

    assert {issue.code for issue in error.value.issues} == {
        "DETAILING_SHEAR_LONGITUDINAL_AREA_MISMATCH"
    }
    selected_face = "top_bars" if face == "TOP" else "bottom_bars"
    assert {issue.path for issue in error.value.issues} == {
        f"detailing.{selected_face}[{i}].area_mm2" for i in range(3)
    }


def test_pipeline_preserves_longitudinal_shear_basis_through_generation():
    params = _compatibility_params(asv_mm2=_ASV_2L8, stirrup_dia_mm=8, spacing_mm=200)
    params.pop("stirrup_spacing_support_mm")
    with pytest.raises(InputContractError) as error:
        design_single_beam(
            **params,
            pt_percent=3.0,
            stirrup_spacing_start_mm=200,
            stirrup_spacing_end_mm=200,
        )
    assert {issue.code for issue in error.value.issues} == {
        "DETAILING_SHEAR_LONGITUDINAL_AREA_MISMATCH"
    }


def test_actual_bar_basis_and_revised_spacing_produce_a_bound_bbs():
    payload = _canonical_request(spacing_mm=125).model_dump(mode="python")
    payload["section"]["d_mm"] = 442
    payload["actions"].update(mu_knm=100, vu_kn=180)
    payload["detailing"]["tension_bar_diameter_mm"] = 20
    actual_ast_mm2 = 2 * math.pi * 20**2 / 4
    payload["calculation_basis"]["ast_mm2_for_shear"] = actual_ast_mm2
    result = beam.design_and_detail(beam.load(payload))

    # Independent Table 19 interpolation and Cl. 40.4 arithmetic for this vector.
    pt = 100 * actual_ast_mm2 / (300 * 442)
    tau_c = 0.36 + (pt - 0.25) * (0.49 - 0.36) / (0.5 - 0.25)
    spacing_limit = 0.87 * 415 * _ASV_2L8 * 442 / (180000 - tau_c * 300 * 442)
    assert 125 < spacing_limit < 150
    assert result.design.calculation.shear.tau_c == pytest.approx(tau_c)
    assert result.design.calculation.shear.spacing == 125
    assert result.is_ok and len(beam.bbs(result).items) == 9
    # The stored display area is 628, but the physical area supplies 628.3185 mm².
    assert result.detailing.detailing.bottom_bars[0].area_provided == 628
