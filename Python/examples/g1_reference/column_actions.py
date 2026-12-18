"""Bind the two B2 columns to the retained D03 frame without changing the reference."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
REFERENCE = ROOT / "docs/verification/g1-d03"
TARGETS_SHA256 = "8499369024e4cc63d7fb34c7dd20907418ed28f7dbee7eda75fe86fe60bf717d"
CAPTURE_SHA256 = "1399e3ae19ef933ad9ab0935bb368bc1690fc8582fe5a2e8f5e8260ec770e386"
SEGMENTS = ("C-B2-B0-L1", "C-B2-L1-RF")
CURRENT = {
    "model_id": "SYNTHETIC-G1",
    "model_revision": 1,
    "model_sha256": "f9c5b28bc4ce4db92d9b6588fed116c91154c3a209c89ef28753440d3c43bf5f",
    "analysis_id": "ELASTIC-G1-R1",
    "load_revision": "STRIPS-R1",
    "basis_sha256": "6f8c19ff00edce0886039c002c7bd9363b45e19837b5809ec8af3a64e16ce42a",
    "source_sha256": "d84d45142deb352514f29d0c405e734f6a061a779dd698155b9c0981a01a5512",
}


def _read(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Changed D03 source: {path.name}")
    return json.loads(data)


def capture():
    """Project one pinned global end-force export. No action transformation here."""
    targets = _read(REFERENCE / "targets.json", TARGETS_SHA256)
    actions = _read(REFERENCE / "actions.json", targets["actions_sha256"])
    basis = _read(REFERENCE / "basis.json", actions["basis_sha256"])
    model = _read(Path(__file__).with_name("reference.json"), basis["parent_sha256"])
    if (
        actions["axes"]
        != "Global XYZ. Right hand moments about the node. Member forces applied by the joints to the element, i then j. F entries are reactions on the frame at B0."
        or actions["source"]
        != "OpenSees 3.8.0.0 elasticBeamColumn / Linear / static step 1"
        or actions["analysis_id"] != basis["analysis_id"]
        or targets["id"] != basis["id"]
        or basis["parent"] != model["reference_id"]
        or actions["rows"].keys() != basis["loading"]["selectors"].keys()
    ):
        raise ValueError("D03 source convention, revision or selectors changed")
    trial = model["trial"]

    def point(node):
        level, xy = node.split("-")
        return [trial["x_mm"][xy[0]], trial["y_mm"][xy[1]], trial["z_mm"][level]]

    members = {}
    for column in model["grid"]["columns"]:
        member = column["id"]
        if member in SEGMENTS:
            i, j = column["ends"]
            members[member] = {
                "element_id": member,
                "i_node": i,
                "j_node": j,
                "i_mm": point(i),
                "j_mm": point(j),
            }
    packet = {
        "schema_version": "column-end-actions/v1",
        "basis": {
            "model_id": model["reference_id"],
            "model_revision": model["revision"],
            "model_sha256": basis["parent_sha256"],
            "analysis_id": actions["analysis_id"],
            "load_revision": basis["load_revision"],
            "basis_sha256": actions["basis_sha256"],
            "source_sha256": targets["actions_sha256"],
        },
        "source": actions["source"],
        "axes": "right_handed_global_xyz",
        "action_basis": "static_concurrent",
        "convention": "joint_on_element_i_then_j",
        "member_loading": "nodal_only",
        "components": actions["tuple"],
        "members": members,
        "cases": {
            name: {
                "step": 1,
                "design_use": "ultimate" if name.startswith("U") else "service",
                "factors": dict(
                    zip(basis["loading"]["factor_order"], factors, strict=True)
                ),
            }
            for name, factors in basis["loading"]["selectors"].items()
        },
        "rows": {
            case: {member: rows[member] for member in SEGMENTS}
            for case, rows in actions["rows"].items()
        },
    }
    return json.dumps(
        packet, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def review():
    """Pass the reviewed capture and independently retained current basis."""
    from structural_lib.services.column_end_actions import (
        reconcile_column_end_actions_v1,
    )

    return reconcile_column_end_actions_v1(
        capture(), current_basis=CURRENT, expected_sha256=CAPTURE_SHA256
    )


if __name__ == "__main__":
    result = review()
    print(json.dumps(result, indent=2, allow_nan=False))
    if result["status"] != "RECONCILED":
        raise SystemExit(1)
