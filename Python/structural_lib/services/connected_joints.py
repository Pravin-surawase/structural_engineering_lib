# SPDX-License-Identifier: MIT
"""Bind concurrent joint strength screens to complete two-level reinforcement trials."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import Any, Literal

from pydantic import Field

from structural_lib.codes.is13920.joint import PrincipalPlane, SCWBBasis
from structural_lib.codes.is13920.joint_screen import (
    BeamEnd,
    ColumnLeg,
    horizontal_factor_gaps,
    screen_joint_plane,
)
from structural_lib.core.errors import InputContractError

from . import column_stack, concurrent_beams
from .building_loads import _Capture, reconcile_building_loads_v1
from .column_end_actions import _pair
from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error

_Record = dict[str, Any]


class _Line(concurrent_beams._ThroughLine):
    extra_top_area_mm2: float = Field(ge=0)
    extra_depth_from_top_mm: float | None


class _Trial(StrictPublicModel):
    schema_version: Literal["connected-joint-trial/v1"]
    capture_sha256: str
    scope_sha256: str
    reinforcement_revision: Identifier
    lines: dict[Identifier, _Line]
    stacks: dict[Identifier, column_stack._Trial]


def _probes(scope: _Record, data: _Capture) -> _Record:
    """Check factors and linear superposition, never infer directions from case IDs."""
    g, h = scope["gravity_factor"], scope["lateral_factor"]
    probes = {
        (r.design_use, r.factors[g], r.factors[h]): k for k, r in data.cases.items()
    }
    if len(probes) != len(data.cases) or probes.keys() != {
        ("service", 1.0, 0.0),
        ("service", 1.0, 1.0),
        ("service", 1.0, -1.0),
        ("ultimate", 1.5, 0.0),
        ("ultimate", 1.2, 1.2),
        ("ultimate", 1.2, -1.2),
    }:
        raise ValueError(
            "Require three gravity and signed lateral probes for each design use"
        )
    base = data.rows[probes["service", 1.0, 0.0]]
    plus = data.rows[probes["service", 1.0, 1.0]]
    for (_, a, b), case in probes.items():
        for member, v in data.rows[case].items():
            if any(
                abs(q - (a * u + b * (w - u))) > 1e-7
                for q, u, w in zip(v, base[member], plus[member], strict=True)
            ):
                raise ValueError(
                    f"{case}/{member} differs from the signed linear probe factors"
                )
    x, y, z = scope["roof_node_kn"]
    if z or not (x or y):
        raise ValueError("Require a horizontal roof probe")
    return {
        "selectors": scope["cases"],
        "roof_vector_kn": [x, y, z],
        "horizontal_rank": 1,
        "seismic_coverage": "HOLD",
        "orthogonal_example_missing": horizontal_factor_gaps({}),
        "reason": "Bundled gravity and one reversible vector cannot identify D, I, Ex and Ey separately.",
    }


def _columns(
    frame: _Record, data: _Capture, trial: _Trial, review_members: bool
) -> tuple[dict[str, ColumnLeg], _Record]:
    legs: dict[str, ColumnLeg] = {}
    reviews = {}
    expected = data.members.keys() - next(iter(frame["cases"].values()))["beams"].keys()
    for key, stack in trial.stacks.items():
        if (
            stack.reinforcement_revision != trial.reinforcement_revision
            or not stack.members.keys() <= expected
            or legs.keys() & stack.members.keys()
        ):
            raise ValueError(f"{key} repeats, misidentifies or reuses a stale column")
        members = {m: data.members[m].model_dump() for m in stack.members}
        source = {
            "basis": frame["basis"],
            "capture_sha256": frame["capture_sha256"],
            "members": members,
            "rows": [
                row
                for m in members
                for k in data.cases
                for row in _pair(data, frame["capture_sha256"], k, m)
            ],
        }
        column_stack._bind(stack, source)
        layout, cage = column_stack._cage(stack)
        reviews[key] = {"cage": cage, "members": {}}
        for m in members:
            legs[m] = ColumnLeg(
                stack.b_mm,
                stack.D_mm,
                stack.materials.fck_nmm2,
                stack.materials.fy_nmm2,
                layout,
            )
            if review_members:
                reviews[key]["members"][m] = column_stack._segment(
                    m, source, stack, layout, cage
                )
    if expected != legs.keys():
        raise ValueError("Require exactly one stack for every column segment")
    return legs, reviews


def _lines(
    frame: _Record, scope: _Record, trial: _Trial, review_members: bool
) -> tuple[dict[str, _Line], _Record]:
    beams: dict[str, _Line] = {}
    reviews = {}
    for key, line in trial.lines.items():
        a, b = line.members
        if (
            line.beam_revision != trial.reinforcement_revision
            or a == b
            or any(m not in scope["faces_mm"] or m in beams for m in (a, b))
        ):
            raise ValueError(f"{key} repeats, misidentifies or reuses a stale beam")
        first, second = (scope["members"][m] for m in line.members)
        if first["j_node"] != second["i_node"] or _plane(first) != _plane(second):
            raise ValueError(f"{key} requires two ordered, connected, collinear spans")
        beams[a] = beams[b] = line
        cage = line.cage()
        reviews[key] = {
            "side_detail": cage.side_detail(),
            "torsion_pitch_limit_mm": cage.torsion_pitch_limit_mm(),
        }
        if review_members:
            reviews[key].update(concurrent_beams._evaluate(frame, scope, line))
    if beams.keys() != scope["faces_mm"].keys():
        raise ValueError("Require exactly one through cage for every beam")
    return beams, reviews


def _plane(member: _Record) -> PrincipalPlane:
    return (
        PrincipalPlane.X if member["j_mm"][0] > member["i_mm"][0] else PrincipalPlane.Y
    )


def _node(
    name: str,
    scope: _Record,
    frame: _Record,
    legs: dict[str, ColumnLeg],
    lines: dict[str, _Line],
) -> _Record:
    ends = scope["incidents"][name]
    roof = name in scope["roof_nodes"]
    columns = {m: legs[m] for m in ends if m in legs}
    if sorted(ends[m] for m in columns) != (["j"] if roof else ["i", "j"]):
        raise ValueError(
            f"{name} requires one real lower column and an upper leg only below roof"
        )
    lower = next(m for m in columns if ends[m] == "j")
    if (scope["members"][lower]["i_node"] in scope["bases"].values()) == roof:
        raise ValueError(f"{name} does not match the declared two-level frame")
    uls = {
        k: r
        for k, r in frame["cases"].items()
        if r["selector"]["design_use"] == "ultimate"
    }
    axial = {
        k: {m: r["columns"][m][int(ends[m] == "j")][2] for m in columns}
        for k, r in uls.items()
    }
    decisions = {}
    for plane in PrincipalPlane:
        beams = {}
        for m, end in ends.items():
            if m not in lines or _plane(scope["members"][m]) != plane:
                continue
            line = lines[m]
            member = scope["members"][m]
            axis = 0 if plane == PrincipalPlane.X else 1
            face = scope["faces_mm"][m][int(end == "j")]
            offset = (
                face
                if end == "i"
                else member["j_mm"][axis] - member["i_mm"][axis] - face
            )
            if (
                abs(
                    2 * offset
                    - (legs[lower].width_mm if axis == 0 else legs[lower].depth_mm)
                )
                > 1e-6
            ):
                raise ValueError(f"{name}/{m} face does not coincide with the column")
            beams[m] = BeamEnd(
                line.cage(),
                end == "i",
                line.extra_top_area_mm2,
                line.extra_depth_from_top_mm,
            )
        forces = {
            k: {**axial[k], **{m: r["beams"][m][ends[m] + "_face"][1] for m in beams}}
            for k, r in uls.items()
        }
        decisions.update(
            screen_joint_plane(
                plane=plane, columns=columns, beams=beams, factored_kn=forces
            )
        )
    # Clause 7 scope needs a project decision. Neither the caller's roof
    # label nor a low stress in this synthetic inventory establishes it.
    basis = SCWBBasis(
        building_storeys=2,
        moment_frame=None,
        section_7_applies=None,
        factored_cases_complete=False,
    )
    return {
        "roof": roof,
        "ends": ends,
        "column_legs": list(columns),
        "applicability": basis.applicability(
            is_roof_joint=roof, is_flat_slab_system=False
        ).value,
        "axial_over_fck": {
            k: {
                m: 1000 * v / (legs[m].width_mm * legs[m].depth_mm * legs[m].fck_nmm2)
                for m, v in values.items()
            }
            for k, values in axial.items()
        },
        "directions": decisions,
    }


def _flags(nodes: _Record) -> _Record:
    """Keep both senses as witnesses. Count each node/plane/case only once."""
    flags: _Record = {"concurrent_ratio": [], "zero_beam_p_ratio": [], "envelope": []}
    for name, node in nodes.items():
        for plane in ("X", "Y"):
            pair = [node["directions"][plane + sign] for sign in ("+", "-")]
            if any(v["envelope"]["below"] for v in pair):
                flags["envelope"].append([name, plane])
            for case in pair[0]["cases"]:
                for metric in ("concurrent_ratio", "zero_beam_p_ratio"):
                    if any(v["cases"][case][metric] < 1 for v in pair):
                        flags[metric].append([name, plane, case])
    return flags


def review_connected_joints_v1(
    capture: bytes,
    *,
    scope: bytes,
    scope_sha256: str,
    expected_sha256: str,
    trial: bytes,
    expected_trial_sha256: str,
    review_members: bool = True,
) -> _Record:
    """Rebuild both storeys from a reconciled linear six-probe frame and one schedule.

    Parameters
    ----------
    capture, scope : bytes
        Original frame export and separately reviewed two-level load schedule.
    scope_sha256, expected_sha256 : str
        Independently retained digests of scope and capture respectively.
    trial, expected_trial_sha256 : bytes, str
        One complete reinforcement trial and its retained digest.
    review_members : bool
        Evaluate all member stations by default. False leaves them unevaluated.
    Returns
    -------
    dict
        Signed directions, conditional comparisons and member diagnostics.
        A blocked trace contains no usable partial ratios.
    Raises
    ------
    TypeError
        A packet is not a byte buffer. Invalid data within packets block the trace.
    Examples
    --------
    See Python/examples/g1_reference/roof_joints.py for the seven pinned trials.
    Limitations
    -----------
    Two-span symmetric beam lines, uniform two-segment stacks and nodal
    column weight only. Member checks cover the declared rectangular sections.
    Extra slab steel is a negative strength sensitivity only. Direction labels
    identify a mechanism, never a new analysis case. No option is eligible.
    Provenance
    ----------
    IS 13920:2016 Cl. 7.2.1 through 7.2.1.3, Amendment 1 and IS 456:2000
    section mechanics. The horizontal illustration follows the 2016 IS 1893
    Part 1 combination convention. Project applicability is unresolved.
    """
    frame = reconcile_building_loads_v1(
        capture,
        scope=scope,
        scope_sha256=scope_sha256,
        expected_sha256=expected_sha256,
        include_load_breaks=True,
    )
    digest = sha256(trial).hexdigest()
    result: _Record = {
        "schema_version": "connected-joint-review/v1",
        "trace": "BLOCKED",
        "joint_status": "HOLD",
        "building_status": "HOLD",
        "eligible": False,
        "nodes": {},
        "capture_sha256": frame["capture_sha256"],
        "scope_sha256": frame["scope_sha256"],
        "trial_sha256": digest,
    }
    if frame["trace"] != "RECONCILED":
        return {**result, "issue": frame["issue"]}
    try:
        if type(review_members) is not bool or digest != expected_trial_sha256:
            raise ValueError("Check member review selection and retained trial digest")
        plan = model_validate_json_or_error(_Trial, trial)
        if (plan.capture_sha256, plan.scope_sha256) != (expected_sha256, scope_sha256):
            raise ValueError("Stale reinforcement schedule")
        packet = json.loads(scope)
        if (
            frame["column_weight_application"] != "upper_node"
            or not set(packet["roof_nodes"]) <= packet["incidents"].keys()
            or len(set(packet["roof_nodes"])) != len(packet["roof_nodes"])
        ):
            raise ValueError(
                "Require distinct roof nodes and upper-node column weights"
            )
        data = model_validate_json_or_error(_Capture, capture)
        probes = _probes(packet, data)
        legs, stacks = _columns(frame, data, plan, review_members)
        lines, beams = _lines(frame, packet, plan, review_members)
        nodes = {
            name: _node(name, packet, frame, legs, lines)
            for name in packet["incidents"]
        }
    except (InputContractError, KeyError, ValueError) as exc:
        return {**result, "issue": {"code": "CONNECTED_JOINT", "message": str(exc)}}
    return {
        **result,
        "trace": "SCREENED",
        "basis": frame["basis"],
        "combinations": probes,
        "method": "IS 13920:2016 Cl. 7.2.1 with Amendment 1, conditional 1.4 comparison",
        "trial": plan.model_dump(mode="json"),
        "nodes": nodes,
        "below": _flags(nodes),
        "stacks": stacks,
        "lines": beams,
        "member_checks": "SCREENED" if review_members else "NOT_EVALUATED",
        "beam_components": frame["beam_components"][1:],
        "column_components": frame["column_components"],
        "limitations": [
            "Project seismic basis, frame participation and factored action coverage unresolved.",
            "No coupled torsion acceptance, joint shear mechanism, confinement or anchorage approval.",
            "Slab participation, bar routes, restraint and long-term serviceability unresolved.",
        ],
    }
