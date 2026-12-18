"""Follow the synthetic slab, two-span line, joint and B2 stack to PAD-B2.

Run this file with the installed package. Inputs come from the original
captures and mesh, never from saved stage outputs or comparison targets.
"""

from __future__ import annotations

import json
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
D10 = runpy.run_path(str(HERE / "interior_joint.py"))
D11 = runpy.run_path(str(HERE / "pad_transfer.py"))
D07, D08, D09 = (D10[key] for key in ("D07", "D08", "D09"))
CURRENT = D07["CURRENT"]
MESH_SHA256 = "d3a7b542d8a763a8f8fb4599d74ae52baf54ad51e86320c9bd690b7cd246d0a0"
LOWER = "C-B2-B0-L1"
UPPER = "C-B2-L1-RF"
LEGS = {
    "L1-X-2-AB": "j",
    "L1-X-2-BC": "i",
    "L1-Y-B-12": "j",
    "L1-Y-B-23": "i",
    LOWER: "j",
    UPPER: "i",
}
PROBES = {"S0", "S+", "S-", "U0", "U+", "U-"}


def mesh():
    data = D07["_read"](D07["REFERENCE"] / "basis.json", CURRENT["basis_sha256"])
    material = data["sections"]
    column = material["B2"]
    f = data["foundation"]
    if f["bottom_X_mm"] != f["bottom_Y_mm"] or "Lowest layer X" not in f["scope"]:
        raise ValueError("The fixed-pad example requires the original mesh.")
    return D11["encode"](
        {
            "schema_version": "fixed-pad-mesh/v1",
            "request_sha256": D11["REQUEST_SHA256"],
            "unit_id": f["id"],
            "revision": f["revision"],
            "column_revision": column["revision"],
            "column_count": len(column["bar_centres_xy_mm"]),
            "column_diameter_mm": column["dia_mm"],
            "common_fck_mpa": material["fck_MPa"],
            "common_fy_mpa": material["fy_MPa"],
            "layout": "CENTRED_FULL_LENGTH_DEFORMED_X_BELOW_Y",
            "clear_cover_mm": f["clear_cover_mm"],
            "diameter_mm": f["bottom_X_mm"][0],
            "pitch_mm": f["bottom_X_mm"][1],
        }
    )


def pad_review():
    from structural_lib.services.fixed_pad import review_fixed_pad_v1

    return review_fixed_pad_v1(
        D07["capture"](),
        current_basis=CURRENT,
        expected_column_sha256=D07["CAPTURE_SHA256"],
        request=D11["request"](),
        expected_request_sha256=D11["REQUEST_SHA256"],
        mesh=mesh(),
        expected_mesh_sha256=MESH_SHA256,
    )


def require(condition, where):
    if not condition:
        raise ValueError(where)


def column_row(columns, member, end, case):
    matches = [
        r
        for r in columns["members"][member]["rows"]
        if r["case_id"] == case and r["end"] == end
    ]
    require(len(matches) == 1, f"{case} {member} {end} needs one concurrent row")
    return matches[0]


def link_case(name, line, columns, joint, pad):
    """Compare at node centres, retaining distinct cut and reaction identities."""
    transfer = pad["transfer"]
    load = line["loads"][name]
    node = joint["cases"][name]
    base = transfer["cases"][name]
    require(
        set(node["ends"]) == set(LEGS) and node["equilibrium"] == "PASS",
        f"{name} joint",
    )
    require(
        all(load[k] == node[k] == base[k] for k in ("design_use", "step", "factors")),
        f"{name} selector",
    )
    panel = line["strip"]["panel"]
    edge = load["panels"][panel]["per_edge_kn_m"]
    owned = load["members"][line["line"][0]]["panels_kn_m"]
    require(
        owned[panel] == edge
        and panel not in load["members"][line["line"][1]]["panels_kn_m"],
        f"{name} slab",
    )
    rows = {}
    for member, end in LEGS.items():
        leg = node["ends"][member]
        require(
            (leg["member_id"], leg["case_id"], leg["end"], leg["node_id"])
            == (member, name, end, "L1-B2"),
            member,
        )
        offset = 0 if end == "i" else 6
        if member in (LOWER, UPPER):
            for trial in columns.values():
                col = column_row(trial, member, end, name)
                require(
                    col["node_id"] == "L1-B2"
                    and leg["capture_sha256"] == col["capture_sha256"]
                    and [col["source"][k] for k in leg["source_components"]]
                    == leg["source_values"],
                    member,
                )
        else:
            beam = load["members"][member]
            require(
                leg["capture_sha256"] == line["capture_sha256"]
                and beam["source_pair"][offset : offset + 6] == leg["source_values"]
                and beam["pair_kn_knm"][offset : offset + 6] == leg["joint_on_element"],
                member,
            )
        rows[member] = leg["row_id"]
    for trial in columns.values():
        row = column_row(trial, LOWER, "i", name)
        require(
            row["node_id"] == "B0-B2"
            and row["row_id"] == base["column_row_id"]
            and row["cut"] == base["column_i_cut"],
            f"{name} lower column",
        )
    support = base["reaction"]
    if node["design_use"] == "ultimate":
        case = pad["cases"][name]
        require(
            case["reaction_id"] == support["row_id"]
            and case["column_row_id"] == base["column_row_id"],
            name,
        )
    return {
        "panel": panel,
        "per_edge_kn_m": edge,
        "beam_line_kn_m": {k: load["members"][k]["total_kn_m"] for k in line["line"]},
        "joint_ends": rows,
        "residual": node["residual"],
        "column_ends": {
            m: {
                end: column_row(columns["C1"], m, end, name)["row_id"]
                for end in ("i", "j")
            }
            for m in (LOWER, UPPER)
        },
        "base_reaction_id": support["row_id"],
        "ground_resultant": base["transfer"]["required_ground_resultant"],
        "method": base["method"],
    }


def connect(line, columns, joint, pad):
    result = {"status": "BLOCKED", "building": "HOLD", "cases": {}, "issues": []}
    try:
        require(
            line["status"] == "RECONCILED"
            and joint["status"] == "REVIEWED"
            and pad["status"] == "REVIEWED"
            and set(columns) == {"C1", "C2"},
            "Missing verified stage",
        )
        transfer = pad["transfer"]
        require(
            line["basis"] == joint["basis"] == transfer["basis"] == CURRENT
            and line["source"] == joint["source"] == transfer["source"]
            and joint["beam_sha256"] == line["capture_sha256"] == D08["CAPTURE_SHA256"]
            and joint["column_sha256"]
            == transfer["column_sha256"]
            == D07["CAPTURE_SHA256"]
            and joint["joint_sha256"] == D10["JOINT_SHA256"]
            and pad["mesh_sha256"] == MESH_SHA256
            and transfer["request_sha256"] == D11["REQUEST_SHA256"],
            "Mixed model, analysis or design revision",
        )
        require(
            set(line["loads"])
            == set(joint["cases"])
            == set(transfer["cases"])
            == PROBES
            and set(pad["cases"]) == {"U0", "U+", "U-"},
            "Incomplete selector set",
        )
        for key, col in columns.items():
            require(
                col["status"] == "REVIEWED"
                and col["basis"] == CURRENT
                and col["capture_sha256"] == D07["CAPTURE_SHA256"]
                and col["trial_sha256"]
                == D09["TRIAL_HASHES"][key]
                == joint["trials"]["J1-" + key]["column_trial_sha256"],
                key,
            )
            require(
                set(col["members"]) == {LOWER, UPPER},
                f"{key} requires both B2 segments including {UPPER}",
            )
        trial = columns["C1"]["trial"]
        mesh_row = pad["mesh"]
        foundation = transfer["foundation"]
        require(
            (
                trial["b_mm"],
                trial["D_mm"],
                trial["reinforcement_revision"],
                len(trial["bar_centres_xy_mm"]),
                trial["reinforcement"]["longitudinal_bar_diameter_mm"],
                trial["materials"]["fck_nmm2"],
                trial["materials"]["fy_nmm2"],
            )
            == (
                foundation["column_x_mm"],
                foundation["column_y_mm"],
                mesh_row["column_revision"],
                mesh_row["column_count"],
                mesh_row["column_diameter_mm"],
                mesh_row["common_fck_mpa"],
                mesh_row["common_fy_mpa"],
            ),
            "Unsupported interface",
        )
        cases = {
            name: link_case(name, line, columns, joint, pad) for name in sorted(PROBES)
        }
    except (KeyError, ValueError) as exc:
        result["issues"] = [str(exc)]
        return result
    result.update(
        status="TRACED",
        cases=cases,
        basis=CURRENT,
        panels={k: v["flexure_only"] for k, v in line["strip"]["revisions"].items()},
        panel_status=line["panel_status"],
        beam_status=line["beam_status"],
        beam_limits=line["beam"]["limitations"],
        columns={
            k: {
                "cage": v["cage"]["status"],
                "members": v["member_status"],
                "restraints": {
                    m: leg["stability_basis"] for m, leg in v["members"].items()
                },
                "limits": v["limitations"],
            }
            for k, v in columns.items()
        },
        joint_status=joint["joint_status"],
        paths={
            k: {
                "straight": v["straight_trial"],
                "changed_steel": v["changed_beam_steel"],
                "anchorage": v["anchorage"],
                "confinement": v["confinement"],
            }
            for k, v in joint["trials"].items()
        },
        foundation=pad["foundation_status"],
        failed=pad["failed"],
        dowel_trial=pad["straight_dowel_trial"]["status"],
        limits=pad["limitations"],
    )
    return result


def review():
    line = D08["review"]()
    columns = D09["review"]()
    joint = D10["review"]()
    pad = pad_review()
    complete = connect(line, columns, joint, pad)
    # Remove one actual segment at the handoff. A complete independent joint
    # and a valid support reaction must not repair a missing column record.
    partial = {
        key: dict(trial, members={LOWER: trial["members"][LOWER]})
        for key, trial in columns.items()
    }
    return {
        "schema_version": "connected-pad-example/v1",
        "pad": pad,
        "complete": complete,
        "missing_upper_column": connect(line, partial, joint, pad),
    }


if __name__ == "__main__":
    result = review()
    print(json.dumps(result, indent=2, allow_nan=False))
    if (
        result["complete"]["status"] != "TRACED"
        or result["missing_upper_column"]["status"] != "BLOCKED"
    ):
        raise SystemExit(1)
