# SPDX-License-Identifier: MIT
"""Static transfer and rigid, linear full contact on a fixed rectangular pad.

This is the normal pressure field for supplied resultants, not a geotechnical
resistance model or a check of sliding, torsion or structural strength.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from ._common import require_finite_real

_Vector = tuple[float, float, float]
_Actions = tuple[float, float, float, float, float, float]
_Corners = tuple[float, float, float, float]


@dataclass(frozen=True)
class PadContact:
    """Global XYZ, forces in kN, couples in kN.m. The contact origin is the bottom centroid."""

    arm_mm: _Vector
    on_pad_at_joint: _Actions
    on_pad_at_underside: _Actions
    pad_weight_kn: float
    overburden_kn: float
    required_ground_resultant: _Actions
    mean_gross_kpa: float
    eccentricity_xy_mm: tuple[float, float] | None
    trial_corners_kpa: _Corners | None
    full_contact: bool
    concentric: bool


def transfer_to_pad(
    *,
    reaction: _Actions,
    joint_mm: _Vector,
    underside_mm: _Vector,
    x_mm: float,
    y_mm: float,
    thickness_mm: float,
    density_kn_m3: float,
    overburden_kpa: float,
    gravity_factor: float,
) -> PadContact:
    """Transfer a support-on-frame reaction to the bottom centroid, once.

    The slab of footing concrete and uniform overburden act at the plan
    centroid. The joint lies at the top elevation. Corner order is
    (-X,-Y), (-X,+Y), (+X,-Y), (+X,+Y). A plane reaching zero is outside
    this method. Never redistribute or truncate a tensile trial pressure.
    """
    for value in (*reaction, *joint_mm, *underside_mm, overburden_kpa):
        require_finite_real("pad input", value)
    for value in (x_mm, y_mm, thickness_mm, density_kn_m3, gravity_factor):
        require_finite_real("positive pad input", value)
        if value <= 0:
            raise ValueError(
                "Require positive pad dimensions, density and gravity factor."
            )
    arm_x, arm_y, arm_z = (p - q for p, q in zip(joint_mm, underside_mm, strict=True))
    if abs(arm_z - thickness_mm) > 1e-7 or overburden_kpa < 0:
        raise ValueError("Inconsistent footing datum or negative overburden.")
    dx, dy, dz = arm_x / 1000, arm_y / 1000, arm_z / 1000
    lx, ly = x_mm / 1000, y_mm / 1000
    area = lx * ly
    pad = area * (thickness_mm / 1000) * density_kn_m3 * gravity_factor
    cover = area * overburden_kpa * gravity_factor
    fx, fy, fz, mx, my, mz = reaction
    # Required ground moment = frame reaction couple + r cross F.
    mx_base = mx + dy * fz - dz * fy
    my_base = my + dz * fx - dx * fz
    mz_base = mz + dx * fy - dy * fx
    n = fz + pad + cover
    mean = n / area
    if not all(isfinite(v) for v in (pad, cover, n, mean, mx_base, my_base, mz_base)):
        raise ValueError("Non-finite resultant at the footing underside.")
    eccentricity = None
    corners = None
    if n > 0:
        eccentricity = (-1000 * my_base / n, 1000 * mx_base / n)
        # For q upward, integral(y*q) = Mx and integral(-x*q) = My.
        slope_x = -6 * my_base / (area * lx)
        slope_y = 6 * mx_base / (area * ly)
        corners = (
            mean - slope_x - slope_y,
            mean - slope_x + slope_y,
            mean + slope_x - slope_y,
            mean + slope_x + slope_y,
        )
        if not all(isfinite(v) for v in (*eccentricity, *corners)):
            raise ValueError("Non-finite contact plane.")
    # A numerical guard at the zero-pressure boundary cannot erase a real
    # horizontal action, offset or moment from the concentric route decision.
    full = corners is not None and min(corners) > 1e-9
    axial = full and fz > 0 and not any((fx, fy, mx, my, mz, arm_x, arm_y))
    return PadContact(
        arm_mm=(arm_x, arm_y, arm_z),
        on_pad_at_joint=(-fx, -fy, -fz, -mx, -my, -mz),
        on_pad_at_underside=(-fx, -fy, -fz, -mx_base, -my_base, -mz_base),
        pad_weight_kn=pad,
        overburden_kn=cover,
        required_ground_resultant=(fx, fy, n, mx_base, my_base, mz_base),
        mean_gross_kpa=mean,
        eccentricity_xy_mm=eccentricity,
        trial_corners_kpa=corners,
        full_contact=full,
        concentric=axial,
    )
