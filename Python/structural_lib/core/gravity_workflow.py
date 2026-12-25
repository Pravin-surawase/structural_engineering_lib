# SPDX-License-Identifier: MIT
"""Versioned request, applicability, action, and result types for Gravity V1."""

from __future__ import annotations

from enum import StrEnum
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StrictFloat,
    StrictInt,
    TypeAdapter,
    computed_field,
    model_validator,
)

from structural_lib.core.building_gravity import (
    BuildingModelV1,
    ExcludedGravityActionV1,
    GravityLoadCaseV1,
    GravityPracticalActionKindV1,
    GravityPracticalActionUnitsV1,
    LoadModelV1,
    _canonical_hash,
    _member_length_mm,
)
from structural_lib.core.footing import FootingDowelPath

__all__ = [
    "ComponentApplicabilityMatrixV1",
    "GravityAnchorageBarV1",
    "GravityAnchorageBendV1",
    "GravityPhysicalAnchorageV1",
    "GravitySupportFaceV1",
    "GravityBeamDesignBasisV1",
    "GravityBeamReinforcementBasisV1",
    "GravityColumnDesignBasisV1",
    "GravityComponentApplicabilityV1",
    "GravityComponentKindV1",
    "GravityComponentResultV1",
    "GravityFootingDesignBasisV1",
    "GravityMemberActionV1",
    "GravityLongitudinalBarLayersV1",
    "GravityPrerequisiteDispositionV1",
    "GravityPracticalActionReconciliationV1",
    "GravitySlabDesignBasisV1",
    "GravityWorkflowRequestV1",
    "GravityWorkflowResultV1",
]

_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$"
_SHA256_PATTERN = r"^[0-9a-f]{64}$"
_Approved = Annotated[
    Literal[True], BeforeValidator(TypeAdapter(StrictBool).validate_python)
]


class _FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)


class GravityComponentKindV1(StrEnum):
    SLAB = "SLAB"
    BEAM = "BEAM"
    COLUMN = "COLUMN"
    FOOTING = "FOOTING"


class GravityPrerequisiteDispositionV1(StrEnum):
    READY = "READY"
    HOLD = "HOLD"


class GravitySlabDesignBasisV1(_FrozenModel):
    panel_id: str = Field(pattern=_ID_PATTERN)
    d_mm: StrictFloat = Field(gt=0)
    fy_nmm2: StrictFloat = Field(gt=0)
    main_bar_diameter_mm: StrictFloat = Field(gt=0)
    main_bar_spacing_mm: StrictFloat = Field(gt=0)
    distribution_bar_diameter_mm: StrictFloat = Field(gt=0)
    distribution_bar_spacing_mm: StrictFloat = Field(gt=0)
    reviewed_base_span_depth_limit: StrictFloat = Field(gt=0)
    reviewed_aggregate_modification_factor: StrictFloat = Field(gt=0)
    serviceability_limit_source_reference: str = Field(min_length=1, max_length=512)
    serviceability_limit_source_is_approved: _Approved
    qualified_serviceability_acceptance_reference: str = Field(
        min_length=1, max_length=512
    )
    qualified_serviceability_acceptance_acknowledged: _Approved
    effective_depth_source_reference: str = Field(min_length=1, max_length=512)


class GravityLongitudinalBarLayersV1(_FrozenModel):
    """Exact one-diameter bar layers, ordered from the relevant face inward."""

    diameter_mm: StrictFloat = Field(gt=0)
    bars_per_layer: tuple[StrictInt, ...] = Field(min_length=1)
    vertical_center_spacings_mm: tuple[StrictFloat, ...] = ()

    @model_validator(mode="after")
    def validate_layers(self) -> GravityLongitudinalBarLayersV1:
        if any(count < 2 for count in self.bars_per_layer):
            raise ValueError("bars_per_layer requires at least two bars per layer")
        if len(self.vertical_center_spacings_mm) != len(self.bars_per_layer) - 1:
            raise ValueError(
                "vertical_center_spacings_mm requires one value between layers"
            )
        if any(value <= 0 for value in self.vertical_center_spacings_mm):
            raise ValueError("vertical center spacings must be positive")
        return self


class GravityBeamReinforcementBasisV1(_FrozenModel):
    """Selection limits plus optional source-referenced supplied beam bars."""

    permitted_diameters_mm: tuple[StrictFloat, ...] = (12.0, 16.0, 20.0, 25.0, 32.0)
    maximum_layers: StrictInt = Field(default=2, gt=0)
    maximum_bars_per_layer: StrictInt = Field(default=8, gt=0)
    nominal_max_aggregate_size_mm: StrictFloat = Field(default=20.0, gt=0)
    effective_depth_tolerance_mm: StrictFloat = Field(default=5.0, ge=0)
    objective: Literal["min_area", "min_bar_count", "max_spacing"] = "min_area"
    selection_source_reference: str = Field(min_length=1, max_length=512)
    supplied_tension: GravityLongitudinalBarLayersV1 | None = None
    supplied_compression_or_hanger: GravityLongitudinalBarLayersV1 | None = None
    bar_type: Literal["deformed", "plain"] = "deformed"
    has_standard_bend_at_start: StrictBool = False
    has_standard_bend_at_end: StrictBool = False
    supplied_reinforcement_source_reference: str | None = Field(
        default=None, min_length=1, max_length=512
    )

    @model_validator(mode="after")
    def validate_selection_and_supply(self) -> GravityBeamReinforcementBasisV1:
        normalized = tuple(float(value) for value in self.permitted_diameters_mm)
        if not normalized or normalized != tuple(sorted(set(normalized))):
            raise ValueError(
                "permitted_diameters_mm must be unique and strictly increasing"
            )
        supplied_values = (
            self.supplied_tension,
            self.supplied_compression_or_hanger,
            self.supplied_reinforcement_source_reference,
        )
        if any(value is not None for value in supplied_values) and any(
            value is None for value in supplied_values
        ):
            raise ValueError(
                "tension bars, compression or hanger bars, and their source "
                "reference must be supplied together"
            )
        return self


class GravityAnchorageBendV1(_FrozenModel):
    """One upward 90-degree bend, with a referenced fabrication detail."""

    bend_id: str = Field(pattern=_ID_PATTERN)
    angle_degrees: Literal[90]
    internal_radius_mm: StrictFloat = Field(gt=0)
    vertical_extension_mm: StrictFloat = Field(gt=0)
    schedule_reference: str = Field(min_length=1, max_length=512, pattern=r"\S")


class GravitySupportFaceV1(_FrozenModel):
    """Coordinates on the beam axis, measured from its start node."""

    support_id: str = Field(pattern=_ID_PATTERN)
    near_face_x_mm: StrictFloat
    centre_x_mm: StrictFloat
    anchorage_type: Literal["STRAIGHT", "BEND_90"]
    bend: GravityAnchorageBendV1 | None = None


class GravityAnchorageBarV1(_FrozenModel):
    """Actual straight extent, ending at the tangent where a bend exists."""

    bar_id: str = Field(pattern=_ID_PATTERN)
    start_x_mm: StrictFloat
    end_x_mm: StrictFloat


class GravityPhysicalAnchorageV1(_FrozenModel):
    """Explicit simple-support path selection for a versioned bar schedule."""

    beam_id: str = Field(pattern=_ID_PATTERN)
    action_id: str = Field(min_length=1, max_length=256)
    input_hash: str = Field(pattern=_SHA256_PATTERN)
    reinforcement_revision: str = Field(min_length=1, max_length=512, pattern=r"\S")
    source_reference: str = Field(min_length=1, max_length=512, pattern=r"\S")
    support_type: Literal["SIMPLE_SUPPORT"]
    tension_face: Literal["BOTTOM", "TOP"]
    start: GravitySupportFaceV1 | None = None
    end: GravitySupportFaceV1 | None = None
    bars: tuple[GravityAnchorageBarV1, ...] = ()


class GravityBeamDesignBasisV1(_FrozenModel):
    beam_id: str = Field(pattern=_ID_PATTERN)
    d_mm: StrictFloat = Field(gt=0)
    fy_nmm2: StrictFloat = Field(gt=0)
    d_dash_mm: StrictFloat | None = Field(default=None, gt=0)
    asv_mm2: StrictFloat = Field(gt=0)
    pt_percent: StrictFloat | None = Field(default=None, gt=0)
    ast_mm2_for_shear: StrictFloat | None = Field(default=None, gt=0)
    cover_mm: StrictFloat | None = Field(default=None, gt=0)
    stirrup_dia_mm: StrictFloat = Field(default=8.0, gt=0)
    effective_depth_source_reference: str = Field(min_length=1, max_length=512)
    reinforcement_basis: GravityBeamReinforcementBasisV1 | None = None
    physical_anchorage: GravityPhysicalAnchorageV1 | None = Field(
        default=None, exclude_if=lambda v: v is None
    )

    @model_validator(mode="after")
    def validate_reinforcement_geometry(self) -> GravityBeamDesignBasisV1:
        if self.reinforcement_basis is not None and self.cover_mm is None:
            raise ValueError(
                "cover_mm is required when a reinforcement basis is supplied"
            )
        return self


class GravityColumnDesignBasisV1(_FrozenModel):
    column_id: str = Field(pattern=_ID_PATTERN)
    fy_nmm2: StrictFloat = Field(gt=0)
    Asc_mm2: StrictFloat = Field(gt=0)
    d_prime_mm: StrictFloat = Field(gt=0)
    end_condition: Literal[
        "FIXED_FIXED",
        "FIXED_HINGED",
        "FIXED_FIXED_SWAY",
        "FIXED_FREE",
        "HINGED_HINGED",
        "FIXED_PARTIAL",
        "HINGED_PARTIAL",
    ]
    end_condition_source_reference: str = Field(min_length=1, max_length=512)
    reinforcement_source_reference: str = Field(min_length=1, max_length=512)
    braced_acknowledged: _Approved
    axial_only_action_acknowledged: _Approved


class GravityFootingDesignBasisV1(_FrozenModel):
    """External basis needed to advance one footing handoff beyond HOLD."""

    footing_id: str = Field(pattern=_ID_PATTERN)
    complete_service_axial_load_kn: StrictFloat = Field(gt=0)
    service_load_combination_id: str = Field(min_length=1, max_length=128)
    service_load_basis: Literal["includes_footing_self_weight_and_overburden"]
    service_load_origin: Literal["provided", "verified"]
    complete_factored_axial_load_kn: StrictFloat = Field(gt=0)
    factored_load_combination_id: str = Field(min_length=1, max_length=128)
    allowable_soil_pressure_kpa: StrictFloat = Field(gt=0)
    allowable_soil_pressure_source_reference: str = Field(min_length=1, max_length=512)
    allowable_soil_pressure_origin: Literal["provided", "verified"]
    allowable_soil_pressure_is_externally_approved: _Approved
    footing_type: Literal["SQUARE", "RECTANGULAR"]
    minimum_overall_thickness_mm: StrictFloat = Field(gt=0)
    maximum_overall_thickness_mm: StrictFloat = Field(gt=0)
    thickness_increment_mm: StrictFloat = Field(gt=0)
    effective_depth_offset_l_mm: StrictFloat = Field(gt=0)
    effective_depth_offset_b_mm: StrictFloat = Field(gt=0)
    footing_concrete_fck_nmm2: StrictFloat = Field(gt=0)
    steel_fy_nmm2: StrictFloat = Field(gt=0)
    effective_supporting_area_a1_mm2: StrictFloat = Field(gt=0)
    effective_supporting_area_basis: Literal["largest_frustum_1v_2h"]
    effective_supporting_area_origin: Literal["provided", "verified"]
    effective_supporting_area_is_approved: _Approved
    dowel_count: StrictInt = Field(gt=0)
    dowel_diameter_mm: StrictFloat = Field(gt=0)
    column_longitudinal_bar_diameter_mm: StrictFloat = Field(gt=0)
    available_dowel_development_length_into_footing_mm: StrictFloat = Field(gt=0)
    available_dowel_development_length_into_column_mm: StrictFloat = Field(gt=0)
    dowel_path: FootingDowelPath | None = None
    dowel_bar_type: Literal["deformed", "plain"] = "deformed"
    nominal_cover_mm: StrictFloat | None = Field(default=None, gt=0)
    cover_exposure_basis: str | None = Field(default=None, min_length=1, max_length=512)
    cover_exposure_basis_is_approved: StrictBool = False
    nominal_max_aggregate_size_mm: StrictFloat | None = Field(default=None, gt=0)
    lower_bottom_bar_direction: Literal["L", "B"] | None = None
    upper_bottom_bar_direction: Literal["L", "B"] | None = None
    permitted_bottom_bar_diameters_mm: tuple[StrictInt, ...] = ()
    footing_bottom_bar_type: Literal["deformed", "plain"] | None = None
    bottom_bar_end_arrangement: (
        Literal["straight", "bend_90", "u_hook_180", "bend_135", "mechanical"] | None
    ) = None
    mat_grid: Literal["edge", "equal_cells"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    mat_transverse_tolerance_mm: StrictFloat | None = Field(
        default=None, ge=0, exclude_if=lambda value: value is None
    )
    bend_internal_radius_mm: StrictFloat | None = Field(default=None, gt=0)
    extension_after_bend_mm: StrictFloat | None = Field(default=None, gt=0)
    bend_geometry_source_reference: str | None = Field(
        default=None, min_length=1, max_length=512
    )
    bend_geometry_source_is_approved: StrictBool = False

    @model_validator(mode="after")
    def validate_external_basis(self) -> GravityFootingDesignBasisV1:
        if self.maximum_overall_thickness_mm < self.minimum_overall_thickness_mm:
            raise ValueError(
                "maximum_overall_thickness_mm must be at least the minimum"
            )
        if bool(self.cover_exposure_basis) != self.cover_exposure_basis_is_approved:
            raise ValueError(
                "cover exposure reference and approval must be supplied together"
            )
        detailing_values = (
            self.nominal_cover_mm,
            self.nominal_max_aggregate_size_mm,
            self.lower_bottom_bar_direction,
            self.upper_bottom_bar_direction,
            self.footing_bottom_bar_type,
        )
        if any(value is not None for value in detailing_values) and (
            any(value is None for value in detailing_values)
            or not self.permitted_bottom_bar_diameters_mm
            or not self.cover_exposure_basis_is_approved
        ):
            raise ValueError(
                "footing detailing inputs must be supplied as one complete approved set"
            )
        geometry_values = (
            self.bend_internal_radius_mm,
            self.extension_after_bend_mm,
            self.bend_geometry_source_reference,
        )
        if self.bottom_bar_end_arrangement in {None, "straight"} and (
            any(value is not None for value in geometry_values)
            or self.bend_geometry_source_is_approved
        ):
            raise ValueError(
                "straight footing anchorage must not carry a bend geometry basis"
            )
        if self.bottom_bar_end_arrangement in {"bend_90", "u_hook_180"} and (
            any(value is None for value in geometry_values)
            or not self.bend_geometry_source_is_approved
        ):
            raise ValueError(
                "supported bent footing anchorage requires a complete approved geometry basis"
            )
        return self


class GravityWorkflowRequestV1(_FrozenModel):
    schema_version: Literal["gravity-workflow-request/v1"] = (
        "gravity-workflow-request/v1"
    )
    workflow_version: Literal["building-gravity-workflow/v1"] = (
        "building-gravity-workflow/v1"
    )
    formula_version: Literal["gravity-load-path/v1"] = "gravity-load-path/v1"
    model_hash: str = Field(pattern=_SHA256_PATTERN)
    load_model_hash: str = Field(pattern=_SHA256_PATTERN)
    building: BuildingModelV1
    loads: LoadModelV1
    slab_design_bases: tuple[GravitySlabDesignBasisV1, ...] = ()
    beam_design_bases: tuple[GravityBeamDesignBasisV1, ...] = ()
    column_design_bases: tuple[GravityColumnDesignBasisV1, ...] = ()
    footing_design_bases: tuple[GravityFootingDesignBasisV1, ...] = ()

    @model_validator(mode="after")
    def validate_identity_and_component_ids(self) -> GravityWorkflowRequestV1:
        if self.model_hash != self.building.accepted_model_hash:
            raise ValueError("model_hash must match building.accepted_model_hash")
        if self.load_model_hash != self.loads.load_model_hash:
            raise ValueError("load_model_hash must match loads.load_model_hash")
        if self.loads.model_hash != self.model_hash:
            raise ValueError("loads.model_hash must match the accepted building")

        expected = {
            "slab": {item.id for item in self.building.panels},
            "beam": {
                item.id for item in self.building.members if item.kind.value == "BEAM"
            },
            "column": {
                item.id for item in self.building.members if item.kind.value == "COLUMN"
            },
            "footing": {item.id for item in self.building.footing_destinations},
        }
        supplied = {
            "slab": [item.panel_id for item in self.slab_design_bases],
            "beam": [item.beam_id for item in self.beam_design_bases],
            "column": [item.column_id for item in self.column_design_bases],
            "footing": [item.footing_id for item in self.footing_design_bases],
        }
        for kind, ids in supplied.items():
            if len(ids) != len(set(ids)):
                raise ValueError(f"duplicate {kind} design basis")
            unknown = set(ids) - expected[kind]
            if unknown:
                raise ValueError(f"unknown {kind} design basis IDs: {sorted(unknown)}")

        nodes = {item.id: item for item in self.building.nodes}
        beams = {
            item.id: item for item in self.building.members if item.kind.value == "BEAM"
        }
        panel_ids = {item.id for item in self.building.panels}
        for action in self.loads.practical_actions:
            if action.kind is GravityPracticalActionKindV1.SLAB_AREA:
                if action.destination_id not in panel_ids:
                    raise ValueError(
                        f"SLAB_AREA action {action.id} requires a known panel destination"
                    )
                continue
            beam = beams.get(action.destination_id)
            if beam is None:
                raise ValueError(
                    f"{action.kind.value} action {action.id} requires a known beam destination"
                )
            if action.kind is GravityPracticalActionKindV1.BEAM_POINT:
                span_mm = _member_length_mm(beam, nodes)
                if (
                    action.point_position_mm is None
                    or action.point_position_mm > span_mm
                ):
                    raise ValueError(
                        f"BEAM_POINT action {action.id} position must lie within "
                        f"destination span [0, {span_mm}] mm"
                    )
        return self

    def design_basis_snapshot(self) -> dict[str, dict[str, dict[str, Any]]]:
        """Return supplied design bases grouped by kind and component ID."""
        return {
            "SLAB": {
                item.panel_id: item.model_dump(mode="json")
                for item in self.slab_design_bases
            },
            "BEAM": {
                item.beam_id: item.model_dump(
                    mode="json",
                    exclude=(
                        {"physical_anchorage"}
                        if item.physical_anchorage is None
                        else set()
                    ),
                )
                for item in self.beam_design_bases
            },
            "COLUMN": {
                item.column_id: item.model_dump(mode="json")
                for item in self.column_design_bases
            },
            "FOOTING": {
                item.footing_id: item.model_dump(mode="json")
                for item in self.footing_design_bases
            },
        }

    @property
    def design_basis_hash(self) -> str:
        """Bind supplied design inputs and their references independently of actions."""
        return _canonical_hash({"design_bases": self.design_basis_snapshot()})


class GravityComponentApplicabilityV1(_FrozenModel):
    component_id: str = Field(pattern=_ID_PATTERN)
    kind: GravityComponentKindV1
    canonical_function: str = Field(min_length=1, max_length=256)
    supported_case_id: str = Field(min_length=1, max_length=256)
    required_generated_inputs: tuple[str, ...]
    required_supplied_inputs: tuple[str, ...]
    disposition: GravityPrerequisiteDispositionV1
    hold_reasons: tuple[str, ...] = ()


class ComponentApplicabilityMatrixV1(_FrozenModel):
    schema_version: Literal["component-applicability-matrix/v1"] = (
        "component-applicability-matrix/v1"
    )
    entries: tuple[GravityComponentApplicabilityV1, ...]


class GravityPracticalActionReconciliationV1(_FrozenModel):
    """Exact source-to-destination accounting for one supplied practical action."""

    action_id: str = Field(pattern=_ID_PATTERN)
    kind: GravityPracticalActionKindV1
    source_category: ExcludedGravityActionV1
    case_id: GravityLoadCaseV1
    source_identity: str = Field(min_length=1, max_length=256)
    source_ref_id: str = Field(pattern=_ID_PATTERN)
    destination_id: str = Field(pattern=_ID_PATTERN)
    supplied_magnitude: float = Field(gt=0)
    units: GravityPracticalActionUnitsV1
    point_position_mm: float | None = Field(default=None, ge=0)
    assignment_basis: str = Field(min_length=1, max_length=512)
    source_entry_id: str = Field(min_length=1, max_length=256)
    destination_entry_ids: tuple[str, ...] = Field(min_length=1)
    source_total_kn: float = Field(gt=0)
    destination_total_kn: float = Field(gt=0)
    residual_kn: float
    tolerance_kn: float = Field(gt=0)
    reconciled: bool


class GravityMemberActionV1(_FrozenModel):
    action_id: str = Field(min_length=1, max_length=256)
    component_id: str = Field(pattern=_ID_PATTERN)
    kind: GravityComponentKindV1
    combination_id: Literal["SERVICE_DL_LL", "ULS_1_5_DL_LL"]
    state: Literal["SERVICE", "FACTORED"]
    area_load_kn_m2: float | None = Field(default=None, ge=0)
    line_load_kn_m: float | None = Field(default=None, ge=0)
    moment_knm: float | None = Field(default=None, ge=0)
    shear_kn: float | None = Field(default=None, ge=0)
    axial_kn: float | None = Field(default=None, ge=0)
    source_entry_ids: tuple[str, ...]
    sign_convention: str = Field(min_length=1, max_length=256)

    @model_validator(mode="after")
    def validate_action_shape(self) -> GravityMemberActionV1:
        present = {
            "area": self.area_load_kn_m2 is not None,
            "line": self.line_load_kn_m is not None,
            "moment": self.moment_knm is not None,
            "shear": self.shear_kn is not None,
            "axial": self.axial_kn is not None,
        }
        expected = {
            GravityComponentKindV1.SLAB: {"area"},
            GravityComponentKindV1.BEAM: {"line", "moment", "shear"},
            GravityComponentKindV1.COLUMN: {"axial"},
            GravityComponentKindV1.FOOTING: {"axial"},
        }[self.kind]
        if {name for name, exists in present.items() if exists} != expected:
            raise ValueError(f"{self.kind.value} action fields do not match V1")
        return self


class GravityComponentResultV1(_FrozenModel):
    component_id: str = Field(pattern=_ID_PATTERN)
    kind: GravityComponentKindV1
    canonical_function: str = Field(min_length=1, max_length=256)
    action_ids: tuple[str, ...]
    result_envelope: dict[str, Any]
    result: dict[str, Any] | None = None


class GravityWorkflowResultV1(_FrozenModel):
    schema_version: Literal["gravity-workflow-result/v1"] = "gravity-workflow-result/v1"
    workflow_version: Literal["building-gravity-workflow/v1"] = (
        "building-gravity-workflow/v1"
    )
    formula_version: Literal["gravity-load-path/v1"] = "gravity-load-path/v1"
    model_hash: str = Field(pattern=_SHA256_PATTERN)
    load_model_hash: str = Field(pattern=_SHA256_PATTERN)
    ledger_hash: str = Field(pattern=_SHA256_PATTERN)
    design_basis_hash: str | None = Field(default=None, pattern=_SHA256_PATTERN)
    applicability: ComponentApplicabilityMatrixV1
    practical_action_reconciliation: tuple[
        GravityPracticalActionReconciliationV1, ...
    ] = ()
    actions: tuple[GravityMemberActionV1, ...]
    components: tuple[GravityComponentResultV1, ...]
    result_envelope: dict[str, Any]
    limitations: tuple[str, ...]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def workflow_result_hash(self) -> str:
        # The established calculation hash remains independent of basis provenance.
        return _canonical_hash(
            self.model_dump(
                mode="json", exclude={"workflow_result_hash", "design_basis_hash"}
            )
        )
