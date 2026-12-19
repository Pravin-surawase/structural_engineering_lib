# SPDX-License-Identifier: MIT
"""Bounded through-bar composition for two gross-frame beam spans."""

from __future__ import annotations

import json
from hashlib import sha256
from itertools import pairwise
from typing import Any

from structural_lib.codes.is456.beam.concurrent import ThroughCage
from structural_lib.codes.is456.beam.connected_detail import (
    ExteriorReturn,
    check_return,
    link_detail,
    through_lengths,
    tie_clearance,
)
from structural_lib.codes.is13920.joint_paths import tie_hook_witnesses
from structural_lib.core.errors import InputContractError

from .building_loads import reconcile_building_loads_v1
from .column_stack import review_column_stack_trial_v1
from .concurrent_beams import _evaluate, _Trial
from .contracts.common import model_validate_json_or_error
from .interior_joint import frame_trial_geometry

_Record = dict[str, Any]


def encode_packet(data: Any) -> bytes:
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def project_stack(export: _Record, segments: list[str]) -> bytes:
    """Retain every selector and all 12 end components from the same export."""
    if any(row["kind"] == "column" for row in export.get("lines", ())):
        raise ValueError("A member-loaded column cannot enter a nodal-only stack.")
    if len(set(segments)) != 2:
        raise ValueError("The column stack needs two members.")
    data = {
        k: export[k]
        for k in (
            "basis",
            "source",
            "axes",
            "action_basis",
            "convention",
            "components",
            "cases",
        )
    }
    return encode_packet(
        {
            **data,
            "schema_version": "column-end-actions/v1",
            "member_loading": "nodal_only",
            "members": {k: export["members"][k] for k in segments},
            "rows": {
                name: {k: rows[k] for k in segments}
                for name, rows in export["rows"].items()
            },
        }
    )


def _column_rows(stack: _Record) -> _Record:
    rows = {}
    for member, segment in stack["members"].items():
        for row in segment["rows"]:
            cut = row["cut"]
            service = row.get("service")
            state = service["state"] if service is not None else None
            key = "/".join((row["case_id"], member, row["end"]))
            rows[key] = {
                "cut": [
                    cut[k]
                    for k in (
                        "vx_kn",
                        "vy_kn",
                        "p_kn",
                        "mx_knm",
                        "my_knm",
                        "torsion_knm",
                    )
                ],
                "concrete_mpa": (
                    state["max_concrete_compression_nmm2"]
                    if state is not None
                    else None
                ),
                "utilization": (
                    row["section"]["governing_ratio"] if "section" in row else None
                ),
                "torsion": "HOLD" if "unsupported" in row else "ZERO",
            }
            if service is not None and service["status"] != "PASS":
                rows[key]["service_status"] = service["status"]
                rows[key]["service_issues"] = service["issues"]
    return rows


def _joint_fit(geometry: _Record, cage: ThroughCage, plan: _Trial) -> str:
    if geometry["straight_trial"] != "CLEAR":
        return str(geometry["straight_trial"])
    # Equal end schedules are insufficient when BOTH differ from the section.
    positions = sorted(
        (p["start_mm"][1], -p["start_mm"][2], p["diameter_mm"])
        for p in geometry["paths"]
        if p["axis"] == "X"
    )
    expected = sorted(
        (b.x_from_left_mm - cage.width_mm / 2, b.y_from_top_mm, b.diameter_mm)
        for b in cage.bars()
    )
    members = next(p["members"] for p in geometry["paths"] if p["axis"] == "X")
    return (
        "CLEAR"
        if (
            positions == expected
            and members == plan.members
            and geometry["beam_revision"] == plan.beam_revision
        )
        else "FAIL"
    )


def _joints(
    cage: ThroughCage,
    stack: _Record,
    geometry: _Record,
    levels: tuple[float, ...],
    ends: tuple[ExteriorReturn, ExteriorReturn],
) -> _Record:
    trial = stack["trial"]
    steel = trial["reinforcement"]
    tie = steel["tie"]
    outer = trial["b_mm"] / 2 - steel["nominal_cover_mm"] - tie["diameter_mm"] / 2
    step = max(b - a for a, b in pairwise(levels))
    offsets = {s["tie_id"]: s["station_offset_mm"] for s in steel["cross_ties"]}
    shift = tie["internal_bend_radius_mm"] + tie["diameter_mm"] / 2
    collisions = tie_hook_witnesses(
        members=geometry["paths"],
        restraints=stack["cage"]["paths"],
        width=trial["b_mm"],
        depth=trial["D_mm"],
        levels=levels,
    )
    paths = [p for p in geometry["paths"] if p["axis"] == "Y"]
    (diameter,) = {p["diameter_mm"] for p in paths}
    depths = tuple(sorted({-p["start_mm"][2] for p in paths}))
    gaps = [
        tie_clearance(
            cage,
            end=end,
            hoop_levels_mm=levels,
            hoop_x_mm=outer,
            tie_mm=tie["diameter_mm"],
            cross_offsets_mm=(offsets["XT"], offsets["YT"]),
            cross_shift_mm=shift,
            crossing_depths_mm=depths,
            crossing_diameter_mm=diameter,
        )
        for end in (ends[0], None, ends[1])
    ]
    adequate = (
        tie["closed"]
        and step <= tie["spacing_mm"]
        and levels[0] <= -max(e.zone_mm for e in ends)
        and levels[-1] >= cage.depth_mm + max(e.zone_mm for e in ends)
        and all(
            b - a >= max(offsets.values()) + tie["diameter_mm"]
            for a, b in pairwise(levels)
        )
        and min(gaps) > 0
    )
    return {
        "gaps_mm": gaps,
        "max_step_mm": step,
        "straight_leg_status": "CLEAR" if adequate else "FAIL",
        "unavoidable_hook_clashes": collisions,
        # Hand, perimeter closure and assembly are absent in this legacy input.
        "status": "FAIL" if not adequate or any(collisions.values()) else "HOLD",
    }


def _details(
    inputs: _Record, scope: _Record, plan: _Trial, geometry: _Record, stack: _Record
) -> _Record:
    cage = plan.cage()
    ends = tuple(ExteriorReturn(**v) for v in inputs["returns"])
    a, b = plan.members
    left, right = scope["members"][a], scope["members"][b]
    x0, x1 = left["i_mm"][0], right["j_mm"][0]
    faces = [scope["faces_mm"][m] for m in plan.members]
    clear = faces[0][1] - faces[0][0]
    trial = stack["trial"]
    if (
        len(ends) != 2
        or not cage.side_rows_mm
        or x1 <= x0
        or any(
            e.support_mm != trial["b_mm"] or e.cover_mm != plan.end_cover_mm
            for e in ends
        )
        or any(
            start * 2 != trial["b_mm"] or stop - start != clear for start, stop in faces
        )
        or x1 - x0 != 2 * (clear + trial["b_mm"])
        or (trial["materials"]["fck_nmm2"], trial["materials"]["fy_nmm2"]) != (25, 500)
    ):
        raise ValueError("Expected two matching centred spans and explicit side rows.")
    first, last = ends
    pair = first, last
    supports = {
        node: check_return(cage, end, centre_x_mm=x, outward=direction)
        for node, end, x, direction in (
            (left["i_node"], first, x0, -1),
            (right["j_node"], last, x1, 1),
        )
    }
    fit = _joint_fit(geometry, cage, plan)
    evidence = _joints(cage, stack, geometry, tuple(inputs["tie_levels_mm"]), pair)
    links = link_detail(cage, clear_mm=clear, **inputs["links"])
    lengths = (
        through_lengths(cage, x1 - x0 - trial["b_mm"], pair) if fit == "CLEAR" else {}
    )
    return {
        "supports": supports,
        "joint": geometry,
        "fit": fit,
        "ties": evidence,
        "links": links,
        "side": cage.side_detail(),
        "lengths": lengths,
    }


def _failures(details: _Record, line: _Record, stack: _Record) -> list[str]:
    failed = [
        node
        for node, checks in details["supports"].items()
        if checks["result"] == "FAIL"
    ]
    for name, status in (
        ("through", details["fit"]),
        ("column_ties", details["ties"]["status"]),
        ("beam_links", details["links"]["link_detail"]),
        ("side_bars", details["side"]["side_detail"]),
        ("stack", stack["trial_status"]),
    ):
        if status == "FAIL":
            failed.append(name)
    for key, row in line["rows"].items():
        # D13B's straight trial is retained as a control. Check the actual
        # exterior paths above, without overriding a section failure.
        r = row["response"]
        if "FAIL" in (
            r.get("web"),
            r.get("links"),
            r.get("wall_trial"),
            r.get("torsion_sides"),
            r.get("stress_screen"),
        ) or any(
            (r.get(name) or {}).get("result") == "FAIL"
            for name in ("actual", "equivalent", "opposite")
        ):
            failed.append(key)
    return failed


def review_connected_beams_v1(
    capture: bytes,
    *,
    scope: bytes,
    scope_sha256: str,
    expected_sha256: str,
    connection: bytes,
    connection_sha256: str,
) -> _Record:
    """Recheck a revised nominal through cage on one retained frame.

    The exterior fixtures explicitly repeat the central transverse and column
    steel geometry for interference tests only. They carry no strength or
    restraint decision from that stack. The original frame remains loaded.
    """
    empty: _Record = {
        "trace": "HOLD",
        "eligible": False,
        "member_status": "HOLD",
        "frames": {},
    }
    frame = reconcile_building_loads_v1(
        capture, scope=scope, scope_sha256=scope_sha256, expected_sha256=expected_sha256
    )
    if frame["trace"] != "RECONCILED":
        return {**empty, "issue": frame["issue"]}
    try:
        if sha256(connection).hexdigest() != connection_sha256:
            raise ValueError("Changed connection revision.")
        data = json.loads(connection)
        plan = model_validate_json_or_error(_Trial, encode_packet(data["section"]))
        joint = data["joint"]
        if (
            plan.capture_sha256 != expected_sha256
            or plan.scope_sha256 != scope_sha256
            or plan.schedule_sha256 != sha256(encode_packet(joint)).hexdigest()
            or (joint["beam_width_mm"], joint["beam_depth_mm"])
            != (plan.width_mm, plan.depth_mm)
            or data["exterior_fixture"] != "MIRRORED_GEOMETRY_ONLY"
        ):
            raise ValueError("Mismatched section, schedule or frame.")
        schedule = json.loads(scope)
        column = data["column"]
        stack = review_column_stack_trial_v1(
            project_stack(json.loads(capture), list(column["members"])),
            current_basis=frame["basis"],
            expected_sha256=joint["column_sha256"],
            trial=encode_packet(column),
            expected_trial_sha256=joint["trials"][data["layout"]][
                "column_trial_sha256"
            ],
        )
        if stack["status"] != "REVIEWED" or stack["cage"]["status"] != "PASS":
            raise ValueError("Column trial is missing or not admissible.")
        geometry = frame_trial_geometry(
            encode_packet(joint),
            trial_id=data["layout"],
            stack=stack,
            frame=frame,
            scope=schedule,
            base_revision=data["parent_beam"],
        )
        details = _details(data, schedule, plan, geometry, stack)
        line = _evaluate(frame, schedule, plan)
        beam_rows = {
            k: {"cut": [v["station_mm"], *v["actions"]], "response": v["response"]}
            for k, v in line["rows"].items()
        }
        cases = frame["cases"]
        centre = joint["node_id"]
        nodes = [*details["supports"], centre]
        lower = next(
            m for m, leg in column["members"].items() if leg["j_node"] == centre
        )
        base = column["members"][lower]["i_node"]
        (support,) = [k for k, v in schedule["bases"].items() if v == base]
        reactions = {k: r["supports"][support] for k, r in cases.items()}
        if any(cases[k]["columns"][lower][0] != r for k, r in reactions.items()):
            raise ValueError("Stack/base mismatch.")
        actions = {
            "rows": beam_rows,
            "columns": _column_rows(stack),
            "base": reactions,
            "joint_residuals": {
                k: {n: r["residuals"][n] for n in nodes} for k, r in cases.items()
            },
        }
    except (
        KeyError,
        ValueError,
        InputContractError,
        TypeError,
        StopIteration,
        IndexError,
    ) as exc:
        return {**empty, "issue": str(exc)}
    return {
        **empty,
        "trace": "REVIEWED",
        "basis": frame["basis"],
        "selectors": schedule["cases"],
        "failed": _failures(details, line, stack),
        "frames": actions,
        "details": details,
        "connection_sha256": connection_sha256,
        "stack_trial": stack["trial_status"],
        "column_trial_sha256": stack["trial_sha256"],
        "panels": {k: r["panels"] for k, r in cases.items()},
    }
