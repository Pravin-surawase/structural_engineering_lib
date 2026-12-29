# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Clause 29.1-29.3.1 geometry for simply supported deep beams."""

from __future__ import annotations

from dataclasses import dataclass

from structural_lib.codes.is456.deep_beam.models import (
    DeepBeamContractError,
    DeepBeamGeometry,
    DeepBeamLeverArmCase,
)
from structural_lib.codes.is456.traceability import clause

__all__ = [
    "DeepBeamGeometryResult",
    "resolve_simply_supported_deep_beam_geometry",
]


_SOURCE_REFS = (
    "IS 456:2000 Cl. 29.1-29.3.1",
    "IS456-2000-A6",
)


@dataclass(frozen=True)
class DeepBeamGeometryResult:
    """Resolved effective span, classification, lever arm, and tie zone."""

    input: DeepBeamGeometry
    centre_to_centre_span_component_mm: float
    clear_span_component_mm: float
    effective_span_mm: float
    effective_span_to_depth_ratio: float
    lever_arm_case: DeepBeamLeverArmCase
    lever_arm_mm: float
    positive_reinforcement_zone_depth_mm: float
    source_refs: tuple[str, ...]


@clause("29.1", "29.2", "29.3.1")
def resolve_simply_supported_deep_beam_geometry(
    geometry: DeepBeamGeometry,
) -> DeepBeamGeometryResult:
    """Resolve the sole supported Clause 29 simply supported geometry."""
    if not isinstance(geometry, DeepBeamGeometry):
        raise DeepBeamContractError("geometry must be a DeepBeamGeometry")

    centre_component = geometry.centre_to_centre_span_mm
    # Apply 115% as a rational factor. 1.15 * 2600 rounds below 2990,
    # otherwise admitting an exact span/depth of two.
    clear_component = 23 * geometry.clear_span_mm / 20
    effective_span = min(centre_component, clear_component)
    ratio = effective_span / geometry.overall_depth_mm
    if effective_span >= 2 * geometry.overall_depth_mm:
        raise DeepBeamContractError(
            "effective_span_mm / overall_depth_mm must be less than 2.0 "
            "for the simply supported Clause 29 route"
        )

    if effective_span < geometry.overall_depth_mm:
        lever_arm_case = DeepBeamLeverArmCase.RATIO_BELOW_ONE
        lever_arm_mm = 3 * effective_span / 5
    else:
        lever_arm_case = DeepBeamLeverArmCase.RATIO_ONE_TO_TWO
        lever_arm_mm = (effective_span + 2 * geometry.overall_depth_mm) / 5

    reinforcement_zone_depth = (5 * geometry.overall_depth_mm - effective_span) / 20
    return DeepBeamGeometryResult(
        input=geometry,
        centre_to_centre_span_component_mm=centre_component,
        clear_span_component_mm=clear_component,
        effective_span_mm=effective_span,
        effective_span_to_depth_ratio=ratio,
        lever_arm_case=lever_arm_case,
        lever_arm_mm=lever_arm_mm,
        positive_reinforcement_zone_depth_mm=reinforcement_zone_depth,
        source_refs=_SOURCE_REFS
        + (
            geometry.geometry_basis_reference,
            geometry.bearing_nodal_zone_reference,
        ),
    )
