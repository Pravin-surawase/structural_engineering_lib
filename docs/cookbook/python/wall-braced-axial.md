---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Wall Braced Axial

Journey: `is456.wall.braced-axial/v1`
Request: `braced-wall-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import wall

request_json = r"""{
    "actions": {
        "action_basis_reference": "WALL-F0-ACTIONS",
        "factored_axial_load_kn": 2000.0,
        "supplied_eccentricity_mm": 0.0
    },
    "evidence_review": {
        "qualified_review_required": true,
        "reinforcement_basis_reference": "WALL-F0-REINFORCEMENT"
    },
    "geometry_topology": {
        "bracing_elements_in_two_directions": true,
        "diaphragm_transfer_confirmed": true,
        "lateral_connection_capacity_confirmed": true,
        "lateral_forces_resisted_by_bracing_system": true,
        "lateral_restraint_spacing_mm": 4000.0,
        "rotation_restraint": "restrained_both_ends",
        "unsupported_height_mm": 3000.0,
        "wall_length_mm": 4000.0,
        "wall_thickness_mm": 150.0
    },
    "identity_source": {
        "bracing_basis_reference": "WALL-F0-BRACING",
        "identity": {
            "case_id": "WALL-F0",
            "family_id": "wall",
            "member_id": "WALL-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        }
    },
    "materials_reinforcement": {
        "concrete_grade_nmm2": 20,
        "horizontal_bar_diameter_mm": 10.0,
        "horizontal_bar_spacing_mm": 250.0,
        "reinforcement_kind": "deformed_415_or_greater",
        "vertical_bar_diameter_mm": 8.0,
        "vertical_bar_spacing_mm": 250.0
    }
}"""
request = wall.load_json(request_json)
payload = request.model_dump(mode="json")
result = wall.design(request)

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
`wall.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `wall.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry_topology']['wall_thickness_mm'] = '150'

try:
    wall.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Check the benchmark and increase the axial load

The 150 mm wall in the recipe has an effective height of 2,250 mm and
a full-wall capacity of 2,736 kN. Raising only the factored load to 3,000 kN
produces a completed axial failure.

```python
from math import isclose

assert result.engineering_status.value == "PASS"
assert isclose(result.calculation.axial.total_axial_capacity_kn, 2736.0)
assert isclose(result.calculation.axial.axial_demand_kn_per_m, 500.0)
overload = json.loads(request_json)
overload["actions"]["factored_axial_load_kn"] = 3000.0
failed = wall.design(wall.load(overload))
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.axial.status.value == "FAIL"
assert failed.calculation.qualified_review_required
```

For a synthetic grid, 10 mm horizontal bars at 20 mm centres provide
ample area but leave only 10 mm between rows. Inspect both checks.

```python
tight = json.loads(request_json)
tight["materials_reinforcement"].update(
    nominal_cover_mm=25, maximum_aggregate_size_mm=20, horizontal_bar_spacing_mm=20
)
grid = wall.design(wall.load(tight)).calculation.reinforcement
assert grid.horizontal.area_status.value == "PASS"
assert grid.horizontal.clear_spacing_mm == 10
assert grid.horizontal.minimum_clear_spacing_mm == 15
assert grid.status.value == "FAIL"
```

## Python API

Typed request groups are exported from `structural_lib.design.is456.wall` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.wall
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

`wall.input` takes five required keyword-only groups. Each group accepts
the typed model or a mapping. Use `load` or `load_json` to read the complete
request, including the optional `schema_version`. Review flags with a
single allowed value still require explicit caller input. The current model
schema supplies the types, unit labels, allowed values and defaults below.
The calculation owner also checks compatibility among those fields.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'braced-wall-input/v1'` | `'braced-wall-input/v1'` |
| `identity_source.identity.family_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.case_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.member_id` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.story` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.source_reference` | string (minimum length 1, maximum length 240) or `None` | `None` |
| `identity_source.bracing_basis_reference` | string (minimum length 1) | Required |
| `geometry_topology.unsupported_height_mm` | number (> 0), mm | Required |
| `geometry_topology.lateral_restraint_spacing_mm` | number (> 0), mm | Required |
| `geometry_topology.wall_length_mm` | number (> 0), mm | Required |
| `geometry_topology.wall_thickness_mm` | number (≥ 100, ≤ 200), mm | Required |
| `geometry_topology.rotation_restraint` | `'restrained_both_ends'`, `'not_restrained_both_ends'`, `'floors_restrained_only'`, `'intersecting_walls_restrained_only'` | Required |
| `geometry_topology.bracing_elements_in_two_directions` | `True` | Required |
| `geometry_topology.lateral_forces_resisted_by_bracing_system` | `True` | Required |
| `geometry_topology.diaphragm_transfer_confirmed` | `True` | Required |
| `geometry_topology.lateral_connection_capacity_confirmed` | `True` | Required |
| `actions.factored_axial_load_kn` | number (> 0), kN | Required |
| `actions.supplied_eccentricity_mm` | number (≥ 0), mm | Required |
| `actions.action_basis_reference` | string (minimum length 1) | Required |
| `materials_reinforcement.nominal_cover_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.maximum_aggregate_size_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.vertical_steel_not_required_for_compression` | boolean or `None` | `None` |
| `materials_reinforcement.concrete_grade_nmm2` | `20`, `25`, `30`, `35`, `40`, `45`, `50`, `55`, `60`, N/mm2 | Required |
| `materials_reinforcement.vertical_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.vertical_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.horizontal_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.horizontal_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.reinforcement_kind` | `'deformed_415_or_greater'`, `'other_bars'`, `'welded_wire_fabric'` | Required |
| `evidence_review.reinforcement_basis_reference` | string (minimum length 1) | Required |
| `evidence_review.qualified_review_required` | `True` | Required |

Run this block after the copy-paste recipe to rebuild the same request.

```python
rebuilt = wall.input(
    identity_source=request.identity_source,
    geometry_topology=request.geometry_topology,
    actions=request.actions,
    materials_reinforcement=request.materials_reinforcement,
    evidence_review=request.evidence_review,
)
assert rebuilt == request
```

## Compatibility and evidence

Submit a flat request at `/api/v1/design/wall/braced-axial`. Use
`case_id` in place of the grouped identity and include the bracing, action
and reinforcement reference strings. Flat HTTP and Python callers that
relied on defaults must now provide `rotation_restraint`, `reinforcement_kind`
and all four bracing confirmations, as in the grouped request. Verify the
two-direction bracing system, lateral resistance, diaphragm transfer and
support connection capacity separately. The last check includes the static
reaction and the 2.5% vertical-load minimum. The library takes the evidence
as supplied.

Use `restrained_both_ends` for rotational restraint at both ends of both
spans. Use `floors_restrained_only` or `intersecting_walls_restrained_only`
when only that pair qualifies, or `not_restrained_both_ends` for neither.
Both lateral support systems must exist. Each qualifying pair earns a 0.75
factor on its own dimension. The smaller effective dimension governs and
its ratio to thickness must be at most 30. Supply total factored vertical
compression in kN and actual resultant eccentricity magnitude in mm, strictly
inside the section. The minimum eccentricity is 5% of thickness.

Use one ordinary grid with the two perpendicular bar layers touching. Supply
`nominal_cover_mm` (common to both faces) and `maximum_aggregate_size_mm`
together. Omitting both retains the minimum geometric screen, with project
cover and aggregate results unknown. `grid_status` describes the section
envelope. Use `reinforcement.status` for both rows, clear gaps, pitch, area
and enclosure. Reduced ratios for deformed bars and welded wire fabric require
diameters up to 16 mm. Above 1% vertical steel the enclosure screen fails
unless the caller verifies `vertical_steel_not_required_for_compression=True`.
No steel credit enters axial resistance. Exposure, tolerances, global load
path, shear, applied moments, openings, two grids and seismic detailing
require separate checks.

The HTTP route accepts finite JSON numbers and exact booleans. Valid
inadequacy returns HTTP 200 with `data.status="FAIL"`. Unsupported geometry,
unconfirmed prerequisites or invalid fields return HTTP 422.

See the [worked independent comparisons](../../verification/wall-staircase-reference-replay.md#braced-wall).

- Maintained calculation owner: `structural_lib.services.wall_api.design_braced_wall_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.34.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
