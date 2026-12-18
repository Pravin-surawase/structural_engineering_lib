# SPDX-License-Identifier: MIT
"""Centred fixed-base connection. Forces in kN, stresses as labelled, geometry in mm."""

from __future__ import annotations

import math
from typing import Any

from .contact import PadContact, transfer_to_pad
from .fixed_pad import FixedPadSection

_Record = dict[str, Any]


def face_resistance(
    p: FixedPadSection,
    contact: PadContact,
    concrete_mpa: list[float],
    *,
    joint_mu: float | None,
    joint_limit_kpa: float | None,
    ground_mu: float | None,
    ultimate: bool,
) -> _Record:
    """Local no-cohesion model under uniform tangential traction.

    Use the least compressed point separately at each surface. The shear
    ceiling and reduced coefficients are specified inputs, not IS 456 data.
    The top normal stress is net of the bar forces. No dowel shear credit.
    """
    if (
        not contact.full_contact
        or contact.trial_corners_kpa is None
        or min(concrete_mpa) <= 0
    ):
        return {"status": "HOLD", "reason": "OUTSIDE_COMPRESSION_MODEL"}
    top = min(concrete_mpa)
    base = min(contact.trial_corners_kpa)
    horizontal = math.hypot(*contact.on_pad_at_joint[:2])
    joint = horizontal * 1e6 / (p.column_x_mm * p.column_y_mm)
    soil = horizontal * 1e6 / p.side_mm**2
    r: _Record = {
        "joint_min_mpa": top,
        "joint_max_mpa": max(concrete_mpa),
        "ground_min_kpa": base,
        "joint_demand_kpa": joint,
        "ground_demand_kpa": soil,
        "bearing": (
            "NOT_APPLICABLE"
            if not ultimate
            else "PASS" if max(concrete_mpa) <= 0.45 * p.fck else "FAIL"
        ),
        "joint": "HOLD",
        "ground": "HOLD",
    }
    if joint_mu is not None and joint_limit_kpa is not None:
        capacity = min(1000 * top * joint_mu, joint_limit_kpa)
        r.update(
            joint_capacity_kpa=capacity, joint="PASS" if joint <= capacity else "FAIL"
        )
    if ground_mu is not None:
        r.update(
            ground_capacity_kpa=base * ground_mu,
            ground="PASS" if soil <= base * ground_mu else "FAIL",
        )
    values = (r["bearing"], r["joint"], r["ground"])
    return dict(
        r, status="FAIL" if "FAIL" in values else "HOLD" if "HOLD" in values else "PASS"
    )


def characteristic_sliding(
    p: FixedPadSection,
    contact: PadContact,
    permanent_kn: float,
    ground_mu: float,
    density_kn_m3: float,
) -> _Record:
    """IS 456:2000 §20.2. Centred vertical D, beneficial imposed load omitted.

    The two opposite characteristic horizontal actions have no axial component.
    Preserve both overturning moments and transport the horizontal action to
    the underside again with 0.9D. No passive force, overburden or adhesion.
    """
    x, y, _, mx, my, mz = (-v for v in contact.on_pad_at_joint)
    horizontal = math.hypot(x, y)
    if not horizontal or mz or contact.overburden_kn:
        return {"status": "HOLD", "reason": "UNSUPPORTED_SLIDING_COMBINATION"}
    reduced = transfer_to_pad(
        reaction=(x, y, 0.9 * permanent_kn, mx, my, 0.0),
        joint_mm=(0.0, 0.0, p.thickness_mm),
        underside_mm=(0.0, 0.0, 0.0),
        x_mm=p.side_mm,
        y_mm=p.side_mm,
        thickness_mm=p.thickness_mm,
        density_kn_m3=density_kn_m3,
        overburden_kpa=0,
        gravity_factor=0.9,
    )
    if not reduced.full_contact or not reduced.trial_corners_kpa:
        return {"status": "HOLD", "reason": "REDUCED_CONTACT_LOSS"}
    normal = reduced.required_ground_resultant[2]
    resistance = ground_mu * normal
    required = 1.4 * horizontal / normal
    minimum = min(reduced.trial_corners_kpa)
    # Separately require that the assumed uniform traction can be carried.
    local = horizontal * 1e6 / p.side_mm**2 <= ground_mu * minimum
    return {
        "status": "PASS" if ground_mu >= required and local else "FAIL",
        "normal_kn": normal,
        "horizontal_kn": horizontal,
        "minimum_kpa": minimum,
        "resistance_kn": resistance,
        "factor": resistance / horizontal,
        "required_factor": 1.4,
        "required_mu": required,
        "uniform_traction": "PASS" if local else "FAIL",
        "ground_resultant": reduced.required_ground_resultant,
    }


def restraint_screen(
    p: FixedPadSection,
    *,
    height_mm: float,
    maximum_storey_kn: float,
    drift_mm: tuple[float, float],
    shear_kn: tuple[float, float],
) -> _Record:
    """Annex E.2 and §§25.1–25.2. Conservative no-sway bound in both planes.

    Drift and shear are a matched elastic lateral pair. Bound P by the largest
    selected total. Use no reduction of the full centre-to-centre height.
    """
    index = [
        maximum_storey_kn * d / (h * height_mm)
        for d, h in zip(drift_mm, shear_kn, strict=True)
    ]
    slenderness = [height_mm / p.column_y_mm, height_mm / p.column_x_mm]
    supported = max(index) <= 0.04 and max(slenderness) < 12
    return {
        "status": "PASS" if supported else "HOLD",
        "reason": None if supported else "SWAY_OR_SLENDER_REQUIRES_SEPARATE_METHOD",
        "index_xy": index,
        "slenderness_xy": slenderness,
        "effective_bound_mm": height_mm,
    }


def end_zone(
    layout: _Record,
    *,
    hoop_z_mm: list[float],
    tie_mm: float,
    minimum_extension_mm: float,
    maximum_pitch_mm: float,
    cage_status: str,
) -> _Record:
    """Continue the same checked hoop and cross-links into the pad.

    The extra depth and pitch are project requirements for an ordinary cage.
    Link offsets are positive above each scheduled hoop. No seismic credit.
    """
    if cage_status != "PASS":
        return {"status": cage_status, "reason": "CAGE_UNRESOLVED"}
    if not hoop_z_mm:
        return {"status": "FAIL", "reason": "MISSING_FOOTING_LINKS"}
    pitch = layout["hoop_pitch_mm"]
    first = layout["first_hoop_mm"]
    offset = max(layout["link_offsets_mm"])
    stations = hoop_z_mm + [first + i * pitch for i in range(layout["hoop_count"])]
    gaps = [b - a for a, b in zip(stations[:-1], stations[1:], strict=True)]
    if not gaps:
        return {"status": "FAIL", "reason": "EMPTY_TIE_INTERVAL"}
    # The complete tie set must extend through the specified depth and
    # stay inside the straight bars. No straddling the casting plane.
    fits = (
        hoop_z_mm[0] - tie_mm / 2 >= layout["pad_end_z_mm"]
        and hoop_z_mm[0] + offset <= -minimum_extension_mm
        and hoop_z_mm[-1] + offset + tie_mm / 2 <= 0
        and min(gaps) >= offset + tie_mm
        and max(gaps) <= min(maximum_pitch_mm, pitch)
        and first <= maximum_pitch_mm
        and layout["unspliced_to_z_mm"] - stations[-1] <= maximum_pitch_mm
        and "TIE_ZONE" not in layout["failed"]
    )
    return {
        "status": "PASS" if fits else "FAIL",
        "count": len(stations),
        "first_mm": stations[0],
        "last_mm": stations[-1],
        "maximum_gap_mm": max(gaps),
        "footing_stations_mm": hoop_z_mm,
        "link_offsets_mm": layout["link_offsets_mm"],
    }


def thick_pad_faces(
    p: FixedPadSection,
    layout: _Record,
    *,
    diameter_mm: float,
    pitch_mm: float,
    upper_depths_mm: list[float],
    side_horizontal: int,
    side_vertical: int,
    footing_hoops: list[float],
    tie_mm: float,
    aggregate_mm: float,
) -> _Record:
    """§34.5.2 additional provision. Same side schedule on each of four faces.

    Check the local crossing of the two upper layers through the column,
    including the staggered links. Side quantities are a nominal area check.
    """
    phi = diameter_mm
    n = 1 + math.floor((p.side_mm - 2 * p.cover_mm - phi) / pitch_mm)
    if n < 2 or pitch_mm <= phi or not footing_hoops:
        return {"status": "FAIL", "reason": "NO_FACE_LAYOUT"}
    edge = (n - 1) * pitch_mm / 2

    def distance(value: float) -> float:
        index = max(0, min(n - 1, round((edge + value) / pitch_mm)))
        return abs(value + edge - index * pitch_mm)

    horizontal = (
        min(distance(v) for xy in layout["bar_centres_xy_mm"].values() for v in xy)
        - (phi + layout["diameter_mm"]) / 2
    )
    vertical = (
        min(
            abs(d + z + o)
            for z in footing_hoops
            for o in layout["link_offsets_mm"]
            for d in upper_depths_mm
        )
        - (phi + tie_mm) / 2
    )
    area = math.pi * phi**2 / 4
    rates = {
        "upper_mm2_m": area * n * 1000 / p.side_mm,
        "bottom_mm2_m": p.steel_mm2_m,
        "side_horizontal_mm2_m": area * side_horizontal * 1000 / p.thickness_mm,
        "side_vertical_mm2_m": area * side_vertical * 1000 / p.side_mm,
    }
    first, second = upper_depths_mm
    clear = max(15, 2 * aggregate_mm / 3, phi, tie_mm, layout["diameter_mm"])
    fits = (
        min(rates.values()) >= 360
        and pitch_mm <= 300
        and pitch_mm - phi >= max(phi, aggregate_mm + 5)
        and horizontal >= layout["required_clear_mm"]
        and vertical >= clear
        and first - phi / 2 >= p.cover_mm
        and second - first >= phi
        and second + phi / 2 + clear <= -layout["pad_end_z_mm"]
    )
    return dict(
        rates,
        status="PASS" if fits else "FAIL",
        required_each_mm2_m=360,
        upper_bar_gap_mm=horizontal,
        upper_link_gap_mm=vertical,
        upper_count_each_way=n,
        vertical_required_mm=clear,
    )
