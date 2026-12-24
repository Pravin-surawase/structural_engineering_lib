"""F02. IS 456 Figs. 21/23, Cl. 38.1 and independently integrated balance points."""

from __future__ import annotations

import math

import pytest

from structural_lib.codes.is456.column._common import calculate_puz_for_area
from structural_lib.codes.is456.column._strain_compatibility import (
    concrete_stress_at_strain,
)
from structural_lib.codes.is456.column.long_column import design_long_column
from structural_lib.codes.is456.common.validation import validate_material_grades
from structural_lib.codes.is456.materials import get_steel_stress, get_xu_max_d
from structural_lib.codes.is456.section_materials import (
    minimum_flexural_tension_strain,
    section_concrete_stress,
    section_steel_stress,
    steel_plateau_strain,
)
from structural_lib.core.data_types import ColumnReinforcementBar
from structural_lib.core.errors import MaterialError
from structural_lib.core.materials import Concrete, MaterialFactory, Steel
from structural_lib.services.column_api import (
    calculate_additional_moment_is456,
    design_column_axial_is456,
    design_column_is456,
    pm_interaction_curve_is456,
)


@pytest.mark.parametrize("fy", [250, 250.25, 250.5, 415, 450, 500, 550])
def test_elastic_proof_and_failure_strains(fy):
    elastic = fy / 200_000
    plateau = fy / 230_000 + (0 if fy < 250.5 else 0.002)
    assert Steel(fy).strain_at_yield == elastic
    custom = MaterialFactory().steel(fy=fy, es_modulus=195_000)
    assert custom.strain_at_yield == fy / 195_000
    assert steel_plateau_strain(fy) == pytest.approx(plateau, abs=1e-14)
    assert minimum_flexural_tension_strain(fy) == pytest.approx(
        0.002 + fy / 230_000, abs=1e-14
    )
    for sign in (-1, 1):
        strength = sign * fy * 20 / 23
        below = section_steel_stress(sign * (plateau - 1e-10), fy)
        assert abs(below) < abs(strength)
        assert get_steel_stress(sign * (plateau + 1e-10), fy) == pytest.approx(
            strength, abs=1e-10
        )


def test_unknown_material_code_cannot_silently_use_is456_defaults():
    with pytest.raises(ValueError, match="IS465"):
        MaterialFactory("IS465")


def test_material_defaults_survive_the_column_record():
    assert Concrete(25).Ec == 25000
    assert Concrete(25, Ec=31000).Ec == 31000
    for steel in (Steel(415), MaterialFactory().steel(fy=415, grade="Fe500")):
        bar = ColumnReinforcementBar(0, 0, 1000, steel)
        assert bar.to_dict()["material"] == {
            "fy_nmm2": 415,
            "grade": "Fe415",
            "es_nmm2": 200000,
        }
    assert MaterialFactory().steel(fy=250.25).steel_type == "fy250.25"


@pytest.mark.parametrize("bad", [True, 0, -1, math.nan, math.inf, -math.inf])
def test_no_strength_or_modulus_from_invalid_materials(bad):
    with pytest.raises(ValueError, match="fy"):
        Steel(bad)
    with pytest.raises(ValueError, match="Es"):
        Steel(415, Es=bad)
    with pytest.raises(ValueError, match="Es"):
        MaterialFactory().steel(grade="Fe500", es_modulus=bad)
    with pytest.raises(ValueError, match="Ec"):
        Concrete(25, Ec=bad)


@pytest.mark.parametrize("bad", [True, None, "0.002", math.nan, math.inf, -math.inf])
def test_invalid_strain_cannot_become_a_design_stress(bad):
    for fn, grade in (
        (get_steel_stress, 415),
        (section_steel_stress, 415),
        (section_concrete_stress, 25),
        (concrete_stress_at_strain, 25),
    ):
        with pytest.raises(ValueError, match="strain"):
            fn(bad, grade)


@pytest.mark.parametrize("fck", [15, 25, 60, 80])
def test_concrete_ignores_tension_and_retains_unrounded_peak(fck):
    peak = 67 * fck / 150
    for strain in (-0.0035, 0, 0.001, 0.0019999, 0.002, 0.0020001, 0.0035):
        deficit = max(0, 1 - 500 * max(0, strain))
        expected = peak * (1 - deficit**2)
        assert section_concrete_stress(strain, fck) == pytest.approx(
            expected, abs=1e-12
        )
        assert concrete_stress_at_strain(strain, fck) == pytest.approx(
            expected, abs=1e-12
        )


# Decimal, 56 digits. At first design plateau x = 450*0.0035/(0.0035+|et|).
# Simpson integration on [0,3x/7] and [3x/7,x] is exact for this piecewise
# cubic first moment. Add 1500 mm² at 50 and 450 mm, subtract displaced concrete.
# Signed moments are about mid-depth. See engineering-verification.md#f02-results.
@pytest.mark.parametrize(
    ("fy", "xu_limit", "axial_kn", "moment_knm"),
    [
        (250, 0.53, 914.422985782, 226.880203590),
        (250.25, 0.53, 914.202380952, 227.018496912),
        (250.499999, 0.53, 913.981881507, 227.156771040),
        (250.5, 0.5311339330088358, 628.922042631, 224.439218522),
        (415, 0.48, 551.694296535, 303.650084447),
        (450, 0.46932618169627893, 531.466880123, 319.387682546),
        (500, 0.46, 499.678737733, 341.116780535),
        (550, 0.4434589800443459, 464.577640020, 361.998881073),
    ],
)
def test_column_balance_and_separate_sizing_limit(fy, xu_limit, axial_kn, moment_knm):
    result = pm_interaction_curve_is456(300, 500, 25, fy, 3000, 50)
    assert result.Pu_bal_kN == pytest.approx(axial_kn, abs=1e-6)
    assert result.Mu_bal_kNm == pytest.approx(moment_knm, abs=1e-7)
    assert get_xu_max_d(fy) == pytest.approx(xu_limit, abs=1e-14)


@pytest.mark.parametrize(
    ("fc", "fy"),
    [(14.999999, 415), (80.000001, 415), (25, 249.999999), (25, 550.000001)],
)
def test_section_domain_applies_before_column_decisions(fc, fy):
    with pytest.raises(MaterialError):
        validate_material_grades(fc, fy)
    with pytest.raises(MaterialError):
        design_column_axial_is456(fc, fy, 150000, 3000)
    with pytest.raises(MaterialError):
        pm_interaction_curve_is456(300, 500, fc, fy, 3000, 50)
    with pytest.raises(MaterialError):
        calculate_additional_moment_is456(500, 300, 500, 6300, 5000, fc, fy, 3000, 50)
    with pytest.raises(MaterialError):
        design_long_column(
            500,
            20,
            40,
            10,
            20,
            300,
            500,
            6300,
            5000,
            fc,
            fy,
            3000,
            50,
            l_unsupported_mm=6300,
        )
    with pytest.raises(ValueError):
        calculate_puz_for_area(150000, fc, fy, 3000)
    with pytest.raises(ValueError):
        if fc != 25:
            section_concrete_stress(0.001, fc)
        else:
            section_steel_stress(0.001, fy)


@pytest.mark.parametrize("fc", [60, 60.000001, 80])
def test_short_and_long_screens_keep_material_warning_once(fc):
    for length in (3000, 10000):
        result = design_column_is456(
            500, 100, 0, 300, 500, length, fck_nmm2=fc, fy_nmm2=415, Asc_mm2=3000
        )
        assert sum("M60" in w for w in result["warnings"]) == int(fc > 60)
