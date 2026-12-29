"""Public-contract proof for the composed braced-wall Python workflow."""

from __future__ import annotations

import dataclasses
import json
import math
from itertools import product
from pathlib import Path

import pytest

import structural_lib
from structural_lib.codes.is456.wall import WallAxialStatus, WallContractError
from structural_lib.design import summarize
from structural_lib.design.is456 import wall
from structural_lib.services import api as services_api


def _benchmark_request(**overrides: object) -> services_api.BracedWallDesignInput:
    values: dict[str, object] = {
        "case_id": "INDIA-2-WALL-HAND-01",
        "rotation_restraint": "restrained_both_ends",
        "reinforcement_kind": "deformed_415_or_greater",
        "bracing_elements_in_two_directions": True,
        "lateral_forces_resisted_by_bracing_system": True,
        "diaphragm_transfer_confirmed": True,
        "lateral_connection_capacity_confirmed": True,
        "unsupported_height_mm": 3000.0,
        "lateral_restraint_spacing_mm": 4000.0,
        "wall_length_mm": 4000.0,
        "wall_thickness_mm": 150.0,
        "concrete_grade_nmm2": 20.0,
        "factored_axial_load_kn": 2000.0,
        "supplied_eccentricity_mm": 0.0,
        "vertical_bar_diameter_mm": 8.0,
        "vertical_bar_spacing_mm": 250.0,
        "horizontal_bar_diameter_mm": 10.0,
        "horizontal_bar_spacing_mm": 250.0,
        "bracing_basis_reference": "INDIA-2-WALL-HAND-01-BRACING",
        "action_basis_reference": "INDIA-2-WALL-HAND-01-ACTIONS",
        "reinforcement_basis_reference": ("INDIA-2-WALL-HAND-01-REINFORCEMENT"),
    }
    values.update(overrides)
    return services_api.BracedWallDesignInput(**values)  # type: ignore[arg-type]


def test_wall_has_one_canonical_public_function_and_types() -> None:
    assert (
        structural_lib.design_braced_wall_is456 is services_api.design_braced_wall_is456
    )
    for name in (
        "design_braced_wall_is456",
        "BracedWallDesignInput",
        "BracedWallDesignProvenance",
        "BracedWallDesignResult",
    ):
        assert name in services_api.__all__
        assert name in structural_lib.__all__


def test_public_composition_matches_frozen_benchmark_and_retains_review() -> None:
    result = structural_lib.design_braced_wall_is456(_benchmark_request())

    assert result.status is WallAxialStatus.PASS
    assert result.axial.geometry.effective_height_mm == pytest.approx(2250.0)
    assert result.axial.axial_capacity_n_per_mm == pytest.approx(684.0)
    assert result.axial.axial_demand_n_per_mm == pytest.approx(500.0)
    assert result.axial.utilization_ratio == pytest.approx(0.7309941520)
    assert result.reinforcement.vertical.required_area_mm2_per_m == pytest.approx(180.0)
    assert result.reinforcement.vertical.provided_area_mm2_per_m == pytest.approx(
        201.06192983
    )
    assert result.reinforcement.horizontal.required_area_mm2_per_m == pytest.approx(
        300.0
    )
    assert result.reinforcement.horizontal.provided_area_mm2_per_m == pytest.approx(
        314.15926536
    )
    assert result.provenance.workflow == "design_braced_wall_is456"
    assert result.provenance.benchmark_id == "INDIA-2-WALL-HAND-01"
    assert result.provenance.load_generation_status == (
        "not_generated_caller_supplied_factored_action"
    )
    assert result.qualified_review_required
    assert not result.complete_engineering_design_approved
    json.dumps(dataclasses.asdict(result))


def test_overload_and_inadequate_reinforcement_fail_the_composed_result() -> None:
    overloaded = structural_lib.design_braced_wall_is456(
        _benchmark_request(factored_axial_load_kn=3000.0)
    )
    under_reinforced = structural_lib.design_braced_wall_is456(
        _benchmark_request(
            vertical_bar_diameter_mm=6.0,
            horizontal_bar_diameter_mm=6.0,
            vertical_bar_spacing_mm=450.0,
            horizontal_bar_spacing_mm=450.0,
        )
    )

    assert overloaded.axial.status is WallAxialStatus.FAIL
    assert overloaded.status is WallAxialStatus.FAIL
    assert under_reinforced.reinforcement.status is WallAxialStatus.FAIL
    assert under_reinforced.status is WallAxialStatus.FAIL


def test_public_result_names_supported_and_held_boundaries() -> None:
    result = structural_lib.design_braced_wall_is456(_benchmark_request())

    assert "100-200 mm" in result.supported_case
    assert any("Applied moment" in item for item in result.held_cases)
    assert any("two reinforcement grids" in item for item in result.held_cases)
    assert any("Seismic" in item for item in result.held_cases)
    assert result.provenance.clause_refs == (
        "32.2.1",
        "32.2.2",
        "32.2.3",
        "32.2.4",
        "32.2.5",
        "32.5",
        "32.5.1",
        "32.5.2",
        "26.3.2",
        "26.4",
        "5.3.3",
    )
    assert result.provenance.source_refs == (
        "IS 456:2000 Cl. 32.2.1-32.2.5",
        "IS456-2000-A6",
        "INDIA-2-WALL-HAND-01-BRACING",
        "INDIA-2-WALL-HAND-01-ACTIONS",
        "IS 456:2000 Cl. 32.5-32.5.2",
        "IS 456:2000 Cl. 5.3.3, 26.3.2, 26.4 and Table 16",
        "INDIA-2-WALL-HAND-01-REINFORCEMENT",
    )


def test_invalid_public_contract_fails_closed() -> None:
    with pytest.raises(WallContractError, match="BracedWallDesignInput"):
        services_api.design_braced_wall_is456(object())  # type: ignore[arg-type]
    with pytest.raises(WallContractError, match="case_id"):
        services_api.design_braced_wall_is456(_benchmark_request(case_id=" "))
    with pytest.raises(WallContractError, match="rotation_restraint"):
        services_api.design_braced_wall_is456(
            _benchmark_request(rotation_restraint="unsupported")
        )
    with pytest.raises(WallContractError, match="reinforcement_kind"):
        services_api.design_braced_wall_is456(
            _benchmark_request(reinforcement_kind="unsupported")
        )


def test_wall_capability_names_only_the_bounded_public_workflow() -> None:
    wall = next(
        item
        for item in services_api.get_supported_is456_capabilities()
        if item.element == "wall"
    )

    assert wall.public_workflows == ("design_braced_wall_is456",)
    assert "100-200 mm" in wall.supported_case
    assert any("Applied moment" in item for item in wall.held_cases)
    assert any("two reinforcement grids" in item for item in wall.held_cases)
    assert any("IS 13920" in item for item in wall.held_cases)
    assert wall.qualified_review_required


def test_wa01_all_396_schedules_against_independent_cell_geometry():
    """Original input ranges and assumptions, including all 29 overlap passes."""
    counts = {"original": 0, "overlap": 0, "retained": 0}
    for t, height, pitch, offset in product(
        (125, 150, 180, 200),
        (2400, 3000, 3600),
        (8, 10, 15, 20, 25, 35, 100, 200, 250, 300, 400),
        (0, 15, 25),
    ):
        design = structural_lib.design_braced_wall_is456(
            _benchmark_request(
                wall_thickness_mm=t,
                unsupported_height_mm=height,
                supplied_eccentricity_mm=offset,
                vertical_bar_spacing_mm=175,
                horizontal_bar_spacing_mm=pitch,
            )
        )
        # Resist the full load on 4 m of net concrete. Check the steel in
        # each actual repeating cell rather than calling a per-metre helper.
        net = t * (1 - 2 * (0.75 * height / t / 50) ** 2) - 1.2 * max(t / 20, offset)
        capacity = net * 4000 * 6 / 1000
        assert design.axial.total_axial_capacity_kn == pytest.approx(
            capacity, abs=1e-8, rel=0
        )
        assert (design.axial.status == "PASS") == (capacity >= 2000)
        minimums = (
            16 * math.pi >= 0.0012 * t * 175 and 25 * math.pi >= 0.002 * t * pitch
        )
        original = capacity >= 2000 and minimums and pitch <= min(450, 3 * t)
        # The parallel horizontal bars form rows separated vertically.
        gap = pitch - 10
        clear = design.reinforcement.horizontal
        assert clear.clear_spacing_mm == gap
        assert clear.minimum_clear_spacing_mm == 15
        assert (clear.clear_spacing_status == "PASS") == (gap >= 15)
        assert (design.status == "PASS") == (original and gap >= 15)
        counts["original"] += int(original)
        counts["overlap"] += int(original and gap < 0)
        counts["retained"] += int(design.status == "PASS")
    assert counts == {"original": 237, "overlap": 29, "retained": 121}


def _saved_wall():
    source = (
        Path(__file__).parents[1] / "data/benchmark_vectors/family_review_inputs.json"
    )
    return next(
        x["request"]
        for x in json.loads(source.read_text())["cases"]
        if x["journey_id"] == "is456.wall.braced-axial/v1"
    )


def test_failures_survive_aggregation_and_saved_calculation_swap():
    payload = _saved_wall()
    original = wall.design(wall.load(payload))
    assert original.is_ok
    assert original.calculation.reinforcement.cover_status is None
    assert any("unverified" in item for item in original.limitations)
    payload["actions"]["factored_axial_load_kn"] = 3000
    payload["materials_reinforcement"].update(
        horizontal_bar_spacing_mm=8,
        vertical_bar_spacing_mm=500,
        nominal_cover_mm=70,
        maximum_aggregate_size_mm=40,
    )
    q = wall.load_json(json.dumps(payload))
    failed = wall.design(q)
    assert set(summarize(failed).failed_checks) == {
        "axial",
        "vertical.area",
        "vertical.pitch",
        "horizontal.clear",
        "grid.thickness",
        "grid.aggregate",
    }
    saved = failed.to_dict()["calculation"]["reinforcement"]
    assert saved["horizontal"]["status"] == saved["status"] == "FAIL"
    stale = dataclasses.replace(original, calculation=failed.calculation)
    assert not stale.is_ok and summarize(stale).status == "STALE"
    assert stale.to_dict()["envelope"]["overall_status"] == "STALE"
    assert summarize(original, current_request=q).status == "STALE"


def test_copied_request_cannot_hide_horizontal_action_or_false_confirmation():
    good = wall.load(_saved_wall())
    for key, field in (
        ("actions", {"horizontal_load_kn": 50}),
        ("geometry_topology", {"diaphragm_transfer_confirmed": 1}),
        ("evidence_review", {"qualified_review_required": False}),
    ):
        group = getattr(good, key).model_copy(update=field)
        bad = good.model_copy(update={key: group})
        for operation in (wall.load, wall.design):
            with pytest.raises(wall.InputContractError):
                operation(bad)
        values = _saved_wall()
        values.pop("schema_version", None)
        with pytest.raises(wall.InputContractError):
            wall.input(**(values | {key: group}))
