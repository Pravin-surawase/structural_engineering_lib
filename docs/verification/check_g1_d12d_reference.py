"""D12D reference. Independent of StructLib and its calculated design results.

Read D03 loads and frozen contact corners. Integrate exterior strips and
perimeter by Gauss quadrature and solve bar stress by polynomial moments.
"""

from __future__ import annotations

import argparse
import json
import math
import runpy
from hashlib import sha256
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
D03 = HERE / "g1-d03"
TARGET = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
XY = [(x, y) for y in (-190, 0, 190) for x in (-165, 0, 165) if (x, y) != (0, 0)]
SIGNS = list(product((-1, 1), repeat=2))


def read(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Changed D03 input")
    return json.loads(raw)


def bars(force, mx, my, ultimate):
    """Solve for strain/0.002 using analytic gross-section monomial integrals.

    x,y normalized to [-1,1]. The bar correction removes displaced concrete.
    No section library, Newton tangent or capacity envelope is used.
    """
    area = 450 * 500
    target = [
        force * 1000 / area,
        -3 * my * 1e6 / (225 * area),
        3 * mx * 1e6 / (250 * area),
    ]
    peak = 25 * 0.67 / 1.5
    linear, quad = (2 * peak, peak) if ultimate else (50, 0)
    a = b = c = 0.0
    for _ in range(80):
        rhs = [
            target[0] + quad * (a * a + (b * b + c * c) / 3),
            target[1] + 2 * quad * a * b,
            target[2] + 2 * quad * a * c,
        ]
        result = {}
        for i, (u, v) in enumerate(XY, 1):
            x, y = u / 225, v / 250
            z = a + b * x + c * y
            stress = 400 * z
            net = (stress - (linear - quad * z) * z) * 100 * math.pi / area
            result[f"C{i}"] = stress
            rhs[0] -= net
            rhs[1] -= 3 * x * net
            rhs[2] -= 3 * y * net
        next_plane = tuple(t / linear for t in rhs)
        if max(abs(t - w) for t, w in zip(next_plane, (a, b, c), strict=True)) < 1e-15:
            if not 0 < a - abs(b) - abs(c) <= a + abs(b) + abs(c) < 1:
                raise ValueError("Reference section outside first compression branch")
            return result
        a, b, c = next_plane
    raise ValueError("Reference bar equilibrium did not converge")


def gauss(lo, hi):
    for i in (-1, 1):
        yield (hi + lo) / 2 + i * (hi - lo) / math.sqrt(12), (hi - lo) / 2


def demands(reaction, corners, g):
    """Exterior tractions about z = -212 mm. Integrate on the four outer strips."""
    fx, fy, n, mx, my, _ = reaction
    a, b = 0.437, 0.462
    rectangles = [
        (-1.2, -a, -1.2, 1.2),
        (a, 1.2, -1.2, 1.2),
        (-a, a, -1.2, -b),
        (-a, a, b, 1.2),
    ]
    cut = [0.0] * 6
    for xl, xr, yl, yr in rectangles:
        for (x, wx), (y, wy) in product(gauss(xl, xr), gauss(yl, yr)):
            q = sum(
                p * (1 + i * x / 1.2) * (1 + j * y / 1.2) / 4
                for p, (i, j) in zip(corners, SIGNS, strict=True)
            )
            vx, vy, vz = fx / 5.76, fy / 5.76, q - 12.5 * g
            step = (
                vx,
                vy,
                vz,
                y * vz + 0.288 * vy,
                -x * vz - 0.288 * vx,
                x * vy - y * vx,
            )
            for i, f in enumerate(step):
                cut[i] += wx * wy * f
    # Recover the linear perimeter stresses using numerical section properties.
    edge = [(x, y, w) for x in (-a, a) for y, w in gauss(-b, b)]
    edge.extend((x, y, w) for y in (-b, b) for x, w in gauss(-a, a))
    direct = cut[2] / sum(424 * w for x, y, w in edge)
    sx, sy = [1 / (1 + 1.5 * math.sqrt(r)) for r in (a / b, b / a)]
    shear = [sx * cut[3], sy * cut[4]]
    ix = sum(y * y * w for x, y, w in edge) * 424
    iy = sum(x * x * w for x, y, w in edge) * 424
    extra = [j * b * shear[0] / ix - i * a * shear[1] / iy for i, j in SIGNS]
    return {
        "cut": cut,
        "direct_mpa": direct,
        "unbalanced_mpa": extra,
        "maximum_mpa": direct + max(extra),
        "shear_couple_knm": shear,
        "flexure_couple_knm": [cut[3] - shear[0], cut[4] - shear[1]],
        "top_shear_kpa": math.hypot(fx, fy) / 0.225,
        "base_shear_kpa": math.hypot(fx, fy) / 5.76,
    }


def expected():
    targets = read(D03 / "targets.json", TARGET)
    actions = read(D03 / "actions.json", targets["actions_sha256"])
    basis = read(D03 / "basis.json", actions["basis_sha256"])
    refs = {}
    for name, (g, _) in basis["loading"]["selectors"].items():
        r = actions["rows"][name]["F-B2"]
        contact = targets["expected"]["PAD-B2"]["contact"][name]
        data = demands(r, contact["corner_kPa"], g)
        data["bar_mpa"] = bars(*r[2:5], name.startswith("U"))
        if name.startswith("U"):
            n, mx, my = r[2:5]
            design = [
                bars(
                    n,
                    i * max(abs(mx), n * (6.4 + 500 / 30) / 1000),
                    j * max(abs(my), n * 0.0214),
                    True,
                )
                for i, j in SIGNS
            ]
            data["envelope_mpa"] = {
                k: max(v[k] for v in design) for k in data["bar_mpa"]
            }
            data["required_mm"] = max(data["envelope_mpa"].values()) * 20 / (4 * 2.8)
        refs[name] = data
    return refs


def require(test, where):
    if not test:
        raise ValueError("Connection comparison failed at " + where)


def compare(actual, ref, path, errors):
    if isinstance(ref, dict):
        for key, value in ref.items():
            compare(actual[key], value, path + "." + key, errors)
    elif isinstance(ref, (tuple, list)):
        for idx, (a, v) in enumerate(zip(actual, ref, strict=True)):
            compare(a, v, f"{path}[{idx}]", errors)
    elif isinstance(ref, str):
        require(actual == ref, path)
    else:
        require(
            type(actual) in (float, int)
            and abs(actual - ref) <= 1e-7 + abs(ref) * 1e-9,
            path,
        )
        errors.append(abs(actual - ref))


def verify(report, *, solvers=False):
    ref = expected()
    targets = read(D03 / "targets.json", TARGET)
    actions = read(D03 / "actions.json", targets["actions_sha256"])["rows"]
    if solvers:
        engine = runpy.run_path(str(HERE / "g1_d12d_solvers.py"))
    c = report["connection"]
    trace = report["trace"]
    require(
        c["detail_sha256"]
        == "8f15f2d104a9f491d3d124ef3579ced7dcebf0a89ebc4e83521e513b71d096a4"
        and c["detail"]["mesh_sha256"]
        == "682965f63954d376e88e655dc550c5b5f5b8d642f591c34c1d7ac4b384bc119b"
        and c["detail"]["trial_sha256"]
        == "82a5309147489ad00b283de7051950375ef0571dcc880307d95d20944fec1530"
        and c["mesh"]["column_revision"] == "C2"
        and c["status"] == "REVIEWED"
        and c["cage"] == "PASS"
        and c["demand_development"] == "PASS"
        and c["stability"] == "BRACED_SHORT_TRIAL"
        and not c["failed"],
        "binding",
    )
    require(
        c["connection_status"] == report["building"] == report["foundation"] == "HOLD"
        and trace["status"] == "TRACED"
        and report["missing_upper"]["status"] == "BLOCKED"
        and trace["panels"]["P2"]
        == trace["columns"]["C1"]["cage"]
        == trace["paths"]["J1-C1"]["straight"]
        == report["original_dowels"]["status"]
        == "FAIL"
        and trace["paths"]["J2-C2"]["changed_steel"],
        "previous controls",
    )
    require(
        set(c["cases"])
        == set(ref)
        == set(trace["cases"])
        == set(report["missing_lateral"]),
        "case inventory",
    )
    numbers = []
    layout = []
    solver_cut = []
    solver_steel = []
    compare(
        c["layout"],
        {
            "status": "PASS",
            "failed": [],
            "transfer_area_mm2": 800 * math.pi,
            "minimum_mm2": 1125,
            "diameter_mm": 20,
            "pad_end_z_mm": -370,
            "unspliced_to_z_mm": 2650,
            "lower_cover_mm": 130,
            "bar_centres_xy_mm": {f"C{i}": list(pt) for i, pt in enumerate(XY, 1)},
            "least_gap_mm": math.sqrt(25**2 + 62**2) - 8,
            "required_clear_mm": 25,
            "hoop_count": 26,
            "first_hoop_mm": 50,
            "last_hoop_mm": 2550,
            "hoop_pitch_mm": 100,
            "link_offsets_mm": [0, 12, 24],
            "lap": "NONE_IN_CHECKED_ZONE",
            "confinement": "HOLD",
            "full_compression_mm": 776.7857142857143,
            "full_tension_mm": 970.9821428571429,
            "full_stress_footing": "FAIL",
        },
        "geometry",
        layout,
    )
    compare(
        report["original_dowels"],
        {"maximum_embedment_mm": 440, "count": 8, "diameter_mm": 20},
        "D12",
        layout,
    )
    for name, goal in ref.items():
        row = c["cases"][name]
        r = actions[name]["F-B2"]
        link = trace["cases"][name]
        require(
            row["column_row_id"] == link["column_ends"]["C-B2-B0-L1"]["i"]
            and row["reaction_id"]
            == link["base_reaction_id"]
            == f"ELASTIC-G1-R1:F-B2:{name}:1",
            name,
        )
        compare(row["on_pad_at_face"], [-v for v in r], name + " face", numbers)
        compare(
            row["required_ground_resultant"],
            link["ground_resultant"],
            name + " base",
            numbers,
        )
        balance = row["balance"]
        require(
            balance["status"] == "BALANCED" and row["lateral"]["resistance"] == "HOLD",
            name,
        )
        compare(
            balance,
            dict(
                cut_depth_mm=212,
                closure_kn_knm=[0] * 6,
                **{
                    k: v
                    for k, v in goal.items()
                    if k not in ("bar_mpa", "envelope_mpa", "required_mm")
                },
            ),
            name,
            numbers,
        )
        compare(row["bar_mpa"], goal["bar_mpa"], name + " steel", numbers)
        ultimate = name.startswith("U")
        contact = targets["expected"]["PAD-B2"]["contact"][name]
        corners = contact["corner_kPa"]
        if ultimate:
            require(
                row["punching"]
                == row["development"]
                == row["column_strength"]
                == row["column_shear"]
                == "PASS",
                name + " ULS",
            )
            compare(
                row["compression"],
                {
                    "envelope_mpa": goal["envelope_mpa"],
                    "required_mm": goal["required_mm"],
                    "residual_kn_knm": [0] * 3,
                },
                name + " bound",
                numbers,
            )
        else:
            require(
                "punching" not in row and "development" not in row, name + " service"
            )
        missing = report["missing_lateral"][name]
        if r[0] or r[1]:
            require(
                missing == {"status": "HOLD", "reason": "NO_LATERAL_PATH"}
                and row["lateral"]["status"] == "HOLD"
                and balance["peak_corners"]
                == (["+X +Y"] if name.endswith("+") else ["-X -Y"]),
                name + " missing basis or sign",
            )
            # Recover the least-compressed corner from the four mid-face
            # bar stresses, independently of the returned concrete corners.
            bar = goal["bar_mpa"]
            z = (
                (bar["C4"] + bar["C5"]) / 2
                - 225 * abs(bar["C5"] - bar["C4"]) / 330
                - 250 * abs(bar["C7"] - bar["C2"]) / 380
            ) / 400
            minimum = 25 * 0.67 / 1.5 * (2 * z - z**2) if ultimate else 50 * z
            compare(
                row["lateral"],
                {
                    "base_ratio": goal["base_shear_kpa"] / min(corners),
                    "top_ratio": goal["top_shear_kpa"] / (1000 * minimum),
                },
                name + " traction",
                numbers,
            )
        else:
            require(missing["status"] == "BALANCED", name + " gravity")
        if solvers:
            g = {"U0": 1.5, "U+": 1.2, "U-": 1.2}.get(name, 1.0)
            compare(
                engine["support"](r, corners, g),
                goal["cut"],
                name + " solver",
                solver_cut,
            )
            compare(
                engine["section"](*r[2:5], ultimate),
                goal["bar_mpa"],
                name + " fibers",
                solver_steel,
            )
            if ultimate:
                n, mx, my = r[2:5]
                bound = [
                    engine["section"](
                        n,
                        i * max(abs(mx), n * (6.4 + 500 / 30) / 1000),
                        j * max(abs(my), n * 0.0214),
                        True,
                    )
                    for i, j in SIGNS
                ]
                compare(
                    {k: max(v[k] for v in bound) for k in goal["bar_mpa"]},
                    goal["envelope_mpa"],
                    name + " bounded fibers",
                    solver_steel,
                )

    def stats(values):
        return {"count": len(values), "maximum_absolute_error": max(values)}

    return {
        "connection": stats(numbers),
        "geometry": stats(layout),
        "independent_solver": (
            {"cut": stats(solver_cut), "steel": stats(solver_steel)}
            if solvers
            else None
        ),
        "scope": "Synthetic C2 extension, no approval of lateral resistance or full-stress development.",
        "tolerance": "1e-7 absolute + 1e-9 relative in the reported units",
        "building": "HOLD",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path, nargs="?")
    parser.add_argument("--solvers", action="store_true")
    args = parser.parse_args()
    result = (
        verify(json.loads(args.review.read_bytes()), solvers=args.solvers)
        if args.review
        else expected()
    )
    print(json.dumps(result, indent=2, allow_nan=False))
