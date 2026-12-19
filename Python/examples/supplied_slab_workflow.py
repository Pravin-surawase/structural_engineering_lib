"""Recheck a continuous strip after changing one face. Synthetic S1 example."""

from __future__ import annotations

from structural_lib.design import summarize
from structural_lib.design.is456 import slab


def example_request(top_outer: str = "main") -> slab.ContinuousOneWaySlabInputV1:
    """Build a physical request. The service limit is a synthetic review input."""
    return slab.input_continuous_one_way(
        identity={
            "case_id": "S1-90",
            "member_id": "S1-strip",
            "story": "F0",
            "family_id": "solid_slab",
            "source_reference": "synthetic S1 companion",
        },
        geometry={
            "short_effective_span_mm": 3000,
            "long_effective_span_mm": 7500,
            "thickness_mm": 160,
            "strip_width_mm": 1000,
            "number_of_spans": 3,
            "maximum_span_variation_percent": 0,
            "uniform_cross_section_acknowledged": True,
            "bar_layout": {
                "bottom_clear_cover_mm": 20,
                "bottom_outer_direction": "main",
                "top_clear_cover_mm": 25,
                "top_outer_direction": top_outer,
            },
        },
        reinforcement={
            "positive_bar_diameter_mm": 12,
            "positive_bar_spacing_mm": 125,
            "negative_bar_diameter_mm": 12,
            "negative_bar_spacing_mm": 125,
            "distribution_bar_diameter_mm": 12,
            "distribution_bar_spacing_mm": 200,
        },
        actions={
            "factored_dead_and_fixed_imposed_load_kn_per_m2": 7.5,
            "factored_nonfixed_imposed_load_kn_per_m2": 2.5,
            "positive_location": "end_span_positive",
            "negative_location": "next_to_end_support_negative",
            "shear_location": "end_support",
            "substantially_uniform_load_acknowledged": True,
            "redistribution_applied": False,
        },
        materials={"fck_nmm2": 20, "fy_nmm2": 500},
        serviceability_evidence={
            "reviewed_base_span_depth_limit": 20,
            "reviewed_aggregate_modification_factor": 1.2,
            "serviceability_limit_source_reference": "S1 synthetic limit",
            "serviceability_limit_source_is_approved": True,
            "qualified_serviceability_acceptance_reference": "S1 synthetic review",
            "qualified_serviceability_acceptance_acknowledged": True,
        },
    )


def run() -> None:
    original = example_request()
    previous = slab.design_continuous_one_way(original)
    edited = example_request("distribution")
    assert not summarize(previous, current_request=edited).eligible

    for request in (original, edited):
        saved = request.model_dump_json()
        current = slab.load_continuous_one_way_json(saved)
        result = slab.design_continuous_one_way(current)
        view = summarize(result, current_request=current)
        print(view.status, view.failed_checks)
        for row in view.checks:
            if row.unit == "strain":
                print(
                    row.face,
                    row.effective_depth_mm,
                    "mm",
                    row.value,
                    row.limit,
                    row.status,
                )

    # Check the same top cut in isolation, without crediting compression bars.
    support = slab.check_strip(
        moment_knm_per_m=-9.25,
        bars=slab.ProvidedSlabBars(12, 125),
        thickness_mm=160,
        clear_cover_mm=25,
        crossing_diameter_mm=12,
        fck_n_per_mm2=20,
        fy_n_per_mm2=500,
    )
    assert not support.strain_passed and support.resistance_knm_per_m is None


if __name__ == "__main__":
    run()
