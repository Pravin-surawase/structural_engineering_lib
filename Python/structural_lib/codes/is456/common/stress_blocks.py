"""IS 456 rectangular stress-block force and moment helpers.

Pure functions --- no I/O, no side effects. All units in N and mm.
Uses named constants from :mod:`.constants` (never magic numbers).

References:
    IS 456:2000 Cl. 38.1, Annex G (G-2.2)
    SP:16:1980 Charts 1--26
"""

from __future__ import annotations

import math

from structural_lib.codes.is456.common.constants import (
    ES_STEEL_MPA,
    FLANGE_STRESS_FACTOR,
    STRESS_BLOCK_DEPTH,
    STRESS_BLOCK_FACTOR,
    STRESS_RATIO,
)
from structural_lib.codes.is456.traceability import clause


@clause("38.1", "G-1.1")
def calculate_ast_from_rectangular_stress_block(
    *,
    b_mm: float,
    d_mm: float,
    factored_moment_knm: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
) -> tuple[float, float]:
    """Solve the exact rectangular stress-block equilibrium equation.

    The smaller physical root is returned as ``(Ast_mm2, xu_mm)``.  Each
    caller remains responsible for checking the applicable limiting neutral
    axis depth before using this helper.

    Raises:
        ValueError: If the factored moment lies outside the rectangular
            stress-block domain.

    References:
        IS 456:2000 Cl. 38.1 and Annex G-1.1
    """
    moment_nmm = abs(factored_moment_knm) * 1_000_000.0
    normalized_moment = moment_nmm / (fck_n_per_mm2 * b_mm * d_mm * d_mm)
    discriminant = (
        1.0 - (4.0 * STRESS_BLOCK_DEPTH / STRESS_BLOCK_FACTOR) * normalized_moment
    )
    if discriminant < 0.0:
        raise ValueError(
            "factored moment is outside the rectangular stress-block domain"
        )

    xu_over_d = (1.0 - math.sqrt(discriminant)) / (2.0 * STRESS_BLOCK_DEPTH)
    neutral_axis_depth_mm = xu_over_d * d_mm
    ast_required_mm2 = (
        STRESS_BLOCK_FACTOR * fck_n_per_mm2 * b_mm * neutral_axis_depth_mm
    ) / (STRESS_RATIO * fy_n_per_mm2)
    return ast_required_mm2, neutral_axis_depth_mm


def concrete_compressive_force(fck: float, b: float, xu: float) -> float:
    """Resultant compressive force in the concrete stress block.

    Cu = 0.36 * fck * b * xu  (IS 456 Cl. 38.1)

    Args:
        fck: Characteristic compressive strength of concrete (N/mm2).
        b: Width of the compression face (mm).
        xu: Depth of the neutral axis from the extreme compression fibre (mm).

    Returns:
        Compressive force (N).
    """
    return STRESS_BLOCK_FACTOR * fck * b * xu


def concrete_moment_capacity(
    fck: float,
    b: float,
    xu: float,
    d: float,
) -> float:
    """Moment of resistance of the concrete stress block about the tension steel.

    Mu = 0.36 * fck * b * xu * (d - 0.42 * xu)  (IS 456 Cl. 38.1)

    Args:
        fck: Characteristic compressive strength of concrete (N/mm2).
        b: Width of the compression face (mm).
        xu: Depth of the neutral axis (mm).
        d: Effective depth to the tension steel centroid (mm).

    Returns:
        Moment capacity (N*mm).
    """
    return STRESS_BLOCK_FACTOR * fck * b * xu * (d - STRESS_BLOCK_DEPTH * xu)


def flange_compressive_force(
    fck: float,
    bf: float,
    bw: float,
    yf: float,
) -> float:
    """Compressive force in the flange overhang of a T- or L-beam.

    Cf = 0.45 * fck * (bf - bw) * yf  (IS 456 Annex G, G-2.2)

    Args:
        fck: Characteristic compressive strength of concrete (N/mm2).
        bf: Effective flange width (mm).
        bw: Web width (mm).
        yf: Effective depth of flange stress block (mm).

    Returns:
        Flange compressive force (N).
    """
    return FLANGE_STRESS_FACTOR * fck * (bf - bw) * yf


def beam_concrete_block(
    bw: float, bf: float, df: float, d: float, xu: float, fck: float
) -> tuple[float, float]:
    """Annex G force (N) and moment (N mm) about the tension centroid.

    Use the same block at the solved depth in sizing and supplied checks.
    For rectangular compression pass bf=bw. The G-2.3 cutoff belongs to
    the full flange branch. Never interpolate across the rounded jump.
    """
    if bf == bw or xu <= df:
        force = concrete_compressive_force(fck, bf, xu)
        return force, force * (d - STRESS_BLOCK_DEPTH * xu)
    yf = df if xu >= df / 0.43 else 0.15 * xu + 0.65 * df
    web = concrete_compressive_force(fck, bw, xu)
    flange = flange_compressive_force(fck, bf, bw, yf)
    return web + flange, web * (d - STRESS_BLOCK_DEPTH * xu) + flange * (d - yf / 2)


def steel_stress_from_strain(strain: float, fy: float) -> float:
    """Compute design steel stress from strain per IS 456 Fig. 23.

    Uses a bilinear stress-strain model for cold-worked deformed bars
    (Fe 415 / Fe 500). The design yield stress is ``0.87 * fy`` (i.e.
    ``fy / gamma_s`` with ``gamma_s = 1.15`` already applied).

    The bilinear model:
    - Elastic region: ``f_s = E_s × |strain|`` for ``|strain| <= 0.87*fy / E_s``
    - Yield plateau:  ``f_s = 0.87 * fy``      for ``|strain| > 0.87*fy / E_s``

    Returns stress with the same sign as the input strain (positive for
    compression, negative for tension).

    Args:
        strain: Steel strain (dimensionless). Positive = compression.
        fy: Characteristic yield strength of steel (N/mm²).

    Returns:
        Design steel stress (N/mm²), with sign matching input strain.

    Raises:
        ValueError: If fy is not positive or inputs are not finite.

    References:
        IS 456:2000 Fig. 23
        SP:16:1980 Table F
    """
    if fy <= 0:
        raise ValueError(f"fy must be positive, got {fy}")
    if not math.isfinite(strain):
        raise ValueError(f"strain must be finite, got {strain}")
    if not math.isfinite(fy):
        raise ValueError(f"fy must be finite, got {fy}")

    # IS 456 Fig. 23: design yield stress = 0.87 * fy
    f_yd = STRESS_RATIO * fy

    # IS 456 Fig. 23: yield strain = f_yd / E_s
    eps_yd = f_yd / ES_STEEL_MPA

    abs_strain = abs(strain)

    # IS 456 Fig. 23: bilinear — elastic up to yield, then constant
    if abs_strain <= eps_yd:
        stress_mag = ES_STEEL_MPA * abs_strain
    else:
        stress_mag = f_yd

    # Return with sign matching input strain
    if strain < 0.0:
        return -stress_mag
    return stress_mag


# ---------------------------------------------------------------------------
# 5-point stress-strain curve --- IS 456 Fig. 23 / SP:16 Table F
# ---------------------------------------------------------------------------

# Inelastic strain at each of the 5 stress levels (dimensionless)
_INELASTIC_STRAINS: tuple[float, ...] = (0.0, 0.0001, 0.0003, 0.0007, 0.0020)

# Stress as a fraction of design yield stress (0.87*fy) at each level
_STRESS_RATIOS_5PT: tuple[float, ...] = (0.80, 0.85, 0.90, 0.95, 1.00)


@clause("Fig. 23")
def steel_stress_from_strain_5point(strain: float, fy: float) -> float:
    """Legacy five-point/.87fy compatibility curve; retained without numeric changes.

    Unlike the bilinear model in :func:`steel_stress_from_strain`, this uses
    a five-point piecewise-linear approximation. The source Fig23A and
    SP16 Table A have six salient points, including .975. Supported column
    analysis now uses ``section_materials.section_steel_stress`` instead.

    The five points define stress as fractions of the design yield stress
    ``f_yd = 0.87 * fy``, with corresponding total strains computed as::

        total_strain = inelastic_strain + stress / E_s

    Below Point 1 the response is purely elastic.  Between points the stress
    is linearly interpolated.  Above Point 5 it is constant at ``f_yd``.

    Args:
        strain: Steel strain (dimensionless).  Positive = compression,
                negative = tension.
        fy: Characteristic yield strength of steel (N/mm²).  E.g. 415, 500.

    Returns:
        Design steel stress (N/mm²), with sign matching input strain.

    Raises:
        ValueError: If fy is not positive or inputs are not finite.

    References:
        IS 456:2000 Fig. 23
        SP:16:1980 Table A (six source points; this helper is a legacy approximation)
    """
    if fy <= 0:
        raise ValueError(f"fy must be positive, got {fy}")
    if not math.isfinite(strain):
        raise ValueError(f"strain must be finite, got {strain}")
    if not math.isfinite(fy):
        raise ValueError(f"fy must be finite, got {fy}")

    if strain == 0.0:
        return 0.0

    abs_strain = abs(strain)

    # IS 456 Fig. 23: design yield stress = 0.87 * fy
    f_yd = STRESS_RATIO * fy

    # Build the 5-point total-strain / stress pairs
    # IS 456 Fig. 23: total_strain_i = inelastic_strain_i + stress_i / E_s
    stresses = tuple(r * f_yd for r in _STRESS_RATIOS_5PT)
    total_strains = tuple(
        eps_in + f_s / ES_STEEL_MPA
        for eps_in, f_s in zip(_INELASTIC_STRAINS, stresses, strict=True)
    )

    # Below Point 1: purely elastic
    if abs_strain <= total_strains[0]:
        stress_mag = ES_STEEL_MPA * abs_strain
    # Above Point 5: yield plateau at f_yd
    elif abs_strain >= total_strains[-1]:
        stress_mag = f_yd
    else:
        # Linear interpolation between the bounding points
        stress_mag = f_yd  # fallback (should never be used)
        for i in range(len(total_strains) - 1):
            if total_strains[i] < abs_strain <= total_strains[i + 1]:
                # IS 456 Fig. 23: linear interpolation between points i and i+1
                t = (abs_strain - total_strains[i]) / (
                    total_strains[i + 1] - total_strains[i]
                )
                stress_mag = stresses[i] + t * (stresses[i + 1] - stresses[i])
                break

    # Return with sign matching input strain
    if strain < 0.0:
        return -stress_mag
    return stress_mag
