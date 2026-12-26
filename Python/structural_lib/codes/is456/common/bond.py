# SPDX-License-Identifier: MIT
"""IS 456:2000 Cl. 26.2.1, 26.2.2 and 26.2.5.1, lengths in mm.

Each caller establishes the stress, actual shape, restraint and whether
a lap is admissible. A scalar length cannot establish any of these.
"""

from __future__ import annotations

MAX_LAP_DIAMETER_MM = 32.0  # Amendment 3, Cl. 26.2.5.1(a)
COMPRESSION_BOND_FACTOR = 1.25
# Cl. 26.2.1.1. Store the plain row directly so an exact M30 lap cannot
# grow a millimetre when recovering 1.5 from a deformed-bar approximation.
PLAIN_BOND_NMM2: dict[float, float] = {20: 1.2, 25: 1.4, 30: 1.5, 35: 1.7, 40: 1.9}


def tension_bond_nmm2(
    plain_nmm2: float, *, deformed: bool, epoxy: bool = False
) -> float:
    """The tabulated row times 1.6 is exact to two decimal places."""
    if not deformed:
        return plain_nmm2
    deformed_bond = round(plain_nmm2 * 1.6, 2)
    return 0.8 * deformed_bond if epoxy else deformed_bond  # Amendment 6


def tension_bend_credit_mm(diameter_mm: float, total_degrees: int) -> float:
    """Equivalent anchorage of a verified tension bend or standard U-hook."""
    return min(16, 4 * (total_degrees // 45)) * diameter_mm


def straight_lap_mm(
    diameter_mm: float,
    development_mm: float,
    *,
    compression: bool,
    direct_tension: bool = False,
    tension_factor: float = 1.0,
) -> float:
    """Required overlap for a straight pair at the applicable bond stress."""
    if compression:
        return max(development_mm, 24 * diameter_mm)
    tension = (2 if direct_tension else 1) * development_mm
    return max(200.0, 15 * diameter_mm, tension_factor * max(tension, 30 * diameter_mm))


def compression_contact_lap_mm(diameter_mm: float, tension_ld_mm: float) -> float:
    """Column contact-pair profile. Increase Ld before imposing the floor."""
    return straight_lap_mm(
        diameter_mm, 1.1 * (tension_ld_mm / COMPRESSION_BOND_FACTOR), compression=True
    )
