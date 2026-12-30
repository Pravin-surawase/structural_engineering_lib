#!/usr/bin/env python3
"""Check a baseline footing replay with standard-library-only arithmetic."""

import argparse
import json
import math
from pathlib import Path


class Comparisons:
    def __init__(self):
        self.count = 0

    def match(self, row, **expected_values):
        for field, expected in expected_values.items():
            actual = row[field]
            if type(expected) is float:
                matches = math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-8)
            else:
                matches = type(actual) is type(expected) and actual == expected
            if not matches:
                raise AssertionError(f"{field}: expected {expected!r}, got {actual!r}")
            self.count += 1


def check_combined(check, footing, strength):
    geometry = footing["analysis"]["geometry"]
    loads = footing["analysis"]["actions"]
    steel = footing["reinforcement"]
    transfer = footing["transfer"]
    length, width, side, depth, c1, c2 = (
        geometry[field] / 1000
        for field in (
            "footing_length_mm",
            "footing_width_mm",
            "column_side_mm",
            "effective_depth_mm",
            "left_column_center_x_mm",
            "right_column_center_x_mm",
        )
    )
    area = length * width
    load = loads["factored_axial_load_each_kn"]
    net = 2 * load / area
    gross = 2 * loads["service_axial_load_each_kn"] / area
    gross += loads["service_uniform_carrier_kn_per_m2"]
    line = net * width
    actions = strength["actions"]
    check.match(
        actions,
        gross_service_pressure_kn_per_m2=gross,
        gross_service_bearing_utilization=gross
        / loads["allowable_gross_bearing_pressure_kn_per_m2"],
        gross_factored_pressure_kn_per_m2=net
        + loads["factored_uniform_carrier_kn_per_m2"],
        net_factored_structural_pressure_kn_per_m2=net,
        upward_line_load_kn_per_m=line,
        vertical_equilibrium_residual_kn=0.0,
        moment_equilibrium_residual_kn_m=0.0,
    )
    lo, li, ri, ro = c1 - side / 2, c1 + side / 2, c2 - side / 2, c2 + side / 2
    sections = {
        "left_free_edge": 0.0,
        "right_free_edge": length,
        "left_outer_one_way_shear": lo - depth,
        "right_outer_one_way_shear": ro + depth,
        "left_outer_column_face": lo,
        "right_outer_column_face": ro,
        "left_inner_column_face": li,
        "right_inner_column_face": ri,
        "left_inner_one_way_shear": li + depth,
        "right_inner_one_way_shear": ri - depth,
        "inter_column_midpoint": (c1 + c2) / 2,
    }
    moments = {}
    for name, x in sections.items():
        shear = line * x - load * sum(x > center for center in (c1, c2))
        moment = line * x**2 / 2 - load * sum(max(0, x - center) for center in (c1, c2))
        face = "none" if abs(moment) < 1e-8 else ("bottom" if moment > 0 else "top")
        check.match(
            actions[name],
            x_mm=x * 1000,
            shear_kn=shear,
            moment_kn_m=moment,
            tension_face=face,
        )
        moments[name] = moment
    cantilever = (width - side) / 2
    check.match(
        actions["transverse"],
        moment_kn_m_per_m=net * cantilever**2 / 2,
        one_way_shear_demand_kn_per_m=net * (cantilever - depth),
    )
    for face, moment in (
        ("top", -moments["inter_column_midpoint"]),
        (
            "bottom",
            max(moments["left_outer_column_face"], moments["right_outer_column_face"]),
        ),
    ):
        diameter = steel[f"{face}_longitudinal_diameter_mm"]
        spacing = steel[f"{face}_longitudinal_spacing_mm"]
        check.match(
            strength[f"{face}_longitudinal_flexure"],
            factored_moment_kn_m=moment,
            provided_steel_area_mm2=width * 1000 / spacing * math.pi * diameter**2 / 4,
            minimum_steel_required_mm2=0.0012
            * width
            * 1000
            * geometry["overall_depth_mm"],
        )
    fck = footing["material"]["footing_concrete_grade_nmm2"]
    punching = load - net * (side + depth) ** 2
    perimeter = 4000 * (side + depth)
    stress = punching / (perimeter * depth)
    for name, row in zip(("left", "right"), strength["punching"], strict=True):
        check.match(
            row,
            column=name,
            factored_punching_shear_kn=punching,
            critical_perimeter_mm=perimeter,
            nominal_punching_stress_nmm2=stress,
            utilization=stress / (0.25 * math.sqrt(fck)),
        )
    for name, row in zip(("left", "right"), strength["load_transfer"], strict=True):
        check.match(
            row,
            column=name,
            minimum_transfer_steel_area_mm2=0.005 * (side * 1000) ** 2,
            provided_transfer_steel_area_mm2=transfer["dowel_count_each"]
            * math.pi
            * transfer["dowel_diameter_mm"] ** 2
            / 4,
        )


def check_strap(check, footing, strength):
    geometry = footing["analysis"]["geometry"]
    loads = footing["analysis"]["actions"]
    material = footing["material"]
    steel = footing["reinforcement"]
    actions = strength["actions"]
    exterior_length = geometry["exterior_footing_length_mm"] / 1000
    interior_length = geometry["interior_footing_length_mm"] / 1000
    x_ext = geometry["exterior_column_center_x_mm"] / 1000
    r1, r2 = exterior_length / 2, geometry["interior_column_center_x_mm"] / 1000
    a, b = exterior_length, r2 - interior_length / 2
    for level in ("service", "factored"):
        p1 = loads[f"{level}_exterior_column_load_kn"]
        p2 = loads[f"{level}_interior_column_load_kn"]
        line = loads[f"{level}_clear_strap_line_load_kn_per_m"]
        total_line_load = line * (b - a)
        reaction_2 = (
            p1 * (x_ext - r1) + p2 * (r2 - r1) + total_line_load * ((a + b) / 2 - r1)
        ) / (r2 - r1)
        reaction_1 = p1 + p2 + total_line_load - reaction_2
        row = actions[level]
        check.match(
            row,
            exterior_reaction_kn=reaction_1,
            interior_reaction_kn=reaction_2,
            equal_uniform_net_pressure=True,
            vertical_equilibrium_residual_kn=0.0,
            moment_equilibrium_residual_kn_m=0.0,
        )
        for end, reaction, length in (
            ("exterior", reaction_1, exterior_length),
            ("interior", reaction_2, interior_length),
        ):
            width = geometry[f"{end}_footing_width_mm"] / 1000
            net = reaction / (length * width)
            check.match(
                row,
                **{
                    f"{end}_net_pressure_kn_per_m2": net,
                    f"{end}_gross_pressure_kn_per_m2": net
                    + loads[f"{level}_{end}_footing_carrier_kn_per_m2"],
                },
            )
        span = actions[f"{level}_clear_strap"]
        moment_samples = {}
        shear_samples = {}
        for end, x in (("exterior", a), ("interior", b)):
            shear = reaction_1 - p1 - line * (x - a)
            moment = reaction_1 * (x - r1) - p1 * (x - x_ext) - line * (x - a) ** 2 / 2
            moment_samples[x] = moment
            shear_samples[x] = shear
            check.match(
                span,
                **{
                    f"{end}_face_x_mm": x * 1000,
                    f"{end}_face_shear_kn": shear,
                    f"{end}_face_moment_kn_m": moment,
                },
            )
        # Both face shears have the same sign in this fixture.
        if shear_samples[a] * shear_samples[b] <= 0:
            raise AssertionError("Fixture no longer has a monotonic clear-span moment")
        moment_x = max(moment_samples, key=lambda x: abs(moment_samples[x]))
        shear_x = max(shear_samples, key=lambda x: abs(shear_samples[x]))
        signed = moment_samples[moment_x]
        moment, demand = abs(signed), abs(shear_samples[shear_x])
        check.match(
            span,
            governing_moment_demand_kn_m=moment,
            governing_shear_demand_kn=demand,
            governing_moment_signed_kn_m=signed,
            governing_moment_x_mm=moment_x * 1000,
            governing_shear_x_mm=shear_x * 1000,
            governing_tension_face="top" if signed < 0 else "bottom",
        )
    width = geometry["strap_width_mm"]
    depth = geometry["strap_effective_depth_mm"]
    fck, fy = material["strap_concrete_grade_nmm2"], material["steel_grade_nmm2"]
    x = (
        depth - math.sqrt(depth**2 - 1.68 * moment * 1e6 / (0.36 * fck * width))
    ) / 0.84
    provided = steel["top_bar_count"] * math.pi * steel["top_bar_diameter_mm"] ** 2 / 4
    # The 0.35.0 hand convention is retained in its tagged checker.
    # Here the yielded row must reach the Fig. 23 plateau on the strain plane.
    force = provided * fy / 1.15
    neutral_axis = force / (0.36 * fck * width)
    strain = 0.0035 * (depth / neutral_axis - 1)
    if strain < 0.002 + fy / 230000:
        raise AssertionError("Fixture no longer reaches the design tension plateau")
    check.match(
        strength["flexure"],
        governing_tension_face="top",
        exact_neutral_axis_depth_mm=x,
        exact_flexural_steel_required_mm2=0.36 * fck * width * x * 1.15 / fy,
        top_moment_signed_kn_m=signed,
        top_moment_capacity_kn_m=force * (depth - 0.42 * neutral_axis) / 1e6,
        top_steel_provided_mm2=provided,
    )
    ratio = 100 * provided / (width * depth)
    if fck != 30 or not 0.50 <= ratio <= 0.75:
        raise AssertionError("Fixture no longer brackets the same M30 Table 19 entries")
    concrete_stress = 0.50 + (ratio - 0.50) / 0.25 * (0.59 - 0.50)
    links = steel["stirrup_leg_count"] * math.pi * steel["stirrup_diameter_mm"] ** 2 / 4
    check.match(
        strength["shear"],
        nominal_shear_stress_nmm2=demand * 1000 / (width * depth),
        concrete_design_shear_strength_nmm2=concrete_stress,
        stirrup_carried_shear_required_kn=demand
        - concrete_stress * width * depth / 1000,
        stirrup_shear_capacity_provided_kn=0.87
        * min(fy, 415)
        * links
        * depth
        / steel["stirrup_spacing_mm"]
        / 1000,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("replay", type=Path)
    args = parser.parse_args()
    replay = json.loads(args.replay.read_text(encoding="utf-8"))
    checker = {"combined": check_combined, "strap": check_strap}[replay["family"]]
    check = Comparisons()
    check.match(replay, case="baseline")
    check.match(
        replay["result"],
        status="PASS",
        qualified_review_required=True,
        complete_engineering_design_approved=False,
    )
    checker(check, replay["request"]["footing"], replay["result"]["strength"])
    print(f"{replay['family']}: {check.count} independent comparisons passed")


if __name__ == "__main__":
    main()
