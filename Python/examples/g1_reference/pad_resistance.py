"""D12E ordinary B2 connection. Synthetic evidence only, no site approval."""

from __future__ import annotations

import json
import runpy
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
D = runpy.run_path(str(HERE / "pad_connection.py"))
encode = D["encode"]
FRAME_SHA256 = "655963a16614b68cacf1be07b478b7f731e3e068da7d30b6d0a47cc6a9c02774"
CASES = (
    "F2",
    "F1",
    "short",
    "joint",
    "base",
    "ties",
    "missing",
    "sway",
    "special",
    "mixed",
    "missing_face",
    "thin_face",
    "clash",
)
PINS = {
    "F2": "553894b8d5c51f0a5b012156119cc9eb27f193d19f1c251bf2d29d4c68c284d1",
    "F1": "e1857568c3e2c9a37ee0bd6a592abfbcda91f819adfbbb8163e00d149ae148c9",
    "short": "c466eb7645e4a81d381ea9bdedac7cc87c9f2131f11d7901d96b46ce391ccdc5",
    "joint": "89ac7b5f4e0952807fdd8c0ef3b12f8567ff4495271d29bc9c593e8510d15358",
    "base": "4bffa1069b8d1d8cc6555e537fef4344b1672b730cd0fe788b1b311a14902252",
    "ties": "3198e40ef9410579e240b1dec035c72d1cdffeff7dadc28994470d44ee3c55c2",
    "missing": "796c196959eda0d956a7da7dc612a8b267eb155e3906632ff0fdc17c05d59d94",
    "sway": "21384c934130c57a23bd47772841aefa55813ffc1a0210ddcee608496adc7e68",
    "special": "6ea94a5f0b41646bec9f311714357a1e282a2516fc6e9212d1cf9a506cf4f1b9",
    "mixed": "0a7fa2785e8a5b81bd7bf0a464d40a7187ec42056947fd92cc5140c0d3e31020",
    "missing_face": "9b0436dcd5e2157f90768d836d2352ec2d1b6cc19906660a22926dd822c5279f",
    "thin_face": "046e28fab6c6efaf89bc4c455be0805577e9855474fa2d52647f2841261cc4a3",
    "clash": "15e9023c9ea57cc5af405fffb5df6c55c8ac868ab74f5ffcf85ea29ad4905c8f",
}


def inputs(name="F2"):
    if name not in CASES:
        raise ValueError("Unknown synthetic case")
    raw = D["inputs"]()
    frame = D["D07"]["_read"](HERE / "b2_restraint.json", FRAME_SHA256)
    request, mesh, detail = (json.loads(raw[k]) for k in ("request", "mesh", "detail"))
    trial = json.loads(raw["column_trial"])
    # K=1 is a conservative no-sway bound, not a release at the fixed base.
    for key in ("x", "y"):
        trial["members"][detail["column_id"]][key][
            "basis"
        ] = "D12E. Full storey height, no end-fixity reduction, conditional on both stability indices."
    if name != "F1":
        request["foundation"].update(
            revision="F2",
            x_mm=3000,
            y_mm=3000,
            thickness_mm=1150,
            underside_mm=[5000, 4000, -1150],
        )
        mesh.update(revision="F2", diameter_mm=20)
        detail.update(
            trial_id="F2-C2-" + name, embed_mm=900 if name == "short" else 1000
        )
    else:
        detail["trial_id"] = "F1-C2-FULL"

    def bind(key, value):
        raw[key] = encode(value)
        digest = sha256(raw[key]).hexdigest()
        raw[
            (
                "expected_trial_sha256"
                if key == "column_trial"
                else "expected_" + key + "_sha256"
            )
        ] = digest
        return digest

    mesh["request_sha256"] = bind("request", request)
    detail.update(
        trial_sha256=bind("column_trial", trial), mesh_sha256=bind("mesh", mesh)
    )
    if name == "sway":
        frame["max_drift_xy_mm"][0] = 2.0
        frame["case_reference"] = "Synthetic high drift control"
    basis = {
        "schema_version": "pad-resistance/v1",
        "source": "SYNTHETIC",
        "revision": "D12E-" + name,
        "detail_sha256": bind("detail", detail),
        "frame": frame,
        "basis": "FIXED_BASE_LINEAR_GRAVITY_REVERSED_LATERAL",
        "development": "FULL_STRESS_BOTH_SIGNS",
        "joint": {
            "reference": "D12E prepared horizontal construction joint. Synthetic reduced shear envelope.",
            "method": "PREPARED_COMPRESSED_NO_COHESION",
            "design_mu": 0.20,
            "design_shear_limit_kpa": 28 if name in ("joint", "mixed") else 150,
        },
        "ground": (
            None
            if name in ("missing", "mixed")
            else {
                "reference": "D12E synthetic dry contact. Effective compression equals gross.",
                "method": "DRAINED_NO_PASSIVE_NO_UPLIFT",
                "friction": 0.016 if name == "base" else 0.35,
            }
        ),
        "faces": (
            None
            if name in ("F1", "missing_face")
            else {
                "reference": "D12E upper sheet and equal nominal reinforcement on all four side faces.",
                "diameter_mm": 12,
                "upper_pitch_mm": 220,
                "upper_depths_mm": [114, 126] if name == "clash" else [82, 94],
                "side_horizontal_each": 3 if name == "thin_face" else 5,
                "side_vertical_each": 14,
            }
        ),
        "zone": {
            "reference": "D12E continue the C2 hoop and both links through the ordinary end zone.",
            "method": (
                "SPECIAL_CONFINEMENT"
                if name == "special"
                else "ORDINARY_CONTINUOUS_LINKS"
            ),
            "footing_hoops_z_mm": (
                [-250, -150, -50] if name == "ties" else [-350, -250, -150, -50]
            ),
            "minimum_extension_mm": 300,
            "maximum_pitch_mm": 100,
        },
    }
    digest = bind("resistance", basis)
    if PINS[name] != digest:
        raise ValueError("Changed example inputs")
    return raw


def review():
    from structural_lib.services.pad_connection import review_pad_connection_v1

    runs = {}
    for name in CASES:
        result = review_pad_connection_v1(**inputs(name))
        if result["status"] != "REVIEWED":
            raise ValueError((name, result["issues"]))
        runs[name] = result
    return {
        "schema_version": "synthetic-b2-comparison/v1",
        "building": "HOLD",
        "foundation": "HOLD",
        "connection": runs.pop("F2"),
        "controls": runs,
    }


if __name__ == "__main__":
    print(json.dumps(review(), indent=2, allow_nan=False))
