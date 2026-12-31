#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
Tests for the multi-objective optimizer module (NSGA-II).

These tests verify:
1. Pareto front generation works correctly
2. Non-dominated sorting is accurate
3. Crowding distance calculation
4. Design explanation generation with IS 456 clauses
"""

from __future__ import annotations

import math

import pytest

from structural_lib.codes.is456.beam import shear
from structural_lib.services import multi_objective_optimizer as optimizer_module
from structural_lib.services.costing import CostProfile
from structural_lib.services.multi_objective_optimizer import (
    ParetoCandidate,
    ParetoOptimizationResult,
    _crowding_distance,
    _fast_non_dominated_sort,
    get_design_explanation,
    optimize_pareto_front,
)


class TestParetoOptimization:
    """Test suite for Pareto optimization functions."""

    def test_optimize_pareto_front_basic(self):
        """Test basic Pareto optimization returns valid result."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=120,
            vu_kn=80,
            objectives=["cost", "steel_weight", "utilization"],
            max_candidates=30,
        )

        assert isinstance(result, ParetoOptimizationResult)
        assert len(result.pareto_front) > 0
        assert len(result.all_candidates) > 0
        assert result.computation_time_sec >= 0

    def test_pareto_front_non_dominated(self):
        """Test that Pareto front contains only non-dominated solutions."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=100,
            vu_kn=60,
            objectives=["cost", "steel_weight"],
            max_candidates=20,
        )

        # For each solution in Pareto front, no other should dominate it
        for candidate in result.pareto_front:
            for other in result.pareto_front:
                if candidate is not other:
                    # Neither should dominate the other in the Pareto front
                    dominates_cost = other.cost <= candidate.cost
                    dominates_weight = (
                        other.steel_weight_kg <= candidate.steel_weight_kg
                    )
                    strictly_better = (
                        other.cost < candidate.cost
                        or other.steel_weight_kg < candidate.steel_weight_kg
                    )

                    # Other cannot dominate candidate (both at least as good AND one strictly better)
                    assert not (
                        dominates_cost and dominates_weight and strictly_better
                    ), f"{other.bar_config} dominates {candidate.bar_config}"

    def test_best_by_objectives(self):
        """Test that best_by_* attributes return correct extremes."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=100,
            vu_kn=60,
            objectives=["cost", "steel_weight", "utilization"],
            max_candidates=30,
        )

        if result.best_by_cost:
            # Best by cost should have lowest cost among Pareto front
            for candidate in result.pareto_front:
                assert result.best_by_cost.cost <= candidate.cost

        if result.best_by_weight:
            # Best by weight should have lowest weight among Pareto front
            for candidate in result.pareto_front:
                assert (
                    result.best_by_weight.steel_weight_kg <= candidate.steel_weight_kg
                )

        if result.best_by_utilization:
            # Best by utilization should have highest utilization
            for candidate in result.pareto_front:
                assert result.best_by_utilization.utilization >= candidate.utilization

    def test_candidates_have_governing_clauses(self):
        """Test that candidates include IS 456 governing clauses."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=100,
            vu_kn=60,
            objectives=["cost"],
            max_candidates=10,
        )

        for candidate in result.pareto_front:
            assert isinstance(candidate.governing_clauses, list)
            # All designs should have at least flexure clause
            if candidate.ast_provided > 0:
                assert len(candidate.governing_clauses) >= 0

    def test_high_shear_cannot_return_a_safe_or_best_candidate(self):
        """A demand beyond every candidate's tc,max must fail closed."""
        with pytest.raises(ValueError, match="No valid designs found"):
            optimize_pareto_front(
                span_mm=5000,
                mu_knm=120,
                vu_kn=500,
                max_candidates=50,
            )

    def test_shear_demand_changes_feasibility_and_pareto_membership(self):
        """vu_kn is a design-bearing input, not ignored metadata."""
        low = optimize_pareto_front(
            span_mm=5000,
            mu_knm=120,
            vu_kn=60,
            max_candidates=50,
        )
        high = optimize_pareto_front(
            span_mm=5000,
            mu_knm=120,
            vu_kn=200,
            max_candidates=50,
        )

        low_front = {(c.b_mm, c.D_mm, c.fck_nmm2, c.fy_nmm2) for c in low.pareto_front}
        high_front = {
            (c.b_mm, c.D_mm, c.fck_nmm2, c.fy_nmm2) for c in high.pareto_front
        }
        assert low_front != high_front
        assert max(c.shear_utilization for c in high.all_candidates) > max(
            c.shear_utilization for c in low.all_candidates
        )

    def test_candidate_reconciles_maintained_shear_service(self):
        """Reported shear evidence comes from the maintained IS 456 service."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=120,
            vu_kn=200,
            max_candidates=50,
            asv_mm2=100.53,
        )
        candidate = result.pareto_front[0]
        maintained = shear.design_shear(
            vu_kn=200,
            b=candidate.b_mm,
            d=candidate.d_mm,
            fck=candidate.fck_nmm2,
            fy=candidate.fy_nmm2,
            asv=100.53,
            pt=100.0 * candidate.ast_provided / (candidate.b_mm * candidate.d_mm),
        )

        assert maintained.is_safe
        assert candidate.shear_tau_v_nmm2 == pytest.approx(maintained.tau_v)
        assert candidate.shear_tau_c_nmm2 == pytest.approx(maintained.tau_c)
        assert candidate.shear_tau_c_max_nmm2 == pytest.approx(maintained.tau_c_max)
        assert candidate.stirrup_spacing_mm == pytest.approx(maintained.spacing)
        assert candidate.utilization == pytest.approx(
            max(
                candidate.flexural_utilization,
                candidate.shear_utilization,
                candidate.stirrup_utilization,
            )
        )

    def test_unknown_objective_is_rejected(self):
        """Unknown names must not silently fall back to cost."""
        with pytest.raises(ValueError, match="Unsupported Pareto objective"):
            optimize_pareto_front(
                span_mm=5000,
                mu_knm=120,
                vu_kn=80,
                objectives=["carbon"],
            )


class TestDesignExplanation:
    """Test suite for design explanation generation."""

    def test_get_design_explanation_format(self):
        """Test that design explanation is properly formatted."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=100,
            vu_kn=60,
            objectives=["cost"],
            max_candidates=10,
        )

        if result.pareto_front:
            explanation = get_design_explanation(result.pareto_front[0])

            assert isinstance(explanation, str)
            assert len(explanation) > 100  # Should have meaningful content
            assert "IS 456" in explanation or "design" in explanation.lower()

    def test_explanation_includes_key_info(self):
        """Test that explanation includes key design information."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=100,
            vu_kn=60,
            objectives=["cost"],
            max_candidates=10,
        )

        if result.pareto_front:
            candidate = result.pareto_front[0]
            explanation = get_design_explanation(candidate)

            # Should mention the bar configuration
            assert candidate.bar_config in explanation or "mm" in explanation


class TestNonDominatedSorting:
    """Test suite for fast non-dominated sorting."""

    def test_single_candidate(self):
        """Test sorting with single candidate."""
        candidate = ParetoCandidate(
            b_mm=300,
            D_mm=500,
            d_mm=450,
            fck_nmm2=25,
            fy_nmm2=500,
            ast_required=1000.0,
            ast_provided=1206.0,
            bar_config="6-16mm",
            cost=8706.0,
            steel_weight_kg=47.4,
            utilization=0.83,
            is_safe=True,
            governing_clauses=["Cl. 26.5.1.1"],
        )

        fronts = _fast_non_dominated_sort([candidate], objectives=["cost"])
        assert len(fronts) == 1
        assert len(fronts[0]) == 1

    def test_clear_dominance(self):
        """Test sorting when one candidate clearly dominates another."""
        better = ParetoCandidate(
            b_mm=300,
            D_mm=500,
            d_mm=450,
            fck_nmm2=25,
            fy_nmm2=500,
            ast_required=600.0,
            ast_provided=678.0,
            bar_config="6-12mm",
            cost=5000.0,
            steel_weight_kg=26.6,
            utilization=0.88,
            is_safe=True,
            governing_clauses=[],
        )

        worse = ParetoCandidate(
            b_mm=300,
            D_mm=500,
            d_mm=450,
            fck_nmm2=25,
            fy_nmm2=500,
            ast_required=600.0,
            ast_provided=904.0,
            bar_config="8-12mm",
            cost=8000.0,  # Higher cost
            steel_weight_kg=35.5,
            utilization=0.66,
            is_safe=True,
            governing_clauses=[],
        )

        fronts = _fast_non_dominated_sort(
            [better, worse], objectives=["cost", "steel_weight"]
        )

        # Better should be in first front (lower cost AND lower weight)
        assert better in fronts[0]
        # With 2 objectives, worse is dominated, should be in second front
        assert len(fronts) >= 1


class TestCrowdingDistance:
    """Test suite for crowding distance calculation."""

    def test_crowding_distance_extreme_points(self):
        """Test that extreme points get infinite crowding distance."""
        candidates = [
            ParetoCandidate(
                b_mm=300,
                D_mm=500,
                d_mm=450,
                fck_nmm2=25,
                fy_nmm2=500,
                ast_required=100.0 * i,
                ast_provided=113.0 * i,
                bar_config=f"{i}-12mm",
                cost=1000.0 * i,
                steel_weight_kg=4.4 * i,
                utilization=0.88,
                is_safe=True,
                governing_clauses=[],
            )
            for i in range(4, 8)
        ]

        # _crowding_distance modifies candidates in place, returns None
        _crowding_distance(candidates, objectives=["cost", "steel_weight"])

        # Extreme points (first and last by each objective) should have infinite distance
        # After sorting, some should have inf
        inf_count = sum(1 for c in candidates if c.crowding_distance == float("inf"))
        assert (
            inf_count >= 2
        ), "At least 2 candidates should have infinite crowding distance"


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_high_moment_design(self):
        """Test optimization with high moment requirements."""
        result = optimize_pareto_front(
            span_mm=8000,
            mu_knm=500,
            vu_kn=200,
            objectives=["cost"],
            max_candidates=20,
        )

        # Should still return valid result even with high demands
        assert isinstance(result, ParetoOptimizationResult)

    def test_minimal_candidates(self):
        """Test with very few candidates."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=50,
            vu_kn=30,
            objectives=["cost"],
            max_candidates=5,
        )

        assert len(result.all_candidates) <= 5

    def test_varied_objectives(self):
        """Test with different objective combinations."""
        result = optimize_pareto_front(
            span_mm=4000,
            mu_knm=80,
            vu_kn=50,
            objectives=["cost", "steel_weight"],
            max_candidates=15,
        )

        assert isinstance(result, ParetoOptimizationResult)
        assert len(result.all_candidates) > 0

    def test_utilization_objective(self):
        """Test with utilization as an objective."""
        result = optimize_pareto_front(
            span_mm=5000,
            mu_knm=100,
            vu_kn=60,
            objectives=["utilization", "cost"],
            max_candidates=20,
        )

        assert isinstance(result, ParetoOptimizationResult)
        # Should have best by utilization
        assert result.best_by_utilization is not None or len(result.pareto_front) > 0

    def test_unexpected_flexure_failure_is_not_silenced(self, monkeypatch):
        def fail_unexpectedly(**_kwargs):
            raise RuntimeError("unexpected flexure failure")

        monkeypatch.setattr(
            optimizer_module.flexure,
            "design_singly_reinforced",
            fail_unexpectedly,
        )

        with pytest.raises(RuntimeError, match="unexpected flexure failure"):
            optimize_pareto_front(
                span_mm=5000,
                mu_knm=120,
                vu_kn=80,
                objectives=["cost"],
                max_candidates=5,
            )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


@pytest.mark.parametrize(
    "span,mu,vu,count,strain,moment,spacing,front,cheapest,price",
    [
        (6000, 200, 120, 23, 6, 0, 76, {9, 56}, 9, 12571.13),
        (5000, 155, 90, 30, 8, 0, 67, {2, 65}, 2, 9263.44),
        (5000, 70, 90, 75, 2, 0, 25, {1, 3, 15, 20, 31, 53}, 1, 6545.63),
    ],
)
def test_proposed_rows_govern_the_original_searches(
    span, mu, vu, count, strain, moment, spacing, front, cheapest, price
):
    """Independent one-row limiting area, cost, gap and non-dominance for all 300."""
    result = optimize_pareto_front(
        span, mu, vu, objectives=["cost", "steel_weight"], max_candidates=100
    )
    trials = result.all_candidates + result.rejected_candidates
    assert result.tested_candidates == len(trials) == 100
    assert len(result.all_candidates) == count
    assert result.untested_sections > 0
    assert {c.candidate_id for c in trials} == set(range(1, 101))
    for name, num in (("STRAIN", strain), ("MOMENT", moment), ("SPACING", spacing)):
        assert sum(name in c.rejection_reasons for c in trials) == num
    for c in trials:
        b, h, d, fc, fy = c.b_mm, c.D_mm, c.d_mm, c.fck_nmm2, c.fy_nmm2
        n, phi = map(int, c.bar_config[:-2].split("-"))
        area = n * math.pi * (phi / 2) ** 2
        assert c.ast_provided == pytest.approx(area)
        gap = (b - 80) / (n - 1) - phi
        assert c.clear_gap_mm == pytest.approx(gap)
        assert ("SPACING" in c.rejection_reasons) == (gap < max(25, phi))
        # At limiting strain the design steel stress is fy/1.15.
        limit = 0.0035 * d / (0.0055 + fy / 230000)
        over = area * fy / 1.15 > 0.36 * fc * b * limit
        assert ("STRAIN" in c.rejection_reasons) == over
        if over:
            assert c.resistance_knm is c.flexural_utilization is c.utilization is None
            assert c.equilibrium_moment_knm > 0
            assert c.shear_utilization >= 0
            assert (
                c.to_dict()["utilization"]
                is c.to_dict()["flexural_utilization"]
                is None
            )
            assert "utilization unavailable" in get_design_explanation(c)
        else:
            x = area * fy / (1.15 * 0.36 * b * fc)
            resistance = 0.36 * fc * b * x * (d - 0.42 * x) / 1e6
            assert c.neutral_axis_mm == pytest.approx(x)
            assert c.resistance_knm == pytest.approx(resistance)
            assert c.flexural_utilization == pytest.approx(mu / resistance)
            assert ("MOMENT" in c.rejection_reasons) == (resistance < mu)
        kg = area * span * 7.85e-6
        steel = kg * 72 * (1.2 if area > 0.025 * b * d else 1)
        cost = (
            b * h * span / 1e9 * {25: 6700, 30: 7200}[fc]
            + steel
            + (b + 2 * h) * span / 1e6 * 500
        )
        assert c.cost == round(cost, 2)
        assert c.steel_weight_kg == pytest.approx(kg)
        assert c.is_safe == (not c.rejection_reasons) == (c.rank > 0)
    assert {c.candidate_id for c in result.pareto_front} == front
    assert result.best_by_cost.candidate_id == cheapest
    assert result.best_by_cost.cost == price
    assert all(
        c.is_safe
        for c in [
            result.best_by_weight,
            result.best_by_cost,
            result.best_by_utilization,
        ]
    )


def test_budget_empty_ties_and_price_only_change():
    empty = optimize_pareto_front(6000, 200, 120, max_candidates=5)
    assert empty.tested_candidates == 5 and empty.untested_sections
    assert not empty.all_candidates and not empty.pareto_front
    assert (
        empty.best_by_cost is empty.best_by_weight is empty.best_by_utilization is None
    )
    assert set(empty.rejected_candidates[0].rejection_reasons) == {"SPACING", "STRAIN"}
    assert "Excluded" in get_design_explanation(empty.rejected_candidates[0])
    first = optimize_pareto_front(5000, 70, 90, max_candidates=100)
    second = optimize_pareto_front(
        5000,
        70,
        90,
        max_candidates=100,
        cost_profile=CostProfile(steel_cost_per_kg=120),
    )
    assert [(c.candidate_id, c.steel_weight_kg) for c in first.all_candidates] == [
        (c.candidate_id, c.steel_weight_kg) for c in second.all_candidates
    ]
    assert (
        first.best_by_cost.candidate_id == 1 and second.best_by_cost.candidate_id == 3
    )
    tie = optimize_pareto_front(
        5000,
        70,
        90,
        objectives=["cost"],
        max_candidates=10000,
        cost_profile=CostProfile(
            steel_cost_per_kg=0, formwork_cost_per_m2=0, concrete_costs={25: 0, 30: 0}
        ),
    )
    assert tie.untested_sections == 0 and tie.tested_candidates == 312
    assert len(tie.pareto_front) == len(tie.all_candidates) == 277
    assert tie.best_by_cost.candidate_id == 1


def test_minimum_steel_grid_and_warning_use_the_same_limits_as_sizing():
    # Six widths, fourteen depths and four grade pairs. The old percentage
    # round trip lost 24 minimum rows, e.g. b=200, d=360, Fe415.
    grid = optimize_pareto_front(5000, 0, 10, max_candidates=400)
    assert len(grid.all_candidates) == grid.grid_size == 6 * 14 * 4
    for c in grid.all_candidates:
        assert c.ast_required == pytest.approx(0.85 * c.b_mm * c.d_mm / c.fy_nmm2)
        assert c.ast_provided >= c.ast_required

    # A strain-compatible 300 x 500 mm M25/Fe500 section at d=460 mm
    # reaches the reporting threshold earlier than the rounded hand limit.
    for demand, warned in ((189.5, False), (190.22, True)):
        search = optimize_pareto_front(6000, demand, 80, max_candidates=150)
        row = next(
            c
            for c in search.all_candidates
            if (c.b_mm, c.D_mm, c.fck_nmm2, c.fy_nmm2) == (300, 500, 25, 500)
        )
        assert (demand > 0.9 * 210.6587129148) is warned
        assert ("Limiting moment capacity" in get_design_explanation(row)) is warned


def test_changed_side_axis_rechecks_the_same_proposals():
    result = optimize_pareto_front(6000, 200, 120, side_axis_mm=65, max_candidates=10)
    assert any(
        c.candidate_id == 9 and "SPACING" in c.rejection_reasons
        for c in result.rejected_candidates
    )
    with pytest.raises(ValueError, match="cost profile"):
        optimize_pareto_front(
            5000, 70, 90, cost_profile=CostProfile(steel_cost_per_kg=-1)
        )


def test_pareto_rejects_incomplete_rate_basis_and_retains_every_trial():
    with pytest.raises(ValueError):
        optimize_pareto_front(
            5000, 70, 90, cost_profile=CostProfile(concrete_costs={25: 9000})
        )
    data = optimize_pareto_front(5000, 70, 90, max_candidates=100).to_dict()
    assert len(data["all_candidates"]) == data["total_candidates"]
    valid = {row["candidate_id"] for row in data["all_candidates"]}
    rejected = {row["candidate_id"] for row in data["rejected_candidates"]}
    assert not valid & rejected
    assert len(valid | rejected) == data["tested_candidates"] == 100
