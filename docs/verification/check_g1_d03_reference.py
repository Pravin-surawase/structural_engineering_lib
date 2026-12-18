"""Check frozen G+1 targets by statics and existing independent section references."""

from __future__ import annotations

import hashlib
import json
import math
from decimal import Decimal
from itertools import product
from pathlib import Path

from check_library_027_references import section
from check_library_029_col02_reference import axis_reference

HERE = Path(__file__).resolve().parent
DATA = HERE / "g1-d03"
PARENT = HERE.parents[1] / "Python/examples/g1_reference/reference.json"
BASIS, ACTIONS, TARGETS = [
    DATA / name for name in ("basis.json", "actions.json", "targets.json")
]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def compare(expected, actual, limits, path="reference"):
    """Numerical tolerances apply only inside identical selections and shapes."""
    if isinstance(expected, dict):
        if expected.keys() != actual.keys():
            raise ValueError(f"Missing or unexpected key at {path}")
        for key, value in expected.items():
            compare(value, actual[key], limits, f"{path}/{key}")
    elif isinstance(expected, list):
        for i, (x, y) in enumerate(zip(expected, actual, strict=True)):
            compare(x, y, limits, f"{path}/{i}")
    elif type(expected) in (int, float):
        if (
            type(actual) in (int, float)
            and math.isfinite(actual)
            and math.isfinite(expected)
        ):
            if abs(expected - actual) <= limits["abs"] + limits["rel"] * abs(expected):
                return
        raise ValueError(f"{path} expected {expected}, got {actual}")
    elif expected != actual:
        raise ValueError(f"{path} expected {expected}, got {actual}")


def published_example(printed):
    # IIT Kharagpur Lesson 6. Use its own coefficients, not the G+1 sections.
    moment = (0.25 * 0.5 * 25 + 7) * 1.5 * 8**2 / 8
    b, a = 0.87 * 415 * 450, 0.87 * 415**2 / (250 * 20)
    steel = 2 * moment * 1e6 / (b + math.sqrt(b * b - 4 * a * moment * 1e6))
    limit = Decimal("2.76") * 250 * 450**2 / 1_000_000
    working = {"Mu_kNm": moment, "Mu_lim_kNm": limit, "Ast_mm2": steel}
    for key, value in working.items():
        stated = Decimal(printed[key])
        half = Decimal("0.5").scaleb(stated.as_tuple().exponent)
        if abs(Decimal(str(value)) - stated) > half:
            raise ValueError(f"{key} outside published precision")
    return {key: float(value) for key, value in working.items()}


def equilibrium(ref, rows, gravity, lateral):
    """Check every cut without an FE library, including moments about each i end."""
    grid = ref["grid"]
    trial = ref["trial"]
    forces = {node: [0.0] * 6 for node in grid["nodes"]}
    expected_ids = {
        m["id"]
        for family in ("spans", "columns", "base_positions")
        for m in grid[family]
    }
    if rows.keys() != expected_ids:
        raise ValueError("Incomplete or unexpected action inventory")
    residuals = []
    for obj in grid["spans"] + grid["columns"]:
        key = obj["id"]
        i, j = obj["ends"]
        vector = rows[key]
        if len(vector) != 12:
            raise ValueError(f"Missing member end for {key}")
        left, right = vector[:6], vector[6:]
        for node, end in ((i, left), (j, right)):
            for k, value in enumerate(end):
                forces[node][k] += value
        dx, dy, dz = (
            float(trial[axis + "_mm"][v] - trial[axis + "_mm"][u]) / 1000
            for axis, u, v in zip(
                "xyz", (*i[-2:], i[:2]), (*j[-2:], j[:2]), strict=True
            )
        )
        # Per-bay loads by tributary width, independent of the solver adapters.
        width = 4 if i[-1] == "2" else 2
        pressure = 8 if i.startswith("L1") else 6
        weight = gravity * (3 * (dx + dy) + pressure * width * dx)
        fx, fy, fz = right[:3]
        extra = [
            0,
            0,
            -weight,
            dy * (fz - weight / 2) - dz * fy,
            dz * fx - dx * (fz - weight / 2),
            dx * fy - dy * fx,
        ]
        residuals.extend(a + b + c for a, b, c in zip(left, right, extra, strict=True))
    for node, values in forces.items():
        h = lateral if node.startswith("RF") else 0
        load = [4 * h, 3 * h, -18 * gravity, 0, 0, 0]
        if node.startswith("B0"):
            load = rows["F-" + node[-2:]]
        residuals.extend(a - b for a, b in zip(values, load, strict=True))
    # Check the complete set of base actions about B0-B2, including lever arms.
    total = [
        36 * lateral,
        27 * lateral,
        -1768 * gravity,
        -27 * 6.4 * lateral,
        36 * 6.4 * lateral,
        0,
    ]
    for base in grid["base_positions"]:
        point = base["at"]
        x = trial["x_mm"][point[-2]] / 1000 - 5
        y = trial["y_mm"][point[-1]] / 1000 - 4
        fx, fy, fz, mx, my, mz = rows[base["id"]]
        for k, v in enumerate(
            (fx, fy, fz, mx + y * fz, my - x * fz, mz + x * fy - y * fx)
        ):
            total[k] += v
    residuals.extend(total)
    if any(not math.isfinite(v) or abs(v) > 1e-7 for v in residuals):
        raise ValueError("Unbalanced member, joint or base actions")
    return max(map(abs, residuals))


def strip(basis, bars, d, demand):
    """Rounded IS 456 section model on a one metre strip, for these under-reinforced cases."""
    material = basis["sections"]
    fck, fy = material["fck_MPa"], material["fy_MPa"]
    diameter, spacing = bars
    steel = math.pi * diameter**2 / 4 * 1000 / spacing
    tension = 0.87 * fy * steel
    xu = tension / (0.36 * fck * 1000)
    if not 0 < xu < 0.46 * d:
        raise ValueError("Outside the Fe500 singly reinforced reference")
    capacity = tension * (d - 0.42 * xu) / 1e6
    return {
        "d_mm": d,
        "As_mm2_m": steel,
        "xu_mm": xu,
        "resistance_kNm_m": capacity,
        "demand_kNm_m": demand,
        "flexure_only": "PASS" if capacity >= demand else "FAIL",
    }


def slab(basis):
    panel = basis["sections"]["L1-P-A1"]
    variants = [
        panel,
        basis["controls"]["slab_inadequate"],
        basis["controls"]["slab_changed"],
    ]
    results = {}
    for layout in variants:
        bars = layout["bottom_mm"]
        d = 150 - panel["clear_cover_mm"] - bars[0] / 2
        results[layout["revision"]] = strip(basis, bars, d, 1.5 * 8 * 4**2 / 8)
    return {
        "governing": "U0",
        "edge_reaction_kN_m": 1.5 * 8 * 4 / 2,
        "revisions": results,
    }


def beam_section(cage, rounded):
    data = {
        "depth_mm": 550,
        "width_mm": 300,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "bar_layers": [
            {
                "depth_from_top_mm": y,
                "diameters_mm": [cage["dia_mm"]] * len(cage["x_from_left_mm"]),
            }
            for y in cage["y_from_top_mm"]
        ],
    }
    lo, hi = 1.0, 220.0
    for _ in range(64):
        xu = (lo + hi) / 2
        force, moment = section(data, xu, rounded_beam_block=rounded)
        if force < 0:
            lo = xu
        else:
            hi = xu
    if abs(force) > 1e-5:
        raise ValueError("Pure bending equilibrium failed")
    return {"xu_mm": xu, "resistance_kNm": moment / 1e6}


def beam_cuts(row, w):
    # Left free body. Local 1=X, 2=Z, 3=-Y. Sagging is -M3.
    p, fy, v, t, my, mz = row[:6]
    peak = v / w
    if not 0.225 < peak < 4.775:
        raise ValueError("Peak outside physical span")
    return {
        key: [
            x * 1000,
            p,
            v - w * x,
            -fy,
            t,
            mz - x * fy,
            -(my + v * x - w * x * x / 2),
        ]
        for key, x in (("i_face", 0.225), ("sagging", peak), ("j_face", 4.775))
    }


def column(basis, row):
    cage = basis["sections"]["B2"]
    bars = {i: (225 + x, 250 - y) for i, (x, y) in enumerate(cage["bar_centres_xy_mm"])}
    pu = row[2]
    inputs = {
        "b_mm": 450,
        "D_mm": 500,
        "pu_kn": pu,
        "longitudinal_bar_diameter_mm": cage["dia_mm"],
        "fck_nmm2": 25,
        "fy_nmm2": 500,
    }
    axes = [axis_reference(inputs, bars, axis) for axis in "xy"]
    capacity = [axis["capacity_knm"] for axis in axes]
    steel = len(bars) * math.pi * cage["dia_mm"] ** 2 / 4
    puz = (0.45 * 25 * (450 * 500 - steel) + 0.75 * 500 * steel) / 1000
    if not 0 < pu / puz < 0.2:
        raise ValueError("Outside the unit exponent interval")
    # Short-section diagnostic only. Check minimum eccentricity separately on each axis.
    cx, cy = capacity
    minimum = max(
        pu * (3200 / 500 + 500 / 30) / 1000 / cx,
        pu * (3200 / 500 + 450 / 30) / 1000 / cy,
    )
    result = {
        "Pu_kN": pu,
        "xu_x_y_mm": [axis["xu_mm"] for axis in axes],
        "Mx1_My1_kNm": capacity,
        "alpha_n": 1,
        "minimum_ratio": minimum,
    }
    for end, sign, offset in (("i", 1, 0), ("j", -1, 6)):
        mx, my = (sign * m for m in row[offset + 3 : offset + 5])
        interaction = abs(mx) / cx + abs(my) / cy
        result[end] = {
            "Mx_My_kNm": [mx, my],
            "interaction": interaction,
            "section_ratio": max(interaction, minimum),
        }
    return result


def pad(basis, reaction, gravity):
    footing = basis["foundation"]
    a, h = footing["side_m"], footing["thickness_m"]
    fx, fy, fz, mx, my, mz = reaction
    n = fz + gravity * a * a * h * footing["density_kN_m3"]
    mx, my = mx - h * fy, my + h * fx
    corners = [
        n / a**2 + 6 * (sy * mx - sx * my) / a**3
        for sx, sy in product((-1, 1), repeat=2)
    ]
    if min(corners) <= 0:
        raise ValueError("Outside full contact")
    concentric = all(abs(v) <= 1e-7 for v in (fx, fy, mx, my, mz))
    return {
        "vertical_kN": n,
        "Mx_My_kNm": [mx, my],
        "ex_ey_mm": [-1000 * my / n, 1000 * mx / n],
        "corner_kPa": corners,
        "concentric_method": "IN_SCOPE" if concentric else "UNSUPPORTED",
    }


def gravity_pad(basis, reaction):
    # Uniform upward pressure less the uniform pad weight. No second weight addition.
    f = basis["foundation"]
    a = f["side_m"]
    q = reaction[2] / a**2
    dx = 1000 * f["thickness_m"] - f["clear_cover_mm"] - f["bottom_X_mm"][0] / 2
    dy = dx - (f["bottom_X_mm"][0] + f["bottom_Y_mm"][0]) / 2
    result = {"net_kPa": q}
    for axis, width, d in (("X", 0.45, dx), ("Y", 0.50, dy)):
        projection = (a - width) / 2
        result[axis] = strip(basis, f[f"bottom_{axis}_mm"], d, q * projection**2 / 2)
        result[axis]["one_way_shear_kN_m"] = q * (projection - d / 1000)
    d = (dx + dy) / 2
    perimeter = 2 * (450 + 500 + 2 * d)
    result["punching_MPa"] = (
        (reaction[2] - q * (0.45 + d / 1000) * (0.5 + d / 1000))
        * 1000
        / (perimeter * d)
    )
    return result


def joint_geometry(cage, x_rows, y_rows):
    """Only test intersections of straight beam bars with vertical C1 bars."""
    hits = []
    minimum = math.inf
    for axis, rows, transverse in (("X", x_rows, 1), ("Y", y_rows, 0)):
        radius = (rows["dia_mm"] + cage["dia_mm"]) / 2
        for pos, depth in product(rows["x_from_left_mm"], rows["y_from_top_mm"]):
            for x, y in cage["bar_centres_xy_mm"]:
                gap = abs(pos - 150 - (x, y)[transverse]) - radius
                minimum = min(minimum, gap)
                if gap < 0:
                    hits.append([axis, pos, depth, x, y])
    return {
        "intersections": hits,
        "min_surface_gap_mm": minimum,
        "interference_only": "FAIL" if hits else "CLEAR",
        "joint_acceptance": "HOLD",
    }


def derive(ref, basis, rows):
    selectors = basis["loading"]["selectors"]
    if rows.keys() != selectors.keys():
        raise ValueError("Missing or unexpected selection")
    trace = ref["grid"]["first_trace"]
    spans, stack = trace["line"], trace["segments"]
    joint = trace["intersection"]
    ends = {
        obj["id"]: "ij"[obj["ends"].index(joint)]
        for group in ("spans", "columns")
        for obj in ref["grid"][group]
        if joint in obj["ends"]
    }
    joint_row = next(row for row in ref["grid"]["intersections"] if row["id"] == joint)
    if len(ends) != 6 or sorted(ends) != sorted(joint_row["incident"]):
        raise ValueError("Incomplete L1-B2 joint")
    pads, beams, columns = {}, {}, {}
    for key, (g, h) in selectors.items():
        case = rows[key]
        equilibrium(ref, case, g, h)
        pads[key] = pad(basis, case["F-B2"], g)
        beams[key] = {member: beam_cuts(case[member], 35 * g) for member in spans}
        if key.startswith("U"):
            columns[key] = {member: column(basis, case[member]) for member in stack}
    if pads["U0"]["concentric_method"] != "IN_SCOPE":
        raise ValueError("Eccentric U0 cannot enter the uniform member checks")
    sections = basis["sections"]
    b1 = sections["L1-X-2"]
    b2 = basis["controls"]["joint_changed"]
    return {
        "published_working": published_example(basis["published_example"]["printed"]),
        "slab_L1-P-A1": slab(basis),
        "beam_line": {
            "cut_order": [
                "station_mm",
                "P_compression_kN",
                "V2_kN",
                "V3_kN",
                "T_kNm",
                "M2_kNm",
                "M3_kNm",
            ],
            "cuts": beams,
            "pure_bending_only": {
                rev: {
                    "rounded_block": beam_section(layout, True),
                    "integrated_block": beam_section(layout, False),
                }
                for rev, layout in (("B1", b1), ("B2", b2))
            },
            "moment_shear_only_method": (
                "UNSUPPORTED"
                if any(
                    abs(v[1]) > 1e-7
                    for k in beams.values()
                    for m in k.values()
                    for v in m.values()
                )
                else "REVIEW"
            ),
        },
        "column_stack": columns,
        "joint_L1-B2": {
            "member_ends": ends,
            "J1": joint_geometry(sections["B2"], b1, sections[joint]["Y_rows"]),
            "J2": joint_geometry(sections["B2"], b2, b2["Y_rows"]),
        },
        "PAD-B2": {
            "corner_order": ["-X -Y", "-X +Y", "+X -Y", "+X +Y"],
            "contact": pads,
            "gravity_U0": gravity_pad(basis, rows["U0"]["F-B2"]),
        },
    }


def verify():
    ref, basis, actions, targets = map(read, (PARENT, BASIS, ACTIONS, TARGETS))
    if (
        digest(PARENT) != basis["parent_sha256"]
        or digest(BASIS) != actions["basis_sha256"]
        or digest(ACTIONS) != targets["actions_sha256"]
        or actions["analysis_id"] != basis["analysis_id"]
    ):
        raise ValueError("STALE reference inputs or analysis snapshot")
    calculated = derive(ref, basis, actions["rows"])
    compare(
        targets["expected"], calculated, basis["comparison"]["derived_in_stated_units"]
    )
    return targets


if __name__ == "__main__":
    verify()
    print("D03 synthetic targets reproduced. Building HOLD.")
