"""Compare CF1 placement and F2 trial depths with explicit synthetic evidence.

Run from the repository root with
``./scripts/python_runtime.sh Python/examples/supplied_footing_workflow.py``.
The service load is a fixed supplied envelope over this synthetic depth grid.
Use separate requests when weights, contact assumptions or load cases change.
"""

from structural_lib.design.is456 import combined_footing, isolated_footing


def combined_request(*, outer="longitudinal", diameter_mm=20, pitch_mm=60):
    """CF1. Two equal axial loads, uniform pressure, straight uniform rows."""
    data = {
        "actions": {
            "allowable_gross_bearing_pressure_kn_per_m2": 150.0,
            "bearing_and_settlement_approved": True,
            "column_moments_present": False,
            "distributed_carrier_cancellation_approved": True,
            "factored_axial_load_each_kn": 675,
            "factored_uniform_carrier_kn_per_m2": 37.5,
            "horizontal_actions_present": False,
            "load_combination_approved": True,
            "pressure_uniformity_approved": True,
            "service_axial_load_each_kn": 450.0,
            "service_uniform_carrier_kn_per_m2": 25.0,
            "uplift_or_load_reversal_present": False,
        },
        "evidence_review": {
            "detailing_basis_reference": "COMBINED-F0-DETAILING",
            "qualified_review_required": True,
            "transfer_basis_reference": "COMBINED-F0-TRANSFER",
        },
        "geometry_topology": {
            "analysis_method": "conventional_rigid",
            "column_count": 2,
            "column_side_mm": 500.0,
            "columns_centered_across_width": True,
            "columns_identical": True,
            "columns_square": True,
            "constant_depth": True,
            "effective_depth_mm": 450,
            "footing_length_mm": 6000.0,
            "footing_width_mm": 2600,
            "foundation_on_soil": True,
            "left_column_center_x_mm": 1100,
            "openings_present": False,
            "overall_depth_mm": 550,
            "pedestals_present": False,
            "pressure_model": "uniform",
            "right_column_center_x_mm": 4900,
            "rigid_footing_verified": True,
        },
        "identity_source": {
            "bearing_settlement_basis_reference": "COMBINED-F0-BEARING",
            "cancellation_basis_reference": "COMBINED-F0-CANCELLATION",
            "geometry_basis_reference": "COMBINED-F0-GEOMETRY",
            "identity": {
                "case_id": "COMBINED-F0",
                "family_id": "combined_footing",
                "member_id": "COMBINED-F0",
                "source_reference": "LIB-PRO-013-F0",
                "story": "F0",
            },
            "load_basis_reference": "COMBINED-F0-LOAD",
            "material_basis_reference": "COMBINED-F0-MATERIAL",
            "rigidity_basis_reference": "COMBINED-F0-RIGIDITY",
        },
        "materials_reinforcement": {
            "aggregate_size_mm": 20.0,
            "available_bottom_longitudinal_anchorage_each_end_mm": 800,
            "available_dowel_development_into_column_mm": 800.0,
            "available_dowel_development_into_footing_mm": 490,
            "available_top_longitudinal_anchorage_each_end_mm": 800.0,
            "available_transverse_anchorage_each_edge_mm": 1000,
            "bottom_longitudinal_diameter_mm": 16,
            "bottom_longitudinal_spacing_mm": 175,
            "column_concrete_grade_nmm2": 30,
            "column_longitudinal_bar_diameter_mm": 20,
            "dowel_count_each": 16,
            "dowel_diameter_mm": 10,
            "effective_depth_basis_approved": True,
            "effective_supporting_area_approved": True,
            "effective_supporting_area_basis": "largest_frustum_1v_2h",
            "effective_supporting_area_each_mm2": 250000.0,
            "footing_concrete_grade_nmm2": 30,
            "nominal_cover_mm": 50.0,
            "reinforcement_schedule_approved": True,
            "steel_grade_nmm2": 500,
            "straight_uncoated_deformed_bars": True,
            "top_longitudinal_diameter_mm": 16,
            "top_longitudinal_spacing_mm": 140,
            "transverse_diameter_mm": 20,
            "transverse_spacing_mm": 60,
            "uncoated_deformed_bars": True,
            "uncoated_deformed_dowels": True,
        },
    }
    data["materials_reinforcement"].update(
        bottom_outer_layer=outer,
        transverse_diameter_mm=diameter_mm,
        transverse_spacing_mm=pitch_mm,
    )
    return combined_footing.load(data)


def isolated_request():
    """F2. Caller evidence flags apply only to this synthetic exercise."""
    return isolated_footing.load(
        {
            "actions": {
                "allowable_soil_pressure_kpa": 150,
                "factored_axial_load_kn": 2025.0,
                "service_axial_load_kn": 1350,
            },
            "evidence_review": {
                "allowable_soil_pressure_is_externally_approved": True,
                "cover_exposure_basis": "approved severe footing schedule",
                "cover_exposure_basis_is_approved": True,
                "effective_supporting_area_basis": "largest_frustum_1v_2h",
                "effective_supporting_area_is_approved": True,
                "effective_supporting_area_mm2": 810000.0,
                "effective_supporting_area_origin": "provided",
                "qualified_review_required": True,
            },
            "geometry_topology": {
                "column_length_mm": 450.0,
                "column_width_mm": 450.0,
                "effective_depth_offset_length_mm": 80.0,
                "effective_depth_offset_width_mm": 80.0,
                "footing_type": "ISOLATED_SQUARE",
                "maximum_overall_thickness_mm": 665,
                "minimum_overall_thickness_mm": 585,
                "thickness_increment_mm": 5,
            },
            "identity_source": {
                "allowable_soil_pressure_origin": "verified",
                "allowable_soil_pressure_source_reference": "SYNTHETIC",
                "factored_load_combination_id": "ULS-GRAVITY-01",
                "identity": {
                    "case_id": "F2-150-GRID",
                    "family_id": "isolated_footing",
                    "member_id": "ISO-F0",
                    "source_reference": "LIB-PRO-013-F0",
                    "story": "F0",
                },
                "service_load_basis": "includes_footing_self_weight_and_overburden",
                "service_load_combination_id": "SLS-GRAVITY-01",
                "service_load_origin": "provided",
            },
            "materials_reinforcement": {
                "available_dowel_development_length_into_column_mm": 600.0,
                "available_dowel_development_length_into_footing_mm": 490.0,
                "bottom_bar_end_arrangement": "straight",
                "column_concrete_fck_nmm2": 25.0,
                "column_longitudinal_bar_diameter_mm": 20.0,
                "dowel_bar_type": "deformed",
                "dowel_count": 12,
                "dowel_diameter_mm": 12.0,
                "footing_bottom_bar_type": "deformed",
                "footing_concrete_fck_nmm2": 25.0,
                "lower_bottom_bar_direction": "L",
                # Synthetic tied mat at nominal positions only.
                "mat_transverse_tolerance_mm": 0.0,
                "nominal_cover_mm": 50.0,
                "nominal_max_aggregate_size_mm": 20.0,
                "permitted_bottom_bar_diameters_mm": [12, 16, 20, 25, 32],
                "steel_fy_nmm2": 415.0,
                "upper_bottom_bar_direction": "B",
                "dowel_path": {
                    "footing_straight_mm": 440,
                    "column_overlap_mm": 570,
                    "column_height_mm": 800,
                    "column_cover_mm": 50,
                    "arrangement": "straight",
                    "stress_basis": "compression",
                    "review_reference": "SYNTHETIC-F2-AXIAL-ONLY",
                },
            },
        }
    )


def main():
    rates = isolated_footing.FootingRates(
        reference="Synthetic rates A",
        currency="INR",
        concrete_per_m3=4000,
        steel_per_kg=80,
    )
    for outer in ("longitudinal", "transverse"):
        pad = combined_footing.measure(combined_request(outer=outer), rates=rates)
        print(outer, pad.result.engineering_status.value, pad.rows[-1], pad.cost)
    request = isolated_request()
    search = isolated_footing.compare_depths(request, rates=rates)
    for trial in search.trials:
        print(
            trial.thickness_mm,
            trial.result.engineering_status.value,
            trial.mat_steel_kg,
            trial.cost,
        )
    best = search.best
    if best is None:
        print("No eligible depth in this grid")
        return
    print(best.scope, best.thickness_mm, "mm", rates.currency, round(best.cost, 2))
    print("Dowel mass excluded from cost (kg)", best.dowel_kg)


if __name__ == "__main__":
    main()
