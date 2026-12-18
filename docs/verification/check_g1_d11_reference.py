"""Reconcile D11 against the frozen frame, optional independent solvers and pressure integrals."""

from __future__ import annotations

import argparse
import json
import math
import runpy
from hashlib import sha256
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAME = HERE / "g1-d03"
MODEL = HERE.parents[1] / "Python/examples/g1_reference/reference.json"
TARGETS = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
REQUEST = "fc6d394306186e169b02ae0ae96f51bab84eea408c8e838d3b32702ea30386f9"
COLUMN = "1399e3ae19ef933ad9ab0935bb368bc1690fc8582fe5a2e8f5e8260ec770e386"
# The six earlier D07 lower i end IDs, keyed by selector.
END_IDS = "fa4092bd3c41aa563fe4e9e6d843298b3dbdf83f055556ff0856c9af96910f2d"
FIELDS = ("f1_kn", "f2_kn", "f3_kn", "m1_knm", "m2_knm", "m3_knm")
CUT = ("vx_kn", "vy_kn", "p_kn", "mx_knm", "my_knm", "torsion_knm")


def require(ok, where):
    if not ok:
        raise ValueError(f"Pad comparison mismatch at {where}")


def digest(value):
    return sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def read(path, expected):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == expected, path.name)
    return json.loads(data)


def compare(actual, expected, where):
    require(
        type(actual) in (int, float)
        and math.isfinite(actual)
        and abs(actual - expected) <= 1e-7 + 1e-9 * abs(expected),
        where,
    )
    return abs(actual - expected)


def integrate(corners):
    """2 by 2 Gauss integration of the bilinear interpolant, independent of the forward formula."""
    n = mx = my = 0.0
    a = 1.2
    for x, y in product((-1 / math.sqrt(3), 1 / math.sqrt(3)), repeat=2):
        q = sum(
            v * (1 + i * x) * (1 + j * y) / 4
            for v, (i, j) in zip(corners, product((-1, 1), repeat=2), strict=True)
        )
        force = q * a * a
        n += force
        mx += a * y * force
        my -= a * x * force
    return n, mx, my


def verify(result, *, solvers=False):
    targets = read(FRAME / "targets.json", TARGETS)
    raw = read(FRAME / "actions.json", targets["actions_sha256"])
    basis = read(FRAME / "basis.json", raw["basis_sha256"])
    model = read(MODEL, basis["parent_sha256"])
    expected = targets["expected"]["PAD-B2"]
    selectors = basis["loading"]["selectors"]
    meta = {
        key: {
            "step": 1,
            "design_use": "service" if key.startswith("S") else "ultimate",
            "factors": dict(
                zip(basis["loading"]["factor_order"], map(float, factors), strict=True)
            ),
        }
        for key, factors in selectors.items()
    }
    require(
        result["status"] == "REVIEWED"
        and result["foundation_status"] == "HOLD"
        and result["service_screen"] == "PASS"
        and result["request_sha256"] == REQUEST
        and result["column_sha256"] == COLUMN
        and result["source"] == raw["source"]
        and result["convention"] == "support_on_frame"
        and result["components"] == raw["tuple"]
        and result["cases"].keys() == selectors.keys() == expected["contact"].keys()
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
        "source",
    )
    pad = result["foundation"]
    require(
        result["joint_mm"] == [5000, 4000, 0]
        and result["node_id"] == "B0-B2"
        and result["support_id"] == "F-B2"
        and result["column_id"] == "C-B2-B0-L1"
        and pad["unit_id"] == "PAD-B2"
        and pad["revision"] == "F1"
        and pad["support_ids"] == ["F-B2"]
        and pad["kind"] == "fixed_isolated_rectangular"
        and pad["underside_mm"] == [5000, 4000, -500]
        and (pad["x_mm"], pad["y_mm"], pad["thickness_mm"], pad["density_kn_m3"])
        == (2400, 2400, 500, 25)
        and pad["soil"]["basis"] == "gross_service_trial"
        and pad["soil"]["limit_kpa"] == 150
        and result["corner_order"] == expected["corner_order"],
        "foundation",
    )
    require(
        result["ownership"]
        == {
            "at_support": "column_only",
            "pad_weight": "contact_only",
            "overburden": "none",
            "overburden_kpa": 0,
            "gravity_factor": "all_gravity_including_pad",
            "reference": basis["loading"]["ownership"],
        },
        "load ownership",
    )
    rows = result["cases"]
    require(
        digest({k: r["column_row_id"] for k, r in rows.items()}) == END_IDS,
        "D07 identity",
    )
    sources = {"frozen": raw["rows"]}
    if solvers:
        engines = runpy.run_path(str(FRAME / "solvers.py"))
        sources["OpenSees"] = {
            k: engines["opensees"](model, basis, *v) for k, v in selectors.items()
        }
        sources["PyNite"] = engines["pynite"](selectors)
    errors = {k: {"reaction": [], "column": []} for k in sources}
    corners = []
    closure = []
    inventory = [
        (key, member) for key, members in raw["rows"].items() for member in members
    ]
    for key, row in rows.items():
        ref = expected["contact"][key]
        source = row["reaction"]
        g = selectors[key][0]
        require(
            all(row[k] == v for k, v in meta[key].items())
            and row["gravity_factor"] == g
            and source["row_id"] == f"ELASTIC-G1-R1:F-B2:{key}:1"
            and source["joint_id"] == source["object_name"] == "B0-B2"
            and source["element_name"] == "F-B2"
            and source["selection_id"] == source["output_case_name"] == key
            and source["step_type"] == "static"
            and source["step_number"] == 1
            and source["source_row_index"] == inventory.index((key, "F-B2"))
            and source["coordinate_system"] == "GLOBAL_XYZ"
            and (source["force_unit"], source["moment_unit"]) == ("kN", "kN.m")
            and source["model_identity_sha256"] == basis["parent_sha256"]
            and source["baseline_sha256"] == raw["basis_sha256"]
            and source["catalogue_sha256"] == digest(meta)
            and source["row_sha256"]
            == digest({k: v for k, v in source.items() if k != "row_sha256"}),
            key + " identity",
        )
        reaction = [source[k] for k in FIELDS]
        require(
            reaction
            == raw["rows"][key]["F-B2"]
            == [row["column_i_cut"][k] for k in CUT],
            key + " signed forces",
        )
        for name, records in sources.items():
            for owner, member in [("reaction", "F-B2"), ("column", "C-B2-B0-L1")]:
                errors[name][owner].extend(
                    compare(x, y, key + " " + member)
                    for x, y in zip(reaction, records[key][member][:6], strict=True)
                )
        trans = row["transfer"]
        require(
            trans["arm_mm"] == [0, 0, 500]
            and trans["on_pad_at_joint"] == [-v for v in reaction]
            and trans["full_contact"]
            and not row["holds"]
            and row["structural_status"] == "HOLD",
            key + " sign",
        )
        compare(trans["pad_weight_kn"], 72 * g, key + " weight")
        compare(trans["overburden_kn"], 0, key + " cover")
        compare(trans["mean_gross_kpa"], ref["vertical_kN"] / 5.76, key + " mean")
        ground = [*reaction[:2], ref["vertical_kN"], *ref["Mx_My_kNm"], 0]
        at_base = [-v for v in [*reaction[:3], *ref["Mx_My_kNm"], 0]]
        for field, goal in [
            ("required_ground_resultant", ground),
            ("on_pad_at_underside", at_base),
            ("eccentricity_xy_mm", ref["ex_ey_mm"]),
        ]:
            for x, y in zip(trans[field], goal, strict=True):
                compare(x, y, key + " " + field)
        q = trans["trial_corners_kpa"]
        corners.extend(
            compare(x, y, key + " corner")
            for x, y in zip(q, ref["corner_kPa"], strict=True)
        )
        for x, y in zip(integrate(q), ground[2:5], strict=True):
            closure.append(compare(x, y, key + " pressure integral"))
        axial = key in ("S0", "U0")
        require(
            (ref["concentric_method"] == "IN_SCOPE") == axial
            and trans["concentric"] is axial
            and row["method"]
            == ("CONCENTRIC_FIXED_PAD" if axial else "ECCENTRIC_FULL_CONTACT")
            and row["lateral_resistance"] == ("NOT_REQUESTED" if axial else "HOLD"),
            key + " method",
        )
        screen = row["service_screen"]
        if key.startswith("S"):
            require(
                screen["status"] == "PASS"
                and screen["limit_kpa"] == 150
                and screen["governing_corners"]
                == [
                    label
                    for label, v in zip(
                        expected["corner_order"], ref["corner_kPa"], strict=True
                    )
                    if v == max(ref["corner_kPa"])
                ],
                key + " service screen",
            )
            compare(screen["maximum_kpa"], max(ref["corner_kPa"]), key + " peak")
        else:
            require(screen == {"status": "NOT_APPLICABLE"}, key + " service only")

    pair = result["pair"]
    require(
        pair["status"] == "ELIGIBLE"
        and pair["service_case"] == "S0"
        and pair["ultimate_case"] == "U0"
        and pair["service_row_id"] == rows["S0"]["reaction"]["row_id"]
        and pair["ultimate_row_id"] == rows["U0"]["reaction"]["row_id"],
        "gravity pair",
    )
    for field, goal in {
        "x_mm": 2400,
        "y_mm": 2400,
        "thickness_mm": 500,
        "column_x_mm": 450,
        "column_y_mm": 500,
        "service_gross_kn": expected["contact"]["S0"]["vertical_kN"],
        "ultimate_net_kn": raw["rows"]["U0"]["F-B2"][2],
        "ultimate_net_kpa": expected["gravity_U0"]["net_kPa"],
    }.items():
        compare(pair["inputs"][field], goal, field)
    governing = result["governing_service"]
    require(
        len(governing) == 2 and {v["case_id"] for v in governing} == {"S+", "S-"},
        "reversal",
    )
    for item in governing:
        case = rows[item["case_id"]]
        require(
            item["row_id"] == case["reaction"]["row_id"]
            and item["corners"] == case["service_screen"]["governing_corners"]
            and item["maximum_kpa"] == case["service_screen"]["maximum_kpa"],
            "governing source",
        )
    return {
        "building": "HOLD",
        "foundation": "HOLD",
        "cases": len(rows),
        "comparisons": {
            name: {k: {"count": len(v), "max_abs_error": max(v)} for k, v in r.items()}
            for name, r in errors.items()
        },
        "pressure_corners": {"count": len(corners), "max_abs_error_kpa": max(corners)},
        "pressure_equilibrium": {"count": len(closure), "max_abs_error": max(closure)},
        "tolerance": basis["comparison"]["frame_kN_or_kNm"],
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
