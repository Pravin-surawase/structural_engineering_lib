"""Separate reference process. Run with -I -S. No installed calculation engine."""

import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REF = ROOT / "inputs/docs/verification"


def references():
    if "structural_lib" in sys.modules or not sys.flags.no_site:
        raise RuntimeError("Run this independent step with -I -S")
    # Only the tagged, standalone D03 and COL02 calculators are importable here.
    sys.path.insert(0, str(REF))
    from check_g1_d03_reference import verify
    from check_library_029_col02_reference import axis_reference

    targets = verify()
    source = REF / "library-029-col02-rectangular-column.json"
    fixture = json.loads(source.read_text())
    case = fixture["layouts"]["eight_bar"]
    # Fixed targets transcribed independently from lines 4 and 5. Drawing right
    # follows local +2. Top follows +3. Left is -2. Positive compression faces
    # per CSI Fig 39, StructLib axes per the COL02 record. Action pairs stay together.
    rows = {}
    for key, line, pu, mx, my in (
        ("ULS-G1", 4, 500, -23, -18.75),
        ("ULS-G2", 5, 450, -23, -18.75),
        ("CONTROL", None, 500, -150, -100),
    ):
        inputs = dict(fixture["inputs"], pu_kn=pu)
        axes = {
            k: axis_reference(inputs, case["bars_from_left_top_mm"], k) for k in "xy"
        }
        if pu == 500:
            for k in "xy":
                if not math.isclose(
                    axes[k]["capacity_knm"],
                    case["axes"][k]["capacity_knm"],
                    rel_tol=1e-9,
                ):
                    raise ValueError("Original COL02 target mismatch")
        # Independent IS 456 25.4 and 39.6 working for this symmetric short-section trial only.
        cx, cy = [axes[k]["capacity_knm"] for k in "xy"]
        alpha = max(1, min(2, 1 + (pu / case["puz_kn"] - 0.2) / 0.6))
        r = (abs(mx) / cx) ** alpha + (abs(my) / cy) ** alpha
        emin = fixture["common_expected"]
        u = max(
            r,
            pu * emin["minimum_eccentricity_x_mm"] / 1000 / cx,
            pu * emin["minimum_eccentricity_y_mm"] / 1000 / cy,
        )
        rows[key] = dict(
            line=line,
            inputs=[pu, mx, my],
            axes=axes,
            alpha=alpha,
            interaction=r,
            governing=u,
            strength="PASS" if u <= 1 else "FAIL",
        )
    if "structural_lib" in sys.modules:
        raise RuntimeError("Independence lost")
    return dict(
        benchmark=targets["id"],
        target_path="inputs/docs/verification/g1-d03/targets.json",
        col02_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        c1=rows,
        service_inputs=[400, -23, -18.75],
        tolerance=fixture["production_tolerances"],
        service_scope="Synthetic elastic stress probe only. No independent service acceptance.",
    )


if __name__ == "__main__":
    data = references()
    expected = ROOT / "evidence/independent.json"
    if not expected.exists() or json.loads(expected.read_text()) != data:
        raise SystemExit("Missing or changed frozen reference")
    print(
        "D03 reference chain, equilibrium, targets and independent C1 targets reproduced."
    )
