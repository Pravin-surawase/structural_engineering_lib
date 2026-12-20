---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [is13920, joint, ductile-frame, field-contracts]
---

# IS 13920 joint and frame request fields

Source package version `0.34.0`. The tables come from the strict
request models used by `joint.load_joint` and `frame.load_frame`. A type
name in a table identifies a nested request model on this page. Numeric
units are given by the field suffix. The cross-field rules also check the
permitted geometry, action combinations, cage and source revisions.

The defaults are for Python requests. For JSON, use `null` for `None`,
`true` for `True` and `false` for `False`. A required field that accepts
`None` must be present even when its value is null. Omitting evidence
that defaults to `None` can leave the calculation held.

In development after 0.33.0 every combination requires an independent lower
column cut, the perpendicular beam reaction and any direct nodal load in kN.
State zero explicitly for a known absent contribution. A missing term or
unbalanced row blocks joint strength. Never add a member weight already
included in a cut.

[Python functions, supported profiles and runnable examples](../cookbook/python/ductile-interior-joint.md)

## `DuctileFrameRequestV1`

One regular open two-joint frame cut with explicit signed end actions.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'ductile-frame-cut/v1'` | `'ductile-frame-cut/v1'` |
| `project_id` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `applicability_reference` | string (length ≥ 1, length ≤ 500, contains non-whitespace) or `None` | `None` |
| `action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `current_action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `required_combinations` | mapping from `'X+'`, `'X-'`, `'Y+'`, `'Y-'` to array of string (length ≥ 1, length ≤ 120, contains non-whitespace) (at most 32 entries) | Required |
| `joint_geometry` | `FrameJointGeometryV1` | Required |
| `detailing` | `FrameReinforcementV1` | Required |
| `actions` | mapping from string (length ≥ 1, length ≤ 120, contains non-whitespace) to `FrameCombinationV1` (at most 128 keys) | Required |

## `DuctileExteriorJointRequestV1`

Regular exterior open-frame joint with one terminating X-minus beam.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'ductile-exterior-joint/v1'` | `'ductile-exterior-joint/v1'` |
| `topology` | `'exterior_x_minus'` | Required |
| `joint_id` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `applicability_reference` | string (length ≥ 1, length ≤ 500, contains non-whitespace) or `None` | `None` |
| `action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) or `None` | `None` |
| `cage_action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) or `None` | `None` |
| `column_width_mm` | number (> 0, ≤ 20000) | Required |
| `joint_depth_mm` | number (> 0, ≤ 750) | Required |
| `beam_width_mm` | mapping from `'X'`, `'Y'` to number (> 0, ≤ 20000) | Required |
| `column_bar_mm` | `25`, `32` | Required |
| `column_bar_edge_mm` | number (> 0, ≤ 500) | Required |
| `beam_bar_mm` | mapping from `'X'`, `'Y'` to `20`, `25`, `32` | Required |
| `beam_axes_mm` | mapping from `'X'`, `'Y'` to array of number (> 0, ≤ 20000) (at least 4 entries, at most 4 entries) | Required |
| `beam_top_z_mm` | mapping from `'X'`, `'Y'` to number (> 0, ≤ 500) | Required |
| `x_hooks` | mapping from `'TOP'`, `'BOTTOM'` to `JointHookV1` or `None` | `None` |
| `x_hook_radius_mm` | number (> 0, ≤ 500) | Required |
| `y_straight_each_side_mm` | number (> 0, ≤ 20000) | Required |
| `column_cover_mm` | number (> 0, ≤ 500) | Required |
| `column_link_mm` | `16` | Required |
| `column_link_radius_mm` | number (> 0, ≤ 500) | Required |
| `column_link_overlap_half_mm` | number (> 0, ≤ 500) | Required |
| `column_cross_tie_axis_y_mm` | number (> 0, ≤ 20000) | Required |
| `column_link_tail_mm` | number (> 0, ≤ 500) | Required |
| `column_link_ramp_run_mm` | number (> 0, ≤ 500) | Required |
| `link_group_offset_mm` | number (> 0, ≤ 500) | Required |
| `joint_hoop_centres_mm` | array of number (≥ 0, ≤ 3000) (at least 2 entries, at most 40 entries) | Required |
| `column_end_link_first_mm` | number (> 0, ≤ 500) | Required |
| `column_end_pitch_mm` | number (≥ 20, ≤ 500) | Required |
| `column_end_confinement_length_mm` | number (> 0, ≤ 20000) | Required |
| `column_clear_heights_mm` | mapping from `'upper'`, `'lower'` to number (> 0, ≤ 20000) | Required |
| `mechanism_inflection_offsets_mm` | mapping from `'upper'`, `'lower'` to number (> 0, ≤ 20000) or `None` | `None` |
| `beam_clear_spans_mm` | mapping from `'X'`, `'Y'` to mapping from `'minus'`, `'plus'` to number (> 0, ≤ 20000) | Required |
| `beam_dead_plus_live_kn_m` | mapping from `'X'`, `'Y'` to mapping from `'minus'`, `'plus'` to number (≥ 0, ≤ 2000) | Required |
| `beam_link_mm` | `10`, `12` | Required |
| `beam_pitch_mm` | number (> 0, ≤ 500) | Required |
| `beam_first_link_mm` | number (> 0, ≤ 500) | Required |
| `beam_inner_link_offset_mm` | number (> 0, ≤ 500) | Required |
| `beam_link_centre_radius_mm` | mapping from `'X'`, `'Y'` to number (> 0, ≤ 500) | Required |
| `beam_link_seat_inset_mm` | mapping from `'X'`, `'Y'` to number (> 0, ≤ 500) | Required |
| `beam_link_depth_seat_inset_mm` | mapping from `'X'`, `'Y'` to number (> 0, ≤ 500) | `{}` |
| `beam_link_hook_tail_mm` | number (> 0, ≤ 500) | Required |
| `column_fck_mpa` | `30` | Required |
| `beam_fck_mpa` | `30` | Required |
| `joint_fck_mpa` | `20`, `25`, `30`, `35`, `40`, `45`, `50` | Required |
| `longitudinal_fy_mpa` | `500` | Required |
| `link_fy_mpa` | `415` | Required |
| `longitudinal_grade` | `'Fe500D'` | Required |
| `transverse_grade` | `'Fe415D'` | Required |
| `required_beam_cover_mm` | number (≥ 20, ≤ 200) | Required |
| `required_column_cover_mm` | number (≥ 40, ≤ 200) | Required |
| `aggregate_max_mm` | number (> 0, ≤ 500) | Required |
| `axis_tolerance_mm` | number (≥ 0, ≤ 20) | Required |
| `diameter_overage_mm` | number (≥ 0, ≤ 20) | Required |
| `tie_station_tolerance_mm` | number (≥ 0, ≤ 20) | Required |
| `anchor_cut_length_tolerance_mm` | number (≥ 0, ≤ 20) | Required |
| `compaction_head_mm` | number (> 0, ≤ 500) or `None` | `None` |
| `assembly` | string (length ≥ 1, length ≤ 500, contains non-whitespace) or `None` | `None` |
| `directions` | mapping from `'X+'`, `'X-'`, `'Y+'`, `'Y-'` to array of `ExteriorJointActionRowV1` (at most 32 entries) | `{}` |

## `DuctileJointRequestV1`

IS 13920 regular non-roof joint with opposed symmetric rectangular beams.

All dimensions are mm, strengths MPa, and actions kN or kN/m unless named
otherwise. Each direction supplies the complete factored combination set
used for this specimen. The open-frame section contains no slab bars.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'ductile-interior-joint/v1'` | `'ductile-interior-joint/v1'` |
| `joint_id` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `continuity` | string (length ≥ 1, length ≤ 500, contains non-whitespace) | Required |
| `applicability_reference` | string (length ≥ 1, length ≤ 500, contains non-whitespace) or `None` | `None` |
| `action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) or `None` | `None` |
| `cage_action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) or `None` | `None` |
| `beam_width_mm` | number (> 0, ≤ 20000) | Required |
| `column_width_mm` | number (> 0, ≤ 20000) | Required |
| `joint_depth_mm` | number (> 0, ≤ 20000) | Required |
| `column_clear_heights_mm` | mapping from `'upper'`, `'lower'` to number (> 0, ≤ 20000) | Required |
| `beam_clear_spans_mm` | mapping from `'X'`, `'Y'` to mapping from `'minus'`, `'plus'` to number (> 0, ≤ 20000) | Required |
| `beam_dead_plus_live_kn_m` | mapping from `'X'`, `'Y'` to mapping from `'minus'`, `'plus'` to number (≥ 0, ≤ 2000) | Required |
| `mechanism_inflection_offsets_mm` | mapping from `'upper'`, `'lower'` to number (> 0, ≤ 20000) or `None` | `None` |
| `column_fck_mpa` | `30` | Required |
| `beam_fck_mpa` | `30` | Required |
| `joint_fck_mpa` | `20`, `25`, `30`, `35`, `40`, `45`, `50` | Required |
| `longitudinal_fy_mpa` | `500` | Required |
| `link_fy_mpa` | `415` | Required |
| `longitudinal_grade` | `'Fe500D'` | Required |
| `transverse_grade` | `'Fe415D'` | Required |
| `column_bar_mm` | `20`, `25`, `32` | Required |
| `column_bar_edge_mm` | number (> 0, ≤ 500) | Required |
| `beam_bar_mm` | `20`, `25`, `32` | Required |
| `beam_axis_across_column_mm` | array of number (> 0, ≤ 20000) (at least 4 entries, at most 4 entries) | Required |
| `beam_row_depth_from_top_mm` | mapping from `'X'`, `'Y'` to number (> 0, ≤ 500) | Required |
| `beam_uninterrupted_development_mm` | number (≥ 0, ≤ 20000) | Required |
| `beam_link_mm` | `8`, `10`, `12` | Required |
| `beam_link_centre_radius_mm` | number (> 0, ≤ 500) | Required |
| `beam_link_seat_inset_mm` | number (> 0, ≤ 500) | Required |
| `beam_link_depth_seat_inset_mm` | number (> 0, ≤ 500) or `None` | `None` |
| `beam_first_link_mm` | number (> 0, ≤ 500) | Required |
| `beam_inner_link_offset_mm` | number (> 0, ≤ 500) | Required |
| `beam_pitch_mm` | number (> 0, ≤ 500) | Required |
| `column_cover_mm` | number (> 0, ≤ 500) | Required |
| `column_link_mm` | `8`, `10`, `12`, `16` | Required |
| `column_link_centre_radius_mm` | number (> 0, ≤ 500) | Required |
| `column_hook_tail_mm` | number (> 0, ≤ 500) | Required |
| `column_hook_rise_mm` | number (> 0, ≤ 500) | Required |
| `column_hook_offset_radiused` | boolean | `False` |
| `column_hook_ramp_length_mm` | number (> 0, ≤ 500) | Required |
| `cross_tie_station_offset_mm` | number (> 0, ≤ 500) | Required |
| `joint_hoop_centres_mm` | array of number (≥ 0, ≤ 3000) (at least 2 entries, at most 40 entries) | Required |
| `column_first_end_hoop_mm` | number (> 0, ≤ 500) | Required |
| `column_end_pitch_mm` | number (≥ 20, ≤ 500) | Required |
| `column_end_confinement_length_mm` | number (> 0, ≤ 20000) | Required |
| `required_beam_cover_mm` | number (≥ 20, ≤ 200) | Required |
| `required_column_cover_mm` | number (≥ 40, ≤ 200) | Required |
| `aggregate_max_mm` | number (> 0, ≤ 500) | Required |
| `axis_tolerance_mm` | number (≥ 0, ≤ 20) | Required |
| `tie_station_tolerance_mm` | number (≥ 0, ≤ 20) | Required |
| `diameter_overage_mm` | number (≥ 0, ≤ 20) | Required |
| `compaction_head_mm` | number (> 0, ≤ 500) or `None` | `None` |
| `assembly` | string (length ≥ 1, length ≤ 500, contains non-whitespace) or `None` | `None` |
| `directions` | mapping from `'X+'`, `'X-'`, `'Y+'`, `'Y-'` to array of `JointActionRowV1` (at most 32 entries) | `{}` |

## `ExteriorJointActionRowV1`

One concurrent signed row for an exterior-joint principal plane.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `combination_id` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `upper_axial_compression_kn` | number (> 0, ≤ 10000) | Required |
| `beam_on_joint_downward_shear_kn` | mapping from `'minus'`, `'plus'` to number (≥ -10000, ≤ 10000) | Required |
| `orthogonal_downward_reaction_kn` | number (≥ -10000, ≤ 10000) or `None` | `None` |
| `direct_nodal_downward_load_kn` | number (≥ -10000, ≤ 10000) or `None` | `None` |
| `lower_axial_compression_kn` | number (> 0, ≤ 10000) or `None` | `None` |
| `analysis_column_shear_magnitude_kn` | number (≥ 0, ≤ 10000) | Required |
| `beam_axial_kn` | `0` | Required |
| `sway` | `'+'`, `'-'` | Required |

## `FrameBeamActionsV1`

Signed beam section actions, end wrenches and their UDL resultant.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `start_joint` | `'J1'`, `'J2'` or `None` | Required |
| `end_joint` | `'J1'`, `'J2'` or `None` | Required |
| `plane` | `'X'`, `'Y'` | Required |
| `clear_span_m` | number (> 0, ≤ 20) | Required |
| `nominal_dead_plus_live_kn_m` | number (≥ 0, ≤ 2000) | Required |
| `factored_udl_kn_m` | number (> 0, ≤ 2000) | Required |
| `start_face` | `FrameFaceActionV1` | Required |
| `end_face` | `FrameFaceActionV1` | Required |
| `distributed_resultant` | `FrameFaceActionV1` | Required |
| `sectional_end_moments_knm` | array of number (≥ -100000, ≤ 100000) (at least 2 entries, at most 2 entries) | Required |
| `vertical_reactions_kn` | array of number (≥ -100000, ≤ 100000) (at least 2 entries, at most 2 entries) | Required |

## `FrameColumnActionsV1`

One continuous column leg with both cut-face wrenches and body weight.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `joint` | `'J1'`, `'J2'` | Required |
| `position` | `'upper'`, `'lower'` | Required |
| `near_face` | `FrameFaceActionV1` | Required |
| `boundary_face` | `FrameFaceActionV1` | Required |
| `self_weight_resultant` | `FrameFaceActionV1` | Required |

## `FrameCombinationV1`

Concurrent actions from the stated source revision.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `action_revision` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `direction` | `'X+'`, `'X-'`, `'Y+'`, `'Y-'` | Required |
| `beams` | mapping from `'BX12'`, `'BX1W'`, `'BY1S'`, `'BY1N'`, `'BY2S'`, `'BY2N'` to `FrameBeamActionsV1` | Required |
| `columns` | mapping from `'C-J1-upper'`, `'C-J1-lower'`, `'C-J2-upper'`, `'C-J2-lower'` to `FrameColumnActionsV1` | Required |

## `FrameFaceActionV1`

One force and free couple applied to a member at a global point.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `point_m` | array of number (≥ -100000, ≤ 100000) (at least 3 entries, at most 3 entries) | Required |
| `force_kn` | array of number (≥ -100000, ≤ 100000) (at least 3 entries, at most 3 entries) | Required |
| `couple_knm` | array of number (≥ -100000, ≤ 100000) (at least 3 entries, at most 3 entries) | Required |

## `FrameJointGeometryV1`

Local geometry of the interior west and exterior east joints.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `J1` | `DuctileJointRequestV1` | Required |
| `J2` | `DuctileExteriorJointRequestV1` | Required |

## `FrameReinforcementV1`

Physical link jogs, central stations and the declared west embedment.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `center_fill_mm` | mapping from `'BX12-O'`, `'BX12-M'` to array of number (> 0, ≤ 20000) (at most 12 entries) | Required |
| `beam_closure_run_mm` | number (> 0, ≤ 300) | Required |
| `beam_closure_rise_mm` | number (> 0, ≤ 100) | Required |
| `beam_link_hook_tail_mm` | number (> 0, ≤ 20000) | Required |
| `west_clear_span_mm` | number (> 0, ≤ 20000) | Required |
| `west_development_mm` | number (> 0, ≤ 20000) | Required |
| `west_support_depth_mm` | number (> 0, ≤ 20000) | Required |
| `stock_length_mm` | number (> 0, ≤ 20000) | Required |

## `JointActionRowV1`

Concurrent elastic actions with compression and downward reaction positive.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `combination_id` | string (length ≥ 1, length ≤ 120, contains non-whitespace) | Required |
| `upper_axial_compression_kn` | number (> 0, ≤ 10000) | Required |
| `beam_on_joint_downward_shear_kn` | mapping from `'minus'`, `'plus'` to number (≥ -10000, ≤ 10000) | Required |
| `orthogonal_downward_reaction_kn` | number (≥ -10000, ≤ 10000) or `None` | `None` |
| `direct_nodal_downward_load_kn` | number (≥ -10000, ≤ 10000) or `None` | `None` |
| `lower_axial_compression_kn` | number (> 0, ≤ 10000) or `None` | `None` |
| `analysis_column_shear_magnitude_kn` | number (≥ 0, ≤ 10000) | Required |

## `JointHookV1`

90-degree hook with a vertical tail measured after the bend tangent.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `tip_x_mm` | number (> 0, ≤ 20000) | Required |
| `tail_mm` | number (> 0, ≤ 20000) | Required |
