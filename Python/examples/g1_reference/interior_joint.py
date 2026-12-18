"""Inspect the L1-B2 interior joint without substituting face or section cuts."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
D09 = runpy.run_path(str(HERE / "column_stack.py"))
D07 = D09["D07"]
D08 = runpy.run_path(str(HERE / "slab_beam_line.py"))
CURRENT = D07["CURRENT"]
JOINT_SHA256 = "843144a63120dc3501a832cffdc02e88cf356394ccc4b174ef1debc59dbf7775"


def _column_bars(revision):
    raw = D09["trial"](revision)
    digest = D09["TRIAL_HASHES"][revision]
    if sha256(raw).hexdigest() != digest:
        raise ValueError("Changed D09 trial.")
    trial = json.loads(raw)
    dia = trial["reinforcement"]["longitudinal_bar_diameter_mm"]
    return {
        key: {"centre_mm": xy, "diameter_mm": dia}
        for key, xy in trial["bar_centres_xy_mm"].items()
    }


def _beam_bars(axis, rows, width):
    # Through marks are local trial IDs. D03 measures across from the negative edge.
    return {
        f"{axis}{level}-{n}": {
            "centre_mm": [u - width / 2, depth],
            "diameter_mm": rows["dia_mm"],
        }
        for level, depth in enumerate(rows["y_from_top_mm"], 1)
        for n, u in enumerate(rows["x_from_left_mm"], 1)
    }


def joint_input():
    """Project the geometry and trial schedules, without reading any expected result."""
    read = D07["_read"]
    model = read(HERE / "reference.json", CURRENT["model_sha256"])
    basis = read(D07["REFERENCE"] / "basis.json", CURRENT["basis_sha256"])
    grid = model["grid"]
    node = grid["first_trace"]["intersection"]
    incident = next(x["incident"] for x in grid["intersections"] if x["id"] == node)
    ends = {
        m["id"]: "ij"[m["ends"].index(node)]
        for m in grid["spans"] + grid["columns"]
        if m["id"] in incident
    }
    beam, column = model["trial"]["beam"], model["trial"]["column"]
    sections = basis["sections"]
    original, changed = sections[node], basis["controls"]["joint_changed"]
    rows = sections["L1-X-2"]
    if (
        len(incident) != len(ends)
        or original["X_rows"] != rows["revision"]
        or D08["CURRENT"] != CURRENT
    ):
        raise ValueError(
            "Inconsistent original grid, beam schedule or analysis identity."
        )
    trials = {}
    for jkey, bkey, x_rows, y_rows in [
        (original["revision"], rows["revision"], rows, original["Y_rows"]),
        (changed["revision"], changed["beam_revision"], changed, changed["Y_rows"]),
    ]:
        for ckey, digest in D09["TRIAL_HASHES"].items():
            schedules = {}
            for member, end in ends.items():
                if member in D07["SEGMENTS"]:
                    revision, bars = ckey, _column_bars(ckey)
                else:
                    axis = member.split("-")[1]
                    revision = bkey
                    bars = _beam_bars(
                        axis, x_rows if axis == "X" else y_rows, beam["width_mm"]
                    )
                schedules[member] = {
                    "end": end,
                    "revision": revision,
                    "continuation": "straight_trial",
                    "bars_mm": bars,
                }
            trials[f"{jkey}-{ckey}"] = {
                "joint_revision": jkey,
                "beam_revision": bkey,
                "column_revision": ckey,
                "column_trial_sha256": digest,
                "schedules": schedules,
            }
    loads = basis["loading"]
    joint = {
        "schema_version": "interior-joint/v1",
        "beam_sha256": D08["CAPTURE_SHA256"],
        "column_sha256": D07["CAPTURE_SHA256"],
        "node_id": node,
        "incident_ends": ends,
        "cases": {
            key: {
                "step": 1,
                "design_use": "ultimate" if key.startswith("U") else "service",
                "factors": dict(zip(loads["factor_order"], values, strict=True)),
            }
            for key, values in loads["selectors"].items()
        },
        "loading": "column_weight_once_at_node",
        "unfactored_downward_kn": loads["column_top_kN"],
        "beam_width_mm": beam["width_mm"],
        "beam_depth_mm": beam["depth_mm"],
        "column_x_mm": column["X_mm"],
        "column_y_mm": column["Y_mm"],
        "trials": trials,
    }
    return json.dumps(
        joint, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def review():
    from structural_lib.services.interior_joint import review_interior_joint_v1

    return review_interior_joint_v1(
        D08["capture"](),
        D07["capture"](),
        current_basis=CURRENT,
        expected_beam_sha256=D08["CAPTURE_SHA256"],
        expected_column_sha256=D07["CAPTURE_SHA256"],
        joint=joint_input(),
        expected_joint_sha256=JOINT_SHA256,
        column_trials={key: D09["trial"](key) for key in D09["TRIAL_HASHES"]},
    )


if __name__ == "__main__":
    result = review()
    print(json.dumps(result, allow_nan=False, indent=2))
    if result["status"] != "REVIEWED" or result["equilibrium"] != "PASS":
        raise SystemExit(1)
