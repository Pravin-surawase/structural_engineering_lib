"""D13C independent reference. No application or example imports.

Keep the original D13 end-j frame, D13B strip integration and D09 column
benchmarks. Solve the changed schedules from physical coordinates. Run
without arguments before the example, then pass the example JSON to verify.
"""

from __future__ import annotations

import json
from hashlib import sha256
from math import hypot, pi, sqrt
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
BEAM = runpy.run_path(str(HERE / "check_g1_d13b_reference.py"))
COL = runpy.run_path(str(HERE / "check_g1_d09_reference.py"))
SPANS = ("L1-X-2-AB", "L1-X-2-BC")


def beam(actions, service):
    station, p, v, w, t, my, m3 = actions
    # Order main bars across each layer, then pairs on opposite side faces.
    bars = BEAM["bars"]("B2") + [
        (0.5 - z / 550, y / 300, 16 * pi) for z in (175, 375) for y in (106, -106)
    ]
    if service:
        response = BEAM["service_response"](bars, p, -m3, my)
    else:
        primary = BEAM["strength"](bars, p, -m3, my)
        mt = abs(t) * 5 / 3
        moment = -m3 + (-mt if m3 > 0 else mt)
        extra = BEAM["strength"](bars, p, moment, my)
        ve = abs(v) + 1.6 * abs(t) / 0.3
        rate = (
            max(ve * 2, abs(t) * 1e6 / (204 * 450) + abs(v) * 1000 / 1125)
            + abs(w) * 1000 / 252
        )
        capacity = 0.87 * 415 * 50 * pi / 150
        response = {
            "actual": primary,
            "equivalent": extra,
            "opposite": None,
            "mt_knm": mt,
            "ve_kn": ve,
            "combined_stress_mpa": ve / 150 + abs(w) * 1000 / (550 * 252),
            "link_utilization": rate / capacity,
            "links": "PASS",
            "web": "PASS",
            "wall_trial": "PASS",
            "torsion_sides": "PASS" if t else "NOT_TRIGGERED",
            "combined_code": "HOLD",
        }
    # Transfer half the torque via each opposing wall pair.
    a, b = t * 500000 / 204, t * 500000 / 450
    response["flow_n_mm"] = {
        "left": (500 * v - a) / 450,
        "right": (500 * v + a) / 450,
        "top": (500 * w + b) / 204,
        "bottom": (500 * w - b) / 204,
    }
    return {"cut": actions, "response": response}


def column(cut, service):
    _, _, p, mx, my, t = cut
    centres = [
        (60, 60),
        (225, 60),
        (390, 60),
        (60, 250),
        (390, 250),
        (60, 440),
        (225, 440),
        (390, 440),
    ]
    bars = {f"C{i}": pt for i, pt in enumerate(centres, 1)}
    if service:
        r = COL["service"](
            {
                "geometry": {"shape": "rectangular", "b_mm": 450, "D_mm": 500},
                "moduli": {"ec_nmm2": 25000, "es_nmm2": 200000},
                "actions": {"p_kn": p, "mx_knm": mx, "my_knm": my},
                "bars": [
                    {
                        "bar_id": k,
                        "x_from_left_mm": x,
                        "y_from_top_mm": y,
                        "diameter_mm": 20,
                    }
                    for k, (x, y) in bars.items()
                ],
            }
        )
        value = r["max_concrete_compression_nmm2"]
    else:
        props = {
            "b_mm": 450,
            "D_mm": 500,
            "pu_kn": p,
            "longitudinal_bar_diameter_mm": 20,
            "fck_nmm2": 25,
            "fy_nmm2": 500,
        }
        a, b = (COL["axis_reference"](props, bars, k)["capacity_knm"] for k in "xy")
        value = max(
            abs(mx) / a + abs(my) / b,
            p * (6.4 + 500 / 30) / 1000 / a,
            p * 21.4 / 1000 / b,
        )
    return {
        "cut": cut,
        "concrete_mpa": value if service else None,
        "utilization": None if service else value,
        "torsion": "HOLD" if t else "ZERO",
    }


def frame(revision, data):
    rows = {}
    columns = {}
    supports = {}
    balance = {}
    for case, model in data["cases"].items():
        for m in SPANS:
            for label, v in model["beams"][m].items():
                rows[f"{case}/{m}/{label}"] = beam(v, case.startswith("S"))
        for m in ("C-B2-B0-L1", "C-B2-L1-RF"):
            for end, v in zip("ij", model["columns"][m], strict=True):
                columns[f"{case}/{m}/{end}"] = column(v, case.startswith("S"))
        supports[case] = model["supports"]["F-B2"]
        balance[case] = {f"L1-{a}2": [0] * 6 for a in "ABC"}
    return {
        "rows": rows,
        "columns": columns,
        "base": supports,
        "joint_residuals": balance,
        "foundation_route": (
            "F2_SYNTHETIC_ONLY" if revision == "R1" else "HOLD_BASE_TORSION"
        ),
    }


def slab(n, dia, edge):
    # Entire 5 m panel, actual count. Positive bending under the D13 Y strip.
    d = 130 - dia / 2
    a = n * pi * dia**2 / 4
    x = 8 * a / 5000 * (sqrt(1 + 10000 * d / (8 * a)) - 1)
    inertia = 5000 * x**3 / 3 + 8 * a * (d - x) ** 2
    moment = 5 * 16e6
    steel = 8 * moment * (d - x) / inertia
    xu = 0.87 * 500 * a / (9 * 5000)
    cap = 0.87 * 500 * a * (d - 0.42 * xu) / 5e6
    common = {
        "count": n,
        "area_mm2_m": a / 5,
        "capacity_knm_m": cap,
        "flexure": "PASS" if cap >= 24 else "FAIL",
        "elastic_steel_mpa": steel,
    }
    if steel > 400:
        return dict(**common, instant_mm=None, crack_mm=None, service="HOLD")
    ratio = 13.125 / 16
    ieff = inertia / (1.2 - ratio * (1 - x / d) * (1 - x / (3 * d)))
    downward = 5 * 40 * 4000**4 / (384 * 25000 * ieff)
    acr = hypot(edge, 150 - d) - dia / 2
    eps = moment * (150 - x) / (25000 * inertia)
    width = 3 * acr * eps / (1 + 2 * (acr - 20) / (150 - x))
    return dict(
        **common,
        instant_mm=downward,
        crack_mm=width,
        service="PASS" if downward <= 16 and width <= 0.3 else "FAIL",
    )


def _yt_interferes():
    from math import sqrt

    reach = 34 * sqrt(2) - 16
    at_y = 190 + 16 / sqrt(2) - reach / sqrt(2)
    return (
        0 < reach < 48
        and 0 < at_y < 250
        and any(abs(h + 24 - z) < 12 for h, z in ((64, 90), (430, 460)))
    )


def detail():
    # A2 and C2 use reflected centreline constructions. No arc in bond credit.
    length = 9734 + 268 * pi + 1400
    force = 435 * 64 * pi
    return {
        "straight_ld_mm": {
            "B1": 435 * 20 / 8.96,
            "B2": 435 * 16 / 8.96,
            "side": 435 * 8 / 8.96,
        },
        "ends": {
            key: {
                "tangent_mm": 92,
                "tail_mm": 700,
                "radius_mm": 268,
                "tip_x_mm": x,
                "top_tip_depth_mm": -918,
                "bottom_tip_depth_mm": 1468,
                "net_straight_mm": 782,
                "bend_value_mm": 128,
                "side_net_mm": 400,
                "bearing_mpa": force / (260 * 16),
                "bearing_limit_mpa": 37.5 * 56 / 88,
                "restraint_kn": sqrt(2) * 4 * force / 1000,
                "restraint_limit_kn": 500,
                "development": "PASS",
                "bearing": "PASS",
                "restraint": "PASS",
                "geometry": "PASS",
                "original_straight": "FAIL",
                "result": "PASS",
            }
            for key, x in (("A2", -135), ("C2", 10135))
        },
        "actual_bar_count": 12,
        "main_cut_mm": length,
        "side_cut_mm": 10370,
        "longitudinal_volume_mm3": pi * (8 * 64 * length + 4 * 16 * 10370),
        "side_area_mm2": 64 * pi,
        "required_side_mm2": 165,
        "max_side_gap_mm": 200,
        "closed_links": 62,
        "max_pitch_mm": 150,
        "pitch_limit_mm": 176.5,
        "minimum_joint_gap_mm": 16,
        "joint_x_area_mm2": 576 * pi,
        "through": "CLEAR",
        "link_detail": "PASS",
        "side_detail": "PASS",
        # SE9B. At x=±34 a 135° tangent crosses the Y bars on either hand.
        # The 16 mm radius plus the 48 mm tail reaches that offset.
        "column_ties": "FAIL" if _yt_interferes() else "HOLD",
        "joint_status": "HOLD",
    }


def clearance():
    # Independent stations and sampled arc witness. Sample points are used
    # only to check separation from the governing straight-leg clearance.
    from math import cos, sin

    hooks = [
        (92 + 268 * sin(i * pi / 4096), 50 - 268 * (1 - cos(i * pi / 4096)))
        for i in range(2049)
    ]
    levels = (
        [-1030 + 100 * i for i in range(11)]
        + [64, 140, 215, 300, 390, 430]
        + [525 + 100 * i for i in range(12)]
    )
    gap = min(abs(z - h) - 12 for z in (50, 90, 460, 500) for h in levels)
    if (
        min(
            hypot(x - 209, z - y) - 12
            for x, y in hooks
            for t in levels
            for z in (t + 24, 526 - t)
        )
        <= gap
    ):
        raise ValueError("A cross tie governs the bend")
    edge = {}
    for name, first, pitch, count in (("P1", 70, 150, 33), ("P3", 62.5, 125, 40)):
        bars = [first + i * pitch for i in range(count)]
        # Y main steel crosses the X link legs, runs past Y legs and columns.
        link = (
            min(
                abs(x - leg)
                for x in bars
                for leg in [115, 4885, *range(250, 4751, 150)]
            )
            - 10
        )
        column = min(abs(x - c) for x in bars for c in (0, 165, 4835, 5000)) - 15
        hoops = min(abs(125 - z) - 9 for z in levels)
        edge[name] = {
            "clear_mm": min(link, column, hoops, 6),
            "extension_mm": 500,
            "required_mm": 4350 / 8.96,
            "fit": "PASS",
        }
    return {"tie_gaps_mm": [gap] * 3, "edge": edge}


def expected():
    models = runpy.run_path(str(HERE / "check_g1_d13_reference.py"))["expected"]()[
        "models"
    ]
    panels = {"P1": slab(33, 10, 130), "P2": slab(25, 8, 100), "P3": slab(40, 10, 62.5)}
    alternatives = {}
    for p in panels:
        for j in ("J1", "J2"):
            for c in ("C1", "C2"):
                # Preserve the ten original rejections. Check both reopened trials against the returned tie.
                failed = [key for key in (p, j, c) if key in ("P2", "J1", "C1")]
                alternatives[f"{p}/{j}/{c}"] = {
                    "legacy_failures": failed,
                    "status": "FAIL" if failed or _yt_interferes() else "HOLD",
                    "eligible": False,
                    "revised_trial": not failed,
                }
    return {
        "frames": {k: frame(k, m) for k, m in models.items()},
        "detail": detail(),
        "geometry": clearance(),
        "panels": panels,
        "alternatives": alternatives,
        "controls": {
            "short_left": "FAIL",
            "short_right": "FAIL",
            "tight_turn": "FAIL",
            "unrestrained": "HOLD",
            "weak_restraint": "FAIL",
            "bar_clash": "FAIL",
            "tie_clash": "FAIL",
            "staggered_joint": "FAIL",
            "missing_side": "FAIL",
            "open_link": "FAIL",
            "wide_links": "FAIL",
            "misplaced_slab": "FAIL",
            "missing_upper": "HOLD",
            "wrong_revision": "HOLD",
        },
        "selected": None,
        "building_status": "HOLD",
    }


def verify(report):
    diffs = []

    def compare(a, b, k):
        if isinstance(b, dict):
            if not isinstance(a, dict) or a.keys() != b.keys():
                raise ValueError(f"Different keys at {k}")
            for name, v in b.items():
                compare(a[name], v, k + "/" + name)
        elif isinstance(b, list):
            if not isinstance(a, list) or len(a) != len(b):
                raise ValueError(k)
            for i, v in enumerate(b):
                compare(a[i], v, k + "/" + str(i))
        elif type(b) in (float, int):
            tol = (
                1e-10
                if k.endswith("strain")
                else 1e-8 if "/cut/" in k or "/base/" in k else 1e-6
            )
            if type(a) not in (int, float) or not abs(a - b) <= tol + 1e-9 * abs(b):
                raise ValueError((k, a, b))
            diffs.append(abs(a - b))
        elif type(a) is not type(b) or a != b:
            raise ValueError((k, a, b))

    targets = expected()
    compare(report["results"], targets, "D13C")
    for rev in ("R1", "R2"):
        evidence = report["evidence"][rev]
        raw = json.dumps(
            report["inputs"][rev], sort_keys=True, separators=(",", ":")
        ).encode()
        if (
            evidence["connection_sha256"] != sha256(raw).hexdigest()
            or evidence["basis"]["analysis_id"] != "ELASTIC-G1-" + rev
            or evidence["trace"] != "REVIEWED"
            or evidence["failed"] != ["column_ties"]
            or evidence["eligible"] is not False
            or evidence["member_status"] != "HOLD"
            or evidence["stack_trial"] != ("PASS" if rev == "R1" else "HOLD")
        ):
            raise ValueError(f"Invalid evidence for {rev}")
        paths = evidence["details"]["joint"]["paths"]
        points = sorted(
            (p["start_mm"][1], -p["start_mm"][2], p["diameter_mm"])
            for p in paths
            if p["axis"] == "X"
            and p["members"] == list(SPANS)
            and p["start_mm"][0] == -225
            and p["end_mm"] == [225, *p["start_mm"][1:]]
        )
        major = [(a, b, 16) for a in (-102, -34, 34, 102) for b in (50, 500)]
        side = [(a, b, 8) for a in (-106, 106) for b in (175, 375)]
        if points != sorted(major + side):
            raise ValueError("Physical through positions differ")
        if evidence["details"]["ties"]["gaps_mm"] != targets["geometry"]["tie_gaps_mm"]:
            raise ValueError("Changed fixture gaps")
    return {
        "numeric_comparisons": len(diffs),
        "max_absolute": max(diffs),
        "building_status": "HOLD",
    }


if __name__ == "__main__":
    result = (
        verify(json.loads(Path(sys.argv[1]).read_bytes()))
        if len(sys.argv) > 1
        else expected()
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
