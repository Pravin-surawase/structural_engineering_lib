# SPDX-License-Identifier: MIT
"""Check a separately supplied column against one verified paired ETABS capture."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any, Literal

from pydantic import Field

from structural_lib.core.errors import CalculationError, InputContractError
from structural_lib.core.result_contract import EngineeringStatus

from .column_service_section import check_service_section
from .column_tied_member import (
    check_tied_rectangular_member,
    combined_column_status,
    resolve_tied_rectangular_layout,
)
from .contracts.beam_continuous import Identifier, Reference
from .contracts.column_member import (
    FourCornerColumnGeometryV1,
    RectangularColumnCageV1,
    TiedRectangularColumnInputV1,
)
from .contracts.column_section import ColumnServiceModuliV1, ColumnServiceSectionInputV1
from .contracts.common import (
    StrictPublicModel,
    model_validate_json_or_error,
    model_validate_or_error,
)
from .contracts.family_f1 import ColumnMaterialsV1
from .floor_etabs import Digest, EtabsRunBasisV1, issue
from .floor_review import review_floor_v1


class _Row(StrictPublicModel):
    row_id: Identifier
    load_case_id: Identifier
    object_station_mm: float = Field(ge=0)
    design_use: Literal["ultimate", "service", "sustained_service"]


class _Binding(StrictPublicModel):
    packet_sha256: Digest
    basis: EtabsRunBasisV1
    capture_id: Identifier
    member_id: Identifier
    object_id: Identifier
    analysis_element_id: Identifier
    axis_id: Identifier
    section_axes: Literal["Z_UP_X_RIGHT_Y_TOP"]
    rows: list[_Row] = Field(min_length=1)


class _Section(StrictPublicModel):
    geometry: FourCornerColumnGeometryV1
    materials: ColumnMaterialsV1
    reinforcement: RectangularColumnCageV1


class _Service(StrictPublicModel):
    moduli: ColumnServiceModuliV1
    concrete_linear_limit_nmm2: float = Field(gt=0)


class _Design(StrictPublicModel):
    schema_version: Literal["paired-column-design/v1"]
    design_revision: Identifier
    scope: Literal["SYNTHETIC_TRIAL_ONLY", "SUPPLIED_DESIGN"]
    source_reference: Reference
    binding: _Binding
    section: _Section
    service: _Service | None = None


def _bind(
    floor: dict[str, Any],
    design: _Design,
    member_id: str,
    current: EtabsRunBasisV1,
) -> list[dict[str, Any]]:
    """Resolve all rows before passing any demand to an engineering check."""
    binding = design.binding
    if floor["intake_status"] != "ACCEPTED" or floor["issues"]:
        raise ValueError("Paired floor intake is unresolved.")
    provenance = floor["provenance"]
    if current != binding.basis or current.model_dump() != provenance["current_basis"]:
        raise ValueError(
            "Current model or analysis basis differs from the design or packet."
        )
    artifacts = {item["role"]: item for item in floor["artifacts"]}
    if artifacts["manifest"]["sha256"] != binding.packet_sha256:
        raise ValueError("The design references a different packet.")
    if artifacts["column_table"]["capture_id"] != binding.capture_id:
        raise ValueError("The column capture differs from the design.")

    matches = [m for m in floor["members"] if m["member_id"] == member_id]
    if member_id != binding.member_id or len(matches) != 1:
        raise ValueError("Select the unique story and member named by the design.")
    member = matches[0]
    identity = member["source_identity"]
    geometry = member["geometry"]
    axes = geometry["local_axes"]
    if (
        member["member_kind"] != "column"
        or member["story"] != provenance["review_story"]
        or member["evaluation"].get("reason") != "COLUMN_INTAKE_ONLY"
        or geometry["section"] is not None
        or identity["object_id"] != binding.object_id
        or identity["analysis_element_id"] != binding.analysis_element_id
        or axes["axis_id"] != binding.axis_id
    ):
        raise ValueError(
            "Column identity, story, element, axes or section scope differs."
        )
    # A different local frame needs a separately verified section transformation.
    if (
        axes["e1"] != {"x": 0, "y": 0, "z": 1}
        or axes["e2"] != {"x": 1, "y": 0, "z": 0}
        or axes["e3"] != {"x": 0, "y": 1, "z": 0}
        or abs(
            geometry["j_mm"]["z"]
            - geometry["i_mm"]["z"]
            - design.section.geometry.unsupported_length_mm
        )
        > 1e-6
    ):
        raise ValueError(
            "This profile requires a full-height +Z column, +X right and +Y top."
        )

    # The importer's action row ID includes both stations, the physical CSV line,
    # model, capture, local frame, combination and all six signed components.
    # Design use is declared separately in the manifest, outside that ID.
    expected = {row.row_id: row for row in binding.rows}
    rows: list[dict[str, Any]] = member["signed_actions"]
    snapshot = provenance["paired_intake"]["outputs"]["normalized_snapshot"]
    original = {
        item["row_id"]: item
        for item in snapshot["rows"]
        if item["object_id"] == binding.object_id
    }
    if (
        len(expected) != len(binding.rows)
        or len(rows) != len(expected)
        or original.keys() != expected.keys()
        or snapshot["unit_basis"] != "mm_n_nmm"
    ):
        raise ValueError("The design must cover every source row exactly once.")
    for row in rows:
        ref = expected.pop(row["row_id"], None)
        if (
            ref is None
            or not original[row["row_id"]].items() <= row.items()
            or row["load_case_id"] != ref.load_case_id
            or row["object_station_mm"] != ref.object_station_mm
            or row["design_use"] != ref.design_use
            or row["concurrency"] != "static_concurrent"
            or row["member_id"] != member_id
            or row["object_id"] != binding.object_id
            or row["analysis_element_id"] != binding.analysis_element_id
            or row["axis_id"] != binding.axis_id
            or row["model_id"] != current.model_id
            or row["analysis_epoch_id"] != current.analysis_revision
            or row["result_epoch_id"] != binding.capture_id
        ):
            raise ValueError(
                "Signed row, combination, station, design use or source identity differs."
            )
    return rows


def _check(
    design: _Design, digest: str, story: str, row: dict[str, Any]
) -> dict[str, Any]:
    identity = {
        "family_id": "column",
        "member_id": design.binding.member_id,
        "story": story,
        "case_id": row["load_case_id"],
        "source_reference": f"design:{digest} | {row['source_row_id']}",
    }
    # CSI frame conventions for the admitted axes only. Compression is positive.
    p_kn = -row["p_n"] / 1000
    moments = {"mx_knm": row["m2_nmm"] / 1e6, "my_knm": -row["m3_nmm"] / 1e6}
    section = design.section
    if row["design_use"] == "ultimate":
        request = model_validate_or_error(
            TiedRectangularColumnInputV1,
            dict(
                identity=identity,
                **section.model_dump(),
                actions=dict(
                    pu_kn=p_kn, check_station_mm=row["object_station_mm"], **moments
                ),
            ),
        )
        return check_tied_rectangular_member(request).to_dict()

    if row["design_use"] != "service" or design.service is None:
        raise ValueError(
            "This row requires an applicable service model and explicit service inputs."
        )
    size = {"b_mm": section.geometry.b_mm, "D_mm": section.geometry.D_mm}
    layout = resolve_tied_rectangular_layout(**size, steel=section.reinforcement)
    service = model_validate_or_error(
        ColumnServiceSectionInputV1,
        dict(
            identity=identity,
            geometry=dict(shape="rectangular", **size),
            materials=section.materials,
            bars=[
                {
                    "bar_id": bar.bar_id,
                    "x_from_left_mm": bar.x_from_left_mm,
                    "y_from_top_mm": bar.y_from_top_mm,
                    "diameter_mm": bar.diameter_mm,
                    "row": "outer",
                }
                for bar in layout.bars
            ],
            actions=dict(p_kn=p_kn, **moments),
            **design.service.model_dump(),
        ),
    )
    return check_service_section(service).to_dict()


def review_paired_column_v1(
    path: Path | str,
    *,
    member_id: str,
    current_basis: dict[str, str],
    design_path: Path | str,
) -> dict[str, Any]:
    """Check a separate uniform tied column design against a fresh paired review.

    Supply the intended story/member and the current model and analysis identity
    from the caller's records. Only the importer supplies actions. The returned
    floor remains the original review. Column results cover declared stations
    only, with no shear, torsion, detailing schedule or whole-member approval.
    """
    floor = review_floor_v1(path, profile="etabs-paired", evaluate=True)
    column: dict[str, Any] = {
        "member_id": member_id,
        "binding_status": "BLOCKED",
        "checks_status": "NOT_EVALUATED",
        "member_status": "HOLD",
        "unassessed": ["V2", "V3", "T", "other stations", "member-wide detailing"],
        "rows": [],
        "issues": [],
        "max_strength_ratio": None,
    }
    review = {
        "schema_version": "paired-column-review/v1",
        "floor": floor,
        "column": column,
        "engineering_approval": floor["engineering_approval"],
        "review_status": floor["review_status"],
    }
    try:
        current = model_validate_or_error(EtabsRunBasisV1, current_basis)
        column["current_basis"] = current.model_dump()
        data = Path(design_path).read_bytes()
        digest = sha256(data).hexdigest()
        column["design_sha256"] = digest
        design = model_validate_json_or_error(_Design, data)
        column["design"] = design.model_dump(mode="json")
        rows = _bind(floor, design, member_id, current)
    except InputContractError as exc:
        column["issues"] = [item.to_dict() for item in exc.issues]
        return review
    except (OSError, ValueError) as exc:
        column["issues"] = [issue("COLUMN.BINDING_BLOCKED", "binding", str(exc))]
        return review

    column["binding_status"] = "BOUND"
    statuses = []
    for row in rows:
        try:
            result = _check(design, digest, floor["provenance"]["review_story"], row)
        except (InputContractError, CalculationError, ValueError) as exc:
            column["issues"].append(
                issue("COLUMN.ROW_HELD", row["source_row_id"], str(exc))
            )
            result = None
        status = (
            EngineeringStatus(result["envelope"]["engineering_status"])
            if result
            else EngineeringStatus.HOLD
        )
        statuses.append(status)
        column["rows"].append(
            {"source": row.copy(), "status": status.value, "result": result}
        )
        strength = result["calculation"].get("strength") if result else None
        ratio = strength.get("governing_ratio") if strength else None
        peak = column["max_strength_ratio"]
        if ratio is not None and (peak is None or ratio > peak["ratio"]):
            column["max_strength_ratio"] = {
                "ratio": ratio,
                "row_id": row["row_id"],
                "source_row_id": row["source_row_id"],
                "load_case_id": row["load_case_id"],
                "object_station_mm": row["object_station_mm"],
            }
    if not any(row["design_use"] == "ultimate" for row in rows):
        statuses.append(EngineeringStatus.HOLD)
        column["issues"].append(
            issue("COLUMN.NO_ULTIMATE", "rows", "No ultimate combination was supplied.")
        )
    column["checks_status"] = combined_column_status(*statuses).value
    if column["checks_status"] == "FAIL":
        column["member_status"] = "FAIL"
    return review
