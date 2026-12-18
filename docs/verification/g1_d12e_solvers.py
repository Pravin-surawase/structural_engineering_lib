"""Recreate the independent permanent load and drift evidence for B0–L1.

Run with the optional D03 solver dependencies. Units are m, kN, kN.m.
No StructLib input reader or calculated design output is used.
"""

import json
import math
import runpy
from copy import deepcopy
from itertools import product
from pathlib import Path

from Pynite import FEModel3D

HERE = Path(__file__).resolve().parent
D03 = HERE / "g1-d03"


def independently_solve():
    """Separate gross elastic model. PyNite axes Y, Z, X in that order."""
    m = FEModel3D()
    m.add_material("M25", 25e6, 25e6 / 2.4, 0.2, 0)
    m.add_section("B", 0.165, 0.55 * 0.3**3 / 12, 0.3 * 0.55**3 / 12, 0.0032)
    m.add_section("C", 0.225, 0.5 * 0.45**3 / 12, 0.45 * 0.5**3 / 12, 0.007)
    for level, i, j in product(range(3), range(3), range(3)):
        n = f"{level}{i}{j}"
        m.add_node(n, 4 * j, 3.2 * level, 5 * i)
        if level == 0:
            m.def_support(n, True, True, True, True, True, True)
            continue
        m.add_member("C" + n, f"{level-1}{i}{j}", n, "M25", "C")
        m.add_node_load(n, "FY", -18, "D")
        if level == 2:
            m.add_node_load(n, "FX", 3, "H")
            m.add_node_load(n, "FZ", 4, "H")
        for along, start, dead in (
            (
                "X",
                f"{level}{i-1}{j}" if i else None,
                ((13, 23, 13) if level == 1 else (11, 19, 11))[j],
            ),
            ("Y", f"{level}{i}{j-1}" if j else None, 3),
        ):
            if start:
                m.add_member(along + n, start, n, "M25", "B")
                m.add_member_dist_load(along + n, "FY", -dead, -dead, case="D")
    m.add_load_combo("D", {"D": 1.0})
    m.add_load_combo("H", {"H": 1.0})
    m.analyze_linear()
    return m


def run():
    grid = json.loads(
        (HERE.parents[1] / "Python/examples/g1_reference/reference.json").read_bytes()
    )
    basis = json.loads((D03 / "basis.json").read_bytes())
    opensees = runpy.run_path(str(D03 / "solvers.py"))["opensees"]
    permanent = deepcopy(basis)
    permanent["loading"]["floor_kPa"] = {"L1": 5, "RF": 4}
    dead = opensees(grid, permanent, 1, 0)
    lateral = opensees(grid, basis, 0, 1)
    model = independently_solve()
    errors = []

    def match(ref, actual):
        if not math.isclose(actual, ref, rel_tol=1e-9, abs_tol=1e-7):
            raise ValueError((ref, actual))
        errors.append(abs(float(actual - ref)))

    hx, hy = 3.2, 3.2
    drift = [0.0, 0.0]
    for i, j in product(range(3), repeat=2):
        point = "ABC"[i] + str(j + 1)
        node = model.nodes[f"0{i}{j}"]
        for load, rows in (("D", dead), ("H", lateral)):
            for reaction, field in zip(
                rows["F-" + point], ("FZ", "FX", "FY", "MZ", "MX", "MY"), strict=True
            ):
                match(reaction, getattr(node, "Rxn" + field)[load])
        # Fixed lower end, no transverse element load. Integrate M(z)/EI twice.
        fx, fy, _, mx, my, _ = lateral["F-" + point]
        ux = (-my * hx**2 / 2 + fx * hx**3 / 6) / (25e6 * 0.5 * 0.45**3 / 12)
        uy = (mx * hy**2 / 2 + fy * hy**3 / 6) / (25e6 * 0.45 * 0.5**3 / 12)
        top = model.nodes[f"1{i}{j}"]
        for k, (d, u) in enumerate(((ux, top.DZ["H"]), (uy, top.DX["H"]))):
            match(d * 1000, u * 1000)
            drift[k] = max(drift[k], abs(d * 1000))
    match(
        1368, sum(dead["F-" + p][2] for p in (i + j for i, j in product("ABC", "123")))
    )
    print(
        json.dumps(
            {
                "permanent_b2_kn": round(dead["F-B2"][2], 9),
                "max_drift_xy_mm": [round(v, 9) for v in drift],
                "comparison_count": len(errors),
                "maximum_absolute_error": max(errors),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
