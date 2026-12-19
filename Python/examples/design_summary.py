# SPDX-License-Identifier: MIT
"""Source example. All dimensions and signed action rows are synthetic."""

import json

from structural_lib.design import summarize
from structural_lib.design.is456 import beam, slab


def main() -> None:
    sizing = beam.required_steel(
        width_mm=300,
        depth_mm=550,
        effective_depth_mm=502,
        fck_nmm2=25,
        fy_nmm2=500,
        moment_magnitude_knm=91.2091777363,
    )
    print("Trial area (mm²)", sizing.area_mm2, summarize(sizing).status)

    for spacing in (100, 125):
        strip = slab.check_strip(
            bars=slab.ProvidedSlabBars(diameter_mm=12, spacing_mm=spacing),
            thickness_mm=150,
            clear_cover_mm=20,
            fck_n_per_mm2=20,
            fy_n_per_mm2=500,
            moment_knm_per_m=9.8,
        )
        view = summarize(strip)
        print(view.scope, spacing, view.status, view.failed_checks)

    # Keep the required combinations independent of the rows received.
    layout = {
        "member_id": "B1",
        "analysis_revision": "R2",
        "current_analysis_revision": "R2",
        "reinforcement_revision": "C1",
        "source_reference": "Synthetic example",
        "width_mm": 300,
        "depth_mm": 550,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "clear_cover_mm": 34,
        "aggregate_size_mm": 20,
        "top": (3, 16),
        "bottom": (4, 12),
        "link_legs": 2,
        "link_diameter_mm": 8,
        "link_spacing_mm": 150,
        "link_fy_nmm2": 415,
        "station_id": "S1",
        "station_x_mm": 1200,
        "required_uls": ["U1", "U2"],
        "actions": [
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
        ],
    }

    current = beam.rectangular_section(**layout)
    first = beam.check_section(current)
    view = summarize(first, current_request=current)
    print(view.scope, view.status, view.governing)
    for row in view.checks:
        print(
            row.row_id, row.face, row.effective_depth_mm, row.value, row.unit, row.limit
        )

    saved = first.request.model_dump_json()
    replay = beam.check_section(beam.load_section(json.loads(saved)))
    assert summarize(replay).status == "PASS"

    eligible = []
    for link in (8, 16):
        trial = beam.rectangular_section(**{**layout, "link_diameter_mm": link})
        prior = summarize(first, current_request=trial)
        fresh = summarize(beam.check_section(trial))
        print("Link (mm)", link, "prior", prior.status, "rechecked", fresh.status)
        if fresh.eligible:
            eligible.append(link)
    print("Eligible links for this cut only (mm)", eligible)

    partial = beam.rectangular_section(**{**layout, "actions": layout["actions"][:1]})
    pending = summarize(beam.check_section(partial))
    print(pending.status, pending.open_checks)
    assert eligible == [8] and pending.status == "HOLD"


if __name__ == "__main__":
    main()
