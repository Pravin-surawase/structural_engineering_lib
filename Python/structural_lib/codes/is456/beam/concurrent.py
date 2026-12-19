# SPDX-License-Identifier: MIT
"""Bounded rectangular beam experiments, not an IS 456 combined-action verdict."""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from math import copysign, cos, hypot, isfinite, pi, radians, sin
from typing import Any, Literal

from ..column.positioned_biaxial import PositionedColumnBar, prepare_positioned_capacity
from ..column.service_section import equilibrate_service_section
from ..tables import get_tc_max_value
from .torsion import (
    calculate_equivalent_moment,
    calculate_equivalent_shear,
    calculate_torsion_stirrup_area,
)


@dataclass(frozen=True)
class ThroughCage:
    """M25/Fe500, two identical symmetric rows and a closed two-leg Fe415 link.

    The link bears against the outside bars. Optional mirrored side pairs.
    No laps, cut-offs or flange contribution. x increases along -3, depth along -2.
    """

    width_mm: float
    depth_mm: float
    x_mm: tuple[float, ...]
    top_mm: float
    diameter_mm: float
    link_mm: float
    pitch_mm: float
    side_rows_mm: tuple[float, ...] = ()
    side_diameter_mm: float = 0.0

    def __post_init__(self) -> None:
        xs = self.x_mm
        b, h = self.width_mm, self.depth_mm
        bar, link = self.diameter_mm, self.link_mm
        if (
            len(xs) < 2
            or not all(
                isfinite(v) and v > 0
                for v in (b, h, *xs, self.top_mm, bar, link, self.pitch_mm)
            )
            or b > h
            or min(xs[0], self.top_mm) <= bar / 2 + link
            or h - 2 * self.top_mm <= bar
            or any(y - x <= bar for x, y in zip(xs, xs[1:], strict=False))
            or any(abs(x + y - b) > 1e-8 for x, y in zip(xs, reversed(xs), strict=True))
        ):
            raise ValueError(
                "Expected distinct symmetric bars inside a rectangular closed link."
            )
        side = self.side_diameter_mm
        ys = self.side_rows_mm
        if not ys and side == 0:
            return
        if (
            not ys
            or not 0 < side <= bar
            or not all(isfinite(y) for y in ys)
            or ys[0] <= self.top_mm + (side + bar) / 2
            or any(v - u <= side for u, v in pairwise(ys))
            or any(abs(u + v - h) > 1e-8 for u, v in zip(ys, reversed(ys), strict=True))
        ):
            raise ValueError("Expected distinct mirrored pairs between the main rows.")

    def side_detail(self) -> dict[str, float | str]:
        """26.5.1.7(b) and 26.5.1.3 for an explicit torsion detail."""
        required = 0.001 * self.width_mm * self.depth_mm if self.depth_mm > 450 else 0.0
        area = len(self.side_rows_mm) * pi * self.side_diameter_mm**2 / 2
        levels = (self.top_mm, *self.side_rows_mm, self.depth_mm - self.top_mm)
        gap = max(v - u for u, v in pairwise(levels))
        adequate = area >= required and (
            not required or gap <= min(self.width_mm, 300.0)
        )
        return {
            "side_area_mm2": area,
            "required_side_mm2": required,
            "max_side_gap_mm": gap,
            "side_detail": "PASS" if adequate else "FAIL",
        }

    def torsion_pitch_limit_mm(self) -> float:
        delta = self.diameter_mm + self.link_mm
        width = self.width_mm - 2 * self.x_mm[0] + delta
        height = self.depth_mm - 2 * self.top_mm + delta
        return min(
            300.0,
            0.75 * (self.depth_mm - self.top_mm),
            width,
            height,
            (width + height) / 4,
        )

    def bars(self) -> tuple[PositionedColumnBar, ...]:
        inset = self.x_mm[0] - (self.diameter_mm - self.side_diameter_mm) / 2
        return tuple(
            PositionedColumnBar(f"{row}-{n}", x, y, self.diameter_mm, row)
            for row, y in (
                ("top", self.top_mm),
                ("bottom", self.depth_mm - self.top_mm),
            )
            for n, x in enumerate(self.x_mm, 1)
        ) + tuple(
            PositionedColumnBar(f"{side}-{n}", x, y, self.side_diameter_mm, side)
            for n, y in enumerate(self.side_rows_mm, 1)
            for side, x in (("left", inset), ("right", self.width_mm - inset))
        )


def _wall_flow(cage: ThroughCage, v2: float, v3: float, t: float) -> dict[str, float]:
    """Synthetic thin cell through corner bars. Vertical flow is +2, horizontal +3."""
    width = cage.width_mm - 2 * cage.x_mm[0]
    height = cage.depth_mm - 2 * cage.top_mm
    q = t * 1e6 / (2 * width * height)
    vertical = v2 * 1000 / (2 * height)
    horizontal = v3 * 1000 / (2 * width)
    return {
        "left": vertical - q,
        "right": vertical + q,
        "top": horizontal + q,
        "bottom": horizontal - q,
    }


def _links(cage: ThroughCage, v2: float, v3: float, t: float) -> dict[str, Any]:
    b, h = cage.width_mm, cage.depth_mm
    d, dx = h - cage.top_mm, b - cage.x_mm[0]
    b1, d1 = b - 2 * cage.x_mm[0], h - 2 * cage.top_mm
    flow = _wall_flow(cage, v2, v3, t)
    v, w, t = abs(v2), abs(v3), abs(t)
    ve = calculate_equivalent_shear(v, t, b)
    # 41.3/41.4 on the major plane. Synthetic shared steel budget under
    # concurrent shear: no concrete credit or axial benefit, one torque term.
    _, _, major = calculate_torsion_stirrup_area(t, v, b, d, b1, d1, 415, 0)
    demand = major + w * 1000 / (0.87 * 415 * dx)
    provided = pi * cage.link_mm**2 / (2 * cage.pitch_mm)
    maximum = min(0.75 * d, 300.0)
    minimum = 0.4 * b / (0.87 * 415)
    if w:
        maximum = min(maximum, 0.75 * dx)
        minimum = max(minimum, 0.4 * h / (0.87 * 415))
    sides = "NOT_TRIGGERED"
    if t:
        maximum = min(maximum, cage.torsion_pitch_limit_mm())
        # Explicit torsion-detailing trial (26.5.1.7), even at small nonzero T.
        sides = str(cage.side_detail()["side_detail"])
    stress = ve * 1000 / (b * d) + w * 1000 / (h * dx)
    return {
        "ve_kn": ve,
        "combined_stress_mpa": stress,
        "link_utilization": demand / provided,
        "flow_n_mm": flow,
        "wall_trial": (
            "PASS"
            if max(map(abs, flow.values())) <= 0.87 * 415 * provided / 2
            else "FAIL"
        ),
        "web": "PASS" if stress <= get_tc_max_value(25) else "FAIL",
        "links": (
            "PASS"
            if max(minimum, demand) <= provided and cage.pitch_mm <= maximum
            else "FAIL"
        ),
        "torsion_sides": sides,
    }


def screen_concurrent_section(
    cage: ThroughCage,
    *,
    design_use: Literal["ultimate", "service"],
    p_kn: float,
    v2_kn: float,
    v3_kn: float,
    t_knm: float,
    m2_knm: float,
    m3_knm: float,
    service_steel_mpa: float,
    service_concrete_mpa: float,
) -> dict[str, Any]:
    """Evaluate a single signed left cut. Compression is positive.

    All six actions must come from one sample. The service response is a
    cracked elastic normal-stress screen only. The ULS calculation uses the
    positioned section's fixed-P ray, never column eccentricity or its biaxial
    code contour. Neither gives a coupled six-action resistance surface.
    """
    if (
        not all(
            isfinite(x)
            for x in (
                p_kn,
                v2_kn,
                v3_kn,
                t_knm,
                m2_knm,
                m3_knm,
                service_steel_mpa,
                service_concrete_mpa,
            )
        )
        or min(service_steel_mpa, service_concrete_mpa) <= 0
    ):
        raise ValueError("Expected finite actions and positive trial stress limits.")
    b, h = cage.width_mm, cage.depth_mm
    bars = cage.bars()
    # Lever arms towards top (+2) and left (+3) crossed with +1 compression.
    mx, my = -m3_knm, m2_knm
    if design_use == "service":
        unresolved = {
            "crack_width": "HOLD",
            "deflection": "HOLD",
            "service_interaction": "HOLD",
        }
        response = equilibrate_service_section(
            width=b,
            depth=h,
            bars=bars,
            ec=25000,
            es=200000,
            p_kn=p_kn,
            mx_knm=mx,
            my_knm=my,
        )
        if response is None:
            return {
                **unresolved,
                "stress_screen": "HOLD",
                "reason": "NO_SERVICE_EQUILIBRIUM",
            }
        steel = [r.steel_stress_nmm2 for r in response.bars]
        peak = response.max_concrete_compression_nmm2
        return {
            "steel_mpa": steel,
            "concrete_mpa": peak,
            "flow_n_mm": _wall_flow(cage, v2_kn, v3_kn, t_knm),
            "stress_screen": (
                "PASS"
                if max(map(abs, steel)) <= service_steel_mpa
                and peak <= service_concrete_mpa
                else "FAIL"
            ),
            **unresolved,
        }
    if design_use != "ultimate":
        raise ValueError("Unknown design use.")
    links = _links(cage, v2_kn, v3_kn, t_knm)
    mt = calculate_equivalent_moment(0, abs(t_knm), h - cage.top_mm, b, D_mm=h)
    section = prepare_positioned_capacity(
        b_mm=b, D_mm=h, pu_kn=p_kn, fck_nmm2=25, fy_nmm2=500, bars=bars
    )

    def strength(moment: float) -> dict[str, Any]:
        ray = section.ray(moment, my) if section else None
        if ray is None:
            return {"result": "HOLD", "reason": "NO_SIGNED_RAY"}
        theta = radians(ray.normal_deg)
        nx, ny = cos(theta), sin(theta)
        extent = abs(b * nx) + abs(h * ny)
        if ray.xu_mm >= extent:
            return {"result": "HOLD", "reason": "FULL_COMPRESSION"}
        corner = max(0, b * nx) + max(0, h * ny)
        far = max(corner - nx * r.x_from_left_mm - ny * r.y_from_top_mm for r in bars)
        strain = 0.0035 * (far / ray.xu_mm - 1)
        ratio = hypot(moment, my) / ray.capacity_knm
        return {
            "p_kn": ray.p_kn,
            "mx_knm": ray.mx_knm,
            "my_knm": ray.my_knm,
            "xu_mm": ray.xu_mm,
            "tension_strain": strain,
            "utilization": ratio,
            "result": (
                "PASS"
                if ratio <= 1 and strain >= 0.002 + 500 / (1.15 * 200000)
                else "FAIL"
            ),
        }

    actual = strength(mx)
    # Preserve the actual plane and P, M2 when probing either equivalent face.
    direction = copysign(1.0, mx)
    return dict(
        actual=actual,
        equivalent=strength(direction * (abs(mx) + mt)) if mt else actual,
        opposite=strength(-direction * (mt - abs(mx))) if mt > abs(mx) else None,
        mt_knm=mt,
        combined_code="HOLD",
        **links,
    )
