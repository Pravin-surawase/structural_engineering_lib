"""Actual bars and links govern engineering acceptance and checked outputs."""

from dataclasses import replace

import pytest

from structural_lib import api
from structural_lib.core.errors import InputContractError
from structural_lib.design.is456 import beam
from structural_lib.services import bbs, beam_api, dxf_export
from structural_lib.services.beam_pipeline import design_single_beam
from tests.unit.test_beam_supplied_check_v2 import (
    _check,
    _matched_payload,
    _signed_section,
)


def _request(*, moment=150, face="BOTTOM", legs=2, shear=60, wide=False):
    options = beam.BeamDetailingOptionsV1(
        standard=beam.DetailingStandard.IS456,
        clear_cover_mm=40,
        tension_bar_diameter_mm=20 if wide else 25,
        compression_bar_diameter_mm=16 if wide else 12,
        nominal_top_steel_ratio=0.25,
        stirrup_diameter_mm=8,
        stirrup_legs=legs,
        stirrup_spacing_support_mm=150,
        stirrup_spacing_mid_mm=150,
    )
    return beam.input(
        member_id="B1",
        story="GF",
        case_id="ULS",
        span_mm=5000,
        b_mm=300 if wide else 250,
        D_mm=550 if wide else 500,
        d_mm=492 if wide else 439.5,
        d_dash_mm=56 if wide else 54,
        fck_nmm2=25,
        fy_nmm2=500,
        mu_knm=moment,
        vu_kn=shear,
        primary_tension_face=face,
        asv_mm2=options.asv_mm2,
        detailing=options,
    )


@pytest.mark.parametrize("face", ["BOTTOM", "TOP"])
@pytest.mark.parametrize("moment,count,status", [(150, 2, "PASS"), (160, 3, "FAIL")])
def test_generated_supplied_and_signed_checks_agree_on_the_same_bars(
    face, moment, count, status
):
    request = _request(moment=moment, face=face)
    combined = beam.design_and_detail(request)
    assert combined.design.is_ok
    assert beam.detail(combined.design) == combined.detailing
    layout = combined.detailing.detailing
    bottom = face == "BOTTOM"
    tension = layout.bottom_bars if bottom else layout.top_bars
    assert all((bar.diameter, bar.count) == (25, count) for bar in tension)
    payload = _matched_payload(25, face)
    payload["section"]["b_mm"] = 250
    payload["actions"]["mu_knm"] = moment
    payload["reinforcement"]["tension"]["bars_per_layer"] = [count]
    payload["reinforcement"]["compression_or_hanger"]["bars_per_layer"] = [3]
    supplied = _check(payload)
    signed = _signed_section(
        moment if bottom else -moment,
        [
            (
                face.lower(),
                1,
                25,
                439.5 if bottom else 60.5,
                (60.5, 189.5) if count == 2 else (60.5, 125, 189.5),
            ),
            (
                "top" if bottom else "bottom",
                1,
                12,
                54 if bottom else 446,
                (54, 125, 196),
            ),
        ],
        width_mm=250,
    )
    physical = supplied.longitudinal.checks["physical_flexure"]
    assert physical["status"] == signed.ultimate_status == status
    assert supplied.status == (status if bottom else "HOLD")
    assert combined.envelope.overall_status == status
    rows = combined.to_dict()["detailing"]["physical_flexure"]
    assert [row["zone"] for row in rows] == ["start", "mid", "end"]
    for row in rows:
        assert row["status"] == status
        assert row["signed_moment_knm"] == physical["signed_moment_knm"]
        assert row["tension_face"] == face.lower()
        assert row["method_revision_id"] == physical["method_revision_id"]
        for key in (
            "capacity_knm",
            "equilibrium_moment_knm",
            "equilibrium_neutral_axis_depth_mm",
            "limiting_neutral_axis_depth_mm",
        ):
            assert row[key] == pytest.approx(
                signed.flexural_sections[face.lower()].outputs[key]
            )
    if status == "PASS":
        assert combined.is_ok and layout.is_valid
        assert len(beam.bbs(combined).items) == 9
        if bottom:
            # 1,214 mm development gives raw zone cuts of 3,814 and 5,428 mm.
            schedule = beam.bbs(combined)
            assert [item.cut_length_mm for item in schedule.items] == (
                [3820, 5430, 3820] * 2 + [1310] * 3
            )
            # 2 x 25, 3 x 12 and 35 links at 7,850 kg/m³, rounded once.
            assert schedule.total_weight_kg == 153.63
    else:
        assert not combined.is_ok and not layout.is_valid
        assert {issue.code for issue in combined.issues} == {"FLEXURE.OVER_REINFORCED"}
        for row in rows:
            assert row["over_reinforced"]
            assert (
                row["moment_pass"] is row["capacity_knm"] is row["utilization"] is None
            )
        for source in (combined, combined.detailing):
            with pytest.raises(InputContractError):
                beam.bbs(source)
        with pytest.raises(InputContractError):
            api.compute_bbs(layout)
        with pytest.raises(InputContractError):
            dxf_export.generate_beam_schedule_table([layout])


def test_partial_geometry_keeps_the_known_failure_and_holds_the_schedule(monkeypatch):
    generate = beam_api.detail_beam_is456

    def unresolved_middle(**kwargs):
        layout = generate(**kwargs)
        layout.top_bars[1] = replace(layout.top_bars[1], layers=2)
        return layout

    monkeypatch.setattr(beam_api, "detail_beam_is456", unresolved_middle)
    result = beam.design_and_detail(_request(moment=160))
    assert result.engineering_status == "FAIL"
    assert result.envelope.overall_status == "HOLD"
    assert {issue.code for issue in result.issues} == {
        "FLEXURE.OVER_REINFORCED",
        "DETAILING_EFFECTIVE_DEPTH_UNVERIFIED",
    }
    with pytest.raises(InputContractError):
        beam.bbs(result)


def test_compatibility_pipeline_and_saved_design_select_the_fourth_bar():
    params = {
        "units": "IS456",
        "beam_id": "B1",
        "story": "GF",
        "span_mm": 5000,
        "b_mm": 450,
        "D_mm": 350,
        "d_mm": 294,
        "cover_mm": 40,
        "d_dash_mm": 56,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "mu_knm": 70,
        "vu_kn": 40,
        "stirrup_spacing_mid_mm": 100,
    }
    legacy = api.design_and_detail_beam_is456(**params, stirrup_spacing_support_mm=100)
    assert legacy.design.is_ok and legacy.is_ok
    params.update(stirrup_spacing_start_mm=100, stirrup_spacing_end_mm=100)
    pipeline = design_single_beam(**params)
    assert pipeline.is_ok and pipeline.detailing.is_valid
    assert pipeline.result_envelope["overall_status"] == "PASS"
    assert all(
        row["count"] == 4 and row["diameter"] == 16
        for row in pipeline.detailing.bottom_bars
    )
    strength = design_single_beam(**params, include_detailing=False)
    assert strength.is_ok
    regenerated = api.compute_detailing(
        {"beams": [strength.to_dict()]}, config={"stirrup_spacing_mm": 100}
    )[0]
    for layout in (regenerated, legacy.detailing):
        assert layout.is_valid
        assert all((row.count, row.diameter) == (2, 12) for row in layout.top_bars)
        schedule = [
            item for item in api.compute_bbs(layout).items if item.location == "bottom"
        ]
        assert [(item.no_of_bars, item.diameter_mm) for item in schedule] == [
            (4, 16)
        ] * 3


@pytest.mark.parametrize(
    "count,capacity,status",
    [(3, 69.9485549586, "FAIL"), (4, 90.7323549187, "PASS")],
)
def test_original_three_bar_layout_remains_short_of_resistance(count, capacity, status):
    # Independent axial balance including 2 x 12 at 54 mm on the opposite face.
    payload = _matched_payload(16)
    payload["section"].update(b_mm=450, D_mm=350)
    payload["actions"].update(mu_knm=70, vu_kn=40)
    payload["reinforcement"]["stirrup_spacing_mm"] = 100
    payload["reinforcement"]["tension"]["bars_per_layer"] = [count]
    result = _check(payload)
    checks = result.longitudinal.checks
    assert checks["tension_area"]["required_mm2"] == pytest.approx(603.4699822906)
    assert checks["physical_flexure"]["capacity_knm"] == pytest.approx(capacity)
    assert checks["physical_flexure"]["status"] == result.status == status


@pytest.mark.parametrize("legs", [3, 4, 6])
def test_leg_area_cannot_supply_a_cut_length_or_drawing(legs, tmp_path):
    ordinary = beam.design_and_detail(_request(wide=True, shear=80))
    multi = beam.design_and_detail(_request(wide=True, shear=80, legs=legs))
    assert ordinary.is_ok and multi.is_ok
    # 971 mm development gives raw zone cuts of 3,571 and 4,942 mm.
    schedule = beam.bbs(ordinary)
    assert [item.cut_length_mm for item in schedule.items] == (
        [3580, 4950, 3580] * 2 + [1510] * 3
    )
    # 3 x 20, 2 x 16 and 35 links at 7,850 kg/m³, rounded once.
    assert schedule.total_weight_kg == 148.68
    assert all(link.legs == legs for link in multi.detailing.detailing.stirrups)
    target = tmp_path / "beam.dxf"
    for action in (
        lambda: beam.bbs(multi),
        lambda: beam.bbs(multi.detailing),
        lambda: api.compute_bbs(multi),
        lambda: bbs.generate_bbs_from_detailing(multi.detailing.detailing),
        lambda: api.compute_dxf(multi, target),
    ):
        with pytest.raises(InputContractError) as error:
            action()
        assert {issue.code for issue in error.value.issues} == {"STIRRUP_PATH_REQUIRED"}
    assert not target.exists()


def test_shear_design_can_use_four_legs_even_when_the_schedule_is_unresolved():
    with pytest.raises(InputContractError) as error:
        beam.design_and_detail(_request(wide=True, shear=220))
    assert error.value.issues[0].code == "DETAILING_SHEAR_SPACING_EXCEEDED"
    result = beam.design_and_detail(_request(wide=True, shear=220, legs=4))
    assert result.is_ok
    with pytest.raises(InputContractError) as error:
        beam.bbs(result)
    assert error.value.issues[0].code == "STIRRUP_PATH_REQUIRED"


@pytest.mark.parametrize("edit", ["bars", "legs"])
def test_edit_after_acceptance_requires_reverification_even_for_raw_bbs(edit):
    result = beam.design_and_detail(_request())
    layout = result.detailing.detailing
    if edit == "bars":
        layout.bottom_bars[1].count += 1
    else:
        layout.stirrups[1].legs = 4
    assert not result.is_ok
    assert result.to_dict()["envelope"]["overall_status"] == "STALE"
    with pytest.raises(InputContractError):
        beam.bbs(result)
    with pytest.raises(InputContractError) as error:
        api.compute_bbs(layout)
    assert error.value.issues[0].code == "DETAILING_LAYOUT_STALE"
