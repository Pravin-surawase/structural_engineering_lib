# SPDX-License-Identifier: MIT
"""Centred column-to-pad connection under concurrent global actions.

+Z upward. Forces in kN, moments in kN.m, dimensions in mm and stresses
in MPa unless otherwise named. No site resistance or material approval.
"""

from __future__ import annotations

import math
from itertools import product
from typing import Any

from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
)
from structural_lib.codes.is456.column._strain_compatibility import (
    CONCRETE_PEAK_FACTOR,
    concrete_stress_at_strain,
)
from structural_lib.codes.is456.column.service_section import _Stiffness
from structural_lib.codes.is456.common.constants import EPSILON_C0

from .contact import PadContact
from .fixed_pad import FixedPadSection, perimeter_moment
from .punching_shear import footing_punching_shear

_Record = dict[str, Any]
_Points = dict[str, tuple[float, float]]
_SIGNS = tuple(product((-1, 1), repeat=2))


def connection_cut(
    p: FixedPadSection, t: PadContact, *, uniform_base_shear: bool
) -> _Record:
    """Isolate the central plug. Include the basal traction inside its plan.

    Uniform tangential traction is an explicit synthetic boundary condition.
    Translate both applied resultants to the centroid of the vertical shear
    section, at half the effective depth below the column face.
    """
    fx, fy, pu, mx, my, mz = (-v for v in t.on_pad_at_joint)
    if (
        pu <= 0
        or not t.full_contact
        or tuple(t.arm_mm) != (0, 0, p.thickness_mm)
        or mz
        or t.required_ground_resultant[5]
    ):
        return {"status": "HOLD", "reason": "UNSUPPORTED_CONTACT_OR_TORSION"}
    if (fx or fy) and not uniform_base_shear:
        return {"status": "HOLD", "reason": "NO_LATERAL_PATH"}
    depth = (p.dx + p.dy) / 2
    direct = footing_punching_shear(
        Pu_kN=pu,
        L_mm=p.side_mm,
        B_mm=p.side_mm,
        a_mm=p.column_x_mm,
        b_mm=p.column_y_mm,
        d_mm=depth,
        fck=p.fck,
    )
    if not direct.is_applicable:
        return {"status": "HOLD", "reason": "NO_FULL_INTERIOR_PERIMETER"}
    side = p.side_mm / 1000
    a, b = (p.column_x_mm + depth) / 1000, (p.column_y_mm + depth) / 1000
    fraction = a * b / side**2
    top = depth / 2000
    bottom = p.thickness_mm / 1000 - top
    # The uniform body loads cancel from the vertical net force. The
    # tangential loads at -D have a separate lever arm about the section.
    face = (-fx, -fy, -pu, -mx + top * fy, -my - top * fx, 0.0)
    bx, by, _, gx, gy, _ = t.required_ground_resultant
    inner = (
        fraction * bx,
        fraction * by,
        fraction * pu,
        gx * a * b**3 / side**4 + bottom * fraction * by,
        gy * b * a**3 / side**4 - bottom * fraction * bx,
        0.0,
    )
    cut = [-u - v for u, v in zip(face, inner, strict=True)]
    if abs(cut[2] - direct.Vu_punch_kN) > 1e-7:
        raise ValueError("Net punching force and plug balance disagree.")
    # Recover the same cut from all tractions outside the perimeter. The
    # moment of the remaining horizontal force acts below the cut centroid.
    outer = (
        bx * (1 - fraction),
        by * (1 - fraction),
        pu * (1 - fraction),
        gx * (1 - a * b**3 / side**4) + bottom * by * (1 - fraction),
        gy * (1 - b * a**3 / side**4) - bottom * bx * (1 - fraction),
        0.0,
    )
    residual = [u - v for u, v in zip(cut, outer, strict=True)]
    if not all(abs(v) <= 1e-7 for v in residual):
        raise ValueError(
            "Inside and outside free bodies disagree at the punching section."
        )
    # Linearly varying perimeter stress. +Mx loads +Y, +My loads -X.
    sx, y = perimeter_moment(cut[3], b, a, depth)
    sy, x = perimeter_moment(cut[4], a, b, depth)
    extra = [j * y - i * x for i, j in _SIGNS]
    stress = [direct.tau_v_nmm2 + v for v in extra]
    peak = max(map(abs, stress))
    return {
        "status": "BALANCED",
        "closure_kn_knm": residual,
        "cut_depth_mm": depth / 2,
        "face_at_cut": face,
        "inside_at_cut": inner,
        "cut": cut,
        "direct_mpa": direct.tau_v_nmm2,
        "unbalanced_mpa": extra,
        "corners_mpa": stress,
        "maximum_mpa": peak,
        "limit_mpa": direct.tau_c_nmm2,
        "peak_corners": [
            name
            for name, v in zip(
                ("-X -Y", "-X +Y", "+X -Y", "+X +Y"), stress, strict=True
            )
            if abs(v) == peak
        ],
        "shear_couple_knm": [sx, sy],
        "flexure_couple_knm": [cut[3] - sx, cut[4] - sy],
        "top_shear_kpa": math.hypot(fx, fy) * 1e6 / (p.column_x_mm * p.column_y_mm),
        "base_shear_kpa": math.hypot(bx, by) / side**2,
    }


def compression_state(
    p: FixedPadSection,
    centres: _Points,
    diameter_mm: float,
    n_kn: float,
    mx_knm: float,
    my_knm: float,
) -> _Record:
    """Equilibrate the *applied* ULS actions, not a section at its limiting curvature.

    Fig. 21 first branch only. The affine strain plane uses (1,y,-x) on
    half-section coordinates. 2x2 Gauss integrates the quadratic concrete
    and first moments exactly. Net steel replaces concrete at each bar.
    """
    hx, hy = p.column_x_mm / 2, p.column_y_mm / 2
    load = (1000 * n_kn, mx_knm * 1e6 / hy, my_knm * 1e6 / hx)
    area = math.pi * diameter_mm**2 / 4
    points = {k: (1.0, y / hy, -x / hx) for k, (x, y) in centres.items()}
    fibres = [
        ((1.0, i / math.sqrt(3), j / math.sqrt(3)), hx * hy, False) for i, j in _SIGNS
    ]
    fibres.extend((point, area, True) for point in points.values())
    plane = (0.0, 0.0, 0.0)
    peak = CONCRETE_PEAK_FACTOR * p.fck
    for _ in range(20):
        forces = []
        tangent = []
        for v, w, bar in fibres:
            e = plane[0] + plane[1] * v[1] + plane[2] * v[2]
            concrete = concrete_stress_at_strain(e, p.fck)
            slope = 2 * peak * (1 - e / EPSILON_C0) / EPSILON_C0
            forces.append((v, w * (200000 * e - concrete if bar else concrete)))
            tangent.append((v, w * (200000 - slope if bar else slope)))
        residual = tuple(
            load[k] - math.fsum(v[k] * f for v, f in forces) for k in range(3)
        )
        if max(map(abs, residual)) < 1e-6:
            stress = {
                k: 200000 * (plane[0] + plane[1] * v[1] + plane[2] * v[2])
                for k, v in points.items()
            }
            if min(stress.values()) <= 0 or max(stress.values()) > 0.8 * p.fy / 1.15:
                break
            return {
                "status": "BALANCED",
                "bar_mpa": stress,
                "residual_kn_knm": [
                    residual[0] / 1000,
                    residual[1] * hy / 1e6,
                    residual[2] * hx / 1e6,
                ],
                "corner_mpa": [
                    concrete_stress_at_strain(
                        plane[0] + j * plane[1] - i * plane[2], p.fck
                    )
                    for i, j in _SIGNS
                ],
            }
        update = _Stiffness.from_points(tangent).solve(
            (residual[0], residual[1], residual[2])
        )
        if update is None:
            break
        plane = (plane[0] + update[0], plane[1] + update[1], plane[2] + update[2])
        delta = abs(plane[1]) + abs(plane[2])
        if plane[0] <= delta or plane[0] + delta >= EPSILON_C0:
            break
    return {"status": "HOLD", "reason": "OUTSIDE_FULL_COMPRESSION_BRANCH"}


def compression_development(
    p: FixedPadSection,
    centres: _Points,
    diameter_mm: float,
    cut: _Record,
    minimum_xy_mm: tuple[float, float],
) -> _Record:
    """Bound bar development with both minimum eccentricities, reversing each sign.

    The extra four probes are a local conservative sensitivity. They never
    replace the signed analysis forces used for equilibrium or punching.
    """
    n, mx, my = cut["p_kn"], cut["mx_knm"], cut["my_knm"]
    actual = compression_state(p, centres, diameter_mm, n, mx, my)
    if actual["status"] != "BALANCED":
        return actual
    ex = max(abs(mx), n * minimum_xy_mm[0] / 1000)
    ey = max(abs(my), n * minimum_xy_mm[1] / 1000)
    envelope = actual["bar_mpa"].copy()
    for i, j in _SIGNS:
        probe = compression_state(p, centres, diameter_mm, n, i * ex, j * ey)
        if probe["status"] != "BALANCED":
            return dict(actual, status="HOLD", reason="ECCENTRICITY_BOUND_UNRESOLVED")
        for bar, stress in probe["bar_mpa"].items():
            envelope[bar] = max(envelope[bar], stress)
    needed = {
        bar: calculate_development_length_unrounded(
            diameter_mm, p.fck, p.fy, stress_ratio=stress / p.fy, in_compression=True
        )
        for bar, stress in envelope.items()
    }
    return dict(
        actual,
        probe_magnitudes_knm=[ex, ey],
        envelope_mpa=envelope,
        development_mm=needed,
        required_mm=max(needed.values()),
    )


def continuation_detail(
    p: FixedPadSection,
    centres: _Points,
    diameter_mm: float,
    mesh: _Record,
    *,
    embed_mm: float,
    clear_height_mm: float,
    mesh_gap_mm: float,
    reinforcement: _Record,
    first_hoop_mm: float,
) -> _Record:
    """Check continuous, straight extensions. The column ties are not footing ties.

    Find the nearest distance from a flat-ended vertical cylinder to each
    horizontal line, subtracting the mesh radius. Mesh coordinates and
    bar ends use the actual centred finite arrangement.
    """
    phi = diameter_mm
    steel = len(centres) * math.pi * phi**2 / 4
    minimum = 0.005 * p.column_x_mm * p.column_y_mm
    full = calculate_development_length_unrounded(phi, p.fck, p.fy)
    full_c = calculate_development_length_unrounded(
        phi, p.fck, p.fy, in_compression=True
    )
    trial_clear = max(
        phi, p.diameter_mm, reinforcement["aggregate_size_mm"] + 5, mesh_gap_mm
    )
    lines = [
        mesh["edge_centre_mm"] - p.side_mm / 2 + i * p.pitch_mm
        for i in range(mesh["bars_per_axis"])
    ]
    gaps: dict[str, dict[str, float]] = {}
    for key, (x, y) in centres.items():
        gaps[key] = {}
        for direction, across, depth in (("X", y, p.dx), ("Y", x, p.dy)):
            horizontal = max(min(abs(across - s) for s in lines) - phi / 2, 0.0)
            gaps[key][direction] = (
                math.hypot(horizontal, max(depth - embed_mm, 0.0)) - p.diameter_mm / 2
            )
    gap = min(min(g.values()) for g in gaps.values())
    side = (
        p.side_mm / 2 - max(max(abs(x), abs(y)) for x, y in centres.values()) - phi / 2
    )
    bottom = p.thickness_mm - embed_mm
    tie = reinforcement["tie"]
    pitch = tie["spacing_mm"]
    offsets = [0.0] + [t["station_offset_mm"] for t in reinforcement["cross_ties"]]
    count = 1 + math.floor(
        (clear_height_mm - first_hoop_mm - max(offsets) - tie["diameter_mm"] / 2)
        / pitch
    )
    last = first_hoop_mm + (count - 1) * pitch
    failures = []
    if min(side, bottom) < p.cover_mm:
        failures.append("COVER")
    if gap < trial_clear:
        failures.append("MESH_CLEARANCE")
    clear, required = p.mesh_clearance_mm(reinforcement["aggregate_size_mm"])
    if clear < required:
        failures.append("BOTTOM_BAR_SPACING")
    if steel < minimum or len(centres) < 4:
        failures.append("TRANSFER_STEEL")
    if clear_height_mm < full:
        failures.append("COLUMN_SIDE_DEVELOPMENT")
    if (
        count < 1
        or first_hoop_mm < tie["diameter_mm"] / 2
        or first_hoop_mm + max(offsets) > pitch
        or clear_height_mm - last > pitch
        or pitch > min(p.column_x_mm, p.column_y_mm, 16 * phi, 300)
    ):
        failures.append("TIE_ZONE")
    return {
        "status": "FAIL" if failures else "PASS",
        "failed": failures,
        "transfer_area_mm2": steel,
        "minimum_mm2": minimum,
        "bar_centres_xy_mm": centres,
        "diameter_mm": phi,
        "pad_end_z_mm": -embed_mm,
        "unspliced_to_z_mm": clear_height_mm,
        "lap": "NONE_IN_CHECKED_ZONE",
        "lower_cover_mm": bottom,
        "side_cover_mm": side,
        "mesh_gaps_mm": gaps,
        "least_gap_mm": gap,
        "required_clear_mm": trial_clear,
        "full_compression_mm": full_c,
        "full_tension_mm": full,
        "full_stress_footing": "PASS" if embed_mm >= full else "FAIL",
        "hoop_count": count,
        "first_hoop_mm": first_hoop_mm,
        "last_hoop_mm": last,
        "hoop_pitch_mm": pitch,
        "link_offsets_mm": offsets,
        "confinement": "HOLD",
    }


def traction_screen(
    transfer: _Record,
    top_min_mpa: float,
    base_min_kpa: float,
    trial_coefficient: float | None,
) -> _Record:
    """Worst local Coulomb threshold for uniform tractions, no cohesion.

    An assumed coefficient is a synthetic control only. It cannot supply
    missing joint condition, soil, sliding or construction evidence.
    """
    if transfer["status"] != "BALANCED" or min(top_min_mpa, base_min_kpa) <= 0:
        return {"status": "HOLD", "resistance": "HOLD"}
    top = transfer["top_shear_kpa"] / (1000 * top_min_mpa)
    base = transfer["base_shear_kpa"] / base_min_kpa
    status = "NOT_LOADED" if max(top, base) == 0 else "HOLD"
    if trial_coefficient is not None and max(top, base) > 0:
        status = "PASS" if max(top, base) <= trial_coefficient else "FAIL"
    return {
        "status": status,
        "resistance": "HOLD",
        "top_ratio": top,
        "base_ratio": base,
        "trial_coefficient": trial_coefficient,
    }
