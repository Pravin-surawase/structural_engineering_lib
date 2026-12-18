"""Independent PAD-B2 checks from D03. No library imports or design-output inputs to expected()."""

from __future__ import annotations

import argparse
import json
import math
import runpy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGETS = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
SIGNS = ((-1, -1), (-1, 1), (1, -1), (1, 1))


def frozen():
    raw = (HERE / "g1-d03/targets.json").read_bytes()
    if sha256(raw).hexdigest() != TARGETS:
        raise ValueError("Changed D03 targets")
    return json.loads(raw)["expected"]["PAD-B2"]


def gauss(a, b):
    mid, half = (a + b) / 2, (b - a) / 2
    for sign in (-1, 1):
        yield mid + sign * half / math.sqrt(3), half


def expected():
    """2x2 Gauss on the D03 corner interpolant, independently of the closed-form cuts.

    Lengths in m, forces in kN. The perimeter stress is a sensitivity to
    normal reactions only. Horizontal force transfer remains unqualified.
    """
    pad = frozen()
    ref = {}
    for name, g in (("U0", 1.5), ("U+", 1.2), ("U-", 1.2)):
        corners = pad["contact"][name]["corner_kPa"]

        def pressure(x, y, corners=corners, g=g):
            return (
                sum(
                    q * (1 + i * x / 1.2) * (1 + j * y / 1.2) / 4
                    for q, (i, j) in zip(corners, SIGNS, strict=True)
                )
                - 12.5 * g
            )

        def area(x0, x1, y0, y1, pressure=pressure):
            for x, wx in gauss(x0, x1):
                for y, wy in gauss(y0, y1):
                    yield x, y, pressure(x, y) * wx * wy

        axes = {}
        for axis, face, depth in (("X", 0.225, 0.432), ("Y", 0.250, 0.416)):
            sides = {}
            for key, sign in (("-", -1), ("+", 1)):

                def integrate(cut, power, face=face, axis=axis, sign=sign, area=area):
                    lo, hi = sorted((sign * cut, sign * 1.2))
                    bounds = (lo, hi, -1.2, 1.2) if axis == "X" else (-1.2, 1.2, lo, hi)
                    return (
                        sum(
                            f * (abs(x if axis == "X" else y) - face) ** power
                            for x, y, f in area(*bounds)
                        )
                        / 2.4
                    )

                m = integrate(face, 1)
                v = integrate(face + depth, 0)
                sides[key] = {
                    "moment_knm_m": m,
                    "shear_kn_m": v,
                    "shear_mpa": v / (depth * 1000),
                }
            gravity = pad["gravity_U0"][axis]
            pt = gravity["As_mm2_m"] / (depth * 1000 * 1000) * 100
            axes[axis] = {
                "sides": sides,
                "depth_mm": gravity["d_mm"],
                "steel_mm2_m": gravity["As_mm2_m"],
                "xu_mm": gravity["xu_mm"],
                "resistance_knm_m": gravity["resistance_kNm_m"],
                "tau_c_mpa": 0.36 + (pt - 0.25) * (0.49 - 0.36) / 0.25,
            }
        # Integrate the four outside strips, including the corners exactly once.
        a, b = 0.437, 0.462
        exterior = [
            (-1.2, -a, -1.2, 1.2),
            (a, 1.2, -1.2, 1.2),
            (-a, a, -1.2, -b),
            (-a, a, b, 1.2),
        ]
        points = [p for rect in exterior for p in area(*rect)]
        # Recover the linear stress coefficients by numerical perimeter
        # integration of the constant, x^2 and y^2 basis functions.
        edge = [(x, y, ds) for x in (-a, a) for y, ds in gauss(-b, b)]
        edge.extend((x, y, ds) for y in (-b, b) for x, ds in gauss(-a, a))
        coefficients = []
        for index, ratio in enumerate((0, a / b, b / a)):
            beta = 1 - 1 / (1 + 2 / 3 * math.sqrt(ratio)) if index else 1

            def basis(x, y, index=index):
                return (1, x, y)[index]

            force = sum(basis(x, y) * w for x, y, w in points)
            inertia = sum(basis(x, y) ** 2 * ds for x, y, ds in edge)
            coefficients.append(beta * force / inertia / 424)
        direct, x_grad, y_grad = coefficients
        stresses = [direct + i * a * x_grad + j * b * y_grad for i, j in SIGNS]
        ref[name] = {
            "axes": axes,
            "punching": {
                "shear_kn": sum(w for _, _, w in points),
                "direct_mpa": direct,
                "corners_mpa": stresses,
                "maximum_mpa": max(map(abs, stresses)),
                "limit_mpa": 1.25,
                "depth_mm": 424,
                "perimeter_mm": 3596,
            },
        }
    return ref


def require(condition, label):
    if not condition:
        raise ValueError("D12 comparison mismatch at " + label)


def compare(actual, ref, label, errors):
    if isinstance(ref, dict):
        for k, v in ref.items():
            compare(actual[k], v, label + "." + k, errors)
    elif isinstance(ref, list):
        for i, (a, b) in enumerate(zip(actual, ref, strict=True)):
            compare(a, b, f"{label}[{i}]", errors)
    elif isinstance(ref, str):
        require(actual == ref, label)
    else:
        delta = abs(actual - ref)
        require(type(actual) in (float, int) and delta <= 1e-7 + 1e-9 * abs(ref), label)
        errors.append(delta)


def verify(report):
    pad = report["pad"]
    joint = report["complete"]
    missing = report["missing_upper_column"]
    require(
        pad["mesh_sha256"]
        == "d3a7b542d8a763a8f8fb4599d74ae52baf54ad51e86320c9bd690b7cd246d0a0"
        and pad["status"] == "REVIEWED"
        and not pad["failed"],
        "mesh",
    )
    d11 = runpy.run_path(str(HERE / "check_g1_d11_reference.py"))["verify"](
        pad["transfer"]
    )
    probes = pad["transfer"]["cases"]
    oracle = expected()
    require(
        set(pad["cases"]) == set(oracle) and set(joint["cases"]) == set(probes),
        "case coverage",
    )
    errors = []
    detail_errors = []
    gravity = frozen()["gravity_U0"]
    for case, ref in oracle.items():
        row = pad["cases"][case]
        strength = row["strength"]
        base = probes[case]
        require(
            row["method"] == base["method"]
            and row["reaction_id"] == base["reaction"]["row_id"]
            and row["column_row_id"] == base["column_row_id"],
            case,
        )
        compare(strength, ref, case, errors)
        sides = {"U0": ["-", "+"], "U+": ["+"], "U-": ["-"]}[case]
        for k, axis in strength["axes"].items():
            require(
                axis["governing_flexure"] == axis["governing_shear"] == sides
                and all(
                    s["flexure"] == s["shear"] == "PASS" for s in axis["sides"].values()
                ),
                case + k,
            )
            if case == "U0":
                compare(
                    axis["sides"]["+"],
                    {
                        "moment_knm_m": gravity[k]["demand_kNm_m"],
                        "shear_kn_m": gravity[k]["one_way_shear_kN_m"],
                    },
                    k + " frozen",
                    detail_errors,
                )
        status = "PASS" if case == "U0" else "HOLD"
        punch = strength["punching"]
        require(
            strength["status"] == punch["status"] == status
            and strength["governing_shear"] == (["Y"] if case == "U0" else ["X"]),
            case + " governing",
        )
        require(
            punch["critical_corners"]
            == {
                "U0": ["-X -Y", "-X +Y", "+X -Y", "+X +Y"],
                "U+": ["+X +Y"],
                "U-": ["-X -Y"],
            }[case],
            case + " punch",
        )
        # Independent section moduli at the top of the pad, before translation.
        r = base["reaction"]
        sigma = r["f3_kn"] / (0.45 * 0.50)
        sx = -r["m2_knm"] / (0.50 * 0.45**2 / 6)
        sy = r["m1_knm"] / (0.45 * 0.50**2 / 6)
        compare(
            row["interface"],
            {
                "corners_mpa": [(sigma + i * sx + j * sy) / 1000 for i, j in SIGNS],
                "unenhanced_limit_mpa": 11.25,
                "axial_screen": status,
                "transfer": "HOLD",
            },
            case + " bearing",
            detail_errors,
        )
    compare(
        pad["cases"]["U0"]["strength"]["punching"]["direct_mpa"],
        gravity["punching_MPa"],
        "D03 punching",
        detail_errors,
    )
    compare(
        pad["detailing"],
        {
            "bars_per_axis": 16,
            "edge_centre_mm": 75,
            "side_clear_mm": 67,
            "lower": "X",
            "bar_length_mm": 2280,
            "provided_mm2": 1024 * math.pi,
            "minimum_mm2": 1440,
            "required_tension_mm": 776.7857142857143,
            "available_each_end_mm": {"X": 915, "Y": 890},
            "geometric_screen": "PASS",
            "detailing": "HOLD",
        },
        "mesh",
        detail_errors,
    )
    compare(
        pad["straight_dowel_trial"],
        {
            "count": 8,
            "diameter_mm": 20,
            "area_mm2": 800 * math.pi,
            "minimum_mm2": 1125,
            "maximum_embedment_mm": 440,
            "compression_mm": 776.7857142857143,
            "tension_mm": 970.9821428571429,
            "status": "FAIL",
            "column_side_lap": "HOLD",
        },
        "trial",
        detail_errors,
    )
    require(
        joint["status"] == "TRACED"
        and joint["building"]
        == joint["foundation"]
        == joint["joint_status"]
        == joint["beam_status"]
        == joint["panel_status"]
        == pad["foundation_status"]
        == "HOLD"
        and joint["paths"]["J1-C1"]["straight"]
        == joint["columns"]["C1"]["cage"]
        == joint["panels"]["P2"]
        == joint["dowel_trial"]
        == "FAIL"
        and joint["paths"]["J2-C1"]["changed_steel"]
        and all(v["members"] == "HOLD" for v in joint["columns"].values()),
        "retained findings",
    )
    require(
        missing["status"] == "BLOCKED"
        and missing["building"] == "HOLD"
        and not missing["cases"]
        and "C-B2-L1-RF" in str(missing["issues"]),
        "incomplete trace",
    )
    trace = []
    for name, row in joint["cases"].items():
        g = probes[name]["gravity_factor"]
        require(
            len(row["joint_ends"]) == 6
            and row["base_reaction_id"] == probes[name]["reaction"]["row_id"]
            and row["column_ends"]["C-B2-B0-L1"]["i"] == probes[name]["column_row_id"],
            name + " identity",
        )
        compare(
            row,
            {
                "panel": "L1-P-A1",
                "per_edge_kn_m": 16 * g,
                "beam_line_kn_m": {"L1-X-2-AB": 35 * g, "L1-X-2-BC": 35 * g},
                "residual": [0] * 6,
                "ground_resultant": probes[name]["transfer"][
                    "required_ground_resultant"
                ],
            },
            name,
            trace,
        )

    def stats(values):
        return {"count": len(values), "maximum_absolute_error": max(values)}

    return {
        "structural": stats(errors),
        "gravity_and_transfer": stats(detail_errors),
        "connected": stats(trace),
        "d11": d11,
        "building": "HOLD",
        "foundation": "HOLD",
        "incomplete": "BLOCKED",
        "precision": "1e-7 absolute + 1e-9 times |reference| in the stated units",
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path, nargs="?")
    args = parser.parse_args()
    print(
        json.dumps(
            verify(json.loads(args.review.read_bytes())) if args.review else expected(),
            indent=2,
            allow_nan=False,
        )
    )
