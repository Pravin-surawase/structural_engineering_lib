"""
Test Suite for Torsion Module

Tests cover:
- Equivalent shear calculation (IS 456 Cl 41.3.1)
- Equivalent moment calculation (IS 456 Cl 41.4.2)
- Torsion shear stress calculation (IS 456 Cl 41.3)
- Complete torsion design (IS 456 Cl 41)
- Edge cases and validation
"""

import pytest

from structural_lib.codes.is456.beam.torsion import (
    TorsionResult,
    calculate_equivalent_moment,
    calculate_equivalent_shear,
    calculate_longitudinal_torsion_steel,
    calculate_torsion_shear_stress,
    calculate_torsion_stirrup_area,
    design_torsion,
)
from structural_lib.core.errors import DimensionError, MaterialError


class TestEquivalentShear:
    """Tests for equivalent shear calculation per IS 456 Cl 41.3.1."""

    def test_basic_calculation(self):
        """Ve = Vu + 1.6 × Tu / b"""
        # Vu = 100 kN, Tu = 10 kN·m, b = 300 mm
        # Ve = 100 + 1.6 × (10 × 1000) / 300 = 100 + 53.33 = 153.33 kN
        ve = calculate_equivalent_shear(vu_kn=100, tu_knm=10, b=300)
        expected = 100 + 1.6 * 10000 / 300
        assert ve == pytest.approx(expected, rel=0.01)

    def test_zero_torsion(self):
        """With Tu = 0, Ve = Vu."""
        ve = calculate_equivalent_shear(vu_kn=100, tu_knm=0, b=300)
        assert ve == pytest.approx(100, rel=0.01)

    def test_negative_shear_is_rejected(self):
        """The public action contract uses non-negative magnitudes."""
        with pytest.raises(ValueError, match="vu_kn must be >= 0"):
            calculate_equivalent_shear(vu_kn=-100, tu_knm=10, b=300)

    def test_zero_width_raises(self):
        """Zero beam width should raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_equivalent_shear(vu_kn=100, tu_knm=10, b=0)

    def test_negative_width_raises(self):
        """Negative beam width should raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_equivalent_shear(vu_kn=100, tu_knm=10, b=-300)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("vu_kn", True),
            ("vu_kn", float("nan")),
            ("tu_knm", float("inf")),
            ("b", True),
        ],
    )
    def test_rejects_non_finite_or_boolean_scalars(self, field, value):
        values = {"vu_kn": 100, "tu_knm": 10, "b": 300}
        values[field] = value

        with pytest.raises(ValueError, match=field):
            calculate_equivalent_shear(**values)


class TestEquivalentMoment:
    """Tests for equivalent moment calculation per IS 456 Cl 41.4.2."""

    def test_basic_calculation(self):
        """Me = Mu + Mt where Mt = Tu × (1 + D/b) / 1.7"""
        # Mu = 150 kN·m, Tu = 10 kN·m, d = 450 mm, b = 300 mm
        # D ≈ d + 50 = 500 mm
        # Mt = 10 × (1 + 500/300) / 1.7 = 10 × 2.67 / 1.7 = 15.69 kN·m
        # Me = 150 + 15.69 = 165.69 kN·m
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            me = calculate_equivalent_moment(mu_knm=150, tu_knm=10, d=450, b=300)
        D = 500
        mt = 10 * (1 + D / 300) / 1.7
        expected = 150 + mt
        assert me == pytest.approx(expected, rel=0.01)

    def test_explicit_d_mm(self):
        """Me with explicit D_mm uses actual overall depth, no deprecation warning."""
        import warnings

        # D_mm = 550 mm (different from d + 50 = 500)
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            me = calculate_equivalent_moment(
                mu_knm=150, tu_knm=10, d=450, b=300, D_mm=550
            )
        # Mt = 10 × (1 + 550/300) / 1.7
        mt = 10 * (1 + 550 / 300) / 1.7
        expected = 150 + mt
        assert me == pytest.approx(expected, rel=0.01)

    def test_d_mm_none_emits_deprecation_warning(self):
        """Omitting D_mm emits a DeprecationWarning."""
        import warnings

        with warnings.catch_warnings(record=True) as w:
            warnings.simplefilter("always")
            calculate_equivalent_moment(mu_knm=150, tu_knm=10, d=450, b=300)
            dep_warnings = [x for x in w if issubclass(x.category, DeprecationWarning)]
            assert len(dep_warnings) >= 1
            assert "D_mm not provided" in str(dep_warnings[0].message)

    def test_zero_torsion(self):
        """With Tu = 0, Me = Mu."""
        me = calculate_equivalent_moment(mu_knm=150, tu_knm=0, d=450, b=300, D_mm=500)
        assert me == pytest.approx(150, rel=0.01)

    def test_zero_width_raises(self):
        """Zero beam width should raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_equivalent_moment(mu_knm=150, tu_knm=10, d=450, b=0, D_mm=500)

    def test_zero_depth_raises(self):
        """Zero depth should raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_equivalent_moment(mu_knm=150, tu_knm=10, d=0, b=300, D_mm=500)


class TestTorsionShearStress:
    """Tests for equivalent shear stress calculation."""

    def test_basic_calculation(self):
        """τve = Ve / (b × d)"""
        # Ve = 153.33 kN, b = 300 mm, d = 450 mm
        # τve = 153.33 × 1000 / (300 × 450) = 1.136 N/mm²
        tv = calculate_torsion_shear_stress(ve_kn=153.33, b=300, d=450)
        expected = 153.33 * 1000 / (300 * 450)
        assert tv == pytest.approx(expected, rel=0.01)

    def test_zero_width_raises(self):
        """Zero beam width should raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_torsion_shear_stress(ve_kn=153.33, b=0, d=450)

    def test_zero_depth_raises(self):
        """Zero depth should raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_torsion_shear_stress(ve_kn=153.33, b=300, d=0)


class TestTorsionStirrupArea:
    """Tests for stirrup area calculation."""

    def test_torsion_component(self):
        """Test torsion component of stirrup area."""
        # Tu = 10 kN·m, b1 = 220 mm, d1 = 420 mm, fy = 500 N/mm²
        # Asv/sv (torsion) = Tu × 10⁶ / (b1 × d1 × 0.87 × fy)
        # = 10 × 10⁶ / (220 × 420 × 0.87 × 500) = 0.249 mm²/mm
        asv_torsion, _, _ = calculate_torsion_stirrup_area(
            tu_knm=10,
            vu_kn=0,  # No shear
            b=300,
            d=450,
            b1=220,
            d1=420,
            fy=500,
            tc=0.62,
        )
        expected = 10e6 / (220 * 420 * 0.87 * 500)
        assert asv_torsion == pytest.approx(expected, rel=0.01)

    def test_shear_component(self):
        """Test shear component of stirrup area."""
        # When Vu > Vc, shear reinforcement is needed
        asv_torsion, asv_shear, asv_total = calculate_torsion_stirrup_area(
            tu_knm=0,  # No torsion
            vu_kn=100,
            b=300,
            d=450,
            b1=220,
            d1=420,
            fy=500,
            tc=0.62,
        )
        assert asv_torsion == pytest.approx(0, abs=0.001)
        # Vus = Vu - Vc = 100×1000 - 0.62×300×450 = 100000 - 83700 = 16300 N
        # Asv/sv = Vus / (0.87 × fy × d) = 16300 / (0.87 × 500 × 450) = 0.083
        expected_shear = 100000 / (2.5 * 420 * 0.87 * 500)
        assert asv_shear == pytest.approx(expected_shear, rel=0.05)

    def test_zero_fy_raises(self):
        """Zero steel strength should raise MaterialError."""
        with pytest.raises(MaterialError):
            calculate_torsion_stirrup_area(
                tu_knm=10,
                vu_kn=100,
                b=300,
                d=450,
                b1=220,
                d1=420,
                fy=0,
                tc=0.62,
            )


class TestLongitudinalTorsionSteel:
    """Tests for longitudinal reinforcement for torsion."""

    def test_legacy_formula_requires_complete_code_basis(self):
        with pytest.raises(ValueError, match="TORSION_LONGITUDINAL_BASIS_REQUIRED"):
            calculate_longitudinal_torsion_steel(10, 100, 220, 420, 500, 150)

    def test_zero_fy_raises(self):
        """Zero steel strength should raise MaterialError."""
        with pytest.raises(MaterialError):
            calculate_longitudinal_torsion_steel(
                tu_knm=10, vu_kn=100, b1=220, d1=420, fy=0, sv=150
            )


class TestTorsionZeroDimensionGuards:
    """SM-3: torsion functions must reject b1=0, d1=0, d1<0."""

    def test_stirrup_area_b1_zero_raises(self):
        """calculate_torsion_stirrup_area(b1=0) must raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_torsion_stirrup_area(
                tu_knm=10,
                vu_kn=100,
                b=300,
                d=450,
                b1=0,
                d1=420,
                fy=500,
                tc=0.62,
            )

    def test_stirrup_area_d1_negative_raises(self):
        """calculate_torsion_stirrup_area(d1=-5) must raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_torsion_stirrup_area(
                tu_knm=10,
                vu_kn=100,
                b=300,
                d=450,
                b1=220,
                d1=-5,
                fy=500,
                tc=0.62,
            )

    def test_longitudinal_steel_b1_zero_raises(self):
        """calculate_longitudinal_torsion_steel(b1=0) must raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_longitudinal_torsion_steel(
                tu_knm=10,
                vu_kn=100,
                b1=0,
                d1=420,
                fy=500,
                sv=150,
            )

    def test_longitudinal_steel_d1_zero_raises(self):
        """calculate_longitudinal_torsion_steel(d1=0) must raise DimensionError."""
        with pytest.raises(DimensionError):
            calculate_longitudinal_torsion_steel(
                tu_knm=10,
                vu_kn=100,
                b1=220,
                d1=0,
                fy=500,
                sv=150,
            )


class TestDesignTorsion:
    """Tests for complete torsion design function."""

    def test_safe_section(self):
        """Test design of a safe section."""
        result = design_torsion(
            tu_knm=10,
            vu_kn=100,
            mu_knm=150,
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            stirrup_dia=8,
            pt=1.0,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        assert result.is_safe is True
        assert result.requires_closed_stirrups is True
        assert result.stirrup_spacing > 0
        assert result.stirrup_spacing <= 300  # Max spacing limit
        assert result.Al_torsion > 0
        assert result.Ve_kn > result.Vu_kn  # Ve should be greater than Vu

    def test_result_type(self):
        """Result should be TorsionResult dataclass."""
        result = design_torsion(
            tu_knm=10,
            vu_kn=100,
            mu_knm=150,
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        assert isinstance(result, TorsionResult)

    def test_equivalent_values(self):
        """Test that equivalent values are calculated correctly."""
        result = design_torsion(
            tu_knm=10,
            vu_kn=100,
            mu_knm=150,
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        # Ve = Vu + 1.6 × Tu/b = 100 + 1.6 × 10000/300 = 153.33 kN
        expected_ve = 100 + 1.6 * 10000 / 300
        assert result.Ve_kn == pytest.approx(expected_ve, rel=0.01)

    def test_high_torsion_unsafe(self):
        """Very high torsion should make section unsafe (τve > τc,max)."""
        result = design_torsion(
            tu_knm=100,  # Very high torsion
            vu_kn=200,
            mu_knm=300,
            b=200,  # Narrow beam
            D=400,
            d=350,
            fck=20,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(84.0, 284.0),
            d_opposite_mm=350.0,
        )
        # τve = Ve / (b × d) should be very high
        # τc,max for M20 = 2.8 N/mm²
        if result.tau_ve > result.tau_c_max:
            assert result.is_safe is False
            assert len(result.errors) > 0

    def test_zero_width_raises(self):
        """Zero beam width should raise DimensionError."""
        with pytest.raises(DimensionError):
            design_torsion(
                tu_knm=10,
                vu_kn=100,
                mu_knm=150,
                b=0,
                D=500,
                d=450,
                fck=25,
                fy=500,
                cover=40,
                corner_bar_centres_mm=(-116.0, 384.0),
                d_opposite_mm=450.0,
            )

    def test_zero_fck_raises(self):
        """Zero concrete strength should raise MaterialError."""
        with pytest.raises(MaterialError):
            design_torsion(
                tu_knm=10,
                vu_kn=100,
                mu_knm=150,
                b=300,
                D=500,
                d=450,
                fck=0,
                fy=500,
                cover=40,
                corner_bar_centres_mm=(184.0, 384.0),
                d_opposite_mm=450.0,
            )

    def test_zero_fy_raises(self):
        """Zero steel strength should raise MaterialError."""
        with pytest.raises(MaterialError):
            design_torsion(
                tu_knm=10,
                vu_kn=100,
                mu_knm=150,
                b=300,
                D=500,
                d=450,
                fck=25,
                fy=0,
                cover=40,
                corner_bar_centres_mm=(184.0, 384.0),
                d_opposite_mm=450.0,
            )

    def test_spacing_limits_applied(self):
        """Stirrup spacing should respect maximum limits."""
        result = design_torsion(
            tu_knm=5,  # Low torsion
            vu_kn=50,  # Low shear
            mu_knm=100,
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        # Check spacing limits
        assert result.stirrup_spacing <= 0.75 * 450  # 0.75d limit
        assert result.stirrup_spacing <= 300  # Absolute max

    def test_torsion_components_sum(self):
        """Total stirrup area should equal torsion + shear components."""
        result = design_torsion(
            tu_knm=10,
            vu_kn=100,
            mu_knm=150,
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        expected_total = result.Asv_torsion + result.Asv_shear
        assert result.Asv_total == pytest.approx(expected_total, rel=0.01)


class TestEdgeCases:
    """Edge case tests for torsion module."""

    def test_very_small_torsion(self):
        """Very small torsion should still produce valid result."""
        result = design_torsion(
            tu_knm=0.1,  # Very small torsion
            vu_kn=50,
            mu_knm=100,
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        assert result.is_safe is True
        assert result.stirrup_spacing > 0

    def test_zero_moment(self):
        """Zero applied moment should work (pure torsion+shear)."""
        result = design_torsion(
            tu_knm=10,
            vu_kn=100,
            mu_knm=0,  # Zero moment
            b=300,
            D=500,
            d=450,
            fck=25,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        assert result.is_safe is True
        assert result.Me_knm > 0  # Me should still be > 0 due to Mt

    def test_large_beam(self):
        """Large beam section should handle correctly."""
        result = design_torsion(
            tu_knm=50,
            vu_kn=300,
            mu_knm=500,
            b=600,
            D=1000,
            d=930,
            fck=30,
            fy=500,
            cover=50,
            corner_bar_centres_mm=(464.0, 864.0),
            d_opposite_mm=930.0,
        )
        assert result.is_safe is True
        assert result.stirrup_spacing > 0

    def test_high_grade_concrete(self):
        """High grade concrete should give higher tc_max."""
        result_m40 = design_torsion(
            tu_knm=20,
            vu_kn=150,
            mu_knm=200,
            b=300,
            D=500,
            d=450,
            fck=40,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        result_m20 = design_torsion(
            tu_knm=20,
            vu_kn=150,
            mu_knm=200,
            b=300,
            D=500,
            d=450,
            fck=20,
            fy=500,
            cover=40,
            corner_bar_centres_mm=(184.0, 384.0),
            d_opposite_mm=450.0,
        )
        assert result_m40.tau_c_max > result_m20.tau_c_max


@pytest.mark.parametrize(
    ("function", "kwargs", "field"),
    [
        (
            calculate_equivalent_moment,
            {"mu_knm": float("nan"), "tu_knm": 10, "d": 450, "b": 300},
            "mu_knm",
        ),
        (
            calculate_equivalent_moment,
            {
                "mu_knm": 150,
                "tu_knm": 10,
                "d": 450,
                "b": 300,
                "D_mm": float("nan"),
            },
            "D_mm",
        ),
        (
            calculate_torsion_shear_stress,
            {"ve_kn": float("nan"), "b": 300, "d": 450},
            "ve_kn",
        ),
        (
            calculate_torsion_stirrup_area,
            {
                "tu_knm": 10,
                "vu_kn": 100,
                "b": 300,
                "d": 450,
                "b1": 220,
                "d1": 420,
                "fy": 500,
                "tc": float("nan"),
            },
            "tc",
        ),
        (
            calculate_longitudinal_torsion_steel,
            {
                "tu_knm": 10,
                "vu_kn": 100,
                "b1": 220,
                "d1": 420,
                "fy": 500,
                "sv": float("nan"),
            },
            "sv",
        ),
    ],
)
def test_public_torsion_helpers_reject_non_finite_scalars(function, kwargs, field):
    with pytest.raises(ValueError, match=field):
        function(**kwargs)


@pytest.mark.parametrize(
    "field",
    [
        "tu_knm",
        "vu_kn",
        "mu_knm",
        "b",
        "D",
        "d",
        "fck",
        "fy",
        "cover",
        "stirrup_dia",
        "pt",
    ],
)
def test_design_torsion_rejects_nan_in_every_public_scalar(field):
    values = {
        "tu_knm": 10,
        "vu_kn": 100,
        "mu_knm": 150,
        "b": 300,
        "D": 500,
        "d": 450,
        "fck": 25,
        "fy": 500,
        "cover": 40,
        "stirrup_dia": 8,
        "pt": 1.0,
    }
    values[field] = float("nan")

    with pytest.raises(ValueError, match=field):
        design_torsion(**values)


@pytest.mark.parametrize(
    ("direct_field", "typed_field"), [("d", "d_mm"), ("d_opposite_mm", "d_opposite_mm")]
)
def test_torsion_face_depth_must_leave_room_for_cover_and_link(
    direct_field, typed_field
):
    from structural_lib.core.errors import DimensionError, InputContractError
    from structural_lib.design.is456 import torsion as facade

    direct = {
        "tu_knm": 45,
        "vu_kn": 50,
        "mu_knm": 0,
        "b": 300,
        "D": 500,
        "d": 450,
        "fck": 25,
        "fy": 415,
        "cover": 30,
        "stirrup_dia": 8,
        "pt": 0.5,
        "corner_bar_centres_mm": (200, 400),
        "d_opposite_mm": 450,
    }
    # Two 8 mm legs at the tightest 75 mm yield 1.3404 mm²/mm,
    # below the equivalent shear demand (290 - 66.15) / (0.87 × 415 × 450) × 1000.
    assert not design_torsion(**direct).is_safe
    direct["stirrup_dia"] = 10
    assert design_torsion(**direct).is_safe
    with pytest.raises(DimensionError, match=direct_field):
        design_torsion(**(direct | {direct_field: 490}))

    geometry = {
        "b_mm": 300,
        "D_mm": 500,
        "d_mm": 450,
        "clear_cover_mm": 30,
        "corner_bar_centres_b1_mm": 200,
        "corner_bar_centres_d1_mm": 400,
        "d_opposite_mm": 450,
    }
    request = {
        "identity": {
            "case_id": "ULS-1",
            "family_id": "torsion",
            "member_id": "T1",
            "source_reference": "Lab",
            "story": "F0",
        },
        "geometry": geometry,
        "actions": {"mu_knm": 0, "vu_kn": 50, "tu_knm": 45},
        "materials": {"fck_nmm2": 25, "fy_nmm2": 415},
        "reinforcement": {"stirrup_diameter_mm": 8, "tension_steel_percent": 0.5},
    }
    assert not facade.design(facade.load(request)).calculation.is_safe
    request["reinforcement"]["stirrup_diameter_mm"] = 10
    assert facade.design(facade.load(request)).calculation.is_safe
    with pytest.raises(InputContractError, match=typed_field):
        facade.load(request | {"geometry": geometry | {typed_field: 490}})
