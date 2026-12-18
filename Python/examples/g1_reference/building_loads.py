"""Trace two independent G+1 revisions with the matching development package."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

from structural_lib.design.is456 import staircase
from structural_lib.services.building_loads import reconcile_building_loads_v1

HERE = Path(__file__).resolve().parent
OLD = runpy.run_path(str(HERE / "slab_beam_line.py"))
D13 = OLD["D03"].parent / "g1-d13"
PLAN = "2d225c7ef7f62d146f0af1b6e1c861923048b93f3655292d7e33a9c2a24cec4f"
ACTIONS = "2832bb10a224894942f1766f80bef1709574d86760f468ec71ce2560ddbf7643"
APPLICATIONS = "5f048f94eb961654208d811ea05b21befd9b5c5c8b13e46c2de72c77c25c105c"
PINS = {
    "R1": (
        "66c5c867d0e33fb592d43b55578eade22ec20172d60c137361c75864511b392f",
        "ff972605e6f6b183d8c9767b14a5bf7c219ec1fe9ea172b4fdf0c5fab84cd2b3",
    ),
    "R2": (
        "ded791a90d2ac802674a433ef0019a4f5709d6b01d4a4ebfa53c3722558da4b2",
        "d6089db58fb182a360a7560a9f40018bbcb893e197f41b7fb25e74e772d94475",
    ),
}


def encode(data):
    return json.dumps(
        data, separators=(",", ":"), sort_keys=True, allow_nan=False
    ).encode()


def packets(revision):
    """Build the intended scope from S06 and the observed export from the solvers."""
    read = OLD["_read"]
    original = OLD["CURRENT"]
    model = read(HERE / "reference.json", original["model_sha256"])
    inventory = runpy.run_path(str(HERE / "inventory.py"))["build_inventory"](model)
    nodes = inventory["node_xyz_mm"]
    items = inventory["members"]
    loading = read(OLD["D03"] / "basis.json", original["basis_sha256"])["loading"]
    basis = original.copy()
    if revision == "R2":
        plan = read(D13 / "inputs.json", PLAN)
        if (plan["parent_model_sha256"], plan["parent_basis_sha256"]) != (
            basis["model_sha256"],
            basis["basis_sha256"],
        ):
            raise ValueError("Wrong parent")
        basis.update(
            model_revision=plan["revision"],
            model_id=plan["model_id"],
            analysis_id=plan["analysis_id"],
            load_revision=plan["load_revision"],
            basis_sha256=PLAN,
            source_sha256=ACTIONS,
        )
        directory = D13
    elif revision == "R1":
        plan = {
            "pressure_kpa": loading["floor_kPa"],
            "net_beam_kn_m": loading["beam_kN_m"],
            "column_top_kn": loading["column_top_kN"],
            "roof_node_kn": loading["roof_per_node_kN"],
            "units": {},
            "strip_direction": "Y",
            "walls_kn_m": {},
            "parapets_kn_m": {},
            "opening": None,
            "stair": None,
        }
        directory = OLD["D03"]
    else:
        raise ValueError(revision)
    actions = read(directory / "actions.json", basis["source_sha256"])
    if (
        actions["analysis_id"] != basis["analysis_id"]
        or actions["basis_sha256"] != basis["basis_sha256"]
    ):
        raise ValueError("Wrong analysis or load revision")
    applied = read(D13 / "assignments.json", APPLICATIONS)[revision]
    members = {}
    for name, record in items.items():
        if record["family"] in ("spans", "columns"):
            i, j = record["ends"]
            members[name] = {
                "element_id": name,
                "i_node": i,
                "j_node": j,
                "i_mm": nodes[i],
                "j_mm": nodes[j],
            }
    cases = {
        k: {
            "step": 1,
            "design_use": "ultimate" if k.startswith("U") else "service",
            "factors": dict(zip(loading["factor_order"], values, strict=True)),
        }
        for k, values in loading["selectors"].items()
    }
    scope = {
        k: plan[k]
        for k in (
            "strip_direction",
            "opening",
            "stair",
            "units",
            "net_beam_kn_m",
            "column_top_kn",
            "roof_node_kn",
            "walls_kn_m",
            "parapets_kn_m",
        )
    }
    scope.update(
        basis=basis,
        cases=cases,
        members=members,
        gravity_factor=loading["factor_order"][0],
        lateral_factor=loading["factor_order"][1],
        faces_mm={
            n: r["face_stations_mm"] for n, r in items.items() if r["family"] == "spans"
        },
        incidents={
            n: r["incident_ends"]
            for n, r in items.items()
            if r["family"] == "intersections"
        },
        bases={n: r["at"] for n, r in items.items() if r["family"] == "base_positions"},
        panels={
            n: {
                "level": n[:2],
                "boundary": r["boundary"],
                "pressure_kpa": plan["pressure_kpa"][n[:2]],
            }
            for n, r in items.items()
            if r["family"] == "gross_panels"
        },
        roof_nodes=[
            n for n, r in items.items() if r["family"] == "intersections" and r["roof"]
        ],
    )
    packet = {
        "schema_version": "building-loads/v1",
        "basis": basis,
        "source": actions["source"],
        "axes": "right_handed_global_xyz",
        "action_basis": "static_concurrent",
        "convention": "joint_on_element_i_then_j",
        "components": actions["tuple"],
        "members": members,
        "cases": cases,
        "rows": {
            k: {n: v for n, v in r.items() if n not in scope["bases"]}
            for k, r in actions["rows"].items()
        },
        "reactions": {
            k: {n: v for n, v in r.items() if n in scope["bases"]}
            for k, r in actions["rows"].items()
        },
        "lines": [
            {
                "row_id": f"L{i}",
                "kind": t,
                "source": u,
                "destination": v,
                "start_mm": a,
                "end_mm": b,
                "kn_m": w,
            }
            for i, (t, u, v, a, b, w) in enumerate(applied["lines"])
        ],
        "nodal": [
            {"row_id": f"N{i}", "kind": t, "source": u, "destination": v, "force_kn": f}
            for i, (t, u, v, *f) in enumerate(applied["nodal"])
        ],
        "stair_seats": applied["stair_seats"],
        "support_units": applied["support_units"],
    }
    return encode(scope), encode(packet)


def controls(scope, original):
    """Re-export each defective input with a new hash so ownership must decide."""

    def load(data, kind):
        return next(r for r in data["lines"] if r["kind"] == kind)

    failures = {}

    def check(name, data):
        blob = encode(data)
        r = reconcile_building_loads_v1(
            blob,
            scope=scope,
            scope_sha256=PINS["R2"][0],
            expected_sha256=sha256(blob).hexdigest(),
        )
        if r["trace"] != "HOLD" or r["cases"]:
            raise ValueError(f"Unexpected usable result for {name}")
        failures[name] = r["issue"]["code"]

    for seat in ("lower", "upper"):
        data = json.loads(original)
        del data["stair_seats"][seat]
        check("missing_" + seat, data)
    data = json.loads(original)
    data["stair_seats"]["upper"]["destination"] = "L1-X-1-BC"
    check("wrong_seat", data)
    data = json.loads(original)
    del data["support_units"]["STAIR-BASE"]
    check("missing_unit", data)
    for name, kind in (
        ("duplicate_strip", "strip"),
        ("duplicate_weight", "net_beam"),
        ("double_stair", "stair"),
    ):
        data = json.loads(original)
        data["lines"].append(dict(load(data, kind), row_id="other"))
        check(name, data)
    data = json.loads(original)
    a, b = (
        next(r for r in data["lines"] if r["source"] == n and "-1-" in r["destination"])
        for n in ("L1-P-A1", "L1-P-B1")
    )
    a["source"], b["source"] = b["source"], a["source"]
    check("swapped_panels", data)
    data = json.loads(original)
    next(r for r in data["lines"] if r["source"] == "RF-P-B2" and r["start_mm"] == 0)[
        "end_mm"
    ] = 3000
    check("loaded_opening", data)
    for kind in ("wall", "parapet"):
        data = json.loads(original)
        data["lines"].remove(load(data, kind))
        check("missing_" + kind, data)
    data = json.loads(original)
    data["basis"]["analysis_id"] = "ELASTIC-G1-R1"
    check("stale_analysis", data)
    data = json.loads(original)
    # Self-balanced end torque still violates both nodal free bodies.
    row = data["rows"]["S+"]["RF-Y-A-23"]
    row[4] += 1
    row[10] -= 1
    check("lost_joint_balance", data)
    data = json.loads(original)
    data["reactions"]["U+"]["F-B2"][5] *= -1
    check("wrong_base_sign", data)
    return failures


def review():
    models = {}
    for name, (schedule, export) in PINS.items():
        scope, data = packets(name)
        r = reconcile_building_loads_v1(
            data, scope=scope, scope_sha256=schedule, expected_sha256=export
        )
        if r["trace"] != "RECONCILED":
            raise ValueError(r["issue"])
        models[name] = r
    scope, data = packets("R2")
    calculation = staircase.design(
        staircase.load(json.loads(scope)["stair"]["request"])
    ).calculation
    a = calculation.actions
    return {
        "models": models,
        "controls": controls(scope, data),
        "stair_review": calculation.status.value,
        "stair_u0": {
            "reactions_kn": [a.lower_support_reaction_kn, a.upper_support_reaction_kn],
            "total_kn": a.total_factored_load_kn,
            "peak_mm": a.maximum_moment_location_mm,
            "peak_knm": a.maximum_factored_moment_knm,
            "pressures_kpa": [
                a.lower_landing_factored_load_kn_per_m2,
                a.flight_factored_load_kn_per_m2,
                a.upper_landing_factored_load_kn_per_m2,
            ],
        },
    }


if __name__ == "__main__":
    print(json.dumps(review(), sort_keys=True, allow_nan=False))
