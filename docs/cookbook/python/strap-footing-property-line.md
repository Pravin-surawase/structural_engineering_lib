---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Strap Footing Property Line

Journey: `is456.strap-footing.property-line/v1`
Request: `property-line-strap-footing-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import strap_footing

request_json = r"""{
    "actions": {
        "allowable_gross_bearing_pressure_kn_per_m2": 250.0,
        "bearing_and_settlement_approved": true,
        "column_moments_present": false,
        "equal_uniform_pressure_approved": true,
        "factored_clear_strap_line_load_kn_per_m": 18.0,
        "factored_exterior_column_load_kn": 1538.34375,
        "factored_exterior_footing_carrier_kn_per_m2": 30.0,
        "factored_interior_column_load_kn": 2612.15625,
        "factored_interior_footing_carrier_kn_per_m2": 30.0,
        "footing_carrier_basis_approved": true,
        "horizontal_actions_present": false,
        "independently_factored_or_patterned_actions_present": false,
        "load_combination_approved": true,
        "load_pattern_compatible": true,
        "service_clear_strap_line_load_kn_per_m": 12.0,
        "service_exterior_column_load_kn": 1025.5625,
        "service_exterior_footing_carrier_kn_per_m2": 20.0,
        "service_interior_column_load_kn": 1741.4375,
        "service_interior_footing_carrier_kn_per_m2": 20.0,
        "strap_line_load_basis_approved": true,
        "uplift_or_load_reversal_present": false
    },
    "evidence_review": {
        "column_and_strap_transfer_verified": true,
        "construction_clearances_verified": true,
        "construction_verification_reference": "CONSTRUCTION-01",
        "detailing_basis_reference": "STRAP-F0-DETAILING",
        "durability_basis_reference": "STRAP-F0-DURABILITY",
        "exterior_footing_design_verified": true,
        "exterior_footing_verification_reference": "EXT-FOOTING-01",
        "footing_reinforcement_and_anchorage_verified": true,
        "interior_footing_design_verified": true,
        "interior_footing_verification_reference": "INT-FOOTING-01",
        "qualified_review_required": true,
        "supporting_areas_verified": true,
        "transfer_verification_reference": "TRANSFER-01"
    },
    "geometry_topology": {
        "analysis_method": "rigid_equal_pressure",
        "column_count": 2,
        "columns_and_strap_share_centerline": true,
        "columns_square": true,
        "exterior_column_center_x_mm": 400.0,
        "exterior_column_side_mm": 500.0,
        "exterior_footing_depth_mm": 700.0,
        "exterior_footing_length_mm": 2400.0,
        "exterior_footing_width_mm": 2500.0,
        "footing_count": 2,
        "footings_constant_depth": true,
        "footings_parallel": true,
        "footings_rectangular": true,
        "foundation_on_soil": true,
        "interior_column_center_x_mm": 6400.0,
        "interior_column_centered_on_footing": true,
        "interior_column_side_mm": 500.0,
        "interior_footing_depth_mm": 700.0,
        "interior_footing_length_mm": 2500.0,
        "interior_footing_width_mm": 3200.0,
        "openings_present": false,
        "pedestals_present": false,
        "pressure_model": "equal_uniform_net",
        "strap_centered_across_footings": true,
        "strap_effective_depth_mm": 850.0,
        "strap_overall_depth_mm": 950.0,
        "strap_soil_contact": false,
        "strap_straight_and_prismatic": true,
        "strap_width_mm": 500.0
    },
    "identity_source": {
        "bearing_settlement_basis_reference": "STRAP-F0-GEOTECH",
        "footing_carrier_basis_reference": "STRAP-F0-CARRIER",
        "geometry_basis_reference": "STRAP-F0-GEOMETRY",
        "identity": {
            "case_id": "STRAP-F0",
            "family_id": "strap_footing",
            "member_id": "STRAP-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        },
        "load_basis_reference": "STRAP-F0-LOAD",
        "load_pattern_basis_reference": "STRAP-F0-PATTERN",
        "material_basis_reference": "STRAP-F0-MATERIAL",
        "rigidity_basis_reference": "STRAP-F0-RIGIDITY",
        "strap_isolation_basis_reference": "STRAP-F0-ISOLATION",
        "strap_line_load_basis_reference": "STRAP-F0-LINE-LOAD"
    },
    "materials_reinforcement": {
        "available_bottom_anchorage_exterior_mm": 1200.0,
        "available_bottom_anchorage_interior_mm": 1200.0,
        "available_top_anchorage_exterior_mm": 1200.0,
        "available_top_anchorage_interior_mm": 1200.0,
        "bars_bundled": false,
        "bars_curtailed": false,
        "bars_spliced": false,
        "bottom_bar_count": 4,
        "bottom_bar_diameter_mm": 16,
        "durability_cover_basis_approved": true,
        "effective_depth_basis_approved": true,
        "maximum_aggregate_size_mm": 20.0,
        "nominal_cover_mm": 50.0,
        "reinforcement_schedule_approved": true,
        "required_nominal_cover_mm": 50.0,
        "side_face_bar_count_each_face": 4,
        "side_face_bar_diameter_mm": 12,
        "side_face_vertical_spacing_mm": 250.0,
        "steel_grade_nmm2": 500,
        "stirrup_diameter_mm": 10,
        "stirrup_leg_count": 2,
        "stirrup_spacing_mm": 250.0,
        "straight_anchorage": true,
        "strap_concrete_grade_nmm2": 30,
        "top_bar_count": 6,
        "top_bar_diameter_mm": 25,
        "uncoated_deformed_bars": true,
        "vertical_closed_stirrups": true
    }
}"""
request = strap_footing.load_json(request_json)
payload = request.model_dump(mode="json")
result = strap_footing.design(request)

print(result.intake_status)
print(result.calculation_status)
print(result.engineering_status)  # expected: PASS
print(json.dumps(result.to_dict(), allow_nan=False, sort_keys=True))
```

`PASS`, `FAIL`, and `HOLD` are engineering/review outcomes for valid intake.
They are not interchangeable with `InputContractError`.

The JSON loader accepts text or UTF-8 bytes (including a byte-order mark),
rejects duplicate fields and non-finite numbers, and preserves field issue
paths. For a saved request, use
`strap_footing.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `strap_footing.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry_topology']['strap_soil_contact'] = True

try:
    strap_footing.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Gross bearing failure

Starting from the original example, reduce the allowable gross service bearing
pressure to 100 kN/m². The supplied geometry, loading and review basis are
otherwise identical.

```python
bearing_payload = json.loads(request_json)
bearing_payload["actions"]["allowable_gross_bearing_pressure_kn_per_m2"] = 100.0
failed = strap_footing.design(strap_footing.load(bearing_payload))
assert failed.intake_status.value == "VALID"
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.qualified_review_required
```

## Python API

Typed request groups are exported from `structural_lib.design.is456.strap_footing` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.strap_footing
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
        - input
        - load
        - load_json
        - design

### Request fields and defaults

`strap_footing.input` takes five required keyword-only groups. Each group accepts
the typed model or a mapping. Use `load` or `load_json` to read the complete
request, including the optional `schema_version`. Review flags with a
single allowed value still require explicit caller input. The current model
schema supplies the types, unit labels, allowed values and defaults below.
The calculation owner also checks compatibility among those fields.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'property-line-strap-footing-input/v1'` | `'property-line-strap-footing-input/v1'` |
| `identity_source.identity.family_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.case_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.member_id` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.story` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.source_reference` | string (minimum length 1, maximum length 240) or `None` | `None` |
| `identity_source.geometry_basis_reference` | string (minimum length 1) | Required |
| `identity_source.rigidity_basis_reference` | string (minimum length 1) | Required |
| `identity_source.strap_isolation_basis_reference` | string (minimum length 1) | Required |
| `identity_source.load_basis_reference` | string (minimum length 1) | Required |
| `identity_source.bearing_settlement_basis_reference` | string (minimum length 1) | Required |
| `identity_source.footing_carrier_basis_reference` | string (minimum length 1) | Required |
| `identity_source.strap_line_load_basis_reference` | string (minimum length 1) | Required |
| `identity_source.load_pattern_basis_reference` | string (minimum length 1) | Required |
| `identity_source.material_basis_reference` | string (minimum length 1) | Required |
| `geometry_topology.exterior_footing_length_mm` | number (> 0), mm | Required |
| `geometry_topology.exterior_footing_width_mm` | number (> 0), mm | Required |
| `geometry_topology.exterior_footing_depth_mm` | number (≥ 150), mm | Required |
| `geometry_topology.interior_footing_length_mm` | number (> 0), mm | Required |
| `geometry_topology.interior_footing_width_mm` | number (> 0), mm | Required |
| `geometry_topology.interior_footing_depth_mm` | number (≥ 150), mm | Required |
| `geometry_topology.exterior_column_side_mm` | number (> 0), mm | Required |
| `geometry_topology.interior_column_side_mm` | number (> 0), mm | Required |
| `geometry_topology.exterior_column_center_x_mm` | number (> 0), mm | Required |
| `geometry_topology.interior_column_center_x_mm` | number (> 0), mm | Required |
| `geometry_topology.strap_width_mm` | number (> 0), mm | Required |
| `geometry_topology.strap_overall_depth_mm` | number (> 0), mm | Required |
| `geometry_topology.strap_effective_depth_mm` | number (> 0), mm | Required |
| `geometry_topology.footing_count` | `2`, dimensionless | Required |
| `geometry_topology.column_count` | `2`, dimensionless | Required |
| `geometry_topology.footings_rectangular` | `True` | Required |
| `geometry_topology.footings_parallel` | `True` | Required |
| `geometry_topology.footings_constant_depth` | `True` | Required |
| `geometry_topology.columns_square` | `True` | Required |
| `geometry_topology.columns_and_strap_share_centerline` | `True` | Required |
| `geometry_topology.interior_column_centered_on_footing` | `True` | Required |
| `geometry_topology.strap_straight_and_prismatic` | `True` | Required |
| `geometry_topology.strap_centered_across_footings` | `True` | Required |
| `geometry_topology.foundation_on_soil` | `True` | Required |
| `geometry_topology.strap_soil_contact` | `False` | Required |
| `geometry_topology.openings_present` | `False` | Required |
| `geometry_topology.pedestals_present` | `False` | Required |
| `geometry_topology.analysis_method` | `'rigid_equal_pressure'` | Required |
| `geometry_topology.pressure_model` | `'equal_uniform_net'` | Required |
| `actions.service_exterior_column_load_kn` | number (> 0), kN | Required |
| `actions.service_interior_column_load_kn` | number (> 0), kN | Required |
| `actions.factored_exterior_column_load_kn` | number (> 0), kN | Required |
| `actions.factored_interior_column_load_kn` | number (> 0), kN | Required |
| `actions.service_clear_strap_line_load_kn_per_m` | number (≥ 0), kN/m | Required |
| `actions.factored_clear_strap_line_load_kn_per_m` | number (≥ 0), kN/m | Required |
| `actions.service_exterior_footing_carrier_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.service_interior_footing_carrier_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.factored_exterior_footing_carrier_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.factored_interior_footing_carrier_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.allowable_gross_bearing_pressure_kn_per_m2` | number (> 0), kN/m2 | Required |
| `actions.load_combination_approved` | `True` | Required |
| `actions.bearing_and_settlement_approved` | `True` | Required |
| `actions.equal_uniform_pressure_approved` | `True` | Required |
| `actions.footing_carrier_basis_approved` | `True` | Required |
| `actions.strap_line_load_basis_approved` | `True` | Required |
| `actions.load_pattern_compatible` | `True` | Required |
| `actions.column_moments_present` | `False` | Required |
| `actions.horizontal_actions_present` | `False` | Required |
| `actions.uplift_or_load_reversal_present` | `False` | Required |
| `actions.independently_factored_or_patterned_actions_present` | `False` | Required |
| `materials_reinforcement.strap_concrete_grade_nmm2` | `20`, `25`, `30`, `35`, `40`, N/mm2 | Required |
| `materials_reinforcement.steel_grade_nmm2` | `415`, `500`, N/mm2 | Required |
| `materials_reinforcement.uncoated_deformed_bars` | `True` | Required |
| `materials_reinforcement.top_bar_count` | integer (≥ 2), dimensionless | Required |
| `materials_reinforcement.top_bar_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.bottom_bar_count` | integer (≥ 2), dimensionless | Required |
| `materials_reinforcement.bottom_bar_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.side_face_bar_count_each_face` | integer (≥ 2), dimensionless | Required |
| `materials_reinforcement.side_face_bar_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.side_face_vertical_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.top_row_from_top_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.bottom_row_from_top_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.first_side_row_from_top_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.stirrup_leg_count` | integer (≥ 2), dimensionless | Required |
| `materials_reinforcement.stirrup_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.stirrup_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.nominal_cover_mm` | number (> 0), mm | Required |
| `materials_reinforcement.required_nominal_cover_mm` | number (> 0), mm | Required |
| `materials_reinforcement.maximum_aggregate_size_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_top_anchorage_exterior_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_top_anchorage_interior_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_bottom_anchorage_exterior_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_bottom_anchorage_interior_mm` | number (> 0), mm | Required |
| `materials_reinforcement.vertical_closed_stirrups` | `True` | Required |
| `materials_reinforcement.straight_anchorage` | `True` | Required |
| `materials_reinforcement.bars_bundled` | `False` | Required |
| `materials_reinforcement.bars_spliced` | `False` | Required |
| `materials_reinforcement.bars_curtailed` | `False` | Required |
| `materials_reinforcement.reinforcement_schedule_approved` | `True` | Required |
| `materials_reinforcement.effective_depth_basis_approved` | `True` | Required |
| `materials_reinforcement.durability_cover_basis_approved` | `True` | Required |
| `evidence_review.exterior_footing_design_verified` | `True` | Required |
| `evidence_review.interior_footing_design_verified` | `True` | Required |
| `evidence_review.column_and_strap_transfer_verified` | `True` | Required |
| `evidence_review.footing_reinforcement_and_anchorage_verified` | `True` | Required |
| `evidence_review.supporting_areas_verified` | `True` | Required |
| `evidence_review.construction_clearances_verified` | `True` | Required |
| `evidence_review.exterior_footing_verification_reference` | string (minimum length 1) | Required |
| `evidence_review.interior_footing_verification_reference` | string (minimum length 1) | Required |
| `evidence_review.transfer_verification_reference` | string (minimum length 1) | Required |
| `evidence_review.construction_verification_reference` | string (minimum length 1) | Required |
| `evidence_review.detailing_basis_reference` | string (minimum length 1) | Required |
| `evidence_review.durability_basis_reference` | string (minimum length 1) | Required |
| `evidence_review.qualified_review_required` | `True` | Required |

Run this block after the copy-paste recipe to rebuild the same request.

```python
rebuilt = strap_footing.input(
    identity_source=request.identity_source,
    geometry_topology=request.geometry_topology,
    actions=request.actions,
    materials_reinforcement=request.materials_reinforcement,
    evidence_review=request.evidence_review,
)
assert rebuilt == request
```

HTTP input uses finite JSON numbers, integer bar counts and explicit
booleans. A checked bearing failure returns HTTP 200 with `data.status="FAIL"`.
Invalid types, missing review evidence or an unsupported configuration
return HTTP 422.

See the [independent worked examples](../../verification/footing-system-reference-replay.md)
for pressure, equilibrium, strength and scope-refusal replay commands.

## Compatibility and evidence

The nested HTTP request at
`/api/v1/design/strap-footing/property-line` takes `case_id`, `footing`,
and `qualified_review_required=true`. Within `footing`, supply
`analysis.geometry`, `analysis.actions`, `analysis.approvals`, `material`
and `reinforcement`. Use the
[complete transport fixture](../../verification/india-2-foundation-strap-acceptance-nonfrozen-replay.json).

Measure x from the exterior property line. Supply compatible service and
factored actions with a common factor. The reviewed equal-uniform-net-pressure
model requires a positive calculated reaction on each pad. The service gross
bearing pressure on each pad includes its own carrier pressure. The clear-strap
actions use net pad reactions, column loads and the clear-span line load. The
strap is isolated from soil. The returned strength checks cover the clear
strap. Supply independent verification of both footing slabs, column and
strap transfers, footing reinforcement and anchorage, supporting areas and
construction clearances.

Inspect `actions.factored_clear_strap.regions` within the strength result.
Positive bending requires bottom steel and negative bending requires top
steel. Each region carries signed peaks and global x coordinates in mm.
The absolute peak is a summary. Check both face demands and the full
`shear_checks` sequence. The `shear` summary retains the limiting region,
which can differ from the largest absolute shear.

For the actual single-row section, supply all three bar-centre ordinates
in the reinforcement group. Measure `top_row_from_top_mm`,
`bottom_row_from_top_mm` and `first_side_row_from_top_mm` down from the
top surface. The side rows on both webs continue at the supplied pitch.
The approved common depth must fit both rows. Inspect `strength.placement`
and the regional shear depths. Omitting all three retains the common-depth
calculation with dimensional bounds only. No side or opposite steel is
credited in bending. Recompute saved inputs after any schedule change.
See [placement checks](../../verification/footing-system-reference-replay.md#st2--strap-row-placement).
See [signed strap regions](../../verification/footing-system-reference-replay.md#st1--both-tension-faces).

- Maintained calculation owner: `structural_lib.services.strap_footing_api.design_property_line_strap_footing_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.33.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
