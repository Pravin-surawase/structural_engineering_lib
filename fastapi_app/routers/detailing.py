"""
Beam Detailing Router.

Endpoints for reinforcement detailing calculations.
"""

import logging
import math
from typing import Protocol

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from fastapi_app.error_utils import sanitize_error, sanitize_error_string
from fastapi_app.models.response import APIResponse, error_response, success_response
from fastapi_app.models.beam import (
    BarAreasResponse,
    BeamDetailingRequest,
    BeamDetailingResponse,
    BarArrangement,
    StirrupArrangement,
)
from fastapi_app.models.compliance import (
    AnchorageCheckRequest,
    AnchorageCheckResponse,
)
from fastapi_app.models.metadata import DevelopmentLengthResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/detailing",
    tags=["detailing"],
)


# =============================================================================
# Detailing Endpoints
# =============================================================================


class _SelectedBarArrangement(Protocol):
    """Fields read from the detailing service, with diameter and spacing in mm."""

    count: int
    diameter: float
    layers: int
    spacing: float


def _project_bar_layers(selection: _SelectedBarArrangement) -> list[BarArrangement]:
    """Project the selected bars without changing the diameter or total count."""
    full_layer_count = (selection.count + selection.layers - 1) // selection.layers
    bar_area = math.pi * selection.diameter**2 / 4
    remaining = selection.count
    layers = []
    for layer in range(1, selection.layers + 1):
        count = min(full_layer_count, remaining)
        layers.append(
            BarArrangement(
                layer=layer,
                bar_count=count,
                bar_diameter=int(selection.diameter),
                area_provided=count * bar_area,
                spacing=selection.spacing - selection.diameter if count > 1 else 0.0,
            )
        )
        remaining -= count
    return layers


@router.post(
    "/beam",
    response_model=APIResponse[BeamDetailingResponse],
    summary="Detail Beam Reinforcement",
    description="Generate reinforcement detailing for a beam section.",
)
async def detail_beam(request: BeamDetailingRequest):
    """
    Return the selected start-section reinforcement and straight development lengths.
    """
    try:
        from structural_lib.services.api import (
            calculate_development_length_unrounded,
            detail_beam_is456,
        )

        # Default span if not provided
        span = (
            request.span_length if request.span_length else request.depth * 12
        )  # L/d = 12 typical

        result = detail_beam_is456(
            units="IS456",
            beam_id="BEAM-1",
            story="1F",
            b_mm=request.width,
            D_mm=request.depth,
            span_mm=span,
            cover_mm=request.clear_cover,
            fck_nmm2=request.fck,
            fy_nmm2=request.fy,
            ast_start_mm2=request.ast_required,
            ast_mid_mm2=request.ast_required * 0.7,  # Approximate mid-span steel
            ast_end_mm2=request.ast_required,
            asc_start_mm2=request.asc_required,
            asc_mid_mm2=0.0,
            asc_end_mm2=request.asc_required,
            stirrup_dia_mm=8.0,
            stirrup_spacing_start_mm=100.0 if request.asv_required > 0 else 150.0,
            stirrup_spacing_mid_mm=150.0,
            stirrup_spacing_end_mm=100.0 if request.asv_required > 0 else 150.0,
            is_seismic=False,
            preferred_tension_bar_dia_mm=(
                request.preferred_bar_dia[0] if request.preferred_bar_dia else None
            ),
        )

        tension_start = result.bottom_bars[0]
        compression_start = result.top_bars[0]
        tension_bars = _project_bar_layers(tension_start)
        compression_bars = (
            _project_bar_layers(compression_start) if request.asc_required > 0 else []
        )

        link = result.stirrups[0]
        asv_per_mm = link.legs * math.pi * link.diameter**2 / (4 * link.spacing)
        stirrups = StirrupArrangement(
            diameter=int(link.diameter),
            legs=link.legs,
            spacing=link.spacing,
            area_per_meter=asv_per_mm * 1000,
        )

        ld_tension = calculate_development_length_unrounded(
            tension_start.diameter, request.fck, request.fy
        )
        ld_compression = (
            calculate_development_length_unrounded(
                compression_start.diameter, request.fck, request.fy, in_compression=True
            )
            if compression_bars
            else 0.0
        )

        warnings = [] if result.is_valid else [result.remarks]
        if max(len(tension_bars), len(compression_bars)) > request.max_layers:
            warnings.append("Selected start-section reinforcement exceeds max_layers.")
        if asv_per_mm + 1e-9 < request.asv_required:
            warnings.append("Selected links provide less than asv_required.")

        return success_response(
            BeamDetailingResponse(
                success=not warnings,
                message=(
                    "Detailing requires review."
                    if warnings
                    else f"Detailing complete: {len(tension_bars)} tension layer(s)"
                ),
                tension_bars=tension_bars,
                ast_provided=sum(bar.area_provided for bar in tension_bars),
                compression_bars=compression_bars,
                asc_provided=sum(bar.area_provided for bar in compression_bars),
                stirrups=stirrups,
                ld_tension=ld_tension,
                ld_compression=ld_compression,
                anchorage_length=ld_tension,
                curtailment_points=[],
                warnings=warnings,
            )
        )

    except ImportError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=error_response(sanitize_error(e, "beam detailing")),
        )
    except (ValueError, TypeError):
        logger.exception("Invalid input for beam detailing")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_response("Invalid input parameters"),
        )
    except (RuntimeError, KeyError, IndexError):
        logger.exception("Internal error in detail_beam")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response("Internal calculation error"),
        )


@router.get(
    "/bar-areas",
    response_model=APIResponse[BarAreasResponse],
    summary="Get Standard Bar Areas",
    description="Get cross-sectional areas for standard reinforcement bars.",
)
async def get_bar_areas():
    """
    Get standard reinforcement bar areas.

    Returns area in mm² for standard bar diameters per IS 1786.
    """
    import math

    diameters = [6, 8, 10, 12, 16, 20, 25, 28, 32, 36, 40]

    bar_areas = {}
    for d in diameters:
        area = math.pi * d * d / 4
        bar_areas[f"T{d}"] = {
            "diameter_mm": d,
            "area_mm2": round(area, 1),
            "weight_kg_per_m": round(area * 7850 / 1e6, 3),
        }

    return success_response(
        {
            "bars": bar_areas,
            "note": "T = HYSD bars (TMT/CTD), areas per IS 1786",
        }
    )


@router.get(
    "/development-length/{bar_diameter}",
    response_model=APIResponse[DevelopmentLengthResponse],
    summary="Calculate Development Length",
    description="Calculate development length for a specific bar diameter.",
)
async def calculate_development_length(
    bar_diameter: int,
    fck: float = 25.0,
    fy: float = 500.0,
    bar_type: str = "deformed",
):
    """
    Calculate development length for a bar.

    Per IS 456:2000 clause 26.2.1:
    Ld = φσs / (4τbd)

    Where:
    - φ = bar diameter
    - σs = stress in bar (0.87fy for design)
    - τbd = design bond stress (Table 26.2.1.1)
    """
    try:
        from structural_lib.services.api import calculate_development_length

        result = calculate_development_length(
            bar_diameter=bar_diameter,
            fck=fck,
            fy=fy,
            bar_type=bar_type,
        )

        return success_response(
            {
                "bar_diameter": bar_diameter,
                "fck": fck,
                "fy": fy,
                "bar_type": bar_type,
                "tau_bd": result.get("tau_bd", 0.0),
                "ld": result.get("ld", 0.0),
                "ld_in_diameters": (
                    result.get("ld", 0.0) / bar_diameter if bar_diameter > 0 else 0
                ),
                "clause": "IS 456:2000 Cl. 26.2.1",
            }
        )

    except ImportError:
        # Fallback calculation if structural_lib not available

        # Bond stress per IS 456 Table 26.2.1.1
        tau_bd_table = {
            15: 1.0,
            20: 1.2,
            25: 1.4,
            30: 1.5,
            35: 1.7,
            40: 1.9,
            45: 2.0,
            50: 2.2,
        }

        # Get tau_bd for nearest grade
        fck_rounded = min(50, max(15, 5 * round(fck / 5)))
        tau_bd = tau_bd_table.get(fck_rounded, 1.4)

        # Increase by 60% for deformed bars
        if bar_type == "deformed":
            tau_bd *= 1.6

        # Calculate Ld = φ × 0.87fy / (4τbd)
        sigma_s = 0.87 * fy
        ld = bar_diameter * sigma_s / (4 * tau_bd)

        return success_response(
            {
                "bar_diameter": bar_diameter,
                "fck": fck,
                "fy": fy,
                "bar_type": bar_type,
                "tau_bd": round(tau_bd, 2),
                "ld": round(ld, 0),
                "ld_in_diameters": (
                    round(ld / bar_diameter, 1) if bar_diameter > 0 else 0
                ),
                "clause": "IS 456:2000 Cl. 26.2.1 (fallback calculation)",
            }
        )


# =============================================================================
# Anchorage Check at Simple Support (IS 456 Cl 26.2.3.3)
# =============================================================================


@router.post(
    "/anchorage-check",
    response_model=APIResponse[AnchorageCheckResponse],
    summary="Anchorage Check at Simple Support (IS 456 Cl 26.2.3.3)",
    description=(
        "Check anchorage of bottom bars at simple supports per IS 456:2000 Cl 26.2.3.3. "
        "Verifies that development length is adequate beyond the face of support."
    ),
)
async def check_anchorage(
    request: AnchorageCheckRequest,
):
    """Check anchorage of bottom bars at simple supports per IS 456 Cl 26.2.3.3."""
    try:
        from structural_lib.services.api import check_anchorage_at_simple_support

        result = check_anchorage_at_simple_support(
            bar_dia_mm=request.bar_dia_mm,
            fck=request.fck,
            fy=request.fy,
            vu_kn=request.vu_kn,
            support_width_mm=request.support_width_mm,
            cover_mm=request.cover_mm,
            bar_type=request.bar_type,
            has_standard_bend=request.has_standard_bend,
        )

        return success_response(
            AnchorageCheckResponse(
                is_adequate=result.is_adequate,
                ld_required=result.ld_required,
                ld_available=result.ld_available,
                m1_enhancement=result.m1_enhancement,
                utilization=result.utilization,
                errors=[
                    sanitize_error_string(e, "anchorage check") for e in result.errors
                ],
                warnings=[
                    sanitize_error_string(w, "anchorage check") for w in result.warnings
                ],
            )
        )

    except ImportError as e:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content=error_response(sanitize_error(e, "anchorage check")),
        )
    except (ValueError, TypeError):
        logger.exception("Invalid input for anchorage check")
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=error_response("Invalid input parameters"),
        )
    except (RuntimeError, KeyError, IndexError):
        logger.exception("Internal error in check_anchorage")
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=error_response("Internal calculation error"),
        )
