"""Check supplied short tied column actions and project one physical schedule."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, replace
from itertools import pairwise
from math import fsum, isclose, pi
from typing import Any, Literal, TypeVar

from structural_lib.codes.is456.beam.shear import _minimum_vertical_stirrup_pitch_mm
from structural_lib.codes.is456.column.member_detailing import (
    ordinary_column_shear,
    straight_column_bond_lengths,
)
from structural_lib.codes.is456.column.positioned_biaxial import (
    PositionedColumnBar,
    positioned_biaxial_strength,
)
from structural_lib.codes.is456.column.positioned_cage import outer_row_setback_mm
from structural_lib.codes.is456.common.bond import (
    MAX_LAP_DIAMETER_MM,
    compression_contact_lap_mm,
    stagger_distance_mm,
)
from structural_lib.core.data_types import EndCondition
from structural_lib.core.result_contract import (
    EngineeringStatus,
    FreshnessStatus,
    StructuralIssueV1,
)
from structural_lib.services.bbs import calculate_bar_weight
from structural_lib.services.canonical_family import (
    CanonicalFamilyResultV1,
    canonical_family_result,
    require_request_type,
)
from structural_lib.services.column_contact_splice import (
    ContactSplice,
    check_contact_splice,
)
from structural_lib.services.column_member import combined_column_status
from structural_lib.services.column_mixed_contact_splice import (
    _check_mixed_contact_splice,
    _mixed_splice_link,
)
from structural_lib.services.column_positioned_member import (
    check_positioned_rectangular_member,
    evaluate_positioned_rectangular_cage,
)
from structural_lib.services.column_slender_member import (
    _check_slender_rectangular_member,
    _slender_section_strength,
)
from structural_lib.services.column_tied_member import (
    check_tied_rectangular_member,
    evaluate_tied_rectangular_cage,
)
from structural_lib.services.contracts.column_member import (
    ColumnClosedTieV1,
    PositionedColumnCageV1,
    PositionedRectangularColumnInputV1,
    RectangularColumnActionsV1,
    RectangularColumnCageV1,
    TiedRectangularColumnInputV1,
)
from structural_lib.services.contracts.column_member_detailing import (
    ColumnDetailingActionV1,
    ColumnMemberDetailingInputV1,
    ColumnTieZoneV1,
    PositionedColumnMemberDetailingInputV1,
    SlenderColumnMemberDetailingInputV1,
)
from structural_lib.services.contracts.column_slender import (
    SlenderRectangularColumnInputV1,
)
from structural_lib.services.contracts.common import _validate_copied_input

WORKFLOW = "is456.column.member-detailing/v1"
Result = CanonicalFamilyResultV1[dict[str, Any]]
DetailingRequest = (
    ColumnMemberDetailingInputV1
    | PositionedColumnMemberDetailingInputV1
    | SlenderColumnMemberDetailingInputV1
)
PositionedBars = tuple[PositionedColumnBar, ...]
_Record = Callable[..., None]
_PASS = EngineeringStatus.PASS
_FAIL = EngineeringStatus.FAIL
_HOLD = EngineeringStatus.HOLD
_BOND = "IS 456:2000 Cl. 26.2.1 and 26.2.5.1"
_TIE = "IS 456:2000 Cl. 26.5.3.2 and declared project tie placement"
_SHEAR = "IS 456:2000 Cl. 40.1–40.4 and Tables 19–20"
_TWO_PLANE_BASIS = "bounded shared-transverse-reinforcement allocation v1"
_TWO_PLANE_CHECK = "COLUMN.TWO_PLANE_SHARED_REINFORCEMENT"
_TWO_PLANE_SOURCE = "Declared COL07 shared closed-hoop allocation"
MINIMUM_SHEAR_LINK_CHECK = "COLUMN.SHEAR_MINIMUM_REINFORCEMENT"


_Cage = TypeVar("_Cage", RectangularColumnCageV1, PositionedColumnCageV1)


def _zone_cage(steel: _Cage, zone: ColumnTieZoneV1 | None) -> _Cage:
    if zone is None:
        # No local pitch is known. Retain the longitudinal section without
        # crediting a default hoop, link path or shear resistance.
        return steel.model_copy(update={"tie": None, "cross_ties": ()})
    if steel.tie is None:
        return steel
    return steel.model_copy(
        update={"tie": steel.tie.model_copy(update={"spacing_mm": zone.pitch_mm})}
    )


def _hoop_grid(
    request: DetailingRequest, zones: list[ColumnTieZoneV1], record: _Record
) -> list[float]:
    ends = request.end_detail
    length = request.geometry.unsupported_length_mm
    offset = ends.end_hoop_offset_mm
    if not (
        isclose(zones[0].start_mm, offset, rel_tol=0, abs_tol=1e-7)
        and isclose(zones[-1].end_mm, length - offset, rel_tol=0, abs_tol=1e-7)
        and all(
            isclose(left.end_mm, right.start_mm, rel_tol=0, abs_tol=1e-7)
            for left, right in pairwise(zones)
        )
    ):
        record(
            "COLUMN.TIE_ZONE_COVERAGE",
            _FAIL,
            "tie_zones",
            "Zones must meet without gaps or overlaps from the first to last declared hoop level.",
            _TIE,
        )
        return []
    positions: list[float] = []
    for zone in zones:
        intervals = (zone.end_mm - zone.start_mm) / zone.pitch_mm
        count = round(intervals)
        if count < 1 or not isclose(intervals, count, rel_tol=0, abs_tol=1e-7):
            record(
                "COLUMN.TIE_ZONE_GRID",
                _FAIL,
                "tie_zones",
                f"Pitch does not place hoops at both ends of {zone.zone_id}.",
                _TIE,
            )
            return []
        # The next zone supplies the shared boundary level.
        positions.extend(zone.start_mm + i * zone.pitch_mm for i in range(count))
    positions.append(zones[-1].end_mm)

    tie = request.reinforcement.tie
    if tie is not None:
        link_offset = max(
            (link.station_offset_mm for link in request.reinforcement.cross_ties),
            default=0.0,
        )
        if isinstance(request, PositionedColumnMemberDetailingInputV1):
            clearance = offset - max(
                [tie.diameter_mm / 2]
                + [
                    link.station_offset_mm + link.diameter_mm / 2
                    for link in request.reinforcement.cross_ties
                ]
            )
        else:
            clearance = offset - link_offset - tie.diameter_mm / 2
        passed = (
            offset <= ends.max_end_hoop_offset_mm
            and clearance >= ends.end_face_clearance_mm
        )
        record(
            "COLUMN.TIE_END_PLACEMENT",
            _PASS if passed else _FAIL,
            "end_detail",
            "Check the first hoop and the last link against the supplied end placement limits.",
            _TIE,
            actual_min_clearance_mm=clearance,
            required_clearance_mm=ends.end_face_clearance_mm,
            end_hoop_offset_mm=offset,
            maximum_end_hoop_offset_mm=ends.max_end_hoop_offset_mm,
        )
    return positions


def _check_laps(
    request: DetailingRequest,
    zones: list[ColumnTieZoneV1],
    bar_ids: set[str],
    required_mm: float,
    diameter: float,
    record: _Record,
) -> list[dict[str, Any]]:
    if not request.laps:
        return []
    window = request.approved_lap_zone
    laps = sorted(request.laps, key=lambda row: (row.start_mm + row.end_mm, row.lap_id))
    seen: set[str] = set()
    details = []
    for lap in laps:
        path = f"laps.{lap.lap_id}"
        ids = set(lap.bar_ids)
        if ids - bar_ids or seen & ids:
            record(
                "COLUMN.LAP_BAR_ID",
                _FAIL,
                path,
                "Each lap must refer to existing bars, each spliced at most once.",
                _BOND,
            )
        seen.update(ids)
        if diameter > MAX_LAP_DIAMETER_MM:
            record(
                "COLUMN.LAP_DIAMETER",
                _FAIL,
                path,
                "A lapped bar exceeds the 32 mm limit.",
                "IS 456:2000 Cl. 26.2.5.1(a), Amendment 3",
            )
        elif lap.stress_basis != "compression":
            record(
                "COLUMN.LAP_SCOPE",
                _HOLD,
                path,
                "This check admits only declared equal-bar compression laps up to 32 mm.",
                _BOND,
            )
        else:
            length = lap.end_mm - lap.start_mm
            record(
                "COLUMN.LAP_LENGTH",
                _PASS if length >= required_mm else _FAIL,
                path,
                "Check the supplied overlap against the unrounded compression lap length.",
                _BOND,
                actual_mm=length,
                required_mm=required_mm,
            )
        if window is None:
            record(
                "COLUMN.LAP_ZONE_REQUIRED",
                _HOLD,
                path,
                "Supply the project-approved splice window and tie limit.",
                _BOND,
            )
        elif not (window.start_mm <= lap.start_mm < lap.end_mm <= window.end_mm):
            record(
                "COLUMN.LAP_LOCATION",
                _FAIL,
                path,
                "The lap extends outside the approved splice window.",
                window.reference,
            )
        else:
            pitches = [
                zone.pitch_mm
                for zone in zones
                if zone.start_mm <= lap.end_mm and zone.end_mm >= lap.start_mm
            ]
            if (
                not pitches
                or lap.start_mm < zones[0].start_mm
                or lap.end_mm > zones[-1].end_mm
            ):
                record(
                    "COLUMN.LAP_TIE_PITCH",
                    _FAIL,
                    path,
                    "The tie grid must cover the whole lap.",
                    _TIE,
                )
            else:
                pitch = max(pitches)
                record(
                    "COLUMN.LAP_TIE_PITCH",
                    _PASS if pitch <= window.max_tie_pitch_mm else _FAIL,
                    path,
                    "The whole splice uses the supplied lap-zone pitch limit.",
                    window.reference,
                    actual_mm=pitch,
                    limit_mm=window.max_tie_pitch_mm,
                )
        details.append(
            {
                **lap.model_dump(),
                "provided_mm": lap.end_mm - lap.start_mm,
                "required_mm": required_mm,
            }
        )
    for left, right in pairwise(laps):
        distance = (right.start_mm + right.end_mm - left.start_mm - left.end_mm) / 2
        if distance < stagger_distance_mm(required_mm):
            record(
                "COLUMN.LAP_STAGGER",
                _FAIL,
                f"laps.{right.lap_id}",
                "Lap group centres need at least 1.3 times the required lap length.",
                _BOND,
                actual_mm=distance,
                required_mm=stagger_distance_mm(required_mm),
            )
    max_count = max(
        sum(
            len(lap.bar_ids)
            for lap in laps
            if lap.start_mm <= row.start_mm <= lap.end_mm
        )
        for row in laps
    )
    if max_count > len(bar_ids) / 2:
        record(
            "COLUMN.LAP_BAR_FRACTION",
            _FAIL,
            "laps",
            "This profile limits simultaneous splices to half the bars.",
            _BOND,
            simultaneous_bars=max_count,
            total_bars=len(bar_ids),
        )
    return details


def _check_actions(
    request: DetailingRequest,
    zones: list[ColumnTieZoneV1],
    grid: list[float],
    valid_zones: set[str],
    record: _Record,
    splice: ContactSplice | None = None,
) -> list[dict[str, Any]]:
    geometry, steel, materials = (
        request.geometry,
        request.reinforcement,
        request.materials,
    )
    tie = steel.tie
    rows = []
    for i, action in enumerate(request.actions):
        station = action.check_station_mm
        path = f"actions.{i}"
        matching = [zone for zone in zones if zone.start_mm <= station <= zone.end_mm]
        summary: dict[str, Any] = {
            "combination_id": action.combination_id,
            "station_mm": station,
            "action": action.model_dump(),
            "section": None,
            "shear": None,
        }
        rows.append(summary)
        zone = (
            max(matching, key=lambda item: item.pitch_mm) if grid and matching else None
        )
        if zone is None:
            record(
                "COLUMN.SHEAR_ZONE_REQUIRED",
                _HOLD,
                path,
                "The station needs a resolved tie interval within the grid.",
                _TIE,
            )
        else:
            summary["zone_id"] = zone.zone_id
        actions = RectangularColumnActionsV1.model_validate(
            action.model_dump(exclude={"combination_id", "vx_kn", "vy_kn"})
        )
        if isinstance(request, PositionedColumnMemberDetailingInputV1):
            local = check_positioned_rectangular_member(
                PositionedRectangularColumnInputV1(
                    identity=request.identity,
                    geometry=request.geometry,
                    materials=materials,
                    reinforcement=_zone_cage(request.reinforcement, zone),
                    actions=actions,
                )
            )
        else:
            local = check_tied_rectangular_member(
                TiedRectangularColumnInputV1(
                    identity=request.identity,
                    geometry=request.geometry,
                    materials=materials,
                    reinforcement=_zone_cage(request.reinforcement, zone),
                    actions=actions,
                )
            )
        identity = local.envelope.result_identity
        assert identity is not None
        strength = local.calculation["strength"]
        summary["section"] = {
            "status": local.engineering_status.value,
            "strength_status": local.calculation["strength_status"].value,
            "restraint_status": local.calculation["restraint_status"].value,
            "input_hash": identity.input_hash,
            "utilization": strength["governing_ratio"] if strength else None,
        }
        if splice is not None and strength is not None:
            layouts = {}
            if station <= splice.end_mm:
                layouts["lower"] = strength
            mixed_splice = isinstance(splice.upper, tuple)
            if station >= splice.start_mm:
                section_inputs = {
                    "b_mm": geometry.b_mm,
                    "D_mm": geometry.D_mm,
                    "unsupported_length_mm": geometry.unsupported_length_mm,
                    "pu_kn": action.pu_kn,
                    "mx_knm": action.mx_knm,
                    "my_knm": action.my_knm,
                    "fck_nmm2": materials.fck_nmm2,
                    "fy_nmm2": materials.fy_nmm2,
                }
                # Moving even one symmetric pair breaks the section symmetry.
                # Solve for zero cross moment on each signed principal ray.
                upper_strength = positioned_biaxial_strength(
                    **section_inputs, bars=splice.upper_bars
                )
                upper: dict[str, Any] = (
                    asdict(upper_strength)
                    if upper_strength is not None
                    else {"governing_ratio": None}
                )
                if upper_strength is not None and not mixed_splice:
                    # Retain the short tied result's x/y keys for the supplied signs.
                    for axis, moment in (("x", action.mx_knm), ("y", action.my_knm)):
                        upper["axes"][axis] = upper["axes"][
                            axis + ("_negative" if moment < 0 else "_positive")
                        ]
                layouts["upper"] = upper
            ratios = [layout["governing_ratio"] for layout in layouts.values()]
            utilization = max(
                (ratio for ratio in ratios if ratio is not None), default=None
            )
            if action.pu_kn >= strength["puz_kn"] or (
                utilization is not None and utilization > 1
            ):
                status = _FAIL
            elif any(ratio is None for ratio in ratios):
                status = _HOLD
            else:
                status = _PASS
            restraint_status = local.calculation["restraint_status"]
            summary["section"] = {
                "status": combined_column_status(status, restraint_status).value,
                "strength_status": status.value,
                "restraint_status": restraint_status.value,
                "input_hash": None,
                "utilization": utilization,
                "splice_layouts": layouts,
            }
            if layouts:
                summary["section"]["governing_layout"] = next(
                    (
                        label
                        for label, layout in layouts.items()
                        if utilization is not None
                        and layout["governing_ratio"] == utilization
                    ),
                    None,
                )
            record(
                "COLUMN.LAP_SECTION_STRENGTH",
                status,
                path,
                "Check the applicable transfer layouts without crediting both partners.",
                "IS 456:2000 Cl. 39.6 and checked contact assembly",
            )
        if local.engineering_status is not _PASS:
            for check in local.calculation["checks"]:
                if (
                    splice is not None
                    and strength is not None
                    and check["code"]
                    in {"COLUMN.PM_STRENGTH", "COLUMN.PM_BASIS", "COLUMN.AXIAL_LIMIT"}
                ):
                    # The applicable transfer layouts above own the strength decision.
                    continue
                if check["status"] is _PASS:
                    continue
                if zone is None and check["code"] == "COLUMN.TIE_REQUIRED":
                    # The missing local interval is already reported above.
                    continue
                record(
                    check["code"],
                    check["status"],
                    path,
                    check["message"],
                    check.get(
                        "source_reference", "Physical tied rectangular member check"
                    ),
                )
        if (
            zone is not None
            and tie is not None
            and all(item.zone_id in valid_zones for item in matching)
        ):
            summary["shear"] = _check_rectangular_shear(
                request, action, zone, path, record, splice
            )
    return rows


def _check_rectangular_shear(
    request: DetailingRequest,
    action: ColumnDetailingActionV1,
    zone: ColumnTieZoneV1,
    path: str,
    record: _Record,
    splice: ContactSplice | None = None,
) -> dict[str, Any] | None:
    two_plane = bool(action.vx_kn and action.vy_kn)
    admitted = not two_plane or _admit_two_plane_shear(request, path, record)
    if request.materials.fck_nmm2 not in (20, 25, 30, 35, 40):
        record(
            "COLUMN.SHEAR_MATERIAL",
            _HOLD,
            path,
            "The shear profile uses the M20–M40 tabulated grade columns.",
            _SHEAR,
        )
        return None
    if not two_plane:
        return _check_shear_plane(
            request, action, zone, "x" if action.vx_kn else "y", path, record, splice
        )

    # Even without an admitted interaction, one component can fail with
    # the entire hoop. Never credit two separate passes as a combined pass.
    if not admitted and (
        request.basis.analysis_revision != request.basis.current_analysis_revision
        or request.basis.action_source_reference is None
    ):
        return None
    planes = []
    directions: tuple[Literal["x", "y"], ...] = ("x", "y")
    for direction in directions:
        plane = _check_shear_plane(
            request,
            action,
            zone,
            direction,
            f"{path}.v{direction}_kn",
            record,
            splice,
            shared_hoop=True,
        )
        if plane is None:
            return None
        planes.append(plane)
    return _shared_hoop_result(planes, path, record) if admitted else None


def _shared_hoop_result(
    planes: list[dict[str, Any]], path: str, record: _Record
) -> dict[str, Any]:
    """Allocate one closed hoop across the two simultaneous nonzero demands."""
    interaction = None
    if all(plane["link_spacing_pass"] for plane in planes):
        interaction = fsum(plane["utilization"] for plane in planes)
        record(
            _TWO_PLANE_CHECK,
            _PASS if interaction <= 1 else _FAIL,
            path,
            "Sum the two demand-to-capacity ratios for the same closed hoop at this station.",
            _TWO_PLANE_SOURCE,
            interaction_basis=_TWO_PLANE_BASIS,
            utilization=interaction,
            limit=1.0,
        )
    failed_plane = max(
        (plane for plane in planes if plane["status"] == _FAIL.value),
        key=lambda plane: (
            not plane["link_spacing_pass"],
            (
                plane["utilization"]
                if plane["link_spacing_pass"]
                else plane["pitch_mm"] / plane["pitch_limit_mm"]
            ),
        ),
        default=None,
    )
    status = (
        _FAIL
        if failed_plane is not None or (interaction is not None and interaction > 1)
        else _PASS
    )
    return {
        "direction": "xy",
        "planes": planes,
        "status": status.value,
        "interaction_basis": _TWO_PLANE_BASIS,
        "interaction_utilization": interaction,
        "interaction_limit": 1.0,
        "utilization": (
            interaction
            if interaction is not None
            else max(plane["utilization"] for plane in planes)
        ),
        "governing_check": (
            failed_plane["governing_check"]
            if failed_plane is not None
            else _TWO_PLANE_CHECK
        ),
    }


def _admit_two_plane_shear(
    request: DetailingRequest, path: str, record: _Record
) -> bool:
    if (
        not isinstance(request, ColumnMemberDetailingInputV1)
        or request.reinforcement.layout != "eight_bar"
        or request.laps
        or not request.geometry.braced
    ):
        record(
            "COLUMN.COMBINED_SHEAR",
            _HOLD,
            path,
            "The bounded interaction requires the short braced, continuous eight-bar rectangular member profile.",
            _TWO_PLANE_SOURCE,
        )
        return False
    basis = request.basis
    if (
        basis.action_source_reference is None
        or basis.analysis_revision != basis.current_analysis_revision
    ):
        # The member's existing source and revision checks own these HOLDs.
        return False
    if basis.two_plane_interaction_basis != _TWO_PLANE_BASIS:
        record(
            "COLUMN.COMBINED_SHEAR",
            _HOLD,
            path,
            "Simultaneous nonzero shears require the admitted two-plane interaction basis.",
            _TWO_PLANE_SOURCE,
        )
        record(
            "COLUMN.TWO_PLANE_INTERACTION_BASIS_HELD",
            _HOLD,
            "basis.two_plane_interaction_basis",
            f"Declare {_TWO_PLANE_BASIS} for this shared closed hoop.",
            _TWO_PLANE_SOURCE,
        )
        return False
    return True


def _check_shear_plane(
    request: DetailingRequest,
    action: ColumnDetailingActionV1,
    zone: ColumnTieZoneV1,
    direction: Literal["x", "y"],
    path: str,
    record: _Record,
    splice: ContactSplice | None = None,
    *,
    shared_hoop: bool = False,
) -> dict[str, Any] | None:
    geometry, steel, materials = (
        request.geometry,
        request.reinforcement,
        request.materials,
    )
    tie = steel.tie
    assert tie is not None
    if direction == "x":
        width, depth, demand = geometry.D_mm, geometry.b_mm, action.vx_kn
    else:
        width, depth, demand = geometry.b_mm, geometry.D_mm, action.vy_kn
    if isinstance(steel, PositionedColumnCageV1):
        offset = outer_row_setback_mm(
            tuple(PositionedColumnBar(**bar.model_dump()) for bar in steel.bars),
            geometry.b_mm,
            geometry.D_mm,
            steel.nominal_cover_mm + tie.diameter_mm,
            direction,
        )
        if offset is None:
            record(
                "COLUMN.SHEAR_SETBACK_HELD",
                _HOLD,
                path,
                "Outer bars are required for the effective shear depth.",
                _SHEAR,
            )
            return None
        setback = offset
    else:
        setback = steel.bar_center_offset_mm
    if (
        direction == "y"
        and splice is not None
        and action.check_station_mm >= splice.start_mm
    ):
        if splice.y_plane_setback_mm is not None:
            setback = max(setback, splice.y_plane_setback_mm)
    return _hoop_plane(
        direction=direction,
        width=width,
        d_mm=depth - setback,
        demand=demand,
        gross_area_mm2=geometry.b_mm * geometry.D_mm,
        pu_kn=action.pu_kn,
        fck_nmm2=materials.fck_nmm2,
        tie=tie,
        tie_fy_nmm2=request.tie_fy_nmm2,
        pitch_mm=zone.pitch_mm,
        path=path,
        record=record,
        shared_hoop=shared_hoop,
    )


def _hoop_plane(
    *,
    direction: str,
    width: float,
    d_mm: float,
    demand: float,
    gross_area_mm2: float,
    pu_kn: float,
    fck_nmm2: float,
    tie: ColumnClosedTieV1,
    tie_fy_nmm2: float,
    pitch_mm: float,
    path: str,
    record: _Record,
    shared_hoop: bool,
) -> dict[str, Any]:
    """One plane at a declared pitch. The caller establishes actual zone coverage."""
    shear = ordinary_column_shear(
        width_mm=width,
        d_mm=d_mm,
        gross_area_mm2=gross_area_mm2,
        pu_kn=pu_kn,
        vu_kn=demand,
        fck_nmm2=fck_nmm2,
        hoop_diameter_mm=tie.diameter_mm,
        hoop_fy_nmm2=tie_fy_nmm2,
        pitch_mm=pitch_mm,
    )
    hoop_area = pi * tie.diameter_mm**2 / 2
    geometric_limit = min(0.75 * shear.d_mm, 300.0)
    minimum_steel_limit = (
        _minimum_vertical_stirrup_pitch_mm(width, hoop_area, tie_fy_nmm2)
        if demand
        else None
    )
    geometry_ok = pitch_mm <= geometric_limit
    minimum_steel_ok = minimum_steel_limit is None or pitch_mm <= minimum_steel_limit
    spacing_ok = geometry_ok and minimum_steel_ok
    if demand or not geometry_ok:
        record(
            "COLUMN.SHEAR_LINK_SPACING",
            _PASS if geometry_ok else _FAIL,
            path,
            "Check the hoop pitch against the geometric vertical reinforcement limit in this plane.",
            "IS 456:2000 Cl. 26.5.1.5",
            actual_mm=pitch_mm,
            limit_mm=geometric_limit,
        )
    if minimum_steel_limit is not None:
        record(
            MINIMUM_SHEAR_LINK_CHECK,
            _PASS if minimum_steel_ok else _FAIL,
            path,
            f"Hoop pitch {pitch_mm:g} mm against {minimum_steel_limit:.3f} mm permitted by minimum shear reinforcement.",
            "IS 456:2000 Cl. 26.5.1.6",
            actual_mm=pitch_mm,
            limit_mm=minimum_steel_limit,
        )
    if abs(demand) > shear.crushing_kn:
        code = "COLUMN.SHEAR_CRUSHING"
    else:
        code = "COLUMN.SHEAR_CAPACITY"
    status = _PASS if shear.utilization <= 1 else _FAIL
    record(
        code,
        status,
        path,
        f"Check V{direction} = {demand:g} kN against {shear.capacity_kn:.6f} kN from the two closed hoop legs and concrete.",
        _SHEAR,
        **(
            {
                "signed_demand_kn": demand,
                "capacity_kn": shear.capacity_kn,
                "utilization": shear.utilization,
            }
            if shared_hoop
            else {}
        ),
    )
    return {
        "direction": direction,
        "demand_kn": demand,
        "status": (status if spacing_ok else _FAIL).value,
        "credited_hoop_id": tie.tie_id,
        "credited_legs": 2,
        **asdict(shear),
        **(
            {
                "effective_hoop_area_mm2": hoop_area,
                "concrete_crushing_stress_nmm2": shear.crushing_kn
                * 1000
                / (width * shear.d_mm),
            }
            if shared_hoop
            else {}
        ),
        **(
            {
                "pitch_limit_mm": min(geometric_limit, minimum_steel_limit),
                "geometric_pitch_limit_mm": geometric_limit,
                "minimum_shear_reinforcement_pitch_limit_mm": minimum_steel_limit,
                "link_spacing_pass": spacing_ok,
                "governing_check": (
                    code
                    if spacing_ok
                    else (
                        MINIMUM_SHEAR_LINK_CHECK
                        if minimum_steel_limit < geometric_limit
                        else "COLUMN.SHEAR_LINK_SPACING"
                    )
                ),
            }
            if minimum_steel_limit is not None
            else {}
        ),
    }


def _slender_actions_match(request: SlenderColumnMemberDetailingInputV1) -> bool:
    second_order = request.second_order
    required = {
        (
            second_order.combination_id,
            row.station_mm,
            second_order.pu_kn,
            row.mx_knm,
            row.my_knm,
        )
        for row in second_order.stations
    }
    supplied = {
        (row.combination_id, row.check_station_mm, row.pu_kn, row.mx_knm, row.my_knm)
        for row in request.actions
    }
    return supplied == required


def _slender_detailing_actions(
    request: SlenderColumnMemberDetailingInputV1,
    zones: list[ColumnTieZoneV1],
    grid: list[float],
    zone_status: dict[str, EngineeringStatus],
    record: _Record,
    splice: ContactSplice | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    if not _slender_actions_match(request):
        record(
            "COLUMN.SLENDER_DETAIL_ACTIONS_HELD",
            _HOLD,
            "actions",
            "The physical check rows must match the supplied second-order axial force and moments.",
            "Declared COL04 action basis",
        )
        return [], None

    second_order = request.second_order
    # COL07 controls the physical pitch in every zone. The nominal section
    # pitch must not overrule the member grid or add credit for missing ties.
    widest = max(zones, key=lambda zone: zone.pitch_mm) if grid else None
    section_request = SlenderRectangularColumnInputV1(
        identity=request.identity,
        geometry=request.restraint,
        materials=request.materials,
        reinforcement=_zone_cage(request.reinforcement, widest),
        actions=second_order,
        analysis_revision=request.basis.analysis_revision,
        current_analysis_revision=request.basis.current_analysis_revision,
    )
    result = _check_slender_rectangular_member(
        section_request,
        end_condition=EndCondition[request.geometry.end_condition],
        strength_station_ids=(
            {
                row.station_id
                for row in second_order.stations
                if row.station_mm <= splice.end_mm
            }
            if splice is not None
            else None
        ),
    )
    for check in result.calculation["checks"]:
        if check["status"] is not _PASS:
            record(
                check["code"],
                check["status"],
                check["path"],
                check["message"],
                check.get("source_reference", "Checked COL04 member"),
            )
    section = result.calculation["strength"] or result.calculation["partial_strength"]
    action_status = result.calculation["action_status"]
    upper_section = None
    if splice is not None and result.calculation["section_eligible"]:
        assert not isinstance(splice.upper, tuple)
        upper_bars = splice.upper_bars
        upper_rows = {
            identifier: row
            for identifier, row in result.calculation["action_rows"].items()
            if row["station_mm"] >= splice.start_mm
        }

        def record_upper(
            code: str, status: EngineeringStatus, path: str, message: str, **values: Any
        ) -> None:
            source = values.pop(
                "source_reference", "Checked COL04 upper contact layout"
            )
            record(code, status, f"lap_layouts.upper.{path}", message, source, **values)

        _, upper_section = _slender_section_strength(
            section_request,
            upper_bars,
            upper_rows,
            record_upper,
            complete=action_status is _PASS,
        )
    section_identity = result.envelope.result_identity
    assert section_identity is not None
    ids = {row.station_mm: row.station_id for row in second_order.stations}
    rows = []
    for index, action in enumerate(request.actions):
        station = action.check_station_mm
        station_id = ids[station]
        path = f"actions.{index}"
        matching = [zone for zone in zones if zone.start_mm <= station <= zone.end_mm]
        # The end offsets use the adjacent restraint grid. A nonzero shear
        # still needs a physical interval containing the cut.
        adjacent = matching or [zones[0] if station < zones[0].start_mm else zones[-1]]
        restraint_status = (
            combined_column_status(*(zone_status[z.zone_id] for z in adjacent))
            if grid
            else _HOLD
        )
        checked_row = section["evaluated"].get(station_id) if section else None
        local_ratio = checked_row["governing_ratio"] if checked_row else None
        strength_status = (
            result.calculation["strength_status"]
            if section is None
            else _HOLD if local_ratio is None else _FAIL if local_ratio > 1 else _PASS
        )
        summary: dict[str, Any] = {
            "combination_id": action.combination_id,
            "station_id": station_id,
            "station_mm": station,
            "action": action.model_dump(),
            "section": {
                "status": combined_column_status(
                    strength_status, restraint_status, action_status
                ).value,
                "strength_status": strength_status.value,
                "restraint_status": restraint_status.value,
                "input_hash": section_identity.input_hash,
                "utilization": local_ratio,
                "governing_check": (
                    checked_row["governing_check"] if checked_row else None
                ),
            },
            "shear": None,
        }
        if splice is not None:
            inside_overlap = splice.start_mm <= station <= splice.end_mm
            layouts = {}
            for label, strength in (("lower", section), ("upper", upper_section)):
                if strength is None or station_id not in strength["evaluated"]:
                    continue
                checked = strength["evaluated"][station_id]
                layouts[label] = {
                    "physical_phase": (
                        f"OVERLAP_{label.upper()}"
                        if inside_overlap
                        else f"{label.upper()}_ONLY"
                    ),
                    "governing_ratio": checked["governing_ratio"],
                    "governing_check": checked["governing_check"],
                    "contour_ratio": checked["contour_ratio"],
                    "direct_ratio": checked["direct_ratio"],
                    "puz_kn": strength["puz_kn"],
                    "alpha_n": strength["alpha_n"],
                    "axes": strength["axes"],
                    "minimum_eccentricity_ratios": strength[
                        "minimum_eccentricity_ratios"
                    ],
                }
            governing_layout = max(
                layouts,
                key=lambda label: layouts[label]["governing_ratio"],
                default=None,
            )
            utilization = (
                layouts[governing_layout]["governing_ratio"]
                if governing_layout is not None
                else None
            )
            expected_layouts = int(station <= splice.end_mm) + int(
                station >= splice.start_mm
            )
            layout_status = (
                _FAIL
                if utilization is not None and utilization > 1
                else _HOLD if len(layouts) < expected_layouts else _PASS
            )
            status = combined_column_status(
                layout_status, restraint_status, action_status
            )
            physical_phase = (
                layouts[governing_layout]["physical_phase"]
                if governing_layout is not None
                else None
            )
            summary["section"] = {
                "status": status.value,
                "strength_status": layout_status.value,
                "restraint_status": restraint_status.value,
                "governing_check": (
                    layouts[governing_layout]["governing_check"]
                    if governing_layout
                    else None
                ),
                "input_hash": None,
                "utilization": utilization,
                "splice_layouts": layouts,
                "governing_layout": governing_layout,
                "physical_phase": physical_phase,
            }
            record(
                "COLUMN.LAP_SECTION_STRENGTH",
                status,
                path,
                "Check the applicable physical transfer layouts with the signed second-order row and credit only one partner per pair.",
                "IS 456:2000 Cl. 39.6–39.7 and checked contact assembly",
                station_id=station_id,
                governing_layout=governing_layout,
                physical_phase=physical_phase,
                actual=utilization,
                limit=1.0,
            )
        rows.append(summary)
        if (
            not (action.vx_kn or action.vy_kn)
            or result.envelope.freshness_status is FreshnessStatus.STALE
            or request.basis.action_source_reference is None
        ):
            continue
        if not grid or not matching:
            record(
                "COLUMN.SHEAR_ZONE_REQUIRED",
                _HOLD,
                path,
                "A nonzero shear row needs a resolved tie interval within the grid.",
                _TIE,
            )
            continue
        zone = max(matching, key=lambda item: item.pitch_mm)
        summary["zone_id"] = zone.zone_id
        if request.reinforcement.tie is not None and restraint_status is _PASS:
            summary["shear"] = _check_rectangular_shear(
                request, action, zone, path, record
            )
    return rows, result.to_dict()


def _bar_schedule(
    request: DetailingRequest,
    bars: list[dict[str, Any]],
    transverse: list[dict[str, Any]],
    record: _Record,
    splice: ContactSplice | None = None,
) -> dict[str, Any] | None:
    cut = request.transverse_cut_schedule
    marks = {item["bar_id"] for item in transverse}
    supplied_marks = {
        item["bar_id"] for item in transverse if "derived_cut_mm" not in item
    }
    if (
        cut is None
        or cut.detailing_revision != request.basis.detailing_revision
        or set(cut.cut_lengths_mm) != supplied_marks
    ):
        record(
            "COLUMN.TRANSVERSE_CUT_BASIS",
            _HOLD,
            "transverse_cut_schedule",
            "Supply the approved cut register for exactly these transverse marks and detailing revision.",
            "Supplied cut register",
        )
        return None
    piece_marks = [bar["bar_id"] for bar in (splice.pieces if splice else bars)]
    if (
        marks & set(piece_marks)
        or len(marks) != len(transverse)
        or len(set(piece_marks)) != len(piece_marks)
    ):
        record(
            "COLUMN.BAR_MARK_CONFLICT",
            _FAIL,
            "reinforcement",
            "Longitudinal and transverse bar marks must be distinct.",
            "Checked bar schedule",
        )
        return None
    inadequate = False
    for item in transverse:
        mark = item["bar_id"]
        if mark not in supplied_marks:
            continue
        supplied = cut.cut_lengths_mm[mark]
        minimum = item["minimum_path_mm"]
        if supplied < minimum - 1e-8:
            inadequate = True
            record(
                "COLUMN.TRANSVERSE_CUT_LENGTH",
                _FAIL,
                f"transverse_cut_schedule.cut_lengths_mm.{mark}",
                f"{mark} supplies {supplied:g} mm. The checked centreline needs at least {minimum:.3f} mm including the returns.",
                cut.reference,
                actual_mm=supplied,
                required_mm=minimum,
            )
    if inadequate:
        return None
    length = (
        request.geometry.unsupported_length_mm
        + request.end_detail.start_straight_mm
        + request.end_detail.end_straight_mm
    )
    rows = [
        {
            "bar_id": bar["bar_id"],
            "role": "longitudinal",
            "diameter_mm": bar["diameter_mm"],
            "quantity": 1,
            "cut_length_mm": bar.get("cut_length_mm", length),
            "source": "Checked straight bar path and supplied end projections",
        }
        for bar in (splice.pieces if splice else bars)
    ]
    rows.extend(
        {
            "bar_id": item["bar_id"],
            "role": item["role"],
            "diameter_mm": item["diameter_mm"],
            "quantity": len(item["stations_mm"]),
            "cut_length_mm": (
                item["derived_cut_mm"]
                if "derived_cut_mm" in item
                else cut.cut_lengths_mm[item["bar_id"]]
            ),
            "source": item.get("cut_source", cut.reference),
        }
        for item in transverse
    )
    for row in rows:
        row["total_length_mm"] = row["quantity"] * row["cut_length_mm"]
        row["total_weight_kg"] = calculate_bar_weight(
            row["diameter_mm"], row["total_length_mm"], round_weight=False
        )
    return {
        "rows": rows,
        "quantity": sum(row["quantity"] for row in rows),
        "total_length_mm": sum(row["total_length_mm"] for row in rows),
        "total_weight_kg": sum(row["total_weight_kg"] for row in rows),
    }


def check_column_member_detailing(request: DetailingRequest) -> Result:
    """Combine the supplied station and physical detailing checks."""
    if not isinstance(
        request,
        (PositionedColumnMemberDetailingInputV1, SlenderColumnMemberDetailingInputV1),
    ):
        require_request_type(request, ColumnMemberDetailingInputV1)
    request = _validate_copied_input(type(request), request)
    checks: list[dict[str, Any]] = []
    issues = []

    def record(
        code: str,
        status: EngineeringStatus,
        path: str,
        message: str,
        source: str,
        **values: Any,
    ) -> None:
        checks.append(
            {
                "code": code,
                "status": status.value,
                "path": path,
                "message": message,
                "source_reference": source,
                **values,
            }
        )
        if status is not _PASS:
            issues.append(StructuralIssueV1(code, path, message))

    basis = request.basis
    if basis.analysis_revision != basis.current_analysis_revision:
        record(
            "COLUMN.STALE_ANALYSIS",
            _HOLD,
            "basis",
            "Supplied action revision is stale.",
            "Declared analysis revision",
        )
    for field in (
        "nonseismic_reference",
        "action_source_reference",
        "end_development_reference",
        "placement_reference",
    ):
        if getattr(basis, field) is None:
            record(
                "COLUMN.MEMBER_BASIS_REQUIRED",
                _HOLD,
                f"basis.{field}",
                "Supply the project basis for this check.",
                "Declared member basis",
            )

    geometry, steel, materials = (
        request.geometry,
        request.reinforcement,
        request.materials,
    )
    if request.identity.member_id is None:
        record(
            "COLUMN.MEMBER_ID_REQUIRED",
            _HOLD,
            "identity.member_id",
            "The schedule requires a member identifier.",
            "Schedule identity",
        )
    zones = sorted(request.tie_zones, key=lambda zone: zone.start_mm)
    grid = _hoop_grid(request, zones, record)
    cage: dict[str, Any] | None = None
    cross_ties: tuple[dict[str, Any], ...] = ()
    tied_cage = None
    bars: list[dict[str, Any]] = []
    zone_status: dict[str, EngineeringStatus] = {}
    positioned = isinstance(request, PositionedColumnMemberDetailingInputV1)
    bars_positioned = (
        tuple(PositionedColumnBar(**bar.model_dump()) for bar in steel.bars)
        if isinstance(steel, PositionedColumnCageV1)
        else ()
    )
    for zone in zones:
        first = len(checks)

        def record_zone(
            code: str,
            status: EngineeringStatus,
            path: str,
            message: str,
            *,
            zone_id: str = zone.zone_id,
            **values: Any,
        ) -> None:
            source = values.pop("source_reference", _TIE)
            record(
                code, status, f"tie_zones.{zone_id}.{path}", message, source, **values
            )

        if isinstance(steel, PositionedColumnCageV1):
            cage, positioned_links = evaluate_positioned_rectangular_cage(
                b_mm=geometry.b_mm,
                D_mm=geometry.D_mm,
                steel=_zone_cage(steel, zone),
                bars=bars_positioned,
                ratio=fsum(bar.area_mm2 for bar in bars_positioned)
                / (geometry.b_mm * geometry.D_mm),
                record=record_zone,
            )
            cross_ties = tuple(asdict(link) for link in positioned_links)
        else:
            layout, tied_cage, cross_ties = evaluate_tied_rectangular_cage(
                b_mm=geometry.b_mm,
                D_mm=geometry.D_mm,
                steel=_zone_cage(steel, zone),
                record=record_zone,
            )
            cage = asdict(tied_cage) if tied_cage is not None else None
            if cage is None:
                bars = [asdict(bar) for bar in layout.bars]
        zone_status[zone.zone_id] = combined_column_status(
            *(EngineeringStatus(check["status"]) for check in checks[first:])
        )

    if cage is not None:
        bars = list(cage["bars"])
    transverse = []
    if cage is not None and steel.tie is not None:
        hoop = steel.tie
        perimeter = 2 * (
            cage["tie_centreline_width_mm"] + cage["tie_centreline_depth_mm"]
        )
        radius = hoop.internal_bend_radius_mm + hoop.diameter_mm / 2
        cage["tie_centreline_bend_radius_mm"] = radius
        transverse = [
            {
                "bar_id": hoop.tie_id,
                "role": "hoop",
                "diameter_mm": hoop.diameter_mm,
                "stations_mm": grid,
                # Necessary lower bound only. The cut register still owns the closure.
                "minimum_path_mm": perimeter
                + (2 * pi - 8) * radius
                + 2 * hoop.hook_tail_mm,
            }
        ]
        for item in cross_ties:
            link = {
                "bar_id": item["tie_id"],
                "role": "cross_tie",
                "diameter_mm": item.get("diameter_mm", hoop.diameter_mm),
                "stations_mm": [
                    station + item["station_offset_mm"] for station in grid
                ],
                "minimum_path_mm": item["centreline_length_mm"],
            }
            if positioned:
                link.update(
                    derived_cut_mm=item["centreline_length_mm"],
                    cut_source="Checked positioned cross-tie centreline",
                )
            transverse.append(link)

    diameters = (
        {bar.diameter_mm for bar in bars_positioned}
        if isinstance(steel, PositionedColumnCageV1)
        else {steel.longitudinal_bar_diameter_mm}
    )
    bond = {
        diameter: straight_column_bond_lengths(
            diameter, materials.fck_nmm2, materials.fy_nmm2
        )
        for diameter in sorted(diameters)
        if materials.fck_nmm2 >= 20
    }
    end_required = max((item[0] for item in bond.values()), default=None)
    lap_required = max((item[1] for item in bond.values()), default=None)
    for end in ("start", "end"):
        if end_required is None:
            break
        length = getattr(request.end_detail, f"{end}_straight_mm")
        record(
            "COLUMN.END_DEVELOPMENT",
            _PASS if length >= end_required else _FAIL,
            f"end_detail.{end}_straight_mm",
            "Check straight deformed bar development from the member face at full design tension stress.",
            _BOND,
            actual_mm=length,
            required_mm=end_required,
            required_by_diameter_mm={dia: value[0] for dia, value in bond.items()},
        )
    splice = None
    slender_lap_requested = isinstance(
        request, SlenderColumnMemberDetailingInputV1
    ) and bool(request.laps)
    positioned_seat = (
        _mixed_splice_link(request, bars_positioned)
        if isinstance(request, PositionedColumnMemberDetailingInputV1)
        else None
    )
    if end_required is None or lap_required is None:
        record(
            "COLUMN.BOND_GRADE",
            _FAIL,
            "materials.fck_nmm2",
            "Below M20, bond and splice lengths are unavailable.",
            _BOND,
        )
        laps = [
            {
                **lap.model_dump(),
                "provided_mm": lap.end_mm - lap.start_mm,
                "required_mm": None,
            }
            for lap in request.laps
        ]
    elif positioned_seat is not None and isinstance(
        request, PositionedColumnMemberDetailingInputV1
    ):
        lap_required = compression_contact_lap_mm(16, bond[16][0])
        laps = _check_laps(
            request,
            zones,
            {bar["bar_id"] for bar in bars},
            lap_required,
            16,
            record,
        )
        splice = _check_mixed_contact_splice(
            request,
            bars_positioned,
            positioned_seat,
            transverse,
            lap_required,
            record,
        )
        if splice is not None:
            transverse = splice.transverse
    elif isinstance(request, SlenderColumnMemberDetailingInputV1) and request.laps:
        diameter = request.reinforcement.longitudinal_bar_diameter_mm
        lap_required = compression_contact_lap_mm(diameter, end_required)
        laps = [
            {
                **lap.model_dump(),
                "provided_mm": lap.end_mm - lap.start_mm,
                "required_mm": lap_required,
            }
            for lap in request.laps
        ]
        if (
            request.basis.analysis_revision == request.basis.current_analysis_revision
            and request.basis.action_source_reference is not None
            and _slender_actions_match(request)
        ):
            laps = _check_laps(
                request,
                zones,
                {bar["bar_id"] for bar in bars},
                lap_required,
                diameter,
                record,
            )
            splice = check_contact_splice(
                request, tied_cage, transverse, end_required, record
            )
            if splice is not None:
                transverse = splice.transverse
    elif isinstance(
        request,
        (PositionedColumnMemberDetailingInputV1, SlenderColumnMemberDetailingInputV1),
    ):
        laps = [
            {
                **lap.model_dump(),
                "provided_mm": lap.end_mm - lap.start_mm,
                "required_mm": None,
            }
            for lap in request.laps
        ]
        if laps:
            record(
                "COLUMN.POSITIONED_SPLICE_HELD",
                _HOLD,
                "laps",
                "This member schedule requires continuous bars. Supply a qualified physical splice profile.",
                _BOND,
            )
    else:
        diameter = request.reinforcement.longitudinal_bar_diameter_mm
        if len(request.laps) == 1 and request.laps[0].contact_assembly is not None:
            lap_required = compression_contact_lap_mm(diameter, end_required)
        laps = _check_laps(
            request,
            zones,
            {bar["bar_id"] for bar in bars},
            lap_required,
            diameter,
            record,
        )
        splice = check_contact_splice(
            request, tied_cage, transverse, end_required, record
        )
        if splice is not None:
            transverse = splice.transverse
    slender = None
    if isinstance(request, SlenderColumnMemberDetailingInputV1):
        actions, slender = _slender_detailing_actions(
            request, zones, grid, zone_status, record, splice
        )
    else:
        valid_zones = {name for name, status in zone_status.items() if status is _PASS}
        actions = _check_actions(request, zones, grid, valid_zones, record, splice)
    if (
        grid
        and cage is not None
        and steel.tie is not None
        and (not slender_lap_requested or splice is not None)
    ):
        schedule = _bar_schedule(request, bars, transverse, record, splice)
    else:
        schedule = None
    status = combined_column_status(
        *(EngineeringStatus(item["status"]) for item in checks)
    )
    if status is not _PASS:
        schedule = None
    shear_rows = [row for row in actions if row["shear"] is not None]
    two_plane_requested = not isinstance(
        request, SlenderColumnMemberDetailingInputV1
    ) and any(action.vx_kn and action.vy_kn for action in request.actions)
    governing = max(
        shear_rows,
        key=lambda row: (
            row["shear"]["status"] == _FAIL.value,
            row["shear"]["utilization"],
        ),
        default=None,
    )
    governing_section = max(
        (
            row
            for row in actions
            if row["section"] is not None and row["section"]["utilization"] is not None
        ),
        key=lambda row: (
            row["section"]["utilization"],
            -row["station_mm"] if "station_id" in row else 0,
        ),
        default=None,
    )
    result = canonical_family_result(
        request,
        {
            "checks": checks,
            "actions": actions,
            "governing_shear": governing,
            **({"two_plane_shear_requested": True} if two_plane_requested else {}),
            **({"slender_lap_requested": True} if slender_lap_requested else {}),
            **(
                {"governing_section": governing_section}
                if governing_section is not None
                else {}
            ),
            **(
                {"slender_member": slender}
                if isinstance(request, SlenderColumnMemberDetailingInputV1)
                else {}
            ),
            "end_required_mm": end_required,
            "lap_required_mm": lap_required,
            "laps": laps,
            "contact_splice": splice.to_dict() if splice else None,
            "hoop_stations_mm": grid,
            "tie_zones": [zone.model_dump() for zone in zones],
            "cage": cage,
            **({"longitudinal_bars": bars} if cage is None else {}),
            "transverse": transverse,
            "cross_ties": cross_ties,
            "bbs": schedule,
        },
        workflow_id=WORKFLOW,
        engineering_status=status,
        bind_artifact=True,
        limitations=(
            "Checks supplied stations and combinations on the declared tied rectangular member.",
            "Slender detailing uses supplied second-order actions with one principal shear plane per checked row.",
            *(
                (
                    "The slender compression-lap profile uses the declared signed second-order rows, one continuous compression interval and its opposing Ø20 side pair. The two transfer layouts are checked separately.",
                )
                if slender_lap_requested
                else ()
            ),
            (
                "Principal-plane shear uses the lowest Table 19 row and two closed hoop legs. Cross-ties receive no shear credit."
                if two_plane_requested
                else "Shear uses the lowest Table 19 row and the two closed hoop legs in one local plane. Cross-ties receive no shear credit."
            ),
            *(
                (
                    "The declared linear interaction is limited to the ordinary braced continuous eight-bar rectangular cage with a shared closed hoop.",
                )
                if two_plane_requested
                else ()
            ),
            "Straight end projections require separately checked adjoining concrete. The physical contact splice profiles cover one straight side group on admitted six-, eight- or mixed twelve-bar cages or one eight-bar C1/C2 group.",
            "The hoop cut must cover the rounded perimeter and both tails. The closure geometry and final cut require a fabrication register.",
            "Open midpoint links use the supplied cut with both bends and tails as a lower bound. Contact links use their checked centreline lengths.",
        ),
        assumptions=(
            "Positive Mx compresses the top face; positive My compresses the left face. Vy uses D and Vx uses b as overall depth.",
            "Mixed-cage shear uses the less favourable area centroid of the two opposing outer rows in each plane. Inner bars receive no shear credit.",
            "The stated tie grade, nonseismic application, project end clearances and straight development basis apply to this member.",
        ),
        provenance=(
            _SHEAR,
            _TIE,
            _BOND,
            *((_TWO_PLANE_SOURCE,) if two_plane_requested else ()),
        ),
    )
    return replace(
        result,
        envelope=replace(
            result.envelope,
            issues=tuple(issues),
            freshness_status=(
                FreshnessStatus.CURRENT
                if basis.analysis_revision == basis.current_analysis_revision
                else FreshnessStatus.STALE
            ),
        ),
    )
