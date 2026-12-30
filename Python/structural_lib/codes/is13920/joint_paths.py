# SPDX-License-Identifier: MIT
"""Finite joint bar centrelines in global X, Y and depth below beam top (mm)."""

from __future__ import annotations

from collections.abc import Iterable
from math import copysign, cos, radians, sin, sqrt
from typing import Any

from .exterior_joint_cage import (
    _arc,
    _box_distance_sq,
    _closed,
    _distance_sq,
    _offset_angle,
    _Path,
    _sag,
)

Point = tuple[float, float, float]


def clearance(
    pairs: Iterable[tuple[_Path, _Path]], *, target_mm: float, allocation_mm: float
) -> dict[str, Any]:
    """Bracket the least surface gap and retain the limiting station and parts.

    A chord's sagitta bounds the departure of its arc. Two independent
    Euclidean position budgets and possible additional station errors reduce the
    guaranteed reserve. An interval straddling the target stays unresolved.
    """
    lower = upper = float("inf")
    pair: dict[str, Any] = {}
    for a, b in pairs:
        if not a.chords or not b.chords:
            raise ValueError("Empty physical path")
        radii = (a.diameter + b.diameter) / 2
        eps = a.sagitta + b.sagitta
        if sqrt(_box_distance_sq(a.bounds, b.bounds)) - radii - eps >= lower:
            continue
        distance, i, k = _distance_sq(a, b)
        gap = sqrt(distance) - radii
        upper = min(upper, gap + eps)
        if gap - eps < lower:
            lower = gap - eps
            pair = {
                "parts": [a.name, b.name],
                "gap_mm": gap,
                "chords_mm": [a.chords[i][:2], b.chords[k][:2]],
                "deduction_mm": 2 * allocation_mm
                + a.extra_station_allowance
                + b.extra_station_allowance,
            }
    if not pair:
        raise ValueError("Missing required bar pair")
    # Each comparison group has a single displacement class on each side.
    adverse = lower - pair["deduction_mm"]
    state = (
        "COLLISION"
        if upper < 0
        else (
            "BELOW_TARGET"
            if upper < target_mm
            else (
                "HOLD"
                if lower < target_mm
                else "TOLERANCE" if adverse < target_mm else "CLEAR"
            )
        )
    )
    return {
        **pair,
        "nominal_lower_mm": lower,
        "nominal_upper_mm": upper,
        "adverse_mm": adverse,
        "target_mm": target_mm,
        "status": state,
    }


def transverse_hook(
    name: str,
    axis: str,
    half: float,
    z: float,
    hand: int,
    radius: float,
    tail: float,
    diameter: float,
) -> _Path:
    """Two 135° hooks around opposed mid-face bars, including both free tips."""
    if (
        axis not in ("X", "Y")
        or hand not in (-1, 1)
        or min(half, radius, tail, diameter) <= 0
    ):
        raise ValueError("Invalid transverse tie geometry")
    # The long leg runs parallel to the selected axis. Start the positive
    # hook on its +normal side and return diagonally into the core.
    turn = _arc((half, 0, z), radius, 90, -45)
    x, y, _ = turn[-1]
    turn.append((x - tail / sqrt(2), y - tail / sqrt(2), z))
    points = [(-u, v, w) for u, v, w in reversed(turn)] + turn
    return _Path(
        name,
        diameter,
        [(u, hand * v, w) if axis == "X" else (hand * v, u, w) for u, v, w in points],
        _sag(radius),
    )


def tie_axis(tie: dict[str, Any]) -> str:
    """Identify a transverse tie by its restrained centres, never by the bar mark."""
    return "X" if tie["start_mm"][1] == tie["end_mm"][1] else "Y"


def tie_hook_witnesses(
    *,
    members: list[dict[str, Any]],
    restraints: list[dict[str, Any]],
    width: float,
    depth: float,
    levels: tuple[float, ...],
) -> dict[str, Any]:
    """Evaluate both possible hands at each station on a legacy through joint."""
    result = {}
    for tie in restraints:
        if tie["hook_angle_deg"] != 135:
            raise ValueError("Unsupported cross-tie hook")
        u, v = tie["start_mm"], tie["end_mm"]
        axis = tie_axis(tie)
        i = int(axis == "Y")
        if (
            (u[0] + v[0], u[1] + v[1]) != (width, depth)
            or u[1 - i] != v[1 - i]
            or axis in result
        ):
            raise ValueError("Expected opposed mid-face ties on both axes")
        bars = [
            _Path(
                row["axis"] + "-" + row["bar_id"],
                row["diameter_mm"],
                [(x, y, -z) for x, y, z in (row["start_mm"], row["end_mm"])],
            )
            for row in members
            if row["axis"] in ("X", "Y")
        ]
        diameter = tie["diameter_mm"]
        by_level = []
        for h in levels:
            if not bars:
                break
            z = h + tie["station_offset_mm"]
            if (
                z < min(b.bounds[2][0] - b.diameter / 2 for b in bars) - diameter / 2
                or z > max(b.bounds[2][1] + b.diameter / 2 for b in bars) + diameter / 2
            ):
                continue
            hands = []
            for hand in (-1, 1):
                hook = transverse_hook(
                    tie["tie_id"],
                    axis,
                    abs(u[i] - v[i]) / 2,
                    z,
                    hand,
                    tie["internal_bend_radius_mm"] + diameter / 2,
                    tie["hook_tail_mm"],
                    diameter,
                )
                hands.append(
                    {
                        "hand": hand,
                        **clearance(
                            ((hook, b) for b in bars), target_mm=0, allocation_mm=0
                        ),
                    }
                )
            if all(row["status"] == "COLLISION" for row in hands):
                by_level.append({"level_mm": h, "hook_depth_mm": z, "hands": hands})
        result[axis] = by_level
    if result.keys() != {"X", "Y"}:
        raise ValueError("Both transverse tie legs are required")
    return result


def ring(
    name: str,
    half_x: float,
    half_y: float,
    diameter: float,
    radius: float,
    tail: float,
    lift: float,
    corner: tuple[int, int],
    station: float,
    axis: str = "Z",
    mid_depth: float = 0.0,
) -> _Path:
    """Stagger one corner via two opposed tangent turns before the closure."""
    run = half_x - radius
    angle = _offset_angle(run, lift, radius) if lift else 0.0
    if angle is None or min(run, half_y - radius, diameter, tail) <= 0 or lift < 0:
        raise ValueError("Closure cannot accommodate the offset")
    path, _ = _closed(
        name, -half_x, half_x, -half_y, half_y, radius, tail, run, lift, angle, diameter
    )
    pts = []
    for u, v, w in path.points:
        x, y, z = -corner[0] * u, -corner[1] * v, w + station
        pts.append(
            (x, y, z)
            if axis == "Z"
            else (z, x, y + mid_depth) if axis == "X" else (x, z, y + mid_depth)
        )
    return _Path(name, diameter, pts, path.sagitta)


def beam_path(
    *,
    name: str,
    axis: str,
    incoming: int,
    span: float,
    offset: float,
    z: float,
    diameter: float,
    reach: float,
    radius: float,
    tail: float,
    top: bool,
    tilt: float,
    shift: float,
    extension: float,
) -> _Path:
    """A through path or a single exterior path. Incoming +1 enters from low coordinates."""

    def point(s: float, v: float, d: float) -> Point:
        u = (s - span / 2) * (incoming or 1)
        return (u, v, d) if axis == "X" else (v, u, d)

    start = point(-extension, offset, z)
    if not incoming:
        return _Path(name, diameter, [start, point(span + extension, offset, z)])
    if incoming not in (-1, 1) or reach <= radius or abs(tilt) >= 90:
        raise ValueError("Return falls outside the bounded routing method")
    if tail:
        # A true 90 degree circular bend. Rotate its plane about the entering
        # bar, preserving both arc length and tangent continuity.
        theta = radians(tilt) * copysign(1, offset)

        def at(s: float, h: float) -> Point:
            return point(
                s, offset + h * sin(theta), z + (1 if top else -1) * h * cos(theta)
            )

        n = 60
        angles = [radians(90 * i / n) for i in range(n + 1)]
        pts = [
            start,
            *(
                at(reach - radius + radius * sin(a), radius * (1 - cos(a)))
                for a in angles
            ),
            at(reach, radius + tail),
        ]
        return _Path(name, diameter, pts, radius * (1 - cos(radians(45 / n))))
    if not shift:
        return _Path(name, diameter, [start, point(reach, offset, z)])
    # Side bar dogleg between two parallel tangents, 90 mm straight lead.
    a = radians(20)
    run = (abs(shift) - 2 * radius * (1 - cos(a))) / sin(a)
    distance = 2 * radius * sin(a) + run * cos(a)
    if run <= 0 or 90 + distance >= reach:
        raise ValueError("Side bar transition does not fit between its tangents")
    direction = copysign(1, shift * offset)
    n = 16
    steps = [a * i / n for i in range(n + 1)]
    arc = [(radius * sin(t), direction * radius * (1 - cos(t))) for t in steps]
    end = offset + direction * abs(shift)
    pts = [
        start,
        *(point(90 + u, offset + v, z) for u, v in arc),
        *(point(90 + distance - u, end - v, z) for u, v in reversed(arc)),
        point(reach, end, z),
    ]
    return _Path(name, diameter, pts, radius * (1 - cos(a / (2 * n))))


def column_path(
    name: str,
    x: float,
    y: float,
    d: float,
    height: float,
    top: float,
    radius: float,
    tail: float,
    turn_x: bool,
    roof: bool,
) -> _Path:
    """Straight through, terminating straight, or turned towards the core."""
    base = (x, y, height)
    if not roof or not tail:
        return _Path(name, d, [base, (x, y, top if roof else 0.0)])
    u = x if turn_x else y
    if u == 0 or top + radius >= height:
        raise ValueError("Column return needs an inward bend and a positive tangent")

    def at(s: float, z: float) -> Point:
        a = u - copysign(s, u)
        return (a, y, z) if turn_x else (x, a, z)

    pts = [base]
    for i in range(31):
        a = radians(3 * i)
        pts.append(at(radius * (1 - cos(a)), top + radius * (1 - sin(a))))
    pts.append(at(radius + tail, top))
    return _Path(name, d, pts, radius * (1 - cos(radians(1.5))))
