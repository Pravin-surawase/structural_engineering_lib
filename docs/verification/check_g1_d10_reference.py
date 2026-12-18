"""Independent six-end joint verification using D03 and optional fresh frame solves."""

from __future__ import annotations

import argparse
import json
import math
import runpy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAME = HERE / "g1-d03"
MODEL = HERE.parents[1] / "Python/examples/g1_reference/reference.json"
TARGETS = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
JOINT = "843144a63120dc3501a832cffdc02e88cf356394ccc4b174ef1debc59dbf7775"
FLOOR = "c81f38eb32b359ec020565f0533819f6c7a09bafd21e1ce84e360b8b46a32f8d"
STACK = "1399e3ae19ef933ad9ab0935bb368bc1690fc8582fe5a2e8f5e8260ec770e386"
CAGES = {
    "C1": "70e1e34055578ffd3042a42399c03f6d48e9f4acd0bfa9b77e694e8a9e15639c",
    "C2": "82a5309147489ad00b283de7051950375ef0571dcc880307d95d20944fec1530",
}
# Global offsets (m) of the remote ends relative to L1-B2.
OFFSETS = {
    "L1-X-2-AB": (-5, 0, 0),
    "L1-X-2-BC": (5, 0, 0),
    "L1-Y-B-12": (0, -4, 0),
    "L1-Y-B-23": (0, 4, 0),
    "C-B2-B0-L1": (0, 0, -3.2),
    "C-B2-L1-RF": (0, 0, 3.2),
}


def require(ok, where):
    if not ok:
        raise ValueError(f"Joint reference mismatch at {where}")


def read(path, digest):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == digest, path.name)
    return json.loads(raw)


def compare(actual, expected, where):
    require(
        type(actual) in (int, float)
        and math.isfinite(actual)
        and abs(actual - expected) <= 1e-7 + 1e-9 * abs(expected),
        where,
    )
    return abs(actual - expected)


def from_far_end(pair, side, member, g):
    """Eliminate the near action by summing about the joint, using the other end."""
    fx, fy, fz, mx, my, mz = pair[6:] if side == "i" else pair[:6]
    dx, dy, dz = OFFSETS[member]
    # 8 kPa over two half strips plus 3 kN/m on X, beam weight only on Y.
    w = g * (abs(dx) * (8 * 4 + 3) + abs(dy) * 3)
    return [
        fx,
        fy,
        fz - w,
        mx + dy * (fz - w / 2) - dz * fy,
        my + dz * fx - dx * (fz - w / 2),
        mz + dx * fy - dy * fx,
    ]


def check_trial(trial, j, c, refs):
    original = j == "J1"
    require(
        (trial["joint_revision"], trial["beam_revision"], trial["column_revision"])
        == (j, "B1" if original else "B2", c)
        and trial["changed_beam_steel"] is (not original)
        and trial["column_trial_sha256"] == CAGES[c]
        and not trial["issues"]
        and trial["column_cage_status"] == ("FAIL" if c == "C1" else "PASS")
        and trial["column_member_status"]
        == trial["joint_status"]
        == trial["anchorage"]
        == trial["confinement"]
        == "HOLD",
        "trial identity",
    )
    # D03 X & Y rows use the negative width edge as datum. C2 is the D09
    # sensitivity specimen. Its 60 mm inset is checked independently here.
    dia = 20 if original else 16
    across = [-100, 0, 100] if original else [-102, -34, 34, 102]
    levels = {"X": [50, 500], "Y": [75, 475] if original else [90, 460]}
    cx, cy = (170, 195) if c == "C1" else (165, 190)
    schedule = [(x, y) for y in (-cy, 0, cy) for x in (-cx, 0, cx) if x or y]
    expected = {}
    for axis, depths in levels.items():
        for i, depth in enumerate(depths, 1):
            for n, u in enumerate(across, 1):
                start, end = (
                    ([-225, u, -depth], [225, u, -depth])
                    if axis == "X"
                    else ([u, -250, -depth], [u, 250, -depth])
                )
                expected[axis, f"{axis}{i}-{n}"] = (start, end, dia)
    for n, (x, y) in enumerate(schedule, 1):
        expected["Z", f"C{n}"] = ([x, y, -550], [x, y, 0], 20)
    members = {
        "X": ["L1-X-2-AB", "L1-X-2-BC"],
        "Y": ["L1-Y-B-12", "L1-Y-B-23"],
        "Z": ["C-B2-B0-L1", "C-B2-L1-RF"],
    }
    require(
        len(trial["paths"]) == len(expected)
        and trial["pairs"].keys() == members.keys(),
        "path inventory",
    )
    seen = set()
    for path in trial["paths"]:
        key = (path["axis"], path["bar_id"])
        require(
            key in expected
            and key not in seen
            and path["members"] == members[key[0]]
            and (path["start_mm"], path["end_mm"], path["diameter_mm"])
            == expected[key],
            "physical path",
        )
        seen.add(key)
    for axis, pair in trial["pairs"].items():
        n = 8 if axis == "Z" else 2 * len(across)
        require(
            pair["status"] == "ALIGNED"
            and pair["members"] == members[axis]
            and pair["bar_count"] == n
            and pair["revision"] == (c if axis == "Z" else trial["beam_revision"]),
            axis,
        )
        compare(
            pair["through_area_mm2"],
            n * math.pi * (20 if axis == "Z" else dia) ** 2 / 4,
            "area",
        )

    # Independent projection of each intersection onto the transverse axis.
    # Do not copy a J1/C1 result to C2, even if the number of collisions agrees.
    expected_hits = {}
    projected = []
    gaps = []
    for (axis, mark), (point, _, _) in expected.items():
        if axis == "Z":
            continue
        k = 1 if axis == "X" else 0
        for n, xy in enumerate(schedule, 1):
            gap = abs(point[k] - xy[k]) - (dia + 20) / 2
            gaps.append(gap)
            if gap <= 0:
                expected_hits[axis, mark, f"C{n}"] = gap
                projected.append([axis, point[k] + 150, -point[2], *xy])
    if c == "C1":
        require(
            sorted(projected) == sorted(refs[j]["intersections"])
            and min(gaps) == refs[j]["min_surface_gap_mm"],
            "D03 intersections",
        )
    clear = trial["clearances"]
    hits = clear["beam_column"]["intersections"]
    require(
        len(hits) == len(expected_hits)
        and all(h["second"][0] == "Z" for h in hits)
        and {(*h["first"], h["second"][1]): h["gap_mm"] for h in hits} == expected_hits,
        "conflicting paths",
    )
    count = len(across) * 2
    for k, num, gap in [
        ("beam_column", count * 16, min(gaps)),
        ("crossing_beams", count**2, 5 if original else 24),
        ("parallel", count * (count - 1) + 28, 80 if original else 52),
    ]:
        require(
            clear[k]["pairs"] == num
            and (k == "beam_column" or not clear[k]["intersections"]),
            k,
        )
        compare(clear[k]["minimum_gap_mm"], gap, k)
    require(
        trial["straight_trial"]
        == refs[j]["interference_only"]
        == ("FAIL" if original else "CLEAR"),
        "trial result",
    )
    return {
        "matched_paths": len(seen),
        "intersections": len(hits),
        "minimum_beam_column_mm": min(gaps),
        "crossing_beams_mm": clear["crossing_beams"]["minimum_gap_mm"],
        "joint": "HOLD",
    }


def verify(result, *, solvers=False):
    targets = read(FRAME / "targets.json", TARGETS)
    raw = read(FRAME / "actions.json", targets["actions_sha256"])
    basis = read(FRAME / "basis.json", raw["basis_sha256"])
    model = read(MODEL, basis["parent_sha256"])
    refs = targets["expected"]["joint_L1-B2"]
    selectors = basis["loading"]["selectors"]
    require(
        result["status"] == "REVIEWED"
        and result["equilibrium"] == "PASS"
        and result["joint_status"] == "HOLD"
        and result["node_id"] == "L1-B2"
        and result["source"] == raw["source"]
        and result["joint_sha256"] == JOINT
        and result["beam_sha256"] == FLOOR
        and result["column_sha256"] == STACK
        and result["source_beam_revision"] == "B1"
        and result["unfactored_downward_kn"] == 18
        and result["components"] == raw["tuple"]
        and result["axes"] == "right_handed_global_xyz"
        and result["absolute_tolerance"] == 1e-7
        and result["cases"].keys() == selectors.keys()
        and result["dimensions_mm"]
        == {"beam_width": 300, "beam_depth": 550, "column_x": 450, "column_y": 500}
        and result["basis"]
        == {
            "model_id": model["reference_id"],
            "model_revision": model["revision"],
            "model_sha256": basis["parent_sha256"],
            "analysis_id": raw["analysis_id"],
            "load_revision": basis["load_revision"],
            "basis_sha256": raw["basis_sha256"],
            "source_sha256": targets["actions_sha256"],
        },
        "bound source",
    )
    reference = {"frozen": raw["rows"]}
    if solvers:
        engines = runpy.run_path(str(FRAME / "solvers.py"))
        reference["OpenSees"] = {
            k: engines["opensees"](model, basis, *f) for k, f in selectors.items()
        }
        reference["PyNite"] = engines["pynite"](selectors)
    errors = {k: {"direct": [], "from_far_end": []} for k in reference}
    ids = set()
    residuals = []
    for case, factors in selectors.items():
        item = result["cases"][case]
        g = factors[0]
        meta = {
            "step": 1,
            "design_use": "ultimate" if case.startswith("U") else "service",
            "factors": dict(
                zip(basis["loading"]["factor_order"], factors, strict=True)
            ),
        }
        require(
            item["ends"].keys() == refs["member_ends"].keys() == OFFSETS.keys()
            and item["equilibrium"] == "PASS"
            and item["nodal_on_joint"] == [0, 0, -18 * g, 0, 0, 0]
            and all(item[k] == v for k, v in meta.items()),
            case,
        )
        for member, side in refs["member_ends"].items():
            row = item["ends"][member]
            label = f"{case}/{member}/{side}"
            axis = next(a for a, d in zip("XYZ", OFFSETS[member], strict=True) if d)
            require(
                row["end"] == side
                and row["axis"] == axis
                and row["node_id"] == "L1-B2"
                and row["point_mm"] == [5000, 4000, 3200]
                and row["member_id"] == row["element_id"] == member
                and row["case_id"] == case
                and all(row[k] == v for k, v in meta.items())
                and row["capture_sha256"] == (STACK if axis == "Z" else FLOOR)
                and row["source_components"] == raw["tuple"]
                and row["row_id"] not in ids,
                label,
            )
            ids.add(row["row_id"])
            pair = raw["rows"][case][member]
            expected = pair[:6] if side == "i" else pair[6:]
            require(
                row["source_values"] == row["joint_on_element"] == expected
                and row["element_on_joint"] == [-v for v in expected],
                label,
            )
            for solver, rows in reference.items():
                pair = rows[case][member]
                near = pair[:6] if side == "i" else pair[6:]
                far = from_far_end(pair, side, member, g)
                for k, v in enumerate(row["element_on_joint"]):
                    errors[solver]["direct"].append(compare(v, -near[k], label))
                    errors[solver]["from_far_end"].append(compare(v, far[k], label))
        for k, r in enumerate(item["residual"]):
            balance = item["nodal_on_joint"][k] - math.fsum(
                x["joint_on_element"][k] for x in item["ends"].values()
            )
            require(abs(balance) <= 1e-7, case)
            compare(r, 0, case)
            residuals.append(abs(r))
        require(len(item["residual"]) == 6, case)
    require(
        result["trials"].keys() == {"J1-C1", "J2-C1", "J1-C2", "J2-C2"}, "cage coverage"
    )
    cages = {
        key: check_trial(trial, *key.split("-"), refs)
        for key, trial in result["trials"].items()
    }
    return {
        "building": "HOLD",
        "end_rows": len(ids),
        "balance_components": len(residuals),
        "maximum_abs_residual": max(residuals),
        "tolerance": basis["comparison"]["frame_kN_or_kNm"],
        "comparisons": {
            k: {
                method: {"count": len(v), "max_abs_error": max(v)}
                for method, v in values.items()
            }
            for k, values in errors.items()
        },
        "trials": cages,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    parser.add_argument("--solvers", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(
            verify(json.loads(args.review.read_bytes()), solvers=args.solvers), indent=2
        )
    )
