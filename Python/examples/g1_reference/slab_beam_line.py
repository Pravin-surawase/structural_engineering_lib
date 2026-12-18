"""Trace the frozen L1 slab strips through the two-span frame, without reloading it."""

from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
D03 = HERE.parents[2] / "docs/verification/g1-d03"
CURRENT = {
    "model_id": "SYNTHETIC-G1",
    "model_revision": 1,
    "model_sha256": "f9c5b28bc4ce4db92d9b6588fed116c91154c3a209c89ef28753440d3c43bf5f",
    "analysis_id": "ELASTIC-G1-R1",
    "load_revision": "STRIPS-R1",
    "basis_sha256": "6f8c19ff00edce0886039c002c7bd9363b45e19837b5809ec8af3a64e16ce42a",
    "source_sha256": "d84d45142deb352514f29d0c405e734f6a061a779dd698155b9c0981a01a5512",
}
CAPTURE_SHA256 = "c81f38eb32b359ec020565f0533819f6c7a09bafd21e1ce84e360b8b46a32f8d"


def _read(path, expected):
    data = path.read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError(f"Changed D03 input: {path.name}")
    return json.loads(data)


def capture():
    """Project only D03 inputs. No target, section cut or factored load is imported."""
    model = _read(HERE / "reference.json", CURRENT["model_sha256"])
    basis = _read(D03 / "basis.json", CURRENT["basis_sha256"])
    actions = _read(D03 / "actions.json", CURRENT["source_sha256"])
    trial, grid, loading = model["trial"], model["grid"], basis["loading"]
    if (
        basis["parent_sha256"] != CURRENT["model_sha256"]
        or actions["basis_sha256"] != CURRENT["basis_sha256"]
        or actions["analysis_id"] != basis["analysis_id"]
        or actions["rows"].keys() != loading["selectors"].keys()
        or basis["sections"]["L1-P-A1"]["direction"] != "Y"
    ):
        raise ValueError("Unbound frame inputs.")

    def point(node):
        level, xy = node.split("-")
        return [trial["x_mm"][xy[0]], trial["y_mm"][xy[1]], trial["z_mm"][level]]

    members = {}
    for span in grid["spans"]:
        i, j = span["ends"]
        if i.startswith("L1-"):
            m = span["id"]
            members[m] = {
                "element_id": m,
                "i_node": i,
                "j_node": j,
                "i_mm": point(i),
                "j_mm": point(j),
            }

    packet = {
        "schema_version": "slab-beam-line/v1",
        "basis": CURRENT,
        "source": actions["source"],
        "axes": "right_handed_global_xyz",
        "action_basis": "static_concurrent",
        "convention": "joint_on_element_i_then_j",
        "components": actions["tuple"],
        "member_loading": "included_uniform_y_strips_and_net_beam_weight",
        "gravity_factor": loading["factor_order"][0],
        "net_beam_kn_m": loading["beam_kN_m"],
        "panels": {
            p["id"]: {
                "boundary": p["boundary"],
                "pressure_kn_m2": loading["floor_kPa"]["L1"],
            }
            for p in grid["gross_panels"]
            if p["id"].startswith("L1-")
        },
        "line": grid["first_trace"]["line"],
        "support_width_x_mm": trial["column"]["X_mm"],
        "reinforcement_revision": basis["sections"]["L1-X-2"]["revision"],
        "members": members,
        "cases": {
            case: {
                "step": 1,
                "design_use": "ultimate" if case.startswith("U") else "service",
                "factors": dict(zip(loading["factor_order"], values, strict=True)),
            }
            for case, values in loading["selectors"].items()
        },
        "rows": {
            case: {m: ends[m] for m in members}
            for case, ends in actions["rows"].items()
        },
    }
    return json.dumps(
        packet, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _strip_checks(report, section, controls, thickness):
    """IS 456:2000 38.1 / G-1.1, supplied 1 m strip demand only."""
    from structural_lib.codes.is456.beam.flexure import calculate_ast_required
    from structural_lib.codes.is456.slab import ProvidedSlabBars

    panel = "L1-P-A1"
    specification = section[panel]
    demands = {
        case: values["panels"][panel]["strip_knm_m"]
        for case, values in report["loads"].items()
        if values["design_use"] == "ultimate"
    }
    governing = max(demands, key=demands.get)
    demand = demands[governing]
    revisions = {}
    for cage in (specification, controls["slab_inadequate"], controls["slab_changed"]):
        dia, spacing = cage["bottom_mm"]
        d = thickness - specification["clear_cover_mm"] - dia / 2
        required = calculate_ast_required(
            1000, d, demand, section["fck_MPa"], section["fy_MPa"]
        )
        if required <= 0:
            raise ValueError("Strip outside singly reinforced scope.")
        provided = ProvidedSlabBars(dia, spacing).area_mm2_per_m
        revisions[cage["revision"]] = {
            "bottom_mm": [dia, spacing],
            "d_mm": d,
            "required_mm2_m": required,
            "provided_mm2_m": provided,
            "flexure_only": "PASS" if provided >= required else "FAIL",
        }
    return {
        "panel": panel,
        "governing": governing,
        "demand_knm_m": demand,
        "revisions": revisions,
        "panel_status": "HOLD",
        "basis": "Simply supported Y strip only. Four-edge panel action and serviceability unresolved.",
    }


def review():
    from structural_lib.services.slab_beam_line import reconcile_slab_beam_line_v1

    report = reconcile_slab_beam_line_v1(
        capture(), current_basis=CURRENT, expected_sha256=CAPTURE_SHA256
    )
    if report["status"] == "RECONCILED":
        basis = _read(D03 / "basis.json", CURRENT["basis_sha256"])
        trial = _read(HERE / "reference.json", CURRENT["model_sha256"])["trial"]
        report["strip"] = _strip_checks(
            report, basis["sections"], basis["controls"], trial["panel"]["thickness_mm"]
        )
        report["beam"] = {
            "width_mm": trial["beam"]["width_mm"],
            "depth_mm": trial["beam"]["depth_mm"],
            "cage": basis["sections"]["L1-X-2"],
            "section": "gross rectangular, no flange",
            "limitations": [
                "Every span has axial tension outside the continuous-beam check.",
                "Anchorage, member strength and serviceability remain unverified.",
            ],
        }
    return report


if __name__ == "__main__":
    result = review()
    print(json.dumps(result, indent=2, allow_nan=False))
    if result["status"] != "RECONCILED":
        raise SystemExit(1)
