# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Multi-Objective Optimization Module
====================================

NSGA-II implementation for Pareto-optimal beam designs.

Features:
- Multi-objective optimization (cost vs utilization vs steel weight)
- Pareto front generation
- Pure Python implementation (no external dependencies)
- Preliminary, fixed-action single-layer screening

Example:
    >>> from structural_lib.services.multi_objective_optimizer import optimize_pareto_front
    >>> result = optimize_pareto_front(
    ...     span_mm=5000, mu_knm=120, vu_kn=80,
    ...     objectives=['cost', 'steel_weight', 'utilization']
    ... )
    >>> print(f"Found {len(result.pareto_front)} Pareto-optimal designs")

Author: AI Agent (Session 24 Part 4)
Version: 1.0.0
"""

from __future__ import annotations

import logging
import math
import time
from dataclasses import dataclass, field
from itertools import product
from typing import Any

from structural_lib.codes.is456.beam import detailing, flexure, shear
from structural_lib.codes.is456.common.supplied_flexure import check_supplied_layer
from structural_lib.services.costing import (
    CostProfile,
    calculate_beam_cost,
    calculate_steel_weight,
)

logger = logging.getLogger(__name__)

_PT_MIN_COEFF = 0.85  # IS 456 Cl 26.5.1.1
_MU_LIM_WARNING_RATIO = 0.9
_HIGH_UTILIZATION_THRESHOLD = 0.85
_SUPPORTED_OBJECTIVES = frozenset({"cost", "steel_weight", "utilization"})
_DEFAULT_ASV_MM2 = 100.53  # two-legged 8 mm stirrup
_PARETO_LIMITATIONS = (
    "Preliminary sizing only. is_safe covers one tension row at D-d, minimum spacing and shear. The 0.36/0.42 block credits no opposite steel.",
    "Cost and weight use the proposed longitudinal bars over the span. Cover, anchorage, laps, stock, waste and placement remain unverified.",
    "Best observed within the tested proposals. One minimum-area row is tried per section and grade. Ties retain the first proposal.",
    "Torsion and torsion-shear interaction are not evaluated.",
    "Serviceability is not evaluated.",
    "Stirrup mass and cost are excluded because perimeter and anchorage inputs are absent.",
    "The supplied actions are fixed inputs; global analysis and action redistribution are not performed.",
)


@dataclass
class ParetoCandidate:
    """A candidate beam design on the Pareto front.

    Attributes:
        b_mm: Beam width (mm)
        D_mm: Beam total depth (mm)
        d_mm: Effective depth (mm)
        fck_nmm2: Concrete grade (N/mm²)
        fy_nmm2: Steel grade (N/mm²)
        ast_required: Required steel area (mm²)
        ast_provided: Provided steel area (mm²)
        bar_config: Bar configuration string (e.g., "4-16mm")
        cost: Total cost (INR)
        steel_weight_kg: Steel weight (kg)
        utilization: Governing ratio, unavailable if strain disallows resistance
        flexural_utilization: Demand divided by supplied-row resistance
        shear_utilization: Maximum concrete shear-stress utilization
        stirrup_utilization: Required-to-provided stirrup utilization
        is_safe: Whether preliminary sizing and shear checks pass
        governing_clauses: IS 456 clauses that govern this design
        rank: Pareto rank (1 = best front)
        crowding_distance: NSGA-II crowding distance
    """

    b_mm: int
    D_mm: int
    d_mm: float
    fck_nmm2: int
    fy_nmm2: int
    ast_required: float
    ast_provided: float
    bar_config: str
    cost: float
    steel_weight_kg: float
    utilization: float | None
    is_safe: bool
    flexural_utilization: float | None = 0.0
    shear_utilization: float = 0.0
    stirrup_utilization: float = 0.0
    shear_tau_v_nmm2: float = 0.0
    shear_tau_c_nmm2: float = 0.0
    shear_tau_c_max_nmm2: float = 0.0
    stirrup_spacing_mm: float = 0.0
    shear_reinforcement_area_mm2: float = _DEFAULT_ASV_MM2
    governing_clauses: list[str] = field(default_factory=list)
    rank: int = 0
    crowding_distance: float = 0.0
    candidate_id: int = 0
    clear_gap_mm: float = 0.0
    neutral_axis_mm: float = 0.0
    limiting_neutral_axis_mm: float = 0.0
    resistance_knm: float | None = None
    rejection_reasons: tuple[str, ...] = ()
    equilibrium_moment_knm: float | None = None

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for UI consumption."""
        return {
            "candidate_id": self.candidate_id,
            "clear_gap_mm": self.clear_gap_mm,
            "neutral_axis_mm": self.neutral_axis_mm,
            "limiting_neutral_axis_mm": self.limiting_neutral_axis_mm,
            "resistance_knm": self.resistance_knm,
            "equilibrium_moment_knm": self.equilibrium_moment_knm,
            "rejection_reasons": list(self.rejection_reasons),
            "b_mm": self.b_mm,
            "D_mm": self.D_mm,
            "d_mm": self.d_mm,
            "fck_nmm2": self.fck_nmm2,
            "fy_nmm2": self.fy_nmm2,
            "ast_required": round(self.ast_required, 1),
            "ast_provided": round(self.ast_provided, 1),
            "bar_config": self.bar_config,
            "cost": round(self.cost, 2),
            "steel_weight_kg": round(self.steel_weight_kg, 2),
            "utilization": (
                round(self.utilization, 3) if self.utilization is not None else None
            ),
            "flexural_utilization": (
                round(self.flexural_utilization, 3)
                if self.flexural_utilization is not None
                else None
            ),
            "shear_utilization": round(self.shear_utilization, 3),
            "stirrup_utilization": round(self.stirrup_utilization, 3),
            "shear_tau_v_nmm2": round(self.shear_tau_v_nmm2, 4),
            "shear_tau_c_nmm2": round(self.shear_tau_c_nmm2, 4),
            "shear_tau_c_max_nmm2": round(self.shear_tau_c_max_nmm2, 4),
            "stirrup_spacing_mm": round(self.stirrup_spacing_mm, 1),
            "shear_reinforcement_area_mm2": round(self.shear_reinforcement_area_mm2, 2),
            "is_safe": self.is_safe,
            "governing_clauses": self.governing_clauses,
            "rank": self.rank,
            "crowding_distance": (
                round(self.crowding_distance, 4)
                if math.isfinite(self.crowding_distance)
                else 9999.0
            ),
        }


@dataclass
class ParetoOptimizationResult:
    """Result of Pareto multi-objective optimization.

    Attributes:
        pareto_front: List of Pareto-optimal designs (rank 1)
        all_candidates: All valid candidates evaluated
        objectives_used: Objectives optimized
        generations: Number of NSGA-II generations run
        computation_time_sec: Time taken
        best_by_cost: Cheapest design
        best_by_utilization: Most efficient design
        best_by_weight: Lightest design
    """

    pareto_front: list[ParetoCandidate]
    all_candidates: list[ParetoCandidate]
    objectives_used: list[str]
    generations: int
    computation_time_sec: float
    best_by_cost: ParetoCandidate | None
    best_by_utilization: ParetoCandidate | None
    best_by_weight: ParetoCandidate | None
    limitations: tuple[str, ...] = _PARETO_LIMITATIONS
    rejected_candidates: list[ParetoCandidate] = field(default_factory=list)
    grid_size: int = 0
    untested_sections: int = 0
    side_axis_mm: float = 40.0
    aggregate_mm: float = 20.0
    currency: str = "INR"

    @property
    def tested_candidates(self) -> int:
        """Proposals after sizing and shear, including rejected physical rows."""
        return len(self.all_candidates) + len(self.rejected_candidates)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for UI consumption."""
        return {
            "pareto_front": [c.to_dict() for c in self.pareto_front],
            "pareto_count": len(self.pareto_front),
            "total_candidates": len(self.all_candidates),
            "tested_candidates": self.tested_candidates,
            "rejected_candidates": [c.to_dict() for c in self.rejected_candidates],
            "grid_size": self.grid_size,
            "untested_sections": self.untested_sections,
            "side_axis_mm": self.side_axis_mm,
            "aggregate_mm": self.aggregate_mm,
            "currency": self.currency,
            "objectives_used": self.objectives_used,
            "generations": self.generations,
            "computation_time_sec": round(self.computation_time_sec, 3),
            "best_by_cost": self.best_by_cost.to_dict() if self.best_by_cost else None,
            "best_by_utilization": (
                self.best_by_utilization.to_dict() if self.best_by_utilization else None
            ),
            "best_by_weight": (
                self.best_by_weight.to_dict() if self.best_by_weight else None
            ),
            "limitations": list(self.limitations),
        }


# IS 456 clause references for governing decisions
GOVERNING_CLAUSES = {
    "min_steel": {
        "clause": "26.5.1.1(a)",
        "title": "Minimum tension steel",
        "description": "Ast,min = 0.85*b*d/fy",
    },
    "max_steel": {
        "clause": "26.5.1.1(b)",
        "title": "Maximum tension steel",
        "description": "pt_max = 4%",
    },
    "flexure_design": {
        "clause": "38.1",
        "title": "Flexural design",
        "description": "Stress block coefficients",
    },
    "mu_limit": {
        "clause": "G-1.1(c)",
        "title": "Limiting moment capacity",
        "description": "Limiting moment at the governing neutral-axis depth",
    },
    "shear_design": {
        "clause": "40.1",
        "title": "Shear design",
        "description": "Nominal shear stress τv",
    },
    "cover": {
        "clause": "Table 16",
        "title": "Nominal cover",
        "description": "Based on exposure condition",
    },
}


def _get_bar_configuration(ast_required: float, b_mm: float) -> tuple[int, int, float]:
    """Preserve proposal order. A fallback over eight bars is screened out."""
    options = (12, 16, 20, 25, 32) if b_mm >= 400 else (12, 16, 20, 25)
    rows = []
    for diameter in options:
        area = math.pi * diameter**2 / 4
        count = max(2, math.ceil(ast_required / area))
        if count <= 8 and count * area >= ast_required:
            rows.append((count, diameter, count * area))
    if rows:
        return min(rows, key=lambda row: row[2])
    area = math.pi * 20**2 / 4
    count = math.ceil(ast_required / area)
    return count, 20, count * area


def _dominates(a: list[float], b: list[float]) -> bool:
    """Check if solution a dominates solution b (minimization).

    Args:
        a: Objective values for solution a
        b: Objective values for solution b

    Returns:
        True if a dominates b (a <= b in all objectives, a < b in at least one)
    """
    all_less_equal = all(ai <= bi for ai, bi in zip(a, b, strict=True))
    any_less = any(ai < bi for ai, bi in zip(a, b, strict=True))
    return all_less_equal and any_less


def _ranked_utilization(candidate: ParetoCandidate) -> float:
    if candidate.utilization is None:
        raise ValueError("An admissible resistance is required to rank utilization")
    return candidate.utilization


def _objective_value(candidate: ParetoCandidate, objective: str) -> float:
    """One minimization convention for dominance and crowding."""
    if objective == "cost":
        return candidate.cost
    if objective == "steel_weight":
        return candidate.steel_weight_kg
    if objective == "utilization":
        return 1.0 - _ranked_utilization(candidate)
    raise ValueError(f"Unsupported Pareto objective: {objective!r}")


def _fast_non_dominated_sort(
    candidates: list[ParetoCandidate],
    objectives: list[str],
) -> list[list[ParetoCandidate]]:
    """NSGA-II fast non-dominated sorting.

    Args:
        candidates: List of candidates to sort
        objectives: List of objective names to minimize

    Returns:
        List of fronts (front 0 = Pareto optimal)
    """
    if not candidates:
        return []

    n = len(candidates)

    scores = [[_objective_value(c, obj) for obj in objectives] for c in candidates]

    # Domination count and dominated set for each candidate
    domination_count = [0] * n
    dominated_by: list[list[int]] = [[] for _ in range(n)]

    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            obj_i, obj_j = scores[i], scores[j]
            if _dominates(obj_i, obj_j):
                dominated_by[i].append(j)
            elif _dominates(obj_j, obj_i):
                domination_count[i] += 1

    # Build fronts
    fronts: list[list[ParetoCandidate]] = []
    current_front_indices = [i for i in range(n) if domination_count[i] == 0]

    while current_front_indices:
        front = [candidates[i] for i in current_front_indices]
        for c in front:
            c.rank = len(fronts) + 1

        fronts.append(front)

        next_front_indices = []
        for i in current_front_indices:
            for j in dominated_by[i]:
                domination_count[j] -= 1
                if domination_count[j] == 0:
                    next_front_indices.append(j)

        current_front_indices = next_front_indices

    return fronts


def _crowding_distance(
    front: list[ParetoCandidate],
    objectives: list[str],
) -> None:
    """Calculate and set crowding distances for a front.

    Args:
        front: List of candidates in a single front
        objectives: List of objective names
    """
    if len(front) <= 2:
        for c in front:
            c.crowding_distance = float("inf")
        return

    # Initialize distances
    for c in front:
        c.crowding_distance = 0.0

    for obj in objectives:
        # Sort by objective
        sorted_front = sorted(front, key=lambda c: _objective_value(c, obj))

        # Boundary points get infinite distance
        sorted_front[0].crowding_distance = float("inf")
        sorted_front[-1].crowding_distance = float("inf")

        # Calculate range
        obj_min = _objective_value(sorted_front[0], obj)
        obj_max = _objective_value(sorted_front[-1], obj)
        obj_range = obj_max - obj_min if obj_max != obj_min else 1.0

        # Add normalized distance
        for i in range(1, len(sorted_front) - 1):
            if sorted_front[i].crowding_distance != float("inf"):
                dist = (
                    _objective_value(sorted_front[i + 1], obj)
                    - _objective_value(sorted_front[i - 1], obj)
                ) / obj_range
                sorted_front[i].crowding_distance += dist


def _get_governing_clauses(
    area: float,
    b: float,
    d: float,
    fy: int,
    moment: float,
    limit: float,
) -> list[str]:
    """Report the proposed row and the relevant sizing limit."""
    keys = ["flexure_design", "shear_design"]
    if area <= 1.1 * _PT_MIN_COEFF * b * d / fy:
        keys.append("min_steel")
    if 100 * area / (b * d) > 3.5:
        keys.append("max_steel")
    if moment > limit * _MU_LIM_WARNING_RATIO:
        keys.append("mu_limit")
    return [
        f"Cl. {GOVERNING_CLAUSES[k]['clause']}: {GOVERNING_CLAUSES[k]['title']}"
        for k in keys
    ] + ["Cl. 26.3.2: Minimum clear spacing"]


def optimize_pareto_front(
    span_mm: float,
    mu_knm: float,
    vu_kn: float,
    objectives: list[str] | None = None,
    cost_profile: CostProfile | None = None,
    cover_mm: float = 40.0,
    max_candidates: int = 50,
    random_seed: int | None = None,
    asv_mm2: float = _DEFAULT_ASV_MM2,
    *,
    side_axis_mm: float = 40.0,
    aggregate_mm: float = 20.0,
) -> ParetoOptimizationResult:
    """Find Pareto-optimal beam designs using NSGA-II inspired algorithm.

    Generates a diverse set of designs varying width, depth, and grades,
    then identifies the Pareto front for the specified objectives.

    Args:
        span_mm: Beam span (mm)
        mu_knm: Factored bending moment (kN·m)
        vu_kn: Factored shear force (kN)
        objectives: List of objectives to optimize. Options:
            - 'cost': Span estimate using the proposed row (minimize)
            - 'steel_weight': Steel weight in kg (minimize)
            - 'utilization': Capacity utilization (maximize, i.e., less over-design)
            Default: ['cost', 'utilization']
        cost_profile: Rates for the preliminary span estimate
        cover_mm: Legacy effective-depth screening offset D-d (default 40 mm).
            This optimizer does not resolve physical clear cover, links, or bar
            centroid geometry separately.
        side_axis_mm: Distance from each side to the outer bar centre (mm).
        aggregate_mm: Maximum aggregate size for clear spacing (mm).
        max_candidates: Sizing and shear proposals to test. Failed rows consume
            budget. The shortlist can be empty. Only grid exhaustion proves
            coverage of the admitted proposals, never all possible layouts.
        random_seed: Retained for compatibility. Enumeration is deterministic.
        asv_mm2: Area of the vertical stirrup legs used by the maintained
            IS 456 shear design (mm²). The default is two-legged 8 mm.

    Returns:
        ParetoOptimizationResult with Pareto front and analysis

    Example:
        >>> result = optimize_pareto_front(
        ...     span_mm=5000, mu_knm=120, vu_kn=80,
        ...     objectives=['cost', 'steel_weight', 'utilization']
        ... )
        >>> print(f"Found {len(result.pareto_front)} Pareto-optimal designs")
        >>> for design in result.pareto_front[:3]:
        ...     print(f"  {design.bar_config}: ₹{design.cost:,.0f}, "
        ...           f"{design.steel_weight_kg:.1f}kg, {design.utilization:.0%}")
    """
    start_time = time.perf_counter()

    if objectives is None:
        objectives = ["cost", "utilization"]

    unknown_objectives = sorted(set(objectives) - _SUPPORTED_OBJECTIVES)
    if unknown_objectives:
        raise ValueError(
            "Unsupported Pareto objective(s): " + ", ".join(unknown_objectives)
        )
    if not objectives:
        raise ValueError("At least one Pareto objective is required")
    numeric_inputs = {
        "span_mm": span_mm,
        "mu_knm": mu_knm,
        "vu_kn": vu_kn,
        "cover_mm": cover_mm,
        "asv_mm2": asv_mm2,
        "side_axis_mm": side_axis_mm,
        "aggregate_mm": aggregate_mm,
    }
    for name, value in numeric_inputs.items():
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a finite real number")
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite real number")
    if span_mm <= 0 or cover_mm <= 0 or asv_mm2 <= 0:
        raise ValueError("span_mm, cover_mm, and asv_mm2 must be positive")
    if mu_knm < 0 or vu_kn < 0:
        raise ValueError("mu_knm and vu_kn must be non-negative factored actions")

    if cost_profile is None:
        cost_profile = CostProfile()

    rates = (
        cost_profile.steel_cost_per_kg,
        cost_profile.formwork_cost_per_m2,
        cost_profile.location_factor,
        cost_profile.congestion_threshold_pt,
        cost_profile.congestion_multiplier,
        *cost_profile.concrete_costs.values(),
    )
    if (
        any(not math.isfinite(v) or v < 0 for v in rates)
        or not cost_profile.currency.strip()
    ):
        raise ValueError("Expected a currency and finite non-negative cost profile")
    if min(side_axis_mm, aggregate_mm) <= 0:
        raise ValueError("side_axis_mm and aggregate_mm must be positive")
    if type(max_candidates) is not int or max_candidates < 1:
        raise ValueError("max_candidates must be a positive integer")

    # Design space
    width_options = [200, 230, 250, 300, 350, 400]
    depth_min = max(300, int(span_mm / 20))
    depth_max = min(900, int(span_mm / 8))
    depth_step = 25
    depth_options = list(range(depth_min, depth_max + 1, depth_step))
    grade_options = [(25, 500), (30, 500), (25, 415), (30, 415)]

    candidates: list[ParetoCandidate] = []
    rejected: list[ParetoCandidate] = []
    grid_size = len(width_options) * len(depth_options) * len(grade_options)
    visited = 0
    for b, D, (fck, fy) in product(width_options, depth_options, grade_options):
        proposal_id = len(candidates) + len(rejected) + 1
        if proposal_id > max_candidates:
            break
        visited += 1
        d = D - cover_mm
        if d <= 100:
            continue
        # Sizing owns the limiting moment and area bounds. Rechecking a
        # minimum area as a percentage can exclude exactly compliant rows.
        try:
            design = flexure.design_singly_reinforced(
                b=b, d=d, d_total=D, mu_knm=mu_knm, fck=fck, fy=fy
            )
        except (ValueError, TypeError, ArithmeticError) as exc:
            logger.debug(
                "Candidate %sx%s M%s Fe%s rejected by flexure design: %s",
                b,
                D,
                fck,
                fy,
                exc,
            )
            continue

        if not design.is_safe or design.Ast_required <= 0:
            continue

        count, diameter, ast_provided = _get_bar_configuration(design.Ast_required, b)

        # Evaluate the same provided longitudinal reinforcement through
        # the maintained shear service.  A flexure-valid candidate is
        # not feasible until both the maximum shear-stress check and
        # the supplied stirrup-area check pass.
        pt_provided = 100.0 * ast_provided / (b * d)
        shear_design = shear.design_shear(
            vu_kn=vu_kn,
            b=b,
            d=d,
            fck=fck,
            fy=fy,
            asv=asv_mm2,
            pt=pt_provided,
        )
        if not shear_design.is_safe:
            continue

        provided_stirrup_capacity_kn = (
            shear.shear_reinforcement_component_kn(
                asv_mm2, fy, d, 90.0, shear_design.spacing
            )
            if shear_design.spacing > 0
            else 0.0
        )
        stirrup_utilization = (
            shear_design.Vus / provided_stirrup_capacity_kn
            if shear_design.Vus > 0 and provided_stirrup_capacity_kn > 0
            else 0.0
        )
        if stirrup_utilization > 1.0 + 1e-9:
            continue

        # The sizing equation alone cannot qualify its rounded reinforcement.
        row = check_supplied_layer(
            width_mm=b,
            d_mm=d,
            area_mm2=ast_provided,
            moment_kn_m=mu_knm,
            fck_n_per_mm2=fck,
            fy_n_per_mm2=fy,
        )
        spacing = (b - 2 * side_axis_mm) / (count - 1)
        reasons = []
        if not row.strain_passed:
            reasons.append("STRAIN")
        elif not row.moment_passed:
            reasons.append("MOMENT")
        if not detailing.check_min_spacing(spacing, diameter, aggregate_mm)[0]:
            reasons.append("SPACING")
        if min(side_axis_mm, cover_mm) <= diameter / 2:
            reasons.append("BAR_OUTSIDE_SECTION")
        if count > 8:
            reasons.append("BAR_COUNT")

        flexural_utilization = (
            mu_knm / row.resistance_kn_m if row.resistance_kn_m is not None else None
        )
        shear_utilization = (
            shear_design.tau_v / shear_design.tau_c_max
            if shear_design.tau_c_max > 0
            else float("inf")
        )
        utilization = (
            max(flexural_utilization, shear_utilization, stirrup_utilization)
            if flexural_utilization is not None
            else None
        )

        steel_weight_kg = calculate_steel_weight(ast_provided, span_mm)
        cost_breakdown = calculate_beam_cost(
            b_mm=b,
            D_mm=D,
            span_mm=span_mm,
            ast_mm2=ast_provided,
            fck_nmm2=fck,
            steel_percentage=pt_provided,
            cost_profile=cost_profile,
        )

        # Get governing clauses
        governing = _get_governing_clauses(
            ast_provided, b, d, fy, mu_knm, design.Mu_lim
        )
        candidate = ParetoCandidate(
            b_mm=b,
            D_mm=D,
            d_mm=d,
            fck_nmm2=fck,
            fy_nmm2=fy,
            ast_required=design.Ast_required,
            ast_provided=ast_provided,
            candidate_id=proposal_id,
            bar_config=f"{count}-{diameter}mm",
            clear_gap_mm=spacing - diameter,
            neutral_axis_mm=row.neutral_axis_mm,
            limiting_neutral_axis_mm=row.limiting_neutral_axis_mm,
            resistance_knm=row.resistance_kn_m,
            equilibrium_moment_knm=row.equilibrium_moment_kn_m,
            rejection_reasons=tuple(reasons),
            cost=cost_breakdown.total_cost,
            steel_weight_kg=steel_weight_kg,
            utilization=utilization,
            is_safe=not reasons,
            flexural_utilization=flexural_utilization,
            shear_utilization=shear_utilization,
            stirrup_utilization=stirrup_utilization,
            shear_tau_v_nmm2=shear_design.tau_v,
            shear_tau_c_nmm2=shear_design.tau_c,
            shear_tau_c_max_nmm2=shear_design.tau_c_max,
            stirrup_spacing_mm=shear_design.spacing,
            shear_reinforcement_area_mm2=asv_mm2,
            governing_clauses=governing,
        )

        if reasons:
            rejected.append(candidate)
        else:
            candidates.append(candidate)

    if not candidates and not rejected:
        raise ValueError("No valid designs found. Check inputs or loosen constraints.")

    # Non-dominated sorting
    fronts = _fast_non_dominated_sort(candidates, objectives)

    # Calculate crowding distances for each front
    for front in fronts:
        _crowding_distance(front, objectives)

    # Pareto front is the first front
    pareto_front = fronts[0] if fronts else []

    # Sort Pareto front by crowding distance (diverse solutions first)
    pareto_front.sort(key=lambda c: c.crowding_distance, reverse=True)

    # Find best by each objective
    best_by_cost = min(candidates, key=lambda c: c.cost) if candidates else None
    best_by_weight = (
        min(candidates, key=lambda c: c.steel_weight_kg) if candidates else None
    )
    best_by_utilization = (
        max(candidates, key=_ranked_utilization) if candidates else None
    )

    computation_time = time.perf_counter() - start_time

    return ParetoOptimizationResult(
        pareto_front=pareto_front,
        all_candidates=candidates,
        rejected_candidates=rejected,
        grid_size=grid_size,
        untested_sections=grid_size - visited,
        side_axis_mm=side_axis_mm,
        aggregate_mm=aggregate_mm,
        currency=cost_profile.currency,
        objectives_used=objectives,
        generations=1,  # Single pass algorithm
        computation_time_sec=computation_time,
        best_by_cost=best_by_cost,
        best_by_utilization=best_by_utilization,
        best_by_weight=best_by_weight,
    )


def get_design_explanation(candidate: ParetoCandidate) -> str:
    """Generate human-readable explanation of why this design was chosen.

    Args:
        candidate: A Pareto candidate design

    Returns:
        Markdown-formatted explanation with IS 456 clause references
    """
    lines = [
        f"## Design: {candidate.b_mm}×{candidate.D_mm}mm beam",
        "",
        f"**Bar Configuration:** {candidate.bar_config}",
        f"**Preliminary span cost** {candidate.cost:,.2f}",
        f"**Steel Weight:** {candidate.steel_weight_kg:.2f} kg",
        (
            f"**Capacity Utilization:** {candidate.utilization:.1%}"
            if candidate.utilization is not None
            else "**Capacity utilization unavailable**"
        ),
        "",
        "### Why This Design?",
        "",
    ]

    # Add governing clauses explanations
    if candidate.governing_clauses:
        lines.append("**Governing IS 456 Clauses:**")
        for clause in candidate.governing_clauses:
            lines.append(f"- {clause}")
        lines.append("")

    if not candidate.is_safe or candidate.utilization is None:
        lines.append(
            "Excluded from comparison. " + ", ".join(candidate.rejection_reasons)
        )
        return "\n".join(lines)
    # Add optimization context
    lines.append("**Design Characteristics:**")

    if candidate.utilization > _HIGH_UTILIZATION_THRESHOLD:
        lines.append("- ✅ High utilization (>85%) - Efficient use of materials")
    elif candidate.utilization > 0.7:
        lines.append("- ✅ Good utilization (70-85%) - Balanced design")
    else:
        lines.append("- ⚠️ Low utilization (<70%) - Consider smaller section")

    pt = 100 * candidate.ast_provided / (candidate.b_mm * candidate.d_mm)
    if pt < 1.0:
        lines.append(f"- ✅ Low steel ratio ({pt:.2f}%) - Cost effective")
    elif pt < 2.0:
        lines.append(f"- ✅ Moderate steel ratio ({pt:.2f}%) - Typical design")
    else:
        lines.append(f"- ⚠️ High steel ratio ({pt:.2f}%) - Consider larger section")

    return "\n".join(lines)
