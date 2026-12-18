"""Optional OpenSees checks for D12D. No design package or saved bar results."""

from __future__ import annotations

import math
from itertools import product

try:
    import openseespy.opensees as ops
except ImportError:
    import openseespymac.opensees as ops


def solve():
    ops.constraints("Plain")
    ops.numberer("Plain")
    ops.system("BandGeneral")
    ops.test("NormDispIncr", 1e-13, 40)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.25)
    ops.analysis("Static")
    if ops.analyze(4) != 0:
        raise ValueError("OpenSees failed")


def section(n, mx, my, ultimate):
    """Independent 3D zero-length fiber section. Local x,y,z = global Z,X,Y."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    for tag in (1, 2):
        ops.node(tag, 0, 0, 0)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.fix(2, 1, 1, 0, 0, 0, 1)
    if ultimate:
        ops.uniaxialMaterial(
            "Concrete01", 1, -25 * 0.67 / 1.5, -0.002, -25 * 0.67 / 1.5, -0.0035
        )
    else:
        ops.uniaxialMaterial("Elastic", 1, 25000)
    ops.uniaxialMaterial("Elastic", 2, 200000)
    ops.uniaxialMaterial("Parallel", 3, 2, 1, "-factors", 1.0, -1.0)
    ops.section("Fiber", 1, "-GJ", 1e12)
    # 3x3 Gaussian fibers, plus net steel at the eight physical centres.
    rule = [(-math.sqrt(0.6), 5 / 9), (0, 8 / 9), (math.sqrt(0.6), 5 / 9)]
    for (x, w), (y, t) in product(rule, repeat=2):
        ops.fiber(x * 225, y * 250, w * t * 225 * 250, 1)
    centres = [(x, y) for y in (-190, 0, 190) for x in (-165, 0, 165) if x or y]
    for x, y in centres:
        ops.fiber(x, y, math.pi * 100, 3)
    ops.element("zeroLengthSection", 1, 1, 2, 1, "-orient", 0, 0, 1, 1, 0, 0)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    ops.load(2, 0, 0, -n * 1000, -mx * 1e6, -my * 1e6, 0)
    solve()
    return {
        f"C{i}": -200000
        * ops.eleResponse(1, "section", "fiber", x, y, 3, "stressStrain")[1]
        for i, (x, y) in enumerate(centres, 1)
    }


def support(reaction, corners, g):
    """Fix the punching cut, apply the top and interior patch loads at their real points.

    The links merely carry the applied loads to the common support. This
    independent equilibrium check does not model soil or a punching failure.
    """
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)
    ops.node(1, 0, 0, -0.212)
    ops.fix(1, 1, 1, 1, 1, 1, 1)
    ops.geomTransf("Linear", 1, 1, 0, 0)
    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)

    def add(tag, x, y, z, force):
        ops.node(tag, x, y, z)
        ops.element("elasticBeamColumn", tag, 1, tag, 1.0, 2.5e7, 1e7, 1.0, 1.0, 1.0, 1)
        ops.load(tag, *force)

    add(2, 0, 0, 0, [-v for v in reaction])
    signs = list(product((-1, 1), repeat=2))
    for tag, (i, j) in enumerate(signs, 3):
        x, y = 0.437 * i / math.sqrt(3), 0.462 * j / math.sqrt(3)
        area = 0.437 * 0.462
        q = sum(
            p * (1 + u * x / 1.2) * (1 + v * y / 1.2) / 4
            for p, (u, v) in zip(corners, signs, strict=True)
        )
        add(
            tag,
            x,
            y,
            -0.5,
            [
                area * reaction[0] / 5.76,
                area * reaction[1] / 5.76,
                area * (q - 12.5 * g),
                0,
                0,
                0,
            ],
        )
    solve()
    ops.reactions()
    return ops.nodeReaction(1)
