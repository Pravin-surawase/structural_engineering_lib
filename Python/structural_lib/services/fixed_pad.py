# SPDX-License-Identifier: MIT
"""Review a specified pad mesh on the signed, pinned single-support transfer."""

from __future__ import annotations

from hashlib import sha256
from typing import Any, Literal

from pydantic import Field

from structural_lib.codes.is456.footing.contact import PadContact
from structural_lib.codes.is456.footing.fixed_pad import (
    FixedPadSection,
    check_fixed_mesh,
    check_fixed_pad,
    interface_pressures,
    straight_transfer_trial,
)
from structural_lib.core.errors import InputContractError, StructuralLibError
from structural_lib.core.source_identity import (
    AMENDMENT_6_SOURCE_ID,
    IS456_CONSOLIDATED_SOURCE_ID,
)

from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error
from .contracts.frame_actions import _Digest
from .pad_transfer import review_pad_transfer_v1

_Record = dict[str, Any]


class _Mesh(StrictPublicModel):
    schema_version: Literal["fixed-pad-mesh/v1"]
    request_sha256: _Digest
    unit_id: Identifier
    revision: Identifier
    column_revision: Identifier
    column_count: int = Field(gt=0, le=1000)
    column_diameter_mm: float = Field(gt=0, le=36)
    common_fck_mpa: float
    common_fy_mpa: float
    layout: Literal["CENTRED_FULL_LENGTH_DEFORMED_X_BELOW_Y"]
    clear_cover_mm: float = Field(gt=0, le=1000)
    diameter_mm: float = Field(gt=0, le=50)
    pitch_mm: float = Field(gt=0, le=1000)


def review_fixed_pad_v1(
    column_capture: bytes,
    *,
    current_basis: _Record,
    expected_column_sha256: str,
    request: bytes,
    expected_request_sha256: str,
    mesh: bytes,
    expected_mesh_sha256: str,
) -> _Record:
    """Check a centred square pad with equal-grade column, pad and straight mesh.

    Reconcile the current evidence first. Service, strength, construction and
    synthetic dowel screens stay separate. This service never resizes the pad.
    """
    source = review_pad_transfer_v1(
        column_capture,
        current_basis=current_basis,
        expected_column_sha256=expected_column_sha256,
        request=request,
        expected_request_sha256=expected_request_sha256,
    )
    digest = sha256(mesh).hexdigest()
    result: _Record = {
        "schema_version": "fixed-pad-review/v1",
        "status": "BLOCKED",
        "foundation_status": "HOLD",
        "mesh_sha256": digest,
        "transfer": source,
        "cases": {},
        "issues": source["issues"],
    }
    if source["status"] != "REVIEWED":
        return result
    try:
        if digest != expected_mesh_sha256:
            raise ValueError("Mesh differs from the retained design revision.")
        data = model_validate_json_or_error(_Mesh, mesh)
        f = source["foundation"]
        if (
            (data.unit_id, data.revision, data.request_sha256)
            != (f["unit_id"], f["revision"], source["request_sha256"])
            or f["x_mm"] != f["y_mm"]
            or f["underside_mm"][:2] != source["joint_mm"][:2]
        ):
            raise ValueError("Require the bound mesh and a centred square fixed pad.")
        p = FixedPadSection(
            f["x_mm"],
            f["thickness_mm"],
            f["column_x_mm"],
            f["column_y_mm"],
            data.common_fck_mpa,
            data.common_fy_mpa,
            data.clear_cover_mm,
            data.diameter_mm,
            data.pitch_mm,
        )
        rows = {}
        failures = [
            name + ".service"
            for name, r in source["cases"].items()
            if r["service_screen"]["status"] == "FAIL"
        ]
        for name, r in source["cases"].items():
            if r["design_use"] != "ultimate":
                continue
            contact = PadContact(**r["transfer"])
            if r["method"] == "HOLD":
                strength = {"status": "HOLD", "reasons": r["holds"]}
            else:
                strength = check_fixed_pad(p, contact)
            if strength["status"] == "FAIL":
                failures.extend(name + "." + item for item in strength["failed"])
            bearing = interface_pressures(p, contact)
            if bearing["axial_screen"] == "FAIL":
                failures.append(name + ".axial_bearing")
            rows[name] = {
                "method": r["method"],
                "reaction_id": r["reaction"]["row_id"],
                "column_row_id": r["column_row_id"],
                "strength": strength,
                "interface": bearing,
                "lateral_resistance": r["lateral_resistance"],
            }
        detail = check_fixed_mesh(p)
        failures.extend("mesh." + item for item in detail["failed"])
        trial = straight_transfer_trial(
            p, bar_count=data.column_count, diameter_mm=data.column_diameter_mm
        )
    except InputContractError as exc:
        result["issues"] = [i.to_dict() for i in exc.issues]
    except (ValueError, StructuralLibError) as exc:
        result["issues"] = [{"code": "PAD.STRUCTURE_BLOCKED", "message": str(exc)}]
    else:
        result.update(
            status="REVIEWED",
            cases=rows,
            failed=failures,
            mesh=data.model_dump(),
            detailing=detail,
            straight_dowel_trial=trial,
            source_ids=[IS456_CONSOLIDATED_SOURCE_ID, AMENDMENT_6_SOURCE_ID],
            clauses=[
                "34.2.3",
                "34.2.4",
                "34.3",
                "38.1",
                "40.2 Table 19",
                "31.3.3",
                "31.6",
                "34.4",
                "26.2",
                "26.5.2.1",
            ],
            limitations=[
                "Strip demands are full-width averages. Table 19 counts straight mesh continuing at least d beyond the cut to nominal cover. No at-support exception.",
                "Eccentric punching uses only normal pressure moments outside d/2. Connection moment and lateral transfer need verification.",
                "No approved dowel, splice, anchorage, confinement, exposure or constructability evidence.",
                "Settlement, stability, ground capacity and complete design combinations remain open.",
            ],
        )
    return result
