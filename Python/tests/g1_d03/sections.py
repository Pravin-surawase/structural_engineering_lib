"""Optional independent column integration for the D03 fixed loads."""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from scipy.integrate import quad
from scipy.optimize import brentq

DATA = Path(__file__).resolve().parents[3] / "docs/verification/g1-d03"


def column_fibres(width, depth, axial):
    """Independent adaptive integration and signed bar stress, centroid moments."""
    stress = np.array([0.0, 0.8, 0.85, 0.90, 0.95, 0.975, 1.0]) * 500 / 1.15
    strain = stress / 200000 + np.array(
        [0.0, 0.0, 0.0001, 0.0003, 0.0007, 0.001, 0.002]
    )

    def resultant(xu, power):
        def concrete(y):
            ratio = min(1.0, max(0.0, 1.75 * (1.0 - y / xu)))
            return 0.67 * 25 / 1.5 * (1 - (1 - ratio) ** 2)

        integral, _ = quad(
            lambda y: width * concrete(y) * (depth / 2 - y) ** power,
            0,
            xu,
            points=[3 * xu / 7],
        )
        for y, count in ((55, 3), (depth / 2, 2), (depth - 55, 3)):
            e = 0.0035 * (1 - y / xu)
            steel = math.copysign(np.interp(abs(e), strain, stress), e)
            integral += (
                count * math.pi * 100 * (steel - concrete(y)) * (depth / 2 - y) ** power
            )
        return integral

    xu = brentq(lambda x: resultant(x, 0) - axial * 1000, 1, depth)
    return xu, resultant(xu, 1) / 1e6


def check_sections():
    expected = json.loads((DATA / "targets.json").read_text())["expected"]
    checks = 0
    for segments in expected["column_stack"].values():
        for cut in segments.values():
            for idx, (b, d) in enumerate(((450, 500), (500, 450))):
                xu, capacity = column_fibres(b, d, cut["Pu_kN"])
                np.testing.assert_allclose(
                    [xu, capacity],
                    [cut["xu_x_y_mm"][idx], cut["Mx1_My1_kNm"][idx]],
                    atol=1e-7,
                    rtol=1e-9,
                )
                checks += 1
    print(checks, "independent axial-load/axis integrations matched")


if __name__ == "__main__":
    check_sections()
