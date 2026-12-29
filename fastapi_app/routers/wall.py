"""FastAPI transport for the bounded braced-wall service."""

from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

import structural_lib.services.wall_api as wall_api
from fastapi_app.error_utils import sanitize_error, sanitize_error_string
from fastapi_app.models.response import APIResponse, error_response, success_response
from fastapi_app.models.wall import BracedWallRequest, BracedWallResponse

router = APIRouter(prefix="/design/wall", tags=["wall"])


def _result_payload(result: wall_api.BracedWallDesignResult) -> dict[str, object]:
    steel = result.reinforcement
    return {
        "case_id": result.case_id,
        "status": result.status,
        "axial": {
            "rotation_restraint": result.axial.geometry.input.rotation_restraint,
            "wall_thickness_mm": result.axial.geometry.input.wall_thickness_mm,
            "height_effective_component_mm": result.axial.geometry.height_effective_component_mm,
            "lateral_effective_component_mm": result.axial.geometry.lateral_effective_component_mm,
            "effective_height_mm": result.axial.geometry.effective_height_mm,
            "effective_height_to_thickness_ratio": (
                result.axial.geometry.effective_height_to_thickness_ratio
            ),
            "minimum_eccentricity_mm": result.axial.minimum_eccentricity_mm,
            "design_eccentricity_mm": result.axial.design_eccentricity_mm,
            "additional_eccentricity_mm": result.axial.additional_eccentricity_mm,
            "effective_compression_thickness_mm": (
                result.axial.effective_compression_thickness_mm
            ),
            "axial_capacity_n_per_mm": result.axial.axial_capacity_n_per_mm,
            "axial_capacity_kn_per_m": result.axial.axial_capacity_kn_per_m,
            "total_axial_capacity_kn": result.axial.total_axial_capacity_kn,
            "axial_demand_n_per_mm": result.axial.axial_demand_n_per_mm,
            "axial_demand_kn_per_m": result.axial.axial_demand_kn_per_m,
            "utilization_ratio": result.axial.utilization_ratio,
            "status": result.axial.status,
            "source_refs": result.axial.source_refs,
            "load_generation_status": result.axial.load_generation_status,
        },
        "reinforcement": {
            "vertical": steel.vertical,
            "horizontal": steel.horizontal,
            "minimum_nominal_cover_mm": steel.minimum_nominal_cover_mm,
            "minimum_grid_thickness_mm": steel.minimum_grid_thickness_mm,
            "maximum_allowed_aggregate_size_mm": steel.maximum_allowed_aggregate_size_mm,
            "nominal_cover_mm": steel.input.nominal_cover_mm,
            "maximum_aggregate_size_mm": steel.input.maximum_aggregate_size_mm,
            "vertical_steel_not_required_for_compression": steel.input.vertical_steel_not_required_for_compression,
            "thickness_status": steel.thickness_status,
            "cover_status": steel.cover_status,
            "aggregate_status": steel.aggregate_status,
            "grid_status": steel.grid_status,
            "transverse_enclosure_required": steel.transverse_enclosure_required,
            "status": steel.status,
            "source_refs": steel.source_refs,
        },
        "supported_case": result.supported_case,
        "held_cases": result.held_cases,
        "provenance": result.provenance,
        "qualified_review_required": result.qualified_review_required,
        "complete_engineering_design_approved": (
            result.complete_engineering_design_approved
        ),
    }


@router.post(
    "/braced-axial",
    response_model=APIResponse[BracedWallResponse],
    summary="Check a bounded Clause 32 braced wall",
)
async def design_braced_wall(request: BracedWallRequest):
    """Validate transport inputs and delegate all calculation to the service."""
    try:
        result = wall_api.design_braced_wall_is456(
            wall_api.BracedWallDesignInput(**request.model_dump())
        )
        return success_response(jsonable_encoder(_result_payload(result)))
    except wall_api.WallContractError as exc:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=error_response(
                {
                    "code": "REQUEST_VALIDATION_ERROR",
                    "message": "Request validation failed",
                    "details": [
                        {
                            "type": "value_error",
                            "loc": ["body"],
                            "msg": sanitize_error_string(str(exc), "braced wall"),
                        }
                    ],
                }
            ),
        )
    except Exception as exc:  # pragma: no cover - defensive transport boundary
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response(
                {
                    "code": "INTERNAL_ERROR",
                    "message": sanitize_error(exc, "braced wall"),
                    "details": [],
                }
            ),
        )
