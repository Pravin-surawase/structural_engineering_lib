# SPDX-License-Identifier: MIT
"""Six centred member ends and straight bar trials at one interior joint."""

from __future__ import annotations

from hashlib import sha256
from itertools import combinations
from math import isfinite, pi, sqrt
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.beam.semantics import semantic_hash
from structural_lib.codes.is13920.ductile_frame_actions import _balance
from structural_lib.codes.is13920.exterior_joint_cage import _seg_sq
from structural_lib.core.errors import InputContractError

from .building_loads import _joint_actions
from .column_end_actions import _Capture as _Columns
from .column_stack import review_column_stack_trial_v1
from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error
from .contracts.frame_actions import _Case, _Digest, bound_capture, checked_pair
from .slab_beam_line import _Capture as _Floor
from .slab_beam_line import _layout, _loads

_Record = dict[str, Any]
_Size = Annotated[float, Field(gt=0, le=5000)]
_AXES = "XYZ"
_COMPONENTS = ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm")
_TOL = 1e-7


class _Bar(StrictPublicModel):
    centre_mm: list[float] = Field(min_length=2, max_length=2)
    diameter_mm: _Size


class _Schedule(StrictPublicModel):
    end: Literal["i", "j"]
    revision: Identifier
    continuation: Literal["straight_trial", "unknown", "terminated"]
    # X/Y beams: transverse offset from centre (+Y/+X), depth from beam top.
    # Columns: global X,Y offsets from centre.
    bars_mm: dict[Identifier, _Bar]


class _Trial(StrictPublicModel):
    joint_revision: Identifier
    beam_revision: Identifier
    column_revision: Identifier
    column_trial_sha256: _Digest
    schedules: dict[Identifier, _Schedule]


class _Joint(StrictPublicModel):
    schema_version: Literal["interior-joint/v1"]
    beam_sha256: _Digest
    column_sha256: _Digest
    node_id: Identifier
    incident_ends: dict[Identifier, Literal["i", "j"]] = Field(
        min_length=6, max_length=6
    )
    cases: dict[Identifier, _Case] = Field(min_length=1)
    loading: Literal["column_weight_once_at_node"]
    unfactored_downward_kn: float = Field(gt=0)
    beam_width_mm: _Size
    beam_depth_mm: _Size
    column_x_mm: _Size
    column_y_mm: _Size
    trials: dict[Identifier, _Trial] = Field(min_length=1)


def _incidence(joint: _Joint, floor: _Floor, columns: _Columns) -> dict[str, _Record]:
    """Derive the sides from connectivity before comparing the declared cut."""
    if (
        floor.source != columns.source
        or floor.cases != joint.cases
        or columns.cases != joint.cases
        or set(floor.members) & set(columns.members)
        or len(columns.members) != 2
    ):
        raise ValueError(
            "Require the same source, selectors, factors and steps on four beams and two columns."
        )
    if floor.support_width_x_mm != joint.column_x_mm or joint.beam_width_mm > min(
        joint.column_x_mm, joint.column_y_mm
    ):
        raise ValueError("Incompatible centred beam and column widths.")
    legs: dict[str, _Record] = {}
    points = set()
    slots = set()
    ids = set()
    for name, m in {**floor.members, **columns.members}.items():
        if joint.node_id not in (m.i_node, m.j_node):
            continue
        end = "i" if m.i_node == joint.node_id else "j"
        points.add(tuple(m.i_mm if end == "i" else m.j_mm))
        delta = [b - a for a, b in zip(m.i_mm, m.j_mm, strict=True)]
        axes = [k for k, d in enumerate(delta) if d != 0]
        if (
            len(axes) != 1
            or delta[axes[0]] <= 0
            or (axes[0] == 2) != (name in columns.members)
        ):
            raise ValueError(f"{name} must follow its positive global axis.")
        axis = _AXES[axes[0]]
        if (
            m.element_id in ids
            or (axis, end) in slots
            or joint.incident_ends.get(name) != end
        ):
            raise ValueError(f"Wrong member, side or repeated element at {name}.")
        ids.add(m.element_id)
        slots.add((axis, end))
        legs[name] = {
            "axis": axis,
            "end": end,
            "element_id": m.element_id,
            "node_id": joint.node_id,
            "point_mm": m.i_mm if end == "i" else m.j_mm,
        }
    if (
        len(points) != 1
        or legs.keys() != joint.incident_ends.keys()
        or set(floor.line) != {m for m, v in legs.items() if v["axis"] == "X"}
    ):
        raise ValueError(
            "The six distinct ends must meet at the interior support of the selected line."
        )
    return legs


def _case(
    joint: _Joint,
    legs: dict[str, _Record],
    floor: _Floor,
    columns: _Columns,
    case: str,
    loads: _Record,
) -> _Record:
    selector = joint.cases[case]
    gravity = selector.factors[floor.gravity_factor]
    weight = joint.unfactored_downward_kn * gravity
    ends = {}
    # These are global joints acting on elements. Neither the D08 face cuts
    # nor the compression-positive D07 section convention belongs here.
    for name, leg in legs.items():
        beam = leg["axis"] != "Z"
        capture = floor if beam else columns
        pair = (
            loads["members"][name]["pair_kn_knm"]
            if beam
            else checked_pair(columns, case, name, downward_kn=0)
        )
        start = 0 if leg["end"] == "i" else 6
        vector = pair[start : start + 6]
        identity = dict(
            **leg,
            member_id=name,
            case_id=case,
            **selector.model_dump(),
            capture_sha256=joint.beam_sha256 if beam else joint.column_sha256,
        )
        ends[name] = dict(
            **identity,
            row_id=semantic_hash("joint_end_action", identity),
            source_components=capture.components,
            source_values=capture.rows[case][name][start : start + 6],
            joint_on_element=vector,
            element_on_joint=[-v for v in vector],
        )

    # Reuse the two-joint example's wrench balance at a single common origin.
    nodal = [0.0, 0.0, -weight, 0.0, 0.0, 0.0]
    vectors = [nodal] + [e["element_on_joint"] for e in ends.values()]
    balance = _balance(
        ({"force_kn": v[:3], "couple_knm": v[3:], "point_m": (0, 0, 0)}, 1)
        for v in vectors
    )
    residual = [*balance["force_kn"], *balance["moment_knm"]]
    if not all(map(isfinite, residual)):
        raise ValueError("Non-finite joint balance.")
    return dict(
        **selector.model_dump(),
        ends=ends,
        nodal_on_joint=nodal,
        residual=residual,
        equilibrium="PASS" if all(abs(v) <= _TOL for v in residual) else "FAIL",
    )


def _path(
    joint: _Joint, axis: str, bar_id: str, bar: _Bar, members: list[str]
) -> _Record:
    """Straight centreline between opposite faces. Origin at beam top on column axis."""
    x, y, h = joint.column_x_mm / 2, joint.column_y_mm / 2, joint.beam_depth_mm
    u, v = bar.centre_mm
    d = bar.diameter_mm
    if axis == "Z":
        start, end = [u, v, -h], [u, v, 0.0]
        space = min(x - abs(u), y - abs(v))
    else:
        space = min(joint.beam_width_mm / 2 - abs(u), v, h - v)
        start, end = (
            ([-x, u, -v], [x, u, -v]) if axis == "X" else ([u, -y, -v], [u, y, -v])
        )
    if space < d / 2:
        raise ValueError(f"{axis} bar {bar_id} extends outside the section.")
    return {
        "axis": axis,
        "bar_id": bar_id,
        "members": members,
        "start_mm": start,
        "end_mm": end,
        "diameter_mm": d,
    }


def _clearances(paths: list[_Record]) -> _Record:
    """Exact segment distance for axis-parallel straight bars, nominal geometry only."""
    groups: _Record = {
        k: {"pairs": 0, "intersections": [], "minimum_gap_mm": None}
        for k in ("beam_column", "crossing_beams", "parallel")
    }
    for a, b in combinations(paths, 2):
        key = (
            "parallel"
            if a["axis"] == b["axis"]
            else "beam_column" if "Z" in (a["axis"], b["axis"]) else "crossing_beams"
        )
        group = groups[key]
        distance = sqrt(_seg_sq(a["start_mm"], a["end_mm"], b["start_mm"], b["end_mm"]))
        gap = distance - (a["diameter_mm"] + b["diameter_mm"]) / 2
        group["pairs"] += 1
        if group["minimum_gap_mm"] is None or gap < group["minimum_gap_mm"]:
            group["minimum_gap_mm"] = gap
        if gap <= 1e-7:
            group["intersections"].append(
                {
                    "first": [a["axis"], a["bar_id"]],
                    "second": [b["axis"], b["bar_id"]],
                    "gap_mm": gap,
                }
            )
    return groups


def _continuity(
    joint: _Joint,
    legs: dict[str, _Record],
    trial: _Trial,
    base_revision: str,
    stack: _Record,
) -> _Record:
    if (
        stack["status"] != "REVIEWED"
        or stack["trial_sha256"] != trial.column_trial_sha256
        or stack["trial"]["reinforcement_revision"] != trial.column_revision
        or (stack["trial"]["b_mm"], stack["trial"]["D_mm"])
        != (joint.column_x_mm, joint.column_y_mm)
    ):
        raise ValueError(
            "The joint and both column segments must reference the same verified cage."
        )
    paths = []
    pairs: _Record = {}
    issues = []
    failed = False
    if trial.schedules.keys() != legs.keys():
        issues.append("Require schedules for exactly the six incident ends.")
    for axis in _AXES:
        # Traverse the joint in the positive axis direction, from j to i.
        names = [
            m
            for end in ("j", "i")
            for m, v in legs.items()
            if v["axis"] == axis and v["end"] == end
        ]
        revision = trial.column_revision if axis == "Z" else trial.beam_revision
        pair: _Record = {"members": names, "revision": revision, "status": "HOLD"}
        pairs[axis] = pair
        # Either current end can disprove continuity. An absent opposite
        # schedule cannot erase it, and a stale termination cannot prove it.
        bound = [
            row
            for name in names
            if (row := trial.schedules.get(name)) is not None
            and row.end == legs[name]["end"]
            and row.revision == revision
        ]
        if len(bound) != 2:
            issues.append(f"{axis} missing or mismatched schedules, ends or revisions.")
        if any(row.continuation == "terminated" for row in bound):
            pair["status"] = "FAIL"
            failed = True
            issues.append(f"{axis} declared termination breaks the straight trial.")
            continue
        if len(bound) != 2:
            continue
        left, right = bound
        if (
            "unknown" in (left.continuation, right.continuation)
            or not left.bars_mm
            or not right.bars_mm
        ):
            issues.append(f"{axis} through-bar evidence missing.")
            continue
        if left.bars_mm != right.bars_mm:
            pair["status"] = "FAIL"
            failed = True
            issues.append(
                f"{axis} bar marks, centres or diameters do not continue across the joint."
            )
            continue
        if axis == "Z" and (
            stack["trial"]["bar_centres_xy_mm"]
            != {k: v.centre_mm for k, v in left.bars_mm.items()}
            or any(
                b.diameter_mm
                != stack["trial"]["reinforcement"]["longitudinal_bar_diameter_mm"]
                for b in left.bars_mm.values()
            )
        ):
            issues.append(
                "The aligned vertical bars differ from the bound column trial."
            )
            continue
        try:
            bars = [
                _path(joint, axis, k, bar, names) for k, bar in left.bars_mm.items()
            ]
        except ValueError as exc:
            issues.append(str(exc))
            failed = True
            pair["status"] = "FAIL"
            continue
        paths.extend(bars)
        pair.update(
            status="ALIGNED",
            bar_count=len(bars),
            through_area_mm2=sum(pi * b["diameter_mm"] ** 2 / 4 for b in bars),
        )
    gaps = _clearances(paths)
    collision = any(group["intersections"] for group in gaps.values())
    status = "FAIL" if failed or collision else "HOLD" if issues else "CLEAR"
    return {
        "joint_revision": trial.joint_revision,
        "beam_revision": trial.beam_revision,
        "column_revision": trial.column_revision,
        "column_trial_sha256": trial.column_trial_sha256,
        "column_cage_status": stack["cage"]["status"],
        "column_member_status": stack["member_status"],
        "changed_beam_steel": base_revision != trial.beam_revision,
        "pairs": pairs,
        "paths": paths,
        "clearances": gaps,
        "issues": issues,
        "straight_trial": status,
        "anchorage": "HOLD",
        "confinement": "HOLD",
        "joint_status": "HOLD",
    }


def frame_trial_geometry(
    joint: bytes,
    *,
    trial_id: str,
    stack: _Record,
    frame: _Record,
    scope: _Record,
    base_revision: str,
) -> _Record:
    """Check a reissued six-end schedule against a reconciled building frame.

    Geometry only. No reuse of a prior joint decision across load revisions.
    """
    plan = model_validate_json_or_error(_Joint, joint)
    ends = scope["incidents"][plan.node_id]
    if (
        frame["trace"] != "RECONCILED"
        or plan.beam_sha256 != frame["capture_sha256"]
        or stack["basis"] != frame["basis"]
        or plan.column_sha256 != stack["capture_sha256"]
        or plan.incident_ends != ends
        or frame["column_weight_application"] != "upper_node"
        or plan.unfactored_downward_kn != scope["column_top_kn"]
        or set(plan.cases) != set(frame["cases"])
        or any(
            c.model_dump() != frame["cases"][name]["selector"]
            for name, c in plan.cases.items()
        )
    ):
        raise ValueError("Inconsistent frame, stack or joint identity.")
    actions = _joint_actions(
        frame, plan.node_id, width_mm=plan.column_x_mm, depth_mm=plan.column_y_mm
    )
    legs = next(iter(actions.values()))["ends"]
    if {m for m, v in legs.items() if v["axis"] == "Z"} != stack["members"].keys():
        raise ValueError("Both column segments must belong to the scheduled joint.")
    if sorted((leg["axis"], leg["end"]) for leg in legs.values()) != [
        (axis, end) for axis in _AXES for end in ("i", "j")
    ]:
        raise ValueError("Expected opposing ends in X, Y and Z.")
    geometry = _continuity(plan, legs, plan.trials[trial_id], base_revision, stack)
    return {**geometry, "node_id": plan.node_id, "actions": actions}


def review_interior_joint_v1(
    beam_capture: bytes,
    column_capture: bytes,
    *,
    current_basis: _Record,
    expected_beam_sha256: str,
    expected_column_sha256: str,
    joint: bytes,
    expected_joint_sha256: str,
    column_trials: dict[str, bytes],
) -> _Record:
    """Check one centred, orthogonal joint from the floor and column captures.

    Provide the independently retained input digests and live analysis basis.
    Only downward gravity at this node is supported. Member loads already
    belong to the end pairs. The bar schedules are explicit straight-through
    trials, with matching path IDs across each pair. Clearance cannot establish
    anchorage, confinement, accessible assembly or seismic adequacy.
    """
    digest = sha256(joint).hexdigest()
    result: _Record = {
        "schema_version": "interior-joint-review/v1",
        "status": "BLOCKED",
        "joint_sha256": digest,
        "joint_status": "HOLD",
        "equilibrium": "HOLD",
        "cases": {},
        "trials": {},
        "issues": [],
    }
    try:
        if digest != expected_joint_sha256:
            raise ValueError(
                "Joint inputs differ from the independently retained SHA-256."
            )
        data = model_validate_json_or_error(_Joint, joint)
        if (data.beam_sha256, data.column_sha256) != (
            expected_beam_sha256,
            expected_column_sha256,
        ):
            raise ValueError(
                "Joint design and action captures belong to different revisions."
            )
        floor = bound_capture(_Floor, beam_capture, current_basis, expected_beam_sha256)
        columns = bound_capture(
            _Columns, column_capture, current_basis, expected_column_sha256
        )
        legs = _incidence(data, floor, columns)
        panels = _layout(floor)
        cases = {
            c: _case(data, legs, floor, columns, c, _loads(floor, c, panels))
            for c in data.cases
        }
        revisions = {t.column_revision for t in data.trials.values()}
        if revisions != column_trials.keys():
            raise ValueError(
                "Supply the bound column trial for each reinforcement revision."
            )
        stacks = {}
        for t in data.trials.values():
            if t.column_revision not in stacks:
                stacks[t.column_revision] = review_column_stack_trial_v1(
                    column_capture,
                    current_basis=current_basis,
                    expected_sha256=expected_column_sha256,
                    trial=column_trials[t.column_revision],
                    expected_trial_sha256=t.column_trial_sha256,
                )
        trials = {
            key: _continuity(
                data,
                legs,
                trial,
                floor.reinforcement_revision,
                stacks[trial.column_revision],
            )
            for key, trial in data.trials.items()
        }
    except InputContractError as exc:
        result["issues"] = [e.to_dict() for e in exc.issues]
    except ValueError as exc:
        result["issues"] = [{"code": "JOINT.INPUT_BLOCKED", "message": str(exc)}]
    else:
        balanced = all(c["equilibrium"] == "PASS" for c in cases.values())
        result.update(
            status="REVIEWED",
            equilibrium="PASS" if balanced else "FAIL",
            basis=floor.basis.model_dump(),
            source=floor.source,
            node_id=data.node_id,
            beam_sha256=data.beam_sha256,
            column_sha256=data.column_sha256,
            source_beam_revision=floor.reinforcement_revision,
            components=list(_COMPONENTS),
            axes=floor.axes,
            absolute_tolerance=_TOL,
            unfactored_downward_kn=data.unfactored_downward_kn,
            dimensions_mm={
                "beam_width": data.beam_width_mm,
                "beam_depth": data.beam_depth_mm,
                "column_x": data.column_x_mm,
                "column_y": data.column_y_mm,
            },
            path_origin="global XYZ at beam top on column centreline, mm",
            cases=cases,
            trials=trials,
            limits=[
                "Local node balance only. Member design and frame stability are outside this check.",
                "Nominal straight bars only. Joint shear, strength hierarchy, anchorage, splices, confinement and fabrication remain unverified.",
            ],
        )
    return result
