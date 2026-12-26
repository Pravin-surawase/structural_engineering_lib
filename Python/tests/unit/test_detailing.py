"""
Test Suite for Detailing Module

Tests cover:
- Development length calculations (IS 456 Cl 26.2.1)
- Lap length calculations (IS 456 Cl 26.2.5)
- Bar spacing checks (IS 456 Cl 26.3)
- Bar arrangement selection
- Complete beam detailing
"""

import pytest

from structural_lib.api import detail_beam_is456
from structural_lib.codes.is456.beam.detailing import evaluate_tension_bar_anchorage_v1
from structural_lib.core.errors import ConfigurationError
from structural_lib.detailing import (
    BarArrangement,
    calculate_bar_spacing,
    calculate_development_length,
    calculate_lap_length,
    check_min_spacing,
    check_side_face_reinforcement,
    create_beam_detailing,
    format_bar_callout,
    format_stirrup_callout,
    get_bond_stress,
    get_stirrup_legs,
    select_bar_arrangement,
)


class TestBondStress:
    """Tests for bond stress lookup."""

    def test_m20_deformed(self):
        """M20 deformed bar: τbd = 1.92 N/mm²"""
        tau = get_bond_stress(20, "deformed")
        assert tau == pytest.approx(1.92, rel=0.01)

    def test_m25_deformed(self):
        """M25 deformed bar: τbd = 2.24 N/mm²"""
        tau = get_bond_stress(25, "deformed")
        assert tau == pytest.approx(2.24, rel=0.01)

    def test_m30_deformed(self):
        """M30 deformed bar: τbd = 2.40 N/mm²"""
        tau = get_bond_stress(30, "deformed")
        assert tau == pytest.approx(2.40, rel=0.01)

    def test_m20_plain(self):
        """M20 plain bar: τbd = 1.2 N/mm² (1.92/1.6)"""
        tau = get_bond_stress(20, "plain")
        assert tau == pytest.approx(1.2, rel=0.01)

    def test_intermediate_grade_uses_lower(self):
        """M22 should use M20 values (nearest lower)."""
        tau = get_bond_stress(22, "deformed")
        assert tau == pytest.approx(1.92, rel=0.01)

    @pytest.mark.parametrize("fck", [40, 45, 50, 60])
    @pytest.mark.parametrize("bar_type,expected", [("plain", 1.9), ("deformed", 3.04)])
    def test_m40_and_above_uses_one_source_row(self, fck, bar_type, expected):
        # Controlled IS 456:2000 Cl 26.2.1.1, printed p43: M40 and above.
        assert get_bond_stress(fck, bar_type) == pytest.approx(
            expected, rel=0, abs=1e-12
        )

    @pytest.mark.parametrize("fck", [40, 45, 50, 60])
    def test_high_grade_concrete_cannot_shorten_anchorage_below_source(self, fck):
        result = evaluate_tension_bar_anchorage_v1(
            bar_dia=20,
            fck=fck,
            fy=500,
            available_straight_length_mm=680,
            arrangement="straight",
        )
        # Independently: 20 * 435 / (4 * 1.9 * 1.6), in mm.
        assert result.required_development_length_mm == pytest.approx(
            715.4605263157895, abs=1e-9
        )
        assert result.shortfall_mm == pytest.approx(35.4605263157895, rel=0, abs=1e-9)
        assert not result.is_adequate

    @pytest.mark.parametrize("fck", [True, float("nan"), float("inf")])
    def test_rejects_invalid_concrete_strength_type(self, fck):
        with pytest.raises(ValueError, match="fck"):
            get_bond_stress(fck)

    def test_rejects_unknown_bar_type(self):
        with pytest.raises(ValueError, match="bar_type"):
            get_bond_stress(25, "invented")


class TestDevelopmentLength:
    """Tests for development length calculation."""

    def test_16mm_m25_fe500(self):
        """
        16mm bar, M25, Fe500:
        Ld = (16 × 0.87 × 500) / (4 × 2.24) = 776 mm
        Simplified: ~40φ = 640 mm (approx)
        """
        ld = calculate_development_length(16, 25, 500)
        # φ × σs / (4 × τbd) = 16 × 0.87 × 500 / (4 × 2.24)
        expected = (16 * 0.87 * 500) / (4 * 2.24)
        assert ld == pytest.approx(expected, abs=5)

    def test_20mm_m20_fe500(self):
        """20mm bar, M20, Fe500."""
        ld = calculate_development_length(20, 20, 500)
        expected = (20 * 0.87 * 500) / (4 * 1.92)
        assert ld == pytest.approx(expected, abs=5)

    def test_12mm_m30_fe415(self):
        """12mm bar, M30, Fe415."""
        ld = calculate_development_length(12, 30, 415)
        expected = (12 * 0.87 * 415) / (4 * 2.40)
        assert ld == pytest.approx(expected, abs=5)

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("bar_dia", True),
            ("bar_dia", float("nan")),
            ("fck", float("inf")),
            ("fy", True),
            ("stress_ratio", float("nan")),
        ],
    )
    def test_rejects_non_finite_or_boolean_scalars(self, field, value):
        values = {
            "bar_dia": 16,
            "fck": 25,
            "fy": 500,
            "stress_ratio": 0.87,
        }
        values[field] = value

        with pytest.raises(ValueError, match=field):
            calculate_development_length(**values)


class TestLapLength:
    """Tests for lap splice length calculation."""

    def test_tension_lap_50_percent(self):
        """Tension lap with ≤50% bars spliced: α = 1.0"""
        ld = calculate_development_length(16, 25, 500)
        lap = calculate_lap_length(16, 25, 500, splice_percent=50)
        assert lap == pytest.approx(ld, abs=5)

    def test_tension_lap_more_than_50_percent(self):
        """Tension lap with >50% bars spliced: α = 1.3"""
        ld = calculate_development_length(16, 25, 500)
        lap = calculate_lap_length(16, 25, 500, splice_percent=75)
        assert lap == pytest.approx(1.3 * ld, abs=5)

    def test_seismic_lap(self):
        """Seismic lap: α = 1.5"""
        ld = calculate_development_length(16, 25, 500)
        lap = calculate_lap_length(16, 25, 500, is_seismic=True)
        assert lap == pytest.approx(1.5 * ld, abs=5)

    def test_compression_lap_uses_compression_bond_stress(self):
        assert calculate_lap_length(16, 25, 415, in_tension=False) == 516

    @pytest.mark.parametrize(("in_tension", "expected_mm"), [(True, 480), (False, 384)])
    def test_lap_length_has_a_bar_diameter_minimum(self, in_tension, expected_mm):
        assert calculate_lap_length(16, 40, 250, in_tension=in_tension) == expected_mm


class TestBarSpacing:
    """Tests for bar spacing calculations."""

    def test_basic_spacing(self):
        """3 bars of 16mm in 230mm beam."""
        # Available = 230 - 2*(25+8) - 16 = 230 - 66 - 16 = 148
        # Spacing = 148 / 2 = 74 mm
        spacing = calculate_bar_spacing(230, 25, 8, 16, 3)
        assert spacing == pytest.approx(74, abs=2)

    def test_single_bar(self):
        """Single bar should raise ConfigurationError (can't calculate spacing)."""
        with pytest.raises(ConfigurationError, match="Bar count must be > 1"):
            calculate_bar_spacing(230, 25, 8, 16, 1)

    def test_min_spacing_ok(self):
        """Spacing > min is valid."""
        is_valid, _ = check_min_spacing(60, 16)
        assert is_valid is True

    def test_min_spacing_fail(self):
        """Spacing < min is invalid."""
        is_valid, msg = check_min_spacing(20, 25)
        assert is_valid is False
        assert "FAIL" in msg

    def test_min_spacing_uses_clear_distance_not_center_distance(self):
        """The clause minimum applies after subtracting the bar diameter."""
        is_valid, msg = check_min_spacing(40, 16, 20)
        assert is_valid is False
        assert "Clear spacing 24 mm" in msg

        is_valid, msg = check_min_spacing(41, 16, 20)
        assert is_valid is True
        assert "clear 25 mm" in msg

    def test_spacing_is_not_rounded_across_clear_distance_boundary(self):
        """A 24.6 mm clear gap must not become 25 mm through rounding."""
        center_spacing = calculate_bar_spacing(163.2, 25, 8, 16, 3)

        assert center_spacing == pytest.approx(40.6)
        is_valid, msg = check_min_spacing(center_spacing, 16, 20)
        assert is_valid is False
        assert "Clear spacing 24.6 mm" in msg


class TestBarArrangement:
    """Tests for bar arrangement selection."""

    def test_small_area_uses_12mm(self):
        """Small area should use 12mm bars."""
        arr = select_bar_arrangement(300, 230, 25)
        assert arr.diameter == 12
        assert arr.count >= 2

    def test_medium_area_uses_16mm(self):
        """Medium area should use 16mm bars."""
        arr = select_bar_arrangement(800, 230, 25)
        assert arr.diameter == 16

    def test_large_area_uses_20mm(self):
        """Large area should use 20mm bars."""
        arr = select_bar_arrangement(1500, 300, 30)
        assert arr.diameter == 20

    def test_min_two_bars(self):
        """Should always provide at least 2 bars."""
        arr = select_bar_arrangement(100, 230, 25)
        assert arr.count >= 2

    def test_area_provided_sufficient(self):
        """Provided area should meet or exceed required."""
        arr = select_bar_arrangement(1000, 300, 30)
        assert arr.area_provided >= 1000

    def test_spacing_rechecked_after_layering_or_dia_change(self):
        """If one-layer spacing fails, selection should re-check and improve."""
        arr = select_bar_arrangement(
            ast_required=2000,
            b=250,
            cover=25,
            stirrup_dia=8,
            preferred_dia=12,
            max_layers=2,
        )
        assert arr.layers == 2
        is_valid, _ = check_min_spacing(arr.spacing, arr.diameter)
        assert is_valid is True

    def test_callout_format(self):
        """Callout should be in standard format."""
        arr = BarArrangement(3, 16, 603, 60, 1)
        assert arr.callout() == "3-16φ"


class TestStirrupLegs:
    """Tests for stirrup leg determination."""

    def test_narrow_beam(self):
        """Narrow beam (≤300) uses 2 legs."""
        assert get_stirrup_legs(230) == 2

    def test_medium_beam(self):
        """Medium beam (300-450) uses 2 legs."""
        assert get_stirrup_legs(400) == 2

    def test_wide_beam(self):
        """Wide beam (>450) uses 4 legs."""
        assert get_stirrup_legs(500) == 4

    def test_very_wide_beam(self):
        """Very wide beam (>600) uses 6 legs."""
        assert get_stirrup_legs(700) == 6


class TestFormatHelpers:
    """Tests for formatting functions."""

    def test_bar_callout(self):
        assert format_bar_callout(3, 16) == "3-16φ"
        assert format_bar_callout(4, 20) == "4-20φ"

    def test_stirrup_callout(self):
        assert format_stirrup_callout(2, 8, 150) == "2L-8φ@150 c/c"
        assert format_stirrup_callout(4, 10, 200) == "4L-10φ@200 c/c"


class TestBeamDetailingResult:
    """Tests for complete beam detailing."""

    def test_public_detailing_reports_infeasible_bottom_bar_spacing(self):
        result = detail_beam_is456(
            units="IS456",
            beam_id="LAB-B1",
            story="LAB",
            b_mm=130,
            D_mm=500,
            span_mm=4000,
            cover_mm=25,
            fck_nmm2=25,
            fy_nmm2=500,
            ast_start_mm2=300,
            ast_mid_mm2=300,
            ast_end_mm2=300,
            asc_start_mm2=100,
            asc_mid_mm2=100,
            asc_end_mm2=100,
            stirrup_dia_mm=8,
            preferred_tension_bar_dia_mm=20,
            preferred_compression_bar_dia_mm=12,
        )

        assert result.is_valid is False
        assert result.remarks.split("; ") == [
            "Detailing has spacing violations",
            "bot_start: FAIL: Clear spacing 0 mm from 32 mm c/c < min 32 mm",
            "bot_mid: FAIL: Clear spacing 0 mm from 32 mm c/c < min 32 mm",
            "bot_end: FAIL: Clear spacing 0 mm from 32 mm c/c < min 32 mm",
        ]

    def test_basic_detailing(self):
        """Create detailing for a typical beam."""
        result = create_beam_detailing(
            beam_id="B1",
            story="S1",
            b=230,
            D=450,
            span=4000,
            cover=25,
            fck=25,
            fy=500,
            ast_start=800,
            ast_mid=1200,
            ast_end=800,
        )

        assert result.is_valid is True
        assert result.beam_id == "B1"
        assert result.ld_tension > 0
        assert result.lap_length >= result.ld_tension
        assert len(result.top_bars) == 3
        assert len(result.bottom_bars) == 3
        assert len(result.stirrups) == 3
        assert "0.25" in result.remarks

    def test_seismic_lap_longer(self):
        """Seismic detailing should have longer lap."""
        non_seismic = create_beam_detailing(
            beam_id="B1",
            story="S1",
            b=230,
            D=450,
            span=4000,
            cover=25,
            fck=25,
            fy=500,
            ast_start=800,
            ast_mid=1200,
            ast_end=800,
            is_seismic=False,
        )

        seismic = create_beam_detailing(
            beam_id="B1",
            story="S1",
            b=230,
            D=450,
            span=4000,
            cover=25,
            fck=25,
            fy=500,
            ast_start=800,
            ast_mid=1200,
            ast_end=800,
            is_seismic=True,
        )

        assert seismic.lap_length > non_seismic.lap_length

    def test_stirrup_zones(self):
        """Stirrups should have different zones."""
        result = create_beam_detailing(
            beam_id="B1",
            story="S1",
            b=230,
            D=450,
            span=4000,
            cover=25,
            fck=25,
            fy=500,
            ast_start=800,
            ast_mid=1200,
            ast_end=800,
            stirrup_spacing_start=150,
            stirrup_spacing_mid=200,
            stirrup_spacing_end=150,
        )

        assert result.stirrups[0].spacing == 150  # Start
        assert result.stirrups[1].spacing == 200  # Mid
        assert result.stirrups[2].spacing == 150  # End


class TestSideFaceReinforcement:
    """Tests for side-face reinforcement check (IS 456 Cl 26.5.1.3)."""

    def test_not_required_for_small_depth(self):
        """Side-face reinforcement not required when D ≤ 750 mm."""
        is_required, area, spacing = check_side_face_reinforcement(
            D=500, b=230, cover=25
        )
        assert is_required is False
        assert area == 0.0
        assert spacing == 0.0

    def test_not_required_at_threshold(self):
        """Side-face reinforcement not required exactly at D = 750 mm."""
        is_required, area, spacing = check_side_face_reinforcement(
            D=750, b=230, cover=25
        )
        assert is_required is False
        assert area == 0.0
        assert spacing == 0.0

    def test_required_above_threshold(self):
        """Side-face reinforcement required when D > 750 mm."""
        is_required, area, spacing = check_side_face_reinforcement(
            D=800, b=300, cover=40
        )
        assert is_required is True
        assert area > 0
        assert spacing == 300.0

    def test_area_calculation_800mm_depth(self):
        """
        Test area calculation for D=800mm, b=300mm, cover=40mm.

        Web area = 300 * 800 = 240,000 mm²
        Required total area = 0.1%; each face receives half = 120 mm²
        """
        is_required, area, spacing = check_side_face_reinforcement(
            D=800, b=300, cover=40
        )

        # Expected calculation
        web_area = 300 * 800
        expected_area = 0.0005 * web_area

        assert is_required is True
        assert area == pytest.approx(expected_area, abs=0.5)
        assert spacing == 300.0

    def test_area_calculation_1000mm_depth(self):
        """
        Test area calculation for D=1000mm, b=400mm, cover=50mm.

        Web area = 400 * 1000 = 400,000 mm²
        Required area per face = 0.05% = 200 mm²
        """
        is_required, area, spacing = check_side_face_reinforcement(
            D=1000, b=400, cover=50
        )

        web_area = 400 * 1000
        expected_area = 0.0005 * web_area

        assert is_required is True
        assert area == pytest.approx(expected_area, abs=0.5)
        assert spacing == 300.0

    def test_typical_beam_750mm_boundary(self):
        """Test at exact 750mm boundary (not required)."""
        is_required, area, spacing = check_side_face_reinforcement(
            D=750, b=300, cover=30
        )
        assert is_required is False

    def test_typical_beam_751mm_just_above(self):
        """Test just above 750mm threshold (required)."""
        is_required, area, spacing = check_side_face_reinforcement(
            D=751, b=300, cover=30
        )

        web_area = 300 * 751
        expected_area = 0.0005 * web_area

        assert is_required is True
        assert area == pytest.approx(expected_area, abs=0.5)
        assert spacing == 300.0

    def test_large_depth_beam(self):
        """Test for a deep transfer beam (D=1500mm)."""
        is_required, area, spacing = check_side_face_reinforcement(
            D=1500, b=600, cover=50
        )

        web_area = 600 * 1500
        expected_area = 0.0005 * web_area

        assert is_required is True
        assert area == pytest.approx(expected_area, abs=0.5)
        assert spacing == 300.0

    def test_spacing_is_lesser_of_300mm_and_web_thickness(self):
        _, _, spacing1 = check_side_face_reinforcement(D=800, b=300, cover=40)
        _, _, spacing2 = check_side_face_reinforcement(D=1200, b=230, cover=50)
        _, _, spacing3 = check_side_face_reinforcement(D=2000, b=600, cover=60)

        assert spacing1 == 300.0
        assert spacing2 == 230.0
        assert spacing3 == 300.0

    def test_torsion_distribution_preserves_corner_geometry_and_side_faces(self):
        result = create_beam_detailing(
            beam_id="T1",
            story="GF",
            b=300,
            D=500,
            span=3000,
            cover=40,
            fck=25,
            fy=500,
            ast_start=283.02,
            ast_mid=283.02,
            ast_end=283.02,
            asc_start=226.44,
            asc_mid=226.44,
            asc_end=226.44,
            stirrup_dia=8,
            stirrup_spacing_start=75,
            stirrup_spacing_mid=75,
            stirrup_spacing_end=75,
            preferred_tension_bar_dia=20,
            preferred_compression_bar_dia=16,
            stirrup_legs=2,
            torsion_primary_required=283.02,
            torsion_opposite_required=226.44,
            torsion_max_stirrup_spacing=75,
            side_face_bar_dia=16,
        )

        assert result.torsion is not None
        assert all(item.callout() == "2-20φ" for item in result.bottom_bars)
        assert all(item.callout() == "2-16φ" for item in result.top_bars)
        assert result.torsion.corner_bars_enclosed
        assert result.torsion.full_span_corner_bars
        assert result.torsion.closed_stirrups
        side = result.torsion.side_face_bars
        assert side is not None
        assert side.count_each_face == 1
        assert side.area_required_each_face == 75.0
        assert side.area_provided_each_face == pytest.approx(201.1, abs=0.1)
        assert side.spacing == 193.0
        assert side.max_spacing == 300.0


# =============================================================================
# Tests for Anchorage Functions (IS 456 Cl 26.2.2)
# =============================================================================


class TestMinBendRadius:
    """Tests for minimum bend radius per IS 456 Cl 26.2.2.1."""

    def test_small_deformed_bar(self):
        """Bars ≤ 25mm: 2φ internal radius."""
        from structural_lib.detailing import get_min_bend_radius

        assert get_min_bend_radius(16, "deformed") == 32  # 2 × 16
        assert get_min_bend_radius(20, "deformed") == 40  # 2 × 20
        assert get_min_bend_radius(25, "deformed") == 50  # 2 × 25

    def test_large_deformed_bar(self):
        """Bars > 25mm: 3φ internal radius."""
        from structural_lib.detailing import get_min_bend_radius

        assert get_min_bend_radius(32, "deformed") == 96  # 3 × 32

    def test_plain_bar(self):
        """Plain bars always use 2φ radius."""
        from structural_lib.detailing import get_min_bend_radius

        assert get_min_bend_radius(32, "plain") == 64  # 2 × 32

    def test_invalid_diameter(self):
        """Should raise MaterialError for invalid diameter."""
        from structural_lib.core.errors import MaterialError
        from structural_lib.detailing import get_min_bend_radius

        with pytest.raises(MaterialError):
            get_min_bend_radius(0)
        with pytest.raises(MaterialError):
            get_min_bend_radius(-10)


class TestStandardHook:
    """Tests for standard hook dimensions per IS 456 Cl 26.2.2."""

    def test_180_hook_deformed_16mm(self):
        """180° hook for 16mm deformed bar."""
        from structural_lib.detailing import calculate_standard_hook

        hook = calculate_standard_hook(16, "180", "deformed")
        assert hook.hook_type == "180"
        assert hook.bar_dia == 16
        assert hook.internal_radius == 32  # 2 × 16
        assert hook.extension == 65  # max(4×16=64, 65) = 65
        assert hook.equivalent_length == 256  # Standard U-hook = 16φ

    def test_90_hook_extension(self):
        """90° hook has 12φ extension."""
        from structural_lib.detailing import calculate_standard_hook

        hook = calculate_standard_hook(20, "90", "deformed")
        assert hook.hook_type == "90"
        assert hook.extension == 240  # 12 × 20

    def test_135_hook_seismic(self):
        """135° hook with 6φ extension (seismic)."""
        from structural_lib.detailing import calculate_standard_hook

        hook = calculate_standard_hook(12, "135", "deformed")
        assert hook.hook_type == "135"
        assert hook.extension == 72  # 6 × 12

    def test_plain_bar_equivalent_length(self):
        """Plain bar hooks have 16φ equivalent length."""
        from structural_lib.detailing import calculate_standard_hook

        hook = calculate_standard_hook(16, "180", "plain")
        assert hook.equivalent_length == 256  # 16 × 16

    def test_invalid_hook_type(self):
        """Should raise ValueError for invalid hook type."""
        from structural_lib.detailing import calculate_standard_hook

        with pytest.raises(ValueError, match="Invalid hook_type"):
            calculate_standard_hook(16, "45")

    def test_invalid_bar_diameter(self):
        """Should raise MaterialError for invalid diameter."""
        from structural_lib.core.errors import MaterialError
        from structural_lib.detailing import calculate_standard_hook

        with pytest.raises(MaterialError):
            calculate_standard_hook(0, "180")


class TestAnchorageLength:
    """Tests for anchorage length calculation per IS 456 Cl 26.2.3."""

    def test_adequate_straight_length(self):
        """When straight length >= Ld, no hook needed."""
        from structural_lib.detailing import calculate_anchorage_length

        result = calculate_anchorage_length(
            bar_dia=16,
            fck=25,
            fy=500,
            available_length=800,  # More than required
            use_hook=False,
        )
        assert result["is_adequate"] is True
        assert result["hook"] is None

    def test_shortfall_with_hook(self):
        """When straight length < Ld, hook makes up difference."""
        from structural_lib.detailing import calculate_anchorage_length

        result = calculate_anchorage_length(
            bar_dia=16,
            fck=25,
            fy=500,
            available_length=400,  # Less than required
            use_hook=True,
            hook_type="180",
        )
        assert result["shortfall"] > 0
        assert result["hook"] is not None
        assert result["total_provided"] == 400 + 256  # 400 + 16φ U-hook

    def test_utilization_ratio(self):
        """Utilization ratio should be total/required."""
        from structural_lib.detailing import calculate_anchorage_length

        result = calculate_anchorage_length(
            bar_dia=16,
            fck=25,
            fy=500,
            available_length=600,
            use_hook=True,
        )
        expected_util = result["total_provided"] / result["required_ld"]
        assert result["utilization"] == pytest.approx(expected_util, rel=0.01)


class TestExactTensionBarAnchorageV1:
    def test_exact_length_and_normalized_bend_values_are_decisive(self):
        from structural_lib import (
            calculate_development_length_unrounded,
            evaluate_tension_bar_anchorage_v1,
        )

        straight = evaluate_tension_bar_anchorage_v1(
            bar_dia=12,
            fck=25,
            fy=415,
            available_straight_length_mm=483.5,
            arrangement="straight",
        )
        bend = evaluate_tension_bar_anchorage_v1(
            bar_dia=12,
            fck=25,
            fy=415,
            available_straight_length_mm=390,
            arrangement="bend_90",
        )
        hook = evaluate_tension_bar_anchorage_v1(
            bar_dia=12,
            fck=25,
            fy=415,
            available_straight_length_mm=300,
            arrangement="u_hook_180",
        )

        assert straight.required_development_length_mm == pytest.approx(
            483.5491071428571
        )
        assert calculate_development_length_unrounded(12, 25, 415) == pytest.approx(
            straight.required_development_length_mm
        )
        assert not straight.is_adequate
        assert bend.anchorage_value_mm == 96
        assert bend.total_available_development_length_mm == 486
        assert bend.is_adequate
        assert hook.anchorage_value_mm == 192
        assert hook.total_available_development_length_mm == 492
        assert hook.is_adequate
        assert bend.clause_refs == ("26.2.1", "26.2.2.1")


class TestStirrupAnchorage:
    """Tests for stirrup anchorage hooks per IS 456 Cl 26.2.2.4(b)."""

    def test_regular_stirrup(self):
        """Regular stirrup: 90° hook, 8d extension."""
        from structural_lib.detailing import calculate_stirrup_anchorage

        result = calculate_stirrup_anchorage(8, is_seismic=False)
        assert result["hook_type"] == "90"
        assert result["internal_radius"] == 16  # 2 × 8
        assert result["extension"] == 75  # max(8×8=64, 75) = 75

    def test_seismic_stirrup(self):
        """IS 13920 Amendment 1, 6.3.1. The straight tail is at least 8d and 75 mm."""
        from structural_lib.detailing import calculate_stirrup_anchorage

        result = calculate_stirrup_anchorage(10, is_seismic=True)
        assert result["hook_type"] == "135"
        assert result["extension"] == 80
        assert calculate_stirrup_anchorage(8, is_seismic=True)["extension"] == 75
        assert "IS 13920" in result["remarks"]

    def test_invalid_diameter(self):
        """Should raise MaterialError for invalid diameter."""
        from structural_lib.core.errors import MaterialError
        from structural_lib.detailing import calculate_stirrup_anchorage

        with pytest.raises(MaterialError):
            calculate_stirrup_anchorage(0)


def test_unknown_longitudinal_bar_type_is_rejected_by_both_hook_imports():
    from structural_lib import detailing as compatibility
    from structural_lib.codes.is456.beam import detailing

    for route in (detailing, compatibility):
        assert route.get_min_bend_radius(32, "plain") == 64
        assert route.get_min_bend_radius(32, "deformed") == 96
        for helper in (route.get_min_bend_radius, route.calculate_standard_hook):
            with pytest.raises(ValueError, match="bar_type"):
                helper(32, bar_type="deformd")


def test_bond_domain_and_straight_lap_floors():
    from structural_lib.core.errors import MaterialError

    with pytest.raises(MaterialError, match="M20"):
        get_bond_stress(15)
    with pytest.raises(ValueError, match="32 mm"):
        calculate_lap_length(36, 25, 415)
    assert calculate_lap_length(6, 40, 250) == 200
    assert calculate_lap_length(6, 40, 250, in_tension=False) == 144
    assert calculate_lap_length(20, 30, 500, "plain") == 1450
    demand = 940.234375
    for angle in (45, 90, 135, 180):
        credit = 4 * 20 * (angle // 45)
        for delta in [-1e-10, 0, 1e-10]:
            result = evaluate_tension_bar_anchorage_v1(
                bar_dia=20,
                fck=20,
                fy=415,
                available_straight_length_mm=demand - credit + delta,
                arrangement=f"bend_{angle}",
            )
            assert result.is_adequate == (delta >= 0)
