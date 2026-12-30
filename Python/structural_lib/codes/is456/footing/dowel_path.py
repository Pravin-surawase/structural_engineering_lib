# SPDX-License-Identifier: MIT
"""Physical anchorage of concentric footing dowels, IS 456 Cl. 26 and 34.4."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from structural_lib.codes.is456.common.bond import (
    MAX_LAP_DIAMETER_MM,
    bond_length_mm,
    straight_lap_mm,
    tension_bend_credit_mm,
)
from structural_lib.codes.is456.footing.load_transfer import (
    LoadTransferResult,
    _paired_column_capacity_kn,
)
from structural_lib.core.footing import FootingDowelPath


@dataclass(frozen=True)
class DowelPathCheck:
    """Length comparisons in mm. A missing check never establishes fit."""

    status: Literal["PASS", "FAIL", "HOLD"]
    failures: tuple[str, ...]
    holds: tuple[str, ...]
    straight_ceiling_mm: float | None
    footing_straight_mm: float | None = None
    inside_radius_mm: float | None = None
    tail_mm: float | None = None
    stress_basis: str | None = None
    footing_projection_mm: float | None = None
    bend_arc_mm: float | None = None
    bend_credit_mm: float | None = None
    usable_footing_mm: float | None = None
    required_lap_mm: float | None = None
    usable_column_mm: float | None = None
    clear_between_pairs_mm: float | None = None
    mat_clearance_mm: float | None = None
    required_mat_clearance_mm: float | None = None
    tail_margin_mm: float | None = None
    review_reference: str | None = None
    bend_reference: str | None = None
    clause_refs: tuple[str, ...] = (
        "IS 456:2000 Cl. 34.4",
        "26.2.1",
        "26.2.2.1",
        "26.2.2.2",
        "26.2.5.1",
        "26.3.2",
    )


def check_dowel_path(
    *,
    path: FootingDowelPath | None,
    transfer: LoadTransferResult,
    pad_depth_mm: float,
    pad_width_mm: float,
    column_length_mm: float,
    column_width_mm: float,
    cover_mm: float | None,
    aggregate_mm: float | None,
    fy: float,
    bottom_diameters_mm: tuple[int, int] | None,
) -> DowelPathCheck:
    """Check two equal rows of contact laps. No bar can weave through a mat.

    The review covers the assumed force distribution, simultaneous laps,
    transverse restraint and local congestion. Bend minima and splitting
    restraint come from the applicable reviewed shape detail.
    """
    failures = [] if transfer.is_safe else ["SCALAR_TRANSFER"]
    ceiling = pad_depth_mm - cover_mm if cover_mm is not None else None
    if path is None:
        return DowelPathCheck(
            "FAIL" if failures else "HOLD",
            tuple(failures),
            ("DOWEL_PATH_MISSING",),
            ceiling,
        )
    holds = []
    if not path.review_reference:
        holds.append("DOWEL_REVIEW_MISSING")
    if cover_mm is None or aggregate_mm is None or bottom_diameters_mm is None:
        holds.append("BOTTOM_MAT_NOT_VERIFIED")
    n = transfer.provided_bar_count
    phi = transfer.provided_dowel_diameter_mm
    main = transfer.column_longitudinal_bar_diameter_mm
    pair_width = max(main, phi)
    cover = path.column_cover_mm
    clear = None
    # The separate 34.4.4 large-column exception is outside this
    # profile. Every path here is an actual ordinary contact lap.
    if pair_width > MAX_LAP_DIAMETER_MM:
        failures.append("LAP_DIAMETER")
    stress = path.compression_stress_nmm2 or 0.87 * fy
    if (path.stress_basis == "compression") != transfer.compression_only or (
        stress != transfer.development_stress_nmm2
    ):
        raise ValueError("Dowel stress basis differs from the transfer calculation.")
    if n < 4 or n % 2:
        holds.append("TWO_EQUAL_ROWS_REQUIRED")
    else:
        along = (column_length_mm - 2 * cover - pair_width) / (n // 2 - 1) - pair_width
        across = column_width_mm - 2 * (cover + phi + main)
        clear = min(along, across)
        if clear < max(pair_width, (aggregate_mm or 0) + 5):
            failures.append("DOWEL_PAIR_SPACING")
    if cover < max(40, pair_width):
        failures.append("COLUMN_COVER")

    # Lap demand is for the smaller bar at full stress, even when a
    # reviewed compression force reduces the development demand.
    small = min(phi, main)
    ld = bond_length_mm(
        small, 0.87 * fy, transfer.supported_concrete_design_bond_stress_nmm2
    )
    # The excess bearing force has to cross both sides of each contact
    # lap. A permitted diameter difference cannot enlarge the receiving
    # column bars. The reviewed profile uses one grade on both sides.
    if transfer.limits.get("steel_fy_nmm2") != fy:
        raise ValueError("Dowel grade differs from the transfer calculation.")
    receiving_capacity_kn = _paired_column_capacity_kn(n, main, fy)
    if transfer.excess_force_kN > receiving_capacity_kn:
        failures.append("COLUMN_TRANSFER_CAPACITY")
    # Vertical bars include the corner pairs. No horizontal top-cast laps.
    congested = cover < 2 * small or (clear is not None and clear < max(75, 6 * small))
    lap = straight_lap_mm(
        small,
        ld,
        compression=transfer.compression_only,
        direct_tension=not transfer.compression_only,
        tension_percent=140 if congested else 100,
    )
    column_space = path.column_height_mm - cover
    column = min(
        path.column_overlap_mm,
        column_space,
        transfer.available_dowel_development_length_into_supported_member_mm,
    )
    if path.column_overlap_mm > column_space:
        failures.append("COLUMN_FIT")
    if column < lap:
        failures.append("COLUMN_LAP")
    if column < transfer.required_dowel_development_length_into_supported_member_mm:
        failures.append("COLUMN_DEVELOPMENT")

    bend = path.arrangement == "bend_90"
    radius = 0.0
    if bend:
        if (
            not path.bend_reference
            or path.reviewed_min_radius_mm is None
            or path.reviewed_min_tail_mm is None
        ):
            holds.append("BEND_REVIEW_MISSING")
        if path.inside_radius_mm is None or path.tail_mm is None:
            holds.append("BEND_GEOMETRY_MISSING")
        if path.inside_radius_mm is not None:
            radius = path.inside_radius_mm + phi / 2
            if (
                path.reviewed_min_radius_mm is not None
                and path.inside_radius_mm < path.reviewed_min_radius_mm
            ):
                failures.append("BEND_RADIUS")
        if (
            path.tail_mm is not None
            and path.reviewed_min_tail_mm is not None
            and path.tail_mm < path.reviewed_min_tail_mm
        ):
            failures.append("BEND_TAIL")
    # A horizontal tail has no axial projection. Never add the bend arc to
    # the code anchorage value. A missing radius precludes a geometry result.
    projection = path.footing_straight_mm + radius
    bottom = projection + (phi / 2 if bend else 0)
    credit = (
        (radius if transfer.compression_only else tension_bend_credit_mm(phi, 90))
        if bend
        else 0.0
    )
    known = not bend or path.inside_radius_mm is not None
    usable = min(
        path.footing_straight_mm + credit,
        transfer.available_dowel_development_length_into_footing_mm,
    )
    # The tension credit is bounded even if the radius is missing.
    # Missing geometry cannot hide a deficit at the maximum possible credit.
    if (
        known or not transfer.compression_only
    ) and usable < transfer.required_dowel_development_length_into_footing_mm:
        failures.append("FOOTING_DEVELOPMENT")
    tail_margin = gap = required_gap = None
    if bottom > (ceiling if ceiling is not None else pad_depth_mm):
        failures.append("FOOTING_COVER")
    if cover_mm is not None and bend and path.tail_mm is not None:
        tail_margin = (
            (pad_width_mm - column_width_mm) / 2
            + cover
            + phi / 2
            - cover_mm
            - radius
            - path.tail_mm
        )
        if tail_margin < 0:
            failures.append("TAIL_FIT")
    if ceiling is not None and bottom_diameters_mm and aggregate_mm is not None:
        gap = ceiling - sum(bottom_diameters_mm) - bottom
        required_gap = max(15.0, 2 * aggregate_mm / 3, phi, *bottom_diameters_mm)
        if gap < required_gap:
            failures.append("BOTTOM_MAT_CLEARANCE")
    return DowelPathCheck(
        status="FAIL" if failures else "HOLD" if holds else "PASS",
        failures=tuple(failures),
        holds=tuple(holds),
        straight_ceiling_mm=ceiling,
        footing_straight_mm=path.footing_straight_mm,
        inside_radius_mm=path.inside_radius_mm,
        tail_mm=path.tail_mm,
        stress_basis=path.stress_basis,
        footing_projection_mm=projection if known else None,
        bend_arc_mm=math.pi * radius / 2 if known else None,
        bend_credit_mm=credit if known and not holds else None,
        usable_footing_mm=usable if known and not holds else None,
        required_lap_mm=lap,
        usable_column_mm=column,
        clear_between_pairs_mm=clear,
        mat_clearance_mm=gap if known else None,
        required_mat_clearance_mm=required_gap,
        tail_margin_mm=tail_margin if known else None,
        review_reference=path.review_reference,
        bend_reference=path.bend_reference,
    )
