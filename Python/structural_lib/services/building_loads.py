# SPDX-License-Identifier: MIT
"""Reconcile supplied gravity paths against an independently retained frame scope."""

from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from math import fsum, isfinite
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.codes.is456.staircase import (
    StairSpanDirection,
    StairSupportCase,
    StraightFlightActionInput,
    StraightFlightLoads,
    StraightFlightStairGeometry,
    analyze_straight_flight_actions,
)
from structural_lib.core.errors import InputContractError
from structural_lib.core.frame_equilibrium import (
    BEAM_COMPONENTS,
    Patch,
    beam_face_to_end,
    beam_stations,
)

from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error
from .contracts.family_f2 import StaircaseInputV1
from .contracts.frame_actions import (
    FrameCapture,
    FrameMember,
    bound_capture,
    checked_pair,
)

_XYZ = Annotated[list[float], Field(min_length=3, max_length=3)]
_Six = Annotated[list[float], Field(min_length=6, max_length=6)]
_Positive = Annotated[float, Field(gt=0)]
_Path = tuple[str, str, str, float, float]
_Point = tuple[str, str, str]


class _Panel(StrictPublicModel):
    level: Literal["L1", "RF"]
    boundary: Annotated[list[Identifier], Field(min_length=4, max_length=4)]
    pressure_kpa: _Positive


class _Opening(StrictPublicModel):
    id: Identifier
    panel: Identifier
    span: Literal["full_y"]
    start_mm: _Positive
    end_mm: _Positive


class _Stair(StrictPublicModel):
    lower: Identifier
    upper: Identifier
    lower_xyz_mm: _XYZ
    upper_xyz_mm: _XYZ
    request: StaircaseInputV1


class _Scope(StrictPublicModel):
    basis: dict[str, Any]
    cases: dict[str, Any]
    members: dict[Identifier, FrameMember]
    faces_mm: dict[
        Identifier, Annotated[list[float], Field(min_length=2, max_length=2)]
    ]
    incidents: dict[Identifier, dict[Identifier, Literal["i", "j"]]]
    bases: dict[Identifier, Identifier]
    panels: dict[Identifier, _Panel]
    strip_direction: Literal["Y"]
    opening: _Opening | None
    stair: _Stair | None
    units: dict[Identifier, Identifier]
    net_beam_kn_m: _Positive
    column_top_kn: _Positive | None = None
    column_member_kn_m: dict[Identifier, _Positive] | None = None
    roof_nodes: list[Identifier]
    roof_node_kn: _XYZ
    walls_kn_m: dict[Identifier, _Positive]
    parapets_kn_m: dict[Identifier, _Positive]
    gravity_factor: Identifier
    lateral_factor: Identifier


class _Line(StrictPublicModel):
    row_id: Identifier
    kind: Identifier
    source: Identifier
    destination: Identifier
    start_mm: float
    end_mm: float
    kn_m: float


class _Node(StrictPublicModel):
    row_id: Identifier
    kind: Identifier
    source: Identifier
    destination: Identifier
    force_kn: _XYZ


class _Seat(StrictPublicModel):
    destination: Identifier
    xyz_mm: _XYZ
    reaction_kn: _Positive


class _Capture(FrameCapture):
    schema_version: Literal["building-loads/v1"]
    lines: list[_Line]
    nodal: list[_Node]
    stair_seats: dict[Identifier, _Seat]
    support_units: dict[Identifier, Identifier]
    reactions: dict[Identifier, dict[Identifier, _Six]]


class _BlockedError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _check(ok: bool, code: str, message: str) -> None:
    if not ok:
        raise _BlockedError(code, message)


def _close(a: float, b: float) -> bool:
    return isfinite(a) and isfinite(b) and abs(a - b) <= 1e-7 + abs(b) * 1e-9


def _geometry(s: _Scope, d: _Capture) -> dict[str, float]:
    _check(
        d.members == s.members
        and {k: v.model_dump() for k, v in d.cases.items()} == s.cases
        and d.components == ["Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"]
        and d.reactions.keys() == d.cases.keys()
        and all(r.keys() == s.bases.keys() for r in d.reactions.values()),
        "CAPTURE",
        "Frame, selectors, units or base reactions differ from scope.",
    )
    actual: dict[str, dict[str, str]] = defaultdict(dict)
    spans = {}
    positions: dict[tuple[float, ...], str] = {}
    edges: set[tuple[str, str]] = set()
    for name, m in d.members.items():
        edge = m.i_node, m.j_node
        _check(edge not in edges, "GEOMETRY", f"Repeated physical member {name}.")
        edges.add(edge)
        for node, point in ((m.i_node, m.i_mm), (m.j_node, m.j_mm)):
            _check(
                positions.setdefault(tuple(point), node) == node,
                "GEOMETRY",
                f"Coincident joint identities at {node}.",
            )
        actual[m.i_node][name] = "i"
        actual[m.j_node][name] = "j"
        dx, dy, dz = (b - a for a, b in zip(m.i_mm, m.j_mm, strict=True))
        if name in s.faces_mm:
            a, b = s.faces_mm[name]
            _check(
                dz == 0
                and ((dx > 0 and dy == 0) or (dy > 0 and dx == 0))
                and 0 < a < b < dx + dy,
                "GEOMETRY",
                name,
            )
            spans[name] = dx + dy
        else:
            _check(dx == dy == 0 and dz > 0, "GEOMETRY", name)
    _check(
        spans.keys() == s.faces_mm.keys()
        and len(set(s.bases.values())) == len(s.bases)
        and set(s.bases.values()).isdisjoint(s.incidents)
        and actual.keys() == s.incidents.keys() | set(s.bases.values())
        and all(actual[n] == v for n, v in s.incidents.items())
        and all(
            list(actual[n].values()) == ["i"] and not spans.keys() & actual[n].keys()
            for n in s.bases.values()
        ),
        "GEOMETRY",
        "Missing or misconnected joint, column or fixed base.",
    )
    levels = sorted({d.members[name].i_mm[2] for name in spans})
    _check(len(levels) == 2, "GEOMETRY", "Require two distinct beam levels.")
    roof = {node for (_, _, z), node in positions.items() if z == levels[1]}
    _check(
        len(set(s.roof_nodes)) == len(s.roof_nodes) and set(s.roof_nodes) <= roof,
        "LOAD_PATH",
        "Roof actions require distinct joints on the upper level.",
    )
    elevation = dict(zip(("L1", "RF"), levels, strict=True))
    _check(
        all(
            d.members[p.boundary[0]].i_mm[2] == elevation[p.level]
            for p in s.panels.values()
        ),
        "GEOMETRY",
        "Panel level differs from its bearing elevation.",
    )
    return spans


def _stair(st: _Stair, g: float) -> dict[str, Any]:
    request = st.request
    geo = request.geometry_topology
    params = geo.model_dump()
    params.update(
        support_case=StairSupportCase(geo.support_case),
        span_direction=StairSpanDirection(geo.span_direction),
    )
    loads = request.actions.model_dump()
    loads.update(
        ultimate_load_factor=g,
        load_basis_reference=request.identity_source.load_basis_reference,
    )
    result = analyze_straight_flight_actions(
        StraightFlightActionInput(
            geometry=StraightFlightStairGeometry(**params),
            loads=StraightFlightLoads(**loads),
        )
    )
    return {
        "reactions_kn": [
            result.lower_support_reaction_kn,
            result.upper_support_reaction_kn,
        ],
        "total_kn": result.total_factored_load_kn,
        "peak_mm": result.maximum_moment_location_mm,
        "peak_knm": result.maximum_factored_moment_knm,
        "pressures_kpa": [
            result.lower_landing_factored_load_kn_per_m2,
            result.flight_factored_load_kn_per_m2,
            result.upper_landing_factored_load_kn_per_m2,
        ],
        "source_refs": list(result.source_refs),
    }


def _seats(
    s: _Scope, d: _Capture, spans: dict[str, float], lines: dict[_Path, float]
) -> None:
    st = s.stair
    _check(
        d.stair_seats.keys() == ({"lower", "upper"} if st else set()),
        "STAIR_SUPPORT",
        "Every declared flight needs both seats.",
    )
    required = set(s.bases)
    if st:
        geo = st.request.geometry_topology
        length = (
            geo.lower_landing_effective_length_mm
            + geo.going_mm
            + geo.upper_landing_effective_length_mm
        )
        rise = geo.going_mm * geo.riser_mm / geo.tread_mm
        width = geo.flight_width_mm
        _check(
            st.upper in spans
            and st.lower not in required
            and st.lower not in d.members
            and st.lower not in s.incidents
            and st.request.actions.lower_landing_load_share == 1
            and st.request.actions.upper_landing_load_share == 1,
            "STAIR_SUPPORT",
            "Require separate lower support and full landing loads.",
        )
        required.add(st.lower)
        beam = d.members[st.upper]
        x, y, z = beam.i_mm
        centre = spans[st.upper] / 2
        _check(
            beam.j_mm[1] == y
            and width <= 2 * centre
            and st.upper_xyz_mm == [x + centre, y, z]
            and st.lower_xyz_mm == [x + centre, y - length, z - rise]
            and z - rise == 0,
            "STAIR_SUPPORT",
            "Require a +Y flight to the centre of the +X beam from grade.",
        )
        low, high = _stair(st, 1.0)["reactions_kn"]
        for name, dest, point, value in (
            ("lower", st.lower, st.lower_xyz_mm, low),
            ("upper", st.upper, st.upper_xyz_mm, high),
        ):
            seat = d.stair_seats[name]
            _check(
                seat.destination == dest
                and seat.xyz_mm == point
                and _close(seat.reaction_kn, value),
                "STAIR_SUPPORT",
                name,
            )
        member = st.request.identity.member_id
        if not member or member in d.members:
            raise _BlockedError("STAIR_SUPPORT", "Require a distinct stair member ID.")
        lines[
            "stair",
            member,
            st.upper,
            centre - width / 2,
            centre + width / 2,
        ] = (
            high * 1000 / width
        )
    _check(
        d.support_units == s.units
        and (
            not (st or s.units)
            or (
                s.units.keys() == required
                and len(set(s.units.values())) == len(required)
            )
        ),
        "SUPPORT_UNIT",
        "Use one distinct reviewed destination per support in this profile.",
    )


def _paths(
    s: _Scope, d: _Capture, spans: dict[str, float]
) -> dict[str, dict[str, float]]:
    """Independently reconstruct expected source, recipient and loaded interval."""
    lines: dict[_Path, float] = {
        ("net_beam", m, m, 0, length): s.net_beam_kn_m for m, length in spans.items()
    }
    _seats(s, d, spans, lines)
    for kind, loads in (("wall", s.walls_kn_m), ("parapet", s.parapets_kn_m)):
        for m, w in loads.items():
            lines[kind, m, m, 0, spans[m]] = w
    opening = s.opening
    _check(
        opening is None or opening.panel in s.panels,
        "GEOMETRY",
        "Opening outside scheduled panels.",
    )
    panels = {}
    occupied: set[tuple[str, int]] = set()
    for k, panel in s.panels.items():
        a, b, c, e = (d.members[n] for n in panel.boundary)
        first, left, last, right = panel.boundary
        _check(
            a.i_node == b.i_node
            and c.i_node == b.j_node
            and a.j_node == e.i_node
            and c.j_node == e.j_node
            and a.j_mm[0] > a.i_mm[0]
            and b.j_mm[1] > b.i_mm[1]
            and len(set(panel.boundary)) == 4
            and spans[left] == spans[right]
            and spans[first] == spans[last],
            "GEOMETRY",
            k,
        )
        # The same interior edge can receive one bay on each side. A new
        # source ID cannot assign a second panel to an already occupied side.
        for side, edge in enumerate(panel.boundary):
            _check(
                (edge, side) not in occupied,
                "DUPLICATE_LOAD",
                f"{k} repeats the same panel side of {edge}.",
            )
            occupied.add((edge, side))
        width = spans[first]
        run = spans[left] / 1000
        intervals = [(0.0, width)]
        if opening and opening.panel == k:
            lo, hi = opening.start_mm, opening.end_mm
            _check(
                lo < hi < width and lo + hi == width,
                "GEOMETRY",
                "Only a centred full-strip slot is supported.",
            )
            intervals = [(0.0, lo), (hi, width)]
        for m in (first, last):
            for x1, x2 in intervals:
                lines["strip", k, m, x1, x2] = panel.pressure_kpa * run / 2
        area = run * fsum(v - u for u, v in intervals) / 1000
        panels[k] = {
            "area_m2": area,
            "total_kn": area * panel.pressure_kpa,
            "strip_knm_m": panel.pressure_kpa * run**2 / 8,
        }

    # Exactly one weight model. The independent scope owns the magnitude.
    # The capture must exhibit each application on its own physical path.
    columns = d.members.keys() - spans.keys()
    points: dict[_Point, list[float]] = {}
    if s.column_member_kn_m is not None:
        _check(
            s.column_top_kn is None and s.column_member_kn_m.keys() == columns,
            "LOAD_PATH",
            "Require one uniform load per column and no top weights.",
        )
        for name, intensity in s.column_member_kn_m.items():
            member = d.members[name]
            height = member.j_mm[2] - member.i_mm[2]
            lines["column", name, name, 0, height] = intensity
    elif s.column_top_kn is not None:
        for name in columns:
            points["column", name, d.members[name].j_node] = [0, 0, -s.column_top_kn]
    else:
        raise _BlockedError("LOAD_PATH", "Column self-weight ownership is missing.")
    for n in s.roof_nodes:
        points["lateral", n, n] = s.roof_node_kn
    seen_lines = {
        (r.kind, r.source, r.destination, r.start_mm, r.end_mm): r.kn_m for r in d.lines
    }
    seen_points = {(v.kind, v.source, v.destination): v.force_kn for v in d.nodal}
    _check(
        len(seen_lines) == len(d.lines)
        and len(seen_points) == len(d.nodal)
        and len({r.row_id for r in d.lines} | {v.row_id for v in d.nodal})
        == len(d.lines) + len(d.nodal),
        "DUPLICATE_LOAD",
        "Repeated source path, joint assignment or application identity.",
    )
    if lines.keys() != seen_lines.keys():
        missing = sorted(lines.keys() - seen_lines.keys())
        extra = sorted(seen_lines.keys() - lines.keys())
        raise _BlockedError("LOAD_PATH", f"Missing {missing}, unexpected {extra}")
    for key, w in lines.items():
        _check(_close(seen_lines[key], w), "LOAD_PATH", str(key))
    _check(points == seen_points, "LOAD_PATH", "Incorrect nodal load.")
    return panels


def _joint_transfers(
    scope: _Scope,
    data: _Capture,
    case: str,
    beams: dict[str, dict[str, list[float]]],
    columns: dict[str, list[list[float]]],
    patches: dict[str, list[Patch]],
    applied: dict[str, list[float]],
) -> dict[str, Any]:
    """Retain and reconcile the actual design cuts with each centred joint."""
    result = {}
    for node, incident in scope.incidents.items():
        ends: dict[str, Any] = {}
        origin: list[float] = []
        for name, end in incident.items():
            member = data.members[name]
            dx, dy, dz = (b - a for a, b in zip(member.i_mm, member.j_mm, strict=True))
            span = dx + dy + dz
            far = end == "j"
            origin = member.j_mm if far else member.i_mm
            terminal = span if far else 0.0
            raw = data.rows[case][name][6:] if far else data.rows[case][name][:6]
            axis: Literal["X", "Y", "Z"]
            if name in beams:
                axis = "X" if dx else "Y"
                face = beams[name][end + "_face"]
                station, *cut = face
                _check(
                    _close(station, scope.faces_mm[name][int(far)]),
                    "CUT_TRANSFER",
                    f"{case}/{node}/{name}/{end} does not use the scheduled face.",
                )
                recovered, weight, first = beam_face_to_end(
                    face, axis, end, span, patches[name]
                )
            else:
                axis = "Z"
                station = terminal
                cut = columns[name][int(far)]
                recovered = [-v for v in cut] if far else cut.copy()
                weight = first = 0.0
            _check(
                all(_close(x, y) for x, y in zip(recovered, raw, strict=True)),
                "CUT_TRANSFER",
                f"{case}/{node}/{name}/{end} cut differs from the captured end.",
            )
            ends[name] = {
                "element_id": member.element_id,
                "axis": axis,
                "end": end,
                "station_side": "before" if far else "after",
                "station_mm": station,
                "offset_from_node_mm": station - terminal,
                "cut": cut,
                "stub_downward_kn": weight,
                "stub_first_moment_knm": first,
                "recovered_joint_on_element": recovered,
                "joint_on_element": raw,
                "element_on_joint": [-v for v in raw],
            }
        residual = [
            fsum([load, *(row["element_on_joint"][i] for row in ends.values())])
            for i, load in enumerate(applied[node])
        ]
        _check(
            all(_close(v, 0) for v in residual),
            "JOINT_BALANCE",
            f"{case}/{node} residual {residual}",
        )
        result[node] = {
            "origin_mm": origin,
            "selector": data.cases[case].model_dump(),
            "nodal_on_joint": applied[node],
            "ends": ends,
            "residual": residual,
        }
    return result


def _case(
    s: _Scope,
    d: _Capture,
    k: str,
    panels: dict[str, dict[str, float]],
    *,
    include_load_breaks: bool,
) -> dict[str, Any]:
    factors = d.cases[k].factors
    g, h = factors[s.gravity_factor], factors[s.lateral_factor]
    _check(
        len(factors) == 2 and s.gravity_factor != s.lateral_factor and g > 0,
        "CAPTURE",
        k,
    )
    stair = _stair(s.stair, g) if s.stair else {}
    lower, upper = stair.get("reactions_kn", (0.0, 0.0))
    weights = {
        "L1": 0.0,
        "RF": 0.0,
        "net_beam": 0.0,
        "wall": 0.0,
        "parapet": 0.0,
        "column": 0.0,
        "stair_upper": 0.0,
        "stair_lower": lower,
    }
    patches: dict[str, list[Patch]] = defaultdict(list)
    for r in d.lines:
        a, b, w = r.start_mm / 1000, r.end_mm / 1000, r.kn_m * g
        patches[r.destination].append((a, b, w))
        kind = (
            s.panels[r.source].level
            if r.kind == "strip"
            else "stair_upper" if r.kind == "stair" else r.kind
        )
        weights[kind] += (b - a) * w
    _check(_close(weights["stair_upper"], upper), "STAIR_SUPPORT", k)

    applied = {node: [0.0] * 6 for node in s.incidents}
    residual = {node: [0.0] * 6 for node in s.bases.values()}
    for node in d.nodal:
        factor = h if node.kind == "lateral" else g
        for i, value in enumerate(node.force_kn):
            applied[node.destination][i] += factor * value
        if node.kind == "column":
            weights["column"] -= g * node.force_kn[2]
    for support, values in d.reactions[k].items():
        for i, value in enumerate(values):
            residual[s.bases[support]][i] -= value

    beams = {}
    columns = {}
    column_gravity = {}
    for name, m in d.members.items():
        loads = patches.get(name, [])
        # Full spans, centred seat and symmetric slot all have resultant at L/2.
        gravity = fsum((b - a) * w for a, b, w in loads)
        pair = checked_pair(d, k, name, downward_kn=gravity)
        if m.i_node in residual:
            for i, value in enumerate(pair[:6]):
                residual[m.i_node][i] += value
        if name in s.faces_mm:
            beams[name] = beam_stations(
                pair,
                "X" if m.j_mm[0] > m.i_mm[0] else "Y",
                s.faces_mm[name],
                loads,
                include_load_breaks=include_load_breaks,
            )
        else:
            # D07 upper-piece convention at both ends of a vertical member.
            columns[name] = [pair[:6], [-v for v in pair[6:]]]
            column_gravity[name] = {
                "upper_node_kn": (s.column_top_kn or 0.0) * g,
                "uniform_resultant_kn": gravity,
                "p_i_minus_p_j_kn": pair[2] + pair[8],
            }
    for joint, errors in residual.items():
        _check(
            all(_close(v, 0) for v in errors),
            "JOINT_BALANCE",
            f"{k}/{joint} residual {errors}",
        )
    joints = _joint_transfers(s, d, k, beams, columns, patches, applied)
    vertical = {}
    for n, joint in joints.items():
        # The legacy residuals act on the members. Report the same balance
        # from the node's perspective in the vertical transfer summary.
        residual[n] = [-v for v in joint["residual"]]
        transfer = {
            "x_beams": 0.0,
            "y_beams": 0.0,
            "upper_column": 0.0,
            "lower_column": 0.0,
            "direct_nodal": -joint["nodal_on_joint"][2],
            "residual": joint["residual"][2],
        }
        for leg in joint["ends"].values():
            force = leg["element_on_joint"][2]
            if leg["axis"] == "Z":
                if leg["end"] == "j":
                    transfer["lower_column"] += force
                else:
                    transfer["upper_column"] -= force
            else:
                transfer["x_beams" if leg["axis"] == "X" else "y_beams"] -= force
        vertical[n] = transfer
    frame = [fsum(row[i] for row in d.reactions[k].values()) for i in range(3)]
    _check(_close(frame[2] + lower, fsum(weights.values())), "LOAD_PATH", k)
    return {
        "selector": d.cases[k].model_dump(),
        "weights_kn": weights,
        "frame_reaction_kn": frame,
        "total_gravity_kn": fsum(weights.values()),
        "stair": stair,
        "panels": {
            name: {
                "area_m2": v["area_m2"],
                "total_kn": v["total_kn"] * g,
                "strip_knm_m": v["strip_knm_m"] * g,
            }
            for name, v in panels.items()
        },
        "beams": beams,
        "columns": columns,
        "column_self_weight": column_gravity,
        "joint_vertical_kn": vertical,
        "joint_actions": joints,
        "supports": d.reactions[k],
        "joint_count": len(residual),
        "residuals": residual,
        "mz_outside_zero_torsion_scope": sorted(
            name for name, row in d.reactions[k].items() if row[5] != 0.0
        ),
    }


def _joint_actions(
    frame: dict[str, Any], node: str, *, width_mm: float, depth_mm: float
) -> dict[str, Any]:
    """Bind both joint review routes to the same physical column faces."""
    cases = {k: row["joint_actions"][node] for k, row in frame["cases"].items()}
    # The frame schedule owns one common geometry for every case.
    for name, end in next(iter(cases.values()))["ends"].items():
        if end["axis"] != "Z":
            size = width_mm if end["axis"] == "X" else depth_mm
            if abs(2 * abs(end["offset_from_node_mm"]) - size) > 1e-6:
                raise ValueError(
                    f"{node}/{name} face does not coincide with the column"
                )
    return cases


def reconcile_building_loads_v1(
    capture: bytes,
    *,
    scope: bytes,
    scope_sha256: str,
    expected_sha256: str,
    include_load_breaks: bool = False,
) -> dict[str, Any]:
    """Check one retained two-level load schedule against a separate export.

    Supply reviewed digests independently. Only fixed bases, upright columns,
    horizontal +X/+Y beams, simply supported Y strips and an optional exterior
    straight flight are covered. The explicit line and node schedules describe
    loads already included in the frame. Use column_top_kn for upper-node
    weights or column_member_kn_m with one full-height line per segment and
    independently solved cuts. No stiffness, resistance or foundation
    decisions are made here. Set include_load_breaks to add every interior
    patch boundary. Joint actions use global XYZ at the node, positive
    onto the joint. The recorded member cuts use the beam or column
    convention. A blocked capture yields no usable partial cases.
    """
    result: dict[str, Any] = {
        "trace": "HOLD",
        "building_status": "HOLD",
        "cases": {},
        "capture_sha256": sha256(capture).hexdigest(),
        "scope_sha256": sha256(scope).hexdigest(),
    }
    try:
        _check(
            result["scope_sha256"] == scope_sha256,
            "SCOPE",
            "Schedule differs from the retained scope.",
        )
        s = model_validate_json_or_error(_Scope, scope)
        d = bound_capture(_Capture, capture, s.basis, expected_sha256)
        spans = _geometry(s, d)
        panels = _paths(s, d, spans)
        cases = {
            name: _case(s, d, name, panels, include_load_breaks=include_load_breaks)
            for name in d.cases
        }
    except (InputContractError, ValueError, KeyError) as exc:
        result["issue"] = {"code": getattr(exc, "code", "CAPTURE"), "message": str(exc)}
    else:
        inventory = [*s.members, *s.panels, *s.incidents, *s.bases]
        result.update(
            trace="RECONCILED",
            column_weight_application=(
                "upper_node" if s.column_top_kn is not None else "uniform_member"
            ),
            basis=d.basis.model_dump(),
            source=d.source,
            inventory=sorted(inventory),
            inventory_count=len(inventory),
            cases=cases,
            support_units=d.support_units,
            stair_seats={n: v.model_dump() for n, v in d.stair_seats.items()},
            line_applications=[line.model_dump() for line in d.lines],
            joint_applications=[row.model_dump() for row in d.nodal],
            beam_components=list(BEAM_COMPONENTS),
            column_components=[
                "vx_kn",
                "vy_kn",
                "p_kn",
                "mx_knm",
                "my_knm",
                "torsion_knm",
            ],
            support_components=d.components,
            station_convention="i to j, 1 along beam, 2 +Z, 3 = 1 cross 2, compression positive, sagging negative M3",
            column_convention="upper piece, i then j, compression positive",
            support_convention="support on frame, global XYZ",
        )
    return result
