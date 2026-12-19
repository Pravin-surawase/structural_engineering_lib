"""Curated task facades for external library users."""

from __future__ import annotations

import importlib
from types import ModuleType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from structural_lib.services.design_summary import DesignSummary

__all__ = ["is456", "summarize"]


def summarize(
    result: object, *, current_request: object | None = None
) -> DesignSummary:
    """Read a live calculation, supplied check or family result in its own scope.

    Parameters
    ----------
    result : object
        Native result from a supported Python operation. Keep it for the full evidence.
    current_request : object, optional
        Current typed request to compare against the checked input. A mismatch
        makes a prior result stale. Rerun unbound local calculations directly.

    Returns
    -------
    DesignSummary
        Overall and engineering status, local checks with units, governing IDs,
        known failures, open items and eligibility within the stated scope.

    Raises
    ------
    TypeError
        Unsupported result or unbound comparison. For saved results, load the
        original request with its family loader and run the operation again.

    Limitations
    -----------
    Never infers project approval. A local PASS applies only to the stated scope.
    Without current_request the view describes the original calculation.

    Examples
    --------
    >>> from structural_lib.design.is456 import beam
    >>> value = beam.required_steel(width_mm=300, depth_mm=550, effective_depth_mm=502,
    ...     fck_nmm2=25, fy_nmm2=500, moment_magnitude_knm=91.2091777363)
    >>> summarize(value).status
    'CALCULATED'

    Provenance
    ----------
    Projects the owner's result, input identity and recorded checks.
    """
    from structural_lib.services.design_summary import summarize as project

    return project(result, current_request=current_request)


def __getattr__(name: str) -> ModuleType:
    if name == "is456":
        module = importlib.import_module(".is456", __name__)
        globals()[name] = module
        return module
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
