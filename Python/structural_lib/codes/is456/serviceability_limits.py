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
