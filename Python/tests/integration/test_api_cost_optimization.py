"""Integration tests for api.optimize_beam_cost() function.

These tests verify the API layer correctly orchestrates cost optimization
and returns properly formatted results as CostOptimizationResult objects.
"""

import pytest

from structural_lib import api
from structural_lib.services.api_results import CostOptimizationResult
from structural_lib.services.optimization import OptimizationConstraints


def test_api_optimize_beam_cost_basic():
    """Test basic cost optimization via API."""
    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=5000,
        mu_knm=120,
        vu_kn=80,
        cover_mm=40,
    )

    # Check return type
    assert isinstance(result, CostOptimizationResult)

    # Check attributes
    assert result.optimal_design is not None
    assert result.alternatives is not None
    assert result.baseline_cost > 0
    assert result.savings_amount >= 0
    assert result.savings_percent >= 0
    assert result.candidates_evaluated > 0

    # Check optimal design has required fields
    opt = result.optimal_design
    assert opt.b_mm > 0
    assert opt.D_mm > 0
    assert opt.d_mm > 0
    assert opt.fck_nmm2 > 0
    assert opt.fy_nmm2 > 0
    assert opt.cost_breakdown is not None
    assert opt.code_edition == "IS 456:2000"
    assert opt.clause_refs["flexure.Ast"].startswith("IS 456")
    assert opt.clause_refs["shear.tau_v"] == "IS 456 Cl 40.1"
    assert opt.ast_required_mm2 > 0
    assert opt.longitudinal_steel_weight_kg > 0
    assert opt.shear_reinforcement_area_mm2 > 0

    # Check cost breakdown
    cost = opt.cost_breakdown
    assert cost.total_cost > 0
    assert cost.concrete_cost > 0
    assert cost.steel_cost > 0
    assert cost.formwork_cost >= 0
    assert cost.currency == "INR"

    # Check result object methods
    assert result.candidates_valid > 0
    assert result.computation_time_sec >= 0
    # Test summary method
    summary = result.summary()
    assert "Optimal:" in summary
    assert "Cost:" in summary
    assert "Savings:" in summary


def test_api_optimize_beam_cost_alternatives():
    """Test that alternatives are returned and valid."""
    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=6000,
        mu_knm=150,
        vu_kn=100,
        cover_mm=40,
    )

    alternatives = result.alternatives
    assert len(alternatives) <= 3  # Should return up to 3 alternatives

    # Each alternative should have complete structure
    for alt in alternatives:
        assert alt.b_mm > 0
        assert alt.D_mm > 0
        assert alt.cost_breakdown is not None
        assert alt.cost_breakdown.total_cost > 0


def test_api_optimize_beam_cost_savings_calculation():
    """Test that savings are calculated correctly."""
    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=5000,
        mu_knm=120,
        vu_kn=80,
        cover_mm=40,
    )

    optimal_cost = result.optimal_design.cost_breakdown.total_cost
    baseline_cost = result.baseline_cost
    savings_amount = result.savings_amount
    savings_percent = result.savings_percent

    # Verify savings calculation
    assert pytest.approx(savings_amount, rel=0.01) == baseline_cost - optimal_cost
    assert (
        pytest.approx(savings_percent, rel=0.1)
        == (savings_amount / baseline_cost) * 100
    )

    # Optimal should be cheaper than or equal to baseline
    assert optimal_cost <= baseline_cost


def test_api_optimize_beam_cost_small_span():
    """Test optimization with small span."""
    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=3000,
        mu_knm=50,
        vu_kn=40,
        cover_mm=25,
    )

    opt = result.optimal_design
    assert opt.b_mm >= 200  # Minimum width
    assert opt.d_mm > 0
    assert opt.D_mm > opt.d_mm  # Overall depth > effective depth


def test_api_optimize_beam_cost_large_moment():
    """Test optimization with large moment."""
    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=8000,
        mu_knm=400,
        vu_kn=150,
        cover_mm=40,
    )

    opt = result.optimal_design
    # Should produce a valid design
    assert opt.cost_breakdown.total_cost > 0
    # Higher grade likely needed
    assert opt.fck_nmm2 in [25, 30]


def test_api_optimize_beam_cost_custom_cover():
    """Test optimization with custom cover."""
    result_25 = api.optimize_beam_cost(
        units="IS456",
        span_mm=5000,
        mu_knm=120,
        vu_kn=80,
        cover_mm=25,
    )

    result_50 = api.optimize_beam_cost(
        units="IS456",
        span_mm=5000,
        mu_knm=120,
        vu_kn=80,
        cover_mm=50,
    )

    # Higher cover should result in higher cost (deeper beam needed)
    cost_25 = result_25.optimal_design.cost_breakdown.total_cost
    cost_50 = result_50.optimal_design.cost_breakdown.total_cost
    assert cost_50 >= cost_25
    assert result_25.optimal_design.D_mm - result_25.optimal_design.d_mm == 25
    assert result_50.optimal_design.D_mm - result_50.optimal_design.d_mm == 50
    assert result_25.optimal_design.d_mm != result_50.optimal_design.d_mm


def test_api_optimize_beam_cost_enforces_shear_demand():
    """An impossible shear demand must not return the flexure-only optimum."""
    with pytest.raises(ValueError, match="No valid designs found"):
        api.optimize_beam_cost(
            units="IS456",
            span_mm=5000,
            mu_knm=120,
            vu_kn=1000,
            cover_mm=40,
        )


def test_api_optimize_beam_cost_enforces_supplied_stirrup_area():
    """A section is invalid when Asv needs a spacing below the maintained grid."""
    constraints = OptimizationConstraints(
        min_width_mm=300,
        max_width_mm=300,
        min_depth_mm=500,
        max_depth_mm=500,
        width_step_mm=50,
        depth_step_mm=50,
        min_flexural_utilization=0.5,
    )
    with pytest.raises(ValueError, match="No valid designs found"):
        api.optimize_beam_cost(
            units="IS456",
            span_mm=5000,
            mu_knm=120,
            vu_kn=350,
            effective_depth_deduction_mm=41,
            fck_nmm2=25,
            fy_nmm2=500,
            constraints=constraints,
            asv_mm2=100.53,
        )

    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=5000,
        mu_knm=120,
        vu_kn=350,
        effective_depth_deduction_mm=41,
        fck_nmm2=25,
        fy_nmm2=500,
        constraints=constraints,
        asv_mm2=157.0,
    )
    assert result.optimal_design.stirrup_utilization <= 1.0
    # Cl. 40.4 uses fy=415 for transverse design despite longitudinal Fe500.
    assert result.optimal_design.stirrup_spacing_mm == 75.0


def test_api_optimize_beam_cost_to_dict():
    """Test that to_dict() works for backward compatibility."""
    result = api.optimize_beam_cost(
        units="IS456",
        span_mm=5000,
        mu_knm=120,
        vu_kn=80,
        cover_mm=40,
    )

    # Test to_dict conversion
    result_dict = result.to_dict()
    assert isinstance(result_dict, dict)
    assert "optimal_design" in result_dict
    assert "savings_percent" in result_dict
    assert result_dict["savings_percent"] == result.savings_percent


def test_sizing_ledger_repricing_ties_and_infeasible_domain():
    from structural_lib.services.costing import CostProfile
    from structural_lib.services.optimization import OptimizationInfeasibleError

    def search(profile):
        return api.optimize_beam_cost(
            units="IS456",
            span_mm=6000,
            mu_knm=200,
            vu_kn=120,
            cost_profile=profile,
            max_alternatives=0,
        )

    # Exhaustive 3 widths x 10 depths x 2 concrete grades with D-d = 40 mm.
    for rate, expected in [
        (72, (230, 550, 30, 13068.65)),
        (120, (230, 600, 25, 15317.18)),
    ]:
        result = search(CostProfile(steel_cost_per_kg=rate))
        assert not result.alternatives
        assert len(result.trials) == result.candidates_evaluated == 60
        assert (
            sum(t.total_cost is not None for t in result.trials)
            == result.candidates_valid
            == 37
        )
        (winner,) = (t for t in result.trials if t.tied_for_minimum)
        assert (
            winner.b_mm,
            winner.D_mm,
            winner.fck_nmm2,
            winner.total_cost,
        ) == expected
        assert all(t.failure_reason for t in result.trials if t.total_cost is None)
    tied = search(
        CostProfile(
            steel_cost_per_kg=0, concrete_costs={25: 0, 30: 0}, formwork_cost_per_m2=0
        )
    )
    assert sum(t.tied_for_minimum for t in tied.trials) == 37
    with pytest.raises(ValueError):
        search(CostProfile(steel_cost_per_kg=-72))
    with pytest.raises(OptimizationInfeasibleError) as failure:
        api.optimize_beam_cost(units="IS456", span_mm=5000, mu_knm=1000, vu_kn=90)
    rows = failure.value.trials
    assert len(rows) == 42 and all(
        r.failure_reason and r.total_cost is None for r in rows
    )
