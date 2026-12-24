# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Pravin Surawase
"""Supplied steel in rectangular pure bending, IS 456 Cl. 38.1."""

from __future__ import annotations

import math
from dataclasses import dataclass

from structural_lib.codes.is456.section_materials import (
    ELASTIC_MODULUS_N_PER_MM2,
    ULTIMATE_CONCRETE_STRAIN,
    section_concrete_stress,
    section_steel_stress,
)
from structural_lib.core.validation import (
    require_finite_real,
    require_positive_real,
    validate_materials,
)


@dataclass(frozen=True)
class SuppliedLayerResistance:
    """Resistance over the requested design width for the admitted layers."""

    neutral_axis_mm: float
    limiting_neutral_axis_mm: float
    tension_strain: float
    minimum_tension_strain: float
    steel_stress_n_per_mm2: float
    force_residual_n: float
    equilibrium_moment_kn_m: float
    resistance_kn_m: float | None
    strain_passed: bool
    moment_passed: bool | None


@dataclass(frozen=True)
class OppositeLayer:
    """Developed opposite steel, measured from the compression face."""

    area_mm2: float
    depth_mm: float

    def response(
        self, x_mm: float, fck: float, fy: float
    ) -> tuple[float, float, float, float]:
        """Signed strain, steel and displaced concrete stresses, net force (N)."""
        strain = ULTIMATE_CONCRETE_STRAIN * (1.0 - self.depth_mm / x_mm)
        steel = section_steel_stress(strain, fy)
        concrete = section_concrete_stress(strain, fck)
        return strain, steel, concrete, self.area_mm2 * (steel - concrete)


def check_supplied_layer(
    *,
    width_mm: float,
    d_mm: float,
    area_mm2: float,
    moment_kn_m: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
    opposite: OppositeLayer | None = None,
) -> SuppliedLayerResistance:
    """Balance supplied steel over one width using the signed demand in kN·m.

    Callers establish face, overall depth, development and area limits.
    """
    require_positive_real(width_mm, "width_mm")
    require_positive_real(d_mm, "d_mm")
    require_positive_real(area_mm2, "area_mm2")
    require_finite_real(moment_kn_m, "moment_kn_m")
    errors = validate_materials(fck_n_per_mm2, fy_n_per_mm2)
    if errors:
        raise ValueError(errors[0].message)
    if opposite is not None:
        require_positive_real(opposite.area_mm2, "opposite.area_mm2")
        if require_positive_real(opposite.depth_mm, "opposite.depth_mm") >= d_mm:
            raise ValueError("invalid opposite-layer position or area")
    compression_per_mm = 0.36 * fck_n_per_mm2 * width_mm
    low, high = 0.0, d_mm
    for _ in range(64):
        x = (low + high) / 2.0
        strain = ULTIMATE_CONCRETE_STRAIN * (d_mm - x) / x
        stress = section_steel_stress(strain, fy_n_per_mm2)
        # Net steel can be tensile when the neutral axis is above this row.
        opposite_force = (
            opposite.response(x, fck_n_per_mm2, fy_n_per_mm2)[3]
            if opposite is not None
            else 0.0
        )
        residual = compression_per_mm * x + opposite_force - area_mm2 * stress
        if abs(residual) <= 1e-12 * compression_per_mm * x:
            break
        if residual > 0.0:
            high = x
        else:
            low = x
    else:
        raise ValueError("supplied layer did not reach force equilibrium")
    # The sizing formula rounds 1/1.15 to 0.87. Use the unrounded material
    # law for equilibrium and the limiting tensile strain at failure.
    minimum = 0.002 + fy_n_per_mm2 / (1.15 * ELASTIC_MODULUS_N_PER_MM2)
    x_limit = d_mm * ULTIMATE_CONCRETE_STRAIN / (ULTIMATE_CONCRETE_STRAIN + minimum)
    strain_passed = strain >= minimum or math.isclose(strain, minimum, rel_tol=3e-12)
    moment = area_mm2 * stress * (d_mm - 0.42 * x) / 1e6
    if opposite is not None:
        moment += opposite_force * (0.42 * x - opposite.depth_mm) / 1e6
    # Bisection stops on a relative force residual. Resolve equality at
    # that precision, without rounding moment or crediting a fixed kN·m allowance.
    demand = abs(moment_kn_m)
    moment_ok = demand <= moment or math.isclose(demand, moment, rel_tol=1e-12)
    return SuppliedLayerResistance(
        neutral_axis_mm=x,
        limiting_neutral_axis_mm=x_limit,
        tension_strain=strain,
        minimum_tension_strain=minimum,
        steel_stress_n_per_mm2=stress,
        force_residual_n=residual,
        equilibrium_moment_kn_m=moment,
        resistance_kn_m=moment if strain_passed else None,
        strain_passed=strain_passed,
        moment_passed=moment_ok if strain_passed else None,
    )
