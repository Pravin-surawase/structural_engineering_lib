# SPDX-License-Identifier: MIT
"""Measure explicit bar paths. No design acceptance or inferred anchorage."""

from __future__ import annotations

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import TypeVar

from structural_lib import construction as c
from structural_lib.beam import bar_paths as paths
from structural_lib.beam.reinforcement import (
    ReinforcementGeometryRequest,
    _require_link_pitch,
)
from structural_lib.beam.semantics import (
    EngineeringState,
    ExecutionState,
    OperationResult,
    semantic_hash,
)
from structural_lib.core.validation import require_finite_real

from .beam_continuous import _bar_positions, _geometry_request
from .contracts.beam_continuous import BeamSectionCheckRequestV1
from .contracts.common import _validate_copied_input

_T = TypeVar("_T")


def _output(result: OperationResult, key: str, expected: type[_T]) -> _T:
    """Only chain results just produced here. A failed operation has no usable takeoff."""
    if (
        result.execution != ExecutionState.COMPLETED
        or result.engineering != EngineeringState.PASS
    ):
        raise ValueError("; ".join(d.message for d in result.diagnostics) or key)
    return result.output_as(key, expected)


@dataclass(frozen=True)
class BeamTakeoff:
    """Resolved operation results. Retain rates separately from physical quantities."""

    paths: OperationResult
    bbs: OperationResult
    quantities: OperationResult
    prices: tuple[OperationResult, ...]
    link_conflicts: tuple[str, ...] | None = None


def _measure_paths(
    request: paths.BarPathRequest,
    *,
    shape: c.ShapeConvention,
    stock: c.CuttingStockPolicy,
    zones: tuple[c.LinkPlacementZone, ...],
    overlap: str,
    formwork: str,
    concrete: tuple[c.ConcreteNetSegment, ...],
    faces: tuple[c.FormworkContactFace, ...],
    rates: tuple[c.MeasuredRateProfile, ...],
) -> BeamTakeoff:
    if len({(r.profile_id, r.revision_id) for r in rates}) != len(rates):
        raise ValueError("Rate scenarios require distinct profile and revision pairs")
    basis = (
        request.profile_id,
        request.project_basis_id,
        request.member_id,
        request.detail_revision_id,
    )
    resolved = paths.resolve_bar_paths(request)
    schedule = _output(resolved, "reinforcement_schedule", paths.BarPathOutput)
    scheduled = c.create_bbs(
        c.BbsRequest(
            *basis,
            resolved.result_id,
            semantic_hash("output_payload_id", schedule),
            schedule,
            shape,
            stock,
            7850,
            link_zones=zones,
        )
    )
    bbs = _output(scheduled, "bbs", c.BbsOutput)
    measured = c.calculate_construction_quantities(
        c.ConstructionQuantityRequest(
            *basis,
            scheduled.result_id,
            semantic_hash("output_payload_id", bbs),
            bbs,
            overlap,
            formwork,
            concrete,
            faces,
        )
    )
    quantities = _output(measured, "quantities", c.ConstructionQuantityOutput)
    prices = []
    for rate in rates:
        priced = c.estimate_construction_cost(
            c.ConstructionCostRequest(
                *basis,
                measured.result_id,
                semantic_hash("output_payload_id", quantities),
                quantities,
                rate,
            )
        )
        _output(priced, "cost", c.ConstructionCostOutput)
        prices.append(priced)
    return BeamTakeoff(resolved, scheduled, measured, tuple(prices))


@dataclass(frozen=True)
class StraightBeam:
    """One isolated rectangular prism with straight, full-length face bars.

    Geometry owns every bar centre, the clear cover and link diameter in mm.
    Supply longitudinal and link grades in N/mm². The link pitch is uniform.
    This is a measurement model. Keep strength, service and detailing decisions
    alongside it, including failed trials. No hooks, laps or joint deductions.
    """

    member_id: str
    detail_revision_id: str
    geometry: ReinforcementGeometryRequest
    span_mm: float
    fck_nmm2: float
    fy_nmm2: float
    link_fy_nmm2: float
    link_spacing_mm: float
    link_centreline_radius_mm: float | None = None

    @classmethod
    def from_section(
        cls, section: BeamSectionCheckRequestV1, *, span_mm: float
    ) -> StraightBeam:
        """Extend one rectangular station over an explicitly declared uniform span."""
        if (
            not isinstance(section, BeamSectionCheckRequestV1)
            or section.flange is not None
        ):
            raise ValueError("Supply one rectangular section without a flange")
        section = _validate_copied_input(BeamSectionCheckRequestV1, section)
        if section.stations[0].x_mm > span_mm:
            raise ValueError("The checked station must lie on this span")
        return cls(
            section.member_id,
            section.reinforcement_revision,
            _geometry_request(section, _bar_positions(section), section.schema_version),
            span_mm,
            section.fck_nmm2,
            section.fy_nmm2,
            section.link_fy_nmm2,
            section.link_spacing_mm,
            section.link_centreline_radius_mm,
        )

    def measure(
        self,
        *,
        project_basis_id: str,
        criteria_revision_id: str,
        topology_revision_id: str,
        physical_span_id: str,
        stock: c.CuttingStockPolicy,
        first_link_mm: float | None,
        link_centreline_radius_mm: float | None,
        rates: tuple[c.MeasuredRateProfile, ...] = (),
    ) -> BeamTakeoff:
        """Count rounded loops at the given pitch through the end station.

        Both placement inputs must be explicit. Two None values request only
        longitudinal bars. The estimate uses 7850 kg/m³ steel, a gross prism,
        soffit and two full sides. An invalid schedule raises ValueError.
        Inspect link_conflicts for bars outside the rounded inner surface.
        None means links were excluded. Quantities include failed trials.
        """
        g, span, member = self.geometry, self.span_mm, self.member_id
        for key, value in (
            ("span_mm", span),
            ("fck_nmm2", self.fck_nmm2),
            ("link_spacing_mm", self.link_spacing_mm),
        ):
            require_finite_real(value, key)
            if value <= 0:
                raise ValueError(f"{key} must be positive")
        stations: tuple[float, ...] = ()
        zones: tuple[c.LinkPlacementZone, ...] = ()
        if first_link_mm is not None or link_centreline_radius_mm is not None:
            if first_link_mm is None or link_centreline_radius_mm is None:
                raise ValueError(
                    "Specify both first link and bend radius, or omit both explicitly"
                )
            first, radius = first_link_mm, link_centreline_radius_mm
            require_finite_real(first, "first_link_mm")
            require_finite_real(radius, "link_centreline_radius_mm")
            if (
                self.link_centreline_radius_mm is not None
                and radius != self.link_centreline_radius_mm
            ):
                raise ValueError(
                    "Use the link radius declared on the supplied section or recheck a revised section"
                )
            pitch, dia = self.link_spacing_mm, g.link_diameter_mm
            require_finite_real(dia, "link_diameter_mm")
            _require_link_pitch(dia, pitch)
            if not 0 <= first <= span or radius <= dia / 2:
                raise ValueError(
                    "Locate the first link on the beam and supply a positive inside radius"
                )
            # The last station is inclusive. Binary division can put a decimal
            # endpoint just below an integer number of pitches.
            count = 1 + int(
                (Decimal(str(span)) - Decimal(str(first))) // Decimal(str(pitch))
            )
            stations = tuple(first + i * pitch for i in range(count))
        seeds = paths._straight_paths(
            g,
            span,
            self.fy_nmm2,
            self.link_fy_nmm2,
            stations,
            link_centreline_radius_mm,
        )
        if stations:
            zones = (
                c.LinkPlacementZone(
                    "links",
                    seeds[-1].bar_mark,
                    stations[0],
                    stations[-1],
                    self.link_spacing_mm,
                    True,
                    True,
                ),
            )
        takeoff = _measure_paths(
            paths.BarPathRequest(
                g.profile_id,
                project_basis_id,
                criteria_revision_id,
                member,
                physical_span_id,
                topology_revision_id,
                self.detail_revision_id,
                paths.MemberLocalCoordinateSystem(
                    f"{member}-local",
                    "member_station_x",
                    "section_x_from_left",
                    "section_y_from_top",
                ),
                0,
                span,
                g.width_mm,
                g.depth_mm,
                seeds,
                stock.stock_lengths_mm,
            ),
            shape=c.ShapeConvention("centreline", "shape-r1"),
            stock=stock,
            zones=zones,
            overlap="isolated-prism-no-overlap",
            formwork="soffit-and-two-sides",
            concrete=(
                c.ConcreteNetSegment(
                    "CONCRETE",
                    member,
                    f"M{self.fck_nmm2:g}",
                    f"{member}-volume",
                    g.width_mm * g.depth_mm,
                    span,
                    False,
                ),
            ),
            faces=tuple(
                c.FormworkContactFace(
                    name,
                    member,
                    category,
                    f"{member}-{name}",
                    width * span,
                    c.FormworkMeasurementState.INCLUDED,
                )
                for name, category, width in (
                    ("soffit", c.FormworkFaceCategory.SOFFIT, g.width_mm),
                    ("left", c.FormworkFaceCategory.SIDE_LEFT, g.depth_mm),
                    ("right", c.FormworkFaceCategory.SIDE_RIGHT, g.depth_mm),
                )
            ),
            rates=rates,
        )
        return (
            replace(takeoff, link_conflicts=paths._link_conflicts(seeds))
            if zones
            else takeoff
        )
