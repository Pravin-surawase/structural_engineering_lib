# SPDX-License-Identifier: MIT
"""Independent F1 / F2 controls. Do not derive targets from library sizing."""

import json
import math
from dataclasses import replace
from pathlib import Path

import pytest

from structural_lib.core.data_types import FootingType
from structural_lib.core.footing import FootingDowelPath
from structural_lib.design import summarize
from structural_lib.design.is456 import isolated_footing
from structural_lib.services.footing_api import (
    ConcentricIsolatedFootingInput,
)
from structural_lib.services.footing_api import (
    design_concentric_isolated_footing_is456 as design,
)


def _path(**changes):
    fields = {
        "footing_straight_mm": 410,
        "column_height_mm": 1100,
        "column_overlap_mm": 950,
        "column_cover_mm": 50,
        "arrangement": "straight",
        "stress_basis": "compression",
        "review_reference": "Synthetic axial-only lap and restraint review",
    }
    return FootingDowelPath(**(fields | changes))


def _family(n=12, dia=10, declared=410, path=None, column_cap=1000):
    frozen = Path(__file__).parent / "data/benchmark_vectors/family_review_inputs.json"
    q = json.loads(frozen.read_text())["cases"][10]["request"]
    q["materials_reinforcement"].update(
        dowel_count=n,
        dowel_diameter_mm=dia,
        available_dowel_development_length_into_footing_mm=declared,
        available_dowel_development_length_into_column_mm=column_cap,
        dowel_path=path.model_dump() if path else None,
    )
    return isolated_footing.design(
        isolated_footing.load_json(json.dumps(q))
    ).calculation


@pytest.mark.parametrize(
    "n,dia,cap,original,compressed,partial",
    [
        (4, 20, 1000, "HOLD", "FAIL", "PASS"),
        (4, 20, 450, "FAIL", "FAIL", "PASS"),
        (8, 12, 410, "FAIL", "PASS", "PASS"),
        (10, 10, 410, "FAIL", "FAIL", "FAIL"),
        (12, 10, 410, "HOLD", "PASS", "PASS"),
    ],
)
def test_dowel_area_bond_lap_and_cover(n, dia, cap, original, compressed, partial):
    raw = _family(n, dia, cap)
    assert raw.status == original
    assert raw.dowel_path_check.holds == ("DOWEL_PATH_MISSING",)
    assert raw.dowel_path_check.straight_ceiling_mm == 450
    assert raw.load_transfer.required_transfer_steel_area_mm2 == 800
    assert raw.load_transfer.provided_transfer_steel_area_mm2 == pytest.approx(
        n * math.pi * dia**2 / 4
    )
    assert (
        raw.load_transfer.required_dowel_development_length_into_footing_mm
        == pytest.approx(dia * 361.05 / 8.96)
    )
    assert raw.one_way_shear.is_safe and raw.punching.is_safe
    full = _family(
        n, dia, cap, _path(footing_straight_mm=cap, stress_basis="full_tension")
    )
    assert full.status == "FAIL"
    if n == 12:
        assert full.dowel_path_check.failures == ("COLUMN_LAP",)
        assert full.dowel_path_check.required_lap_mm == pytest.approx(
            2 * 1.4 * 10 * 361.05 / 8.96
        )
    if cap == 1000:
        assert "FOOTING_COVER" in full.dowel_path_check.failures
    axial = _family(n, dia, cap, _path())
    assert axial.status == compressed
    assert axial.dowel_path_check.mat_clearance_mm == 16
    reduced = _family(
        n, dia, cap, _path(footing_straight_mm=395, compression_stress_nmm2=200)
    )
    assert reduced.status == partial
    assert (
        reduced.load_transfer.required_dowel_development_length_into_footing_mm
        == pytest.approx(dia * 200 / 11.2)
    )
    assert reduced.dowel_path_check.required_lap_mm == pytest.approx(
        dia * 361.05 / 11.2
    )


def test_bend_geometry_projection_and_review_are_separate():
    def bent(**changes):
        values = {
            "arrangement": "bend_90",
            "footing_straight_mm": 325,
            "inside_radius_mm": 40,
            "tail_mm": 120,
            "reviewed_min_radius_mm": 40,
            "reviewed_min_tail_mm": 100,
            "bend_reference": "Synthetic bend schedule",
            "column_overlap_mm": 1400,
            "column_height_mm": 1500,
        }
        return _family(path=_path(**(values | changes)), column_cap=1400)

    a = bent()
    assert a.is_ok
    check = a.dowel_path_check
    assert check.bend_arc_mm == pytest.approx(45 * math.pi / 2)
    assert check.bend_credit_mm == 45 and check.usable_footing_mm == 370
    assert check.tail_margin_mm == 640 and check.mat_clearance_mm == 51
    tension = bent(stress_basis="full_tension")
    assert tension.is_ok and tension.dowel_path_check.usable_footing_mm == 405
    assert not bent(
        stress_basis="full_tension", footing_straight_mm=320, tail_mm=500
    ).is_ok
    for values, reason in [
        ({"tail_mm": 99}, "BEND_TAIL"),
        ({"tail_mm": 1000}, "TAIL_FIT"),
        ({"inside_radius_mm": 39}, "BEND_RADIUS"),
        ({"column_overlap_mm": 150}, "COLUMN_LAP"),
        ({"footing_straight_mm": 370}, "BOTTOM_MAT_CLEARANCE"),
        ({"column_height_mm": 1400}, "COLUMN_FIT"),
        ({"column_cover_mm": 85}, "DOWEL_PAIR_SPACING"),
    ]:
        failed = bent(**values)
        assert failed.status == "FAIL" and reason in failed.dowel_path_check.failures
    for values in (
        {"review_reference": None},
        {"bend_reference": None},
        {"inside_radius_mm": None},
    ):
        held = bent(**values)
        assert held.status == "HOLD" and held.dowel_path_check.usable_footing_mm is None
    assert bent(review_reference=None, tail_mm=30).status == "FAIL"
    assert (
        a.provenance.assumption_identity_hash
        != bent(review_reference="Another review").provenance.assumption_identity_hash
    )
    assert (
        a.provenance.arithmetic_input_hash
        != bent(tail_mm=125).provenance.arithmetic_input_hash
    )


def _trial(q, depth, choices=(12, 16, 20, 25, 32)):
    return ConcentricIsolatedFootingInput(
        case_id="F2",
        service_axial_load_kN=q * 9,
        service_load_combination_id="S",
        service_load_basis="includes_footing_self_weight_and_overburden",
        service_load_origin="provided",
        factored_axial_load_kN=q * 13.5,
        factored_load_combination_id="U",
        allowable_soil_pressure_kPa=q,
        allowable_soil_pressure_source_reference="Synthetic",
        allowable_soil_pressure_origin="verified",
        allowable_soil_pressure_is_externally_approved=True,
        footing_type=FootingType.ISOLATED_SQUARE,
        column_L_mm=450,
        column_B_mm=450,
        minimum_overall_thickness_mm=depth,
        maximum_overall_thickness_mm=depth,
        thickness_increment_mm=5,
        effective_depth_offset_L_mm=80,
        effective_depth_offset_B_mm=80,
        footing_concrete_fck_nmm2=25,
        column_concrete_fck_nmm2=25,
        steel_fy_nmm2=415,
        effective_supporting_area_A1_mm2=810000,
        effective_supporting_area_basis="largest_frustum_1v_2h",
        effective_supporting_area_origin="provided",
        effective_supporting_area_is_approved=True,
        dowel_count=12,
        dowel_diameter_mm=12,
        column_longitudinal_bar_diameter_mm=20,
        available_dowel_development_length_into_footing_mm=490,
        available_dowel_development_length_into_column_mm=600,
        nominal_cover_mm=50,
        cover_exposure_basis="Synthetic",
        cover_exposure_basis_is_approved=True,
        nominal_max_aggregate_size_mm=20,
        lower_bottom_bar_direction="L",
        upper_bottom_bar_direction="B",
        permitted_bottom_bar_diameters_mm=choices,
        footing_bottom_bar_type="deformed",
        bottom_bar_end_arrangement="straight",
        dowel_path=_path(footing_straight_mm=440, column_overlap_mm=570),
    )


def _tc(area, d):
    # Only M25 up to 0.50 percent is needed for the first feasible counts.
    pt = max(0.15, area / (30 * d))
    assert pt <= 0.50
    return 0.29 + 0.7 * (pt - 0.15) if pt <= 0.25 else 0.36 + 0.52 * (pt - 0.25)


@pytest.mark.parametrize("q", [120, 130, 140, 145, 150, 155, 160, 165])
def test_first_feasible_depth_and_all_fixed_trials(q):
    for depth in range(585, 666, 5):
        d = depth - 80
        pressure = q * 0.0015
        moment = pressure * 3000 * 1275**2 / 2
        x = (d - math.sqrt(d * d - 1.68 * moment / 27000)) / 0.84
        minimum = max(0.0012 * 3000 * depth, x * 27000 / 361.05)
        stress = pressure * (1275 - d) / d
        for choices in ((12, 16, 20, 25, 32), (16,)):
            request = _trial(q, depth, choices)
            result = design(request)
            assert result.is_ok
            assert result.one_way_shear_screening.utilization_ratio == pytest.approx(
                stress / _tc(minimum, d)
            )
            # Closed lower bound. Any pairing costs at least twice this
            # smallest area. The selected pair must also physically fit.
            layers = []
            for bar in choices:
                if 1.5 * bar > 30:
                    continue
                for count in range(11, 80):
                    area = math.pi * (bar / 2) ** 2 * count
                    if area >= minimum and stress <= _tc(area, d):
                        layers.append((area, count, bar))
                        break
            area, n, phi = min(layers)
            assert result.one_way_shear.utilization_ratio == pytest.approx(
                stress / _tc(area, d)
            )
            assert result.depth_candidates[0].bottom_steel_mass_kg == pytest.approx(
                2 * area * 2.9 * 0.00785
            )
            for layer, offset in [
                (result.detailing.lower, 0),
                (result.detailing.upper, phi),
            ]:
                physical = depth - 50 - offset - phi / 2
                assert (layer.bar_count, layer.diameter_mm) == (n, phi)
                assert layer.physical_effective_depth_mm == physical
                assert layer.spacing_mm == pytest.approx((2900 - phi) / (n - 1))
                assert 25 <= layer.clear_spacing_mm and layer.spacing_mm <= 300
                assert (
                    layer.straight_anchorage_available_each_end_mm
                    >= layer.development_length_mm
                )
                assert layer.physical_one_way_shear.utilization_ratio == pytest.approx(
                    pressure * (1275 - physical) / physical / _tc(area, physical)
                )
                axis = area * 415 / (1.15 * 27000)
                assert layer.supplied_flexure.tension_strain == pytest.approx(
                    0.0035 * (physical - axis) / axis
                )
                assert layer.supplied_flexure.resistance_kn_m == pytest.approx(
                    27000 * axis * (physical - 0.42 * axis) / 1e6
                )
            assert result.punching.utilization_ratio == pytest.approx(
                pressure * (9e6 - (450 + d) ** 2) / (4 * (450 + d) * d * 1.25)
            )
    ranged = replace(_trial(q, 585), maximum_overall_thickness_mm=665)
    assert design(ranged).selected_overall_thickness_mm == 585
    assert design(replace(ranged, dowel_path=None)).status == "HOLD"


def test_candidate_clearance_changes_pair_then_depth_and_preserves_failure():
    trial = _trial(150, 585)
    mixed = design(replace(trial, dowel_path=_path(footing_straight_mm=481)))
    assert mixed.is_ok
    assert (mixed.detailing.lower.diameter_mm, mixed.detailing.upper.diameter_mm) == (
        12,
        20,
    )
    assert mixed.dowel_path_check.mat_clearance_mm == 22
    blocked = replace(
        trial,
        dowel_path=_path(footing_straight_mm=507),
        available_dowel_development_length_into_footing_mm=510,
    )
    assert design(blocked).failed_checks == ("dowel_path",)
    deeper = design(replace(blocked, maximum_overall_thickness_mm=665))
    assert deeper.is_ok and deeper.selected_overall_thickness_mm == 600
    assert [r.status for r in deeper.depth_candidates] == [
        "FAIL",
        "FAIL",
        "FAIL",
        "PASS",
    ]
    assert "BOTTOM_MAT_CLEARANCE" in deeper.depth_candidates[0].reasons
    impossible = design(replace(trial, permitted_bottom_bar_diameters_mm=(32,)))
    assert impossible.status == "FAIL"
    assert not impossible.is_ok


def test_summary_requires_the_original_footing_path_and_review_basis():
    q = _trial(150, 585)
    result = design(q)
    assert summarize(result, current_request=q).eligible
    for change, expected in [
        (replace(q, dowel_path=None), "HOLD"),
        (replace(q, dowel_count=4), "FAIL"),
        (
            replace(
                q,
                dowel_path=q.dowel_path.model_copy(
                    update={"review_reference": "Revised basis"}
                ),
            ),
            "PASS",
        ),
    ]:
        old = summarize(result, current_request=change)
        assert old.status == "STALE" and not old.eligible
        fresh = summarize(design(change), current_request=change)
        assert fresh.status == expected and fresh.eligible == (expected == "PASS")
        assert not any(key.startswith("bottom.") for key in fresh.failed_checks)
