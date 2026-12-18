# SPDX-License-Identifier: MIT
"""Ordinary rectangular through-line trials. Inputs are nominal mm, kN and MPa."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from math import hypot, isfinite, pi, sqrt
from typing import Any

from structural_lib.core.data_types import SupportCondition

from .concurrent import ThroughCage
from .detailing import (
    calculate_development_length_unrounded,
    evaluate_tension_bar_anchorage_v1,
    get_min_bend_radius,
)
from .serviceability import (
    _elastic_deflection,
    _sls_section,
    calculate_cracking_moment,
    check_crack_width,
)


@dataclass(frozen=True)
class ExteriorReturn:
    """Outward 90 degree turn into a centred column, mirrored top and bottom.

    The reaction limit is a supplied simultaneous per-row test envelope for
    the actual anchorage zone. There is no default restraint from the column.
    """

    support_mm: float
    cover_mm: float
    reach_mm: float
    inside_radius_mm: float
    tail_mm: float
    tolerance_mm: float
    zone_mm: float
    simultaneous_row_kn: float | None

    def __post_init__(self) -> None:
        values = (
            self.support_mm,
            self.cover_mm,
            self.reach_mm,
            self.inside_radius_mm,
            self.tail_mm,
            self.zone_mm,
        )
        limit = self.simultaneous_row_kn
        if (
            not all(isfinite(x) and x > 0 for x in values)
            or not 0
            <= self.tolerance_mm
            < min(self.tail_mm, self.support_mm - self.cover_mm)
            or (limit is not None and not (isfinite(limit) and limit >= 0))
        ):
            raise ValueError("Invalid return or restraint dimensions.")


def check_return(
    cage: ThroughCage, end: ExteriorReturn, *, centre_x_mm: float, outward: int
) -> dict[str, Any]:
    """Full design tension. No bond from the arc, no assumed stress reduction."""
    if outward not in (-1, 1) or not isfinite(centre_x_mm):
        raise ValueError("Specify the support centre and outward direction.")
    dia = cage.diameter_mm
    radius = end.inside_radius_mm + dia / 2
    tangent = end.reach_mm - radius
    side = end.support_mm - end.cover_mm - end.tolerance_mm
    net = tangent + end.tail_mm - end.tolerance_mm
    ld = evaluate_tension_bar_anchorage_v1(
        bar_dia=dia,
        fck=25,
        fy=500,
        available_straight_length_mm=max(0, net),
        arrangement="bend_90",
    )
    # Explicitly require even the two straight portions alone to develop
    # full stress. The normalized bend value is reported separately.
    bond = net >= ld.required_development_length_mm and (
        not cage.side_rows_mm
        or side
        >= calculate_development_length_unrounded(cage.side_diameter_mm, 25, 500)
    )
    # 26.2.2.5, single unbundled bar. Use the smaller pitch / face distance.
    force = 0.87 * 500 * pi * dia**2 / 4
    a = min(end.cover_mm + dia, min(y - x for x, y in pairwise(cage.x_mm)))
    stress = force / (end.inside_radius_mm * dia)
    limit = 1.5 * 25 / (1 + 2 * dia / a)
    reaction = sqrt(2) * force * len(cage.x_mm) / 1000
    top = cage.top_mm - radius - end.tail_mm
    fits = (
        end.inside_radius_mm >= get_min_bend_radius(dia)
        and tangent >= 0
        and end.reach_mm + dia / 2 + end.cover_mm <= end.support_mm
        and -top + end.tolerance_mm <= end.zone_mm
    )
    restraint = (
        "HOLD"
        if end.simultaneous_row_kn is None
        else "PASS" if reaction <= end.simultaneous_row_kn else "FAIL"
    )
    return {
        "tangent_mm": tangent,
        "tail_mm": end.tail_mm,
        "radius_mm": radius,
        "tip_x_mm": centre_x_mm + outward * (end.reach_mm - end.support_mm / 2),
        "top_tip_depth_mm": top,
        "bottom_tip_depth_mm": cage.depth_mm - top,
        "net_straight_mm": net,
        "bend_value_mm": ld.anchorage_value_mm,
        "side_net_mm": side,
        "bearing_mpa": stress,
        "bearing_limit_mpa": limit,
        "restraint_kn": reaction,
        "restraint_limit_kn": end.simultaneous_row_kn,
        "development": "PASS" if bond else "FAIL",
        "bearing": "PASS" if stress <= limit else "FAIL",
        "restraint": restraint,
        "geometry": "PASS" if fits else "FAIL",
        "original_straight": (
            "PASS"
            if end.support_mm - end.cover_mm >= ld.required_development_length_mm
            else "FAIL"
        ),
        "result": restraint if bond and stress <= limit and fits else "FAIL",
    }


def through_lengths(
    cage: ThroughCage,
    clear_between_exteriors_mm: float,
    ends: tuple[ExteriorReturn, ExteriorReturn],
) -> dict[str, float]:
    """Cut once across both spans. Fabrication length includes each arc once."""
    if clear_between_exteriors_mm <= 0 or len(ends) != 2:
        raise ValueError("Expected one interior length and two exterior returns.")
    main = side = clear_between_exteriors_mm
    for end in ends:
        radius = end.inside_radius_mm + cage.diameter_mm / 2
        if end.reach_mm < radius:
            raise ValueError("Turn starts outside the support.")
        main += end.reach_mm - radius + pi * radius / 2 + end.tail_mm
        side += end.support_mm - end.cover_mm
    bars = cage.bars()
    return {
        "actual_bar_count": len(bars),
        "main_cut_mm": main,
        "side_cut_mm": side,
        "longitudinal_volume_mm3": sum(
            b.area_mm2 * (main if b.row in ("top", "bottom") else side) for b in bars
        ),
    }


def link_detail(
    cage: ThroughCage,
    *,
    clear_mm: float,
    stations_mm: tuple[float, ...],
    closed: bool,
    angle_deg: int,
    tail_mm: float,
) -> dict[str, Any]:
    """Two identical spans. Closed links in the spans, joint hoops separately."""
    if len(stations_mm) < 2 or not all(isfinite(x) for x in stations_mm):
        raise ValueError("Provide actual link stations on each clear span.")
    gaps = [b - a for a, b in pairwise(stations_mm)]
    edge = clear_mm - stations_mm[-1]
    limit = cage.torsion_pitch_limit_mm()
    ok = (
        closed is True
        and angle_deg == 135
        and tail_mm >= 6 * cage.link_mm
        and cage.diameter_mm >= cage.link_mm
        and min(gaps) > 0
        and max(gaps) <= min(limit, cage.pitch_mm)
        and 0 < stations_mm[0] <= cage.pitch_mm / 2
        and 0 < edge <= cage.pitch_mm / 2
    )
    return {
        "closed_links": 2 * len(stations_mm),
        "max_pitch_mm": max(gaps),
        "pitch_limit_mm": limit,
        "link_detail": "PASS" if ok else "FAIL",
    }


def _return_distance(
    s: float, z: float, tangent: float, radius: float, tail: float
) -> float:
    """Point to the horizontal, quarter circle and vertical segment in its plane."""
    x = s - tangent
    y = radius + z
    straight = hypot(max(0, x), z)
    vertical = hypot(x - radius, max(0, y, -tail - y))
    arc = abs(hypot(x, y) - radius) if x >= 0 and y >= 0 else float("inf")
    return min(straight, vertical, arc)


def tie_clearance(
    cage: ThroughCage,
    *,
    end: ExteriorReturn | None,
    hoop_levels_mm: tuple[float, ...],
    hoop_x_mm: float,
    tie_mm: float,
    cross_offsets_mm: tuple[float, float],
    cross_shift_mm: float,
    crossing_depths_mm: tuple[float, ...],
    crossing_diameter_mm: float,
) -> float:
    """Minimum nominal gap to straight hoop and crosstie legs across one joint.

    The Y leg sits towards the span from the column centre. The X leg
    runs parallel to the beam. Its transverse distance bounds the gap.
    Closures, laps and the local curved corners of ties require separate evidence.
    """
    if not hoop_levels_mm:
        raise ValueError("Missing joint confinement levels.")
    gaps = []
    for level in hoop_levels_mm:
        at_x, at_y = (level + v for v in cross_offsets_mm)
        for depth in crossing_depths_mm:
            gaps.append(
                min(abs(level - depth), abs(at_x - depth))
                - (crossing_diameter_mm + tie_mm) / 2
            )
        for bar in cage.bars():
            clearance = (tie_mm + bar.diameter_mm) / 2
            gaps.append(
                abs(bar.x_from_left_mm - cage.width_mm / 2 - cross_shift_mm) - clearance
            )
            for x, z in (
                (-hoop_x_mm, level),
                (hoop_x_mm, level),
                (-cross_shift_mm, at_y),
            ):
                if end is not None and bar.row in ("top", "bottom"):
                    radius = end.inside_radius_mm + bar.diameter_mm / 2
                    depth = z if bar.row == "top" else cage.depth_mm - z
                    dist = _return_distance(
                        end.support_mm / 2 + x,
                        depth - cage.top_mm,
                        end.reach_mm - radius,
                        radius,
                        end.tail_mm,
                    )
                else:
                    dist = abs(z - bar.y_from_top_mm)
                gaps.append(dist - clearance)
    return min(gaps)


def panel_strip(
    *,
    width_mm: float,
    span_mm: float,
    thickness_mm: float,
    centres_mm: tuple[float, ...],
    diameter_mm: float,
    cover_mm: float,
    ultimate_knm_m: float,
    service_knm_m: float,
) -> dict[str, Any]:
    """Actual finite Y grid, simple UDL strip, M25/Fe500, immediate response only.

    Use gross panel width for reinforcement credit and the worst edge or
    internal point for the no-tension-stiffening Annex F trial.
    """
    if not centres_mm or not all(
        isfinite(v) and v > 0
        for v in (
            width_mm,
            span_mm,
            thickness_mm,
            diameter_mm,
            cover_mm,
            ultimate_knm_m,
            service_knm_m,
            *centres_mm,
        )
    ):
        raise ValueError("Require positive physical slab and strip data.")
    gaps = [right - left for left, right in pairwise(centres_mm)]
    left, right = centres_mm[0], width_mm - centres_mm[-1]
    d = thickness_mm - cover_mm - diameter_mm / 2
    if (
        min(left, right) < cover_mm + diameter_mm / 2
        or d <= 0
        or not gaps
        or min(gaps) < diameter_mm + 25
        or max(gaps) > min(3 * d, 300)
    ):
        raise ValueError("Main row does not fit the supported pitch and cover profile.")
    area = len(centres_mm) * pi * diameter_mm**2 / 4
    per_m = area * 1000 / width_mm
    xu = 0.87 * 500 * per_m / (0.36 * 25 * 1000)
    if xu > 0.0035 * d / (0.0055 + 500 / 230000):
        raise ValueError("Outside the singly reinforced tension-controlled profile.")
    capacity = 0.87 * 500 * per_m * (d - 0.42 * xu) / 1e6
    moment = service_knm_m * width_mm / 1000
    mcr = calculate_cracking_moment(b_mm=width_mm, D_mm=thickness_mm, fck_nmm2=25)
    state = _sls_section(width_mm, thickness_mm, d, area, 25000, 200000, mcr, moment)
    x = state["x_mm"]
    curvature = moment * 1e6 / (25000 * state["icr_mm4"])
    stress = 200000 * curvature * (d - x)
    result: dict[str, Any] = {
        "count": len(centres_mm),
        "area_mm2_m": per_m,
        "capacity_knm_m": capacity,
        "flexure": (
            "PASS"
            if capacity >= ultimate_knm_m and per_m >= 1.2 * thickness_mm
            else "FAIL"
        ),
        "elastic_steel_mpa": stress,
        "instant_mm": None,
        "crack_mm": None,
        "service": "HOLD",
    }
    if stress > 0.8 * 500:
        return result
    instant = _elastic_deflection(
        moment, span_mm, 25000, state["ieff_mm4"], SupportCondition.SIMPLY_SUPPORTED
    )
    point = max(left, right, max(gaps) / 2)
    acr = hypot(point, thickness_mm - d) - diameter_mm / 2
    crack = check_crack_width(
        exposure_class="mild",
        limit_mm=0.3,
        acr_mm=acr,
        cmin_mm=cover_mm,
        h_mm=thickness_mm,
        x_mm=x,
        epsilon_m=curvature * (thickness_mm - x),
        fs_service_nmm2=stress,
        fy_nmm2=500,
        d_mm=d,
    )
    if moment > mcr and not crack.computed.get("applicable"):
        return result
    width = crack.computed["wcr_mm"] if moment > mcr else 0.0
    result.update(
        instant_mm=instant,
        crack_mm=width,
        service="PASS" if instant <= span_mm / 250 and width <= 0.3 else "FAIL",
    )
    return result


def edge_clearance(
    cage: ThroughCage,
    *,
    centres_mm: tuple[float, ...],
    diameter_mm: float,
    slab_depth_mm: float,
    distribution_mm: float,
    distribution_pitch_mm: float,
    beam_links_mm: tuple[float, ...],
    column_x_mm: tuple[float, ...],
    column_bar_mm: float,
    tie_levels_mm: tuple[float, ...],
    tie_mm: float,
    cross_offset_mm: float,
    y_link_axes_mm: tuple[float, ...],
    extension_mm: float,
) -> dict[str, Any]:
    """Nominal interior crossing of the positive Y strip and the X line.

    Y main bars pass through the link legs. The final X distribution
    bar is in contact with the Y layer at half pitch from the support
    centre. Check the repeated transverse fixture only at this interface.
    """

    def near(first: tuple[float, ...], second: tuple[float, ...]) -> float:
        return min(abs(a - b) for a in first for b in second)

    gaps = [
        near(centres_mm, beam_links_mm + y_link_axes_mm)
        - (diameter_mm + cage.link_mm) / 2,
        near(centres_mm, column_x_mm) - (diameter_mm + column_bar_mm) / 2,
        near(
            (slab_depth_mm,),
            tuple(h + offset for h in tie_levels_mm for offset in (0, cross_offset_mm)),
        )
        - (diameter_mm + tie_mm) / 2,
    ]
    for bar in cage.bars():
        gaps.append(
            abs(bar.y_from_top_mm - slab_depth_mm) - (bar.diameter_mm + diameter_mm) / 2
        )
    # Distribution row passes inside the closed link and past the side steel.
    offset = distribution_pitch_mm / 2
    leg = cage.width_mm / 2 - cage.x_mm[0] + (cage.link_mm + cage.diameter_mm) / 2
    gaps.append(leg - offset - (cage.link_mm + distribution_mm) / 2)
    depth = slab_depth_mm - (diameter_mm + distribution_mm) / 2
    for bar in cage.bars():
        gaps.append(
            hypot(
                depth - bar.y_from_top_mm,
                cage.width_mm / 2 - offset - bar.x_from_left_mm,
            )
            - (distribution_mm + bar.diameter_mm) / 2
        )
    ld = calculate_development_length_unrounded(diameter_mm, 25, 500)
    return {
        "clear_mm": min(gaps),
        "extension_mm": extension_mm,
        "required_mm": ld,
        "fit": "PASS" if min(gaps) > 0 and extension_mm >= ld else "FAIL",
    }
