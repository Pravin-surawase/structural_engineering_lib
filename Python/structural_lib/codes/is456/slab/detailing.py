# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Reusable provided-bar checks for slab reinforcement regions."""

from __future__ import annotations

import math
from dataclasses import dataclass

from structural_lib.codes.is456.common.supplied_flexure import (
    OppositeLayer,
    check_supplied_layer,
)
from structural_lib.codes.is456.slab.models import SlabContractError
from structural_lib.codes.is456.traceability import clause

__all__ = [
    "DISTRIBUTION_SPACING_SOURCE_REF",
    "ProvidedSlabBars",
    "SlabStripCheck",
    "check_strip",
    "SlabReinforcementRegionResult",
    "check_slab_reinforcement_region",
    "minimum_slab_reinforcement_mm2_per_m",
]

DISTRIBUTION_SPACING_SOURCE_REF = (
    "IS 456:2000 Cl. 26.3.3(b)(2), Amendment 3 (August 2007)"
)


@dataclass(frozen=True)
class ProvidedSlabBars:
    diameter_mm: float
    spacing_mm: float

    def __post_init__(self) -> None:
        for name in ("diameter_mm", "spacing_mm"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SlabContractError(f"{name} must be a real value in mm")
            normalized = float(value)
            if not math.isfinite(normalized) or normalized <= 0.0:
                raise SlabContractError(f"{name} must be finite and positive in mm")
            object.__setattr__(self, name, normalized)

    @property
    def area_mm2_per_m(self) -> float:
        return math.pi * self.diameter_mm**2 / 4.0 * 1000.0 / self.spacing_mm


@dataclass(frozen=True)
class SlabStripCheck:
    """Supplied flexure per metre. Only ductile sections get resistance."""

    tension_face: str
    effective_depth_mm: float
    provided_mm2_per_m: float
    moment_knm_per_m: float
    neutral_axis_mm: float
    limiting_neutral_axis_mm: float
    tension_strain: float
    minimum_tension_strain: float
    steel_stress_n_per_mm2: float
    force_residual_n_per_m: float
    equilibrium_moment_knm_per_m: float
    resistance_knm_per_m: float | None
    strain_passed: bool
    moment_passed: bool | None
    source: str = "IS 456:2000 Cl. 38.1(f), Figs 22-23, Annex G"

    @property
    def is_adequate(self) -> bool:
        return self.strain_passed and self.moment_passed is True


@clause("38.1", "G-1.1")
def check_strip(
    *,
    bars: ProvidedSlabBars,
    moment_knm_per_m: float,
    thickness_mm: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
    effective_depth_mm: float | None = None,
    clear_cover_mm: float | None = None,
) -> SlabStripCheck:
    """Check a periodic tension layer at one signed ULS cut in pure flexure.

    Parameters
    ----------
    bars : ProvidedSlabBars
        Actual diameter and pitch in mm for one tension layer.
    moment_knm_per_m : float
        Nonzero design moment per metre. Positive selects bottom tension.
    thickness_mm : float
        Overall solid slab thickness.
    fck_n_per_mm2, fy_n_per_mm2 : float
        Concrete strength 20–80 and steel grade 250, 415 or 500 in N/mm².
    effective_depth_mm, clear_cover_mm : float, optional
        Supply depth from the compression face to the centroid or clear
        distance from the tension face to this layer, including intervening
        bars. If both are supplied they must agree.

    Returns
    -------
    SlabStripCheck
        Equilibrium, strain and the usable resistance per metre, if available.

    Raises
    ------
    SlabContractError
        Invalid materials, action or layer geometry, or unresolved equilibrium.

    Examples
    --------
    >>> check_strip(bars=ProvidedSlabBars(12, 100), moment_knm_per_m=9.8,
    ...             thickness_mm=150, clear_cover_mm=20, fck_n_per_mm2=20,
    ...             fy_n_per_mm2=500).strain_passed
    False

    Limitations
    -----------
    No compression steel or axial force. Check minimum steel, spacing,
    shear, supports, anchorage, cover and serviceability separately.

    Provenance
    ----------
    IS 456:2000 Cl. 38.1(f), Figs 22–23 and Annex G, using the unrounded
    design stress in the supplied layer.
    """
    return _check_strip_layers(
        bars=bars,
        moment_knm_per_m=moment_knm_per_m,
        thickness_mm=thickness_mm,
        fck_n_per_mm2=fck_n_per_mm2,
        fy_n_per_mm2=fy_n_per_mm2,
        effective_depth_mm=effective_depth_mm,
        clear_cover_mm=clear_cover_mm,
    )


def _check_strip_layers(
    *,
    bars: ProvidedSlabBars,
    moment_knm_per_m: float,
    thickness_mm: float,
    fck_n_per_mm2: float,
    fy_n_per_mm2: float,
    effective_depth_mm: float | None,
    clear_cover_mm: float | None = None,
    opposite: OppositeLayer | None = None,
) -> SlabStripCheck:
    """The owning family establishes any opposite layer at this cut."""
    if not isinstance(bars, ProvidedSlabBars):
        raise SlabContractError("bars must be ProvidedSlabBars")
    for name, value in (
        ("moment_knm_per_m", moment_knm_per_m),
        ("thickness_mm", thickness_mm),
        ("fck_n_per_mm2", fck_n_per_mm2),
        ("fy_n_per_mm2", fy_n_per_mm2),
        ("effective_depth_mm", effective_depth_mm),
        ("clear_cover_mm", clear_cover_mm),
    ):
        if value is None and name in ("effective_depth_mm", "clear_cover_mm"):
            continue
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise SlabContractError(f"{name} must be a finite number")
    if not 20 <= fck_n_per_mm2 <= 80 or not any(
        abs(fy_n_per_mm2 - grade) < 0.5 for grade in (250, 415, 500)
    ):
        raise SlabContractError("expected fck 20–80 and fy 250, 415 or 500 N/mm2")
    if moment_knm_per_m == 0.0:
        raise SlabContractError(
            "supply a nonzero signed design moment for the tension face"
        )
    radius = bars.diameter_mm / 2
    d = effective_depth_mm
    if clear_cover_mm is not None:
        placed = thickness_mm - clear_cover_mm - radius
        if d is not None and not math.isclose(d, placed, rel_tol=0, abs_tol=1e-8):
            raise SlabContractError(
                "effective depth conflicts with supplied layer position"
            )
        d = placed
    if (
        d is None
        or not radius < d < thickness_mm - radius
        or bars.spacing_mm < bars.diameter_mm
    ):
        raise SlabContractError(
            "supply a non-overlapping layer with its centroid inside the slab"
        )
    area = bars.area_mm2_per_m
    if not math.isfinite(area) or area <= 0.0:
        raise SlabContractError("supplied strip area must be finite and positive")
    try:
        layer = check_supplied_layer(
            width_mm=1000.0,
            d_mm=d,
            area_mm2=area,
            opposite=opposite,
            moment_kn_m=moment_knm_per_m,
            fck_n_per_mm2=fck_n_per_mm2,
            fy_n_per_mm2=fy_n_per_mm2,
        )
    except ValueError as exc:
        raise SlabContractError(str(exc)) from exc
    return SlabStripCheck(
        tension_face="bottom" if moment_knm_per_m > 0 else "top",
        effective_depth_mm=d,
        provided_mm2_per_m=area,
        moment_knm_per_m=moment_knm_per_m,
        neutral_axis_mm=layer.neutral_axis_mm,
        limiting_neutral_axis_mm=layer.limiting_neutral_axis_mm,
        tension_strain=layer.tension_strain,
        minimum_tension_strain=layer.minimum_tension_strain,
        steel_stress_n_per_mm2=layer.steel_stress_n_per_mm2,
        force_residual_n_per_m=layer.force_residual_n,
        equilibrium_moment_knm_per_m=layer.equilibrium_moment_kn_m,
        resistance_knm_per_m=layer.resistance_kn_m,
        strain_passed=layer.strain_passed,
        moment_passed=layer.moment_passed,
        source=(
            "IS 456:2000 Cl. 38.1(f), Figs 21-23, Annex G-1.2"
            if opposite is not None
            else SlabStripCheck.source
        ),
    )


def minimum_slab_reinforcement_mm2_per_m(
    *, overall_depth_mm: float, fy_n_per_mm2: float
) -> float:
    if abs(fy_n_per_mm2 - 250.0) < 0.5:
        ratio = 0.0015
    elif any(abs(fy_n_per_mm2 - grade) < 0.5 for grade in (415.0, 500.0)):
        ratio = 0.0012
    else:
        raise SlabContractError("fy_n_per_mm2 must be 250, 415, or 500")
    return ratio * 1000.0 * overall_depth_mm


@dataclass(frozen=True)
class SlabReinforcementRegionResult:
    region_id: str
    required_for_moment_mm2_per_m: float | None
    minimum_required_mm2_per_m: float
    governing_required_mm2_per_m: float | None
    provided_mm2_per_m: float
    maximum_diameter_mm: float
    maximum_spacing_mm: float
    area_passed: bool
    diameter_passed: bool
    spacing_passed: bool
    supplied_flexure: SlabStripCheck | None = None

    @property
    def is_adequate(self) -> bool:
        return (
            self.area_passed
            and self.diameter_passed
            and self.spacing_passed
            and (self.supplied_flexure is None or self.supplied_flexure.is_adequate)
        )


def _maximum_slab_bar_diameter_mm(overall_depth_mm: float) -> float:
    """IS 456 Cl. 26.5.2.2 for all provided slab reinforcement."""
    return overall_depth_mm / 8.0


def check_slab_reinforcement_region(
    *,
    region_id: str,
    required_for_moment_mm2_per_m: float | None,
    bars: ProvidedSlabBars,
    overall_depth_mm: float,
    effective_depth_mm: float,
    fy_n_per_mm2: float,
    distribution_only: bool = False,
    moment_knm_per_m: float | None = None,
    fck_n_per_mm2: float | None = None,
) -> SlabReinforcementRegionResult:
    """Apply detailing checks and, for an active moment, verify the placed layer.

    Without moment and concrete strength this is only a detailing comparison,
    used also for distribution steel and the separate service-only route.
    """
    if (moment_knm_per_m is None) != (fck_n_per_mm2 is None):
        raise SlabContractError("supply both moment and concrete strength for flexure")
    supplied = None
    if (
        moment_knm_per_m is not None
        and moment_knm_per_m != 0
        and fck_n_per_mm2 is not None
    ):
        if distribution_only:
            raise SlabContractError("distribution steel cannot carry a design moment")
        supplied = check_strip(
            bars=bars,
            moment_knm_per_m=moment_knm_per_m,
            thickness_mm=overall_depth_mm,
            effective_depth_mm=effective_depth_mm,
            fck_n_per_mm2=fck_n_per_mm2,
            fy_n_per_mm2=fy_n_per_mm2,
        )
    if not region_id.strip():
        raise SlabContractError("region_id must be non-blank")
    if (
        required_for_moment_mm2_per_m is not None
        and required_for_moment_mm2_per_m < 0.0
    ):
        raise SlabContractError("required_for_moment_mm2_per_m cannot be negative")
    minimum = minimum_slab_reinforcement_mm2_per_m(
        overall_depth_mm=overall_depth_mm, fy_n_per_mm2=fy_n_per_mm2
    )
    # No admissible sizing solution must never be reported as minimum-only.
    required = (
        max(required_for_moment_mm2_per_m, minimum)
        if required_for_moment_mm2_per_m is not None
        else None
    )
    maximum_diameter = _maximum_slab_bar_diameter_mm(overall_depth_mm)
    maximum_spacing = min(
        5.0 * effective_depth_mm if distribution_only else 3.0 * effective_depth_mm,
        300.0,
    )
    provided = bars.area_mm2_per_m
    return SlabReinforcementRegionResult(
        region_id=region_id,
        supplied_flexure=supplied,
        required_for_moment_mm2_per_m=required_for_moment_mm2_per_m,
        minimum_required_mm2_per_m=minimum,
        governing_required_mm2_per_m=required,
        provided_mm2_per_m=provided,
        maximum_diameter_mm=maximum_diameter,
        maximum_spacing_mm=maximum_spacing,
        area_passed=required is not None and provided >= required,
        diameter_passed=bars.diameter_mm <= maximum_diameter,
        spacing_passed=bars.spacing_mm <= maximum_spacing,
    )
