# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Explicit span/depth serviceability boundary for supported solid slabs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from numbers import Real

from structural_lib.codes.is456.slab.models import SlabContractError
from structural_lib.codes.is456.traceability import clause

__all__ = [
    "SlabServiceabilityInput",
    "SlabServiceabilityResult",
    "SlabServiceabilityStatus",
    "check_slab_span_depth_serviceability",
]


@dataclass(frozen=True)
class _StripProfile:
    """Simple supports, prismatic UDL and constant shrinkage curvature, mm down."""

    bending_mm: float
    shrinkage_mm: float
    seats_mm: tuple[float, float]

    def since(self, earlier: _StripProfile) -> _StripProfile:
        # Subtract fields at the same material station before finding the peak.
        return _StripProfile(
            self.bending_mm - earlier.bending_mm,
            self.shrinkage_mm - earlier.shrinkage_mm,
            (
                self.seats_mm[0] - earlier.seats_mm[0],
                self.seats_mm[1] - earlier.seats_mm[1],
            ),
        )

    def extrema(self, span_mm: float) -> dict[str, float]:
        """Extrema from the as-cast line and peak relative to the moving chord."""
        left, right = self.seats_mm
        if min(self.bending_mm, self.shrinkage_mm, left, right) < 0:
            raise ValueError("Reversal requires a separate displacement history.")
        # t=x/L. Normalize the quartic UDL and parabolic shrinkage fields
        # to unit midspan sag. The chord is affine, so slope is nonincreasing.
        a, b = 3.2 * self.bending_mm, 4 * self.shrinkage_mm
        tilt = right - left
        chord = self.bending_mm + self.shrinkage_mm
        mid = chord + (left + right) / 2
        if tilt == 0:
            t, peak = 0.5, mid
        elif abs(tilt) >= a + b:
            t, peak = (1.0, right) if tilt > 0 else (0.0, left)
        else:
            lo, hi = 0.0, 1.0
            for _ in range(55):
                t = (lo + hi) / 2
                slope = tilt + a * (1 - 6 * t * t + 4 * t**3) + b * (1 - 2 * t)
                if slope > 0:
                    lo = t
                else:
                    hi = t
            peak = left + t * (tilt + a * (1 - 2 * t * t + t**3) + b * (1 - t))
        return {
            "bending_midspan_mm": self.bending_mm,
            "shrinkage_midspan_mm": self.shrinkage_mm,
            "left_support_mm": left,
            "right_support_mm": right,
            "chord_peak_mm": chord,
            "midspan_mm": mid,
            "peak_mm": peak,
            "station_mm": t * span_mm,
            "minimum_mm": min(left, right),
        }


def _basic_span_depth_limit(base: float, span_mm: float) -> float:
    """Cl. 23.2.1(a,b) for library-owned non-cantilever basic limits only."""
    return base * min(1.0, 10000.0 / span_mm)


class SlabServiceabilityStatus(StrEnum):
    SATISFIED_WITH_REVIEWED_LIMIT = "satisfied_with_reviewed_limit"
    LIMIT_EXCEEDED = "limit_exceeded"
    HELD_REQUIRES_CURRENT_REVIEWED_EVIDENCE = "held_requires_current_reviewed_evidence"


def _positive(value: float, name: str, unit: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise SlabContractError(f"{name} must be a real value in {unit}")
    normalized = float(value)
    if not math.isfinite(normalized) or normalized <= 0.0:
        raise SlabContractError(f"{name} must be finite and positive in {unit}")
    return normalized


@dataclass(frozen=True)
class SlabServiceabilityInput:
    effective_span_mm: float
    effective_depth_mm: float
    reviewed_base_span_depth_limit: float
    reviewed_aggregate_modification_factor: float
    limit_source_reference: str
    limit_source_is_approved: bool
    qualified_acceptance_reference: str
    qualified_acceptance_acknowledged: bool

    def __post_init__(self) -> None:
        for name, unit in (
            ("effective_span_mm", "mm"),
            ("effective_depth_mm", "mm"),
            ("reviewed_base_span_depth_limit", "ratio"),
            ("reviewed_aggregate_modification_factor", "ratio"),
        ):
            object.__setattr__(self, name, _positive(getattr(self, name), name, unit))
        for name in ("limit_source_reference", "qualified_acceptance_reference"):
            value = getattr(self, name)
            if not isinstance(value, str) or not value.strip():
                raise SlabContractError(f"{name} must be a non-blank string")
            object.__setattr__(self, name, value.strip())
        for name in (
            "limit_source_is_approved",
            "qualified_acceptance_acknowledged",
        ):
            if not isinstance(getattr(self, name), bool):
                raise SlabContractError(f"{name} must be a boolean")


@dataclass(frozen=True)
class SlabServiceabilityResult:
    actual_span_depth_ratio: float
    reviewed_modified_span_depth_limit: float
    utilization: float
    status: SlabServiceabilityStatus
    direct_deflection_status: str
    crack_width_status: str
    source_reference: str
    qualified_acceptance_reference: str
    verified_by_library: bool

    @property
    def is_satisfied(self) -> bool:
        return self.status is SlabServiceabilityStatus.SATISFIED_WITH_REVIEWED_LIMIT


@clause("23.2.1", "24.1")
def check_slab_span_depth_serviceability(
    design_input: SlabServiceabilityInput,
) -> SlabServiceabilityResult:
    """Compare L/d only against explicit reviewed limit carriers."""
    if not isinstance(design_input, SlabServiceabilityInput):
        raise SlabContractError("design_input must be a SlabServiceabilityInput")
    actual = design_input.effective_span_mm / design_input.effective_depth_mm
    limit = (
        design_input.reviewed_base_span_depth_limit
        * design_input.reviewed_aggregate_modification_factor
    )
    evidence_current = (
        design_input.limit_source_is_approved
        and design_input.qualified_acceptance_acknowledged
    )
    status = (
        SlabServiceabilityStatus.HELD_REQUIRES_CURRENT_REVIEWED_EVIDENCE
        if not evidence_current
        else (
            SlabServiceabilityStatus.SATISFIED_WITH_REVIEWED_LIMIT
            if actual <= limit
            else SlabServiceabilityStatus.LIMIT_EXCEEDED
        )
    )
    return SlabServiceabilityResult(
        actual_span_depth_ratio=actual,
        reviewed_modified_span_depth_limit=limit,
        utilization=actual / limit,
        status=status,
        direct_deflection_status=(
            "held_requires_slab_specific_service_actions_load_duration_"
            "reinforcement_and_effective_inertia_validation"
        ),
        crack_width_status=(
            "held_requires_explicit_bar_geometry_cover_neutral_axis_and_"
            "service_stress_or_strain_validation"
        ),
        source_reference=design_input.limit_source_reference,
        qualified_acceptance_reference=(design_input.qualified_acceptance_reference),
        verified_by_library=False,
    )
