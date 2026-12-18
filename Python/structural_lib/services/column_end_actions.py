# SPDX-License-Identifier: MIT
"""Reconcile concurrent joint-on-element actions for upright column segments."""

from __future__ import annotations

from hashlib import sha256
from math import isfinite
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.beam.semantics import semantic_hash
from structural_lib.core.analysis_snapshot import StationSide
from structural_lib.core.errors import InputContractError

from .contracts.beam_continuous import Identifier, Reference
from .contracts.common import (
    StrictPublicModel,
    model_validate_json_or_error,
    model_validate_or_error,
)

_Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
_XYZ = Annotated[list[float], Field(min_length=3, max_length=3)]
_Pair = Annotated[list[float], Field(min_length=12, max_length=12)]
_CUT = ("vx_kn", "vy_kn", "p_kn", "mx_knm", "my_knm", "torsion_knm")
_SCALES: dict[tuple[str, ...], tuple[int, int]] = {
    ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"): (1, 1),
    ("Fx_N", "Fy_N", "Fz_N", "Mx_Nmm", "My_Nmm", "Mz_Nmm"): (1000, 1_000_000),
}


class _Basis(StrictPublicModel):
    model_id: Identifier
    model_revision: int = Field(ge=1)
    model_sha256: _Digest
    analysis_id: Identifier
    load_revision: Identifier
    basis_sha256: _Digest
    source_sha256: _Digest


class _Member(StrictPublicModel):
    element_id: Identifier
    i_node: Identifier
    j_node: Identifier
    i_mm: _XYZ
    j_mm: _XYZ


class _Case(StrictPublicModel):
    step: int = Field(ge=1)
    design_use: Literal["ultimate", "service"]
    factors: dict[Identifier, float] = Field(min_length=1)


class _Capture(StrictPublicModel):
    schema_version: Literal["column-end-actions/v1"]
    basis: _Basis
    source: Reference
    axes: Literal["right_handed_global_xyz"]
    action_basis: Literal["static_concurrent"]
    convention: Literal["joint_on_element_i_then_j"]
    member_loading: Literal["nodal_only"]
    components: list[Identifier]
    members: dict[Identifier, _Member] = Field(min_length=1)
    cases: dict[Identifier, _Case] = Field(min_length=1)
    rows: dict[Identifier, dict[Identifier, _Pair]]


def _validate_inventory(data: _Capture) -> None:
    if tuple(data.components) not in _SCALES:
        raise ValueError("Use global Fx,Fy,Fz,Mx,My,Mz in kN and kN.m or N and N.mm.")
    if data.cases.keys() != data.rows.keys() or any(
        values.keys() != data.members.keys() for values in data.rows.values()
    ):
        raise ValueError("Each declared case requires exactly one end pair per member.")
    nodes: dict[str, list[float]] = {}
    elements = set()
    for name, segment in data.members.items():
        if segment.element_id in elements:
            raise ValueError(f"{name} repeats an analysis element.")
        elements.add(segment.element_id)
        if segment.i_mm[:2] != segment.j_mm[:2] or segment.i_mm[2] >= segment.j_mm[2]:
            raise ValueError(f"{name} must run vertically from i to j along +Z.")
        for key, point in (
            (segment.i_node, segment.i_mm),
            (segment.j_node, segment.j_mm),
        ):
            if nodes.setdefault(key, point) != point:
                raise ValueError(f"Conflicting coordinates for joint {key}.")


def _pair(data: _Capture, digest: str, case: str, member: str) -> list[dict[str, Any]]:
    segment = data.members[member]
    length_mm = segment.j_mm[2] - segment.i_mm[2]
    raw = data.rows[case][member]
    force, moment = _SCALES[tuple(data.components)]
    row = [v / (force if index % 6 < 3 else moment) for index, v in enumerate(raw)]
    # About i, Mi + Mj + (0,0,L) cross Fj = 0 for a member with nodal loads only.
    # Use the original end actions here, before any change of cut face.
    length_m = length_mm / 1000
    residuals = [a + b for a, b in zip(row[:6], row[6:], strict=True)]
    residuals[3] -= length_m * row[7]
    residuals[4] += length_m * row[6]
    for component, residual in zip(_CUT, residuals, strict=True):
        if not isfinite(residual) or abs(residual) > 1e-7:
            raise ValueError(f"{case}/{member} fails {component} equilibrium about i.")

    ends = []
    for end, offset, side, sign in (
        ("i", 0, StationSide.AFTER, 1),
        ("j", 6, StationSide.BEFORE, -1),
    ):
        # Section x is global +X (right), y is +Y (top). Both cuts use
        # the action on the upper piece. Compression is positive.
        cut = {
            key: sign * value
            for key, value in zip(_CUT, row[offset : offset + 6], strict=True)
        }
        identity = {
            "capture_sha256": digest,
            "case_id": case,
            "member_id": member,
            "element_id": segment.element_id,
            "end": end,
            "node_id": segment.i_node if end == "i" else segment.j_node,
            "station_mm": 0.0 if end == "i" else length_mm,
            "station_side": side.value,
            **data.cases[case].model_dump(),
        }
        ends.append(
            {
                **identity,
                "row_id": semantic_hash("column_end_action", identity),
                "source": dict(
                    zip(data.components, raw[offset : offset + 6], strict=True)
                ),
                "cut": cut,
                "engineering_status": "NOT_EVALUATED",
            }
        )
    return ends


def reconcile_column_end_actions_v1(
    capture: bytes, *, current_basis: dict[str, Any], expected_sha256: str
) -> dict[str, Any]:
    """Validate a reviewed column-end capture before exposing any section cuts.

    Supply UTF-8 JSON and a separately retained capture hash and current basis.
    Each case/member maps to 12 global components, i then j, applied by the
    joints to a vertical member. Only concentric ends without member loads
    are supported. Member design and engineering approval remain open.
    """
    digest = sha256(capture).hexdigest()
    result: dict[str, Any] = {
        "schema_version": "column-end-review/v1",
        "capture_sha256": digest,
        "status": "BLOCKED",
        "engineering_status": "NOT_EVALUATED",
        "member_status": "HOLD",
        "rows": [],
        "issues": [],
    }
    try:
        if digest != expected_sha256:
            raise ValueError(
                "The capture differs from the independently retained SHA-256."
            )
        current = model_validate_or_error(_Basis, current_basis)
        data = model_validate_json_or_error(_Capture, capture)
        if current != data.basis:
            raise ValueError("Stale model, analysis, load revision or source.")
        _validate_inventory(data)
        ends = [
            end
            for case in data.cases
            for member in data.members
            for end in _pair(data, digest, case, member)
        ]
    except InputContractError as exc:
        result["issues"] = [item.to_dict() for item in exc.issues]
    except ValueError as exc:
        result["issues"] = [{"code": "COLUMN.END_ACTIONS_BLOCKED", "message": str(exc)}]
    else:
        result.update(
            status="RECONCILED",
            basis=data.basis.model_dump(),
            source=data.source,
            axes=data.axes,
            convention=data.convention,
            action_basis=data.action_basis,
            member_loading=data.member_loading,
            members={
                name: member.model_dump() for name, member in data.members.items()
            },
            cut_convention="upper_piece_xyz_compression_positive",
            rows=ends,
        )
    return result
