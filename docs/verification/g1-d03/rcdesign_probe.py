"""Compare pure bending only and expose the saturated tensile sign discrepancy."""

import json
from importlib.metadata import version
from pathlib import Path

import numpy as np
from rcdesign.is456.concrete import Concrete
from rcdesign.is456.rebar import (
    LateralTie,
    RebarGroup,
    RebarHYSD,
    RebarLayer,
    ShearRebarGroup,
)
from rcdesign.is456.section import RectBeamSection, RectColumnSection
from rcdesign.is456.stressblock import LSMStressBlock
from scipy.optimize import brentq

DATA = Path(__file__).resolve().parent


def probe():
    steel = RebarHYSD("Fe500", 500)
    concrete = Concrete("M25", 25)
    block = LSMStressBlock()
    expected = json.loads((DATA / "targets.json").read_text())["expected"]
    print(
        "rcdesign",
        version("rcdesign"),
        "at -0.005 and +0.005",
        steel.fs(-0.005),
        steel.fs(0.005),
    )
    for rev, count, dia in (("B1", 3, 20), ("B2", 4, 16)):
        group = RebarGroup([RebarLayer(steel, [dia] * count, y) for y in (50, 500)])
        beam = RectBeamSection(
            300, 550, block, concrete, group, ShearRebarGroup([]), 40 - dia / 2
        )
        # Convert symbolic scalars to float at the SciPy boundary.
        xu = brentq(lambda x, member=beam: float(member.C_T(x)), 1, 220)
        resistance = float(beam.Mu(xu)) / 1e6
        target = expected["beam_line"]["pure_bending_only"][rev]["integrated_block"]
        np.testing.assert_allclose(
            [xu, resistance],
            [target["xu_mm"], target["resistance_kNm"]],
            rtol=1e-9,
            atol=1e-7,
        )
        print(rev, "integrated section", xu, resistance)

    cut = expected["column_stack"]["U+"]["C-B2-B0-L1"]
    xu = cut["xu_x_y_mm"][0]
    group = RebarGroup(
        [RebarLayer(steel, [20] * n, y) for y, n in ((55, 3), (250, 2), (445, 3))]
    )
    ties = LateralTie(RebarHYSD("Fe415", 415), 10, 150)
    col = RectColumnSection(450, 500, block, concrete, group, ties, 35)
    force, _ = col.C_M(xu)
    print(
        "Diagnostic only, column force kN", float(force) / 1000, "target", cut["Pu_kN"]
    )
    if steel.fs(-0.005) != -steel.fs(0.005):
        # Three 20 mm bars on the far face are beyond the final strain point.
        delta = 3 * np.pi * 100 * (steel.fs(-0.005) + steel.fs(0.005)) / 1000
        np.testing.assert_allclose(
            float(force) / 1000 - cut["Pu_kN"], delta, rtol=1e-9, atol=1e-7
        )
        print("Excluded column comparison. Signed force discrepancy in kN", delta)


if __name__ == "__main__":
    probe()
