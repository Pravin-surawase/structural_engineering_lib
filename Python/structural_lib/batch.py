"""Compatibility path for the two legacy batch design functions.

Import the versioned project batch and validation functions from
``structural_lib.services.batch``.
"""

from __future__ import annotations

from structural_lib.services.batch import (  # noqa: F401, E402
    design_beams,
    design_beams_iter,
)
