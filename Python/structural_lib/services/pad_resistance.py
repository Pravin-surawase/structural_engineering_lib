# SPDX-License-Identifier: MIT
"""Optional resistance evidence for a centred, ordinary, fully compressed pad."""

from __future__ import annotations

import math
from hashlib import sha256
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.codes.is456.footing.connection_resistance import (
    characteristic_sliding,
    end_zone,
    face_resistance,
    restraint_screen,
    thick_pad_faces,
)
from structural_lib.codes.is456.footing.contact import PadContact
from structural_lib.codes.is456.footing.fixed_pad import FixedPadSection

from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error
from .contracts.frame_actions import _Digest

_Record = dict[str, Any]
_Positive = Annotated[float, Field(gt=0, le=1e8)]
_Friction = Annotated[float, Field(ge=0, le=1)]
_Reference = Annotated[str, Field(min_length=1, max_length=250)]


class _Frame(StrictPublicModel):
    schema_version: Literal["b2-restraint/v1"]
    analysis_id: Identifier
    support_id: Identifier
    case_reference: _Reference
    node_count: int = Field(gt=0)
    permanent_b2_kn: _Positive
    storey_gravity_kn: _Positive
    storey_shear_xy_kn: list[_Positive] = Field(min_length=2, max_length=2)
    max_drift_xy_mm: list[_Positive] = Field(min_length=2, max_length=2)
    storey_height_mm: _Positive
    clear_height_mm: _Positive


class _Joint(StrictPublicModel):
    reference: _Reference
    method: Literal["PREPARED_COMPRESSED_NO_COHESION"]
    design_mu: _Friction
    design_shear_limit_kpa: _Positive


class _Ground(StrictPublicModel):
    reference: _Reference
    method: Literal["DRAINED_NO_PASSIVE_NO_UPLIFT"]
    friction: _Friction


class _Zone(StrictPublicModel):
    reference: _Reference
    method: Literal["ORDINARY_CONTINUOUS_LINKS", "SPECIAL_CONFINEMENT"]
    footing_hoops_z_mm: list[Annotated[float, Field(lt=0, ge=-5000)]] = Field(
        max_length=500
    )
    minimum_extension_mm: _Positive
    maximum_pitch_mm: _Positive


class _Faces(StrictPublicModel):
    reference: _Reference
    diameter_mm: float = Field(ge=6, le=32)
    upper_pitch_mm: float = Field(ge=20, le=500)
    upper_depths_mm: list[_Positive] = Field(min_length=2, max_length=2)
    side_horizontal_each: int = Field(ge=0, le=500)
    side_vertical_each: int = Field(ge=0, le=500)


class _Resistance(StrictPublicModel):
    schema_version: Literal["pad-resistance/v1"]
    source: Literal["SYNTHETIC"]
    revision: Identifier
    detail_sha256: _Digest
    basis: Literal["FIXED_BASE_LINEAR_GRAVITY_REVERSED_LATERAL"]
    development: Literal["FULL_STRESS_BOTH_SIGNS"]
    frame: _Frame | None = None
    joint: _Joint | None = None
    ground: _Ground | None = None
    zone: _Zone | None = None
    faces: _Faces | None = None


def _inventory(transfer: _Record) -> None:
    """Four reversed probes and their gravity references, one step, axial D.

    The weak-gravity sliding shortcut requires lateral loads to contribute
    no vertical reaction and no moments or shears from gravity alone.
    """
    rows = transfer["cases"]
    expected = {
        "S0": (1.0, 0.0),
        "S+": (1.0, 1.0),
        "S-": (1.0, -1.0),
        "U0": (1.5, 0.0),
        "U+": (1.2, 1.2),
        "U-": (1.2, -1.2),
    }
    if rows.keys() != expected.keys() or transfer["ownership"]["overburden"] != "none":
        raise ValueError(
            "Resistance needs the six declared load cases and no overburden."
        )
    z = rows["S0"]["transfer"]["on_pad_at_joint"]
    plus = rows["S+"]["transfer"]["on_pad_at_joint"]
    if any(z[i] for i in (0, 1, 3, 4, 5)) or not math.hypot(*plus[:2]) or plus[5]:
        raise ValueError("Require centred gravity and a torsion-free lateral pair.")
    for k, (g, h) in expected.items():
        q = rows[k]
        vector = q["transfer"]["on_pad_at_joint"]
        if (
            q["gravity_factor"] != g
            or q["factors"] != {"all_gravity_including_pad": g, "roof_lateral": h}
            or q["design_use"] != ("service" if k.startswith("S") else "ultimate")
            or any(
                abs(value - (g * z[i] if i == 2 else h * plus[i])) > 1e-7
                for i, value in enumerate(vector)
            )
        ):
            raise ValueError(
                "Cannot decompose the declared load family into axial gravity and reversed lateral actions."
            )


def _status(items: list[str]) -> str:
    if "FAIL" in items:
        return "FAIL"
    return "PASS" if items and all(v == "PASS" for v in items) else "HOLD"


def _bound_checks(
    p: FixedPadSection,
    result: _Record,
    pad: _Record,
    stack: _Record,
    evidence: _Resistance,
) -> _Record:
    layout = result["layout"]
    member = result["detail"]["column_id"]
    transfer = pad["transfer"]
    trial = stack["trial"]
    leg = trial["members"][member]
    geometry = stack["geometry"][member]
    required = max(layout["full_compression_mm"], layout["full_tension_mm"])
    embedded = -layout["pad_end_z_mm"]
    above = layout["unspliced_to_z_mm"]
    steel = "PASS" if min(embedded, above) >= required else "FAIL"
    checks: _Record = {
        "anchorage": {
            "status": steel,
            "tension_mm": layout["full_tension_mm"],
            "compression_mm": layout["full_compression_mm"],
            "embedded_mm": embedded,
            "column_mm": above,
        },
        "layout": {"status": layout["status"]},
        "column": {"status": result["column_trial"]},
        "mesh": {"status": pad["detailing"]["geometric_screen"]},
        "restraint": {"status": "HOLD", "reason": "MISSING_FRAME"},
        "sliding": {"status": "HOLD", "reason": "MISSING_GROUND_OR_FRAME"},
        "confinement": {"status": "HOLD", "reason": "MISSING_ZONE"},
    }
    if zone := evidence.zone:
        if zone.method == "SPECIAL_CONFINEMENT":
            checks["confinement"] = {
                "status": "HOLD",
                "reason": "UNSUPPORTED_SPECIAL_CONFINEMENT",
            }
        else:
            checks["confinement"] = end_zone(
                layout,
                hoop_z_mm=zone.footing_hoops_z_mm,
                tie_mm=trial["reinforcement"]["tie"]["diameter_mm"],
                minimum_extension_mm=zone.minimum_extension_mm,
                maximum_pitch_mm=zone.maximum_pitch_mm,
                cage_status=result["cage"],
            )
    if p.thickness_mm > 1000:
        checks["nominal_faces"] = {
            "status": "HOLD",
            "reason": "MISSING_FACE_OR_LINK_SCHEDULE",
        }
        if evidence.faces and evidence.zone:
            sheet = evidence.faces
            checks["nominal_faces"] = thick_pad_faces(
                p,
                layout,
                diameter_mm=sheet.diameter_mm,
                pitch_mm=sheet.upper_pitch_mm,
                upper_depths_mm=sheet.upper_depths_mm,
                side_horizontal=sheet.side_horizontal_each,
                side_vertical=sheet.side_vertical_each,
                footing_hoops=evidence.zone.footing_hoops_z_mm,
                tie_mm=trial["reinforcement"]["tie"]["diameter_mm"],
                aggregate_mm=trial["reinforcement"]["aggregate_size_mm"],
            )
    if not (frame := evidence.frame):
        return checks
    height = geometry["j_mm"][2] - geometry["i_mm"][2]
    axial = -result["cases"]["S0"]["on_pad_at_face"][2]
    if (
        frame.analysis_id != result["basis"]["analysis_id"]
        or frame.support_id != transfer["support_id"]
        or frame.storey_height_mm != height
        or frame.clear_height_mm != above
        or frame.permanent_b2_kn > axial
        or frame.storey_gravity_kn < axial
    ):
        raise ValueError(
            "Drifts, load split or clear height differ from the current frame."
        )
    if (
        result["stability"] == "BRACED_SHORT_TRIAL"
        and leg["trial_unsupported_length_mm"] == height
        and all(
            leg[axis] and leg[axis]["condition"] == "HINGED_HINGED"
            for axis in ("x", "y")
        )
    ):
        checks["restraint"] = restraint_screen(
            p,
            height_mm=height,
            maximum_storey_kn=frame.storey_gravity_kn
            * max(v["gravity_factor"] for v in transfer["cases"].values()),
            drift_mm=(frame.max_drift_xy_mm[0], frame.max_drift_xy_mm[1]),
            shear_kn=(frame.storey_shear_xy_kn[0], frame.storey_shear_xy_kn[1]),
        )
    else:
        checks["restraint"] = {"status": "HOLD", "reason": "UNSUPPORTED_LENGTH_BASIS"}
    if evidence.ground:
        sliding = {
            name: characteristic_sliding(
                p,
                PadContact(**transfer["cases"][name]["transfer"]),
                frame.permanent_b2_kn,
                evidence.ground.friction,
                transfer["foundation"]["density_kn_m3"],
            )
            for name in ("S+", "S-")
        }
        checks["sliding"] = {
            "status": _status([s["status"] for s in sliding.values()]),
            "cases": sliding,
        }
    return checks


def apply_resistance(
    p: FixedPadSection,
    result: _Record,
    pad: _Record,
    stack: _Record,
    bases: _Record,
    raw: bytes,
    expected_sha256: str | None,
) -> None:
    """Consume only the recomputed, bound results of review_pad_connection_v1."""
    if sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Resistance evidence differs from the pinned revision.")
    e = model_validate_json_or_error(_Resistance, raw)
    if (
        e.detail_sha256 != result["detail_sha256"]
        or result["detail"]["trial_friction"] is not None
    ):
        raise ValueError(
            "Resistance requires the same detail and no common trial coefficient."
        )
    transfer = pad["transfer"]
    _inventory(transfer)
    checks = _bound_checks(p, result, pad, stack, e)
    for name, r in result["cases"].items():
        base = transfer["cases"][name]
        if r["status"] != "CHECKED" or "bar_mpa" not in r:
            checks[name] = {
                "status": "HOLD",
                "reason": r.get("balance", {}).get("reason", "SOURCE_INCOMPLETE"),
            }
            continue
        ultimate = r["use"] == "ultimate"
        if ultimate:
            stresses = r["compression"]["corner_mpa"]
            strength = pad["cases"][name]["strength"]
            # D12D replaces only the pressure-only punching diagnostic. The
            # supplied mesh must still pass both directions at both faces.
            faces = [
                face[key]
                for axis in strength.get("axes", {}).values()
                for face in axis["sides"].values()
                for key in ("flexure", "shear")
            ]
            support = [
                r["column_strength"],
                r["column_shear"],
                r["punching"],
                r["development"],
                _status(faces) if len(faces) == 8 else "HOLD",
            ]
        else:
            state = bases[name]["service"]["state"]
            stresses = [
                x * stack["trial"]["moduli"]["ec_nmm2"]
                for x in state["corner_strains_top_left_clockwise"]
            ]
            support = [base["service_screen"]["status"]]
        resistance = face_resistance(
            p,
            PadContact(**base["transfer"]),
            stresses,
            joint_mu=e.joint.design_mu if e.joint else None,
            joint_limit_kpa=e.joint.design_shear_limit_kpa if e.joint else None,
            ground_mu=e.ground.friction if e.ground else None,
            ultimate=ultimate,
        )
        r["resistance"] = resistance
        r["lateral"].update(
            status=resistance["status"], resistance=resistance["status"]
        )
        checks[name] = {
            "status": _status(support + [resistance["status"]]),
            "supported_checks": _status(support),
        }
        for field in ("joint", "ground", "bearing"):
            if resistance.get(field) == "FAIL":
                result["failed"].append(name + "." + field)
    result["layout"]["confinement"] = checks["confinement"]["status"]
    for key, v in checks.items():
        if v["status"] == "FAIL" and key not in result["cases"]:
            result["failed"].append(key)
    missing = [k for k in ("ground", "joint", "frame", "zone") if getattr(e, k) is None]
    if p.thickness_mm > 1000 and e.faces is None:
        missing.append("faces")
    result.update(
        schema_version="pad-connection-resistance-review/v1",
        resistance_sha256=expected_sha256,
        resistance_inputs=e.model_dump(mode="json"),
        checks=checks,
        missing_inputs=missing,
        holds=[k for k, v in checks.items() if v["status"] == "HOLD"],
        connection_status=(
            "FAIL"
            if result["failed"]
            else _status([v["status"] for v in checks.values()])
        ),
        foundation_status="HOLD",
        building="HOLD",
        scope="SYNTHETIC_ORDINARY_FIXED_BASE_FULL_COMPRESSION",
        clauses=result["clauses"]
        + [
            "13.4",
            "20.2",
            "26.3.2",
            "34.5.2",
            "25.1.2",
            "25.2",
            "Annex E.2",
            "Table 28",
        ],
        limits=[
            "Synthetic inputs for this six-case comparison only. No site or professional approval.",
            "No special seismic confinement, soil interaction, settlement, uplift or torsion.",
            "Uniform horizontal traction, no cohesion or passive resistance. First-order fixed-base model.",
        ],
    )
