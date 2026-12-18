---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [etabs, floor-review, field-contracts]
---

# ETABS floor review input fields

Source package version `0.33.0`. Use `_SnapshotPacket` for the
`etabs-snapshot` manifest and `_PairedPacket` for `etabs-paired`. The names
identify nested validation schemas in this reference. The manifest file uses
JSON. Optional values show their exact JSON defaults.

Every digest is a 64-character lowercase hexadecimal SHA-256. Artifact file
paths are relative to the manifest directory. A supplied `worksheet` is the
exact sheet name for a literal XLSX projection. Check capture IDs, model
identity, analysis revision and section/stiffness/connectivity revision
against the same-run export. Coordinate vectors and required stations are in
mm in the manifest. The vector entries in `e1`, `e2` and `e3` are
dimensionless. The native table headers and units row determine the source
units. The local floor manifest for paired engineering review uses the metric
22.7.0 profile. The direct paired intake also supports the 21.0.0 profile
described in its guide.

The `ETABSArchivedTableInputV1` and `DesignDefaults` tables also cover the
direct snapshot builder arguments. Pass the archive inputs only when you
want to attach exported ancillary evidence. The Python builder defaults its
archive and exclusion sequences to empty tuples. The JSON snapshot manifest
requires that the caller explicitly list its approved exclusions.

[Run the floor profiles](../guides/review-one-floor.md) ·
[Build and verify a snapshot](../guides/etabs-exported-snapshot-v1.md) ·
[Use the paired force intake](../cookbook/python/etabs-paired-forces.md)

## `_SnapshotPacket`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `review_story` | string (length ≥ 1, length ≤ 120) | Required |
| `current_basis` | `EtabsRunBasisV1` | Required |
| `schema_version` | `'floor-etabs-snapshot-packet/v1'` | Required |
| `geometry` | `_CapturedFile` | Required |
| `forces` | `_CapturedFile` | Required |
| `model_definition` | `_CapturedFile` | Required |
| `project_export_identity` | `ETABSProjectExportIdentityV1` | Required |
| `units` | `ETABSExportUnitsV1` | Required |
| `local_axis_mapping` | `ETABSLocalAxisMappingV1` | Required |
| `result_identity` | `ETABSResultIdentityV1` | Required |
| `defaults` | `_SnapshotDefaults` | Required |
| `beam_request_basis` | `ETABSBeamRequestBasisV1` | Required |
| `approved_exclusions` | array of `ETABSApprovedExclusionV1` | Required |

## `ETABSApprovedExclusionV1`

Exact approval for excluding one non-calculation source row.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `artifact_role` | `'geometry'`, `'forces'` | Required |
| `source_row_number` | integer (≥ 2) | Required |
| `reason_code` | `'NON_BEAM_FRAME'` | Required |
| `reason` | string (length ≥ 1) | Required |
| `approval_reference` | string (length ≥ 1) | Required |

## `ETABSBeamRequestBasisV1`

Caller-owned detailing basis needed to derive effective depth.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `stirrup_diameter_mm` | number (> 0) | Required |
| `tension_bar_diameter_mm` | number (> 0) | Required |

## `ETABSExportUnitsV1`

Exact units active for the selected ETABS table exports.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `coordinate_length` | string | Required |
| `station_length` | string | Required |
| `force` | string | Required |
| `moment` | string | Required |
| `section_dimension` | string | Required |
| `material_stress` | string | Required |

## `ETABSLocalAxisMappingV1`

Explicit mapping from selected ETABS local components to beam actions.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `moment_source_component` | string (length ≥ 1) | Required |
| `moment_destination` | string (length ≥ 1) | Required |
| `shear_source_component` | string (length ≥ 1) | Required |
| `shear_destination` | string (length ≥ 1) | Required |
| `extrema_operation` | string (length ≥ 1) | Required |
| `mapping_reference` | string (length ≥ 1) | Required |

## `ETABSProjectExportIdentityV1`

Immutable project, EDB, and export-session identity.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `project_id` | string (length ≥ 1, length ≤ 200) | Required |
| `export_id` | string (length ≥ 1, length ≤ 200) | Required |
| `source_edb_name` | string (length ≥ 1, length ≤ 255) | Required |
| `source_edb_sha256` | string | Required |
| `exported_at_utc` | string | Required |
| `etabs_version` | string (length ≥ 1, length ≤ 100) | Required |

## `ETABSResultIdentityV1`

Selected load case, combination, or source envelope identity.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `kind` | `'LOAD_CASE'`, `'LOAD_COMBINATION'`, `'SOURCE_ENVELOPE'` | Required |
| `name` | string (length ≥ 1, length ≤ 200) | Required |
| `source_table_name` | string (length ≥ 1, length ≤ 300) | Required |
| `envelope_basis` | `'INDEPENDENT_ABSOLUTE_EXTREMA_WITH_CONCURRENT_VALUES'`, `'SOURCE_PRECOMPUTED_EXTREMA'` | Required |
| `selection_reference` | string (length ≥ 1) | Required |

## `EtabsRunBasisV1`

Identity of one analysis of a specific model and stiffness revision.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `model_id` | string (length ≥ 1, length ≤ 120) | Required |
| `model_sha256` | string | Required |
| `analysis_revision` | string (length ≥ 1, length ≤ 120) | Required |
| `section_stiffness_connectivity_revision` | string (length ≥ 1, length ≤ 120) | Required |

## `_CapturedFile`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `file` | string (length ≥ 1, length ≤ 500) | Required |
| `sha256` | string | Required |
| `capture_id` | string (length ≥ 1, length ≤ 120) | Required |
| `basis` | `EtabsRunBasisV1` | Required |
| `worksheet` | string (length ≥ 1, length ≤ 120) or `None` | `null` |

## `_SnapshotDefaults`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `fck_mpa` | number | Required |
| `fy_mpa` | number | Required |
| `cover_mm` | number | Required |
| `min_bar_dia_mm` | integer | Required |
| `max_bar_dia_mm` | integer | Required |
| `stirrup_dia_mm` | integer | Required |

## `_PairedPacket`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `review_story` | string (length ≥ 1, length ≤ 120) | Required |
| `current_basis` | `EtabsRunBasisV1` | Required |
| `schema_version` | `'floor-etabs-paired-packet/v1'` | Required |
| `etabs_release` | string (length ≥ 1, length ≤ 120) | Required |
| `beam_table` | `_CapturedFile` | Required |
| `column_table` | `_CapturedFile` | Required |
| `units` | `_PairedUnits` | Required |
| `members` | array of `_PairedMember` | Required |
| `combinations` | array of `_Combination` | Required |

## `BeamSectionBarV1`

Actual bar with a face-local layer numbered outward to inward.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `bar_id` | string (length ≥ 1, length ≤ 120) | Required |
| `face` | `'top'`, `'bottom'` | Required |
| `diameter_mm` | number (≥ 8, ≤ 40) | Required |
| `x_from_left_mm` | number (> 0) | Required |
| `y_from_top_mm` | number (> 0) | Required |
| `layer` | integer (≥ 1, ≤ 4) | `1` |

## `_Combination`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `combination_id` | string (length ≥ 1, length ≤ 120) | Required |
| `source_type` | string (length ≥ 1, length ≤ 120) | Required |
| `design_use` | `'ultimate'`, `'service'`, `'sustained_service'` | Required |

## `_PairedMember`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `member_kind` | `'beam'`, `'column'` | Required |
| `story` | string (length ≥ 1, length ≤ 120) | Required |
| `label` | string (length ≥ 1, length ≤ 120) | Required |
| `object_id` | string (length ≥ 1, length ≤ 120) | Required |
| `analysis_element_id` | string (length ≥ 1, length ≤ 120) | Required |
| `i_mm` | array of number (at least 3 entries, at most 3 entries) | Required |
| `j_mm` | array of number (at least 3 entries, at most 3 entries) | Required |
| `axis_id` | string (length ≥ 1, length ≤ 120) | Required |
| `e1` | array of number (at least 3 entries, at most 3 entries) | Required |
| `e2` | array of number (at least 3 entries, at most 3 entries) | Required |
| `e3` | array of number (at least 3 entries, at most 3 entries) | Required |
| `required_stations_mm` | array of number | Required |
| `required_combination_ids` | array of string (length ≥ 1, length ≤ 120) | Required |
| `section` | `_Section` or `None` | `null` |

## `_PairedUnits`

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `force` | `'N'`, `'kN'` | Required |
| `moment` | `'N-mm'`, `'N-m'`, `'kN-mm'`, `'kN-m'` | Required |
| `station` | `'mm'`, `'m'` | Required |

## `_Section`

Caller-verified rectangular section and two-leg links at every declared station.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `analysis_revision` | string (length ≥ 1, length ≤ 120) | Required |
| `reinforcement_revision` | string (length ≥ 1, length ≤ 120) | Required |
| `source_reference` | string (length ≥ 1, length ≤ 500) | Required |
| `width_mm` | number | Required |
| `depth_mm` | number | Required |
| `fck_nmm2` | number | Required |
| `fy_nmm2` | `415`, `500` | Required |
| `clear_cover_mm` | number | Required |
| `aggregate_size_mm` | number | Required |
| `link_diameter_mm` | number | Required |
| `link_spacing_mm` | number | Required |
| `link_fy_nmm2` | `250`, `415`, `500` | Required |
| `bars` | array of `BeamSectionBarV1` | Required |

## `ETABSArchivedTableInputV1`

One additional exported table retained as hash-bound evidence.

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `path` | string | Required |
| `table_name` | string (length ≥ 1, length ≤ 300) | Required |
| `export_format` | `'CSV'`, `'XML'`, `'EXCEL'` | Required |

## `DesignDefaults`

Default design parameters for batch processing.

These defaults are applied when individual beams don't specify
their own section properties.

Attributes:
    fck_mpa: Default concrete strength in MPa
    fy_mpa: Default steel yield strength in MPa
    cover_mm: Default clear cover in mm
    min_bar_dia_mm: Minimum bar diameter in mm
    max_bar_dia_mm: Maximum bar diameter in mm
    stirrup_dia_mm: Default stirrup diameter in mm

| Field | Accepted values | If omitted (JSON) |
| --- | --- | --- |
| `fck_mpa` | number (> 0, ≤ 100) | `25.0` |
| `fy_mpa` | number (> 0, ≤ 700) | `500.0` |
| `cover_mm` | number (> 0, ≤ 100) | `40.0` |
| `min_bar_dia_mm` | integer (≥ 8, ≤ 40) | `12` |
| `max_bar_dia_mm` | integer (≥ 12, ≤ 50) | `32` |
| `stirrup_dia_mm` | integer (≥ 6, ≤ 16) | `8` |
