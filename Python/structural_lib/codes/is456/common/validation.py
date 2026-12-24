"""Fail-fast validators for IS 456 math functions.

These validators raise immediately on invalid input, unlike the
accumulate-errors pattern in :mod:`structural_lib.core.validation`
which collects all errors into a list for the services layer.

Use these validators inside ``codes/is456/`` pure-math functions
where computation cannot proceed with invalid inputs.

References:
    IS 456:2000 Cl. 26.5.1.1 (reinforcement limits)
    Shared section domain in core.validation.validate_materials
"""

from __future__ import annotations

from structural_lib.core.errors import DimensionError, MaterialError
from structural_lib.core.validation import validate_materials


def validate_beam_dimensions(
    b: float,
    d: float,
    *,
    label: str = "beam",
) -> None:
    """Validate basic beam cross-section dimensions.

    Args:
        b: Width (mm).  Must be > 0.
        d: Effective depth (mm).  Must be > 0.
        label: Human-readable label for error messages.

    Raises:
        DimensionError: If any dimension is non-positive.
    """
    if b <= 0:
        raise DimensionError(f"{label} width b must be > 0, got {b}")
    if d <= 0:
        raise DimensionError(f"{label} effective depth d must be > 0, got {d}")


def validate_material_grades(
    fck: float,
    fy: float,
    *,
    clause_ref: str | None = None,
) -> None:
    """Raise MaterialError outside the supported IS 456 section domain.

    Intermediate strengths within 15–80 N/mm² concrete and 250–550 N/mm²
    steel remain available for numerical studies. Project eligibility and
    narrower member profiles are separate checks.
    """
    errors = validate_materials(fck, fy)
    if errors:
        raise MaterialError(
            errors[0].message,
            details={"fck": fck, "fy": fy},
            clause_ref=clause_ref,
        )
