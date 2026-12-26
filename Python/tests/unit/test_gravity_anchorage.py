"""Physical support controls on the same 300 mm columns as the maintained hall."""

import json
import runpy
from pathlib import Path

import pytest

import structural_lib as lib
from structural_lib.codes.is456.beam.detailing import check_anchorage_at_simple_support
from structural_lib.core.building_gravity import LoadModelV1
from structural_lib.services import gravity_workflow
from structural_lib.services.gravity_calculation_book import (
    build_gravity_calculation_book_v1,
)
from tests.unit.test_building_gravity_v1 import _practical_actions


def _example():
    script = (
        Path(__file__).resolve().parents[2] / "examples" / "gravity_support_paths.py"
    )
    data = runpy.run_path(str(script))["support_example"]()
    return data, data["beam_design_bases"][0]["physical_anchorage"]


def _run(data):
    request = lib.GravityWorkflowRequestV1.model_validate_json(json.dumps(data))
    run = lib.run_gravity_workflow_with_book_v1(request)
    beam = next(c for c in run.calculation_book.components if c.component_id == "B1")
    checks = beam.result["reinforcement_evaluation"]["checks"]
    return request, run, beam.result_envelope, checks


def _bind_fixture_revision(data):
    basis = data["beam_design_bases"][0]
    evidence = basis.pop("physical_anchorage")
    _, _, _, checks = _run(data)
    evidence["input_hash"] = checks["physical_flexure"]["input_hash"]
    basis["physical_anchorage"] = evidence


@pytest.mark.parametrize("diameter", [12, 16, 20, 25, 32])
@pytest.mark.parametrize("bent", [False, True])
def test_hall_width_screen_still_uses_zero_moment_credit(diameter, bent):
    screen = check_anchorage_at_simple_support(
        bar_dia=diameter,
        fck=25,
        fy=415,
        vu_kn=163.125,
        support_width=300,
        cover=25,
        bar_type="deformed",
        has_standard_bend=bent,
    )
    assert screen.m1_enhancement == 0
    # Tangent lies 125 - 3φ beyond the centre (4φ above Ø25).
    # Ø32 cannot reach it. Other turns reach the screen's 150 mm cap.
    bent_length = 0 if diameter == 32 else 150
    assert screen.ld_available == (bent_length if bent else 125)
    assert screen.ld_required == pytest.approx(diameter * 0.87 * 415 / (4 * 1.4 * 1.6))
    assert not screen.is_adequate


@pytest.mark.parametrize("length,expected", [(275, "PASS"), (250, "FAIL")])
def test_physical_support_uses_both_independent_limits(length, expected):
    data, evidence = _example()
    for bar in evidence["bars"]:
        bar["start_x_mm"] = 150 - length
    request, run, envelope, checks = _run(data)
    assert envelope["overall_status"] == expected
    assert checks["end_anchorage"]["status"] == "PASS"
    start = checks["start_anchorage"]
    assert start["status"] == expected
    assert len(start["checks"]) == 8
    assert start["action_row_ids"] == [
        "action:ULS_1_5_DL_LL:B1",
        "reaction:DL:B1:C1",
        "reaction:LL:B1:C1",
    ]
    # Independent rectangular reference at y=657,612 mm and y=39 mm.
    # See docs/verification/check_library_029_beam_sections_reference.py.
    m1_knm = 464.2868174362301
    shear_kn = 32.625 * 10 / 2
    required = 20 * 0.87 * 415 / (4 * 1.4 * 1.6)
    available = min(3 * length, m1_knm * 1000 / shear_kn + length - 150)
    for row in start["checks"]:
        assert row["required_development_length_mm"] == pytest.approx(required)
        assert row["available_straight_length_mm"] == length
        assert row["moment_shear_contribution_mm"] == pytest.approx(
            m1_knm * 1000 / shear_kn
        )
        assert row["available_for_criterion_mm"] == pytest.approx(available)
        assert row["deficit_mm"] == pytest.approx(max(0, required - available))
    summary = lib.summarize_gravity_workflow_v1(request, run.calculation_book)
    assert summary["overall_status"] == "HOLD"
    assert summary["failed_ids"] == ([] if length == 275 else ["B1"])
    assert summary["outstanding_member_ids"] == ["B2", "F1", "F2", "F3", "F4"]
    del data["beam_design_bases"][0]["physical_anchorage"]
    original, _, screen, baseline = _run(data)
    assert original.design_basis_hash != request.design_basis_hash
    assert baseline["physical_flexure"] == checks["physical_flexure"]
    assert screen["overall_status"] == "FAIL"
    assert {i["code"] for i in screen["issues"]} == {
        "BEAM_START_SUPPORT_ANCHORAGE_INADEQUATE",
        "BEAM_END_SUPPORT_ANCHORAGE_INADEQUATE",
    }


@pytest.mark.parametrize(
    "change",
    [
        "missing_end",
        "missing_bar",
        "other_support",
        "other_row",
        "stale_input",
        "stale_schedule",
        "top",
        "bend_flag",
        "outside",
    ],
)
def test_incomplete_or_stale_path_never_falls_back(change):
    data, evidence = _example()
    if change == "missing_end":
        del evidence["end"]
    elif change == "missing_bar":
        evidence["bars"].pop()
    elif change == "other_support":
        evidence["start"]["support_id"] = "C3"
    elif change == "other_row":
        evidence["action_id"] = "action:SERVICE_DL_LL:B1"
    elif change == "stale_input":
        evidence["input_hash"] = "0" * 64
    elif change == "stale_schedule":
        data["beam_design_bases"][0]["reinforcement_basis"][
            "supplied_reinforcement_source_reference"
        ] = "B1-R2"
    elif change == "top":
        evidence["tension_face"] = "TOP"
    elif change == "bend_flag":
        data["beam_design_bases"][0]["reinforcement_basis"][
            "has_standard_bend_at_start"
        ] = True
        _bind_fixture_revision(data)
    else:
        evidence["bars"][0]["start_x_mm"] = -175
    _, _, envelope, checks = _run(data)
    assert envelope["overall_status"] == "HOLD"
    assert checks["anchorage_method"] == "gravity-physical-anchorage/v1"
    assert any(
        checks[f"{key}_anchorage"]["status"] == "HOLD" for key in ("start", "end")
    )


def test_one_short_path_remains_visible_alongside_a_missing_opposite_end():
    data, evidence = _example()
    evidence["bars"][0]["start_x_mm"] = -100
    del evidence["end"]
    request, run, envelope, checks = _run(data)
    assert checks["start_anchorage"]["status"] == "FAIL"
    assert checks["end_anchorage"]["status"] == "HOLD"
    assert (
        envelope["engineering_status"] == "FAIL"
        and envelope["overall_status"] == "HOLD"
    )
    summary = lib.summarize_gravity_workflow_v1(request, run.workflow_result)
    assert "B1" in summary["held_ids"] and "B1" in summary["failed_ids"]


def test_support_specific_reactions_with_asymmetric_loading():
    data, _ = _example()
    point = _practical_actions()[2].model_dump(mode="json")
    point.update(
        magnitude=8,
        point_position_mm=2500,
        source_ref_id="DEMO_PROJECT_BASIS",
        assignment_basis="Synthetic point at 2500 mm",
    )
    loads = data["loads"]
    loads["practical_actions"] = [point]
    loads["approved_exclusions"] = [
        a for a in loads["approved_exclusions"] if a["category"] != "EQUIPMENT"
    ]
    data["load_model_hash"] = LoadModelV1.model_validate(loads).load_model_hash
    assert _run(data)[2]["overall_status"] == "HOLD"
    _bind_fixture_revision(data)
    # This higher demand needs compression steel. Passing the ends cannot
    # resolve an omitted design depth for the two top 12 mm bars.
    _, _, held, ends = _run(data)
    assert held["overall_status"] == "HOLD"
    assert held["issues"][0]["code"] == "BEAM_COMPRESSION_DEPTH_BASIS_NOT_SUPPLIED"
    assert (
        ends["start_anchorage"]["status"] == ends["end_anchorage"]["status"] == "PASS"
    )
    data["beam_design_bases"][0]["d_dash_mm"] = 39
    _bind_fixture_revision(data)
    _, _, envelope, checks = _run(data)
    assert envelope["overall_status"] == "PASS"
    for end, extra in (("start", 9), ("end", 3)):
        shear = 163.125 + extra
        support = checks[f"{end}_anchorage"]
        assert support["support_shear_kn"] == pytest.approx(shear)
        assert support["checks"][0]["moment_shear_contribution_mm"] == pytest.approx(
            464.2868174362301 * 1000 / shear
        )


def test_zero_shear_does_not_establish_a_support_check(monkeypatch):
    data, _ = _example()
    generate = gravity_workflow.build_gravity_member_actions_v1

    def zero_shear(request, ledger):
        return tuple(
            (
                row.model_copy(update={"shear_kn": 0.0})
                if row.component_id == "B1"
                else row
            )
            for row in generate(request, ledger)
        )

    monkeypatch.setattr(gravity_workflow, "build_gravity_member_actions_v1", zero_shear)
    _bind_fixture_revision(data)
    _, _, envelope, checks = _run(data)
    assert envelope["overall_status"] == "HOLD"
    assert checks["start_anchorage"]["reason"] == "ZERO_SUPPORT_SHEAR"


def test_referenced_bend_cannot_replace_required_straight_extension():
    data, evidence = _example()
    data["beam_design_bases"][0]["reinforcement_basis"][
        "has_standard_bend_at_start"
    ] = True
    evidence["start"].update(
        anchorage_type="BEND_90",
        bend={
            "bend_id": "U1",
            "angle_degrees": 90,
            "internal_radius_mm": 60,
            "vertical_extension_mm": 180,
            "schedule_reference": "Synthetic bend D2/R1",
        },
    )
    for bar in evidence["bars"]:
        bar["start_x_mm"] = -40
    _bind_fixture_revision(data)
    _, _, envelope, checks = _run(data)
    assert envelope["overall_status"] == "FAIL"
    row = checks["start_anchorage"]["checks"][0]
    assert row["bend_anchorage_value_mm"] == 160
    assert row["available_straight_length_mm"] == 190
    assert row["available_for_criterion_mm"] == 570
    evidence["start"]["bend"]["vertical_extension_mm"] = 750
    assert _run(data)[2]["overall_status"] == "HOLD"


def test_calculation_book_rejects_unbound_support_pass():
    data, _ = _example()
    request, run, _, _ = _run(data)
    result = run.workflow_result
    beam = next(b for b in result.components if b.component_id == "B1")
    checks = beam.result["reinforcement_evaluation"]["checks"]
    checks["start_anchorage"] = checks["end_anchorage"]
    with pytest.raises(ValueError, match="matching anchorage"):
        build_gravity_calculation_book_v1(request, result)
