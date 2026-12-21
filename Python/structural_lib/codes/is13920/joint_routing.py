# SPDX-License-Identifier: MIT
"""Local routing experiments for the two-level M25/Fe500 joint screen.

Global X, Y and positive depth from beam top, all in mm. The trial dimensions
and the independent displacement budget are project inputs, not code defaults.
The generated bars end at the boundary of the inspected region. Only the first
beam link on each incident arm is resolved. There is no acceptance path.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import chain, combinations, product
from math import ceil, isclose, pi
from typing import Any

from structural_lib.codes.is456.beam.concurrent import ThroughCage
from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
    get_min_bend_radius,
)

from .beam import link_tail_mm
from .column import calculate_ash_required, calculate_special_confining_spacing
from .exterior_joint_cage import _Path
from .exterior_joint_detail import required_return_mm
from .joint_paths import beam_path, clearance, column_path, ring, transverse_hook

_Record = dict[str, Any]


@dataclass(frozen=True)
class Arm:
    cage: ThroughCage
    # Sign of translation into the core. Zero denotes an uninterrupted line.
    incoming: int
    adjacent_clear_mm: float
    slab_depth_mm: float | None
    end_cover_mm: float


@dataclass(frozen=True)
class Placement:
    longitudinal_gap_mm: float
    axis_mm: float
    diameter_over_mm: float
    station_mm: float
    cut_short_mm: float

    @property
    def envelope(self) -> float:
        return self.axis_mm + self.diameter_over_mm / 2


@dataclass(frozen=True)
class Route:
    reach_x_mm: tuple[float, float]
    reach_y_mm: tuple[float, float]
    tilt_x_deg: tuple[float, float, float, float]
    side_shift_mm: tuple[float, float]
    side_reach_mm: float
    column_turn: str
    column_tail_mm: float
    first_mm: float
    pitch_mm: float
    corner: tuple[int, int]
    lift_mm: float
    hand: int


def _bend(d: float, r: float) -> _Record:
    # The absolute upper bound as a tends to infinity is sufficient to
    # disprove this conditional check without inventing a transverse spacing.
    inner = r - d / 2
    pressure = 0.87 * 500 * pi * d / (4 * inner)
    return {
        "inner_radius_mm": inner,
        "trial_radius_ok": inner >= get_min_bend_radius(d),
        "full_stress_bearing_mpa": pressure,
        "limit_upper_bound_mpa": 1.5 * 25,
        "non_exempt_full_stress": "FAIL" if pressure > 1.5 * 25 else "HOLD",
        "standard_bend_exemption": "HOLD",
        "splitting_restraint": "HOLD",
    }


def _beams(
    arms: dict[str, Arm], spans: dict[str, float], route: Route, budget: Placement
) -> tuple[list[_Path], list[_Path], list[_Path], _Record]:
    bars: list[_Path] = []
    links: list[_Path] = []
    slab: list[_Path] = []
    anchors: _Record = {}
    for i, axis in enumerate(("X", "Y")):
        a = arms[axis]
        c = a.cage
        half = c.width_mm / 2
        span = spans[axis]
        if (c.depth_mm, c.diameter_mm, c.side_diameter_mm, c.link_mm) != (
            550,
            12,
            8,
            10,
        ) or not c.side_rows_mm:
            raise ValueError(
                "Need 550 mm deep beams with 12 mm rows, 8 mm sides and 10 mm links"
            )
        for bar in c.bars():
            name = axis + "-" + bar.bar_id
            # Bar indices increase along local -3, i.e. +Y on X and -X on Y.
            offset = (bar.x_from_left_mm - half) * (1 if i == 0 else -1)
            z = bar.y_from_top_mm
            d = bar.diameter_mm
            top = bar.row == "top"
            main = bar.row in ("top", "bottom")
            face = int(not top)
            reach = (
                (route.reach_x_mm if i == 0 else route.reach_y_mm)[face]
                if main
                else route.side_reach_mm
            )
            radius = 30.0 if main else 120.0
            tail = tilt = shift = 0.0
            ld, credit, required = required_return_mm(d, 25, 500)
            if not a.incoming:
                anchors[name] = {
                    "type": "through",
                    "development_mm": ld,
                    "available_each_side_mm": a.adjacent_clear_mm - budget.cut_short_mm,
                    "length_ok": a.adjacent_clear_mm - budget.cut_short_mm >= ld,
                    "core_width_ok": span >= 20 * d,
                }
            else:
                if reach + d / 2 > span:
                    raise ValueError("Exterior reach exits the joint")
                if main:
                    tilt = (
                        route.tilt_x_deg[
                            face + 2 * int(isclose(abs(offset), half - c.x_mm[0]))
                        ]
                        if i == 0
                        else 0.0
                    )
                    tail = ceil(required + budget.cut_short_mm - reach + radius)
                    if tail <= 0:
                        raise ValueError("Return requires a positive straight tail")
                    available = reach - radius + tail - budget.cut_short_mm
                    anchors[name] = {
                        "type": "90",
                        "development_mm": ld,
                        "credit_mm": credit,
                        "required_mm": required,
                        "reach_mm": reach,
                        "tail_mm": tail,
                        "tilt_deg": tilt,
                        "available_mm": available,
                        "length_ok": available >= required,
                        "bend": _bend(d, radius),
                    }
                else:
                    shift = route.side_shift_mm[i]
                    # Only a straight side bar receives a length decision.
                    # The projected reach of an offset is not a verified Ld.
                    anchors[name] = {
                        "type": "offset" if shift else "straight",
                        "reach_mm": reach,
                        "shift_mm": shift,
                        "development_mm": ld,
                        "projected_mm": reach - budget.cut_short_mm,
                        "length_ok": (
                            None if shift else reach - budget.cut_short_mm >= ld
                        ),
                        "bend": _bend(d, radius) if shift else None,
                    }
                anchors[name]["adverse_end_cover_mm"] = (
                    span - reach - d / 2 - budget.envelope
                )
                anchors[name]["end_cover_ok"] = (
                    anchors[name]["adverse_end_cover_mm"] >= a.end_cover_mm
                )
            bars.append(
                beam_path(
                    name=name,
                    axis=axis,
                    incoming=a.incoming,
                    span=span,
                    offset=offset,
                    z=z,
                    diameter=d,
                    reach=reach,
                    radius=radius,
                    tail=tail,
                    top=top,
                    tilt=tilt,
                    shift=shift,
                    extension=100,
                )
            )
        if a.slab_depth_mm is not None:
            slab.append(
                beam_path(
                    name=axis + "-slab",
                    axis=axis,
                    incoming=a.incoming,
                    span=span,
                    offset=0,
                    z=a.slab_depth_mm,
                    diameter=10,
                    reach=span - a.end_cover_mm - 5,
                    radius=0,
                    tail=0,
                    top=True,
                    tilt=0,
                    shift=0,
                    extension=100,
                )
            )
        # Mirror about the column so the ramp always turns away from its face.
        delta = (c.link_mm + c.diameter_mm) / 2
        for side in ((-a.incoming,) if a.incoming else (-1, 1)):
            link = ring(
                f"{axis}-link{side:+d}",
                half - c.x_mm[0] + delta,
                c.depth_mm / 2 - c.top_mm + delta,
                c.link_mm,
                25,
                100,
                route.lift_mm,
                route.corner,
                span / 2 + 25,
                axis,
                c.depth_mm / 2,
            )
            links.append(
                _Path(
                    link.name,
                    c.link_mm,
                    [
                        (side * x, y, q) if i == 0 else (x, side * y, q)
                        for x, y, q in link.points
                    ],
                    link.sagitta,
                    budget.station_mm,
                )
            )
    return bars, links, slab, anchors


def _columns(
    stack: _Record, cage: _Record, roof: bool, route: Route, budget: Placement
) -> tuple[list[_Path], list[_Path], _Record]:
    steel = stack["reinforcement"]
    d = steel["longitudinal_bar_diameter_mm"]
    top = steel["nominal_cover_mm"] + d / 2
    turn = roof and route.column_turn != "straight"
    radius = get_min_bend_radius(d) + d / 2 if turn else 0.0
    tail = route.column_tail_mm if turn else 0.0
    stems = []
    bars = []
    for bar in cage["bars"]:
        x = bar["x_from_left_mm"] - stack["b_mm"] / 2
        y = stack["D_mm"] / 2 - bar["y_from_top_mm"]
        name = bar["bar_id"]
        if bar["diameter_mm"] != d:
            raise ValueError("Expected uniform stack bars")
        stems.append(column_path(name, x, y, d, 550, top, 0, 0, False, roof))
        along_x = x != 0 and (y == 0 or route.column_turn == "X")
        bars.append(column_path(name, x, y, d, 550, top, radius, tail, along_x, roof))
    if not roof:
        return stems, bars, {"type": "through", "continuity": "HOLD"}
    available = 550 - top - radius + tail + (8 * d if turn else 0) - budget.cut_short_mm
    ld = calculate_development_length_unrounded(d, 25, 500)
    return (
        stems,
        bars,
        {
            "type": route.column_turn,
            "diameter_mm": d,
            "adverse_top_cover_mm": top - d / 2 - budget.envelope,
            "restraint_at_first_hoop": "HOLD",
            "available_mm": available,
            "required_mm": ld,
            "tail_mm": tail,
            "credit_mm": 8 * d if turn else 0,
            "straight_stem_top_mm": top + radius,
            "full_tension_length_ok": available >= ld,
            "demand_basis": "HOLD",
            "bend": _bend(d, radius) if turn else None,
        },
    )


def _ties(
    stack: _Record, cage: _Record, roof: bool, route: Route, budget: Placement
) -> tuple[list[_Path], list[_Path], _Record]:
    steel = stack["reinforcement"]
    tie = steel["tie"]
    b, h = stack["b_mm"], stack["D_mm"]
    cover = steel["nominal_cover_mm"]
    d = tie["diameter_mm"]
    r = tie["internal_bend_radius_mm"] + d / 2
    tail = tie["hook_tail_mm"]
    if (
        not tie["closed"]
        or tie["hook_angle_deg"] != 135
        or len(cage["paths"]) != 2
        or {v["tie_id"] for v in cage["paths"]} != {"XT", "YT"}
        or any(
            (
                v["hook_angle_deg"],
                v["diameter_mm"],
                v["hook_tail_mm"],
                v["internal_bend_radius_mm"],
            )
            != (135, d, tail, r - d / 2)
            for v in cage["paths"]
        )
    ):
        raise ValueError("Need one closed hoop and both matching cross ties")
    hx, hy = (b - d) / 2 - cover, (h - d) / 2 - cover
    stations: list[float] = []
    hoops = []
    crosses = []
    z = route.first_mm
    if not roof:
        while z > 0:
            z -= route.pitch_mm
    # Include transitions either side. Do not create an upper storey at the roof.
    while z < 550 + route.pitch_mm:
        idx = len(stations)
        stations.append(z)
        sign = route.hand * (-1 if idx % 2 else 1)
        corner = (route.corner[0] * sign, route.corner[1] * sign)
        hoop = ring(f"H@{z:g}", hx, hy, d, r, tail, route.lift_mm, corner, z)
        hoops.append(hoop.translate(hoop.name, 0, budget.station_mm))
        for v in cage["paths"]:
            axis = v["tie_id"][0]
            k = int(axis == "Y")
            half = abs(v["end_mm"][k] - v["start_mm"][k]) / 2
            level = z + v["station_offset_mm"]
            cross = transverse_hook(
                f"{axis}T@{level:g}", axis, half, level, sign, r, tail, d
            )
            crosses.append(cross.translate(cross.name, 0, budget.station_mm))
        z += route.pitch_mm
    pitch = route.pitch_mm + 2 * (budget.axis_mm + budget.station_mm)
    limit = min(
        tie["spacing_mm"],
        calculate_special_confining_spacing(
            min(b, h), steel["longitudinal_bar_diameter_mm"]
        ),
    )
    # Conditional one-leg check. A cross-tie which misses its bar cannot
    # provide the assumed subdivision even if its steel area is sufficient.
    leg = max(hx, hy) + r + d + 2 * budget.axis_mm
    ash = calculate_ash_required(
        pitch, leg, 25, stack["tie_fy_nmm2"], b * h, (b - 2 * cover) * (h - 2 * cover)
    )
    return (
        hoops,
        crosses,
        {
            "levels_mm": stations,
            "pitch_limit_mm": limit,
            "adverse_pitch_mm": pitch,
            "pitch_ok": pitch <= limit,
            "adverse_leg_mm": leg,
            "leg_ok": leg <= 300,
            "required_ash_mm2": ash,
            "provided_ash_mm2": pi * d * d / 4,
            "area_ok": pi * d * d / 4 >= ash,
            "tail_mm": tail,
            "trial_inner_radius_mm": r - d / 2,
            "trial_radius_ok": r - d / 2 >= steel["project_required_bend_radius_mm"],
            "tail_ok": tail >= max(75, 8 * d),
            "restraint": "HOLD",
            "tail_after_shortening_ok": tail - budget.cut_short_mm >= max(75, 8 * d),
            "adverse_cover_mm": cover - budget.envelope,
            "cover_ok": cover - budget.envelope >= steel["project_required_cover_mm"],
            "roof_top_cover_mm": (
                stations[0] - d / 2 - budget.envelope - budget.station_mm
                if roof
                else None
            ),
        },
    )


def _insertion(
    bars: list[_Path],
    hoops: list[_Path],
    arms: dict[str, Arm],
    spans: dict[str, float],
    anchors: _Record,
    budget: Placement,
) -> _Record:
    """Necessary intermediate pose when feeding exterior returns axially through a fixed cage."""
    sweep = []
    moves = {}
    for bar in bars:
        axis = bar.name[0]
        if anchors[bar.name]["type"] != "90":
            continue
        # Translate the straight return to the near hoop leg. A collision
        # here disproves this installation sequence. Absence proves nothing.
        i = int(axis == "Y")
        shift = -arms[axis].incoming * (
            anchors[bar.name]["reach_mm"] - spans[axis] / 2 + hoops[0].bounds[i][1]
        )
        if shift * arms[axis].incoming >= 0:
            continue
        moves[bar.name] = shift
        sweep.append(
            _Path(
                bar.name,
                bar.diameter,
                [
                    (x + shift, y, z) if i == 0 else (x, y + shift, z)
                    for x, y, z in bar.points
                ],
                bar.sagitta,
            )
        )
    if not sweep:
        return {
            "status": "HOLD",
            "reason": "Through bar threading and erection sequence unresolved",
        }
    check = clearance(product(sweep, hoops), target_mm=0, allocation_mm=budget.envelope)
    return {
        "status": "FAIL" if check["status"] == "COLLISION" else "HOLD",
        "sequence": "hoops fixed before axial insertion",
        "shift_mm": moves[check["parts"][0]],
        "witness": check,
    }


def _closure(lift: float, d: float, budget: Placement) -> _Record:
    # The 135-degree end arcs share a quadrant in plan. This checks that
    # quadrant only, with independently displaced ends of the closure.
    gap = lift - d
    adverse = gap - 2 * (budget.envelope + budget.station_mm)
    return {
        "overlap_quadrant_gap_mm": gap,
        "adverse_mm": adverse,
        "status": "COLLISION" if gap < 0 else "TOLERANCE" if adverse < 0 else "CLEAR",
    }


def _same_lane_x(
    arms: dict[str, Arm], stack: _Record, budget: Placement
) -> _Record | None:
    """Necessary reach under a *vertical* common X lane, irrespective of tilted trials."""
    x, y = arms["X"].cage, arms["Y"].cage
    if not arms["X"].incoming or arms["Y"].incoming:
        return None
    width = stack["b_mm"]
    steel = stack["reinforcement"]
    limit = (
        width
        - steel["nominal_cover_mm"]
        - steel["tie"]["diameter_mm"]
        - x.diameter_mm / 2
    )
    radius = 30.0
    separation = x.diameter_mm + budget.longitudinal_gap_mm
    _, _, required = required_return_mm(x.diameter_mm, 25, 500)
    # A shorter return must clear the opposing horizontal bar. Each
    # straight tail must cross its near Y layer and overlap the other tail.
    constant = x.top_mm + 2 * radius + required + budget.cut_short_mm
    if not x.top_mm + radius <= y.top_mm <= x.depth_mm / 2 <= constant - limit:
        return None
    minimum = constant - (x.depth_mm - x.top_mm - separation)
    centres = [width / 2 + u - y.width_mm / 2 for u in y.x_mm]
    reach = minimum
    for u in centres:
        if u - separation < reach < u + separation:
            reach = u + separation
    return {
        "minimum_mm": minimum,
        "through_centres_mm": centres,
        "separation_mm": separation,
        "first_mm": reach,
        "second_min_mm": reach + separation,
        "available_mm": limit,
        "status": "INFEASIBLE" if reach + separation > limit else "HOLD",
    }


def route_joint(
    *,
    arms: dict[str, Arm],
    stack: _Record,
    cage: _Record,
    roof: bool,
    route: Route,
    budget: Placement,
    record_paths: bool = False,
) -> _Record:
    """Generate one fixed-section route, keeping longitudinal and installed fit separate."""
    spans = {"X": stack["b_mm"], "Y": stack["D_mm"]}
    if (
        stack["materials"] != {"fck_nmm2": 25, "fy_nmm2": 500}
        or stack["reinforcement"]["layout"] != "eight_bar"
        or route.pitch_mm <= 0
        or stack["reinforcement"]["tie"]["diameter_mm"] != 8
        or len(cage["bars"]) != 8
        or min(spans.values()) <= 0
        or (route.column_turn == "straight") != (route.column_tail_mm == 0)
    ):
        raise ValueError(
            "Expected uniform M25/Fe500 eight-bar stack and consistent route"
        )
    bars, links, slab, anchors = _beams(arms, spans, route, budget)
    stems, columns, termination = _columns(stack, cage, roof, route, budget)
    hoops, crosses, restraint = _ties(stack, cage, roof, route, budget)
    ties = hoops + crosses
    gap = budget.longitudinal_gap_mm
    envelope = budget.envelope
    # Do not subject intentional bar-to-link contact to the longitudinal gap.
    isolated = clearance(
        combinations(bars + stems, 2), target_mm=gap, allocation_mm=envelope
    )
    checks = {
        "beam_beam": clearance(
            combinations(bars, 2), target_mm=gap, allocation_mm=envelope
        ),
        "column_beam": clearance(
            product(columns, bars), target_mm=gap, allocation_mm=envelope
        ),
        "column_column": clearance(
            combinations(columns, 2), target_mm=gap, allocation_mm=envelope
        ),
        "hoop_beam": clearance(
            product(hoops, bars), target_mm=0, allocation_mm=envelope
        ),
        "cross_beam": clearance(
            product(crosses, bars), target_mm=0, allocation_mm=envelope
        ),
        "tie_column": clearance(
            product(ties, columns), target_mm=0, allocation_mm=envelope
        ),
        "tie_tie": clearance(
            combinations(ties, 2), target_mm=0, allocation_mm=envelope
        ),
        "link_beam": clearance(
            product(links, bars), target_mm=0, allocation_mm=envelope
        ),
        "link_column": clearance(
            product(links, columns), target_mm=0, allocation_mm=envelope
        ),
        "link_tie": clearance(
            product(links, ties), target_mm=0, allocation_mm=envelope
        ),
        "link_link": clearance(
            combinations(links, 2), target_mm=0, allocation_mm=envelope
        ),
    }
    if slab:
        checks["slab_steel"] = clearance(
            chain(combinations(slab, 2), product(slab, columns + bars)),
            target_mm=0,
            allocation_mm=envelope,
        )
        checks["slab_links"] = clearance(
            product(slab, ties + links), target_mm=0, allocation_mm=envelope
        )
    insertion = _insertion(bars, hoops, arms, spans, anchors, budget)
    closures = {
        "hoop_closure": _closure(route.lift_mm, hoops[0].diameter, budget),
        "link_closure": _closure(route.lift_mm, links[0].diameter, budget),
    }
    blocked = [
        key
        for key, row in {**checks, **closures}.items()
        if row["status"] in ("COLLISION", "BELOW_TARGET", "TOLERANCE")
    ]
    if insertion["status"] == "FAIL":
        blocked.append("assembly")
    if any(
        a["length_ok"] is False or a.get("end_cover_ok") is False
        for a in anchors.values()
    ):
        blocked.append("beam_ends")
    if termination.get("full_tension_length_ok") is False:
        blocked.append("full_tension_trial")
    if any(v is False for k, v in restraint.items() if k.endswith("_ok")):
        blocked.append("hoop_detail")
    result: _Record = {
        "status": "FAIL" if blocked else "HOLD",
        "eligible": False,
        "first_obstruction": blocked[0] if blocked else None,
        "blocked": blocked,
        "longitudinal_screen": isolated,
        "clearances": checks,
        "assembly": insertion,
        "closures": closures,
        "beam_ends": anchors,
        "column_ends": termination,
        "confinement": restraint,
        "slab": "CROSSING_TRIAL" if slab else "HOLD",
        "joint_shear": "HOLD",
    }
    result["beam_links"] = {
        axis: {
            "first_mm": 25,
            "diameter_mm": a.cage.link_mm,
            "inner_radius_mm": 25 - a.cage.link_mm / 2,
            "tail_mm": 100,
            "tail_after_shortening_ok": 100 - budget.cut_short_mm
            >= link_tail_mm(a.cage.link_mm),
            "adverse_cover_mm": min(a.cage.x_mm[0], a.cage.top_mm)
            - a.cage.diameter_mm / 2
            - a.cage.link_mm
            - budget.envelope,
            "pitch_mm": a.cage.pitch_mm,
            "torsion_limit_mm": a.cage.torsion_pitch_limit_mm(),
            "zone": "HOLD",
        }
        for axis, a in arms.items()
    }
    result["vertical_lane_bound"] = _same_lane_x(arms, stack, budget)
    if record_paths:
        result["paths"] = {
            p.name: {
                "diameter_mm": p.diameter,
                "points_mm": p.points,
                "sagitta_mm": p.sagitta,
                "station_allowance_mm": p.extra_station_allowance,
            }
            for p in bars + columns + links + slab + ties
        }
    return result
