#!/usr/bin/env python3
"""Compare canonical wall or staircase JSON with independent hand arithmetic."""

import argparse
import json
import math
from pathlib import Path


def compare(actual, expected):
    count = 0
    for field, value in expected.items():
        if isinstance(value, dict):
            count += compare(actual[field], value)
        elif isinstance(value, float):
            if not math.isclose(actual[field], value, rel_tol=1e-9, abs_tol=1e-8):
                raise AssertionError(
                    f"{field}: expected {value!r}, got {actual[field]!r}"
                )
            count += 1
        else:
            if type(actual[field]) is not type(value) or actual[field] != value:
                raise AssertionError(
                    f"{field}: expected {value!r}, got {actual[field]!r}"
                )
            count += 1
    return count


def provided_bars(diameter_mm, spacing_mm):
    return (math.pi / 4) * diameter_mm**2 * 1000 / spacing_mm


def wall_reference(request):
    geometry = request["geometry_topology"]
    actions = request["actions"]
    bars = request["materials_reinforcement"]
    factor = 0.75 if geometry["rotation_restraint"] == "restrained_both_ends" else 1.0
    height = factor * min(
        geometry["unsupported_height_mm"], geometry["lateral_restraint_spacing_mm"]
    )
    thickness = geometry["wall_thickness_mm"]
    length_m = geometry["wall_length_mm"] / 1000
    e_min = 0.05 * thickness
    e = max(e_min, actions["supplied_eccentricity_mm"])
    slenderness = height / thickness
    # Express the retained benchmark's correction in terms of t and H/t.
    e_add = thickness * (slenderness / 50) ** 2
    compressed = thickness - 1.2 * e - 2 * e_add
    capacity = 0.3 * bars["concrete_grade_nmm2"] * compressed
    demand = actions["factored_axial_load_kn"] / length_m
    ratios = (
        (0.0015, 0.0025)
        if bars["reinforcement_kind"] == "other_bars"
        else (0.0012, 0.002)
    )
    reinforcement = {
        direction: {
            "required_area_mm2_per_m": ratio * thickness * 1000,
            "provided_area_mm2_per_m": provided_bars(
                bars[f"{direction}_bar_diameter_mm"],
                bars[f"{direction}_bar_spacing_mm"],
            ),
            "maximum_spacing_mm": min(3 * thickness, 450.0),
        }
        for direction, ratio in zip(("vertical", "horizontal"), ratios, strict=True)
    }
    return {
        "status": "PASS",
        "qualified_review_required": True,
        "complete_engineering_design_approved": False,
        "axial": {
            "geometry": {
                "effective_height_mm": height,
                "effective_height_to_thickness_ratio": slenderness,
            },
            "minimum_eccentricity_mm": e_min,
            "design_eccentricity_mm": e,
            "additional_eccentricity_mm": e_add,
            "effective_compression_thickness_mm": compressed,
            "axial_capacity_n_per_mm": capacity,
            "total_axial_capacity_kn": capacity * length_m,
            "axial_demand_kn_per_m": demand,
            "utilization_ratio": demand / capacity,
        },
        "reinforcement": reinforcement,
        "provenance": {
            "load_generation_status": "not_generated_caller_supplied_factored_action",
            "bracing_basis_reference": request["identity_source"][
                "bracing_basis_reference"
            ],
            "action_basis_reference": actions["action_basis_reference"],
        },
    }


def staircase_reference(request):
    geometry = request["geometry_topology"]
    actions = request["actions"]
    bars = request["materials_reinforcement"]
    lower, flight, upper = (
        geometry[key] / 1000
        for key in (
            "lower_landing_effective_length_mm",
            "going_mm",
            "upper_landing_effective_length_mm",
        )
    )
    width = geometry["flight_width_mm"] / 1000
    span = lower + flight + upper
    riser, tread = geometry["riser_mm"], geometry["tread_mm"]
    inclined_step = math.hypot(riser, tread)
    weight = actions["concrete_unit_weight_kn_per_m3"]
    waist = weight * geometry["waist_thickness_mm"] / 1000 * (inclined_step / tread)
    steps = weight * riser / 2000
    landing = weight * geometry["landing_thickness_mm"] / 1000
    factor = actions["ultimate_load_factor"]
    lower_udl = (
        (landing + actions["lower_landing_superimposed_service_load_kn_per_m2"])
        * actions["lower_landing_load_share"]
        * factor
    )
    upper_udl = (
        (landing + actions["upper_landing_superimposed_service_load_kn_per_m2"])
        * actions["upper_landing_load_share"]
        * factor
    )
    flight_udl = (
        waist + steps + actions["flight_superimposed_service_load_kn_per_m2"]
    ) * factor
    lower_force, flight_force, upper_force = (
        width * lower * lower_udl,
        width * flight * flight_udl,
        width * upper * upper_udl,
    )
    total = lower_force + flight_force + upper_force
    # Moments about the upper support, then use the right cut through the flight.
    lower_reaction = (
        lower_force * (span - lower / 2)
        + flight_force * (upper + flight / 2)
        + upper_force * upper / 2
    ) / span
    upper_reaction = total - lower_reaction
    flight_remaining = (upper_reaction - upper_force) / (flight_udl * width)
    if not 0 < flight_remaining < flight:
        raise AssertionError("The worked example requires the peak within the flight")
    to_right_support = upper + flight_remaining
    moment = (
        upper_reaction * to_right_support
        - upper_force * (flight_remaining + upper / 2)
        - flight_udl * width * flight_remaining**2 / 2
    ) / width
    shear = max(lower_reaction, upper_reaction) / width
    flight_shear = (
        max(abs(lower_reaction - lower_force), abs(upper_reaction - upper_force))
        / width
    )
    depth = bars["effective_depth_mm"]
    fck, fy = bars["fck_nmm2"], bars["fy_nmm2"]
    demand_term = moment * 1e6 / (0.36 * fck * 1000)
    neutral_axis = 2 * demand_term / (depth + math.sqrt(depth**2 - 1.68 * demand_term))
    compression = 0.36 * fck * 1000 * neutral_axis
    ast = compression / (0.87 * fy)
    # This worked example reaches the design plateau. Check that assumption
    # independently before using the supplied steel force for resistance.
    area = provided_bars(bars["main_bar_diameter_mm"], bars["main_bar_spacing_mm"])
    tension = area * fy / 1.15
    x = tension / (0.36 * fck * 1000)
    strain = 0.0035 * (depth - x) / x
    if strain < 0.002 + fy / 230000:
        raise AssertionError("The worked example requires a ductile supplied section")
    minimum = (0.0015 if fy == 250 else 0.0012) * 1000 * geometry["waist_thickness_mm"]
    return {
        "status": "REVIEW_REQUIRED",
        "qualified_review_required": True,
        "complete_engineering_design_approved": False,
        "geometry": {
            "effective_span_mm": span * 1000,
            "inclined_step_length_mm": inclined_step,
        },
        "actions": {
            "waist_self_weight_kn_per_m2": waist,
            "step_self_weight_kn_per_m2": steps,
            "landing_self_weight_kn_per_m2": landing,
            "lower_landing_service_load_kn_per_m2": lower_udl / factor,
            "flight_service_load_kn_per_m2": flight_udl / factor,
            "upper_landing_service_load_kn_per_m2": upper_udl / factor,
            "lower_landing_factored_load_kn_per_m2": lower_udl,
            "flight_factored_load_kn_per_m2": flight_udl,
            "upper_landing_factored_load_kn_per_m2": upper_udl,
            "total_factored_load_kn": total,
            "lower_support_reaction_kn": lower_reaction,
            "upper_support_reaction_kn": upper_reaction,
            "maximum_moment_location_mm": (span - to_right_support) * 1000,
            "maximum_factored_shear_kn_per_m": shear,
            "maximum_factored_moment_knm_per_m": moment,
            "equilibrium_residual_kn": 0.0,
            "equilibrium_moment_residual_knm": 0.0,
        },
        "design": {
            "ast_required_mm2_per_m": ast,
            "minimum_reinforcement_mm2_per_m": minimum,
            "main_reinforcement_required_mm2_per_m": max(
                compression * 1.15 / fy, minimum
            ),
            "main_reinforcement_provided_mm2_per_m": area,
            "provided_neutral_axis_mm": x,
            "tension_strain": strain,
            "steel_stress_n_per_mm2": fy / 1.15,
            "provided_capacity_knm_per_m": tension * (depth - 0.42 * x) / 1e6,
            "distribution_reinforcement_provided_mm2_per_m": provided_bars(
                bars["distribution_bar_diameter_mm"],
                bars["distribution_bar_spacing_mm"],
            ),
            "actual_span_to_depth_ratio": span * 1000 / depth,
            "basic_span_to_depth_limit": 20.0,
            "shear": {"tau_v_n_per_mm2": flight_shear / depth},
        },
        "provenance": {
            "load_basis_reference": request["identity_source"]["load_basis_reference"],
            "load_generation_status": "not_generated_caller_supplied_actions",
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "replay", type=Path, help="JSON output of the baseline cookbook recipe"
    )
    args = parser.parse_args()
    replay = json.loads(args.replay.read_text(encoding="utf-8"))
    reference, status = {
        "is456.wall.braced-axial/v1": (wall_reference, "PASS"),
        "is456.staircase.straight-flight/v1": (staircase_reference, "HOLD"),
    }[replay["workflow_id"]]
    count = compare(replay["calculation"], reference(replay["request"]))
    count += compare(
        replay["envelope"],
        {
            "intake_status": "VALID",
            "calculation_status": "COMPLETED",
            "engineering_status": status,
        },
    )
    print(f"{replay['workflow_id']}: {count} independent comparisons passed")


if __name__ == "__main__":
    main()
