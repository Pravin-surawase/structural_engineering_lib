"""Public-contract proof for the composed simply supported deep-beam workflow."""

from __future__ import annotations

import dataclasses
import json
import math
from itertools import product

import pytest

import structural_lib
from structural_lib.codes.is456.deep_beam import (
    DeepBeamCheckStatus,
    DeepBeamContractError,
)
from structural_lib.services import api as services_api


def _benchmark_request(
    **overrides: object,
) -> services_api.SimplySupportedDeepBeamDesignInput:
    values: dict[str, object] = {
        "case_id": "INDIA-2-DEEP-HAND-01",
        "centre_to_centre_span_mm": 3000.0,
        "clear_span_mm": 2800.0,
        "overall_depth_mm": 2000.0,
        "beam_width_mm": 300.0,
        "concrete_grade_nmm2": 30.0,
        "steel_grade_nmm2": 500.0,
        "factored_positive_moment_knm": 900.0,
        "main_bar_count": 4,
        "main_bar_diameter_mm": 22.0,
        "furthest_main_bar_from_tension_face_mm": 250.0,
        "main_bars_continuous_between_supports": True,
        "main_bars_bundled": False,
        "main_bar_splices_present": False,
        "left_support_embedment_mm": 850.0,
        "right_support_embedment_mm": 850.0,
        "face_grid_count": 2,
        "vertical_side_bar_diameter_mm": 10.0,
        "vertical_side_bar_spacing_mm": 300.0,
        "horizontal_side_bar_diameter_mm": 10.0,
        "horizontal_side_bar_spacing_mm": 250.0,
        "geometry_basis_reference": "INDIA-2-DEEP-HAND-01-GEOMETRY",
        "bearing_nodal_zone_reference": "INDIA-2-DEEP-HAND-01-BEARING",
        "action_basis_reference": "INDIA-2-DEEP-HAND-01-ACTIONS",
        "reinforcement_basis_reference": "INDIA-2-DEEP-HAND-01-REINFORCEMENT",
        "support_type": "simply_supported",
        "solid_rectangular_section": True,
        "openings_present": False,
        "dapped_ends_present": False,
        "top_loaded": True,
        "hanging_action_required": False,
        "bearing_nodal_zone_verified": True,
    }
    values.update(overrides)
    return services_api.SimplySupportedDeepBeamDesignInput(**values)  # type: ignore[arg-type]


def test_deep_beam_has_one_canonical_public_function_and_types() -> None:
    assert (
        structural_lib.design_simply_supported_deep_beam_is456
        is services_api.design_simply_supported_deep_beam_is456
    )
    for name in (
        "design_simply_supported_deep_beam_is456",
        "SimplySupportedDeepBeamDesignInput",
        "SimplySupportedDeepBeamDesignProvenance",
        "SimplySupportedDeepBeamDesignResult",
    ):
        assert name in services_api.__all__
        assert name in structural_lib.__all__


def test_public_composition_matches_frozen_benchmark_and_is_serializable() -> None:
    result = structural_lib.design_simply_supported_deep_beam_is456(
        _benchmark_request()
    )

    assert result.status is DeepBeamCheckStatus.HOLD
    assert result.reinforcement.geometry.effective_span_mm == pytest.approx(3000.0)
    assert result.reinforcement.geometry.lever_arm_mm == pytest.approx(1400.0)
    assert result.reinforcement.positive_tie.required_area_mm2 == pytest.approx(
        1478.571428571, abs=1e-6
    )
    assert result.reinforcement.positive_tie.provided_area_mm2 == pytest.approx(
        1520.53084433746, abs=1e-6
    )
    assert result.reinforcement.anchorage.required_embedment_mm == pytest.approx(797.5)
    assert result.reinforcement.vertical_side_face.provided_area_mm2_per_m == (
        pytest.approx(523.598775598299, abs=1e-6)
    )
    assert result.reinforcement.horizontal_side_face.provided_area_mm2_per_m == (
        pytest.approx(628.318530717959, abs=1e-6)
    )
    assert result.shear_deemed_satisfied_within_clause_29_scope is False
    assert result.qualified_review_required is True
    assert result.complete_engineering_design_approved is False
    json.dumps(dataclasses.asdict(result))


def test_public_workflow_preserves_all_provenance_and_boundaries() -> None:
    result = structural_lib.design_simply_supported_deep_beam_is456(
        _benchmark_request()
    )

    assert result.provenance.workflow == "design_simply_supported_deep_beam_is456"
    assert result.provenance.benchmark_id == "INDIA-2-DEEP-HAND-01"
    assert result.provenance.action_generation_status.startswith("not_generated")
    assert result.provenance.bearing_nodal_zone_status.endswith("not_calculated")
    assert result.provenance.clause_refs == (
        "29",
        "29.1",
        "29.2",
        "29.3",
        "29.3.1",
        "29.3.4",
        "26.2.1",
        "26.2.1.1",
        "26.3.2",
        "26.4",
        "26.5.1.1",
        "36.4.2.1",
        "32.5",
        "32.5.1",
        "32.5.2",
    )
    assert "IS456-2000-A6" in result.provenance.source_refs
    assert "IS456-AMD3-DEEP-SIDEFACE" in result.provenance.source_refs
    assert "IS456-PUBLIC-DISTRIBUTION-001" in result.provenance.source_refs
    assert "NPTEL-RCD-DEEP-W7" in result.provenance.source_refs
    assert "simply supported" in result.supported_case
    assert any("bearing" in item for item in result.held_cases)
    assert any("strut-and-tie" in item for item in result.held_cases)
    assert any("IS 13920" in item for item in result.held_cases)


def test_valid_inadequate_inputs_return_composed_fail() -> None:
    tie_fail = structural_lib.design_simply_supported_deep_beam_is456(
        _benchmark_request(main_bar_count=3)
    )
    anchorage_fail = structural_lib.design_simply_supported_deep_beam_is456(
        _benchmark_request(left_support_embedment_mm=700.0)
    )

    assert tie_fail.reinforcement.positive_tie.status is DeepBeamCheckStatus.FAIL
    assert tie_fail.status is DeepBeamCheckStatus.FAIL
    assert tie_fail.shear_deemed_satisfied_within_clause_29_scope is False
    assert anchorage_fail.reinforcement.anchorage.status is DeepBeamCheckStatus.FAIL
    assert anchorage_fail.status is DeepBeamCheckStatus.FAIL


def test_invalid_public_contract_fails_closed() -> None:
    with pytest.raises(DeepBeamContractError, match="DesignInput"):
        services_api.design_simply_supported_deep_beam_is456(object())  # type: ignore[arg-type]
    with pytest.raises(DeepBeamContractError, match="case_id"):
        services_api.design_simply_supported_deep_beam_is456(
            _benchmark_request(case_id=" ")
        )
    with pytest.raises(DeepBeamContractError, match="support_type"):
        services_api.design_simply_supported_deep_beam_is456(
            _benchmark_request(support_type="continuous")
        )
    with pytest.raises(DeepBeamContractError, match="openings_present"):
        services_api.design_simply_supported_deep_beam_is456(
            _benchmark_request(openings_present=True)
        )
    with pytest.raises(DeepBeamContractError, match="bearing_nodal_zone_verified"):
        services_api.design_simply_supported_deep_beam_is456(
            _benchmark_request(bearing_nodal_zone_verified=False)
        )


def test_deep_beam_capability_and_semantic_contract_are_exact() -> None:
    capability = next(
        item
        for item in services_api.get_supported_is456_capabilities()
        if item.element == "deep_beam"
    )
    assert capability.public_workflows == ("design_simply_supported_deep_beam_is456",)
    assert "simply supported" in capability.supported_case
    assert any("bearing" in item for item in capability.held_cases)
    assert any("strut-and-tie" in item for item in capability.held_cases)
    assert capability.qualified_review_required is True

    contract = services_api.get_supported_is456_semantic_contract()
    workflow = next(
        item
        for item in contract.workflows
        if item.workflow == "design_simply_supported_deep_beam_is456"
    )
    field_names = {field.canonical_name for field in workflow.fields}
    assert {
        "request.factored_positive_moment_knm",
        "request.tie_layout",
        "request.bearing_nodal_zone_verified",
        "reinforcement.geometry",
        "reinforcement.positive_tie",
        "reinforcement.anchorage",
        "reinforcement.status",
        "complete_engineering_design_approved",
    }.issubset(field_names)
    assert workflow.statuses[0].canonical_name == "status"
    assert any("professional" in item for item in workflow.statuses[0].limitations)


def _layout(**changes: object) -> dict[str, object]:
    return {
        "bar_centres_mm": [[85, 60], [215, 60], [85, 250], [215, 250]],
        "nominal_cover_mm": 25,
        "maximum_aggregate_size_mm": 20,
        "left_support_width_mm": 200,
        "right_support_width_mm": 200,
        "left_end_distance_mm": 900,
        "right_end_distance_mm": 900,
        **changes,
    }


def test_db01_original_grid_and_separate_drawings() -> None:
    """Reconstruct the archived grid and its zero-cover impossibility witness."""
    run = structural_lib.design_simply_supported_deep_beam_is456
    old_pass = flagged = held = placed = total = 0
    for b, d, n, h in product(
        (225, 250, 300, 350),
        (20, 22, 25, 28, 32),
        range(4, 15),
        (30, 35, 40, 45, 50, 55, 60, 75, 100, 250),
    ):
        total += 1
        key = (b, d, n, h)
        request = _benchmark_request(
            beam_width_mm=b,
            main_bar_diameter_mm=d,
            main_bar_count=n,
            furthest_main_bar_from_tension_face_mm=h,
            left_support_embedment_mm=1600,
            right_support_embedment_mm=1600,
            horizontal_side_bar_spacing_mm=200,
        )
        original = run(request)
        area = n * math.pi * (d / 2) ** 2
        old_pass += area * 435 * 1400 >= 900e6
        # Sorted adjacent centres must each be at least this far apart
        # horizontally, even with no cover, grid or clear gap.
        dx2 = max(0, d * d - (h - d / 2) ** 2)
        if area > b * (h + d / 2) or (n - 1) ** 2 * dx2 > (b - d) ** 2:
            assert area * 435 * 1400 >= 900e6
            assert original.reinforcement.placement.status.value == "FAIL", key
            flagged += 1
        # Count positions in half-mm units from the bottom corner,
        # using diameter cover and ignoring side steel and aggregate.
        width = len(range(3 * d, 2 * b - 3 * d + 1, 4 * d))
        heights = len(range(3 * d, 2 * h + 1, 4 * d))
        assert (
            original.reinforcement.placement.maximum_aligned_bar_count
            == width * heights
        ), key
        enough = area * 500 * 1400 >= 1.15 * 900e6
        pending = enough and width * heights >= n
        assert original.status.value == ("HOLD" if pending else "FAIL"), key
        assert not original.shear_deemed_satisfied_within_clause_29_scope
        held += pending

        # New synthetic end blocks and layouts only. Fit as many as
        # possible across, keeping the failed trials and the original h.
        cover = max(d, 25)
        pitch = d + max(d, 25)
        margin = cover + 20 + max(d, 25) + d / 2
        cols = max(1, min(n, 1 + math.floor((b - 2 * margin) / pitch)))
        rows = math.ceil(n / cols)
        low = h / 2 if h <= cover + d / 2 else cover + d / 2
        step = 0 if rows == 1 else min(2 * d, math.floor((h - low) / (rows - 1)))
        points = [
            [b / 2 + ((j % cols) - (cols - 1) / 2) * pitch, h - j // cols * step]
            for j in range(n)
        ]
        layout = _layout(
            bar_centres_mm=points,
            nominal_cover_mm=cover,
            left_end_distance_mm=1650,
            right_end_distance_mm=1650,
        )
        drawn = run(dataclasses.replace(request, tie_layout=layout))
        # Independent width and height budgets for this rectangular array.
        fits = (
            cols * d + (cols - 1) * max(25, d) + 2 * (cover + 20 + max(25, d)) <= b
            and h >= cover + d / 2 + (rows - 1) * 2 * d
        )
        assert drawn.status.value == ("PASS" if fits and enough else "FAIL"), key
        assert drawn.shear_deemed_satisfied_within_clause_29_scope == (
            fits and enough
        ), key
        placed += fits and enough
    assert (total, old_pass, flagged, held, placed) == (2200, 2160, 61, 548, 236)


def test_support_datum_and_tie_equilibrium() -> None:
    run = structural_lib.design_simply_supported_deep_beam_is456
    with pytest.raises(DeepBeamContractError, match="less than 2"):
        run(
            _benchmark_request(
                centre_to_centre_span_mm=4000, clear_span_mm=2600, overall_depth_mm=1495
            )
        )
    with pytest.raises(DeepBeamContractError, match="support widths"):
        run(_benchmark_request(tie_layout=_layout(left_support_width_mm=201)))
    # P = 1200 kN at 0.75 m and 100 kN/m over 3 m. Cut either side of P.
    left, right = 1050, 450
    moment = left * 0.75 - 100 * 0.75**2 / 2
    assert moment == right * 2.25 - 100 * 2.25**2 / 2
    result = run(
        _benchmark_request(
            factored_positive_moment_knm=moment,
            tie_layout=_layout(left_support_width_mm=100, right_support_width_mm=300),
        )
    )
    assert result.status.value == "PASS"
    tie = result.reinforcement.positive_tie
    assert tie.required_force_kn * 1.4 == pytest.approx(moment, abs=1e-9)
    assert tie.effective_depth_mm == 1845
    assert tie.moment_resistance_knm == pytest.approx(925.54051394, abs=1e-7)
    rounded = run(
        _benchmark_request(factored_positive_moment_knm=925.8, tie_layout=_layout())
    )
    assert (
        rounded.reinforcement.positive_tie.hand_required_area_mm2
        < tie.provided_area_mm2
    )
    assert rounded.reinforcement.positive_tie.force_status.value == "FAIL"
    assert rounded.status.value == "FAIL"
    for patch in (
        {
            "overall_depth_mm": 4000,
            "factored_positive_moment_knm": 200,
            "tie_layout": _layout(),
        },
        {"main_bar_count": 80},
    ):
        assert (
            run(_benchmark_request(**patch)).reinforcement.positive_tie.status.value
            == "FAIL"
        )


@pytest.mark.parametrize("end", ["left", "right"])
def test_physical_end_fit_and_development_are_independent(end: str) -> None:
    run = structural_lib.design_simply_supported_deep_beam_is456
    for length, distance, expected in (
        (math.nextafter(797.5, 0), 900, "FAIL"),
        (797.5, 900, "PASS"),
        (850, 874.999, "FAIL"),
        (850, 875, "PASS"),
    ):
        request = _benchmark_request(
            tie_layout=_layout(**{end + "_end_distance_mm": distance}),
            **{end + "_support_embedment_mm": length},
        )
        result = run(request)
        assert result.status.value == expected
        assert (
            getattr(result.reinforcement.anchorage, end + "_status").value == expected
        )


def test_individual_bar_clearances_and_alignment() -> None:
    run = structural_lib.design_simply_supported_deep_beam_is456
    for x1, x2, y, reason in (
        (81, 128, 206, None),
        (81, 127.999, 206, "horizontal_gap"),
        (81, 128, 206.001, "vertical_gap"),
        (80.999, 128, 206, "side_space"),
        (81, 128, 35.999, "cover"),
        (81, 81, 60, "horizontal_gap"),
    ):
        bars = [[x1, y], [x2, y], [x1, 250], [x2, 250]]
        result = run(_benchmark_request(tie_layout=_layout(bar_centres_mm=bars)))
        assert result.status.value == ("FAIL" if reason else "PASS")
        if reason:
            assert (
                getattr(result.reinforcement.placement, reason + "_status").value
                == "FAIL"
            )
    staggered = _layout(bar_centres_mm=[[85, 60], [165, 60], [85, 250], [215, 250]])
    assert (
        run(
            _benchmark_request(tie_layout=staggered)
        ).reinforcement.placement.aligned_status.value
        == "FAIL"
    )
    with pytest.raises(DeepBeamContractError, match="Furthest"):
        run(
            _benchmark_request(
                furthest_main_bar_from_tension_face_mm=249, tie_layout=_layout()
            )
        )
