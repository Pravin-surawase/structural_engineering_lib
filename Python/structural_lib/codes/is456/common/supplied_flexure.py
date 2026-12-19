# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Pravin Surawase
"""One supplied tension layer in rectangular pure bending, IS 456 Cl. 38.1."""

from __future__ import annotations

import math
from dataclasses import dataclass

from structural_lib.codes.is456.section_materials import (
    ELASTIC_MODULUS_N_PER_MM2,
    ULTIMATE_CONCRETE_STRAIN,
    section_steel_stress,
)


@dataclass(frozen=True)
class SuppliedLayerResistance:
    """Resistance over the requested design width. No compression steel credit."""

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


def check_supplied_layer(
    *,
    width_mm: float,
    d_mm: float,
    area_mm2: float,
    moment_kn_m: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
) -> SuppliedLayerResistance:
    """Balance forces for the actual area. The caller validates geometry and grades."""
    compression_per_mm = 0.36 * fck_n_per_mm2 * width_mm
    low, high = 0.0, d_mm
    for _ in range(64):
        x = (low + high) / 2.0
        strain = ULTIMATE_CONCRETE_STRAIN * (d_mm - x) / x
        stress = section_steel_stress(strain, fy_n_per_mm2)
        residual = compression_per_mm * x - area_mm2 * stress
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
        moment_passed=abs(moment_kn_m) <= moment if strain_passed else None,
    )
