"""Replay the slab and footing worked cases from an installed wheel or sdist."""

from __future__ import annotations

import hashlib
import json
import math
import shutil
import subprocess
import sys
from functools import partial
from pathlib import Path
from typing import Any

SLAB_DIRECT_SERVICE_FIXTURE = "docs/verification/library-030-serv03-b01-service.json"
SLAB_DIRECT_SERVICE_DRIVER = "slab_direct_service_reference.py"
FLAT_SLAB_CONTROL_DRIVER = "slab_installed_controls_reference.py"

EXAMPLES = {
    "slab_one_way_reference.py": ("baseline", "capacity-fail", "review-limit-fail"),
    "isolated_footing_reference.py": (
        "baseline",
        "transfer-fail",
        "assumption-hold",
        "gross-minimum-steel",
    ),
    "slab_coefficient_references.py": (
        "b02-external",
        "b02-builtin",
        "b02-redistribution",
        "b04-external",
        "b04-builtin",
        "b04-topology-conflict",
        "b04-capacity-fail",
    ),
}
FLAT_SLAB_CONTROL_CASES = (
    "flat-regular-pass",
    "flat-reinforcement-fail",
    "flat-punching-fail",
    "flat-opening-refusal",
    "flat-exterior-refusal",
)
SLAB_DIRECT_SERVICE_CASES = (
    "b01_service_history",
    "cracked_width_control",
    "longer_span",
    "longer_span_without_witness",
    "missing_history",
    "stale_reinforcement",
    "missing_support_evidence",
)


def _release(version: str) -> tuple[int, int]:
    major, minor, _ = version.split(".", maxsplit=2)
    return int(major), int(minor)


def input_paths(repo: Path, version: str) -> tuple[Path, ...]:
    legacy = (Path(__file__), *(repo / "Python/examples" / name for name in EXAMPLES))
    if _release(version) < (0, 30):
        return legacy
    return (
        *legacy,
        repo / "Python/examples" / SLAB_DIRECT_SERVICE_DRIVER,
        repo / "Python/examples" / FLAT_SLAB_CONTROL_DRIVER,
        repo / SLAB_DIRECT_SERVICE_FIXTURE,
        repo / "docs/verification/check_library_030_serv03_b01_service_reference.py",
    )


def near(record: dict, field: str, expected: float, *, tolerance: float = 1e-8) -> None:
    actual = record[field]
    if not math.isclose(actual, expected, rel_tol=0, abs_tol=tolerance):
        raise ValueError(f"{field}: {actual!r} differs from {expected!r}")


def _check_retained_serviceability(
    service: dict, *, span_mm: int, limit: float, status: str
) -> None:
    # Both overloaded controls have a governing effective depth of 125 mm.
    near(service, "actual_span_depth_ratio", span_mm / 125)
    near(service, "reviewed_modified_span_depth_limit", limit)
    near(service, "utilization", span_mm / (125 * limit))
    assert service["status"] == status
    assert service["verified_by_library"] is False
    assert service["direct_deflection_status"].startswith("held_")
    assert service["crack_width_status"].startswith("held_")


def verify_slab(cases: dict[str, dict], *, retain_checks: bool) -> None:
    # B01: 1 m strip, 3 m effective span, M20/Fe415 and d=125 mm.
    result = cases["baseline"]["result"]
    reinforcement = result["reinforcement"]
    flexure = reinforcement["flexure"]
    detailing = reinforcement["detailing"]
    shear = result["shear"]
    serviceability = result["serviceability"]
    moment = 10 * 3**2 / 8
    stress_block = 0.36 * 20 * 1000
    moment_ratio = moment * 1e6 / stress_block
    neutral_axis = (
        2 * moment_ratio / (125 + math.sqrt(125**2 - 4 * 0.42 * moment_ratio))
    )
    main_area = math.pi * 10**2 / 4 * (1000 / 250)
    distribution_area = math.pi * 8**2 / 4 * (1000 / 250)
    pt = 100 * main_area / (1000 * 125)
    # IS 456 Table 19 M20 at pt 0.25 and 0.50%, and Table 20 M20.
    tau_c = 0.36 + (0.48 - 0.36) * (pt - 0.25) / (0.50 - 0.25)
    near(flexure, "factored_moment_knm", moment, tolerance=1e-12)
    near(flexure, "limiting_moment_knm", stress_block * 60 * (125 - 0.42 * 60) / 1e6)
    near(flexure, "neutral_axis_depth_mm", neutral_axis)
    near(flexure, "ast_required_mm2", stress_block * neutral_axis / (0.87 * 415))
    near(detailing, "main_reinforcement_provided_mm2", main_area)
    near(detailing, "distribution_reinforcement_provided_mm2", distribution_area)
    near(detailing, "distribution_reinforcement_required_mm2", 0.0012 * 1000 * 150)
    near(shear, "tau_v_n_per_mm2", (10 * 3 / 2) * 1000 / (1000 * 125))
    near(shear, "tension_steel_percentage", pt)
    near(shear, "base_tau_c_n_per_mm2", tau_c)
    near(shear, "design_tau_c_n_per_mm2", tau_c * 1.3)
    near(shear, "tau_c_max_n_per_mm2", 2.8 / 2)
    near(serviceability, "actual_span_depth_ratio", 3000 / 125)
    near(serviceability, "reviewed_modified_span_depth_limit", 20 * 1.2)
    near(serviceability, "utilization", 1.0)
    assert shear["status"] == "concrete_capacity_satisfied"
    assert shear["shear_reinforcement_design_status"] == "not_automatically_designed"
    assert serviceability["verified_by_library"] is False
    assert serviceability["direct_deflection_status"].startswith("held_")
    assert serviceability["crack_width_status"].startswith("held_")
    assert result["load_envelope_status"].startswith("not_generated_")
    assert not result["complete_engineering_design_approved"]

    overloaded = cases["capacity-fail"]["result"]
    failure = overloaded["reinforcement"]["flexure"]
    assert failure["result_envelope"]["engineering_status"] == "FAIL"
    assert overloaded["reinforcement"]["detailing"] is None
    if retain_checks:
        # The flexure failure must not obscure 75 kN on a 1 m strip.
        cut = overloaded["shear"]
        near(cut, "tau_v_n_per_mm2", 50 * 3 / 2 / 125)
        near(cut, "design_tau_c_n_per_mm2", tau_c * 1.3)
        assert cut["status"] == "increase_depth_or_engineer_reinforcement"
        assert overloaded["punching_shear_disposition"] == (
            "not_applicable_to_supported_beam_or_wall_supported_udl_panel"
        )
        _check_retained_serviceability(
            overloaded["serviceability"],
            span_mm=3000,
            limit=20 * 1.2,
            status="satisfied_with_reviewed_limit",
        )
        assert not overloaded["complete_engineering_design_approved"]
    else:
        assert overloaded["shear"] is None and overloaded["serviceability"] is None
        assert overloaded["punching_shear_disposition"] == (
            "not_evaluated_due_to_flexural_capacity_failure"
        )
    review_limit = cases["review-limit-fail"]["result"]["serviceability"]
    assert review_limit["status"] == "limit_exceeded"
    assert review_limit["utilization"] > 1.0


def verify_slab_coefficients(cases: dict[str, dict], *, retain_checks: bool) -> None:
    """Check the frozen B02/B04 slab ledger for both coefficient sources."""
    load_boundary = (
        "not_generated_single_caller_supplied_factored_udl_or_coefficient_basis"
    )

    for case in ("b02-external", "b02-builtin"):
        result = cases[case]["result"]
        flexure = result["flexure"]
        for region, moment, steel in (
            ("positive_midspan", 10.6875, 270.835),
            ("negative_support", 12.825, 328.665),
        ):
            near(flexure[region], "factored_moment_knm_per_m", moment, tolerance=1e-12)
            near(flexure[region], "ast_required_mm2_per_m", steel, tolerance=0.001)
        near(flexure, "factored_shear_kn_per_m", 17.1, tolerance=1e-12)
        near(result["shear"], "tau_v_n_per_mm2", 0.148, tolerance=0.001)
        built_in = case == "b02-builtin"
        assert flexure["coefficient_correctness_verified_by_library"] is built_in
        if built_in:
            assert flexure["input"]["coefficients"]["table_id"] == "IS456_TABLE_12_13"

    for case in ("b04-external", "b04-builtin"):
        result = cases[case]["result"]
        panel = result["panel"]
        for region, moment in (
            ("x_negative", 18.6),
            ("x_positive", 13.888),
            ("y_negative", 11.656),
            ("y_positive", 8.68),
        ):
            near(panel[region], "factored_moment_knm_per_m", moment, tolerance=0.01)
        near(panel["shear"], "tau_v_n_per_mm2", 31 / 125, tolerance=1e-12)
        corner_torsion = panel["corner_torsion"]
        assert [corner["torsion_class"] for corner in corner_torsion] == [
            "full",
            "half",
            "half",
            "none",
        ]
        near(corner_torsion[0], "zone_extent_from_each_edge_mm", 800, tolerance=1e-12)
        built_in = case == "b04-builtin"
        assert panel["coefficient_correctness_verified_by_library"] is built_in
        if built_in:
            coefficients = panel["input"]["coefficients"]
            assert coefficients["case_id"] == "table_26_case_4"
            assert coefficients["method"] == "built_in_exact"
            assert coefficients["interpolation_bounds"] == [1.5, 1.5]

    for case in ("b02-external", "b02-builtin", "b04-external", "b04-builtin"):
        result = cases[case]["result"]
        assert result["load_envelope_status"] == load_boundary
        assert not result["complete_engineering_design_approved"]
        serviceability = result["serviceability"]
        assert serviceability["direct_deflection_status"].startswith("held_")
        assert serviceability["crack_width_status"].startswith("held_")

    assert "redistribution_applied" in cases["b02-redistribution"]["rejection"]
    assert "must match" in cases["b04-topology-conflict"]["rejection"]
    overloaded = cases["b04-capacity-fail"]["result"]
    panel = overloaded["panel"]
    assert panel["status"] == panel["result_envelope"]["engineering_status"] == "FAIL"
    assert panel["governing_region"] == "x_negative_continuous_edge"
    if retain_checks:
        near(panel["shear"], "tau_v_n_per_mm2", 100 * 4 / 2 / 125)
        near(panel["shear"], "tau_c_max_n_per_mm2", 2.8 / 2)
        assert panel["shear"]["status"] == "exceeds_maximum_shear_stress"
        _check_retained_serviceability(
            overloaded["serviceability"],
            span_mm=4000,
            limit=30,
            status="limit_exceeded",
        )
    else:
        assert overloaded["serviceability"] is None
    assert overloaded["load_envelope_status"] == load_boundary
    assert not overloaded["complete_engineering_design_approved"]


def verify_flat_slab_controls(cases: dict[str, dict]) -> None:
    regular = cases["flat-regular-pass"]["result"]
    assert regular["status"] == "PASS"
    near(regular["reinforcement"]["moments"]["x"], "total_static_moment_knm", 442.40625)
    near(regular["punching"], "no_reinforcement_utilization", 0.6382120901359107)
    assert cases["flat-reinforcement-fail"]["result"]["status"] == "FAIL"
    punching = cases["flat-punching-fail"]["result"]
    assert punching["status"] == "FAIL"
    assert (
        punching["punching"]["status"] == "punching_reinforcement_or_redesign_required"
    )
    assert "openings_present" in cases["flat-opening-refusal"]["rejection"]
    assert "panel_location" in cases["flat-exterior-refusal"]["rejection"]


def _verify_missing_dowel_path(result: dict) -> None:
    # Area and bearing can pass while the physical development path is unknown.
    assert result["calculation_status"] == result["detailing_status"] == "PASS"
    assert result["status"] == result["dowel_path_check"]["status"] == "HOLD"
    assert (
        result["hold_reasons"]
        == result["dowel_path_check"]["holds"]
        == ["DOWEL_PATH_MISSING"]
    )
    candidate = result["depth_candidates"][0]
    assert candidate["status"] == candidate["dowel_path_status"] == "HOLD"


def _verify_square_shear(
    result: dict, side: float, thickness: float, factored_kn: float
) -> None:
    # Both M25 examples have a 400 mm column, 50 mm cover and two Ø12 rows.
    # Neither straight row continues d beyond its own cut (Table 19 note).
    projection = (side - 400) / 2
    assert result["pt_passed_to_one_way_shear_percent"] == {"L": 0, "B": 0}
    assert result["one_way_shear_basis"] == "actual_provided_pt_final"
    for layer, depth in (("lower", thickness - 56), ("upper", thickness - 68)):
        assert projection - 50 < 2 * depth
        section = result["detailing"][layer]["physical_one_way_shear"]
        force = factored_kn * (projection - depth) / side
        stress = force * 1000 / (side * depth)
        near(section, "d_mm", depth)
        near(section, "Vu_kN", force)
        near(section, "tau_v_nmm2", stress)
        near(section, "tau_c_nmm2", 0.29)
        near(section, "utilization_ratio", stress / 0.29)
    controlling = result["detailing"]["upper"]["physical_one_way_shear"]
    assert result["one_way_shear"] == controlling
    near(
        result["depth_candidates"][0],
        "one_way_shear_utilization",
        controlling["utilization_ratio"],
    )


def verify_footing(cases: dict[str, dict]) -> None:
    # INDIA-1C: service and factored concentric loads act on the same square.
    positive = cases["baseline"]
    result = positive["result"]
    side = math.sqrt(800 / 200) * 1000
    q_uls = 1200 * 1000 / side**2
    column_side = 400.0
    depth = 400.0
    projection = (side - column_side) / 2
    moment = q_uls * side * projection**2 / 2 / 1e6
    punching_side = column_side + depth
    punching_force = q_uls * (side**2 - punching_side**2) / 1000
    bottom_steel = 13 * math.pi * 12**2 / 4

    _verify_missing_dowel_path(result)
    near(result, "selected_overall_thickness_mm", 500.0)
    near(result, "selected_effective_depth_L_mm", depth)
    near(result, "selected_effective_depth_B_mm", depth)
    near(result["bearing"], "L_mm", side)
    near(result["bearing"], "B_mm", side)
    near(result["bearing"], "q_max_kPa", 800 / (side / 1000) ** 2)
    near(result["flexure"], "Mu_L_kNm", moment)
    near(result["flexure"], "Mu_B_kNm", moment)
    _verify_square_shear(result, side, 500, 1200)
    for direction in result["reinforcement_demands"]:
        near(direction, "provided_steel_area_mm2", bottom_steel)
    near(result["punching"], "perimeter_mm", 4 * punching_side)
    near(result["punching"], "Vu_punch_kN", punching_force)
    near(
        result["punching"],
        "tau_v_nmm2",
        punching_force * 1000 / (4 * punching_side * depth),
    )
    near(result["punching"], "tau_c_nmm2", 0.25 * math.sqrt(25))
    near(result["punching"], "utilization_ratio", 0.63)
    assert result["punching"]["is_applicable"] is True
    near(
        result["load_transfer"],
        "provided_transfer_steel_area_mm2",
        4 * math.pi * 20**2 / 4,
    )
    near(
        result["load_transfer"],
        "actual_bearing_stress_nmm2",
        1200 * 1000 / column_side**2,
    )
    assert result["qualified_review_required"] is True
    provenance = result["provenance"]
    assert provenance["allowable_soil_pressure_origin"] == "verified"
    assert provenance["allowable_soil_pressure_is_externally_approved"] is True
    assert (
        provenance["allowable_soil_pressure_source_reference"]
        == positive["request"]["allowable_soil_pressure_source_reference"]
    )
    assert (
        provenance["service_load_combination_id"]
        != provenance["factored_load_combination_id"]
    )
    assert provenance["clause_bases"] and provenance["source_ids"]

    transfer_failure = cases["transfer-fail"]["result"]
    assert (
        transfer_failure["status"] == transfer_failure["calculation_status"] == "FAIL"
    )
    assert "load_transfer" in transfer_failure["failed_checks"]
    near(
        transfer_failure["load_transfer"],
        "provided_transfer_steel_area_mm2",
        4 * math.pi * 10**2 / 4,
    )
    held = cases["assumption-hold"]["result"]
    assert held["status"] == "HOLD"
    assert held["provenance"]["allowable_soil_pressure_origin"] == "assumed"
    assert (
        "ASSUMED_BASIS_REQUIRES_VERIFICATION:allowable_soil_pressure_origin"
        in held["hold_reasons"]
    )
    gross_minimum = cases["gross-minimum-steel"]["result"]
    _verify_missing_dowel_path(gross_minimum)
    near(gross_minimum, "selected_overall_thickness_mm", 450.0)
    assert gross_minimum["screening_pt_passed_to_one_way_shear_percent"] == {
        "L": 0.18,
        "B": 0.18,
    }
    candidate = gross_minimum["depth_candidates"][0]
    near(candidate, "screening_one_way_shear_utilization", 0.31 / 0.311)
    provided = 8 * math.pi * 12**2 / 4
    demands = gross_minimum["reinforcement_demands"]
    assert len(demands) == 2
    for demand in demands:
        near(demand, "required_steel_area_mm2", 0.0012 * 1500 * 450)
        near(demand, "provided_steel_area_mm2", provided)
        near(demand, "effective_depth_mm", 300.0)
    _verify_square_shear(gross_minimum, 1500, 450, 837)


def _verify_service_values(actual: object, expected: object, path: str) -> None:
    if isinstance(expected, dict):
        assert isinstance(actual, dict), path
        for field, value in expected.items():
            _verify_service_values(actual[field], value, f"{path}.{field}")
    elif type(expected) in (float, int):
        assert type(actual) in (float, int), path
        assert math.isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-12), path
    else:
        assert type(actual) is type(expected) and actual == expected, path


def verify_slab_direct_service(cases: dict[str, dict], reference: dict) -> None:
    expected_cases = reference["cases"]
    assert set(cases) == set(expected_cases)
    for name, case in cases.items():
        assert case["case"] == name
        result = case["result"]
        expected = expected_cases[name]["expected"]
        envelope = result["envelope"]
        assert result["workflow_id"] == "is456.slab.direct-service/v1"
        assert envelope["engineering_status"] == expected["status"]
        assert envelope["result_identity"]["input_hash"]
        assert (
            result["request"]["section"] == expected_cases[name]["request"]["section"]
        )
        assert (
            result["request"]["service_loads"]
            == expected_cases[name]["request"]["service_loads"]
        )
        if "issue" in expected:
            assert expected["issue"] in {issue["code"] for issue in envelope["issues"]}
            assert envelope["calculation_status"] == "NOT_EVALUATED"
            assert not result["calculation"]
            if expected["issue"] == "SLAB.SERVICE_REVISION_STALE":
                assert envelope["freshness_status"] == "STALE"
        else:
            assert envelope["calculation_status"] == "COMPLETED"
            _verify_service_values(
                result["calculation"],
                {key: value for key, value in expected.items() if key != "status"},
                name,
            )


def qualify(config: dict[str, Any]) -> dict[str, Any]:
    """Copy the public drivers to a neutral directory and retain their results."""
    repo = Path(config["repo"])
    output = Path(config["output"])
    drivers = Path.cwd() / "slab-footing-drivers"
    drivers.mkdir()
    examples = EXAMPLES.copy()
    fixture = drivers / Path(SLAB_DIRECT_SERVICE_FIXTURE).name
    release = _release(config["version"])
    retain_checks = release >= (0, 35)
    if release >= (0, 30):
        examples[SLAB_DIRECT_SERVICE_DRIVER] = SLAB_DIRECT_SERVICE_CASES
        examples[FLAT_SLAB_CONTROL_DRIVER] = FLAT_SLAB_CONTROL_CASES
        shutil.copyfile(repo / SLAB_DIRECT_SERVICE_FIXTURE, fixture)
    verifiers = {
        "slab_one_way_reference.py": partial(verify_slab, retain_checks=retain_checks),
        "isolated_footing_reference.py": verify_footing,
        "slab_coefficient_references.py": partial(
            verify_slab_coefficients, retain_checks=retain_checks
        ),
        FLAT_SLAB_CONTROL_DRIVER: verify_flat_slab_controls,
    }
    records = {}
    for name, cases in examples.items():
        driver = drivers / name
        shutil.copyfile(repo / "Python/examples" / name, driver)
        fixture_arg = (
            ["--fixture", str(fixture)] if name == SLAB_DIRECT_SERVICE_DRIVER else []
        )
        observed = {}
        for case in cases:
            completed = subprocess.run(
                [sys.executable, "-I", str(driver), "--case", case, *fixture_arg],
                cwd=drivers,
                capture_output=True,
                text=True,
                timeout=60,
            )
            if completed.returncode:
                raise ValueError(f"{name} {case} failed: {completed.stderr}")
            payload = json.loads(completed.stdout)
            assert payload["case"] == case
            observed[case] = payload
        if fixture_arg:
            verify_slab_direct_service(
                observed, json.loads(fixture.read_text(encoding="utf-8"))
            )
        else:
            verifiers[name](observed)
        filename = f"{driver.stem}.json"
        evidence = output / filename
        evidence.write_text(json.dumps(observed, indent=2, allow_nan=False) + "\n")
        records[name] = {
            "cases": list(cases),
            "driver_sha256": hashlib.sha256(driver.read_bytes()).hexdigest(),
            "evidence": filename,
            "evidence_sha256": hashlib.sha256(evidence.read_bytes()).hexdigest(),
        }
        if fixture_arg:
            records[name]["fixture_sha256"] = hashlib.sha256(
                fixture.read_bytes()
            ).hexdigest()
    return records
