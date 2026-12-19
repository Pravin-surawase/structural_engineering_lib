# SPDX-License-Identifier: MIT
"""Statics of a straight horizontal beam with vertical uniform load patches."""

from __future__ import annotations

from math import fsum
from typing import Literal

# Patch limits along local 1 in m, downward intensity in kN/m.
Patch = tuple[float, float, float]


def beam_stations(
    pair: list[float],
    axis: Literal["X", "Y"],
    faces_mm: list[float],
    patches: list[Patch],
    *,
    include_load_breaks: bool = False,
) -> dict[str, list[float]]:
    """Recover [x_mm, P, V2, V3, T, M2, M3] in kN and kN.m from end i.

    Local 1 follows +X or +Y, local 2 is +Z and 3 is their cross product.
    Positive axial force is compression. Integrate only as far as the cut.
    The net positive background load makes vertical shear strictly decreasing.
    """
    fx, fy, fz, mx, my, mz = pair[:6]
    p, v3, t, m3 = (fx, -fy, mx, -my) if axis == "X" else (fy, fx, my, mx)
    near, far = (x / 1000 for x in faces_mm)

    def cut(x: float) -> list[float]:
        lengths = [max(0.0, min(x, b) - a) for a, b, _ in patches]
        weights = [
            length * w for length, (_, _, w) in zip(lengths, patches, strict=True)
        ]
        moment = fsum(
            weight * (x - a - length / 2)
            for weight, length, (a, _, _) in zip(weights, lengths, patches, strict=True)
        )
        return [
            x * 1000,
            p,
            fz - fsum(weights),
            v3,
            t,
            mz + x * v3,
            m3 - fz * x + moment,
        ]

    result = {"i_face": cut(near), "j_face": cut(far)}
    breaks = sorted(
        {near, far} | {x for a, b, _ in patches for x in (a, b) if near < x < far}
    )
    if include_load_breaks:
        for index, station in enumerate(breaks[1:-1], 1):
            result[f"load_break_{index}"] = cut(station)
    for a, b in zip(breaks[:-1], breaks[1:], strict=True):
        left, right = cut(a)[2], cut(b)[2]
        if left > 0 >= right:
            station = a + (b - a) * left / (left - right)
            if near < station < far:
                result["zero_shear"] = cut(station)
            break
    return result
