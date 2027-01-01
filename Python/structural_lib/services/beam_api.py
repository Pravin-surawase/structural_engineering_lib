# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       beam_api
Description:  Beam design API functions (IS 456:2000).

Split from services/api.py (ARCH-NEW-12).
"""

from __future__ import annotations

import warnings
from collections.abc import Sequence
from copy import deepcopy
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal, TypedDict, TypeVar

from structural_lib.codes.is456 import compliance, slenderness
from structural_lib.codes.is456.beam import detailing, flexure, serviceability
from structural_lib.codes.is456.beam.shear import (
    _resolve_stirrup_area_mm2,
    enhanced_shear_strength,
)
from structural_lib.codes.is13920 import beam as ductile
from structural_lib.codes.is13920.beam_detailing import SeismicBeamDetailing
from structural_lib.core.data_types import (
    BeamType,
    ComplianceCaseResult,
    ComplianceReport,
    CrackWidthParams,
    DeflectionParams,
)
from structural_lib.core.inputs import BeamInput, LoadsInput
from structural_lib.core.validation import (
    require_nonblank_string,
    require_nonnegative_real,
    require_positive_real,
    require_strict_bool,
)
from structural_lib.services import bbs
from structural_lib.services.beam_detailing_binding import (
    _check_case_layout,
    _require_matching_design_inputs,
    _serialized_detailing_basis,
    _verify_generated_detailing,
)
from structural_lib.services.common_api import (
    _require_finite_real,
    _require_is456_units,
    _validate_plausibility,
)
from structural_lib.services.project_beam import (
    CentroidCoverDepthBasisV1,
    EffectiveDepthBasisV1,
    resolve_effective_depth_v1,
)
from structural_lib.services.source_identity import (
    BEAM_STRENGTH_SOURCE_BASIS,
    ControlledSourceBasisV1,
)

from .api_results import (
    CostBreakdown,
    CostOptimizationResult,
    DesignAndDetailResult,
    FlangedBeamDesignResult,
    OptimalDesign,
    SmartAnalysisResult,
)
from .api_results import (
    DesignSuggestionsResult as DesignSuggestionsResult,
)
from .costing import CostProfile
from .optimization import OptimizationConstraints

if TYPE_CHECKING:
    from structural_lib.insights.design_suggestions import (
        suggest_beam_design_improvements as suggest_beam_design_improvements,
    )


def __getattr__(name: str) -> Any:
    if name == "suggest_beam_design_improvements":
        from structural_lib.insights.design_suggestions import (
            suggest_beam_design_improvements,
        )

        globals()[name] = suggest_beam_design_improvements
        return suggest_beam_design_improvements
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | {"suggest_beam_design_improvements"})


# ============================================================================
# Deprecated-parameter resolution helper
# ============================================================================

_T = TypeVar("_T")


def calculate_development_length(
    *,
    bar_diameter: float,
    fck: float,
    fy: float,
    bar_type: str = "deformed",
    stress_ratio: float = 0.87,
) -> dict[str, float]:
    """Return the beam-detailing development-length result for API consumers.

    This stable service adapter preserves the transport-facing parameter names
    and delegates all engineering arithmetic to the pure IS 456 detailing
    module. Length is returned in mm and bond stress in N/mm2.
    """
    tau_bd = detailing.get_bond_stress(fck, bar_type)
    ld_mm = detailing.calculate_development_length(
        bar_dia=bar_diameter,
        fck=fck,
        fy=fy,
        bar_type=bar_type,
        stress_ratio=stress_ratio,
    )
    return {"tau_bd": tau_bd, "ld": ld_mm}


def _resolve_deprecated_param(
    new_val: _T | None,
    old_val: _T | None,
    new_name: str,
    old_name: str,
    func_name: str,
) -> _T:
    """Resolve new vs deprecated param, warn if old is used."""
    if old_val is not None and new_val is not None:
        raise ValueError(
            f"{func_name}(): specify '{new_name}' or '{old_name}', not both"
        )
    if old_val is not None:
        warnings.warn(
            f"{func_name}(): '{old_name}' is deprecated, use '{new_name}' instead. "
            f"'{old_name}' will be removed in v0.24.",
            DeprecationWarning,
            stacklevel=3,
        )
        return old_val
    if new_val is not None:
        return new_val
    raise TypeError(f"{func_name}() requires '{new_name}'")


# ============================================================================
# Internal helpers (beam-specific)
# ============================================================================


def _extract_beam_params_from_schema(beam: dict[str, Any]) -> dict[str, Any]:
    """
    Extract beam parameters from either old or new schema format.

    Supports:
    - New schema (v1 canonical): geometry.b_mm, materials.fck_nmm2, etc.
    - Old schema: geometry.b, materials.fck, etc.

    Returns normalized dict with short keys (b, D, d, fck, fy, etc.)
    """
    geom = beam.get("geometry") or {}
    mat = beam.get("materials") or {}
    flex = beam.get("flexure") or {}
    det = beam.get("detailing") or {}  # Guard against explicit null

    source = beam.get("reinforcement")
    if source is not None:
        if (
            not isinstance(source, dict)
            or flex
            or source.keys() - {"ast_mm2", "asc_mm2"}
        ):
            raise ValueError("Use one supported reinforcement specification.")
        flex = {"ast_req": source.get("ast_mm2"), "asc_req": source.get("asc_mm2", 0)}

    def read(fields: dict[str, Any], current: str, old: str, default: float) -> float:
        if current in fields and old in fields:
            raise ValueError(f"Ambiguous beam fields {current} and {old}.")
        return require_nonnegative_real(
            fields.get(current, fields.get(old, default)), current
        )

    b = read(geom, "b_mm", "b", 300)
    D = read(geom, "D_mm", "D", 500)
    d = read(geom, "d_mm", "d", 450)
    span = read(geom, "span_mm", "span", 4000)
    cover = read(geom, "cover_mm", "cover", 40)
    fck = read(mat, "fck_nmm2", "fck", 25)
    fy = read(mat, "fy_nmm2", "fy", 500)
    ast = read(flex, "ast_required_mm2", "ast_req", 0)
    asc = read(flex, "asc_required_mm2", "asc_req", 0)

    ld_tension = None
    lap_length = None
    if det:
        ld_tension = det.get("ld_tension_mm") or det.get("ld_tension")
        lap_length = det.get("lap_length_mm") or det.get("lap_length")

    return {
        "beam_id": beam.get("beam_id", "BEAM"),
        "story": beam.get("story", "STORY"),
        "b": float(b),
        "D": float(D),
        "d": float(d),
        "span": float(span),
        "cover": float(cover),
        "fck": float(fck),
        "fy": float(fy),
        "ast": float(ast),
        "asc": float(asc),
        "detailing": det,
        "ld_tension": ld_tension,
        "lap_length": lap_length,
    }


def _require_table_19_concrete_domain(fck_nmm2: float) -> None:
    """Reject beam-service concrete strengths that require shear-table clamping."""
    if not 15 <= fck_nmm2 <= 40:
        raise ValueError(
            "fck_nmm2 must be within 15-40 N/mm² for the maintained "
            "IS 456 Table 19 shear lookup."
        )


def _validate_detailing_boundary(
    *,
    beam_id: object,
    story: object,
    b_mm: object,
    D_mm: object,
    span_mm: object,
    cover_mm: object,
    fck_nmm2: object,
    fy_nmm2: object,
    stirrup_dia_mm: object,
    stirrup_spacing_start_mm: object,
    stirrup_spacing_mid_mm: object,
    stirrup_spacing_end_mm: object,
    is_seismic: object,
    reinforcement: dict[str, object] | None = None,
) -> None:
    """Reject unusable detailing intake before design or object creation."""
    require_nonblank_string(beam_id, "beam_id")
    require_nonblank_string(story, "story")
    b = require_positive_real(b_mm, "b_mm")
    D = require_positive_real(D_mm, "D_mm")
    require_positive_real(span_mm, "span_mm")
    cover = require_positive_real(cover_mm, "cover_mm")
    fck = require_positive_real(fck_nmm2, "fck_nmm2")
    fy = require_positive_real(fy_nmm2, "fy_nmm2")
    stirrup_dia = require_positive_real(stirrup_dia_mm, "stirrup_dia_mm")
    require_positive_real(stirrup_spacing_start_mm, "stirrup_spacing_start_mm")
    require_positive_real(stirrup_spacing_mid_mm, "stirrup_spacing_mid_mm")
    require_positive_real(stirrup_spacing_end_mm, "stirrup_spacing_end_mm")
    require_strict_bool(is_seismic, "is_seismic")
    if not 15 <= fck <= 80:
        raise ValueError("fck_nmm2 must be within 15-80 N/mm².")
    if not 250 <= fy <= 550:
        raise ValueError("fy_nmm2 must be within 250-550 N/mm².")
    if cover >= D:
        raise ValueError("cover_mm must be less than D_mm.")
    if b - 2 * (cover + stirrup_dia / 2) <= 0:
        raise ValueError(
            "cover_mm and stirrup_dia_mm leave no positive stirrup core width."
        )
    if D - 2 * (cover + stirrup_dia / 2) <= 0:
        raise ValueError(
            "cover_mm and stirrup_dia_mm leave no positive stirrup core depth."
        )
    if reinforcement is not None:
        for field_name, value in reinforcement.items():
            require_nonnegative_real(value, field_name)


def _detailing_result_to_dict(
    result: detailing.BeamDetailingResult,
) -> dict[str, Any]:
    zones = ("start", "mid", "end")

    def _bars_to_dict(bars: list[detailing.BarArrangement]) -> list[dict[str, Any]]:
        output = []
        for idx, arr in enumerate(bars):
            zone = zones[idx] if idx < len(zones) else f"zone_{idx}"
            output.append(
                {
                    "zone": zone,
                    "count": arr.count,
                    "diameter_mm": arr.diameter,
                    "area_provided_mm2": arr.area_provided,
                    "spacing_mm": arr.spacing,
                    "layers": arr.layers,
                    "callout": arr.callout(),
                }
            )
        return output

    def _stirrups_to_dict(
        stirrups: list[detailing.StirrupArrangement],
    ) -> list[dict[str, Any]]:
        output = []
        for idx, arr in enumerate(stirrups):
            zone = zones[idx] if idx < len(zones) else f"zone_{idx}"
            output.append(
                {
                    "zone": zone,
                    "diameter_mm": arr.diameter,
                    "legs": arr.legs,
                    "spacing_mm": arr.spacing,
                    "zone_length_mm": arr.zone_length,
                    "callout": arr.callout(),
                }
            )
        return output

    return {
        "beam_id": result.beam_id,
        "story": result.story,
        "geometry": {
            "b_mm": result.b,
            "D_mm": result.D,
            "span_mm": result.span,
            "cover_mm": result.cover,
        },
        "top_bars": _bars_to_dict(result.top_bars),
        "bottom_bars": _bars_to_dict(result.bottom_bars),
        "stirrups": _stirrups_to_dict(result.stirrups),
        "ld_tension_mm": result.ld_tension,
        "ld_compression_mm": result.ld_compression,
        "lap_length_mm": result.lap_length,
        "is_valid": result.is_valid,
        "remarks": result.remarks,
        **(
            {
                "seismic": asdict(result.seismic),
                "stirrup_stations_by_zone_mm": result.stirrup_stations_by_zone_mm,
                "design_accepted": result.design_accepted,
                "verified_layout_sha256": result.verified_layout_sha256,
            }
            if isinstance(result, SeismicBeamDetailing)
            else {}
        ),
    }


# ============================================================================
# Detailing & output functions
# ============================================================================


def build_detailing_input(
    result: ComplianceCaseResult,
    *,
    beam_id: str = "B1",
    b_mm: float = 300.0,
    D_mm: float = 500.0,
    d_mm: float = 450.0,
    span_mm: float = 4000.0,
    cover_mm: float = 40.0,
    fck_nmm2: float = 25.0,
    fy_nmm2: float = 500.0,
) -> dict[str, Any]:
    """Build the dict schema expected by compute_detailing() from a design result.

    Preserve the source design inputs, outcome and identity for downstream checks.
    Geometry/material arguments must agree with the original calculation; span
    and clear cover supply the additional drafting inputs. Failed designs can be
    reported, but cannot be converted to accepted detailing or a schedule.

    Args:
        result: A ComplianceCaseResult from design_beam_is456().
        beam_id: Beam identifier for the detailing output.
        b_mm: Beam width (mm) — same value used in design_beam_is456().
        D_mm: Overall depth (mm) — same value used in design_beam_is456().
        d_mm: Effective depth (mm) — same value used in design_beam_is456().
        span_mm: Beam span (mm).
        cover_mm: Clear cover (mm).
        fck_nmm2: Concrete grade (N/mm²) — same value used in design_beam_is456().
        fy_nmm2: Steel yield strength (N/mm²) — same value used in design_beam_is456().

    Returns:
        dict: A dictionary with the schema expected by compute_detailing().

    Example:
        >>> result = design_beam_is456(
        ...     units="IS456", b_mm=300, D_mm=500, d_mm=444,
        ...     fck_nmm2=25, fy_nmm2=500, mu_knm=150, vu_kn=100,
        ... )
        >>> detailing_input = build_detailing_input(
        ...     result, b_mm=300, D_mm=500, d_mm=444, fck_nmm2=25, fy_nmm2=500,
        ... )
        >>> detailed = compute_detailing(detailing_input)
    """
    if "member_case_ids" in result.design_inputs:
        raise ValueError("Use the complete multi-case result for detailing and BBS.")
    flexure = result.flexure
    shear = result.shear
    _require_matching_design_inputs(
        {"b": b_mm, "D": D_mm, "d": d_mm, "fck": fck_nmm2, "fy": fy_nmm2},
        result.design_inputs,
    )

    beam_dict: dict[str, Any] = {
        "beam_id": beam_id,
        "is_ok": result.is_ok,
        "failed_checks": list(result.failed_checks),
        "design_inputs": deepcopy(result.design_inputs),
        "result_envelope": deepcopy(result.result_envelope),
        "loads": {
            "case_id": result.case_id,
            "mu_knm": result.Mu_knm,
            "vu_kn": result.Vu_kn,
            "tu_knm": result.Tu_knm,
        },
        "geometry": {
            "b_mm": b_mm,
            "D_mm": D_mm,
            "d_mm": d_mm,
            "d_dash_mm": result.design_inputs["d_dash_mm"],
            "span_mm": span_mm,
            "cover_mm": cover_mm,
        },
        "materials": {
            "fck_nmm2": fck_nmm2,
            "fy_nmm2": fy_nmm2,
        },
        "flexure": {
            "ast_required_mm2": flexure.Ast_required,
            "asc_required_mm2": flexure.Asc_required,
            "is_safe": flexure.is_safe,
        },
        "shear": {
            "tau_v": shear.tau_v,
            "tau_c": shear.tau_c,
            "tau_c_max": shear.tau_c_max,
            "Vus": shear.Vus,
            "spacing": shear.spacing,
            "is_safe": shear.is_safe,
        },
    }

    return {
        "schema_version": 1,
        "code": "IS456",
        "units": "IS456",
        "beams": [beam_dict],
    }


def compute_detailing(
    design_results: dict[str, Any],
    *,
    config: dict[str, Any] | None = None,
) -> list[detailing.BeamDetailingResult]:
    """Compute beam detailing results from design results JSON dict.

    Extracts beam geometry, materials, and reinforcement from design results
    and generates detailed bar schedules, stirrup layouts, and construction notes.
    Design-derived inputs require a passing source result and its consumed
    ``design_inputs``. Missing default spacing is capped by the calculated shear
    limit; explicit configuration and generated geometry must satisfy that basis.
    Legacy design JSON without this basis must be regenerated. Steel-only drafting
    dictionaries carry no strength-design acceptance claim.

    Args:
        design_results: Design results dictionary with 'beams' key containing
            list of beam designs. Must include geometry (b, D, span, cover),
            materials (fck, fy), and reinforcement (ast, asc).
        config: Optional configuration dictionary with keys:
            - stirrup_dia_mm (float): Stirrup diameter in mm (default: 8)
            - stirrup_legs (int): Uniform leg count when no layout is supplied
            - stirrup_spacing_start_mm (float): Spacing at ends (default: 150)
            - stirrup_spacing_mid_mm (float): Spacing at midspan (default: 200)
            - stirrup_spacing_end_mm (float): Spacing at ends (default: 150)
            - is_seismic (bool): Seismic detailing requirements (default: False)

    Returns:
        List of BeamDetailingResult objects containing:
            - bar_schedule: List of rebar items (mark, diameter, length, count)
            - stirrup_layout: Stirrup arrangement (zones, spacing, diameter)
            - construction_notes: Detailing notes per IS 456:2000

    Raises:
        TypeError: If design_results is not a dict
        ValueError: If no beams found in design_results
        ValueError: If units in design_results are not IS 456 standard (mm, N/mm², kN, kN·m)

    References:
        IS 456:2000, Cl. 26 (Detailing)

    Examples:
        >>> results = {"beams": [{"beam_id": "B1", "geometry": {...}, ...}]}
        >>> detailing_list = compute_detailing(results)
        >>> print(f"Generated {len(detailing_list)} beam details")
        Generated 1 beam details
    """
    if not isinstance(design_results, dict):
        raise TypeError("design_results must be a dict")

    from .beam_pipeline import _check_pipeline_metadata, _pipeline_detailing_output

    _check_pipeline_metadata(design_results)

    beams = design_results.get("beams", [])
    if not isinstance(beams, list) or not beams:
        raise ValueError("No beams found in design results.")

    cfg = config or {}
    unknown = cfg.keys() - {
        "stirrup_legs",
        "stirrup_dia_mm",
        "is_seismic",
        "stirrup_spacing_mm",
        "stirrup_spacing_start_mm",
        "stirrup_spacing_mid_mm",
        "stirrup_spacing_end_mm",
    }
    if unknown:
        raise ValueError(f"Unsupported detailing settings {sorted(unknown)}.")
    for field, value in cfg.items():
        if field not in {"stirrup_legs", "is_seismic"}:
            require_positive_real(value, field)
    is_seismic = require_strict_bool(cfg.get("is_seismic", False), "is_seismic")
    spacing_default = cfg.get("stirrup_spacing_mm")

    detailing_list: list[detailing.BeamDetailingResult] = []

    for beam in beams:
        if not isinstance(beam, dict):
            raise ValueError("Each beam must be a JSON object.")
        _check_pipeline_metadata(beam)
        params = _extract_beam_params_from_schema(beam)
        basis = _serialized_detailing_basis(beam, params)
        # Do not let the compatibility display defaults become drafting inputs.
        for group, keys in (
            ("geometry", ("b", "D", "span", "cover")),
            ("materials", ("fck", "fy")),
        ):
            fields = beam.get(group) or {}
            suffix = "_mm" if group == "geometry" else "_nmm2"
            for key in keys:
                if key not in fields and key + suffix not in fields:
                    raise ValueError(f"Missing {group}.{key}{suffix} for detailing.")
        if "reinforcement" not in beam and not {
            "ast_req",
            "ast_required_mm2",
        }.intersection(beam.get("flexure") or {}):
            raise ValueError("Missing tension steel for detailing.")
        det = params["detailing"] or {}

        saved_layout = (
            basis is not None
            and bool(det)
            and ("schema_version" in beam or "bottom_bars" in det or "top_bars" in det)
        )
        if saved_layout and cfg:
            # Recheck the original before applying any explicit new preferences.
            compute_detailing({"beams": [beam]})
        stirrups = det.get("stirrups") if isinstance(det, dict) else []

        stirrup_legs = cfg.get("stirrup_legs")
        if isinstance(stirrups, list) and stirrups:
            legs = [zone.get("legs") for zone in stirrups]
            if any(value is not None for value in legs):
                if stirrup_legs is None:
                    stirrup_legs = legs[0]
                if any(value != stirrup_legs for value in legs):
                    raise ValueError(
                        "Stirrup legs must be uniform and match all serialized zones."
                    )
        stirrup_dia = cfg.get("stirrup_dia_mm")
        if stirrup_dia is None and isinstance(stirrups, list) and stirrups:
            stirrup_dia = stirrups[0].get("diameter") or stirrups[0].get("diameter_mm")
        if basis is not None:
            selected = beam["design_inputs"]
            if selected.get("stirrup_legs") is not None:
                if stirrup_legs not in (
                    None,
                    selected["stirrup_legs"],
                ) or stirrup_dia not in (None, selected["stirrup_dia_mm"]):
                    raise ValueError(
                        "Stirrup diameter and legs must match the physical design. Rerun strength design for a different link."
                    )
                stirrup_legs = selected["stirrup_legs"]
                stirrup_dia = selected["stirrup_dia_mm"]
        if stirrup_dia is None:
            stirrup_dia = 8.0

        spacing_start = cfg.get("stirrup_spacing_start_mm", spacing_default)
        spacing_mid = cfg.get("stirrup_spacing_mid_mm", spacing_default)
        spacing_end = cfg.get("stirrup_spacing_end_mm", spacing_default)

        if isinstance(stirrups, list) and stirrups:
            if spacing_start is None:
                spacing_start = stirrups[0].get("spacing")
            if spacing_mid is None and len(stirrups) > 1:
                spacing_mid = stirrups[1].get("spacing")
            if spacing_end is None and len(stirrups) > 2:
                spacing_end = stirrups[2].get("spacing")

        default_support = 70.0 if is_seismic else 150.0
        if spacing_start is None:
            spacing_start = min(default_support, basis[1]) if basis else default_support
        if spacing_mid is None:
            spacing_mid = min(200.0, basis[1]) if basis else 200.0
        if spacing_end is None:
            spacing_end = min(default_support, basis[1]) if basis else default_support

        depth_resolution = beam.get("effective_depth_resolution") or {}
        bar_basis = depth_resolution.get("effective_depth_basis") or {}
        tension_dia = (
            bar_basis.get("tension_bar_diameter_mm")
            if basis is not None and depth_resolution.get("source") == "DERIVED"
            else None
        )
        detailing_result = detailing.create_beam_detailing(
            beam_id=params["beam_id"],
            story=params["story"],
            b=params["b"],
            D=params["D"],
            span=params["span"],
            cover=params["cover"],
            fck=params["fck"],
            fy=params["fy"],
            ast_start=params["ast"],
            ast_mid=params["ast"],
            ast_end=params["ast"],
            asc_start=params["asc"],
            asc_mid=params["asc"],
            asc_end=params["asc"],
            stirrup_dia=float(stirrup_dia),
            stirrup_legs=stirrup_legs,
            preferred_tension_bar_dia=tension_dia,
            preferred_compression_bar_dia=tension_dia if params["asc"] > 0 else None,
            stirrup_spacing_start=float(spacing_start),
            stirrup_spacing_mid=float(spacing_mid),
            stirrup_spacing_end=float(spacing_end),
            is_seismic=is_seismic,
        )

        if basis is not None:
            inputs, maximum_spacing = basis
            detailing_result = _verify_generated_detailing(
                detailing_result,
                strength_passed=True,
                d_mm=inputs["d_mm"],
                d_dash_mm=inputs["d_dash_mm"],
                compression_required_mm2=params["asc"],
                assumed_asv_mm2=inputs["asv_mm2"],
                maximum_spacing_mm=maximum_spacing,
                flexural_ast_mm2=params["ast"],
                moment_knm=inputs["mu_knm"],
                shear_kn=inputs["vu_kn"],
                fck_nmm2=params["fck"],
                fy_nmm2=params["fy"],
                pt_percent=inputs.get("pt_percent"),
                ast_mm2_for_shear=inputs.get("ast_mm2_for_shear"),
            ).detailing
            if (
                saved_layout
                and not cfg
                and asdict(_pipeline_detailing_output(detailing_result)) != det
            ):
                raise ValueError(
                    "Saved reinforcement differs from the verified beam layout."
                )
        detailing_list.append(detailing_result)

    return detailing_list


def compute_bbs(
    detailing_list: (
        DesignAndDetailResult
        | detailing.BeamDetailingResult
        | Sequence[detailing.BeamDetailingResult]
    ),
    *,
    project_name: str = "Beam BBS",
) -> bbs.BBSDocument:
    """Generate a bar bending schedule (BBS) document from detailing results.

    Consolidates reinforcement from multiple beams into a structured BBS document
    with bar marks, shapes, dimensions, and quantities for steel fabrication.

    Args:
        detailing_list: A combined result, one BeamDetailingResult, or a sequence
            of BeamDetailingResult objects from compute_detailing().
        project_name: Project name for BBS document header (default: "Beam BBS")

    Returns:
        BBSDocument object containing:
            - items: List of BBS entries (mark, shape, dimensions, count, weight)
            - summary: Total steel weight by diameter
            - project_name: Project identifier

    References:
        IS 2502:1963 (Code of practice for bending and fixing of bars for RCC)

    Examples:
        >>> detailing_list = compute_detailing(design_results)
        >>> bbs_doc = compute_bbs(detailing_list, project_name="Tower A")
        >>> print(f"Total steel: {bbs_doc.summary.total_weight_kg:.1f} kg")
        Total steel: 1234.5 kg
    """
    from structural_lib.core.errors import InputContractError, InputIssueV1
    from structural_lib.services.canonical_beam import (
        BeamDesignAndDetailResultV1,
        BeamDetailingResultV1,
    )

    if isinstance(detailing_list, BeamDesignAndDetailResultV1):
        if not detailing_list.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list.engineering_status",
                        message="BBS requires an accepted canonical combined result",
                        received=detailing_list.engineering_status.value,
                    ),
                )
            )
        normalized = [detailing_list.detailing.detailing]
    elif isinstance(detailing_list, BeamDetailingResultV1):
        if not detailing_list.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list.engineering_status",
                        message="BBS requires accepted canonical detailing",
                        received=detailing_list.engineering_status.value,
                    ),
                )
            )
        normalized = [detailing_list.detailing]
    elif isinstance(detailing_list, DesignAndDetailResult):
        if not detailing_list.is_ok or not detailing_list.design.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list.is_ok",
                        message="BBS requires a passing combined design and detailing result.",
                        received=detailing_list.is_ok,
                    ),
                )
            )
        normalized = [detailing_list.detailing]
    elif isinstance(detailing_list, detailing.BeamDetailingResult):
        normalized = [detailing_list]
    elif isinstance(detailing_list, Sequence) and not isinstance(
        detailing_list, (str, bytes)
    ):
        values = list(detailing_list)
        rejected = [
            value
            for value in values
            if isinstance(value, BeamDetailingResultV1) and not value.is_ok
        ]
        if rejected:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list",
                        message="BBS sequence contains an unaccepted canonical result",
                    ),
                )
            )
        normalized = [
            value.detailing if isinstance(value, BeamDetailingResultV1) else value
            for value in values
        ]
    else:
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_TYPE_INVALID",
                    path="detailing_list",
                    message=(
                        "compute_bbs requires a combined result, detailing result, "
                        "or a sequence of detailing results"
                    ),
                    received=f"<{type(detailing_list).__name__}>",
                ),
            )
        )
    if not normalized:
        raise InputContractError(
            (
                InputIssueV1(
                    code="COLLECTION_EMPTY",
                    path="detailing_list",
                    message="at least one detailing result is required",
                ),
            )
        )
    if not all(
        isinstance(value, detailing.BeamDetailingResult) for value in normalized
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_TYPE_INVALID",
                    path="detailing_list",
                    message="every sequence member must be a detailing result",
                ),
            )
        )
    if not all(value.is_valid for value in normalized):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="detailing_list",
                    message="BBS requires valid complete detailing results",
                ),
            )
        )
    return bbs.generate_bbs_document(normalized, project_name=project_name)


def export_bbs(
    bbs_doc: object,
    path: str | Path,
    *,
    fmt: str = "csv",
) -> Path:
    """Export a named compatibility or canonical BBS result to CSV/JSON."""
    from structural_lib.core.errors import InputContractError, InputIssueV1
    from structural_lib.services.canonical_beam import BeamBBSResultV1

    output_path = Path(path)
    fmt_lower = fmt.lower()
    if fmt_lower not in {"csv", "json"}:
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_FORMAT_NOT_SUPPORTED",
                    path="fmt",
                    message="BBS export format must be csv or json",
                    received=fmt,
                    allowed_values=("csv", "json"),
                ),
            )
        )

    if isinstance(bbs_doc, BeamBBSResultV1):
        if output_path.suffix.lower() == ".json" or fmt_lower == "json":
            import json

            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text(
                json.dumps(
                    bbs_doc.to_dict(),
                    allow_nan=False,
                    ensure_ascii=True,
                    indent=2,
                    sort_keys=True,
                )
                + "\n",
                encoding="utf-8",
            )
        else:
            bbs.export_bbs_to_csv(list(bbs_doc.items), str(output_path))
    elif isinstance(bbs_doc, bbs.BBSDocument):
        if output_path.suffix.lower() == ".json" or fmt_lower == "json":
            bbs.export_bbs_to_json(bbs_doc, str(output_path))
        else:
            bbs.export_bbs_to_csv(bbs_doc.items, str(output_path))
    else:
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_TYPE_INVALID",
                    path="bbs_doc",
                    message="export_bbs requires BBSDocument or BeamBBSResultV1",
                    received=f"<{type(bbs_doc).__name__}>",
                ),
            )
        )

    return output_path


def compute_dxf(
    detailing_list: object,
    output: str | Path,
    *,
    multi: bool = False,
    include_title_block: bool = False,
    title_block: dict[str, Any] | None = None,
    sheet_margin_mm: float = 20.0,
    title_block_width_mm: float = 120.0,
    title_block_height_mm: float = 40.0,
) -> Path:
    """Generate DXF CAD drawings from detailing results.

    Creates AutoCAD-compatible DXF files with beam elevations, cross-sections,
    reinforcement layouts, and dimensional annotations for review. Requires
    the ezdxf package.

    Args:
        detailing_list: List of BeamDetailingResult objects from compute_detailing()
        output: Output DXF file path
        multi: If True, generate multi-beam layout on single sheet.
            Auto-enabled if len(detailing_list) > 1 (default: False)
        include_title_block: If True, add title block to drawing (default: False)
        title_block: Optional title block data dictionary with keys:
            - project_name (str): Project name
            - drawing_number (str): Drawing identifier
            - drawn_by (str): Designer name
            - date (str): Drawing date
        sheet_margin_mm: Sheet margin width in mm (default: 20.0)
        title_block_width_mm: Title block width in mm (default: 120.0)
        title_block_height_mm: Title block height in mm (default: 40.0)

    Returns:
        Path to generated DXF file

    Raises:
        RuntimeError: If ezdxf library not installed (install with: pip install "structural-lib-is456[dxf]")
        ValueError: If detailing_list is empty

    Examples:
        >>> detailing_list = compute_detailing(design_results)
        >>> dxf_path = compute_dxf(
        ...     detailing_list,
        ...     "output/beams.dxf",
        ...     include_title_block=True,
        ...     title_block={"project_name": "Tower A", "drawn_by": "John"}
        ... )
        >>> print(f"DXF generated: {dxf_path}")
        DXF generated: output/beams.dxf
    """
    from structural_lib.core.errors import InputContractError, InputIssueV1
    from structural_lib.services.canonical_beam import (
        BeamDesignAndDetailResultV1,
        BeamDetailingResultV1,
    )

    if isinstance(detailing_list, BeamDesignAndDetailResultV1):
        if not detailing_list.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list.engineering_status",
                        message="DXF requires an accepted canonical combined result",
                        received=detailing_list.engineering_status.value,
                    ),
                )
            )
        normalized = [detailing_list.detailing.detailing]
    elif isinstance(detailing_list, BeamDetailingResultV1):
        if not detailing_list.is_ok:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list.engineering_status",
                        message="DXF requires accepted canonical detailing",
                        received=detailing_list.engineering_status.value,
                    ),
                )
            )
        normalized = [detailing_list.detailing]
    elif isinstance(detailing_list, Sequence) and not isinstance(
        detailing_list, (str, bytes)
    ):
        rejected = [
            item
            for item in detailing_list
            if isinstance(item, BeamDetailingResultV1) and not item.is_ok
        ]
        if rejected:
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_RESULT_NOT_ACCEPTED",
                        path="detailing_list",
                        message="DXF sequence contains an unaccepted canonical result",
                    ),
                )
            )
        normalized = [
            item.detailing if isinstance(item, BeamDetailingResultV1) else item
            for item in detailing_list
        ]
    else:
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_TYPE_INVALID",
                    path="detailing_list",
                    message=(
                        "compute_dxf requires canonical detailing/combined result "
                        "or a sequence of BeamDetailingResult values"
                    ),
                    received=f"<{type(detailing_list).__name__}>",
                ),
            )
        )
    if not normalized or not all(
        isinstance(item, detailing.BeamDetailingResult) and item.is_valid
        for item in normalized
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="detailing_list",
                    message="DXF requires one or more valid complete detailing results",
                ),
            )
        )

    if any(
        bar.layers > 1
        for item in normalized
        for bar in (*item.top_bars, *item.bottom_bars)
    ):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_RESULT_NOT_ACCEPTED",
                    path="detailing_list",
                    message=(
                        "Multilayer DXF requires resolved physical bar paths; "
                        "use generate_physical_beam_dxf with the bound package"
                    ),
                ),
            )
        )

    for layout in normalized:
        bbs._require_zone_output_geometry(layout)

    from structural_lib.services import dxf_export as _dxf_export

    if _dxf_export is None:
        raise RuntimeError(
            "DXF export module not available. Install with: "
            'pip install "structural-lib-is456[dxf]"'
        )
    if not _dxf_export.EZDXF_AVAILABLE:
        raise RuntimeError(
            "ezdxf library not installed. Install with: "
            'pip install "structural-lib-is456[dxf]"'
        )

    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    use_multi = multi or len(normalized) > 1
    if use_multi:
        _dxf_export.generate_multi_beam_dxf(
            normalized,
            str(output_path),
            include_title_block=include_title_block,
            title_block=title_block,
            sheet_margin_mm=sheet_margin_mm,
            title_block_width_mm=title_block_width_mm,
            title_block_height_mm=title_block_height_mm,
        )
    else:
        _dxf_export.generate_beam_dxf(
            normalized[0],
            str(output_path),
            include_title_block=include_title_block,
            title_block=title_block,
            sheet_margin_mm=sheet_margin_mm,
            title_block_width_mm=title_block_width_mm,
            title_block_height_mm=title_block_height_mm,
            review_notice=_dxf_export.LAYOUT_REVIEW_NOTICE,
        )

    return output_path


def compute_report(
    source: object,
    *,
    format: str = "html",
    job_path: str | Path | None = None,
    results_path: str | Path | None = None,
    output_path: str | Path | None = None,
    batch_threshold: int = 80,
) -> str | Path | list[Path]:
    """Generate design report from job outputs or design results.

    Creates HTML or JSON reports with design calculations, code checks, reinforcement
    details, and compliance summaries. Supports single-beam and batch reporting.

    Args:
        source: Input source - one of:
            - dict: Design results dictionary (from design_beam_is456())
            - str/Path: Path to design results JSON file
            - str/Path: Path to folder with job.json and results/ (for batch jobs)
        format: Output format - "html" or "json" (default: "html")
        job_path: Optional job specification path (for folder source)
        results_path: Optional results folder path (for folder source)
        output_path: Output file/folder path. If None, returns string (HTML/JSON).
            For batch reports (>= batch_threshold beams), creates folder package.
        batch_threshold: Number of beams threshold for batch report mode (default: 80)

    Returns:
        str: When no output_path is given — returns the report content as a string.
        Path: When output_path is given and input has fewer than batch_threshold beams.
        list[Path]: When output_path is given and input has batch_threshold+ beams
            (split reports).

    Note:
        For predictable typing, prefer specifying output_path (returns Path or
        list[Path]) or omitting it (always returns str). Check isinstance() on
        the result if you accept both patterns.

    Raises:
        ValueError: If format not in {"html", "json"}
        ValueError: If design results missing 'beams' key
        ValueError: If batch report (>= batch_threshold) requested without output_path

    Examples:
        >>> # Generate HTML report from dict
        >>> results = design_beam_is456(b_mm=300, D_mm=450, ...)
        >>> html = compute_report(results, format="html")

        >>> # Save batch HTML report to folder
        >>> report_path = compute_report(
        ...     "results/design_results.json",
        ...     format="html",
        ...     output_path="reports/batch_001"
        ... )
        >>> print(f"Report saved to: {report_path}")
        Report saved to: reports/batch_001/index.html
    """
    from structural_lib.services import report

    fmt = format.lower()

    from structural_lib.core.errors import InputContractError, InputIssueV1
    from structural_lib.services.canonical_beam import (
        BeamDesignAndDetailResultV1,
        BeamDesignResultV1,
        BeamDetailingResultV1,
    )

    if isinstance(
        source,
        (BeamDesignResultV1, BeamDetailingResultV1, BeamDesignAndDetailResultV1),
    ):
        if fmt != "json":
            raise InputContractError(
                (
                    InputIssueV1(
                        code="CONSUMER_FORMAT_NOT_SUPPORTED",
                        path="format",
                        message="canonical beam results currently support JSON report export",
                        received=fmt,
                        allowed_values=("json",),
                    ),
                )
            )
        import json

        output = (
            json.dumps(
                source.to_dict(),
                allow_nan=False,
                ensure_ascii=True,
                indent=2,
                sort_keys=True,
            )
            + "\n"
        )
        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(output, encoding="utf-8")
            return path
        return output

    if fmt not in {"html", "json"}:
        raise ValueError("Unknown format. Use format='html' or format='json'.")

    if isinstance(source, dict):
        design_results = source
        if "beams" not in design_results:
            raise ValueError("Design results must include a 'beams' array.")

        if fmt == "json":
            output = report.export_design_json(design_results)
            if output_path:
                path = Path(output_path)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(output, encoding="utf-8")
                return path
            return output

        beams = design_results.get("beams", [])
        if not output_path:
            if len(beams) >= batch_threshold:
                raise ValueError(
                    "Batch report requires output path for folder packaging."
                )
            return report.render_design_report_single(
                design_results, batch_threshold=batch_threshold
            )

        path = Path(output_path)
        return report.write_design_report_package(
            design_results,
            output_path=path,
            batch_threshold=batch_threshold,
        )

    if not isinstance(source, (str, Path)):
        raise InputContractError(
            (
                InputIssueV1(
                    code="CONSUMER_TYPE_INVALID",
                    path="source",
                    message="report source must be a canonical result, mapping, or path",
                    received=f"<{type(source).__name__}>",
                ),
            )
        )
    source_path = Path(source)
    if source_path.is_file():
        design_results = report.load_design_results(source_path)

        if fmt == "json":
            output = report.export_design_json(design_results)
            if output_path:
                path = Path(output_path)
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(output, encoding="utf-8")
                return path
            return output

        beams = design_results.get("beams", [])
        if not output_path:
            if len(beams) >= batch_threshold:
                raise ValueError(
                    "Batch report requires output path for folder packaging."
                )
            return report.render_design_report_single(
                design_results, batch_threshold=batch_threshold
            )

        path = Path(output_path)
        return report.write_design_report_package(
            design_results,
            output_path=path,
            batch_threshold=batch_threshold,
        )

    data = report.load_report_data(
        source_path,
        job_path=Path(job_path) if job_path else None,
        results_path=Path(results_path) if results_path else None,
    )

    output = report.export_json(data) if fmt == "json" else report.export_html(data)
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output, encoding="utf-8")
        return path
    return output


def compute_critical(
    job_out: str | Path,
    *,
    top: int = 10,
    format: str = "csv",
    job_path: str | Path | None = None,
    results_path: str | Path | None = None,
    output_path: str | Path | None = None,
) -> str | Path:
    """Generate critical set export from job outputs."""
    from structural_lib.services import report

    fmt = format.lower()
    if fmt not in {"csv", "html"}:
        raise ValueError("Unknown format. Use format='csv' or format='html'.")

    data = report.load_report_data(
        Path(job_out),
        job_path=Path(job_path) if job_path else None,
        results_path=Path(results_path) if results_path else None,
    )
    top_n = top if top and top > 0 else None
    critical_cases = report.get_critical_set(data, top=top_n)
    if not critical_cases:
        return ""

    output = (
        report.export_critical_csv(critical_cases)
        if fmt == "csv"
        else report.export_critical_html(critical_cases)
    )
    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output, encoding="utf-8")
        return path
    return output


# ============================================================================
# Serviceability checks
# ============================================================================


def check_beam_ductility(
    b_mm: float | None = None,
    D_mm: float | None = None,
    d_mm: float | None = None,
    fck_nmm2: float | None = None,
    fy_nmm2: float | None = None,
    min_long_bar_dia: float = 0.0,
    *,
    b: float | None = None,  # Deprecated
    D: float | None = None,  # Deprecated
    d: float | None = None,  # Deprecated
    fck: float | None = None,  # Deprecated
    fy: float | None = None,  # Deprecated
) -> ductile.DuctileBeamResult:
    """
    Check beam geometry and calculate bounded IS 13920 detailing requirements.

    Args:
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Effective depth (mm).
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        min_long_bar_dia: Minimum longitudinal bar diameter (mm).

    Returns:
        DuctileBeamResult with geometry status and required limiting values.
        Reinforcement compliance is not evaluated because provided
        longitudinal steel and link spacing are not inputs.

    .. deprecated:: 0.22
        Parameters ``b``, ``D``, ``d``, ``fck``, ``fy`` are renamed to
        ``b_mm``, ``D_mm``, ``d_mm``, ``fck_nmm2``, ``fy_nmm2``.
        Old names will be removed in v0.24.
    """
    _fn = "check_beam_ductility"
    b_mm = _resolve_deprecated_param(b_mm, b, "b_mm", "b", _fn)
    D_mm = _resolve_deprecated_param(D_mm, D, "D_mm", "D", _fn)
    d_mm = _resolve_deprecated_param(d_mm, d, "d_mm", "d", _fn)
    fck_nmm2 = _resolve_deprecated_param(fck_nmm2, fck, "fck_nmm2", "fck", _fn)
    fy_nmm2 = _resolve_deprecated_param(fy_nmm2, fy, "fy_nmm2", "fy", _fn)
    return ductile.check_beam_ductility(
        b_mm, D_mm, d_mm, fck_nmm2, fy_nmm2, min_long_bar_dia
    )


def check_beam_slenderness(
    b_mm: float,
    d_mm: float,
    l_eff_mm: float,
    beam_type: str = "simply_supported",
    has_lateral_restraint: bool = False,
) -> slenderness.SlendernessResult:
    """Check beam slenderness for lateral stability per IS 456 Cl 23.3.

    This function checks whether a beam section satisfies the lateral
    stability requirements of IS 456:2000.

    Args:
        b_mm: Width of compression flange in mm (typically beam width).
        d_mm: Overall depth of beam in mm.
        l_eff_mm: Effective unsupported length in mm.
        beam_type: Type of beam ('simply_supported', 'continuous', 'cantilever').
        has_lateral_restraint: If True, beam is laterally restrained (slab on top).

    Returns:
        SlendernessResult with check status and details.

    Raises:
        ValueError: If inputs are invalid (non-positive dimensions).

    Example:
        >>> result = check_beam_slenderness(
        ...     b_mm=300,
        ...     d_mm=600,
        ...     l_eff_mm=8000,
        ...     beam_type="simply_supported"
        ... )
        >>> result.is_ok
        True

    References:
        IS 456:2000 Cl 23.3: Slenderness limits for beams
    """
    return slenderness.check_beam_slenderness(
        b_mm=b_mm,
        d_mm=d_mm,
        l_eff_mm=l_eff_mm,
        beam_type=beam_type,
        has_lateral_restraint=has_lateral_restraint,
    )


def check_anchorage_at_simple_support(
    bar_dia_mm: float = 0.0,
    fck_nmm2: float | None = None,
    fy_nmm2: float | None = None,
    vu_kn: float = 0.0,
    support_width_mm: float = 0.0,
    cover_mm: float = 40.0,
    bar_type: str = "deformed",
    has_standard_bend: bool = True,
    *,
    fck: float | None = None,  # Deprecated
    fy: float | None = None,  # Deprecated
) -> detailing.AnchorageCheckResult:
    """Check anchorage of bottom bars at simple supports per IS 456 Cl 26.2.3.3.

    This conservative support-width screen compares unrounded development
    length with the maintained allowance: max(8 * diameter, half support width)
    for a declared standard bend, or half support width minus cover for a
    straight bar. It takes no M1/V credit and does not reconstruct bend geometry,
    curtailment, or the complete member anchorage arrangement.

    Args:
        bar_dia_mm: Bottom bar diameter in mm.
        fck_nmm2: Concrete strength in N/mm².
        fy_nmm2: Steel yield strength in N/mm².
        vu_kn: Non-negative factored shear magnitude in kN. Zero is accepted;
            it does not waive the full development-length check.
        support_width_mm: Width of support in mm.
        cover_mm: Clear cover at support in mm (default 40mm).
        bar_type: "plain" or "deformed" (default "deformed").
        has_standard_bend: True if bar has 90° bend at support (default True).

    Returns:
        AnchorageCheckResult with check status and details.

    Example:
        >>> result = check_anchorage_at_simple_support(
        ...     bar_dia_mm=12,
        ...     fck_nmm2=25,
        ...     fy_nmm2=500,
        ...     vu_kn=50,
        ...     support_width_mm=300
        ... )
        >>> result.is_adequate
        False

    References:
        IS 456:2000 Cl 26.2.3.3: Anchorage of bars at simple supports

    .. deprecated:: 0.22
        Parameters ``fck``, ``fy`` are renamed to ``fck_nmm2``, ``fy_nmm2``.
        Old names will be removed in v0.24.
    """
    _fn = "check_anchorage_at_simple_support"
    fck_nmm2 = _resolve_deprecated_param(fck_nmm2, fck, "fck_nmm2", "fck", _fn)
    fy_nmm2 = _resolve_deprecated_param(fy_nmm2, fy, "fy_nmm2", "fy", _fn)
    return detailing.check_anchorage_at_simple_support(
        bar_dia=bar_dia_mm,
        fck=fck_nmm2,
        fy=fy_nmm2,
        vu_kn=vu_kn,
        support_width=support_width_mm,
        cover=cover_mm,
        bar_type=bar_type,
        has_standard_bend=has_standard_bend,
    )


def check_deflection_span_depth(
    span_mm: float,
    d_mm: float,
    support_condition: str = "simply_supported",
    base_allowable_ld: float | None = None,
    mf_tension_steel: float | None = None,
    mf_compression_steel: float | None = None,
    mf_flanged: float | None = None,
) -> serviceability.DeflectionResult:
    """Check deflection using span/depth ratio (Level A).

    Args:
        span_mm: Clear span (mm).
        d_mm: Effective depth (mm).
        support_condition: Support condition string or enum.
        base_allowable_ld: Base L/d limit (optional).
        mf_tension_steel: Tension steel modification factor (optional).
        mf_compression_steel: Compression steel modification factor (optional).
        mf_flanged: Flanged beam modification factor (optional).

    Returns:
        DeflectionResult with computed L/d and allowable ratio.
    """

    return serviceability.check_deflection_span_depth(
        span_mm=span_mm,
        d_mm=d_mm,
        support_condition=support_condition,
        base_allowable_ld=base_allowable_ld,
        mf_tension_steel=mf_tension_steel,
        mf_compression_steel=mf_compression_steel,
        mf_flanged=mf_flanged,
    )


def check_crack_width(
    exposure_class: str = "moderate",
    limit_mm: float | None = None,
    acr_mm: float | None = None,
    cmin_mm: float | None = None,
    h_mm: float | None = None,
    x_mm: float | None = None,
    epsilon_m: float | None = None,
    fs_service_nmm2: float | None = None,
    es_nmm2: float = 200000.0,
    *,
    fy_nmm2: float | None = None,
    d_mm: float | None = None,
    cracking_harmful: bool = False,
) -> serviceability.CrackWidthResult:
    """Check crack width using an Annex-F-style estimate.

    Args:
        exposure_class: Exposure class string or enum.
        limit_mm: Supplied limit in mm, no higher than the exposure ceiling.
        acr_mm: Distance from point considered to nearest bar surface (mm).
        cmin_mm: Minimum cover to bar surface (mm).
        h_mm: Member depth (mm).
        x_mm: Neutral axis depth (mm).
        epsilon_m: Mean strain at the tension surface.
        fs_service_nmm2: Steel stress at service (N/mm²).
        es_nmm2: Modulus of elasticity of steel (N/mm²).

    Returns:
        CrackWidthResult with computed width and pass/fail.
    """

    return serviceability.check_crack_width(
        exposure_class=exposure_class,
        limit_mm=limit_mm,
        acr_mm=acr_mm,
        cmin_mm=cmin_mm,
        h_mm=h_mm,
        x_mm=x_mm,
        epsilon_m=epsilon_m,
        fs_service_nmm2=fs_service_nmm2,
        es_nmm2=es_nmm2,
        fy_nmm2=fy_nmm2,
        d_mm=d_mm,
        cracking_harmful=cracking_harmful,
    )


def check_compliance_report(
    cases: Sequence[dict[str, Any]],
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    deflection_defaults: DeflectionParams | None = None,
    crack_width_defaults: CrackWidthParams | None = None,
) -> ComplianceReport:
    """Run a multi-case IS 456 compliance report.

    Args:
        cases: List of dicts with at least `case_id`, `mu_knm`, `vu_kn` and
            optional `fy_transverse_nmm2` for a case-specific stirrup grade.
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Effective depth (mm).
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        d_dash_mm: Compression steel depth from top (mm).
        asv_mm2: Area of stirrup legs (mm²).
        pt_percent: Percentage steel for shear table lookup (optional).
        deflection_defaults: Default deflection params (optional).
        crack_width_defaults: Default crack width params (optional).

    Returns:
        ComplianceReport with per-case results and governing case.
    """

    if isinstance(cases, (str, bytes)) or not isinstance(cases, Sequence):
        raise ValueError("cases must be a non-empty sequence of mappings.")
    if not cases:
        raise ValueError("cases must contain at least one compliance case.")

    for name, value in (
        ("b_mm", b_mm),
        ("D_mm", D_mm),
        ("d_mm", d_mm),
        ("fck_nmm2", fck_nmm2),
        ("fy_nmm2", fy_nmm2),
        ("d_dash_mm", d_dash_mm),
        ("asv_mm2", asv_mm2),
    ):
        _require_finite_real(name, value)

    # Unit plausibility guards (catch common mistakes)
    _validate_plausibility(
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        b_mm=b_mm,
        d_mm=d_mm,
        D_mm=D_mm,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
    )
    _require_table_19_concrete_domain(fck_nmm2)

    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("each case must be a mapping.")
        _require_finite_real("mu_knm", case.get("mu_knm"))
        _require_finite_real("vu_kn", case.get("vu_kn"))
        fy_transverse_nmm2 = case.get("fy_transverse_nmm2")
        if fy_transverse_nmm2 is not None:
            _require_finite_real("fy_transverse_nmm2", fy_transverse_nmm2)
            if not 250 <= fy_transverse_nmm2 <= 500:
                raise ValueError("fy_transverse_nmm2 must be between 250 and 500 N/mm2")
        _validate_plausibility(
            mu_knm=case.get("mu_knm"),
            vu_kn=case.get("vu_kn"),
            ast_mm2_for_shear=case.get("ast_mm2_for_shear"),
        )
    return compliance.check_compliance_report(
        cases=cases,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        deflection_defaults=deflection_defaults,
        crack_width_defaults=crack_width_defaults,
    )


# ============================================================================
# Shear
# ============================================================================


def enhanced_shear_strength_is456(
    fck_nmm2: float,
    pt_percent: float,
    d_mm: float,
    av_mm: float,
) -> float:
    """Enhanced design shear strength for sections close to supports (IS 456 Cl 40.5.1).

    When a concentrated load is applied within 2d of the face of a support,
    the design shear strength τc may be enhanced to τc' = (2d/av) × τc,
    subject to τc' ≤ τc,max.

    The caller must establish concentrated-load applicability, check shear
    stress at the support face, and verify the anchorage provisions of Cl 40.5.

    Args:
        fck_nmm2: Characteristic concrete strength (N/mm²).
        pt_percent: Tension steel percentage (%).
        d_mm: Effective depth (mm). Must be > 0.
        av_mm: Distance from face of support to nearest edge of
            concentrated load (mm). Must be > 0.

    Returns:
        Enhanced shear strength τc' (N/mm²). If av ≥ 2d, returns base τc.

    Raises:
        DimensionError: If d_mm ≤ 0 or av_mm ≤ 0.
        ValueError: If an input is not finite or the Table 19 domain is exceeded.

    References:
        IS 456:2000, Cl. 40.5.1

    Examples:
        >>> tau_c_enhanced = enhanced_shear_strength_is456(
        ...     fck_nmm2=25.0,
        ...     pt_percent=0.5,
        ...     d_mm=450.0,
        ...     av_mm=300.0
        ... )
        >>> print(f"Enhanced τc: {tau_c_enhanced:.3f} N/mm²")
        Enhanced τc: 1.470 N/mm²
    """
    # Unit plausibility guards (catch common mistakes)
    _validate_plausibility(
        fck_nmm2=fck_nmm2,
        d_mm=d_mm,
        pt_percent=pt_percent,
    )
    _require_table_19_concrete_domain(fck_nmm2)

    return enhanced_shear_strength(
        fck=fck_nmm2,
        pt=pt_percent,
        d_mm=d_mm,
        av_mm=av_mm,
    )


# ============================================================================
# Core beam design functions
# ============================================================================


class _BeamDesignShearProjection(TypedDict):
    tau_v: float
    tau_c: float
    tau_c_max: float
    asv_required: float
    stirrup_spacing: float
    sv_max: float
    shear_capacity: float | None
    stirrups: dict[str, Any] | None


def _project_beam_design_shear(
    result: ComplianceCaseResult,
) -> _BeamDesignShearProjection | None:
    """Describe evaluated shear, using the calculation's resolved input basis."""
    shear = result.shear
    if shear is None:
        return None

    links = shear.stirrups
    # The design owner has already rechecked this exact pitch. Transport
    # must not reselect a pitch or reconstruct a second capacity.
    depth = float(result.design_inputs["d_mm"])
    return {
        "tau_v": shear.tau_v,
        "tau_c": shear.tau_c,
        "tau_c_max": shear.tau_c_max,
        "asv_required": (
            (
                links.required_rate_mm2_per_mm
                if result.torsion is not None
                else links.shear_rate_mm2_per_mm
            )
            if links
            else 0.0
        ),
        "stirrup_spacing": shear.spacing,
        "sv_max": links.geometric_limit_mm if links else min(0.75 * depth, 300.0),
        "shear_capacity": links.shear_capacity_kn if links and shear.is_safe else None,
        "stirrups": asdict(links) if links else None,
    }


def _design_beam_is456_calculation(
    *,
    units: str,
    case_id: str = "CASE-1",
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float | None,
    fck_nmm2: float,
    fy_nmm2: float,
    fy_transverse_nmm2: float | None = None,
    torsion_corner_bar_centres_mm: tuple[float, float] | None = None,
    d_dash_mm: float | None = None,
    asv_mm2: float | None = None,
    stirrup_legs: int | None = None,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    deflection_params: DeflectionParams | None = None,
    crack_width_params: CrackWidthParams | None = None,
    tu_knm: float = 0.0,
    cover_mm: float | None = None,
    stirrup_dia_mm: float | None = None,
    effective_depth_basis: (
        EffectiveDepthBasisV1 | CentroidCoverDepthBasisV1 | None
    ) = None,
    source_basis: ControlledSourceBasisV1 = BEAM_STRENGTH_SOURCE_BASIS,
) -> ComplianceCaseResult:
    """Design/check a single IS 456 beam case (strength + optional serviceability).

    This is a *public entrypoint* intended to stay stable even if internals evolve.

    Args:
        units: Units label (must be one of the IS456 aliases).
        case_id: Case identifier for reporting.
        mu_knm: Factored bending moment (kN·m).
        vu_kn: Factored shear (kN).
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Explicit effective depth (mm), mutually exclusive with
            ``effective_depth_basis``.
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        d_dash_mm: Compression steel depth from top (mm). When omitted it is
            derived from the complete effective-depth basis, or retains the
            historical 50 mm default for an explicit ``d_mm``.
        asv_mm2: Area of stirrup legs (mm²).
        pt_percent: Percentage steel for shear table lookup (optional).
        ast_mm2_for_shear: Use this Ast for shear table lookup (optional).
        deflection_params: Per-case deflection params (optional).
        crack_width_params: Per-case crack width params (optional).
        tu_knm: Factored torsional moment (kN·m). Zero preserves the
            flexure/shear-only route.
        cover_mm: Clear cover (mm), required when ``tu_knm > 0``.
        stirrup_dia_mm: Physical diameter in mm. Defaults to the effective-depth
            basis, or 8 mm with torsion. An area-only calculation without a
            link specification retains the historical 100 mm² assumption.
        stirrup_legs: Active vertical legs. Defaults to two with a diameter.
            Torsion requires a two-legged closed link.
        effective_depth_basis: Complete cover/stirrup/tension-bar basis used to
            derive ``d_mm`` without transport-specific arithmetic.

    Returns:
        ComplianceCaseResult with flexure, shear, and optional serviceability checks.

    Raises:
        ValueError: If units is not one of the accepted IS456 aliases.

    Units (IS456):
    - Mu: kN·m (factored)
    - Vu: kN (factored)
    - Tu: kN·m (factored)
    - b_mm, D_mm, d_mm, d_dash_mm: mm
    - fck_nmm2, fy_nmm2: N/mm² (MPa)

    Example:
        result = design_beam_is456(
            units="IS456",
            case_id="DL+LL",
            mu_knm=150,
            vu_kn=100,
            b_mm=300,
            D_mm=500,
            d_mm=450,
            fck_nmm2=25,
            fy_nmm2=500,
        )
    """

    _require_is456_units(units)
    require_nonblank_string(case_id, "case_id")
    depth_resolution = resolve_effective_depth_v1(
        D_mm=D_mm,
        d_mm=d_mm,
        effective_depth_basis=effective_depth_basis,
    )
    d_mm = depth_resolution.d_mm
    _require_finite_real("tu_knm", tu_knm)
    if isinstance(effective_depth_basis, EffectiveDepthBasisV1):
        depth_diameter = effective_depth_basis.stirrup_diameter_mm
        if stirrup_dia_mm is not None and stirrup_dia_mm != depth_diameter:
            raise ValueError("stirrup_dia_mm conflicts with effective_depth_basis")
        stirrup_dia_mm = depth_diameter
    if stirrup_dia_mm is not None or stirrup_legs is not None or tu_knm > 0:
        stirrup_dia_mm = 8.0 if stirrup_dia_mm is None else stirrup_dia_mm
        stirrup_legs = 2 if stirrup_legs is None else stirrup_legs
    asv_mm2 = _resolve_stirrup_area_mm2(
        asv_mm2, stirrup_dia_mm, stirrup_legs, tu_knm > 0
    )
    if d_dash_mm is None:
        if tu_knm > 0:
            raise ValueError(
                "TORSION_OPPOSITE_DEPTH_REQUIRED: supply explicit d_dash_mm; "
                "opposite-face depth must not be inferred from tension cover or 50 mm."
            )
        d_dash_mm = D_mm - d_mm if effective_depth_basis is not None else 50.0

    for name, value in (
        ("mu_knm", mu_knm),
        ("vu_kn", vu_kn),
        ("b_mm", b_mm),
        ("D_mm", D_mm),
        ("d_mm", d_mm),
        ("fck_nmm2", fck_nmm2),
        ("fy_nmm2", fy_nmm2),
        ("d_dash_mm", d_dash_mm),
        ("asv_mm2", asv_mm2),
        ("tu_knm", tu_knm),
    ):
        _require_finite_real(name, value)

    if tu_knm < 0:
        raise ValueError("tu_knm must be >= 0.")

    if tu_knm > 0:
        if cover_mm is None:
            raise ValueError(
                "TORSION_SCOPE_HOLD: cover_mm is required when tu_knm > 0."
            )
        _require_finite_real("cover_mm", cover_mm)
        assert stirrup_dia_mm is not None
        if not 15 <= fck_nmm2 <= 40:
            raise ValueError(
                "TORSION_SCOPE_HOLD: primary-route torsion is limited to "
                "fck_nmm2 from 15 to 40 N/mm²."
            )
        if fy_nmm2 > 500:
            raise ValueError(
                "TORSION_SCOPE_HOLD: primary-route torsion is limited to "
                "fy_nmm2 <= 500 N/mm²."
            )
        if cover_mm <= 0 or stirrup_dia_mm <= 0:
            raise ValueError(
                "TORSION_SCOPE_HOLD: cover_mm and stirrup_dia_mm must be positive."
            )
        b1_mm = b_mm - 2 * (cover_mm + stirrup_dia_mm / 2)
        d1_mm = D_mm - 2 * (cover_mm + stirrup_dia_mm / 2)
        if b1_mm <= 0 or d1_mm <= 0:
            raise ValueError(
                "TORSION_SCOPE_HOLD: cover and stirrup diameter leave no positive "
                "closed-stirrup core."
            )

    # Unit plausibility guards (catch common mistakes)
    _validate_plausibility(
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        b_mm=b_mm,
        d_mm=d_mm,
        D_mm=D_mm,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
    )
    _require_table_19_concrete_domain(fck_nmm2)

    if (
        crack_width_params is not None
        and cover_mm is not None
        and stirrup_dia_mm is not None
    ):
        cmin = crack_width_params.get("cmin_mm")
        if cmin is not None and cmin < cover_mm + stirrup_dia_mm:
            raise ValueError(
                "crack_width_params.cmin_mm must include cover to the longitudinal bars inside the links."
            )
    result = compliance.check_compliance_case(
        case_id=case_id,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        fy_transverse_nmm2=fy_transverse_nmm2,
        torsion_corner_bar_centres_mm=torsion_corner_bar_centres_mm,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
        deflection_params=deflection_params,
        crack_width_params=crack_width_params,
        tu_knm=tu_knm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_legs=stirrup_legs,
    )
    result.effective_depth_resolution = depth_resolution.to_dict()
    from structural_lib.services.evidence import (
        build_beam_evidence_envelope,
        build_beam_result_envelope,
    )

    def _parameter_mapping(value: object | None) -> dict[str, Any] | None:
        if value is None:
            return None
        if is_dataclass(value) and not isinstance(value, type):
            return asdict(value)
        model_dump = getattr(value, "model_dump", None)
        if callable(model_dump):
            return dict(model_dump(exclude_none=True))
        if isinstance(value, dict):
            return dict(value)
        raise TypeError("Serviceability parameters must expose a mapping contract.")

    result.design_inputs = {
        "units": units,
        "case_id": case_id,
        "mu_knm": mu_knm,
        "vu_kn": vu_kn,
        "b_mm": b_mm,
        "D_mm": D_mm,
        "d_mm": d_mm,
        "fck_nmm2": fck_nmm2,
        "fy_nmm2": fy_nmm2,
        "d_dash_mm": d_dash_mm,
        "asv_mm2": asv_mm2,
        "pt_percent": pt_percent,
        "ast_mm2_for_shear": ast_mm2_for_shear,
        "tu_knm": tu_knm,
        "cover_mm": cover_mm,
        "stirrup_dia_mm": stirrup_dia_mm,
        **({"stirrup_legs": stirrup_legs} if stirrup_legs is not None else {}),
        "include_serviceability": (
            deflection_params is not None or crack_width_params is not None
        ),
        "deflection_params": _parameter_mapping(deflection_params),
        "crack_width_params": _parameter_mapping(crack_width_params),
        **(
            {"fy_transverse_nmm2": fy_transverse_nmm2}
            if fy_transverse_nmm2 is not None
            else {}
        ),
        **(
            {"torsion_corner_bar_centres_mm": torsion_corner_bar_centres_mm}
            if torsion_corner_bar_centres_mm is not None
            else {}
        ),
    }
    evidence = build_beam_evidence_envelope(
        source_basis=source_basis,
        inputs=result.design_inputs,
        is_ok=result.is_ok,
        governing_utilization=result.governing_utilization,
        utilizations=result.utilizations,
    )
    result.result_envelope = build_beam_result_envelope(
        is_ok=result.is_ok,
        evidence=evidence,
    ).to_dict()
    return result


def design_beam_is456(
    *,
    units: str,
    case_id: str = "CASE-1",
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float | None,
    fck_nmm2: float,
    fy_nmm2: float,
    fy_transverse_nmm2: float | None = None,
    torsion_corner_bar_centres_mm: tuple[float, float] | None = None,
    d_dash_mm: float | None = None,
    asv_mm2: float | None = None,
    stirrup_legs: int | None = None,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    deflection_params: DeflectionParams | None = None,
    crack_width_params: CrackWidthParams | None = None,
    tu_knm: float = 0.0,
    cover_mm: float | None = None,
    stirrup_dia_mm: float | None = None,
    effective_depth_basis: (
        EffectiveDepthBasisV1 | CentroidCoverDepthBasisV1 | None
    ) = None,
) -> ComplianceCaseResult:
    """Compatibility signature delegating to the canonical beam service owner."""

    from structural_lib.services.canonical_beam import design_compatibility

    return design_compatibility(
        units=units,
        case_id=case_id,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        fy_transverse_nmm2=fy_transverse_nmm2,
        torsion_corner_bar_centres_mm=torsion_corner_bar_centres_mm,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
        deflection_params=deflection_params,
        crack_width_params=crack_width_params,
        tu_knm=tu_knm,
        cover_mm=cover_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_legs=stirrup_legs,
        effective_depth_basis=effective_depth_basis,
    )


def design_flanged_beam_is456(
    *,
    units: str,
    case_id: str = "CASE-1",
    beam_type: str,
    moment_region: str,
    load_case_basis: str,
    mu_knm: float,
    vu_kn: float,
    bw_mm: float,
    D_mm: float,
    d_mm: float,
    span_mm: float,
    flange_thickness_mm: float,
    flange_overhang_left_mm: float,
    flange_overhang_right_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    deflection_params: DeflectionParams | None = None,
    crack_width_params: CrackWidthParams | None = None,
    tu_knm: float = 0.0,
    torsion_redistribution_basis: str | None = None,
) -> FlangedBeamDesignResult:
    """Design one bounded sagging T-beam case per IS 456:2000.

    The route composes maintained effective-flange-width, flanged-flexure,
    web-shear, and optional Level-A serviceability calculations.  It consumes
    already-factored actions; it does not generate or validate a load envelope.

    Args:
        units: IS 456 unit-system label.
        case_id: Stable caller-provided case identity.
        beam_type: Must be ``"T"`` for this benchmarked route.
        moment_region: Must be ``"sagging"`` (flange in compression).
        load_case_basis: ``"single_factored_case"`` or
            ``"supplied_governing_envelope"``.
        mu_knm: Supplied factored sagging bending moment (kN·m).
        vu_kn: Supplied factored shear force (kN).
        bw_mm: Web width (mm); also governs the shear-stress calculation.
        D_mm: Overall beam depth (mm).
        d_mm: Effective depth (mm).
        span_mm: Effective span used for flange-width calculation (mm).
        flange_thickness_mm: Compression flange thickness (mm).
        flange_overhang_left_mm: Physical flange beyond the web, left (mm).
        flange_overhang_right_mm: Physical flange beyond the web, right (mm).
        fck_nmm2: Concrete characteristic strength (N/mm²).
        fy_nmm2: Reinforcement yield strength (N/mm²).
        d_dash_mm: Compression-steel depth (mm).
        asv_mm2: Area of stirrup legs used by the shear design (mm²).
        pt_percent: Optional tension-steel percentage for shear lookup (%).
        ast_mm2_for_shear: Optional supplied tension steel for shear lookup (mm²).
        deflection_params: Explicit maintained span/depth inputs, if evaluated.
        crack_width_params: Explicit maintained Annex F inputs, if evaluated.
        tu_knm: Must remain zero; flanged torsion is outside this route.
        torsion_redistribution_basis: Must remain ``None``; compatibility versus
            equilibrium redistribution is outside this route.

    Returns:
        A provenance-bearing composed result with explicit geometry and holds.

    Supported boundary:
        Monolithic T-beams in positive/sagging bending with both flange
        overhangs present.  L-beams, hogging, hollow/box, deep, prestressed,
        axially loaded, flanged-torsion, load-envelope generation, and composed
        flanged detailing are excluded.
    """

    _require_is456_units(units)
    numeric_inputs = (
        ("mu_knm", mu_knm),
        ("vu_kn", vu_kn),
        ("bw_mm", bw_mm),
        ("D_mm", D_mm),
        ("d_mm", d_mm),
        ("span_mm", span_mm),
        ("flange_thickness_mm", flange_thickness_mm),
        ("flange_overhang_left_mm", flange_overhang_left_mm),
        ("flange_overhang_right_mm", flange_overhang_right_mm),
        ("fck_nmm2", fck_nmm2),
        ("fy_nmm2", fy_nmm2),
        ("d_dash_mm", d_dash_mm),
        ("asv_mm2", asv_mm2),
        ("tu_knm", tu_knm),
    )
    for name, value in numeric_inputs:
        _require_finite_real(name, value)

    normalized_type = beam_type.strip().upper()
    if normalized_type not in {"T", "FLANGED_T", "T_BEAM"}:
        raise ValueError(
            "FLANGED_SECTION_SCOPE_HOLD: INDIA-1A currently supports only "
            "the independently benchmarked T-beam route; L-beams are held."
        )
    if moment_region.strip().lower() != "sagging":
        raise ValueError(
            "FLANGED_MOMENT_SCOPE_HOLD: the flange must be in compression; "
            "hogging/flange-in-tension cases are held."
        )
    normalized_basis = load_case_basis.strip().lower()
    allowed_bases = {"single_factored_case", "supplied_governing_envelope"}
    if normalized_basis not in allowed_bases:
        raise ValueError(
            "LOAD_ENVELOPE_SCOPE_HOLD: provide already-factored actions as "
            "single_factored_case or supplied_governing_envelope; this route "
            "does not generate a load envelope."
        )
    if tu_knm != 0:
        raise ValueError(
            "FLANGED_TORSION_SCOPE_HOLD: the maintained torsion model is "
            "limited to ordinary solid rectangular beams."
        )
    if torsion_redistribution_basis is not None:
        raise ValueError(
            "TORSION_REDISTRIBUTION_SCOPE_HOLD: compatibility-versus-equilibrium "
            "torsion redistribution is outside this route."
        )
    if mu_knm < 0 or vu_kn < 0:
        raise ValueError("mu_knm and vu_kn must be non-negative supplied actions.")
    if flange_overhang_left_mm <= 0 or flange_overhang_right_mm <= 0:
        raise ValueError(
            "FLANGED_SECTION_SCOPE_HOLD: a T-beam requires positive flange "
            "overhangs on both sides of the web."
        )

    _validate_plausibility(
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        b_mm=bw_mm,
        d_mm=d_mm,
        D_mm=D_mm,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
    )
    _require_table_19_concrete_domain(fck_nmm2)

    if deflection_params is not None:
        if float(deflection_params.get("span_mm", -1.0)) != float(span_mm):
            raise ValueError(
                "SERVICEABILITY_GEOMETRY_HOLD: deflection span_mm must match "
                "the effective span used by the flanged route."
            )
        if float(deflection_params.get("d_mm", -1.0)) != float(d_mm):
            raise ValueError(
                "SERVICEABILITY_GEOMETRY_HOLD: deflection d_mm must match the "
                "flanged-route effective depth."
            )
    if crack_width_params is not None:
        if float(crack_width_params.get("h_mm", -1.0)) != float(D_mm):
            raise ValueError(
                "SERVICEABILITY_GEOMETRY_HOLD: crack-width h_mm must match "
                "the flanged-route overall depth."
            )

    bf_geometric_mm = bw_mm + flange_overhang_left_mm + flange_overhang_right_mm
    bf_effective_mm = flexure.calculate_effective_flange_width(
        bw_mm=bw_mm,
        span_mm=span_mm,
        df_mm=flange_thickness_mm,
        flange_overhang_left_mm=flange_overhang_left_mm,
        flange_overhang_right_mm=flange_overhang_right_mm,
        beam_type=BeamType.FLANGED_T,
    )
    design = compliance.check_compliance_case(
        case_id=case_id,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        b_mm=bw_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
        deflection_params=deflection_params,
        crack_width_params=crack_width_params,
        beam_type=BeamType.FLANGED_T,
        bf_mm=bf_effective_mm,
        Df_mm=flange_thickness_mm,
    )

    return FlangedBeamDesignResult(
        design=design,
        beam_type="FLANGED_T",
        moment_region="SAGGING",
        load_case_basis=normalized_basis.upper(),
        bw_mm=bw_mm,
        bf_geometric_mm=bf_geometric_mm,
        bf_effective_mm=bf_effective_mm,
        Df_mm=flange_thickness_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        span_mm=span_mm,
        source="IS 456:2000",
        clause_refs={
            "effective_flange_width": "IS 456 Cl 23.1.2",
            "flexure": "IS 456 Cl 38.1 and Annex G",
            "shear": "IS 456 Cl 40",
            "deflection": "IS 456 Cl 23.2",
            "crack_width": "IS 456 Annex F",
        },
        assumptions=(
            "The supplied actions are already factored and are not generated by this workflow.",
            "The flange is monolithic and in compression under sagging bending.",
            "Shear stress and reinforcement are evaluated using the web width bw_mm.",
        ),
        holds=(
            "Load-envelope generation and completeness validation are excluded.",
            "L-beam and hogging/flange-in-tension flexure are excluded.",
            "Flanged torsion and compatibility-versus-equilibrium redistribution are excluded.",
            "Hollow/box, deep, prestressed, and axially loaded beams are excluded.",
            "Composed flanged detailing is not included in this workflow.",
        ),
        is_ok=design.is_ok,
    )


def check_beam_is456(
    *,
    units: str,
    cases: Sequence[dict[str, Any]],
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    deflection_defaults: DeflectionParams | None = None,
    crack_width_defaults: CrackWidthParams | None = None,
) -> ComplianceReport:
    """Run an IS 456 compliance report across multiple cases.

    This is the stable multi-case entrypoint for IS456.

    Args:
        units: Units label (must be one of the IS456 aliases).
        cases: List of dicts with at least `case_id`, `mu_knm`, `vu_kn`.
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Effective depth (mm).
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        d_dash_mm: Compression steel depth from top (mm).
        asv_mm2: Area of stirrup legs (mm²).
        pt_percent: Percentage steel for shear table lookup (optional).
        deflection_defaults: Default deflection params (optional).
        crack_width_defaults: Default crack width params (optional).

    Returns:
        ComplianceReport with per-case results and governing case.

    Raises:
        ValueError: If units is not one of the accepted IS456 aliases.

    Example:
        cases = [
            {"case_id": "DL+LL", "mu_knm": 80, "vu_kn": 60},
            {"case_id": "1.5(DL+LL)", "mu_knm": 120, "vu_kn": 90},
        ]
        report = check_beam_is456(
            units="IS456",
            cases=cases,
            b_mm=300,
            D_mm=500,
            d_mm=450,
            fck_nmm2=25,
            fy_nmm2=500,
        )
    """

    _require_is456_units(units)

    if isinstance(cases, (str, bytes)) or not isinstance(cases, Sequence):
        raise ValueError("cases must be a non-empty sequence of mappings.")
    if not cases:
        raise ValueError("cases must contain at least one load case.")
    for case in cases:
        if not isinstance(case, dict):
            raise ValueError("each case must be a mapping.")
        require_nonblank_string(case.get("case_id"), "case_id")
    return check_compliance_report(
        cases=cases,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        pt_percent=pt_percent,
        deflection_defaults=deflection_defaults,
        crack_width_defaults=crack_width_defaults,
    )


def detail_beam_is456(
    *,
    units: str,
    beam_id: str,
    story: str,
    b_mm: float,
    D_mm: float,
    span_mm: float,
    cover_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    ast_start_mm2: float,
    ast_mid_mm2: float,
    ast_end_mm2: float,
    asc_start_mm2: float = 0.0,
    asc_mid_mm2: float = 0.0,
    asc_end_mm2: float = 0.0,
    stirrup_dia_mm: float = 8.0,
    stirrup_spacing_start_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    stirrup_spacing_end_mm: float = 150.0,
    is_seismic: bool = False,
    preferred_tension_bar_dia_mm: float | None = None,
    preferred_compression_bar_dia_mm: float | None = None,
    nominal_top_steel_ratio: float = 0.25,
    stirrup_legs: int | None = None,
    torsion_primary_required_mm2: float | None = None,
    torsion_opposite_required_mm2: float = 0.0,
    torsion_max_stirrup_spacing_mm: float | None = None,
    side_face_bar_dia_mm: float | None = None,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> detailing.BeamDetailingResult:
    """Create IS456/SP34 detailing outputs from design Ast/Asc and stirrups.

    Args:
        units: Units label (must be one of the IS456 aliases).
        beam_id: Beam identifier.
        story: Story/level name.
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        span_mm: Beam span (mm).
        cover_mm: Clear cover (mm).
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        ast_start_mm2: Tension steel at start (mm²).
        ast_mid_mm2: Tension steel at midspan (mm²).
        ast_end_mm2: Tension steel at end (mm²).
        asc_start_mm2: Compression steel at start (mm²).
        asc_mid_mm2: Compression steel at midspan (mm²).
        asc_end_mm2: Compression steel at end (mm²).
        stirrup_dia_mm: Stirrup diameter (mm).
        stirrup_spacing_start_mm: Stirrup spacing at start (mm).
        stirrup_spacing_mid_mm: Stirrup spacing at midspan (mm).
        stirrup_spacing_end_mm: Stirrup spacing at end (mm).
        is_seismic: Apply IS 13920 detailing rules if True.
        preferred_tension_bar_dia_mm: First explicit tension diameter to try.
        preferred_compression_bar_dia_mm: First explicit top diameter to try.
        nominal_top_steel_ratio: Drafting ratio used when calculated Asc is zero.
        stirrup_legs: Explicit legs, or compatibility auto-selection when omitted.
        torsion_primary_required_mm2: Me1-face longitudinal demand, if applicable.
        torsion_opposite_required_mm2: Me2 opposite-face demand (mm²).
        torsion_max_stirrup_spacing_mm: Calculated torsion spacing limit (mm).
        side_face_bar_dia_mm: Additional longitudinal side-face diameter (mm).
        primary_tension_face: Physical face carrying the Ast/Me1 demand.

    Returns:
        BeamDetailingResult with bars, stirrups, and development lengths.
    """

    _require_is456_units(units)

    _validate_detailing_boundary(
        beam_id=beam_id,
        story=story,
        b_mm=b_mm,
        D_mm=D_mm,
        span_mm=span_mm,
        cover_mm=cover_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_spacing_start_mm=stirrup_spacing_start_mm,
        stirrup_spacing_mid_mm=stirrup_spacing_mid_mm,
        stirrup_spacing_end_mm=stirrup_spacing_end_mm,
        is_seismic=is_seismic,
        reinforcement={
            "ast_start_mm2": ast_start_mm2,
            "ast_mid_mm2": ast_mid_mm2,
            "ast_end_mm2": ast_end_mm2,
            "asc_start_mm2": asc_start_mm2,
            "asc_mid_mm2": asc_mid_mm2,
            "asc_end_mm2": asc_end_mm2,
        },
    )

    # Unit plausibility guards (catch common mistakes)
    _validate_plausibility(
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        b_mm=b_mm,
        D_mm=D_mm,
    )

    return detailing.create_beam_detailing(
        beam_id=beam_id,
        story=story,
        b=b_mm,
        D=D_mm,
        span=span_mm,
        cover=cover_mm,
        fck=fck_nmm2,
        fy=fy_nmm2,
        ast_start=ast_start_mm2,
        ast_mid=ast_mid_mm2,
        ast_end=ast_end_mm2,
        asc_start=asc_start_mm2,
        asc_mid=asc_mid_mm2,
        asc_end=asc_end_mm2,
        stirrup_dia=stirrup_dia_mm,
        stirrup_spacing_start=stirrup_spacing_start_mm,
        stirrup_spacing_mid=stirrup_spacing_mid_mm,
        stirrup_spacing_end=stirrup_spacing_end_mm,
        is_seismic=is_seismic,
        preferred_tension_bar_dia=preferred_tension_bar_dia_mm,
        preferred_compression_bar_dia=preferred_compression_bar_dia_mm,
        nominal_top_steel_ratio=nominal_top_steel_ratio,
        stirrup_legs=stirrup_legs,
        torsion_primary_required=torsion_primary_required_mm2,
        torsion_opposite_required=torsion_opposite_required_mm2,
        torsion_max_stirrup_spacing=torsion_max_stirrup_spacing_mm,
        side_face_bar_dia=side_face_bar_dia_mm,
        primary_tension_face=primary_tension_face,
    )


def _design_and_detail_beam_is456_calculation(
    *,
    units: str,
    beam_id: str,
    story: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float | None = None,
    cover_mm: float = 40.0,
    fck_nmm2: float = 25.0,
    fy_nmm2: float = 500.0,
    d_dash_mm: float = 50.0,
    asv_mm2: float | None = None,
    stirrup_dia_mm: float = 8.0,
    stirrup_spacing_support_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    is_seismic: bool = False,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
    stirrup_spacing_end_mm: float | None = None,
    case_id: str | None = None,
    case_report: ComplianceReport | None = None,
) -> DesignAndDetailResult:
    """Design AND detail a beam in one call (IS 456:2000).

    This is a convenience function that combines design_beam_is456() and
    detail_beam_is456() into a single call. It:
    1. Designs the beam (flexure + shear checks per IS 456)
    2. Extracts required steel areas from design
    3. Creates detailing with bar arrangements per SP 34

    This eliminates the need to manually extract Ast from design and pass
    it to the detailing function - perfect for quick prototyping and
    Streamlit dashboards.

    Args:
        units: Units label (must be one of the IS456 aliases).
        beam_id: Beam identifier (e.g., "B1", "FB-101").
        story: Story/level name (e.g., "GF", "1F").
        span_mm: Beam span (mm).
        mu_knm: Factored bending moment (kN·m).
        vu_kn: Factored shear (kN).
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Strength effective depth (mm), which must match the generated
            single-layer tension-bar centroid. None retains the preliminary
            D_mm - cover_mm estimate, which cannot itself establish that match.
        cover_mm: Clear cover (mm). Default: 40mm.
        fck_nmm2: Concrete strength (N/mm²). Default: 25.
        fy_nmm2: Steel yield strength (N/mm²). Default: 500.
        d_dash_mm: Compression steel depth (mm). Default: 50.
        asv_mm2: Optional minimum area of the installed stirrup legs (mm²).
        stirrup_dia_mm: Stirrup diameter (mm). Default: 8.
        stirrup_spacing_support_mm: Stirrup spacing at supports (mm). Default: 150.
        stirrup_spacing_mid_mm: Stirrup spacing at midspan (mm). Default: 200.
        is_seismic: Apply IS 13920 detailing if True. Default: False.
        primary_tension_face: Physical face carrying the primary Ast demand.
        stirrup_spacing_end_mm: End support spacing (mm). Defaults to the start.
        case_id: Load case label. Defaults to the beam and story label.

    Returns:
        DesignAndDetailResult with:
            - design: ComplianceCaseResult (flexure, shear, serviceability)
            - detailing: BeamDetailingResult (bars, stirrups, Ld, lap)
            - geometry: Dict of geometric properties
            - materials: Dict of material properties
            - is_ok: True if design is safe and detailing is valid
            - summary(): Human-readable summary

    Example:
        >>> result = design_and_detail_beam_is456(
        ...     units="IS456",
        ...     beam_id="B1",
        ...     story="GF",
        ...     span_mm=5000,
        ...     mu_knm=150,
        ...     vu_kn=80,
        ...     b_mm=300,
        ...     D_mm=500,
        ...     d_mm=444,
        ...     fck_nmm2=25,
        ...     fy_nmm2=500,
        ... )
        >>> print(result.summary())
        'B1@GF: 300×500mm, Ast=900mm², OK'
        >>> print(f"Tension steel: {result.design.flexure.ast_required:.0f} mm²")
        >>> print(f"Bottom bars: {result.detailing.bottom_bars}")

    See Also:
        - design_beam_is456(): Design-only (returns ComplianceCaseResult)
        - detail_beam_is456(): Detailing-only (requires Ast as input)
    """
    _require_is456_units(units)
    end_spacing = (
        stirrup_spacing_support_mm
        if stirrup_spacing_end_mm is None
        else stirrup_spacing_end_mm
    )

    _validate_detailing_boundary(
        beam_id=beam_id,
        story=story,
        b_mm=b_mm,
        D_mm=D_mm,
        span_mm=span_mm,
        cover_mm=cover_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_spacing_start_mm=stirrup_spacing_support_mm,
        stirrup_spacing_mid_mm=stirrup_spacing_mid_mm,
        stirrup_spacing_end_mm=end_spacing,
        is_seismic=is_seismic,
    )
    require_positive_real(d_dash_mm, "d_dash_mm")
    if asv_mm2 is not None:
        require_positive_real(asv_mm2, "asv_mm2")

    # Preserve the preliminary estimate; final generated geometry is checked below.
    if d_mm is None:
        d_mm = D_mm - cover_mm

    # Step 1: Design the beam
    design_result = design_beam_is456(
        units=units,
        case_id=case_id if case_id is not None else f"{beam_id}@{story}",
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        d_dash_mm=d_dash_mm,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_legs=detailing.get_stirrup_legs(b_mm),
    )

    # Step 2: Extract steel areas from design
    # For simplicity, use same Ast at all zones (conservative for gravity loads)
    ast_required = design_result.flexure.Ast_required
    asc_required = design_result.flexure.Asc_required

    # Step 3: Create detailing
    detail_result = detail_beam_is456(
        units=units,
        beam_id=beam_id,
        story=story,
        b_mm=b_mm,
        D_mm=D_mm,
        span_mm=span_mm,
        cover_mm=cover_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        ast_start_mm2=ast_required,
        ast_mid_mm2=ast_required,
        ast_end_mm2=ast_required,
        asc_start_mm2=asc_required,
        asc_mid_mm2=asc_required,
        asc_end_mm2=asc_required,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_spacing_start_mm=stirrup_spacing_support_mm,
        stirrup_spacing_mid_mm=stirrup_spacing_mid_mm,
        stirrup_spacing_end_mm=end_spacing,
        is_seismic=is_seismic,
        primary_tension_face=primary_tension_face,
    )

    if case_report is not None:
        detail_result = _check_case_layout(
            detail_result,
            case_report,
            d_mm=d_mm,
            d_dash_mm=d_dash_mm,
            fck_nmm2=fck_nmm2,
            fy_nmm2=fy_nmm2,
            assumed_asv_mm2=max(asv_mm2 or 0.0, design_result.design_inputs["asv_mm2"]),
        )
        # A selected sizing row must never be recycled as the complete request.
        design_result.design_inputs["member_case_ids"] = [
            row.case_id for row in case_report.cases
        ]
    else:
        detail_result = _verify_generated_detailing(
            detail_result,
            strength_passed=design_result.is_ok,
            d_mm=d_mm,
            d_dash_mm=d_dash_mm,
            compression_required_mm2=asc_required,
            # The compatibility route accepts an additional minimum installed area.
            assumed_asv_mm2=max(asv_mm2 or 0.0, design_result.design_inputs["asv_mm2"]),
            maximum_spacing_mm=design_result.shear.spacing,
            flexural_ast_mm2=ast_required,
            moment_knm=mu_knm,
            shear_kn=vu_kn,
            fck_nmm2=fck_nmm2,
            fy_nmm2=fy_nmm2,
            primary_tension_face=primary_tension_face,
        ).detailing

    # Combine results
    is_ok = design_result.is_ok and detail_result.is_valid
    remarks_parts = []
    if case_report is not None:
        remarks_parts.append(
            "All cases verified."
            if is_ok
            else "Layout rejected for the submitted cases."
        )
    elif design_result.remarks:
        remarks_parts.append(design_result.remarks)
    if detail_result.remarks:
        remarks_parts.append(detail_result.remarks)

    return DesignAndDetailResult(
        beam_id=beam_id,
        story=story,
        design=design_result,
        detailing=detail_result,
        geometry={
            "b_mm": b_mm,
            "D_mm": D_mm,
            "d_mm": d_mm,
            "span_mm": span_mm,
            "cover_mm": cover_mm,
        },
        materials={
            "fck_nmm2": fck_nmm2,
            "fy_nmm2": fy_nmm2,
        },
        is_ok=is_ok,
        remarks="; ".join(remarks_parts) if remarks_parts else "",
    )


def design_and_detail_beam_is456(
    *,
    units: str,
    beam_id: str,
    story: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float | None = None,
    cover_mm: float = 40.0,
    fck_nmm2: float = 25.0,
    fy_nmm2: float = 500.0,
    d_dash_mm: float = 50.0,
    asv_mm2: float | None = None,
    stirrup_dia_mm: float = 8.0,
    stirrup_spacing_support_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    is_seismic: bool = False,
    primary_tension_face: Literal["TOP", "BOTTOM"] = "BOTTOM",
) -> DesignAndDetailResult:
    """Compatibility signature delegating to the canonical beam service owner."""

    from structural_lib.services.canonical_beam import (
        design_and_detail_compatibility,
    )

    return design_and_detail_compatibility(
        units=units,
        beam_id=beam_id,
        story=story,
        span_mm=span_mm,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        cover_mm=cover_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        stirrup_dia_mm=stirrup_dia_mm,
        stirrup_spacing_support_mm=stirrup_spacing_support_mm,
        stirrup_spacing_mid_mm=stirrup_spacing_mid_mm,
        is_seismic=is_seismic,
        primary_tension_face=primary_tension_face,
    )


design_beam_is456.__dict__["__compatibility__"] = {
    "status": "DELEGATING_COMPATIBILITY_SHIM",
    "canonical_target": "structural_lib.design.is456.beam.design",
    "removal_schedule": None,
}
design_and_detail_beam_is456.__dict__["__compatibility__"] = {
    "status": "DELEGATING_COMPATIBILITY_SHIM",
    "canonical_target": "structural_lib.design.is456.beam.design_and_detail",
    "removal_schedule": None,
}


# ============================================================================
# Smart features
# ============================================================================


def optimize_beam_cost(
    *,
    units: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    cost_profile: CostProfile | None = None,
    cover_mm: int | None = None,
    effective_depth_deduction_mm: float | None = None,
    fck_nmm2: int | None = None,
    fy_nmm2: int | None = None,
    constraints: OptimizationConstraints | None = None,
    asv_mm2: float = 100.53,
    max_alternatives: int = 3,
) -> CostOptimizationResult:
    """Find the lowest-priced singly reinforced section on the supplied sizing grid.

    Checks rectangular flexure and shear at the specified depth deduction.
    Verify actual placement, service and connections before design use.

    Args:
        units: Units label (must be one of the IS456 aliases).
        span_mm: Beam span (mm).
        mu_knm: Factored bending moment (kNm).
        vu_kn: Factored shear force (kN).
        cost_profile: Regional cost data (defaults to India CPWD 2023).
        cover_mm: Compatibility name for ``D - d``. If both deduction inputs
            are omitted, the legacy 40 mm value is retained.
        effective_depth_deduction_mm: Explicit total deduction from overall to
            effective depth, including clear cover, stirrup diameter, and half
            the longitudinal-bar diameter. Do not pass with ``cover_mm``.

    Returns:
        CostOptimizationResult with:
            - optimal_design: Best design found
            - baseline_cost: Conservative design cost for comparison
            - savings_amount: Cost saved (currency units)
            - savings_percent: Percentage saved
            - alternatives: List of next 3 cheapest designs
            - candidates_evaluated: Total candidates evaluated
            - candidates_valid: Number of valid candidates
            - computation_time_sec: Time taken for optimization

    Example:
        >>> result = optimize_beam_cost(
        ...     units="IS456",
        ...     span_mm=5000,
        ...     mu_knm=120,
        ...     vu_kn=80
        ... )
        >>> print(result.summary())
        'Optimal: 300×500mm, Cost: INR45,230, Savings: 18.5%'
        >>> print(f"Width: {result.optimal_design.b_mm}mm")
        >>> print(f"Savings: {result.savings_percent:.1f}%")
    """

    _require_is456_units(units)

    if cover_mm is not None and effective_depth_deduction_mm is not None:
        raise ValueError(
            "Specify effective_depth_deduction_mm or compatibility cover_mm, not both."
        )
    depth_deduction_mm = (
        effective_depth_deduction_mm
        if effective_depth_deduction_mm is not None
        else (cover_mm if cover_mm is not None else 40)
    )

    from structural_lib.insights import cost_optimization

    result = cost_optimization.optimize_beam_design(
        span_mm=span_mm,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        cost_profile=cost_profile,
        effective_depth_deduction_mm=depth_deduction_mm,
        fck_options=(fck_nmm2,) if fck_nmm2 is not None else (25, 30),
        fy_options=(fy_nmm2,) if fy_nmm2 is not None else (500,),
        constraints=constraints,
        asv_mm2=asv_mm2,
        max_alternatives=max_alternatives,
    )

    # Convert internal result to CostOptimizationResult
    def _to_cost_breakdown(breakdown: Any) -> CostBreakdown:
        """Convert internal cost breakdown to CostBreakdown."""
        return CostBreakdown(
            concrete_cost=breakdown.concrete_cost,
            steel_cost=breakdown.steel_cost,
            formwork_cost=breakdown.formwork_cost,
            labor_adjustment=breakdown.labor_adjustment,
            total_cost=breakdown.total_cost,
            currency=breakdown.currency,
        )

    def _to_optimal_design(candidate: Any) -> OptimalDesign:
        """Convert internal candidate to OptimalDesign."""
        design = candidate.design_result
        shear_design = candidate.shear_result
        return OptimalDesign(
            b_mm=candidate.b_mm,
            D_mm=candidate.D_mm,
            d_mm=candidate.d_mm,
            fck_nmm2=candidate.fck_nmm2,
            fy_nmm2=candidate.fy_nmm2,
            cost_breakdown=_to_cost_breakdown(candidate.cost_breakdown),
            is_valid=candidate.is_valid,
            failure_reason=candidate.failure_reason,
            ast_required_mm2=design.Ast_required,
            asc_required_mm2=design.Asc_required,
            longitudinal_steel_weight_kg=candidate.steel_weight_kg,
            flexural_utilization=candidate.flexural_utilization,
            shear_utilization=candidate.shear_utilization,
            stirrup_utilization=candidate.stirrup_utilization,
            shear_tau_v_nmm2=shear_design.tau_v,
            shear_tau_c_nmm2=shear_design.tau_c,
            shear_tau_c_max_nmm2=shear_design.tau_c_max,
            stirrup_spacing_mm=shear_design.spacing,
            effective_depth_deduction_mm=candidate.effective_depth_deduction_mm,
            shear_reinforcement_area_mm2=candidate.shear_reinforcement_area_mm2,
            code_edition=candidate.code_edition,
            clause_refs=dict(candidate.clause_refs),
            quantity_basis=candidate.quantity_basis,
        )

    # Convert optimal and alternatives
    optimal = result.optimal_candidate
    optimal_design = _to_optimal_design(optimal)
    alternatives = [_to_optimal_design(alt) for alt in result.alternatives if alt]
    return CostOptimizationResult(
        optimal_design=optimal_design,
        baseline_cost=result.baseline_cost,
        savings_amount=result.savings_amount,
        savings_percent=result.savings_percent,
        alternatives=alternatives,
        candidates_evaluated=result.candidates_evaluated,
        candidates_valid=result.candidates_valid,
        trials=result.trials,
        computation_time_sec=result.computation_time_sec,
    )


def smart_analyze_design(
    *,
    units: str,
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    include_cost: bool = True,
    include_suggestions: bool = True,
    include_sensitivity: bool = True,
    include_constructability: bool = True,
    cost_profile: CostProfile | None = None,
    weights: dict[str, float] | None = None,
) -> SmartAnalysisResult:
    """Return strength-based smart-design estimates for a beam.

    Combines cost optimization, design suggestions, sensitivity analysis,
    and a steel-percentage constructability estimate into a comprehensive
    dashboard. This API does not accept clear cover or reinforcement layout
    inputs, so it deliberately runs the design-only pipeline: its results are
    not generated-detail acceptance, a bar schedule, or a constructability
    check against generated bar positions.

    This function runs the strength-design pipeline internally, then performs
    the smart analyses from that canonical strength result.

    Args:
        units: Units label (must be "IS456").
        span_mm: Beam span (mm).
        mu_knm: Factored bending moment (kN·m).
        vu_kn: Factored shear (kN).
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Effective depth (mm).
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        d_dash_mm: Compression steel depth (mm, default: 50).
        asv_mm2: Stirrup area (mm², default: 100).
        include_cost: Include cost optimization (default: True).
        include_suggestions: Include design suggestions (default: True).
        include_sensitivity: Include sensitivity analysis (default: True).
        include_constructability: Include constructability (default: True).
        cost_profile: Custom cost profile (optional).
        weights: Custom weights for overall score (optional).

    Returns:
        SmartAnalysisResult with complete dashboard data.
        Use .to_dict(), .to_json(), or .to_text() for different formats.

    Raises:
        ValueError: If units is not IS456 or design fails.

    Example:
        >>> result = smart_analyze_design(
        ...     units="IS456",
        ...     span_mm=5000,
        ...     mu_knm=120,
        ...     vu_kn=85,
        ...     b_mm=300,
        ...     D_mm=500,
        ...     d_mm=450,
        ...     fck_nmm2=25,
        ...     fy_nmm2=500,
        ... )
        >>> print(result.summary())
        'Analysis Score: 78.5/100'
        >>> print(result.to_json())  # JSON string
        >>> print(result.to_text())  # Formatted text
        >>> data = result.to_dict()  # Dictionary
    """

    from structural_lib.insights import SmartDesigner

    _require_is456_units(units)

    # Unit plausibility guards (catch common mistakes)
    _validate_plausibility(
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        b_mm=b_mm,
        d_mm=d_mm,
        D_mm=D_mm,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
    )
    require_positive_real(span_mm, "span_mm")

    # This public API has no clear-cover or bar-layout inputs. Do not infer a
    # cover from D-d and present it as generated detailing; SmartDesigner uses
    # the canonical strength result for its current estimates.
    from structural_lib.services import beam_pipeline

    pipeline_result = beam_pipeline.design_single_beam(
        units=units,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        cover_mm=D_mm - d_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        beam_id="smart-analysis",
        story="N/A",
        span_mm=span_mm,
        d_dash_mm=d_dash_mm,
        asv_mm2=asv_mm2,
        include_detailing=False,
    )

    # Run smart analysis
    dashboard = SmartDesigner.analyze(
        design=pipeline_result,
        span_mm=span_mm,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        include_cost=include_cost,
        include_suggestions=include_suggestions,
        include_sensitivity=include_sensitivity,
        include_constructability=include_constructability,
        cost_profile=cost_profile,
        weights=weights,
    )

    # Convert dashboard to SmartAnalysisResult
    dashboard_dict = dashboard.to_dict()
    return SmartAnalysisResult(
        summary_data=dashboard_dict.get("summary", {}),
        metadata=dashboard_dict.get("metadata", {}),
        cost=dashboard_dict.get("cost"),
        suggestions=dashboard_dict.get("suggestions"),
        sensitivity=dashboard_dict.get("sensitivity"),
        constructability=dashboard_dict.get("constructability"),
    )


# =============================================================================
# BeamInput-based API (TASK-276: Input Flexibility)
# =============================================================================


def design_from_input(
    beam: BeamInput,
    *,
    include_detailing: bool = True,
) -> DesignAndDetailResult | ComplianceReport:
    """Design a beam using the structured BeamInput dataclass.

    This is the recommended API for new projects. It accepts a structured
    BeamInput object instead of individual parameters, providing:
    - Type safety and IDE autocompletion
    - Input validation at construction time
    - Clean separation of geometry, materials, and loads
    - Easy JSON import/export for automation

    Args:
        beam: BeamInput dataclass with geometry, materials, loads.
        include_detailing: If True, return DesignAndDetailResult with
            full bar and stirrup layouts. If False, return ComplianceReport
            with design checks only.

    Returns:
        DesignAndDetailResult if include_detailing=True (one layout for all cases)
        ComplianceReport if include_detailing=False (one or multiple cases)

    Examples:
        >>> # Simple usage with dataclasses
        >>> from structural_lib.services.api import (
        ...     BeamInput, BeamGeometryInput, MaterialsInput, LoadsInput,
        ...     design_from_input
        ... )
        >>> beam = BeamInput(
        ...     beam_id="B1",
        ...     story="GF",
        ...     geometry=BeamGeometryInput(b_mm=300, D_mm=500, span_mm=5000, bar_dia_mm=16),
        ...     materials=MaterialsInput.m25_fe500(),
        ...     loads=LoadsInput(mu_knm=150, vu_kn=80),
        ... )
        >>> result = design_from_input(beam)
        >>> print(result.summary())

        >>> # From JSON file
        >>> beam = BeamInput.from_json_file("inputs/beam_b1.json")
        >>> result = design_from_input(beam)

        >>> # Multi-case analysis without detailing
        >>> beam = BeamInput(
        ...     beam_id="B2",
        ...     story="1F",
        ...     geometry=BeamGeometryInput(b_mm=300, D_mm=600, span_mm=6000),
        ...     materials=MaterialsInput.m30_fe500(),
        ...     load_cases=[
        ...         LoadCaseInput("1.5DL+1.5LL", mu_knm=200, vu_kn=100),
        ...         LoadCaseInput("1.2DL+1.6LL+EQ", mu_knm=220, vu_kn=110),
        ...     ],
        ... )
        >>> report = design_from_input(beam, include_detailing=False)
        >>> print(f"Governing case: {report.governing_case_id}")

    See Also:
        - BeamInput: Complete input dataclass with helper methods
        - BeamGeometryInput: Geometry with validation
        - MaterialsInput: Material grades with factory methods
        - design_and_detail_beam_is456: Low-level parameter-based API
    """
    from structural_lib.services.canonical_beam import design_and_detail_compatibility

    geom = beam.geometry
    mat = beam.materials
    config = beam.detailing_config

    if geom.stirrup_dia_mm != config.stirrup_dia_mm:
        raise ValueError("Geometry and detailing must use the same stirrup diameter")
    selected_area = _resolve_stirrup_area_mm2(
        config.asv_mm2,
        config.stirrup_dia_mm,
        detailing.get_stirrup_legs(geom.b_mm),
        False,
    )
    d_mm = geom.effective_depth

    if beam.load_cases:
        # Multi-case analysis
        cases = [
            {
                "case_id": case.case_id,
                "mu_knm": case.mu_knm,
                "vu_kn": case.vu_kn,
            }
            for case in beam.load_cases
        ]

        compliance_report = check_beam_is456(
            units=beam.units,
            cases=cases,
            b_mm=geom.b_mm,
            D_mm=geom.D_mm,
            d_mm=d_mm,
            fck_nmm2=mat.fck_nmm2,
            fy_nmm2=mat.fy_nmm2,
            d_dash_mm=config.d_dash_mm,
            asv_mm2=selected_area,
        )

        if not include_detailing:
            return compliance_report

        # The largest bending row seeds the bars. It cannot establish coverage.
        governing_case = max(
            compliance_report.cases,
            key=lambda row: (row.Mu_knm, row.Vu_kn, row.case_id),
        )

        return design_and_detail_compatibility(
            units=beam.units,
            beam_id=beam.beam_id,
            story=beam.story,
            span_mm=geom.span_mm,
            mu_knm=governing_case.Mu_knm,
            vu_kn=governing_case.Vu_kn,
            b_mm=geom.b_mm,
            D_mm=geom.D_mm,
            d_mm=d_mm,
            cover_mm=geom.cover_mm,
            fck_nmm2=mat.fck_nmm2,
            fy_nmm2=mat.fy_nmm2,
            d_dash_mm=config.d_dash_mm,
            asv_mm2=selected_area,
            stirrup_dia_mm=config.stirrup_dia_mm,
            stirrup_spacing_support_mm=config.stirrup_spacing_start_mm,
            stirrup_spacing_mid_mm=config.stirrup_spacing_mid_mm,
            stirrup_spacing_end_mm=config.stirrup_spacing_end,
            is_seismic=config.is_seismic,
            case_id=governing_case.case_id,
            case_report=compliance_report,
        )

    # Single case
    if beam.loads is None:
        raise ValueError("BeamInput requires either 'loads' or 'load_cases'")

    case_id = beam.loads.case_id
    if case_id == LoadsInput.case_id:
        case_id = f"{beam.beam_id}@{beam.story}"

    if not include_detailing:
        return check_beam_is456(
            units=beam.units,
            cases=[
                {
                    "case_id": case_id,
                    "mu_knm": beam.loads.mu_knm,
                    "vu_kn": beam.loads.vu_kn,
                }
            ],
            b_mm=geom.b_mm,
            D_mm=geom.D_mm,
            d_mm=d_mm,
            fck_nmm2=mat.fck_nmm2,
            fy_nmm2=mat.fy_nmm2,
            d_dash_mm=config.d_dash_mm,
            asv_mm2=selected_area,
        )

    return design_and_detail_compatibility(
        units=beam.units,
        beam_id=beam.beam_id,
        story=beam.story,
        span_mm=geom.span_mm,
        mu_knm=beam.loads.mu_knm,
        vu_kn=beam.loads.vu_kn,
        b_mm=geom.b_mm,
        D_mm=geom.D_mm,
        d_mm=d_mm,
        cover_mm=geom.cover_mm,
        fck_nmm2=mat.fck_nmm2,
        fy_nmm2=mat.fy_nmm2,
        d_dash_mm=config.d_dash_mm,
        asv_mm2=selected_area,
        stirrup_dia_mm=config.stirrup_dia_mm,
        stirrup_spacing_support_mm=config.stirrup_spacing_start_mm,
        stirrup_spacing_mid_mm=config.stirrup_spacing_mid_mm,
        stirrup_spacing_end_mm=config.stirrup_spacing_end,
        is_seismic=config.is_seismic,
        case_id=case_id,
    )
