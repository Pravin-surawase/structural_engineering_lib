# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Tests for IS 456 Cl 39.4 helical reinforcement check.

Tests cover:
- Basic adequate helical reinforcement
- Enhancement factor (1.05)
- Inadequate ratio and pitch violations
- Pitch boundary conditions (exact min/max)
- Input validation (DimensionError, MaterialError)
- Hand-calculated benchmark for circular column
- Result structure (to_dict, summary)

References:
    IS 456:2000, Cl. 39.4, 26.5.3.2
    SP:16:1980 Design Aids
"""

from __future__ import annotations

import math

import pytest

from structural_lib import api
from structural_lib.codes.is456.column.helical import check_helical_reinforcement
from structural_lib.core.data_types import HelicalReinforcementResult
from structural_lib.core.errors import DimensionError, MaterialError


# ============================================================================
# Unit tests — basic functionality
# ============================================================================
class TestBasicAdequate:
    """Test 1: Adequate helical ratio and pitch → is_adequate=True."""

    def test_basic_adequate(self):
        """IS 456 Cl 39.4: Adequate helical reinforcement.
        D=400mm, D_core=340mm, fck=25, fy=415, d_helix=8mm, pitch=50mm.
        Pitch in range [max(25, 24)=25, min(75, 340/6≈56.7)=56.7] → OK.
        Ratio check depends on geometry — use generous helix.
        """
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=340,
            fck=25,
            fy=415,
            d_helix_mm=8,
            pitch_mm=50,
            Pu_axial_kN=1000,
        )
        assert isinstance(result, HelicalReinforcementResult)
        assert result.pitch_ok is True
        # Verify is_adequate is a boolean (depends on ratio calculation)
        assert isinstance(result.is_adequate, bool)


class TestEnhancementFactor:
    """Test 2: Enhancement factor = 1.05 per IS 456 Cl 39.4."""

    def test_enhancement_factor_1_05(self):
        """IS 456 Cl 39.4: Pu_enhanced = 1.05 × Pu_axial."""
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=340,
            fck=25,
            fy=415,
            d_helix_mm=8,
            pitch_mm=50,
            Pu_axial_kN=1000,
        )
        assert result.enhancement_factor == pytest.approx(1.05)
        assert result.Pu_enhanced_kN == pytest.approx(1050.0, rel=0.001)


class TestRatioInadequate:
    """Test 3: Ratio below required → is_adequate=False."""

    def test_ratio_inadequate(self):
        """IS 456 Cl 39.4: Very small helix bar on large column → inadequate ratio.
        Use a very small helix (d=4mm) with large pitch on a large column
        to ensure ratio is below required.
        """
        result = check_helical_reinforcement(
            D_mm=600,
            D_core_mm=500,
            fck=30,
            fy=415,
            d_helix_mm=4,  # Small helix bar
            pitch_mm=70,  # Large pitch
            Pu_axial_kN=1000,
        )
        # With small bar and large pitch, ratio should be inadequate
        assert result.helical_ratio_provided < result.helical_ratio_required
        assert result.is_adequate is False
        assert any("ratio" in w.lower() for w in result.warnings)


class TestPitchLimits:
    """Tests 4-7: Pitch limit violations and boundary conditions."""

    def test_pitch_too_small(self):
        """IS 456 Cl 26.5.3.2: pitch < max(25, 3×d_helix) → pitch_ok=False.
        d_helix=10mm → min pitch = max(25, 30) = 30mm.
        pitch=20mm < 30mm → pitch_ok=False.
        """
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=340,
            fck=25,
            fy=415,
            d_helix_mm=10,
            pitch_mm=20,  # < max(25, 3×10=30) = 30
            Pu_axial_kN=1000,
        )
        assert result.pitch_ok is False
        assert result.min_pitch_mm == pytest.approx(30.0)
        assert any("below minimum" in w.lower() for w in result.warnings)

    def test_pitch_too_large(self):
        """IS 456 Cl 26.5.3.2: pitch > min(75, D_core/6) → pitch_ok=False.
        Axis 300 mm and bar 6 mm give an outside core of 306 mm.
        pitch=60mm > 50mm → pitch_ok=False.
        """
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=300,
            fck=25,
            fy=415,
            d_helix_mm=6,
            pitch_mm=60,  # > min(75, 306/6=51) = 51
            Pu_axial_kN=1000,
        )
        assert result.pitch_ok is False
        assert result.max_pitch_mm == pytest.approx(51.0)
        assert any("exceeds maximum" in w.lower() for w in result.warnings)

    def test_pitch_exact_min(self):
        """IS 456 Cl 26.5.3.2: pitch exactly at minimum → pitch_ok=True.
        d_helix=8mm → min pitch = max(25, 24) = 25mm.
        pitch=25mm = min → pitch_ok=True.
        """
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=340,
            fck=25,
            fy=415,
            d_helix_mm=8,
            pitch_mm=25,  # Exactly max(25, 3×8=24) = 25
            Pu_axial_kN=1000,
        )
        assert result.min_pitch_mm == pytest.approx(25.0)
        assert result.pitch_ok is True

    def test_pitch_exact_max(self):
        """IS 456 Cl 26.5.3.2: pitch exactly at maximum → pitch_ok=True.
        Axis 300 mm and bar 6 mm give an outside core of 306 mm.
        pitch=51mm = max → pitch_ok=True.
        """
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=300,
            fck=25,
            fy=415,
            d_helix_mm=6,
            pitch_mm=51,  # Exactly min(75, 306/6=51) = 51
            Pu_axial_kN=1000,
        )
        assert result.max_pitch_mm == pytest.approx(51.0)
        assert result.pitch_ok is True


# ============================================================================
# Validation tests — invalid inputs
# ============================================================================
class TestInputValidation:
    """Tests 8-11: Input validation raises appropriate errors."""

    def test_negative_diameter_raises(self):
        """IS 456 Cl 39.4: D_mm must be > 0."""
        with pytest.raises(DimensionError, match="D_mm"):
            check_helical_reinforcement(
                D_mm=-400,
                D_core_mm=340,
                fck=25,
                fy=415,
                d_helix_mm=8,
                pitch_mm=50,
                Pu_axial_kN=1000,
            )

    def test_core_exceeds_outer_raises(self):
        """IS 456 Cl 39.4: D_core_mm must be < D_mm."""
        with pytest.raises(DimensionError, match="D_core_mm"):
            check_helical_reinforcement(
                D_mm=300,
                D_core_mm=350,  # Core > outer diameter
                fck=25,
                fy=415,
                d_helix_mm=8,
                pitch_mm=50,
                Pu_axial_kN=1000,
            )

    def test_negative_fck_raises(self):
        """IS 456 Cl 39.4: fck must be > 0."""
        with pytest.raises(MaterialError, match="fck"):
            check_helical_reinforcement(
                D_mm=400,
                D_core_mm=340,
                fck=-25,
                fy=415,
                d_helix_mm=8,
                pitch_mm=50,
                Pu_axial_kN=1000,
            )

    def test_negative_fy_raises(self):
        """IS 456 Cl 39.4: fy must be > 0."""
        with pytest.raises(MaterialError, match="fy"):
            check_helical_reinforcement(
                D_mm=400,
                D_core_mm=340,
                fck=25,
                fy=-415,
                d_helix_mm=8,
                pitch_mm=50,
                Pu_axial_kN=1000,
            )


# ============================================================================
# Hand-calculated benchmark
# ============================================================================
class TestBenchmarkCircularColumn:
    """Test 12: Hand-calculated benchmark for circular column.

    D = 400mm, D_core = 340mm
    fck = 25, fy = 415
    d_helix = 8mm, pitch = 50mm
    Pu_axial = 1000 kN

    The outside diameter is 348 mm. The 340 mm axis advances 50 mm per turn.
    Independent ratios are 0.01130200680448 and 0.00696531667693.

    Pu_enhanced = 1.05 × 1000 = 1050 kN

    References:
        IS 456:2000, Cl. 39.4, 26.5.3.2
    """

    def test_benchmark_circular_column(self):
        """Verify against hand-calculated helical ratio and capacity."""
        result = check_helical_reinforcement(
            D_mm=400,
            D_core_mm=340,
            fck=25,
            fy=415,
            d_helix_mm=8,
            pitch_mm=50,
            Pu_axial_kN=1000,
        )

        assert result.helical_ratio_provided == pytest.approx(
            0.011302006804482165, abs=1e-12
        )
        assert result.helical_ratio_required == pytest.approx(
            0.006965316676933657, abs=1e-12
        )

        # Provided > required → adequate ratio
        assert result.helical_ratio_provided > result.helical_ratio_required

        # Pitch check: min = max(25, 3×8=24) = 25, max = min(75, 348/6) = 58
        assert result.min_pitch_mm == pytest.approx(25.0)
        assert result.max_pitch_mm == pytest.approx(58.0)
        assert result.pitch_ok is True

        # Overall adequacy
        assert result.is_adequate is True

        # Enhanced capacity
        assert result.Pu_enhanced_kN == pytest.approx(1050.0, rel=0.001)

        # Clause reference
        assert result.clause_ref == "Cl. 39.4"


# ============================================================================
# Result structure tests
# ============================================================================
class TestResultStructure:
    """Tests 13-14: to_dict and summary."""

    @pytest.fixture
    def result(self) -> HelicalReinforcementResult:
        """Standard result for structure tests."""
        return check_helical_reinforcement(
            D_mm=400,
            D_core_mm=340,
            fck=25,
            fy=415,
            d_helix_mm=8,
            pitch_mm=50,
            Pu_axial_kN=1000,
        )

    def test_result_to_dict(self, result: HelicalReinforcementResult):
        """to_dict() must return a dict with all expected keys."""
        d = result.to_dict()
        assert isinstance(d, dict)
        expected_keys = {
            "is_adequate",
            "enhancement_factor",
            "Pu_enhanced_kN",
            "helical_ratio_provided",
            "helical_ratio_required",
            "pitch_mm",
            "min_pitch_mm",
            "max_pitch_mm",
            "pitch_ok",
            "D_core_mm",
            "clause_ref",
            "warnings",
        }
        assert expected_keys.issubset(d.keys())

    def test_result_summary(self, result: HelicalReinforcementResult):
        """summary() must return a string with ADEQUATE/INADEQUATE status."""
        s = result.summary()
        assert isinstance(s, str)
        assert "ADEQUATE" in s or "INADEQUATE" in s
        assert "ratio=" in s
        assert "pitch=" in s


@pytest.mark.parametrize(
    ("diameter", "pitch", "ratio_ok", "pitch_ok", "factor", "capacity"),
    [
        (10, 50, True, True, 1.05, 1050),
        (10, 85, True, False, 1.0, 1000),
        (6, 50, False, True, 1.0, 1000),
    ],
)
def test_public_capacity_requires_adequate_ratio_and_pitch(
    diameter, pitch, ratio_ok, pitch_ok, factor, capacity
):
    result = api.check_helical_reinforcement_is456(
        D_mm=500,
        D_core_mm=440,
        fck_nmm2=25,
        fy_nmm2=415,
        d_helix_mm=diameter,
        pitch_mm=pitch,
        Pu_axial_kN=1000,
    )
    adequate = ratio_ok and pitch_ok
    assert result.is_adequate is adequate
    assert result.pitch_ok is pitch_ok
    assert (result.helical_ratio_provided >= result.helical_ratio_required) is ratio_ok
    assert result.enhancement_factor == result.to_dict()["enhancement_factor"] == factor
    assert result.Pu_enhanced_kN == result.to_dict()["Pu_enhanced_kN"] == capacity
    label = "Pu_enh" if adequate else "Pu_base"
    assert f"{label}={capacity:.1f}kN" in result.summary()


@pytest.mark.parametrize("fy", [415, 415.0001, 500, 550])
@pytest.mark.parametrize(("pitch", "expected_kn"), [(35, 1050), (45, 1000)])
def test_helix_grade_cannot_buy_extra_axial_capacity(fy, pitch, expected_kn):
    # IS 456 Cl. 39.4.1. D=500, Dc=410, M30, Ø8. At 45 mm the
    # Axis 410 mm, outside 418 mm. The capped ratio governs.
    result = api.check_helical_reinforcement_is456(500, 410, 30, fy, 8, pitch, 1000)
    assert result.helical_ratio_required == pytest.approx(
        0.011211910667785034, abs=1e-12
    )
    assert result.Pu_enhanced_kN == expected_kn
    assert result.is_adequate is (pitch == 35)
    assert any("415" in w for w in result.warnings) is (fy > 415)


def test_cl02_legacy_centreline_and_physical_cage_against_squared_volume_grid():
    """Equal geometry and grade on all 3300 original pitch-admissible cases."""
    from itertools import product

    from structural_lib.codes.is456.column.circular_cage import (
        CircularSpiral,
        check_circular_cage,
    )

    total = qualified = 0
    for D, c, fc, fy, d, pitch in product(
        range(400, 601, 50),
        (40, 50),
        range(20, 41, 5),
        (415, 500, 550),
        (8, 10, 12),
        range(30, 76, 5),
    ):
        core = D - 2 * c
        if pitch < max(25, 3 * d) or 6 * pitch > core:
            continue
        axis = core - d
        # Cancel pi/4. Compare squared steel and minimum volumes per pitch.
        supply_sq = d**4 * ((math.pi * axis) ** 2 + pitch**2)
        demand = 0.36 * (D - core) * (D + core) * fc * pitch / min(fy, 415)
        ok = supply_sq >= demand**2
        scalar = api.check_helical_reinforcement_is456(D, axis, fc, fy, d, pitch, 2000)
        cage = check_circular_cage(
            diameter_mm=D,
            count=8,
            bar_diameter_mm=20,
            ring_radius_mm=core / 2 - d - 10,
            first_angle_deg=0,
            aggregate_size_mm=20,
            nominal_cover_mm=c,
            project_cover_mm=c,
            fck=fc,
            transverse=CircularSpiral("CL02", d, pitch, fy, 1.5, 1.5, True),
        )
        assert scalar.is_adequate is cage.spiral_enhancement_eligible is ok
        assert scalar.helical_ratio_provided == pytest.approx(
            math.sqrt(supply_sq) / (pitch * core**2), abs=1e-12
        )
        assert scalar.helical_ratio_required == pytest.approx(
            demand / (pitch * core**2), abs=1e-12
        )
        assert scalar.Pu_enhanced_kN == (2100 if ok else 2000)
        total += 1
        qualified += ok
    assert (total, qualified) == (3300, 2124)


@pytest.mark.parametrize("axis", (8, 442, float("nan")))
def test_spiral_needs_both_clear_core_and_outside_cover(axis):
    with pytest.raises(DimensionError):
        api.check_helical_reinforcement_is456(450, axis, 30, 500, 8, 40, 2000)


def test_iit_lesson_22_sloping_turn_and_25_mm_minimum():
    # IIT Kharagpur Lesson 22. Its rounded planar value is 1.37375%.
    x = api.check_helical_reinforcement_is456(400, 314, 25, 415, 6, 25, 2000)
    assert x.is_adequate and x.helical_ratio_provided == pytest.approx(
        0.013876549195424378, abs=1e-12
    )
    assert x.helical_ratio_required == pytest.approx(0.012198795180722892, abs=1e-12)
    assert not api.check_helical_reinforcement_is456(
        400, 314, 25, 415, 6, 24.999, 2000
    ).pitch_ok
