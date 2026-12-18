"""Independent D07 row binding, D03/COL02 strength, COL07 shear and SEC03 service."""

from __future__ import annotations

import argparse
import json
import math
import runpy
import sys
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
# COL02 imports its neighbouring independent concrete/steel integration routine.
sys.path.insert(0, str(HERE))
try:
    axis_reference = runpy.run_path(str(HERE / "check_library_029_col02_reference.py"))[
        "axis_reference"
    ]
finally:
    sys.path.pop(0)
component = runpy.run_path(
    str(HERE / "check_library_030_col07_two_plane_shear_reference.py")
)["component"]
service = runpy.run_path(str(HERE / "check_library_029_sec03_reference.py"))[
    "reference"
]

TARGETS = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
# Digest of the original installed D07 basis, members and rows sorted by row ID.
D07 = "b2e354474385c2748193375efa69dad51a8ced184baf5d2f7631009bd4daf45c"
TRIALS = {
    "C1": "70e1e34055578ffd3042a42399c03f6d48e9f4acd0bfa9b77e694e8a9e15639c",
    "C2": "82a5309147489ad00b283de7051950375ef0571dcc880307d95d20944fec1530",
}
ENDS = {"C-B2-B0-L1": "i", "C-B2-L1-RF": "j"}
SLOTS = {
    "C1": "C6",
    "C2": "C8",
    "C3": "C3",
    "C4": "C1",
    "M_LEFT": "C4",
    "M_RIGHT": "C5",
    "M_TOP": "C7",
    "M_BOTTOM": "C2",
}


def require(ok, location):
    if not ok:
        raise ValueError(f"B2 reference mismatch at {location}")


def compare(value, target, where, errors=None, abs_limit=1e-7, rel=1e-9):
    require(
        type(value) in (int, float)
        and math.isfinite(value)
        and abs(value - target) <= abs_limit + rel * abs(target),
        where,
    )
    if errors is not None:
        errors.append(abs(value - target))


def check_cage(review, key):
    current = key == "C1"
    trial = review["trial"]
    cage = review["cage"]
    issues = {r["code"] for r in cage["checks"] if r["status"] != "PASS"}
    require(
        issues == ({"COLUMN.COVER", "COLUMN.TIE_ENCLOSURE"} if current else set()),
        "restraint findings",
    )
    require(
        cage["status"] == ("FAIL" if current else "PASS")
        and cage["slot_to_bar"] == SLOTS,
        "restraint",
    )
    if not current:
        require(
            [p["scheduled_bars"] for p in cage["paths"]]
            == [["C4", "C5"], ["C7", "C2"]],
            "midpoint pairs",
        )
    # Original D04 numbering starts at the lower left of the section.
    offset = 55 if current else 60
    centres = [
        (x, y)
        for y in (500 - offset, 250, offset)
        for x in (offset, 225, 450 - offset)
        if (x, y) != (225, 250)
    ]
    bars = {f"C{i}": xy for i, xy in enumerate(centres, 1)}
    require(
        len(cage["bars"]) == 8
        and {
            b["bar_id"]: (b["x_from_left_mm"], b["y_from_top_mm"]) for b in cage["bars"]
        }
        == bars
        and all(b["diameter_mm"] == 20 for b in cage["bars"]),
        "longitudinal coordinates",
    )
    require(
        trial["bar_centres_xy_mm"]
        == {k: [x - 225, 250 - y] for k, (x, y) in bars.items()},
        "source centres",
    )
    compare(cage["steel_area_mm2"], 800 * math.pi, "steel area")
    steel = trial["reinforcement"]
    hoop = steel["tie"]
    diameter, pitch, cover, radius = (10, 150, 35, 15) if current else (8, 100, 40, 12)
    require(
        (
            hoop["diameter_mm"],
            hoop["spacing_mm"],
            steel["nominal_cover_mm"],
            hoop["internal_bend_radius_mm"],
        )
        == (diameter, pitch, cover, radius)
        and hoop["closed"]
        and hoop["hook_angle_deg"] == 135,
        "hoop schedule",
    )
    # A whole corner bar must clear both straight legs and the inner bend.
    gap = offset - cover - diameter
    fits = gap >= 10 and math.sqrt(2) * max(0, radius - gap) + 10 <= radius
    require(
        fits == (not current) and (cover >= 40) == (not current),
        "trial cover and rounded corner",
    )
    return bars


def check_strength(row, ref, bars, key, errors):
    cut = row["cut"]
    pu, mx, my = cut["p_kn"], cut["mx_knm"], cut["my_knm"]
    s = row["section"]
    require(
        [mx, my] == ref[row["end"]]["Mx_My_kNm"]
        and pu == ref["Pu_kN"]
        and s["pu_kn"] == pu,
        "same-case demand",
    )
    require(s["status"] == "PASS" and s["alpha_n"] == 1, "interaction scope")
    capacities = []
    for index, (axis, moment, depth, faces) in enumerate(
        (("x", mx, 500, ("top", "bottom")), ("y", my, 450, ("left", "right")))
    ):
        plane = s["axes"][axis]
        if key == "C1":
            xu = ref["xu_x_y_mm"][index]
            cap = ref["Mx1_My1_kNm"][index]
        else:
            calc = axis_reference(
                {
                    "b_mm": 450,
                    "D_mm": 500,
                    "pu_kn": pu,
                    "longitudinal_bar_diameter_mm": 20,
                    "fck_nmm2": 25,
                    "fy_nmm2": 500,
                },
                bars,
                axis,
            )
            xu, cap = calc["xu_mm"], calc["capacity_knm"]
        capacities.append(cap)
        compare(plane["capacity_knm"], cap, axis + " capacity", errors["capacity_knm"])
        compare(plane["xu_mm"], xu, axis + " neutral axis")
        compare(plane["axial_residual_kn"], 0, "axial closure")
        require(
            s["compression_faces"][axis] == (faces[moment < 0] if moment else None),
            "physical face",
        )
        distances = {k: xy[1 - index] for k, xy in bars.items()}
        require(
            {
                bar["bar_id"]: bar["depth_from_compression_face_mm"]
                for bar in plane["bars"]
            }
            == {k: depth - z if moment < 0 else z for k, z in distances.items()},
            "signed bar depths",
        )
        compare(
            s[f"minimum_eccentricity_{axis}_mm"],
            3200 / 500 + depth / 30,
            "eccentricity",
        )
    cx, cy = capacities
    interaction = abs(mx) / cx + abs(my) / cy
    minimum = max(pu * (6.4 + 500 / 30) / 1000 / cx, pu * (6.4 + 450 / 30) / 1000 / cy)
    compare(s["interaction_ratio"], interaction, "biaxial interaction")
    ratio = max(interaction, minimum)
    if key == "C1":
        compare(ratio, ref[row["end"]]["section_ratio"], "D03 section")
    compare(s["governing_ratio"], ratio, "governing ratio", errors["section_ratio"])


def check_shear(row, key, errors):
    current = key == "C1"
    cut = row["cut"]
    request = {
        "geometry": {"b_mm": 450, "D_mm": 500},
        "materials": {"fck_nmm2": 25},
        "tie_fy_nmm2": 415,
        "reinforcement": {
            "bar_center_offset_mm": 55 if current else 60,
            "tie": {
                "tie_id": "HOOP" if current else "H",
                "diameter_mm": 10 if current else 8,
                "spacing_mm": 150 if current else 100,
            },
        },
    }
    action = {
        "combination_id": row["case_id"],
        "check_station_mm": row["station_mm"],
        "pu_kn": cut["p_kn"],
        "vx_kn": cut["vx_kn"],
        "vy_kn": cut["vy_kn"],
    }
    shear = row["shear"]
    require(
        shear["status"] == ("HOLD" if current else "PASS")
        and shear["screen_status"] == "PASS",
        "hoop credit",
    )
    total = 0
    for name, plane in zip("xy", shear["planes"], strict=True):
        ref = component(request, action, name)
        require(
            plane["direction"] == name
            and plane["credited_legs"] == 2
            and plane["demand_kn"] == ref["signed_demand_kn"],
            "signed shear",
        )
        for field in (
            "d_mm",
            "pitch_mm",
            "vc_kn",
            "vus_kn",
            "crushing_kn",
            "utilization",
        ):
            compare(plane[field], ref[field], name + " " + field)
        if ref["demand_kn"]:
            compare(plane["pitch_limit_mm"], ref["pitch_limit_mm"], "hoop pitch")
        compare(
            plane["capacity_kn"],
            ref["capacity_kn"],
            name + " shear",
            errors["shear_kn"],
        )
        total += ref["utilization"]
    compare(shear["screen_ratio"], total, "shared hoop", errors["shear_ratio"])


def check_service(row, bars, errors):
    cut = row["cut"]
    actions = {k: cut[k] for k in ("p_kn", "mx_knm", "my_knm")}
    ref = service(
        {
            "geometry": {"shape": "rectangular", "b_mm": 450, "D_mm": 500},
            "moduli": {"ec_nmm2": 25000, "es_nmm2": 200000},
            "actions": actions,
            "bars": [
                {
                    "bar_id": k,
                    "x_from_left_mm": x,
                    "y_from_top_mm": y,
                    "diameter_mm": 20,
                }
                for k, (x, y) in bars.items()
            ],
        }
    )
    require(row["service"]["status"] == "PASS", "service equilibrium")
    state = row["service"]["state"]
    for field, demand in actions.items():
        compare(state["equilibrated_actions"][field], demand, field)
    compare(
        state["max_concrete_compression_nmm2"],
        ref["max_concrete_compression_nmm2"],
        "service compression",
        errors["compression_nmm2"],
    )
    require(
        len(state["bars"]) == 8
        and {v["bar"]["bar_id"] for v in state["bars"]} == bars.keys(),
        "service bars",
    )
    for v in state["bars"]:
        strain = ref["bar_strains"][v["bar"]["bar_id"]]
        compare(v["strain"], strain, "bar strain", errors["bar_strain"], 5e-12, 0)
        compare(v["steel_stress_nmm2"], 200000 * strain, "bar stress", abs_limit=1e-6)


def verify(reviews):
    raw = (HERE / "g1-d03/targets.json").read_bytes()
    require(
        sha256(raw).hexdigest() == TARGETS and reviews.keys() == TRIALS.keys(),
        "targets or trial inventory",
    )
    refs = json.loads(raw)["expected"]["column_stack"]
    result = {}
    for key, review in reviews.items():
        original = key == "C1"
        trial = review["trial"]
        require(
            review["status"] == "REVIEWED"
            and review["member_status"] == "HOLD"
            and review["trial_status"] == ("FAIL" if original else "PASS")
            and review["trial_sha256"] == TRIALS[key]
            and trial["reinforcement_revision"] == key
            and review["members"].keys() == ENDS.keys() == trial["members"].keys()
            and review["capture_sha256"]
            == trial["capture_sha256"]
            == "1399e3ae19ef933ad9ab0935bb368bc1690fc8582fe5a2e8f5e8260ec770e386",
            "source and revision",
        )
        bars = check_cage(review, key)
        source = []
        errors = {
            k: []
            for k in (
                "capacity_knm",
                "section_ratio",
                "shear_kn",
                "shear_ratio",
                "compression_nmm2",
                "bar_strain",
            )
        }
        for member, end in ENDS.items():
            segment = review["members"][member]
            require(
                segment["stability_basis"]
                == ("UNRESOLVED" if original else "BRACED_SHORT_TRIAL")
                and segment["member_status"] == "HOLD"
                and segment["trial_status"] == ("FAIL" if original else "PASS")
                and not segment["slender_checks"],
                member,
            )
            leg = trial["members"][member]
            require(
                leg["trial_unsupported_length_mm"] == 3200
                and leg["braced"] is (None if original else True),
                "length basis",
            )
            for name, depth in (("x", 500), ("y", 450)):
                axis = segment["axes"][name]
                if original:
                    require(
                        leg[name] is None
                        and axis
                        == {
                            "status": "HOLD",
                            "effective_mm": None,
                            "classification": None,
                        },
                        "invented restraint",
                    )
                else:
                    require(
                        leg[name]["condition"] == "HINGED_HINGED"
                        and axis["effective_mm"] == 3200
                        and axis["classification"] == "SHORT",
                        "trial Table 28",
                    )
                    compare(axis["slenderness"], 3200 / depth, name + " slenderness")
            rows = segment["rows"]
            require(
                len(rows) == 12
                and all(
                    r["member_id"] == member and r["reinforcement_revision"] == key
                    for r in rows
                ),
                member,
            )
            for row in rows:
                source.append(
                    {
                        k: v
                        for k, v in row.items()
                        if k
                        not in ("section", "shear", "service", "reinforcement_revision")
                    }
                )
                if row["design_use"] == "ultimate":
                    check_strength(row, refs[row["case_id"]][member], bars, key, errors)
                    check_shear(row, key, errors)
                else:
                    check_service(row, bars, errors)
            for field, use, ends in (
                ("section", "U", end),
                ("shear_screen", "U", "ij"),
                ("service_compression", "S", end),
            ):
                expected = sorted(
                    r["row_id"]
                    for r in rows
                    if r["case_id"] in (use + "+", use + "-") and r["end"] in ends
                )
                require(
                    sorted(segment["governing"][field]) == expected,
                    member + "/" + field,
                )
        payload = {
            "basis": review["basis"],
            "geometry": review["geometry"],
            "rows": sorted(source, key=lambda r: r["row_id"]),
        }
        require(
            sha256(
                json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
            == D07,
            "original D07 rows",
        )
        result[key] = {
            name: {"count": len(values), "max_abs_error": max(values)}
            for name, values in errors.items()
        }
    return {"building": "HOLD", "signed_rows_per_trial": 24, "comparisons": result}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("review", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(json.loads(args.review.read_bytes())), indent=2))
