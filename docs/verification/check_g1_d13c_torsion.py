"""Optional D13C torsion release experiment on the frozen D13 R2 frame.

Reuse both builders unchanged. Only the two full-span X members on line 2
lose torsional stiffness. The released solution never enters design inputs.
"""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import runpy
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPAN = ("L1-X-2-AB", "L1-X-2-BC")


def experiment():
    d = runpy.run_path(str(HERE / "g1-d13/solvers.py"))
    plan = d["read"](d["HERE"] / "inputs.json", d["FROZEN"])
    ref = d["read"](d["REF"], plan["parent_model_sha256"])
    ids = {node: i for i, node in enumerate(ref["grid"]["nodes"], 1)}
    pairs = {(ids["L1-A2"], ids["L1-B2"]), (ids["L1-B2"], ids["L1-C2"])}
    ops = d["ops"]
    touched = set()

    class Released:
        def __getattr__(self, name):
            return getattr(ops, name)

        def element(self, kind, tag, i, j, area, e, g, torsion, *rest):
            if (i, j) in pairs:
                touched.add((i, j))
                torsion = 0.0
            ops.element(kind, tag, i, j, area, e, g, torsion, *rest)

    class Second(d["FEModel3D"]):
        def add_member(self, name, i, j, material, section):
            if name in SPAN:
                if "free" not in self.sections:
                    self.add_section(
                        "free", 0.165, 0.55 * 0.3**3 / 12, 0.3 * 0.55**3 / 12, 0
                    )
                section = "free"
            return super().add_member(name, i, j, material, section)

    def solve():
        buf = StringIO()
        with redirect_stdout(buf):
            _, model = d["solve"]()
        return model["rows"], json.loads(buf.getvalue())

    original, baseline = solve()
    if original != json.loads((d["HERE"] / "actions.json").read_bytes())["rows"]:
        raise ValueError("Original frame changed")
    # Both functions are local to this runpy module. Restore before returning.
    with patch.dict(d["solve"].__globals__, ops=Released(), FEModel3D=Second):
        released, comparison = solve()
    if touched != pairs:
        raise ValueError("Release missed a physical member")
    cases = {}
    for case, rows in released.items():
        orig = original[case]
        torque = [rows[s][i] for s in SPAN for i in (3, 9)]
        if any(torque) or not all(orig[s][3] for s in SPAN):
            raise ValueError(
                "Expected nonzero retained torque and zero released torque"
            )
        gravity = sum(row[2] for name, row in rows.items() if name.startswith("F-"))
        delta = max(
            abs(x - y) for k, v in rows.items() for x, y in zip(v, orig[k], strict=True)
        )
        if (
            delta <= 1e-6
            or abs(gravity - sum(v[2] for k, v in orig.items() if k.startswith("F-")))
            > 1e-7
        ):
            raise ValueError("Invalid load redistribution")
        cases[case] = {
            "i_torque_knm": [orig[s][3] for s in SPAN],
            "released_ends_knm": torque,
            "max_component_change": delta,
            "total_vertical_kn": gravity,
            "released_b2_reaction": rows["F-B2"],
        }
    return {
        "original": baseline,
        "released": comparison,
        "cases": cases,
        "interpretation": "Redistributable in this elastic frame only. Keep all original actions for design.",
    }


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False))
