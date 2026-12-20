---
owner: Main Agent
status: active
last_updated: 2026-12-19
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Slab One Way

Journey: `is456.slab.one-way/v1`
Request: `one-way-slab-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import slab

request_json = r"""{
    "actions": {
        "factored_area_load_kn_per_m2": 10.0
    },
    "geometry": {
        "effective_depth_mm": 125.0,
        "long_effective_span_mm": 7500.0,
        "short_effective_span_mm": 3000.0,
        "strip_width_mm": 1000.0,
        "thickness_mm": 150.0
    },
    "identity": {
        "case_id": "SLAB-OW-F0",
        "family_id": "solid_slab",
        "member_id": "SLAB-OW-F0",
        "source_reference": "LIB-PRO-013-F0",
        "story": "F0"
    },
    "materials": {
        "fck_nmm2": 20.0,
        "fy_nmm2": 415.0
    },
    "reinforcement": {
        "distribution_bar_diameter_mm": 8.0,
        "distribution_bar_spacing_mm": 250.0,
        "main_bar_diameter_mm": 10.0,
        "main_bar_spacing_mm": 250.0
    },
    "serviceability_evidence": {
        "qualified_serviceability_acceptance_acknowledged": true,
        "qualified_serviceability_acceptance_reference": "review:F0",
        "reviewed_aggregate_modification_factor": 1.2,
        "reviewed_base_span_depth_limit": 20.0,
        "serviceability_limit_source_is_approved": true,
        "serviceability_limit_source_reference": "reviewed-limit:F0"
    }
}"""
request = slab.load_one_way_json(request_json)
payload = request.model_dump(mode="json")
result = slab.design_one_way(request)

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
`slab.load_one_way_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `slab.load_one_way`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry']['effective_depth_mm'] = '125'

try:
    slab.load_one_way(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Supplied strip in source

Use a matching source build for this check. Recompute saved inputs from
older builds. The published 0.33.0 package predates the correction.

```python
from structural_lib.design.is456 import slab

for pitch in (100, 125):
    checked = slab.check_strip(
        bars=slab.ProvidedSlabBars(diameter_mm=12, spacing_mm=pitch),
        thickness_mm=150, clear_cover_mm=20,
        fck_n_per_mm2=20, fy_n_per_mm2=500,
        moment_knm_per_m=9.8,
    )
    print(pitch, checked.strain_passed, checked.resistance_knm_per_m)
```

Ø12 at 100 mm fails the tensile strain check. Its usable resistance is
`None`. At 125 mm it clears that check with 39.75 kN·m/m resistance.
This is singly reinforced bending only. Supply the actual tension layer,
measuring effective depth from the compression face. Alternatively, give
clear distance to that layer from the tension face, including any crossing
bars. A positive signed moment selects the bottom layer and a negative
moment selects the top. Check the relevant minimum steel, spacing,
support, anchorage, shear and service conditions separately.

The family result retains `supplied_flexure` on the active bar check.
The [worked comparison](../../verification/is456-slab-evidence.md#supplied-strip)
explains equilibrium, force rounding and limits.

## Python API

Typed request groups are exported from `structural_lib.design.is456.slab` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.slab
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
        - input_one_way
        - load_one_way
        - load_one_way_json
        - design_one_way

### Request groups and defaults

`slab.input_one_way` takes six required keyword-only groups as typed models
or mappings. The full mapping's optional `schema_version` defaults to
`"one-way-slab-input/v1"`.

| Group | Fields |
| --- | --- |
| `identity` | Supply nonempty `family_id` and `case_id` up to 80 characters. Optional `member_id` and `story` allow up to 80 characters, and `source_reference` allows up to 240. All three default to `None`. |
| `geometry` | Supply positive `short_effective_span_mm`, `long_effective_span_mm`, `thickness_mm`, `effective_depth_mm` and `strip_width_mm`. Use the actual effective spans and depth below the thickness. The larger span must exceed twice the smaller span. |
| `actions` | Supply positive `factored_area_load_kn_per_m2` for one already-factored UDL. |
| `materials` | Supply `fck_nmm2` from 20 to 40 and `fy_nmm2` of 250, 415 or 500. |
| `reinforcement` | Supply positive `main_bar_diameter_mm`, `main_bar_spacing_mm`, `distribution_bar_diameter_mm` and `distribution_bar_spacing_mm`. |
| `serviceability_evidence` | Supply positive `reviewed_base_span_depth_limit` and `reviewed_aggregate_modification_factor`, nonempty `serviceability_limit_source_reference` and `qualified_serviceability_acceptance_reference`, and both `serviceability_limit_source_is_approved=True` and `qualified_serviceability_acceptance_acknowledged=True`. These fields record the caller's review basis. |

Run this block after the passing recipe to build the same request from typed groups.

```python
rebuilt = slab.input_one_way(
    identity=request.identity,
    geometry=request.geometry,
    actions=request.actions,
    materials=request.materials,
    reinforcement=request.reinforcement,
    serviceability_evidence=request.serviceability_evidence,
)
assert rebuilt == request
```

## Compatibility and evidence

The scalar Python service and the HTTP routes at
`/api/v1/design/slab/one-way` and `/api/v1/design/slab/one-way/complete`
default `strip_width_mm` to 1,000 mm. The grouped Python request requires it.
The flexure-and-bars route accepts fck 20–80 N/mm². The complete workflow
includes the shear table and accepts fck 20–40 N/mm².
The completed check uses the smaller span for flexure, shear and
the reviewed span-to-depth comparison. Send HTTP quantities as finite JSON
numbers and approval choices as JSON booleans.

For the bounded direct deflection and crack checks, see the
[direct slab service guide](slab-direct-service.md).

::: structural_lib.services.slab_api
    options:
      show_root_heading: false
      show_signature_annotations: true
      members:
        - design_one_way_slab_is456
        - design_complete_one_way_slab_is456

- Maintained calculation owner: `structural_lib.services.slab_api.design_complete_one_way_slab_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.34.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
