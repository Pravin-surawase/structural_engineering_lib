---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [is456, building-gravity, field-contracts]
---

# Building Gravity V1 request fields

Source package version `0.34.0`. The tables follow the validation
schema used by the Python, CLI and HTTP requests. Values ending in `_mm`,
`_nmm2`, `_kn`, `_kn_m2`, `_kn_m3` and `_kpa` use the indicated SI units.
Counts require integers. Quantities accept finite integer or decimal numbers.
Approval flags require actual Boolean values. Use `null`, `true` and `false`
on JSON surfaces for `None`, `True` and `False` in Python.

Hash fields accept 64 lowercase hexadecimal digits. Where a field is a
model entity ID, use a leading letter or digit followed by letters, digits,
underscores, periods, colons or hyphens. The workflow also validates source
references, topology, action destinations, hash binding and component
prerequisites across fields.

[Functions, runnable examples and cross-field rules](../cookbook/python/building-gravity-v1.md)

## `GravityWorkflowRequestV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `schema_version` | `'gravity-workflow-request/v1'` | `"gravity-workflow-request/v1"` |
| `workflow_version` | `'building-gravity-workflow/v1'` | `"building-gravity-workflow/v1"` |
| `formula_version` | `'gravity-load-path/v1'` | `"gravity-load-path/v1"` |
| `model_hash` | string | Required |
| `load_model_hash` | string | Required |
| `building` | `BuildingModelV1` | Required |
| `loads` | `LoadModelV1` | Required |
| `slab_design_bases` | array of `GravitySlabDesignBasisV1` | `[]` |
| `beam_design_bases` | array of `GravityBeamDesignBasisV1` | `[]` |
| `column_design_bases` | array of `GravityColumnDesignBasisV1` | `[]` |
| `footing_design_bases` | array of `GravityFootingDesignBasisV1` | `[]` |

## `BuildingModelV1`

Exact physical-model contract for the selected one-storey V1 topology.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `schema_version` | `'building-model/v1'` | `"building-model/v1"` |
| `model_id` | string (length ≥ 1, length ≤ 128) | Required |
| `project_id` | string (length ≥ 1, length ≤ 128) | Required |
| `units` | `'mm'` | `"mm"` |
| `coordinate_system` | `CoordinateSystemV1` | `"RIGHT_HANDED_XY_HORIZONTAL_Z_UP"` |
| `raw_source_hash` | string | Required |
| `nodes` | array of `GravityNodeV1` | Required |
| `materials` | array of `GravityMaterialV1` | Required |
| `sections` | array of `GravitySectionV1` | Required |
| `panels` | array of `GravityPanelV1` | Required |
| `members` | array of `GravityMemberV1` | Required |
| `footing_destinations` | array of `GravityFootingDestinationV1` | Required |
| `source_records` | array of `BuildingSourceRecordV1` | Required |

## `BuildingSourceRecordV1`

Raw-source accounting; order is provenance, not canonical-model identity.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `source_index` | integer (≥ 0) | Required |
| `source_id` | string (length ≥ 1, length ≤ 256) | Required |
| `disposition` | `SourceDispositionV1` | Required |
| `canonical_id` | string (length ≥ 1, length ≤ 128) or `None` | `null` |
| `reason` | string (length ≥ 1, length ≤ 512) or `None` | `null` |

## `FootingDowelPath`

Same detail at every bar. The straight leg ends at the bend tangent.

Two equal rows run along L, with paired column bars on the inside.
Returns point away from the column along B. Clear cover is to the
outside of each pair. Dimensions are in mm and stress in N/mm².

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `footing_straight_mm` | number (> 0) | Required |
| `column_overlap_mm` | number (> 0) | Required |
| `column_height_mm` | number (> 0) | Required |
| `column_cover_mm` | number (> 0) | Required |
| `arrangement` | `'straight'`, `'bend_90'` | Required |
| `stress_basis` | `'full_tension'`, `'compression'` | Required |
| `review_reference` | string (length ≥ 1) or `None` | `null` |
| `compression_stress_nmm2` | number (> 0) or `None` | `null` |
| `inside_radius_mm` | number (> 0) or `None` | `null` |
| `tail_mm` | number (> 0) or `None` | `null` |
| `reviewed_min_radius_mm` | number (> 0) or `None` | `null` |
| `reviewed_min_tail_mm` | number (> 0) or `None` | `null` |
| `bend_reference` | string (length ≥ 1) or `None` | `null` |

## `GravityAnchorageBarV1`

Actual straight extent, ending at the tangent where a bend exists.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `bar_id` | string | Required |
| `start_x_mm` | number | Required |
| `end_x_mm` | number | Required |

## `GravityAnchorageBendV1`

One upward 90-degree bend, with a referenced fabrication detail.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `bend_id` | string | Required |
| `angle_degrees` | `90` | Required |
| `internal_radius_mm` | number (> 0) | Required |
| `vertical_extension_mm` | number (> 0) | Required |
| `schedule_reference` | string (length ≥ 1, length ≤ 512, contains non-whitespace) | Required |

## `GravityApprovedExclusionV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `category` | `ExcludedGravityActionV1` | Required |
| `reason` | string (length ≥ 1, length ≤ 512) | Required |
| `source_ref_id` | string (length ≥ 1, length ≤ 128) | Required |

## `GravityBeamDesignBasisV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `beam_id` | string | Required |
| `d_mm` | number (> 0) | Required |
| `fy_nmm2` | number (> 0) | Required |
| `d_dash_mm` | number (> 0) or `None` | `null` |
| `asv_mm2` | number (> 0) | Required |
| `pt_percent` | number (> 0) or `None` | `null` |
| `ast_mm2_for_shear` | number (> 0) or `None` | `null` |
| `cover_mm` | number (> 0) or `None` | `null` |
| `stirrup_dia_mm` | number (> 0) | `8.0` |
| `effective_depth_source_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `reinforcement_basis` | `GravityBeamReinforcementBasisV1` or `None` | `null` |
| `physical_anchorage` | `GravityPhysicalAnchorageV1` or `None` | `null` |

## `GravityBeamReinforcementBasisV1`

Selection limits plus optional source-referenced supplied beam bars.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `permitted_diameters_mm` | array of number | `[12.0, 16.0, 20.0, 25.0, 32.0]` |
| `maximum_layers` | integer (> 0) | `2` |
| `maximum_bars_per_layer` | integer (> 0) | `8` |
| `nominal_max_aggregate_size_mm` | number (> 0) | `20.0` |
| `effective_depth_tolerance_mm` | number (≥ 0) | `5.0` |
| `objective` | `'min_area'`, `'min_bar_count'`, `'max_spacing'` | `"min_area"` |
| `selection_source_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `supplied_tension` | `GravityLongitudinalBarLayersV1` or `None` | `null` |
| `supplied_compression_or_hanger` | `GravityLongitudinalBarLayersV1` or `None` | `null` |
| `bar_type` | `'deformed'`, `'plain'` | `"deformed"` |
| `has_standard_bend_at_start` | boolean | `false` |
| `has_standard_bend_at_end` | boolean | `false` |
| `supplied_reinforcement_source_reference` | string (length ≥ 1, length ≤ 512) or `None` | `null` |

## `GravityColumnDesignBasisV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `column_id` | string | Required |
| `fy_nmm2` | number (> 0) | Required |
| `Asc_mm2` | number (> 0) | Required |
| `d_prime_mm` | number (> 0) | Required |
| `end_condition` | `'FIXED_FIXED'`, `'FIXED_HINGED'`, `'FIXED_FIXED_SWAY'`, `'FIXED_FREE'`, `'HINGED_HINGED'`, `'FIXED_PARTIAL'`, `'HINGED_PARTIAL'` | Required |
| `end_condition_source_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `reinforcement_source_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `braced_acknowledged` | `True` | Required |
| `axial_only_action_acknowledged` | `True` | Required |

## `GravityCombinationFactorV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `case_id` | `GravityLoadCaseV1` | Required |
| `factor` | number (> 0) | Required |

## `GravityCombinationV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | `'SERVICE_DL_LL'`, `'ULS_1_5_DL_LL'` | Required |
| `state` | `GravityLoadStateV1` | Required |
| `factors` | array of `GravityCombinationFactorV1` (at least 2 entries, at most 2 entries) | Required |
| `source_ref_id` | string (length ≥ 1, length ≤ 128) | Required |

## `GravityFootingDesignBasisV1`

External basis needed to advance one footing handoff beyond HOLD.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `footing_id` | string | Required |
| `complete_service_axial_load_kn` | number (> 0) | Required |
| `service_load_combination_id` | string (length ≥ 1, length ≤ 128) | Required |
| `service_load_basis` | `'includes_footing_self_weight_and_overburden'` | Required |
| `service_load_origin` | `'provided'`, `'verified'` | Required |
| `complete_factored_axial_load_kn` | number (> 0) | Required |
| `factored_load_combination_id` | string (length ≥ 1, length ≤ 128) | Required |
| `allowable_soil_pressure_kpa` | number (> 0) | Required |
| `allowable_soil_pressure_source_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `allowable_soil_pressure_origin` | `'provided'`, `'verified'` | Required |
| `allowable_soil_pressure_is_externally_approved` | `True` | Required |
| `footing_type` | `'SQUARE'`, `'RECTANGULAR'` | Required |
| `minimum_overall_thickness_mm` | number (> 0) | Required |
| `maximum_overall_thickness_mm` | number (> 0) | Required |
| `thickness_increment_mm` | number (> 0) | Required |
| `effective_depth_offset_l_mm` | number (> 0) | Required |
| `effective_depth_offset_b_mm` | number (> 0) | Required |
| `footing_concrete_fck_nmm2` | number (> 0) | Required |
| `steel_fy_nmm2` | number (> 0) | Required |
| `effective_supporting_area_a1_mm2` | number (> 0) | Required |
| `effective_supporting_area_basis` | `'largest_frustum_1v_2h'` | Required |
| `effective_supporting_area_origin` | `'provided'`, `'verified'` | Required |
| `effective_supporting_area_is_approved` | `True` | Required |
| `dowel_count` | integer (> 0) | Required |
| `dowel_diameter_mm` | number (> 0) | Required |
| `column_longitudinal_bar_diameter_mm` | number (> 0) | Required |
| `available_dowel_development_length_into_footing_mm` | number (> 0) | Required |
| `available_dowel_development_length_into_column_mm` | number (> 0) | Required |
| `dowel_path` | `FootingDowelPath` or `None` | `null` |
| `dowel_bar_type` | `'deformed'`, `'plain'` | `"deformed"` |
| `nominal_cover_mm` | number (> 0) or `None` | `null` |
| `cover_exposure_basis` | string (length ≥ 1, length ≤ 512) or `None` | `null` |
| `cover_exposure_basis_is_approved` | boolean | `false` |
| `nominal_max_aggregate_size_mm` | number (> 0) or `None` | `null` |
| `lower_bottom_bar_direction` | `'L'`, `'B'` or `None` | `null` |
| `upper_bottom_bar_direction` | `'L'`, `'B'` or `None` | `null` |
| `permitted_bottom_bar_diameters_mm` | array of integer | `[]` |
| `footing_bottom_bar_type` | `'deformed'`, `'plain'` or `None` | `null` |
| `bottom_bar_end_arrangement` | `'straight'`, `'bend_90'`, `'u_hook_180'`, `'bend_135'`, `'mechanical'` or `None` | `null` |
| `mat_grid` | `'edge'`, `'equal_cells'` or `None` | `null` |
| `mat_transverse_tolerance_mm` | number (≥ 0) or `None` | `null` |
| `bend_internal_radius_mm` | number (> 0) or `None` | `null` |
| `extension_after_bend_mm` | number (> 0) or `None` | `null` |
| `bend_geometry_source_reference` | string (length ≥ 1, length ≤ 512) or `None` | `null` |
| `bend_geometry_source_is_approved` | boolean | `false` |

## `GravityFootingDestinationV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `column_id` | string (length ≥ 1, length ≤ 128) | Required |
| `node_id` | string (length ≥ 1, length ≤ 128) | Required |
| `action_idealization` | `'CONCENTRIC_AXIAL_ONLY'` | `"CONCENTRIC_AXIAL_ONLY"` |
| `load_path_id` | string (length ≥ 1, length ≤ 128) | Required |

## `GravityInclusionRuleV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `category` | `GravityActionCategoryV1` | Required |
| `disposition` | `GravityInclusionDispositionV1` | Required |
| `owner` | `'GRAVITY_LOAD_LEDGER'` | `"GRAVITY_LOAD_LEDGER"` |
| `source_ref_id` | string (length ≥ 1, length ≤ 128) | Required |

## `GravityLongitudinalBarLayersV1`

Exact one-diameter bar layers, ordered from the relevant face inward.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `diameter_mm` | number (> 0) | Required |
| `bars_per_layer` | array of integer (at least 1 entries) | Required |
| `vertical_center_spacings_mm` | array of number | `[]` |

## `GravityMaterialV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `material_kind` | `'CONCRETE'` | `"CONCRETE"` |
| `unit_weight_kn_m3` | number (> 0) | Required |
| `fck_nmm2` | number (> 0) | Required |

## `GravityMemberV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `kind` | `GravityMemberKindV1` | Required |
| `start_node_id` | string (length ≥ 1, length ≤ 128) | Required |
| `end_node_id` | string (length ≥ 1, length ≤ 128) | Required |
| `section_id` | string (length ≥ 1, length ≤ 128) | Required |
| `support_idealization` | `GravitySupportIdealizationV1` | Required |
| `load_path_id` | string (length ≥ 1, length ≤ 128) | Required |
| `render_id` | string (length ≥ 1, length ≤ 128) | Required |

## `GravityNodeV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `x_mm` | number | Required |
| `y_mm` | number | Required |
| `z_mm` | number | Required |

## `GravityPanelV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `corner_node_ids` | array of string (at least 4 entries, at most 4 entries) | Required |
| `section_id` | string (length ≥ 1, length ≤ 128) | Required |
| `span_direction` | `'Y'` | `"Y"` |
| `supporting_beam_ids` | array of string (at least 2 entries, at most 2 entries) | Required |
| `load_path_id` | string (length ≥ 1, length ≤ 128) | Required |
| `render_id` | string (length ≥ 1, length ≤ 128) | Required |

## `GravityPhysicalAnchorageV1`

Explicit simple-support path selection for a versioned bar schedule.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `beam_id` | string | Required |
| `action_id` | string (length ≥ 1, length ≤ 256) | Required |
| `input_hash` | string | Required |
| `reinforcement_revision` | string (length ≥ 1, length ≤ 512, contains non-whitespace) | Required |
| `source_reference` | string (length ≥ 1, length ≤ 512, contains non-whitespace) | Required |
| `support_type` | `'SIMPLE_SUPPORT'` | Required |
| `tension_face` | `'BOTTOM'`, `'TOP'` | Required |
| `start` | `GravitySupportFaceV1` or `None` | `null` |
| `end` | `GravitySupportFaceV1` or `None` | `null` |
| `bars` | array of `GravityAnchorageBarV1` | `[]` |

## `GravityPracticalActionV1`

One explicit action assigned by the caller to a supported destination.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `kind` | `GravityPracticalActionKindV1` | Required |
| `source_category` | `ExcludedGravityActionV1` | Required |
| `case_id` | `GravityLoadCaseV1` | Required |
| `source_identity` | string (length ≥ 1, length ≤ 256) | Required |
| `source_ref_id` | string (length ≥ 1, length ≤ 128) | Required |
| `destination_id` | string (length ≥ 1, length ≤ 128) | Required |
| `magnitude` | number (> 0) | Required |
| `units` | `GravityPracticalActionUnitsV1` | Required |
| `point_position_mm` | number (≥ 0) or `None` | `null` |
| `assignment_basis` | string (length ≥ 1, length ≤ 512) | Required |
| `assignment` | `'CALLER_ASSIGNED_NO_DISTRIBUTION_INFERENCE'` | `"CALLER_ASSIGNED_NO_DISTRIBUTION_INFERENCE"` |

## `GravitySectionV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `kind` | `GravitySectionKindV1` | Required |
| `material_id` | string (length ≥ 1, length ≤ 128) | Required |
| `width_mm` | number (> 0) or `None` | `null` |
| `depth_mm` | number (> 0) or `None` | `null` |
| `thickness_mm` | number (> 0) or `None` | `null` |

## `GravitySlabDesignBasisV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `panel_id` | string | Required |
| `d_mm` | number (> 0) | Required |
| `fy_nmm2` | number (> 0) | Required |
| `main_bar_diameter_mm` | number (> 0) | Required |
| `main_bar_spacing_mm` | number (> 0) | Required |
| `distribution_bar_diameter_mm` | number (> 0) | Required |
| `distribution_bar_spacing_mm` | number (> 0) | Required |
| `reviewed_base_span_depth_limit` | number (> 0) | Required |
| `reviewed_aggregate_modification_factor` | number (> 0) | Required |
| `serviceability_limit_source_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `serviceability_limit_source_is_approved` | `True` | Required |
| `qualified_serviceability_acceptance_reference` | string (length ≥ 1, length ≤ 512) | Required |
| `qualified_serviceability_acceptance_acknowledged` | `True` | Required |
| `effective_depth_source_reference` | string (length ≥ 1, length ≤ 512) | Required |

## `GravitySourceReferenceV1`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `id` | string (length ≥ 1, length ≤ 128) | Required |
| `title` | string (length ≥ 1, length ≤ 256) | Required |
| `reference` | string (length ≥ 1, length ≤ 512) | Required |
| `source_hash` | string | Required |

## `GravitySupportFaceV1`

Coordinates on the beam axis, measured from its start node.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `support_id` | string | Required |
| `near_face_x_mm` | number | Required |
| `centre_x_mm` | number | Required |
| `anchorage_type` | `'STRAIGHT'`, `'BEND_90'` | Required |
| `bend` | `GravityAnchorageBendV1` or `None` | `null` |

## `LoadModelV1`

Frozen dead/live basis plus explicitly assigned practical actions.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `schema_version` | `'load-model/v1'` | `"load-model/v1"` |
| `model_hash` | string | Required |
| `raw_source_hash` | string | Required |
| `superimposed_dead_load_kn_m2` | number (≥ 0) | Required |
| `live_load_kn_m2` | number (≥ 0) | Required |
| `live_load_category` | string (length ≥ 1, length ≤ 128) | Required |
| `balance_tolerance_kn` | number (> 0, ≤ 0.001) | `1e-09` |
| `source_references` | array of `GravitySourceReferenceV1` | Required |
| `inclusion_rules` | array of `GravityInclusionRuleV1` | Required |
| `combinations` | array of `GravityCombinationV1` (at least 2 entries, at most 2 entries) | Required |
| `practical_actions` | array of `GravityPracticalActionV1` | `[]` |
| `approved_exclusions` | array of `GravityApprovedExclusionV1` | Required |

## `RectangularGravityWorkflowBuilderInputV1`

All caller-owned values needed to build the fixed rectangular V1 model.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `schema_version` | `'rectangular-gravity-builder-input/v1'` | `"rectangular-gravity-builder-input/v1"` |
| `model_id` | string (length ≥ 1, length ≤ 128) | Required |
| `project_id` | string (length ≥ 1, length ≤ 128) | Required |
| `building_raw_source_hash` | string | Required |
| `load_raw_source_hash` | string | Required |
| `span_x_mm` | number (> 0) | Required |
| `span_y_mm` | number (> 0) | Required |
| `storey_height_mm` | number (> 0) | Required |
| `slab_thickness_mm` | number (> 0) | Required |
| `beam_width_mm` | number (> 0) | Required |
| `beam_depth_mm` | number (> 0) | Required |
| `column_width_mm` | number (> 0) | Required |
| `column_depth_mm` | number (> 0) | Required |
| `concrete_unit_weight_kn_m3` | number (> 0) | Required |
| `concrete_fck_nmm2` | number (> 0) | Required |
| `superimposed_dead_load_kn_m2` | number (≥ 0) | Required |
| `live_load_kn_m2` | number (≥ 0) | Required |
| `live_load_category` | string (length ≥ 1, length ≤ 128) | Required |
| `balance_tolerance_kn` | number (> 0, ≤ 0.001) | Required |
| `load_basis_reference` | `GravitySourceReferenceV1` | Required |
| `combination_basis_reference` | `GravitySourceReferenceV1` | Required |
| `beam_support_idealization` | `GravitySupportIdealizationV1` | Required |
| `column_support_idealization` | `GravitySupportIdealizationV1` | Required |
| `inclusion_rules` | array of `GravityInclusionRuleV1` | Required |
| `combinations` | array of `GravityCombinationV1` (at least 2 entries, at most 2 entries) | Required |
| `practical_actions` | array of `GravityPracticalActionV1` | Required |
| `approved_exclusions` | array of `GravityApprovedExclusionV1` | Required |
| `slab_design_bases` | array of `GravitySlabDesignBasisV1` | Required |
| `beam_design_bases` | array of `GravityBeamDesignBasisV1` | Required |
| `column_design_bases` | array of `GravityColumnDesignBasisV1` | Required |
| `footing_design_bases` | array of `GravityFootingDesignBasisV1` | Required |

## Enumerations

| Type | Accepted values |
| --- | --- |
| `CoordinateSystemV1` | `'RIGHT_HANDED_XY_HORIZONTAL_Z_UP'` |
| `ExcludedGravityActionV1` | `'WALL'`, `'FACADE'`, `'EQUIPMENT'`, `'TANK'`, `'STAIR'`, `'ROOF_SPECIAL'`, `'LATERAL'`, `'SOIL'`, `'FOOTING_SELF_WEIGHT'`, `'OVERBURDEN'`, `'LIVE_LOAD_REDUCTION'` |
| `GravityActionCategoryV1` | `'SLAB_SELF_WEIGHT'`, `'SLAB_SUPERIMPOSED_DEAD'`, `'BEAM_SELF_WEIGHT'`, `'COLUMN_SELF_WEIGHT'`, `'LIVE_OCCUPANCY'`, `'PRACTICAL_WALL_LINE'`, `'PRACTICAL_BEAM_LINE'`, `'PRACTICAL_BEAM_POINT'`, `'PRACTICAL_SLAB_AREA'`, `'COMBINED_DEAD'` |
| `GravityInclusionDispositionV1` | `'GENERATED'`, `'SUPPLIED'` |
| `GravityLoadCaseV1` | `'DL'`, `'LL'` |
| `GravityLoadStateV1` | `'SERVICE'`, `'FACTORED'` |
| `GravityMemberKindV1` | `'BEAM'`, `'COLUMN'` |
| `GravityPracticalActionKindV1` | `'WALL_LINE'`, `'BEAM_LINE'`, `'BEAM_POINT'`, `'SLAB_AREA'` |
| `GravityPracticalActionUnitsV1` | `'kN/m'`, `'kN'`, `'kN/m2'` |
| `GravitySectionKindV1` | `'SLAB'`, `'BEAM'`, `'COLUMN'` |
| `GravitySupportIdealizationV1` | `'BEAM_SIMPLY_SUPPORTED'`, `'COLUMN_BRACED_AXIAL_ONLY'` |
| `SourceDispositionV1` | `'ACCEPTED'`, `'APPROVED_EXCLUSION'` |
