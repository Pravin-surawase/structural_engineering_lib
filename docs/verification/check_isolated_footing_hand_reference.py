#!/usr/bin/env python3
"""Independent check of the retained concentric footing examples."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

_CASES = {
    # Service kN, factored kN, overall/effective depth in mm, supplied Ø12 count.
    "baseline": (800.0, 1200.0, 500.0, 400.0, 13),
    "gross-minimum-steel": (450.0, 837.0, 450.0, 300.0, 8),
}


def hand_values(case: str) -> dict[str, float]:
    """Calculate expected quantities using fixed reference inputs."""
    service, factored, overall, depth, bar_count = _CASES[case]
    allowable_pressure = 200.0
    column_mm = 400.0
    side_m = math.sqrt(service / allowable_pressure)
    side_mm = side_m * 1000
    projection_m = (side_mm - column_mm) / 2000
    upward_pressure = factored / side_m**2
    moment = upward_pressure * side_m * projection_m**2 / 2
    concrete, steel = 25.0, 415.0

    # Smaller root of the rectangular stress-block equilibrium equation.
    term = moment * 1e6 / (0.36 * concrete * side_mm)
    neutral_axis = (depth - math.sqrt(depth**2 - 1.68 * term)) / 0.84
    strength_area = (0.36 * concrete * side_mm * neutral_axis) / (0.87 * steel)
    required_area = max(strength_area, 0.0012 * side_mm * overall)
    provided_area = bar_count * math.pi * 12**2 / 4
    provided_pt = provided_area / (side_mm * depth) * 100

    # The inner row governs. Straight ends are at 50 mm cover in both
    # directions. Neither row continues another d beyond its own cut.
    cut_depth = overall - 50 - 12 - 6
    assert projection_m * 1000 - 50 < 2 * cut_depth
    shear_capacity = 0.29
    shear = upward_pressure * side_m * (projection_m - cut_depth / 1000)
    shear_stress = shear * 1000 / (side_mm * cut_depth)

    perimeter_side = column_mm + depth
    punching_shear = factored - upward_pressure * (perimeter_side / 1000) ** 2
    punching_stress = punching_shear * 1000 / (4 * perimeter_side * depth)
    punching_capacity = 0.25 * math.sqrt(concrete)
    column_area = column_mm**2
    dowel_count, dowel_diameter = 4, 20.0

    return {
        "bearing.L_mm": side_mm,
        "bearing.B_mm": side_mm,
        "bearing.q_max_kPa": service / side_m**2,
        "selected_overall_thickness_mm": overall,
        "selected_effective_depth_L_mm": depth,
        "selected_effective_depth_B_mm": depth,
        "flexure.Mu_L_kNm": moment,
        "flexure.Mu_B_kNm": moment,
        "flexure.Ast_L_mm2": required_area,
        "flexure.Ast_B_mm2": required_area,
        "detailing.lower.bar_count": bar_count,
        "detailing.upper.bar_count": bar_count,
        "detailing.lower.provided_area_mm2": provided_area,
        "detailing.upper.provided_area_mm2": provided_area,
        "detailing.actual_provided_pt_percent.L": provided_pt,
        "detailing.actual_provided_pt_percent.B": provided_pt,
        "pt_passed_to_one_way_shear_percent.L": 0.0,
        "pt_passed_to_one_way_shear_percent.B": 0.0,
        "one_way_shear.d_mm": cut_depth,
        "one_way_shear.Vu_kN": shear,
        "one_way_shear.tau_v_nmm2": shear_stress,
        "one_way_shear.tau_c_nmm2": shear_capacity,
        "one_way_shear.utilization_ratio": shear_stress / shear_capacity,
        "punching.perimeter_mm": 4 * perimeter_side,
        "punching.Vu_punch_kN": punching_shear,
        "punching.tau_v_nmm2": punching_stress,
        "punching.tau_c_nmm2": punching_capacity,
        "punching.utilization_ratio": punching_stress / punching_capacity,
        "load_transfer.required_transfer_steel_area_mm2": 0.005 * column_area,
        "load_transfer.provided_transfer_steel_area_mm2": (
            dowel_count * math.pi * dowel_diameter**2 / 4
        ),
    }


def rectangle_values() -> dict[str, float]:
    """Check the resolved plan and the short-direction gross minimum and band."""
    aspect = 300 / 400
    service, factored, allowable = 1000, 1500, 200
    minimum_area = service / allowable
    required_length = math.sqrt(minimum_area / aspect)
    length = math.ceil(required_length * 1000 / 50) * 50
    breadth = math.ceil(required_length * aspect * 1000 / 50) * 50
    plan_area = length * breadth / 1e6
    upward_pressure = factored / plan_area
    depth, thickness = 570, 650
    cantilever_length = (length - 400) / 2000
    cantilever_breadth = (breadth - 300) / 2000
    fraction = 2 / (length / breadth + 1)
    gross_minimum = 0.0012 * length * thickness
    bar_area = math.pi * 16**2 / 4
    # The longer cantilever governs even with its deeper outer layer.
    cut_depth = thickness - 50 - 8
    assert cantilever_length * 1000 - 50 < 2 * cut_depth
    shear = upward_pressure * (breadth / 1000) * (cantilever_length - cut_depth / 1000)
    shear_stress = shear * 1000 / (breadth * cut_depth)
    shear_capacity = 0.29
    inner_length = 400 + depth
    inner_breadth = 300 + depth
    perimeter = 2 * (inner_length + inner_breadth)
    punching = factored - upward_pressure * inner_length * inner_breadth / 1e6
    return {
        "bearing.L_mm": length,
        "bearing.B_mm": breadth,
        "bearing.q_max_kPa": service / plan_area,
        "flexure.Mu_L_kNm": upward_pressure
        * (breadth / 1000)
        * cantilever_length**2
        / 2,
        "flexure.Mu_B_kNm": upward_pressure
        * (length / 1000)
        * cantilever_breadth**2
        / 2,
        "flexure.Ast_B_mm2": gross_minimum,
        "flexure.central_band_fraction": fraction,
        "detailing.upper.provided_area_mm2": 11 * bar_area,
        "detailing.upper.zones.0.width_mm": breadth,
        "detailing.upper.zones.0.required_area_mm2": fraction * gross_minimum,
        "detailing.upper.zones.0.provided_area_mm2": 9 * bar_area,
        "detailing.upper.zones.1.width_mm": (length - breadth) / 2,
        "detailing.upper.zones.1.required_area_mm2": (1 - fraction) * gross_minimum / 2,
        "detailing.upper.zones.1.provided_area_mm2": bar_area,
        "one_way_shear.Vu_kN": shear,
        "one_way_shear.tau_c_nmm2": shear_capacity,
        "one_way_shear.utilization_ratio": shear_stress / shear_capacity,
        "punching.perimeter_mm": perimeter,
        "punching.Vu_punch_kN": punching,
        "punching.utilization_ratio": punching * 1000 / (perimeter * depth * 1.25),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--case", choices=(*_CASES, "rectangle-central-band"), default="baseline"
    )
    parser.add_argument(
        "--replay", type=Path, help="Result from isolated_footing_reference.py"
    )
    args = parser.parse_args()
    expected = (
        rectangle_values()
        if args.case == "rectangle-central-band"
        else hand_values(args.case)
    )
    if args.replay is None:
        print(json.dumps(expected, sort_keys=True, indent=2))
        return

    replay = json.loads(args.replay.read_text(encoding="utf-8"))
    if replay["case"] != args.case:
        raise ValueError(f"expected the {args.case} replay, got {replay['case']!r}")
    result = replay["result"]
    if (
        result["status"] != "HOLD"
        or result["dowel_path_check"]["holds"] != ["DOWEL_PATH_MISSING"]
        or result["calculation_status"] != "PASS"
        or result["detailing_status"] != "PASS"
        or result["qualified_review_required"] is not True
        or result["one_way_shear_basis"] != "actual_provided_pt_final"
    ):
        raise ValueError("expected verified bottom steel and an unresolved dowel path")
    for path, target in expected.items():
        actual = result
        for key in path.split("."):
            actual = actual[int(key)] if isinstance(actual, list) else actual[key]
        if not math.isclose(actual, target, rel_tol=1e-9, abs_tol=1e-8):
            raise ValueError(f"{path}: got {actual}, expected {target}")
    print(f"{args.case} matches {len(expected)} independent quantities.")


if __name__ == "__main__":
    main()
