"""
Export Router — BBS, DXF, and Report exports.

Endpoints return binary downloads (CSV, DXF, HTML, JSON, PDF)
using StreamingResponse for efficient delivery.
"""

import csv
import html as html_lib
import io
import json
import math
import re
from dataclasses import asdict
from typing import Annotated, Any, Optional

from fastapi import APIRouter, HTTPException, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fastapi_app.models.beam import BeamCrackWidthParams
from fastapi_app.workbench_beam import (
    WorkbenchBeamExportRequest,
    checked_layout_or,
    replay_checked_workbench,
)


def _download_response(*media_types: str) -> dict[int, dict[str, Any]]:
    return {
        200: {
            "description": "Download the generated export.",
            "headers": {
                "Content-Disposition": {
                    "description": "Attachment with the generated filename.",
                    "schema": {"type": "string"},
                }
            },
            "content": {
                media_type: {
                    "schema": (
                        {"type": "object", "additionalProperties": True}
                        if media_type == "application/json"
                        else {"type": "string", "format": "binary"}
                    )
                }
                for media_type in media_types
            },
        }
    }


def sanitize_filename(name: str) -> str:
    """Sanitize a string for safe use in Content-Disposition headers."""
    name = (
        name.replace("\r", "")
        .replace("\n", "")
        .replace('"', "")
        .replace(";", "")
        .replace("\0", "")
    )
    name = name.replace("..", "_")
    name = re.sub(r"[^A-Za-z0-9_\-\.]", "", name)
    name = name[:50]
    return name or "export"


router = APIRouter(
    prefix="/export",
    tags=["export"],
)


# =============================================================================
# Request Models
# =============================================================================


class ExportBeamRequest(BaseModel):
    """Legacy preview parameters for generating non-checked export artifacts.

    A request with ``checked_request`` and ``checked_layout_id`` instead uses
    the workbench replay contract and is the engineering export route.
    """

    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)

    beam_id: str = Field(
        default="BEAM-1", max_length=50, pattern=r"^[A-Za-z0-9_\-\.]{1,50}$"
    )
    width: float = Field(..., gt=0, description="Beam width in mm")
    depth: float = Field(..., gt=0, description="Beam depth in mm")
    span_length: float = Field(..., gt=0, description="Explicit beam span in mm")
    clear_cover: float = Field(
        default=40, ge=20, le=75, description="Clear cover in mm"
    )
    fck: float = Field(..., gt=0, description="Concrete grade N/mm²")
    fy: float = Field(..., gt=0, description="Steel grade N/mm²")
    ast_required: float = Field(..., gt=0, description="Required tension steel mm²")
    asc_required: float = Field(
        default=0, ge=0, description="Required compression steel mm²"
    )
    moment: float = Field(default=0, ge=0, description="Design moment kN·m")
    shear: float = Field(default=0, ge=0, description="Design shear kN")
    torsion: float = Field(default=0, ge=0, description="Design torsion kN m")
    include_serviceability: bool = False

    @model_validator(mode="after")
    def reject_unrepresentable_combined_result(self) -> "ExportBeamRequest":
        """BBS/DXF cannot yet preserve the combined governing contract."""
        if self.torsion > 0 or self.include_serviceability:
            raise ValueError(
                "EXPORT_SCOPE_HOLD: BBS/DXF do not represent torsion or "
                "serviceability governing results; use the canonical report export."
            )
        return self


class ExportReportRequest(BaseModel):
    """Design results for report generation."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    beam_id: str = Field(
        default="BEAM-1", max_length=50, pattern=r"^[A-Za-z0-9_\-\.]{1,50}$"
    )
    width: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    fck: float = Field(..., gt=0)
    fy: float = Field(..., gt=0)
    moment: float = Field(default=0, ge=0)
    shear: float = Field(default=0, ge=0)
    torsion: float = Field(default=0, ge=0)
    ast_required: float = Field(default=0, ge=0)
    ast_provided: float = Field(default=0, ge=0)
    utilization: float = Field(default=0, ge=0, le=2)
    exact_utilization: float | None = Field(
        default=None,
        ge=0,
        description="Unrounded governing utilization from the source calculation",
    )
    governing_check: str = Field(
        default="combined_compliance",
        min_length=1,
        description="Governing check name from the source calculation",
    )
    is_safe: bool = Field(default=True)
    effective_depth: float | None = Field(
        default=None,
        gt=0,
        description="Effective depth used by the source beam calculation (mm)",
    )
    clear_cover: float = Field(
        default=25,
        ge=20,
        le=75,
        description="Clear cover used by the source calculation (mm)",
    )
    stirrup_legs: int = Field(
        default=2,
        ge=2,
        le=6,
        strict=True,
        description="Effective vertical legs. Two required with torsion.",
    )
    fy_transverse_nmm2: float | None = Field(
        default=None,
        ge=250,
        le=500,
        description="Stirrup steel yield strength in N/mm². Defaults to fy.",
    )
    stirrup_dia_mm: float = Field(
        default=8,
        ge=6,
        le=16,
        description="Stirrup diameter used by the source calculation (mm)",
    )
    main_bar_dia_mm: float = Field(
        default=20,
        ge=8,
        le=36,
        description="Main bar diameter used by the source calculation (mm)",
    )
    include_serviceability: bool = False
    span_mm: float | None = Field(default=None, gt=0)
    support_condition: str = "simply_supported"
    crack_width_params: BeamCrackWidthParams | None = None
    calculation_identity: str = Field(
        min_length=64,
        max_length=64,
        pattern=r"^[0-9a-f]{64}$",
        description="Exact calculation identity from the current primary response",
    )
    format: str = Field(default="html", pattern="^(html|json|pdf)$")

    @model_validator(mode="after")
    def validate_combined_report_scope(self) -> "ExportReportRequest":
        if self.torsion > 0 and self.stirrup_legs != 2:
            raise ValueError("Torsion requires a two-legged closed stirrup")
        if self.torsion > 0 and (self.fck > 40 or self.fy > 500):
            raise ValueError(
                "TORSION_SCOPE_HOLD: report torsion is limited to fck <= 40 and fy <= 500."
            )
        if (
            self.crack_width_params is not None
            and "include_serviceability" not in self.model_fields_set
        ):
            raise ValueError(
                "Specify include_serviceability when supplying crack_width_params."
            )
        if self.include_serviceability and (
            self.span_mm is None or self.crack_width_params is None
        ):
            raise ValueError(
                "SERVICEABILITY_SCOPE_HOLD: span_mm and crack_width_params are required."
            )
        if self.format == "pdf" and (self.torsion > 0 or self.include_serviceability):
            raise ValueError(
                "EXPORT_SCOPE_HOLD: PDF does not yet render the complete torsion or "
                "serviceability result; use HTML or JSON."
            )
        return self


# =============================================================================
# Helper: Run detailing to get BeamDetailingResult
# =============================================================================


def _run_detailing(req: ExportBeamRequest):
    """Run detailing and return the raw library result."""
    try:
        from structural_lib.services.api import detail_beam_is456
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="structural_lib not available",
        )

    return detail_beam_is456(
        units="IS456",
        beam_id=req.beam_id,
        story="1F",
        b_mm=req.width,
        D_mm=req.depth,
        span_mm=req.span_length,
        cover_mm=req.clear_cover,
        fck_nmm2=req.fck,
        fy_nmm2=req.fy,
        ast_start_mm2=req.ast_required,
        ast_mid_mm2=req.ast_required * 0.7,
        ast_end_mm2=req.ast_required,
        asc_start_mm2=req.asc_required,
        asc_mid_mm2=0.0,
        asc_end_mm2=req.asc_required,
        stirrup_dia_mm=8.0,
        stirrup_spacing_start_mm=100.0,
        stirrup_spacing_mid_mm=150.0,
        stirrup_spacing_end_mm=100.0,
        is_seismic=False,
    )


# =============================================================================
# BBS Export
# =============================================================================


@router.post(
    "/bbs",
    summary="Export Bar Bending Schedule (CSV)",
    description=(
        "Generate a BBS CSV. checked_request plus checked_layout_id replays the "
        "authoritative checked cage; the legacy parameter shape is an unchecked preview."
    ),
    response_class=StreamingResponse,
    responses=_download_response("text/csv"),
)
async def export_bbs(
    request: Annotated[
        ExportBeamRequest | WorkbenchBeamExportRequest,
        checked_layout_or(ExportBeamRequest),
    ],
):
    """Generate and download a Bar Bending Schedule as CSV."""
    try:
        from structural_lib.services.bbs import (
            generate_bbs_from_detailing,
            generate_summary_table,
        )
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="BBS module not available",
        )

    if isinstance(request, WorkbenchBeamExportRequest):
        detailing = replay_checked_workbench(request).detailing.detailing
        evidence_headers = {
            "X-Checked-Layout-Id": request.checked_layout_id,
            "X-Export-Classification": "CHECKED_LAYOUT",
        }
    else:
        detailing = _run_detailing(request)
        evidence_headers = {"X-Export-Classification": "UNCHECKED_PREVIEW"}
    items = generate_bbs_from_detailing(detailing)

    # Build CSV in memory
    buf = io.StringIO()
    buf.write(
        "bar_mark,member_id,diameter_mm,shape,cut_length_mm,no_of_bars,total_weight_kg\n"
    )
    for item in items:
        buf.write(
            f"{item.bar_mark},{item.member_id},{item.diameter_mm},"
            f"{item.shape_code},{item.cut_length_mm},"
            f"{item.no_of_bars},{item.total_weight_kg:.2f}\n"
        )

    # Add summary
    buf.write("\n")
    summary = generate_summary_table(items, request.beam_id, "text")
    buf.write(summary)

    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="text/csv",
        headers={
            **evidence_headers,
            "Content-Disposition": f'attachment; filename="BBS_{sanitize_filename(request.beam_id)}.csv"',
        },
    )


# =============================================================================
# DXF Export
# =============================================================================


@router.post(
    "/dxf",
    summary="Export DXF Drawing",
    description=(
        "Generate a beam DXF. checked_request plus checked_layout_id replays the "
        "authoritative checked cage; the legacy parameter shape is an unchecked preview."
    ),
    response_class=StreamingResponse,
    responses=_download_response("application/octet-stream"),
)
async def export_dxf(
    request: Annotated[
        ExportBeamRequest | WorkbenchBeamExportRequest,
        checked_layout_or(ExportBeamRequest),
    ],
):
    """Generate and download a DXF drawing of the beam."""
    try:
        from structural_lib.services.dxf_export import quick_dxf_bytes
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="DXF export module not available",
        )

    if isinstance(request, WorkbenchBeamExportRequest):
        detailing = replay_checked_workbench(request).detailing.detailing
        evidence_headers = {
            "X-Checked-Layout-Id": request.checked_layout_id,
            "X-Export-Classification": "CHECKED_LAYOUT",
        }
        drawing_purpose = "CHECKED LAYOUT - REVIEW ONLY"
    else:
        detailing = _run_detailing(request)
        evidence_headers = {"X-Export-Classification": "UNCHECKED_PREVIEW"}
        drawing_purpose = "UNCHECKED PREVIEW - REVIEW ONLY"
    dxf_bytes = quick_dxf_bytes(
        detailing,
        include_title_block=True,
        project_name="Structural Engineering Library",
        review_notice=(drawing_purpose, "PROJECT APPROVAL: NONE RECORDED"),
    )

    return StreamingResponse(
        io.BytesIO(dxf_bytes),
        media_type="application/octet-stream",
        headers={
            **evidence_headers,
            "Content-Disposition": f'attachment; filename="{sanitize_filename(request.beam_id)}.dxf"',
        },
    )


# =============================================================================
# Report Export
# =============================================================================


@router.post(
    "/report",
    summary="Export Design Report",
    description="Generate a design report in HTML or JSON, or a PDF for a legacy request.",
    response_class=StreamingResponse,
    responses=_download_response("text/html", "application/json", "application/pdf"),
)
async def export_report(
    request: Annotated[
        ExportReportRequest | WorkbenchBeamExportRequest,
        checked_layout_or(ExportReportRequest),
    ],
):
    """Generate and download a design report."""
    if isinstance(request, WorkbenchBeamExportRequest):
        from structural_lib.services.calculation_report import (
            generate_calculation_report,
        )

        result = replay_checked_workbench(request)
        report = generate_calculation_report(
            result,
            beam_id=request.beam_id,
            story=result.identity.story,
            project_info={
                "project_name": "Imported beam workbench",
                "revision": request.checked_layout_id,
            },
        )
        as_json = request.format == "json"
        return StreamingResponse(
            io.StringIO(report.to_json() if as_json else report.to_html()),
            media_type="application/json" if as_json else "text/html",
            headers={
                "X-Checked-Layout-Id": request.checked_layout_id,
                "X-Export-Classification": "CHECKED_LAYOUT",
                "Content-Disposition": f'attachment; filename="Report_{sanitize_filename(request.beam_id)}.{request.format}"',
            },
        )
    try:
        from structural_lib.services.api import design_beam_is456
        from structural_lib.services.evidence import build_beam_evidence_envelope
        from structural_lib.services.report import (
            ReportData,
            export_html,
            export_json,
            export_pdf,
        )
    except ImportError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Report module not available",
        )

    effective_depth = request.effective_depth
    if effective_depth is None:
        effective_depth = (
            request.depth
            - request.clear_cover
            - request.stirrup_dia_mm
            - request.main_bar_dia_mm / 2
        )
    deflection_params = None
    crack_width_params = None
    if request.include_serviceability:
        deflection_params = {
            "span_mm": request.span_mm,
            "d_mm": effective_depth,
            "support_condition": request.support_condition,
        }
        if request.crack_width_params is not None:
            crack_width_params = request.crack_width_params.model_dump(
                exclude_none=True
            )

    from structural_lib.services.project_beam import EffectiveDepthBasisV1

    torsion_centres = (
        EffectiveDepthBasisV1(
            request.clear_cover,
            request.stirrup_dia_mm,
            request.main_bar_dia_mm,
        ).corner_bar_centres_mm(
            request.width,
            request.depth,
            compression_bar_diameter_mm=request.main_bar_dia_mm,
        )
        if request.torsion > 0
        else None
    )
    expected_depth = (
        request.depth
        - request.clear_cover
        - request.stirrup_dia_mm
        - request.main_bar_dia_mm / 2
    )
    if request.torsion > 0 and not math.isclose(effective_depth, expected_depth):
        raise HTTPException(
            status_code=422,
            detail="TORSION_SCOPE_HOLD: single-layer corner depths must agree",
        )

    # Re-run the exact supported calculation and require its identity to match
    # the current primary response.  Client safety/utilization claims are never
    # used as authority.
    design_result = design_beam_is456(
        units="IS456",
        case_id="CASE-1",
        mu_knm=request.moment,
        vu_kn=request.shear,
        b_mm=request.width,
        D_mm=request.depth,
        d_mm=effective_depth,
        fck_nmm2=request.fck,
        fy_nmm2=request.fy,
        fy_transverse_nmm2=request.fy_transverse_nmm2,
        stirrup_legs=request.stirrup_legs,
        d_dash_mm=request.clear_cover
        + request.stirrup_dia_mm
        + request.main_bar_dia_mm / 2,
        tu_knm=request.torsion,
        torsion_corner_bar_centres_mm=torsion_centres,
        cover_mm=request.clear_cover,
        stirrup_dia_mm=request.stirrup_dia_mm,
        deflection_params=deflection_params,
        crack_width_params=crack_width_params,
    )
    governing_utilization = design_result.governing_utilization
    evidence = build_beam_evidence_envelope(
        inputs=design_result.design_inputs,
        is_ok=design_result.is_ok,
        governing_utilization=governing_utilization,
        utilizations=design_result.utilizations,
    )
    if evidence["calculation_identity"] != request.calculation_identity:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "STALE_CALCULATION_IDENTITY: report inputs do not match the current "
                "primary beam response. Recalculate before exporting."
            ),
        )
    beam_geom = {
        "b_mm": request.width,
        "D_mm": request.depth,
        "d_mm": effective_depth,
        "fck_nmm2": request.fck,
        "fy_nmm2": request.fy,
    }
    factored_actions = {
        "case_id": design_result.case_id,
        "mu_knm": design_result.Mu_knm,
        "vu_kn": design_result.Vu_kn,
        "tu_knm": design_result.Tu_knm,
    }
    cases = [factored_actions]
    torsion_result = None
    combined_actions = None
    if design_result.torsion is not None:
        torsion = design_result.torsion
        combined_actions = {
            "mu_knm": design_result.Mu_knm,
            "vu_kn": design_result.Vu_kn,
            "tu_knm": design_result.Tu_knm,
            "me_knm": torsion.Me_knm,
            "ve_kn": torsion.Ve_kn,
        }
        torsion_result = {
            "source": "IS 456:2000",
            "is_safe": torsion.is_safe,
            "tau_ve_nmm2": torsion.tau_ve,
            "tau_c_nmm2": torsion.tau_c,
            "tau_c_max_nmm2": torsion.tau_c_max,
            "asv_torsion_mm2_per_mm": torsion.Asv_torsion,
            "asv_shear_mm2_per_mm": torsion.Asv_shear,
            "asv_total_mm2_per_mm": torsion.Asv_total,
            "stirrup_spacing_mm": torsion.stirrup_spacing,
            "al_torsion_mm2": torsion.Al_torsion,
            "me_opposite_knm": torsion.Me_opposite_knm,
            "ast_opposite_mm2": torsion.Ast_opposite_mm2,
            "requires_closed_stirrups": torsion.requires_closed_stirrups,
            "errors": [error.to_dict() for error in torsion.errors],
            "clause_refs": torsion.clause_refs,
        }

    deflection_result = None
    if design_result.deflection is not None:
        deflection_result = {
            "is_ok": design_result.deflection.is_ok,
            "computed": design_result.deflection.computed,
            "remarks": design_result.deflection.remarks,
        }
    crack_result = None
    if design_result.crack_width is not None:
        crack_result = {
            "is_ok": design_result.crack_width.is_ok,
            "computed": design_result.crack_width.computed,
            "remarks": design_result.crack_width.remarks,
        }

    projected = design_result.to_dict()
    markers = projected.get("unavailable_utilizations", {})
    results = {
        "unavailable_utilizations": markers,
        "cases": [
            {
                **factored_actions,
                "utilization": projected["governing_utilization"],
                "utilizations": projected["utilizations"],
                **({"unavailable_utilizations": markers} if markers else {}),
                "failed_checks": design_result.failed_checks,
                "is_ok": design_result.is_ok,
            }
        ],
        "summary": {
            "status": evidence["status"],
            "load_basis": "User-supplied factored actions",
            "ast_required_mm2": design_result.flexure.Ast_required,
            "asc_required_mm2": design_result.flexure.Asc_required,
            "stirrups": (
                asdict(design_result.shear.stirrups)
                if design_result.shear.stirrups
                else None
            ),
            "combined_stirrup_demand_mm2_per_mm": (
                torsion_result["asv_total_mm2_per_mm"]
                if torsion_result is not None
                else None
            ),
            "combined_actions": combined_actions,
            "torsion": torsion_result,
            "deflection_check": deflection_result,
            "crack_width_check": crack_result,
        },
    }
    report_data = ReportData(
        job_id=request.beam_id,
        code="IS456",
        units="IS456",
        beam=beam_geom,
        cases=cases,
        results=results,
        is_ok=design_result.is_ok,
        governing_case_id=design_result.case_id,
        governing_utilization=projected["governing_utilization"],
        result_envelope=design_result.result_envelope,
        evidence=evidence,
    )

    if request.format == "pdf":
        try:
            pdf_bytes = export_pdf(report_data)
        except (ImportError, OSError):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="PDF export requires weasyprint. Install with: pip install weasyprint>=60.0",
            )
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": f'attachment; filename="Report_{sanitize_filename(request.beam_id)}.pdf"'
            },
        )
    elif request.format == "html":
        content = export_html(report_data)
        appendix = (
            '<section class="section"><h2>Canonical Combined Beam Result</h2><pre>'
            + html_lib.escape(json.dumps(results["summary"], indent=2, sort_keys=True))
            + "</pre></section>"
        )
        content = content.replace("</body>", f"{appendix}</body>")
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type="text/html",
            headers={
                "Content-Disposition": f'attachment; filename="Report_{sanitize_filename(request.beam_id)}.html"'
            },
        )
    else:
        content = export_json(report_data)
        return StreamingResponse(
            io.BytesIO(content.encode("utf-8")),
            media_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="Report_{sanitize_filename(request.beam_id)}.json"'
            },
        )


# =============================================================================
# Building / Batch Export
# =============================================================================


class BatchBeamRow(BaseModel):
    """One beam in a building-level export."""

    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)

    beam_id: str = Field(
        default="BEAM-1", max_length=50, pattern=r"^[A-Za-z0-9_\-\.]{1,50}$"
    )
    story: str = Field(default="", max_length=200)
    width: float = Field(..., gt=0)
    depth: float = Field(..., gt=0)
    span_length: float = Field(default=0, ge=0)
    fck: float = Field(default=25, gt=0)
    fy: float = Field(default=500, gt=0)
    moment: float = Field(default=0, ge=0)
    shear: float = Field(default=0, ge=0)
    ast_required: float = Field(default=0, ge=0)
    ast_provided: float = Field(default=0, ge=0)
    asc_required: float = Field(default=0, ge=0)
    bar_count: Optional[int] = None
    bar_diameter: Optional[float] = None
    stirrup_diameter: Optional[float] = None
    stirrup_spacing: Optional[float] = None
    utilization: float | None = Field(default=None, ge=0)
    is_safe: bool | None = None
    status: str = "pending"

    def disposition(self, *, checked: bool) -> str:
        """Only a successfully replayed member contributes to the pass count."""
        if checked:
            return "Pass"
        state = self.status.strip().upper()
        if state in {"STALE", "HOLD", "ERROR", "NOT_EVALUATED", "BLOCKED"}:
            return state
        if (
            self.is_safe is False
            or state in {"FAILED", "FAIL", "UNSAFE"}
            or (self.utilization is not None and self.utilization > 1)
        ):
            return "Fail"
        return "Pending" if state == "PENDING" else "Unverified"


class BatchExportRequest(BaseModel):
    """Request for building-level export."""

    model_config = ConfigDict(extra="forbid")

    project_name: str = Field(default="Building Project", max_length=200)
    beams: list[BatchBeamRow]
    format: str = Field(default="html", pattern="^(html|pdf|csv)$")

    @model_validator(mode="before")
    @classmethod
    def reject_checked_payload(cls, value: object) -> object:
        if isinstance(value, dict) and "checked_beams" in value:
            raise ValueError("Checked project exports must use only checked_beams.")
        return value


class WorkbenchBatchExportRequest(BaseModel):
    """Project report bound to the exact layouts retained by the workbench."""

    model_config = ConfigDict(strict=True, extra="forbid")
    project_name: str = Field(default="Building Project", max_length=200)
    checked_beams: list[WorkbenchBeamExportRequest] = Field(min_length=1)
    format: str = Field(default="html", pattern="^(html|pdf|csv)$")


def _checked_summary_row(checked: WorkbenchBeamExportRequest) -> BatchBeamRow:
    result = replay_checked_workbench(checked)
    layout = result.detailing.detailing
    request = result.request
    calculation = result.design.calculation
    mid = (
        layout.top_bars
        if request.actions.primary_tension_face == "TOP"
        else layout.bottom_bars
    )[1]
    ties = layout.stirrups[1]
    # The checked request already validated member identity and physical fields.
    return BatchBeamRow.model_construct(
        beam_id=request.identity.member_id,
        story=request.identity.story,
        width=layout.b,
        depth=layout.D,
        span_length=layout.span,
        fck=request.materials.fck_nmm2,
        fy=request.materials.fy_nmm2,
        moment=abs(request.actions.mu_knm),
        shear=abs(request.actions.vu_kn),
        ast_required=calculation.flexure.Ast_required,
        ast_provided=mid.area_provided,
        asc_required=calculation.flexure.Asc_required,
        bar_count=mid.count,
        bar_diameter=mid.diameter,
        stirrup_diameter=ties.diameter,
        stirrup_spacing=ties.spacing,
        utilization=calculation.governing_utilization,
        is_safe=True,
        status="PASS",
    )


@router.post(
    "/building-summary",
    summary="Export Building Summary Report",
    description="Generate a summary report for all beams in a building (HTML, PDF, or CSV).",
    response_class=StreamingResponse,
    responses=_download_response("text/csv", "text/html", "application/pdf"),
)
async def export_building_summary(
    request: WorkbenchBatchExportRequest | BatchExportRequest,
):
    """Generate and download a building-level summary report."""

    checked_ids: dict[str, str] = {}
    if isinstance(request, WorkbenchBatchExportRequest):
        checked_ids = {
            item.beam_id: item.checked_layout_id for item in request.checked_beams
        }
        if len(checked_ids) != len(request.checked_beams):
            raise HTTPException(
                422, detail="Checked project members require distinct identities."
            )
        beams = [_checked_summary_row(item) for item in request.checked_beams]
    else:
        beams = request.beams
    if not beams:
        raise HTTPException(400, detail="No beams provided")

    # Aggregate stats
    stories = sorted(set(b.story for b in beams if b.story))
    checked = bool(checked_ids)
    states = [b.disposition(checked=checked) for b in beams]
    passed = states.count("Pass")
    failed = states.count("Fail")
    unresolved = len(beams) - passed - failed
    basis = (
        "Checked layout - review only"
        if checked
        else "Unchecked preview - no verified passes"
    )
    total_ast = sum(b.ast_provided for b in beams)
    volume = (
        f"{sum(b.width*b.depth*b.span_length for b in beams)/1e9:.1f}"
        if all(b.span_length > 0 for b in beams)
        else "Unavailable"
    )

    # Per-story breakdown
    story_data: dict[str, dict] = {}
    for b, decision in zip(beams, states, strict=True):
        key = b.story or "Unknown"
        if key not in story_data:
            story_data[key] = {
                "beams": 0,
                "pass": 0,  # nosec B105 - result-count field, not a credential
                "fail": 0,
                "pending": 0,
                "ast_total": 0.0,
                "max_util": 0.0,
            }
        sd = story_data[key]
        sd["beams"] += 1
        if decision == "Pass":
            sd["pass"] += 1
        elif decision == "Fail":
            sd["fail"] += 1
        else:
            sd["pending"] += 1
        sd["ast_total"] += b.ast_provided
        sd["max_util"] = (
            max(sd["max_util"], b.utilization)
            if b.utilization is not None and sd["max_util"] is not None
            else None
        )

    if request.format == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        header = "beam_id,story,b_mm,D_mm,span_mm,Mu_kNm,Vu_kN,fck,fy,ast_required,ast_provided,bars,stirrup,utilization,status"
        columns = (
            ["strength_status", "layout_status", "checked_layout_id"]
            if checked_ids
            else []
        )
        writer.writerow([*header.split(","), *columns])
        for b, sts in zip(beams, states, strict=True):
            bars = (
                f"{b.bar_count}-T{b.bar_diameter}"
                if b.bar_count and b.bar_diameter
                else "-"
            )
            stirrup = (
                f"{b.stirrup_diameter}@{b.stirrup_spacing}"
                if b.stirrup_diameter and b.stirrup_spacing
                else "-"
            )
            evidence = ["PASS", "PASS", checked_ids[b.beam_id]] if checked_ids else []
            writer.writerow(
                [
                    b.beam_id,
                    b.story,
                    f"{b.width:.0f}",
                    f"{b.depth:.0f}",
                    f"{b.span_length:.0f}",
                    f"{b.moment:.1f}",
                    f"{b.shear:.1f}",
                    f"{b.fck:.0f}",
                    f"{b.fy:.0f}",
                    f"{b.ast_required:.0f}",
                    f"{b.ast_provided:.0f}",
                    bars,
                    stirrup,
                    str(b.utilization) if b.utilization is not None else "",
                    sts,
                    *evidence,
                ]
            )
        buf.write("\nSummary\n")
        buf.write(f"Total Beams,{len(beams)}\n")
        buf.write(f"Basis,{basis}\n")
        buf.write(f"Pass,{passed}\n")
        buf.write(f"Fail,{failed}\n")
        buf.write(f"Unresolved,{unresolved}\n")
        buf.seek(0)
        return StreamingResponse(
            buf,
            media_type="text/csv",
            headers={
                "Content-Disposition": 'attachment; filename="Building_Summary.csv"'
            },
        )

    # HTML report
    esc = html_lib.escape

    story_rows = ""
    for sname in sorted(story_data.keys()):
        sd = story_data[sname]
        max_util = (
            f"{sd['max_util']:.2%}" if sd["max_util"] is not None else "Unavailable"
        )
        story_rows += (
            f"<tr><td>{esc(sname)}</td><td>{sd['beams']}</td>"
            f"<td class='pass'>{sd['pass']}</td>"
            f"<td class='fail'>{sd['fail']}</td>"
            f"<td>{sd['pending']}</td>"
            f"<td>{sd['ast_total']:.0f}</td>"
            f"<td>{max_util}</td></tr>\n"
        )

    checked_header = (
        "<th>Ast provided (mm²)</th><th>Strength</th><th>Layout</th><th>Checked layout ID</th>"
        if checked_ids
        else ""
    )
    beam_rows = ""
    for b, sts_txt in zip(beams, states, strict=True):
        bars = (
            f"{b.bar_count}-T{int(b.bar_diameter)}"
            if b.bar_count and b.bar_diameter
            else "-"
        )
        stirrup = (
            f"{b.stirrup_diameter:g}\u00d8@{b.stirrup_spacing:g}"
            if b.stirrup_diameter and b.stirrup_spacing
            else "-"
        )
        sts_cls = sts_txt.lower() if sts_txt in {"Pass", "Fail"} else "warn"
        util_cls = (
            "warn"
            if b.utilization is None
            else (
                "fail"
                if b.utilization > 1
                else ("warn" if b.utilization > 0.9 else "pass")
            )
        )
        ratio = f"{b.utilization:.2%}" if b.utilization is not None else "Unavailable"
        evidence = (
            f"<td>{b.ast_provided:.0f}</td><td>PASS</td><td>PASS</td>"
            f"<td class='mono'>{checked_ids[b.beam_id]}</td>"
            if checked_ids
            else ""
        )
        beam_rows += (
            f"<tr><td class='mono'>{esc(b.beam_id)}</td><td>{esc(b.story)}</td>"
            f"<td class='num'>{b.width:.0f}</td><td class='num'>{b.depth:.0f}</td>"
            f"<td class='num'>{b.span_length:.0f}</td>"
            f"<td class='num'>{b.moment:.1f}</td><td class='num'>{b.shear:.1f}</td>"
            f"<td class='num'>{b.ast_required:.0f}</td><td class='mono'>{bars}</td>"
            f"<td class='mono'>{stirrup}</td>"
            f"<td class='num {util_cls}'>{ratio}</td>"
            f"<td class='{sts_cls}'>{sts_txt}</td>{evidence}</tr>\n"
        )

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Building Summary — {esc(request.project_name)}</title>
<style>
* {{ box-sizing: border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
       margin: 0; padding: 24px; font-size: 13px; color: #2c3e50; background: #fff; max-width: 1200px; margin: 0 auto; }}
@media print {{ body {{ padding: 0; font-size: 11px; max-width: none; }} }}
h1 {{ font-size: 22px; color: #1a365d; border-bottom: 3px solid #3182ce; padding-bottom: 10px; }}
h2 {{ font-size: 16px; color: #2d3748; border-left: 4px solid #3182ce; padding: 6px 12px;
     background: linear-gradient(90deg, #ebf8ff 0%, transparent 100%); margin: 24px 0 12px -12px; }}
.summary-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr)); gap: 12px; margin: 16px 0; }}
.stat {{ background: #f7fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; text-align: center; }}
.stat .value {{ font-size: 28px; font-weight: 700; color: #2d3748; }}
.stat .label {{ font-size: 11px; color: #718096; margin-top: 4px; }}
.stat.pass .value {{ color: #22543d; }}
.stat.fail .value {{ color: #c53030; }}
table {{ width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 12px; }}
th {{ background: #2d3748; color: #fff; padding: 8px 10px; text-align: left; font-weight: 600; }}
td {{ padding: 6px 10px; border-bottom: 1px solid #e2e8f0; }}
tr:hover {{ background: #f7fafc; }}
.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
.mono {{ font-family: "SF Mono", "Fira Code", monospace; font-size: 11px; }}
.pass {{ color: #22543d; font-weight: 600; }}
.fail {{ color: #c53030; font-weight: 600; }}
.warn {{ color: #b7791f; font-weight: 600; }}
footer {{ margin-top: 24px; font-size: 11px; color: #a0aec0; border-top: 1px solid #e2e8f0; padding-top: 8px; }}
</style>
</head>
<body>
<h1>Building Summary Report</h1><p>{basis}</p>
<p><strong>Project:</strong> {esc(request.project_name)} &nbsp;|&nbsp;
<strong>Code:</strong> IS 456:2000 &nbsp;|&nbsp;
<strong>Total Beams:</strong> {len(beams)} &nbsp;|&nbsp;
<strong>Stories:</strong> {len(stories)}</p>

<div class="summary-grid">
  <div class="stat"><div class="value">{len(beams)}</div><div class="label">Total Beams</div></div>
  <div class="stat pass"><div class="value">{passed}</div><div class="label">Pass</div></div>
  <div class="stat fail"><div class="value">{failed}</div><div class="label">Fail</div></div>
  <div class="stat"><div class="value">{unresolved}</div><div class="label">Unresolved</div></div>
  <div class="stat"><div class="value">{total_ast:.0f}</div><div class="label">Total Ast (mm\u00b2)</div></div>
  <div class="stat"><div class="value">{volume}</div><div class="label">Conc. Vol (m\u00b3)</div></div>
</div>

<h2>Per-Story Summary</h2>
<table>
<tr><th>Story</th><th>Beams</th><th>Pass</th><th>Fail</th><th>Unresolved</th><th>Ast Total (mm\u00b2)</th><th>Max Util.</th></tr>
{story_rows}
</table>

<h2>All Beams</h2>
<table>
<tr><th>ID</th><th>Story</th><th>b (mm)</th><th>D (mm)</th><th>Span (mm)</th><th>Mu (kN\u00b7m)</th><th>Vu (kN)</th><th>Ast Req</th><th>Bars</th><th>Stirrup</th><th>Util.</th><th>Status</th>{checked_header}</tr>
{beam_rows}
</table>

<footer>Generated by structural_engineering_lib &mdash; IS 456:2000 Beam Design</footer>
</body>
</html>"""

    if request.format == "pdf":
        try:
            import weasyprint
        except (ImportError, OSError):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="PDF export requires weasyprint. Install with: pip install weasyprint>=60.0",
            )
        pdf_bytes = weasyprint.HTML(string=html_content).write_pdf()
        return StreamingResponse(
            io.BytesIO(pdf_bytes),
            media_type="application/pdf",
            headers={
                "Content-Disposition": 'attachment; filename="Building_Summary.pdf"'
            },
        )

    return StreamingResponse(
        io.BytesIO(html_content.encode("utf-8")),
        media_type="text/html",
        headers={"Content-Disposition": 'attachment; filename="Building_Summary.html"'},
    )
