"""Source-equation references across the declared public family journeys.

Expected values come from the adjacent independent, production-free generator.
The frozen fixture is consumed without SciPy; public outputs never regenerate it.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import json
import math
import sys
from copy import deepcopy
from pathlib import Path

import pytest

pytestmark = pytest.mark.repo_only

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(__file__).resolve().parents[1] / "data/benchmark_vectors"
INPUTS = json.loads((DATA / "family_review_inputs.json").read_text())["cases"]
REFERENCES = json.loads((DATA / "family_review_reference.json").read_text())["cases"]
SPEC = importlib.util.spec_from_file_location(
    "s4_family_recipes", ROOT / "scripts/verify_lib_pro_013_f0_family_artifact.py"
)
assert SPEC and SPEC.loader
RECIPES = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = RECIPES
SPEC.loader.exec_module(RECIPES)


def test_reference_population_and_frozen_inputs_match_public_recipes():
    recipes = RECIPES.recipe_specs()
    assert len(recipes) == len(INPUTS) == len(REFERENCES) == 13
    assert [r.journey_id for r in recipes] == [r["journey_id"] for r in REFERENCES]
    for recipe, frozen, reference in zip(recipes, INPUTS, REFERENCES, strict=True):
        assert recipe.payload == frozen["request"]
        encoded = json.dumps(recipe.payload, sort_keys=True, separators=(",", ":"))
        assert (
            hashlib.sha256(encoded.encode()).hexdigest() == reference["request_sha256"]
        )
        assert reference["source_clauses"] and reference["independent_method"]


@pytest.mark.parametrize("index", range(13), ids=[r["journey_id"] for r in REFERENCES])
def test_public_design_agrees_with_independent_source_equations(index):
    recipe = RECIPES.recipe_specs()[index]
    reference = REFERENCES[index]
    module = importlib.import_module(recipe.module)
    result = getattr(module, recipe.operation)(
        getattr(module, recipe.loader)(recipe.payload)
    )
    actual = result.to_dict()
    assert (
        actual["envelope"]["engineering_status"]
        == reference["expected_engineering_status"]
    )
    assert actual["envelope"]["qualified_review_required"] is True
    for metric in reference["metrics"]:
        value = actual
        for key in metric["path"].split("."):
            value = value[int(key)] if isinstance(value, list) else value[key]
        assert metric["unit"]
        assert math.isfinite(value)
        assert value == pytest.approx(
            metric["expected"],
            abs=metric["absolute_tolerance"],
            rel=metric["relative_tolerance"],
        ), f"{recipe.journey_id} {metric['path']} [{metric['unit']}]"
    json.dumps(actual, allow_nan=False)


def test_fe500_strap_cannot_pass_between_415_and_500_stirrup_capacities():
    """Cl40.4 false-PASS reproducer: all other bounded checks remain passing."""
    from structural_lib.design.is456 import strap_footing

    recipe = RECIPES.recipe_specs()[-1]
    payload = deepcopy(recipe.payload)
    payload["geometry_topology"].update(
        strap_effective_depth_mm=700, strap_overall_depth_mm=800
    )
    payload["actions"].update(
        service_exterior_column_load_kn=400,
        service_interior_column_load_kn=725.8413461538462,
        service_clear_strap_line_load_kn_per_m=100,
        factored_exterior_column_load_kn=600,
        factored_interior_column_load_kn=1088.7620192307693,
        factored_clear_strap_line_load_kn_per_m=150,
        allowable_gross_bearing_pressure_kn_per_m2=1000,
    )
    # At the exterior face M = -119.351 kNm, V = 300.541 kN. The original
    # 6T25 top row resists that shear. The 4T16 bottom row starts working
    # at s = 446.978 mm, where V has dropped to 233.494 kN. Applying 4T16
    # at the exterior face used to create a spurious failure in this case.
    original = strap_footing.design(strap_footing.load(payload)).to_dict()
    top, bottom = original["calculation"]["strength"]["shear_checks"]
    assert top["tension_face"] == "top" and bottom["tension_face"] == "bottom"
    assert top["factored_shear_demand_kn"] == pytest.approx(300.54086538)
    assert bottom["factored_shear_demand_kn"] == pytest.approx(233.49416118)
    assert top["stirrup_carried_shear_required_kn"] == pytest.approx(85.07405823)
    assert bottom["stirrup_carried_shear_required_kn"] == pytest.approx(109.65434363)
    # ST2. Four T12 side bars at 250 occupy 762 mm inside only 680 mm.
    # Retain the original failure and isolate shear with a fitting schedule.
    original_strength = original["calculation"]["strength"]
    assert top["stirrup_strength_is_safe"] and bottom["stirrup_strength_is_safe"]
    assert not top["is_safe"] and not bottom["is_safe"]
    assert not original_strength["side_face"]["row_fit_is_possible"]
    assert original["envelope"]["engineering_status"] == "FAIL"
    payload["materials_reinforcement"].update(
        top_row_from_top_mm=100,
        bottom_row_from_top_mm=700,
        first_side_row_from_top_mm=150,
        side_face_vertical_spacing_mm=165,
    )
    repaired = strap_footing.design(strap_footing.load(payload)).to_dict()
    assert repaired["calculation"]["strength"]["shear_checks"] == [
        dict(row, is_safe=True) for row in original_strength["shear_checks"]
    ]
    assert repaired["envelope"]["engineering_status"] == "PASS"

    # With 4T16 on both faces Table 19 now gives Vc = 123.840 kN at
    # the exterior face. Only the stirrup grade cap causes failure.
    payload["materials_reinforcement"].update(top_bar_count=4, top_bar_diameter_mm=16)
    actual = strap_footing.design(strap_footing.load(payload)).to_dict()
    strength = actual["calculation"]["strength"]
    shear = strength["shear"]
    assert shear["tension_face"] == "top" and strength["shear_checks"][1]["is_safe"]
    assert shear["concrete_shear_capacity_kn"] == pytest.approx(123.83981755)
    # Source cap: two vertical T10 legs, d700, s250, fy_design415.
    expected_capacity = 0.87 * 415 * (2 * math.pi * 10**2 / 4) * 700 / 250 / 1000
    assert shear["stirrup_shear_capacity_provided_kn"] == pytest.approx(
        expected_capacity
    )
    assert (
        expected_capacity
        < shear["stirrup_carried_shear_required_kn"]
        < expected_capacity * 500 / 415
    )
    assert shear["minimum_stirrup_area_is_safe"]
    assert shear["maximum_stress_is_safe"] and shear["stirrup_spacing_is_safe"]
    assert strength["flexure"]["is_safe"] and strength["side_face"]["is_safe"]
    assert shear["stirrup_strength_is_safe"] is False
    assert actual["envelope"]["engineering_status"] == "FAIL"
