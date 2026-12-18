# SPDX-License-Identifier: MIT
"""Bounded IS 456:2000 beam service profile, Cl 35.3.2 and Annex F."""


def crack_ceiling_mm(exposure: str, harmful: bool) -> float:
    """Library exposure mapping for the reviewed beam profile."""
    if exposure in ("VERY_SEVERE", "EXTREME"):
        return 0.1
    if exposure in ("MODERATE", "SEVERE") or harmful:
        return 0.2
    if exposure != "MILD":
        raise ValueError("Unknown crack exposure class")
    return 0.3


def elastic_surface_strain(
    stress: float, modulus: float, height: float, depth: float, neutral_axis: float
) -> float:
    """Unmodified elastic surface strain given 0 < x < d < h."""
    return stress / modulus * (height - neutral_axis) / (depth - neutral_axis)


def annex_f_stress_limit_mpa(fy_nmm2: float) -> float:
    """Steel stress corresponding to the Annex F strain bound."""
    return 0.8 * fy_nmm2


def annex_f_stress_exceeded(stress: float, fy_nmm2: float) -> str:
    """Give the measured stress and its bound in transport-safe units."""
    return (
        f"Annex F service steel stress {stress:g} MPa exceeds the "
        f"0.8 fy limit of {annex_f_stress_limit_mpa(fy_nmm2):g} MPa."
    )
