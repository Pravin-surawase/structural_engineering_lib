"""Replay each checked candidate against independent signed equilibrium."""

import json
from copy import deepcopy
from pathlib import Path

import pytest

from structural_lib.design.is456 import beam

REFERENCE = json.loads(
    (
        Path(__file__).resolve().parents[3]
        / "docs/verification/library-029-flow02-beam-catalogue.json"
    ).read_text(encoding="utf-8")
)


def test_catalogue_matches_all_independent_candidates():
    request = beam.load_section_catalogue(json.dumps(REFERENCE["request"]))
    result = beam.select_section_catalogue(request)
    expected = REFERENCE["expected"]
    assert result.engineering_status.value == "PASS"
    data = result.calculation
    assert data["enumeration_complete"]
    assert data["selected_id"] == expected["selected_id"]
    assert data["eligible_ids"] == expected["eligible_ids"]
    assert len(data["eligible_ids"]) == 43
    # A centred three-bar row has no middle axis in the four-bar row.
    # Either order, three diameter choices on each row.
    misaligned = {
        key
        for key, row in data["evaluated"].items()
        if "GEOMETRY.ALIGNMENT" in row["issue_codes"]
    }
    assert len(misaligned) == 2 * 3**2
    assert all({part[0] for part in key.split("/")} == {"3", "4"} for key in misaligned)
    # Swapping identical groups between the two layers leaves total area equal.
    # Both feasible choices must follow the option-ID tie-break.
    first, second = "2x16/3x20", "3x20/2x16"
    assert data["evaluated"][first]["rank"][:2] == data["evaluated"][second]["rank"][:2]
    assert data["eligible_ids"].index(first) < data["eligible_ids"].index(second)
    assert data["catalogue_count"] == len(expected["evaluated"]) == 81
    for key, reference in expected["evaluated"].items():
        actual = data["evaluated"][key]
        assert actual["status"] == reference["status"]
        assert actual["governing_row_id"] == reference["governing_row_id"]
        assert actual["bottom_area_mm2"] == pytest.approx(reference["bottom_area_mm2"])
        assert actual["capacities_knm"] == pytest.approx(
            reference["capacities_knm"], rel=1e-8
        )
    section = data["selected"]
    assert (
        section["request"]["reinforcement_revision"]
        != request.member.reinforcement_revision
    )
    assert section["ultimate_status"] == "PASS"
    replay = beam.check_section(beam.load_section(section["request"]))
    assert replay.to_dict() == section
    report = beam.render_section_catalogue_html(result)
    assert "2x20/2x16" in report
    assert result.to_dict()["envelope"]["result_identity"]["input_hash"] in report


@pytest.mark.parametrize(
    ("control", "expected"),
    (
        ("budget", "INCOMPLETE_BUDGET"),
        ("stale", "BLOCKED_MANDATORY_CHECK"),
        ("stiffness", "REANALYSIS_REQUIRED"),
        ("congested", "COMPLETE_INFEASIBLE"),
    ),
)
def test_catalogue_withholds_selection_when_mandatory_check_is_unresolved(
    control, expected
):
    request = deepcopy(REFERENCE["request"])
    if control == "budget":
        request["evaluation_limit"] = 4
    elif control == "stale":
        request["member"]["current_analysis_revision"] = "new-actions"
    elif control == "stiffness":
        request["analysis_basis"] = "reinforcement_dependent_stiffness"
    else:
        for layer in request["layers"]:
            layer["options"] = [
                {
                    "option_id": "congested",
                    "diameter_mm": 25,
                    "x_from_left_mm": [50, 70],
                }
            ]
    result = beam.select_section_catalogue(beam.load_section_catalogue(request))
    assert result.engineering_status.value == (
        "FAIL" if control == "congested" else "HOLD"
    )
    assert result.calculation["terminal_state"] == expected
    assert result.calculation["selected_id"] is None
    assert result.calculation["selected"] is None
    report = beam.render_section_catalogue_html(result)
    assert f"Terminal state <code>{expected}</code>" in report
    assert (
        f"Evidence freshness <code>{result.envelope.freshness_status.value}</code>"
        in (report)
    )
    if control == "stale":
        assert result.envelope.freshness_status.value == "STALE"
    if control == "congested":
        # 25 mm bars spaced at 20 mm physically overlap. No resistance
        # from either direction can enter the candidate comparison.
        candidate = result.calculation["evaluated"]["congested/congested"]
        assert candidate["status"] == "FAIL"
        assert candidate["capacities_knm"] == {}
        assert candidate["governing_row_id"] is None
