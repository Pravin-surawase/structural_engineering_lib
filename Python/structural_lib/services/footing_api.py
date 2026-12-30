# SPDX-License-Identifier: MIT
# ruff: noqa: N815
"""Bounded orchestration for concentric isolated footings (IS 456:2000)."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any, Literal

from structural_lib.codes.is456.common.supplied_flexure import (
    SuppliedLayerResistance as SuppliedLayerResistance,
)
from structural_lib.codes.is456.footing.bearing import size_footing
from structural_lib.codes.is456.footing.cage import FootingCageCheck as FootingCageCheck
from structural_lib.codes.is456.footing.detailing import (
    FootingDetailingResult,
    detail_isolated_footing_bottom_steel,
)
from structural_lib.codes.is456.footing.dowel_path import (
    DowelPathCheck as DowelPathCheck,
)
from structural_lib.codes.is456.footing.dowel_path import (
    check_dowel_path,
)
from structural_lib.codes.is456.footing.flexure import footing_flexure
from structural_lib.codes.is456.footing.load_transfer import (
    LoadTransferResult,
    _bind_transfer_to_pad,
    check_isolated_footing_load_transfer,
)
from structural_lib.codes.is456.footing.one_way_shear import footing_one_way_shear
from structural_lib.codes.is456.footing.punching_shear import (
    _interior_perimeter_fits,
    footing_punching_shear,
)
from structural_lib.core.data_types import (
    FootingBearingResult,
    FootingFlexureResult,
    FootingOneWayShearResult,
    FootingPunchingResult,
    FootingType,
)
from structural_lib.core.errors import StructuralLibError, ValidationError
from structural_lib.core.footing import FootingDowelPath as FootingDowelPath
from structural_lib.services.evidence import get_library_content_identity

__all__ = [
    "ConcentricIsolatedFootingInput",
    "ConcentricIsolatedFootingResult",
    "FootingDepthCandidate",
    "FootingDirectionalReinforcementDemand",
    "FootingProvenance",
    "design_concentric_isolated_footing_is456",
]


_A1_BASIS = "largest_frustum_1v_2h"
_SERVICE_LOAD_BASIS = "includes_footing_self_weight_and_overburden"
_PROVENANCE_ORIGINS = frozenset({"provided", "assumed", "verified"})
_SUPPORTED_CASE = "concentric_centred_isolated_square_or_rectangular_footing"
_DETAILING_INPUT_HOLD_REASON = (
    "DETAILING_INPUTS_NOT_PROVIDED: explicit inputs for bar selection, "
    "cover/exposure approval, aggregate size, layer order and bar type are "
    "required before the maintained footing detailing check can run."
)
_DETAILING_NOT_EVALUATED_REASON = (
    "DETAILING_NOT_EVALUATED: a selected passing structural thickness and "
    "directional analysis depths are required first."
)
_PUNCHING_FULL_INTERIOR_PERIMETER_NOT_AVAILABLE = (
    "PUNCHING_FULL_INTERIOR_PERIMETER_NOT_AVAILABLE"
)
_EXCLUSIONS = (
    "Eccentric, partial-contact and moment-transfer cases are excluded.",
    "Combined, strap, raft and pile foundations are excluded.",
    "Settlement and allowable-soil-pressure derivation are excluded.",
    "Lateral, sliding, uplift and global-overturning checks are excluded.",
    "Edge/corner punching and stepped, sloped or arbitrary geometry are excluded.",
    "Mat checks assume tied elevations and fixed end planes. Transverse shifts only. No erection or fabrication approval.",
)


@dataclass(frozen=True)
class ConcentricIsolatedFootingInput:
    """Explicit inputs for the sole supported B1 footing workflow.

    Service and factored axial actions are independent submitted inputs.  The
    service action must already include footing self-weight and overburden.
    Allowable soil pressure is an externally accepted engineering input; this
    service neither derives SBC nor checks settlement.
    """

    case_id: str
    service_axial_load_kN: float
    service_load_combination_id: str
    service_load_basis: Literal["includes_footing_self_weight_and_overburden"]
    service_load_origin: Literal["provided", "assumed", "verified"]
    factored_axial_load_kN: float
    factored_load_combination_id: str
    allowable_soil_pressure_kPa: float
    allowable_soil_pressure_source_reference: str
    allowable_soil_pressure_origin: Literal["provided", "assumed", "verified"]
    allowable_soil_pressure_is_externally_approved: bool
    footing_type: FootingType
    column_L_mm: float
    column_B_mm: float
    minimum_overall_thickness_mm: float
    maximum_overall_thickness_mm: float
    thickness_increment_mm: float
    effective_depth_offset_L_mm: float
    effective_depth_offset_B_mm: float
    footing_concrete_fck_nmm2: float
    column_concrete_fck_nmm2: float
    steel_fy_nmm2: float
    effective_supporting_area_A1_mm2: float
    effective_supporting_area_basis: Literal["largest_frustum_1v_2h"]
    effective_supporting_area_origin: Literal["provided", "assumed", "verified"]
    effective_supporting_area_is_approved: bool
    dowel_count: int
    dowel_diameter_mm: float
    column_longitudinal_bar_diameter_mm: float
    available_dowel_development_length_into_footing_mm: float
    available_dowel_development_length_into_column_mm: float
    dowel_bar_type: Literal["deformed", "plain"] = "deformed"
    nominal_cover_mm: float | None = None
    cover_exposure_basis: str | None = None
    cover_exposure_basis_is_approved: bool = False
    nominal_max_aggregate_size_mm: float | None = None
    lower_bottom_bar_direction: Literal["L", "B"] | None = None
    upper_bottom_bar_direction: Literal["L", "B"] | None = None
    permitted_bottom_bar_diameters_mm: tuple[int, ...] = ()
    footing_bottom_bar_type: Literal["deformed", "plain"] | None = None
    bottom_bar_end_arrangement: (
        Literal["straight", "bend_90", "u_hook_180", "bend_135", "mechanical"] | None
    ) = None
    bend_internal_radius_mm: float | None = None
    extension_after_bend_mm: float | None = None
    bend_geometry_source_reference: str | None = None
    bend_geometry_source_is_approved: bool = False
    dowel_path: FootingDowelPath | None = None
    mat_grid: Literal["edge", "equal_cells"] | None = None
    mat_transverse_tolerance_mm: float | None = None


@dataclass(frozen=True)
class FootingDepthCandidate:
    """Structural evidence for one deterministic thickness candidate."""

    overall_thickness_mm: float
    effective_depth_L_mm: float
    effective_depth_B_mm: float
    structural_status: Literal["PASS", "FAIL", "HOLD"]
    one_way_shear_utilization: float | None
    punching_shear_utilization: float | None
    reasons: tuple[str, ...]
    screening_one_way_shear_utilization: float | None = None
    detailing_status: Literal["PASS", "HOLD", "FAIL"] = "HOLD"
    dowel_path_status: Literal["PASS", "HOLD", "FAIL"] = "HOLD"
    bottom_steel_mass_kg: float | None = None
    status: Literal["PASS", "HOLD", "FAIL"] = "HOLD"


@dataclass(frozen=True)
class FootingDirectionalReinforcementDemand:
    """Required flexural steel evidence; this is not a provided-bar layout."""

    direction: Literal["L", "B"]
    effective_depth_mm: float
    moment_kNm: float
    required_steel_area_mm2: float
    required_steel_percent: float
    central_band_fraction: float | None
    required_steel_basis: str
    provided_steel_area_mm2: float | None
    provided_steel_percent: float | None
    detailing_status: Literal["PASS", "FAIL", "HOLD"] = "HOLD"


@dataclass(frozen=True)
class FootingProvenance:
    """Input and calculation identities needed to interpret a B1 result."""

    schema_version: str
    code_edition: str
    units: dict[str, str]
    service_load_combination_id: str
    service_load_basis: str
    service_load_origin: str
    factored_load_combination_id: str
    allowable_soil_pressure_source_reference: str
    allowable_soil_pressure_origin: str
    allowable_soil_pressure_is_externally_approved: bool
    allowable_soil_pressure_role: str
    loaded_area_A2_basis: str
    effective_supporting_area_basis: str
    effective_supporting_area_origin: str
    effective_supporting_area_is_approved: bool
    core_function_ids: tuple[str, ...]
    clause_bases: dict[str, str]
    source_ids: tuple[str, ...]
    arithmetic_input_hash: str
    assumption_identity_hash: str
    library_content_identity: str
    replay_receipt_hash: str
    qualified_review_requirement: str


@dataclass(frozen=True)
class ConcentricIsolatedFootingResult:
    """Bounded calculation evidence with fail-closed aggregate statuses."""

    case_id: str
    status: Literal["PASS", "FAIL", "HOLD"]
    calculation_status: Literal["PASS", "FAIL", "NOT_EVALUATED"]
    detailing_status: Literal["PASS", "FAIL", "HOLD"]
    detailing_hold_reason: str | None
    qualified_review_required: bool
    supported_case: str
    exclusions: tuple[str, ...]
    service_axial_load_kN: float
    factored_axial_load_kN: float
    selected_overall_thickness_mm: float | None
    selected_effective_depth_L_mm: float | None
    selected_effective_depth_B_mm: float | None
    depth_candidates: tuple[FootingDepthCandidate, ...]
    bearing: FootingBearingResult
    flexure: FootingFlexureResult | None
    one_way_shear: FootingOneWayShearResult | None
    one_way_shear_basis: Literal[
        "not_evaluated", "required_pt_screening", "actual_provided_pt_final"
    ]
    one_way_shear_screening: FootingOneWayShearResult | None
    screening_pt_passed_to_one_way_shear_percent: dict[str, float]
    punching: FootingPunchingResult | None
    load_transfer: LoadTransferResult
    dowel_path_check: DowelPathCheck | None
    detailing: FootingDetailingResult | None
    reinforcement_demands: tuple[FootingDirectionalReinforcementDemand, ...]
    pt_passed_to_one_way_shear_percent: dict[str, float]
    failed_checks: tuple[str, ...]
    hold_reasons: tuple[str, ...]
    provenance: FootingProvenance

    @property
    def is_ok(self) -> bool:
        """True only for an unheld aggregate PASS result."""
        return self.status == "PASS"

    @property
    def calculations_are_safe(self) -> bool:
        """Report only whether all represented calculation checks passed."""
        return self.calculation_status == "PASS"


def _require_positive_finite(name: str, value: object) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value <= 0
    ):
        raise ValidationError(
            f"{name} must be a finite positive value",
            details={name: value},
        )


def _require_non_empty(name: str, value: object) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{name} must be a non-empty string")


def _identity_value(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {str(key): _identity_value(item) for key, item in sorted(value.items())}
    if isinstance(value, (tuple, list)):
        return [_identity_value(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return float(value)
    return str(value)


def _identity_hash(value: Mapping[str, Any]) -> str:
    payload = json.dumps(
        _identity_value(value), allow_nan=False, separators=(",", ":"), sort_keys=True
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _validate_request(request: ConcentricIsolatedFootingInput) -> None:
    allowance = request.mat_transverse_tolerance_mm
    if allowance is not None and (
        isinstance(allowance, bool)
        or not isinstance(allowance, (float, int))
        or not math.isfinite(allowance)
        or allowance < 0
    ):
        raise ValidationError(
            "mat_transverse_tolerance_mm must be finite and nonnegative"
        )
    for name in (
        "case_id",
        "service_load_combination_id",
        "factored_load_combination_id",
        "allowable_soil_pressure_source_reference",
    ):
        _require_non_empty(name, getattr(request, name))
    for name in (
        "service_axial_load_kN",
        "factored_axial_load_kN",
        "allowable_soil_pressure_kPa",
        "column_L_mm",
        "column_B_mm",
        "minimum_overall_thickness_mm",
        "maximum_overall_thickness_mm",
        "thickness_increment_mm",
        "effective_depth_offset_L_mm",
        "effective_depth_offset_B_mm",
        "footing_concrete_fck_nmm2",
        "column_concrete_fck_nmm2",
        "steel_fy_nmm2",
        "effective_supporting_area_A1_mm2",
        "dowel_diameter_mm",
        "column_longitudinal_bar_diameter_mm",
        "available_dowel_development_length_into_footing_mm",
        "available_dowel_development_length_into_column_mm",
    ):
        _require_positive_finite(name, getattr(request, name))
    for name in (
        "service_load_origin",
        "allowable_soil_pressure_origin",
        "effective_supporting_area_origin",
    ):
        origin = getattr(request, name)
        if origin not in _PROVENANCE_ORIGINS:
            raise ValidationError(
                f"{name} must be one of provided, assumed, or verified",
                details={name: origin},
            )
    if not 20 <= request.footing_concrete_fck_nmm2 <= 40:
        raise ValidationError(
            "The footing bond and Table 19 checks require M20 through M40."
        )
    if not 250 <= request.steel_fy_nmm2 <= 550:
        raise ValidationError(
            "Footing steel strength must be between 250 and 550 N/mm²."
        )
    if request.footing_type not in {
        FootingType.ISOLATED_SQUARE,
        FootingType.ISOLATED_RECTANGULAR,
    }:
        raise ValidationError(
            "Only isolated square or rectangular footings are supported"
        )
    if request.service_load_basis != _SERVICE_LOAD_BASIS:
        raise ValidationError(
            "service load must explicitly include footing self-weight and overburden",
            details={"required_service_load_basis": _SERVICE_LOAD_BASIS},
        )
    if request.allowable_soil_pressure_is_externally_approved is not True:
        raise ValidationError(
            "allowable soil pressure must be externally established and approved; "
            "this service does not derive SBC or check settlement"
        )
    if request.effective_supporting_area_basis != _A1_BASIS:
        raise ValidationError(
            "effective A1 must use the approved largest-frustum 1V:2H basis"
        )
    if request.effective_supporting_area_is_approved is not True:
        raise ValidationError(
            "effective A1 geometry must be approved; footing plan area is not A1"
        )
    if request.minimum_overall_thickness_mm < 150.0:
        raise ValidationError(
            "minimum overall thickness must be at least 150 mm",
            clause_ref="Cl. 34.1",
        )
    if request.maximum_overall_thickness_mm < request.minimum_overall_thickness_mm:
        raise ValidationError("maximum overall thickness must not be below the minimum")
    if request.minimum_overall_thickness_mm <= max(
        request.effective_depth_offset_L_mm,
        request.effective_depth_offset_B_mm,
    ):
        raise ValidationError(
            "effective-depth offsets must leave a positive depth at the minimum thickness"
        )


def _depth_grid(
    minimum_mm: float, maximum_mm: float, step_mm: float
) -> tuple[float, ...]:
    """Use the same inclusive, on-increment trials for design and comparison."""
    if maximum_mm < minimum_mm:
        raise ValidationError("maximum thickness must not be below the minimum")
    count = math.floor((maximum_mm - minimum_mm) / step_mm + 1e-12)
    return tuple(minimum_mm + i * step_mm for i in range(count + 1))


def _depth_values(
    request: ConcentricIsolatedFootingInput,
) -> tuple[tuple[float, float, float], ...]:
    return tuple(
        (
            depth,
            depth - request.effective_depth_offset_L_mm,
            depth - request.effective_depth_offset_B_mm,
        )
        for depth in _depth_grid(
            request.minimum_overall_thickness_mm,
            request.maximum_overall_thickness_mm,
            request.thickness_increment_mm,
        )
    )


def _assumption_hold_reasons(
    request: ConcentricIsolatedFootingInput,
) -> tuple[str, ...]:
    fields = (
        ("service_load_origin", request.service_load_origin),
        ("allowable_soil_pressure_origin", request.allowable_soil_pressure_origin),
        (
            "effective_supporting_area_origin",
            request.effective_supporting_area_origin,
        ),
    )
    return tuple(
        f"ASSUMED_BASIS_REQUIRES_VERIFICATION:{name}"
        for name, origin in fields
        if origin == "assumed"
    )


def _provenance(
    request: ConcentricIsolatedFootingInput,
    load_transfer: LoadTransferResult,
) -> FootingProvenance:
    request_payload = asdict(request)
    provenance_fields = {
        "case_id",
        "service_load_combination_id",
        "service_load_basis",
        "service_load_origin",
        "factored_load_combination_id",
        "allowable_soil_pressure_source_reference",
        "allowable_soil_pressure_origin",
        "allowable_soil_pressure_is_externally_approved",
        "effective_supporting_area_basis",
        "effective_supporting_area_origin",
        "effective_supporting_area_is_approved",
        "cover_exposure_basis",
        "cover_exposure_basis_is_approved",
        "bend_geometry_source_reference",
        "bend_geometry_source_is_approved",
    }
    if request.dowel_path is not None:
        path = request.dowel_path.model_dump()
        for field in ("review_reference", "bend_reference"):
            key = f"dowel_path.{field}"
            request_payload[key] = path.pop(field)
            provenance_fields.add(key)
        request_payload["dowel_path"] = path
    arithmetic_input_hash = _identity_hash(
        {
            key: value
            for key, value in request_payload.items()
            if key not in provenance_fields
        }
    )
    assumption_identity_hash = _identity_hash(
        {
            key: request_payload[key]
            for key in sorted(provenance_fields)
            if key in request_payload
        }
    )
    library_content_identity = get_library_content_identity()
    replay_receipt_hash = _identity_hash(
        {
            "schema_version": "footing-replay-receipt/v1",
            "arithmetic_input_hash": arithmetic_input_hash,
            "assumption_identity_hash": assumption_identity_hash,
            "library_content_identity": library_content_identity,
            "source_ids": load_transfer.source_ids,
        }
    )
    return FootingProvenance(
        schema_version="footing.isolated.concentric/v1",
        code_edition="IS 456:2000",
        units={
            "force": "kN",
            "length": "mm",
            "stress": "N/mm2",
            "soil_pressure": "kPa",
            "area": "mm2",
        },
        service_load_combination_id=request.service_load_combination_id,
        service_load_basis=request.service_load_basis,
        service_load_origin=request.service_load_origin,
        factored_load_combination_id=request.factored_load_combination_id,
        allowable_soil_pressure_source_reference=(
            request.allowable_soil_pressure_source_reference
        ),
        allowable_soil_pressure_origin=request.allowable_soil_pressure_origin,
        allowable_soil_pressure_is_externally_approved=(
            request.allowable_soil_pressure_is_externally_approved
        ),
        allowable_soil_pressure_role=(
            "Externally supplied allowable pressure; no SBC derivation or settlement "
            "approval is performed."
        ),
        loaded_area_A2_basis=(
            "Centred rectangular column footprint: column_L_mm * column_B_mm."
        ),
        effective_supporting_area_basis=request.effective_supporting_area_basis,
        effective_supporting_area_origin=request.effective_supporting_area_origin,
        effective_supporting_area_is_approved=(
            request.effective_supporting_area_is_approved
        ),
        core_function_ids=(
            "structural_lib.codes.is456.footing.bearing.size_footing",
            "structural_lib.codes.is456.footing.cage.check_mat_cage",
            "structural_lib.codes.is456.footing.dowel_path.check_dowel_path",
            "structural_lib.codes.is456.common.supplied_flexure.check_supplied_layer",
            "structural_lib.codes.is456.footing.flexure.footing_flexure",
            "structural_lib.codes.is456.footing.one_way_shear.footing_one_way_shear",
            "structural_lib.codes.is456.footing.punching_shear.footing_punching_shear",
            "structural_lib.codes.is456.footing.load_transfer."
            "check_isolated_footing_load_transfer",
            "structural_lib.codes.is456.footing.detailing."
            "detail_isolated_footing_bottom_steel",
        ),
        clause_bases={
            "plan_sizing": "Cl. 34.1; service action and external allowable pressure",
            "flexure": (
                "Cl. 34.2.3.1 and Cl. 34.3.1; factored axial action and "
                "rectangular-footing central-band distribution"
            ),
            "one_way_shear": (
                "Cl. 34.2.4.1(a) and Table 19. Final checks use each physical "
                "layer depth and steel continuing d past that cut. Required pt "
                "at the common analysis depth is screening evidence only."
            ),
            "punching": (
                "Cl. 31.6.1 and Cl. 34.2.4.1(b). Factored net action at the common "
                "design depth. Check the full perimeter at the lesser physical depth."
            ),
            "load_transfer": "Cl. 34.4/34.4.1-34.4.3 and Cl. 26.2.1",
            "mat_cage": "Cl. 26.3.2, 26.4 and 34.3.1. Fixed tied layers, independent transverse bar shifts only.",
            "dowel_path": "Cl. 26.2.2, 26.2.5.1 and 26.3.2. Two rows of contact laps with reviewed restraint.",
            "supplied_steel": "Cl. 38.1 and Table 19 at physical centres. Bottom steel mass uses 7850 kg/m3.",
            "detailing": (
                "Cl. 34.3/34.3.1 and Cl. 34.5.1/34.5.2 through Cl. 26.5.2.1, "
                "Cl. 26.5.2.2, Cl. 26.3.2, Cl. 26.3.3(b), Cl. 26.4 and "
                "Cl. 26.2.1/26.2.2.1; physical directional bar-layer depths "
                "and explicit supported end anchorage"
            ),
        },
        source_ids=load_transfer.source_ids,
        arithmetic_input_hash=arithmetic_input_hash,
        assumption_identity_hash=assumption_identity_hash,
        library_content_identity=library_content_identity,
        replay_receipt_hash=replay_receipt_hash,
        qualified_review_requirement=(
            "Bounded software calculation evidence only; qualified structural-"
            "engineering review is required."
        ),
    )


def _reinforcement_demands(
    flexure: FootingFlexureResult | None,
    d_l_mm: float | None,
    d_b_mm: float | None,
    footing_l_mm: float,
    footing_b_mm: float,
    detailing_status: Literal["PASS", "FAIL", "HOLD"],
    detailing: FootingDetailingResult | None,
) -> tuple[FootingDirectionalReinforcementDemand, ...]:
    if flexure is None or d_l_mm is None or d_b_mm is None:
        return ()
    is_rectangular = not math.isclose(
        footing_l_mm,
        footing_b_mm,
        rel_tol=0.0,
        abs_tol=1.0,
    )
    short_direction = "B" if footing_b_mm < footing_l_mm else "L"
    provided_by_direction = (
        {item.direction: item for item in (detailing.lower, detailing.upper)}
        if detailing is not None
        and detailing.lower is not None
        and detailing.upper is not None
        else {}
    )
    provided_l = provided_by_direction.get("L")
    provided_b = provided_by_direction.get("B")
    return (
        FootingDirectionalReinforcementDemand(
            direction="L",
            effective_depth_mm=d_l_mm,
            moment_kNm=flexure.Mu_L_kNm,
            required_steel_area_mm2=flexure.Ast_L_mm2,
            required_steel_percent=flexure.pt_L_percent,
            central_band_fraction=(
                flexure.central_band_fraction
                if is_rectangular and short_direction == "L"
                else None
            ),
            required_steel_basis="selected_analysis_depth_flexure_and_Table_19_screening",
            provided_steel_area_mm2=(
                provided_l.provided_area_mm2 if provided_l is not None else None
            ),
            provided_steel_percent=(
                detailing.actual_provided_pt_percent.get("L")
                if detailing is not None
                else None
            ),
            detailing_status=detailing_status,
        ),
        FootingDirectionalReinforcementDemand(
            direction="B",
            effective_depth_mm=d_b_mm,
            moment_kNm=flexure.Mu_B_kNm,
            required_steel_area_mm2=flexure.Ast_B_mm2,
            required_steel_percent=flexure.pt_B_percent,
            central_band_fraction=(
                flexure.central_band_fraction
                if is_rectangular and short_direction == "B"
                else None
            ),
            required_steel_basis="selected_analysis_depth_flexure_and_Table_19_screening",
            provided_steel_area_mm2=(
                provided_b.provided_area_mm2 if provided_b is not None else None
            ),
            provided_steel_percent=(
                detailing.actual_provided_pt_percent.get("B")
                if detailing is not None
                else None
            ),
            detailing_status=detailing_status,
        ),
    )


def _run_detailing(
    request: ConcentricIsolatedFootingInput,
    bearing: FootingBearingResult,
    selected_overall_mm: float,
    selected_d_l_mm: float,
    selected_d_b_mm: float,
    load_transfer: LoadTransferResult,
) -> FootingDetailingResult | None:
    """Run B2 only when every required engineering/detailing input is explicit."""
    if (
        request.nominal_cover_mm is None
        or request.cover_exposure_basis is None
        or request.nominal_max_aggregate_size_mm is None
        or request.lower_bottom_bar_direction is None
        or request.upper_bottom_bar_direction is None
        or not request.permitted_bottom_bar_diameters_mm
        or request.footing_bottom_bar_type is None
    ):
        return None
    return detail_isolated_footing_bottom_steel(
        Pu_kN=request.factored_axial_load_kN,
        L_mm=bearing.L_mm,
        B_mm=bearing.B_mm,
        column_L_mm=request.column_L_mm,
        column_B_mm=request.column_B_mm,
        D_mm=selected_overall_mm,
        analysis_d_L_mm=selected_d_l_mm,
        analysis_d_B_mm=selected_d_b_mm,
        fck=request.footing_concrete_fck_nmm2,
        fy=request.steel_fy_nmm2,
        nominal_cover_mm=request.nominal_cover_mm,
        exposure_basis=request.cover_exposure_basis,
        exposure_is_approved=request.cover_exposure_basis_is_approved,
        aggregate_size_mm=request.nominal_max_aggregate_size_mm,
        lower_direction=request.lower_bottom_bar_direction,
        upper_direction=request.upper_bottom_bar_direction,
        permitted_diameters_mm=request.permitted_bottom_bar_diameters_mm,
        bar_type=request.footing_bottom_bar_type,
        load_transfer_result=load_transfer,
        dowel_path=request.dowel_path,
        mat_grid=request.mat_grid,
        mat_transverse_tolerance_mm=request.mat_transverse_tolerance_mm,
        bottom_bar_end_arrangement=request.bottom_bar_end_arrangement,
        bend_internal_radius_mm=request.bend_internal_radius_mm,
        extension_after_bend_mm=request.extension_after_bend_mm,
        bend_geometry_source_reference=request.bend_geometry_source_reference,
        bend_geometry_source_is_approved=(request.bend_geometry_source_is_approved),
    )


def _path_check(
    request: ConcentricIsolatedFootingInput,
    bearing: FootingBearingResult,
    thickness: float,
    transfer: LoadTransferResult,
    detail: FootingDetailingResult | None,
) -> DowelPathCheck:
    pair = None
    if detail is not None and detail.lower and detail.upper:
        pair = (detail.lower.diameter_mm, detail.upper.diameter_mm)
    return check_dowel_path(
        path=request.dowel_path,
        transfer=transfer,
        pad_depth_mm=thickness,
        pad_width_mm=bearing.B_mm,
        column_length_mm=request.column_L_mm,
        column_width_mm=request.column_B_mm,
        cover_mm=request.nominal_cover_mm,
        aggregate_mm=request.nominal_max_aggregate_size_mm,
        fy=request.steel_fy_nmm2,
        bottom_diameters_mm=pair,
    )


def design_concentric_isolated_footing_is456(
    request: ConcentricIsolatedFootingInput,
) -> ConcentricIsolatedFootingResult:
    """Size and check the bounded concentric isolated-footing case.

    Check the mat and dowel path at every eligible trial. Prefer the first
    complete PASS. A retained HOLD or FAIL thickness is diagnostic only.
    Differing directional design depths return ``HOLD`` because
    the flexure and punching screens require a common design depth. Final
    one-way checks retain the individual physical depths and eligible steel.
    """
    if not isinstance(request, ConcentricIsolatedFootingInput):
        raise TypeError("request must be a ConcentricIsolatedFootingInput")
    _validate_request(request)

    bearing = size_footing(
        P_service_kN=request.service_axial_load_kN,
        q_safe_kPa=request.allowable_soil_pressure_kPa,
        a_mm=request.column_L_mm,
        b_mm=request.column_B_mm,
        M_service_kNm=0.0,
        footing_type=request.footing_type,
    )
    scalar_transfer = check_isolated_footing_load_transfer(
        Pu_kN=request.factored_axial_load_kN,
        loaded_area_A2_mm2=request.column_L_mm * request.column_B_mm,
        effective_supporting_area_A1_mm2=(request.effective_supporting_area_A1_mm2),
        effective_supporting_area_basis=request.effective_supporting_area_basis,
        effective_supporting_area_is_approved=(
            request.effective_supporting_area_is_approved
        ),
        supporting_concrete_fck_nmm2=request.footing_concrete_fck_nmm2,
        supported_concrete_fck_nmm2=request.column_concrete_fck_nmm2,
        steel_fy_nmm2=request.steel_fy_nmm2,
        dowel_count=request.dowel_count,
        dowel_diameter_mm=request.dowel_diameter_mm,
        column_longitudinal_bar_diameter_mm=(
            request.column_longitudinal_bar_diameter_mm
        ),
        available_dowel_development_length_into_footing_mm=(
            request.available_dowel_development_length_into_footing_mm
        ),
        available_dowel_development_length_into_supported_member_mm=(
            request.available_dowel_development_length_into_column_mm
        ),
        dowel_bar_type=request.dowel_bar_type,
        dowel_path=request.dowel_path,
    )

    def transfer_at(depth: float) -> LoadTransferResult:
        return _bind_transfer_to_pad(
            scalar_transfer,
            bearing.L_mm,
            bearing.B_mm,
            request.column_L_mm,
            request.column_B_mm,
            depth,
        )

    provenance = _provenance(request, scalar_transfer)
    assumption_hold_reasons = _assumption_hold_reasons(request)
    depth_values = _depth_values(request)
    bearing_failures = () if bearing.is_safe else ("bearing",)
    # Use the deepest on-grid bound when no thickness can be selected.
    load_transfer = transfer_at(depth_values[-1][0])

    if not math.isclose(
        request.effective_depth_offset_L_mm,
        request.effective_depth_offset_B_mm,
        rel_tol=0.0,
        abs_tol=1e-9,
    ):
        # The deepest trial bounds any route that already exceeds the pad.
        bound = _path_check(request, bearing, depth_values[-1][0], load_transfer, None)
        known_failures = bearing_failures + (
            () if load_transfer.is_safe else ("load_transfer",)
        )
        if bound.status == "FAIL" and load_transfer.is_safe:
            known_failures += ("dowel_path",)
        held_candidates = tuple(
            FootingDepthCandidate(
                overall_thickness_mm=overall,
                effective_depth_L_mm=d_l,
                effective_depth_B_mm=d_b,
                structural_status="HOLD",
                one_way_shear_utilization=None,
                punching_shear_utilization=None,
                reasons=(
                    "DIRECTIONAL_EFFECTIVE_DEPTH_NOT_SUPPORTED_BY_CURRENT_CORE",
                    *trial_path.failures,
                ),
                status=(
                    "FAIL"
                    if bearing_failures or trial_path.status == "FAIL"
                    else "HOLD"
                ),
                dowel_path_status=trial_path.status,
            )
            for overall, d_l, d_b in depth_values
            for trial_path in (
                _path_check(request, bearing, overall, transfer_at(overall), None),
            )
        )
        return ConcentricIsolatedFootingResult(
            case_id=request.case_id,
            status="FAIL" if known_failures else "HOLD",
            calculation_status="FAIL" if known_failures else "NOT_EVALUATED",
            detailing_status="HOLD",
            detailing_hold_reason=_DETAILING_NOT_EVALUATED_REASON,
            qualified_review_required=True,
            supported_case=_SUPPORTED_CASE,
            exclusions=_EXCLUSIONS,
            service_axial_load_kN=request.service_axial_load_kN,
            factored_axial_load_kN=request.factored_axial_load_kN,
            selected_overall_thickness_mm=None,
            selected_effective_depth_L_mm=None,
            selected_effective_depth_B_mm=None,
            depth_candidates=held_candidates,
            bearing=bearing,
            flexure=None,
            one_way_shear=None,
            one_way_shear_basis="not_evaluated",
            one_way_shear_screening=None,
            screening_pt_passed_to_one_way_shear_percent={},
            punching=None,
            load_transfer=load_transfer,
            dowel_path_check=bound,
            detailing=None,
            reinforcement_demands=(),
            pt_passed_to_one_way_shear_percent={},
            failed_checks=known_failures,
            hold_reasons=(
                "DIRECTIONAL_EFFECTIVE_DEPTH_NOT_SUPPORTED_BY_CURRENT_CORE",
                _DETAILING_NOT_EVALUATED_REASON,
            )
            + assumption_hold_reasons
            + bound.holds,
            provenance=provenance,
        )

    candidates: list[FootingDepthCandidate] = []
    selected_overall: float | None = None
    selected_d_l: float | None = None
    selected_d_b: float | None = None
    selected_flexure: FootingFlexureResult | None = None
    selected_one_way: FootingOneWayShearResult | None = None
    selected_punching: FootingPunchingResult | None = None

    detailing: FootingDetailingResult | None = None
    path_result: DowelPathCheck | None = None
    unsupported_punching_path: DowelPathCheck | None = None
    best_rank = 4
    for overall, d_l, d_b in depth_values:
        transfer = transfer_at(overall)
        reasons: list[str] = []
        if not transfer.is_safe:
            reasons.append(
                "A1_OUTSIDE_FOOTING"
                if "A1_OUTSIDE_FOOTING" in transfer.reasons
                else "load_transfer"
            )
        try:
            flexure = footing_flexure(
                Pu_kN=request.factored_axial_load_kN,
                L_mm=bearing.L_mm,
                B_mm=bearing.B_mm,
                d_mm=d_l,
                a_mm=request.column_L_mm,
                b_mm=request.column_B_mm,
                fck=request.footing_concrete_fck_nmm2,
                fy=request.steel_fy_nmm2,
                overall_thickness_mm=overall,
            )
            one_way = footing_one_way_shear(
                Pu_kN=request.factored_axial_load_kN,
                L_mm=bearing.L_mm,
                B_mm=bearing.B_mm,
                d_mm=d_l,
                a_mm=request.column_L_mm,
                b_mm=request.column_B_mm,
                fck=request.footing_concrete_fck_nmm2,
                pt_L_percent=flexure.pt_L_percent,
                pt_B_percent=flexure.pt_B_percent,
            )
            punching = footing_punching_shear(
                Pu_kN=request.factored_axial_load_kN,
                L_mm=bearing.L_mm,
                B_mm=bearing.B_mm,
                d_mm=d_l,
                a_mm=request.column_L_mm,
                b_mm=request.column_B_mm,
                fck=request.footing_concrete_fck_nmm2,
            )
        except StructuralLibError as exc:
            candidates.append(
                FootingDepthCandidate(
                    overall_thickness_mm=overall,
                    effective_depth_L_mm=d_l,
                    effective_depth_B_mm=d_b,
                    structural_status="FAIL",
                    status="FAIL",
                    one_way_shear_utilization=None,
                    punching_shear_utilization=None,
                    reasons=(*reasons, str(exc)),
                )
            )
            continue

        # A required-steel screen cannot exclude a thickness. The layout
        # determines its actual shear strength and the remaining dowel space.
        hard_failure = not flexure.is_safe or (
            punching.is_applicable and not punching.is_safe
        )
        if not flexure.is_safe:
            reasons.append("flexure")
        if not punching.is_applicable:
            reasons.append(_PUNCHING_FULL_INTERIOR_PERIMETER_NOT_AVAILABLE)
        elif not punching.is_safe:
            reasons.append("punching_shear")
        detail = (
            _run_detailing(request, bearing, overall, d_l, d_b, transfer)
            if not hard_failure and punching.is_applicable
            else None
        )
        path = _path_check(request, bearing, overall, transfer, detail)
        physical_edge = False
        if detail and detail.lower and detail.upper:
            physical_edge = not _interior_perimeter_fits(
                bearing.L_mm,
                bearing.B_mm,
                request.column_L_mm,
                request.column_B_mm,
                min(
                    detail.lower.physical_effective_depth_mm,
                    detail.upper.physical_effective_depth_mm,
                ),
            )
            if physical_edge:
                reasons.append(_PUNCHING_FULL_INTERIOR_PERIMETER_NOT_AVAILABLE)
        final = detail.final_one_way_shear if detail else None
        checked = final or one_way
        if not checked.is_safe:
            reasons.append("one_way_shear" if final else "one_way_shear_screening")
        mat_status = detail.status if detail else "HOLD"
        if detail is not None and mat_status != "PASS":
            reasons.extend(detail.reasons)
        if path.status == "FAIL":
            reasons.extend(path.failures)
        unresolved = not punching.is_applicable or physical_edge or not checked.is_safe
        structural_status: Literal["PASS", "FAIL", "HOLD"]
        if hard_failure or (detail and detail.strength_failures):
            structural_status = "FAIL"
        elif unresolved:
            structural_status = "HOLD"
        else:
            structural_status = "PASS"
        candidate_status: Literal["PASS", "FAIL", "HOLD"]
        if (
            bearing_failures
            or not transfer.is_safe
            or "FAIL" in (structural_status, mat_status, path.status)
        ):
            candidate_status = "FAIL"
        elif assumption_hold_reasons or "HOLD" in (
            structural_status,
            mat_status,
            path.status,
        ):
            candidate_status = "HOLD"
        else:
            candidate_status = "PASS"
        mass = (
            detail.lower.steel_mass_kg + detail.upper.steel_mass_kg
            if detail and detail.lower and detail.upper and final
            else None
        )
        candidates.append(
            FootingDepthCandidate(
                overall_thickness_mm=overall,
                effective_depth_L_mm=d_l,
                effective_depth_B_mm=d_b,
                structural_status=structural_status,
                one_way_shear_utilization=checked.utilization_ratio,
                screening_one_way_shear_utilization=one_way.utilization_ratio,
                punching_shear_utilization=(
                    punching.utilization_ratio
                    if punching.is_applicable and not physical_edge
                    else None
                ),
                reasons=tuple(reasons),
                detailing_status=mat_status,
                dowel_path_status=path.status,
                bottom_steel_mass_kg=mass,
                status=candidate_status,
            )
        )
        if hard_failure:
            continue
        if not punching.is_applicable:
            unsupported_punching_path = path
            continue
        # Retain the earliest representative for diagnostics if no layout
        # closes. A missing declaration cannot be repaired by extra depth.
        rank = (
            0
            if candidate_status == "PASS"
            else (
                1
                if candidate_status == "HOLD" and structural_status == "PASS"
                else 2 if candidate_status == "HOLD" else 3
            )
        )
        if rank < best_rank:
            best_rank = rank
            selected_overall, selected_d_l, selected_d_b = overall, d_l, d_b
            selected_flexure, selected_one_way, selected_punching = (
                flexure,
                one_way,
                None if physical_edge else punching,
            )
            detailing, path_result = detail, path
        if rank == 0 or (
            rank == 1
            and (detail is None or (mat_status == "PASS" and path.status != "FAIL"))
        ):
            break

    held_for_punching = best_rank > 2 and unsupported_punching_path is not None
    if held_for_punching:
        selected_overall = selected_d_l = selected_d_b = None
        selected_flexure = selected_one_way = selected_punching = None
        detailing = None
        path_result = unsupported_punching_path

    failed_checks = list(bearing_failures)
    if selected_overall is None and not held_for_punching:
        failed_checks.append("depth_selection")
    if selected_overall is not None:
        load_transfer = transfer_at(selected_overall)
    if not load_transfer.is_safe:
        failed_checks.append("load_transfer")
    if detailing:
        failed_checks.extend(detailing.strength_failures)
    screening_pt_percent = (
        {"L": selected_flexure.pt_L_percent, "B": selected_flexure.pt_B_percent}
        if selected_flexure is not None
        else {}
    )
    authoritative_one_way = selected_one_way
    authoritative_pt_percent = dict(screening_pt_percent)
    one_way_shear_basis: Literal[
        "not_evaluated", "required_pt_screening", "actual_provided_pt_final"
    ] = ("required_pt_screening" if selected_one_way is not None else "not_evaluated")
    detailing_status: Literal["PASS", "FAIL", "HOLD"] = (
        detailing.status if detailing else "HOLD"
    )
    detailing_hold_reason: str | None = None
    hold_reasons: tuple[str, ...] = ()
    if detailing is None:
        if selected_overall is None:
            detailing_hold_reason = _DETAILING_NOT_EVALUATED_REASON
            if held_for_punching:
                hold_reasons = (_PUNCHING_FULL_INTERIOR_PERIMETER_NOT_AVAILABLE,)
        else:
            detailing_hold_reason = _DETAILING_INPUT_HOLD_REASON
            hold_reasons = (detailing_hold_reason,)
    else:
        physical_pt: dict[str, float] = {
            layer.direction: layer.physical_credited_pt_percent
            for layer in (detailing.lower, detailing.upper)
            if layer is not None
        }
        if detailing.final_one_way_shear is not None and set(physical_pt) == {"L", "B"}:
            authoritative_one_way = detailing.final_one_way_shear
            authoritative_pt_percent = physical_pt
            one_way_shear_basis = "actual_provided_pt_final"
        if detailing_status == "HOLD":
            detailing_hold_reason = detailing.reasons[0]
            hold_reasons = detailing.reasons
        elif detailing_status == "PASS" and (
            one_way_shear_basis != "actual_provided_pt_final"
            or authoritative_one_way is None
            or not authoritative_one_way.is_safe
        ):
            detailing_status = "FAIL"
    if selected_overall is not None and selected_punching is None:
        hold_reasons += (_PUNCHING_FULL_INTERIOR_PERIMETER_NOT_AVAILABLE,)
    calculation_status: Literal["PASS", "FAIL", "NOT_EVALUATED"]
    if failed_checks:
        calculation_status = "FAIL"
    elif (
        selected_punching is None
        or authoritative_one_way is None
        or not authoritative_one_way.is_safe
    ):
        calculation_status = "NOT_EVALUATED"
    else:
        calculation_status = "PASS"
    if detailing_status == "FAIL" and (
        load_transfer.is_safe
        or one_way_shear_basis != "actual_provided_pt_final"
        or (detailing and detailing.cage and detailing.cage.status == "FAIL")
    ):
        failed_checks.append("detailing")
    if path_result:
        if path_result.status == "FAIL" and load_transfer.is_safe:
            failed_checks.append("dowel_path")
            if "COLUMN_TRANSFER_CAPACITY" in path_result.failures:
                calculation_status = "FAIL"
        hold_reasons += path_result.holds
    status: Literal["PASS", "HOLD", "FAIL"]
    if failed_checks:
        status = "FAIL"
    elif (
        hold_reasons
        or calculation_status != "PASS"
        or detailing_status != "PASS"
        or path_result is None
    ):
        status = "HOLD"
    else:
        status = "PASS"
    reinforcement_demands = _reinforcement_demands(
        selected_flexure,
        selected_d_l,
        selected_d_b,
        bearing.L_mm,
        bearing.B_mm,
        detailing_status,
        detailing,
    )
    if assumption_hold_reasons:
        hold_reasons = tuple(dict.fromkeys((*hold_reasons, *assumption_hold_reasons)))
        if status == "PASS":
            status = "HOLD"
    return ConcentricIsolatedFootingResult(
        case_id=request.case_id,
        status=status,
        calculation_status=calculation_status,
        detailing_status=detailing_status,
        detailing_hold_reason=detailing_hold_reason,
        qualified_review_required=True,
        supported_case=_SUPPORTED_CASE,
        exclusions=_EXCLUSIONS,
        service_axial_load_kN=request.service_axial_load_kN,
        factored_axial_load_kN=request.factored_axial_load_kN,
        selected_overall_thickness_mm=selected_overall,
        selected_effective_depth_L_mm=selected_d_l,
        selected_effective_depth_B_mm=selected_d_b,
        depth_candidates=tuple(candidates),
        bearing=bearing,
        flexure=selected_flexure,
        one_way_shear=authoritative_one_way,
        one_way_shear_basis=one_way_shear_basis,
        one_way_shear_screening=selected_one_way,
        screening_pt_passed_to_one_way_shear_percent=screening_pt_percent,
        punching=selected_punching,
        load_transfer=load_transfer,
        dowel_path_check=path_result,
        detailing=detailing,
        reinforcement_demands=reinforcement_demands,
        pt_passed_to_one_way_shear_percent=authoritative_pt_percent,
        failed_checks=tuple(failed_checks),
        hold_reasons=hold_reasons,
        provenance=provenance,
    )
