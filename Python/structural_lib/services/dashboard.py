# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Insights module for dashboard aggregation and live code checks.

This module provides high-level wrappers around the library's design,
compliance, and optimization functions for convenient UI consumption.
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from structural_lib.codes.is456.common.reinforcement import (
    max_steel_area,
    min_steel_area,
)
from structural_lib.codes.is456.common.supplied_flexure import check_supplied_layer

from .rebar_optimizer import optimize_bar_arrangement

_CRITICAL_UTILIZATION_THRESHOLD = 0.95


@dataclass
class DashboardSummary:
    """Aggregated summary for a batch of design results."""

    total_beams: int = 0
    passed: int = 0
    failed: int = 0
    warnings_count: int = 0
    avg_utilization: float | None = 0.0
    max_utilization: float | None = 0.0
    min_utilization: float | None = float("inf")
    total_steel_kg: float = 0.0
    total_concrete_m3: float = 0.0
    critical_beams: list[str] = field(default_factory=list)
    by_story: dict[str, dict[str, int]] = field(default_factory=dict)
    held: int = 0
    strength_passed: int = 0
    strength_failed: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_beams": self.total_beams,
            "passed": self.passed,
            "failed": self.failed,
            "held": self.held,
            "strength_passed": self.strength_passed,
            "strength_failed": self.strength_failed,
            "warnings_count": self.warnings_count,
            "pass_rate": round(self.passed / max(self.total_beams, 1) * 100, 1),
            "avg_utilization": (
                round(self.avg_utilization, 2)
                if self.avg_utilization is not None
                else None
            ),
            "max_utilization": (
                round(self.max_utilization, 2)
                if self.max_utilization is not None
                else None
            ),
            "min_utilization": (
                round(self.min_utilization, 2)
                if self.min_utilization is not None
                and self.min_utilization != float("inf")
                else (None if self.min_utilization is None else 0.0)
            ),
            "total_steel_kg": round(self.total_steel_kg, 1),
            "total_concrete_m3": round(self.total_concrete_m3, 3),
            "critical_beams": self.critical_beams[:10],
            "by_story": self.by_story,
        }


@dataclass
class CodeCheckResult:
    """Result of a fast IS 456 code check."""

    passed: bool
    checks: list[dict[str, Any]] = field(default_factory=list)
    critical_failures: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    utilization: float | None = None
    governing_check: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "checks": self.checks,
            "critical_failures": self.critical_failures,
            "warnings": self.warnings,
            "utilization": self.utilization,
            "governing_check": self.governing_check,
        }


@dataclass
class RebarSuggestion:
    """A single rebar optimization suggestion."""

    id: str
    title: str
    description: str
    impact: str  # LOW, MEDIUM, HIGH
    savings_percent: float = 0.0
    suggested_config: dict[str, Any] = field(default_factory=dict)
    rationale: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "impact": self.impact,
            "savings_percent": round(self.savings_percent, 1),
            "suggested_config": self.suggested_config,
            "rationale": self.rationale,
        }


@dataclass
class RebarSuggestionsResult:
    """Collection of rebar suggestions for a beam."""

    beam_id: str
    suggestions: list[RebarSuggestion] = field(default_factory=list)
    current_ast_mm2: float = 0.0
    min_ast_mm2: float = 0.0
    max_savings_percent: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "beam_id": self.beam_id,
            "suggestions": [s.to_dict() for s in self.suggestions],
            "suggestion_count": len(self.suggestions),
            "current_ast_mm2": round(self.current_ast_mm2, 1),
            "min_ast_mm2": round(self.min_ast_mm2, 1),
            "max_savings_percent": round(self.max_savings_percent, 1),
        }


def _safe_get(obj: Any, keys: list[str], default: Any = None) -> Any:
    """Safely extract a value from an object using multiple possible keys."""
    if isinstance(obj, Mapping):
        for key in keys:
            if key in obj and obj[key] is not None:
                return obj[key]
        return default
    for key in keys:
        if hasattr(obj, key) and getattr(obj, key, None) is not None:
            return getattr(obj, key)
    return default


def generate_dashboard(
    design_results: Sequence[Mapping[str, Any]],
) -> DashboardSummary:
    """Generate an aggregated dashboard summary from multiple design results.

    Args:
        design_results: List of design result dictionaries or objects.
            Each should have beam_id, is_valid, utilization, story, etc.

    Returns:
        DashboardSummary with aggregated statistics.

    Example:
        >>> results = [design_beam_1, design_beam_2, ...]
        >>> dashboard = generate_dashboard(results)
        >>> print(f"Pass rate: {dashboard.to_dict()['pass_rate']}%")
    """
    summary = DashboardSummary()
    utilizations: list[float] = []

    for result in design_results:
        summary.total_beams += 1

        is_valid = _safe_get(result, ["is_valid", "valid", "is_ok", "is_safe"])
        utilization = _safe_get(result, ["utilization", "util"], None)
        beam_id = _safe_get(
            result, ["beam_id", "id", "name"], f"beam_{summary.total_beams}"
        )
        story = _safe_get(result, ["story", "floor", "level"], "Unknown")

        strength = result.get("strength_status")
        layout = result.get("layout_status")
        checked_basis = strength is not None or layout is not None
        if checked_basis:
            summary.strength_passed += strength == "PASS"
            summary.strength_failed += strength == "FAIL"
            decision = (
                "failed"
                if strength == "FAIL" or layout == "FAIL"
                else "passed" if strength == layout == "PASS" else "held"
            )
        else:
            decision = (
                "passed"
                if is_valid is True
                else "failed" if is_valid is False else "held"
            )
            summary.strength_passed += is_valid is True
            summary.strength_failed += is_valid is False
        envelope = _safe_get(result, ["envelope", "result_envelope"])
        status = _safe_get(
            envelope, ["overall_status"], _safe_get(result, ["engineering_status"])
        )
        if status == "FAIL":
            decision = "failed"
        elif decision == "passed" and status is not None and status != "PASS":
            decision = "held"
        if decision == "passed":
            summary.passed += 1
        elif decision == "failed":
            summary.failed += 1
        else:
            summary.held += 1

        # Track utilization
        if (
            isinstance(utilization, (int, float))
            and not isinstance(utilization, bool)
            and math.isfinite(utilization)
            and utilization >= 0
        ):
            utilizations.append(float(utilization))

        # Critical beams (utilization > 0.95 or failed)
        if decision == "failed" or (
            isinstance(utilization, (int, float))
            and utilization > _CRITICAL_UTILIZATION_THRESHOLD
        ):
            summary.critical_beams.append(str(beam_id))

        # Warnings
        warnings = _safe_get(result, ["warnings", "remarks"], [])
        if isinstance(warnings, list):
            summary.warnings_count += len(warnings)

        span_mm = _safe_get(result, ["span_mm", "span"], 5000.0)
        if checked_basis:
            weight = result.get("checked_steel_weight_kg")
            if decision == "passed" and weight is not None:
                summary.total_steel_kg += float(weight)
        else:
            ast_mm2 = _safe_get(
                result, ["ast_provided", "ast_provided_mm2", "ast"], 0.0
            )
            if ast_mm2 and span_mm:
                # Legacy tension-area estimate.
                summary.total_steel_kg += float(ast_mm2) * float(span_mm) / 1e6 * 7.85

        # Concrete volume
        b_mm = _safe_get(result, ["b_mm", "width_mm", "width"], 300.0)
        d_mm = _safe_get(result, ["D_mm", "depth_mm", "depth"], 500.0)
        if b_mm and d_mm and span_mm:
            volume_m3 = float(b_mm) * float(d_mm) * float(span_mm) / 1e9
            summary.total_concrete_m3 += volume_m3

        # By story tracking
        story_str = str(story)
        if story_str not in summary.by_story:
            summary.by_story[story_str] = {"total": 0, "passed": 0, "failed": 0}
        summary.by_story[story_str]["total"] += 1
        counts = summary.by_story[story_str]
        counts[decision] = counts.get(decision, 0) + 1

    # Calculate averages
    if utilizations:
        summary.avg_utilization = sum(utilizations) / len(utilizations)
        summary.max_utilization = max(utilizations)
        summary.min_utilization = min(utilizations)
    elif summary.total_beams:
        summary.avg_utilization = summary.max_utilization = summary.min_utilization = (
            None
        )

    return summary


def code_checks_live(
    beam: Mapping[str, Any],
    config: Mapping[str, Any] | None = None,
) -> CodeCheckResult:
    """Screen a rectangular tension layer at its declared depth for either moment sign.

    The caller supplies steel on the tension face for that sign. A section screen
    cannot establish placement, shear, serviceability, anchorage or member safety.
    """
    warnings = [
        "Tension section only. Verify placement, shear, service and anchorage separately."
    ]
    width = _safe_get(beam, ["b_mm", "width_mm", "width", "b"])
    depth = _safe_get(beam, ["D_mm", "depth_mm", "depth", "D"])
    effective = _safe_get(beam, ["d_mm", "effective_depth"])
    concrete = _safe_get(beam, ["fck_mpa", "fck", "fck_nmm2"])
    steel = _safe_get(beam, ["fy_mpa", "fy", "fy_nmm2"])
    demand = _safe_get(beam, ["mu_knm", "moment"])
    if width is not None and float(width) < 200:
        warnings.append("Width below 200mm. Confirm fit and detailing.")
    area = float(_safe_get(config, ["ast_mm2", "ast_provided", "ast"], 0))
    count = _safe_get(config, ["bar_count", "bars"], 0)
    if not isinstance(count, int) or isinstance(count, bool) or count < 0:
        raise ValueError("A non-negative whole bar count is required")
    if count:
        diameter = float(_safe_get(config, ["bar_dia_mm", "bar_dia"], 0))
        if diameter <= 0:
            raise ValueError("Bar diameter is required with a bar count")
        area = count * math.pi * (diameter / 2) ** 2
    if None in (width, depth, effective, concrete, steel, demand) or area == 0:
        return CodeCheckResult(
            False,
            warnings=warnings
            + [
                "Incomplete screen. Supply width, overall and effective depths, grades, signed moment and tension steel."
            ],
            governing_check="Missing section data",
        )
    b, D, d, fck, fy, moment = map(
        float, (width, depth, effective, concrete, steel, demand)
    )
    if not math.isfinite(D) or not 0 < d < D:
        raise ValueError("Effective depth must lie inside the section")
    span = _safe_get(beam, ["span_mm", "span"])
    if span is not None and float(span) / d > 20:
        warnings.append(
            "Span/effective depth exceeds the basic simply-supported ratio of 20. Check deflection."
        )
    layer = check_supplied_layer(
        width_mm=b,
        d_mm=d,
        area_mm2=area,
        moment_kn_m=moment,
        fck_n_per_mm2=fck,
        fy_n_per_mm2=fy,
    )
    minimum = min_steel_area(b, d, fy)
    maximum = max_steel_area(b, D)
    checks: list[dict[str, Any]] = [
        {
            "name": "Minimum Steel",
            "clause": "26.5.1.1",
            "passed": area >= minimum,
            "value": area,
            "limit": minimum,
            "utilization": minimum / area,
        },
        {
            "name": "Maximum Steel",
            "clause": "26.5.1.1",
            "passed": area <= maximum,
            "value": area,
            "limit": maximum,
            "utilization": area / maximum,
        },
        {
            "name": "Neutral Axis for Tension Strain",
            "clause": "38.1(f)",
            "passed": layer.strain_passed,
            "value": layer.neutral_axis_mm,
            "limit": layer.limiting_neutral_axis_mm,
            "utilization": layer.neutral_axis_mm / layer.limiting_neutral_axis_mm,
        },
    ]
    capacity = layer.resistance_kn_m
    if capacity is not None:
        checks.append(
            {
                "name": "Moment Capacity",
                "clause": "Annex G",
                "passed": layer.moment_passed,
                "value": abs(moment),
                "limit": capacity,
                "utilization": abs(moment) / capacity,
            }
        )
    failures = [str(c["name"]) for c in checks if not c["passed"]]
    governing = max(checks, key=lambda c: float(c["utilization"]))
    return CodeCheckResult(
        not failures,
        checks,
        failures,
        warnings,
        float(governing["utilization"]),
        str(governing["name"]),
    )


def suggest_rebar_options(
    beam: Mapping[str, Any],
    targets: Mapping[str, Any] | None = None,
) -> RebarSuggestionsResult:
    """Suggest optimized rebar configurations for a beam.

    Args:
        beam: Beam parameters including required Ast, dimensions
        targets: Optional optimization targets (minimize_cost, minimize_bars, etc.)

    Returns:
        RebarSuggestionsResult with suggested configurations.

    Example:
        >>> result = suggest_rebar_options(beam_data)
        >>> for sug in result.suggestions:
        ...     print(f"{sug.title}: saves {sug.savings_percent}%")
    """
    suggestions: list[RebarSuggestion] = []

    beam_id = str(_safe_get(beam, ["beam_id", "id", "name"], "beam"))
    ast_required = float(_safe_get(beam, ["ast_required", "ast_req", "ast"], 0))
    ast_provided = float(_safe_get(beam, ["ast_provided", "ast_prov"], 0))
    current_bar_count = int(_safe_get(beam, ["bar_count", "bars"], 0))
    current_bar_dia = float(_safe_get(beam, ["bar_dia_mm", "bar_dia"], 16))
    b_mm = float(_safe_get(beam, ["b_mm", "width_mm", "width"], 300))
    cover_mm = float(_safe_get(beam, ["cover_mm", "cover"], 40))

    # Standard bar diameters
    bar_dias = [10, 12, 16, 20, 25, 32]

    if current_bar_count > 0:
        ast_provided = current_bar_count * math.pi * (current_bar_dia / 2) ** 2
    if not all(
        math.isfinite(v) and v >= 0
        for v in (ast_required, ast_provided, b_mm, cover_mm)
    ):
        raise ValueError(
            "Beam geometry and steel areas must be finite and non-negative"
        )
    if not ast_required or ast_provided <= ast_required:
        return RebarSuggestionsResult(
            beam_id=beam_id,
            suggestions=[],
            current_ast_mm2=ast_provided,
            min_ast_mm2=ast_required,
            max_savings_percent=0,
        )
    max_savings = 0.0
    for dia in bar_dias:
        option = optimize_bar_arrangement(
            ast_required_mm2=ast_required,
            b_mm=b_mm,
            cover_mm=cover_mm,
            allowed_dia_mm=(dia,),
            max_layers=1,
            stirrup_dia_mm=8,
            agg_size_mm=20,
        ).arrangement
        if option is None:
            continue
        bars_needed = option.count
        ast_new = option.area_provided
        excess = ast_new - ast_required
        savings = (
            (ast_provided - ast_new) / max(ast_provided, 1) * 100
            if ast_provided > 0
            else 0
        )

        if savings > 1:  # Only suggest if meaningful savings
            impact = "HIGH" if savings > 10 else ("MEDIUM" if savings > 5 else "LOW")
            suggestions.append(
                RebarSuggestion(
                    id=f"opt_{dia}mm_{bars_needed}bars",
                    title=f"{bars_needed}Ø{dia}mm",
                    description="Single-layer area and spacing trial with 8 mm links and 20 mm aggregate. Recheck actual depth, strength, service and anchorage.",
                    impact=impact,
                    savings_percent=savings,
                    suggested_config={
                        "bar_count": bars_needed,
                        "bar_dia_mm": dia,
                        "ast_provided_mm2": ast_new,
                        "excess_mm2": round(excess, 1),
                    },
                    rationale=f"Provides {ast_new:.0f} mm² ({excess:.0f} mm² excess). Reduces tension area by {savings:.1f}%.",
                )
            )
            max_savings = max(max_savings, savings)

    # Sort by savings (descending)
    suggestions.sort(key=lambda s: s.savings_percent, reverse=True)

    return RebarSuggestionsResult(
        beam_id=beam_id,
        suggestions=suggestions[:5],  # Top 5 suggestions
        current_ast_mm2=ast_provided,
        min_ast_mm2=ast_required,
        max_savings_percent=max_savings,
    )
