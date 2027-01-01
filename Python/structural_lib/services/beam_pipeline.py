# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""
beam_pipeline — Unified application-layer pipeline for beam design.

This module provides a single, canonical pipeline that:
1. CLI (`__main__.py`) and job_runner share the same design logic
2. Outputs a versioned, documented JSON schema
3. Validates units at the application boundary

Design Goals (from architecture-review-2025-12-27.md):
- Single source of truth for design workflow
- Canonical output schema (v1)
- Units validation at app layer
- Deterministic outputs

Schema Version: 1
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass, field, fields
from enum import Enum
from inspect import signature
from typing import Any

from structural_lib.codes.is456.beam import detailing
from structural_lib.core.data_types import (
    BarDict,
    CrackWidthParams,
    DeflectionParams,
    StirrupDict,
    _utilization_transport_fields,
)
from structural_lib.core.errors import DesignError
from structural_lib.core.result_contract import (
    EngineeringStatus,
    IntakeStatus,
    OverallStatus,
    StructuralIssueV1,
    adapt_legacy_result_status,
)
from structural_lib.core.validation import UnitsValidationError as UnitsValidationError
from structural_lib.core.validation import (
    require_finite_real,
    require_positive_real,
    require_strict_bool,
    validate_units,
)
from structural_lib.services.beam_detailing_binding import (
    _replay_accepted_beam,
    _verify_generated_detailing,
)
from structural_lib.services.project_beam import (
    EffectiveDepthBasisV1,
    resolve_effective_depth_v1,
)

# =============================================================================
# Schema Version
# =============================================================================

SCHEMA_VERSION = 1

# Canonical units for IS456 pipeline
# All inputs/outputs use these units
IS456_UNITS = {
    "length": "mm",
    "stress": "N/mm²",
    "force": "kN",
    "moment": "kN·m",
    "area": "mm²",
}


# =============================================================================
# Canonical Output Schema (v1)
# =============================================================================


@dataclass
class BeamGeometry:
    """Beam geometry in canonical units (mm)."""

    b_mm: float  # Width
    D_mm: float  # Overall depth
    d_mm: float  # Effective depth
    span_mm: float  # Span length
    cover_mm: float  # Clear cover
    d_dash_mm: float = 50.0  # Compression steel depth


@dataclass
class BeamMaterials:
    """Material properties in canonical units (N/mm²)."""

    fck_nmm2: float  # Concrete characteristic strength
    fy_nmm2: float  # Steel yield strength


@dataclass
class BeamLoads:
    """Load case in canonical units (kN, kN·m)."""

    case_id: str
    mu_knm: float  # Factored moment
    vu_kn: float  # Factored shear


@dataclass
class FlexureOutput:
    """Flexure design output."""

    ast_required_mm2: float
    asc_required_mm2: float
    xu_mm: float
    xu_max_mm: float
    mu_lim_knm: float
    xu_d_ratio: float
    section_type: str  # "UNDER_REINFORCED", "BALANCED", "OVER_REINFORCED"
    is_safe: bool
    utilization: float
    remarks: str = ""


@dataclass
class ShearOutput:
    """Shear design output."""

    tau_v_nmm2: float
    tau_c_nmm2: float
    tau_c_max_nmm2: float
    vus_kn: float
    sv_required_mm: float
    is_safe: bool
    utilization: float
    remarks: str = ""


@dataclass
class ServiceabilityOutput:
    """Serviceability check output (optional)."""

    deflection_status: str = "not_run"
    deflection_ok: bool | None = None
    deflection_remarks: str = ""
    deflection_utilization: float | None = None
    crack_width_status: str = "not_run"
    crack_width_ok: bool | None = None
    crack_width_remarks: str = ""
    crack_width_utilization: float | None = None


@dataclass
class DetailingOutput:
    """Detailing output (optional)."""

    ld_tension_mm: float = 0.0
    lap_length_mm: float = 0.0
    bottom_bars: list[BarDict] = field(default_factory=list)
    top_bars: list[BarDict] = field(default_factory=list)
    stirrups: list[StirrupDict] = field(default_factory=list)
    is_valid: bool | None = None
    remarks: str = ""


@dataclass
class BeamDesignOutput:
    """
    Canonical output schema for a single beam design.

    This is the unified output format used by CLI, job_runner, and
    any other consumer. Schema version is included for forward compatibility.
    """

    schema_version: int
    code: str  # "IS456"
    units: str  # "IS456" = mm, N/mm², kN, kN·m

    beam_id: str
    story: str

    geometry: BeamGeometry
    materials: BeamMaterials
    loads: BeamLoads

    flexure: FlexureOutput
    shear: ShearOutput
    serviceability: ServiceabilityOutput = field(default_factory=ServiceabilityOutput)
    detailing: DetailingOutput | None = None

    is_ok: bool = False
    governing_utilization: float = 0.0
    governing_check: str = ""
    remarks: str = ""
    effective_depth_resolution: dict[str, Any] | None = None
    result_envelope: dict[str, Any] | None = None
    design_inputs: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize unavailable failed-check ratios with their reasons."""
        result: dict[str, Any] = _dataclass_to_dict(self)
        values = {
            "governing_utilization": self.governing_utilization,
            "flexure.utilization": self.flexure.utilization,
            "shear.utilization": self.shear.utilization,
        }
        reasons: dict[str, str] = {}
        for name, check in (("flexure", self.flexure), ("shear", self.shear)):
            if not self.is_ok and not check.is_safe and check.utilization == math.inf:
                reasons[f"{name}.utilization"] = (
                    check.remarks or f"{name} check has no evaluated utilization."
                )
        for name in ("deflection", "crack_width"):
            value = getattr(self.serviceability, f"{name}_utilization")
            path = f"serviceability.{name}_utilization"
            if value is not None:
                values[path] = value
                if (
                    not self.is_ok
                    and getattr(self.serviceability, f"{name}_ok") is False
                    and value == math.inf
                ):
                    reasons[path] = (
                        getattr(self.serviceability, f"{name}_remarks")
                        or f"{name} check has no evaluated utilization."
                    )
        if reasons:
            reasons["governing_utilization"] = (
                "At least one governing check has no evaluated utilization."
            )
        projected, unavailable = _utilization_transport_fields(values, reasons)
        for path, value in projected.items():
            if "." in path:
                group, field_name = path.split(".", 1)
                result[group][field_name] = value
            else:
                result[path] = value
        if unavailable:
            result["unavailable_utilizations"] = unavailable
        return result

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> BeamDesignOutput:
        """Restore the current canonical pipeline result without inventing facts.

        This is the inverse of :meth:`to_dict` for the versioned pipeline
        result used by retained CLI consumers.  It deliberately requires every
        calculation-bearing nested result and the original ``design_inputs``;
        callers that need to accept an older or flat payload must choose and
        document a separate migration path rather than receive defaults.
        """
        if not isinstance(payload, Mapping):
            raise ValueError("Pipeline result must be a JSON object.")
        if payload.get("schema_version") != SCHEMA_VERSION:
            raise ValueError(
                f"Unsupported pipeline result schema_version: "
                f"{payload.get('schema_version')!r}."
            )
        if payload.get("code") != "IS456":
            raise ValueError("Pipeline result code must be 'IS456'.")
        validate_units(payload.get("units"))
        _reject_nonfinite_transport_values(payload)

        for name in (
            "beam_id",
            "story",
            "geometry",
            "materials",
            "loads",
            "flexure",
            "shear",
            "serviceability",
            "detailing",
            "is_ok",
            "governing_utilization",
            "governing_check",
            "remarks",
            "effective_depth_resolution",
            "result_envelope",
            "design_inputs",
        ):
            if name not in payload:
                raise ValueError(f"Pipeline result missing required field '{name}'.")

        restored_payload = _restore_unavailable_utilizations(payload)
        geometry = _required_mapping(restored_payload, "geometry")
        materials = _required_mapping(restored_payload, "materials")
        loads = _required_mapping(restored_payload, "loads")
        flexure = _required_mapping(restored_payload, "flexure")
        shear = _required_mapping(restored_payload, "shear")
        serviceability = _required_mapping(restored_payload, "serviceability")
        design_inputs = _required_mapping(restored_payload, "design_inputs")
        _validate_design_input_consistency(
            design_inputs,
            units=restored_payload["units"],
            geometry=geometry,
            materials=materials,
            loads=loads,
        )
        detailing_payload = restored_payload.get("detailing")
        effective_depth_resolution = _current_effective_depth_resolution(
            restored_payload, geometry
        )
        result_envelope = _current_result_envelope(restored_payload)
        is_ok = restored_payload["is_ok"]
        if type(is_ok) is not bool:
            raise ValueError("Pipeline result field 'is_ok' must be a Boolean.")
        if result_envelope is not None and is_ok != (
            result_envelope.get("overall_status") == OverallStatus.PASS
        ):
            raise ValueError("Pipeline result 'is_ok' disagrees with its envelope.")

        if detailing_payload is not None and not isinstance(detailing_payload, Mapping):
            raise ValueError(
                "Pipeline result field 'detailing' must be an object or null."
            )
        if detailing_payload is not None:
            # Older schema-v1 records did not state arrangement validity.  Do
            # not promote their bar rows to an accepted layout on restore.
            detailing_payload = dict(detailing_payload)
            detailing_payload.setdefault("is_valid", None)
            detailing_payload.setdefault("remarks", "")
            layout_valid = detailing_payload["is_valid"]
            if layout_valid is not None and type(layout_valid) is not bool:
                raise ValueError(
                    "Pipeline detailing 'is_valid' must be a Boolean or null."
                )
            if layout_valid is False and is_ok:
                raise ValueError(
                    "Pipeline result 'is_ok' contradicts its failed detailing."
                )

        if is_ok:
            if detailing_payload is not None and detailing_payload["is_valid"] is True:
                # This path also replays strength and the original service inputs.
                from .beam_api import compute_detailing

                fresh = compute_detailing({"beams": [dict(restored_payload)]})[0]
                if not fresh.design_accepted:
                    raise ValueError(
                        "Saved reinforcement differs from the verified beam layout."
                    )
            else:
                _replay_accepted_beam(dict(restored_payload))

        return cls(
            schema_version=SCHEMA_VERSION,
            code="IS456",
            units="IS456",
            beam_id=_required_string(payload, "beam_id"),
            story=_required_string(payload, "story"),
            geometry=_restore_dataclass(BeamGeometry, geometry, "geometry"),
            materials=_restore_dataclass(BeamMaterials, materials, "materials"),
            loads=_restore_dataclass(BeamLoads, loads, "loads"),
            flexure=_restore_dataclass(FlexureOutput, flexure, "flexure"),
            shear=_restore_dataclass(ShearOutput, shear, "shear"),
            serviceability=_restore_dataclass(
                ServiceabilityOutput, serviceability, "serviceability"
            ),
            detailing=(
                _restore_dataclass(DetailingOutput, detailing_payload, "detailing")
                if detailing_payload is not None
                else None
            ),
            is_ok=is_ok,
            governing_utilization=restored_payload["governing_utilization"],
            governing_check=restored_payload["governing_check"],
            remarks=restored_payload["remarks"],
            effective_depth_resolution=effective_depth_resolution,
            result_envelope=result_envelope,
            design_inputs=dict(design_inputs),
        )


@dataclass
class MultiBeamOutput:
    """Output for multiple beams."""

    schema_version: int
    code: str
    units: str
    beams: list[BeamDesignOutput]
    summary: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        result: dict[str, Any] = _dataclass_to_dict(self)
        result["beams"] = [beam.to_dict() for beam in self.beams]
        return result


def _dataclass_to_dict(obj: Any) -> Any:
    """Recursively convert dataclass to dict, handling enums and nested objects."""
    if hasattr(obj, "__dataclass_fields__"):
        return {k: _dataclass_to_dict(v) for k, v in asdict(obj).items()}
    elif isinstance(obj, list):
        return [_dataclass_to_dict(item) for item in obj]
    elif isinstance(obj, dict):
        return {k: _dataclass_to_dict(v) for k, v in obj.items()}
    elif isinstance(obj, Enum):
        return obj.value if hasattr(obj, "value") else str(obj)
    else:
        return obj


def _required_mapping(payload: Mapping[str, Any], name: str) -> dict[str, Any]:
    """Read one required serialized object without flattening or defaults."""
    value = payload.get(name)
    if not isinstance(value, Mapping):
        raise ValueError(f"Pipeline result field '{name}' must be an object.")
    return dict(value)


def _required_string(payload: Mapping[str, Any], name: str) -> str:
    """Read one required non-blank identity field."""
    value = payload.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Pipeline result field '{name}' must be a non-blank string.")
    return value


def _restore_dataclass(model: type[Any], payload: Mapping[str, Any], name: str) -> Any:
    """Restore one nested output only when its emitted fields are all present."""
    missing = sorted(field.name for field in fields(model) if field.name not in payload)
    if missing:
        joined = ", ".join(missing)
        raise ValueError(
            f"Pipeline result field '{name}' missing required member(s): {joined}."
        )
    return model(**payload)


_UNAVAILABLE_UTILIZATION_PATHS = frozenset(
    {
        "governing_utilization",
        "flexure.utilization",
        "shear.utilization",
        "serviceability.deflection_utilization",
        "serviceability.crack_width_utilization",
    }
)


def _reject_nonfinite_transport_values(value: Any, path: str = "$") -> None:
    """Reject generic JSON-invalid floats before restoring known sentinels."""
    if isinstance(value, float) and not math.isfinite(value):
        raise ValueError(f"Pipeline result has non-finite value at '{path}'.")
    if isinstance(value, Mapping):
        for key, item in value.items():
            _reject_nonfinite_transport_values(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_nonfinite_transport_values(item, f"{path}[{index}]")


def _restore_unavailable_utilizations(
    payload: Mapping[str, Any],
) -> dict[str, Any]:
    """Restore only the documented JSON representation of failed ratios."""
    restored = dict(payload)
    metadata = payload.get("unavailable_utilizations")
    if metadata is None:
        markers: Mapping[str, Any] = {}
    elif isinstance(metadata, Mapping):
        markers = metadata
    else:
        raise ValueError(
            "Pipeline result field 'unavailable_utilizations' must be an object."
        )

    for path, marker in markers.items():
        if path not in _UNAVAILABLE_UTILIZATION_PATHS:
            raise ValueError(f"Unknown unavailable utilization path '{path}'.")
        if not isinstance(marker, Mapping):
            raise ValueError(
                f"Unavailable utilization marker for '{path}' must be an object."
            )
        if marker.get("code") != "UTILIZATION_NOT_EVALUATED":
            raise ValueError(
                f"Unavailable utilization marker for '{path}' has invalid code."
            )
        reason = marker.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            raise ValueError(
                f"Unavailable utilization marker for '{path}' needs a reason."
            )
        if payload.get("is_ok") is not False:
            raise ValueError(
                "Unavailable utilization markers require is_ok to be false."
            )
        if _path_value(payload, path) is not None:
            raise ValueError(
                f"Unavailable utilization marker for '{path}' requires a null value."
            )
        if not _path_has_failed_check(payload, path):
            raise ValueError(
                f"Unavailable utilization marker for '{path}' lacks a matching failed check."
            )
        if path == "governing_utilization" and not _governing_marker_has_component(
            payload, markers
        ):
            raise ValueError(
                "Unavailable governing utilization needs a marked unavailable component."
            )
        _set_path_value(restored, path, float("inf"))

    for path in _UNAVAILABLE_UTILIZATION_PATHS:
        if _path_value(restored, path) is None and path not in markers:
            if path.startswith("serviceability.") and _serviceability_not_run(
                restored, path
            ):
                continue
            raise ValueError(
                f"Pipeline result has null utilization at '{path}' without an unavailable marker."
            )
    return restored


def _path_value(payload: Mapping[str, Any], path: str) -> Any:
    value: Any = payload
    for segment in path.split("."):
        if not isinstance(value, Mapping) or segment not in value:
            raise ValueError(f"Pipeline result missing utilization path '{path}'.")
        value = value[segment]
    return value


def _set_path_value(payload: dict[str, Any], path: str, value: float) -> None:
    segments = path.split(".")
    container = payload
    for segment in segments[:-1]:
        nested = container.get(segment)
        if not isinstance(nested, Mapping):
            raise ValueError(f"Pipeline result missing utilization path '{path}'.")
        copied = dict(nested)
        container[segment] = copied
        container = copied
    container[segments[-1]] = value


def _path_has_failed_check(payload: Mapping[str, Any], path: str) -> bool:
    if path == "governing_utilization":
        return isinstance(payload.get("governing_check"), str) and bool(
            payload["governing_check"].strip()
        )
    if path == "flexure.utilization":
        return _path_value(payload, "flexure.is_safe") is False
    if path == "shear.utilization":
        return _path_value(payload, "shear.is_safe") is False
    status_path = path.replace("_utilization", "_status")
    ok_path = path.replace("_utilization", "_ok")
    return (
        _path_value(payload, status_path) == "fail"
        and _path_value(payload, ok_path) is False
    )


def _governing_marker_has_component(
    payload: Mapping[str, Any], markers: Mapping[str, Any]
) -> bool:
    """A governing sentinel is meaningful only when a component is unavailable."""
    return any(
        path != "governing_utilization" and _path_value(payload, path) is None
        for path in markers
    )


def _serviceability_not_run(payload: Mapping[str, Any], path: str) -> bool:
    status_path = path.replace("_utilization", "_status")
    ok_path = path.replace("_utilization", "_ok")
    return (
        _path_value(payload, status_path) == "not_run"
        and _path_value(payload, ok_path) is None
    )


def _current_effective_depth_resolution(
    payload: Mapping[str, Any], geometry: Mapping[str, Any]
) -> dict[str, Any] | None:
    """Keep a provided depth receipt only when it matches the retained geometry."""
    resolution = payload.get("effective_depth_resolution")
    if resolution is None:
        return None
    if not isinstance(resolution, Mapping):
        raise ValueError(
            "Pipeline result effective_depth_resolution must be an object or null."
        )
    for name in ("D_mm", "d_mm"):
        if name not in resolution or resolution[name] != geometry.get(name):
            raise ValueError(
                f"Pipeline result effective_depth_resolution '{name}' disagrees with geometry."
            )
    return dict(resolution)


def _check_pipeline_metadata(data: Mapping[str, Any]) -> None:
    """Old unversioned drafting records may omit metadata but cannot override it."""
    if "units" in data:
        validate_units(data["units"])
    if data.get("code", "IS456") != "IS456":
        raise ValueError("Expected IS456 beam results.")
    version = data.get("schema_version", SCHEMA_VERSION)
    if type(version) is not int or version != SCHEMA_VERSION:
        raise ValueError("Unsupported beam schema_version.")


def _current_result_envelope(payload: Mapping[str, Any]) -> dict[str, Any] | None:
    """Do not present a retained stale result to smart analysis as current."""
    envelope = payload.get("result_envelope")
    if envelope is None:
        return None
    if not isinstance(envelope, Mapping):
        raise ValueError("Pipeline result result_envelope must be an object or null.")
    if (
        envelope.get("freshness_status") != "CURRENT"
        or adapt_legacy_result_status(envelope).freshness_status != "CURRENT"
    ):
        raise ValueError(
            "Pipeline result is not current and cannot be used for smart analysis."
        )
    return dict(envelope)


def _validate_design_input_consistency(
    design_inputs: Mapping[str, Any],
    *,
    units: Any,
    geometry: Mapping[str, Any],
    materials: Mapping[str, Any],
    loads: Mapping[str, Any],
) -> None:
    """Reject retained results whose consumed inputs disagree with their outputs."""
    required = (
        "units",
        "case_id",
        "b_mm",
        "D_mm",
        "d_mm",
        "fck_nmm2",
        "fy_nmm2",
        "mu_knm",
        "vu_kn",
        "d_dash_mm",
        "asv_mm2",
    )
    missing = sorted(name for name in required if name not in design_inputs)
    if missing:
        raise ValueError(
            "Pipeline result design_inputs missing required member(s): "
            + ", ".join(missing)
            + "."
        )
    if validate_units(design_inputs["units"]) != validate_units(units):
        raise ValueError(
            "Pipeline result design_inputs units disagree with result units."
        )

    comparisons = (
        ("case_id", design_inputs["case_id"], loads.get("case_id")),
        ("b_mm", design_inputs["b_mm"], geometry.get("b_mm")),
        ("D_mm", design_inputs["D_mm"], geometry.get("D_mm")),
        ("d_mm", design_inputs["d_mm"], geometry.get("d_mm")),
        ("d_dash_mm", design_inputs["d_dash_mm"], geometry.get("d_dash_mm")),
        ("fck_nmm2", design_inputs["fck_nmm2"], materials.get("fck_nmm2")),
        ("fy_nmm2", design_inputs["fy_nmm2"], materials.get("fy_nmm2")),
        ("mu_knm", design_inputs["mu_knm"], loads.get("mu_knm")),
        ("vu_kn", design_inputs["vu_kn"], loads.get("vu_kn")),
    )
    for name, consumed, retained in comparisons:
        if consumed != retained:
            raise ValueError(
                f"Pipeline result design_inputs '{name}' disagrees with retained result."
            )


# =============================================================================
# Pipeline Functions
# =============================================================================


def _auto_construct_deflection_params(
    span_mm: float,
    d_mm: float | None,
    support_condition: str = "SIMPLY_SUPPORTED",
) -> DeflectionParams | None:
    """Auto-construct deflection params from geometry when serviceability is requested.

    Args:
        span_mm: Span length (mm).
        d_mm: Effective depth (mm).
        support_condition: Support condition string
            ("SIMPLY_SUPPORTED", "CANTILEVER", "CONTINUOUS").

    Returns:
        DeflectionParams dict, or None if inputs are invalid.
    """
    if span_mm <= 0 or d_mm is None or d_mm <= 0:
        return None

    return DeflectionParams(
        span_mm=span_mm,
        d_mm=d_mm,
        support_condition=support_condition,
    )


def _pipeline_detailing_output(
    detailing_result: detailing.BeamDetailingResult,
) -> DetailingOutput:
    """Use one projection for freshly designed and replayed reinforcement."""
    return DetailingOutput(
        ld_tension_mm=detailing_result.ld_tension,
        lap_length_mm=detailing_result.lap_length,
        bottom_bars=[
            {
                "count": bar.count,
                "diameter": bar.diameter,
                "callout": bar.callout(),
            }
            for bar in detailing_result.bottom_bars
        ],
        top_bars=[
            {
                "count": bar.count,
                "diameter": bar.diameter,
                "callout": bar.callout(),
            }
            for bar in detailing_result.top_bars
        ],
        stirrups=[
            {
                "diameter": stir.diameter,
                "legs": stir.legs,
                "spacing": stir.spacing,
                "callout": stir.callout(),
            }
            for stir in detailing_result.stirrups
        ],
        is_valid=detailing_result.is_valid,
        remarks=detailing_result.remarks,
    )


def design_single_beam(
    *,
    units: str,
    beam_id: str,
    story: str,
    b_mm: float,
    D_mm: float,
    d_mm: float | None,
    span_mm: float,
    cover_mm: float,
    fck_nmm2: float,
    fy_nmm2: float,
    mu_knm: float,
    vu_kn: float,
    case_id: str = "CASE-1",
    d_dash_mm: float | None = None,
    asv_mm2: float | None = None,
    pt_percent: float | None = None,
    include_detailing: bool = True,
    stirrup_dia_mm: float | None = None,
    stirrup_spacing_start_mm: float = 150.0,
    stirrup_spacing_mid_mm: float = 200.0,
    stirrup_spacing_end_mm: float = 150.0,
    deflection_params: DeflectionParams | None = None,
    crack_width_params: CrackWidthParams | None = None,
    include_serviceability: bool = False,
    support_condition: str = "SIMPLY_SUPPORTED",
    effective_depth_basis: EffectiveDepthBasisV1 | None = None,
) -> BeamDesignOutput:
    """
    Run complete beam design pipeline for a single beam/case.

    The retained project CLI uses this pipeline. The typed `beam` facade owns
    the canonical design-and-detail workflow.

    Args:
        units: Units specifier (must be 'IS456' or equivalent).
        beam_id: Beam identifier.
        story: Story/floor identifier.
        b_mm: Beam width (mm).
        D_mm: Overall depth (mm).
        d_mm: Explicit effective depth (mm), or ``None`` when the complete
            ``effective_depth_basis`` is supplied.
        span_mm: Span length (mm).
        cover_mm: Clear cover (mm).
        fck_nmm2: Concrete strength (N/mm²).
        fy_nmm2: Steel yield strength (N/mm²).
        mu_knm: Factored moment (kN·m).
        vu_kn: Factored shear (kN).
        case_id: Load case identifier.
        d_dash_mm: Compression steel depth (mm).
        asv_mm2: Stirrup area (mm²), a lower bound when generating detailing.
        pt_percent: Tension steel percentage (optional).
        include_detailing: Generate and check the requested detailing. When
            false, the overall result covers the requested design checks.
        stirrup_dia_mm: Stirrup diameter for detailing.
        stirrup_spacing_*: Stirrup spacing for zones.
        deflection_params: Deflection check parameters.
        crack_width_params: Crack width check parameters.
        include_serviceability: Opt-in flag: when True and deflection_params
            is None, auto-constructs DeflectionParams from span_mm and d_mm.
            When both include_serviceability=True and explicit deflection_params
            are provided, explicit params take precedence.
        support_condition: Support condition for auto-constructed deflection
            params ("SIMPLY_SUPPORTED", "CANTILEVER", "CONTINUOUS").

    Returns:
        BeamDesignOutput with complete design results.

    Raises:
        UnitsValidationError: If units parameter is invalid.
        InputContractError: If a passing strength design cannot be bound to
            the requested generated reinforcement geometry.
        ValueError: If the detailing owner rejects an invalid layout input.
    """
    # Validate units at boundary
    validated_units = validate_units(units)
    require_strict_bool(include_serviceability, "include_serviceability")
    require_strict_bool(include_detailing, "include_detailing")
    depth_resolution = resolve_effective_depth_v1(
        D_mm=D_mm,
        d_mm=d_mm,
        effective_depth_basis=effective_depth_basis,
    )
    resolved_d_mm = depth_resolution.d_mm
    resolved_d_dash_mm = (
        d_dash_mm
        if d_dash_mm is not None
        else (D_mm - resolved_d_mm if effective_depth_basis is not None else 50.0)
    )

    # Auto-construct deflection params when serviceability is opted-in
    if include_serviceability and deflection_params is None:
        deflection_params = _auto_construct_deflection_params(
            span_mm=span_mm,
            d_mm=resolved_d_mm,
            support_condition=support_condition,
        )

    if include_serviceability and deflection_params is None:
        raise ValueError(
            "Missing required deflection_params for the evaluated span and depth."
        )
    if deflection_params is not None and deflection_params.get("span_mm") != span_mm:
        raise ValueError(
            "deflection_params.span_mm must match the evaluated beam span."
        )
    if include_detailing and (
        crack_width_params is not None
        or any(
            (deflection_params or {}).get(k) not in (None, 1.0)
            for k in ("mf_tension_steel", "mf_compression_steel", "mf_flanged")
        )
    ):
        raise ValueError(
            "SERVICEABILITY_DETAILING_SCOPE_HOLD: verify bar-dependent service inputs against the generated layout before reuse."
        )

    # Import the owning beam API only after this pipeline module has initialized.
    # The public services.api facade imports this pipeline, so importing through
    # that facade here would create a reverse, partially initialized dependency.
    from .beam_api import design_beam_is456

    area_only = (
        not include_detailing
        and stirrup_dia_mm is None
        and effective_depth_basis is None
    )
    if stirrup_dia_mm is None:
        stirrup_dia_mm = (
            effective_depth_basis.stirrup_diameter_mm
            if isinstance(effective_depth_basis, EffectiveDepthBasisV1)
            else 8.0
        )
    if asv_mm2 is not None:
        require_positive_real(asv_mm2, "asv_mm2")
    # Design and detailing must count the same active legs.
    legs = detailing.get_stirrup_legs(b_mm)
    case_result = design_beam_is456(
        units=validated_units,
        case_id=case_id,
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=d_mm,
        effective_depth_basis=effective_depth_basis,
        d_dash_mm=resolved_d_dash_mm,
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
        asv_mm2=None if include_detailing else asv_mm2,
        stirrup_dia_mm=None if area_only else stirrup_dia_mm,
        stirrup_legs=None if area_only else legs,
        pt_percent=pt_percent,
        deflection_params=deflection_params,
        crack_width_params=crack_width_params,
    )

    # Build canonical output
    geometry = BeamGeometry(
        b_mm=b_mm,
        D_mm=D_mm,
        d_mm=resolved_d_mm,
        span_mm=span_mm,
        cover_mm=cover_mm,
        d_dash_mm=resolved_d_dash_mm,
    )

    materials = BeamMaterials(
        fck_nmm2=fck_nmm2,
        fy_nmm2=fy_nmm2,
    )

    loads = BeamLoads(
        case_id=case_id,
        mu_knm=mu_knm,
        vu_kn=vu_kn,
    )

    # Extract flexure output
    flexure = FlexureOutput(
        ast_required_mm2=case_result.flexure.Ast_required,
        asc_required_mm2=case_result.flexure.Asc_required,
        xu_mm=case_result.flexure.xu,
        xu_max_mm=case_result.flexure.xu_max,
        mu_lim_knm=case_result.flexure.Mu_lim,
        xu_d_ratio=(
            case_result.flexure.xu / resolved_d_mm if resolved_d_mm > 0 else 0.0
        ),
        section_type=_section_type_str(case_result.flexure.section_type),
        is_safe=case_result.flexure.is_safe,
        utilization=case_result.utilizations.get("flexure", 0.0),
        remarks=_remarks_from_errors(
            case_result.flexure.error_message,
            case_result.flexure.errors,
        ),
    )

    # Extract shear output
    shear = ShearOutput(
        tau_v_nmm2=case_result.shear.tau_v,
        tau_c_nmm2=case_result.shear.tau_c,
        tau_c_max_nmm2=case_result.shear.tau_c_max,
        vus_kn=case_result.shear.Vus,
        sv_required_mm=case_result.shear.spacing,
        is_safe=case_result.shear.is_safe,
        utilization=case_result.utilizations.get("shear", 0.0),
        remarks=_remarks_from_errors(
            case_result.shear.remarks,
            case_result.shear.errors,
        ),
    )

    # Extract serviceability (if available)
    serviceability = ServiceabilityOutput()
    if case_result.deflection is not None:
        serviceability.deflection_status = (
            "ok" if case_result.deflection.is_ok else "fail"
        )
        serviceability.deflection_ok = case_result.deflection.is_ok
        serviceability.deflection_remarks = case_result.deflection.remarks
        serviceability.deflection_utilization = case_result.utilizations.get(
            "deflection"
        )
    if case_result.crack_width is not None:
        serviceability.crack_width_status = (
            "ok" if case_result.crack_width.is_ok else "fail"
        )
        serviceability.crack_width_ok = case_result.crack_width.is_ok
        serviceability.crack_width_remarks = case_result.crack_width.remarks
        serviceability.crack_width_utilization = case_result.utilizations.get(
            "crack_width"
        )

    # Generate detailing if requested
    detailing_output = None
    verified = None
    if include_detailing:
        try:
            detailing_result = detailing.create_beam_detailing(
                beam_id=beam_id,
                story=story,
                b=b_mm,
                D=D_mm,
                span=span_mm,
                cover=cover_mm,
                fck=fck_nmm2,
                fy=fy_nmm2,
                ast_start=case_result.flexure.Ast_required,
                ast_mid=case_result.flexure.Ast_required,
                ast_end=case_result.flexure.Ast_required,
                asc_start=case_result.flexure.Asc_required,
                asc_mid=case_result.flexure.Asc_required,
                asc_end=case_result.flexure.Asc_required,
                stirrup_dia=stirrup_dia_mm,
                stirrup_legs=legs,
                preferred_tension_bar_dia=(
                    effective_depth_basis.tension_bar_diameter_mm
                    if isinstance(effective_depth_basis, EffectiveDepthBasisV1)
                    else None
                ),
                preferred_compression_bar_dia=(
                    effective_depth_basis.tension_bar_diameter_mm
                    if isinstance(effective_depth_basis, EffectiveDepthBasisV1)
                    and case_result.flexure.Asc_required > 0
                    else None
                ),
                stirrup_spacing_start=stirrup_spacing_start_mm,
                stirrup_spacing_mid=stirrup_spacing_mid_mm,
                stirrup_spacing_end=stirrup_spacing_end_mm,
            )
        except ValueError as exc:
            if case_result.is_ok:
                raise
            detailing_output = DetailingOutput(remarks=str(exc))
        else:
            verified = _verify_generated_detailing(
                detailing_result,
                strength_passed=case_result.is_ok,
                d_mm=resolved_d_mm,
                d_dash_mm=resolved_d_dash_mm,
                compression_required_mm2=case_result.flexure.Asc_required,
                assumed_asv_mm2=max(
                    asv_mm2 or 0.0, case_result.design_inputs["asv_mm2"]
                ),
                maximum_spacing_mm=case_result.shear.spacing,
                flexural_ast_mm2=case_result.flexure.Ast_required,
                moment_knm=mu_knm,
                fck_nmm2=fck_nmm2,
                fy_nmm2=fy_nmm2,
                pt_percent=pt_percent,
            )
            detailing_result = verified.detailing
            detailing_output = _pipeline_detailing_output(detailing_result)

    # The design identity and numeric utilization describe the strength checks.
    # The pipeline verdict also includes the requested arrangement.
    result_envelope = case_result.result_envelope
    is_ok = case_result.is_ok and (
        result_envelope is not None
        and result_envelope.get("overall_status") == OverallStatus.PASS
    )
    governing_check = ""
    if case_result.failed_checks:
        governing_check = case_result.failed_checks[0]
    elif case_result.utilizations:
        governing_check = max(
            case_result.utilizations, key=lambda k: case_result.utilizations[k]
        )
    if detailing_output is not None and detailing_output.is_valid is False:
        if is_ok:
            governing_check = "detailing_invalid"
        is_ok = False
        if result_envelope is not None:
            issues = (
                verified.issues
                if verified
                else (
                    StructuralIssueV1(
                        code="BEAM_DETAILING_CHECK_FAILED",
                        path="detailing",
                        message=detailing_output.remarks,
                    ),
                )
            )
            result_envelope = {
                **result_envelope,
                "issues": [
                    *result_envelope["issues"],
                    *(issue.to_dict() for issue in issues),
                ],
            }
            if result_envelope["overall_status"] == OverallStatus.PASS:
                held = verified is not None and verified.held
                result_envelope.update(
                    intake_status=(
                        IntakeStatus.PARTIAL.value if held else IntakeStatus.VALID.value
                    ),
                    engineering_status=(
                        verified.engineering_status.value
                        if verified
                        else EngineeringStatus.FAIL.value
                    ),
                    overall_status=(
                        OverallStatus.HOLD.value if held else OverallStatus.FAIL.value
                    ),
                )

    return BeamDesignOutput(
        schema_version=SCHEMA_VERSION,
        code="IS456",
        units=validated_units,
        beam_id=beam_id,
        story=story,
        geometry=geometry,
        materials=materials,
        loads=loads,
        flexure=flexure,
        shear=shear,
        serviceability=serviceability,
        detailing=detailing_output,
        is_ok=is_ok,
        governing_utilization=case_result.governing_utilization,
        governing_check=governing_check,
        remarks=case_result.remarks,
        effective_depth_resolution=case_result.effective_depth_resolution,
        result_envelope=result_envelope,
        design_inputs=case_result.design_inputs,
    )


def design_multiple_beams(
    *,
    units: str,
    beams: Sequence[dict[str, Any]],
    include_detailing: bool = True,
) -> MultiBeamOutput:
    """
    Design multiple beams and return unified output.

    Args:
        units: Units specifier.
        beams: List of single-beam parameter dicts, including optional
            serviceability checks, reinforcement choices and effective-depth basis.
        include_detailing: Generate detailing for each beam (batch-wide option).

    Returns:
        MultiBeamOutput with all beam results.
    """
    validated_units = validate_units(units)

    results = []
    supported = signature(design_single_beam).parameters.keys()

    for beam_params in beams:
        required = beam_params.get("required_checks", [])
        if not isinstance(required, (list, tuple)) or any(
            name not in ("deflection", "crack_width") for name in required
        ):
            raise ValueError("required_checks must list deflection and/or crack_width.")
        for name in required:
            if not beam_params.get(name + "_params") and not (
                name == "deflection"
                and beam_params.get("include_serviceability")
                and "deflection_params" not in beam_params
            ):
                raise ValueError(f"Missing required {name}_params.")
        # Forward the whole row without coercing booleans or dropping
        # additional actions and link properties during projection.
        values: dict[str, Any] = {
            "beam_id": "BEAM",
            "story": "STORY",
            "d_mm": None,
            "span_mm": 4000.0,
            "cover_mm": 40.0,
            **beam_params,
        }
        values.pop("required_checks", None)
        if require_finite_real(values.pop("tu_knm", 0.0), "tu_knm") != 0:
            raise ValueError(
                "Nonzero tu_knm requires a single design with explicit torsion inputs."
            )
        if "units" in values and validate_units(values.pop("units")) != validated_units:
            raise ValueError("Beam units disagree with the batch.")
        if values.pop("include_detailing", include_detailing) is not include_detailing:
            raise ValueError("include_detailing must agree with the batch.")
        extra = values.keys() - supported
        if extra:
            raise ValueError(f"Unsupported batch beam fields {sorted(extra)}.")
        result = design_single_beam(
            units=validated_units, include_detailing=include_detailing, **values
        )
        results.append(result)

    return MultiBeamOutput(
        schema_version=SCHEMA_VERSION,
        code="IS456",
        units=validated_units,
        beams=results,
        summary=_beam_counts(results, include_rate=True),
    )


def _beam_counts(
    results: Sequence[BeamDesignOutput], *, include_rate: bool = False
) -> dict[str, Any]:
    """Keep unresolved designs separate from failed checks across batch callers."""
    passed = sum(result.is_ok for result in results)
    held = sum(
        (result.result_envelope or {}).get("overall_status") == OverallStatus.HOLD
        for result in results
    )
    total = len(results)
    return {
        "total_beams": total,
        "passed": passed,
        "failed": total - passed - held,
        **({"held": held} if held else {}),
        **({"pass_rate": passed / total if total else 0.0} if include_rate else {}),
    }


def _section_type_str(section_type: object) -> str:
    """Convert section type enum to string."""
    if hasattr(section_type, "name"):
        result: str = section_type.name
        return result
    elif hasattr(section_type, "value"):
        return str(section_type.value)
    else:
        return str(section_type)


def _remarks_from_errors(legacy: str, errors: Sequence[DesignError]) -> str:
    """Return legacy remarks or synthesize from structured errors."""
    if legacy:
        return legacy
    if not errors:
        return ""
    return "; ".join(error.message for error in errors)
