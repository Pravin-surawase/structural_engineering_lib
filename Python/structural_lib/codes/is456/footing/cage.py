# SPDX-License-Identifier: MIT
"""Bottom mat fit for a symmetric, tied, two-layer isolated footing (mm)."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from math import cos, hypot, inf, pi, sin, sqrt
from typing import TYPE_CHECKING, Literal

from structural_lib.core._bar_geometry import _box_distance_sq, _distance_sq, _Path
from structural_lib.core.footing import FootingDowelPath

if TYPE_CHECKING:
    from .detailing import FootingDirectionDetail

_State = Literal["PASS", "FAIL", "HOLD"]
_Grid = Literal["edge", "equal_cells"]
_EPS = 1e-9


@dataclass(frozen=True)
class FootingCageCheck:
    """Surface gaps exclude intended main crossings. Only transverse shifts vary."""

    status: _State
    nominal_status: _State
    placement_status: _State
    reasons: tuple[str, ...]
    mat_grid: _Grid
    mat_transverse_tolerance_mm: float | None
    first_lower_axis_mm: float
    first_upper_axis_mm: float
    tied_crossings: int
    clashing_corners: int
    end_parts: tuple[str, ...]
    end_gap_lower_mm: float | None
    end_gap_upper_mm: float | None
    adverse_end_lower_mm: float | None
    transverse_cover_margin_mm: float | None
    clear_spacing_margin_mm: float | None
    maximum_pitch_margin_mm: float | None
    end_to_dowel_zone_lower_mm: float | None
    parallel_return_margin_mm: float | None
    adverse_parallel_return_margin_mm: float | None


@dataclass(frozen=True)
class _Layer:
    run: float
    diameter: int
    axes: tuple[float, ...]
    z: float
    radius: float
    tangent: float
    tail: float
    hook: bool

    @property
    def reach(self) -> float:
        return self.tangent + (self.tail if self.hook else 0.0)


def _layer(
    detail: FootingDirectionDetail, run: float, width: float, depth: float, cover: float
) -> _Layer:
    # Outer band count omits the boundary bar owned by the central band.
    zone = detail.zones[0]
    first = (width - (zone.bar_count - 1) * zone.spacing_mm) / 2
    axes = [first + i * zone.spacing_mm for i in range(zone.bar_count)]
    if detail.layout == "central_band":
        outer = detail.zones[1]
        side = [first - i * outer.spacing_mm for i in range(outer.bar_count, 0, -1)]
        axes = side + axes + [width - x for x in reversed(side)]
    end = detail.end_anchorage
    radius = end.centreline_bend_radius_mm or 0.0
    tangent = cover + detail.diameter_mm / 2 + radius if radius else cover
    return _Layer(
        run,
        detail.diameter_mm,
        tuple(axes),
        depth - detail.physical_effective_depth_mm,
        radius,
        tangent,
        end.extension_after_bend_mm or 0.0,
        end.arrangement == "u_hook_180",
    )


def _paths(layer: _Layer, along_x: bool) -> list[tuple[_Path, ...]]:
    """Reflection maps every far half onto a near half with no larger distance."""
    r, a, z = layer.radius, layer.tangent, layer.z
    step = pi / 60
    curve = [
        (a - r * sin(i * step), z + r * (1 - cos(i * step)))
        for i in range(61 if layer.hook else 31)
    ]
    tip = (a + layer.tail, z + 2 * r) if layer.hook else (a - r, z + r + layer.tail)
    parts = (
        ("tail", [curve[-1], tip], 0.0),
        ("arc", curve, r * (1 - cos(step / 2))),
        ("main", [(a, z), (layer.run / 2, z)], 0.0),
    )
    rows = []
    for idx, axis in enumerate(layer.axes[: (len(layer.axes) + 1) // 2], 1):
        rows.append(
            tuple(
                _Path(
                    f"{idx}.{name}",
                    layer.diameter,
                    [(x, axis, h) if along_x else (axis, x, h) for x, h in coords],
                    err,
                )
                for name, coords, err in parts
            )
        )
    return rows


@lru_cache(maxsize=128)
def _end_gaps(
    lower: _Layer, upper: _Layer
) -> tuple[float, float, tuple[str, ...], int]:
    """Cache only immutable dimensions and nominal distances. No decisions or loads."""
    radii = (lower.diameter + upper.diameter) / 2
    lo = hi = inf
    parts: tuple[str, ...] = ()
    corners = 0
    for i, row in enumerate(product(_paths(lower, True), _paths(upper, False))):
        left, right = row
        for a, b in product(left, right):
            if a is left[-1] and b is right[-1]:
                continue  # Straight tied crossings at fixed elevations.
            err = a.sagitta + b.sagitta
            if sqrt(_box_distance_sq(a.bounds, b.bounds)) - radii - err >= hi:
                continue
            sq, _, _ = _distance_sq(a, b)
            gap = sqrt(sq) - radii
            lo = min(lo, max(-radii, gap - err))
            if gap + err < hi:
                hi = gap + err
                parts = (a.name, b.name)
            if i == 0 and hi < -_EPS:
                corners = 4
            if hi <= -radii:
                return lo, hi, parts, corners
    return lo, hi, parts, corners


def _return_margin(
    a: _Layer, b: _Layer, horizontal: float, vertical: float, shift: float
) -> float | None:
    """Parallel portions need clear spacing even if the steel volumes miss."""
    if not a.radius:
        return None
    if a.hook:
        # The U tail is directly above its own main. They move together.
        return min(2 * row.radius - row.diameter for row in (a, b)) - vertical
    z1, z2 = a.z + a.radius, b.z + b.radius
    if min(z1 + a.tail, z2 + b.tail) <= max(z1, z2):
        return None
    dx = min(abs(x - (a.tangent - a.radius)) for x in b.axes)
    dy = min(abs(y - (b.tangent - b.radius)) for y in a.axes)
    return (
        hypot(max(0.0, dx - shift), max(0.0, dy - shift))
        - (a.diameter + b.diameter) / 2
        - horizontal
    )


def check_mat_cage(
    *,
    lower: FootingDirectionDetail,
    upper: FootingDirectionDetail,
    length_mm: float,
    width_mm: float,
    depth_mm: float,
    cover_mm: float,
    column_length_mm: float,
    column_width_mm: float,
    dowel_path: FootingDowelPath | None,
    dowel_diameter_mm: float,
    aggregate_mm: float,
    grid: _Grid,
    tolerance_mm: float | None,
) -> FootingCageCheck:
    """Check symmetric rows and raised ends. The separate dowel check owns vertical clearance."""
    dims = {"L": length_mm, "B": width_mm}
    col = {"L": column_length_mm, "B": column_width_mm}
    a = _layer(lower, dims[lower.direction], dims[upper.direction], depth_mm, cover_mm)
    b = _layer(upper, dims[upper.direction], dims[lower.direction], depth_mm, cover_mm)
    contacts = sum(a.tangent <= x <= a.run - a.tangent for x in b.axes) * sum(
        b.tangent <= y <= b.run - b.tangent for y in a.axes
    )
    # Parallel bars are rigid translations of one another, including their ends.
    edge = min(row.axes[0] - row.diameter / 2 for row in (a, b)) - cover_mm
    clear = min(m.clear_spacing_mm - m.minimum_clear_spacing_mm for m in (lower, upper))
    pitch = min(m.max_spacing_mm - m.spacing_mm for m in (lower, upper))
    nominal: _State = "PASS"
    reasons = []
    lo = hi = adverse = dowel_bound = None
    corners = 0
    parts: tuple[str, ...] = ()
    horizontal = max(lower.minimum_clear_spacing_mm, upper.minimum_clear_spacing_mm)
    vertical = max(15.0, a.diameter, b.diameter, 2 * aggregate_mm / 3)
    parallel = _return_margin(a, b, horizontal, vertical, 0.0)
    adverse_parallel = None
    if a.radius:
        lo, hi, parts, corners = _end_gaps(a, b)
        if hi < -_EPS:
            nominal = "FAIL"
            reasons.append("MAT_END_COLLISION")
        elif lo <= _EPS:
            nominal = "HOLD"
            reasons.append("MAT_END_CONTACT_OR_UNRESOLVED")
        if parallel is not None and parallel < -_EPS:
            nominal = "FAIL"
            reasons.append("MAT_PARALLEL_RETURN_SPACING")
        if dowel_path is not None:
            # Project the *entire* two-row dowel envelope onto the run axis.
            # A bend extends outward along B. Transverse movement does not
            # change the projection of a mat return onto its own run.
            extra = 0.0
            known = True
            if dowel_path.arrangement == "bend_90":
                known = (
                    dowel_path.inside_radius_mm is not None
                    and dowel_path.tail_mm is not None
                )
                extra = (
                    (dowel_path.inside_radius_mm or 0)
                    + dowel_diameter_mm / 2
                    + (dowel_path.tail_mm or 0)
                )
            if known:
                dowel_bound = min(
                    (row.run - col[m.direction]) / 2
                    + dowel_path.column_cover_mm
                    - (extra if m.direction == "B" else 0)
                    - row.reach
                    - row.diameter / 2
                    for m, row in ((lower, a), (upper, b))
                )
            if dowel_bound is None or dowel_bound < max(horizontal, dowel_diameter_mm):
                reasons.append("MAT_END_DOWEL_ZONE_UNRESOLVED")
                if nominal == "PASS":
                    nominal = "HOLD"
    placement: _State = "HOLD"
    cover_margin = clear_margin = pitch_margin = None
    if tolerance_mm is None:
        reasons.append("MAT_TRANSVERSE_TOLERANCE_MISSING")
    else:
        # Opposite shifts can change a parallel pitch by 2t. Perpendicular
        # relative movement has orthogonal components and norm <= sqrt(2)t.
        cover_margin = edge - tolerance_mm
        clear_margin = clear - 2 * tolerance_mm
        pitch_margin = pitch - 2 * tolerance_mm
        adverse = lo - hypot(tolerance_mm, tolerance_mm) if lo is not None else None
        violations = [
            key
            for key, value in (
                ("MAT_TRANSVERSE_COVER", cover_margin),
                ("MAT_CLEAR_SPACING", clear_margin),
                ("MAT_MAXIMUM_PITCH", pitch_margin),
            )
            if value < -_EPS
        ]
        adverse_parallel = _return_margin(a, b, horizontal, vertical, tolerance_mm)
        if (
            adverse_parallel is not None
            and adverse_parallel < -_EPS
            and "MAT_PARALLEL_RETURN_SPACING" not in reasons
        ):
            violations.append("MAT_PARALLEL_RETURN_SPACING")
        if violations or nominal == "FAIL":
            reasons.extend(violations)
            placement = "FAIL"
        elif nominal == "PASS":
            if adverse is not None and adverse <= _EPS:
                reasons.append("MAT_END_MOVEMENT_UNRESOLVED")
            else:
                placement = "PASS"
    return FootingCageCheck(
        status="FAIL" if nominal == "FAIL" else placement,
        nominal_status=nominal,
        placement_status=placement,
        reasons=tuple(reasons),
        mat_grid=grid,
        mat_transverse_tolerance_mm=tolerance_mm,
        first_lower_axis_mm=a.axes[0],
        first_upper_axis_mm=b.axes[0],
        tied_crossings=contacts,
        clashing_corners=corners,
        end_parts=parts,
        end_gap_lower_mm=lo,
        end_gap_upper_mm=hi,
        adverse_end_lower_mm=adverse,
        transverse_cover_margin_mm=cover_margin,
        clear_spacing_margin_mm=clear_margin,
        maximum_pitch_margin_mm=pitch_margin,
        end_to_dowel_zone_lower_mm=dowel_bound,
        parallel_return_margin_mm=parallel,
        adverse_parallel_return_margin_mm=adverse_parallel,
    )
