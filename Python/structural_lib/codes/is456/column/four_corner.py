"""Physical ordinary four-corner cage geometry and IS 456 detailing checks."""

from __future__ import annotations

from dataclasses import dataclass
from math import pi
from typing import Literal

from structural_lib.codes.is456.beam.detailing import (
    check_min_spacing,
    ordinary_link_anchorage_limits,
)
from structural_lib.core.geometry import circle_inside_rounded_rectangle

from .detailing import (
    calculate_tie_spacing,
    check_longitudinal_limits,
    check_min_bar_diameter,
    minimum_tie_diameter,
)


@dataclass(frozen=True)
class ColumnCageCheck:
    code: str
    passed: bool
    actual: float | bool
    limit: float | bool
    source_reference: str


@dataclass(frozen=True)
class FourCornerBar:
    bar_id: str
    diameter_mm: float
    area_mm2: float
    x_from_left_mm: float
    y_from_top_mm: float


@dataclass(frozen=True)
class FourCornerCage:
    supplied_steel_area_mm2: float
    steel_ratio: float
    bar_centroid_offset_mm: float
    bars: tuple[FourCornerBar, ...]
    tie_centreline_width_mm: float
    tie_centreline_depth_mm: float
    minimum_tie_diameter_mm: float
    maximum_tie_spacing_mm: float
    strength_supported: bool
    checks: tuple[ColumnCageCheck, ...]


@dataclass(frozen=True)
class RectangularBarLayout:
    """Symmetric longitudinal section, independent of any transverse steel."""

    supplied_steel_area_mm2: float
    steel_ratio: float
    bar_centroid_offset_mm: float
    bars: tuple[FourCornerBar, ...]
    strength_supported: bool
    checks: tuple[ColumnCageCheck, ...]


def _longitudinal_checks(
    gross_area_mm2: float, bar_diameter_mm: float, count: int
) -> tuple[float, float, bool, tuple[ColumnCageCheck, ...]]:
    steel = count * (pi * bar_diameter_mm**2 / 4)
    ratio, minimum_ok, maximum_ok, _ = check_longitudinal_limits(gross_area_mm2, steel)
    return (
        steel,
        ratio,
        minimum_ok and maximum_ok,
        (
            ColumnCageCheck(
                "COLUMN.STEEL_MIN", minimum_ok, ratio, 0.008, "IS 456:2000 Cl. 26.5.3.1"
            ),
            ColumnCageCheck(
                "COLUMN.STEEL_MAX",
                maximum_ok,
                ratio,
                0.04,
                "Supported 0.8–4% supplied-steel member profile",
            ),
            ColumnCageCheck(
                "COLUMN.BAR_DIAMETER",
                check_min_bar_diameter(bar_diameter_mm),
                bar_diameter_mm,
                12,
                "IS 456:2000 Cl. 26.5.3.1",
            ),
        ),
    )


def perimeter_cover_check(
    nominal_cover_mm: float, project_required_cover_mm: float, bar_diameter_mm: float
) -> ColumnCageCheck:
    """The specified nominal cover can be checked before resolving the hoop."""
    required_cover = max(40.0, bar_diameter_mm, project_required_cover_mm)
    return ColumnCageCheck(
        "COLUMN.COVER",
        nominal_cover_mm >= required_cover,
        nominal_cover_mm,
        required_cover,
        "IS 456:2000 Cl. 26.4.2.1 and project cover requirement",
    )


def minimum_hoop_room_check(
    bar_surface_cover_mm: float, nominal_cover_mm: float, largest_bar_mm: float
) -> ColumnCageCheck:
    """Necessary space for any legal perimeter tie. A fitting path still needs evidence."""
    room = bar_surface_cover_mm - nominal_cover_mm
    required = minimum_tie_diameter(largest_bar_mm)
    return ColumnCageCheck(
        "COLUMN.MINIMUM_HOOP_ROOM",
        room >= required,
        room,
        required,
        "Bar surface to nominal cover line, IS 456:2000 Cl. 26.5.3.2(a)",
    )


def _perimeter_checks(
    nominal_cover_mm: float,
    project_required_cover_mm: float,
    bar_diameter_mm: float,
    inset_mm: float,
) -> tuple[ColumnCageCheck, ...]:
    return (
        perimeter_cover_check(
            nominal_cover_mm, project_required_cover_mm, bar_diameter_mm
        ),
        ColumnCageCheck(
            "COLUMN.PERIMETER_RESTRAINT_INSET",
            -1e-9 <= inset_mm <= 2 + 1e-9,
            inset_mm,
            2,
            "Supported 0–2 mm gap from bar surface to inside tie face",
        ),
    )


def check_unlocated_four_corner_bars(
    *,
    b_mm: float,
    D_mm: float,
    bar_diameter_mm: float,
    nominal_cover_mm: float,
    project_required_cover_mm: float,
    corner_inset_mm: float,
) -> tuple[float, bool, tuple[ColumnCageCheck, ...]]:
    """Check the known specifications without assuming a missing link diameter."""
    steel, _, supported, checks = _longitudinal_checks(b_mm * D_mm, bar_diameter_mm, 4)
    return (
        steel,
        supported,
        checks
        + _perimeter_checks(
            nominal_cover_mm,
            project_required_cover_mm,
            bar_diameter_mm,
            corner_inset_mm,
        ),
    )


def resolve_rectangular_bars(
    *,
    b_mm: float,
    D_mm: float,
    bar_diameter_mm: float,
    bar_center_offset_mm: float,
    aggregate_size_mm: float,
    midpoint_axes: tuple[Literal["x", "y"], ...] = (),
) -> RectangularBarLayout:
    """Locate the actual bars and test the longitudinal section prerequisites."""
    area = pi * bar_diameter_mm**2 / 4
    offset = bar_center_offset_mm
    bar_coordinates = [
        ("C1", offset, offset),
        ("C2", b_mm - offset, offset),
        ("C3", b_mm - offset, D_mm - offset),
        ("C4", offset, D_mm - offset),
    ]
    if "x" in midpoint_axes:
        bar_coordinates.extend(
            (("M_LEFT", offset, D_mm / 2), ("M_RIGHT", b_mm - offset, D_mm / 2))
        )
    if "y" in midpoint_axes:
        bar_coordinates.extend(
            (("M_TOP", b_mm / 2, offset), ("M_BOTTOM", b_mm / 2, D_mm - offset))
        )
    bars = tuple(
        FourCornerBar(bar_id, bar_diameter_mm, area, x, y)
        for bar_id, x, y in bar_coordinates
    )
    steel, ratio, supported, steel_checks = _longitudinal_checks(
        b_mm * D_mm, bar_diameter_mm, len(bars)
    )
    centre_gaps = (
        (b_mm - 2 * offset) / (2 if "y" in midpoint_axes else 1),
        (D_mm - 2 * offset) / (2 if "x" in midpoint_axes else 1),
    )
    # The nearest neighbours are adjacent bars on one of the four faces.
    # A code spacing deficiency need not mean that the bar circles intersect.
    fits = offset >= bar_diameter_mm / 2 and min(centre_gaps) >= bar_diameter_mm
    minimum_clear = max(bar_diameter_mm, aggregate_size_mm + 5, 25.0)
    min_spacing_ok = all(
        check_min_spacing(gap, bar_diameter_mm, aggregate_size_mm)[0]
        for gap in centre_gaps
    )
    checks = (
        *steel_checks,
        ColumnCageCheck(
            "COLUMN.BAR_CENTRES",
            min(centre_gaps) > 0,
            min(centre_gaps),
            0,
            "Four distinct ordered corner centres",
        ),
        ColumnCageCheck(
            "COLUMN.BAR_FIT",
            fits,
            fits,
            True,
            "Non-overlapping longitudinal bar circles inside the concrete rectangle",
        ),
        ColumnCageCheck(
            "COLUMN.CLEAR_SPACING",
            min_spacing_ok,
            min(centre_gaps) - bar_diameter_mm,
            minimum_clear,
            "IS 456:2000 Cl. 26.3.2; supported minimum 25 mm",
        ),
        ColumnCageCheck(
            "COLUMN.PERIPHERAL_SPACING",
            max(centre_gaps) <= 300,
            max(centre_gaps),
            300,
            "IS 456:2000 Cl. 26.5.3.1",
        ),
    )
    return RectangularBarLayout(
        steel,
        ratio,
        offset,
        bars,
        strength_supported=supported and fits,
        checks=checks,
    )


def evaluate_four_corner_cage(
    *,
    b_mm: float,
    D_mm: float,
    bar_diameter_mm: float,
    nominal_cover_mm: float,
    corner_inset_mm: float,
    aggregate_size_mm: float,
    project_required_cover_mm: float,
    project_required_bend_radius_mm: float,
    tie_diameter_mm: float,
    tie_spacing_mm: float,
    tie_internal_bend_radius_mm: float,
    tie_closed: bool,
    tie_hook_angle_deg: float,
    tie_hook_tail_mm: float,
    midpoint_axes: tuple[Literal["x", "y"], ...] = (),
) -> FourCornerCage:
    """Resolve the perimeter tie's corners and any selected face-midpoint pairs.

    This checks enclosure and spacing. A separate check must establish
    restraint for the midpoint bars.
    """
    layout = resolve_rectangular_bars(
        b_mm=b_mm,
        D_mm=D_mm,
        bar_diameter_mm=bar_diameter_mm,
        bar_center_offset_mm=nominal_cover_mm
        + tie_diameter_mm
        + bar_diameter_mm / 2
        + corner_inset_mm,
        midpoint_axes=midpoint_axes,
        aggregate_size_mm=aggregate_size_mm,
    )
    return evaluate_rectangular_restraint(
        b_mm=b_mm,
        D_mm=D_mm,
        layout=layout,
        nominal_cover_mm=nominal_cover_mm,
        project_required_cover_mm=project_required_cover_mm,
        project_required_bend_radius_mm=project_required_bend_radius_mm,
        tie_diameter_mm=tie_diameter_mm,
        tie_spacing_mm=tie_spacing_mm,
        tie_internal_bend_radius_mm=tie_internal_bend_radius_mm,
        tie_closed=tie_closed,
        tie_hook_angle_deg=tie_hook_angle_deg,
        tie_hook_tail_mm=tie_hook_tail_mm,
    )


def evaluate_rectangular_restraint(
    *,
    b_mm: float,
    D_mm: float,
    layout: RectangularBarLayout,
    nominal_cover_mm: float,
    project_required_cover_mm: float,
    project_required_bend_radius_mm: float,
    tie_diameter_mm: float,
    tie_spacing_mm: float,
    tie_internal_bend_radius_mm: float,
    tie_closed: bool,
    tie_hook_angle_deg: float,
    tie_hook_tail_mm: float,
) -> FourCornerCage:
    """Check a closed hoop against the same coordinates used for strength."""
    bars = layout.bars
    bar_diameter_mm = bars[0].diameter_mm
    inset = (
        layout.bar_centroid_offset_mm
        - nominal_cover_mm
        - tie_diameter_mm
        - bar_diameter_mm / 2
    )
    minimum_tail, minimum_radius = ordinary_link_anchorage_limits(tie_diameter_mm, 135)
    required_radius = max(minimum_radius, project_required_bend_radius_mm)
    maximum_spacing = calculate_tie_spacing(b_mm, D_mm, bar_diameter_mm)
    minimum_tie_dia = minimum_tie_diameter(bar_diameter_mm)
    centre_width = b_mm - 2 * nominal_cover_mm - tie_diameter_mm
    centre_depth = D_mm - 2 * nominal_cover_mm - tie_diameter_mm
    minimum_bend_extent = 2 * tie_internal_bend_radius_mm + tie_diameter_mm
    bend_fits = min(centre_width, centre_depth) + 1e-9 >= minimum_bend_extent
    available_hook_tail = max(
        0.0, min(centre_width, centre_depth) - minimum_bend_extent
    )
    inner_face = nominal_cover_mm + tie_diameter_mm
    enclosure_ok = bend_fits and all(
        circle_inside_rounded_rectangle(
            bar.x_from_left_mm,
            bar.y_from_top_mm,
            bar_diameter_mm / 2,
            inner_face,
            b_mm - inner_face,
            inner_face,
            D_mm - inner_face,
            tie_internal_bend_radius_mm,
        )
        for bar in bars
    )
    checks = (
        *layout.checks,
        *_perimeter_checks(
            nominal_cover_mm, project_required_cover_mm, bar_diameter_mm, inset
        ),
        ColumnCageCheck(
            "COLUMN.TIE_DIAMETER",
            tie_diameter_mm >= minimum_tie_dia,
            tie_diameter_mm,
            minimum_tie_dia,
            "IS 456:2000 Cl. 26.5.3.2",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_SPACING",
            tie_spacing_mm <= maximum_spacing,
            tie_spacing_mm,
            maximum_spacing,
            "IS 456:2000 Cl. 26.5.3.2",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_LEVELS",
            tie_spacing_mm >= tie_diameter_mm,
            tie_spacing_mm,
            tie_diameter_mm,
            "Non-overlapping successive tie levels",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_CLOSED",
            tie_closed,
            tie_closed,
            True,
            "IS 456:2000 Cl. 26.5.3.2",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_BEND_RADIUS",
            tie_internal_bend_radius_mm >= required_radius,
            tie_internal_bend_radius_mm,
            required_radius,
            "Ordinary link mandrel and declared project bend schedule",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_BEND_FIT",
            bend_fits,
            min(centre_width, centre_depth),
            minimum_bend_extent,
            "Rounded tie centreline geometry",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_ENCLOSURE",
            enclosure_ok,
            enclosure_ok,
            True,
            "Whole bar circles inside the rounded tie",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_HOOK_ANGLE",
            tie_hook_angle_deg == 135,
            tie_hook_angle_deg,
            135,
            "Supported IS 456:2000 Cl. 26.2.2.4(b) hook",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_HOOK_TAIL",
            tie_hook_tail_mm >= minimum_tail,
            tie_hook_tail_mm,
            minimum_tail,
            "IS 456:2000 Cl. 26.2.2.4(b)",
        ),
        ColumnCageCheck(
            "COLUMN.TIE_HOOK_FIT",
            tie_hook_tail_mm <= available_hook_tail,
            tie_hook_tail_mm,
            available_hook_tail,
            "Supported hook continuation within the shortest straight leg between bend tangencies",
        ),
    )
    return FourCornerCage(
        layout.supplied_steel_area_mm2,
        layout.steel_ratio,
        layout.bar_centroid_offset_mm,
        bars,
        centre_width,
        centre_depth,
        minimum_tie_dia,
        maximum_spacing,
        layout.strength_supported,
        checks,
    )
