# SPDX-License-Identifier: MIT
"""Trace a two-span line in a supplied frame with gravity already in the analysis."""

from __future__ import annotations

from hashlib import sha256
from math import dist, isfinite
from typing import Any, Literal

from pydantic import Field

from structural_lib.beam.semantics import semantic_hash
from structural_lib.core.analysis_snapshot import StationSide
from structural_lib.core.errors import InputContractError

from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel
from .contracts.frame_actions import FrameCapture, bound_capture, checked_pair


class _Panel(StrictPublicModel):
    boundary: list[Identifier] = Field(min_length=4, max_length=4)
    pressure_kn_m2: float = Field(gt=0)


class _Capture(FrameCapture):
    schema_version: Literal["slab-beam-line/v1"]
    member_loading: Literal["included_uniform_y_strips_and_net_beam_weight"]
    gravity_factor: Identifier
    net_beam_kn_m: float = Field(ge=0)
    panels: dict[Identifier, _Panel] = Field(min_length=4, max_length=4)
    line: list[Identifier] = Field(min_length=2, max_length=2)
    support_width_x_mm: float = Field(gt=0)
    reinforcement_revision: Identifier


def _layout(data: _Capture) -> dict[str, dict[str, Any]]:
    """Resolve four bays by connectivity. Boundary order never assigns a load."""
    if not set(data.line) <= data.members.keys():
        raise ValueError("Missing line member.")
    left, right = (data.members[m] for m in data.line)
    if left.j_node != right.i_node:
        raise ValueError("The two spans must connect at one support.")

    # A single flat two-by-two group of gross bays with shared physical edges.
    edges: dict[tuple[str, str], str] = {}
    points: dict[tuple[float, ...], str] = {}
    for name, m in data.members.items():
        x, y, z = m.i_mm
        u, v, w = m.j_mm
        if z != w or not ((u > x and v == y) or (u == x and v > y)):
            raise ValueError(f"{name} must run in +X or +Y at one level.")
        for point, node in ((m.i_mm, m.i_node), (m.j_mm, m.j_node)):
            if points.setdefault(tuple(point), node) != node:
                raise ValueError("Duplicate node at a physical corner.")
        if edges.setdefault((m.i_node, m.j_node), name) != name:
            raise ValueError("Duplicate physical member.")
    if len(points) != 9 or len(edges) != 12:
        raise ValueError("Require exactly four adjacent bays and all twelve edges.")

    panels = {}
    occupied = set()
    used = set()
    for name, panel in data.panels.items():
        boundary = set(panel.boundary)
        if len(boundary) != 4 or not boundary <= data.members.keys():
            raise ValueError(f"{name} needs four distinct known edges.")
        supports = sorted(
            (k for k in boundary if data.members[k].i_mm[0] < data.members[k].j_mm[0]),
            key=lambda k: data.members[k].i_mm[1],
        )
        if len(supports) != 2 or len(set(supports).intersection(data.line)) != 1:
            raise ValueError(
                f"{name} must bear on one line span and one opposite X edge."
            )
        bottom, top = (data.members[k] for k in supports)
        for pair in ((bottom.i_node, top.i_node), (bottom.j_node, top.j_node)):
            if edges.get(pair) not in boundary.difference(supports):
                raise ValueError(f"{name} does not form a closed rectangular panel.")
        for side, edge in enumerate(supports):
            if (edge, side) in occupied:
                raise ValueError(f"Two panels claim the same side of {edge}.")
            occupied.add((edge, side))
        used.update(boundary)
        span = (top.i_mm[1] - bottom.i_mm[1]) / 1000
        length = (bottom.j_mm[0] - bottom.i_mm[0]) / 1000
        panels[name] = {
            "bearing_edges": supports,
            "span_y_m": span,
            "area_m2": length * span,
            "pressure_kn_m2": panel.pressure_kn_m2,
        }
    if used != data.members.keys():
        raise ValueError("Unassigned frame edge.")
    return panels


def _loads(
    data: _Capture, case: str, layout: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    """Reconcile every analysed edge, including the transverse zero-share controls."""
    g = data.cases[case].factors.get(data.gravity_factor, 0)
    if g <= 0:
        raise ValueError(f"{case} requires a positive gravity factor.")
    panels = {}
    for name, panel in layout.items():
        q = g * panel["pressure_kn_m2"]
        span = panel["span_y_m"]
        panels[name] = {
            "total_kn": q * panel["area_m2"],
            "per_edge_kn_m": q * span / 2,
            "strip_knm_m": q * span * span / 8,
        }
    members = {}
    for name, m in data.members.items():
        length = dist(m.i_mm, m.j_mm) / 1000
        shares = {
            k: panels[k]["per_edge_kn_m"]
            for k, p in layout.items()
            if name in p["bearing_edges"]
        }
        net = g * data.net_beam_kn_m
        w = net + sum(shares.values())
        pair = checked_pair(data, case, name, downward_kn=w * length)
        members[name] = {
            "length_m": length,
            "panels_kn_m": shares,
            "net_beam_kn_m": net,
            "total_kn_m": w,
            "vertical_ends_kn": pair[2] + pair[8],
            "source_pair": data.rows[case][name],
            "pair_kn_knm": pair,
        }
    return dict(**data.cases[case].model_dump(), panels=panels, members=members)


def _cuts(
    data: _Capture, digest: str, case: str, member: str, loads: dict[str, Any]
) -> list[dict[str, Any]]:
    segment = data.members[member]
    load = loads["members"][member]
    # The UDL was applied in the frame. Only subtract the part between i and the cut.
    p, fy, v, t, my, mz = load["pair_kn_knm"][:6]
    w = load["total_kn_m"]
    offset = data.support_width_x_mm / 2000
    near, far = offset, load["length_m"] - offset
    peak = v / w
    if not near < peak < far:
        raise ValueError(
            f"{case}/{member} has no interior zero-shear station between faces."
        )
    start = segment.i_mm[0] - data.members[data.line[0]].i_mm[0]
    cuts = []
    for label, x, node, side in (
        ("i_face", near, segment.i_node, StationSide.AFTER),
        ("sagging", peak, None, StationSide.CONTINUOUS),
        ("j_face", far, segment.j_node, StationSide.BEFORE),
    ):
        # Local 1=+X, 2=+Z, 3=-Y. Signed M3 is negative in sagging.
        mu = my + v * x - w * x * x / 2
        cut = {
            "p_kn": p,
            "v2_kn": v - w * x,
            "v3_kn": -fy,
            "t_knm": t,
            "m2_knm": mz - x * fy,
            "m3_knm": -mu,
        }
        if not all(map(isfinite, cut.values())) or (label == "sagging" and mu <= 0):
            raise ValueError(f"{case}/{member} outside the sagging-span profile.")
        identity = dict(
            capture_sha256=digest,
            member_id=member,
            element_id=segment.element_id,
            reinforcement_revision=data.reinforcement_revision,
            case_id=case,
            **data.cases[case].model_dump(),
            station=label,
            station_mm=x * 1000,
            line_station_mm=start + x * 1000,
            support_node=node,
            station_side=side.value,
        )
        cuts.append(
            dict(
                **identity,
                row_id=semantic_hash("beam_line_cut", identity),
                cut=cut,
                mu_sagging_positive_knm=mu,
                tension_face="bottom" if mu > 0 else "top" if mu < 0 else None,
                other_actions={
                    k: cut[k]
                    for k in ("p_kn", "v3_kn", "t_knm", "m2_knm")
                    if cut[k] != 0
                },
                engineering_status="NOT_EVALUATED",
            )
        )
    return cuts


def _governing(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Select actual concurrent rows and keep both sides of a numerical tie."""
    out: dict[str, Any] = {}
    for use in ("ultimate", "service"):
        subset = [r for r in rows if r["design_use"] == use]
        if not subset:
            continue
        out[use] = {}
        for name, key, sign in (
            ("hogging", "m3_knm", 1),
            ("sagging", "m3_knm", -1),
            ("vertical_shear", "v2_kn", 0),
        ):
            scored = []
            for r in subset:
                v = r["cut"][key]
                demand = v * sign if sign else abs(v)
                if demand > 0:
                    scored.append((demand, r["row_id"]))
            if scored:
                maximum = max(v for v, _ in scored)
                out[use][name] = [key_id for v, key_id in scored if maximum - v <= 1e-7]
    return out


def reconcile_slab_beam_line_v1(
    capture: bytes, *, current_basis: dict[str, Any], expected_sha256: str
) -> dict[str, Any]:
    """Trace already analysed Y strips through four rectangular bays into a +X line.

    Supply the independently reviewed JSON digest and current source basis.
    Geometry is in mm. The unfactored pressures (kN/m²) include slab weight.
    Net beam weight (kN/m) excludes the slab. Loads are for reconciliation
    only. No point, offset, partial or additional member loads are supported.
    A reconciled result covers equilibrium and signed demands, never design.
    """
    digest = sha256(capture).hexdigest()
    result: dict[str, Any] = {
        "schema_version": "slab-beam-review/v1",
        "capture_sha256": digest,
        "status": "BLOCKED",
        "engineering_status": "NOT_EVALUATED",
        "beam_status": "HOLD",
        "panel_status": "HOLD",
        "loads": {},
        "rows": [],
        "governing": {},
        "issues": [],
    }
    try:
        data = bound_capture(_Capture, capture, current_basis, expected_sha256)
        layout = _layout(data)
        loads = {case: _loads(data, case, layout) for case in data.cases}
        rows = [
            r
            for case in loads
            for member in data.line
            for r in _cuts(data, digest, case, member, loads[case])
        ]
    except InputContractError as exc:
        result["issues"] = [item.to_dict() for item in exc.issues]
    except ValueError as exc:
        result["issues"] = [{"code": "BEAM.LINE_ACTIONS_BLOCKED", "message": str(exc)}]
    else:
        result.update(
            status="RECONCILED",
            basis=data.basis.model_dump(),
            source=data.source,
            axes=data.axes,
            convention=data.convention,
            action_basis=data.action_basis,
            member_loading=data.member_loading,
            gravity_factor=data.gravity_factor,
            components=data.components,
            line=data.line,
            support_width_x_mm=data.support_width_x_mm,
            members={name: m.model_dump() for name, m in data.members.items()},
            cut_convention="1=+X 2=+Z 3=-Y compression positive sagging=-M3",
            layout=layout,
            loads=loads,
            rows=rows,
            governing=_governing(rows),
        )
    return result
