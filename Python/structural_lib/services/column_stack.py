# SPDX-License-Identifier: MIT
"""Review a trial eight-bar stack against the original signed frame capture."""

from __future__ import annotations

from dataclasses import asdict, replace
from hashlib import sha256
from typing import Any, Literal

from pydantic import Field

from structural_lib.codes.is456.column.axial import (
    classify_column,
    effective_length,
    unsupported_length_limit,
)
from structural_lib.codes.is456.column.four_corner import RectangularBarLayout
from structural_lib.codes.is456.column.positioned import positioned_member_strength
from structural_lib.codes.is456.column.slender_positioned import (
    braced_length_in_profile,
)
from structural_lib.core.data_types import EndCondition
from structural_lib.core.errors import InputContractError
from structural_lib.core.result_contract import EngineeringStatus

from .column_end_actions import reconcile_column_end_actions_v1
from .column_member_detailing import _TWO_PLANE_BASIS, _hoop_plane, _shared_hoop_result
from .column_service_section import check_service_section
from .column_slender_member import check_slender_rectangular_member
from .column_tied_member import combined_column_status, evaluate_tied_rectangular_cage
from .contracts.beam_continuous import Identifier
from .contracts.column_member import RectangularColumnCageV1
from .contracts.column_section import ColumnServiceModuliV1, ColumnServiceSectionInputV1
from .contracts.column_slender import SlenderRectangularColumnInputV1
from .contracts.common import (
    StrictPublicModel,
    model_validate_json_or_error,
    model_validate_or_error,
)
from .contracts.family_f1 import ColumnMaterialsV1

_Record = dict[str, Any]
_HOLD, _FAIL = (
    EngineeringStatus.HOLD,
    EngineeringStatus.FAIL,
)


class _Plane(StrictPublicModel):
    basis: str = Field(min_length=1, max_length=160)
    condition: Literal["FIXED_FIXED", "FIXED_HINGED", "HINGED_HINGED", "SUPPLIED"]
    effective_mm: float | None = Field(default=None, gt=0, le=50000)


class _Leg(StrictPublicModel):
    element_id: Identifier
    i_node: Identifier
    j_node: Identifier
    # The reference section length is explicit even without a stability basis.
    trial_unsupported_length_mm: float = Field(ge=100, le=50000)
    braced: bool | None
    x: _Plane | None
    y: _Plane | None


class _Trial(StrictPublicModel):
    schema_version: Literal["column-stack-trial/v1"]
    capture_sha256: str
    reinforcement_revision: Identifier
    analysis_basis: Literal["first_order_nodal_only"]
    section_axes: Literal["global_x_right_y_top"]
    members: dict[Identifier, _Leg] = Field(min_length=2, max_length=2)
    b_mm: float = Field(ge=100, le=2000)
    D_mm: float = Field(ge=100, le=2000)
    materials: ColumnMaterialsV1
    reinforcement: RectangularColumnCageV1
    bar_centres_xy_mm: dict[Identifier, list[float]] = Field(min_length=8, max_length=8)
    tie_fy_nmm2: float = Field(ge=250, le=415)
    two_plane_interaction_basis: str | None
    moduli: ColumnServiceModuliV1
    concrete_linear_limit_nmm2: float = Field(gt=0)


def _bind(trial: _Trial, source: _Record) -> None:
    members = source["members"]
    if (
        trial.capture_sha256 != source["capture_sha256"]
        or trial.members.keys() != members.keys()
    ):
        raise ValueError("Trial and capture must identify the same pair of segments.")
    for name, leg in trial.members.items():
        m = members[name]
        if (leg.element_id, leg.i_node, leg.j_node) != (
            m["element_id"],
            m["i_node"],
            m["j_node"],
        ):
            raise ValueError(
                f"{name} does not match the captured element and joint order."
            )
        if leg.trial_unsupported_length_mm > m["j_mm"][2] - m["i_mm"][2]:
            raise ValueError(f"{name} reference length exceeds the physical segment.")
    first, second = trial.members.values()
    if first.j_node != second.i_node and second.j_node != first.i_node:
        raise ValueError("Both column segments must meet at the same joint.")
    if trial.reinforcement.layout != "eight_bar" or trial.materials.fck_nmm2 not in (
        20,
        25,
        30,
        35,
        40,
    ):
        raise ValueError(
            "Only uniform eight-bar rectangles and tabulated M20–M40 grades are admitted."
        )
    if {r["design_use"] for r in source["rows"]} != {"service", "ultimate"}:
        raise ValueError("Supply both ultimate and service actions.")


def _cage(trial: _Trial) -> tuple[RectangularBarLayout, _Record]:
    checks: list[_Record] = []

    def record(
        code: str, status: EngineeringStatus, path: str, message: str, **values: Any
    ) -> None:
        checks.append(
            dict(code=code, status=status.value, path=path, message=message, **values)
        )

    layout, _, paths = evaluate_tied_rectangular_cage(
        b_mm=trial.b_mm, D_mm=trial.D_mm, steel=trial.reinforcement, record=record
    )
    # The tied checker names slots (corner C1, M_TOP, ...). A source C1 can
    # be a different bar. Match the full set of centres before binding stresses.
    centres = {tuple(v): k for k, v in trial.bar_centres_xy_mm.items()}
    ids = {}
    for bar in layout.bars:
        key = (bar.x_from_left_mm - trial.b_mm / 2, trial.D_mm / 2 - bar.y_from_top_mm)
        if key not in centres:
            raise ValueError(
                "The declared bar centres do not match the physical eight-bar layout."
            )
        ids[bar.bar_id] = centres[key]
    if len(set(ids.values())) != 8:
        raise ValueError("Require eight unique scheduled bars.")
    for path in paths:
        path["scheduled_bars"] = [ids[k] for k in path["restrained_bar_ids"]]
    layout = replace(
        layout, bars=tuple(replace(b, bar_id=ids[b.bar_id]) for b in layout.bars)
    )
    return layout, {
        "status": combined_column_status(
            *(EngineeringStatus(c["status"]) for c in checks)
        ).value,
        "checks": checks,
        "paths": paths,
        "slot_to_bar": ids,
        "bars": [asdict(b) for b in layout.bars],
        "steel_area_mm2": layout.supplied_steel_area_mm2,
        "steel_ratio": layout.steel_ratio,
    }


def _planes(trial: _Trial, leg: _Leg) -> _Record:
    result: _Record = {}
    for axis, plane, depth in (("x", leg.x, trial.D_mm), ("y", leg.y, trial.b_mm)):
        if plane is None or leg.braced is not True:
            result[axis] = {
                "status": "HOLD",
                "effective_mm": None,
                "classification": None,
            }
            continue
        length = plane.effective_mm
        if plane.condition == "SUPPLIED":
            if length is None:
                raise ValueError(
                    "A supplied effective length needs its value and basis."
                )
        else:
            if length is not None:
                raise ValueError(
                    "Use either a Table 28 end condition or a supplied length."
                )
            length = effective_length(
                leg.trial_unsupported_length_mm, EndCondition[plane.condition]
            )
        result[axis] = {
            "status": (
                "RESOLVED"
                if braced_length_in_profile(leg.trial_unsupported_length_mm, length)
                else "HOLD"
            ),
            "effective_mm": length,
            "slenderness": length / depth,
            "classification": classify_column(length, depth).name,
        }
    return result


def _shear(trial: _Trial, cut: _Record, admitted: bool) -> _Record:
    """An ordinary local hoop screen. No claim of a resolved end tie interval."""
    steel = trial.reinforcement
    tie = steel.tie
    both = bool(cut["vx_kn"] and cut["vy_kn"])
    if not tie or not tie.closed:
        return {"status": "HOLD", "reason": "Missing closed hoop."}
    checks: list[_Record] = []

    def record(
        code: str,
        status: EngineeringStatus,
        path: str,
        message: str,
        source: str,
        **values: Any,
    ) -> None:
        checks.append(
            dict(code=code, status=status.value, path=path, source=source, **values)
        )

    planes = []
    for axis, width, depth in (
        ("x", trial.D_mm, trial.b_mm),
        ("y", trial.b_mm, trial.D_mm),
    ):
        planes.append(
            _hoop_plane(
                direction=axis,
                width=width,
                d_mm=depth - steel.bar_center_offset_mm,
                demand=cut[f"v{axis}_kn"],
                gross_area_mm2=trial.b_mm * trial.D_mm,
                pu_kn=cut["p_kn"],
                fck_nmm2=trial.materials.fck_nmm2,
                tie=tie,
                tie_fy_nmm2=trial.tie_fy_nmm2,
                pitch_mm=tie.spacing_mm,
                path=f"v{axis}_kn",
                record=record,
                shared_hoop=both,
            )
        )
    if both and trial.two_plane_interaction_basis != _TWO_PLANE_BASIS:
        # An unknown allocation cannot rescue a component that already
        # fails with both hoop legs. Do not imply a combined utilization.
        return {
            "status": "FAIL" if any(p["status"] == "FAIL" for p in planes) else "HOLD",
            "reason": "Independent component limits only. Missing shared-hoop basis.",
            "planes": planes,
            "checks": checks,
            "screen_ratio": None,
        }
    if both:
        screen = _shared_hoop_result(planes, "shear", record)
        ratio = screen["interaction_utilization"]
    else:
        ratio = max(p["utilization"] for p in planes)
    status = combined_column_status(*(EngineeringStatus(c["status"]) for c in checks))
    return {
        "status": status.value if admitted or status is _FAIL else "HOLD",
        "screen_status": status.value,
        "basis": (
            "local trial only" if admitted else "hypothetical only, no hoop credit"
        ),
        "screen_ratio": ratio,
        "planes": planes,
        "checks": checks,
    }


def _service(trial: _Trial, layout: RectangularBarLayout, row: _Record) -> _Record:
    cut = row["cut"]
    request = model_validate_or_error(
        ColumnServiceSectionInputV1,
        {
            "identity": {
                "family_id": "column",
                "case_id": row["row_id"].split(":")[-1],
                "member_id": row["member_id"],
                "source_reference": row["row_id"],
            },
            "geometry": {
                "shape": "rectangular",
                "b_mm": trial.b_mm,
                "D_mm": trial.D_mm,
            },
            "bars": [
                {
                    "bar_id": b.bar_id,
                    "x_from_left_mm": b.x_from_left_mm,
                    "y_from_top_mm": b.y_from_top_mm,
                    "diameter_mm": b.diameter_mm,
                    "row": "outer",
                }
                for b in layout.bars
            ],
            "materials": trial.materials,
            "moduli": trial.moduli,
            "concrete_linear_limit_nmm2": trial.concrete_linear_limit_nmm2,
            "actions": {k: cut[k] for k in ("p_kn", "mx_knm", "my_knm")},
        },
    )
    result = check_service_section(request)
    return {
        "status": result.engineering_status.value,
        "state": result.calculation["section_state"],
        "issues": [i.code for i in result.issues],
    }


def _strength(
    trial: _Trial, layout: RectangularBarLayout, leg: _Leg, cut: _Record
) -> _Record:
    if cut["p_kn"] <= 0 or not layout.strength_supported:
        return {"status": "HOLD", "governing_ratio": None}
    strength = positioned_member_strength(
        b_mm=trial.b_mm,
        D_mm=trial.D_mm,
        unsupported_length_mm=leg.trial_unsupported_length_mm,
        pu_kn=cut["p_kn"],
        mx_knm=cut["mx_knm"],
        my_knm=cut["my_knm"],
        fck_nmm2=trial.materials.fck_nmm2,
        fy_nmm2=trial.materials.fy_nmm2,
        cage=layout,
    )
    ratio = strength.governing_ratio
    status = (
        "FAIL"
        if cut["p_kn"] >= strength.puz_kn
        else "HOLD" if ratio is None else "PASS" if ratio <= 1 else "FAIL"
    )
    faces = {
        a: cap.compression_face if cap and cut[f"m{a}_knm"] else None
        for a, cap in strength.axes.items()
    }
    return dict(status=status, compression_faces=faces, **asdict(strength))


def _slender(
    trial: _Trial, leg: _Leg, axes: _Record, source: _Record, ends: dict[str, _Record]
) -> _Record:
    """Keep member-wide equivalent checks separate from the two physical rows."""
    i, j = ends["i"], ends["j"]
    if min(r["cut"]["p_kn"] for r in (i, j)) <= 0:
        return {"status": "HOLD"}
    revision = source["basis"]["analysis_id"]
    request = model_validate_or_error(
        SlenderRectangularColumnInputV1,
        {
            "identity": {
                "family_id": "column",
                "case_id": i["row_id"].split(":")[-1],
                "member_id": i["member_id"],
                "source_reference": source["capture_sha256"],
            },
            "analysis_revision": revision,
            "current_analysis_revision": revision,
            "geometry": dict(
                b_mm=trial.b_mm,
                D_mm=trial.D_mm,
                braced=True,
                length_mm=j["station_mm"],
                **{
                    axis: {
                        "unsupported_length_mm": leg.trial_unsupported_length_mm,
                        "effective_length_mm": axes[axis]["effective_mm"],
                        "restraint_basis": plane.basis,
                    }
                    for axis, plane in (("x", leg.x), ("y", leg.y))
                    if plane is not None
                },
            ),
            "materials": trial.materials,
            "reinforcement": trial.reinforcement,
            "actions": {
                "basis": "first_order",
                "combination_id": i["case_id"],
                "pu_kn": i["cut"]["p_kn"],
                "has_transverse_member_load": False,
                "end_a": {k: i["cut"][k] for k in ("mx_knm", "my_knm")},
                "end_b": {k: j["cut"][k] for k in ("mx_knm", "my_knm")},
            },
        },
    )
    result = check_slender_rectangular_member(request)
    return {
        "status": result.engineering_status.value,
        "source_row_ids": [i["row_id"], j["row_id"]],
        "axes": result.calculation["axes"],
        "strength": result.calculation["strength"]
        or result.calculation["partial_strength"],
        "issues": [i.code for i in result.issues],
    }


def _governing(rows: list[_Record], check: str, key: str) -> list[str]:
    failures = [
        r["row_id"]
        for r in rows
        if r[check].get("status") == "FAIL" and r[check].get(key) is None
    ]
    if failures:
        return failures
    scored = [
        (r[check][key], r["row_id"]) for r in rows if r[check].get(key) is not None
    ]
    if not scored:
        return []
    peak = max(ratio for ratio, _ in scored)
    return [uid for ratio, uid in scored if peak - ratio <= 1e-9]


def _segment(
    name: str,
    source: _Record,
    trial: _Trial,
    layout: RectangularBarLayout,
    cage: _Record,
) -> _Record:
    leg = trial.members[name]
    axes = _planes(trial, leg)
    specified = all(p["effective_mm"] is not None for p in axes.values())
    resolved = all(p["status"] == "RESOLVED" for p in axes.values())
    short = resolved and all(p["classification"] == "SHORT" for p in axes.values())
    statuses = [EngineeringStatus(cage["status"])]
    if not resolved:
        statuses.append(_HOLD)
    limit, _ = unsupported_length_limit(trial.b_mm, trial.D_mm)
    if leg.trial_unsupported_length_mm > limit:
        statuses.append(_FAIL)
    rows = []
    groups: dict[str, dict[str, _Record]] = {}
    for row in source["rows"]:
        if row["member_id"] != name:
            continue
        cut = row["cut"]
        item = {**row, "reinforcement_revision": trial.reinforcement_revision}
        if cut["torsion_knm"]:
            item["unsupported"] = "torsion_knm"
            statuses.append(_HOLD)
        if row["design_use"] == "service":
            item["service"] = _service(trial, layout, row)
            statuses.append(EngineeringStatus(item["service"]["status"]))
        else:
            groups.setdefault(row["case_id"], {})[row["end"]] = row
            strength = _strength(trial, layout, leg, cut)
            item["section"] = strength
            shear = (
                _shear(
                    trial,
                    cut,
                    short and cage["status"] == "PASS" and not cut["torsion_knm"],
                )
                if cut["p_kn"] > 0 and layout.strength_supported
                else {"status": "HOLD"}
            )
            item["shear"] = shear
            statuses.extend(
                (
                    EngineeringStatus(strength["status"]),
                    EngineeringStatus(shear["status"]),
                )
            )
        rows.append(item)
    slender = {}
    if (
        specified
        and any(p["classification"] == "SLENDER" for p in axes.values())
        and layout.strength_supported
    ):
        for case, ends in groups.items():
            slender[case] = _slender(trial, leg, axes, source, ends)
            statuses.append(EngineeringStatus(slender[case]["status"]))
    uls = [row for row in rows if "section" in row]
    service = [row for row in rows if "service" in row and row["service"]["state"]]
    return {
        "member_status": "HOLD",
        "trial_status": combined_column_status(*statuses).value,
        "stability_basis": (
            "UNRESOLVED"
            if not resolved
            else "BRACED_SHORT_TRIAL" if short else "BRACED_SLENDER_TRIAL"
        ),
        "axes": axes,
        "slender_checks": slender,
        "rows": rows,
        "governing": {
            "section": _governing(uls, "section", "governing_ratio"),
            "shear_screen": _governing(uls, "shear", "screen_ratio"),
            "service_compression": _governing(
                [
                    {"row_id": r["row_id"], "state": r["service"]["state"]}
                    for r in service
                ],
                "state",
                "max_concrete_compression_nmm2",
            ),
        },
    }


def review_column_stack_trial_v1(
    capture: bytes,
    *,
    current_basis: _Record,
    expected_sha256: str,
    trial: bytes,
    expected_trial_sha256: str,
) -> _Record:
    """Check two connected first-order column segments under a separate trial.

    Rebuild every signed row from the pinned capture. A trial may specify
    hypothetical restraints, an unsupported length for the minimum eccentricity
    diagnostic and a uniform cage. It does not establish actual restraint,
    tie-zone coverage, confinement, splices, joint continuity or member approval.
    """
    source = reconcile_column_end_actions_v1(
        capture, current_basis=current_basis, expected_sha256=expected_sha256
    )
    digest = sha256(trial).hexdigest()
    result: _Record = {
        "schema_version": "column-stack-review/v1",
        "status": "BLOCKED",
        "member_status": "HOLD",
        "capture_sha256": source["capture_sha256"],
        "trial_sha256": digest,
        "issues": source["issues"],
        "members": {},
    }
    if source["status"] != "RECONCILED":
        return result
    try:
        if digest != expected_trial_sha256:
            raise ValueError("Trial differs from the independently retained SHA-256.")
        data = model_validate_json_or_error(_Trial, trial)
        _bind(data, source)
        layout, cage = _cage(data)
        members = {k: _segment(k, source, data, layout, cage) for k in data.members}
    except InputContractError as exc:
        result["issues"] = [i.to_dict() for i in exc.issues]
    except ValueError as exc:
        result["issues"] = [{"code": "COLUMN.STACK_BLOCKED", "message": str(exc)}]
    else:
        result.update(
            status="REVIEWED",
            basis=source["basis"],
            geometry=source["members"],
            trial_status=combined_column_status(
                *(EngineeringStatus(m["trial_status"]) for m in members.values())
            ).value,
            trial=data.model_dump(mode="json"),
            cage=cage,
            members=members,
            limitations=[
                "First-order trial only. Section ratios exclude stability effects.",
                "Shear screens use the declared local hoop. End zones, confinement, splices and joint continuity are unverified.",
            ],
        )
    return result
