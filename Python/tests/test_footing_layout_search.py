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


def _family(n=12, dia=10, declared=410, path=None, column_cap=1000, main=20):
    frozen = Path(__file__).parent / "data/benchmark_vectors/family_review_inputs.json"
    q = json.loads(frozen.read_text())["cases"][10]["request"]
    q["materials_reinforcement"].update(
        mat_transverse_tolerance_mm=0,
        dowel_count=n,
        dowel_diameter_mm=dia,
        column_longitudinal_bar_diameter_mm=main,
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
        mat_transverse_tolerance_mm=0,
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
            upper = depth - 50 - 1.5 * phi
            assert result.one_way_shear.utilization_ratio == pytest.approx(
                pressure * (1275 - upper) / upper / _tc(area, upper)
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


# F06. The F2 finite integer enumeration above fixes these nominal schedules.
_F06_ROWS = (
    (20, 11),
    (12, 30),
    (12, 29),
    (12, 28),
    (12, 28),
    (16, 15),
    (12, 26),
    (12, 26),
    (12, 26),
    (12, 26),
    (12, 25),
    (16, 14),
    (16, 14),
    (16, 14),
    (16, 14),
    (12, 24),
    (12, 24),
)


def _corner_gap(phi):
    # Two equal U curves have a symmetric minimum either side of upright.
    # Bisect the stationarity equation for the continuous curves.
    radius = 80 + phi / 2
    lo, hi = 0.0, math.pi / 2
    for _ in range(60):
        angle = (lo + hi) / 2
        if radius * (math.tan(angle) + math.sin(angle)) < phi:
            lo = angle
        else:
            hi = angle
    return (
        math.hypot(
            math.sqrt(2) * radius * (1 - math.cos(hi)), 2 * radius * math.sin(hi) - phi
        )
        - phi
    )


@pytest.mark.parametrize("shape", ["straight", "bend_90", "u_hook_180"])
@pytest.mark.parametrize("order", ["L", "B"])
def test_original_whole_mat_controls(shape, order):
    changes = {}
    if shape != "straight":
        changes.update(
            bend_internal_radius_mm=80,
            extension_after_bend_mm=200,
            bend_geometry_source_reference="LOCAL-TRIAL-ONLY-R80-E200",
            bend_geometry_source_is_approved=True,
        )
    for depth, (phi, count) in zip(range(585, 666, 5), _F06_ROWS, strict=True):
        req = replace(
            _trial(150, depth),
            lower_bottom_bar_direction=order,
            upper_bottom_bar_direction="B" if order == "L" else "L",
            bottom_bar_end_arrangement=shape,
            mat_transverse_tolerance_mm=None,
            **changes,
        )
        result = design(req)
        det = result.detailing
        cage = det.cage
        assert result.dowel_path_check.mat_clearance_mm == depth - 490 - 2 * phi
        assert cage.first_lower_axis_mm == pytest.approx(50 + phi / 2)
        assert cage.first_upper_axis_mm == pytest.approx(50 + phi / 2)
        assert cage.placement_status == "HOLD" and cage.adverse_end_lower_mm is None
        for row, offset in ((det.lower, 0), (det.upper, phi)):
            assert (row.diameter_mm, row.bar_count) == (phi, count)
            assert row.spacing_mm == pytest.approx((2900 - phi) / (count - 1))
            assert (
                row.end_anchorage.anchorage_is_adequate
                and row.end_anchorage.geometry_fits
            )
            d = depth - 50 - phi / 2 - offset
            assert row.physical_effective_depth_mm == d
            tangent = 1225 - (80 + phi if shape != "straight" else 0)
            area = count * math.pi * phi**2 / 4 if tangent >= 2 * d else 0
            assert row.physical_credited_pt_percent == pytest.approx(area / (30 * d))
        assert result.one_way_shear.utilization_ratio == max(
            layer.physical_one_way_shear.utilization_ratio
            for layer in (det.lower, det.upper)
        )
        assert result.pt_passed_to_one_way_shear_percent == {
            layer.direction: layer.physical_credited_pt_percent
            for layer in (det.lower, det.upper)
        }
        assert (
            result.status
            == result.depth_candidates[0].status
            == det.status
            == cage.status
        )
        if shape == "straight":
            assert result.status == "HOLD" and cage.nominal_status == "PASS"
            assert cage.tied_crossings == count**2 and cage.clashing_corners == 0
            assert cage.end_gap_lower_mm is None
        else:
            assert result.status == "FAIL" and cage.clashing_corners == 4
            assert "bottom.cage" in summarize(result).failed_checks
            gap = -phi if shape == "bend_90" else _corner_gap(phi)
            assert cage.end_gap_lower_mm <= gap <= cage.end_gap_upper_mm < 0
            assert cage.end_gap_upper_mm - cage.end_gap_lower_mm < 0.2
            assert cage.end_to_dowel_zone_lower_mm > 25


def test_independent_transverse_shifts_and_tied_crossings():
    edge = _trial(150, 585, (20,))
    fixed = design(edge)
    assert fixed.is_ok and fixed.detailing.cage.transverse_cover_margin_mm == 0
    shifted = design(replace(edge, mat_transverse_tolerance_mm=2))
    assert shifted.status == "FAIL"
    assert shifted.detailing.cage.reasons == ("MAT_TRANSVERSE_COVER",)
    assert shifted.detailing.cage.tied_crossings == 121
    cells = replace(edge, mat_grid="equal_cells")
    limit = (300 - 3000 / 11) / 2
    for allowance, state in (
        (limit - 0.001, "PASS"),
        (limit, "PASS"),
        (limit + 0.001, "FAIL"),
    ):
        req = replace(cells, mat_transverse_tolerance_mm=allowance)
        trial = design(req)
        cage = trial.detailing.cage
        assert trial.status == state
        assert cage.maximum_pitch_margin_mm == pytest.approx(
            300 - 3000 / 11 - 2 * allowance
        )
        assert cage.clear_spacing_margin_mm == pytest.approx(
            3000 / 11 - 45 - 2 * allowance
        )
        assert cage.transverse_cover_margin_mm == pytest.approx(
            1500 / 11 - 60 - allowance
        )
        assert summarize(fixed, current_request=req).status == "STALE"


def test_clashing_pair_is_rejected_before_selecting_a_mixed_mat():
    req = replace(
        _trial(150, 590),
        mat_grid="equal_cells",
        mat_transverse_tolerance_mm=2,
        bottom_bar_end_arrangement="bend_90",
        bend_internal_radius_mm=40,
        extension_after_bend_mm=200,
        bend_geometry_source_is_approved=True,
        bend_geometry_source_reference="Synthetic R40",
    )
    original = design(replace(req, permitted_bottom_bar_diameters_mm=(16,)))
    assert original.status == "FAIL"
    assert original.detailing.cage.parallel_return_margin_mm > 0
    assert original.detailing.cage.adverse_parallel_return_margin_mm < 0
    result = design(req)
    assert result.is_ok
    mat = result.detailing
    # Upper bend centre at 110 from the edge and 50 + 18 above lower steel.
    exact = math.hypot(110 - 1500 / 17, 68) - 50 - 18
    assert mat.cage.end_gap_lower_mm <= exact <= mat.cage.end_gap_upper_mm
    assert mat.cage.adverse_end_lower_mm > 0
    assert result.dowel_path_check.mat_clearance_mm == 64
    for layer, dia, n, d in ((mat.lower, 16, 17, 532), (mat.upper, 20, 11, 514)):
        assert (
            layer.diameter_mm,
            layer.bar_count,
            layer.physical_effective_depth_mm,
        ) == (dia, n, d)
        radius = 40 + dia / 2
        length = 3000 - 2 * (50 + dia / 2 + radius) + math.pi * radius + 400
        assert layer.steel_mass_kg == pytest.approx(
            n * length * math.pi * dia**2 / 4 * 7.85e-6
        )
        force = n * math.pi * dia**2 / 4 * 415 / 1.15
        neutral = force / (0.36 * 25 * 3000)
        assert layer.supplied_flexure.resistance_kn_m == pytest.approx(
            force * (d - 0.42 * neutral) / 1e6
        )
        assert (
            layer.end_anchorage.available_straight_length_mm
            == 1275 - 50 - dia / 2 - radius
        )


@pytest.mark.parametrize("main,expected", [(32, "PASS"), (34, "FAIL"), (36, "FAIL")])
def test_physical_lap_limit_applies_to_either_piece_after_scalar_pass(main, expected):
    path = _path(footing_straight_mm=380, compression_stress_nmm2=180)
    actual = _family(4, 20, 1000, path, main=main)
    assert actual.load_transfer.is_safe
    assert actual.status == expected
    assert actual.dowel_path_check.required_lap_mm == pytest.approx(
        20 * 361.05 / (4 * 2.8)
    )
    assert actual.dowel_path_check.failures == (() if main == 32 else ("LAP_DIAMETER",))


def test_missing_radius_cannot_hide_a_known_tension_deficit():
    path = _path(
        footing_straight_mm=100,
        arrangement="bend_90",
        stress_basis="full_tension",
        column_height_mm=2500,
        column_overlap_mm=2000,
    )
    result = _family(4, 20, 1000, path, column_cap=2100)
    assert result.status == "FAIL"
    assert result.dowel_path_check.failures == ("FOOTING_DEVELOPMENT",)
    assert "BEND_GEOMETRY_MISSING" in result.dowel_path_check.holds
    assert result.dowel_path_check.usable_footing_mm is None
