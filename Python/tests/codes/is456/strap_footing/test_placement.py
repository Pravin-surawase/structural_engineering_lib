"""ST2. Independent row centres and changes of resistance for M30/Fe500."""

from dataclasses import replace

import pytest

from structural_lib.codes.is456.strap_footing import (
    StrapFootingContractError,
    check_property_line_strap_footing_strength,
)

from .test_analysis import _geometry, _input
from .test_strength import _design_input, _reinforcement


def _drawn(height=890, declared=800, top=74.5):
    return _design_input(
        analysis=_input(
            geometry=_geometry(
                strap_overall_depth_mm=height, strap_effective_depth_mm=declared
            )
        ),
        reinforcement=_reinforcement(
            top_row_from_top_mm=top,
            bottom_row_from_top_mm=height - 68,
            first_side_row_from_top_mm=155,
            side_face_vertical_spacing_mm=180,
        ),
    )


def test_original_depth_and_side_stack_are_separate_failures():
    drawing = _drawn(875, 850, 72.5)
    legacy = check_property_line_strap_footing_strength(
        replace(drawing, reinforcement=_reinforcement())
    )
    assert not legacy.placement.rows_supplied
    assert legacy.placement.top_to_side_clear_mm is None
    assert legacy.placement.side_stack_height_mm == 762
    assert legacy.placement.inside_link_height_mm == 755
    assert not legacy.side_face.row_fit_is_possible
    assert not legacy.flexure.top_effective_depth_is_possible
    assert not legacy.shear.is_safe

    # At 180 pitch the cage fits. Its top d is still only 875-72.5.
    placed = check_property_line_strap_footing_strength(drawing)
    assert placed.side_face.is_safe
    assert placed.placement.last_side_row_from_top_mm == 695
    assert placed.placement.top_effective_depth_mm == 802.5
    assert placed.placement.bottom_effective_depth_mm == 807
    assert placed.flexure.top_moment_capacity_kn_m == pytest.approx(900.4812343221647)
    assert placed.flexure.top_moment_demand_kn_m == pytest.approx(916.6875)
    assert placed.shear.effective_depth_mm == 802.5
    assert not placed.shear.effective_depth_is_possible
    corrected = check_property_line_strap_footing_strength(_drawn(875, 802.5, 72.5))
    assert corrected.flexure.top_effective_depth_is_possible
    assert corrected.shear.is_safe and not corrected.flexure.top_area_is_safe
    assert corrected.disposition == placed.disposition == legacy.disposition == "FAIL"


def test_half_millimetre_movement_changes_capacity_with_unchanged_depth_ceiling():
    first = check_property_line_strap_footing_strength(_drawn())
    other = check_property_line_strap_footing_strength(_drawn(top=75))
    assert first.actions == other.actions
    assert (
        first.flexure.top_maximum_effective_depth_mm
        == other.flexure.top_maximum_effective_depth_mm
        == 817.5
    )
    assert first.shear.effective_depth_mm == 815.5
    assert other.shear.effective_depth_mm == 815
    assert first.flexure.top_moment_capacity_kn_m == pytest.approx(917.1365841247)
    assert other.flexure.top_moment_capacity_kn_m == pytest.approx(916.49599374769)
    assert (
        first.flexure.bottom_minimum_steel_mm2
        == other.flexure.bottom_minimum_steel_mm2
        == pytest.approx(698.7)
    )
    assert first.flexure.top_minimum_steel_mm2 == pytest.approx(693.175)
    assert other.flexure.top_limiting_moment_kn_m == pytest.approx(1331.16747732)
    assert other.shear.concrete_shear_capacity_kn == pytest.approx(236.42875205865)
    assert other.shear.stirrup_shear_capacity_provided_kn == pytest.approx(
        184.88634049531
    )
    assert first.disposition == "PASS" and other.disposition == "FAIL"


def test_check_actual_end_intervals_and_web_thickness():
    trial = _drawn(height=950, declared=850, top=75)
    steel = replace(
        trial.reinforcement,
        first_side_row_from_top_mm=380,
        side_face_vertical_spacing_mm=120,
    )
    result = check_property_line_strap_footing_strength(
        replace(trial, reinforcement=steel)
    )
    assert result.placement.largest_positioned_pitch_mm == 305
    assert not result.side_face.spacing_is_safe
    narrow = _geometry(strap_width_mm=245)
    result = check_property_line_strap_footing_strength(
        _design_input(analysis=_input(geometry=narrow))
    )
    assert result.side_face.maximum_vertical_spacing_mm == 245
    assert not result.side_face.spacing_is_safe


def test_missing_or_inverted_ordinates_do_not_fall_back_to_common_depth():
    with pytest.raises(StrapFootingContractError, match="all three"):
        _reinforcement(top_row_from_top_mm=75)
    with pytest.raises(StrapFootingContractError, match="above"):
        check_property_line_strap_footing_strength(_drawn(top=825))
