"""Independent D13 targets from signed end j, gross grid and segment statics.

Run without arguments to freeze targets, or pass the example JSON to verify.
No library imports, application ledger, or calculated design values as inputs.
"""

from __future__ import annotations

import json
import math
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = {
    "R1": (
        "g1-d03",
        "d84d45142deb352514f29d0c405e734f6a061a779dd698155b9c0981a01a5512",
    ),
    "R2": (
        "g1-d13",
        "2832bb10a224894942f1766f80bef1709574d86760f468ec71ce2560ddbf7643",
    ),
}
CASES = {
    "S0": (1, 0),
    "S+": (1, 1),
    "S-": (1, -1),
    "U0": (1.5, 0),
    "U+": (1.2, 1.2),
    "U-": (1.2, -1.2),
}
CONTROLS = {
    "missing_lower": "STAIR_SUPPORT",
    "missing_upper": "STAIR_SUPPORT",
    "wrong_seat": "STAIR_SUPPORT",
    "missing_unit": "SUPPORT_UNIT",
    "duplicate_strip": "DUPLICATE_LOAD",
    "duplicate_weight": "DUPLICATE_LOAD",
    "double_stair": "DUPLICATE_LOAD",
    "swapped_panels": "LOAD_PATH",
    "loaded_opening": "LOAD_PATH",
    "missing_wall": "LOAD_PATH",
    "missing_parapet": "LOAD_PATH",
    "stale_analysis": "CAPTURE",
    "lost_joint_balance": "JOINT_BALANCE",
    "wrong_base_sign": "JOINT_BALANCE",
}


def stair(g):
    # Moment about the high support and a cut from the high end.
    w1, w2, w3 = (q * g * 1.2 for q in (11.5, 6 + 7.5 * math.sqrt(1 + 0.64**2), 12.5))
    low = (w1 * 1.2 * 7.1 + w2 * 5 * 4 + w3 * 1.5 * 0.75) / 7.7
    total = w1 * 1.2 + w2 * 5 + w3 * 1.5
    high = total - low
    s = (high - w3 * 1.5) / w2
    return {
        "reactions_kn": [low, high],
        "total_kn": total,
        "peak_mm": (6.2 - s) * 1000,
        "peak_knm": high * (s + 1.5) - w3 * 1.5 * (s + 0.75) - w2 * s * s / 2,
        "pressures_kpa": [v / 1.2 for v in (w1, w2, w3)],
    }


def beam(name, row, g, revised):
    level, axis, line, span = name.split("-")
    roof = level == "RF"
    along = axis == "X"
    length, face = (5, 0.225) if along else (4, 0.25)
    outer = line in ("1", "3", "A", "C")
    q = 3
    if along:
        q += (12 if roof else 16) * (1 if outer else 2)
    if revised:
        if roof and outer:
            q += 1.5
        if not roof and line == "C":
            q += 4
    patches = [(0, length, q * g)]
    if revised and name in ("RF-X-2-BC", "RF-X-3-BC"):
        patches.append((2, 3, -12 * g))
    if revised and name == "L1-X-1-AB":
        patches.append((1.9, 3.1, stair(g)["reactions_kn"][1] / 1.2))

    fx, fy, fz, mx, my, mz = row[6:]
    p, v3, t, m3 = (fx, -fy, mx, -my) if along else (fy, fx, my, mx)

    def right(x):
        return [
            (w * (b - max(a, x)), (b + max(a, x)) / 2 - x)
            for a, b, w in patches
            if b > x
        ]

    def shear(x):
        return sum(w for w, _ in right(x)) - fz

    def cut(x):
        distance = length - x
        moment = sum(w * arm for w, arm in right(x)) - fz * distance - m3
        return [x * 1000, -p, shear(x), -v3, -t, distance * v3 - mz, moment]

    cuts = {"i_face": cut(face), "j_face": cut(length - face)}
    a, b = face, length - face
    if shear(a) > 0 > shear(b):
        for _ in range(55):
            x = (a + b) / 2
            if shear(x) > 0:
                a = x
            else:
                b = x
        cuts["zero_shear"] = cut((a + b) / 2)
    return cuts


def expected():
    out = {}
    for revision, (folder, digest) in SOURCES.items():
        raw = (HERE / folder / "actions.json").read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Changed independent frame")
        rows = json.loads(raw)["rows"]
        revised = revision == "R2"
        cases = {}
        for case, (g, h) in CASES.items():
            members = rows[case]
            data = stair(g) if revised else {}
            low, high = data.get("reactions_kn", [0, 0])
            weights = {
                "L1": 640 * g,
                "RF": (456 if revised else 480) * g,
                "net_beam": 324 * g,
                "column": 324 * g,
                "wall": 32 * g if revised else 0,
                "parapet": 54 * g if revised else 0,
                "stair_upper": high,
                "stair_lower": low,
            }
            frame = (1830 if revised else 1768) * g + high
            panels = {}
            for level, q in (("L1", 8), ("RF", 6)):
                for bay in ("A1", "A2", "B1", "B2"):
                    slot = revised and level == "RF" and bay == "B2"
                    area = 16 if slot else 20
                    panels[f"{level}-P-{bay}"] = {
                        "area_m2": area,
                        "total_kn": area * g * q,
                        "strip_knm_m": 2 * g * q,
                    }
            cases[case] = {
                "weights_kn": weights,
                "frame_reaction_kn": [-36 * h, -27 * h, frame],
                "total_gravity_kn": frame + low,
                "panels": panels,
                "stair": data,
                "beams": {
                    k: beam(k, r, g, revised)
                    for k, r in members.items()
                    if k.startswith(("L1-", "RF-"))
                },
                "columns": {
                    k: [r[:6], [-v for v in r[6:]]]
                    for k, r in members.items()
                    if k.startswith("C-")
                },
                "supports": {k: r for k, r in members.items() if k.startswith("F-")},
                "joint_count": 27,
                "mz_outside_zero_torsion_scope": sorted(
                    k
                    for k, r in members.items()
                    if k.startswith("F-") and abs(r[5]) > 1e-7
                ),
            }
        out[revision] = {
            "cases": cases,
            "trace": "RECONCILED",
            "building_status": "HOLD",
            "inventory_count": 77,
        }
    return {
        "models": out,
        "controls": CONTROLS,
        "stair_u0": stair(1.5),
        "stair_review": "REVIEW_REQUIRED",
    }


def verify(report):
    errors = []

    def compare(actual, target, path):
        if isinstance(target, dict):
            if (
                path.endswith((".beams", ".columns", ".cases", ".panels", ".supports"))
                and actual.keys() != target.keys()
            ):
                raise ValueError(path)
            for k, v in target.items():
                compare(actual[k], v, f"{path}.{k}")
        elif isinstance(target, list):
            for i, (a, b) in enumerate(zip(actual, target, strict=True)):
                compare(a, b, f"{path}[{i}]")
        elif isinstance(target, str):
            if actual != target:
                raise ValueError(path)
        else:
            if type(actual) not in (float, int) or not abs(
                actual - target
            ) <= 1e-7 + 1e-9 * abs(target):
                raise ValueError((path, actual, target))
            errors.append(abs(actual - target))

    compare(report, expected(), "D13")
    return {
        "numeric_comparisons": len(errors),
        "max_absolute": max(errors),
        "negative_controls": len(CONTROLS),
        "building_status": "HOLD",
    }


if __name__ == "__main__":
    result = (
        expected()
        if len(sys.argv) == 1
        else verify(json.loads(Path(sys.argv[1]).read_bytes()))
    )
    print(json.dumps(result, sort_keys=True, allow_nan=False))
