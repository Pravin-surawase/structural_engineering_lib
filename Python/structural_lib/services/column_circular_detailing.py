"""Bind short circular section checks to ordinary ring or spiral quantities."""

from __future__ import annotations

import html
import math
from collections.abc import Callable
from dataclasses import asdict, replace
from typing import Any, Literal, Self

from pydantic import Field, field_validator, model_validator

from structural_lib.codes.is456.beam.shear import _exact_vertical_stirrup_limit_mm
from structural_lib.codes.is456.column.circular_cage import spiral_turn_separation_mm
from structural_lib.codes.is456.column.member_detailing import (
    ordinary_column_shear,
    straight_column_bond_lengths,
)
from structural_lib.core.result_contract import (
    EngineeringStatus,
    FreshnessStatus,
    OverallStatus,
    StructuralIssueV1,
)
from structural_lib.services.bbs import calculate_bar_weight
from structural_lib.services.canonical_family import (
    CanonicalFamilyResultV1,
    FamilyIdentityV1,
    _artifact_status_label,
    _require_bound_family_artifact,
    canonical_family_result,
    require_request_type,
)
from structural_lib.services.column_circular_lap import (
    admits_circular_contact_lap,
    check_circular_contact_lap,
    circular_lap_layout_supported,
)
from structural_lib.services.column_circular_member import (
    _check_circular_section,
    _circular_cage,
    render_circular_member_svg,
)
from structural_lib.services.column_member import combined_column_status
from structural_lib.services.column_member_outputs import _schedule_csv
from structural_lib.services.contracts.column_circular import (
    CircularColumnCageV1,
    CircularColumnGeometryV1,
    CircularColumnInputV1,
    CircularContactLapV1,
    CircularDetailingActionV1,
    CircularRingV1,
)
from structural_lib.services.contracts.column_member import RectangularColumnActionsV1
from structural_lib.services.contracts.column_member_detailing import (
    ColumnCompressionLapV1,
    ColumnDetailingActionV1,
    ColumnDetailingBasisV1,
    ColumnStraightEndDetailV1,
    ColumnTransverseCutScheduleV1,
)
from structural_lib.services.contracts.common import (
    StrictPublicModel,
    _validate_copied_input,
)
from structural_lib.services.contracts.family_f1 import ColumnMaterialsV1

WORKFLOW = "is456.column.circular-member-detailing/v1"
Result = CanonicalFamilyResultV1[dict[str, Any]]
_SHEAR_SOURCE = "IS 456 Cl. 26.5.1.5–6 and 40, Tables 19–20, with the separately declared circular geometry basis."


class CircularTransversePlacementV1(StrictPublicModel):
    """Body end stations and physical anchorage pitches for a uniform spiral."""

    first_station_mm: float = Field(ge=0, le=50000)
    last_station_mm: float = Field(gt=0, le=50000)
    end_clearance_mm: float = Field(gt=0, le=300)
    start_anchor_pitch_mm: float | None = Field(default=None, gt=0, le=100)
    end_anchor_pitch_mm: float | None = Field(default=None, gt=0, le=100)
    source_reference: str = Field(min_length=1, max_length=240)


class _CircularColumnShearBasisV1(StrictPublicModel):
    """One fixed equivalent-area model with the supplied grade of closed rings."""

    plane: Literal["x", "y"]
    ring_grade_nmm2: float = Field(ge=250, le=600)
    effective_depth_diameter_factor: float = Field(ge=0.8, le=0.8)
    effective_concrete_area_gross_cap_factor: float = Field(ge=0.8, le=0.8)
    credit_closed_ring_legs: Literal[2]


class CircularColumnDetailingInputV1(StrictPublicModel):
    """Short circular column, current concurrent station rows and actual cage detail."""

    schema_version: Literal["column-circular-member-detailing-input/v1"] = (
        "column-circular-member-detailing-input/v1"
    )
    identity: FamilyIdentityV1
    geometry: CircularColumnGeometryV1
    materials: ColumnMaterialsV1
    reinforcement: CircularColumnCageV1
    basis: ColumnDetailingBasisV1
    end_detail: ColumnStraightEndDetailV1
    actions: tuple[CircularDetailingActionV1, ...] = Field(min_length=1, max_length=48)
    placement: CircularTransversePlacementV1 | None = None
    transverse_cut_schedule: ColumnTransverseCutScheduleV1 | None = None
    laps: tuple[ColumnCompressionLapV1 | CircularContactLapV1, ...] = Field(
        default=(), max_length=8
    )
    shear_basis: _CircularColumnShearBasisV1 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @field_validator("actions", mode="before")
    @classmethod
    def accept_action_rows(cls, value: object) -> object:
        if not isinstance(value, (list, tuple)):
            return value
        return tuple(
            row.model_dump() if type(row) is ColumnDetailingActionV1 else row
            for row in value
        )

    @field_validator("laps", mode="before")
    @classmethod
    def accept_array(cls, value: object) -> object:
        return tuple(value) if isinstance(value, list) else value

    @model_validator(mode="after")
    def validate_actions(self) -> Self:
        if self.identity.member_id is None:
            raise ValueError("The schedule needs a physical member ID.")
        keys = {(row.combination_id, row.check_station_mm) for row in self.actions}
        if len(keys) != len(self.actions):
            raise ValueError("Each combination and station pair must be unique.")
        if any(
            row.check_station_mm > self.geometry.unsupported_length_mm
            for row in self.actions
        ):
            raise ValueError("Every action station must lie within the member.")
        _circular_section(self, self.actions[0])
        return self


def _circular_section(
    request: CircularColumnDetailingInputV1, action: ColumnDetailingActionV1
) -> CircularColumnInputV1:
    return CircularColumnInputV1(
        identity=request.identity,
        geometry=request.geometry,
        materials=request.materials,
        reinforcement=request.reinforcement,
        actions=RectangularColumnActionsV1.model_validate(
            action.model_dump(
                exclude={"combination_id", "vx_kn", "vy_kn", "station_id"}
            )
        ),
    )


def _ring_cut(
    request: CircularColumnDetailingInputV1,
    steel: CircularRingV1,
    circumference: float,
    record: Callable[[str, str, str, EngineeringStatus], None],
) -> float | None:
    """The cut register controls fabrication, independently of physical placement."""
    cut = request.transverse_cut_schedule
    if (
        cut is None
        or cut.detailing_revision != request.basis.detailing_revision
        or set(cut.cut_lengths_mm) != {steel.tie_id}
    ):
        record(
            "COLUMN.CIRCULAR_RING_CUT_HELD",
            "transverse_cut_schedule",
            "Supply the current cut and closure register for the actual ring mark.",
            EngineeringStatus.HOLD,
        )
        return None
    length = cut.cut_lengths_mm[steel.tie_id]
    if length < circumference:
        record(
            "COLUMN.CIRCULAR_RING_CUT",
            "transverse_cut_schedule",
            "The declared closed-ring cut is shorter than the centreline circumference.",
            EngineeringStatus.FAIL,
        )
        return None
    return length


def _schedule_transverse(
    request: CircularColumnDetailingInputV1,
    centreline: float,
    ring_cut_mm: float | None,
) -> tuple[dict[str, Any] | None, EngineeringStatus, StructuralIssueV1 | None]:
    placement, steel = request.placement, request.reinforcement.transverse
    cut = request.transverse_cut_schedule
    if placement is None or steel is None:
        return (
            None,
            EngineeringStatus.HOLD,
            StructuralIssueV1(
                "COLUMN.CIRCULAR_PLACEMENT_HELD",
                "placement",
                "Supply the current ring or spiral member placement.",
            ),
        )
    first, last, pitch = (
        placement.first_station_mm,
        placement.last_station_mm,
        steel.pitch_mm,
    )
    body = (last - first) / pitch
    length = request.geometry.unsupported_length_mm
    if not 1 <= round(body) <= 500 or not math.isclose(
        body, round(body), rel_tol=0, abs_tol=1e-8
    ):
        return (
            None,
            EngineeringStatus.FAIL,
            StructuralIssueV1(
                "COLUMN.CIRCULAR_GRID",
                "placement",
                "The body interval must contain a whole, bounded number of pitches.",
            ),
        )
    circumference = math.pi * centreline
    extent_start, extent_end = first, last
    if isinstance(steel, CircularRingV1):
        count, length_each = round(body) + 1, ring_cut_mm
        source = cut.reference if cut else None
        stages: tuple[tuple[float, float, float, float], ...] = ()
    else:
        end_pitches = placement.start_anchor_pitch_mm, placement.end_anchor_pitch_mm
        turns = steel.start_extra_turns, steel.end_extra_turns
        if any(
            spiral_turn_separation_mm(centreline, p) < steel.diameter_mm or p > pitch
            for p in end_pitches
            if p is not None
        ):
            return (
                None,
                EngineeringStatus.FAIL,
                StructuralIssueV1(
                    "COLUMN.CIRCULAR_SPIRAL_END_PITCH",
                    "placement",
                    "Adjacent end turns require physical separation and pitch at most the body pitch.",
                ),
            )
        start_pitch, end_pitch = end_pitches
        start_turns, end_turns = turns
        if (
            start_pitch is None
            or end_pitch is None
            or start_turns is None
            or end_turns is None
            or cut is not None
        ):
            return (
                None,
                EngineeringStatus.HOLD,
                StructuralIssueV1(
                    "COLUMN.CIRCULAR_SPIRAL_ENDS_HELD",
                    "placement",
                    "Supply both actual end pitches and turns for the derived spiral cut.",
                ),
            )
        extent_start -= start_turns * start_pitch
        extent_end += end_turns * end_pitch
        stages = (
            (extent_start, first, start_pitch, start_turns),
            (first, last, pitch, round(body)),
            (last, extent_end, end_pitch, end_turns),
        )
        length_each = math.fsum(
            turn_count * math.hypot(circumference, p) for _, _, p, turn_count in stages
        )
        count, source = 1, placement.source_reference
    start_clearance = extent_start - steel.diameter_mm / 2
    end_clearance = length - extent_end - steel.diameter_mm / 2
    clearance = min(start_clearance, end_clearance)
    if request.end_detail.end_face_clearance_mm >= placement.end_clearance_mm:
        required_clearance = request.end_detail.end_face_clearance_mm
        clearance_source = "end_detail.end_face_clearance_mm"
    else:
        required_clearance = placement.end_clearance_mm
        clearance_source = "placement.end_clearance_mm"
    if clearance < required_clearance:
        return (
            None,
            EngineeringStatus.FAIL,
            StructuralIssueV1(
                "COLUMN.CIRCULAR_END_PLACEMENT",
                clearance_source,
                f"End-face clearances are {start_clearance:g} mm at the start and "
                f"{end_clearance:g} mm at the end. {clearance_source} requires "
                f"{required_clearance:g} mm at each face.",
            ),
        )
    nearest = min(extent_start, length - extent_end)
    if nearest < request.end_detail.end_hoop_offset_mm:
        return (
            None,
            EngineeringStatus.FAIL,
            StructuralIssueV1(
                "COLUMN.CIRCULAR_END_PLACEMENT",
                "end_detail.end_hoop_offset_mm",
                f"End offset {nearest:g} mm falls below the declared "
                f"{request.end_detail.end_hoop_offset_mm:g} mm minimum.",
            ),
        )
    offset = max(extent_start, length - extent_end)
    if offset > request.end_detail.max_end_hoop_offset_mm:
        return (
            None,
            EngineeringStatus.FAIL,
            StructuralIssueV1(
                "COLUMN.CIRCULAR_END_PLACEMENT",
                "end_detail.max_end_hoop_offset_mm",
                f"End offset {offset:g} mm exceeds the declared "
                f"{request.end_detail.max_end_hoop_offset_mm:g} mm limit.",
            ),
        )
    return (
        {
            "bar_id": steel.tie_id,
            "role": steel.kind,
            "diameter_mm": steel.diameter_mm,
            "quantity": count,
            "cut_length_mm": length_each,
            "source": source,
            "stations_mm": [first + i * pitch for i in range(round(body))] + [last],
            "extent_mm": (extent_start, extent_end),
            "centreline_diameter_mm": centreline,
            "end_offsets_mm": (extent_start, length - extent_end),
            "spiral_stages": stages,
            "transverse_end_clearance_mm": clearance,
            "start_face_clearance_mm": start_clearance,
            "end_face_clearance_mm": end_clearance,
            "required_end_clearance_mm": required_clearance,
            "end_clearance_source": clearance_source,
        },
        EngineeringStatus.PASS,
        None,
    )


def _check_circular_shear(
    request: CircularColumnDetailingInputV1,
    transverse: dict[str, Any] | None,
    *,
    evidence_current: bool,
    record: Callable[[str, str, str, EngineeringStatus], None],
) -> tuple[list[dict[str, Any]], str]:
    actions = [row for row in request.actions if row.vx_kn or row.vy_kn]
    if not actions:
        return [], "NOT_APPLICABLE"
    if not evidence_current:
        return [], "HOLD"
    basis, steel = request.shear_basis, request.reinforcement.transverse
    if basis is None:
        record(
            "COLUMN.CIRCULAR_MEMBER_ACTIONS_HELD",
            "actions",
            "Supply the admitted single-plane circular shear basis.",
            EngineeringStatus.HOLD,
        )
        return [], "HOLD"
    combined = any(row.vx_kn and row.vy_kn for row in actions)
    outside_plane = any(
        row.vy_kn if basis.plane == "x" else row.vx_kn for row in actions
    )
    if combined:
        record(
            "COLUMN.COMBINED_SHEAR",
            "actions",
            "Simultaneous nonzero shears require a two-plane interaction basis.",
            EngineeringStatus.HOLD,
        )
    elif outside_plane:
        record(
            "COLUMN.CIRCULAR_SHEAR_PLANE_HELD",
            "actions",
            "All nonzero shears must use the declared principal plane.",
            EngineeringStatus.HOLD,
        )
    if (
        not isinstance(steel, CircularRingV1)
        or not steel.closed
        or not steel.closure_reference
    ):
        record(
            "COLUMN.CIRCULAR_SHEAR_RING_HELD",
            "reinforcement.transverse",
            "The shear basis requires tied closed rings with documented closure.",
            EngineeringStatus.HOLD,
        )
        return [], "HOLD"
    if transverse is None:
        # Section and placement checks own the disposition when no ring grid is checked.
        return [], "HOLD"
    fck = request.materials.fck_nmm2
    if fck not in (20, 25, 30, 35, 40):
        record(
            "COLUMN.SHEAR_MATERIAL",
            "materials.fck_nmm2",
            "The shear profile uses the M20–M40 tabulated grade columns.",
            EngineeringStatus.HOLD,
        )
        return [], "HOLD"

    diameter = request.geometry.diameter_mm
    depth = basis.effective_depth_diameter_factor * diameter
    gross_area = math.pi * diameter**2 / 4
    effective_area = min(
        diameter * depth, basis.effective_concrete_area_gross_cap_factor * gross_area
    )
    width = effective_area / depth
    link_area = basis.credit_closed_ring_legs * math.pi * steel.diameter_mm**2 / 4
    pitch_limit = _exact_vertical_stirrup_limit_mm(
        width,
        depth,
        link_area,
        basis.ring_grade_nmm2,
        0,
    )
    rows = []
    first, last = transverse["extent_mm"]
    # The equivalent circular area and two-leg upper bound are invariant
    # under a quarter-turn. With unresolved interaction, retain failures only.
    demands = (
        (index, action, plane, demand)
        for index, action in enumerate(request.actions)
        for plane, demand in (("x", action.vx_kn), ("y", action.vy_kn))
        if first <= action.check_station_mm <= last
    )
    for index, action, plane, signed_demand in demands:
        if signed_demand == 0.0:
            continue
        shear = ordinary_column_shear(
            width_mm=width,
            d_mm=depth,
            gross_area_mm2=gross_area,
            pu_kn=action.pu_kn,
            vu_kn=signed_demand,
            fck_nmm2=fck,
            hoop_diameter_mm=steel.diameter_mm,
            hoop_fy_nmm2=basis.ring_grade_nmm2,
            pitch_mm=steel.pitch_mm,
        )
        demand = abs(signed_demand)
        path = f"actions.{index}.v{plane}_kn"
        pitch_ok = steel.pitch_mm <= pitch_limit
        capacity_ok = demand <= shear.capacity_kn
        if outside_plane and pitch_ok and capacity_ok:
            continue
        if not pitch_ok:
            record(
                "COLUMN.SHEAR_LINK_SPACING",
                path,
                f"Ring pitch {steel.pitch_mm:g} mm exceeds the {pitch_limit:.3f} mm shear limit.",
                EngineeringStatus.FAIL,
            )
        if not capacity_ok:
            record(
                (
                    "COLUMN.SHEAR_CRUSHING"
                    if demand > shear.crushing_kn
                    else "COLUMN.SHEAR_CAPACITY"
                ),
                path,
                f"Shear magnitude {demand:g} kN exceeds the {shear.capacity_kn:.3f} kN resistance.",
                EngineeringStatus.FAIL,
            )
        components = asdict(shear)
        components["table_19_tc_nmm2"] = components.pop("base_concrete_stress_nmm2")
        rows.append(
            {
                **components,
                "combination_id": action.combination_id,
                "station_mm": action.check_station_mm,
                "shear_plane": plane,
                "component_only": outside_plane,
                "signed_demand_kn": signed_demand,
                "demand_kn": demand,
                "gross_area_mm2": gross_area,
                "effective_shear_area_mm2": effective_area,
                "effective_hoop_area_mm2": link_area,
                "ring_mark": steel.tie_id,
                "credited_legs": basis.credit_closed_ring_legs,
                "margin_kn": shear.capacity_kn - demand,
                "pitch_limit_mm": pitch_limit,
                "status": "PASS" if pitch_ok and capacity_ok else "FAIL",
            }
        )
    if any(row["status"] == "FAIL" for row in rows):
        return rows, "FAIL"
    return rows, "HOLD" if outside_plane or len(rows) != len(actions) else "PASS"


def check_circular_column_detailing(request: CircularColumnDetailingInputV1) -> Result:
    """Check circular longitudinal development, transverse placement and BBS.

    Parameters
    ----------
    request : CircularColumnDetailingInputV1
        Actual cage, supplied current station rows and ring or spiral placement.

    Returns
    -------
    CanonicalFamilyResultV1
        Checked sections, end development, transverse quantities and schedule.

    Raises
    ------
    InputContractError
        The request is not a validated circular detailing input.

    Examples
    --------
    See the circular column member detailing worked example.

    Limitations
    -----------
    Short braced circular members with continuous bars or one supported Ø20
    compression contact pair on a closed-ring cage. Nonzero shear uses the
    continuous-bar profile and one declared principal plane.

    Provenance
    ----------
    Uses the checked COL05 cage, IS 456 straight development and actual transverse geometry.
    """
    require_request_type(request, CircularColumnDetailingInputV1)
    request = _validate_copied_input(CircularColumnDetailingInputV1, request)
    steel, mat = request.reinforcement, request.materials
    issues = []
    statuses = []

    def record(code: str, path: str, message: str, status: EngineeringStatus) -> None:
        issues.append(StructuralIssueV1(code, path, message))
        statuses.append(status)

    stale = request.basis.analysis_revision != request.basis.current_analysis_revision
    if stale:
        record(
            "COLUMN.STALE_ANALYSIS",
            "basis",
            "Supply current analysis rows.",
            EngineeringStatus.HOLD,
        )
    member_basis_complete = all(
        getattr(request.basis, field)
        for field in (
            "nonseismic_reference",
            "action_source_reference",
            "end_development_reference",
            "placement_reference",
        )
    )
    if not member_basis_complete:
        record(
            "COLUMN.CIRCULAR_MEMBER_BASIS_HELD",
            "basis",
            "Supply the ordinary member and development basis.",
            EngineeringStatus.HOLD,
        )
    proposed_lap = request.laps[0] if len(request.laps) == 1 else None
    contact_lap = (
        proposed_lap
        if isinstance(proposed_lap, CircularContactLapV1)
        and admits_circular_contact_lap(request, proposed_lap)
        else None
    )
    if request.laps and contact_lap is None:
        record(
            "COLUMN.CIRCULAR_MEMBER_ACTIONS_HELD",
            "actions",
            "Supply one perimeter contact lap on bar B1 in a tied eight-bar Ø20 "
            "cage, with zero shear and matching signed actions at both member "
            "ends and at a station inside the overlap.",
            EngineeringStatus.HOLD,
        )

    first_request = _circular_section(request, request.actions[0])
    cage = _circular_cage(first_request)
    centreline = cage.detail.get("transverse_centreline_diameter_mm", 0.0)
    ring_cut = (
        _ring_cut(request, steel.transverse, math.pi * centreline, record)
        if isinstance(steel.transverse, CircularRingV1)
        else None
    )
    transverse, placement_status, issue = _schedule_transverse(
        request, centreline, ring_cut
    )
    statuses.append(placement_status)
    if issue is not None:
        issues.append(issue)
    if transverse is not None and not stale:
        first, last = transverse["extent_mm"]
        # The contact profile requires the exact end cuts. Its other
        # stations still have to lie within the physical ring grid.
        end_cuts = (0.0, request.geometry.unsupported_length_mm) if request.laps else ()
        if any(
            row.check_station_mm not in end_cuts
            and not first <= row.check_station_mm <= last
            for row in request.actions
        ):
            record(
                "COLUMN.CIRCULAR_STATION_OUTSIDE_GRID",
                "actions",
                "A supplied check station is outside the placed transverse member detail.",
                EngineeringStatus.HOLD,
            )

    spiral_placement = combined_column_status(
        placement_status,
        (
            EngineeringStatus.PASS
            if request.basis.placement_reference
            else EngineeringStatus.HOLD
        ),
    )
    # On a stale analysis keep the physical checks, but evaluate no loads
    # and do not expose an old row as a checked station.
    initial = _check_circular_section(
        first_request, cage, spiral_placement=spiral_placement, current=not stale
    )
    sections = []
    if not stale:
        sections.append(initial)
        sections.extend(
            _check_circular_section(
                _circular_section(request, row), cage, spiral_placement=spiral_placement
            )
            for row in request.actions[1:]
        )
    for section in sections or [initial]:
        statuses.append(section.engineering_status)
        issues.extend(section.issues)

    ends = request.end_detail
    end_required = None
    if mat.fck_nmm2 >= 20:
        end_required, _ = straight_column_bond_lengths(
            steel.bar_diameter_mm, mat.fck_nmm2, mat.fy_nmm2
        )
        if min(ends.start_straight_mm, ends.end_straight_mm) < end_required:
            record(
                "COLUMN.END_DEVELOPMENT",
                "end_detail",
                "The straight bar projection is shorter than the full-tension development.",
                EngineeringStatus.FAIL,
            )
    lap_detail = lap_geometry = None
    strength_by_phase: list[dict[str, Any]] = []
    governing_strength: list[dict[str, Any]] = []
    if (
        isinstance(proposed_lap, CircularContactLapV1)
        and circular_lap_layout_supported(request, proposed_lap)
        and end_required is not None
    ):
        lap_detail, strength_by_phase, governing_strength = check_circular_contact_lap(
            request,
            proposed_lap,
            transverse,
            cage,
            end_required,
            record,
            puz_kn=(
                initial.calculation["puz_kn"]
                if contact_lap is not None
                and not stale
                and request.basis.action_source_reference is not None
                and initial.calculation["strength"] is not None
                else None
            ),
        )
        if lap_detail["minimum_gross_stress_nmm2"] is None:
            lap_geometry, lap_detail = lap_detail, None
    shear_rows, shear_status = _check_circular_shear(
        request,
        transverse,
        evidence_current=(
            not stale
            and not request.laps
            and request.basis.action_source_reference is not None
        ),
        record=record,
    )
    if shear_status != "NOT_APPLICABLE":
        statuses.append(EngineeringStatus(shear_status))
    governing_shear = min(
        shear_rows,
        key=lambda row: (
            row["status"] != "FAIL",
            -row["utilization"],
            row["combination_id"],
            row["station_mm"],
        ),
        default=None,
    )
    status = combined_column_status(*statuses)
    rows = []
    if status is EngineeringStatus.PASS and transverse is not None:
        if lap_detail is not None:
            transverse = {
                **transverse,
                "stations_mm": lap_detail["ring_stations_mm"],
                "quantity": len(lap_detail["ring_stations_mm"]),
            }
            cuts = [
                (
                    piece["bar_id"],
                    piece["diameter_mm"],
                    piece["end_mm"] - piece["start_mm"],
                )
                for piece in lap_detail["pieces"]
            ]
        else:
            full_length = (
                request.geometry.unsupported_length_mm
                + ends.start_straight_mm
                + ends.end_straight_mm
            )
            cuts = [
                (bar["bar_id"], bar["diameter_mm"], full_length)
                for bar in sections[0].calculation["bars"]
            ]
        rows = [
            {
                "bar_id": mark,
                "role": "longitudinal",
                "diameter_mm": diameter,
                "quantity": 1,
                "cut_length_mm": cut_length,
                "source": request.basis.end_development_reference,
            }
            for mark, diameter, cut_length in cuts
        ]
        if transverse["bar_id"] in {row["bar_id"] for row in rows}:
            status = EngineeringStatus.FAIL
            issues.append(
                StructuralIssueV1(
                    "COLUMN.BAR_MARK_CONFLICT",
                    "reinforcement",
                    "The transverse and longitudinal marks must be distinct.",
                )
            )
            rows = []
        else:
            rows.append(
                {
                    key: transverse[key]
                    for key in (
                        "bar_id",
                        "role",
                        "diameter_mm",
                        "quantity",
                        "cut_length_mm",
                        "source",
                    )
                }
            )
    for row in rows:
        row["total_length_mm"] = row["quantity"] * row["cut_length_mm"]
        row["total_weight_kg"] = calculate_bar_weight(
            row["diameter_mm"], row["total_length_mm"], round_weight=False
        )
    result = canonical_family_result(
        request,
        {
            "sections": [
                {
                    "combination_id": action.combination_id,
                    "checked_section": section.to_dict(),
                }
                for action, section in zip(request.actions, sections, strict=not stale)
            ],
            "section_svg": (
                render_circular_member_svg(sections[0])
                if sections and not request.laps
                else None
            ),
            "transverse": transverse,
            "end_required_mm": end_required,
            **(
                {
                    "circular_lap_requested": True,
                    "lap": lap_detail,
                    "lap_geometry": lap_geometry,
                    "strength_by_phase": strength_by_phase,
                    "governing_strength": governing_strength,
                }
                if request.laps
                else {}
            ),
            **(
                {
                    "shear_rows": shear_rows,
                    "shear_status": shear_status,
                    "governing_shear": governing_shear,
                }
                if request.shear_basis is not None or shear_status != "NOT_APPLICABLE"
                else {}
            ),
            "bbs": (
                {
                    "rows": rows,
                    "quantity": sum(row["quantity"] for row in rows),
                    "total_length_mm": math.fsum(
                        row["total_length_mm"] for row in rows
                    ),
                    "total_weight_kg": math.fsum(
                        row["total_weight_kg"] for row in rows
                    ),
                }
                if rows
                else None
            ),
        },
        workflow_id=WORKFLOW,
        bind_artifact=True,
        engineering_status=status,
        limitations=(
            (
                "One straight Ø20 compression contact pair on a short braced tied circular cage. The two transfer layouts use the matching signed supplied actions and zero shear."
                if request.laps
                else "Short braced regular circular cages with continuous straight bars."
            ),
            "Ring closure uses the supplied cut evidence; the spiral is one continuous body and two declared anchorage segments.",
            (
                "Ordinary closed-ring restraint, one longitudinal splice in the member and externally detailed ring closure."
                if request.laps
                else "Nonzero shear uses one declared principal plane and the closed-ring basis. Splices, spiral shear and seismic checks require separate evidence."
            ),
        ),
        provenance=(
            "IS 456 Clauses 26.2, 26.5.3.2 and 39; checked circular section and actual transverse centreline.",
            *((_SHEAR_SOURCE,) if governing_shear is not None else ()),
        ),
    )
    return replace(
        result,
        envelope=replace(
            result.envelope,
            issues=tuple(issues),
            freshness_status=(
                FreshnessStatus.STALE if stale else FreshnessStatus.CURRENT
            ),
        ),
    )


def _metadata(result: Result) -> tuple[CircularColumnDetailingInputV1, str]:
    request = result.request
    if result.workflow_id != WORKFLOW or not isinstance(
        request, CircularColumnDetailingInputV1
    ):
        raise TypeError("A checked circular column detailing result is required.")
    return request, _require_bound_family_artifact(result)


def render_circular_detailing_bbs_csv(result: Result) -> str | None:
    """Render the circular member's checked bar schedule.

    Parameters
    ----------
    result : CanonicalFamilyResultV1
        The checked circular detailing result.

    Returns
    -------
    str or None
        The result-bound CSV if the schedule is eligible.

    Raises
    ------
    TypeError
        The result belongs to another workflow.

    Examples
    --------
    See the circular member worked example.

    Limitations
    -----------
    Uses the recorded ring or spiral cut and straight longitudinal bars.

    Provenance
    ----------
    Carries the same member, analysis, detail and input identities as the report.
    """
    request, input_hash = _metadata(result)
    bbs = result.calculation["bbs"]
    if bbs is None or result.envelope.overall_status is not OverallStatus.PASS:
        return None
    governor = result.calculation.get("governing_shear")
    return _schedule_csv(
        bbs["rows"],
        {
            "member_id": request.identity.member_id,
            "analysis_revision": request.basis.analysis_revision,
            "detailing_revision": request.basis.detailing_revision,
            "input_hash": input_hash,
            **(
                {
                    "governing_shear_combination_id": governor["combination_id"],
                    "governing_shear_station_mm": f"{governor['station_mm']:g}",
                }
                if governor is not None
                else {}
            ),
        },
    )


def render_circular_detailing_svg(result: Result) -> str | None:
    """Draw a circular section and the checked member elevation.

    Parameters
    ----------
    result : CanonicalFamilyResultV1
        The checked circular detailing result.

    Returns
    -------
    str or None
        The review SVG if the member schedule is eligible.

    Raises
    ------
    TypeError
        The result belongs to another workflow.

    Examples
    --------
    See the circular member worked example.

    Limitations
    -----------
    The spiral is shown as a projected centreline.

    Provenance
    ----------
    Uses the checked section and exact transverse end and body stations.
    """
    request, input_hash = _metadata(result)
    if (
        result.calculation["bbs"] is None
        or result.envelope.overall_status is not OverallStatus.PASS
    ):
        return None
    lap = result.calculation.get("lap")
    if lap is not None:
        return _render_circular_lap_svg(result, request, input_hash, lap)
    transverse = result.calculation["transverse"]
    length = request.geometry.unsupported_length_mm
    diameter = request.geometry.diameter_mm
    ends = request.end_detail
    scale = 420 / (length + ends.start_straight_mm + ends.end_straight_mm)

    def y(station: float) -> float:
        return 470 - (station + ends.start_straight_mm) * scale

    section = result.calculation["section_svg"].replace(
        'width="320"', 'width="220" height="220" x="255" y="75"', 1
    )
    mark = html.escape(transverse["bar_id"], quote=True)
    width_scale = 120 / diameter
    radius = transverse["centreline_diameter_mm"] * width_scale / 2
    bars = result.calculation["sections"][0]["checked_section"]["calculation"]["bars"]
    longitudinal = []
    for bar in bars:
        x = 60 + bar["x_from_left_mm"] * width_scale
        longitudinal.append(
            f'<line class="longitudinal-projection" data-bar-id="{html.escape(bar["bar_id"], quote=True)}" '
            f'x1="{x:.4f}" x2="{x:.4f}" y1="50" y2="470" stroke-width="{bar["diameter_mm"]*width_scale:.4f}"/>'
        )
    marks: list[str] = []
    if transverse["role"] == "tied":
        marks.extend(
            f'<line data-mark="{mark}" data-station-mm="{station:g}" '
            f'x1="{120-radius:.4f}" x2="{120+radius:.4f}" y1="{y(station):.4f}" y2="{y(station):.4f}"/>'
            for station in transverse["stations_mm"]
        )
    else:
        points = []
        phase = 0.0
        for start, _, pitch, turns in transverse["spiral_stages"]:
            steps = max(1, math.ceil(turns * 24))
            for index in range(steps + 1):
                turn = turns * index / steps
                points.append(
                    f"{120+radius*math.cos(2*math.pi*(phase+turn)):.3f},{y(start+pitch*turn):.4f}"
                )
            phase += turns
        marks.append(
            f'<polyline data-mark="{mark}" points="{" ".join(points)}" fill="none"/>'
        )
    attributes = shear_note = ""
    governor = result.calculation.get("governing_shear")
    if governor is not None:
        combination = html.escape(governor["combination_id"], quote=True)
        station = governor["station_mm"]
        plane = governor["shear_plane"]
        demand = governor["signed_demand_kn"]
        attributes = f' data-governing-shear="{combination}" data-governing-station-mm="{station:g}"'
        shear_note = (
            f'<line x1="173" x2="212" y1="{y(station):.4f}" y2="{y(station):.4f}" stroke="#965515"/>'
            f'<text x="255" y="378" font-size="13">Governing shear {combination} · {station:g} mm</text>'
            f'<text x="255" y="400" font-size="13">V{plane} {demand:+g} kN · {governor["utilization"]:.1%} utilized</text>'
        )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 530 510" role="img"{attributes}>
<title>{html.escape(request.identity.member_id or '')} circular column review elevation</title>
<desc>Input {input_hash}. Analysis {html.escape(request.basis.analysis_revision)}. Detail {html.escape(request.basis.detailing_revision)}.</desc>
<rect x="60" y="{y(length):.4f}" width="120" height="{length*scale:.4f}" fill="#f1f5f9" stroke="#334155"/>
<g stroke="#172b4d">{''.join(longitudinal)}</g>
<g stroke="#17616b" stroke-width="1.3">{''.join(marks)}</g>
{section}
<text x="255" y="307" font-size="12">Projected elevation · separate axis scales</text>
<text x="255" y="329" font-size="14">Diameter {diameter:g} mm</text>
<text x="255" y="352" font-size="14">Clear height {length:g} mm</text>{shear_note}</svg>"""


def _render_circular_lap_svg(
    result: Result,
    request: CircularColumnDetailingInputV1,
    input_hash: str,
    lap: dict[str, Any],
) -> str:
    """Render the admitted physical lap as its actual longitudinal pieces."""
    transverse = result.calculation["transverse"]
    assert transverse is not None
    length = request.geometry.unsupported_length_mm
    ends = request.end_detail
    total = length + ends.start_straight_mm + ends.end_straight_mm
    scale = 420 / total

    def y(station: float) -> float:
        return 470 - (station + ends.start_straight_mm) * scale

    def esc(value: object) -> str:
        return html.escape(str(value), quote=True)

    lap_id = esc(lap["lap_id"])
    overlap_start, overlap_end = lap["overlap_bounds_mm"]
    pieces = lap["pieces"]
    piece_spacing = 240 / (len(pieces) - 1)
    piece_marks = "".join(
        f'<line class="longitudinal-piece" data-bar-id="{esc(piece["bar_id"])}" '
        f'data-start-mm="{piece["start_mm"]:g}" data-end-mm="{piece["end_mm"]:g}" '
        f'x1="{82 + index * piece_spacing:g}" x2="{82 + index * piece_spacing:g}" '
        f'y1="{y(piece["start_mm"]):.4f}" y2="{y(piece["end_mm"]):.4f}"/>'
        f'<text class="bar-mark" data-bar-id="{esc(piece["bar_id"])}" '
        f'x="{86 + index * piece_spacing:g}" y="{y(piece["end_mm"])-4:.4f}" '
        f'font-size="10" stroke="none">{esc(piece["bar_id"])}</text>'
        for index, piece in enumerate(pieces)
    )
    rings = "".join(
        f'<line class="ring-station" data-mark="{esc(transverse["bar_id"])}" '
        f'data-station-mm="{station:g}" x1="65" x2="345" '
        f'y1="{y(station):.4f}" y2="{y(station):.4f}"/>'
        for station in transverse["stations_mm"]
    )
    bracket_stations = lap.get("lap_end_bracket_stations_mm", ())
    brackets = "".join(
        f'<line class="lap-bracket" data-lap-id="{lap_id}" data-station-mm="{station:g}" '
        f'x1="48" x2="362" y1="{y(station):.4f}" y2="{y(station):.4f}"/>'
        for station in bracket_stations
    )
    centres = lap["overlap_centres_from_column_centre_mm"]
    section_radius = 69.0
    section_scale = 2 * section_radius / request.geometry.diameter_mm
    bar_radius = request.reinforcement.bar_diameter_mm * section_scale / 2
    ring_radius = lap["ring_centreline_radius_mm"] * section_scale
    ring_width = transverse["diameter_mm"] * section_scale
    lower_mark, upper_mark = (f"{lap['bar_id']}-{side}" for side in ("L", "U"))

    def section(position: str, centre_x: float, excluded: str) -> str:
        marks = "".join(
            f'<circle class="overlap-position" data-position="{position}" '
            f'data-bar-id="{esc(bar_id)}" data-x-mm="{x:.9g}" data-y-mm="{y_coord:.9g}" '
            f'cx="{centre_x + x * section_scale:.3f}" '
            f'cy="{180 + y_coord * section_scale:.3f}" r="{bar_radius:.3f}">'
            f"<title>{esc(bar_id)}</title></circle>"
            for bar_id, (x, y_coord) in centres.items()
            if bar_id != excluded
        )
        visible_pair = " / ".join(
            esc(mark) for mark in (lower_mark, upper_mark) if mark != excluded
        )
        return (
            f'<g class="section-position" data-position="{position}">'
            f'<circle cx="{centre_x}" cy="180" r="{section_radius}" fill="#f8fafc" stroke="#334155"/>'
            f'<circle cx="{centre_x}" cy="180" r="{ring_radius:.3f}" fill="none" stroke="#17616b" stroke-width="{ring_width:.3f}"/>'
            f'<g fill="#172b4d">{marks}</g>'
            f'<text x="{centre_x}" y="98" text-anchor="middle" font-size="12">{position}</text>'
            f'<text x="{centre_x}" y="270" text-anchor="middle" font-size="12">{visible_pair}</text></g>'
        )

    circle_marks = "".join(
        (
            section("BELOW", 465, upper_mark),
            section("OVERLAP", 625, ""),
            section("ABOVE", 785, lower_mark),
        )
    )
    governors = result.calculation["governing_strength"]
    strength_note = "".join(
        f'<text class="strength-check" data-combination-id="{esc(row["combination_id"])}" '
        f'data-station-id="{esc(row["station_id"])}" data-station-mm="{row["station_mm"]:g}" '
        f'x="400" y="{334 + 20 * index}" font-size="12">{esc(row["combination_id"])} '
        f'{esc(row["station_id"])} · {esc(row["phase"].replace("_", " ").lower())} · '
        f'{row["utilization"]:.6f}</text>'
        for index, row in enumerate(governors[:3])
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 510" role="img"
 data-lap-id="{lap_id}" data-ring-mark="{esc(transverse["bar_id"])}">
<title>{esc(request.identity.member_id or '')} checked circular contact lap elevation</title>
<desc>Input {esc(input_hash)}. Analysis {esc(request.basis.analysis_revision)}. Detail {esc(request.basis.detailing_revision)}.</desc>
<rect x="60" y="{y(length):.4f}" width="290" height="{length * scale:.4f}" fill="#f1f5f9" stroke="#334155"/>
<rect class="lap-zone" data-lap-id="{lap_id}" data-start-mm="{overlap_start:g}" data-end-mm="{overlap_end:g}" x="60" y="{y(overlap_end):.4f}" width="290" height="{(overlap_end-overlap_start)*scale:.4f}" fill="#fef3c7"/>
<g stroke="#17616b" stroke-width="1.2">{rings}</g><g stroke="#965515" stroke-width="2">{brackets}</g>
<g stroke="#172b4d" stroke-width="2">{piece_marks}</g>
<line class="lap-bound" data-lap-id="{lap_id}" data-bound="start" x1="45" x2="365" y1="{y(overlap_start):.4f}" y2="{y(overlap_start):.4f}" stroke="#b91c1c"/>
<line class="lap-bound" data-lap-id="{lap_id}" data-bound="end" x1="45" x2="365" y1="{y(overlap_end):.4f}" y2="{y(overlap_end):.4f}" stroke="#b91c1c"/>
<text x="65" y="31" font-size="12">Developed elevation · Ø{request.geometry.diameter_mm:g} · {length:g} mm clear</text>
<text x="65" y="492" font-size="12">{esc(transverse["bar_id"])} stations · Ø{transverse["diameter_mm"]:g} @ checked grid</text>
{circle_marks}<text x="400" y="292" font-size="12">{lap_id} overlap {overlap_start:g}–{overlap_end:g} mm</text>
<text x="400" y="313" font-size="12">Governing transfer checks</text>{strength_note}
</svg>"""


def _shear_report(data: dict[str, Any]) -> str:
    if "shear_status" not in data:
        return ""
    status = data["shear_status"]
    governor = data["governing_shear"]
    if governor is None:
        return f"<h2>Single-plane shear</h2><p>{status}</p>"
    rows = "".join(
        f'<tr><th>{html.escape(row["combination_id"])}</th><td>{row["station_mm"]:g}</td>'
        f'<td>V{row["shear_plane"]} {row["signed_demand_kn"]:+g}</td><td>{row["vc_kn"]:.2f}</td>'
        f'<td>{row["vus_kn"]:.2f}</td><td>{row["capacity_kn"]:.2f}</td>'
        f'<td>{row["utilization"]:.4f}</td><td>{row["status"]}</td></tr>'
        for row in data["shear_rows"]
    )
    note = (
        "<p>Individual component failures only. Two-plane resistance is unresolved.</p>"
        if governor["component_only"]
        else ""
    )
    return (
        f'{note}<h2>Single-plane shear</h2><p>{status}. Governing shear {html.escape(governor["combination_id"])} '
        f'at {governor["station_mm"]:g} mm. V{governor["shear_plane"]} '
        f'{governor["signed_demand_kn"]:+g} kN. Resistance {governor["capacity_kn"]:.2f} kN.</p>'
        f'<p>Effective shear depth {governor["d_mm"]:g} mm and concrete area '
        f'{governor["effective_shear_area_mm2"]:.2f} mm². Table 20 cap {governor["crushing_kn"]:.2f} kN.</p>'
        f'<p>{html.escape(governor["ring_mark"])}. {governor["credited_legs"]} credited ring legs. '
        f'Pitch {governor["pitch_mm"]:g} mm against {governor["pitch_limit_mm"]:g} mm permitted.</p>'
        f"<table><thead><tr><th>Combination</th><th>Station (mm)</th><th>Signed shear (kN)</th>"
        f"<th>Vc (kN)</th><th>Vus (kN)</th><th>Resistance (kN)</th><th>Utilization</th>"
        f"<th>Status</th></tr></thead><tbody>{rows}</tbody></table>"
    )


def _lap_strength_report(data: dict[str, Any]) -> str:
    """Render physical lap geometry and checked transfer strength."""
    lap = data.get("lap") or data.get("lap_geometry")
    if lap is None:
        return ""
    stress = lap["minimum_gross_stress_nmm2"]
    compression = (
        f"Minimum gross-section compressive stress {stress:+.6f} N/mm²."
        if stress is not None
        else "Physical checks only. Transfer actions unavailable."
    )
    rows = "".join(
        f'<tr><th>{html.escape(row["station_id"])}</th><td>{html.escape(row["combination_id"])}</td>'
        f'<td>{html.escape(row["phase"])}</td><td>{row["station_mm"]:g}</td>'
        f'<td>{row["pu_kn"]:+g}</td><td>{row["mx_knm"]:+g}</td><td>{row["my_knm"]:+g}</td>'
        f'<td>{row["ratios"]["contour"]:.6f}</td><td>{row["ratios"]["direct_ray"]:.6f}</td>'
        f'<td>{row["ratios"]["minimum_eccentricity_x"]:.6f}</td>'
        f'<td>{row["ratios"]["minimum_eccentricity_y"]:.6f}</td>'
        f'<td>{html.escape(row["governing_check"])}</td><td>{row["utilization"]:.6f}</td>'
        f'<td>{row["status"]}</td></tr>'
        for row in data.get("strength_by_phase", ())
    )
    governing = "".join(
        f'<li>{html.escape(row["combination_id"])} {html.escape(row["station_id"])} '
        f'· {html.escape(row["phase"])} at '
        f'{row["station_mm"]:g} mm: {html.escape(row["governing_check"])} · '
        f'{row["utilization"]:.6f} · {row["status"]}</li>'
        for row in data.get("governing_strength", ())
    )
    ring_pitch = lap.get("maximum_lap_pitch_mm")
    pitch = (
        f'<p>Lap ring pitch {ring_pitch:g} mm · limit {lap["maximum_lap_ring_pitch_limit_mm"]:g} mm.</p>'
        if ring_pitch is not None
        else ""
    )
    basis = "".join(
        f"<li>{html.escape(reference)}</li>"
        for reference in (
            lap.get("compression_reference"),
            lap.get("lap_action_continuity_reference"),
        )
        if reference
    )
    return (
        f'<section class="lap-strength" data-lap-id="{html.escape(lap["lap_id"], quote=True)}">'
        f'<h2>Physical lap strength · {html.escape(lap["lap_id"])}</h2>'
        f'<p>{html.escape(lap["bar_id"])} at {lap["overlap_bounds_mm"][0]:g}–'
        f'{lap["overlap_bounds_mm"][1]:g} mm. Lap {lap["lap_provided_mm"]:g} mm '
        f'· required {lap["lap_required_mm"]:g} mm.</p>{pitch}'
        f'<p>Partner centre spacing {lap["contact_centre_distance_mm"]:g} mm · '
        f'unrelated bar clearance {lap["minimum_unrelated_clearance_mm"]:.3f} mm · '
        f'required {lap["minimum_required_unrelated_clearance_mm"]:g} mm.</p>'
        f'<p>Projected ring closure clearance {lap["closure_sector_projected_clearance_mm"]:.3f} mm. '
        f"{compression}</p>"
        f"<ul>{basis}</ul>"
        f"<table><thead><tr><th>Station ID</th><th>Combination</th><th>Layout</th>"
        f"<th>Station (mm)</th><th>P (kN)</th><th>Mx (kN·m)</th><th>My (kN·m)</th>"
        f"<th>Contour</th><th>Direct ray</th><th>Min. eccentricity x</th><th>Min. eccentricity y</th>"
        f"<th>Governing check</th><th>Utilization</th><th>Status</th></tr></thead>"
        f"<tbody>{rows}</tbody></table><h3>Governing physical checks</h3><ul>{governing}</ul></section>"
    )


def render_circular_detailing_html(result: Result) -> str:
    """Render current circular member checks and fabrication quantities.

    Parameters
    ----------
    result : CanonicalFamilyResultV1
        The checked circular detailing result.

    Returns
    -------
    str
        Standalone result-bound HTML.

    Raises
    ------
    TypeError
        The result belongs to another workflow.

    Examples
    --------
    See the circular member worked example.

    Limitations
    -----------
    Reuses the recorded results and withholds unqualified schedule outputs.

    Provenance
    ----------
    Preserves the same station, combination and bar evidence as JSON.
    """
    request, input_hash = _metadata(result)
    data = result.calculation
    drawing = render_circular_detailing_svg(result)
    schedule = render_circular_detailing_bbs_csv(result)
    schedule_html = (
        f"<pre>{html.escape(schedule)}</pre>" if schedule else "<p>BBS held.</p>"
    )
    rows = []
    for item, supplied in zip(data["sections"], request.actions, strict=False):
        checked = item["checked_section"]
        actions = checked["request"]["actions"]
        status = checked["envelope"]["engineering_status"]
        strength = checked["calculation"]["strength"]
        utilization = (
            f"{strength['governing_check']} · {strength['governing_ratio']:.6f}"
            if strength
            else "Unavailable"
        )
        factor = f"{strength['enhancement_factor']:g}" if strength else "—"
        rows.append(
            f"<tr><th>{html.escape(item['combination_id'])}</th><td>{actions['check_station_mm']:g}</td>"
            f"<td>{actions['pu_kn']:g}</td><td>{actions['mx_knm']:g}</td><td>{actions['my_knm']:g}</td>"
            f"<td>{supplied.vx_kn:g}</td><td>{supplied.vy_kn:g}</td>"
            f"<td>{html.escape(supplied.station_id or '—')}</td><td>{utilization}</td>"
            f"<td>{factor}</td><td>{status}</td></tr>"
        )
    issues = "".join(
        f"<li><code>{html.escape(issue.code)}</code> {html.escape(issue.message)}</li>"
        for issue in result.issues
    )
    limits = "".join(f"<li>{html.escape(limit)}</li>" for limit in result.limitations)
    transverse = data["transverse"]
    lap = data.get("lap")
    lap_requested = data.get("circular_lap_requested", bool(request.laps))
    drawing_html = drawing or "<p>Checked drawing withheld.</p>"
    admission_heading = (
        "Regular-cage admission diagnostics"
        if lap_requested
        else "Checked section actions"
    )
    lap_unavailable = (
        "<p>Transfer strength unavailable. The regular section checks are diagnostic only.</p>"
        if lap_requested and lap is None
        else ""
    )
    development = (
        f"Required straight development {data['end_required_mm']:.2f} mm at each end."
        if data["end_required_mm"] is not None
        else "Straight development unavailable for this concrete grade."
    )
    clearance = (
        f"<p>Transverse centreline diameter {transverse['centreline_diameter_mm']:g} mm. "
        f"End offsets {transverse['end_offsets_mm'][0]:g} and {transverse['end_offsets_mm'][1]:g} mm.</p>"
        f"<p>End-face clearances {transverse['start_face_clearance_mm']:g} mm at the start "
        f"and {transverse['end_face_clearance_mm']:g} mm at the end. "
        f"Required {transverse['required_end_clearance_mm']:g} mm from "
        f"<code>{html.escape(transverse['end_clearance_source'])}</code>.</p>"
        if transverse is not None
        else ""
    )
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Circular column detailing</title>
<h1>Circular column detailing · {html.escape(request.identity.member_id or '')}</h1>
<p>{_artifact_status_label(result)} · Qualified review required</p>
<p>Case {html.escape(request.identity.case_id)} · Input identity <code>{input_hash}</code>.
Analysis revision {html.escape(request.basis.analysis_revision)}. Current revision {html.escape(request.basis.current_analysis_revision)}.
Detail revision {html.escape(request.basis.detailing_revision)}.</p>
<p>{development}</p>{clearance}
{_lap_strength_report(data)}{lap_unavailable}
<h2>{admission_heading}</h2>
<table><thead><tr><th>Combination</th><th>Station (mm)</th><th>P (kN)</th><th>Mx (kN·m)</th>
<th>My (kN·m)</th><th>Vx (kN)</th><th>Vy (kN)</th><th>Station ID</th><th>Governing check · utilization</th><th>Spiral factor</th><th>Section status</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
{_shear_report(data)}{drawing_html}{schedule_html}<ul>{issues}{limits}</ul></html>"""
