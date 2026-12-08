# SPDX-License-Identifier: MIT
"""Focused contract tests for the truthful supplied-beam V2 check."""

from __future__ import annotations

from copy import deepcopy
from math import pi

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.design.is456 import beam


def _payload() -> dict[str, object]:
    return {
        "schema_version": "beam-supplied-check/v2",
        "correlation_id": "REQ-B1-ULS-1",
        "identity": {"member_id": "B1", "story": "L1", "case_id": "ULS-1"},
        "section": {
            "b_mm": 300.0,
            "D_mm": 500.0,
            "effective_depth_basis": {
                "clear_cover_mm": 40.0,
                "stirrup_diameter_mm": 8.0,
                "tension_bar_diameter_mm": 20.0,
            },
        },
        "materials": {
            "fck_nmm2": 25.0,
            "fy_nmm2": 500.0,
            "fy_transverse_nmm2": 415.0,
        },
        "actions": {
            "mu_knm": 100.0,
            "vu_kn": 60.0,
            "primary_tension_face": "BOTTOM",
        },
        "reinforcement": {
            "clear_cover_mm": 40.0,
            "tension": {
                "diameter_mm": 20.0,
                "bars_per_layer": [4],
            },
            "compression_or_hanger": {
                "diameter_mm": 12.0,
                "bars_per_layer": [2],
            },
            "stirrup_diameter_mm": 8.0,
            "stirrup_legs": 2,
            "stirrup_spacing_mm": 150.0,
            "bar_type": "deformed",
            "has_standard_bend_at_start": True,
            "has_standard_bend_at_end": True,
            "source_reference": "Reviewed schedule B1-R1",
        },
        "selection": {
            "permitted_diameters_mm": [12.0, 16.0, 20.0, 25.0],
            "maximum_layers": 2,
            "maximum_bars_per_layer": 8,
            "nominal_max_aggregate_size_mm": 20.0,
            "effective_depth_tolerance_mm": 1.0,
            "objective": "min_area",
            "source_reference": "Reviewed project bar catalogue P1",
        },
        "support": {
            "start_width_mm": 5000.0,
            "end_width_mm": 5000.0,
            "source_reference": "Reviewed supports C1 and C2",
        },
        "source_provenance": "Reviewed supplied reinforcement schedule",
    }


def _check(payload: dict[str, object] | None = None):
    request = beam.load_supplied_check(payload or _payload())
    return beam.check_supplied(request)


def test_supplied_request_json_preserves_physical_bar_arrays() -> None:
    request = beam.load_supplied_check(_payload())
    restored = beam.load_supplied_check_json(request.model_dump_json())
    assert restored == request


def test_complete_depth_basis_500_40_8_20_resolves_to_442_mm() -> None:
    result = _check()

    assert result.effective_depth_resolution["source"] == "DERIVED"
    assert result.effective_depth_resolution["d_mm"] == pytest.approx(442.0)
    assert result.longitudinal.checks["effective_depth"]["is_adequate"] is True
    assert result.correlation_id == "REQ-B1-ULS-1"
    assert result.result_envelope.result_identity is not None


def test_omitting_explicit_depth_and_complete_basis_fails_before_calculation() -> None:
    payload = _payload()
    section = payload["section"]
    assert isinstance(section, dict)
    section.pop("effective_depth_basis")

    with pytest.raises(InputContractError) as exc_info:
        beam.load_supplied_check(payload)

    assert any(
        "effective_depth_basis" in issue.message for issue in exc_info.value.issues
    )


def test_support_omission_returns_typed_hold_without_mapping_to_pass() -> None:
    payload = _payload()
    payload["support"] = None

    result = _check(payload)

    assert result.status == "HOLD"
    assert result.result_envelope.engineering_status.value == "HOLD"
    assert result.result_envelope.overall_status.value == "HOLD"
    assert any(
        issue["code"] == "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED"
        for issue in result.longitudinal.issues
    )


@pytest.mark.parametrize(("bar_count", "status"), [(4, "PASS"), (2, "FAIL")])
def test_rectangular_supplied_tension_against_independent_demand(
    bar_count: int, status: str
) -> None:
    payload = _payload()
    actions, reinforcement = payload["actions"], payload["reinforcement"]
    assert isinstance(actions, dict) and isinstance(reinforcement, dict)
    actions["mu_knm"] = 150.0
    reinforcement["tension"]["bars_per_layer"] = [bar_count]
    result = _check(payload)

    assert result.status == status
    tension = result.longitudinal.checks["tension_area"]
    assert isinstance(tension, dict)
    assert tension["required_mm2"] == pytest.approx(905.7458469878034, abs=1e-6)
    assert tension["provided_mm2"] == pytest.approx(bar_count * pi * 20**2 / 4)
    if bar_count == 4:
        assert result.shear.total_capacity_kn == pytest.approx(189.87612810734998)
    else:
        assert any(
            issue.code == "BEAM_TENSION_REINFORCEMENT_AREA_INSUFFICIENT"
            for issue in result.result_envelope.issues
        )


def test_top_tension_holds_support_anchorage_and_retains_section_evidence() -> None:
    payload = _payload()
    actions = payload["actions"]
    assert isinstance(actions, dict)
    actions["primary_tension_face"] = "TOP"
    result = _check(payload)

    assert result.status == "HOLD"
    tension = result.longitudinal.checks["tension_area"]
    assert isinstance(tension, dict) and tension["is_adequate"] is True
    assert result.longitudinal.checks["start_anchorage"] is None
    assert result.longitudinal.checks["end_anchorage"] is None
    assert [(issue.code, issue.path) for issue in result.result_envelope.issues] == [
        ("BEAM_TOP_TENSION_ANCHORAGE_NOT_EVALUATED", "actions.primary_tension_face")
    ]


def test_unavailable_steel_demand_reports_known_flexural_failure() -> None:
    payload = _payload()
    actions, reinforcement = payload["actions"], payload["reinforcement"]
    assert isinstance(actions, dict) and isinstance(reinforcement, dict)
    actions["mu_knm"] = 220.0
    reinforcement["compression_or_hanger"].update(
        bars_per_layer=[2, 2], vertical_center_spacings_mm=[334.0]
    )
    result = _check(payload)

    assert result.status == "FAIL"
    assert result.d_dash_used_mm == 221.0
    assert result.longitudinal.checks["flexural_demand_evaluated"] is False
    assert result.longitudinal.recommended_tension is None
    assert result.shear.status == "PASS"
    assert [(issue.code, issue.path) for issue in result.result_envelope.issues] == [
        ("E_FLEXURE_004", "reinforcement.compression_or_hanger")
    ]


def test_supplied_stirrup_spacing_changes_the_shear_result() -> None:
    close = _payload()
    close_actions = close["actions"]
    assert isinstance(close_actions, dict)
    close_actions["vu_kn"] = 200.0
    close_reinforcement = close["reinforcement"]
    assert isinstance(close_reinforcement, dict)
    close_reinforcement["stirrup_spacing_mm"] = 75.0

    wide = deepcopy(close)
    wide_reinforcement = wide["reinforcement"]
    assert isinstance(wide_reinforcement, dict)
    wide_reinforcement["stirrup_spacing_mm"] = 300.0

    close_result = _check(close)
    wide_result = _check(wide)

    assert close_result.shear.status == "PASS"
    assert wide_result.shear.status == "FAIL"
    assert close_result.shear.provided_stirrup_capacity_kn > (
        wide_result.shear.provided_stirrup_capacity_kn
    )
    assert any(
        issue["code"] == "BEAM_STIRRUP_SPACING_INADEQUATE"
        for issue in wide_result.shear.issues
    )


def test_supplied_link_capacity_is_capped_by_the_concrete_section() -> None:
    payload = _payload()
    reinforcement, section = payload["reinforcement"], payload["section"]
    assert isinstance(reinforcement, dict) and isinstance(section, dict)
    reinforcement.update(
        stirrup_legs=4, stirrup_diameter_mm=16.0, stirrup_spacing_mm=75.0
    )
    section["effective_depth_basis"]["stirrup_diameter_mm"] = 16.0
    result = _check(payload)

    assert result.status == "PASS"
    cap_kn = 3.1 * 300.0 * 434.0 / 1000.0
    assert result.shear.provided_stirrup_capacity_kn > cap_kn
    assert result.shear.total_capacity_kn == pytest.approx(cap_kn)
    assert result.shear.utilization == pytest.approx(60.0 / cap_kn)


@pytest.mark.parametrize(
    ("outside_table", "issue_code", "path"),
    [
        (False, "BEAM_SECTION_SHEAR_CAPACITY_EXCEEDED", "actions.vu_kn"),
        (True, "E_SHEAR_006", "reinforcement.tension"),
    ],
)
def test_unavailable_shear_does_not_report_a_link_verdict(
    outside_table: bool, issue_code: str, path: str
) -> None:
    payload = _payload()
    reinforcement, actions = payload["reinforcement"], payload["actions"]
    assert isinstance(reinforcement, dict) and isinstance(actions, dict)
    if outside_table:
        reinforcement["tension"]["bars_per_layer"] = [8]
        reinforcement["tension"]["diameter_mm"] = 32.0
        section = payload["section"]
        assert isinstance(section, dict)
        section["effective_depth_basis"]["tension_bar_diameter_mm"] = 32.0
        payload["selection"]["permitted_diameters_mm"] = [12.0, 20.0, 25.0, 32.0]
    else:
        actions["vu_kn"] = 450.0
    result = _check(payload)

    assert result.shear.status == "FAIL"
    assert result.shear.total_capacity_kn is None
    assert result.shear.required_vus_kn is None
    assert result.shear.spacing_is_adequate is None
    assert result.shear.capacity_is_adequate is None
    assert [(issue["code"], issue["path"]) for issue in result.shear.issues] == [
        (issue_code, path)
    ]


def test_excessive_supplied_compression_area_changes_canonical_verdict() -> None:
    payload = _payload()
    payload["section"]["b_mm"] = 500.0
    payload["reinforcement"]["compression_or_hanger"] = {
        "diameter_mm": 40.0,
        "bars_per_layer": [4, 4],
        "vertical_center_spacings_mm": [80.0],
    }
    payload["selection"]["permitted_diameters_mm"] = [12.0, 16.0, 20.0, 25.0, 40.0]

    result = _check(payload)

    assert result.status == "FAIL"
    assert result.shear.status == "PASS"
    assert result.result_envelope.engineering_status.value == "FAIL"
    assert result.result_envelope.overall_status.value == "FAIL"
    assert result.longitudinal.checks["compression_area"]["maximum_mm2"] == 10000.0
    assert any(
        issue.code == "BEAM_COMPRESSION_REINFORCEMENT_AREA_EXCESSIVE"
        for issue in result.result_envelope.issues
    )


def test_zero_shear_reaches_the_same_conservative_anchorage_check() -> None:
    payload = _payload()
    payload["actions"]["vu_kn"] = 0.0
    result = _check(payload)
    assert result.status == "PASS"
    assert result.longitudinal.checks["start_anchorage"]["ld_required_mm"] > 0


def test_transverse_grade_owns_minimum_shear_reinforcement_spacing() -> None:
    low_grade = _payload()
    materials = low_grade["materials"]
    reinforcement = low_grade["reinforcement"]
    assert isinstance(materials, dict)
    assert isinstance(reinforcement, dict)
    materials["fy_transverse_nmm2"] = 250.0
    reinforcement["stirrup_spacing_mm"] = 250.0

    result = _check(low_grade)

    assert result.shear.status == "FAIL"
    assert result.shear.maximum_permitted_spacing_mm == pytest.approx(
        0.87 * 250 * (pi * 8**2 / 2) / (0.4 * 300)
    )
    assert result.shear.spacing_is_adequate is False
    assert any(
        issue["code"] == "BEAM_STIRRUP_SPACING_INADEQUATE"
        for issue in result.shear.issues
    )


@pytest.mark.parametrize(
    "pitch,status", ((175, "PASS"), (190, "PASS"), (192, "PASS"), (193, "FAIL"))
)
def test_supplied_pitch_uses_exact_geometric_limit(pitch, status):
    payload = _payload()
    payload["section"] = {
        "b_mm": 250.0,
        "D_mm": 300.0,
        "effective_depth_basis": {
            "clear_cover_mm": 30.0,
            "stirrup_diameter_mm": 8.0,
            "tension_bar_diameter_mm": 12.0,
        },
    }
    payload["actions"].update(mu_knm=40.0, vu_kn=58.15)
    payload["materials"].update(fck_nmm2=20.0, fy_nmm2=415.0)
    payload["reinforcement"].update(
        clear_cover_mm=30.0,
        tension={"diameter_mm": 12.0, "bars_per_layer": [4]},
        stirrup_spacing_mm=float(pitch),
    )
    result = _check(payload)
    assert result.shear.status == status
    assert result.shear.maximum_permitted_spacing_mm == pytest.approx(192.0)


@pytest.mark.parametrize("offset,status", ((-0.5, "PASS"), (0.5, "FAIL")))
def test_supplied_pitch_can_be_governed_by_shear_transfer(offset, status):
    payload = _payload()
    depth = 442.0
    tension_percentage = 100 * (4 * pi * 20**2 / 4) / (300 * depth)
    # M25 Table 19 interpolation between 0.75% and 1.0% steel.
    concrete_stress = 0.57 + (tension_percentage - 0.75) / 0.25 * (0.64 - 0.57)
    demand = 230.0
    concrete_kn = concrete_stress * 300 * depth / 1000
    exact_pitch = (
        0.87 * 415 * (2 * pi * 8**2 / 4) * depth / (1000 * (demand - concrete_kn))
    )

    payload["actions"]["vu_kn"] = demand
    payload["reinforcement"]["stirrup_spacing_mm"] = exact_pitch + offset
    result = _check(payload)
    assert result.shear.maximum_permitted_spacing_mm == pytest.approx(exact_pitch)
    assert result.shear.status == status


def test_supplied_compression_steel_changes_the_flexural_result() -> None:
    insufficient = _payload()
    actions = insufficient["actions"]
    reinforcement = insufficient["reinforcement"]
    assert isinstance(actions, dict)
    assert isinstance(reinforcement, dict)
    actions["mu_knm"] = 240.0
    tension = reinforcement["tension"]
    assert isinstance(tension, dict)
    tension["bars_per_layer"] = [5]

    sufficient = deepcopy(insufficient)
    sufficient_reinforcement = sufficient["reinforcement"]
    assert isinstance(sufficient_reinforcement, dict)
    compression = sufficient_reinforcement["compression_or_hanger"]
    assert isinstance(compression, dict)
    compression["bars_per_layer"] = [3]

    insufficient_result = _check(insufficient)
    sufficient_result = _check(sufficient)

    assert insufficient_result.longitudinal.status == "FAIL"
    assert sufficient_result.longitudinal.status == "PASS"
    assert (
        insufficient_result.longitudinal.checks["compression_area"]["is_adequate"]
        is False
    )
    assert (
        sufficient_result.longitudinal.checks["compression_area"]["is_adequate"] is True
    )


def test_incompatible_legacy_flat_payload_is_rejected_explicitly() -> None:
    with pytest.raises(InputContractError):
        beam.load_supplied_check(
            {
                "width": 300,
                "depth": 500,
                "moment": 100,
                "shear": 60,
                "ast_provided": 1256,
                "asc_provided": 0,
                "stirrup_area": 100.5,
                "stirrup_spacing": 150,
                "fck": 25,
                "fy": 500,
                "clear_cover": 40,
                "effective_depth": 442,
            }
        )


def test_check_supplied_rejects_non_v2_request_at_public_facade() -> None:
    with pytest.raises(InputContractError) as exc_info:
        beam.check_supplied({"schema_version": "beam-supplied-check/v2"})  # type: ignore[arg-type]

    assert exc_info.value.issues[0].code == "INPUT_TYPE_INVALID"
    assert exc_info.value.issues[0].path == "request"
