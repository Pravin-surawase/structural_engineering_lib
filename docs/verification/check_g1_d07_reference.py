"""Verify a saved Session 7 column result without importing StructLib."""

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
CAPTURE = "1399e3ae19ef933ad9ab0935bb368bc1690fc8582fe5a2e8f5e8260ec770e386"
STACK = {"C-B2-B0-L1": ("B0-B2", "L1-B2"), "C-B2-L1-RF": ("L1-B2", "RF-B2")}
CUT = ("vx_kn", "vy_kn", "p_kn", "mx_knm", "my_knm", "torsion_knm")


def _require(ok, path):
    if not ok:
        raise ValueError(f"Column reference mismatch at {path}")


def _bound(path, digest):
    data = path.read_bytes()
    _require(sha256(data).hexdigest() == digest, path.name)
    return json.loads(data)


def _from_opposite_end(pair, end):
    """Recover a cut using only the OTHER joint and the unloaded 3.2 m span."""
    if end == "i":
        x, y, z, mx, my, mz = pair[6:]
        return (-x, -y, -z, 3.2 * y - mx, -3.2 * x - my, -mz)
    x, y, z, mx, my, mz = pair[:6]
    return (x, y, z, mx + 3.2 * y, my - 3.2 * x, mz)


def _compare(observed, expected, tolerance, label):
    _require(type(observed) in (float, int) and math.isfinite(observed), label)
    error = abs(observed - expected)
    limit = tolerance["abs"] + tolerance["rel"] * abs(expected)
    _require(error <= limit, label)
    return error


def verify(review, *, solvers=False):
    targets = _bound(FRAME / "targets.json", TARGETS)
    actions = _bound(FRAME / "actions.json", targets["actions_sha256"])
    basis = _bound(FRAME / "basis.json", actions["basis_sha256"])
    model = _bound(MODEL, basis["parent_sha256"])
    selectors = basis["loading"]["selectors"]
    tolerance = basis["comparison"]["frame_kN_or_kNm"]
    _require(
        review["status"] == "RECONCILED"
        and not review["issues"]
        and review["member_status"] == "HOLD"
        and review["engineering_status"] == "NOT_EVALUATED"
        and review["capture_sha256"] == CAPTURE
        and review["basis"]
        == {
            "model_id": model["reference_id"],
            "model_revision": model["revision"],
            "model_sha256": basis["parent_sha256"],
            "basis_sha256": actions["basis_sha256"],
            "analysis_id": basis["analysis_id"],
            "load_revision": basis["load_revision"],
            "source_sha256": targets["actions_sha256"],
        }
        and review["axes"] == "right_handed_global_xyz"
        and review["convention"] == "joint_on_element_i_then_j"
        and review["cut_convention"] == "upper_piece_xyz_compression_positive"
        and review["member_loading"] == "nodal_only"
        and review["source"] == actions["source"]
        and review["action_basis"] == "static_concurrent",
        "capture, axes, scope or revision",
    )
    expected_keys = {
        (case, member, end) for case in selectors for member in STACK for end in "ij"
    }
    rows = {(r["case_id"], r["member_id"], r["end"]): r for r in review["rows"]}
    _require(
        rows.keys() == expected_keys
        and len(review["rows"]) == 24
        and len({r["row_id"] for r in rows.values()}) == 24,
        "case/member/end inventory",
    )
    _require(review["members"].keys() == STACK.keys(), "member inventory")
    for m, (i, j) in STACK.items():
        _require(
            review["members"][m]
            == {
                "element_id": m,
                "i_node": i,
                "j_node": j,
                "i_mm": [5000, 4000, model["trial"]["z_mm"][i.split("-")[0]]],
                "j_mm": [5000, 4000, model["trial"]["z_mm"][j.split("-")[0]]],
            },
            m,
        )

    references = {"frozen": actions["rows"]}
    if solvers:
        engines = runpy.run_path(str(FRAME / "solvers.py"))
        references["OpenSees"] = {
            name: engines["opensees"](model, basis, *f) for name, f in selectors.items()
        }
        references["PyNite"] = engines["pynite"](selectors)

    errors = {name: {"raw": [], "cut": []} for name in references}
    for (case, member, end), item in rows.items():
        key = f"{case}/{member}/{end}"
        i = end == "i"
        frozen = actions["rows"][case][member]
        _require(
            item["capture_sha256"] == CAPTURE
            and item["element_id"] == member
            and item["node_id"] == STACK[member][0 if i else 1]
            and item["station_mm"] == (0 if i else 3200)
            and item["station_side"] == ("after" if i else "before")
            and item["design_use"]
            == ("ultimate" if case.startswith("U") else "service")
            and item["step"] == 1
            and item["factors"]
            == dict(zip(basis["loading"]["factor_order"], selectors[case], strict=True))
            and item["engineering_status"] == "NOT_EVALUATED"
            and item["source"]
            == dict(zip(actions["tuple"], frozen[:6] if i else frozen[6:], strict=True))
            and set(item["cut"]) == set(CUT),
            key,
        )
        for name, source in references.items():
            pair = source[case][member]
            raw = pair[:6] if i else pair[6:]
            cut = _from_opposite_end(pair, end)
            for group, actual, fields, expected in (
                ("raw", item["source"], actions["tuple"], raw),
                ("cut", item["cut"], CUT, cut),
            ):
                for field, value in zip(fields, expected, strict=True):
                    errors[name][group].append(
                        _compare(
                            actual[field],
                            value,
                            tolerance,
                            f"{name}/{key}/{group}/{field}",
                        )
                    )
        if case.startswith("U"):
            target = targets["expected"]["column_stack"][case][member]
            for field, value in zip(
                ("p_kn", "mx_knm", "my_knm"),
                (target["Pu_kN"], *target[end]["Mx_My_kNm"]),
                strict=True,
            ):
                _compare(item["cut"][field], value, tolerance, f"{key}/{field}")
    return {
        "end_rows": len(rows),
        "building": "HOLD",
        "tolerance": tolerance,
        "comparisons": {
            name: {
                group: {"count": len(values), "max_abs_error": max(values)}
                for group, values in groups.items()
            }
            for name, groups in errors.items()
        },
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
