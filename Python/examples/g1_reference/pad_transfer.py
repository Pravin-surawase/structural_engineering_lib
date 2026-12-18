"""Replay the signed B0-B2 reactions on the existing synthetic PAD-B2."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
D07 = runpy.run_path(str(HERE / "column_actions.py"))
CURRENT = D07["CURRENT"]
REQUEST_SHA256 = "fc6d394306186e169b02ae0ae96f51bab84eea408c8e838d3b32702ea30386f9"


def encode(value):
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def request():
    """Adapt the D03 source rows without importing pressure or capacity targets."""
    read = D07["_read"]
    model = read(HERE / "reference.json", CURRENT["model_sha256"])
    basis = read(D07["REFERENCE"] / "basis.json", CURRENT["basis_sha256"])
    actions = read(D07["REFERENCE"] / "actions.json", CURRENT["source_sha256"])
    f = basis["foundation"]
    loading = basis["loading"]
    grid = model["grid"]
    support = next(m for m in grid["base_positions"] if m["id"] == f["support"])
    node = support["at"]
    (column,) = [m["id"] for m in grid["columns"] if m["ends"][0] == node]
    if (
        actions["analysis_id"] != CURRENT["analysis_id"]
        or actions["basis_sha256"] != CURRENT["basis_sha256"]
        or actions["tuple"] != ["Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"]
        or "F entries are reactions on the frame" not in actions["axes"]
        or "no automatic weight" not in loading["ownership"].lower()
        or "backfill or other loads" not in loading["ownership"]
        or "Pad weight added at contact only" not in loading["ownership"]
        or support["id"] != grid["first_trace"]["base_position"]
        or "Centred pad" not in f["contact"]
    ):
        raise ValueError("Changed frame, base convention or load ownership.")
    trial = model["trial"]
    level, xy = node.split("-")
    point = [trial["x_mm"][xy[0]], trial["y_mm"][xy[1]], trial["z_mm"][level]]
    selectors = {
        c: {
            "step": 1,
            "design_use": "ultimate" if c.startswith("U") else "service",
            "factors": dict(
                zip(loading["factor_order"], map(float, factors), strict=True)
            ),
        }
        for c, factors in loading["selectors"].items()
    }
    catalogue = sha256(encode(selectors)).hexdigest()
    rows = {}
    # Source row indices refer to the flattened D03 case/member order.
    index = 0
    for name, records in actions["rows"].items():
        for key, vector in records.items():
            if key == support["id"]:
                row = dict(
                    row_id=f"{actions['analysis_id']}:{key}:{name}:1",
                    joint_id=node,
                    object_name=node,
                    element_name=key,
                    selection_id=name,
                    output_case_name=name,
                    step_type="static",
                    step_number=1.0,
                    source_row_index=index,
                    model_identity_sha256=CURRENT["model_sha256"],
                    baseline_sha256=CURRENT["basis_sha256"],
                    catalogue_sha256=catalogue,
                    coordinate_system="GLOBAL_XYZ",
                    evidence_reference=f"g1-d03/actions.json#/rows/{name}/{key}",
                    force_unit="kN",
                    moment_unit="kN.m",
                    **dict(
                        zip(
                            ("f1_kn", "f2_kn", "f3_kn", "m1_knm", "m2_knm", "m3_knm"),
                            map(float, vector),
                            strict=True,
                        )
                    ),
                )
                rows[name] = {**row, "row_sha256": sha256(encode(row)).hexdigest()}
            index += 1
    side = 1000 * f["side_m"]
    depth = 1000 * f["thickness_m"]
    return encode(
        {
            "schema_version": "pad-transfer/v1",
            "basis": CURRENT,
            "column_sha256": D07["CAPTURE_SHA256"],
            "source": actions["source"],
            "convention": "support_on_frame",
            "node_id": node,
            "support_id": f["support"],
            "column_id": column,
            "joint_mm": point,
            "cases": selectors,
            "reactions": rows,
            "service_case": "S0",
            "ultimate_case": "U0",
            "ownership": {
                "at_support": "column_only",
                "pad_weight": "contact_only",
                "overburden": "none",
                "overburden_kpa": 0,
                "gravity_factor": loading["factor_order"][0],
                "reference": loading["ownership"],
            },
            "foundation": {
                "unit_id": f["id"],
                "revision": f["revision"],
                "kind": "fixed_isolated_rectangular",
                "support_ids": [support["id"]],
                "underside_mm": [*point[:2], point[2] - depth],
                "x_mm": side,
                "y_mm": side,
                "thickness_mm": depth,
                "column_x_mm": trial["column"]["X_mm"],
                "column_y_mm": trial["column"]["Y_mm"],
                "density_kn_m3": f["density_kN_m3"],
                "soil": {
                    "basis": "gross_service_trial",
                    "limit_kpa": f["trial_gross_service_kPa"],
                    "reference": "D03 foundation trial_gross_service_kPa, synthetic only",
                },
            },
        }
    )


def review():
    from structural_lib.services.pad_transfer import review_pad_transfer_v1

    return review_pad_transfer_v1(
        D07["capture"](),
        current_basis=CURRENT,
        expected_column_sha256=D07["CAPTURE_SHA256"],
        request=request(),
        expected_request_sha256=REQUEST_SHA256,
    )


if __name__ == "__main__":
    result = review()
    print(json.dumps(result, indent=2, allow_nan=False))
    if result["status"] != "REVIEWED":
        raise SystemExit(1)
