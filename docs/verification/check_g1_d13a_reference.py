"""Independent R1 F2 search targets. Run alone or pass the example output.

No StructLib imports or search results enter the targets. Count from both
ends, sum individual bar volumes and integrate D03 reactions by quadrature.
D12E's separate polynomial section and external control volume apply because
the five feasible meshes have the same diameter, depth and geometry.
"""

from __future__ import annotations

import json
import math
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
E = runpy.run_path(str(HERE / "check_g1_d12e_reference.py"))
D = E["D"]
DIAMETERS = (12, 16, 20, 25)
PITCHES = range(100, 226, 5)
RHO = 7850


def layout(d, p):
    # Move a trial pair outwards until a bar would violate 60 mm cover.
    n = 1
    while 1500 - n * p / 2 - d / 2 >= 60:
        n += 1
    lines = [(2 * i + 1 - n) * p / 2 for i in range(n)]
    area = math.pi * (d / 2) ** 2
    ends = (-1440, 1440)
    bars = [(ends[1] - ends[0]) * area for _ in lines for _ in ("X", "Y")]
    volume = math.fsum(bars)
    length = len(bars) * (ends[1] - ends[0])
    actual = math.fsum(area for _ in lines)
    nominal = 3000 * area / p
    ld = d * 435 / (4 * 2.24)
    failures = []
    if actual < 4140:
        failures.append("MINIMUM_STEEL")
    # End tributary width may not exceed an interior pitch.
    if 1500 - lines[-1] > p / 2:
        failures.append("NOMINAL_STRIP_AREA_NOT_DELIVERED")
    for name, face in (("X", 225), ("Y", 250)):
        if 1440 - face < ld:
            failures.append(name + "_ANCHORAGE")
    return {
        "diameter_mm": d,
        "pitch_mm": p,
        "bars_per_axis": n,
        "bar_length_mm": 2880,
        "side_clear_mm": 1500 - lines[-1] - d / 2,
        "edge_centre_mm": 1500 - lines[-1],
        "clear_spacing_mm": p - d,
        "required_spacing_mm": max(d, 25),
        "provided_mm2": actual,
        "nominal_mm2": nominal,
        "minimum_mm2": 4140,
        "credited_mm2_m": min(nominal, actual) / 3,
        "required_tension_mm": ld,
        "available_each_end_mm": {"X": 1215, "Y": 1190},
        "bottom_length_m": length / 1000,
        "bottom_volume_mm3": volume,
        "bottom_mass_kg": volume * RHO / 1e9,
        "failed": failures,
        "holds": [],
        "status": "REJECTED" if failures else "ELIGIBLE",
    }


def directions(reaction, steel):
    # Independent 2x2 Gauss integration of the net pressure over each face.
    # Origin at the centre of the 3 m pad. Uniform body load cancels.
    fx, fy, n, mx, my, _ = reaction
    ax = mx - fy * 1.15
    ay = my + fx * 1.15

    def integrate(axis, sign, face, lo, order):
        total = 0
        for a, w in D["gauss"](lo, 1.5):
            for b, v in D["gauss"](-1.5, 1.5):
                x, y = (a * sign, b) if axis == "X" else (b, a * sign)
                q = n / 9 + (ax * y - ay * x) / 6.75
                total += q * w * v * (a - face) ** order
        return total / 3

    axes = {}
    for axis, depth, face in (("X", 1080, 0.225), ("Y", 1060, 0.25)):
        pt = steel / (10 * depth)
        # The 3 m pad has covered ends at ±1440 mm. The X and Y cuts
        # leave 135 and 130 mm respectively, both far below another d.
        remaining = 1440 - (1000 * face + depth)
        if not 0 < remaining < depth:
            raise ValueError("Outside the short-continuation reference")
        tc = 0.29
        tension = steel * 435
        xu = tension / 9000
        resistance = tension * (depth - 0.42 * xu) / 1e6
        sides = {}
        for label, sign in (("-", -1), ("+", 1)):
            moment = integrate(axis, sign, face, face, 1)
            shear = integrate(axis, sign, face, face + depth / 1000, 0)
            sides[label] = {
                "moment_knm_m": moment,
                "shear_kn_m": shear,
                "shear_mpa": shear / depth,
                "shear_ratio": shear / (depth * tc),
                "flexure": "PASS" if moment < resistance else "FAIL",
                "shear": "PASS" if shear / depth < 0.29 else "FAIL",
            }
        axes[axis] = {
            "depth_mm": depth,
            "steel_mm2_m": steel,
            "xu_mm": xu,
            "xu_limit_mm": 0.46 * depth,
            "pt_percent": pt,
            "continuation_beyond_cut_mm": remaining,
            "credited_pt_percent": 0.0,
            "tau_c_mpa": tc,
            "sides": sides,
            "resistance_knm_m": resistance,
        }
    return axes


def finalist(row, forces, basis):
    steel = row["credited_mm2_m"]
    n, p = row["bars_per_axis"], row["pitch_mm"]
    lines = [(i - (n - 1) / 2) * p for i in range(n)]
    # Closest point of either mesh cylinder to each flat vertical bar end.
    gap = min(
        math.dist((max(0, abs(x - y) - 10), z), (0, 1000)) - 10
        for x in lines
        for z, offset in ((1080, 190), (1060, 165))
        for y in (-offset, 0, offset)
    )
    face = {**E["face_targets"]()["matches"], "bottom_mm2_m": steel}
    cases = {}
    service = {}
    ratios = {"flexure": [], "one_way": [], "punching": [], "service": []}
    for key, values in basis["cases"].items():
        if key.startswith("S"):
            _, _, fz, mx, my, _ = values["required_ground_resultant"]
            peak = (fz + 2 * (abs(mx) + abs(my))) / 9
            service[key] = {
                "service_screen": {
                    "maximum_kpa": peak,
                    "limit_kpa": 150,
                    "status": "PASS" if peak < 150 else "FAIL",
                }
            }
            ratios["service"].append((peak / 150, key))
            continue
        axes = directions(forces[key]["F-B2"], steel)
        for axis, a in axes.items():
            for sign, v in a["sides"].items():
                station = key + "." + axis + sign
                ratios["flexure"].append(
                    (v["moment_knm_m"] / a["resistance_knm_m"], station)
                )
                ratios["one_way"].append((v["shear_mpa"] / 0.29, station))
        ratios["punching"].append((values["balance"]["maximum_mpa"] / 1.25, key))
        cases[key] = {
            "strength": {"axes": axes, "status": "PASS" if key == "U0" else "HOLD"}
        }
    governing = {}
    for name, values in ratios.items():
        peak = max(v for v, _ in values)
        if peak > 1:
            raise ValueError(f"Failure at {name}")
        governing[name] = {
            "ratio": peak,
            "locations": sorted(k for v, k in values if abs(v - peak) < 1e-10),
        }
    return {
        "centres_mm": lines,
        "governing": governing,
        "shear_lower_bound_mpa": 0.29,
        "pad": {
            "cases": cases,
            "transfer": {"cases": service},
            "foundation_status": "HOLD",
        },
        "connection": {
            "cases": basis["cases"],
            "checks": {**basis["checks"], "nominal_faces": face},
            "layout": {"least_gap_mm": gap, "required_clear_mm": 25},
            "connection_status": "PASS",
            "building": "HOLD",
            "foundation_status": "HOLD",
            "holds": [],
            "failed": [],
            "missing_inputs": [],
        },
    }


def expected():
    raw = D["read"](D["D03"] / "targets.json", D["TARGET"])
    forces = D["read"](D["D03"] / "actions.json", raw["actions_sha256"])["rows"]
    basis = E["targets"]()
    rows = {f"{d}@{p}": layout(d, p) for d in DIAMETERS for p in PITCHES}
    winners = {
        k: finalist(row, forces, basis)
        for k, row in rows.items()
        if row["status"] == "ELIGIBLE"
    }

    def ranking(step):
        options = [k for k in winners if rows[k]["pitch_mm"] % step == 0]

        def order(k):
            r = rows[k]
            return (
                r["bars_per_axis"] * r["diameter_mm"] ** 2,
                r["diameter_mm"],
                r["pitch_mm"],
            )

        best = min(options, key=order)
        minimum = order(best)[0]
        return {
            "ranked": sorted(options, key=order),
            "selected": best,
            "minimum_ties": sorted(k for k in options if order(k)[0] == minimum),
            "bottom_saving_percent": 100 * (1 - minimum / order("20@150")[0]),
        }

    return {
        "fine": {"candidates": rows, "reviews": winners, **ranking(5)},
        "coarse": ranking(25),
        "controls": {
            "short": "NO_FEASIBLE",
            "clash": "NO_FEASIBLE",
            "missing": "HOLD",
            "mixed": "NO_FEASIBLE",
            "stale_mesh": "BLOCKED",
            "stale_model": "BLOCKED",
            "all_rejected": "NO_FEASIBLE",
            "missing_resistance": "HOLD",
        },
    }


def verify(report):
    target = expected()
    require, compare = D["require"], D["compare"]
    errors = []
    fine = report["fine"]
    require(
        fine["candidates"].keys() == target["fine"]["candidates"].keys(), "104 layouts"
    )
    require(
        fine["reviews"].keys() == target["fine"]["reviews"].keys(), "five full checks"
    )
    for name in ("fine", "coarse"):
        require(
            report[name]["status"] == "SELECTED"
            and report[name]["building"] == "HOLD"
            and report[name]["foundation_status"] == "HOLD",
            name,
        )
    compare(report, target, "D13A", errors)
    require(
        report["coarse"]["candidates"]
        == {k: v for k, v in fine["candidates"].items() if v["pitch_mm"] % 25 == 0},
        "shared 24",
    )
    require(
        report["coarse"]["reviews"]
        == {k: fine["reviews"][k] for k in report["coarse"]["ranked"]},
        "shared checks",
    )
    for k, r in fine["reviews"].items():
        c = r["connection"]
        require(
            len(c["cases"]) == 6
            and all(t["status"] == "PASS" for t in c["checks"].values()),
            k,
        )
        require(
            all(
                x["balance"]["status"] == "BALANCED"
                and (not n.startswith("U") or x["punching"] == "PASS")
                for n, x in c["cases"].items()
            ),
            k,
        )
    return {
        "numeric_comparisons": len(errors),
        "max_absolute": max(errors),
        "catalogue": len(fine["candidates"]),
        "full_checks": len(fine["reviews"]),
        "selected": fine["selected"],
        "ties": fine["minimum_ties"],
        "scope": "R1 F2 bottom mesh only",
        "foundation_status": "HOLD",
    }


if __name__ == "__main__":
    print(
        json.dumps(
            (
                expected()
                if len(sys.argv) == 1
                else verify(json.loads(Path(sys.argv[1]).read_bytes()))
            ),
            sort_keys=True,
            allow_nan=False,
        )
    )
