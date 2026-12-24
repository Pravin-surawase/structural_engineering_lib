"""Signed IS 456 Fig. 21/23 design stresses in N/mm², compression positive.

The material curve gives stress at a prescribed strain. The section solver
must separately check the admissible strain plane and equilibrium.
"""

from __future__ import annotations

import math
from functools import lru_cache

from structural_lib.codes.is456._validation import require_finite_real, require_range
from structural_lib.codes.is456.common.constants import (
    EPSILON_C0,
    EPSILON_CU,
    ES_STEEL_MPA,
)
from structural_lib.core.constants import GAMMA_C, GAMMA_S

ELASTIC_MODULUS_N_PER_MM2 = ES_STEEL_MPA
ULTIMATE_CONCRETE_STRAIN = EPSILON_CU
CONCRETE_PEAK_FACTOR = 0.67 / GAMMA_C

# Fig. 23A stress fractions and plastic strain offsets. The final offset
# is the proof strain. The Fe250 family has a definite yield point instead.
_DEFORMED_POINTS = (
    (0.8, 0.0),
    (0.85, 0.0001),
    (0.9, 0.0003),
    (0.95, 0.0007),
    (0.975, 0.001),
    (1.0, 0.002),
)


def is_fe250(fy: float) -> bool:
    """Maintained nominal grade band, applied after checking the steel domain."""
    return abs(fy - 250) < 0.5


@lru_cache(maxsize=32)
def _steel_points(fy: float) -> tuple[tuple[float, float], ...]:
    """Reuse immutable (total strain, design stress) knots across section iterations."""
    strength = fy / GAMMA_S
    if is_fe250(fy):
        return ((strength / ES_STEEL_MPA, strength),)
    return tuple(
        (fraction * strength / ES_STEEL_MPA + offset, fraction * strength)
        for fraction, offset in _DEFORMED_POINTS
    )


def steel_plateau_strain(fy: float) -> float:
    """Magnitude at which the representative Fig. 23 curve first reaches fy/γs."""
    return _steel_points(require_range("fy", fy, minimum=250.0, maximum=550.0))[-1][0]


def minimum_flexural_tension_strain(fy: float) -> float:
    """Cl. 38.1(f) limiting tensile strain magnitude at failure, including Fe250."""
    strength = require_range("fy", fy, minimum=250.0, maximum=550.0)
    return 0.002 + strength / (GAMMA_S * ES_STEEL_MPA)


def flexural_strain_limit(d_mm: float, fy: float) -> tuple[float, float]:
    """Return minimum tension strain and corresponding neutral axis in mm.

    Use the extreme tension depth for placed bars. One ideal layer has
    coincident centroid and extreme depths.
    """
    minimum = minimum_flexural_tension_strain(fy)
    return minimum, d_mm * ULTIMATE_CONCRETE_STRAIN / (
        ULTIMATE_CONCRETE_STRAIN + minimum
    )


def section_steel_stress(strain: float, fy_n_per_mm2: float) -> float:
    """Fig. 23 signed stress at 200 GPa for the supported representative families."""
    strain = require_finite_real("strain", strain)
    fy = require_range("fy", fy_n_per_mm2, minimum=250.0, maximum=550.0)
    points = _steel_points(fy)
    magnitude = abs(strain)
    if len(points) == 1:
        return math.copysign(min(magnitude * ES_STEEL_MPA, points[0][1]), strain)
    previous_strain = previous_stress = 0.0
    for point_strain, point_stress in points:
        if magnitude <= point_strain:
            stress = previous_stress + (point_stress - previous_stress) * (
                magnitude - previous_strain
            ) / (point_strain - previous_strain)
            return math.copysign(stress, strain)
        previous_strain, previous_stress = point_strain, point_stress
    return math.copysign(points[-1][1], strain)


def section_concrete_stress(strain: float, fck_n_per_mm2: float) -> float:
    """Fig. 21 parabola to 0.002, then plateau. Tensile concrete carries no force."""
    strain = require_finite_real("strain", strain)
    fck = require_range("fck", fck_n_per_mm2, minimum=15.0, maximum=80.0)
    if strain <= 0:
        return 0.0
    if strain >= EPSILON_C0:
        return CONCRETE_PEAK_FACTOR * fck
    ratio = strain / EPSILON_C0
    return CONCRETE_PEAK_FACTOR * fck * (2 * ratio - ratio * ratio)
