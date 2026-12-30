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
from structural_lib.codes.is13920.joint_paths import tie_axis, tie_hook_witnesses
from structural_lib.core.errors import InputContractError

from .building_loads import reconcile_building_loads_v1
from .column_stack import review_column_stack_trial_v1
from .concurrent_beams import _evaluate, _Trial
from .contracts.common import model_validate_json_or_error, parse_json_or_error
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


def _joint_fit(
    geometry: _Record, cage: ThroughCage, plan: _Trial
) -> tuple[str, dict[str, str]]:
    """Map each through mark to its section bar by actual position and diameter."""
    pair = geometry["pairs"]["X"]
    if (
        pair["members"] != plan.members
        or geometry["beam_revision"] != plan.beam_revision
    ):
        raise ValueError(
            "The X sections and through schedule require the same spans and revision."
        )
    status = str(geometry["straight_trial"])
    if pair["status"] != "ALIGNED":
        return status, {}
    remaining = {
        (b.x_from_left_mm - cage.width_mm / 2, b.y_from_top_mm, b.diameter_mm): b.bar_id
        for b in cage.bars()
    }
    marks = {}
    for p in geometry["paths"]:
        if p["axis"] == "X":
            key = p["start_mm"][1], -p["start_mm"][2], p["diameter_mm"]
            if key not in remaining:
                return "FAIL", {}
            marks[p["bar_id"]] = remaining.pop(key)
    return ("FAIL", {}) if remaining else (status, marks)


def _joints(
    cage: ThroughCage,
    stack: _Record,
    geometry: _Record,
    levels: tuple[float, ...],
    ends: tuple[ExteriorReturn | None, ExteriorReturn | None],
) -> _Record:
    trial = stack["trial"]
    steel = trial["reinforcement"]
    tie = steel["tie"]
    restraints = stack["cage"]["paths"]
    if len(levels) < 2 or not tie or stack["cage"]["status"] != "PASS":
        return {
            "status": (
                stack["cage"]["status"] if stack["cage"]["status"] == "FAIL" else "HOLD"
            ),
            "issue": "Require actual hoop levels and a verified tied cage.",
        }
    outer = trial["b_mm"] / 2 - steel["nominal_cover_mm"] - tie["diameter_mm"] / 2
    step = max(b - a for a, b in pairwise(levels))
    shift = tie["internal_bend_radius_mm"] + tie["diameter_mm"] / 2
    paths = [p for p in geometry["paths"] if p["axis"] in ("X", "Y")]
    collisions = tie_hook_witnesses(
        members=paths,
        restraints=restraints,
        width=trial["b_mm"],
        depth=trial["D_mm"],
        levels=levels,
    )
    # The actual restrained pair defines the direction, independently of its mark.
    offsets = {tie_axis(path): path["station_offset_mm"] for path in restraints}
    crossing: dict[float, set[float]] = {}
    for path in paths:
        if path["axis"] == "Y":
            crossing.setdefault(path["diameter_mm"], set()).add(-path["start_mm"][2])
    # An empty crossing set still allows an independent failure on the X cage.
    gaps = [
        min(
            tie_clearance(
                cage,
                end=end,
                hoop_levels_mm=levels,
                hoop_x_mm=outer,
                tie_mm=tie["diameter_mm"],
                cross_offsets_mm=(offsets["X"], offsets["Y"]),
                cross_shift_mm=shift,
                crossing_diameter_mm=diameter,
                crossing_depths_mm=tuple(depths),
            )
            for diameter, depths in (crossing.items() or [(0.0, set())])
        )
        for index, end in enumerate((ends[0], None, ends[1]))
        if index == 1 or end is not None
    ]
    zone = max((e.zone_mm for e in ends if e is not None), default=0.0)
    adequate = (
        tie["closed"]
        and step <= tie["spacing_mm"]
        and levels[0] <= -zone
        and levels[-1] >= cage.depth_mm + zone
        and all(
            b - a >= max(offsets.values()) + tie["diameter_mm"]
            for a, b in pairwise(levels)
        )
        and min(gaps) > 0
    )
    complete = len(gaps) == 3 and all(
        geometry["pairs"][axis]["status"] == "ALIGNED" for axis in "XYZ"
    )
    return {
        "restraints": restraints,
        "gaps_mm": gaps if complete else None,
        "max_step_mm": step,
        "straight_leg_status": (
            "FAIL" if not adequate else "CLEAR" if complete else "HOLD"
        ),
        "unavoidable_hook_clashes": collisions,
        # Hand, perimeter closure and assembly are absent in this legacy input.
        "status": "FAIL" if not adequate or any(collisions.values()) else "HOLD",
    }


def _details(
    inputs: _Record, scope: _Record, plan: _Trial, geometry: _Record, stack: _Record
) -> _Record:
    cage = plan.cage()
    # An omitted fixture supplies no length or restraint credit. Keep the
    # two slots in order so one end cannot silently stand in for the other.
    fixtures = inputs.get("returns")
    if fixtures is None:
        fixtures = [None, None]
    if not isinstance(fixtures, list) or len(fixtures) != 2:
        raise ValueError("Identify the left and right exterior fixtures separately.")
    ends = tuple(
        ExteriorReturn(**{"simultaneous_row_kn": None, **v}) if v is not None else None
        for v in fixtures
    )
    a, b = plan.members
    left, right = scope["members"][a], scope["members"][b]
    x0, x1 = left["i_mm"][0], right["j_mm"][0]
    faces = [scope["faces_mm"][m] for m in plan.members]
    clear = faces[0][1] - faces[0][0]
    trial = stack["trial"]
    if (
        not cage.side_rows_mm
        or x1 <= x0
        or any(
            e.support_mm != trial["b_mm"] or e.cover_mm != plan.end_cover_mm
            for e in ends
            if e is not None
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
        node: (
            check_return(cage, end, centre_x_mm=x, outward=direction)
            if end is not None
            else {"result": "HOLD", "issue": "Missing exterior return."}
        )
        for node, end, x, direction in (
            (left["i_node"], first, x0, -1),
            (right["j_node"], last, x1, 1),
        )
    }
    fit, marks = _joint_fit(geometry, cage, plan)
    evidence = _joints(
        cage, stack, geometry, tuple(inputs.get("tie_levels_mm") or ()), pair
    )
    link_plan = inputs.get("links")
    links = (
        link_detail(cage, clear_mm=clear, **link_plan)
        if link_plan
        and all(
            link_plan.get(k) is not None for k in ("closed", "angle_deg", "tail_mm")
        )
        and len(link_plan.get("stations_mm") or ()) >= 2
        else {
            "link_detail": "HOLD",
            "issue": "Supply the link arrangement on both spans.",
        }
    )
    lengths = (
        through_lengths(cage, x1 - x0 - trial["b_mm"], (first, last))
        if fit == "CLEAR"
        and first is not None
        and last is not None
        and all(row["geometry"] == "PASS" for row in supports.values())
        else {}
    )
    # Join the actual marks to the ordered section bars, including the index
    # in each service stress vector. A cut length is only a nominal quantity.
    by_id = {bar.bar_id: (index, bar) for index, bar in enumerate(cage.bars())}
    for path in geometry["paths"]:
        if path["axis"] != "X" or not marks:
            continue
        index, bar = by_id[marks[path["bar_id"]]]
        main = bar.row in ("top", "bottom")
        key = "main_cut_mm" if main else "side_cut_mm"
        path.update(
            section_bar_id=bar.bar_id,
            section_bar_index=index,
            cut_length_mm=lengths.get(key),
            terminations={
                node: {
                    "path": "bend_90" if main else "straight",
                    "available_mm": row.get(
                        "net_straight_mm" if main else "side_net_mm"
                    ),
                }
                for node, row in supports.items()
            },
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
    Joint actions are global XYZ at the node in kN and kNm. Face offsets
    follow each member's positive axis. Nominal bar lengths and individual
    checks remain diagnostic. A known failure rejects the trial even when
    other evidence is incomplete. No trial establishes member approval.
    """
    empty: _Record = {
        "trace": "HOLD",
        "eligible": False,
        "member_status": "HOLD",
        "trial_status": "HOLD",
        "frames": {},
    }
    frame = reconcile_building_loads_v1(
        capture,
        scope=scope,
        scope_sha256=scope_sha256,
        expected_sha256=expected_sha256,
        include_load_breaks=True,
    )
    if frame["trace"] != "RECONCILED":
        return {**empty, "issue": frame["issue"]}
    try:
        if sha256(connection).hexdigest() != connection_sha256:
            raise ValueError("Changed connection revision.")
        data = parse_json_or_error(connection)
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
        if stack["status"] != "REVIEWED":
            raise ValueError("Column trial is missing or inconsistent.")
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
    failed = _failures(details, line, stack)
    return {
        **empty,
        "trace": "REVIEWED",
        "trial_status": "FAIL" if failed else "HOLD",
        "basis": frame["basis"],
        "selectors": schedule["cases"],
        "failed": failed,
        "frames": actions,
        "details": details,
        "connection_sha256": connection_sha256,
        "capture_sha256": frame["capture_sha256"],
        "scope_sha256": frame["scope_sha256"],
        "beam_components": frame["beam_components"][1:],
        "column_components": frame["column_components"],
        "joint_components": frame["support_components"],
        "stack_trial": stack["trial_status"],
        "column_trial_sha256": stack["trial_sha256"],
        "panels": {k: r["panels"] for k, r in cases.items()},
    }
