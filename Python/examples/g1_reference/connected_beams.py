"""Connected D13C trials for a known synthetic frame. No design selection."""

from __future__ import annotations

import json
import runpy
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

from structural_lib.codes.is456.beam.connected_detail import (
    ExteriorReturn,
    check_return,
    edge_clearance,
    link_detail,
    panel_strip,
)
from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
)
from structural_lib.services.concurrent_beams import _Trial
from structural_lib.services.connected_beams import (
    encode_packet,
    project_stack,
    review_connected_beams_v1,
)
from structural_lib.services.pad_connection import review_pad_connection_v1

HERE = Path(__file__).resolve().parent
BEAM = runpy.run_path(str(HERE / "concurrent_beams.py"))
D10 = BEAM["JOINT"]
D09 = D10["D09"]
D08 = D10["D08"]
D12E = runpy.run_path(str(HERE / "pad_resistance.py"))
PINS = {
    "R1": "3445b7b18dc600fbf54f2645933c95a7ec903f2bb97a248c85bab98df4695f3b",
    "R2": "c96e0fda7ec9e7da08e979d66280f6994b875f60256b5705e8fe28a6a3caeeb8",
}


def digest(raw):
    return sha256(raw).hexdigest()


def packet(rev):
    previous = BEAM["inputs"](rev, "B2")
    raw = previous.pop("trial")
    if digest(raw) != previous.pop("trial_sha256"):
        raise ValueError("Changed B2 parent")
    beams = json.loads(raw)
    joint = json.loads(D10["joint_input"]())
    export = json.loads(previous["capture"])
    old = D09["trial"]("C2")
    if digest(old) != D09["TRIAL_HASHES"]["C2"]:
        raise ValueError("Changed C2 parent")
    column = json.loads(old)
    projection = project_stack(export, list(column["members"]))
    column["capture_sha256"] = digest(projection)
    trial = joint["trials"]["J2-C2"]
    trial.update(
        joint_revision="J3",
        beam_revision="B3",
        column_trial_sha256=digest(encode_packet(column)),
    )
    for member, record in trial["schedules"].items():
        if member not in column["members"]:
            record["revision"] = "B3"
        if member in beams["members"]:
            for side, y in (("L", -106), ("R", 106)):
                for i, z in enumerate((175, 375), 1):
                    record["bars_mm"][f"{side}{i}"] = {
                        "centre_mm": [y, z],
                        "diameter_mm": 8,
                    }
    joint.update(
        trials={"J3-C2": trial},
        beam_sha256=previous["expected_sha256"],
        column_sha256=column["capture_sha256"],
        cases=export["cases"],
    )
    beams.update(
        beam_revision="B3",
        side_rows_mm=[175, 375],
        side_diameter_mm=8,
        schedule_sha256=digest(encode_packet(joint)),
    )
    # Both fixtures have an explicit simultaneous per-row resultant rating.
    # This is a synthetic boundary, never inferred from the existing hoops.
    end = {
        "support_mm": 450,
        "cover_mm": 40,
        "reach_mm": 360,
        "inside_radius_mm": 260,
        "tail_mm": 700,
        "tolerance_mm": 10,
        "zone_mm": 1000,
        "simultaneous_row_kn": 500,
    }
    detail = {
        "section": beams,
        "joint": joint,
        "column": column,
        "layout": "J3-C2",
        "parent_beam": "B2",
        "exterior_fixture": "MIRRORED_GEOMETRY_ONLY",
        "returns": [end, end.copy()],
        "links": {
            "closed": True,
            "angle_deg": 135,
            "tail_mm": 100,
            "stations_mm": list(range(25, 4550, 150)),
        },
        "tie_levels_mm": [
            *range(-1030, -30, 100),
            -30,
            64,
            140,
            215,
            300,
            390,
            430,
            *range(525, 1626, 100),
        ],
    }
    return previous, detail


def inputs(rev):
    source, detail = packet(rev)
    return {
        **source,
        "connection": encode_packet(detail),
        "connection_sha256": PINS[rev],
    }


def inspect(rev):
    args = inputs(rev)
    result = review_connected_beams_v1(**args)
    if result["trace"] != "REVIEWED":
        raise ValueError(result["issue"])
    return result, json.loads(args["connection"])


def floor(detail, frames):
    section = _Trial.model_validate(detail["section"])
    cage = section.cage()
    column = detail["column"]
    steel = column["reinforcement"]
    basis = D08["_read"](D08["D03"] / "basis.json", D08["CURRENT"]["basis_sha256"])
    panel = "L1-P-A1"
    slab = basis["sections"][panel]
    model = D08["_read"](HERE / "reference.json", D08["CURRENT"]["model_sha256"])[
        "trial"
    ]
    dx = model["x_mm"]["B"] - model["x_mm"]["A"]
    dy = model["y_mm"]["2"] - model["y_mm"]["1"]
    thickness = model["panel"]["thickness_mm"]
    dist, pitch = slab["distribution_X_mm"]
    cover = slab["clear_cover_mm"]
    # The concrete frame and applied pressures stay fixed for the comparison.
    loads = {}
    for frame in frames.values():
        for case, panels in frame["panels"].items():
            value = panels[panel]["strip_knm_m"]
            if value != loads.setdefault(case, value):
                raise ValueError("A1 demands differ. Recheck alternatives separately.")

    def demand(use):
        return max(
            value
            for case, value in loads.items()
            if frames["R1"]["selectors"][case]["design_use"] == use
        )

    panels = {}
    grids = {}
    for row, start in (
        (slab, 70),
        (basis["controls"]["slab_inadequate"], 100),
        (basis["controls"]["slab_changed"], 62.5),
    ):
        dia, step = row["bottom_mm"]
        xs = tuple(
            start + step * i
            for i in range(int((dx - cover - dia / 2 - start) // step) + 1)
        )
        grids[row["revision"]] = xs
        panels[row["revision"]] = panel_strip(
            width_mm=dx,
            span_mm=dy,
            thickness_mm=thickness,
            centres_mm=xs,
            diameter_mm=dia,
            cover_mm=cover,
            ultimate_knm_m=demand("ultimate"),
            service_knm_m=demand("service"),
        )
    xlegs = tuple(x + column["b_mm"] / 2 for x in detail["links"]["stations_mm"])
    yleg = cage.width_mm / 2 - cage.x_mm[0] + (cage.link_mm + cage.diameter_mm) / 2

    def fit(xs):
        return edge_clearance(
            cage,
            centres_mm=xs,
            diameter_mm=10,
            slab_depth_mm=thickness - cover - 5,
            distribution_mm=dist,
            distribution_pitch_mm=pitch,
            beam_links_mm=xlegs,
            column_x_mm=tuple(
                offset + x
                for offset in (0, dx)
                for x, _ in column["bar_centres_xy_mm"].values()
            ),
            column_bar_mm=steel["longitudinal_bar_diameter_mm"],
            tie_levels_mm=tuple(detail["tie_levels_mm"]),
            tie_mm=steel["tie"]["diameter_mm"],
            cross_offset_mm=steel["cross_ties"][0]["station_offset_mm"],
            y_link_axes_mm=(yleg, dx - yleg),
            extension_mm=500,
        )

    good = {k: fit(xs) for k, xs in grids.items() if panels[k]["flexure"] == "PASS"}
    displaced = fit(tuple(x + 30 for x in grids["P1"]))
    return panels, good, grids, displaced["fit"]


def route(revision, run, connection):
    base = run["frames"]["base"]
    if any(abs(row[5]) > 1e-7 for row in base.values()):
        return "HOLD_BASE_TORSION"
    if revision != "R1":
        return "HOLD_UNBOUND"
    data = D12E["inputs"]("F2")
    footing = review_pad_connection_v1(**data)
    # D12E uses the same K=1 no-sway condition with a distinct source note.
    stack = json.loads(data["column_trial"])
    current = deepcopy(connection["column"])
    for trial in (stack, current):
        for leg in trial["members"].values():
            for direction in ("x", "y"):
                leg[direction].pop("basis")
    if (
        stack != current
        or footing["basis"] != run["basis"]
        or footing["connection_status"] != "PASS"
        or footing["cases"].keys() != base.keys()
        or any(
            [-v for v in row] != footing["cases"][k]["on_pad_at_face"]
            for k, row in base.items()
        )
    ):
        raise ValueError(
            "Support evidence belongs to another column, revision or case."
        )
    return "F2_SYNTHETIC_ONLY"


def details(output):
    data = output["details"]
    joint = data["joint"]
    return {
        **data["lengths"],
        **data["links"],
        **data["side"],
        "ends": {name.split("-")[-1]: v for name, v in data["supports"].items()},
        "straight_ld_mm": {
            k: calculate_development_length_unrounded(v, 25, 500)
            for k, v in (("B1", 20), ("B2", 16), ("side", 8))
        },
        "minimum_joint_gap_mm": min(
            v["minimum_gap_mm"] for v in joint["clearances"].values()
        ),
        "joint_x_area_mm2": joint["pairs"]["X"]["through_area_mm2"],
        "through": data["fit"],
        "column_ties": data["ties"]["status"],
        "joint_status": joint["joint_status"],
    }


def alternatives(panels, edge, runs):
    columns = D09["review"]()
    joints = D10["review"]()["trials"]
    original = D08["review"]()["strip"]["revisions"]
    outcomes = {}
    for p, slab in panels.items():
        if slab["flexure"] != original[p]["flexure_only"]:
            raise ValueError("Finite panel and original strip decisions differ.")
        for key, joint in joints.items():
            j, c = key.split("-")
            failed = [
                name
                for name, status in (
                    (p, slab["flexure"]),
                    (j, joint["straight_trial"]),
                    (c, columns[c]["cage"]["status"]),
                )
                if status == "FAIL"
            ]
            admitted = not failed
            blocked = admitted and (
                edge[p]["fit"] == "FAIL"
                or slab["service"] == "FAIL"
                or any(r["failed"] for r in runs.values())
            )
            outcomes[f"{p}/{j}/{c}"] = {
                "legacy_failures": failed,
                "status": "FAIL" if failed or blocked else "HOLD",
                "revised_trial": admitted,
                "eligible": False,
            }
    return outcomes


def controls(detail, displaced):
    cage = _Trial.model_validate(detail["section"]).cage()
    a, c = (ExteriorReturn(**end) for end in detail["returns"])

    def end(value, sign=-1):
        return check_return(
            cage, value, centre_x_mm=0 if sign < 0 else 10000, outward=sign
        )["result"]

    def links(**change):
        return link_detail(cage, clear_mm=4550, **{**detail["links"], **change})[
            "link_detail"
        ]

    def examine(kind):
        trial = deepcopy(detail)
        source, _ = packet("R1")
        schedules = trial["joint"]["trials"]["J3-C2"]["schedules"]
        x = schedules["L1-X-2-BC"]["bars_mm"]
        if kind == "staggered_joint":
            x["L1"]["centre_mm"][1] += 10
        elif kind == "missing_side":
            del x["L1"]
        elif kind == "bar_clash":
            for m in ("L1-Y-B-12", "L1-Y-B-23"):
                schedules[m]["bars_mm"]["Y1-1"]["centre_mm"][1] = 50
        elif kind == "tie_clash":
            levels = trial["tie_levels_mm"]
            levels[levels.index(64)] = 50
        elif kind == "missing_upper":
            capture = json.loads(source["capture"])
            del capture["rows"]["U0"]["C-B2-L1-RF"]
            source["capture"] = encode_packet(capture)
        elif kind == "wrong_revision":
            source, _ = packet("R2")
        trial["section"]["schedule_sha256"] = digest(encode_packet(trial["joint"]))
        raw = encode_packet(trial)
        result = review_connected_beams_v1(
            **source, connection=raw, connection_sha256=digest(raw)
        )
        return (
            "HOLD"
            if result["trace"] != "REVIEWED"
            else "FAIL" if result["failed"] else "CLEAR"
        )

    return dict(
        short_left=end(replace(a, tail_mm=550)),
        short_right=end(replace(c, tail_mm=550), 1),
        tight_turn=end(replace(a, inside_radius_mm=190)),
        unrestrained=end(replace(a, simultaneous_row_kn=None)),
        weak_restraint=end(replace(a, simultaneous_row_kn=490)),
        open_link=links(closed=False),
        wide_links=links(stations_mm=detail["links"]["stations_mm"][::2]),
        misplaced_slab=displaced,
        **{
            k: examine(k)
            for k in (
                "bar_clash",
                "tie_clash",
                "staggered_joint",
                "missing_side",
                "missing_upper",
                "wrong_revision",
            )
        },
    )


def review():
    frames = {}
    evidence = {}
    packets = {}
    for revision in PINS:
        row, setup = inspect(revision)
        packets[revision] = setup
        row["frames"]["foundation_route"] = route(revision, row, setup)
        frames[revision] = row.pop("frames")
        evidence[revision] = row
    if details(evidence["R1"]) != details(evidence["R2"]):
        raise ValueError("Do not combine different geometry evaluations.")
    setup = packets["R1"]
    panels, edge, grids, displaced = floor(setup, evidence)
    return {
        "results": {
            "frames": frames,
            "detail": details(evidence["R1"]),
            "panels": panels,
            "geometry": {
                "edge": edge,
                "tie_gaps_mm": evidence["R1"]["details"]["ties"]["gaps_mm"],
            },
            "alternatives": alternatives(panels, edge, evidence),
            "controls": controls(setup, displaced),
            "selected": None,
            "building_status": "HOLD",
        },
        "evidence": evidence,
        "grids_mm": grids,
        "inputs": packets,
    }


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, allow_nan=False))
