# SPDX-License-Identifier: MIT
"""Reconcile concurrent joint-on-element actions for upright column segments."""

from __future__ import annotations

from hashlib import sha256
from typing import Any, Literal

from structural_lib.beam.semantics import semantic_hash
from structural_lib.core.analysis_snapshot import StationSide
from structural_lib.core.errors import InputContractError

from .contracts.frame_actions import FrameCapture, bound_capture, checked_pair

_CUT = ("vx_kn", "vy_kn", "p_kn", "mx_knm", "my_knm", "torsion_knm")


class _Capture(FrameCapture):
    schema_version: Literal["column-end-actions/v1"]
    member_loading: Literal["nodal_only"]


def _pair(
    data: FrameCapture, digest: str, case: str, member: str
) -> list[dict[str, Any]]:
    segment = data.members[member]
    length_mm = segment.j_mm[2] - segment.i_mm[2]
    raw = data.rows[case][member]
    row = checked_pair(data, case, member, downward_kn=0)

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
        data = bound_capture(_Capture, capture, current_basis, expected_sha256)
        for name, segment in data.members.items():
            if (
                segment.i_mm[:2] != segment.j_mm[:2]
                or segment.i_mm[2] >= segment.j_mm[2]
            ):
                raise ValueError(f"{name} must run vertically from i to j along +Z.")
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
