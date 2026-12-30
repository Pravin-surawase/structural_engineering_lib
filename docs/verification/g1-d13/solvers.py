"""Independent D13 frame reproduction, run from the repository root.

Use the optional D03 dependencies. No StructLib calls. The original four
bays per level and the 42 gross members keep their original identities.
"""

from __future__ import annotations

import json
import math
from hashlib import sha256
from itertools import product
from pathlib import Path

from Pynite import FEModel3D

try:
    import openseespy.opensees as ops
except ImportError:
    import openseespymac.opensees as ops

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "g1-d03"
REF = HERE.parents[2] / "Python/examples/g1_reference/reference.json"
FROZEN = "2d225c7ef7f62d146f0af1b6e1c861923048b93f3655292d7e33a9c2a24cec4f"


def read(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError(f"Changed model {path.name}")
    return json.loads(raw)


def seats():
    # Independent service resultants. Slope based on 3.2 m over 5 m.
    lower = 1.2 * 1.2 * 11.5
    run = 1.2 * (7.5 * math.hypot(5, 3.2) + 5 * 6)
    upper = 1.2 * 1.5 * 12.5
    top = (lower * 0.6 + run * 3.7 + upper * 6.95) / 7.7
    return lower + run + upper - top, top


def assignments(grid, revised):
    """Unfactored applications used by the OpenSees export, one row per path."""
    line = []
    joints = []

    def add(kind, source, dest, x1, x2, w):
        line.append([kind, source, dest, x1, x2, w])

    for m in grid["spans"]:
        k = m["id"]
        add("net_beam", k, k, 0, 5000 if "-X-" in k else 4000, 3)
    for panel in grid["gross_panels"]:
        k = panel["id"]
        intervals = (
            [(0, 2000), (3000, 5000)] if revised and k == "RF-P-B2" else [(0, 5000)]
        )
        for dest in panel["boundary"][::2]:
            for a, b in intervals:
                add("strip", k, dest, a, b, 16 if k.startswith("L1") else 12)
    for col in grid["columns"]:
        dest = col["ends"][1]
        joints.append(["column", col["id"], dest, 0, 0, -18])
        if dest.startswith("RF"):
            joints.append(["lateral", dest, dest, 4, 3, 0])
    if revised:
        for k in ("L1-Y-C-12", "L1-Y-C-23"):
            add("wall", k, k, 0, 4000, 4)
        for axis, lines, runs, length in (
            ("X", "13", ["AB", "BC"], 5000),
            ("Y", "AC", ["12", "23"], 4000),
        ):
            for a, b in product(lines, runs):
                k = f"RF-{axis}-{a}-{b}"
                add("parapet", k, k, 0, length, 1.5)
        add("stair", "STAIR-01", "L1-X-1-AB", 1900, 3100, seats()[1] / 1.2)
    return {
        "lines": line,
        "nodal": joints,
        "stair_seats": (
            {
                "lower": {
                    "destination": "STAIR-BASE",
                    "xyz_mm": [2500, -7700, 0],
                    "reaction_kn": seats()[0],
                },
                "upper": {
                    "destination": "L1-X-1-AB",
                    "xyz_mm": [2500, 0, 3200],
                    "reaction_kn": seats()[1],
                },
            }
            if revised
            else {}
        ),
        "support_units": (
            {"F-" + a + b: "R2-UNIT-" + a + b for a, b in product("ABC", "123")}
            | {"STAIR-BASE": "R2-STAIR-UNIT"}
            if revised
            else {}
        ),
    }


def open_frame(ref, am, g, h):
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    t = ref["trial"]
    grid = ref["grid"]
    coords = {}
    for key in grid["nodes"]:
        level, xy = key.split("-")
        coords[key] = [
            t["x_mm"][xy[0]] / 1000,
            t["y_mm"][xy[1]] / 1000,
            t["z_mm"][level] / 1000,
        ]
    nodes = {k: i for i, k in enumerate(coords, 1)}
    for k, point in coords.items():
        ops.node(nodes[k], *point)
        if k.startswith("B0"):
            ops.fix(nodes[k], 1, 1, 1, 1, 1, 1)
    for i, v in enumerate(((0, -1, 0), (1, 0, 0), (1, 0, 0)), 1):
        ops.geomTransf("Linear", i, *v)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    elements = {}
    tag = 0
    for item in grid["spans"] + grid["columns"]:
        k = item["id"]
        i, j = item["ends"]
        start, end = coords[i], coords[j]
        length = round(1000 * math.dist(start, end))
        parts = [row[3:] for row in am["lines"] if row[2] == k]
        limits = sorted({0, length} | {x for a, b, _ in parts for x in (a, b)})
        prior = nodes[i]
        elements[k] = []
        col = k.startswith("C-")
        width, depth, torsion, axis = (
            (0.45, 0.5, 0.007, 3)
            if col
            else (0.3, 0.55, 0.0032, 1 if "-X-" in k else 2)
        )
        for a, b in zip(limits[:-1], limits[1:], strict=True):
            tag += 1
            last = nodes[j]
            if b != length:
                last = 1000 + tag
                ops.node(
                    last,
                    *(
                        x + (y - x) * b / length
                        for x, y in zip(start, end, strict=True)
                    ),
                )
            ops.element(
                "elasticBeamColumn",
                tag,
                prior,
                last,
                width * depth,
                25e6,
                25e6 / 2.4,
                torsion,
                depth * width**3 / 12,
                width * depth**3 / 12,
                axis,
            )
            if not col:
                w = sum(q for left, right, q in parts if left <= a and right >= b)
                ops.eleLoad("-ele", tag, "-type", "-beamUniform", -g * w, 0.0, 0.0)
            prior = last
            elements[k].append(tag)
    for kind, _, dest, x, y, z in am["nodal"]:
        s = h if kind == "lateral" else g
        ops.load(nodes[dest], s * x, s * y, s * z, 0, 0, 0)
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandSPD")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1) != 0:
        raise ValueError("OpenSees failed")
    ops.reactions()
    rows = {
        k: ops.eleForce(tags[0])[:6] + ops.eleForce(tags[-1])[6:]
        for k, tags in elements.items()
    }
    for s in grid["base_positions"]:
        rows[s["id"]] = ops.nodeReaction(nodes[s["at"]])
    ops.wipe()
    return rows


def second_model(selectors, *, panel_increment=False):
    """PyNite Y up. Unsplit members with independent tabulated partial loads."""
    m = FEModel3D()
    m.add_material("C", 25e6, 25e6 / 2.4, 0.2, 0)
    m.add_section("b", 0.165, 0.55 * 0.3**3 / 12, 0.3 * 0.55**3 / 12, 0.0032)
    m.add_section("c", 0.225, 0.5 * 0.45**3 / 12, 0.45 * 0.5**3 / 12, 0.007)
    for level, z in (("B0", 0), ("L1", 3.2), ("RF", 6.4)):
        for i, j in product("ABC", "123"):
            n = level + "-" + i + j
            m.add_node(n, 4 * "123".index(j), z, 5 * "ABC".index(i))
            if not z:
                m.def_support(n, True, True, True, True, True, True)
                continue
            below = "B0" if level == "L1" else "L1"
            m.add_member(
                "C-" + i + j + "-" + below + "-" + level,
                below + "-" + i + j,
                n,
                "C",
                "c",
            )
            m.add_node_load(n, "FY", -18, "G")
            if level == "RF":
                m.add_node_load(n, "FZ", 4, "H")
                m.add_node_load(n, "FX", 3, "H")
        if not z:
            continue
        for axis, lines, runs in (
            ("X", "123", ["AB", "BC"]),
            ("Y", "ABC", ["12", "23"]),
        ):
            for a, b in product(lines, runs):
                key = f"{level}-{axis}-{a}-{b}"
                i, j = (level + "-" + (r + a if axis == "X" else a + r) for r in b)
                m.add_member(key, i, j, "C", "b")
                if axis == "Y":
                    w = (
                        (7 if a == "C" else 3)
                        if level == "L1"
                        else (3 if a == "B" else 4.5)
                    )
                else:
                    w = (
                        (35 if a == "2" else 19)
                        if level == "L1"
                        else (27 if a == "2" else 16.5)
                    )
                m.add_member_dist_load(key, "FY", -w, -w, case="G")
    # Take the opposite moment using superposed service pressures.
    q = 7.5 * (1 + 0.64**2) ** 0.5 + 6
    upper_per_m = (11.5 * 1.2 * 0.6 + q * 5 * 3.7 + 12.5 * 1.5 * 6.95) / 7.7
    m.add_member_dist_load(
        "L1-X-1-AB", "FY", -upper_per_m, -upper_per_m, 1.9, 3.1, case="G"
    )
    for k in ("RF-X-2-BC", "RF-X-3-BC"):
        m.add_member_dist_load(k, "FY", 12, 12, 2, 3, case="G")
    if panel_increment:
        for edge in ("L1-X-1-AB", "L1-X-2-AB"):
            m.add_member_dist_load(edge, "FY", -2, -2, case="P1")
    for k, (g, h) in selectors.items():
        factors = {"G": g, "H": h}
        if panel_increment and k == "changed":
            factors["P1"] = 1
        m.add_load_combo(k, factors)
    m.analyze_linear()
    out = {}
    for name in selectors:
        rows = {}
        for k, member in m.members.items():
            (part,) = member.sub_members.values()
            v = part.F(name).flatten()
            rows[k] = [float(v[i + j]) for i in (0, 3, 6, 9) for j in (2, 0, 1)]
        for k, n in m.nodes.items():
            if k.startswith("B0"):
                rows["F-" + k[3:]] = [
                    float(getattr(n, "Rxn" + f)[name])
                    for f in ("FZ", "FX", "FY", "MZ", "MX", "MY")
                ]
        out[name] = rows
    return out


def solve():
    plan = read(HERE / "inputs.json", FROZEN)
    ref = read(REF, plan["parent_model_sha256"])
    cases = read(OLD / "basis.json", plan["parent_basis_sha256"])["loading"][
        "selectors"
    ]
    apps = {k: assignments(ref["grid"], k == "R2") for k in ("R1", "R2")}
    obs = {name: open_frame(ref, apps["R2"], g, h) for name, (g, h) in cases.items()}
    other = second_model(cases)
    errors = []
    for case, rows in obs.items():
        if rows.keys() != other[case].keys():
            raise ValueError("Incomplete independent frame")
        for k, values in rows.items():
            for i, (u, v) in enumerate(zip(values, other[case][k], strict=True)):
                if abs(u - v) > 1e-7 + abs(v) * 1e-9:
                    raise ValueError((case, k, i, u, v))
                errors.append(abs(u - v))
            rows[k] = [round(v, 10) if abs(v) > 1e-9 else 0.0 for v in values]
    print(
        json.dumps(
            {
                "components": len(errors),
                "max_abs_error": max(errors),
                "seats_kn": seats(),
            }
        )
    )
    return apps, {
        "analysis_id": plan["analysis_id"],
        "basis_sha256": FROZEN,
        "source": "OpenSees 3.8.0.0 linear static, split UDL patches, outer ends of each physical member",
        "tuple": ["Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"],
        "rows": obs,
    }


def check_panel_increment():
    """F12. Compare one isolated service pressure increment to two full solves."""
    ref = read(REF, read(HERE / "inputs.json", FROZEN)["parent_model_sha256"])
    strips = assignments(ref["grid"], True)["lines"]
    selected = [r for r in strips if r[1] == "L1-P-A1"]
    # A 1 kPa increment is 1/8 of this panel's original service pressure.
    direct = open_frame(ref, {"lines": selected, "nodal": []}, 1 / 8, 0)
    other = second_model({"original": (1, 0), "changed": (1, 0)}, panel_increment=True)
    target = json.loads((HERE / "panel-increment.json").read_bytes())
    if target.keys() != direct.keys() or direct.keys() != other["changed"].keys():
        raise ValueError("Panel increment inventory mismatch")
    errors = []
    for member, expected in target.items():
        for a, b, c, x in zip(
            direct[member],
            other["changed"][member],
            other["original"][member],
            expected,
            strict=True,
        ):
            errors.append(max(abs(a - x), abs(b - c - x), abs(a - b + c)))
    if len(errors) != 558 or not all(value <= 1e-7 for value in errors):
        raise ValueError("Changed panel increment")
    print(
        {
            "increment_components": len(errors),
            "max_error_including_rounding": max(errors),
        }
    )


if __name__ == "__main__":
    check_panel_increment()
    for name, computed in zip(("assignments", "actions"), solve(), strict=True):
        saved = json.loads((HERE / (name + ".json")).read_bytes())
        if computed != saved:
            raise ValueError(f"Reproduction differs from frozen {name}.")
