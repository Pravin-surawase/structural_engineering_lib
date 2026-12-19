"""ST1. Compare a conservative strap decision and an explicitly positioned cage.

Synthetic 9 m clear span. The service approves no footing or construction.
The second model assumes every bar in the cut is fully developed. Its
pure-bending capacity cannot override the strap result.
"""

from __future__ import annotations

import json
from pathlib import Path

from structural_lib.beam.flexure import (
    FlexuralCapacityRequest,
    FlexureCheckRequest,
    SectionKind,
    check_flexure,
)
from structural_lib.beam.reinforcement import BarPosition, Face
from structural_lib.design.is456 import strap_footing

FIXTURE = (
    Path(__file__).resolve().parents[2] / "docs/verification/strap-signed-input.json"
)


def request(bottom_count):
    payload = json.loads(FIXTURE.read_text())
    payload["materials_reinforcement"]["bottom_bar_count"] = bottom_count
    payload["identity_source"]["identity"]["case_id"] = f"ST1-9M-{bottom_count}T16"
    return payload


def positioned(section):
    """The assumed first side row is 175 mm down. All other dimensions come from the schedule."""
    steel = section.reinforcement
    g = section.analysis.geometry
    inset = steel.nominal_cover_mm + steel.stirrup_diameter_mm
    bars = []

    def layer(count, dia, y):
        for i in range(count):
            x = inset + dia / 2 + i * (g.strap_width_mm - 2 * inset - dia) / (count - 1)
            bars.append(
                BarPosition(
                    str(len(bars)),
                    dia,
                    x,
                    y,
                    Face.TOP if y < g.strap_overall_depth_mm / 2 else Face.BOTTOM,
                )
            )

    layer(
        steel.top_bar_count,
        steel.top_bar_diameter_mm,
        inset + steel.top_bar_diameter_mm / 2,
    )
    layer(
        steel.bottom_bar_count,
        steel.bottom_bar_diameter_mm,
        g.strap_overall_depth_mm - inset - steel.bottom_bar_diameter_mm / 2,
    )
    for k in range(steel.side_face_bar_count_each_face):
        layer(
            2,
            steel.side_face_bar_diameter_mm,
            175 + k * steel.side_face_vertical_spacing_mm,
        )
    return FlexuralCapacityRequest(
        "ST1-positioned",
        SectionKind.RECTANGULAR,
        g.strap_width_mm,
        g.strap_overall_depth_mm,
        section.material.strap_concrete_grade_nmm2,
        section.material.steel_grade_nmm2,
        tuple(bars),
        Face.BOTTOM,
    )


def review(bottom_count):
    result = strap_footing.design(strap_footing.load(request(bottom_count)))
    strength = result.calculation.strength
    span = strength.actions.factored_clear_strap
    comparison = check_flexure(
        FlexureCheckRequest(
            positioned(strength.input),
            positive_design_moment_knm=max(span.maximum_moment_kn_m, 0.0),
            negative_design_moment_knm=min(span.minimum_moment_kn_m, 0.0),
        )
    )
    return {
        "strap": result.to_dict(),
        "positioned_section_only": comparison.to_dict(),
        "assumptions": "Pure bending, side bar centres at 175 and 425 mm. No credit to the strap decision.",
        "construction_approval": False,
    }


if __name__ == "__main__":
    print(json.dumps([review(n) for n in range(2, 6)], allow_nan=False, indent=2))
