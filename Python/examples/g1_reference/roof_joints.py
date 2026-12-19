"""Synthetic two-storey connected trials. No seismic or detailing approval."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

from structural_lib.design.is13920.joint import review_connected_joints_v1

HERE = Path(__file__).resolve().parent
FRAME = runpy.run_path(str(HERE / "building_loads.py"))
STACK = runpy.run_path(str(HERE / "column_stack.py"))
PINS = FRAME["PINS"]["R2"]
TRIAL_HASHES = {
    "20": "438bcc3245152b46c1f7d00f27ca5838426e04e341eadc52e23d9bf3ce8ea2f3",
    "two_lines": "674c6c497740876cfb6b41940e3e28e6480d05c743819659dc8fb0cde2e7333b",
    "main12": "383782455ea6a7d9a9970a35287cc6ba76f34d558ff39f6cf292e38115f21016",
    "slab": "e1f9201cabdb04ec339ff1abc7e9d82650e00f458a9ff1926b6dd5f69fca7945",
    "omit_web": "94684622ee67f0d22763139cecd84c72bde1c30681b6b56c86156cddad2e9fd6",
    "include_web": "9b8dc713cef29a5771b5af6b8964332ca89e9c6d2229847febe1b67201a90908",
    "trade": "d9c64be032d14db369975c434c888f18047a080682c38da6ed13316584c6ac76",
}
# Columns in grid order A1,A2,A3,B1,...,C3. Both storeys share each choice.
SCHEDULE = {
    "20": [20] * 9,
    "two_lines": [20, 20, 20, 22, 20, 22, 20, 20, 20],
    "main12": [20, 25, 20, 28, 28, 28, 20, 25, 20],
    "slab": [20, 25, 20, 28, 28, 28, 20, 25, 20],
    "omit_web": [25] * 9,
    "include_web": [25] * 9,
    "trade": [20, 25, 20, 32, 25, 28, 20, 25, 20],
}
# Explicit trial geometry. Offset, internal bend radius, transverse half distances.
DETAIL = {
    20: (60, 12, 165, 190),
    22: (61, 12, 164, 189),
    25: (62.5, 14, 162.5, 187.5),
    28: (64, 15, 161, 186),
    32: (66, 17, 159, 184),
}


def _stack(node, diameter, revision, scope):
    stack = json.loads(STACK["trial"]("C2"))
    stack.update(capture_sha256=PINS[1], reinforcement_revision=revision)
    sample = next(iter(stack["members"].values()))
    stack["members"] = {}
    for suffix in ("B0-L1", "L1-RF"):
        name = f"C-{node}-{suffix}"
        member = scope["members"][name]
        stack["members"][name] = {
            **sample,
            **{k: member[k] for k in ("element_id", "i_node", "j_node")},
        }
    edge, r, x, y = DETAIL[diameter]
    cage = stack["reinforcement"]
    cage.update(
        longitudinal_bar_diameter_mm=diameter,
        bar_center_offset_mm=edge,
        detailing_basis_reference="SE9A hypothetical local hoop and two cross-ties",
    )
    cage["tie"].update(
        diameter_mm=8, spacing_mm=45, internal_bend_radius_mm=r, hook_tail_mm=75
    )
    for tie, offset in zip(cage["cross_ties"], [12, 24], strict=True):
        tie["station_offset_mm"] = offset
    stack["bar_centres_xy_mm"] = {
        f"C{i}": v
        for i, v in enumerate(
            [[-x, -y], [0, -y], [x, -y], [-x, 0], [x, 0], [-x, y], [0, y], [x, y]], 1
        )
    }
    return stack


def _line(level, axis, index, revision):
    roof = level == "RF"
    x = axis == "X"
    prefix = f"{level}-{axis}-{index}"
    sides = [150, 400] if x else [210, 340]
    xs = [46, 102, 198, 254]
    top = 48 if x else 94
    dia = 12
    if not roof:
        xs = (
            (
                [46, 84, 122, 178, 216, 254]
                if index != "3"
                else [46, 115.33333333333334, 184.66666666666666, 254]
            )
            if x
            else [46, 122, 178, 254]
        )
        sides = [175, 375] if x else [200, 350]
    elif revision in ("20", "two_lines"):
        xs, top, dia, sides = [48, 104, 196, 252], 50 if x else 90, 16, []
    elif revision == "omit_web":
        sides = []
    slab = roof and revision == "slab"
    return {
        "members": [prefix + "-" + s for s in (("AB", "BC") if x else ("12", "23"))],
        "beam_revision": revision,
        "profile": "rectangular_M25_Fe500_straight_through_closed_Fe415",
        "width_mm": 300,
        "depth_mm": 550,
        "x_mm": xs,
        "top_mm": top,
        "diameter_mm": dia,
        "link_mm": 10,
        "pitch_mm": 45 if roof and dia == 12 else 150,
        "side_rows_mm": sides,
        "side_diameter_mm": 8 if sides else 0,
        "end_cover_mm": 40,
        "service_steel_mpa": 300,
        "service_concrete_mpa": 11.25,
        "extra_top_area_mm2": 78.53981633974483 if slab else 0,
        "extra_depth_from_top_mm": 35 if slab else None,
    }


def schedule(revision):
    scope = json.loads(FRAME["packets"]("R2")[0])
    nodes = [a + n for a in "ABC" for n in "123"]
    data = {
        "schema_version": "connected-joint-trial/v1",
        "reinforcement_revision": revision,
        "capture_sha256": PINS[1],
        "scope_sha256": PINS[0],
        "stacks": {
            node: _stack(node, dia, revision, scope)
            for node, dia in zip(nodes, SCHEDULE[revision], strict=True)
        },
        "lines": {
            f"{level}-{axis}-{i}": _line(level, axis, i, revision)
            for level in ("L1", "RF")
            for axis, grid in [("X", "123"), ("Y", "ABC")]
            for i in grid
        },
    }
    return json.dumps(
        data, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def review(revision="main12", *, review_members=True):
    scope, capture = FRAME["packets"]("R2")
    return review_connected_joints_v1(
        capture,
        scope=scope,
        scope_sha256=PINS[0],
        expected_sha256=PINS[1],
        trial=schedule(revision),
        expected_trial_sha256=TRIAL_HASHES[revision],
        review_members=review_members,
    )


if __name__ == "__main__":
    result = review()
    print(result["trace"], result["joint_status"], result.get("issue", ""))
    for name, node in sorted(result["nodes"].items()):
        print(name, {k: r["envelope"]["ratio"] for k, r in node["directions"].items()})
