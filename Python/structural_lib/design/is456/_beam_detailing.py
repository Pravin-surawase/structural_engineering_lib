"""Request intake for the optional continuous-beam detailing facade."""

from __future__ import annotations

from collections.abc import Mapping

from structural_lib.services.beam_member_detailing import BeamContinuousDetailingInputV1
from structural_lib.services.contracts.common import (
    model_validate_json_or_error,
    model_validate_or_error,
)


def load_continuous_detailing(
    value: Mapping[str, object] | str | bytes | BeamContinuousDetailingInputV1,
) -> BeamContinuousDetailingInputV1:
    """Load a two-span rectangular, T or L web cage and its ordinary link detail.

    Parameters
    ----------
    value : Mapping, JSON str or bytes, or BeamContinuousDetailingInputV1
        The physical member, supplied actions, link placement, optional bottom
        bar cutoff or separated lap and stock length.

    Returns
    -------
    BeamContinuousDetailingInputV1
        The validated continuous detailing request.

    Raises
    ------
    InputContractError
        The member, action or link inputs violate the contract.

    Examples
    --------
    >>> callable(load_continuous_detailing)
    True

    Limitations
    -----------
    The nested member schema is `is456-layered-continuous-beam-check/v1`
    for monolithic flanges or actual face layers. It admits one first-span
    outer-bottom cutoff. Layered rectangular cages also admit a second-span
    cutoff toward the interior support. Layered rectangular, symmetric T and
    right-flanged L cages admit one separated straight outer-bottom tension
    lap. The layered rectangular route supports that lap in either clear span.
    The original rectangular schema admits one first-span bottom cutoff or
    separated lap.

    Provenance
    ----------
    Uses the signed continuous beam contract and actual bar path input.
    """
    if isinstance(value, BeamContinuousDetailingInputV1):
        return value
    if isinstance(value, (str, bytes)):
        return model_validate_json_or_error(BeamContinuousDetailingInputV1, value)
    return model_validate_or_error(BeamContinuousDetailingInputV1, value)


# Preserve the established callable address for introspection and pickling.
load_continuous_detailing.__module__ = "structural_lib.design.is456.beam"
