#!/usr/bin/env python3
"""Recompute the retained HAND-01 reference using only the standard library."""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def hand_calculation() -> dict[str, float]:
    """Return expected values keyed by paths in the installed example result."""
    span, column, depth, thickness = 6000.0, 500.0, 260.0, 300.0
    concrete, steel = 30.0, 500.0
    load = 1.5 * (9.0 + 4.0)
    clear = max(span - column, 0.65 * span)
    strip_width = span / 2
    strip_load = load * (span / 1000) * (clear / 1000)
    static_moment = strip_load * (clear / 1000) / 8
    negative = 0.65 * static_moment
    positive = static_moment - negative
    moments = {
        "column_strip_negative": 0.75 * negative,
        "column_strip_positive": 0.60 * positive,
        "middle_strip_negative": 0.25 * negative,
        "middle_strip_positive": 0.40 * positive,
    }
    values: dict[str, float] = {}
    for axis in ("x", "y"):
        moment_path = f"reinforcement.moments.{axis}"
        values[f"reinforcement.moments.geometry.{axis}.governing_clear_span_mm"] = clear
        values[f"{moment_path}.total_static_moment_knm"] = static_moment
        values[f"{moment_path}.total_negative_moment_knm"] = negative
        values[f"{moment_path}.total_positive_moment_knm"] = positive
        values[f"reinforcement.{axis}_serviceability.utilization"] = (
            span / depth / (26 * 0.9)
        )
        values[f"reinforcement.{axis}.required_support_top_extension_from_face_mm"] = (
            0.30 * clear
        )
        for name, moment in moments.items():
            values[f"{moment_path}.{name}_moment_knm"] = moment
            # The smaller root of 0.36 fck b x (d - 0.42 x) = M is physical.
            curvature_term = moment * 1e6 / (0.36 * concrete * strip_width)
            neutral_axis = (depth - math.sqrt(depth**2 - 1.68 * curvature_term)) / 0.84
            ast_total = 0.36 * concrete * strip_width * neutral_axis / (0.87 * steel)
            per_metre = ast_total * 1000 / strip_width
            region = f"reinforcement.{axis}.{name}"
            values[f"{region}.ast_required_total_mm2"] = ast_total
            values[f"{region}.provided_check.governing_required_mm2_per_m"] = max(
                per_metre, 0.0012 * thickness * 1000
            )
    reaction = load * (span / 1000) ** 2
    section_side = column + depth
    perimeter = 4 * section_side
    inside_load = load * (section_side / 1000) ** 2
    shear = reaction - inside_load
    stress = shear * 1000 / (perimeter * depth)
    capacity = 0.25 * math.sqrt(concrete)
    values.update(
        {
            "punching.expected_uniform_tributary_reaction_kn": reaction,
            "punching.critical_perimeter_mm": perimeter,
            "punching.critical_enclosed_area_mm2": section_side**2,
            "punching.factored_load_inside_critical_section_kn": inside_load,
            "punching.punching_shear_force_kn": shear,
            "punching.nominal_punching_stress_n_per_mm2": stress,
            "punching.no_reinforcement_capacity_n_per_mm2": capacity,
            "punching.mandatory_redesign_boundary_n_per_mm2": 1.5 * capacity,
            "punching.no_reinforcement_utilization": stress / capacity,
        }
    )
    return values


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--replay",
        type=Path,
        help="JSON from slab_installed_controls_reference.py --case flat-regular-pass",
    )
    args = parser.parse_args()
    expected = hand_calculation()
    if args.replay:
        output = json.loads(args.replay.read_text(encoding="utf-8"))
        if output["case"] != "flat-regular-pass":
            raise ValueError("the replay must be for flat-regular-pass")
        result = output["result"]
        status = (
            result["status"],
            result["qualified_review_required"],
            result["complete_engineering_design_approved"],
            result["punching"]["status"],
        )
        if status != ("PASS", True, False, "safe_without_punching_reinforcement"):
            raise ValueError(f"unexpected HAND-01 disposition: {status}")
        for location, target in expected.items():
            actual = result
            for key in location.split("."):
                actual = actual[key]
            if not math.isclose(actual, target, rel_tol=1e-9, abs_tol=1e-8):
                raise ValueError(f"{location}: got {actual}, expected {target}")
        print(f"HAND-01 matches {len(expected)} independent quantities.")
    else:
        print(json.dumps(expected, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
