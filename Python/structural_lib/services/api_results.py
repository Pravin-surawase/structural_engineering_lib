# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Module:       api_results
Description:  Result dataclasses for API functions.

This module provides result objects for API functions that previously returned dicts.
All result classes inherit from BaseResult to ensure consistent interface.

Related:
- TASK-210 (Apply API Guidelines to api.py)
- docs/guidelines/result-object-standard.md
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any

from structural_lib.core.result_base import BaseResult

# =============================================================================
# Design and Detail Combined Result
# =============================================================================


@dataclass(frozen=True)
class FlangedBeamDesignResult:
    """Composed sagging T-beam design result for the bounded INDIA-1A route.

    ``design`` contains the maintained flexure, web-shear, and optional
    serviceability results.  The remaining fields preserve the section
    geometry, load-case meaning, provenance, and explicit held boundaries that
    distinguish this route from the ordinary rectangular beam workflow.
    """

    design: Any  # ComplianceCaseResult; Any avoids a service/core import cycle.
    beam_type: str
    moment_region: str
    load_case_basis: str
    bw_mm: float
    bf_geometric_mm: float
    bf_effective_mm: float
    Df_mm: float
    D_mm: float
    d_mm: float
    span_mm: float
    source: str
    clause_refs: dict[str, str]
    assumptions: tuple[str, ...]
    holds: tuple[str, ...]
    is_ok: bool

    def to_dict(self) -> dict[str, Any]:
        """Return a serialization-ready result with explicit units."""

        def _jsonable(value: Any) -> Any:
            if isinstance(value, Enum):
                return value.name
            if isinstance(value, dict):
                return {key: _jsonable(item) for key, item in value.items()}
            if isinstance(value, (list, tuple)):
                return [_jsonable(item) for item in value]
            return value

        return {
            "design": _jsonable(asdict(self.design)),
            "beam_type": self.beam_type,
            "moment_region": self.moment_region,
            "load_case_basis": self.load_case_basis,
            "geometry": {
                "bw_mm": self.bw_mm,
                "bf_geometric_mm": self.bf_geometric_mm,
                "bf_effective_mm": self.bf_effective_mm,
                "Df_mm": self.Df_mm,
                "D_mm": self.D_mm,
                "d_mm": self.d_mm,
                "span_mm": self.span_mm,
            },
            "explicit_units": {
                "length": "mm",
                "force": "kN",
                "moment": "kN·m",
                "stress": "N/mm²",
            },
            "source": self.source,
            "clause_refs": dict(self.clause_refs),
            "assumptions": list(self.assumptions),
            "holds": list(self.holds),
            "is_ok": self.is_ok,
        }


@dataclass
class DesignAndDetailResult:
    """Combined result from design_and_detail_beam_is456().

    This class bundles the design result (strength checks) with detailing
    output (bar arrangements, stirrups) in a single convenient package.

    Note: This class is not frozen because it contains mutable nested objects.
    For serialization, use to_dict() or to_json().

    Attributes:
        beam_id: Beam identifier
        story: Story/level name
        design: Design result with flexure/shear/serviceability checks
        detailing: Detailing result with bar/stirrup arrangements
        geometry: Beam geometry dict (b_mm, D_mm, span_mm, cover_mm)
        materials: Material properties dict (fck_nmm2, fy_nmm2)
        is_ok: True if both design and detailing are valid
        remarks: Combined remarks from design and detailing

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
        >>> result.to_dict()  # Serialize
        >>> result.to_json()  # JSON string
    """

    beam_id: str
    story: str
    design: Any  # ComplianceCaseResult - avoid circular import
    detailing: Any  # BeamDetailingResult - avoid circular import
    geometry: dict[str, float]
    materials: dict[str, float]
    is_ok: bool
    remarks: str = ""

    def summary(self) -> str:
        """Human-readable summary of combined result."""
        b = self.geometry.get("b_mm", 0)
        D = self.geometry.get("D_mm", 0)
        ast = self.design.flexure.Ast_required if self.design else 0
        status = "OK" if self.is_ok else "FAIL"
        return f"{self.beam_id}@{self.story}: {b:.0f}×{D:.0f}mm, Ast={ast:.0f}mm², {status}"

    def to_dict(self) -> dict[str, Any]:
        """Convert to serializable dictionary.

        Handles nested dataclasses by using dataclasses.asdict().

        Returns:
            Dictionary representation suitable for JSON serialization
        """
        from dataclasses import asdict, is_dataclass
        from enum import Enum

        def _safe_serialize(obj: Any) -> Any:
            """Safely serialize an object, handling edge cases."""
            if obj is None:
                return None
            if isinstance(obj, Enum):
                return obj.name
            if is_dataclass(obj) and not isinstance(obj, type):
                try:
                    return asdict(obj)
                except Exception:
                    # Fallback for complex dataclasses
                    return str(obj)
            return obj

        return {
            "beam_id": self.beam_id,
            "story": self.story,
            "design": _safe_serialize(self.design),
            "detailing": _safe_serialize(self.detailing),
            "geometry": self.geometry.copy(),
            "materials": self.materials.copy(),
            "is_ok": self.is_ok,
            "remarks": self.remarks,
        }

    def to_json(self, indent: int = 2) -> str:
        """Convert to JSON string.

        Args:
            indent: JSON indentation level (default: 2)

        Returns:
            JSON-formatted string of the complete result
        """
        import json

        return json.dumps(self.to_dict(), indent=indent, default=str)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> DesignAndDetailResult:
        """Create instance from dictionary.

        Note: This creates a partial reconstruction. The design and detailing
        objects are stored as dicts since full reconstruction requires the
        original dataclass definitions.

        Args:
            data: Dictionary from to_dict() or JSON.loads()

        Returns:
            DesignAndDetailResult instance
        """
        return cls(
            beam_id=data["beam_id"],
            story=data["story"],
            design=data.get("design"),  # Stored as dict
            detailing=data.get("detailing"),  # Stored as dict
            geometry=data.get("geometry", {}),
            materials=data.get("materials", {}),
            is_ok=data.get("is_ok", False),
            remarks=data.get("remarks", ""),
        )


# =============================================================================
# Cost Optimization Results
# =============================================================================


@dataclass(frozen=True)
class CostBreakdown:
    """Cost breakdown for a beam design.

    Attributes:
        concrete_cost: Cost of concrete (currency units)
        steel_cost: Cost of steel reinforcement (currency units)
        formwork_cost: Cost of formwork (currency units)
        labor_adjustment: Labor cost adjustment (currency units)
        total_cost: Total cost (currency units)
        currency: Currency code (e.g., "INR", "USD")
    """

    concrete_cost: float
    steel_cost: float
    formwork_cost: float
    labor_adjustment: float
    total_cost: float
    currency: str


@dataclass(frozen=True)
class OptimalDesign:
    """Optimal beam design candidate.

    Attributes:
        b_mm: Beam width (mm)
        D_mm: Overall depth (mm)
        d_mm: Effective depth (mm)
        fck_nmm2: Concrete strength (N/mm²)
        fy_nmm2: Steel yield strength (N/mm²)
        cost_breakdown: Detailed cost breakdown
        is_valid: Whether the section passed the specified sizing checks
        failure_reason: Reason for failure if not valid
    """

    b_mm: float
    D_mm: float
    d_mm: float
    fck_nmm2: float
    fy_nmm2: float
    cost_breakdown: CostBreakdown
    is_valid: bool
    failure_reason: str | None = None
    ast_required_mm2: float = 0.0
    asc_required_mm2: float = 0.0
    longitudinal_steel_weight_kg: float = 0.0
    flexural_utilization: float = 0.0
    shear_utilization: float = 0.0
    stirrup_utilization: float = 0.0
    shear_tau_v_nmm2: float = 0.0
    shear_tau_c_nmm2: float = 0.0
    shear_tau_c_max_nmm2: float = 0.0
    stirrup_spacing_mm: float = 0.0
    effective_depth_deduction_mm: float = 0.0
    shear_reinforcement_area_mm2: float = 0.0
    code_edition: str = "IS 456:2000"
    clause_refs: dict[str, str] = field(default_factory=dict)
    quantity_basis: str = ""


@dataclass(frozen=True)
class CostTrial:
    """One sizing grid point in input order, including ties and exclusions."""

    b_mm: int
    D_mm: int
    d_mm: float
    fck_nmm2: int
    fy_nmm2: int
    total_cost: float | None
    longitudinal_steel_weight_kg: float | None
    stirrup_spacing_mm: float | None
    failure_reason: str | None
    tied_for_minimum: bool


@dataclass(frozen=True)
class CostOptimizationResult(BaseResult):
    """Result from optimize_beam_cost().

    Compares preliminary singly reinforced sections for flexure and shear.
    The trial prices exclude detailing and serviceability verification.

    Attributes:
        optimal_design: Best design found
        baseline_cost: Conservative design cost for comparison
        savings_amount: Cost saved vs baseline (currency units)
        savings_percent: Percentage cost saved
        alternatives: Next 3 cheapest valid designs
        candidates_evaluated: Total candidates evaluated
        candidates_valid: Number of valid candidates
        computation_time_sec: Time taken for optimization

    Example:
        >>> result = optimize_beam_cost(...)
        >>> print(result.summary())
        'Optimal: 300×500mm, Cost: INR 45,230, Savings: 18.5%'
        >>> print(f"Width: {result.optimal_design.b_mm}mm")
        >>> print(f"Savings: {result.optimal_design.cost_breakdown.currency}"
        ...       f"{result.savings_amount:,.0f}")
    """

    optimal_design: OptimalDesign
    baseline_cost: float
    savings_amount: float
    savings_percent: float
    alternatives: list[OptimalDesign]
    candidates_evaluated: int
    candidates_valid: int
    computation_time_sec: float
    trials: tuple[CostTrial, ...] = ()

    def summary(self) -> str:
        """Human-readable summary of optimization result."""
        design = self.optimal_design
        return (
            f"Optimal: {design.b_mm:.0f}×{design.D_mm:.0f}mm, "
            f"Cost: {design.cost_breakdown.currency}{design.cost_breakdown.total_cost:,.0f}, "
            f"Savings: {self.savings_percent:.1f}%"
        )


# =============================================================================
# Design Suggestions Results
# =============================================================================


@dataclass(frozen=True)
class Suggestion:
    """Single design improvement suggestion.

    Attributes:
        category: Category (e.g., "geometry", "steel", "cost")
        title: Brief title
        impact: Impact level - "LOW", "MEDIUM", or "HIGH"
        confidence: Confidence score (0.0-1.0)
        rationale: Detailed explanation with reasoning
        estimated_benefit: Quantified benefit if possible
        action_steps: Concrete steps to implement
        clause_refs: IS 456 clause references
    """

    category: str
    title: str
    impact: str  # LOW, MEDIUM, HIGH
    confidence: float  # 0.0-1.0
    rationale: str
    estimated_benefit: str | None
    action_steps: list[str]
    clause_refs: list[str]


@dataclass(frozen=True)
class DesignSuggestionsResult(BaseResult):
    """Result from suggest_beam_design_improvements().

    Provides AI-driven suggestions for improving a beam design across
    multiple dimensions: geometry, steel detailing, cost, constructability,
    serviceability, and materials.

    Attributes:
        suggestions: List of suggestions sorted by priority
        total_count: Total number of suggestions
        high_impact_count: Number of HIGH impact suggestions
        medium_impact_count: Number of MEDIUM impact suggestions
        low_impact_count: Number of LOW impact suggestions
        analysis_time_ms: Time taken for analysis
        engine_version: Suggestion engine version

    Example:
        >>> result = suggest_beam_design_improvements(...)
        >>> print(result.summary())
        'Found 8 suggestions: 2 high, 4 medium, 2 low impact'
        >>> for sug in result.suggestions[:3]:
        ...     print(f"  • [{sug.impact}] {sug.title}")
    """

    suggestions: list[Suggestion]
    total_count: int
    high_impact_count: int
    medium_impact_count: int
    low_impact_count: int
    analysis_time_ms: float
    engine_version: str

    def summary(self) -> str:
        """Human-readable summary of suggestions."""
        return (
            f"Found {self.total_count} suggestions: "
            f"{self.high_impact_count} high, "
            f"{self.medium_impact_count} medium, "
            f"{self.low_impact_count} low impact"
        )

    def high_impact_suggestions(self) -> list[Suggestion]:
        """Get only HIGH impact suggestions."""
        return [s for s in self.suggestions if s.impact == "HIGH"]

    def by_category(self, category: str) -> list[Suggestion]:
        """Get suggestions for a specific category."""
        return [s for s in self.suggestions if s.category == category]


# =============================================================================
# Smart Analysis Results
# =============================================================================


@dataclass(frozen=True)
class SmartAnalysisResult(BaseResult):
    """Result from smart_analyze_design().

    Unified dashboard combining cost optimization, design suggestions,
    sensitivity analysis, and constructability assessment.

    Attributes:
        summary_data: Overall summary (overall_score, recommendations_count, etc.)
        metadata: Analysis metadata (analysis_time, modules_run, etc.)
        cost: Cost optimization results (optional)
        suggestions: Design improvement suggestions (optional)
        sensitivity: Sensitivity analysis results (optional)
        constructability: Constructability assessment (optional)

    Example:
        >>> result = smart_analyze_design(...)
        >>> print(result.summary())
        'Analysis Score: 78.5/100'
        >>> print(result.to_json())  # JSON string
        >>> print(result.to_text())  # Formatted text report
    """

    summary_data: dict[str, Any]
    metadata: dict[str, Any]
    cost: dict[str, Any] | None = None
    suggestions: dict[str, Any] | None = None
    sensitivity: dict[str, Any] | None = None
    constructability: dict[str, Any] | None = None

    def summary(self) -> str:
        """Human-readable summary of analysis."""
        score = self.summary_data.get("overall_score", 0)
        return f"Analysis Score: {score * 100:.1f}/100"

    def to_json(self) -> str:
        """Convert to JSON string.

        Returns:
            JSON-formatted string of the complete analysis

        Example:
            >>> result = smart_analyze_design(...)
            >>> json_str = result.to_json()
            >>> print(json_str[:100])
        """
        import json

        return json.dumps(self.to_dict(), indent=2)

    def to_text(self) -> str:
        """Convert to formatted text report.

        Returns:
            Multi-line text report with sections

        Example:
            >>> result = smart_analyze_design(...)
            >>> print(result.to_text())
            === Smart Design Analysis Report ===
            Overall Score: 78.5/100
            ...
        """
        lines = ["=== Smart Design Analysis Report ===", ""]

        # Summary section
        score = self.summary_data.get("overall_score", 0)
        lines.append(f"Overall Score: {score * 100:.1f}/100")
        lines.append("")

        # Cost section
        if self.cost:
            lines.append("Cost Optimization:")
            savings = self.cost.get("savings_percent", 0)
            lines.append(f"  Savings: {savings:.1f}%")
            lines.append("")

        # Suggestions section
        if self.suggestions:
            lines.append("Design Suggestions:")
            high = self.suggestions.get("high_impact_count", 0)
            med = self.suggestions.get("medium_impact_count", 0)
            low = self.suggestions.get("low_impact_count", 0)
            lines.append(f"  {high} high, {med} medium, {low} low impact")
            lines.append("")

        # Sensitivity section
        if self.sensitivity:
            lines.append("Sensitivity Analysis: Available")
            lines.append("")

        # Constructability section
        if self.constructability:
            lines.append("Constructability Assessment: Available")
            score = self.constructability.get("score", 0)
            lines.append(f"  Score: {score * 100:.1f}/100")
            lines.append("")

        return "\n".join(lines)
