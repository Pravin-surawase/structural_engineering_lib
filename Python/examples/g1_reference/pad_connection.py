"""D12D. Carry the original trace and the C2 continuous-bar alternative together."""

from __future__ import annotations

import json
import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
D12 = runpy.run_path(str(HERE / "connected_pad.py"))
D07, D09, D11 = (D12[k] for k in ("D07", "D09", "D11"))
encode = D11["encode"]
MESH = "682965f63954d376e88e655dc550c5b5f5b8d642f591c34c1d7ac4b384bc119b"
DETAIL = "8f15f2d104a9f491d3d124ef3579ced7dcebf0a89ebc4e83521e513b71d096a4"
OMITTED = "39c9c7bcf395e066d607739ea19488d1c5534b3a3246c998b94b082771e0d248"


def mesh():
    # Keep F1 and the D11 request unchanged. The connection needs its own C2 binding.
    source = json.loads(D12["mesh"]())
    source["column_revision"] = "C2"
    return encode(source)


def detail(*, lateral=True):
    model = D07["_read"](HERE / "reference.json", D07["CURRENT"]["model_sha256"])
    trial = model["trial"]
    height = trial["z_mm"]["L1"] - trial["z_mm"]["B0"] - trial["beam"]["depth_mm"]
    return encode(
        {
            "schema_version": "pad-continuation/v1",
            "trial_id": "F1-C2-EXT1" if lateral else "F1-C2-NO-SHEAR",
            "column_id": D12["LOWER"],
            "trial_sha256": D09["TRIAL_HASHES"]["C2"],
            "mesh_sha256": MESH,
            "arrangement": "STRAIGHT_UNSPLICED_THROUGH_LOWER_CLEAR_HEIGHT",
            "embed_mm": 370,
            "clear_height_mm": height,
            "first_hoop_mm": 50,
            "placement_gap_mm": 25,
            "lateral_basis": "UNIFORM_BASE_TRACTION_TRIAL" if lateral else None,
        }
    )


def inputs(*, lateral=True):
    return {
        "column_capture": D07["capture"](),
        "current_basis": D07["CURRENT"],
        "expected_column_sha256": D07["CAPTURE_SHA256"],
        "request": D11["request"](),
        "expected_request_sha256": D11["REQUEST_SHA256"],
        "mesh": mesh(),
        "expected_mesh_sha256": MESH,
        "column_trial": D09["trial"]("C2"),
        "expected_trial_sha256": D09["TRIAL_HASHES"]["C2"],
        "detail": detail(lateral=lateral),
        "expected_detail_sha256": DETAIL if lateral else OMITTED,
    }


def review():
    from structural_lib.services.pad_connection import review_pad_connection_v1

    original = D12["review"]()
    result = review_pad_connection_v1(**inputs())
    missing = review_pad_connection_v1(**inputs(lateral=False))
    trace = original["complete"]
    if (
        result["status"] != "REVIEWED"
        or missing["status"] != "REVIEWED"
        or trace["status"] != "TRACED"
    ):
        raise ValueError((result["issues"], missing["issues"], trace["issues"]))
    if trace["basis"] != result["basis"] or set(trace["cases"]) != set(result["cases"]):
        raise ValueError("Changed trace basis or case inventory")
    for name, link in trace["cases"].items():
        row = result["cases"][name]
        if (
            row["reaction_id"] != link["base_reaction_id"]
            or row["column_row_id"] != link["column_ends"][D12["LOWER"]]["i"]
            or row["required_ground_resultant"] != link["ground_resultant"]
        ):
            raise ValueError("Disconnected B2 path")
    return {
        "schema_version": "connected-pad-transfer/v1",
        "building": "HOLD",
        "foundation": "HOLD",
        "trace": trace,
        "missing_upper": original["missing_upper_column"],
        "original_dowels": original["pad"]["straight_dowel_trial"],
        "prior_sensitivity": {
            k: v["strength"]["punching"]["maximum_mpa"]
            for k, v in original["pad"]["cases"].items()
        },
        "connection": result,
        "missing_lateral": {k: v["balance"] for k, v in missing["cases"].items()},
    }


if __name__ == "__main__":
    print(json.dumps(review(), indent=2, allow_nan=False))
