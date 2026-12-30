# SPDX-License-Identifier: MIT
"""Trace two adjacent spans from a checked frame capture to one through cage."""

from __future__ import annotations

import json
from hashlib import sha256
from typing import Annotated, Any, Literal

from pydantic import Field

from structural_lib.codes.is456.beam.concurrent import (
    ThroughCage,
    screen_concurrent_section,
)
from structural_lib.codes.is456.beam.detailing import (
    calculate_development_length_unrounded,
)
from structural_lib.core.errors import InputContractError

from .building_loads import reconcile_building_loads_v1
from .contracts.beam_continuous import Identifier
from .contracts.common import StrictPublicModel, model_validate_json_or_error

_Positive = Annotated[float, Field(gt=0)]
_Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
_SIDES = {"i_face": "after", "j_face": "before", "zero_shear": "continuous"}


class _ThroughLine(StrictPublicModel):
    members: Annotated[list[Identifier], Field(min_length=2, max_length=2)]
    beam_revision: Identifier
    profile: Literal["rectangular_M25_Fe500_straight_through_closed_Fe415"]
    width_mm: _Positive
    depth_mm: _Positive
    x_mm: list[_Positive]
    top_mm: _Positive
    diameter_mm: _Positive
    link_mm: _Positive
    pitch_mm: _Positive
    side_rows_mm: list[_Positive] = Field(default_factory=list)
    side_diameter_mm: float = Field(default=0, ge=0)
    end_cover_mm: _Positive
    service_steel_mpa: _Positive
    service_concrete_mpa: _Positive

    def cage(self) -> ThroughCage:
        return ThroughCage(
            self.width_mm,
            self.depth_mm,
            tuple(self.x_mm),
            self.top_mm,
            self.diameter_mm,
            self.link_mm,
            self.pitch_mm,
            tuple(self.side_rows_mm),
            self.side_diameter_mm,
        )


class _Trial(_ThroughLine):
    scope_sha256: _Digest
    capture_sha256: _Digest
    schedule_sha256: _Digest


def _line_geometry(
    scope: dict[str, Any], trial: _ThroughLine
) -> tuple[int, list[float], float, float]:
    """Shared station datum and actual straight bar ends for both calculations and cuts."""
    a, b = trial.members
    first, second = (scope["members"][k] for k in trial.members)
    if (
        a == b
        or first["element_id"] == second["element_id"]
        or first["j_node"] != second["i_node"]
        or first["j_mm"] != second["i_mm"]
    ):
        raise ValueError("Expected distinct ordered spans through the same joint.")
    axis = 0 if first["i_mm"][0] != first["j_mm"][0] else 1
    lengths = [s["j_mm"][axis] - s["i_mm"][axis] for s in (first, second)]
    if min(lengths) <= 0 or any(k not in scope["faces_mm"] for k in trial.members):
        raise ValueError("Expected collinear beams directed along +X or +Y.")
    # Symmetric exterior supports. One trial path from the far cover at
    # the first support through the middle joint to the last far cover.
    left = scope["faces_mm"][a][0] - trial.end_cover_mm
    right = lengths[1] - scope["faces_mm"][b][1] - trial.end_cover_mm
    if min(left, right) < 0:
        raise ValueError("Trial cover outside the assumed support.")
    return axis, lengths, left, right


def _evaluate(
    frame: dict[str, Any], scope: dict[str, Any], trial: _ThroughLine
) -> dict[str, Any]:
    axis, lengths, left, right = _line_geometry(scope, trial)
    cage = trial.cage()
    ld = calculate_development_length_unrounded(cage.diameter_mm, 25, 500)
    rows = {}
    for case, state in frame["cases"].items():
        selector = state["selector"]
        factors = selector["factors"]
        for index, member in enumerate(trial.members):
            cuts = state["beams"][member]
            if not _SIDES.keys() <= cuts.keys():
                raise ValueError(
                    "Require both faces and a distinct interior zero-V2 cut."
                )
            for station, cut in cuts.items():
                x, *actions = cut
                s = x + sum(lengths[:index])
                available = min(s + left, sum(lengths) - s + right)
                response = screen_concurrent_section(
                    cage,
                    design_use=selector["design_use"],
                    service_steel_mpa=trial.service_steel_mpa,
                    service_concrete_mpa=trial.service_concrete_mpa,
                    **dict(zip(frame["beam_components"][1:], actions, strict=True)),
                )
                rows[f"{case}/{member}/{station}"] = {
                    "member": member,
                    "element_id": scope["members"][member]["element_id"],
                    "case": case,
                    "step": selector["step"],
                    "design_use": selector["design_use"],
                    "factors": [
                        factors[scope[k]] for k in ("gravity_factor", "lateral_factor")
                    ],
                    "side": _SIDES.get(station, "continuous"),
                    "station_mm": x,
                    "line_station_mm": s,
                    "actions": actions,
                    "available_mm": available,
                    "straight": "PASS" if available >= ld else "FAIL",
                    "response": response,
                }
    return {
        "revision": frame["basis"]["model_revision"],
        "beam_revision": trial.beam_revision,
        "local_axes": ["+X", "+Z", "-Y"] if axis == 0 else ["+Y", "+Z", "+X"],
        "development_mm": ld,
        "rows": rows,
        "anchorage": "HOLD",
        "beam_status": "HOLD",
        "eligible": False,
    }


def review_concurrent_beams_v1(
    capture: bytes,
    *,
    scope: bytes,
    scope_sha256: str,
    expected_sha256: str,
    trial: bytes,
    trial_sha256: str,
) -> dict[str, Any]:
    """Replay original bytes with independent frame and through-schedule pins.

    For a continuous, doubly symmetric two-row trial only. Exterior supports
    are centred, with the specified cover at both ends. No hooks, confinement,
    joint transfer, service deformation or combined code approval is inferred.
    """
    frame = reconcile_building_loads_v1(
        capture,
        scope=scope,
        scope_sha256=scope_sha256,
        expected_sha256=expected_sha256,
        include_load_breaks=True,
    )
    digest = sha256(trial).hexdigest()
    result: dict[str, Any] = {
        "trace": "HOLD",
        "beam_status": "HOLD",
        "eligible": False,
        "rows": {},
        "scope_sha256": frame["scope_sha256"],
        "capture_sha256": frame["capture_sha256"],
        "trial_sha256": digest,
    }
    if frame["trace"] != "RECONCILED":
        return {**result, "issue": frame["issue"]}
    try:
        if digest != trial_sha256:
            raise ValueError("Trial differs from the retained schedule.")
        plan = model_validate_json_or_error(_Trial, trial)
        if (plan.capture_sha256, plan.scope_sha256) != (expected_sha256, scope_sha256):
            raise ValueError("Stale reinforcement trial for this frame.")
        packet = json.loads(scope)
        evaluation = _evaluate(frame, packet, plan)
    except (InputContractError, ValueError, KeyError) as exc:
        return {**result, "issue": {"code": "BEAM_TRIAL", "message": str(exc)}}
    return {
        **result,
        **evaluation,
        "trace": "RECONCILED",
        "basis": frame["basis"],
        "trial": json.loads(trial),
        "components": frame["beam_components"][1:],
        "selectors": packet["cases"],
        "station_convention": frame["station_convention"],
    }
