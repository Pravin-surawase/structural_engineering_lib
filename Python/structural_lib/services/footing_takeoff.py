# SPDX-License-Identifier: MIT
"""Quantities for the checked footing only. No assumed bars or inferred prices."""

from __future__ import annotations

import math
from dataclasses import dataclass

from pydantic import Field

from structural_lib.services.canonical_family import (
    CanonicalFamilyResultV1,
    _require_bound_family_artifact,
)
from structural_lib.services.combined_footing_api import (
    SymmetricCombinedFootingDesignResult,
)
from structural_lib.services.contracts.common import StrictPublicModel
from structural_lib.services.contracts.family_f3 import IsolatedFootingInputV1
from structural_lib.services.footing_api import ConcentricIsolatedFootingResult


class FootingRates(StrictPublicModel):
    """One dated or otherwise traceable quotation, both items in the same currency."""

    model_config = {"revalidate_instances": "always"}

    reference: str = Field(min_length=1)
    currency: str = Field(min_length=1)
    concrete_per_m3: float = Field(gt=0)
    steel_per_kg: float = Field(gt=0)


@dataclass(frozen=True)
class FootingBarRow:
    """One scheduled row, largest actual pitch and length per bar."""

    face: str
    direction: str
    diameter_mm: float
    count: int
    spacing_mm: float
    length_each_mm: float
    effective_depth_mm: float
    mass_kg: float
    first_axis_mm: float | None = None
    end_arrangement: str | None = None


_CheckedFooting = (
    CanonicalFamilyResultV1[ConcentricIsolatedFootingResult]
    | CanonicalFamilyResultV1[SymmetricCombinedFootingDesignResult]
)


@dataclass(frozen=True)
class FootingTakeoff:
    """Bound result and optional rates. Diagnostic quantities never authorize pricing."""

    result: _CheckedFooting
    rates: FootingRates | None = None

    def __post_init__(self) -> None:
        _require_bound_family_artifact(self.result)
        if self.rates is not None:
            if not isinstance(self.rates, FootingRates):
                raise TypeError("Use FootingRates with explicit currency and reference")
            FootingRates.model_validate(self.rates)

    @property
    def thickness_mm(self) -> float | None:
        """Selected depth, or the attempted depth on a single rejected trial."""
        c = self.result.calculation
        if isinstance(c, ConcentricIsolatedFootingResult):
            if c.selected_overall_thickness_mm is None and len(c.depth_candidates) == 1:
                return c.depth_candidates[0].overall_thickness_mm
            return c.selected_overall_thickness_mm
        return c.strength.input.analysis.geometry.overall_depth_mm

    @property
    def concrete_m3(self) -> float | None:
        c = self.result.calculation
        depth = self.thickness_mm
        if depth is None:
            return None
        if isinstance(c, ConcentricIsolatedFootingResult):
            return c.bearing.L_mm * c.bearing.B_mm * depth / 1e9
        g = c.strength.input.analysis.geometry
        return g.footing_length_mm * g.footing_width_mm * depth / 1e9

    @property
    def rows(self) -> tuple[FootingBarRow, ...]:
        """Follow the selected layout, including both outer bands of a rectangular pad."""
        c = self.result.calculation
        if isinstance(c, ConcentricIsolatedFootingResult):
            detail = c.detailing
            if not detail or not detail.lower or not detail.upper:
                return ()
            return tuple(
                FootingBarRow(
                    "bottom",
                    row.direction,
                    row.diameter_mm,
                    row.bar_count,
                    row.spacing_mm,
                    row.total_bar_length_mm,
                    row.physical_effective_depth_mm,
                    row.steel_mass_kg,
                    (
                        (
                            detail.cage.first_lower_axis_mm
                            if row.layer == "lower"
                            else detail.cage.first_upper_axis_mm
                        )
                        if detail.cage
                        else None
                    ),
                    row.end_anchorage.arrangement,
                )
                for row in (detail.lower, detail.upper)
            )
        s = c.strength
        g = s.input.analysis.geometry
        cover = s.input.reinforcement.nominal_cover_mm
        rows = []
        for face, direction, run, section in (
            ("top", "longitudinal", g.footing_length_mm, s.top_longitudinal_flexure),
            (
                "bottom",
                "longitudinal",
                g.footing_length_mm,
                s.bottom_longitudinal_flexure,
            ),
            ("bottom", "transverse", g.footing_width_mm, s.transverse_flexure),
        ):
            count = section.provided_bar_count
            if count is None:
                return ()
            length = run - 2 * cover
            phi = section.provided_bar_diameter_mm
            # The transverse flexure result is per metre. Count physical bars once.
            rows.append(
                FootingBarRow(
                    face,
                    direction,
                    phi,
                    count,
                    section.provided_bar_spacing_mm,
                    length,
                    section.effective_depth_mm,
                    count * math.pi * phi**2 / 4 * length * 7.85e-6,
                )
            )
        return tuple(rows)

    @property
    def mat_steel_kg(self) -> float | None:
        rows = self.rows
        return sum(r.mass_kg for r in rows) if rows else None

    @property
    def dowel_kg(self) -> float | None:
        """Separate quantity only for a checked isolated path, including its actual arc."""
        c = self.result.calculation
        q = self.result.request
        if not isinstance(c, ConcentricIsolatedFootingResult) or not isinstance(
            q, IsolatedFootingInputV1
        ):
            return None
        path = q.materials_reinforcement.dowel_path
        checked = c.dowel_path_check
        if not path or not checked or checked.status != "PASS":
            return None
        length = (
            path.footing_straight_mm
            + path.column_overlap_mm
            + (checked.bend_arc_mm or 0)
            + (path.tail_mm or 0)
        )
        transfer = c.load_transfer
        return (
            transfer.provided_bar_count
            * math.pi
            * transfer.provided_dowel_diameter_mm**2
            / 4
            * length
            * 7.85e-6
        )

    @property
    def scope(self) -> str:
        return (
            "Concrete and scheduled bottom bars only"
            if isinstance(self.result.calculation, ConcentricIsolatedFootingResult)
            else "Concrete and three scheduled mat rows only"
        )

    @property
    def eligible(self) -> bool:
        """Eligibility for the stated material scope only."""
        return (
            self.result.is_ok
            and self.result.calculation.status == "PASS"
            and bool(self.rows)
            and self.concrete_m3 is not None
        )

    @property
    def cost(self) -> float | None:
        """Unrounded cost of concrete and scheduled mat steel. Dowels are excluded."""
        if self.rates is None or not self.eligible:
            return None
        volume, mass = self.concrete_m3, self.mat_steel_kg
        assert volume is not None and mass is not None
        total = volume * self.rates.concrete_per_m3 + mass * self.rates.steel_per_kg
        if not math.isfinite(total):
            raise ValueError("Footing cost must be finite")
        return total
