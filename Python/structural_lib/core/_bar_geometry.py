# SPDX-License-Identifier: MIT
"""Finite three-dimensional bar paths and centreline distances in mm."""

from __future__ import annotations

import math
from itertools import pairwise


def _dot(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _sub(a: tuple[float, ...], b: tuple[float, ...]) -> tuple[float, ...]:
    return tuple(x - y for x, y in zip(a, b, strict=True))


def _box(points: list[tuple[float, float, float]]) -> tuple[tuple[float, float], ...]:
    return tuple((min(v), max(v)) for v in zip(*points, strict=True))


def _box_distance_sq(
    a: tuple[tuple[float, float], ...], b: tuple[tuple[float, float], ...]
) -> float:
    return sum(
        max(x0 - y1, y0 - x1, 0.0) ** 2 for (x0, x1), (y0, y1) in zip(a, b, strict=True)
    )


_Point = tuple[float, float, float]


def _point_seg_sq(p: _Point, a: _Point, b: _Point) -> float:
    edge, off = _sub(b, a), _sub(p, a)
    length = _dot(edge, edge)
    t = max(0.0, min(1.0, _dot(off, edge) / length)) if length else 0.0
    return sum((x - t * y) ** 2 for x, y in zip(off, edge, strict=True))


def _seg_sq(a: _Point, b: _Point, c: _Point, d: _Point) -> float:
    answer = min(
        _point_seg_sq(a, c, d),
        _point_seg_sq(b, c, d),
        _point_seg_sq(c, a, b),
        _point_seg_sq(d, a, b),
    )
    u, v, w = _sub(b, a), _sub(d, c), _sub(a, c)
    uu, uv, vv, uw, vw = _dot(u, u), _dot(u, v), _dot(v, v), _dot(u, w), _dot(v, w)
    det = uu * vv - uv**2
    if det > 0:
        s, t = (uv * vw - vv * uw) / det, (uu * vw - uv * uw) / det
        if 0 <= s <= 1 and 0 <= t <= 1:
            answer = min(
                answer,
                sum((z + s * x - t * y) ** 2 for x, y, z in zip(u, v, w, strict=True)),
            )
    return answer


class _Path:
    def __init__(
        self,
        name: str,
        diameter: float,
        points: list[tuple[float, float, float]],
        sagitta: float = 0.0,
        extra_station_allowance: float = 0.0,
    ) -> None:
        self.name, self.diameter, self.points, self.sagitta = (
            name,
            diameter,
            points,
            sagitta,
        )
        self.extra_station_allowance = extra_station_allowance
        self.bounds = _box(points)
        self.chords = [(a, b, _box([a, b])) for a, b in pairwise(points) if a != b]

    def translate(self, name: str, z: float, extra_station_allowance: float) -> _Path:
        return _Path(
            name,
            self.diameter,
            [(x, y, q + z) for x, y, q in self.points],
            self.sagitta,
            extra_station_allowance,
        )


def _distance_sq(left: _Path, right: _Path) -> tuple[float, int, int]:
    """Closest finite chords and their indices in the two marked paths."""
    best = math.inf
    i = j = -1
    for u, (a, b, ab) in enumerate(left.chords):
        if _box_distance_sq(ab, right.bounds) >= best:
            continue
        for v, (c, d, cd) in enumerate(right.chords):
            if _box_distance_sq(ab, cd) < best:
                value = _seg_sq(a, b, c, d)
                if value < best:
                    best, i, j = value, u, v
    return best, i, j
