---
owner: Main Agent
status: active
last_updated: 2026-08-28
doc_type: reference
complexity: advanced
tags: [canonical-api, field-contracts, lib-pro-012-r0]
---

# Family Facade Contracts

This file is generated from the live 13-journey registry and strict request
models. It covers 641 advertised request-field leaves. The full JSON
schemas and per-field decisions are in `api-classification.json`.

## Exact signatures and schema identities

| Journey | Constructor | Operation | Fields | Schema SHA-256 |
|---|---|---|---:|---|
| `is456.beam.design/v1` | `input(*, member_id: 'str', story: 'str', case_id: 'str', span_mm: 'float \| None', b_mm: 'float', D_mm: 'float', fck_nmm2: 'float', fy_nmm2: 'float', fy_transverse_nmm2: 'float \| None' = None, mu_knm: 'float', vu_kn: 'float', d_dash_mm: 'float', asv_mm2: 'float', d_mm: 'float \| None' = None, effective_depth_basis: 'EffectiveDepthBasisRequestV1 \| CentroidCoverDepthRequestV1 \| None' = None, tu_knm: 'float' = 0.0, primary_tension_face: "Literal['TOP', 'BOTTOM'] \| None" = None, pt_percent: 'float \| None' = None, ast_mm2_for_shear: 'float \| None' = None, detailing: 'BeamDetailingOptionsV1 \| None' = None, serviceability: 'BeamServiceabilityV1 \| BeamServiceabilityChecksV1 \| None' = None, source_provenance: 'str \| None' = None) -> 'BeamDesignInputV1'`<br>`load(value: 'Mapping[str, object] \| BeamDesignInputV1') -> 'BeamDesignInputV1'`<br>`load_json(value: 'str \| bytes') -> 'BeamDesignInputV1'` | `design(request: 'BeamDesignInputV1') -> 'BeamDesignResultV1'` | `30` | `c7400d39dd46e106f5e969f3b763183fd812bc00faf250d58d74c6a86a9b829d` |
| `is456.torsion.design/v1` | `input(*, identity: 'FamilyIdentityV1 \| Mapping[str, object]', geometry: 'TorsionGeometryV1 \| Mapping[str, object]', actions: 'TorsionActionsV1 \| Mapping[str, object]', materials: 'TorsionMaterialsV1 \| Mapping[str, object]', reinforcement: 'TorsionReinforcementV1 \| Mapping[str, object]') -> 'TorsionDesignInputV1'`<br>`load(value: 'Mapping[str, object] \| TorsionDesignInputV1') -> 'TorsionDesignInputV1'`<br>`load_json(value: 'str \| bytes') -> 'TorsionDesignInputV1'` | `design(request: 'TorsionDesignInputV1') -> 'CanonicalFamilyResultV1[TorsionResult]'` | `21` | `6fc17a274b7f91760a6129e336e0ff30400b318ebf802c9ed25e071baffec278` |
| `is456.column.supplied-steel-check/v1` | `input(*, identity: 'FamilyIdentityV1 \| Mapping[str, object]', geometry: 'ColumnGeometryV1 \| Mapping[str, object]', actions: 'ColumnActionsV1 \| Mapping[str, object]', materials: 'ColumnMaterialsV1 \| Mapping[str, object]', reinforcement: 'ColumnReinforcementV1 \| Mapping[str, object]') -> 'ColumnDesignInputV1'`<br>`load(value: 'Mapping[str, object] \| ColumnDesignInputV1') -> 'ColumnDesignInputV1'`<br>`load_json(value: 'str \| bytes') -> 'ColumnDesignInputV1'` | `design(request: 'ColumnDesignInputV1') -> 'CanonicalFamilyResultV1[ColumnDesignResult]'`<br>`check(request: 'ColumnDesignInputV1') -> 'CanonicalFamilyResultV1[ColumnDesignResult]'` | `23` | `b7a0c6655ccebe1348dc9ae7f211f3ff54750b1c84755ecb26b7022429b54f41` |
| `is456.slab.one-way/v1` | `input_one_way(*, identity: 'FamilyIdentityV1 \| Mapping[str, object]', geometry: 'OneWaySlabGeometryV1 \| Mapping[str, object]', actions: 'OneWaySlabActionsV1 \| Mapping[str, object]', materials: 'SlabMaterialsV1 \| Mapping[str, object]', reinforcement: 'OneWaySlabReinforcementV1 \| Mapping[str, object]', serviceability_evidence: 'SlabServiceabilityEvidenceV1 \| Mapping[str, object]') -> 'OneWaySlabInputV1'`<br>`load_one_way(value: 'Mapping[str, object] \| OneWaySlabInputV1') -> 'OneWaySlabInputV1'`<br>`load_one_way_json(value: 'str \| bytes') -> 'OneWaySlabInputV1'` | `design_one_way(request: 'OneWaySlabInputV1') -> 'CanonicalFamilyResultV1[CompleteOneWaySlabDesignResult]'` | `26` | `3c8700afb4bd8966e947ea55bbf561fb9797106493c381158c04eea0b4cfd964` |
| `is456.slab.continuous-one-way/v1` | `input_continuous_one_way(*, identity: 'FamilyIdentityV1 \| Mapping[str, object]', geometry: 'ContinuousOneWaySlabGeometryV1 \| Mapping[str, object]', actions: 'ContinuousOneWaySlabActionsV1 \| Mapping[str, object]', materials: 'SlabMaterialsV1 \| Mapping[str, object]', reinforcement: 'ContinuousOneWaySlabReinforcementV1 \| Mapping[str, object]', serviceability_evidence: 'SlabServiceabilityEvidenceV1 \| Mapping[str, object]') -> 'ContinuousOneWaySlabInputV1'`<br>`load_continuous_one_way(value: 'Mapping[str, object] \| ContinuousOneWaySlabInputV1') -> 'ContinuousOneWaySlabInputV1'`<br>`load_continuous_one_way_json(value: 'str \| bytes') -> 'ContinuousOneWaySlabInputV1'` | `design_continuous_one_way(request: 'ContinuousOneWaySlabInputV1') -> 'CanonicalFamilyResultV1[ContinuousOneWaySlabDesignResult \| SlabCapacityFailureResult]'` | `39` | `dfdb756945fb7f5fa3548e21f24ea4d4f086673a9678fd2760b7515dd9250b23` |
| `is456.slab.two-way/v1` | `input_two_way(*, identity: 'FamilyIdentityV1 \| Mapping[str, object]', geometry: 'TwoWaySlabGeometryV1 \| Mapping[str, object]', actions: 'TwoWaySlabActionsV1 \| Mapping[str, object]', materials: 'SlabMaterialsV1 \| Mapping[str, object]', reinforcement: 'TwoWaySlabReinforcementV1 \| Mapping[str, object]', serviceability_evidence: 'SlabServiceabilityEvidenceV1 \| Mapping[str, object]') -> 'TwoWaySlabInputV1'`<br>`load_two_way(value: 'Mapping[str, object] \| TwoWaySlabInputV1') -> 'TwoWaySlabInputV1'`<br>`load_two_way_json(value: 'str \| bytes') -> 'TwoWaySlabInputV1'` | `design_two_way(request: 'TwoWaySlabInputV1') -> 'CanonicalFamilyResultV1[TwoWaySlabPanelWorkflowResult]'` | `41` | `7bfce07d02dc92648a972a91744b06fac386550fd225e04120a6d52628171546` |
| `is456.wall.braced-axial/v1` | `input(*, identity_source: 'WallIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'WallGeometryTopologyV1 \| Mapping[str, object]', actions: 'WallActionsV1 \| Mapping[str, object]', materials_reinforcement: 'WallMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'WallEvidenceReviewV1 \| Mapping[str, object]') -> 'BracedWallInputV1'`<br>`load(value: 'Mapping[str, object] \| BracedWallInputV1') -> 'BracedWallInputV1'`<br>`load_json(value: 'str \| bytes') -> 'BracedWallInputV1'` | `design(request: 'BracedWallInputV1') -> 'CanonicalFamilyResultV1[BracedWallDesignResult]'` | `30` | `1b9ea108e4df9f4cd829b31a31defb1385376fce23e7b11d0bebc4f3ffd6be7b` |
| `is456.staircase.straight-flight/v1` | `input(*, identity_source: 'StairIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'StairGeometryTopologyV1 \| Mapping[str, object]', actions: 'StairActionsV1 \| Mapping[str, object]', materials_reinforcement: 'StairMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'StairEvidenceReviewV1 \| Mapping[str, object]') -> 'StaircaseInputV1'`<br>`load(value: 'Mapping[str, object] \| StaircaseInputV1') -> 'StaircaseInputV1'`<br>`load_json(value: 'str \| bytes') -> 'StaircaseInputV1'` | `design(request: 'StaircaseInputV1') -> 'CanonicalFamilyResultV1[StraightFlightStaircaseResult]'` | `58` | `0a96f195a920fcadca6d261b5f032db8c60bcb73afe8ae5042127a6d07bb374c` |
| `is456.deep-beam.simply-supported/v1` | `input(*, identity_source: 'DeepIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'DeepGeometryTopologyV1 \| Mapping[str, object]', actions: 'DeepActionsV1 \| Mapping[str, object]', materials_reinforcement: 'DeepMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'DeepEvidenceReviewV1 \| Mapping[str, object]') -> 'DeepBeamInputV1'`<br>`load(value: 'Mapping[str, object] \| DeepBeamInputV1') -> 'DeepBeamInputV1'`<br>`load_json(value: 'str \| bytes') -> 'DeepBeamInputV1'` | `design(request: 'DeepBeamInputV1') -> 'CanonicalFamilyResultV1[SimplySupportedDeepBeamDesignResult]'` | `45` | `470149fcd117f8703e407f46fd63bbd2c8fedf3c40d693d33d228a00cfe81aca` |
| `is456.flat-slab.regular-interior/v1` | `input(*, identity_source: 'FlatIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'FlatGeometryTopologyV1 \| Mapping[str, object]', actions: 'FlatActionsV1 \| Mapping[str, object]', materials_reinforcement: 'FlatMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'FlatEvidenceReviewV1 \| Mapping[str, object]') -> 'FlatSlabInputV1'`<br>`load(value: 'Mapping[str, object] \| FlatSlabInputV1') -> 'FlatSlabInputV1'`<br>`load_json(value: 'str \| bytes') -> 'FlatSlabInputV1'` | `design(request: 'FlatSlabInputV1') -> 'CanonicalFamilyResultV1[RegularInteriorFlatSlabDesignResult]'` | `74` | `7e894d8aeb851e979f82c389b7f76e360a70e3ab3a2a741117f4bee6c8283215` |
| `is456.isolated-footing.concentric/v1` | `input(*, identity_source: 'IsolatedIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'IsolatedGeometryTopologyV1 \| Mapping[str, object]', actions: 'IsolatedActionsV1 \| Mapping[str, object]', materials_reinforcement: 'IsolatedMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'IsolatedEvidenceReviewV1 \| Mapping[str, object]') -> 'IsolatedFootingInputV1'`<br>`load(value: 'Mapping[str, object] \| IsolatedFootingInputV1') -> 'IsolatedFootingInputV1'`<br>`load_json(value: 'str \| bytes') -> 'IsolatedFootingInputV1'` | `design(request: 'IsolatedFootingInputV1') -> 'CanonicalFamilyResultV1[ConcentricIsolatedFootingResult]'` | `66` | `895ad46031a164941fc46f900e4b42eb2fce85a0c551bad541e6b51534dd384b` |
| `is456.combined-footing.symmetric/v1` | `input(*, identity_source: 'CombinedIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'CombinedGeometryTopologyV1 \| Mapping[str, object]', actions: 'CombinedActionsV1 \| Mapping[str, object]', materials_reinforcement: 'CombinedMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'CombinedEvidenceReviewV1 \| Mapping[str, object]') -> 'CombinedFootingInputV1'`<br>`load(value: 'Mapping[str, object] \| CombinedFootingInputV1') -> 'CombinedFootingInputV1'`<br>`load_json(value: 'str \| bytes') -> 'CombinedFootingInputV1'` | `design(request: 'CombinedFootingInputV1') -> 'CanonicalFamilyResultV1[SymmetricCombinedFootingDesignResult]'` | `79` | `6f191f5ef3bdf58f8221d8f90d3d683252ac41ee3da284802f7096cbe9933c29` |
| `is456.strap-footing.property-line/v1` | `input(*, identity_source: 'StrapIdentitySourceV1 \| Mapping[str, object]', geometry_topology: 'StrapGeometryTopologyV1 \| Mapping[str, object]', actions: 'StrapActionsV1 \| Mapping[str, object]', materials_reinforcement: 'StrapMaterialsReinforcementV1 \| Mapping[str, object]', evidence_review: 'StrapEvidenceReviewV1 \| Mapping[str, object]') -> 'StrapFootingInputV1'`<br>`load(value: 'Mapping[str, object] \| StrapFootingInputV1') -> 'StrapFootingInputV1'`<br>`load_json(value: 'str \| bytes') -> 'StrapFootingInputV1'` | `design(request: 'StrapFootingInputV1') -> 'CanonicalFamilyResultV1[PropertyLineStrapFootingDesignResult]'` | `109` | `cd609cb9a900c08439758826932c7d83e5c05321020a10d0270e22d64fcde719` |

## Validation dimensions

Every advertised field has a decision in the generated classification. A
dimension absent from a route is recorded there as `not_applicable`, never
`UNPROVEN`. The classification also distinguishes a strict request-model
cross-field validator from an explicit delegation to the maintained owner;
generated metadata is not promoted into independent arithmetic evidence.

- `TYPE_AND_FINITE_VALUE`
- `RANGE_AND_ZERO_POLICY`
- `UNIT_AND_QUANTITY`
- `CODE_AND_MATERIAL_DOMAIN`
- `CROSS_FIELD_RELATION`
- `IDENTITY_AND_PROVENANCE`
- `ENUM_AND_TOPOLOGY`
- `COLLECTION_CARDINALITY_AND_UNIQUENESS`
- `DOWNSTREAM_CONSUMABILITY`
- `COMPATIBILITY_ALIAS_AND_MIGRATION_TARGET`

## Units

Units are read from field contracts; `dimensionless` is an explicit quantity
decision rather than a hidden conversion.

| Unit | Field contracts |
|---|---:|
| `%` | 3 |
| `N/mm2` | 29 |
| `dimensionless` | 28 |
| `kN` | 13 |
| `kN.m` | 11 |
| `kN/m` | 2 |
| `kN/m2` | 18 |
| `kPa` | 1 |
| `mm` | 232 |
| `mm2` | 4 |

## Enum and topology values

### `is456.beam.design/v1`

- `actions.primary_tension_face`: `TOP`, `BOTTOM`
- `detailing.standard`: `IS456`, `IS13920`
### `is456.torsion.design/v1`

- `schema_version`: `torsion-design-input/v1`
### `is456.column.supplied-steel-check/v1`

- `schema_version`: `column-supplied-steel-check-input/v1`
- `geometry.end_condition`: `FIXED_FIXED`, `FIXED_HINGED`, `FIXED_FIXED_SWAY`, `FIXED_FREE`, `HINGED_HINGED`, `FIXED_PARTIAL`, `HINGED_PARTIAL`
- `geometry.braced`: `False`, `True`
### `is456.slab.one-way/v1`

- `schema_version`: `one-way-slab-input/v1`
- `geometry.bar_layout.bottom_outer_direction`: `main`, `distribution`
- `materials.fy_nmm2`: `250`, `415`, `500`
- `serviceability_evidence.serviceability_limit_source_is_approved`: `True`
- `serviceability_evidence.qualified_serviceability_acceptance_acknowledged`: `True`
### `is456.slab.continuous-one-way/v1`

- `schema_version`: `continuous-one-way-slab-input/v1`
- `geometry.bar_layout.bottom_outer_direction`: `main`, `distribution`
- `geometry.bar_layout.top_outer_direction`: `main`, `distribution`
- `geometry.uniform_cross_section_acknowledged`: `True`
- `actions.positive_location`: `end_span_positive`, `interior_span_positive`
- `actions.negative_location`: `next_to_end_support_negative`, `other_interior_support_negative`
- `actions.shear_location`: `end_support`, `next_to_end_support_outer`, `next_to_end_support_inner`, `other_interior_support`
- `actions.substantially_uniform_load_acknowledged`: `True`
- `actions.redistribution_applied`: `False`
- `materials.fy_nmm2`: `250`, `415`, `500`
- `serviceability_evidence.serviceability_limit_source_is_approved`: `True`
- `serviceability_evidence.qualified_serviceability_acceptance_acknowledged`: `True`
### `is456.slab.two-way/v1`

- `schema_version`: `two-way-slab-input/v1`
- `geometry.bar_layout.bottom_outer_direction`: `x`, `y`
- `geometry.bar_layout.top_outer_direction`: `x`, `y`
- `geometry.x_min_edge`: `continuous`, `discontinuous`
- `geometry.x_max_edge`: `continuous`, `discontinuous`
- `geometry.y_min_edge`: `continuous`, `discontinuous`
- `geometry.y_max_edge`: `continuous`, `discontinuous`
- `geometry.corner_lift_condition`: `restrained`, `free_to_lift`
- `materials.fy_nmm2`: `250`, `415`, `500`
- `serviceability_evidence.serviceability_limit_source_is_approved`: `True`
- `serviceability_evidence.qualified_serviceability_acceptance_acknowledged`: `True`
### `is456.wall.braced-axial/v1`

- `schema_version`: `braced-wall-input/v1`
- `geometry_topology.rotation_restraint`: `restrained_both_ends`, `not_restrained_both_ends`, `floors_restrained_only`, `intersecting_walls_restrained_only`
- `geometry_topology.bracing_elements_in_two_directions`: `True`
- `geometry_topology.lateral_forces_resisted_by_bracing_system`: `True`
- `geometry_topology.diaphragm_transfer_confirmed`: `True`
- `geometry_topology.lateral_connection_capacity_confirmed`: `True`
- `materials_reinforcement.vertical_steel_not_required_for_compression`: `False`, `True`
- `materials_reinforcement.concrete_grade_nmm2`: `20`, `25`, `30`, `35`, `40`, `45`, `50`, `55`, `60`
- `materials_reinforcement.reinforcement_kind`: `deformed_415_or_greater`, `other_bars`, `welded_wire_fabric`
- `evidence_review.qualified_review_required`: `True`
### `is456.staircase.straight-flight/v1`

- `schema_version`: `straight-flight-staircase-input/v1`
- `geometry_topology.support_case`: `landings_span_with_flight`
- `geometry_topology.span_direction`: `longitudinal`
- `geometry_topology.landings_collinear`: `True`
- `geometry_topology.has_stringer_beams`: `False`
- `geometry_topology.is_cast_in_situ_solid`: `True`
- `materials_reinforcement.main_bars_outer`: `False`, `True`
- `materials_reinforcement.fy_nmm2`: `250`, `415`, `500`
- `materials_reinforcement.lower_landing.main_bars_outer`: `False`, `True`
- `materials_reinforcement.lower_landing.continuous_with_flight`: `False`, `True`
- `materials_reinforcement.upper_landing.main_bars_outer`: `False`, `True`
- `materials_reinforcement.upper_landing.continuous_with_flight`: `False`, `True`
- `evidence_review.qualified_review_required`: `True`
### `is456.deep-beam.simply-supported/v1`

- `schema_version`: `simply-supported-deep-beam-input/v1`
- `geometry_topology.support_type`: `simply_supported`
- `geometry_topology.solid_rectangular_section`: `True`
- `geometry_topology.openings_present`: `False`
- `geometry_topology.dapped_ends_present`: `False`
- `geometry_topology.top_loaded`: `True`
- `geometry_topology.hanging_action_required`: `False`
- `materials_reinforcement.concrete_grade_nmm2`: `20`, `25`, `30`, `35`, `40`, `45`, `50`, `55`, `60`
- `materials_reinforcement.steel_grade_nmm2`: `415`, `500`
- `materials_reinforcement.main_bars_continuous_between_supports`: `False`, `True`
- `materials_reinforcement.main_bars_bundled`: `False`
- `materials_reinforcement.main_bar_splices_present`: `False`
- `materials_reinforcement.face_grid_count`: `1`, `2`
- `evidence_review.bearing_nodal_zone_verified`: `True`
- `evidence_review.qualified_review_required`: `True`
### `is456.flat-slab.regular-interior/v1`

- `schema_version`: `regular-interior-flat-slab-input/v1`
- `geometry_topology.analysis_method`: `direct_design`
- `geometry_topology.panel_location`: `interior`
- `geometry_topology.all_spans_equal_x`: `True`
- `geometry_topology.all_spans_equal_y`: `True`
- `geometry_topology.columns_offset_from_grid`: `False`
- `geometry_topology.solid_slab`: `True`
- `geometry_topology.drop_present`: `False`
- `geometry_topology.column_head_present`: `False`
- `geometry_topology.marginal_beam_or_wall_present`: `False`
- `geometry_topology.openings_present`: `False`
- `actions.self_weight_included`: `True`
- `actions.identical_full_loading_on_represented_panels`: `True`
- `actions.patterned_loading_required`: `False`
- `actions.unbalanced_or_lateral_moment_transfer_present`: `False`
- `actions.load_combination_approved`: `True`
- `materials_reinforcement.concrete_grade_nmm2`: `20`, `25`, `30`, `35`, `40`, `45`, `50`, `55`, `60`
- `materials_reinforcement.steel_grade_nmm2`: `415`, `500`
- `materials_reinforcement.uncoated_deformed_bars`: `True`
- `materials_reinforcement.bar_layout.top_outer_direction`: `x`, `y`
- `materials_reinforcement.bar_layout.bottom_outer_direction`: `x`, `y`
- `evidence_review.straight_bars_only`: `True`
- `evidence_review.all_bottom_bars_continuous`: `True`
- `evidence_review.splices_present`: `False`
- `evidence_review.serviceability_acceptance_acknowledged`: `True`
- `evidence_review.centred_concentric_reaction`: `True`
- `evidence_review.full_critical_perimeter_available`: `True`
- `evidence_review.no_punching_reinforcement_provided`: `True`
- `evidence_review.qualified_review_required`: `True`
### `is456.isolated-footing.concentric/v1`

- `schema_version`: `concentric-isolated-footing-input/v1`
- `identity_source.service_load_basis`: `includes_footing_self_weight_and_overburden`
- `identity_source.service_load_origin`: `provided`, `assumed`, `verified`
- `identity_source.allowable_soil_pressure_origin`: `provided`, `assumed`, `verified`
- `geometry_topology.footing_type`: `ISOLATED_SQUARE`, `ISOLATED_RECTANGULAR`
- `materials_reinforcement.dowel_path.arrangement`: `straight`, `bend_90`
- `materials_reinforcement.dowel_path.stress_basis`: `full_tension`, `compression`
- `materials_reinforcement.dowel_bar_type`: `deformed`, `plain`
- `materials_reinforcement.lower_bottom_bar_direction`: `L`, `B`
- `materials_reinforcement.upper_bottom_bar_direction`: `L`, `B`
- `materials_reinforcement.footing_bottom_bar_type`: `deformed`, `plain`
- `materials_reinforcement.bottom_bar_end_arrangement`: `straight`, `bend_90`, `u_hook_180`, `bend_135`, `mechanical`
- `materials_reinforcement.mat_grid`: `edge`, `equal_cells`
- `evidence_review.allowable_soil_pressure_is_externally_approved`: `True`
- `evidence_review.effective_supporting_area_basis`: `largest_frustum_1v_2h`
- `evidence_review.effective_supporting_area_origin`: `provided`, `assumed`, `verified`
- `evidence_review.effective_supporting_area_is_approved`: `True`
- `evidence_review.cover_exposure_basis_is_approved`: `True`
- `evidence_review.bend_geometry_source_is_approved`: `False`, `True`
- `evidence_review.qualified_review_required`: `True`
### `is456.combined-footing.symmetric/v1`

- `schema_version`: `symmetric-combined-footing-input/v1`
- `geometry_topology.column_count`: `2`
- `geometry_topology.columns_identical`: `True`
- `geometry_topology.columns_square`: `True`
- `geometry_topology.columns_centered_across_width`: `True`
- `geometry_topology.foundation_on_soil`: `True`
- `geometry_topology.constant_depth`: `True`
- `geometry_topology.openings_present`: `False`
- `geometry_topology.pedestals_present`: `False`
- `geometry_topology.analysis_method`: `conventional_rigid`
- `geometry_topology.pressure_model`: `uniform`
- `geometry_topology.rigid_footing_verified`: `True`
- `actions.load_combination_approved`: `True`
- `actions.bearing_and_settlement_approved`: `True`
- `actions.pressure_uniformity_approved`: `True`
- `actions.distributed_carrier_cancellation_approved`: `True`
- `actions.column_moments_present`: `False`
- `actions.horizontal_actions_present`: `False`
- `actions.uplift_or_load_reversal_present`: `False`
- `materials_reinforcement.footing_concrete_grade_nmm2`: `20`, `25`, `30`, `35`, `40`
- `materials_reinforcement.column_concrete_grade_nmm2`: `20`, `25`, `30`, `35`, `40`
- `materials_reinforcement.steel_grade_nmm2`: `415`, `500`
- `materials_reinforcement.uncoated_deformed_bars`: `True`
- `materials_reinforcement.top_longitudinal_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.bottom_longitudinal_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.transverse_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.bottom_outer_layer`: `longitudinal`, `transverse`
- `materials_reinforcement.straight_uncoated_deformed_bars`: `True`
- `materials_reinforcement.effective_depth_basis_approved`: `True`
- `materials_reinforcement.reinforcement_schedule_approved`: `True`
- `materials_reinforcement.effective_supporting_area_basis`: `largest_frustum_1v_2h`
- `materials_reinforcement.effective_supporting_area_approved`: `True`
- `materials_reinforcement.dowel_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.column_longitudinal_bar_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.uncoated_deformed_dowels`: `True`
- `evidence_review.qualified_review_required`: `True`
### `is456.strap-footing.property-line/v1`

- `schema_version`: `property-line-strap-footing-input/v1`
- `geometry_topology.footing_count`: `2`
- `geometry_topology.column_count`: `2`
- `geometry_topology.footings_rectangular`: `True`
- `geometry_topology.footings_parallel`: `True`
- `geometry_topology.footings_constant_depth`: `True`
- `geometry_topology.columns_square`: `True`
- `geometry_topology.columns_and_strap_share_centerline`: `True`
- `geometry_topology.interior_column_centered_on_footing`: `True`
- `geometry_topology.strap_straight_and_prismatic`: `True`
- `geometry_topology.strap_centered_across_footings`: `True`
- `geometry_topology.foundation_on_soil`: `True`
- `geometry_topology.strap_soil_contact`: `False`
- `geometry_topology.openings_present`: `False`
- `geometry_topology.pedestals_present`: `False`
- `geometry_topology.analysis_method`: `rigid_equal_pressure`
- `geometry_topology.pressure_model`: `equal_uniform_net`
- `actions.load_combination_approved`: `True`
- `actions.bearing_and_settlement_approved`: `True`
- `actions.equal_uniform_pressure_approved`: `True`
- `actions.footing_carrier_basis_approved`: `True`
- `actions.strap_line_load_basis_approved`: `True`
- `actions.load_pattern_compatible`: `True`
- `actions.column_moments_present`: `False`
- `actions.horizontal_actions_present`: `False`
- `actions.uplift_or_load_reversal_present`: `False`
- `actions.independently_factored_or_patterned_actions_present`: `False`
- `materials_reinforcement.strap_concrete_grade_nmm2`: `20`, `25`, `30`, `35`, `40`
- `materials_reinforcement.steel_grade_nmm2`: `415`, `500`
- `materials_reinforcement.uncoated_deformed_bars`: `True`
- `materials_reinforcement.top_bar_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.bottom_bar_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.side_face_bar_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.stirrup_diameter_mm`: `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`
- `materials_reinforcement.vertical_closed_stirrups`: `True`
- `materials_reinforcement.straight_anchorage`: `True`
- `materials_reinforcement.bars_bundled`: `False`
- `materials_reinforcement.bars_spliced`: `False`
- `materials_reinforcement.bars_curtailed`: `False`
- `materials_reinforcement.reinforcement_schedule_approved`: `True`
- `materials_reinforcement.effective_depth_basis_approved`: `True`
- `materials_reinforcement.durability_cover_basis_approved`: `True`
- `evidence_review.exterior_footing_design_verified`: `True`
- `evidence_review.interior_footing_design_verified`: `True`
- `evidence_review.column_and_strap_transfer_verified`: `True`
- `evidence_review.footing_reinforcement_and_anchorage_verified`: `True`
- `evidence_review.supporting_areas_verified`: `True`
- `evidence_review.construction_clearances_verified`: `True`
- `evidence_review.qualified_review_required`: `True`

## Structured input issues

Invalid intake raises `InputContractError`. Each issue uses `input-issue/v1`;
transport projection uses `structural-problem/v1`.

- `INPUT_NOT_FINITE`
- `INPUT_TYPE_INVALID`
- `EXTRA_FIELD_FORBIDDEN`
- `REQUIRED_FIELD_MISSING`
- `ENUM_VALUE_INVALID`
- `INPUT_OUT_OF_RANGE`
- `IDENTITY_INVALID`
- `CROSS_FIELD_CONTRACT_INVALID`
- `SERVICEABILITY_SCOPE_HOLD`
- `INPUT_CONTRACT_INVALID`
- `INPUT_JSON_INVALID`
- `DUPLICATE_JSON_KEY`

## Result and review status

- `intake_status`: `VALID` only after strict construction.
- `calculation_status`: `COMPLETED` only after the maintained owner returns.
- `engineering_status`: `PASS`, `FAIL`, or `HOLD`; this is not intake validity.
- `review_status`: remains `QUALIFIED_REVIEW_REQUIRED` for every recipe.
- Result consumption is finite JSON through `to_dict()` and
  `structural-result-envelope/v2`.

No calculation or review status is professional approval, engineering-use
approval, construction-use approval, or Windows application acceptance. The
`v0.34.0` software-release status is tracked separately in the release ledger.
