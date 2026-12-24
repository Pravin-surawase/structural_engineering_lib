"""Conditional joint strength screens, separate from a seismic design decision."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, pi
from typing import Any

from structural_lib.codes.is456.beam.concurrent import ThroughCage
from structural_lib.codes.is456.column.four_corner import (
    FourCornerBar,
    RectangularBarLayout,
)
from structural_lib.codes.is456.column.positioned import fixed_compression_capacity
from structural_lib.codes.is456.section_materials import (
    ULTIMATE_CONCRETE_STRAIN,
    minimum_flexural_tension_strain,
)

from .joint import PrincipalPlane, _scwb_comparison


@dataclass(frozen=True)
class ColumnLeg:
    """Validated tied section with global X along the width, Y along the depth."""

    width_mm: float
    depth_mm: float
    fck_nmm2: float
    fy_nmm2: float
    layout: RectangularBarLayout


@dataclass(frozen=True)
class BeamEnd:
    """Symmetric through cage, with an optional equivalent tension strip above it."""

    cage: ThroughCage
    at_i: bool
    extra_top_area_mm2: float
    extra_depth_from_top_mm: float | None


def _strength(
    width: float,
    depth: float,
    fck: float,
    fy: float,
    bars: tuple[FourCornerBar, ...],
    p_kn: float,
    *,
    along_x: bool = False,
    beam_depth_mm: float | None = None,
) -> float:
    solved = fixed_compression_capacity(
        width_mm=width,
        depth_mm=depth,
        pu_kn=p_kn,
        fck_nmm2=fck,
        fy_nmm2=fy,
        bars=bars,
        depth_coordinates_mm=tuple(
            b.x_from_left_mm if along_x else b.y_from_top_mm for b in bars
        ),
        compression_face="left" if along_x else "top",
    )
    if solved is None or not isfinite(solved.capacity_knm):
        raise ValueError("Axial action outside the bracketed section capacity method")
    if beam_depth_mm is not None and ULTIMATE_CONCRETE_STRAIN * (
        beam_depth_mm / solved.xu_mm - 1
    ) < minimum_flexural_tension_strain(fy):
        raise ValueError("Beam tension row does not reach the limiting strain")
    return solved.capacity_knm


def _beam(end: BeamEnd, p_kn: float, negative: bool) -> float:
    cage = end.cage
    bars = tuple(
        FourCornerBar(
            b.bar_id, b.diameter_mm, b.area_mm2, b.x_from_left_mm, b.y_from_top_mm
        )
        for b in cage.bars()
    )
    z = end.extra_depth_from_top_mm
    if z is not None and negative:
        # Mirror about mid-depth for bottom compression. The main and web rows
        # are already mirror pairs. No compression steel or flange credit.
        a = end.extra_top_area_mm2
        bars += (
            FourCornerBar(
                "strip", (4 * a / pi) ** 0.5, a, cage.width_mm / 2, cage.depth_mm - z
            ),
        )
    return _strength(
        cage.width_mm,
        cage.depth_mm,
        25,
        500,
        bars,
        p_kn,
        beam_depth_mm=cage.depth_mm - cage.top_mm,
    )


def _column(leg: ColumnLeg, plane: PrincipalPlane, p_kn: float) -> float:
    if p_kn <= 0 or not leg.layout.strength_supported:
        raise ValueError("Expected a supported symmetric column in compression")
    # X translation bends about Y. Reflection gives equal resistance in the
    # opposing sense for the checked uniform eight-bar rectangle.
    x = plane is PrincipalPlane.X
    return _strength(
        leg.depth_mm if x else leg.width_mm,
        leg.width_mm if x else leg.depth_mm,
        leg.fck_nmm2,
        leg.fy_nmm2,
        leg.layout.bars,
        p_kn,
        along_x=x,
    )


def screen_joint_plane(
    *,
    plane: PrincipalPlane,
    columns: dict[str, ColumnLeg],
    beams: dict[str, BeamEnd],
    factored_kn: dict[str, dict[str, float]],
) -> dict[str, Any]:
    """Compare two senses at coincident P, then bound them separately across cases.

    The zero-P beam comparison is a sensitivity. The envelope combines the
    least strength of each column with the largest intact beam sum, including
    that sensitivity. Neither creates a concurrent analysis case.
    """
    if (
        not isinstance(plane, PrincipalPlane)
        or len(columns) not in (1, 2)
        or not 1 <= len(beams) <= 2
        or len({e.at_i for e in beams.values()}) != len(beams)
    ):
        raise ValueError("One or two legs and distinct beam sides required per plane")
    if (
        not factored_kn
        or columns.keys() & beams.keys()
        or any(
            row.keys() != columns.keys() | beams.keys()
            or not all(map(isfinite, row.values()))
            for row in factored_kn.values()
        )
    ):
        raise ValueError("Supply one complete axial row per factored combination")
    for end in beams.values():
        area, z = end.extra_top_area_mm2, end.extra_depth_from_top_mm
        if (
            not isfinite(area)
            or area < 0
            or (area > 0) != (z is not None)
            or (z is not None and not 0 < z < end.cage.top_mm)
        ):
            raise ValueError(
                "An extra top strip needs positive area and depth above the beam bars"
            )
    cols = {
        k: {m: _column(leg, plane, row[m]) for m, leg in columns.items()}
        for k, row in factored_kn.items()
    }
    minima = {m: min(cols, key=lambda k: cols[k][m]) for m in columns}
    # Cache only within this immutable choice of connected reinforcement.
    strengths: dict[tuple[str, float, bool], float] = {}
    result = {}
    for sign, opposite in (("+", "-"), ("-", "+")):
        # Joint-on-member positive sway convention. At a through joint,
        # j (left) hogs for +, i (right) hogs for -. Reverse both together.
        hogging = {m: e.at_i == (sign == "-") for m, e in beams.items()}

        def beam_sum(
            axial: dict[str, float], negative: dict[str, bool]
        ) -> dict[str, float]:
            values = {}
            for m, end in beams.items():
                key = (m, axial[m], negative[m] and end.extra_top_area_mm2 > 0)
                if key not in strengths:
                    strengths[key] = _beam(end, key[1], key[2])
                values[m] = strengths[key]
            return values

        zero = beam_sum(dict.fromkeys(beams, 0.0), hogging)
        rows: dict[str, dict[str, Any]] = {}
        for k, forces in factored_kn.items():
            moments = beam_sum(forces, hogging)
            mc, mb, req, r = _scwb_comparison(
                tuple(cols[k].values()), tuple(moments.values())
            )
            rows[k] = {
                "axial_kn": forces,
                "column_knm": cols[k],
                "beam_knm": moments,
                "sum_column_knm": mc,
                "sum_beam_knm": mb,
                "required_knm": req,
                "concurrent_ratio": r,
                "zero_beam_p_ratio": _scwb_comparison(
                    tuple(cols[k].values()), tuple(zero.values())
                )[-1],
            }
        governing = max(rows, key=lambda k: rows[k]["sum_beam_knm"])
        use_zero = sum(zero.values()) > rows[governing]["sum_beam_knm"]
        mc, mb, req, r = _scwb_comparison(
            tuple(cols[k][m] for m, k in minima.items()),
            tuple((zero if use_zero else rows[governing]["beam_knm"]).values()),
        )
        result[plane.value + sign] = {
            "column_direction": plane.value + opposite,
            "negative_ends": [m for m in beams if hogging[m]],
            "zero_beam_p_knm": zero,
            "cases": rows,
            "envelope": {
                "column_cases": minima,
                "beam_case": None if use_zero else governing,
                "sum_column_knm": mc,
                "sum_beam_knm": mb,
                "required_knm": req,
                "ratio": r,
                "below": r < 1,
            },
        }
    return result


def horizontal_factor_gaps(
    factors: dict[str, tuple[float, float, float, float]],
) -> list[tuple[float, float, float, float]]:
    """Missing (D,I,Ex,Ey) rows of the illustrative orthogonal 2016 ULS set.

    IS 1893 Part 1 Cl. 6.3 horizontal example only. Use separate signed
    effects. This does not assess vertical, accidental or site requirements.
    """
    required = {(1.5, 1.5, 0.0, 0.0)}
    for d, i, e in ((1.2, 1.2, 1.2), (1.5, 0.0, 1.5), (0.9, 0.0, 1.5)):
        for h in (e, -e):
            required.update(((d, i, h, 0.0), (d, i, 0.0, h)))
    return sorted(required.difference(factors.values()))
