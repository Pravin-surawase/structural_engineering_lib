"""
Column Design Pydantic Models.

Models for column classification, eccentricity, and axial design endpoints.
All dimensions in mm, forces in kN, stresses in N/mm².
"""

from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

# =============================================================================
# Request Models
# =============================================================================


_ColumnStrengthGrade = Annotated[float, Field(ge=250, le=550)]


class EffectiveLengthRequest(BaseModel):
    """Request model for effective length calculation per IS 456 Cl 25.2, Table 28."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        allow_inf_nan=False,
        json_schema_extra={
            "examples": [
                {
                    "l_mm": 3000.0,
                    "end_condition": "FIXED_FIXED",
                    "use_theoretical": False,
                }
            ]
        },
    )

    l_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Unsupported length of column (mm)",
        examples=[3000.0, 4500.0, 6000.0],
    )
    end_condition: str = Field(
        ...,
        description=(
            "IS 456 Table 28 end condition. One of: "
            "FIXED_FIXED, FIXED_HINGED, FIXED_FIXED_SWAY, FIXED_FREE, "
            "HINGED_HINGED, FIXED_PARTIAL, HINGED_PARTIAL"
        ),
        examples=["FIXED_FIXED", "FIXED_HINGED", "HINGED_HINGED"],
    )
    use_theoretical: bool = Field(
        False,
        description=(
            "Use theoretical (Euler) values instead of recommended. "
            "Cases 6 and 7 have no theoretical values; recommended is used."
        ),
    )


class EffectiveLengthResponse(BaseModel):
    """Response model for effective length calculation."""

    le_mm: float = Field(
        description="Effective length of column (mm)",
        examples=[1950.0, 3000.0],
    )
    ratio: float = Field(
        description="Effective length ratio le/l",
        examples=[0.65, 1.0],
    )
    end_condition: str = Field(
        description="End condition used",
        examples=["FIXED_FIXED", "HINGED_HINGED"],
    )
    method: Literal["recommended", "theoretical"] = Field(
        description="Method used: 'recommended' or 'theoretical'",
        examples=["recommended", "theoretical"],
    )


class ColumnClassifyRequest(BaseModel):
    """Request model for column classification (short vs slender)."""

    model_config = ConfigDict(extra="forbid")

    le_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Effective length of column (mm)",
        examples=[3000.0, 4500.0, 6000.0],
    )
    D_mm: float = Field(
        ...,
        gt=0,
        le=3000,
        description="Least lateral dimension of column (mm)",
        examples=[300.0, 400.0, 500.0],
    )


class ColumnEccentricityRequest(BaseModel):
    """Request model for minimum eccentricity calculation."""

    model_config = ConfigDict(extra="forbid")

    l_unsupported_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Unsupported length of column (mm)",
        examples=[3000.0, 4500.0, 6000.0],
    )
    D_mm: float = Field(
        ...,
        gt=0,
        le=3000,
        description="Lateral dimension of column in the direction considered (mm)",
        examples=[300.0, 400.0, 500.0],
    )


class ColumnAxialRequest(BaseModel):
    """Request model for short column axial capacity calculation."""

    model_config = ConfigDict(
        extra="forbid",
        populate_by_name=True,
        strict=True,
        allow_inf_nan=False,
        json_schema_extra={
            "examples": [
                {
                    "fck": 25.0,
                    "fy": 415.0,
                    "Ag_mm2": 120000.0,
                    "Asc_mm2": 1884.96,
                }
            ]
        },
    )

    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Characteristic compressive strength of concrete (N/mm²)",
        examples=[20.0, 25.0, 30.0, 40.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Yield strength of reinforcement steel (N/mm²)",
        examples=[415.0, 500.0, 550.0],
    )
    Ag_mm2: float = Field(
        ...,
        gt=0,
        le=9000000,
        description="Gross cross-sectional area of column (mm²)",
        examples=[90000.0, 120000.0, 160000.0],
    )
    Asc_mm2: float = Field(
        ...,
        ge=0,
        description="Area of longitudinal reinforcement (mm²)",
        examples=[1256.64, 1800.0, 2513.27],
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "ColumnAxialRequest":
        """Validate cross-field constraints."""
        if self.Asc_mm2 >= self.Ag_mm2:
            raise ValueError(
                f"Asc_mm2 ({self.Asc_mm2}) must be less than Ag_mm2 ({self.Ag_mm2})"
            )
        return self


# =============================================================================
# Response Models
# =============================================================================


class ColumnClassifyResponse(BaseModel):
    """Response model for column classification."""

    classification: str = Field(
        description="Column classification: 'SHORT' or 'SLENDER'",
        examples=["SHORT", "SLENDER"],
    )
    slenderness_ratio: float = Field(
        description="Slenderness ratio le/D",
        examples=[10.0, 16.0],
    )


class ColumnEccentricityResponse(BaseModel):
    """Response model for minimum eccentricity."""

    e_min_mm: float = Field(
        description="Minimum eccentricity per IS 456 Cl. 25.4 (mm)",
        examples=[20.0, 25.0],
    )


class ColumnAxialResponse(BaseModel):
    """Response model for short column axial capacity."""

    Pu_kN: float = Field(
        description="Ultimate axial load capacity (kN)",
    )
    fck: float = Field(
        description="Concrete strength used (N/mm²)",
    )
    fy: float = Field(
        description="Steel yield strength used (N/mm²)",
    )
    Ag_mm2: float = Field(
        description="Gross cross-sectional area (mm²)",
    )
    Asc_mm2: float = Field(
        description="Area of longitudinal steel (mm²)",
    )
    Ac_mm2: float = Field(
        description="Net concrete area Ag - Asc (mm²)",
    )
    steel_ratio: float = Field(
        description="Reinforcement ratio Asc/Ag",
    )
    is_safe: bool = Field(
        description="Within the 0.8–4% analysis domain. No applied load is checked.",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Design warnings (e.g., steel ratio out of code limits)",
    )


# =============================================================================
# Uniaxial Bending Models
# =============================================================================


class ColumnUniaxialRequest(BaseModel):
    """Request model for short column uniaxial bending design per IS 456 Cl 39.5."""

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, strict=True, allow_inf_nan=False
    )

    Pu_kN: float = Field(
        ...,
        ge=0,
        description="Factored axial load (kN)",
        examples=[1200.0, 800.0, 0.0],
    )
    Mu_kNm: float = Field(
        ...,
        ge=0,
        description="Factored uniaxial moment (kNm)",
        examples=[150.0, 100.0, 50.0],
    )
    b_mm: float = Field(
        ...,
        ge=100,
        le=2000,
        description="Column width perpendicular to bending axis (mm)",
        examples=[300.0, 400.0, 500.0],
    )
    D_mm: float = Field(
        ...,
        ge=100,
        le=2000,
        description="Column depth in direction of bending (mm)",
        examples=[300.0, 450.0, 600.0],
    )
    le_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Effective length of column (mm)",
        examples=[3000.0, 4500.0, 6000.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Characteristic concrete strength (N/mm²)",
        examples=[20.0, 25.0, 30.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0, 500.0],
    )
    Asc_mm2: float = Field(
        ...,
        gt=0,
        description="Total longitudinal reinforcement area, symmetrically placed (mm²)",
        examples=[2700.0, 1800.0, 3600.0],
    )
    d_prime_mm: float = Field(
        ...,
        gt=0,
        le=500,
        description="Cover to centroid of reinforcement from nearest face (mm). Must be less than D/2.",
        examples=[40.0, 50.0, 60.0],
    )
    l_unsupported_mm: float | None = Field(
        None,
        gt=0,
        le=50000,
        description="Unsupported length for min eccentricity per Cl 25.4 (mm). "
        "If omitted, minimum eccentricity check is skipped.",
        examples=[3000.0, 4500.0],
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "ColumnUniaxialRequest":
        """Validate cross-field constraints."""
        if self.d_prime_mm >= self.D_mm / 2:
            raise ValueError(
                f"d_prime_mm ({self.d_prime_mm}) must be less than "
                f"D_mm/2 ({self.D_mm / 2})"
            )
        return self


class ColumnUniaxialResponse(BaseModel):
    """Response model for short column uniaxial bending design."""

    ok: bool = Field(
        description="Short about both axes and within the P-M capacity envelope",
    )
    utilization: float = Field(
        description="Radial section utilization. Check classification and ok separately.",
        examples=[0.72, 0.95, 1.15],
    )
    Pu_cap_kN: float = Field(
        description="Capacity axial load at the same Pu/Mu slope (kN)",
    )
    Mu_cap_kNm: float = Field(
        description="Capacity moment at the same Pu/Mu slope (kNm)",
    )
    classification: str = Field(
        description="Column classification: 'SHORT' or 'SLENDER'",
        examples=["SHORT", "SLENDER"],
    )
    eccentricity_mm: float | None = Field(
        description="Actual eccentricity e = M/P (mm), or null for pure bending.",
    )
    unavailable_values: dict[str, dict[str, str]] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    e_min_mm: float | None = Field(
        None,
        description="Minimum eccentricity per IS 456 Cl 25.4 (mm), if l_unsupported_mm was provided",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Code compliance warnings",
    )
    method: str | None = Field(
        None, description="Versioned concrete and steel section-equilibrium profile"
    )


# =============================================================================
# P-M Interaction Curve Models
# =============================================================================


class PMInteractionRequest(BaseModel):
    """Request model for P-M interaction curve generation."""

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, strict=True, allow_inf_nan=False
    )

    b_mm: float = Field(
        ...,
        gt=0,
        le=3000,
        description="Column width perpendicular to bending axis (mm)",
        examples=[300.0, 400.0],
    )
    D_mm: float = Field(
        ...,
        gt=0,
        le=3000,
        description="Column depth in bending direction (mm)",
        examples=[400.0, 500.0, 600.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Characteristic compressive strength of concrete (N/mm²)",
        examples=[25.0, 30.0, 40.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Characteristic yield strength of steel (N/mm²)",
        examples=[415.0, 500.0],
    )
    Asc_mm2: float = Field(
        ...,
        gt=0,
        le=100000,
        description="Total area of longitudinal reinforcement (mm²)",
        examples=[2400.0, 3000.0, 4800.0],
    )
    d_prime_mm: float = Field(
        ...,
        gt=0,
        le=200,
        description="Cover to centroid of reinforcement from nearest face (mm)",
        examples=[40.0, 50.0, 60.0],
    )
    n_points: int = Field(
        default=50,
        ge=10,
        le=500,
        description="Number of points on the interaction curve (default 50, min 10)",
        examples=[50, 100],
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "PMInteractionRequest":
        """Validate cross-field constraints."""
        if self.d_prime_mm >= self.D_mm / 2:
            raise ValueError(
                f"d_prime_mm ({self.d_prime_mm}) must be less than "
                f"D_mm/2 ({self.D_mm / 2})"
            )
        return self


class PMPoint(BaseModel):
    """A single point on the P-M interaction curve."""

    Pu_kN: float = Field(..., description="Axial force (kN)")
    Mu_kNm: float = Field(..., description="Moment (kN·m)")


class PMInteractionResponse(BaseModel):
    """Response model for P-M interaction curve."""

    points: list[PMPoint] = Field(
        ..., description="Points on the P-M interaction curve"
    )
    Pu_0_kN: float = Field(..., description="Pure axial capacity (kN)")
    Mu_0_kNm: float = Field(..., description="Pure bending capacity (kN·m)")
    Pu_bal_kN: float = Field(..., description="Balanced point axial load (kN)")
    Mu_bal_kNm: float = Field(..., description="Balanced point moment capacity (kN·m)")
    fck: float = Field(..., description="Concrete strength used (N/mm²)")
    fy: float = Field(..., description="Steel yield strength used (N/mm²)")
    b_mm: float = Field(..., description="Column width (mm)")
    D_mm: float = Field(..., description="Column depth (mm)")
    Asc_mm2: float = Field(..., description="Total steel area (mm²)")
    d_prime_mm: float = Field(..., description="Cover to steel centroid (mm)")
    clause_ref: str = Field(default="Cl. 39.5", description="IS 456 clause reference")
    warnings: list[str] = Field(default_factory=list, description="Design warnings")
    method: str | None = Field(
        None, description="Versioned concrete and steel section-equilibrium profile"
    )


# =============================================================================
# Biaxial Bending Check Models (IS 456 Cl. 39.6)
# =============================================================================


class BiaxialCheckRequest(BaseModel):
    """Request model for biaxial bending check per IS 456 Cl 39.6 (Bresler load contour)."""

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, strict=True, allow_inf_nan=False
    )

    Pu_kN: float = Field(
        ...,
        ge=0,
        description="Factored axial load (kN)",
        examples=[1500.0, 800.0, 2000.0],
    )
    Mux_kNm: float = Field(
        ...,
        ge=0,
        description="Factored moment about x-axis (kNm)",
        examples=[120.0, 80.0, 200.0],
    )
    Muy_kNm: float = Field(
        ...,
        ge=0,
        description="Factored moment about y-axis (kNm)",
        examples=[80.0, 60.0, 150.0],
    )
    b_mm: float = Field(
        ...,
        ge=100,
        le=3000,
        description="Column width in mm",
        examples=[300.0, 400.0, 500.0],
    )
    D_mm: float = Field(
        ...,
        ge=100,
        le=3000,
        description="Column depth in mm",
        examples=[400.0, 500.0, 600.0],
    )
    le_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Effective length in mm",
        examples=[3000.0, 4500.0, 6000.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Concrete grade (N/mm²)",
        examples=[20.0, 25.0, 30.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0, 500.0],
    )
    Asc_mm2: float = Field(
        ...,
        gt=0,
        le=100000,
        description="Total steel area in mm²",
        examples=[2400.0, 3600.0, 4800.0],
    )
    d_prime_mm: float = Field(
        ...,
        gt=0,
        le=500,
        description="Cover to steel centroid in mm",
        examples=[40.0, 50.0, 60.0],
    )
    l_unsupported_mm: float | None = Field(
        None,
        gt=0,
        le=50000,
        description="Unsupported length in mm (optional, for min eccentricity check)",
        examples=[3000.0, 4500.0],
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "BiaxialCheckRequest":
        """Validate cross-field constraints."""
        if self.d_prime_mm >= self.D_mm / 2:
            raise ValueError(
                f"d_prime_mm ({self.d_prime_mm}) must be less than "
                f"D_mm/2 ({self.D_mm / 2})"
            )
        return self


class BiaxialCheckResponse(BaseModel):
    """Response model for biaxial bending check per IS 456 Cl 39.6."""

    Pu_kN: float = Field(description="Applied axial load (kN)")
    Mux_kNm: float = Field(description="Applied moment about x-axis (kNm)")
    Muy_kNm: float = Field(description="Applied moment about y-axis (kNm)")
    Mux1_kNm: float = Field(
        description="Uniaxial moment capacity about x-axis when Pu acts alone (kNm)"
    )
    Muy1_kNm: float = Field(
        description="Uniaxial moment capacity about y-axis when Pu acts alone (kNm)"
    )
    Puz_kN: float = Field(description="Pure axial capacity Puz per Cl 39.6 (kN)")
    alpha_n: float = Field(
        description="Bresler exponent alpha_n interpolated from Pu/Puz"
    )
    interaction_ratio: float | None = Field(
        description="Bresler interaction ratio (Mux/Mux1)^an + (Muy/Muy1)^an. "
        "Null when insufficient capacity prevents evaluation."
    )
    unavailable_values: dict[str, dict[str, str]] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    is_safe: bool = Field(description="True if interaction_ratio <= 1.0")
    classification: int = Field(
        description="Column classification: 1 = SHORT, 2 = SLENDER"
    )
    clause_ref: str = Field(default="Cl. 39.6", description="IS 456 clause reference")
    warnings: list[str] = Field(
        default_factory=list, description="Code compliance warnings"
    )


# =============================================================================
# Additional Moment Models (IS 456 Cl. 39.7.1)
# =============================================================================


class AdditionalMomentRequest(BaseModel):
    """Request for additional moment calculation per IS 456 Cl 39.7.1."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    Pu_kN: float = Field(
        ..., ge=0, description="Factored axial load (kN)", examples=[1500.0]
    )
    b_mm: float = Field(
        ...,
        ge=100,
        le=3000,
        description="Column width (mm)",
        examples=[300.0],
    )
    D_mm: float = Field(
        ...,
        ge=100,
        le=3000,
        description="Column depth (mm)",
        examples=[450.0],
    )
    lex_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Effective length about x-axis (mm)",
        examples=[6000.0],
    )
    ley_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Effective length about y-axis (mm)",
        examples=[4500.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Concrete strength (N/mm²)",
        examples=[25.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0],
    )
    Asc_mm2: float = Field(
        ..., ge=0, description="Total steel area (mm²)", examples=[2400.0]
    )
    d_prime_mm: float = Field(
        ...,
        gt=0,
        le=200,
        description="Cover to steel centroid (mm)",
        examples=[50.0],
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "AdditionalMomentRequest":
        """Validate cross-field constraints."""
        if self.d_prime_mm >= self.D_mm / 2:
            raise ValueError(
                f"d_prime_mm ({self.d_prime_mm}) must be less than "
                f"D_mm/2 ({self.D_mm / 2})"
            )
        return self


class AdditionalMomentResponse(BaseModel):
    """Response for additional moment per IS 456 Cl 39.7.1."""

    eadd_x_mm: float = Field(description="Additional eccentricity about x-axis (mm)")
    Max_kNm: float = Field(description="Additional moment about x-axis (kN·m)")
    slenderness_ratio_x: float = Field(description="le_x / D")
    is_slender_x: bool = Field(description="True if le_x/D >= 12")

    eadd_y_mm: float = Field(description="Additional eccentricity about y-axis (mm)")
    May_kNm: float = Field(description="Additional moment about y-axis (kN·m)")
    slenderness_ratio_y: float = Field(description="le_y / b")
    is_slender_y: bool = Field(description="True if le_y/b >= 12")

    k: float = Field(description="Legacy x-plane alias of k_x per Cl 39.7.1.1")
    k_x: float | None = Field(default=None, description="x-plane reduction factor")
    k_y: float | None = Field(default=None, description="y-plane reduction factor")
    Max_reduced_kNm: float = Field(
        description="Reduced additional moment x-axis (kN·m)"
    )
    May_reduced_kNm: float = Field(
        description="Reduced additional moment y-axis (kN·m)"
    )
    Puz_kN: float = Field(description="Pure axial crush capacity (kN)")
    Pb_kN: float = Field(description="Legacy x-plane alias of Pb_x_kN (kN)")
    Pb_x_kN: float | None = Field(
        default=None, description="x-plane prescribed-strain Pb (kN)"
    )
    Pb_y_kN: float | None = Field(
        default=None, description="y-plane prescribed-strain Pb (kN)"
    )
    reduction_method: str | None = Field(
        default=None, description="Versioned per-plane reduction convention"
    )

    Pu_kN: float = Field(description="Applied axial load (kN)")
    b_mm: float = Field(description="Column width (mm)")
    D_mm: float = Field(description="Column depth (mm)")
    lex_mm: float = Field(description="Effective length x-axis (mm)")
    ley_mm: float = Field(description="Effective length y-axis (mm)")

    clause_ref: str = Field(default="Cl. 39.7.1", description="IS 456 clause reference")
    warnings: list[str] = Field(default_factory=list, description="Design warnings")


# =============================================================================
# Long Column Design (Cl 39.7)
# =============================================================================


class LongColumnRequest(BaseModel):
    """Request for long (slender) column design per IS 456 Cl 39.7."""

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, strict=True, allow_inf_nan=False
    )

    Pu_kN: float = Field(
        ..., ge=0, description="Factored axial load (kN)", examples=[1500.0]
    )
    M1x_kNm: float = Field(
        0.0, description="Smaller end moment about x (kNm)", examples=[30.0]
    )
    M2x_kNm: float = Field(
        0.0, description="Larger end moment about x (kNm)", examples=[80.0]
    )
    M1y_kNm: float = Field(
        0.0, description="Smaller end moment about y (kNm)", examples=[20.0]
    )
    M2y_kNm: float = Field(
        0.0, description="Larger end moment about y (kNm)", examples=[60.0]
    )
    b_mm: float = Field(
        ..., gt=0, le=2000, description="Column width (mm)", examples=[300.0]
    )
    D_mm: float = Field(
        ..., gt=0, le=2000, description="Column depth (mm)", examples=[450.0]
    )
    lex_mm: float = Field(
        ...,
        gt=0,
        le=100000,
        description="Effective length about x (mm)",
        examples=[6000.0],
    )
    ley_mm: float = Field(
        ...,
        gt=0,
        le=100000,
        description="Effective length about y (mm)",
        examples=[4500.0],
    )
    l_unsupported_mm: float = Field(
        ...,
        gt=0,
        le=100000,
        description="Unsupported member length used for minimum eccentricity (mm)",
        examples=[6000.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Concrete strength (N/mm²)",
        examples=[25.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0],
    )
    Asc_mm2: float = Field(
        ..., gt=0, description="Total steel area (mm²)", examples=[2400.0]
    )
    d_prime_mm: float = Field(
        ..., gt=0, description="Cover to steel centroid (mm)", examples=[50.0]
    )
    braced: bool = Field(True, description="True if column is braced against sway")

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "LongColumnRequest":
        """Validate cross-field constraints."""
        if self.d_prime_mm >= self.D_mm / 2:
            raise ValueError(
                f"d_prime_mm ({self.d_prime_mm}) must be less than "
                f"D_mm/2 ({self.D_mm / 2})"
            )
        for axis in ("x", "y"):
            if (f"M1{axis}_kNm" in self.model_fields_set) != (
                f"M2{axis}_kNm" in self.model_fields_set
            ):
                raise ValueError(
                    f"Supply both signed end moments about {axis}, including explicit zeros"
                )
        return self


class LongColumnResponse(BaseModel):
    """Response for long column design."""

    Pu_kN: float
    Mux_design_kNm: float
    Muy_design_kNm: float
    is_safe: bool
    classification_x: str
    classification_y: str
    is_slender_x: bool
    is_slender_y: bool
    eadd_x_mm: float
    eadd_y_mm: float
    Max_kNm: float
    May_kNm: float
    k: float = Field(description="Legacy x-plane alias of k_x per Cl 39.7.1.1")
    k_x: float | None = Field(default=None, description="x-plane reduction factor")
    k_y: float | None = Field(default=None, description="y-plane reduction factor")
    Max_reduced_kNm: float
    May_reduced_kNm: float
    interaction_ratio: float | None
    unavailable_values: dict[str, dict[str, str]] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    governing_check: str
    Puz_kN: float
    Pb_kN: float = Field(description="Legacy x-plane alias of Pb_x_kN (kN)")
    Pb_x_kN: float | None = Field(
        default=None, description="x-plane prescribed-strain Pb (kN)"
    )
    Pb_y_kN: float | None = Field(
        default=None, description="y-plane prescribed-strain Pb (kN)"
    )
    reduction_method: str | None = Field(
        default=None, description="Versioned per-plane reduction convention"
    )
    b_mm: float
    D_mm: float
    lex_mm: float
    ley_mm: float
    braced: bool
    clause_ref: str = "Cl. 39.7"
    warnings: list[str] = []


# =============================================================================
# Helical Reinforcement (Cl 39.4)
# =============================================================================


class HelicalCheckRequest(BaseModel):
    """Request for helical reinforcement check per IS 456 Cl 39.4."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    D_mm: float = Field(
        ..., gt=0, description="Column outer diameter (mm)", examples=[450.0]
    )
    D_core_mm: float = Field(
        ...,
        gt=0,
        description="Spiral centreline diameter (mm). Outside core equals D_core_mm + d_helix_mm.",
        examples=[350.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Concrete strength (N/mm²)",
        examples=[25.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0],
    )
    d_helix_mm: float = Field(
        ..., gt=0, description="Helix bar diameter (mm)", examples=[8.0]
    )
    pitch_mm: float = Field(..., gt=0, description="Helix pitch (mm)", examples=[50.0])
    Pu_axial_kN: float = Field(
        ..., gt=0, description="Short column axial capacity (kN)", examples=[2000.0]
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "HelicalCheckRequest":
        """Validate cross-field constraints."""
        if (
            self.D_core_mm + self.d_helix_mm >= self.D_mm
            or self.D_core_mm <= self.d_helix_mm
        ):
            raise ValueError(
                "D_core_mm must leave positive inside diameter and outside cover"
            )
        return self


class HelicalCheckResponse(BaseModel):
    """Conditional volume and pitch check. Member eligibility requires the cage."""

    is_adequate: bool
    enhancement_factor: float
    Pu_enhanced_kN: float
    helical_ratio_provided: float
    helical_ratio_required: float
    pitch_mm: float
    min_pitch_mm: float
    max_pitch_mm: float
    pitch_ok: bool
    D_core_mm: float
    clause_ref: str = "Cl. 39.4"
    warnings: list[str] = []


# =============================================================================
# Column Design Orchestrator
# =============================================================================


class ColumnDesignRequest(BaseModel):
    """Request for unified column design per IS 456."""

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, strict=True, allow_inf_nan=False
    )

    Pu_kN: float = Field(
        ..., ge=0, description="Factored axial load (kN)", examples=[1500.0]
    )
    Mux_kNm: float = Field(
        0.0,
        ge=0,
        description="Applied x-moment magnitude (kNm); for slender members abs(M2x) must cover this demand.",
        examples=[120.0],
    )
    Muy_kNm: float = Field(
        0.0,
        ge=0,
        description="Applied y-moment magnitude (kNm); for slender members abs(M2y) must cover this demand.",
        examples=[80.0],
    )
    b_mm: float = Field(
        ..., gt=0, le=2000, description="Column width (mm)", examples=[300.0]
    )
    D_mm: float = Field(
        ..., gt=0, le=2000, description="Column depth (mm)", examples=[450.0]
    )
    l_mm: float = Field(
        ..., gt=0, le=50000, description="Unsupported length (mm)", examples=[3500.0]
    )
    end_condition: str = Field(
        "FIXED_FIXED",
        description="End condition per Table 28",
        examples=["FIXED_FIXED", "FIXED_HINGED"],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Concrete strength (N/mm²)",
        examples=[25.0],
    )
    fy_nmm2: _ColumnStrengthGrade = Field(
        ...,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0],
    )
    Asc_mm2: float = Field(
        ..., gt=0, description="Total steel area (mm²)", examples=[2400.0]
    )
    d_prime_mm: float = Field(
        50.0, gt=0, description="Cover to steel centroid (mm)", examples=[50.0]
    )
    l_unsupported_mm: float | None = Field(
        None,
        description="Same physical unsupported length as l_mm (mm)",
        examples=[3500.0],
    )
    braced: bool = Field(True, description="Braced against sway")
    M1x_kNm: float | None = Field(
        None,
        description="Signed end 1 moment about x, concurrent with its other component (smaller magnitude for slender)",
        examples=[30.0],
    )
    M2x_kNm: float | None = Field(
        None,
        description="Signed end 2 moment about x, concurrent with its other component (larger magnitude for slender)",
        examples=[80.0],
    )
    M1y_kNm: float | None = Field(
        None,
        description="Signed end 1 moment about y, concurrent with its other component (smaller magnitude for slender)",
        examples=[20.0],
    )
    M2y_kNm: float | None = Field(
        None,
        description="Signed end 2 moment about y, concurrent with its other component (larger magnitude for slender)",
        examples=[60.0],
    )

    @model_validator(mode="after")
    def validate_cross_fields(self) -> "ColumnDesignRequest":
        """Validate cross-field constraints."""
        if self.d_prime_mm >= self.D_mm / 2:
            raise ValueError(
                f"d_prime_mm ({self.d_prime_mm}) must be less than "
                f"D_mm/2 ({self.D_mm / 2})"
            )
        return self


class ColumnDesignResponse(BaseModel):
    """Review-complete response for the unified rectangular-column check."""

    Pu_kN: float
    Mux_applied_kNm: float
    Muy_applied_kNm: float
    Mux_design_kNm: float | None
    Muy_design_kNm: float | None
    is_safe: bool
    classification: Literal["SHORT", "SLENDER"]
    classification_x: Literal["SHORT", "SLENDER"]
    classification_y: Literal["SHORT", "SLENDER"]
    le_x_mm: float
    le_y_mm: float
    slenderness_x: float
    slenderness_y: float
    emin_x_mm: float
    emin_y_mm: float
    Mux_min_kNm: float
    Muy_min_kNm: float
    Ma_x_kNm: float | None = None
    Ma_y_kNm: float | None = None
    governing_check: str
    checks: dict[str, Any]
    clause_refs: list[str]
    warnings: list[str] = Field(default_factory=list)
    result_envelope: dict[str, Any]
    review_status: Literal["QUALIFIED_REVIEW_REQUIRED"]
    qualified_review_required: Literal[True]


# =============================================================================
# Column Detailing Models (IS 456 Cl. 26.5.3)
# =============================================================================


class ColumnDetailingRequest(BaseModel):
    """Request for column detailing check per IS 456 Cl 26.5.3."""

    model_config = ConfigDict(
        extra="forbid", populate_by_name=True, strict=True, allow_inf_nan=False
    )

    b_mm: float = Field(
        ...,
        ge=100,
        le=5000,
        description="Column width (mm)",
        examples=[300.0, 400.0, 500.0],
    )
    D_mm: float = Field(
        ...,
        ge=100,
        le=5000,
        description="Column depth (mm)",
        examples=[300.0, 450.0, 600.0],
    )
    cover_mm: float = Field(
        40.0,
        ge=15,
        le=100,
        description="Clear cover (mm)",
        examples=[40.0, 50.0],
    )
    fck_nmm2: float = Field(
        25.0,
        ge=15,
        le=80,
        alias="fck",
        description="Concrete grade (N/mm²)",
        examples=[20.0, 25.0, 30.0],
    )
    fy_nmm2: float = Field(
        415.0,
        ge=250,
        le=600,
        alias="fy",
        description="Steel yield strength (N/mm²)",
        examples=[415.0, 500.0],
    )
    num_bars: int = Field(
        ...,
        ge=3,
        le=60,
        description="Number of longitudinal bars",
        examples=[4, 6, 8],
    )
    bar_dia_mm: float = Field(
        ...,
        ge=8,
        le=50,
        description="Longitudinal bar diameter (mm)",
        examples=[16.0, 20.0, 25.0],
    )
    tie_dia_mm: float | None = Field(
        None,
        ge=6,
        le=20,
        description="Tie diameter (mm), auto-computed if None",
        examples=[8.0, 10.0],
    )
    is_circular: bool = Field(
        False,
        description="True for circular columns",
    )
    at_lap_section: bool = Field(
        False,
        description="True if checking at lap splice location",
    )


class ColumnDetailingResponse(BaseModel):
    """Response for column detailing check per IS 456 Cl 26.5.3."""

    b_mm: float
    D_mm: float
    Ag_mm2: float
    num_bars: int
    bar_dia_mm: float
    Asc_provided_mm2: float
    steel_ratio: float
    min_steel_ok: bool
    max_steel_ok: bool
    min_bars_ok: bool
    min_bar_dia_ok: bool
    bar_spacing_mm: float
    bar_spacing_ok: bool
    tie_dia_mm: float
    tie_dia_required_mm: float
    tie_spacing_mm: float
    max_tie_spacing_mm: float
    tie_spacing_ok: bool
    cross_ties_needed: bool
    numeric_precheck_passed: bool
    physical_restraint_status: Literal["HOLD"]
    is_valid: bool
    clause_ref: str
    warnings: list[str]


# =============================================================================
# Ductile Detailing Models (IS 13920:2016 Cl 7)
# =============================================================================


class RectangularLinkLayoutRequest(BaseModel):
    """Equal-diameter perimeter link and engaged cross-ties in mm.

    Interior leg axes are measured from the left and top outside core faces.
    The reference must establish hook engagement and alternation.
    """

    model_config = ConfigDict(strict=True, allow_inf_nan=False, extra="forbid")
    core_width_mm: float
    core_depth_mm: float
    link_diameter_mm: float
    largest_longitudinal_mm: float
    cross_tie_x_mm: list[float]
    cross_tie_y_mm: list[float]
    engagement_reference: str


class ColumnDuctileDetailingRequest(BaseModel):
    """Explicit rectangular-column special-confinement check request."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    b_mm: float = Field(
        ...,
        ge=200,
        le=5000,
        description="One rectangular column dimension (mm)",
        examples=[300.0, 400.0, 500.0],
    )
    D_mm: float = Field(
        ...,
        ge=200,
        le=5000,
        description="Other rectangular column dimension (mm)",
        examples=[400.0, 500.0, 600.0],
    )
    clear_height_mm: float = Field(
        ...,
        gt=0,
        le=50000,
        description="Clear height of column between floors (mm)",
        examples=[3000.0, 4500.0],
    )
    bar_dia_mm: float = Field(
        ...,
        ge=8,
        le=50,
        description="Smallest longitudinal bar diameter (mm)",
        examples=[16.0, 20.0, 25.0],
    )
    fck_nmm2: float = Field(
        ...,
        ge=15,
        le=80,
        alias="fck",
        description="Characteristic concrete strength (N/mm²)",
        examples=[20.0, 25.0, 30.0],
    )
    fy_nmm2: float = Field(
        ...,
        ge=250,
        le=600,
        alias="fy",
        description="Yield strength of steel (N/mm²)",
        examples=[415.0, 500.0],
    )
    Ag_mm2: float = Field(
        ...,
        gt=0,
        description="Actual gross area (mm²); must equal b_mm × D_mm",
        examples=[200000.0],
    )
    Ak_mm2: float = Field(
        ...,
        gt=0,
        description="Overall outside area of the perimeter link (mm²)",
        examples=[134400.0],
    )
    h_mm: float = Field(
        ...,
        gt=0,
        description="Largest restrained panel measured outside to outside (mm)",
        examples=[420.0],
    )
    provided_confining_spacing_mm: float = Field(
        ...,
        gt=0,
        description="Provided special-confinement hoop spacing (mm)",
        examples=[100.0],
    )
    provided_confining_length_mm: float = Field(
        ...,
        gt=0,
        description="Provided special-confinement zone length (mm)",
        examples=[500.0],
    )
    provided_ash_mm2: float = Field(
        ...,
        gt=0,
        description="Section area of one link bar (mm²)",
        examples=[225.0],
    )
    is_is13920_applicable: StrictBool = Field(
        ...,
        description="Caller-confirmed IS 13920 applicability decision",
        examples=[True],
    )
    applicability_basis: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Basis used by the caller to establish IS 13920 applicability",
        examples=["Project seismic design basis"],
    )
    link_layout: RectangularLinkLayoutRequest | None = None
    is_rectangular_section: StrictBool = Field(
        ...,
        description="Must be true; non-rectangular sections are unsupported",
        examples=[True],
    )

    @model_validator(mode="after")
    def validate_bounded_section(self) -> "ColumnDuctileDetailingRequest":
        """Reject implicit or unsupported geometry before calculation."""
        if self.Ak_mm2 >= self.Ag_mm2:
            raise ValueError("Ak_mm2 must be less than Ag_mm2")
        if self.h_mm > max(self.b_mm, self.D_mm):
            raise ValueError("h_mm cannot exceed the larger column dimension")
        return self


class ColumnDuctileDetailingError(BaseModel):
    """A structured IS 13920 column-detailing finding."""

    code: str
    severity: str
    message: str
    field: str | None = None
    hint: str | None = None
    clause: str | None = None
    recovery: str | None = None


class ColumnDuctileDetailingResponse(BaseModel):
    """Bounded rectangular-column special-confinement result."""

    is_geometry_valid: bool
    min_pt: float = Field(description="IS 456 companion minimum steel percentage")
    max_pt: float = Field(description="IS 456 companion maximum steel percentage")
    confining_spacing_mm: float
    confining_length_mm: float
    ash_required_mm2: float
    ash_expression_1_mm2: float
    ash_expression_2_mm2: float
    governing_ash_expression: str
    provided_confining_spacing_mm: float
    provided_confining_length_mm: float
    provided_ash_mm2: float
    spacing_passed: bool
    length_passed: bool
    ash_passed: bool
    confinement_status: Literal["HOLD", "FAIL", "PASS"]
    layout_status: Literal["NOT_EVALUATED", "HOLD", "FAIL", "PASS"]
    outside_panel_mm: float | None
    outside_core_area_mm2: float | None
    engagement_reference: str | None
    is_compliant: bool
    applicability_basis: str
    errors: list[ColumnDuctileDetailingError]
    result_kind: str
    compliance_scope: str
    longitudinal_reinforcement_status: str
    applicability_status: str
    standard: str
    source_reference: str
    clause_refs: list[str]
    companion_standard: str
    companion_clause_refs: list[str]
