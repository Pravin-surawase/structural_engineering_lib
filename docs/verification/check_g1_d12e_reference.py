"""Frozen D12E targets, independent of StructLib. Units kN, kN.m, mm, kPa, MPa."""

from __future__ import annotations

import json
import math
import runpy
import sys
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = runpy.run_path(str(HERE / "check_g1_d12d_reference.py"))
SIGNS = list(product((-1, 1), repeat=2))


def external_cut(force, corners, g):
    """Composite Simpson rule outside the revised core. Take moments about the cut."""
    fx, fy = force[:2]
    a, b = 0.760, 0.785
    cut = [0.0] * 6

    def points(low, high):
        return [
            (low, (high - low) / 6),
            ((low + high) / 2, 2 * (high - low) / 3),
            (high, (high - low) / 6),
        ]

    for xl, xr, yl, yr in [
        (-1.5, -a, -1.5, 1.5),
        (a, 1.5, -1.5, 1.5),
        (-a, a, -1.5, -b),
        (-a, a, b, 1.5),
    ]:
        for (x, wx), (y, wy) in product(points(xl, xr), points(yl, yr)):
            q = sum(
                p * (1.5 + i * x) * (1.5 + j * y) / 9
                for p, (i, j) in zip(corners, SIGNS, strict=True)
            )
            u, v, w = fx / 9, fy / 9, q - g * 28.75
            for k, z in enumerate(
                (u, v, w, y * w + 0.615 * v, -x * w - 0.615 * u, x * v - y * u)
            ):
                cut[k] += z * wx * wy
    edge = [(x, y, w) for x in (-a, a) for y, w in points(-b, b)]
    edge.extend((x, y, w) for y in (-b, b) for x, w in points(-a, a))
    sx = cut[3] / (1 + 1.5 * math.sqrt(a / b))
    sy = cut[4] / (1 + 1.5 * math.sqrt(b / a))
    direct = cut[2] / (1070 * sum(w for _, _, w in edge))
    peak = (
        direct
        + (
            abs(sx) * b / sum(y * y * w for _, y, w in edge)
            + abs(sy) * a / sum(x * x * w for x, _, w in edge)
        )
        / 1070
    )
    return {
        "cut": cut,
        "direct_mpa": direct,
        "maximum_mpa": peak,
        "shear_couple_knm": [sx, sy],
        "flexure_couple_knm": [cut[3] - sx, cut[4] - sy],
    }


def targets():
    raw = D["read"](D["D03"] / "targets.json", D["TARGET"])
    src = D["read"](D["D03"] / "actions.json", raw["actions_sha256"])
    selectors = D["read"](D["D03"] / "basis.json", src["basis_sha256"])["loading"][
        "selectors"
    ]
    rows = {}
    slides = {}
    for name, (g, h) in selectors.items():
        vector = src["rows"][name]["F-B2"]
        x, y, n, mx, my, _ = vector
        H = math.sqrt(x * x + y * y)
        bx, by = mx - 1.15 * y, my + 1.15 * x
        q = [(n + 258.75 * g + 2 * (j * bx - i * by)) / 9 for i, j in SIGNS]
        # Recover concrete extreme stresses from the independent polynomial
        # section's corner bars by affine extension to the concrete edges.
        bars = D["bars"](n, mx, my, name.startswith("U"))
        centre = sum(bars.values()) / 8
        radius = (
            abs(bars["C5"] - bars["C4"]) * 225 / 330
            + abs(bars["C7"] - bars["C2"]) * 250 / 380
        )

        def concrete(stress):
            ratio = stress / 400
            return (
                (2 - ratio) * ratio * 25 * 0.67 / 1.5
                if name.startswith("U")
                else stress / 8
            )

        lo, hi = concrete(centre - radius), concrete(centre + radius)
        rows[name] = {
            "balance": external_cut(vector, q, g),
            "required_ground_resultant": [x, y, n + 258.75 * g, bx, by, 0],
            "resistance": {
                "joint_min_mpa": lo,
                "joint_max_mpa": hi,
                "ground_min_kpa": min(q),
                "joint_demand_kpa": H / 0.225,
                "joint_capacity_kpa": min(150, 200 * lo),
                "ground_demand_kpa": H / 9,
                "ground_capacity_kpa": min(q) * 0.35,
            },
        }
        if name in ("S+", "S-"):
            normal = 0.9 * (278.862592032 + 258.75)
            qmin = (normal - 2 * (abs(bx) + abs(by))) / 9
            slides[name] = {
                "normal_kn": normal,
                "horizontal_kn": H,
                "minimum_kpa": qmin,
                "resistance_kn": 0.35 * normal,
                "factor": 0.35 * normal / H,
                "required_mu": 1.4 * H / normal,
            }
    factor = slides["S+"]["factor"]
    return {
        "cases": rows,
        "checks": {
            "sliding": {"cases": slides},
            "restraint": {
                "index_xy": [
                    2652 * 0.220811699 / (36 * 3200),
                    2652 * 0.134007243 / (27 * 3200),
                ],
                "slenderness_xy": [6.4, 3200 / 450],
            },
            "confinement": {
                "first_mm": -350,
                "last_mm": 2550,
                "count": 30,
                "maximum_gap_mm": 100,
            },
            "anchorage": {
                "compression_mm": 435 * 20 / (4 * 2.8),
                "tension_mm": 435 * 20 / (4 * 2.24),
                "embedded_mm": 1000,
                "column_mm": 2650,
            },
        },
        "outcomes": {
            "F2": "PASS",
            "F1": "FAIL",
            "short": "FAIL",
            "joint": "FAIL",
            "base": "FAIL",
            "ties": "FAIL",
            "missing": "HOLD",
            "sway": "HOLD",
            "special": "HOLD",
            "mixed": "FAIL",
        },
        "controls": {
            "weak_factor": factor * 0.016 / 0.35,
            "weak_joint_kpa": 28,
            "short_mm": 900,
            "ties_last_depth_mm": 250,
            "original_mm": 370,
            "sway_index": 2652 * 2 / (36 * 3200),
        },
    }


def face_targets():
    # Nominal sheet scheduled from -1430 to +1430, all lengths in mm.
    lines = [-1430 + 220 * i for i in range(14)]
    area = 36 * math.pi
    r = {
        "matches": {
            "bottom_mm2_m": 2000 * math.pi / 3,
            "upper_mm2_m": 14 * area / 3,
            "side_horizontal_mm2_m": 5 * area / 1.15,
            "side_vertical_mm2_m": 14 * area / 3,
            "upper_bar_gap_mm": min(
                abs(p - q) for p in lines for q in [-190, -165, 0, 165, 190]
            )
            - 16,
            "upper_link_gap_mm": min(82 - 50, 126 - 94) - 10,
            "required_each_mm2_m": 360,
        },
        "missing_face": "HOLD",
        "thin_face": "FAIL",
        "clash": "FAIL",
        "thin_mm2_m": 3 * area / 1.15,
        "clash_gap_mm": -10,
    }
    return r


def verify(report):
    ref = targets()
    face = face_targets()
    ref["outcomes"].update({k: face[k] for k in ("missing_face", "thin_face", "clash")})
    compare, require = D["compare"], D["require"]
    main = report["connection"]
    controls = report["controls"]
    all_cases = {"F2": main, **controls}
    require(report["building"] == report["foundation"] == "HOLD", "scope")
    require(
        set(all_cases) == set(ref["outcomes"]) and "F2" not in controls, "inventory"
    )
    for name, status in ref["outcomes"].items():
        row = all_cases[name]
        require(
            row["status"] == "REVIEWED" and row["connection_status"] == status, name
        )
        require(row["building"] == row["foundation_status"] == "HOLD", name + ".scope")
        require(
            row["scope"] == "SYNTHETIC_ORDINARY_FIXED_BASE_FULL_COMPRESSION",
            name + ".method",
        )
        require(set(row["cases"]) == set(ref["cases"]), name + ".cases")
    errors = []
    checks = []
    failed = []
    compare(main["cases"], ref["cases"], "cases", errors)
    compare(main["checks"], ref["checks"], "checks", checks)
    require(
        not main["failed"] and not main["holds"] and not main["missing_inputs"],
        "F2 closure",
    )
    require(all(c["status"] == "PASS" for c in main["checks"].values()), "F2 checks")
    for k, v in main["cases"].items():
        require(
            v["resistance"]["joint"]
            == v["resistance"]["ground"]
            == v["lateral"]["resistance"]
            == v["lateral"]["status"]
            == "PASS",
            k,
        )
        require(v["balance"]["status"] == "BALANCED" and v["status"] == "CHECKED", k)
        if k.startswith("U"):
            require(
                v["punching"]
                == v["column_strength"]
                == v["column_shear"]
                == v["resistance"]["bearing"]
                == "PASS",
                k,
            )
    require(
        main["layout"]["full_stress_footing"]
        == main["layout"]["confinement"]
        == "PASS",
        "full development and ordinary ties",
    )
    require(main["layout"]["least_gap_mm"] >= 25, "mesh interference")
    for k, causes in {
        "F1": ["anchorage"],
        "short": ["anchorage"],
        "joint": ["U+.joint", "U-.joint"],
        "base": ["sliding"],
        "ties": ["confinement"],
        "mixed": ["U+.joint", "U-.joint"],
    }.items():
        require(sorted(controls[k]["failed"]) == sorted(causes), k + ".cause")
    for k in ("missing", "mixed"):
        require(
            controls[k]["missing_inputs"] == ["ground"]
            and "sliding" in controls[k]["holds"],
            k + ".missing",
        )
    require(
        controls["special"]["checks"]["confinement"]["reason"]
        == "UNSUPPORTED_SPECIAL_CONFINEMENT",
        "special",
    )
    require(controls["sway"]["checks"]["restraint"]["status"] == "HOLD", "sway")
    for k in ("S+", "S-"):
        compare(
            controls["base"]["checks"]["sliding"]["cases"][k]["factor"],
            ref["controls"]["weak_factor"],
            k,
            failed,
        )
    for k in ("U+", "U-"):
        for case in ("joint", "mixed"):
            compare(
                controls[case]["cases"][k]["resistance"]["joint_capacity_kpa"],
                ref["controls"]["weak_joint_kpa"],
                case + k,
                failed,
            )
    compare(
        controls["F1"]["layout"]["pad_end_z_mm"],
        -ref["controls"]["original_mm"],
        "F1",
        failed,
    )
    compare(
        controls["short"]["layout"]["pad_end_z_mm"],
        -ref["controls"]["short_mm"],
        "short",
        failed,
    )
    compare(
        controls["ties"]["checks"]["confinement"]["first_mm"],
        -ref["controls"]["ties_last_depth_mm"],
        "links",
        failed,
    )
    compare(
        controls["sway"]["checks"]["restraint"]["index_xy"][0],
        ref["controls"]["sway_index"],
        "sway",
        failed,
    )
    for key in ("F1", "short"):
        require(
            controls[key]["demand_development"] == "PASS"
            and controls[key]["layout"]["full_stress_footing"] == "FAIL",
            key,
        )
    compare(main["checks"]["nominal_faces"], face["matches"], "faces", checks)
    compare(
        controls["thin_face"]["checks"]["nominal_faces"]["side_horizontal_mm2_m"],
        face["thin_mm2_m"],
        "thin",
        failed,
    )
    compare(
        controls["clash"]["checks"]["nominal_faces"]["upper_link_gap_mm"],
        face["clash_gap_mm"],
        "clash",
        failed,
    )
    require(controls["missing_face"]["missing_inputs"] == ["faces"], "face schedule")
    require(
        all(controls[k]["failed"] == ["nominal_faces"] for k in ("thin_face", "clash")),
        "face failures",
    )

    def summary(values):
        return {"count": len(values), "maximum_absolute_error": max(values)}

    return {
        "signed_cases": summary(errors),
        "resistance_and_detail": summary(checks),
        "controls": summary(failed),
        "outcomes": ref["outcomes"],
        "building": "HOLD",
        "tolerance": "1e-7 absolute + 1e-9 relative in reported units",
    }


if __name__ == "__main__":
    if len(sys.argv) > 2:
        raise SystemExit("Supply a single review JSON or no path for frozen targets.")
    if len(sys.argv) == 1:
        result = targets()
    elif sys.argv[1] == "--faces":
        result = face_targets()
    else:
        result = verify(json.loads(Path(sys.argv[1]).read_bytes()))
    print(json.dumps(result, indent=2, allow_nan=False))
