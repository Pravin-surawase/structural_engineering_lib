# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Cross-section geometry for continuous, single-row property-line straps."""

from __future__ import annotations

from dataclasses import dataclass

from structural_lib.codes.is456.strap_footing.models import (
    StrapFootingContractError,
    StrapFootingDesignInput,
)


@dataclass(frozen=True)
class StrapFootingPlacementResult:
    """Row centres use the top surface as datum. Depths use the opposite edge.

    With no drawing, depths are the caller's common design value. A possible
    arrangement then means only that the necessary dimensional bounds hold.
    """

    rows_supplied: bool
    declared_depth_mm: float
    top_effective_depth_mm: float
    bottom_effective_depth_mm: float
    top_maximum_effective_depth_mm: float
    bottom_maximum_effective_depth_mm: float
    inside_link_height_mm: float
    side_stack_height_mm: float
    side_clear_vertical_mm: float
    side_clear_horizontal_mm: float
    last_side_row_from_top_mm: float | None
    top_to_side_clear_mm: float | None
    bottom_to_side_clear_mm: float | None
    minimum_top_to_side_clear_mm: float
    minimum_bottom_to_side_clear_mm: float
    largest_positioned_pitch_mm: float | None
    fits_inside_links: bool
    clear_gaps_are_adequate: bool

    @property
    def top_depth_is_possible(self) -> bool:
        return (
            self.declared_depth_mm
            <= self.top_effective_depth_mm
            <= self.top_maximum_effective_depth_mm
        )

    @property
    def bottom_depth_is_possible(self) -> bool:
        return (
            self.declared_depth_mm
            <= self.bottom_effective_depth_mm
            <= self.bottom_maximum_effective_depth_mm
        )


def resolve_placement(footing: StrapFootingDesignInput) -> StrapFootingPlacementResult:
    """Resolve the two depths once for flexure, strain limits and regional shear.

    Side rows have the same pitch on each side. With explicit positions
    use vertical surface gaps, without credit for lateral staggering.
    """
    geometry, steel = footing.analysis.geometry, footing.reinforcement
    height = geometry.strap_overall_depth_mm
    declared = geometry.strap_effective_depth_mm
    inset = steel.nominal_cover_mm + steel.stirrup_diameter_mm
    inside = height - 2 * inset
    top, bottom = steel.top_bar_diameter_mm, steel.bottom_bar_diameter_mm
    side = steel.side_face_bar_diameter_mm
    pitch = steel.side_face_vertical_spacing_mm
    spread = (steel.side_face_bar_count_each_face - 1) * pitch
    aggregate = steel.maximum_aggregate_size_mm
    vertical = max(15.0, 2 * aggregate / 3)
    near_top = max(vertical, top, side)
    near_bottom = max(vertical, bottom, side)
    across = geometry.strap_width_mm - 2 * (inset + side)
    # Without ordinates the declared side spacing is an upper bound (G0).
    # Check the stated stack and the minimum simultaneous space for all
    # rows. Only a drawing establishes the actual projected end gaps.
    minimum_stack = steel.side_face_bar_count_each_face * side + (
        steel.side_face_bar_count_each_face - 1
    ) * max(vertical, side)
    fits = (
        spread + side <= inside
        and inside >= top + near_top + minimum_stack + near_bottom + bottom
    )
    gaps = pitch - side >= max(vertical, side) and across >= max(
        25.0, aggregate + 5, side
    )

    yt = steel.top_row_from_top_mm
    yb = steel.bottom_row_from_top_mm
    first = steel.first_side_row_from_top_mm
    top_depth = bottom_depth = declared
    last = top_gap = bottom_gap = largest_pitch = None
    if yt is not None and yb is not None and first is not None:
        if not 0 < yt < yb < height or first >= height:
            raise StrapFootingContractError(
                "Row centres must be inside the section with the top row above the bottom row"
            )
        # Cl. 23.0. A single uniform layer has its centroid at the row centre.
        top_depth, bottom_depth = height - yt, yb
        last = first + spread
        fits = (
            fits
            and min(
                yt - top / 2,
                height - yb - bottom / 2,
                first - side / 2,
                height - last - side / 2,
            )
            >= inset
        )
        top_gap = first - yt - (top + side) / 2
        bottom_gap = yb - last - (bottom + side) / 2
        gaps = gaps and top_gap >= near_top and bottom_gap >= near_bottom
        largest_pitch = max(pitch, first - yt, yb - last)

    return StrapFootingPlacementResult(
        rows_supplied=yt is not None,
        declared_depth_mm=declared,
        top_effective_depth_mm=top_depth,
        bottom_effective_depth_mm=bottom_depth,
        top_maximum_effective_depth_mm=height - inset - top / 2,
        bottom_maximum_effective_depth_mm=height - inset - bottom / 2,
        inside_link_height_mm=inside,
        side_stack_height_mm=spread + side,
        side_clear_vertical_mm=pitch - side,
        side_clear_horizontal_mm=across,
        last_side_row_from_top_mm=last,
        top_to_side_clear_mm=top_gap,
        bottom_to_side_clear_mm=bottom_gap,
        minimum_top_to_side_clear_mm=near_top,
        minimum_bottom_to_side_clear_mm=near_bottom,
        largest_positioned_pitch_mm=largest_pitch,
        fits_inside_links=fits,
        clear_gaps_are_adequate=gaps,
    )
