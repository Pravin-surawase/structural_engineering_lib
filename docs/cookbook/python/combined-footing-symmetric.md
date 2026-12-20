---
owner: Main Agent
status: active
last_updated: 2026-12-20
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Combined Footing Symmetric

Journey: `is456.combined-footing.symmetric/v1`
Request: `symmetric-combined-footing-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import combined_footing

request_json = r"""{
    "actions": {
        "allowable_gross_bearing_pressure_kn_per_m2": 150.0,
        "bearing_and_settlement_approved": true,
        "column_moments_present": false,
        "distributed_carrier_cancellation_approved": true,
        "factored_axial_load_each_kn": 1350.0,
        "factored_uniform_carrier_kn_per_m2": 37.5,
        "horizontal_actions_present": false,
        "load_combination_approved": true,
        "pressure_uniformity_approved": true,
        "service_axial_load_each_kn": 900.0,
        "service_uniform_carrier_kn_per_m2": 25.0,
        "uplift_or_load_reversal_present": false
    },
    "evidence_review": {
        "detailing_basis_reference": "COMBINED-F0-DETAILING",
        "qualified_review_required": true,
        "transfer_basis_reference": "COMBINED-F0-TRANSFER"
    },
    "geometry_topology": {
        "analysis_method": "conventional_rigid",
        "column_count": 2,
        "column_side_mm": 500.0,
        "columns_centered_across_width": true,
        "columns_identical": true,
        "columns_square": true,
        "constant_depth": true,
        "effective_depth_mm": 750.0,
        "footing_length_mm": 6000.0,
        "footing_width_mm": 2500.0,
        "foundation_on_soil": true,
        "left_column_center_x_mm": 1000.0,
        "openings_present": false,
        "overall_depth_mm": 850.0,
        "pedestals_present": false,
        "pressure_model": "uniform",
        "right_column_center_x_mm": 5000.0,
        "rigid_footing_verified": true
    },
    "identity_source": {
        "bearing_settlement_basis_reference": "COMBINED-F0-BEARING",
        "cancellation_basis_reference": "COMBINED-F0-CANCELLATION",
        "geometry_basis_reference": "COMBINED-F0-GEOMETRY",
        "identity": {
            "case_id": "COMBINED-F0",
            "family_id": "combined_footing",
            "member_id": "COMBINED-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        },
        "load_basis_reference": "COMBINED-F0-LOAD",
        "material_basis_reference": "COMBINED-F0-MATERIAL",
        "rigidity_basis_reference": "COMBINED-F0-RIGIDITY"
    },
    "materials_reinforcement": {
        "aggregate_size_mm": 20.0,
        "available_bottom_longitudinal_anchorage_each_end_mm": 800.0,
        "available_dowel_development_into_column_mm": 800.0,
        "available_dowel_development_into_footing_mm": 800.0,
        "available_top_longitudinal_anchorage_each_end_mm": 800.0,
        "available_transverse_anchorage_each_edge_mm": 800.0,
        "bottom_longitudinal_diameter_mm": 16,
        "bottom_longitudinal_spacing_mm": 190.0,
        "column_concrete_grade_nmm2": 30,
        "column_longitudinal_bar_diameter_mm": 20,
        "dowel_count_each": 4,
        "dowel_diameter_mm": 20,
        "effective_depth_basis_approved": true,
        "effective_supporting_area_approved": true,
        "effective_supporting_area_basis": "largest_frustum_1v_2h",
        "effective_supporting_area_each_mm2": 250000.0,
        "footing_concrete_grade_nmm2": 30,
        "nominal_cover_mm": 50.0,
        "reinforcement_schedule_approved": true,
        "steel_grade_nmm2": 500,
        "straight_uncoated_deformed_bars": true,
        "top_longitudinal_diameter_mm": 16,
        "top_longitudinal_spacing_mm": 190.0,
        "transverse_diameter_mm": 12,
        "transverse_spacing_mm": 110.0,
        "uncoated_deformed_bars": true,
        "uncoated_deformed_dowels": true
    }
}"""
request = combined_footing.load_json(request_json)
payload = request.model_dump(mode="json")
result = combined_footing.design(request)

print(result.intake_status)
print(result.calculation_status)
print(result.engineering_status)  # expected: FAIL
print(json.dumps(result.to_dict(), allow_nan=False, sort_keys=True))
```

`PASS`, `FAIL`, and `HOLD` are engineering/review outcomes for valid intake.
They are not interchangeable with `InputContractError`.

The JSON loader accepts text or UTF-8 bytes (including a byte-order mark),
rejects duplicate fields and non-finite numbers, and preserves field issue
paths. For a saved request, use
`combined_footing.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `combined_footing.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['actions']['column_moments_present'] = True

try:
    combined_footing.load(invalid_payload)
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
failed = combined_footing.design(combined_footing.load(bearing_payload))
assert failed.intake_status.value == "VALID"
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.qualified_review_required
```

## Check supplied rows in source

Recompute earlier requests with the corrected source. Published 0.33.0
predates CF1. The original example checks periodic steel at the approved
common depth. It fails the full-stress straight anchorage check. Only
700 mm fit beyond the outer column face after cover, below 725 mm
required. The 800 mm declaration cannot increase that length.

For uniform straight rows at cover, set the outer bottom direction. Each
pitch is a maximum. The two bottom rows touch at crossings. The example
below retains the original anchorage failure after resolving the rows.

```python
placed = json.loads(request_json)
placed["materials_reinforcement"]["bottom_outer_layer"] = "longitudinal"
pad = combined_footing.measure(combined_footing.load(placed))
strength = pad.result.calculation.strength
strip = strength.transverse_flexure
assert strength.placement.bottom_outer_layer == "longitudinal"
assert strip.layout_width_mm == 6000 and strip.design_width_mm == 1000
assert strip.supplied_flexure.strain_passed
assert not strength.bottom_longitudinal_flexure.anchorage_is_safe
assert pad.result.engineering_status.value == "FAIL" and pad.cost is None
```

For a different drawing supply all three counts and their effective
depths from the compression face instead. Do not combine these inputs.
A periodic result without counts has no measured steel or price.
[Compare CF1 and F2](../../getting-started/python-quickstart.md#measure-a-footing-and-compare-depths).

A failed strain check withholds usable resistance. Read the overall
decision and the separate pressure, shear, punching and transfer checks.
The [CF1 comparison](../../verification/footing-system-reference-replay.md#cf1)
explains conditional depths, signed regions and the 168 earlier requests.
HTTP callers put the same six fields in `footing.reinforcement`.

## Python API

Typed request groups are exported from `structural_lib.design.is456.combined_footing` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.combined_footing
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

`combined_footing.input` takes five required keyword-only groups. Each group accepts
the typed model or a mapping. Use `load` or `load_json` to read the complete
request, including the optional `schema_version`. Review flags with a
single allowed value still require explicit caller input. The current model
schema supplies the types, unit labels, allowed values and defaults below.
The calculation owner also checks compatibility among those fields.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'symmetric-combined-footing-input/v1'` | `'symmetric-combined-footing-input/v1'` |
| `identity_source.identity.family_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.case_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.member_id` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.story` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.source_reference` | string (minimum length 1, maximum length 240) or `None` | `None` |
| `identity_source.geometry_basis_reference` | string (minimum length 1) | Required |
| `identity_source.rigidity_basis_reference` | string (minimum length 1) | Required |
| `identity_source.load_basis_reference` | string (minimum length 1) | Required |
| `identity_source.bearing_settlement_basis_reference` | string (minimum length 1) | Required |
| `identity_source.cancellation_basis_reference` | string (minimum length 1) | Required |
| `identity_source.material_basis_reference` | string (minimum length 1) | Required |
| `geometry_topology.footing_length_mm` | number (> 0), mm | Required |
| `geometry_topology.footing_width_mm` | number (> 0), mm | Required |
| `geometry_topology.overall_depth_mm` | number (≥ 150), mm | Required |
| `geometry_topology.effective_depth_mm` | number (> 0), mm | Required |
| `geometry_topology.column_side_mm` | number (> 0), mm | Required |
| `geometry_topology.left_column_center_x_mm` | number (> 0), mm | Required |
| `geometry_topology.right_column_center_x_mm` | number (> 0), mm | Required |
| `geometry_topology.column_count` | `2`, dimensionless | Required |
| `geometry_topology.columns_identical` | `True` | Required |
| `geometry_topology.columns_square` | `True` | Required |
| `geometry_topology.columns_centered_across_width` | `True` | Required |
| `geometry_topology.foundation_on_soil` | `True` | Required |
| `geometry_topology.constant_depth` | `True` | Required |
| `geometry_topology.openings_present` | `False` | Required |
| `geometry_topology.pedestals_present` | `False` | Required |
| `geometry_topology.analysis_method` | `'conventional_rigid'` | Required |
| `geometry_topology.pressure_model` | `'uniform'` | Required |
| `geometry_topology.rigid_footing_verified` | `True` | Required |
| `actions.service_axial_load_each_kn` | number (> 0), kN | Required |
| `actions.factored_axial_load_each_kn` | number (> 0), kN | Required |
| `actions.service_uniform_carrier_kn_per_m2` | number (> 0), kN/m2 | Required |
| `actions.factored_uniform_carrier_kn_per_m2` | number (> 0), kN/m2 | Required |
| `actions.allowable_gross_bearing_pressure_kn_per_m2` | number (> 0), kN/m2 | Required |
| `actions.load_combination_approved` | `True` | Required |
| `actions.bearing_and_settlement_approved` | `True` | Required |
| `actions.pressure_uniformity_approved` | `True` | Required |
| `actions.distributed_carrier_cancellation_approved` | `True` | Required |
| `actions.column_moments_present` | `False` | Required |
| `actions.horizontal_actions_present` | `False` | Required |
| `actions.uplift_or_load_reversal_present` | `False` | Required |
| `materials_reinforcement.footing_concrete_grade_nmm2` | `20`, `25`, `30`, `35`, `40`, N/mm2 | Required |
| `materials_reinforcement.column_concrete_grade_nmm2` | `20`, `25`, `30`, `35`, `40`, N/mm2 | Required |
| `materials_reinforcement.steel_grade_nmm2` | `415`, `500`, N/mm2 | Required |
| `materials_reinforcement.uncoated_deformed_bars` | `True` | Required |
| `materials_reinforcement.top_longitudinal_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.top_longitudinal_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.bottom_longitudinal_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.bottom_longitudinal_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.transverse_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.transverse_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.bottom_outer_layer` | `'longitudinal'`, `'transverse'` or `None` | `None` |
| `materials_reinforcement.top_longitudinal_bar_count` | integer (≥ 2), dimensionless or `None` | `None` |
| `materials_reinforcement.bottom_longitudinal_bar_count` | integer (≥ 2), dimensionless or `None` | `None` |
| `materials_reinforcement.transverse_bar_count` | integer (≥ 2), dimensionless or `None` | `None` |
| `materials_reinforcement.top_longitudinal_effective_depth_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.bottom_longitudinal_effective_depth_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.transverse_effective_depth_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.nominal_cover_mm` | number (> 0), mm | Required |
| `materials_reinforcement.aggregate_size_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_top_longitudinal_anchorage_each_end_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_bottom_longitudinal_anchorage_each_end_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_transverse_anchorage_each_edge_mm` | number (> 0), mm | Required |
| `materials_reinforcement.straight_uncoated_deformed_bars` | `True` | Required |
| `materials_reinforcement.effective_depth_basis_approved` | `True` | Required |
| `materials_reinforcement.reinforcement_schedule_approved` | `True` | Required |
| `materials_reinforcement.effective_supporting_area_each_mm2` | number (> 0), mm2 | Required |
| `materials_reinforcement.effective_supporting_area_basis` | `'largest_frustum_1v_2h'` | Required |
| `materials_reinforcement.effective_supporting_area_approved` | `True` | Required |
| `materials_reinforcement.dowel_count_each` | integer (> 0), dimensionless | Required |
| `materials_reinforcement.dowel_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.column_longitudinal_bar_diameter_mm` | `8`, `10`, `12`, `16`, `20`, `25`, `32`, `36`, mm | Required |
| `materials_reinforcement.available_dowel_development_into_footing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.available_dowel_development_into_column_mm` | number (> 0), mm | Required |
| `materials_reinforcement.uncoated_deformed_dowels` | `True` | Required |
| `evidence_review.detailing_basis_reference` | string (minimum length 1) | Required |
| `evidence_review.transfer_basis_reference` | string (minimum length 1) | Required |
| `evidence_review.qualified_review_required` | `True` | Required |

Run this block after the copy-paste recipe to rebuild the same request.

```python
rebuilt = combined_footing.input(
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
`/api/v1/design/combined-footing/symmetric` takes `case_id`, `footing`,
and `qualified_review_required=true`. Within `footing`, supply
`analysis.geometry`, `analysis.actions`, `material`, `reinforcement` and
`transfer`. Reference strings belong to the group they qualify. Use the
[complete transport fixture](../../verification/india-2-foundation-combined-acceptance-nonfrozen-replay.json).

The bearing check uses gross service pressure, including the distributed
carrier. The factored structural actions use net pressure after removing the
matching factored carrier. Use a common service-to-factored ratio for column
actions and carrier pressure. Column positions are measured from the left
edge. The two centered square columns must be identical, with equal end
projections and room for separate critical perimeters. Negative longitudinal
moment is top tension and positive moment is bottom tension. This workflow
checks both column punching perimeters and both bearing and dowel transfers.

- Maintained calculation owner: `structural_lib.services.combined_footing_api.design_symmetric_combined_footing_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.34.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
