# SPDX-License-Identifier: MIT
"""Statics of a straight horizontal beam with vertical uniform load patches."""

from __future__ import annotations

from math import fsum
from typing import Literal

# Patch limits along local 1 in m, downward intensity in kN/m.
Patch = tuple[float, float, float]


BEAM_COMPONENTS = ("station_mm", "p_kn", "v2_kn", "v3_kn", "t_knm", "m2_knm", "m3_knm")


def beam_cut(
    pair: list[float], axis: Literal["X", "Y"], patches: list[Patch], x_m: float
) -> list[float]:
    """Resolve the joint-on-member i actions and applied load up to one cut."""
    x = x_m
    if axis not in ("X", "Y"):
        raise ValueError("Beam direction must be +X or +Y.")
    fx, fy, fz, mx, my, mz = pair[:6]
    p, v3, t, m3 = (fx, -fy, mx, -my) if axis == "X" else (fy, fx, my, mx)
    lengths = [max(0.0, min(x, b) - a) for a, b, _ in patches]
    weights = [length * w for length, (_, _, w) in zip(lengths, patches, strict=True)]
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


def beam_face_to_end(
    cut: list[float],
    axis: Literal["X", "Y"],
    end: Literal["i", "j"],
    span_mm: float,
    patches: list[Patch],
) -> tuple[list[float], float, float]:
    """Return the global joint action, stub weight and its signed first moment.

    The cut acts on the positive-axis piece. Isolate the short piece between
    that face and the joint. Translate its wrench to the node, removing only
    the downward load over that piece. Distances for moments are in metres.
    """
    station, p, v2, v3, t, m2, m3 = cut
    if axis not in ("X", "Y") or end not in ("i", "j") or not 0 < station < span_mm:
        raise ValueError("Expected an interior face on a +X or +Y member.")
    origin = 0.0 if end == "i" else span_mm / 1000
    x = station / 1000
    lo, hi = sorted((x, origin))
    weights = []
    moments = []
    for start, stop, w in patches:
        a, b = max(start, lo), min(stop, hi)
        if a < b:
            load = (b - a) * w
            weights.append(load)
            moments.append(load * ((a + b) / 2 - origin))
    weight, first = fsum(weights), fsum(moments)
    sense = 1 if end == "i" else -1
    # Local 2 is up. Local 3 is -Y for an X beam and +X for a Y beam.
    axial, lateral, vertical = sense * p, sense * v3, sense * v2
    torque = sense * t
    arm = x - origin
    about_2 = sense * m2 - arm * lateral
    about_3 = sense * m3 + arm * vertical + first
    if axis == "X":
        return (
            [axial, -lateral, vertical + weight, torque, -about_3, about_2],
            weight,
            first,
        )
    return [lateral, axial, vertical + weight, about_3, torque, about_2], weight, first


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
    near, far = (x / 1000 for x in faces_mm)

    def cut(x: float) -> list[float]:
        return beam_cut(pair, axis, patches, x)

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
