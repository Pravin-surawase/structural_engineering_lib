# SPDX-License-Identifier: MIT
"""A bounded first-order transfer check for straight continuous column bars."""

from __future__ import annotations

from hashlib import sha256
from typing import Any, Literal

from pydantic import Field

from structural_lib.codes.is456.footing.column_connection import (
    compression_development,
    connection_cut,
    continuation_detail,
    traction_screen,
)
from structural_lib.codes.is456.footing.contact import PadContact
from structural_lib.codes.is456.footing.fixed_pad import FixedPadSection
from structural_lib.core.errors import InputContractError, StructuralLibError

from .column_stack import review_column_stack_trial_v1
from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error
from .contracts.frame_actions import _Digest
from .fixed_pad import review_fixed_pad_v1
from .pad_resistance import apply_resistance

_Record = dict[str, Any]


class _Detail(StrictPublicModel):
    schema_version: Literal["pad-continuation/v1"]
    trial_id: Identifier
    column_id: Identifier
    trial_sha256: _Digest
    mesh_sha256: _Digest
    arrangement: Literal["STRAIGHT_UNSPLICED_THROUGH_LOWER_CLEAR_HEIGHT"]
    embed_mm: float = Field(gt=0, le=5000)
    clear_height_mm: float = Field(gt=0, le=20000)
    first_hoop_mm: float = Field(gt=0, le=300)
    placement_gap_mm: float = Field(gt=0, le=500)
    lateral_basis: Literal["UNIFORM_BASE_TRACTION_TRIAL"] | None
    trial_friction: float | None = Field(default=None, gt=0, le=1)


def _bind(source: _Record, stack: _Record, d: _Detail) -> FixedPadSection:
    t = source["transfer"]
    f, m = t["foundation"], source["mesh"]
    trial = stack["trial"]
    member = t["column_id"]
    geometry = stack["geometry"][member]
    if (
        d.trial_sha256 != stack["trial_sha256"]
        or d.mesh_sha256 != source["mesh_sha256"]
        or member != d.column_id
        or t["column_sha256"] != stack["capture_sha256"]
        or t["basis"] != stack["basis"]
        or geometry["i_node"] != t["node_id"]
        or geometry["j_mm"][2] - geometry["i_mm"][2] < d.clear_height_mm
        or (f["column_x_mm"], f["column_y_mm"]) != (trial["b_mm"], trial["D_mm"])
        or m["column_revision"] != trial["reinforcement_revision"]
        or m["column_count"] != len(trial["bar_centres_xy_mm"])
        or m["column_diameter_mm"]
        != trial["reinforcement"]["longitudinal_bar_diameter_mm"]
        or m["common_fck_mpa"] != trial["materials"]["fck_nmm2"]
        or m["common_fy_mpa"] != trial["materials"]["fy_nmm2"]
        or trial["moduli"]["es_nmm2"] != 200000
    ):
        raise ValueError(
            "Column origin, revision, cage or material differs from the supplied connection."
        )
    return FixedPadSection(
        f["x_mm"],
        f["thickness_mm"],
        f["column_x_mm"],
        f["column_y_mm"],
        m["common_fck_mpa"],
        m["common_fy_mpa"],
        m["clear_cover_mm"],
        m["diameter_mm"],
        m["pitch_mm"],
    )


def _case(
    p: FixedPadSection, trial: _Record, d: _Detail, base: _Record, row: _Record
) -> _Record:
    if (
        row["row_id"] != base["column_row_id"]
        or base["column_i_cut"] != row["cut"]
        or any(row[k] != base[k] for k in ("step", "design_use", "factors"))
    ):
        raise ValueError(
            "Connection needs the same six signed actions at the lower i end."
        )
    contact = PadContact(**base["transfer"])
    result: _Record = {
        "column_row_id": row["row_id"],
        "reaction_id": base["reaction"]["row_id"],
        "use": row["design_use"],
        "on_pad_at_face": contact.on_pad_at_joint,
        "required_ground_resultant": contact.required_ground_resultant,
    }
    if base["method"] == "HOLD":
        return dict(result, status="HOLD", reasons=base["holds"])
    balance = connection_cut(p, contact, uniform_base_shear=d.lateral_basis is not None)
    result["balance"] = balance
    if row["design_use"] == "service":
        if row["service"]["status"] != "PASS":
            return dict(result, status="HOLD", reasons=["SERVICE_EQUILIBRIUM"])
        state = row["service"]["state"]
        result["bar_mpa"] = {
            r["bar"]["bar_id"]: r["steel_stress_nmm2"] for r in state["bars"]
        }
        minimum = (
            min(state["corner_strains_top_left_clockwise"]) * trial["moduli"]["ec_nmm2"]
        )
    else:
        section = row["section"]
        shear = row["shear"]
        result["column_shear"] = shear["status"]
        result["column_strength"] = section["status"]
        result["punching"] = (
            "HOLD"
            if balance["status"] != "BALANCED"
            else "PASS" if balance["maximum_mpa"] <= balance["limit_mpa"] else "FAIL"
        )
        if "planes" in shear and shear["status"] == "PASS":
            components = {v["direction"]: v["demand_kn"] for v in shear["planes"]}
            if (components["x"], components["y"]) != (
                row["cut"]["vx_kn"],
                row["cut"]["vy_kn"],
            ):
                raise ValueError(
                    "Horizontal actions do not match the lower shear check."
                )
            result["column_shear_ratio"] = shear["screen_ratio"]
        if not all(
            section.get("minimum_eccentricity_" + axis + "_mm") is not None
            for axis in ("x", "y")
        ):
            return dict(result, status="HOLD", reasons=["NO_ECCENTRICITY_BASIS"])
        development = compression_development(
            p,
            trial["bar_centres_xy_mm"],
            trial["reinforcement"]["longitudinal_bar_diameter_mm"],
            row["cut"],
            (
                section["minimum_eccentricity_x_mm"],
                section["minimum_eccentricity_y_mm"],
            ),
        )
        result["compression"] = development
        if development["status"] != "BALANCED":
            return dict(result, status="HOLD", reasons=[development["reason"]])
        result["bar_mpa"] = development["bar_mpa"]
        result["development"] = (
            "PASS" if development["required_mm"] <= d.embed_mm else "FAIL"
        )
        minimum = min(development["corner_mpa"])
    assert contact.trial_corners_kpa is not None
    result["lateral"] = traction_screen(
        balance, minimum, min(contact.trial_corners_kpa), d.trial_friction
    )
    return dict(result, status="CHECKED" if balance["status"] == "BALANCED" else "HOLD")


def review_pad_connection_v1(
    column_capture: bytes,
    *,
    current_basis: _Record,
    expected_column_sha256: str,
    request: bytes,
    expected_request_sha256: str,
    mesh: bytes,
    expected_mesh_sha256: str,
    column_trial: bytes,
    expected_trial_sha256: str,
    detail: bytes,
    expected_detail_sha256: str,
    resistance: bytes | None = None,
    expected_resistance_sha256: str | None = None,
) -> _Record:
    """Recompute both sides from pinned sources. Never use an edited review as input.

    The assumed basal traction, full-compression section law and clear tie zone
    are separate trial checks. An optional pinned synthetic resistance basis
    limits the resulting verdict to the ordinary connection. No site approval.
    """
    digest = sha256(detail).hexdigest()
    result: _Record = {
        "schema_version": "pad-connection-review/v1",
        "status": "BLOCKED",
        "connection_status": "HOLD",
        "detail_sha256": digest,
        "cases": {},
        "issues": [],
    }
    try:
        if (resistance is None) != (expected_resistance_sha256 is None):
            raise ValueError("Supply the resistance evidence and its digest together.")
        if digest != expected_detail_sha256:
            raise ValueError("Connection differs from the pinned detail.")
        data = model_validate_json_or_error(_Detail, detail)
        pad = review_fixed_pad_v1(
            column_capture,
            current_basis=current_basis,
            expected_column_sha256=expected_column_sha256,
            request=request,
            expected_request_sha256=expected_request_sha256,
            mesh=mesh,
            expected_mesh_sha256=expected_mesh_sha256,
        )
        stack = review_column_stack_trial_v1(
            column_capture,
            current_basis=current_basis,
            expected_sha256=expected_column_sha256,
            trial=column_trial,
            expected_trial_sha256=expected_trial_sha256,
        )
        if pad["status"] != "REVIEWED" or stack["status"] != "REVIEWED":
            result["issues"] = pad["issues"] + stack["issues"]
            return result
        p = _bind(pad, stack, data)
        leg = stack["members"][data.column_id]
        trial = stack["trial"]
        bases = {row["case_id"]: row for row in leg["rows"] if row["end"] == "i"}
        if bases.keys() != pad["transfer"]["cases"].keys():
            raise ValueError("Incomplete base case inventory.")
        layout = continuation_detail(
            p,
            trial["bar_centres_xy_mm"],
            pad["mesh"]["column_diameter_mm"],
            pad["detailing"],
            embed_mm=data.embed_mm,
            clear_height_mm=data.clear_height_mm,
            mesh_gap_mm=data.placement_gap_mm,
            reinforcement=trial["reinforcement"],
            first_hoop_mm=data.first_hoop_mm,
        )
        rows = {
            k: _case(p, trial, data, base, bases[k])
            for k, base in pad["transfer"]["cases"].items()
        }
    except InputContractError as exc:
        result["issues"] = [i.to_dict() for i in exc.issues]
    except (ValueError, StructuralLibError) as exc:
        result["issues"] = [{"code": "CONNECTION.BLOCKED", "message": str(exc)}]
    else:
        failures = pad["failed"] + layout["failed"]
        if stack["cage"]["status"] == "FAIL":
            failures.append("COLUMN_CAGE")
        failures.extend(
            name + "." + field
            for name, r in rows.items()
            for field in ("punching", "development", "column_strength", "column_shear")
            if r.get(field) == "FAIL"
        )
        failures.extend(
            name + ".lateral_trial"
            for name, row in rows.items()
            if row.get("lateral", {}).get("status") == "FAIL"
        )
        if leg["trial_status"] == "FAIL":
            failures.append("COLUMN_TRIAL")
        cases = [r for r in rows.values() if r["use"] == "ultimate"]
        result.update(
            status="REVIEWED",
            cases=rows,
            detail=data.model_dump(),
            layout=layout,
            failed=failures,
            dimensions=pad["transfer"]["foundation"],
            mesh=pad["mesh"],
            basis=stack["basis"],
            request_sha256=pad["transfer"]["request_sha256"],
            cage=stack["cage"]["status"],
            stability=leg["stability_basis"],
            column_trial=leg["trial_status"],
            demand_development=(
                "FAIL"
                if layout["failed"]
                or stack["cage"]["status"] == "FAIL"
                or any(r.get("development") == "FAIL" for r in cases)
                else (
                    "PASS"
                    if cases
                    and all(r["status"] == "CHECKED" for r in rows.values())
                    and leg["stability_basis"] == "BRACED_SHORT_TRIAL"
                    and leg["trial_status"] == "PASS"
                    and all(r.get("development") == "PASS" for r in cases)
                    and stack["cage"]["status"] == "PASS"
                    else "HOLD"
                )
            ),
            source_ids=pad["source_ids"],
            clauses=["26.2.1", "26.2.2.2", "26.5.3", "31.3.3", "31.6", "34.4", "38.1"],
            limits=[
                "Compression demand only. Full-stress development remains separate.",
                "Uniform basal shear is a free-body hypothesis. Joint shear resistance, site friction and sliding remain unverified.",
                "First-order column trial. Actual restraint, confinement, construction joints and seismic detailing remain open.",
            ],
        )
        if resistance is not None:
            try:
                apply_resistance(
                    p, result, pad, stack, bases, resistance, expected_resistance_sha256
                )
            except InputContractError as exc:
                result.update(
                    status="BLOCKED", issues=[i.to_dict() for i in exc.issues]
                )
            except (ValueError, StructuralLibError) as exc:
                result.update(
                    status="BLOCKED",
                    issues=[
                        {"code": "CONNECTION.RESISTANCE_BLOCKED", "message": str(exc)}
                    ],
                )
    return result
