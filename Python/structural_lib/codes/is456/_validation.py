# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Private scalar validation shared by lower-level IS 456 helpers."""

from __future__ import annotations

import math

from structural_lib.core.validation import require_finite_real as _require_finite_real


def require_finite_real(name: str, value: object) -> float:
    """Reject invalid scalars and return the finite real as a float."""
    # Section iterations predominantly pass native floats. Keep the same
    # finite-real contract for other numeric types and oversized integers.
    if type(value) is float and math.isfinite(value):
        return value
    try:
        return _require_finite_real(value, name)
    except ValueError as exc:
        raise ValueError(f"{name} must be finite and real") from exc


def require_range(
    name: str,
    value: object,
    *,
    minimum: float,
    maximum: float,
) -> float:
    """Require and return a finite real inside one inclusive domain."""
    # Avoid duplicate conversions of native grades inside section iterations.
    if type(value) is float and minimum <= value <= maximum and math.isfinite(value):
        return value
    if type(value) is int and minimum <= value <= maximum:
        return float(value)
    numeric = require_finite_real(name, value)
    if not minimum <= numeric <= maximum:
        if numeric <= 0:
            raise ValueError(
                f"{name} must be positive and between {minimum:g} and "
                f"{maximum:g}, got {value!r}"
            )
        raise ValueError(
            f"{name} must be between {minimum:g} and {maximum:g}, got {value!r}"
        )
    return numeric
