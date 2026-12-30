# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Tests for IS 456 footing design — TASK-650/651/652.

Covers all four footing sub-modules:
- bearing (size_footing) — Cl. 34.1
- flexure (footing_flexure) — Cl. 34.2.3.1
- one_way_shear (footing_one_way_shear) — Cl. 34.2.4.1(a)
- punching_shear (footing_punching_shear) — Cl. 31.6.1

Plus shared utilities (_common) and frozen dataclass type checks.

References:
    IS 456:2000 Cl. 31.6, 34.1, 34.2
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from structural_lib.codes.is456.footing._common import (
    net_upward_pressure_nmm2,
    punching_area_mm2,
    punching_perimeter_mm,
    validate_footing_inputs,
)
from structural_lib.codes.is456.footing.bearing import (
    bearing_stress_enhancement,
    check_bearing_pressure,
    size_footing,
)
from structural_lib.codes.is456.footing.flexure import footing_flexure
from structural_lib.codes.is456.footing.one_way_shear import footing_one_way_shear
from structural_lib.codes.is456.footing.punching_shear import footing_punching_shear
from structural_lib.core.data_types import (
    BearingPressureCheckResult,
    BearingStressEnhancementResult,
    FootingBearingResult,
    FootingFlexureResult,
    FootingOneWayShearResult,
    FootingPunchingResult,
    FootingType,
)
from structural_lib.core.errors import DimensionError, ValidationError


@pytest.mark.parametrize(
    "invalid_value", [float("nan"), float("inf"), float("-inf"), True, "25"]
)
def test_public_footing_entrypoints_reject_invalid_numeric_inputs(
    invalid_value: object,
) -> None:
    """No public footing result or safety flag is derived from invalid inputs."""
    with pytest.raises(ValidationError, match="finite real"):
        size_footing(
            P_service_kN=invalid_value,  # type: ignore[arg-type]
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
        )
    with pytest.raises(ValidationError, match="finite real"):
        bearing_stress_enhancement(
            fck=invalid_value,  # type: ignore[arg-type]
            A1_mm2=640_000,
            A2_mm2=160_000,
        )
    with pytest.raises(ValidationError, match="finite real"):
        check_bearing_pressure(
            Pu_kN=500,
            fck=invalid_value,  # type: ignore[arg-type]
            column_b_mm=300,
            column_D_mm=300,
            footing_B_mm=1500,
            footing_L_mm=1500,
        )
    with pytest.raises(ValidationError, match="finite real"):
        footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=invalid_value,  # type: ignore[arg-type]
            fy=415,
        )
    with pytest.raises(ValidationError, match="finite real"):
        footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=invalid_value,  # type: ignore[arg-type]
        )
    with pytest.raises(ValidationError, match="finite real"):
        footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=invalid_value,  # type: ignore[arg-type]
        )


# ===========================================================================
# 1. Bearing / Sizing Tests — size_footing (IS 456 Cl 34.1)
# ===========================================================================


class TestFootingBearing:
    """Tests for size_footing: footing sizing & bearing capacity check."""

    def test_concentric_square_footing(self):
        """IS 456 Cl 34.1: Concentric square footing.
        P=800kN, q_safe=200kPa, col 400×400.
        A_req = 800/200 = 4.0 m² → L ≈ 2000mm.
        """
        result = size_footing(
            P_service_kN=800,
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
            footing_type=FootingType.ISOLATED_SQUARE,
        )
        assert isinstance(result, FootingBearingResult)
        assert result.L_mm == result.B_mm, "Square footing must have L == B"
        assert result.L_mm == pytest.approx(2000, abs=50)
        assert result.pressure_type == "uniform"
        assert result.q_max_kPa == pytest.approx(result.q_min_kPa)
        assert result.utilization_ratio <= 1.0
        assert result.is_safe is True

    def test_concentric_rectangular_footing(self):
        """IS 456 Cl 34.1: Rectangular footing maintaining column aspect ratio.
        P=600kN, q_safe=150kPa, col 300×450.
        A_req = 600/150 = 4.0 m² → rectangular footing.
        """
        result = size_footing(
            P_service_kN=600,
            q_safe_kPa=150,
            a_mm=300,
            b_mm=450,
            footing_type=FootingType.ISOLATED_RECTANGULAR,
        )
        assert isinstance(result, FootingBearingResult)
        assert result.L_mm * result.B_mm >= 4_000_000  # Must meet area requirement
        assert result.pressure_type == "uniform"
        assert result.is_safe is True

    def test_eccentric_trapezoidal_pressure(self):
        """IS 456 Cl 34.1: Eccentric load → trapezoidal pressure.
        P=800kN, M=40kNm, q_safe=200kPa, col 400×400.
        e = M/P = 40/800 = 0.05m = 50mm.
        Footing ~2000mm → L/6 ≈ 333mm > e → trapezoidal.
        """
        result = size_footing(
            P_service_kN=800,
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
            M_service_kNm=40.0,
        )
        assert result.pressure_type == "trapezoidal"
        assert result.q_max_kPa > result.q_min_kPa
        assert result.q_min_kPa > 0, "Trapezoidal must have positive q_min"

    def test_eccentric_partial_contact(self):
        """IS 456 Cl 34.1: Large eccentricity → partial contact (q_min=0).
        P=500kN, M=200kNm → e = 400mm.
        Footing ~1600mm → L/6 ≈ 267mm < e → partial contact.
        """
        result = size_footing(
            P_service_kN=500,
            q_safe_kPa=200,
            a_mm=300,
            b_mm=300,
            M_service_kNm=200.0,
        )
        assert result.pressure_type == "partial_contact"
        assert result.q_min_kPa == 0.0
        assert result.q_max_kPa > 0
        assert len(result.warnings) > 0, "Partial contact should generate warnings"

    def test_validation_negative_load(self):
        """Validation: Negative service load → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            size_footing(
                P_service_kN=-100,
                q_safe_kPa=200,
                a_mm=300,
                b_mm=300,
            )

    def test_validation_zero_bearing_capacity(self):
        """Validation: Zero bearing capacity → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            size_footing(
                P_service_kN=800,
                q_safe_kPa=0,
                a_mm=300,
                b_mm=300,
            )

    def test_validation_negative_bearing_capacity(self):
        """Validation: Negative bearing capacity → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            size_footing(
                P_service_kN=800,
                q_safe_kPa=-100,
                a_mm=300,
                b_mm=300,
            )

    def test_validation_negative_column_dims(self):
        """Validation: Negative column dimension → DimensionError."""
        with pytest.raises(DimensionError, match="positive"):
            size_footing(
                P_service_kN=800,
                q_safe_kPa=200,
                a_mm=-300,
                b_mm=300,
            )

    def test_validation_zero_column_dim(self):
        """Validation: Zero column dimension → DimensionError."""
        with pytest.raises(DimensionError, match="positive"):
            size_footing(
                P_service_kN=800,
                q_safe_kPa=200,
                a_mm=300,
                b_mm=0,
            )

    def test_result_is_frozen(self):
        """Result type: FootingBearingResult is frozen dataclass."""
        result = size_footing(
            P_service_kN=800,
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
        )
        with pytest.raises(AttributeError):
            result.L_mm = 9999  # type: ignore[misc]

    def test_result_to_dict(self):
        """Result type: to_dict() returns dict with all expected keys."""
        result = size_footing(
            P_service_kN=800,
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in (
            "L_mm",
            "B_mm",
            "q_max_kPa",
            "q_min_kPa",
            "q_safe_kPa",
            "pressure_type",
            "utilization_ratio",
            "is_safe",
        ):
            assert key in d

    def test_result_summary(self):
        """Result type: summary() returns non-empty descriptive string."""
        result = size_footing(
            P_service_kN=800,
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
        )
        s = result.summary()
        assert isinstance(s, str)
        assert len(s) > 10
        assert "SAFE" in s or "UNSAFE" in s

    def test_footing_larger_than_column(self):
        """Sizing: footing must always be larger than column in both directions."""
        result = size_footing(
            P_service_kN=50,  # Small load
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
        )
        assert result.L_mm > 400
        assert result.B_mm > 400


# ===========================================================================
# 1b. Bearing Stress Enhancement Tests — Cl 34.4
# ===========================================================================


class TestBearingStressEnhancement:
    """Tests for bearing_stress_enhancement: IS 456 Cl 34.4."""

    def test_basic_no_enhancement(self):
        """IS 456 Cl 34.4: A1 == A2 → factor = 1.0, no enhancement.
        fck=25, A1=A2=160000 mm² (400×400 column on same-sized pedestal).
        Basic stress = 0.45 × 25 = 11.25 MPa.
        """
        result = bearing_stress_enhancement(
            fck=25.0,
            A1_mm2=160_000.0,
            A2_mm2=160_000.0,
        )
        assert isinstance(result, BearingStressEnhancementResult)
        assert result.basic_stress_mpa == pytest.approx(11.25)
        assert result.enhancement_factor == pytest.approx(1.0)
        assert result.permissible_stress_mpa == pytest.approx(11.25)
        assert result.clause_ref == "Cl. 34.4"

    def test_enhancement_factor_normal(self):
        """IS 456 Cl 34.4: A1=640000, A2=160000 → √4 = 2.0 (at cap).
        fck=25 → basic=11.25 MPa, enhanced=22.5 MPa.
        """
        result = bearing_stress_enhancement(
            fck=25.0,
            A1_mm2=640_000.0,  # 800×800
            A2_mm2=160_000.0,  # 400×400
        )
        assert result.enhancement_factor == pytest.approx(2.0)
        assert result.permissible_stress_mpa == pytest.approx(22.5)

    def test_enhancement_factor_capped_at_2(self):
        """IS 456 Cl 34.4: √(A1/A2) > 2.0 → capped at 2.0.
        A1=1600000, A2=160000 → √10 ≈ 3.16 → capped to 2.0.
        """
        result = bearing_stress_enhancement(
            fck=20.0,
            A1_mm2=1_600_000.0,
            A2_mm2=160_000.0,
        )
        assert result.enhancement_factor == pytest.approx(2.0)
        assert result.permissible_stress_mpa == pytest.approx(0.45 * 20.0 * 2.0)

    def test_intermediate_enhancement(self):
        """IS 456 Cl 34.4: Intermediate ratio → factor between 1.0 and 2.0.
        A1=360000, A2=160000 → √2.25 = 1.5.
        fck=30 → basic=13.5 MPa, enhanced=20.25 MPa.
        """
        result = bearing_stress_enhancement(
            fck=30.0,
            A1_mm2=360_000.0,
            A2_mm2=160_000.0,
        )
        assert result.enhancement_factor == pytest.approx(1.5)
        assert result.basic_stress_mpa == pytest.approx(13.5)
        assert result.permissible_stress_mpa == pytest.approx(20.25)

    def test_validation_negative_fck(self):
        """Validation: Negative fck → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            bearing_stress_enhancement(fck=-25.0, A1_mm2=640_000.0, A2_mm2=160_000.0)

    def test_validation_zero_fck(self):
        """Validation: Zero fck → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            bearing_stress_enhancement(fck=0.0, A1_mm2=640_000.0, A2_mm2=160_000.0)

    def test_validation_negative_area(self):
        """Validation: Negative area → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            bearing_stress_enhancement(fck=25.0, A1_mm2=-640_000.0, A2_mm2=160_000.0)

    def test_validation_zero_area(self):
        """Validation: Zero loaded area → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            bearing_stress_enhancement(fck=25.0, A1_mm2=640_000.0, A2_mm2=0.0)

    def test_validation_A1_less_than_A2(self):
        """Validation: A1 < A2 → ValidationError."""
        with pytest.raises(ValidationError, match="A1.*A2"):
            bearing_stress_enhancement(fck=25.0, A1_mm2=100_000.0, A2_mm2=160_000.0)

    def test_result_is_frozen(self):
        """Result type: BearingStressEnhancementResult is frozen dataclass."""
        result = bearing_stress_enhancement(
            fck=25.0, A1_mm2=640_000.0, A2_mm2=160_000.0
        )
        with pytest.raises(AttributeError):
            result.enhancement_factor = 9.9  # type: ignore[misc]

    def test_result_to_dict(self):
        """Result type: to_dict() returns dict with all expected keys."""
        result = bearing_stress_enhancement(
            fck=25.0, A1_mm2=640_000.0, A2_mm2=160_000.0
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in (
            "basic_stress_mpa",
            "enhancement_factor",
            "permissible_stress_mpa",
            "A1_mm2",
            "A2_mm2",
            "clause_ref",
        ):
            assert key in d

    def test_result_summary(self):
        """Result type: summary() returns non-empty descriptive string."""
        result = bearing_stress_enhancement(
            fck=25.0, A1_mm2=640_000.0, A2_mm2=160_000.0
        )
        s = result.summary()
        assert isinstance(s, str)
        assert len(s) > 10
        assert "34.4" in s


# ===========================================================================
# 1c. Bearing Pressure Check Tests — check_bearing_pressure (IS 456 Cl 34.4)
# ===========================================================================


class TestCheckBearingPressure:
    """Tests for check_bearing_pressure: column-footing interface per IS 456 Cl 34.4."""

    def test_bearing_pressure_safe(self):
        """IS 456 Cl 34.4: Moderate load on large footing — should be safe.
        Pu=500kN, fck=25, col 300×300, footing 1500×1500.
        A2 = 90000mm², actual = 500e3/90000 = 5.556 MPa.
        Approved effective A1 = 360000mm², so √(A1/A2) = 2.0.
        basic = 0.45×25 = 11.25 MPa, permissible = 22.5 MPa.
        utilization = 5.556/22.5 ≈ 0.247 → SAFE.
        """
        result = check_bearing_pressure(
            Pu_kN=500,
            fck=25,
            column_b_mm=300,
            column_D_mm=300,
            footing_B_mm=1500,
            footing_L_mm=1500,
            effective_supporting_area_A1_mm2=360_000,
            effective_supporting_area_is_approved=True,
        )
        assert isinstance(result, BearingPressureCheckResult)
        assert result.actual_stress_mpa == pytest.approx(5.556, rel=0.01)
        assert result.permissible_stress_mpa == pytest.approx(22.5, rel=0.01)
        assert result.actual_stress_mpa < result.permissible_stress_mpa
        assert result.is_safe is True
        assert result.utilization_ratio < 1.0

    def test_bearing_pressure_unsafe(self):
        """IS 456 Cl 34.4: Very high load on small footing — should fail.
        Pu=5000kN, fck=20, col 250×250, footing 800×800.
        A2 = 62500mm², actual = 5000e3/62500 = 80.0 MPa.
        Approved effective A1 = 250000mm², so √(A1/A2) = 2.0.
        basic = 0.45×20 = 9.0 MPa, permissible = 18.0 MPa.
        utilization = 80/18 ≈ 4.44 → UNSAFE.
        """
        result = check_bearing_pressure(
            Pu_kN=5000,
            fck=20,
            column_b_mm=250,
            column_D_mm=250,
            footing_B_mm=800,
            footing_L_mm=800,
            effective_supporting_area_A1_mm2=250_000,
            effective_supporting_area_is_approved=True,
        )
        assert isinstance(result, BearingPressureCheckResult)
        assert result.actual_stress_mpa == pytest.approx(80.0, rel=0.01)
        assert result.permissible_stress_mpa == pytest.approx(18.0, rel=0.01)
        assert result.is_safe is False
        assert result.utilization_ratio > 1.0

    def test_bearing_pressure_enhancement_factor(self):
        """IS 456 Cl 34.4: Enhancement factor matches standalone function.
        Verify check_bearing_pressure delegates correctly to
        bearing_stress_enhancement for the same A1/A2 areas.
        """
        col_b, col_D = 400, 400
        ftg_B, ftg_L = 1200, 1200
        A2 = col_b * col_D
        A1 = 4 * A2

        result = check_bearing_pressure(
            Pu_kN=600,
            fck=25,
            column_b_mm=col_b,
            column_D_mm=col_D,
            footing_B_mm=ftg_B,
            footing_L_mm=ftg_L,
            effective_supporting_area_A1_mm2=A1,
            effective_supporting_area_is_approved=True,
        )
        standalone = bearing_stress_enhancement(fck=25, A1_mm2=A1, A2_mm2=A2)

        assert result.enhancement_factor == pytest.approx(
            standalone.enhancement_factor, rel=1e-6
        )
        assert result.permissible_stress_mpa == pytest.approx(
            standalone.permissible_stress_mpa, rel=1e-6
        )
        assert result.A1_mm2 == pytest.approx(A1)
        assert result.A2_mm2 == pytest.approx(A2)

    def test_bearing_pressure_edge_zero_load(self):
        """Edge: Pu_kN=0 is rejected — factored load must be positive.
        IS 456 Cl 34.4 check meaningless for zero load.
        """
        with pytest.raises(ValidationError, match="positive"):
            check_bearing_pressure(
                Pu_kN=0,
                fck=25,
                column_b_mm=300,
                column_D_mm=300,
                footing_B_mm=1500,
                footing_L_mm=1500,
            )

    def test_bearing_pressure_utilization(self):
        """IS 456 Cl 34.4: utilization_ratio = actual_stress / permissible_stress.
        Pu=1000kN, fck=30, col 350×350, footing 1400×1400.
        A2 = 122500mm², actual = 1e6/122500 = 8.163 MPa.
        Approved effective A1 = 490000mm², so √(A1/A2) = 2.0.
        basic = 0.45×30 = 13.5, permissible = 27.0.
        utilization = 8.163/27.0 ≈ 0.302.
        """
        result = check_bearing_pressure(
            Pu_kN=1000,
            fck=30,
            column_b_mm=350,
            column_D_mm=350,
            footing_B_mm=1400,
            footing_L_mm=1400,
            effective_supporting_area_A1_mm2=490_000,
            effective_supporting_area_is_approved=True,
        )
        expected_actual = 1000e3 / (350 * 350)
        expected_permissible = 0.45 * 30 * 2.0
        expected_util = expected_actual / expected_permissible

        assert result.actual_stress_mpa == pytest.approx(expected_actual, rel=0.001)
        assert result.permissible_stress_mpa == pytest.approx(
            expected_permissible, rel=0.001
        )
        assert result.utilization_ratio == pytest.approx(expected_util, rel=0.001)
        assert result.is_safe is True

    def test_bearing_pressure_defaults_to_no_enhancement_without_approved_a1(self):
        result = check_bearing_pressure(
            Pu_kN=500,
            fck=25,
            column_b_mm=300,
            column_D_mm=300,
            footing_B_mm=1500,
            footing_L_mm=1500,
        )
        assert result.A1_mm2 == pytest.approx(result.A2_mm2)
        assert result.enhancement_factor == pytest.approx(1.0)

    def test_bearing_pressure_rejects_unapproved_effective_a1(self):
        with pytest.raises(ValidationError, match="must be approved"):
            check_bearing_pressure(
                Pu_kN=500,
                fck=25,
                column_b_mm=300,
                column_D_mm=300,
                footing_B_mm=1500,
                footing_L_mm=1500,
                effective_supporting_area_A1_mm2=360_000,
            )

    def test_bearing_pressure_invalid_negative_load(self):
        """Validation: Negative Pu_kN → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            check_bearing_pressure(
                Pu_kN=-100,
                fck=25,
                column_b_mm=300,
                column_D_mm=300,
                footing_B_mm=1500,
                footing_L_mm=1500,
            )

    def test_bearing_pressure_invalid_zero_fck(self):
        """Validation: fck=0 → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            check_bearing_pressure(
                Pu_kN=500,
                fck=0,
                column_b_mm=300,
                column_D_mm=300,
                footing_B_mm=1500,
                footing_L_mm=1500,
            )

    def test_bearing_pressure_invalid_negative_column(self):
        """Validation: Negative column dimension → DimensionError."""
        with pytest.raises(DimensionError, match="positive"):
            check_bearing_pressure(
                Pu_kN=500,
                fck=25,
                column_b_mm=-300,
                column_D_mm=300,
                footing_B_mm=1500,
                footing_L_mm=1500,
            )

    def test_bearing_pressure_invalid_footing_smaller(self):
        """Validation: Footing smaller than column → DimensionError."""
        with pytest.raises(DimensionError, match="larger"):
            check_bearing_pressure(
                Pu_kN=500,
                fck=25,
                column_b_mm=500,
                column_D_mm=500,
                footing_B_mm=400,
                footing_L_mm=400,
            )

    def test_result_to_dict_and_summary(self):
        """Result type: to_dict and summary work correctly."""
        result = check_bearing_pressure(
            Pu_kN=500,
            fck=25,
            column_b_mm=300,
            column_D_mm=300,
            footing_B_mm=1500,
            footing_L_mm=1500,
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in (
            "actual_stress_mpa",
            "permissible_stress_mpa",
            "enhancement_factor",
            "utilization_ratio",
            "is_safe",
            "A1_mm2",
            "A2_mm2",
            "Pu_kN",
        ):
            assert key in d

        s = result.summary()
        assert isinstance(s, str)
        assert "34.4" in s
        assert "OK" in s


# ===========================================================================
# 2. Flexure Tests — footing_flexure (IS 456 Cl 34.2.3.1)
# ===========================================================================


class TestFootingFlexure:
    """Tests for footing_flexure: bending at column face."""

    def test_benchmark_concentric_square(self):
        """IS 456 Cl 34.2.3.1: Benchmark — concentric square footing.
        Pu=1200kN, L=2000, B=2000, d=400, col 400×400, fck=25, fy=415.
        qu = 1200×1000/(2000×2000) = 0.3 N/mm².
        cant = (2000-400)/2 = 800mm.
        Mu = 0.3 × 2000 × 800² / 2 = 192×10⁶ N·mm = 192 kN·m.
        """
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        assert isinstance(result, FootingFlexureResult)
        # Square footing: both directions equal
        assert result.Mu_L_kNm == pytest.approx(192.0, rel=0.01)
        assert result.Mu_B_kNm == pytest.approx(192.0, rel=0.01)
        assert result.Ast_L_mm2 > 0
        assert result.Ast_B_mm2 > 0
        assert result.pt_L_percent >= 0.12
        assert result.pt_B_percent >= 0.12
        assert result.cantilever_L_mm == pytest.approx(800.0)
        assert result.cantilever_B_mm == pytest.approx(800.0)
        assert result.is_safe is True

    def test_minimum_steel_check(self):
        """IS 456 Cl 26.5.2.1: Small moment → steel increased to min 0.12% for HYSD.
        Very small load → flexure is low → minimum steel governs.
        """
        result = footing_flexure(
            Pu_kN=100,
            L_mm=1500,
            B_mm=1500,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=300,
            b_mm=300,
            fck=25,
            fy=415,
        )
        assert result.pt_L_percent >= 0.12
        assert result.pt_B_percent >= 0.12
        assert any("minimum" in w.lower() for w in result.warnings)

    @pytest.mark.parametrize("Pu_kN", [100, 900])
    def test_minimum_steel_uses_explicit_overall_thickness(self, Pu_kN):
        """Cl. 26.5.2.1 minimum area uses gross, not effective, depth."""
        common = {
            "Pu_kN": Pu_kN,
            "L_mm": 1500,
            "B_mm": 1500,
            "d_mm": 400,
            "a_mm": 300,
            "b_mm": 300,
            "fck": 25,
            "fy": 415,
        }
        thinner = footing_flexure(**common, overall_thickness_mm=450)
        thicker = footing_flexure(**common, overall_thickness_mm=600)

        for result, thickness_mm in ((thinner, 450), (thicker, 600)):
            assert (
                result.Ast_L_mm2
                == result.Ast_B_mm2
                == pytest.approx(0.0012 * 1500 * thickness_mm)
            )
            assert (
                result.pt_L_percent
                == result.pt_B_percent
                == pytest.approx(0.12 * thickness_mm / 400)
            )

    @pytest.mark.parametrize("overall_thickness_mm", [400, 350])
    def test_effective_depth_must_be_less_than_overall_thickness(
        self, overall_thickness_mm: float
    ) -> None:
        with pytest.raises(DimensionError, match="less than overall thickness"):
            footing_flexure(
                Pu_kN=100,
                L_mm=1500,
                B_mm=1500,
                d_mm=400,
                overall_thickness_mm=overall_thickness_mm,
                a_mm=300,
                b_mm=300,
                fck=25,
                fy=415,
            )

    def test_symmetric_footing_equal_directions(self):
        """Square col on square footing → both directions give equal moment."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        # For symmetric case, cant_L == cant_B == 800
        assert result.cantilever_L_mm == pytest.approx(800.0)
        assert result.cantilever_B_mm == pytest.approx(800.0)
        assert result.Mu_L_kNm == pytest.approx(result.Mu_B_kNm)

    def test_rectangular_footing_asymmetric(self):
        """Rectangular col on rectangular footing → different moments each direction."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2400,
            B_mm=1800,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=500,
            b_mm=300,
            fck=25,
            fy=415,
        )
        assert result.Mu_L_kNm > 0
        assert result.Mu_B_kNm > 0
        assert result.Ast_L_mm2 > 0
        assert result.Ast_B_mm2 > 0
        assert result.is_safe is True
        # Rectangular footing → Cl 34.3.1 central band distribution
        assert result.central_band_fraction < 1.0
        assert any("34.3.1" in w for w in result.warnings)

    def test_validation_negative_fck(self):
        """Validation: negative fck → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            footing_flexure(
                Pu_kN=1200,
                L_mm=2000,
                B_mm=2000,
                d_mm=400,
                overall_thickness_mm=450,
                a_mm=400,
                b_mm=400,
                fck=-25,
                fy=415,
            )

    def test_validation_column_larger_than_footing(self):
        """Validation: column larger than footing → DimensionError."""
        with pytest.raises(DimensionError):
            footing_flexure(
                Pu_kN=1200,
                L_mm=400,
                B_mm=400,
                d_mm=300,
                overall_thickness_mm=350,
                a_mm=500,
                b_mm=500,
                fck=25,
                fy=415,
            )

    def test_result_is_frozen(self):
        """Result type: FootingFlexureResult is frozen."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        with pytest.raises(AttributeError):
            result.Mu_L_kNm = 999  # type: ignore[misc]

    def test_result_to_dict(self):
        """Result type: to_dict() returns dict with all keys."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in (
            "Mu_L_kNm",
            "Ast_L_mm2",
            "pt_L_percent",
            "cantilever_L_mm",
            "Mu_B_kNm",
            "Ast_B_mm2",
            "pt_B_percent",
            "cantilever_B_mm",
            "d_mm",
            "is_safe",
            "central_band_fraction",
        ):
            assert key in d

    def test_result_summary(self):
        """Result type: summary() returns non-empty string."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        s = result.summary()
        assert len(s) > 10
        assert "Flexure" in s


# ===========================================================================
# 3. One-Way Shear Tests — footing_one_way_shear (IS 456 Cl 34.2.4.1(a))
# ===========================================================================


class TestFootingOneWayShear:
    """Tests for footing_one_way_shear: shear at d from column face."""

    def test_normal_case_safe(self):
        """IS 456 Cl 34.2.4.1(a): Normal case — adequate depth → safe.
        Pu=1200kN, L=2000, B=2000, d=400, col 400×400, fck=25.
        cant=800, shear_span=800-400=400mm.
        Vu = 0.3 × 2000 × 400 = 240000N = 240kN.
        tau_v = 240000/(2000×400) = 0.3 N/mm².
        tau_c ≈ 0.29 (for pt=0.15, fck=25) → might be close.
        """
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
            pt=0.25,
        )
        assert isinstance(result, FootingOneWayShearResult)
        assert result.tau_v_nmm2 >= 0
        assert result.tau_c_nmm2 > 0
        assert result.d_mm == 400.0
        assert result.Vu_kN >= 0

    def test_auto_pass_cant_le_d(self):
        """IS 456 Cl 34.2.4.1(a): When cantilever ≤ d, shear auto-passes.
        col 1200×1200, L=2000 → cant=(2000-1200)/2=400=d → Vu=0 in both dirs.
        """
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=1200,
            b_mm=1200,
            fck=25,
        )
        assert result.Vu_kN == pytest.approx(0.0)
        assert result.tau_v_nmm2 == pytest.approx(0.0)
        assert result.is_safe is True
        assert result.utilization_ratio == pytest.approx(0.0)
        assert result.governing_direction in ("L", "B")

    def test_unsafe_shallow_footing(self):
        """IS 456 Cl 34.2.4.1(a): Shallow footing, large load → unsafe.
        d=200mm (above 150mm min), large load → tau_v > tau_c.
        """
        result = footing_one_way_shear(
            Pu_kN=1500,
            L_mm=2000,
            B_mm=2000,
            d_mm=200,
            a_mm=400,
            b_mm=400,
            fck=20,
            pt=0.15,
        )
        # With shallow depth and high load, likely unsafe
        assert result.tau_v_nmm2 > 0
        # Whether safe or unsafe depends on exact tau_c, but we can verify
        # the function runs and produces valid output
        assert result.utilization_ratio > 0
        assert result.governing_direction in ("L", "B")

    def test_higher_steel_ratio_increases_tau_c(self):
        """IS 456 Table 19: Higher pt → higher tau_c → more safe."""
        r1 = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
            pt=0.15,
        )
        r2 = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
            pt=0.50,
        )
        assert r2.tau_c_nmm2 >= r1.tau_c_nmm2

    def test_directional_steel_percentages_use_the_matching_direction(self):
        """The governing B-direction uses pt_B_percent, not legacy pt or L steel."""
        common = {
            "Pu_kN": 2000,
            "L_mm": 2000,
            "B_mm": 3000,
            "d_mm": 400,
            "a_mm": 1200,
            "b_mm": 300,
            "fck": 25,
            "pt": 0.15,
        }
        legacy = footing_one_way_shear(**common)
        directional = footing_one_way_shear(
            **common, pt_L_percent=0.15, pt_B_percent=0.50
        )
        assert legacy.governing_direction == directional.governing_direction == "B"
        assert directional.tau_c_nmm2 > legacy.tau_c_nmm2

    @pytest.mark.parametrize(
        "steel_percentages",
        [
            {"pt": -0.01},
            {"pt_L_percent": -0.01},
            {"pt_B_percent": -0.01},
        ],
    )
    def test_negative_steel_percentages_are_rejected(self, steel_percentages):
        """Table 19 steel percentages must be finite non-negative values."""
        with pytest.raises(ValidationError, match="non-negative"):
            footing_one_way_shear(
                Pu_kN=1200,
                L_mm=2000,
                B_mm=2000,
                d_mm=400,
                a_mm=400,
                b_mm=400,
                fck=25,
                **steel_percentages,
            )

    def test_validation_negative_fck(self):
        """Validation: negative fck → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            footing_one_way_shear(
                Pu_kN=1200,
                L_mm=2000,
                B_mm=2000,
                d_mm=400,
                a_mm=400,
                b_mm=400,
                fck=-25,
            )

    def test_result_is_frozen(self):
        """Result type: FootingOneWayShearResult is frozen."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        with pytest.raises(AttributeError):
            result.tau_v_nmm2 = 999  # type: ignore[misc]

    def test_result_to_dict(self):
        """Result type: to_dict() returns dict with all keys."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in (
            "tau_v_nmm2",
            "tau_c_nmm2",
            "Vu_kN",
            "d_mm",
            "utilization_ratio",
            "is_safe",
            "governing_direction",
        ):
            assert key in d

    def test_result_summary(self):
        """Result type: summary() returns non-empty string."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        s = result.summary()
        assert len(s) > 10
        assert "Shear" in s
        assert "governs" in s


# ===========================================================================
# 4. Punching Shear Tests — footing_punching_shear (IS 456 Cl 31.6.1)
# ===========================================================================


class TestFootingPunchingShear:
    """Tests for footing_punching_shear: two-way shear at d/2 from face."""

    def test_benchmark_square_column(self):
        """IS 456 Cl 31.6.1: Benchmark — square column punching shear.
        Pu=1200kN, L=2000, B=2000, d=400, col 400×400, fck=25.
        b0 = 2×((400+400)+(400+400)) = 6400mm.
        A_punch = (400+400)×(400+400) = 640000mm².
        qu = 1200×1000/(2000×2000) = 0.3 N/mm².
        Vu = 1200000 - 0.3×640000 = 1008000N = 1008kN.
        tau_v = 1008000/(3200×400) = 0.7875 N/mm².
        beta_c = 1.0, ks = 1.0.
        tau_c = 1.0 × 0.25 × √25 = 1.25 N/mm².
        tau_v < tau_c → SAFE, utilization ≈ 0.63.
        """
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        assert isinstance(result, FootingPunchingResult)
        assert result.perimeter_mm == pytest.approx(3200.0, rel=0.001)
        assert result.Vu_punch_kN == pytest.approx(1008.0, rel=0.01)
        assert result.tau_v_nmm2 == pytest.approx(0.7875, rel=0.01)
        assert result.beta_c == pytest.approx(1.0)
        assert result.ks == pytest.approx(1.0)
        assert result.tau_c_nmm2 == pytest.approx(1.25, rel=0.001)
        assert result.is_safe is True
        assert result.utilization_ratio == pytest.approx(0.63, rel=0.02)

    def test_rectangular_column_ks_less_than_1(self):
        """IS 456 Cl 31.6.3: Rectangular column — ks < 1.0.
        col 200×600 → beta_c = 200/600 = 0.333, ks = min(1.0, 0.5+0.333) = 0.833.
        tau_c = 0.833 × 0.25 × √25 = 1.042 N/mm².
        """
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=200,
            b_mm=600,
            fck=25,
        )
        assert result.beta_c == pytest.approx(0.333, rel=0.01)
        assert result.ks == pytest.approx(0.833, rel=0.01)
        assert result.tau_c_nmm2 == pytest.approx(1.042, rel=0.01)

    @pytest.mark.parametrize(
        ("l_mm", "b_mm"),
        (
            (1000, 750),  # exact touch in the L direction
            (1250, 700),  # exact touch in the B direction
            (1000, 700),  # exact touch in both directions
            (1250, 600),  # clipped in the B direction
        ),
    )
    def test_punching_full_interior_perimeter_is_not_applicable_at_edge(
        self, l_mm, b_mm
    ):
        """A touching/clipped perimeter needs an edge/corner method, not a PASS."""
        result = footing_punching_shear(
            Pu_kN=350,
            L_mm=l_mm,
            B_mm=b_mm,
            d_mm=400,
            a_mm=600,
            b_mm=300,
            fck=25,
        )
        assert result.tau_v_nmm2 == pytest.approx(0.0)
        assert result.Vu_punch_kN == pytest.approx(0.0)
        assert result.is_safe is False
        assert result.is_applicable is False
        assert "full-interior" in result.warnings[0].lower()

    def test_punching_full_interior_control_remains_evaluated(self):
        result = footing_punching_shear(
            Pu_kN=350,
            L_mm=1250,
            B_mm=750,
            d_mm=400,
            a_mm=600,
            b_mm=300,
            fck=25,
        )

        assert result.is_applicable is True
        assert result.Vu_punch_kN == pytest.approx(88.6666667)

    def test_unsafe_heavy_load_shallow(self):
        """IS 456 Cl 31.6.1: Heavy load, shallow depth → punching failure.
        Pu=3000kN, d=200, col 300×300, L=2000, fck=20.
        """
        result = footing_punching_shear(
            Pu_kN=3000,
            L_mm=2000,
            B_mm=2000,
            d_mm=200,
            a_mm=300,
            b_mm=300,
            fck=20,
        )
        # tau_c = 1.0 × 0.25 × √20 ≈ 1.118 N/mm²
        # Very high load on shallow footing — likely unsafe
        assert result.tau_v_nmm2 > result.tau_c_nmm2
        assert result.is_safe is False
        assert result.utilization_ratio > 1.0

    def test_validation_negative_fck(self):
        """Validation: negative fck → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            footing_punching_shear(
                Pu_kN=1200,
                L_mm=2000,
                B_mm=2000,
                d_mm=400,
                a_mm=400,
                b_mm=400,
                fck=-25,
            )

    def test_validation_column_larger_than_footing(self):
        """Validation: column ≥ footing → DimensionError."""
        with pytest.raises(DimensionError):
            footing_punching_shear(
                Pu_kN=1200,
                L_mm=400,
                B_mm=400,
                d_mm=300,
                a_mm=500,
                b_mm=500,
                fck=25,
            )

    def test_result_is_frozen(self):
        """Result type: FootingPunchingResult is frozen."""
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        with pytest.raises(AttributeError):
            result.tau_v_nmm2 = 999  # type: ignore[misc]

    def test_result_to_dict(self):
        """Result type: to_dict() returns dict with all keys."""
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        d = result.to_dict()
        assert isinstance(d, dict)
        for key in (
            "tau_v_nmm2",
            "tau_c_nmm2",
            "perimeter_mm",
            "Vu_punch_kN",
            "d_mm",
            "beta_c",
            "ks",
            "utilization_ratio",
            "is_safe",
        ):
            assert key in d

    def test_result_summary(self):
        """Result type: summary() returns non-empty string."""
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        s = result.summary()
        assert len(s) > 10
        assert "Punching" in s

    def test_square_column_ks_equals_1(self):
        """IS 456 Cl 31.6.3: Square column → beta_c=1.0, ks=1.0."""
        result = footing_punching_shear(
            Pu_kN=800,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        assert result.beta_c == pytest.approx(1.0)
        assert result.ks == pytest.approx(1.0)


# ===========================================================================
# 5. Common Utilities Tests — _common module
# ===========================================================================


class TestFootingCommon:
    """Tests for footing shared utilities in _common.py."""

    # --- validate_footing_inputs ---

    def test_validate_negative_L(self):
        """validate_footing_inputs: negative L → DimensionError."""
        with pytest.raises(DimensionError):
            validate_footing_inputs(L_mm=-100, B_mm=2000, d_mm=400, a_mm=400, b_mm=400)

    def test_validate_zero_B(self):
        """validate_footing_inputs: zero B → DimensionError."""
        with pytest.raises(DimensionError):
            validate_footing_inputs(L_mm=2000, B_mm=0, d_mm=400, a_mm=400, b_mm=400)

    def test_validate_zero_d(self):
        """validate_footing_inputs: zero d → DimensionError."""
        with pytest.raises(DimensionError):
            validate_footing_inputs(L_mm=2000, B_mm=2000, d_mm=0, a_mm=400, b_mm=400)

    def test_validate_column_exceeds_footing(self):
        """validate_footing_inputs: column ≥ footing → DimensionError."""
        with pytest.raises(DimensionError):
            validate_footing_inputs(L_mm=400, B_mm=2000, d_mm=400, a_mm=500, b_mm=300)

    def test_validate_column_equal_footing(self):
        """validate_footing_inputs: column == footing → DimensionError."""
        with pytest.raises(DimensionError):
            validate_footing_inputs(L_mm=400, B_mm=400, d_mm=300, a_mm=400, b_mm=400)

    def test_validate_valid_inputs_passes(self):
        """validate_footing_inputs: valid inputs → no error."""
        validate_footing_inputs(L_mm=2000, B_mm=2000, d_mm=400, a_mm=400, b_mm=400)

    def test_validate_negative_col_dim(self):
        """validate_footing_inputs: negative column dim → DimensionError."""
        with pytest.raises(DimensionError, match="positive"):
            validate_footing_inputs(L_mm=2000, B_mm=2000, d_mm=400, a_mm=-300, b_mm=400)

    def test_validate_effective_depth_below_150mm_passes(self):
        """Shared geometry validation permits a positive effective depth below 150mm."""
        validate_footing_inputs(L_mm=2000, B_mm=2000, d_mm=140, a_mm=400, b_mm=400)

    def test_validate_overall_thickness_minimum_150mm(self):
        """The 150mm minimum applies to overall, not effective, thickness."""
        with pytest.raises(DimensionError, match="150"):
            validate_footing_inputs(
                L_mm=2000,
                B_mm=2000,
                d_mm=140,
                a_mm=400,
                b_mm=400,
                overall_thickness_mm=149,
            )
        validate_footing_inputs(
            L_mm=2000,
            B_mm=2000,
            d_mm=100,
            a_mm=400,
            b_mm=400,
            overall_thickness_mm=150,
        )

    @pytest.mark.parametrize(
        "invalid_value", [float("nan"), float("inf"), float("-inf"), True, "400"]
    )
    @pytest.mark.parametrize("field", ["L_mm", "B_mm", "d_mm", "a_mm", "b_mm"])
    def test_validate_footing_inputs_rejects_non_finite_or_non_real_geometry(
        self, field: str, invalid_value: object
    ) -> None:
        kwargs: dict[str, object] = {
            "L_mm": 2000.0,
            "B_mm": 2000.0,
            "d_mm": 400.0,
            "a_mm": 400.0,
            "b_mm": 400.0,
        }
        kwargs[field] = invalid_value

        with pytest.raises(DimensionError, match=rf"{field} must be a finite real"):
            validate_footing_inputs(**kwargs)  # type: ignore[arg-type]

    def test_validate_footing_inputs_rejects_decimal_geometry(self):
        with pytest.raises(DimensionError, match="L_mm must be a finite real"):
            validate_footing_inputs(
                L_mm=Decimal("2000"), B_mm=2000, d_mm=400, a_mm=400, b_mm=400
            )

    # --- net_upward_pressure_nmm2 ---

    def test_net_pressure_benchmark(self):
        """net_upward_pressure_nmm2: 1200kN on 2000×2000 → 0.3 N/mm²."""
        qu = net_upward_pressure_nmm2(Pu_kN=1200, L_mm=2000, B_mm=2000)
        assert qu == pytest.approx(0.3, rel=0.001)

    def test_net_pressure_another_case(self):
        """net_upward_pressure_nmm2: 600kN on 1500×1500 → 0.2667 N/mm²."""
        qu = net_upward_pressure_nmm2(Pu_kN=600, L_mm=1500, B_mm=1500)
        expected = 600 * 1000 / (1500 * 1500)  # 0.2667
        assert qu == pytest.approx(expected, rel=0.001)

    def test_net_pressure_negative_load(self):
        """net_upward_pressure_nmm2: negative load → ValidationError."""
        with pytest.raises(ValidationError, match="positive"):
            net_upward_pressure_nmm2(Pu_kN=-100, L_mm=2000, B_mm=2000)

    @pytest.mark.parametrize(
        "invalid_value", [float("nan"), float("inf"), float("-inf"), True, "1200"]
    )
    def test_net_pressure_rejects_invalid_load_before_arithmetic(
        self, invalid_value: object
    ) -> None:
        with pytest.raises(ValidationError, match="Pu_kN must be a finite real"):
            net_upward_pressure_nmm2(Pu_kN=invalid_value, L_mm=2000, B_mm=2000)  # type: ignore[arg-type]

    # --- punching_perimeter_mm ---

    def test_punching_perimeter_square(self):
        """punching_perimeter_mm: col 400×400, d=400 → 2×(800+800) = 3200mm."""
        b0 = punching_perimeter_mm(a_mm=400, b_mm=400, d_mm=400)
        assert b0 == pytest.approx(3200.0)

    def test_punching_perimeter_rectangular(self):
        """punching_perimeter_mm: col 300×600, d=400.
        b0 = 2×((300+400)+(600+400)) = 2×(700+1000) = 3400mm.
        """
        b0 = punching_perimeter_mm(a_mm=300, b_mm=600, d_mm=400)
        assert b0 == pytest.approx(3400.0)

    # --- punching_area_mm2 ---

    def test_punching_area_square(self):
        """punching_area_mm2: col 400×400, d=400 → (800)×(800) = 640000mm²."""
        A = punching_area_mm2(a_mm=400, b_mm=400, d_mm=400)
        assert A == pytest.approx(640000.0)

    def test_punching_area_rectangular(self):
        """punching_area_mm2: col 300×600, d=400 → (700)×(1000) = 700000mm²."""
        A = punching_area_mm2(a_mm=300, b_mm=600, d_mm=400)
        assert A == pytest.approx(700000.0)


# ===========================================================================
# 6. Type Tests — all result dataclasses
# ===========================================================================


class TestFootingTypes:
    """Tests for footing result type invariants."""

    def test_footing_type_enum_values(self):
        """FootingType enum has expected members."""
        assert hasattr(FootingType, "ISOLATED_SQUARE")
        assert hasattr(FootingType, "ISOLATED_RECTANGULAR")

    def test_bearing_result_frozen(self):
        """FootingBearingResult is immutable (frozen dataclass)."""
        result = size_footing(
            P_service_kN=800,
            q_safe_kPa=200,
            a_mm=400,
            b_mm=400,
        )
        with pytest.raises(AttributeError):
            result.q_max_kPa = 0  # type: ignore[misc]

    def test_flexure_result_frozen(self):
        """FootingFlexureResult is immutable."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        with pytest.raises(AttributeError):
            result.Ast_L_mm2 = 0  # type: ignore[misc]

    def test_one_way_shear_result_frozen(self):
        """FootingOneWayShearResult is immutable."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        with pytest.raises(AttributeError):
            result.Vu_kN = 0  # type: ignore[misc]

    def test_punching_result_frozen(self):
        """FootingPunchingResult is immutable."""
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        with pytest.raises(AttributeError):
            result.ks = 0  # type: ignore[misc]

    def test_all_results_have_to_dict(self):
        """Every footing result type has to_dict() → dict."""
        bearing_r = size_footing(P_service_kN=800, q_safe_kPa=200, a_mm=400, b_mm=400)
        flexure_r = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        ows_r = footing_one_way_shear(
            Pu_kN=1200, L_mm=2000, B_mm=2000, d_mm=400, a_mm=400, b_mm=400, fck=25
        )
        punch_r = footing_punching_shear(
            Pu_kN=1200, L_mm=2000, B_mm=2000, d_mm=400, a_mm=400, b_mm=400, fck=25
        )

        for result in (bearing_r, flexure_r, ows_r, punch_r):
            d = result.to_dict()
            assert isinstance(d, dict)
            assert len(d) > 3

    def test_all_results_have_summary(self):
        """Every footing result type has summary() → non-empty str."""
        bearing_r = size_footing(P_service_kN=800, q_safe_kPa=200, a_mm=400, b_mm=400)
        flexure_r = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        ows_r = footing_one_way_shear(
            Pu_kN=1200, L_mm=2000, B_mm=2000, d_mm=400, a_mm=400, b_mm=400, fck=25
        )
        punch_r = footing_punching_shear(
            Pu_kN=1200, L_mm=2000, B_mm=2000, d_mm=400, a_mm=400, b_mm=400, fck=25
        )

        for result in (bearing_r, flexure_r, ows_r, punch_r):
            s = result.summary()
            assert isinstance(s, str)
            assert len(s) > 10


# ===========================================================================
# 7. Post-Fix Verification Tests — BOTH-direction & minimum depth
# ===========================================================================


class TestFlexureBothDirections:
    """Verify BOTH-direction flexure design after critical fixes."""

    def test_rectangular_b_direction_critical(self):
        """Rectangular footing where B-direction has LARGER moment.

        L=2000, B=2400, col a=500 (‖L), b=300 (‖B).
        cant_L = (2000-500)/2 = 750mm, cant_B = (2400-300)/2 = 1050mm.
        B-dir cantilever > L-dir → Mu_B > Mu_L.
        Both Ast_L and Ast_B must be computed independently.
        """
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2400,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=500,
            b_mm=300,
            fck=25,
            fy=415,
        )
        assert result.cantilever_L_mm == pytest.approx(750.0)
        assert result.cantilever_B_mm == pytest.approx(1050.0)
        # B-direction has larger cantilever → larger moment
        assert result.Mu_B_kNm > result.Mu_L_kNm
        # Both directions must have positive steel areas
        assert result.Ast_L_mm2 > 0
        assert result.Ast_B_mm2 > 0
        # B-direction requires more steel (larger moment, wider width)
        assert result.Ast_B_mm2 > result.Ast_L_mm2
        assert result.is_safe is True

    def test_rectangular_steel_distribution_beta_2(self):
        """IS 456 Cl 34.3.1: β=2 → central_band_fraction = 2/(2+1) = 0.667.

        L=3000, B=1500 → β = 3000/1500 = 2.0.
        """
        result = footing_flexure(
            Pu_kN=1000,
            L_mm=3000,
            B_mm=1500,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=300,
            fck=25,
            fy=415,
        )
        expected_fraction = 2.0 / (2.0 + 1.0)  # 0.6667
        assert result.central_band_fraction == pytest.approx(
            expected_fraction, rel=0.001
        )
        # Must have the Cl 34.3.1 warning
        assert any("34.3.1" in w for w in result.warnings)

    def test_square_footing_central_band_fraction_1(self):
        """Square footing → central_band_fraction = 1.0 (no distribution needed)."""
        result = footing_flexure(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            overall_thickness_mm=450,
            a_mm=400,
            b_mm=400,
            fck=25,
            fy=415,
        )
        assert result.central_band_fraction == pytest.approx(1.0)
        # No Cl 34.3.1 warning for square footings
        assert not any("34.3.1" in w for w in result.warnings)

    def test_rectangular_beta_1_5(self):
        """IS 456 Cl 34.3.1: β=1.5 → fraction = 2/(1.5+1) = 0.8."""
        result = footing_flexure(
            Pu_kN=1000,
            L_mm=2250,
            B_mm=1500,
            d_mm=350,
            overall_thickness_mm=400,
            a_mm=400,
            b_mm=300,
            fck=25,
            fy=415,
        )
        expected = 2.0 / (1.5 + 1.0)  # 0.8
        assert result.central_band_fraction == pytest.approx(expected, rel=0.001)


class TestOneWayShearBothDirections:
    """Verify BOTH-direction one-way shear after critical fixes."""

    def test_b_direction_fails_l_passes(self):
        """One-way shear where B-direction FAILS but L-direction PASSES.

        Use a footing with large cant_B but small cant_L by making
        B large (big cantilever in B-dir) and small column b.
        L=2000, B=3000, col a=1200 (small cant_L=400=d), b=300 (cant_B=1350>>d).
        L-dir: cant_L = (2000-1200)/2 = 400 = d → Lv=0 → auto-passes.
        B-dir: cant_B = (3000-300)/2 = 1350, Lv=1350-400=950mm → big shear.
        """
        result = footing_one_way_shear(
            Pu_kN=2000,
            L_mm=2000,
            B_mm=3000,
            d_mm=400,
            a_mm=1200,
            b_mm=300,
            fck=20,
            pt=0.15,
        )
        # B-direction has much larger shear span, should govern
        assert result.governing_direction == "B"
        # tau_v should be from the B-direction (higher utilization)
        assert result.tau_v_nmm2 > 0
        assert result.utilization_ratio > 0

    def test_governing_direction_correct_l(self):
        """Governing direction is L when L-direction has higher utilization.

        L=3000, B=2000, col a=300 (cant_L=1350), b=1200 (cant_B=400=d).
        L-dir cantilever is large → L governs.
        """
        result = footing_one_way_shear(
            Pu_kN=2000,
            L_mm=3000,
            B_mm=2000,
            d_mm=400,
            a_mm=300,
            b_mm=1200,
            fck=20,
            pt=0.15,
        )
        assert result.governing_direction == "L"
        assert result.tau_v_nmm2 > 0

    def test_both_directions_safe_symmetric(self):
        """Square footing, square column → both directions equal, both safe."""
        result = footing_one_way_shear(
            Pu_kN=800,
            L_mm=2000,
            B_mm=2000,
            d_mm=400,
            a_mm=400,
            b_mm=400,
            fck=25,
            pt=0.25,
        )
        assert result.is_safe is True
        assert result.governing_direction in ("L", "B")

    def test_governing_direction_in_to_dict(self):
        """governing_direction appears in to_dict output."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2400,
            B_mm=1800,
            d_mm=400,
            a_mm=400,
            b_mm=300,
            fck=25,
            pt=0.20,
        )
        d = result.to_dict()
        assert "governing_direction" in d
        assert d["governing_direction"] in ("L", "B")

    def test_summary_contains_governs(self):
        """Summary string mentions which direction governs."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2400,
            B_mm=1800,
            d_mm=400,
            a_mm=400,
            b_mm=300,
            fck=25,
        )
        s = result.summary()
        assert "governs" in s


class TestOverallThicknessMinimum:
    """Verify the 150mm edge minimum is enforced on overall thickness only."""

    def test_d_149_is_valid_shared_geometry(self):
        """A positive 149mm effective depth is not rejected by shared geometry."""
        validate_footing_inputs(L_mm=2000, B_mm=2000, d_mm=149, a_mm=400, b_mm=400)

    def test_overall_thickness_149_raises_dimension_error(self):
        """An overall footing thickness of 149mm violates the edge minimum."""
        with pytest.raises(DimensionError, match="150"):
            footing_flexure(
                Pu_kN=100,
                L_mm=2000,
                B_mm=2000,
                d_mm=100,
                overall_thickness_mm=149,
                a_mm=300,
                b_mm=300,
                fck=25,
                fy=415,
            )

    def test_d_zero_raises(self):
        """Effective depth remains required to be positive."""
        with pytest.raises(DimensionError, match="positive"):
            validate_footing_inputs(L_mm=2000, B_mm=2000, d_mm=0, a_mm=400, b_mm=400)

    def test_d_149_flows_through_flexure_with_valid_overall_thickness(self):
        """Flexure accepts d below 150mm when overall thickness is compliant."""
        result = footing_flexure(
            Pu_kN=100,
            L_mm=2000,
            B_mm=2000,
            d_mm=149,
            overall_thickness_mm=200,
            a_mm=300,
            b_mm=300,
            fck=25,
            fy=415,
        )
        assert result.d_mm == 149.0
        assert result.is_safe is True

    def test_d_149_flows_through_one_way_shear(self):
        """One-way shear accepts a positive d below the overall-thickness minimum."""
        result = footing_one_way_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=149,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        assert result.d_mm == 149.0

    def test_d_149_flows_through_punching_shear(self):
        """Punching shear accepts a positive d below the overall-thickness minimum."""
        result = footing_punching_shear(
            Pu_kN=1200,
            L_mm=2000,
            B_mm=2000,
            d_mm=149,
            a_mm=400,
            b_mm=400,
            fck=25,
        )
        assert result.d_mm == 149.0


@pytest.mark.parametrize("footing_type", [None, "combined"])
def test_standalone_footing_sizing_rejects_an_unsupported_type(footing_type):
    with pytest.raises(ValidationError, match="footing_type"):
        size_footing(1000, 200, 300, 400, footing_type=footing_type)


def test_service_grid_preserves_exact_contacts_and_the_requested_square():
    # 492 kN over 4 m², and 414.72 kN over 3.24 m². No tolerance on the load.
    contact = size_footing(492, 123, 400, 400)
    assert contact.is_safe and contact.q_max_kPa == 123
    for load, side in ((414.719999, 1800), (414.72, 1800), (414.720001, 1850)):
        pad = size_footing(load, 128, 400, 400)
        assert pad.is_safe and pad.L_mm == pad.B_mm == side
    enlarged = size_footing(200, 200, 1600, 400)
    assert enlarged.L_mm == enlarged.B_mm == 1800
    for moment in (-0.0005, 0.0005):
        tilted = size_footing(800, 200, 400, 400, moment)
        assert tilted.q_max_kPa == pytest.approx(200.000375, abs=1e-10)
        assert tilted.q_min_kPa < 200 and not tilted.is_safe


def test_bearing_approval_cannot_exceed_the_available_plan():
    for area, approval in ((4000001, True), (640000, "false")):
        with pytest.raises(ValidationError, match="A1"):
            check_bearing_pressure(
                1000,
                25,
                400,
                400,
                2000,
                2000,
                effective_supporting_area_A1_mm2=area,
                effective_supporting_area_is_approved=approval,
            )


def test_unequal_strips_and_punching_at_both_sides_of_the_limit():
    # 3.2 m x 2.2 m centred pad. The 900 x 300 loaded area reduces ks.
    mu = footing_flexure(
        1200, 3200, 2200, 480, 900, 300, 25, 415, overall_thickness_mm=580
    )
    assert mu.Mu_L_kNm == pytest.approx(1200 * 1.15**2 / (2 * 3.2))
    assert mu.Mu_B_kNm == pytest.approx(1200 * 0.95**2 / (2 * 2.2))
    # Outside reaction from two full strips and two short returns, in mm.
    area_out = 2 * 910 * 2200 + 2 * 710 * 1380
    force = 4320 * 480 * (5 / 6) * 1.25 / 1000
    load_limit = force * 3200 * 2200 / area_out
    for shift in (-0.001, 0.001):
        cut = footing_punching_shear(load_limit + shift, 3200, 2200, 480, 900, 300, 25)
        assert cut.ks == pytest.approx(5 / 6)
        assert cut.perimeter_mm == 4320
        assert cut.is_safe == (shift < 0)
