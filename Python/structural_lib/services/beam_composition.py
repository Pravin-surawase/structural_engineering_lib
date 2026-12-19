# SPDX-License-Identifier: MIT
"""Measure a straight two-span trial using the same cage and faces as the review."""

from __future__ import annotations

import json
import math
from decimal import Decimal
from typing import Any, TypeVar

from structural_lib import construction as c
from structural_lib.beam import bar_paths as paths
from structural_lib.beam.semantics import (
    EngineeringState,
    ExecutionState,
    OperationResult,
    plain,
    semantic_hash,
)
from structural_lib.codes.is456.beam.concurrent import ThroughCage
from structural_lib.core.validation import require_finite_real

from .concurrent_beams import _line_geometry
from .connected_joints import _Line, review_connected_joints_v1

_Record = dict[str, Any]
_T = TypeVar("_T")


def _output(result: OperationResult, key: str, expected: type[_T]) -> _T:
    """Only chain results just produced here. A failed operation has no usable takeoff."""
    if (
        result.execution != ExecutionState.COMPLETED
        or result.engineering != EngineeringState.PASS
    ):
        raise ValueError("; ".join(d.message for d in result.diagnostics) or key)
    return result.output_as(key, expected)


def _link(
    cage: ThroughCage, station: float, radius: float, tail: float
) -> paths.BarPathSeed:
    """Unfolded centreline. Three 90 degree bends, two 135 degree hooks at one corner."""
    offset = (cage.diameter_mm + cage.link_mm) / 2
    x, y = cage.x_mm[0] - offset, cage.top_mm - offset
    right, bottom = cage.width_mm - x, cage.depth_mm - y
    # The resolver trims the tangent intersections. Include the trim to
    # preserve the specified straight tail beyond each hook.
    extra = math.sqrt(2) * radius
    leg = (tail + radius * math.tan(3 * math.pi / 8)) / math.sqrt(2)
    points = (
        (x - extra + leg, y + leg),
        (x - extra, y),
        (right, y),
        (right, bottom),
        (x, bottom),
        (x, y - extra),
        (x + leg, y - extra + leg),
    )
    nodes = []
    for i, (u, v) in enumerate(points):
        point = paths.PathPoint(station, u, v)
        if i in (0, 6):
            nodes.append(paths.PathNode(str(i), point))
        else:
            kind = paths.BendKind.HOOK if i in (1, 5) else paths.BendKind.STANDARD_BEND
            nodes.append(paths.PathNode(str(i), point, radius, kind))
    return paths.BarPathSeed(
        f"link-{station}",
        "link",
        paths.BarPathRole.TRANSVERSE_LINK,
        1,
        cage.link_mm,
        415,
        tuple(nodes),
    )


def _measure_line(
    name: str,
    line: _Line,
    scope: _Record,
    detail_id: str,
    first: float,
    radius: float,
    tail: float,
    stock: c.CuttingStockPolicy,
    rates: tuple[c.MeasuredRateProfile, ...],
) -> _Record:
    _, lengths, left, right = _line_geometry(scope, line)
    cage = line.cage()
    if line.extra_top_area_mm2:
        raise ValueError("Slab participation has no physical bar paths in this profile")
    roles = {
        "top": paths.BarPathRole.TOP_LONGITUDINAL,
        "bottom": paths.BarPathRole.BOTTOM_LONGITUDINAL,
        "left": paths.BarPathRole.SIDE_LEFT,
        "right": paths.BarPathRole.SIDE_RIGHT,
    }
    start, end = -left, sum(lengths) + right
    seeds = [
        paths.BarPathSeed(
            bar.bar_id,
            bar.row,
            roles[bar.row],
            1,
            bar.diameter_mm,
            500,
            tuple(
                paths.PathNode(
                    label,
                    paths.PathPoint(station, bar.x_from_left_mm, bar.y_from_top_mm),
                )
                for label, station in (("i", start), ("j", end))
            ),
        )
        for bar in cage.bars()
    ]
    zones = []
    concrete = []
    faces = []
    pitch = cage.pitch_mm
    face = c.FormworkFaceCategory
    for i, member in enumerate(line.members):
        a, b = scope["faces_mm"][member]
        clear = b - a
        if not 0 < first <= min(clear, pitch):
            raise ValueError("First link must be within the clear span and first pitch")
        x0 = sum(lengths[:i]) + a + first
        count = 1 + math.floor((clear - first) / pitch)
        last = x0 + (count - 1) * pitch
        zones.append(c.LinkPlacementZone(member, "link", x0, last, pitch, True, True))
        seeds.extend(_link(cage, x0 + n * pitch, radius, tail) for n in range(count))
        concrete.append(
            c.ConcreteNetSegment(
                member, name, "M25", member, cage.width_mm * cage.depth_mm, clear, False
            )
        )
        for kind, width in (
            (face.SOFFIT, cage.width_mm),
            (face.SIDE_LEFT, cage.depth_mm),
            (face.SIDE_RIGHT, cage.depth_mm),
        ):
            key = f"{member}/{kind.value}"
            faces.append(
                c.FormworkContactFace(
                    key,
                    name,
                    kind,
                    key,
                    clear * width,
                    c.FormworkMeasurementState.INCLUDED,
                )
            )

    profile, model = line.profile, scope["basis"]["model_sha256"]
    basis = profile, model, name, detail_id
    resolved = paths.resolve_bar_paths(
        paths.BarPathRequest(
            profile,
            model,
            scope["basis"]["basis_sha256"],
            name,
            "/".join(line.members),
            scope["basis"]["source_sha256"],
            detail_id,
            paths.MemberLocalCoordinateSystem(
                name, "member_station_x", "section_x_from_left", "section_y_from_top"
            ),
            start,
            end,
            cage.width_mm,
            cage.depth_mm,
            tuple(seeds),
            stock.stock_lengths_mm,
        )
    )
    schedule = _output(resolved, "reinforcement_schedule", paths.BarPathOutput)
    scheduled = c.create_bbs(
        c.BbsRequest(
            *basis,
            resolved.result_id,
            semantic_hash("output_payload_id", schedule),
            schedule,
            c.ShapeConvention("centreline", "tangent-135-v1"),
            stock,
            7850,
            link_zones=tuple(zones),
        )
    )
    bbs = _output(scheduled, "bbs", c.BbsOutput)
    measured = c.calculate_construction_quantities(
        c.ConstructionQuantityRequest(
            *basis,
            scheduled.result_id,
            semantic_hash("output_payload_id", bbs),
            bbs,
            "clear-spans-excluding-joints",
            "soffit-and-two-full-sides",
            tuple(concrete),
            tuple(faces),
        )
    )
    quantities = _output(measured, "quantities", c.ConstructionQuantityOutput)
    prices = []
    for rate in rates:
        priced = c.estimate_construction_cost(
            c.ConstructionCostRequest(
                *basis,
                measured.result_id,
                semantic_hash("output_payload_id", quantities),
                quantities,
                rate,
            )
        )
        prices.append(plain(_output(priced, "cost", c.ConstructionCostOutput)))
    return {
        "members": line.members,
        "start_mm": start,
        "end_mm": end,
        "bbs": plain(bbs),
        "bbs_result_id": scheduled.result_id,
        "quantities": plain(quantities),
        "quantity_result_id": measured.result_id,
        "prices": prices,
    }


def measure_connected_beams_v1(
    capture: bytes,
    *,
    scope: bytes,
    scope_sha256: str,
    expected_sha256: str,
    trial: bytes,
    expected_trial_sha256: str,
    first_link_mm: float,
    link_centreline_radius_mm: float,
    link_tail_mm: float,
    stock: c.CuttingStockPolicy,
    rates: tuple[c.MeasuredRateProfile, ...] = (),
) -> _Record:
    """Review and measure one fixed-action connected trial, with optional price scenarios.

    Parameters
    ----------
    capture, scope, trial : bytes
        Native inputs to review_connected_joints_v1. No saved outcomes are accepted.
    scope_sha256, expected_sha256, expected_trial_sha256 : str
        Independently retained scope, capture and trial digests respectively.
    first_link_mm, link_centreline_radius_mm, link_tail_mm : float
        First station from each i face, bend radius and each straight hook extension.
    stock : CuttingStockPolicy
        One stock policy applied independently per pair of spans.
    rates : tuple of MeasuredRateProfile
        Distinct dated scenarios priced against the very same measured quantities.

    Returns
    -------
    dict
        Review, per-line schedules and quantities, plus one total per rate scenario.
        No partial total or eligible design on a blocked or held trial.

    Raises
    ------
    TypeError
        Inputs are not the declared packet or policy types.

    Examples
    --------
    See Python/examples/g1_reference/beam_takeoff.py.

    Limitations
    -----------
    One top and bottom row, optional side pairs, continuous straight bars without
    laps. Three rounded corners and two 135 degree hooks are developed in plane.
    Closure offsets, congestion, restraint, slab overlap and fabrication remain open.
    Gross rectangular clear spans and two full sides plus soffit exclude joints.

    Provenance
    ----------
    The connected review owns the signed action and section checks. Resolved paths,
    construction BBS, quantities and dated rate profiles own the takeoff.
    """
    review = review_connected_joints_v1(
        capture,
        scope=scope,
        scope_sha256=scope_sha256,
        expected_sha256=expected_sha256,
        trial=trial,
        expected_trial_sha256=expected_trial_sha256,
        review_members=True,
    )
    result: _Record = {
        "review": review,
        "measurement": "BLOCKED",
        "eligible": False,
        "lines": {},
        "totals": [],
    }
    if review["trace"] != "SCREENED":
        return result
    try:
        for label, value in (
            ("first_link_mm", first_link_mm),
            ("link_centreline_radius_mm", link_centreline_radius_mm),
            ("link_tail_mm", link_tail_mm),
        ):
            require_finite_real(value, label)
            if value <= 0:
                raise ValueError(f"{label} must be positive")
        if len({(r.profile_id, r.revision_id) for r in rates}) != len(rates):
            raise ValueError(
                "Rate scenarios require distinct profile and revision pairs"
            )
        packet = json.loads(scope)
        detail = semantic_hash(
            "connected-beam-detail-v1",
            [
                expected_trial_sha256,
                first_link_mm,
                link_centreline_radius_mm,
                link_tail_mm,
            ],
        )
        lines = {
            name: _measure_line(
                name,
                _Line.model_validate(line),
                packet,
                detail,
                first_link_mm,
                link_centreline_radius_mm,
                link_tail_mm,
                stock,
                rates,
            )
            for name, line in review["trial"]["lines"].items()
        }
    except ValueError as exc:
        return {**result, "issue": str(exc)}
    totals = [
        {
            "rates": plain(rate),
            "total_decimal": str(
                sum(
                    Decimal(line["prices"][i]["total_decimal"])
                    for line in lines.values()
                )
            ),
        }
        for i, rate in enumerate(rates)
    ]
    failed = [
        key
        for report in review["lines"].values()
        for key, row in report["rows"].items()
        if row["straight"] == "FAIL"
    ]
    return {
        **result,
        "measurement": "MEASURED",
        "detail_id": detail,
        "lines": lines,
        "totals": totals,
        "straight_failures": failed,
        "basis": {
            "first_link_mm": first_link_mm,
            "link_centreline_radius_mm": link_centreline_radius_mm,
            "link_tail_mm": link_tail_mm,
            "stock_per_line": plain(stock),
            "steel_density_kg_m3": 7850,
            "limits": "Straight bars only. Two nominal 135 degree tails. Placement, restraint and closure unresolved. Clear prisms, full sides and soffit only.",
        },
    }
