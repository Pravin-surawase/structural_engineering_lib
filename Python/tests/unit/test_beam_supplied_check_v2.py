# SPDX-License-Identifier: MIT
"""Focused contract tests for the truthful supplied-beam V2 check."""

from __future__ import annotations

import json
from copy import deepcopy
from math import pi

import pytest

from structural_lib.core.errors import InputContractError
from structural_lib.design import summarize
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


def _signed_section(
    moment_knm: float,
    layers: list[tuple[str, int, float, float, tuple[float, ...]]],
    *,
    width_mm: float = 300,
    torsion_knm: float = 0.0,
):
    """The same synthetic section checked with explicit bar coordinates."""
    return beam.check_section(
        beam.load_section(
            {
                "member_id": "B1",
                "analysis_revision": "A1",
                "current_analysis_revision": "A1",
                "reinforcement_revision": "R1",
                "source_reference": "Synthetic matched section",
                "width_mm": width_mm,
                "depth_mm": 500,
                "fck_nmm2": 25,
                "fy_nmm2": 500,
                "clear_cover_mm": 40,
                "aggregate_size_mm": 20,
                "link_diameter_mm": 8,
                "link_spacing_mm": 150,
                "link_fy_nmm2": 415,
                "bars": [
                    {
                        "bar_id": f"{face}-{layer}-{i}",
                        "face": face,
                        "layer": layer,
                        "diameter_mm": diameter,
                        "x_from_left_mm": x,
                        "y_from_top_mm": y,
                    }
                    for face, layer, diameter, y, xs in layers
                    for i, x in enumerate(xs, start=1)
                ],
                "stations": [{"station_id": "S", "x_mm": 0, "side": "CONTINUOUS"}],
                "combinations": [
                    {
                        "combination_id": "U",
                        "kind": "ULS",
                        "required_station_ids": ["S"],
                    }
                ],
                "actions": [
                    {
                        "row_id": "U:S",
                        "combination_id": "U",
                        "station_id": "S",
                        "mu_knm": moment_knm,
                        "vu_kn": 60.0,
                        "tu_knm": torsion_knm,
                    }
                ],
            }
        )
    )


def _matched_payload(diameter: float, face: str = "bottom") -> dict[str, object]:
    # The wide synthetic supports isolate the flexure comparison.
    payload = _payload()
    payload["actions"].update(mu_knm=150.0, primary_tension_face=face.upper())
    payload["section"]["effective_depth_basis"]["tension_bar_diameter_mm"] = diameter
    payload["reinforcement"]["tension"]["diameter_mm"] = diameter
    return payload


@pytest.mark.parametrize("face", ["bottom", "top"])
@pytest.mark.parametrize(
    "diameter,depth,axis,limit,status",
    [
        (20.0, 442.0, 170.0382241185, 201.5920679887, "PASS"),
        (25.0, 439.5, 257.5850928151, 200.4518413598, "FAIL"),
    ],
)
def test_supplied_and_signed_sections_share_physical_limits(
    face: str, diameter: float, depth: float, axis: float, limit: float, status: str
) -> None:
    # Targets from docs/verification/check_library_029_beam_sections_reference.py.
    result = _check(_matched_payload(diameter, face))
    physical = result.longitudinal.checks["physical_flexure"]
    bottom = face == "bottom"
    moment = 150.0 if bottom else -150.0
    inset = 500.0 - depth
    xs = tuple(inset + i * (300 - 2 * inset) / 3 for i in range(4))
    signed = _signed_section(
        moment,
        [
            (face, 1, diameter, depth if bottom else inset, xs),
            ("top" if bottom else "bottom", 1, 12, 54 if bottom else 446, (54, 246)),
        ],
    )
    section = signed.flexural_sections[face]
    assert signed.geometry.engineering == "pass"
    assert signed.shear_sections[face].engineering == "pass"
    assert signed.ultimate_status == physical["status"] == status
    assert physical["signed_moment_knm"] == moment
    assert physical["tension_face"] == face
    assert physical["minimum_steel_pass"] and physical["maximum_steel_pass"]
    assert physical["moment_pass"] is (True if status == "PASS" else None)
    if status == "FAIL":
        assert physical["capacity_knm"] is physical["utilization"] is None
    assert result.longitudinal.checks["tension_area"]["is_adequate"] is True
    assert result.shear.status == "PASS"
    assert physical["equilibrium_neutral_axis_depth_mm"] == pytest.approx(
        axis, abs=1e-8
    )
    assert physical["limiting_neutral_axis_depth_mm"] == pytest.approx(limit, abs=1e-8)
    for key in (
        "capacity_knm",
        "equilibrium_moment_knm",
        "effective_depth_mm",
        "compression_steel_depth_mm",
        "equilibrium_neutral_axis_depth_mm",
        "limiting_neutral_axis_depth_mm",
    ):
        assert physical[key] == pytest.approx(section.outputs[key], abs=1e-8)
    assert physical["utilization"] == pytest.approx(signed.rows[0].flexure_utilization)
    assert physical["capacity_result_id"] != section.result_id
    codes = {issue.code for issue in result.result_envelope.issues}
    assert ("FLEXURE.OVER_REINFORCED" in codes) == (status == "FAIL")
    assert ("BEAM_TOP_TENSION_ANCHORAGE_NOT_EVALUATED" in codes) == (not bottom)
    assert result.status == (status if bottom else "HOLD")
    assert result.result_envelope.engineering_status.value == (
        "FAIL" if status == "FAIL" else result.status
    )
    json.dumps(result.to_dict(), allow_nan=False)


def test_supplied_unequal_layers_retain_each_bar_depth() -> None:
    payload = _matched_payload(20)
    payload["section"]["effective_depth_basis"] = {"centroid_cover_mm": 82.0}
    payload["reinforcement"]["tension"].update(
        bars_per_layer=[3, 2], vertical_center_spacings_mm=[60.0]
    )
    payload["reinforcement"]["compression_or_hanger"].update(
        bars_per_layer=[3, 2], vertical_center_spacings_mm=[50.0]
    )
    result = _check(payload)
    signed = _signed_section(
        150,
        [
            ("bottom", 1, 20, 442, (58, 150, 242)),
            ("bottom", 2, 20, 382, (58, 242)),
            ("top", 1, 12, 54, (54, 150, 246)),
            ("top", 2, 12, 104, (54, 246)),
        ],
    )
    physical = result.longitudinal.checks["physical_flexure"]
    assert signed.ultimate_status == result.status == physical["status"] == "PASS"
    assert physical["effective_depth_mm"] == pytest.approx(418)
    assert physical["compression_steel_depth_mm"] == pytest.approx(74)
    assert physical["equilibrium_neutral_axis_depth_mm"] == pytest.approx(
        179.7405892161, abs=1e-8
    )
    assert physical["limiting_neutral_axis_depth_mm"] == pytest.approx(
        201.5920679887, abs=1e-8
    )
    assert physical["capacity_knm"] == pytest.approx(234.4473596771, abs=1e-8)
    assert physical["capacity_knm"] == pytest.approx(
        signed.flexural_sections["bottom"].outputs["capacity_knm"]
    )


def test_support_hold_keeps_computed_physical_failure() -> None:
    payload = _matched_payload(25)
    payload["support"] = None
    result = _check(payload)
    assert result.status == result.result_envelope.overall_status.value == "HOLD"
    assert result.result_envelope.intake_status.value == "PARTIAL"
    assert result.result_envelope.engineering_status.value == "FAIL"
    assert result.longitudinal.checks["physical_flexure"]["status"] == "FAIL"
    assert result.longitudinal.checks["start_anchorage"] is None
    view = summarize(result, current_request=result.request)
    assert view.status == "HOLD" and not view.eligible
    assert (
        view.engineering_status == "FAIL" and "physical_flexure" in view.failed_checks
    )
    assert view.open_checks and view.issues == result.result_envelope.issues
    assert {issue.code for issue in result.result_envelope.issues} == {
        "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED",
        "FLEXURE.OVER_REINFORCED",
    }


def test_torsion_is_rejected_at_supplied_intake_and_held_on_signed_row() -> None:
    payload = _matched_payload(20)
    payload["actions"]["tu_knm"] = 5.0
    with pytest.raises(InputContractError):
        beam.load_supplied_check(payload)
    signed = _signed_section(
        150,
        [
            ("bottom", 1, 20, 442, (58, 120, 180, 242)),
            ("top", 1, 12, 54, (54, 246)),
        ],
        torsion_knm=5.0,
    )
    assert signed.ultimate_status == signed.rows[0].section_status == "HOLD"
    # The ordinary M-only ratio stays visible with the unverified interaction.
    assert signed.rows[0].flexure_utilization == pytest.approx(0.735317755)
    assert "BEAM_ACTION_SCOPE_HELD" in {i.code for i in signed.result_envelope.issues}


def test_invalid_layer_depth_has_no_capacity_and_preserves_clearance_failure() -> None:
    payload = _matched_payload(20)
    payload["reinforcement"]["compression_or_hanger"].update(
        bars_per_layer=[2, 2], vertical_center_spacings_mm=[450.0]
    )
    result = _check(payload)
    physical = result.longitudinal.checks["physical_flexure"]
    assert physical["status"] == result.status == "HOLD"
    assert physical["execution"] == "rejected_input"
    assert physical["capacity_knm"] is physical["moment_pass"] is None
    assert result.result_envelope.engineering_status.value == "FAIL"
    assert {issue.code for issue in result.result_envelope.issues} == {
        "BEAM_LONGITUDINAL_GROUP_CLEARANCE_INADEQUATE",
        "INPUT.RANGE",
    }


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
    assert tension["required_mm2"] == pytest.approx(906.1987199112972, abs=1e-6)
    assert tension["provided_mm2"] == pytest.approx(bar_count * pi * 20**2 / 4)
    if bar_count == 4:
        assert result.shear.total_capacity_kn == pytest.approx(189.87612810734998)
    else:
        assert result.longitudinal.checks["physical_flexure"]["moment_pass"] is False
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
        ("E_FLEXURE_004", "reinforcement.compression_or_hanger"),
        ("FLEXURE.OVER_REINFORCED", "reinforcement"),
    ]

    payload["support"] = None
    incomplete = _check(payload)
    assert incomplete.status == "HOLD"
    assert incomplete.result_envelope.engineering_status.value == "FAIL"
    assert {issue.code for issue in incomplete.result_envelope.issues} == {
        "E_FLEXURE_004",
        "FLEXURE.OVER_REINFORCED",
        "BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED",
    }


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

    for count, area_ok, axis, status in (
        (2, False, 216.5859526012, "FAIL"),
        (3, True, 203.1437582918, "FAIL"),
        (4, True, 187.5649869473, "PASS"),
    ):
        payload = deepcopy(insufficient)
        payload["reinforcement"]["compression_or_hanger"]["bars_per_layer"] = [count]
        result = _check(payload)
        physical = result.longitudinal.checks["physical_flexure"]
        assert result.longitudinal.checks["compression_area"]["is_adequate"] is area_ok
        assert physical["equilibrium_neutral_axis_depth_mm"] == pytest.approx(
            axis, abs=1e-8
        )
        assert physical["status"] == result.longitudinal.status == status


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


@pytest.mark.parametrize(
    ("declared", "tolerance", "vu", "expected"),
    [(442, 10, 407, "FAIL"), (435, 1, 404, "FAIL"), (434, 1, 403, "PASS")],
)
def test_depth_tolerance_does_not_create_shear_resistance(
    declared, tolerance, vu, expected
):
    # Table 20, M25. Actual d = 500 - 40 - 16 - 20/2. At 435 mm
    # 404 kN would falsely pass even with only one mm of permitted difference.
    from dataclasses import replace

    payload = _payload()
    payload["section"] = {"b_mm": 300, "D_mm": 500, "d_mm": declared}
    payload["actions"]["vu_kn"] = vu
    payload["selection"]["effective_depth_tolerance_mm"] = tolerance
    payload["reinforcement"]["stirrup_diameter_mm"] = 16
    result = _check(payload)
    assert result.shear.status == result.status == expected
    assert result.effective_depth_resolution["d_mm"] == 434
    assert result.longitudinal.checks["effective_depth"]["design_mm"] == declared
    assert result.shear.provided_stirrup_capacity_kn == pytest.approx(
        0.87 * 415 * pi * 16**2 / 2 * 434 / 150000
    )
    if expected == "PASS":
        assert result.shear.total_capacity_kn == pytest.approx(3.1 * 300 * 434 / 1000)
    else:
        assert result.shear.issues[0]["code"] == "BEAM_SECTION_SHEAR_CAPACITY_EXCEEDED"
    payload["section"]["d_mm"] = 434
    assert (
        result.longitudinal.ast_required_mm2
        == _check(payload).longitudinal.ast_required_mm2
    )
    envelope = result.result_envelope
    old = replace(
        result,
        result_envelope=replace(
            envelope,
            result_identity=replace(
                envelope.result_identity,
                calculation_identity="is456-supplied-rectangular-beam-check/v2-physical-flexure-1",
            ),
        ),
    )
    assert summarize(old, current_request=result.request).status == "STALE"


@pytest.mark.parametrize(
    "gap,passed", [(19.99999, False), (20, True), (20.00001, True)]
)
def test_vertical_pitch_and_physical_section_use_the_same_limit(gap, passed):
    # Cl 26.3.2(c). Two Ø20 bars per row. The aggregate governs horizontally only.
    pitch = 20 + gap
    q = _payload()
    q["section"] = {"b_mm": 300.0, "D_mm": 500.0, "d_mm": 442 - pitch / 2}
    q["reinforcement"]["tension"].update(
        bars_per_layer=[2, 2], vertical_center_spacings_mm=[pitch]
    )
    result = _check(q)
    spacing = result.longitudinal.checks["tension_spacing"]
    assert spacing["horizontal"][0]["minimum_clear_spacing_mm"] == 25
    assert spacing["vertical"][0]["minimum_clear_spacing_mm"] == 20
    assert spacing["vertical"][0]["is_adequate"] is passed
    signed = _signed_section(
        100,
        [
            ("bottom", 1, 20, 442, (58, 242)),
            ("bottom", 2, 20, 442 - pitch, (58, 242)),
            ("top", 1, 12, 54, (54, 246)),
        ],
    )
    assert signed.ultimate_status == result.status == ("PASS" if passed else "FAIL")
    if gap == 20:
        section = signed.flexural_sections["bottom"].outputs
        assert section["extreme_tension_depth_mm"] == 442
        assert section["effective_depth_mm"] == pytest.approx(422)
        assert section["capacity_knm"] == pytest.approx(193.0661635582, abs=1e-8)
        assert result.shear.total_capacity_kn == pytest.approx(182.8765674563, abs=1e-8)


@pytest.mark.parametrize("face", ["bottom", "top"])
def test_mixed_diameter_interchanged_faces_keep_extreme_and_area_centroid_separate(
    face,
):
    bottom = face == "bottom"
    rows = [
        (face, 1, 20, 442 if bottom else 58, (58, 150, 242)),
        (face, 2, 16, 404 if bottom else 96, (58, 242)),
        ("top" if bottom else "bottom", 1, 12, 54 if bottom else 446, (54, 246)),
    ]
    result = _signed_section(50 if bottom else -50, rows[::-1])
    assert result.ultimate_status == "PASS"
    s = result.flexural_sections[face].outputs
    d = (3 * 20**2 * 442 + 2 * 16**2 * 404) / (3 * 20**2 + 2 * 16**2)
    assert s["effective_depth_mm"] == pytest.approx(d)
    assert s["extreme_tension_depth_mm"] == 442
    assert s["maximum_tension_strain"] == pytest.approx(0.0049120343008, abs=1e-10)
    assert s["capacity_knm"] == pytest.approx(208.6454363092, abs=1e-8)
    assert result.shear_sections[face].outputs["provided_capacity_kn"] == pytest.approx(
        188.1510358484, abs=1e-8
    )


@pytest.mark.parametrize(
    "width,aggregate,passed",
    [(207.9999, 10, False), (208, 10, True), (208.0001, 10, True), (208, 20, False)],
)
def test_supplied_horizontal_spacing_uses_declared_aggregate(width, aggregate, passed):
    q = _matched_payload(16)
    q["section"]["b_mm"] = width
    q["selection"]["nominal_max_aggregate_size_mm"] = aggregate
    q["actions"]["mu_knm"] = 50.0
    assert _check(q).status == ("PASS" if passed else "FAIL")


def test_count_layout_reports_smallest_pitch_on_the_shared_axes():
    q = _matched_payload(16)
    q["section"]["effective_depth_basis"] = {"centroid_cover_mm": 56 + 3 * 40 / 7}
    q["reinforcement"]["tension"].update(
        bars_per_layer=[4, 3], vertical_center_spacings_mm=[40.0]
    )
    rows = _check(q).longitudinal.checks["tension_spacing"]["horizontal"]
    # A 3-bar row on the 4-bar grid has gaps of one and two intervals.
    assert [v["center_spacing_mm"] for v in rows] == pytest.approx([188 / 3] * 2)


def test_actual_link_pitch_must_fit_even_after_typed_edit():
    req = beam.load_supplied_check(_payload())
    changed = req.model_copy(
        update={
            "reinforcement": req.reinforcement.model_copy(
                update={"stirrup_spacing_mm": 7.99}
            )
        }
    )
    with pytest.raises(InputContractError, match="pitch"):
        beam.check_supplied(changed)


@pytest.mark.parametrize("depth,expected", [(750, "PASS"), (750.001, "HOLD")])
def test_side_face_inventory_boundary_preserves_independent_failures(depth, expected):
    p = _payload()
    p["section"]["D_mm"] = depth
    result = _check(p)
    assert result.status == expected
    if expected == "HOLD":
        assert "BEAM.SIDE_FACE_REINFORCEMENT_HELD" in {
            i.code for i in result.result_envelope.issues
        }
        p["actions"]["vu_kn"] = 1500
        failed = _check(p)
        assert failed.shear.status == "FAIL"
        assert summarize(failed).engineering_status == "FAIL"
        assert not summarize(failed).eligible


def test_check_snapshot_rejects_overwritten_strength_and_detaches_exports():
    result = _check()
    result.to_dict()["longitudinal"]["checks"]["physical_flexure"]["capacity_knm"] = 0
    assert summarize(result).eligible
    result.longitudinal.checks["physical_flexure"]["capacity_knm"] = 0
    assert summarize(result).status == "STALE"
    with pytest.raises(InputContractError):
        result.to_dict()


@pytest.mark.parametrize(
    "width,depth,fck,fy,moment,other,axis,resistance",
    [
        (230, 400, 20, 415, 89.403810048, 20, 79.5580264567, 89.8341394464),
        (250, 500, 25, 500, 135.276156, 12, 118.0468747931, 141.0164215542),
    ],
)
def test_supplied_pair_can_outperform_the_sizing_seed(
    width, depth, fck, fy, moment, other, axis, resistance
):
    # F13 independent force balance including opposite steel and displaced concrete.
    payload = _payload()
    payload["section"] = {"b_mm": width, "D_mm": depth, "d_mm": depth - 48}
    payload["materials"].update(fck_nmm2=fck, fy_nmm2=fy)
    payload["reinforcement"].update(
        clear_cover_mm=32,
        tension={"diameter_mm": 16, "bars_per_layer": [4]},
        compression_or_hanger={"diameter_mm": other, "bars_per_layer": [2]},
    )
    for demand, expected in ((moment, "PASS"), (resistance + 0.0001, "FAIL")):
        payload["actions"].update(mu_knm=demand, vu_kn=10)
        result = _check(payload)
        checks = result.longitudinal.checks
        assert checks["area_basis"] == "SIZING_REFERENCE"
        assert not checks["tension_area"]["meets_reference"]
        physical = checks["physical_flexure"]
        assert physical["equilibrium_neutral_axis_depth_mm"] == pytest.approx(
            axis, abs=1e-7
        )
        assert physical["capacity_knm"] == pytest.approx(resistance, abs=1e-7)
        assert physical["status"] == result.status == expected
        assert result.result_envelope.engineering_status.value == expected
