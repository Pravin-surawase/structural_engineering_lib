"""SE9B fixed-section alternatives. All dimensions in mm, rotations in degrees."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

from structural_lib.design.is13920.joint import review_joint_routes_v1

ROOF = runpy.run_path(str(Path(__file__).with_name("roof_joints.py")))
PINS = {
    "main12": "e1330e086c41f7859e62a3d78ef1290f9c7f206165a7ced2ac03f716117b600f",
    "slab": "42209759ed8bb31f7323a62b249781782b0fcb1c4021036f21db9f0b2177f2e5",
}


def schedule(revision):
    # X tilt order is inner top, inner bottom, outer top, outer bottom.
    straight = {
        "reach_x_mm": [390, 360],
        "reach_y_mm": [444, 416],
        "tilt_x_deg": [0, 0, 0, 0],
        "side_shift_mm": [0, 0],
        "side_reach_mm": 399,
        "column_turn": "straight",
        "column_tail_mm": 0,
        "first_mm": 46,
        "pitch_mm": 45,
        "corner": [1, 1],
        "lift_mm": 0,
        "hand": 1,
    }
    x_only = dict(straight, side_shift_mm=[22, 0], lift_mm=10, corner=[-1, 1], hand=-1)
    reroute = dict(
        straight,
        side_shift_mm=[28, -22],
        column_turn="X",
        column_tail_mm=200,
        first_mm=48,
        pitch_mm=41,
        lift_mm=14,
        corner=[1, -1],
    )
    fan = dict(
        straight,
        reach_x_mm=[396, 366.05],
        tilt_x_deg=[5.25, -1.62, 3.7, -2.7],
        side_shift_mm=[39.9, -22],
        lift_mm=16,
        pitch_mm=41,
        corner=[-1, -1],
        hand=-1,
    )
    options = (
        {
            "straight": straight,
            "x_only": x_only,
            "reroute": reroute,
            "fan": fan,
            "fan_y": dict(fan, column_turn="Y", column_tail_mm=200),
        }
        if revision == "main12"
        else {"fan": fan}
    )
    plan = {
        "schema_version": "joint-routes/v1",
        "trial_sha256": ROOF["TRIAL_HASHES"][revision],
        "budget": {
            "longitudinal_gap_mm": 25,
            "axis_mm": 1,
            "diameter_over_mm": 0.5,
            "station_mm": 1,
            "cut_short_mm": 10,
        },
        "options": options,
    }
    return json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()


def packets(revision):
    scope, capture = ROOF["FRAME"]["packets"]("R2")
    return {
        "capture": capture,
        "scope": scope,
        "scope_sha256": ROOF["PINS"][0],
        "expected_sha256": ROOF["PINS"][1],
        "trial": ROOF["schedule"](revision),
        "expected_trial_sha256": ROOF["TRIAL_HASHES"][revision],
        "routes": schedule(revision),
        "expected_routes_sha256": PINS[revision],
    }


def review(revision="main12", *, record_paths=False):
    return review_joint_routes_v1(**packets(revision), record_paths=record_paths)


if __name__ == "__main__":
    for key in PINS:
        result = review(key)
        if result["trace"] != "SCREENED":
            raise ValueError(result["issue"])
        for name, row in result["variants"].items():
            print(
                key,
                name,
                row["status"],
                len(row["failed_nodes"]),
                result["building_status"],
            )
