"""Replay two distinct B2 cage trials against the same D07 force capture."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF = HERE.parents[2] / "docs/verification"
D07 = runpy.run_path(str(HERE / "column_actions.py"))
TRIAL_HASHES = {
    "C1": "70e1e34055578ffd3042a42399c03f6d48e9f4acd0bfa9b77e694e8a9e15639c",
    "C2": "82a5309147489ad00b283de7051950375ef0571dcc880307d95d20944fec1530",
}


def trial(revision):
    """Bind geometry and cases without borrowing any force from the trial fixtures."""
    basis = D07["_read"](REF / "g1-d03/basis.json", D07["CURRENT"]["basis_sha256"])
    model = D07["_read"](HERE / "reference.json", D07["CURRENT"]["model_sha256"])
    col07 = D07["_read"](
        REF / "library-030-col07-two-plane-shear.json",
        "c2c75547a6618baa5c30619737cdad437b77f66f1195c86512350b40bcb7d83b",
    )["cases"]["two_plane_pass"]["request"]
    bars = basis["sections"]["B2"]
    width, depth = (model["trial"]["column"][k] for k in ("X_mm", "Y_mm"))
    if revision == "C1":
        # D04 trial closure on the original longitudinal centres. The frame
        # supplies a pitch and diameter, but no proof of restraint or closure.
        centres = bars["bar_centres_xy_mm"]
        steel = {
            "layout": "eight_bar",
            "longitudinal_bar_diameter_mm": bars["dia_mm"],
            "bar_center_offset_mm": 55,
            "nominal_cover_mm": 35,
            "aggregate_size_mm": 20,
            "project_required_cover_mm": 35,
            "project_required_bend_radius_mm": 15,
            "detailing_basis_reference": "D04 conditional hoop trial on D03 C1 centres",
            "tie": {
                "tie_id": "HOOP",
                "diameter_mm": 10,
                "spacing_mm": 150,
                "internal_bend_radius_mm": 15,
                "closed": True,
                "hook_angle_deg": 135,
                "hook_tail_mm": 80,
            },
            "cross_ties": [
                {
                    "tie_id": "XT",
                    "restrained_bar_ids": ["M_LEFT", "M_RIGHT"],
                    "station_offset_mm": 25,
                },
                {
                    "tie_id": "YT",
                    "restrained_bar_ids": ["M_TOP", "M_BOTTOM"],
                    "station_offset_mm": 50,
                },
            ],
        }
        plane = None
    elif revision == "C2":
        # A new specimen. Recalculate capacities after moving the bars.
        centres = [
            [-165, -190],
            [0, -190],
            [165, -190],
            [-165, 0],
            [165, 0],
            [-165, 190],
            [0, 190],
            [165, 190],
        ]
        steel = col07["reinforcement"]
        steel["detailing_basis_reference"] = (
            "C2 sensitivity only. COL07 hoop and midpoint links on the B2 section."
        )
        plane = {
            "condition": "HINGED_HINGED",
            "basis": "D04 braced pin-pin trial only. Not a frame restraint determination.",
        }
    else:
        raise ValueError("Unknown trial")
    legs = {
        s["id"]: {
            "element_id": s["id"],
            "i_node": s["ends"][0],
            "j_node": s["ends"][1],
            "trial_unsupported_length_mm": 3200,
            "braced": True if plane else None,
            "x": plane,
            "y": plane,
        }
        for s in model["grid"]["columns"]
        if s["id"] in D07["SEGMENTS"]
    }
    design = {
        "schema_version": "column-stack-trial/v1",
        "capture_sha256": D07["CAPTURE_SHA256"],
        "reinforcement_revision": revision,
        "analysis_basis": "first_order_nodal_only",
        "section_axes": "global_x_right_y_top",
        "members": legs,
        "b_mm": width,
        "D_mm": depth,
        "materials": {
            "fck_nmm2": basis["sections"]["fck_MPa"],
            "fy_nmm2": basis["sections"]["fy_MPa"],
        },
        "reinforcement": steel,
        "bar_centres_xy_mm": {f"C{i}": v for i, v in enumerate(centres, 1)},
        "tie_fy_nmm2": 415,
        "two_plane_interaction_basis": col07["basis"]["two_plane_interaction_basis"],
        "moduli": {"ec_nmm2": 25000, "es_nmm2": 200000},
        "concrete_linear_limit_nmm2": 10,
    }
    return json.dumps(
        design, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def review():
    from structural_lib.services.column_stack import review_column_stack_trial_v1

    capture = D07["capture"]()
    return {
        revision: review_column_stack_trial_v1(
            capture,
            current_basis=D07["CURRENT"],
            expected_sha256=D07["CAPTURE_SHA256"],
            trial=trial(revision),
            expected_trial_sha256=digest,
        )
        for revision, digest in TRIAL_HASHES.items()
    }


if __name__ == "__main__":
    results = review()
    print(json.dumps(results, indent=2, allow_nan=False))
    if any(r["status"] != "REVIEWED" for r in results.values()):
        raise SystemExit(1)
