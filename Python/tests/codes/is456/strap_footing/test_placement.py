"""ST2. Independent row centres and changes of resistance for M30/Fe500."""

import math
from dataclasses import replace

import pytest

from structural_lib.codes.is456.strap_footing import (
    StrapFootingContractError,
    check_property_line_strap_footing_strength,
)

from .test_analysis import _actions, _geometry, _input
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
    assert placed.flexure.top_moment_capacity_kn_m is None
    assert placed.flexure.top_supplied_flexure.moment_passed is None
    assert placed.flexure.top_supplied_flexure.equilibrium_moment_kn_m == pytest.approx(
        900.094988088
    )
    assert placed.flexure.top_moment_demand_kn_m == pytest.approx(916.6875)
    assert placed.shear.effective_depth_mm == 802.5
    assert not placed.shear.effective_depth_is_possible
    corrected = check_property_line_strap_footing_strength(_drawn(875, 802.5, 72.5))
    assert corrected.flexure.top_effective_depth_is_possible
    assert corrected.flexure.top_moment_capacity_kn_m == pytest.approx(900.094988088)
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
    assert first.flexure.top_moment_capacity_kn_m == pytest.approx(916.742014377)
    assert other.flexure.top_moment_capacity_kn_m == pytest.approx(916.101744135)
    assert (
        first.flexure.bottom_minimum_steel_mm2
        == other.flexure.bottom_minimum_steel_mm2
        == pytest.approx(698.7)
    )
    assert first.flexure.top_minimum_steel_mm2 == pytest.approx(693.175)
    assert other.flexure.top_limiting_moment_kn_m == pytest.approx(1322.540487579)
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


def test_st2_sweep_keeps_declared_and_revised_layouts_separate():
    for height in range(860, 951, 5):
        for d in (850, height - 72.5):
            trial = _design_input(
                analysis=_input(
                    geometry=_geometry(
                        strap_overall_depth_mm=height, strap_effective_depth_mm=d
                    )
                )
            )
            original = check_property_line_strap_footing_strength(trial)
            assert original.is_safe_within_supported_scope == (
                height >= (925 if d == 850 else 890)
            )
        placed = check_property_line_strap_footing_strength(
            _drawn(height, height - 72.5, 72.5)
        )
        assert placed.placement.top_effective_depth_mm == height - 72.5
        assert placed.placement.bottom_effective_depth_mm == height - 68
        assert placed.is_safe_within_supported_scope == (height >= 890)


def test_developed_area_and_resistance_cross_at_the_same_centroid():
    force = 6 * math.pi * 12.5**2 * 500 / 1.15
    edge = 916.6875e6 / force + 0.42 * force / (0.36 * 30 * 500)
    for d in (815.3, edge - 1e-5, edge, edge + 1e-5):
        result = check_property_line_strap_footing_strength(_drawn(top=890 - d))
        assert result.flexure.top_area_is_safe == (d >= edge)
        assert result.flexure.top_moment_capacity_is_safe == (d >= edge)
        assert result.is_safe_within_supported_scope == (d >= edge)


@pytest.mark.parametrize("length", [800, 1182.8, 1182.8125, 1183])
def test_straight_development_must_fit_in_the_covered_pad(length):
    # Keep areas at 6 and 8 m². At 180 kPa, R1=1080 and R2=1440 kN.
    analysis = _input(
        geometry=_geometry(
            interior_footing_length_mm=length, interior_footing_width_mm=8e6 / length
        ),
        actions=_actions(
            service_exterior_column_load_kn=936,
            service_interior_column_load_kn=1584,
            factored_exterior_column_load_kn=1404,
            factored_interior_column_load_kn=2376,
            service_clear_strap_line_load_kn_per_m=0,
            factored_clear_strap_line_load_kn_per_m=0,
        ),
    )
    trial = _design_input(
        analysis=analysis,
        reinforcement=_reinforcement(
            available_top_anchorage_interior_mm=1132.8125,
            available_bottom_anchorage_interior_mm=725,
        ),
    )
    result = check_property_line_strap_footing_strength(trial)
    f = result.flexure
    assert (
        f.top_moment_capacity_is_safe
        and f.top_anchorage_exterior_is_safe
        and f.bottom_anchorage_is_safe
    )
    assert f.top_anchorage_interior_is_safe == (length >= 1182.8125)
    assert result.is_safe_within_supported_scope == f.top_anchorage_interior_is_safe


def test_without_positions_the_web_still_has_to_span_both_end_intervals():
    # Four rows span at most three pitches. The main rows are at least
    # 2*850-950=750 mm apart. Two end intervals can cover only 600 mm.
    for pitch in (40, 50):
        result = check_property_line_strap_footing_strength(
            _design_input(
                reinforcement=_reinforcement(side_face_vertical_spacing_mm=pitch)
            )
        )
        assert result.side_face.spacing_is_safe == (pitch == 50)
        assert result.is_safe_within_supported_scope == (pitch == 50)
