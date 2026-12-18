"""Compatibility imports for list-returning validation helpers.

Use ``structural_lib.core.validation`` for the complete validation API,
including the helpers that raise on invalid input.
"""

from __future__ import annotations

from structural_lib.core.validation import (  # noqa: F401, E402
    validate_all_positive,
    validate_beam_inputs,
    validate_cover,
    validate_dimensions,
    validate_finite_real,
    validate_finite_reals,
    validate_geometry_relationship,
    validate_loads,
    validate_material_grades,
    validate_materials,
    validate_positive,
    validate_range,
    validate_reinforcement,
    validate_span,
    validate_stirrup_parameters,
)
