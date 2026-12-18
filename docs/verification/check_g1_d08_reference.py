"""Check a saved L1 slab/beam trace without importing the library or its consumer."""

from __future__ import annotations

import argparse
import json
import math
import runpy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "g1-d03"
TARGETS = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
CAPTURE = "c81f38eb32b359ec020565f0533819f6c7a09bafd21e1ce84e360b8b46a32f8d"
AB, BC = "L1-X-2-AB", "L1-X-2-BC"
FIELDS = ("p_kn", "v2_kn", "v3_kn", "t_knm", "m2_knm", "m3_knm")
# Independent plan takeoff. Each of these X edges collects half a 20 m² bay.
BEARINGS = {
    "L1-P-A1": ["L1-X-1-AB", AB],
    "L1-P-A2": [AB, "L1-X-3-AB"],
    "L1-P-B1": ["L1-X-1-BC", BC],
    "L1-P-B2": [BC, "L1-X-3-BC"],
}


def require(ok, label):
    if not ok:
        raise ValueError(f"Slab/beam mismatch at {label}")


def bound(path, digest):
    content = path.read_bytes()
    require(sha256(content).hexdigest() == digest, path.name)
    return json.loads(content)


def from_j(pair, station, w):
    """Right free body only, with s measured back from the j centreline."""
    fx, fy, fz, mx, my, mz = pair[6:]
    s = {"i_face": 4.775, "sagging": fz / w, "j_face": 0.225}[station]
    return [
        (5 - s) * 1000,
        -fx,
        w * s - fz,
        fy,
        -mx,
        -mz - s * fy,
        my - s * fz + w * s * s / 2,
    ]


def check_strip(review, reference, basis):
    strip = review["strip"]
    require(
        strip["panel"] == "L1-P-A1"
        and strip["governing"] == reference["governing"] == "U0"
        and strip["panel_status"] == "HOLD"
        and strip["revisions"].keys() == reference["revisions"].keys()
        and review["beam"]["cage"] == basis["sections"]["L1-X-2"],
        "panel, governing case or beam cage",
    )
    for k, expected in reference["revisions"].items():
        r = strip["revisions"][k]
        require(
            strip["demand_knm_m"] == expected["demand_kNm_m"]
            and r["d_mm"] == expected["d_mm"]
            and abs(r["provided_mm2_m"] - expected["As_mm2_m"]) <= 1e-7
            and r["flexure_only"] == expected["flexure_only"]
            and (r["provided_mm2_m"] >= r["required_mm2_m"])
            == (expected["flexure_only"] == "PASS"),
            k,
        )


def verify(review, *, solvers=False):
    targets = bound(DATA / "targets.json", TARGETS)
    actions = bound(DATA / "actions.json", targets["actions_sha256"])
    basis = bound(DATA / "basis.json", actions["basis_sha256"])
    model = bound(
        HERE.parents[1] / "Python/examples/g1_reference/reference.json",
        basis["parent_sha256"],
    )
    expected = targets["expected"]
    selectors = basis["loading"]["selectors"]
    tol = basis["comparison"]["frame_kN_or_kNm"]
    require(
        review["capture_sha256"] == CAPTURE
        and review["status"] == "RECONCILED"
        and not review["issues"]
        and review["beam_status"] == review["panel_status"] == "HOLD"
        and review["engineering_status"] == "NOT_EVALUATED"
        and review["basis"]
        == {
            "model_id": model["reference_id"],
            "model_revision": model["revision"],
            "model_sha256": basis["parent_sha256"],
            "analysis_id": basis["analysis_id"],
            "load_revision": basis["load_revision"],
            "basis_sha256": actions["basis_sha256"],
            "source_sha256": targets["actions_sha256"],
        }
        and review["line"] == [AB, BC]
        and review["support_width_x_mm"] == 450
        and review["components"] == actions["tuple"]
        and review["source"] == actions["source"]
        and review["convention"] == "joint_on_element_i_then_j"
        and review["axes"] == "right_handed_global_xyz"
        and review["member_loading"] == "included_uniform_y_strips_and_net_beam_weight"
        and review["action_basis"] == "static_concurrent"
        and review["cut_convention"]
        == "1=+X 2=+Z 3=-Y compression positive sagging=-M3",
        "source, axes, scope or revision",
    )
    check_strip(review, expected["slab_L1-P-A1"], basis)
    require(
        review["layout"]
        == {
            p: {
                "bearing_edges": edges,
                "span_y_m": 4,
                "area_m2": 20,
                "pressure_kn_m2": 8,
            }
            for p, edges in BEARINGS.items()
        },
        "load ownership",
    )
    spans = {
        s["id"]: s["ends"] for s in model["grid"]["spans"] if s["id"].startswith("L1-")
    }
    require(
        review["members"].keys() == spans.keys()
        and review["loads"].keys() == selectors.keys(),
        "inventory",
    )
    for m, (i, j) in spans.items():
        segment = review["members"][m]
        require(
            (segment["i_node"], segment["j_node"], segment["element_id"]) == (i, j, m),
            m,
        )
        for end, node in (("i", i), ("j", j)):
            require(
                segment[end + "_mm"]
                == ["ABC".index(node[-2]) * 5000, "123".index(node[-1]) * 4000, 3200],
                node,
            )

    refs = {"frozen": actions["rows"]}
    if solvers:
        engines = runpy.run_path(str(DATA / "solvers.py"))
        refs["OpenSees"] = {
            k: engines["opensees"](model, basis, *f) for k, f in selectors.items()
        }
        refs["PyNite"] = engines["pynite"](selectors)
    errors = {k: {"raw": [], "station_mm": [], "cut": []} for k in refs}

    def compare(name, group, actual, target, key):
        for x, y in zip(actual, target, strict=True):
            require(
                type(x) in (int, float)
                and math.isfinite(x)
                and abs(x - y) <= tol["abs"] + tol["rel"] * abs(y),
                f"{name}/{group}/{key}: {x} vs {y}",
            )
            errors[name][group].append(abs(x - y))

    for case, (g, h) in selectors.items():
        loads = review["loads"][case]
        require(
            loads["members"].keys() == spans.keys()
            and loads["panels"].keys() == BEARINGS.keys()
            and loads["factors"] == {"all_gravity_including_pad": g, "roof_lateral": h}
            and loads["step"] == 1
            and loads["design_use"]
            == ("ultimate" if case.startswith("U") else "service"),
            case,
        )
        for p, v in loads["panels"].items():
            require(
                v
                == {
                    "total_kn": 160 * g,
                    "per_edge_kn_m": 16 * g,
                    "strip_knm_m": 16 * g,
                },
                p,
            )
        floor = 0
        for m, v in loads["members"].items():
            w = (35 if m in (AB, BC) else 19 if "-X-" in m else 3) * g
            length = 5 if "-X-" in m else 4
            shares = {p: 16 * g for p, edges in BEARINGS.items() if m in edges}
            require(
                v["source_pair"] == actions["rows"][case][m]
                and v["panels_kn_m"] == shares
                and v["net_beam_kn_m"] == 3 * g
                and v["length_m"] == length
                and abs(v["total_kn_m"] - w) < 1e-7
                and abs(v["vertical_ends_kn"] - length * w) < 1e-7,
                f"{case}/{m}/load",
            )
            floor += v["vertical_ends_kn"]
            for name, source in refs.items():
                compare(name, "raw", v["pair_kn_knm"], source[case][m], f"{case}/{m}")
        # 80 m² × 8 kPa and 54 m × 3 kN/m. No nodal column weight here.
        require(abs(floor - 802 * g) < 1e-7, f"{case}/floor")

    cuts = expected["beam_line"]["cuts"]
    rows = {(r["case_id"], r["member_id"], r["station"]): r for r in review["rows"]}
    keys = {
        (k, m, s) for k, v in cuts.items() for m, values in v.items() for s in values
    }
    require(
        rows.keys() == keys
        and len(review["rows"]) == 36
        and len({r["row_id"] for r in rows.values()}) == 36,
        "cuts",
    )
    for (case, m, station), r in rows.items():
        key = f"{case}/{m}/{station}"
        selection = review["loads"][case]
        node, side = {
            "i_face": (spans[m][0], "after"),
            "j_face": (spans[m][1], "before"),
            "sagging": (None, "continuous"),
        }[station]
        require(
            r["element_id"] == m
            and r["capture_sha256"] == CAPTURE
            and r["reinforcement_revision"] == "B1"
            and r["station_side"] == side
            and r["support_node"] == node
            and all(r[k] == selection[k] for k in ("design_use", "step", "factors"))
            and r["line_station_mm"] == r["station_mm"] + (5000 if m == BC else 0)
            and set(r["cut"]) == set(FIELDS)
            and r["mu_sagging_positive_knm"] == -r["cut"]["m3_knm"]
            and r["tension_face"] == ("bottom" if station == "sagging" else "top")
            and r["other_actions"] == {"p_kn": r["cut"]["p_kn"]}
            and r["engineering_status"] == "NOT_EVALUATED",
            key,
        )
        for name, source in refs.items():
            target = (
                cuts[case][m][station]
                if name == "frozen"
                else from_j(source[case][m], station, selectors[case][0] * 35)
            )
            compare(name, "station_mm", [r["station_mm"]], target[:1], key)
            compare(name, "cut", [r["cut"][f] for f in FIELDS], target[1:], key)
    for use, first, last in (("ultimate", "U0", "U0"), ("service", "S+", "S-")):
        for check in ("hogging", "vertical_shear", "sagging"):
            i, j = (
                ("sagging", "sagging") if check == "sagging" else ("j_face", "i_face")
            )
            require(
                sorted(review["governing"][use][check])
                == sorted([rows[first, AB, i]["row_id"], rows[last, BC, j]["row_id"]]),
                f"{use}/{check}",
            )
    return {
        "building": "HOLD",
        "edge_pairs": 72,
        "stations": 36,
        "tolerance": tol,
        "comparisons": {
            name: {
                k: {"count": len(v), "max_abs_error": max(v)} for k, v in groups.items()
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
