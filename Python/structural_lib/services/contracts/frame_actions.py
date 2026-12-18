# SPDX-License-Identifier: MIT
"""Strict global frame captures and static equilibrium shared by beams and columns."""

from __future__ import annotations

from hashlib import sha256
from math import isfinite
from typing import Annotated, Any, Literal, TypeVar

from pydantic import Field

from .beam_continuous import Identifier, Reference
from .common import (
    StrictPublicModel,
    model_validate_json_or_error,
    model_validate_or_error,
)

_Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
_XYZ = Annotated[list[float], Field(min_length=3, max_length=3)]
_Pair = Annotated[list[float], Field(min_length=12, max_length=12)]
_SCALES: dict[tuple[str, ...], tuple[int, int]] = {
    ("Fx_kN", "Fy_kN", "Fz_kN", "Mx_kNm", "My_kNm", "Mz_kNm"): (1, 1),
    ("Fx_N", "Fy_N", "Fz_N", "Mx_Nmm", "My_Nmm", "Mz_Nmm"): (1000, 1_000_000),
}


class _Basis(StrictPublicModel):
    model_id: Identifier
    model_revision: int = Field(ge=1)
    model_sha256: _Digest
    analysis_id: Identifier
    load_revision: Identifier
    basis_sha256: _Digest
    source_sha256: _Digest


class FrameMember(StrictPublicModel):
    element_id: Identifier
    i_node: Identifier
    j_node: Identifier
    i_mm: _XYZ
    j_mm: _XYZ


class _Case(StrictPublicModel):
    step: int = Field(ge=1)
    design_use: Literal["ultimate", "service"]
    factors: dict[Identifier, float] = Field(min_length=1)


class FrameCapture(StrictPublicModel):
    basis: _Basis
    source: Reference
    axes: Literal["right_handed_global_xyz"]
    action_basis: Literal["static_concurrent"]
    convention: Literal["joint_on_element_i_then_j"]
    components: list[Identifier]
    members: dict[Identifier, FrameMember] = Field(min_length=1)
    cases: dict[Identifier, _Case] = Field(min_length=1)
    rows: dict[Identifier, dict[Identifier, _Pair]]


def _validate_inventory(data: FrameCapture) -> None:
    if tuple(data.components) not in _SCALES:
        raise ValueError("Use global Fx,Fy,Fz,Mx,My,Mz in kN and kN.m or N and N.mm.")
    if data.cases.keys() != data.rows.keys() or any(
        values.keys() != data.members.keys() for values in data.rows.values()
    ):
        raise ValueError("Each declared case requires exactly one end pair per member.")
    nodes: dict[str, list[float]] = {}
    elements = set()
    for name, segment in data.members.items():
        if segment.element_id in elements:
            raise ValueError(f"{name} repeats an analysis element.")
        elements.add(segment.element_id)
        for key, point in (
            (segment.i_node, segment.i_mm),
            (segment.j_node, segment.j_mm),
        ):
            if nodes.setdefault(key, point) != point:
                raise ValueError(f"Conflicting coordinates for joint {key}.")


_Profile = TypeVar("_Profile", bound=FrameCapture)


def bound_capture(
    profile: type[_Profile],
    capture: bytes,
    current_basis: dict[str, Any],
    expected_sha256: str,
) -> _Profile:
    """Pin the complete export independently of the live model and source IDs."""
    if sha256(capture).hexdigest() != expected_sha256:
        raise ValueError("The capture differs from the independently retained SHA-256.")
    current = model_validate_or_error(_Basis, current_basis)
    data = model_validate_json_or_error(profile, capture)
    if current != data.basis:
        raise ValueError("Stale model, analysis, load revision or source.")
    _validate_inventory(data)
    return data


def checked_pair(
    data: FrameCapture, case: str, member: str, *, downward_kn: float
) -> list[float]:
    """Check joint actions in kN and kN.m about i. Uniform gravity acts at midspan."""
    segment = data.members[member]
    force, moment = _SCALES[tuple(data.components)]
    row = [
        v / (force if k % 6 < 3 else moment)
        for k, v in enumerate(data.rows[case][member])
    ]
    dx, dy, dz = (
        (b - a) / 1000 for a, b in zip(segment.i_mm, segment.j_mm, strict=True)
    )
    # Mi + Mj + r cross (Fj - W/2 z) = 0. Never add W to the analysis.
    x, y, z = row[6:9]
    z -= downward_kn / 2
    residuals = [a + b for a, b in zip(row[:6], row[6:], strict=True)]
    residuals[2] -= downward_kn
    residuals[3] += dy * z - dz * y
    residuals[4] += dz * x - dx * z
    residuals[5] += dx * y - dy * x
    for component, residual in zip(
        ("Fx", "Fy", "Fz", "Mx", "My", "Mz"), residuals, strict=True
    ):
        if not isfinite(residual) or abs(residual) > 1e-7:
            raise ValueError(f"{case}/{member} fails {component} equilibrium about i.")
    return row
