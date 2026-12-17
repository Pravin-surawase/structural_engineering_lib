"""Synthetic B1 anchorage example. The hall still has unresolved components."""

from __future__ import annotations

import json
import math
from typing import Any

import structural_lib as lib


def support_example() -> dict[str, Any]:
    """Use measured full-span straight lengths on the original 300 mm supports."""
    data = lib.get_gravity_workflow_example_document_v1()
    beam = data["beam_design_bases"][0]
    assert beam["beam_id"] == "B1"
    beam.update(
        d_mm=634.5,
        ast_mm2_for_shear=800 * math.pi,
        effective_depth_source_reference="Synthetic 2 x 4 tension layers at 45 mm centres",
    )
    beam["reinforcement_basis"].update(
        supplied_tension={
            "diameter_mm": 20,
            "bars_per_layer": [4, 4],
            "vertical_center_spacings_mm": [45],
        },
        supplied_compression_or_hanger={"diameter_mm": 12, "bars_per_layer": [2]},
        supplied_reinforcement_source_reference="B1-R1",
    )
    # This hash belongs to this exact synthetic schedule, action and model.
    # In a project, use the physical_flexure.input_hash reviewed with the drawing.
    # Never refresh that value automatically when the underlying inputs change.
    beam["physical_anchorage"] = {
        "beam_id": "B1",
        "action_id": "action:ULS_1_5_DL_LL:B1",
        "input_hash": "257aa638c3bb679296437d9108d9eef4717761aa1e44b392ada7f882a2e1802d",
        "reinforcement_revision": "B1-R1",
        "source_reference": "Synthetic bar paths D1/R1",
        "support_type": "SIMPLE_SUPPORT",
        "tension_face": "BOTTOM",
        "start": {
            "support_id": "C1",
            "near_face_x_mm": 150,
            "centre_x_mm": 0,
            "anchorage_type": "STRAIGHT",
        },
        "end": {
            "support_id": "C2",
            "near_face_x_mm": 9850,
            "centre_x_mm": 10000,
            "anchorage_type": "STRAIGHT",
        },
        "bars": [
            {"bar_id": f"bottom-{layer}-{index}", "start_x_mm": -125, "end_x_mm": 10125}
            for layer in (1, 2)
            for index in range(1, 5)
        ],
    }
    return data


def main() -> None:
    for length in (275, 250):
        payload = support_example()
        evidence = payload["beam_design_bases"][0]["physical_anchorage"]
        for bar in evidence["bars"]:
            bar["start_x_mm"] = evidence["start"]["near_face_x_mm"] - length
        evidence["source_reference"] = f"Synthetic extension of {length} mm"
        request = lib.GravityWorkflowRequestV1.model_validate(payload)
        run = lib.run_gravity_workflow_with_book_v1(request)
        summary = lib.summarize_gravity_workflow_v1(request, run.calculation_book)
        beam = next(c for c in run.workflow_result.components if c.component_id == "B1")
        print(
            json.dumps(
                {
                    "extension_mm": length,
                    "B1": beam.result_envelope["overall_status"],
                    "workflow": summary["overall_status"],
                    "failures": summary["failed_ids"],
                    "outstanding": summary["outstanding_member_ids"],
                }
            )
        )


if __name__ == "__main__":
    main()
