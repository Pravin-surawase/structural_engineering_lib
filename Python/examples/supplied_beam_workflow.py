"""Replay one supplied section, a separate service case and an indicative takeoff.

Run with the current source and the adjacent physical_member_workflow.py.
Both ULS rows and the independent service UDL are synthetic test inputs.
They do not define a consistent whole-building load history.
"""

from __future__ import annotations

import json

from physical_member_workflow import teaching_rates

from structural_lib import construction
from structural_lib.design import summarize
from structural_lib.design.is456 import beam


def section(link_mm: float, radius_mm: float | None) -> beam.BeamSectionCheckRequestV1:
    """Use None to reproduce the old rectangular-envelope coordinates."""
    return beam.rectangular_section(
        member_id="B1",
        analysis_revision="R2",
        current_analysis_revision="R2",
        reinforcement_revision=f"links-{link_mm:g}-radius-{radius_mm}",
        source_reference="Synthetic example",
        width_mm=300,
        depth_mm=550,
        fck_nmm2=25,
        fy_nmm2=500,
        clear_cover_mm=34,
        aggregate_size_mm=20,
        top=(3, 16),
        bottom=(4, 12),
        link_diameter_mm=link_mm,
        link_centreline_radius_mm=radius_mm,
        link_spacing_mm=150,
        link_fy_nmm2=415,
        link_legs=2,
        station_id="S1",
        station_x_mm=1200,
        required_uls=("U1", "U2"),
        actions=(
            {
                "row_id": "A",
                "combination_id": "U1",
                "mu_knm": 91.2091777363,
                "vu_kn": 60,
                "tu_knm": 0,
            },
            {
                "row_id": "B",
                "combination_id": "U2",
                "mu_knm": -80,
                "vu_kn": -50,
                "tu_knm": 0,
            },
        ),
    )


def service(
    member: beam.BeamSectionCheckRequestV1,
) -> beam.BeamInstantaneousServiceInputV1:
    return beam.load_instantaneous_service(
        {
            "identity": {
                "family_id": "beam",
                "member_id": member.member_id,
                "case_id": "S",
            },
            "member": member,
            "span_mm": 6000,
            "service_load": {
                "source_reference": "Synthetic simply supported service trial",
                "combination_id": "S",
                "analysis_revision": "R2",
                "reinforcement_revision": member.reinforcement_revision,
                "uniform_load_kn_per_m": 14,
                "midpoint_load_kn": 0,
            },
            "exposure": "mild",
            "instantaneous_deflection_limit_mm": 24,
            "crack_width_limit_mm": 0.30,
        }
    )


def compare(
    request: beam.BeamInstantaneousServiceInputV1, radius_mm: float
) -> dict[str, object]:
    """Recompute from one current input. Failed trials stay measurable."""
    member = request.member
    if not isinstance(member, beam.BeamSectionCheckRequestV1):
        raise ValueError("This example uses one uniform simply supported span")
    strength = beam.check_section(member)
    response = beam.check_instantaneous_service(request)
    prism = beam.StraightBeam.from_section(member, span_mm=request.span_mm)
    takeoff = prism.measure(
        project_basis_id="teaching",
        criteria_revision_id="limits-1",
        topology_revision_id="span-1",
        physical_span_id="AB",
        stock=construction.CuttingStockPolicy("stock", "stock-r1", (12000,), 3, 500),
        first_link_mm=75,
        link_centreline_radius_mm=radius_mm,
        rates=(teaching_rates(), teaching_rates(steel_per_kg="72", revision="r2")),
    )
    uls = summarize(strength, current_request=member)
    service_view = summarize(response, current_request=request)
    instantaneous = response.calculation["instantaneous"]
    return {
        "link_mm": member.link_diameter_mm,
        "section_uls": uls.status,
        "missing_or_held_uls": uls.open_checks,
        "instantaneous": service_view.status,
        "service_engineering": service_view.engineering_status,
        "service_issues": [issue.code for issue in service_view.issues],
        "long_term": response.calculation["long_term_status"],
        "bottom_depth_mm": strength.geometry.outputs["faces"]["bottom"][
            "effective_depth_mm"
        ],
        "deflection_mm": instantaneous["deflection_mm"] if instantaneous else None,
        "bars_outside_link": takeoff.link_conflicts,
        "scheduled_kg": takeoff.quantities.outputs["quantities"][
            "steel_scheduled_mass_kg"
        ],
        "quantity_id": takeoff.quantities.result_id,
        "trial_costs_inr": [
            price.outputs["cost"]["total_decimal"] for price in takeoff.prices
        ],
    }


if __name__ == "__main__":
    for link, radius in ((8, 16), (16, 32)):
        trial = service(section(link, radius))
        print(
            json.dumps(
                compare(
                    beam.load_instantaneous_service(trial.model_dump_json()), radius
                ),
                indent=2,
            )
        )
