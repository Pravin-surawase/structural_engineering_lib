# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Module: compliance

Compliance checker (TASK-042): Orchestrates strength + serviceability checks.

MVP contract:
- Accepts already-factored actions per case (Mu in kN·m, Vu in kN).
- Produces per-case results + a deterministic governing case.

Design constraints:
- Deterministic outputs.
- Units explicit at the API boundary.
- No silent defaults: when a value is assumed, it is recorded in result remarks/assumptions.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import replace
from enum import Enum
from typing import Any

from structural_lib.core.data_types import (
    BeamType,
    ComplianceCaseResult,
    ComplianceReport,
    CrackWidthParams,
    CrackWidthResult,
    DeflectionParams,
    DeflectionResult,
    DesignSectionType,
    ExposureClass,
    FlexureResult,
    ShearResult,
    SupportCondition,
    TorsionResult,
)
from structural_lib.core.errors import E_SHEAR_006, Severity
from structural_lib.core.validation import (
    require_finite_real,
    require_nonblank_string,
    require_nonnegative_real,
    validate_finite_reals,
)

from .beam import flexure, serviceability, shear, torsion

__all__ = [
    "check_compliance_case",
    "check_compliance_report",
    "report_to_dict",
]


def _require_finite_inputs(**kwargs: object) -> None:
    """Reject non-finite calculation inputs before any design arithmetic."""
    errors = validate_finite_reals(**kwargs)
    if errors:
        raise ValueError("; ".join(error.message for error in errors))


def _utilization_safe(numer: float, denom: float) -> float:
    """Compute utilization ratio with safe division.

    Returns inf if denominator ≤ 0 and numerator > 0, else 0 for zero/zero.
    """
    if not math.isfinite(numer) or not math.isfinite(denom):
        return float("inf")
    if denom <= 0:
        return float("inf") if numer > 0 else 0.0
    return numer / denom


def _compute_flexure_utilization(mu_knm: float, flex: FlexureResult) -> float:
    """Compute a stable, interpretable flexure utilization ratio.

    For singly reinforced results, we use $|Mu|/Mu_{lim}$. For doubly reinforced
    cases, FlexureResult does not currently expose a computed capacity, so we
    use a conservative/acceptance-friendly convention:
    - if the design is safe and Mu is nonzero, return 1.0
    - if unsafe, fall back to $|Mu|/Mu_{lim}$ (typically > 1)
    """

    mu_abs = abs(mu_knm)
    if mu_abs == 0:
        return 0.0

    if flex.section_type == DesignSectionType.OVER_REINFORCED:
        # Doubly reinforced design path (or flagged as such): capacity isn't exposed.
        if flex.is_safe:
            return 1.0

    if flex.Mu_lim <= 0:
        return float("inf")
    return mu_abs / flex.Mu_lim


def _compute_shear_utilization(sh: ShearResult) -> float:
    """Keep the web ratio and expose a failed link selection at its best pitch."""
    if not sh.is_safe and sh.tau_c_max <= 0:
        return float("inf")
    web = _utilization_safe(sh.tau_v, sh.tau_c_max)
    links = sh.stirrups
    if sh.is_safe or links is None or links.spacing_mm > 0:
        return web
    # No link was selected. Compare the governing steel rate and geometric
    # ceiling with the closest pitch in the same catalogue used for selection.
    # This is a lower bound on the shortfall, never installed capacity.
    closest = min(shear.STANDARD_STIRRUP_SPACINGS)
    return max(
        web,
        _utilization_safe(links.required_rate_mm2_per_mm * closest, links.area_mm2),
        _utilization_safe(closest, links.geometric_limit_mm),
    )


def _compute_deflection_utilization(defl: DeflectionResult) -> float:
    """Compute deflection utilization as (L/d) / allowable_ld."""
    if not defl.is_ok:
        allowable = float(defl.computed.get("allowable_ld", 0.0))
        if allowable <= 0:
            return float("inf")
    ld_ratio = float(defl.computed.get("ld_ratio", 0.0))
    allowable = float(defl.computed.get("allowable_ld", 0.0))
    return _utilization_safe(ld_ratio, allowable)


def _compute_crack_utilization(cr: CrackWidthResult) -> float:
    """Compute crack width utilization as wcr / limit."""
    if not cr.is_ok:
        limit_mm = float(cr.computed.get("limit_mm", 0.0))
        if limit_mm <= 0:
            return float("inf")
    wcr = float(cr.computed.get("wcr_mm", 0.0))
    limit_mm = float(cr.computed.get("limit_mm", 0.0))
    return _utilization_safe(wcr, limit_mm)


def _safe_deflection_check(params: Any) -> DeflectionResult:
    """Compatibility diagnostic. No artificial utilization on invalid input."""
    try:
        if not isinstance(params, dict):
            raise TypeError("expected a dict")
        return serviceability.check_deflection_span_depth(**params)
    except TypeError as exc:
        return DeflectionResult(
            is_ok=False,
            remarks=f"Deflection input validation failed: {exc}",
            support_condition=SupportCondition.SIMPLY_SUPPORTED,
            assumptions=[],
            inputs={},
            computed={},
        )


def _safe_crack_width_check(params: Any) -> CrackWidthResult:
    """Compatibility diagnostic. Applicability is checked by the member caller."""
    try:
        if not isinstance(params, dict):
            raise TypeError("expected a dict")
        return serviceability.check_crack_width(**params)
    except TypeError as exc:
        return CrackWidthResult(
            is_ok=False,
            remarks=f"Crack input validation failed: {exc}",
            exposure_class=ExposureClass.MODERATE,
            assumptions=[],
            inputs={},
            computed={},
        )


def _case_service_params(
    case: dict[str, Any],
    name: str,
    defaults: Any,
) -> Any:
    """Distinguish absence from a supplied but erased mandatory calculation."""
    key = name + "_params"
    required = case.get("required_checks", ())
    if not isinstance(required, (tuple, list)) or any(
        check not in ("deflection", "crack_width") for check in required
    ):
        raise ValueError("required_checks must list deflection and/or crack_width.")
    if key not in case:
        if defaults is None and name in required:
            raise ValueError(f"Missing required {key}.")
        return defaults
    supplied = case[key]
    if not isinstance(supplied, dict) or not supplied:
        raise ValueError(f"{key} must be a nonempty object. Omit optional checks.")
    merged = {**(defaults or {}), **supplied}
    if defaults and name == "crack_width":
        if "exposure_class" in defaults and "exposure_class" in supplied:
            parent, parent_error = serviceability._normalize_exposure_class(
                defaults["exposure_class"]
            )
            child, child_error = serviceability._normalize_exposure_class(
                supplied["exposure_class"]
            )
            if (
                parent_error
                or child_error
                or serviceability.crack_ceiling_mm(child.name, False)
                > serviceability.crack_ceiling_mm(parent.name, False)
            ):
                raise ValueError("A case cannot relax the project crack exposure.")
        project = defaults.get("limit_mm")
        if project is not None and (
            merged["limit_mm"] is None or merged["limit_mm"] > project
        ):
            raise ValueError("A case cannot relax the project crack width limit_mm.")
        if defaults.get("cracking_harmful") and not merged.get("cracking_harmful"):
            raise ValueError("A case cannot disable cracking_harmful.")
    return merged


def _bound_service_check(
    params: Any,
    *,
    section: dict[str, float],
    crack: bool,
) -> Any:
    """Resolve section-owned values once, before producing a calculated verdict."""
    label = "crack_width_params" if crack else "deflection_params"
    if not isinstance(params, dict) or not params:
        raise ValueError(f"{label} must be a nonempty object.")
    for name, value in section.items():
        if name in params and params[name] != value:
            raise ValueError(
                f"{label}.{name} must match the evaluated beam section ({value})."
            )
    bound = {**params, **section}
    try:
        if crack:
            width = serviceability.check_crack_width(**bound)
            if not width.computed.get("applicable"):
                raise ValueError(f"{label}: {width.remarks}")
            return width
        result = serviceability.check_deflection_span_depth(**bound)
        if "allowable_ld" not in result.computed:
            raise ValueError(f"{label}: {result.remarks}")
        return result
    except TypeError as exc:
        raise ValueError(f"Invalid {label}: {exc}") from exc


def check_compliance_case(
    *,
    case_id: str,
    mu_knm: float,
    vu_kn: float,
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    fy_transverse_nmm2: float | None = None,
    torsion_corner_bar_centres_mm: tuple[float, float] | None = None,
    d_dash_mm: float | None = None,
    # Shear reinforcement input
    asv_mm2: float | None = None,
    stirrup_legs: int | None = None,
    pt_percent: float | None = None,
    ast_mm2_for_shear: float | None = None,
    # Optional serviceability checks
    deflection_params: DeflectionParams | None = None,
    crack_width_params: CrackWidthParams | None = None,
    # Optional torsion integration (ordinary solid rectangular beams only)
    tu_knm: float = 0.0,
    cover_mm: float | None = None,
    stirrup_dia_mm: float | None = None,
    # Optional flanged flexure selection.  Public callers should use the
    # dedicated service wrapper rather than constructing these directly.
    beam_type: BeamType = BeamType.RECTANGULAR,
    bf_mm: float | None = None,
    Df_mm: float | None = None,
) -> ComplianceCaseResult:
    """Run a single compliance case.

    Units:
    - Mu: kN·m (factored)
    - Vu: kN (factored)
    - Tu: kN·m (factored)
    - b_mm, D_mm, d_mm, d_dash_mm: mm
    - fck_nmm2, fy_nmm2: N/mm²
    - asv_mm2: mm² (area of stirrup legs)
    - pt_percent: %

    Notes:
    - If pt_percent is not provided, it is computed from ast_mm2_for_shear when available,
      else falls back to using flexure-required Ast (recorded as an assumption).
    - When both shear-steel descriptions are supplied they must agree with
      pt_percent = 100 * ast_mm2_for_shear / (b_mm * d_mm); neither can be ignored.
    """

    _require_finite_inputs(tu_knm=tu_knm)
    if tu_knm < 0:
        raise ValueError("tu_knm must be >= 0 as a design-action magnitude")
    physical_link = stirrup_dia_mm is not None or stirrup_legs is not None or tu_knm > 0
    asv_mm2 = shear._resolve_stirrup_area_mm2(
        asv_mm2, stirrup_dia_mm, stirrup_legs, tu_knm > 0
    )
    if stirrup_dia_mm is None:
        stirrup_dia_mm = 8.0
    if d_dash_mm is None:
        if tu_knm > 0:
            raise ValueError(
                "TORSION_OPPOSITE_DEPTH_REQUIRED: supply explicit d_dash_mm"
            )
        d_dash_mm = 50.0

    finite_inputs: dict[str, object] = {
        "mu_knm": mu_knm,
        "vu_kn": vu_kn,
        "b_mm": b_mm,
        "D_mm": D_mm,
        "d_mm": d_mm,
        "fck_nmm2": fck_nmm2,
        "fy_nmm2": fy_nmm2,
        "d_dash_mm": d_dash_mm,
        "asv_mm2": asv_mm2,
        "tu_knm": tu_knm,
        "stirrup_dia_mm": stirrup_dia_mm,
    }
    for name, value in (
        ("pt_percent", pt_percent),
        ("ast_mm2_for_shear", ast_mm2_for_shear),
        ("cover_mm", cover_mm),
        ("bf_mm", bf_mm),
        ("Df_mm", Df_mm),
        ("fy_transverse_nmm2", fy_transverse_nmm2),
    ):
        if value is not None:
            finite_inputs[name] = value
    _require_finite_inputs(**finite_inputs)
    shear._require_consistent_shear_steel_basis(
        b_mm=b_mm,
        d_mm=d_mm,
        pt_percent=pt_percent,
        ast_mm2_for_shear=ast_mm2_for_shear,
    )
    fy_stirrup = fy_nmm2 if fy_transverse_nmm2 is None else fy_transverse_nmm2
    if fy_transverse_nmm2 is not None and not 250 <= fy_stirrup <= 500:
        raise ValueError("fy_transverse_nmm2 must be between 250 and 500 N/mm2")
    if ast_mm2_for_shear is not None and ast_mm2_for_shear <= 0:
        raise ValueError("ast_mm2_for_shear must be > 0 when supplied.")

    failed_checks: list[str] = []
    assumptions: list[str] = []
    torsion_result: TorsionResult | None = None

    design_mu_knm = mu_knm
    design_vu_kn = vu_kn
    if tu_knm > 0:
        design_mu_knm = torsion.calculate_equivalent_moment(
            mu_knm, tu_knm, d_mm, b_mm, D_mm=D_mm
        )
        design_vu_kn = torsion.calculate_equivalent_shear(vu_kn, tu_knm, b_mm)
        assumptions.append(
            "Applied IS 456 torsion equivalent actions Me and Ve to primary "
            "flexure and shear design."
        )

    if beam_type == BeamType.RECTANGULAR:
        flex = flexure.design_doubly_reinforced(
            b=b_mm,
            d=d_mm,
            d_dash=d_dash_mm,
            d_total=D_mm,
            mu_knm=design_mu_knm,
            fck=fck_nmm2,
            fy=fy_nmm2,
        )
    elif beam_type in {BeamType.FLANGED_T, BeamType.FLANGED_L}:
        if tu_knm > 0:
            raise ValueError(
                "FLANGED_TORSION_SCOPE_HOLD: the maintained torsion model is "
                "limited to ordinary solid rectangular beams."
            )
        if bf_mm is None or Df_mm is None:
            raise ValueError(
                "bf_mm and Df_mm are required for a flanged compliance case."
            )
        flex = flexure.design_flanged_beam(
            bw=b_mm,
            bf=bf_mm,
            d=d_mm,
            Df=Df_mm,
            d_total=D_mm,
            mu_knm=design_mu_knm,
            fck=fck_nmm2,
            fy=fy_nmm2,
            d_dash=d_dash_mm,
        )
    else:
        raise ValueError(f"Unsupported beam_type: {beam_type!r}.")

    # Keep the origin of the raw percentage for a shear-domain diagnostic.
    derived_pt_source: str | None = None
    if pt_percent is None:
        if ast_mm2_for_shear is not None and ast_mm2_for_shear > 0:
            pt_percent = (ast_mm2_for_shear * 100.0) / (b_mm * d_mm)
            derived_pt_source = "ast_mm2_for_shear"
            assumptions.append("Computed pt_percent for shear using ast_mm2_for_shear.")
        elif flex.Ast_required > 0:
            pt_percent = (flex.Ast_required * 100.0) / (b_mm * d_mm)
            derived_pt_source = "flexure-required steel"
            assumptions.append(
                "Computed pt_percent for shear using flexure ast_required."
            )
        else:
            pt_percent = 0.0
            derived_pt_source = (
                "the zero fallback because no positive steel area was available"
            )
            assumptions.append("pt_percent not provided; derived as 0.0.")

    if tu_knm > 0:
        torsion_lookup_pt_percent = pt_percent
        if derived_pt_source is not None:
            torsion_lookup_pt_percent = min(max(pt_percent, 0.15), 3.0)
            if torsion_lookup_pt_percent != pt_percent:
                assumptions.append(
                    "Derived pt_percent was bounded only for the torsion Table 19 "
                    "lookup; the decisive shear check retains the exact value."
                )

        if cover_mm is None:
            raise ValueError("cover_mm is required when tu_knm > 0.")
        torsion_result = torsion.design_torsion(
            tu_knm=tu_knm,
            vu_kn=vu_kn,
            mu_knm=mu_knm,
            b=b_mm,
            D=D_mm,
            d=d_mm,
            fck=fck_nmm2,
            fy=fy_nmm2,
            cover=cover_mm,
            stirrup_dia=stirrup_dia_mm,
            pt=torsion_lookup_pt_percent,
            fy_transverse_nmm2=fy_stirrup,
            corner_bar_centres_mm=torsion_corner_bar_centres_mm,
            d_opposite_mm=D_mm - d_dash_mm,
        )
        design_mu_knm = torsion_result.Me_knm
        design_vu_kn = torsion_result.Ve_kn
        # Opposite-face tension is retained in torsion_result.Ast_opposite_mm2.
        # It must not be relabelled as flexural compression reinforcement.

    sh = shear.design_shear(
        vu_kn=design_vu_kn,
        b=b_mm,
        d=d_mm,
        fck=fck_nmm2,
        fy=fy_stirrup,
        asv=asv_mm2,
        pt=pt_percent,
    )
    if derived_pt_source is not None and E_SHEAR_006 in sh.errors:
        issue = replace(
            E_SHEAR_006,
            message=(
                "Shear steel percentage must be within the Table 19 range "
                "supported by StructLib (0.15–3.0%). "
                f"Derived {pt_percent}% from {derived_pt_source}."
            ),
            hint="Verify the longitudinal steel basis and effective depth.",
            recovery="Review the section and reinforcement before rerunning shear.",
        )
        sh = replace(
            sh,
            errors=tuple(
                issue if error == E_SHEAR_006 else error for error in sh.errors
            ),
        )

    if torsion_result is not None:
        # Only the closed-link solution has checked both demands. A bounded
        # Table 19 lookup for torsion cannot rescue an invalid shear basis.
        links = torsion_result.stirrups
        if sh.stirrups is None:
            torsion_result = replace(
                torsion_result, is_safe=False, stirrup_spacing=0.0, stirrups=None
            )
        elif links is not None:
            errors = sh.errors
            if sh.is_safe and not links.spacing_mm:
                errors += tuple(
                    e
                    for e in torsion_result.errors
                    if e.code == "TORSION_SPACING_NOT_CONSTRUCTIBLE"
                )
            sh = replace(
                sh,
                spacing=links.spacing_mm,
                stirrups=links,
                is_safe=sh.is_safe and links.spacing_mm > 0,
                errors=errors,
            )
    elif physical_link and sh.stirrups is not None:
        sh = replace(
            sh,
            stirrups=replace(
                sh.stirrups, diameter_mm=stirrup_dia_mm, legs=stirrup_legs or 2
            ),
        )

    defl: DeflectionResult | None = None
    crack: CrackWidthResult | None = None

    if deflection_params is not None:
        defl = _bound_service_check(
            deflection_params, section={"d_mm": d_mm}, crack=False
        )
        assert defl is not None
        assumptions.append(defl.remarks)

    if crack_width_params is not None:
        crack = _bound_service_check(
            crack_width_params,
            section={"h_mm": D_mm, "d_mm": d_mm, "fy_nmm2": fy_nmm2},
            crack=True,
        )
        assert crack is not None
        assumptions.append(crack.remarks)

    # Determine pass/fail.
    if not flex.is_safe:
        # Extract specific error messages if available
        error_msgs = [
            f"flexure ({e.message})"
            for e in flex.errors
            if e.severity == Severity.ERROR
        ]
        if not error_msgs:
            error_msgs = ["flexure"]
        failed_checks.extend(error_msgs)

    if not sh.is_safe:
        error_msgs = [
            f"shear ({e.message})" for e in sh.errors if e.severity == Severity.ERROR
        ]
        if not error_msgs:
            error_msgs = ["shear"]
        failed_checks.extend(error_msgs)

    if torsion_result is not None and not torsion_result.is_safe:
        error_msgs = [
            f"torsion ({e.message})"
            for e in torsion_result.errors
            if e.severity == Severity.ERROR
        ]
        if not error_msgs:
            error_msgs = ["torsion"]
        failed_checks.extend(error_msgs)

    if defl is not None and not defl.is_ok:
        failed_checks.append("deflection")
    if crack is not None and not crack.is_ok:
        failed_checks.append("crack_width")

    utilizations: dict[str, float] = {
        "flexure": _compute_flexure_utilization(design_mu_knm, flex),
        "shear": _compute_shear_utilization(sh),
    }
    if torsion_result is not None:
        utilizations["torsion"] = _utilization_safe(
            torsion_result.tau_ve, torsion_result.tau_c_max
        )
    if defl is not None:
        utilizations["deflection"] = _compute_deflection_utilization(defl)
    if crack is not None:
        utilizations["crack_width"] = _compute_crack_utilization(crack)

    governing_util = max(utilizations.values()) if utilizations else 0.0
    for check_name, utilization in utilizations.items():
        if not math.isfinite(utilization) and not any(
            check_name in failed_check for failed_check in failed_checks
        ):
            failed_checks.append(f"{check_name} (non-finite utilization)")
    is_ok = len(failed_checks) == 0

    remarks = "OK" if is_ok else ("FAIL: " + ", ".join(failed_checks))
    if assumptions:
        remarks = remarks + " | " + " | ".join(assumptions)

    clause_refs = {
        "flexure": (
            "IS 456 Cl 38.1"
            if beam_type == BeamType.RECTANGULAR
            else "IS 456 Cl 23.1.2 and 38.1; Annex G"
        ),
        "shear": "IS 456 Cl 40",
        "deflection": "IS 456 Cl 23.2",
        "crack_width": "IS 456 Cl 35.3.2",
    }
    if torsion_result is not None:
        clause_refs["torsion"] = "IS 456 Cl 41"
        clause_refs.update(
            {
                f"torsion_{key}": value
                for key, value in torsion_result.clause_refs.items()
            }
        )

    return ComplianceCaseResult(
        case_id=case_id,
        Mu_knm=mu_knm,
        Vu_kn=vu_kn,
        flexure=flex,
        shear=sh,
        deflection=defl,
        crack_width=crack,
        is_ok=is_ok,
        governing_utilization=governing_util,
        utilizations=utilizations,
        failed_checks=failed_checks,
        remarks=remarks,
        clause_refs=clause_refs,
        Tu_knm=tu_knm,
        Me_knm=design_mu_knm if torsion_result is not None else None,
        Ve_kn=design_vu_kn if torsion_result is not None else None,
        torsion=torsion_result,
    )


def check_compliance_report(
    *,
    cases: Sequence[dict[str, Any]],
    b_mm: float,
    D_mm: float,
    d_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    d_dash_mm: float = 50.0,
    asv_mm2: float = 100.0,
    pt_percent: float | None = None,
    # Optional global serviceability defaults (can be overridden per case)
    deflection_defaults: DeflectionParams | None = None,
    crack_width_defaults: CrackWidthParams | None = None,
) -> ComplianceReport:
    """Run multiple cases and pick a deterministic governing case.

    Governing-case rule:
    - For each case compute per-check utilization ratios (demand/limit).
    - Case governing utilization is max(utilizations).
    - Rank failed cases first, then descending check ratios and input order.
      A failed link selection includes the deficit at the closest supported
      pitch. A passing web stress alone cannot clear an infeasible layout.

    Each case dict must include:
    - case_id: str
    - mu_knm: float
    - vu_kn: float

    Optional per-case overrides:
    - deflection_params: dict
    - crack_width_params: dict
    - ast_mm2_for_shear: float
    - fy_transverse_nmm2: float

    Batch cases admit only zero or omitted torsion. Use the ordinary
    single-case route for combined torsion design.
    """

    results: list[ComplianceCaseResult] = []

    if not cases:
        raise ValueError("cases must contain at least one compliance case.")

    if deflection_defaults is not None and not isinstance(deflection_defaults, dict):
        raise ValueError("deflection_defaults must be a dict when provided.")
    if crack_width_defaults is not None and not isinstance(crack_width_defaults, dict):
        raise ValueError("crack_width_defaults must be a dict when provided.")

    seen: set[str] = set()
    for i, c in enumerate(cases):
        if not isinstance(c, dict):
            raise ValueError("Each case must be a dict.")

        case_id = require_nonblank_string(c.get("case_id", f"CASE_{i + 1}"), "case_id")
        # The shared section and links apply to every row. Never silently
        # substitute them for a different section, action or supplied area.
        extra = c.keys() - {
            "case_id",
            "mu_knm",
            "vu_kn",
            "tu_knm",
            "fy_transverse_nmm2",
            "ast_mm2_for_shear",
            "deflection_params",
            "crack_width_params",
            "required_checks",
        }
        if extra:
            raise ValueError(
                f"Case {case_id!r} has unsupported fields {sorted(extra)}. "
                "Supply common section and link properties at report level or use the single-case route."
            )
        if case_id in seen:
            raise ValueError("cases must have unique case_id values.")
        seen.add(case_id)
        if "tu_knm" in c:
            torsion_knm = require_finite_real(c["tu_knm"], f"case {case_id!r} tu_knm")
            if torsion_knm != 0:
                raise ValueError(
                    f"Case {case_id!r} supplies nonzero tu_knm. "
                    "Use design_beam_is456 with the complete torsion input."
                )

        mu_raw = c.get("mu_knm")
        vu_raw = c.get("vu_kn")
        if mu_raw is None or vu_raw is None:
            raise ValueError(
                "Each case must include 'mu_knm' and 'vu_kn' (already-factored actions)."
            )

        mu_knm = require_nonnegative_real(mu_raw, "mu_knm")
        vu_kn = require_nonnegative_real(vu_raw, "vu_kn")

        defl_params = _case_service_params(c, "deflection", deflection_defaults)
        crack_params = _case_service_params(c, "crack_width", crack_width_defaults)
        ast_for_shear = c.get("ast_mm2_for_shear")
        fy_transverse = c.get("fy_transverse_nmm2")

        results.append(
            check_compliance_case(
                case_id=case_id,
                mu_knm=mu_knm,
                vu_kn=vu_kn,
                b_mm=b_mm,
                D_mm=D_mm,
                d_mm=d_mm,
                fck_nmm2=fck_nmm2,
                fy_nmm2=fy_nmm2,
                fy_transverse_nmm2=fy_transverse,
                d_dash_mm=d_dash_mm,
                asv_mm2=asv_mm2,
                pt_percent=pt_percent,
                ast_mm2_for_shear=ast_for_shear,
                deflection_params=defl_params,
                crack_width_params=crack_params,
            )
        )

    # max keeps the earlier row for identical keys. A high ratio on a
    # passing case must not displace a demonstrated failure.
    governing = max(
        results,
        key=lambda row: (
            not row.is_ok,
            sorted(row.utilizations.values(), reverse=True),
        ),
    )
    governing_case_id = governing.case_id
    governing_util = governing.governing_utilization

    is_ok = all(r.is_ok for r in results)

    # Compact summary row (Excel/JSON friendly).
    max_utils_by_check: dict[str, float] = {}
    for r in results:
        for k, v in r.utilizations.items():
            if k not in max_utils_by_check:
                max_utils_by_check[k] = v
            else:
                max_utils_by_check[k] = max(max_utils_by_check[k], v)

    worst_check = min(
        governing.utilizations, key=lambda name: (-governing.utilizations[name], name)
    )
    worst_util = governing.utilizations[worst_check]

    summary: dict[str, Any] = {
        "is_ok": is_ok,
        "num_cases": len(results),
        "num_failed_cases": sum(1 for r in results if not r.is_ok),
        "governing_case_id": governing_case_id,
        "governing_utilization": governing_util,
        "governing_worst_check": worst_check,
        "governing_worst_utilization": worst_util,
        # Fixed columns (None if not evaluated anywhere).
        "max_util_flexure": max_utils_by_check.get("flexure"),
        "max_util_shear": max_utils_by_check.get("shear"),
        "max_util_deflection": max_utils_by_check.get("deflection"),
        "max_util_crack_width": max_utils_by_check.get("crack_width"),
    }

    return ComplianceReport(
        is_ok=is_ok,
        governing_case_id=governing_case_id,
        governing_utilization=governing_util,
        cases=results,
        summary=summary,
    )


def report_to_dict(report: ComplianceReport) -> dict[str, Any]:
    """Serialize report to a JSON/Excel-friendly dict."""

    def _jsonable(obj: Any) -> Any:
        """Recursively convert enums and nested structures to JSON-safe types."""
        if isinstance(obj, Enum):
            return obj.name
        if isinstance(obj, dict):
            return {k: _jsonable(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_jsonable(v) for v in obj]
        if isinstance(obj, tuple):
            return [_jsonable(v) for v in obj]
        return obj

    result: dict[str, Any] = _jsonable(report.to_dict())
    return result
