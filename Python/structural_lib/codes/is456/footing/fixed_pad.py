# SPDX-License-Identifier: MIT
"""Fixed square isolated pad, centred rectangular column, uniform orthogonal mesh.

IS 456:2000 Cl. 34.2–34.5, 38.1, 40 and 31.6. Units are mm, kN, kN.m,
kPa and N/mm². Axes name the span and steel direction, not the moment vector.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
)
from structural_lib.codes.is456.common.stress_blocks import concrete_moment_capacity
from structural_lib.codes.is456.materials import get_xu_max_d
from structural_lib.codes.is456.tables import _get_tc_value_for_derived_reinforcement
from structural_lib.core.data_types import FootingOneWayShearResult

from ._common import require_finite_real, validate_footing_inputs
from .contact import PadContact
from .one_way_shear import _section, footing_one_way_shear_directions
from .punching_shear import footing_punching_shear

_Record = dict[str, Any]


@dataclass(frozen=True)
class FixedPadSection:
    """One equal-diameter, equal-pitch deformed mesh. X is the lowest layer."""

    side_mm: float
    thickness_mm: float
    column_x_mm: float
    column_y_mm: float
    fck: float
    fy: float
    cover_mm: float
    diameter_mm: float
    pitch_mm: float

    def __post_init__(self) -> None:
        for name, value in vars(self).items():
            require_finite_real(name, value)
            if value <= 0:
                raise ValueError("Pad dimensions and materials must be positive.")
        if self.fck not in (20, 25, 30, 35, 40) or self.fy not in (415, 500):
            raise ValueError(
                "Require M20–M40 in 5 MPa steps and deformed Fe415 or Fe500."
            )
        if (
            self.pitch_mm <= self.diameter_mm
            or self.cover_mm + 2 * self.diameter_mm >= self.thickness_mm
        ):
            raise ValueError("Bottom layers do not fit.")
        validate_footing_inputs(
            self.side_mm,
            self.side_mm,
            self.dy,
            self.column_x_mm,
            self.column_y_mm,
            overall_thickness_mm=self.thickness_mm,
        )

    @property
    def dx(self) -> float:
        return self.thickness_mm - self.cover_mm - self.diameter_mm / 2

    @property
    def dy(self) -> float:
        return self.dx - self.diameter_mm

    @property
    def bars_per_axis(self) -> int:
        usable = self.side_mm - 2 * self.cover_mm - self.diameter_mm
        count = math.floor(usable / self.pitch_mm) + 1
        if count < 2:
            raise ValueError("Specified mesh cannot provide two bars inside cover.")
        return count

    @property
    def nominal_mm2_m(self) -> float:
        return math.pi * self.diameter_mm**2 / 4 * 1000 / self.pitch_mm

    @property
    def provided_mm2(self) -> float:
        return self.bars_per_axis * math.pi * self.diameter_mm**2 / 4

    @property
    def steel_mm2_m(self) -> float:
        """Limit full-width strip credit to both pitch and steel actually placed."""
        if self.bars_per_axis * self.pitch_mm >= self.side_mm:
            return self.nominal_mm2_m
        return self.provided_mm2 * 1000 / self.side_mm

    def mesh_clearance_mm(self, aggregate_mm: float) -> tuple[float, float]:
        """Return actual and required horizontal clear spacing per Cl. 26.3.2."""
        return self.pitch_mm - self.diameter_mm, max(self.diameter_mm, aggregate_mm + 5)

    @property
    def shear_lower_bound_mpa(self) -> float:
        """Table 19 lowest row. Give no extra shear credit for denser steel."""
        return _get_tc_value_for_derived_reinforcement(self.fck, 0.15)


def _direction(
    p: FixedPadSection,
    d: float,
    cant: float,
    faces: dict[str, tuple[float, FootingOneWayShearResult]],
) -> _Record:
    """Capacity of the supplied 1 m strip. Keep both face checks before ranking."""
    steel = p.steel_mm2_m
    xu = 0.87 * p.fy * steel / (0.36 * p.fck * 1000)
    limit = get_xu_max_d(p.fy) * d
    resistance = (
        concrete_moment_capacity(p.fck, 1000, xu, d) / 1e6 if xu <= limit else None
    )
    sides = {}
    for sign, (moment, section) in faces.items():
        sides[sign] = {
            "moment_knm_m": moment,
            "shear_kn_m": section.Vu_kN * 1000 / p.side_mm,
            "shear_mpa": section.tau_v_nmm2,
            "shear_ratio": section.utilization_ratio,
            "shear": "PASS" if section.is_safe else "FAIL",
            "flexure": (
                "PASS" if resistance is not None and moment <= resistance else "FAIL"
            ),
        }
    return {
        "depth_mm": d,
        "projection_mm": cant,
        "shear_projection_mm": max(cant - d, 0.0),
        "steel_mm2_m": steel,
        "xu_mm": xu,
        "xu_limit_mm": limit,
        "resistance_knm_m": resistance,
        "pt_percent": 100 * steel / (1000 * d),
        "tau_c_mpa": faces["+"][1].tau_c_nmm2,
        "sides": sides,
        "governing_flexure": [
            k
            for k, s in sides.items()
            if s["moment_knm_m"] == max(v["moment_knm_m"] for v in sides.values())
        ],
        "governing_shear": [
            k
            for k, s in sides.items()
            if s["shear_ratio"] == max(v["shear_ratio"] for v in sides.values())
        ],
    }


def perimeter_moment(
    first_knm: float, span_m: float, width_m: float, depth_mm: float
) -> tuple[float, float]:
    """Cl. 31.3.3 and 31.6.2.2. Return shear couple (kN.m) and edge increment (MPa)."""
    inertia = span_m**3 / 6 + width_m * span_m**2 / 2
    alpha = 1 / (1 + 2 / 3 * math.sqrt(span_m / width_m))
    shear = (1 - alpha) * first_knm
    return shear, shear * (span_m / 2) / (inertia * depth_mm)


def _punch(
    p: FixedPadSection, pu: float, gx: float, gy: float, eccentric: bool
) -> _Record:
    # Equal areas in the two orthogonal layers. Their centroid is the mean d.
    depth = (p.dx + p.dy) / 2
    direct = footing_punching_shear(
        Pu_kN=pu,
        L_mm=p.side_mm,
        B_mm=p.side_mm,
        d_mm=depth,
        a_mm=p.column_x_mm,
        b_mm=p.column_y_mm,
        fck=p.fck,
    )
    if not direct.is_applicable:
        return {
            "status": "HOLD",
            "reason": "NO_FULL_INTERIOR_PERIMETER",
            "depth_mm": depth,
        }
    # For a centred interior perimeter the linear terms integrate to zero
    # inside the critical area. Only the direct term uses the axial kernel.
    # Stress from the exterior normal-load moment is a sensitivity, not a
    # verified connection moment or a resistance to horizontal actions.
    a, b = (p.column_x_mm + depth) / 1000, (p.column_y_mm + depth) / 1000
    side = p.side_mm / 1000

    _, x = perimeter_moment(gx * (side**4 - b * a**3) / 12, a, b, depth)
    _, y = perimeter_moment(gy * (side**4 - a * b**3) / 12, b, a, depth)
    stresses = [direct.tau_v_nmm2 + i * x + j * y for i in (-1, 1) for j in (-1, 1)]
    maximum = max(map(abs, stresses))
    return {
        "depth_mm": depth,
        "perimeter_mm": direct.perimeter_mm,
        "shear_kn": direct.Vu_punch_kN,
        "direct_mpa": direct.tau_v_nmm2,
        "corners_mpa": stresses,
        "maximum_mpa": maximum,
        "limit_mpa": direct.tau_c_nmm2,
        "model": "NORMAL_PRESSURE_SENSITIVITY" if eccentric else "DIRECT",
        "critical_corners": [
            k
            for k, v in zip(("-X -Y", "-X +Y", "+X -Y", "+X +Y"), stresses, strict=True)
            if abs(v) == maximum
        ],
        "status": (
            "FAIL" if maximum > direct.tau_c_nmm2 else "HOLD" if eccentric else "PASS"
        ),
    }


def check_fixed_pad(p: FixedPadSection, contact: PadContact) -> _Record:
    """Factored actions from the checked transfer. A trial never grants approval."""
    pu = -contact.on_pad_at_joint[2]
    if (
        tuple(contact.arm_mm) != (0, 0, p.thickness_mm)
        or not contact.full_contact
        or pu <= 0
        or contact.required_ground_resultant[5]
        or contact.on_pad_at_joint[5]
    ):
        return {"status": "HOLD", "reason": "UNSUPPORTED_TRANSFER"}
    q = pu / (p.side_mm / 1000) ** 2
    # q = P/A - My*x/Iy + Mx*y/Ix in kPa with x,y in m. The uniform
    # body weights cancel from P only. Keep the translated underside moments.
    side = p.side_mm / 1000
    _, _, _, mx, my, _ = contact.required_ground_resultant
    gx, gy = -12 * my / side**4, 12 * mx / side**4
    if q - (abs(gx) + abs(gy)) * side / 2 <= 0:
        return {"status": "HOLD", "reason": "NET_REVERSAL_REQUIRES_TWO_FACE_CHECK"}
    uniform = None
    if contact.concentric:
        uniform = footing_one_way_shear_directions(
            Pu_kN=pu,
            L_mm=p.side_mm,
            B_mm=p.side_mm,
            d_L_mm=p.dx,
            d_B_mm=p.dy,
            a_mm=p.column_x_mm,
            b_mm=p.column_y_mm,
            fck=p.fck,
            pt_L_percent=p.steel_mm2_m / (10 * p.dx),
            pt_B_percent=p.steel_mm2_m / (10 * p.dy),
        )
    axes = {}
    for key, d, col, gradient in (
        ("X", p.dx, p.column_x_mm, gx),
        ("Y", p.dy, p.column_y_mm, gy),
    ):
        cant = (p.side_mm - col) / 2
        projection = cant / 1000
        face = col / 2000
        faces = {}
        for label, sign in (("-", -1), ("+", 1)):
            # Average over the full transverse width cancels the orthogonal
            # gradient. Integrate q*s from the column face to this edge.
            slope = sign * gradient
            moment = (q + slope * face) * projection**2 / 2 + slope * projection**3 / 3
            if uniform is not None:
                section = uniform.along_length if key == "X" else uniform.along_breadth
            else:
                midpoint = (face + d / 1000 + side / 2) / 2
                section = _section(
                    (q + slope * midpoint) / 1000,
                    cant,
                    d,
                    p.side_mm,
                    p.fck,
                    p.steel_mm2_m / (10 * d),
                    "L" if key == "X" else "B",
                )
            faces[label] = (moment, section)
        axes[key] = _direction(p, d, cant, faces)
    punch = _punch(p, pu, gx, gy, not contact.concentric)
    ratios = {
        k: max(v["shear_ratio"] for v in axis["sides"].values())
        for k, axis in axes.items()
    }
    failed = [
        f"{k}{s}.{check}"
        for k, axis in axes.items()
        for s, face in axis["sides"].items()
        for check in ("flexure", "shear")
        if face[check] == "FAIL"
    ]
    if punch["status"] == "FAIL":
        failed.append("punching")
    return {
        "status": "FAIL" if failed else punch["status"],
        "net_mean_kpa": q,
        "gradient_kpa_m": [gx, gy],
        "axes": axes,
        "governing_shear": [k for k, r in ratios.items() if r == max(ratios.values())],
        "punching": punch,
        "failed": failed,
    }


def check_fixed_mesh(p: FixedPadSection) -> _Record:
    """Centre the specified pitch. No bar substitution, bends or effective anchorage credit."""
    phi = p.diameter_mm
    count = p.bars_per_axis
    edge = (p.side_mm - (count - 1) * p.pitch_mm) / 2
    provided = p.provided_mm2
    minimum = 0.0012 * p.side_mm * p.thickness_mm
    development = calculate_development_length_unrounded(phi, p.fck, p.fy)
    failures = []
    if provided < minimum:
        failures.append("MINIMUM_STEEL")
    if provided + 1e-7 < p.nominal_mm2_m * p.side_mm / 1000:
        failures.append("NOMINAL_STRIP_AREA_NOT_DELIVERED")
    if p.cover_mm < 50 or phi > p.thickness_mm / 8 or p.pitch_mm > min(300, 3 * p.dy):
        failures.append("COVER_DIAMETER_OR_SPACING")
    lengths = {}
    for axis, width in (("X", p.column_x_mm), ("Y", p.column_y_mm)):
        lengths[axis] = (p.side_mm - width) / 2 - p.cover_mm
        if lengths[axis] < development:
            failures.append(axis + "_ANCHORAGE")
    return {
        "bars_per_axis": count,
        "edge_centre_mm": edge,
        "side_clear_mm": edge - phi / 2,
        "lower": "X",
        "pitch_mm": p.pitch_mm,
        "diameter_mm": phi,
        "bar_length_mm": p.side_mm - 2 * p.cover_mm,
        "provided_mm2": provided,
        "minimum_mm2": minimum,
        "available_each_end_mm": lengths,
        "required_tension_mm": development,
        "failed": failures,
        "geometric_screen": "FAIL" if failures else "PASS",
        "detailing": "HOLD",
    }


def straight_transfer_trial(
    p: FixedPadSection, *, bar_count: int, diameter_mm: float
) -> _Record:
    """Cl. 34.4.3 trial only. Match the column bar count and diameter one for one.

    Cover gives an optimistic upper bound before allowing for bottom mat
    interference. No lap, bend, coupler or reduced bar stress is assumed.
    """
    require_finite_real("diameter_mm", diameter_mm)
    if type(bar_count) is not int or bar_count <= 0 or not 0 < diameter_mm <= 36:
        raise ValueError("Require the actual column count and supported bar diameter.")
    available = p.thickness_mm - p.cover_mm
    tension = calculate_development_length_unrounded(diameter_mm, p.fck, p.fy)
    compression = calculate_development_length_unrounded(
        diameter_mm, p.fck, p.fy, in_compression=True
    )
    area = bar_count * math.pi * diameter_mm**2 / 4
    minimum = 0.005 * p.column_x_mm * p.column_y_mm
    failed = []
    if bar_count < 4 or area < minimum:
        failed.append("COUNT_OR_AREA")
    if available < compression:
        failed.append("STRAIGHT_COMPRESSION_DEVELOPMENT")
    if available < tension:
        failed.append("STRAIGHT_TENSION_DEVELOPMENT")
    return {
        "scope": "SYNTHETIC_MATCHING_STRAIGHT_DOWELS_AT_FULL_STRESS",
        "count": bar_count,
        "diameter_mm": diameter_mm,
        "area_mm2": area,
        "minimum_mm2": minimum,
        "maximum_embedment_mm": available,
        "compression_mm": compression,
        "tension_mm": tension,
        "failed": failed,
        "status": "FAIL" if failed else "HOLD",
        "column_side_lap": "HOLD",
    }


def interface_pressures(p: FixedPadSection, contact: PadContact) -> _Record:
    """Linear stress screen at the loaded area. Equal grades, no A1 enhancement.

    Use the moment at the top, before moving to the underside. No pad
    weight crosses this interface. This cannot resolve eccentric transfer.
    """
    _, _, fz, mx, my, _ = contact.on_pad_at_joint
    a, b = p.column_x_mm, p.column_y_mm
    mean = -1000 * fz / (a * b)
    stresses = [
        mean + 6e6 / (a * b) * (i * my / a - j * mx / b)
        for i in (-1, 1)
        for j in (-1, 1)
    ]
    limit = 0.45 * p.fck
    return {
        "mean_mpa": mean,
        "corners_mpa": stresses,
        "unenhanced_limit_mpa": limit,
        "compression_only": min(stresses) > 0,
        "peak_within_limit": max(stresses) <= limit,
        "axial_screen": (
            ("PASS" if mean <= limit else "FAIL") if contact.concentric else "HOLD"
        ),
        "transfer": "HOLD",
    }
