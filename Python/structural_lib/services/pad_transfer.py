# SPDX-License-Identifier: MIT
"""Bind a single fixed pad to its support, verified joint reactions and column cuts."""

from __future__ import annotations

import json
from dataclasses import asdict
from hashlib import sha256
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.codes.is456.footing._common import net_upward_pressure_nmm2
from structural_lib.codes.is456.footing.contact import transfer_to_pad
from structural_lib.core.analysis_contracts import JointReactionRowV1
from structural_lib.core.errors import InputContractError, ValidationError

from .column_end_actions import reconcile_column_end_actions_v1
from .contracts.beam_continuous import Identifier, Reference
from .contracts.common import StrictPublicModel, model_validate_json_or_error
from .contracts.frame_actions import _XYZ, _Basis, _Case, _Digest

_Record = dict[str, Any]
_Size = Annotated[float, Field(ge=1, le=100000)]
_CUT = ("vx_kn", "vy_kn", "p_kn", "mx_knm", "my_knm", "torsion_knm")
_CORNERS = ("-X -Y", "-X +Y", "+X -Y", "+X +Y")


class _Soil(StrictPublicModel):
    basis: Literal["gross_service_trial"]
    limit_kpa: float = Field(gt=0)
    reference: Reference


class _Pad(StrictPublicModel):
    unit_id: Identifier
    revision: Identifier
    kind: Literal["fixed_isolated_rectangular"]
    support_ids: list[Identifier] = Field(min_length=1, max_length=1)
    underside_mm: _XYZ
    x_mm: _Size
    y_mm: _Size
    thickness_mm: _Size
    column_x_mm: _Size
    column_y_mm: _Size
    density_kn_m3: float = Field(gt=0, le=100)
    soil: _Soil | None = None


class _Ownership(StrictPublicModel):
    at_support: Literal["column_only"]
    pad_weight: Literal["contact_only"]
    overburden: Literal["none", "uniform_at_contact_only"]
    overburden_kpa: float = Field(ge=0)
    gravity_factor: Identifier
    reference: Reference


class _Request(StrictPublicModel):
    schema_version: Literal["pad-transfer/v1"]
    basis: _Basis
    column_sha256: _Digest
    source: Reference
    convention: Literal["support_on_frame"]
    node_id: Identifier
    support_id: Identifier
    column_id: Identifier
    joint_mm: _XYZ
    cases: dict[Identifier, _Case] = Field(min_length=2)
    reactions: dict[Identifier, JointReactionRowV1]
    service_case: Identifier
    ultimate_case: Identifier
    ownership: _Ownership
    foundation: _Pad


def _digest(record: _Record) -> str:
    return sha256(
        json.dumps(
            record, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def _bind(request: _Request, stack: _Record) -> dict[str, _Record]:
    """Check the externally pinned support rows against an independent current column capture."""
    pad = request.foundation
    if (
        request.column_sha256 != stack["capture_sha256"]
        or stack["basis"] != request.basis.model_dump()
        or request.source != stack["source"]
    ):
        raise ValueError(
            "Reaction and column capture do not share the same model, analysis and load revision."
        )
    m = stack["members"].get(request.column_id)
    if (
        not m
        or m["i_node"] != request.node_id
        or m["i_mm"] != request.joint_mm
        or any(item["j_node"] == request.node_id for item in stack["members"].values())
        or pad.support_ids != [request.support_id]
        or len({pad.unit_id, request.support_id, request.node_id}) != 3
    ):
        raise ValueError(
            "Require one distinct base support, its lower column i end and one isolated pad."
        )
    if (
        abs(request.joint_mm[0] - pad.underside_mm[0]) + pad.column_x_mm / 2
        > pad.x_mm / 2
        or abs(request.joint_mm[1] - pad.underside_mm[1]) + pad.column_y_mm / 2
        > pad.y_mm / 2
    ):
        raise ValueError("Loaded column footprint falls outside the fixed pad.")
    if (request.ownership.overburden == "none") != (
        request.ownership.overburden_kpa == 0
    ):
        raise ValueError("Declare zero overburden or one uniform surface load.")
    cuts = {
        r["case_id"]: r
        for r in stack["rows"]
        if r["member_id"] == request.column_id and r["end"] == "i"
    }
    if (
        cuts.keys() != request.cases.keys()
        or request.reactions.keys() != cuts.keys()
        or request.service_case not in cuts
        or request.ultimate_case not in cuts
        or cuts[request.service_case]["design_use"] != "service"
        or cuts[request.ultimate_case]["design_use"] != "ultimate"
    ):
        raise ValueError(
            "Require every selected reaction and an explicit service and ultimate pair."
        )
    catalogue = _digest({k: v.model_dump() for k, v in request.cases.items()})
    ids = set()
    indices = set()
    for name, row in request.reactions.items():
        cut = cuts[name]
        if (
            row.row_sha256
            != _digest(row.model_dump(mode="json", exclude={"row_sha256"}))
            or row.model_identity_sha256 != request.basis.model_sha256
            or row.baseline_sha256 != request.basis.basis_sha256
            or row.catalogue_sha256 != catalogue
            or row.row_id in ids
            or row.source_row_index in indices
            or row.joint_id != request.node_id
            or row.object_name != request.node_id
            or row.element_name != request.support_id
            or row.coordinate_system != "GLOBAL_XYZ"
            or row.selection_id != name
            or row.output_case_name != name
            or row.step_type != "static"
            or row.step_number != cut["step"]
            or any(
                cut[k] != value for k, value in request.cases[name].model_dump().items()
            )
        ):
            raise ValueError(
                f"{name} stale reaction identity, source, axes, factors or step."
            )
        ids.add(row.row_id)
        indices.add(row.source_row_index)
        # The base is unloaded except for the one column. Its i-end cut has
        # the same orientation as the reaction on the frame, in kN and kN.m.
        reaction = (row.f1_kn, row.f2_kn, row.f3_kn, row.m1_knm, row.m2_knm, row.m3_knm)
        if any(
            (v == 0) != (cut["cut"][k] == 0)
            or v * cut["cut"][k] < 0
            or abs(v - cut["cut"][k]) > 1e-7
            for k, v in zip(_CUT, reaction, strict=True)
        ):
            raise ValueError(
                f"{name} signed base reaction differs from the lower column."
            )
        if request.cases[name].factors.get(request.ownership.gravity_factor, 0) <= 0:
            raise ValueError(
                f"{name} missing positive gravity factor for the foundation loads."
            )
    return cuts


def _case(data: _Request, name: str, cut: _Record) -> _Record:
    p = data.foundation
    selector = data.cases[name]
    g = selector.factors[data.ownership.gravity_factor]
    r = data.reactions[name]
    x, y, z = data.joint_mm
    cx, cy, cz = p.underside_mm
    contact = transfer_to_pad(
        reaction=(r.f1_kn, r.f2_kn, r.f3_kn, r.m1_knm, r.m2_knm, r.m3_knm),
        joint_mm=(x, y, z),
        underside_mm=(cx, cy, cz),
        x_mm=p.x_mm,
        y_mm=p.y_mm,
        thickness_mm=p.thickness_mm,
        density_kn_m3=p.density_kn_m3,
        overburden_kpa=data.ownership.overburden_kpa,
        gravity_factor=g,
    )
    values = contact.trial_corners_kpa
    holds = []
    if not contact.full_contact:
        holds.append("NO_FULL_CONTACT")
    if r.f3_kn <= 0:
        holds.append("NO_COLUMN_COMPRESSION")
    if r.m3_knm or contact.required_ground_resultant[5]:
        holds.append("TORSION_UNSUPPORTED")
    if p.soil is None:
        holds.append("NO_SOIL_BASIS")
    # Horizontal reactions require separate resistance checks even when
    # their lever-arm contribution leaves a positive normal pressure field.
    method = (
        "HOLD"
        if holds
        else "CONCENTRIC_FIXED_PAD" if contact.concentric else "ECCENTRIC_FULL_CONTACT"
    )
    screen: _Record = {
        "status": "NOT_APPLICABLE" if selector.design_use == "ultimate" else "HOLD"
    }
    if selector.design_use == "service" and p.soil and contact.full_contact and values:
        peak = max(values)
        screen = {
            "status": "PASS" if peak <= p.soil.limit_kpa else "FAIL",
            "maximum_kpa": peak,
            "limit_kpa": p.soil.limit_kpa,
            "governing_corners": [
                k
                for k, v in zip(_CORNERS, values, strict=True)
                if abs(v - peak) <= 1e-9
            ],
        }
    return dict(
        **selector.model_dump(),
        reaction=r.model_dump(mode="json"),
        column_row_id=cut["row_id"],
        column_i_cut=cut["cut"],
        gravity_factor=g,
        transfer={
            field: list(value) if isinstance(value, tuple) else value
            for field, value in asdict(contact).items()
        },
        method=method,
        holds=holds,
        service_screen=screen,
        lateral_resistance="HOLD" if r.f1_kn or r.f2_kn else "NOT_REQUESTED",
        structural_status="HOLD",
    )


def _pair(data: _Request, rows: _Record) -> _Record:
    """Only pass the original dimensions and distinct axial bases to the fixed-pad route."""
    service, ultimate = rows[data.service_case], rows[data.ultimate_case]
    result: _Record = {
        "service_case": data.service_case,
        "ultimate_case": data.ultimate_case,
        "service_row_id": service["reaction"]["row_id"],
        "ultimate_row_id": ultimate["reaction"]["row_id"],
        "status": "HOLD",
        "inputs": None,
    }
    if (
        service["method"] != "CONCENTRIC_FIXED_PAD"
        or ultimate["method"] != "CONCENTRIC_FIXED_PAD"
    ):
        return result
    if service["service_screen"]["status"] != "PASS":
        return result
    pad = data.foundation
    pu = data.reactions[data.ultimate_case].f3_kn
    # Use the maintained concentric kernel on ULS net force only. The
    # separately factored uniform body weights cancel in net structural q.
    q = 1000 * net_upward_pressure_nmm2(pu, pad.x_mm, pad.y_mm)
    result.update(
        status="ELIGIBLE",
        inputs={
            "x_mm": pad.x_mm,
            "y_mm": pad.y_mm,
            "thickness_mm": pad.thickness_mm,
            "column_x_mm": pad.column_x_mm,
            "column_y_mm": pad.column_y_mm,
            "service_gross_kn": service["transfer"]["required_ground_resultant"][2],
            "ultimate_net_kn": pu,
            "ultimate_net_kpa": q,
        },
    )
    return result


def review_pad_transfer_v1(
    column_capture: bytes,
    *,
    current_basis: _Record,
    expected_column_sha256: str,
    request: bytes,
    expected_request_sha256: str,
) -> _Record:
    """Trace reactions on one unloaded base node to a fixed, single-support pad.

    Supply independently retained digests and the current analysis identity.
    The pad and overburden are absent from the frame. Only uniform foundation
    loads at the plan centroid are admitted. A service comparison uses an
    explicitly declared gross trial limit. No foundation design is issued.
    """
    digest = sha256(request).hexdigest()
    result: _Record = {
        "schema_version": "pad-transfer-review/v1",
        "request_sha256": digest,
        "status": "BLOCKED",
        "foundation_status": "HOLD",
        "cases": {},
        "pair": None,
        "issues": [],
    }
    try:
        if digest != expected_request_sha256:
            raise ValueError(
                "Reaction or foundation differs from the independently pinned request."
            )
        data = model_validate_json_or_error(_Request, request)
        stack = reconcile_column_end_actions_v1(
            column_capture,
            current_basis=current_basis,
            expected_sha256=expected_column_sha256,
        )
        if stack["status"] != "RECONCILED":
            result["issues"] = stack["issues"]
            return result
        cuts = _bind(data, stack)
        rows = {name: _case(data, name, cuts[name]) for name in data.cases}
        pair = _pair(data, rows)
    except InputContractError as exc:
        result["issues"] = [e.to_dict() for e in exc.issues]
    except (ValueError, ValidationError) as exc:
        result["issues"] = [{"code": "PAD.TRANSFER_BLOCKED", "message": str(exc)}]
    else:
        checks = [
            r["service_screen"]["status"]
            for r in rows.values()
            if r["design_use"] == "service"
        ]
        screened = {
            key: row
            for key, row in rows.items()
            if "maximum_kpa" in row["service_screen"]
        }
        peak = max(
            (row["service_screen"]["maximum_kpa"] for row in screened.values()),
            default=0,
        )
        governing = [
            {
                "case_id": key,
                "row_id": row["reaction"]["row_id"],
                "corners": row["service_screen"]["governing_corners"],
                "maximum_kpa": row["service_screen"]["maximum_kpa"],
            }
            for key, row in screened.items()
            if abs(row["service_screen"]["maximum_kpa"] - peak) <= 1e-9
        ]
        result.update(
            status="REVIEWED",
            governing_service=governing,
            basis=data.basis.model_dump(),
            source=data.source,
            column_sha256=data.column_sha256,
            column_id=data.column_id,
            node_id=data.node_id,
            support_id=data.support_id,
            joint_mm=data.joint_mm,
            convention=data.convention,
            foundation=data.foundation.model_dump(),
            ownership=data.ownership.model_dump(),
            components=["Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"],
            corner_order=list(_CORNERS),
            cases=rows,
            pair=pair,
            service_screen=(
                "FAIL" if "FAIL" in checks else "HOLD" if "HOLD" in checks else "PASS"
            ),
            limitations=[
                "Normal pressure only. A nonpositive trial corner withholds full contact.",
                "Soil approval, settlement, lateral stability, strength, transfer reinforcement and detailing remain open.",
            ],
        )
    return result
