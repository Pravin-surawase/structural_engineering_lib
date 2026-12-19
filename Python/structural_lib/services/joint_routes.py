# SPDX-License-Identifier: MIT
"""Rebuild connected actions and actual cages before trying local route alternatives."""

from __future__ import annotations

import json
from hashlib import sha256
from math import isclose, pi
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.codes.is13920.joint_routing import (
    Arm,
    Placement,
    Route,
    route_joint,
)
from structural_lib.core.errors import InputContractError

from .connected_joints import _Line, _plane, review_connected_joints_v1
from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error

_Record = dict[str, Any]
_Positive = Annotated[float, Field(gt=0)]
_Nonnegative = Annotated[float, Field(ge=0)]
_Sign = Literal[-1, 1]


class _Budget(StrictPublicModel):
    longitudinal_gap_mm: _Positive
    axis_mm: _Nonnegative
    diameter_over_mm: _Nonnegative
    station_mm: _Nonnegative
    cut_short_mm: _Nonnegative


class _Option(StrictPublicModel):
    reach_x_mm: list[_Positive] = Field(min_length=2, max_length=2)
    reach_y_mm: list[_Positive] = Field(min_length=2, max_length=2)
    tilt_x_deg: list[float] = Field(min_length=4, max_length=4)
    side_shift_mm: list[float] = Field(min_length=2, max_length=2)
    side_reach_mm: _Positive
    column_turn: Literal["straight", "X", "Y"]
    column_tail_mm: _Nonnegative
    first_mm: float = Field(gt=0, le=100)
    pitch_mm: float = Field(ge=10, le=150)
    corner: list[_Sign] = Field(min_length=2, max_length=2)
    lift_mm: float = Field(ge=0, le=30)
    hand: _Sign


class _Plan(StrictPublicModel):
    schema_version: Literal["joint-routes/v1"]
    trial_sha256: str
    budget: _Budget
    options: dict[Identifier, _Option] = Field(min_length=1)


def _arms(
    packet: _Record, node: _Record, lines: dict[str, _Line], stack: _Record
) -> dict[str, Arm]:
    arms = {}
    for axis in ("X", "Y"):
        ends = {
            m: end
            for m, end in node["ends"].items()
            if m in lines and _plane(packet["members"][m]) == axis
        }
        if sorted(ends.values()) not in (["i"], ["j"], ["i", "j"]):
            raise ValueError(
                "Require one exterior or two opposite collinear arms per axis"
            )
        line = lines[next(iter(ends))]
        if any(lines[m] is not line for m in ends):
            raise ValueError("Through paths require one unchanged cage")
        for member, end in ends.items():
            geom = packet["members"][member]
            i = int(axis == "Y")
            length = geom["j_mm"][i] - geom["i_mm"][i]
            left, right = packet["faces_mm"][member]
            face = left if end == "i" else length - right
            if not isclose(2 * face, stack["D_mm" if i else "b_mm"]):
                raise ValueError("Stack dimension differs from the analysed beam face")
        depth = line.extra_depth_from_top_mm
        if (
            depth is not None
            and (
                not isclose(line.extra_top_area_mm2, 25 * pi)
                or not 5 <= depth <= line.depth_mm - 5
            )
        ) or (depth is None and line.extra_top_area_mm2 != 0):
            raise ValueError(
                "Only one centred 10 mm slab sensitivity per participating line"
            )
        adjacent = min(
            packet["faces_mm"][m][1] - packet["faces_mm"][m][0] for m in ends
        )
        incoming = 0 if len(ends) == 2 else (1 if "j" in ends.values() else -1)
        arms[axis] = Arm(line.cage(), incoming, adjacent, depth, line.end_cover_mm)
    return arms


def _generate(
    frame: _Record, packet: _Record, plan: _Plan, record_paths: bool
) -> _Record:
    trial = frame["trial"]
    lines = {}
    for data in trial["lines"].values():
        line = _Line.model_validate(data)
        lines.update(dict.fromkeys(line.members, line))
    stacks = {
        member: key
        for key, value in trial["stacks"].items()
        for member in value["members"]
    }
    budget = Placement(**plan.budget.model_dump())
    variants: _Record = {}
    for name, choice in plan.options.items():
        parameters: _Record = {
            k: tuple(v) if isinstance(v, list) else v
            for k, v in choice.model_dump().items()
        }
        route = Route(**parameters)
        nodes = {}
        for label, node in frame["nodes"].items():
            keys = {stacks[m] for m in node["column_legs"]}
            if len(keys) != 1:
                raise ValueError("A joint may only draw from a single continuous stack")
            key = next(iter(keys))
            stack = trial["stacks"][key]
            arms = _arms(packet, node, lines, stack)
            nodes[label] = dict(
                ends=node["ends"],
                stack=key,
                roof=node["roof"],
                **route_joint(
                    arms=arms,
                    stack=stack,
                    cage=frame["stacks"][key]["cage"],
                    roof=node["roof"],
                    route=route,
                    budget=budget,
                    record_paths=record_paths,
                ),
            )
        failures = [k for k, v in nodes.items() if v["status"] == "FAIL"]
        variants[name] = {
            "option": choice.model_dump(mode="json"),
            "trial_sha256": plan.trial_sha256,
            "status": "FAIL" if failures else "HOLD",
            "eligible": False,
            "failed_nodes": failures,
            "nodes": nodes,
        }
    return variants


def review_joint_routes_v1(
    capture: bytes,
    *,
    scope: bytes,
    scope_sha256: str,
    expected_sha256: str,
    trial: bytes,
    expected_trial_sha256: str,
    routes: bytes,
    expected_routes_sha256: str,
    record_paths: bool = False,
) -> _Record:
    """Screen alternative joint details on a newly reconciled, fixed-section frame.

    Parameters
    ----------
    capture, scope : bytes
        Original signed frame export and its two-level scope.
    scope_sha256, expected_sha256 : str
        Retained scope and capture digests respectively.
    trial, routes : bytes
        Complete connected reinforcement schedule and local alternatives in mm and degrees.
    expected_trial_sha256, expected_routes_sha256 : str
        Retained schedule and route digests respectively.
    record_paths : bool
        Include full finite chord paths as well as limiting segments.
    Returns
    -------
    dict
        Fresh common member calculations and separate obstruction witnesses per option.
        Invalid or stale inputs block the entire trace.
    Raises
    ------
    TypeError
        A packet is not a byte buffer.
    Examples
    --------
    See Python/examples/g1_reference/joint_routes.py.
    Limitations
    -----------
    Synthetic local fit checks for the regular two-storey trial family. All options
    share one analysis, unchanged weights, sections and steel at beam faces.
    Changes affecting these inputs require fresh packets. No erection approval,
    full torsion mechanism or complete slab, joint shear or restraint model.
    Provenance
    ----------
    IS 13920:2016 Cl. 6.2.5, 7 and 9 under the conditional joint study and
    IS 456:2000 Cl. 26.2. The clearance and tolerance budgets are trial inputs.
    """
    digest = sha256(routes).hexdigest()
    result: _Record = {
        "schema_version": "joint-route-review/v1",
        "trace": "BLOCKED",
        "building_status": "HOLD",
        "joint_status": "HOLD",
        "eligible": False,
        "variants": {},
        "capture_sha256": sha256(capture).hexdigest(),
        "scope_sha256": sha256(scope).hexdigest(),
        "trial_sha256": sha256(trial).hexdigest(),
        "routes_sha256": digest,
    }
    try:
        if digest != expected_routes_sha256 or type(record_paths) is not bool:
            raise ValueError("Check retained route digest and recording choice")
        plan = model_validate_json_or_error(_Plan, routes)
        if (
            plan.trial_sha256 != expected_trial_sha256
            or plan.trial_sha256 != result["trial_sha256"]
        ):
            raise ValueError("Stale reinforcement reference in route plan")
        frame = review_connected_joints_v1(
            capture,
            scope=scope,
            scope_sha256=scope_sha256,
            expected_sha256=expected_sha256,
            trial=trial,
            expected_trial_sha256=expected_trial_sha256,
        )
        if frame["trace"] != "SCREENED":
            return {**result, "issue": frame["issue"]}
        variants = _generate(frame, json.loads(scope), plan, record_paths)
    except (InputContractError, KeyError, ValueError) as exc:
        return {**result, "issue": {"code": "JOINT_ROUTE", "message": str(exc)}}
    return {
        **result,
        "trace": "SCREENED",
        "budget": plan.budget.model_dump(),
        "connected": frame,
        "variants": variants,
        "method": "IS 13920:2016 6.2.5 and IS 456:2000 26.2, conditional",
        "limitations": [
            "Local geometry only. Reanalyse if weight, stiffness or actions change.",
            "Joint shear, seismic applicability, coupled torsion, slab participation and erection remain unresolved.",
            "Full tension and non-exempt bearing are sensitivities. No standard-bend exemption assumed.",
        ],
    }
