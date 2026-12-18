"""Optional external analysis of the D03 frame. No StructLib or saved actions as inputs."""

from __future__ import annotations

from itertools import product

from Pynite import FEModel3D

try:
    import openseespy.opensees as ops
except ImportError:
    import openseespymac.opensees as ops


def opensees(ref, basis, gravity, lateral):
    """Z up. Derive distributed loads from each bay's two bearing edges."""
    trial, grid, load = ref["trial"], ref["grid"], basis["loading"]
    nodes = {n: i for i, n in enumerate(grid["nodes"], 1)}
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for n, tag in nodes.items():
        level, xy = n.split("-")
        ops.node(
            tag,
            trial["x_mm"][xy[0]] / 1000,
            trial["y_mm"][xy[1]] / 1000,
            trial["z_mm"][level] / 1000,
        )
        if level == "B0":
            ops.fix(tag, 1, 1, 1, 1, 1, 1)
    # Local y up for both beam orientations. Column local y is -Y.
    for tag, z_axis in enumerate(((0, -1, 0), (1, 0, 0), (1, 0, 0)), 1):
        ops.geomTransf("Linear", tag, *z_axis)
    line = {s["id"]: load["beam_kN_m"] for s in grid["spans"]}
    for panel in grid["gross_panels"]:
        for edge in panel["boundary"][::2]:
            line[edge] += load["floor_kPa"][edge[:2]] * 4 / 2
    elements = {}
    modulus = basis["E_kPa"]
    for tag, row in enumerate(grid["spans"] + grid["columns"], 1):
        key = row["id"]
        elements[key] = tag
        if key in line:
            b = trial["beam"]["width_mm"] / 1000
            h = trial["beam"]["depth_mm"] / 1000
            torsion, axis = basis["J_m4"]["beam"], 1 if "-X-" in key else 2
        else:
            b = trial["column"]["X_mm"] / 1000
            h = trial["column"]["Y_mm"] / 1000
            torsion, axis = basis["J_m4"]["column"], 3
        i, j = row["ends"]
        ops.element(
            "elasticBeamColumn",
            tag,
            nodes[i],
            nodes[j],
            b * h,
            modulus,
            modulus / (2 * (1 + basis["nu"])),
            torsion,
            h * b**3 / 12,
            b * h**3 / 12,
            axis,
        )
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for key, w in line.items():
        ops.eleLoad(
            "-ele", elements[key], "-type", "-beamUniform", -gravity * w, 0.0, 0.0
        )
    for column in grid["columns"]:
        top = column["ends"][1]
        fx, fy, _ = load["roof_per_node_kN"]
        scale = lateral if top.startswith("RF") else 0.0
        ops.load(
            nodes[top],
            fx * scale,
            fy * scale,
            -gravity * load["column_top_kN"],
            0.0,
            0.0,
            0.0,
        )
    ops.constraints("Plain")
    ops.numberer("RCM")
    ops.system("BandSPD")
    ops.algorithm("Linear")
    ops.integrator("LoadControl", 1.0)
    ops.analysis("Static")
    if ops.analyze(1) != 0:
        raise RuntimeError("OpenSees solution failed")
    ops.reactions()
    rows = {k: ops.eleForce(t) for k, t in elements.items()}
    for support in grid["base_positions"]:
        rows[support["id"]] = ops.nodeReaction(nodes[support["at"]])
    ops.wipe()
    return rows


def pynite(selectors):
    """Independently transcribed frame and loads, cyclic global axes (Y, Z, X)."""
    model = FEModel3D()
    model.add_material("M25", 25e6, 25e6 / 2.4, 0.2, 0)
    model.add_section("beam", 0.165, 0.55 * 0.3**3 / 12, 0.3 * 0.55**3 / 12, 0.0032)
    model.add_section("column", 0.225, 0.5 * 0.45**3 / 12, 0.45 * 0.5**3 / 12, 0.007)
    for level, z in (("B0", 0.0), ("L1", 3.2), ("RF", 6.4)):
        for a, b in product("ABC", "123"):
            point = f"{level}-{a}{b}"
            model.add_node(point, 4.0 * "123".index(b), z, 5.0 * "ABC".index(a))
            if level == "B0":
                model.def_support(point, True, True, True, True, True, True)
                continue
            model.add_node_load(point, "FY", -18, "G")
            if level == "RF":
                model.add_node_load(point, "FZ", 4, "H")
                model.add_node_load(point, "FX", 3, "H")
            lower = "B0" if level == "L1" else "L1"
            model.add_member(
                f"C-{a}{b}-{lower}-{level}", f"{lower}-{a}{b}", point, "M25", "column"
            )
        if level == "B0":
            continue
        x_load = [19.0, 35.0, 19.0] if level == "L1" else [15.0, 27.0, 15.0]
        for axis, lines, runs in (
            ("X", "123", ["AB", "BC"]),
            ("Y", "ABC", ["12", "23"]),
        ):
            for idx, line in enumerate(lines):
                w = x_load[idx] if axis == "X" else 3.0
                for run in runs:
                    key = f"{level}-{axis}-{line}-{run}"
                    i, j = (f"{level}-{s+line if axis == 'X' else line+s}" for s in run)
                    model.add_member(key, i, j, "M25", "beam")
                    model.add_member_dist_load(key, "FY", -w, -w, case="G")
    for name, (g, h) in selectors.items():
        model.add_load_combo(name, {"G": g, "H": h})
    model.analyze_linear()

    def xyz(values):
        return [
            float(values[i + j]) for i in range(0, len(values), 3) for j in (2, 0, 1)
        ]

    sets = {}
    for name in selectors:
        rows = {}
        for key, member in model.members.items():
            (part,) = member.sub_members.values()
            rows[key] = xyz(part.F(name).flatten())
        for key, node in model.nodes.items():
            if key.startswith("B0"):
                rows["F-" + key[3:]] = xyz(
                    [
                        getattr(node, "Rxn" + d)[name]
                        for d in ("FX", "FY", "FZ", "MX", "MY", "MZ")
                    ]
                )
        sets[name] = rows
    return sets


def main():
    """Compare all member ends and supports with the fixed external snapshot."""
    import json
    from importlib.metadata import version
    from pathlib import Path

    root = Path(__file__).resolve().parents[3]
    folder = root / "docs/verification/g1-d03"
    ref = json.loads((root / "Python/examples/g1_reference/reference.json").read_text())
    basis = json.loads((folder / "basis.json").read_text())
    cases = basis["loading"]["selectors"]
    engine_a = {name: opensees(ref, basis, *factors) for name, factors in cases.items()}
    engine_b = pynite(cases)
    expected = json.loads((folder / "actions.json").read_text())["rows"]
    if engine_a.keys() != engine_b.keys() or engine_a.keys() != expected.keys():
        raise ValueError("Selector mismatch")
    limits = basis["comparison"]["frame_kN_or_kNm"]
    errors = []
    for case, rows in expected.items():
        if rows.keys() != engine_a[case].keys() or rows.keys() != engine_b[case].keys():
            raise ValueError(f"{case} inventory mismatch")
        for key, frozen in rows.items():
            for idx, (x, a, b) in enumerate(
                zip(frozen, engine_a[case][key], engine_b[case][key], strict=True)
            ):
                limit = limits["abs"] + limits["rel"] * abs(x)
                if not (
                    abs(a - x) <= limit and abs(b - x) <= limit and abs(b - a) <= limit
                ):
                    raise ValueError(f"{case}/{key}/{idx} expected {x}, got {a}, {b}")
                errors.append(abs(a - b))
    print(
        f'OpenSees {ops.version()} and PyNiteFEA {version("PyNiteFEA")}: {len(errors)} components, max difference {max(errors):.6g} kN or kN.m'
    )


if __name__ == "__main__":
    main()
