---
owner: Main Agent
status: active
last_updated: 2026-12-19
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Slab Continuous One Way

Journey: `is456.slab.continuous-one-way/v1`
Request: `continuous-one-way-slab-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Rerun affected 0.31.0 results

Rerun continuous one-way slab checks from 0.31.0 that used a strip width
other than 1,000 mm. Rerun any saved result whose submitted width you cannot
confirm. This applies to built-in and supplied coefficients through Python or
HTTP. Prioritize accepted results from narrower strips, where 0.31.0 could
understate steel demand and report a false `PASS`.

Use a build that includes the 0.31.1 correction. Resubmit the original loads,
geometry, strip width, reinforcement and reviewed inputs. Review the new
engineering verdict and the moment, required steel and shear values per metre.
Refresh reports or exports that used the old results. The line load along the
physical strip still scales with its width. Capacity-exceeded diagnostics give
moments for that physical strip in kN·m.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import slab

request_json = r"""{
    "actions": {
        "factored_dead_and_fixed_imposed_load_kn_per_m2": 7.5,
        "factored_nonfixed_imposed_load_kn_per_m2": 2.5,
        "negative_location": "next_to_end_support_negative",
        "positive_location": "end_span_positive",
        "redistribution_applied": false,
        "shear_location": "end_support",
        "substantially_uniform_load_acknowledged": true
    },
    "geometry": {
        "effective_depth_mm": 130.0,
        "long_effective_span_mm": 7500.0,
        "maximum_span_variation_percent": 0.0,
        "number_of_spans": 3,
        "short_effective_span_mm": 3000.0,
        "strip_width_mm": 1000.0,
        "thickness_mm": 160.0,
        "uniform_cross_section_acknowledged": true
    },
    "identity": {
        "case_id": "SLAB-C-F0",
        "family_id": "solid_slab",
        "member_id": "SLAB-C-F0",
        "source_reference": "LIB-PRO-013-F0",
        "story": "F0"
    },
    "materials": {
        "fck_nmm2": 20.0,
        "fy_nmm2": 415.0
    },
    "reinforcement": {
        "distribution_bar_diameter_mm": 8.0,
        "distribution_bar_spacing_mm": 200.0,
        "negative_bar_diameter_mm": 10.0,
        "negative_bar_spacing_mm": 150.0,
        "positive_bar_diameter_mm": 10.0,
        "positive_bar_spacing_mm": 150.0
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
request = slab.load_continuous_one_way_json(request_json)
payload = request.model_dump(mode="json")
result = slab.design_continuous_one_way(request)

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
`slab.load_continuous_one_way_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `slab.load_continuous_one_way`.

## Corrected strip-width example

Run this block after the passing recipe above, using source that includes the
0.31.1 correction. The modified loads, section and positive bars produce a
steel shortfall.

```python
challenge = json.loads(request_json)
challenge["geometry"].update(
    thickness_mm=140.0,
    effective_depth_mm=115.0,
)
challenge["actions"].update(
    factored_dead_and_fixed_imposed_load_kn_per_m2=10.5,
    factored_nonfixed_imposed_load_kn_per_m2=3.75,
)
challenge["reinforcement"].update(
    positive_bar_diameter_mm=8.0,
    positive_bar_spacing_mm=295.0,
)
challenge["serviceability_evidence"].update(
    reviewed_base_span_depth_limit=23.0,
    reviewed_aggregate_modification_factor=1.18,
)

for width_mm in (500, 1000, 2000):
    challenge["geometry"]["strip_width_mm"] = width_mm
    request = slab.load_continuous_one_way_json(json.dumps(challenge))
    checked = slab.design_continuous_one_way(request)
    steel = checked.calculation.positive_reinforcement
    print(
        f"{width_mm} mm: {checked.engineering_status.value}, "
        f"{steel.governing_required_mm2_per_m:.3f} required, "
        f"{steel.provided_mm2_per_m:.3f} provided (mm²/m)"
    )
```

The corrected calculation prints the following output.

```text
500 mm: FAIL, 285.921 required, 170.391 provided (mm²/m)
1000 mm: FAIL, 285.921 required, 170.391 provided (mm²/m)
2000 mm: FAIL, 285.921 required, 170.391 provided (mm²/m)
```

At every width the positive moment is 11.25 kN·m/m, the negative moment
magnitude is 13.20 kN·m/m and the end shear is 17.6625 kN/m.
Use the 1,000 mm recipe above as the passing control. A completed `FAIL`
means the input was evaluated and a check failed. See the
[frozen slab cases](../../verification/library-0311-s1-continuous-slab.json).

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['actions']['redistribution_applied'] = True

try:
    slab.load_continuous_one_way(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Flexural capacity failure

This example increases the fixed load in the passing case above and uses a
500 mm strip. The support governs at 45 kN·m for that physical strip.

```python
failed_payload = json.loads(request_json)
failed_payload["geometry"]["strip_width_mm"] = 500.0
failed_payload["actions"]["factored_dead_and_fixed_imposed_load_kn_per_m2"] = 100.0
failed_payload["actions"]["factored_nonfixed_imposed_load_kn_per_m2"] = 0.0
failed = slab.design_continuous_one_way(slab.load_continuous_one_way(failed_payload))
assert failed.intake_status.value == "VALID"
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
capacity = failed.to_dict()["calculation"]
assert abs(capacity["factored_moment_knm"] - 45.0) < 1e-10
assert capacity["limiting_moment_knm"] < capacity["factored_moment_knm"]
assert capacity["governing_region"] == "continuous_negative_support"
```

## Supplied reinforcement in source

Recompute older requests. Inspect `supplied_flexure` on each active moment
region for the actual tensile strain and usable resistance. Use the matching
face and directional depth. Nominal distribution and zero-moment checks
remain separate. See the [single-strip example](slab-one-way.md#supplied-strip-in-source)
and [numerical evidence](../../verification/is456-slab-evidence.md#supplied-strip).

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
        - input_continuous_one_way
        - load_continuous_one_way
        - load_continuous_one_way_json
        - design_continuous_one_way

### Request groups and defaults

`slab.input_continuous_one_way` takes six required keyword-only groups as typed models
or mappings. The full mapping's optional `schema_version` defaults to
`"continuous-one-way-slab-input/v1"`.

| Group | Fields |
| --- | --- |
| `identity` | Supply nonempty `family_id` and `case_id` up to 80 characters. Optional `member_id` and `story` allow up to 80 characters, and `source_reference` allows up to 240. All three default to `None`. |
| `geometry` | Supply positive `short_effective_span_mm`, `long_effective_span_mm`, `thickness_mm`, `effective_depth_mm` and `strip_width_mm`. Use the actual effective spans and depth below the thickness. The larger span must exceed twice the smaller span. Supply integer `number_of_spans` at least 3, `maximum_span_variation_percent` from 0 through 15, and `uniform_cross_section_acknowledged=True`. |
| `actions` | Supply nonnegative `factored_dead_and_fixed_imposed_load_kn_per_m2` and `factored_nonfixed_imposed_load_kn_per_m2` with a positive sum. Choose `positive_location` from `end_span_positive`, `interior_span_positive`; `negative_location` from `next_to_end_support_negative`, `other_interior_support_negative`; and `shear_location` from `end_support`, `next_to_end_support_outer`, `next_to_end_support_inner`, `other_interior_support`. Supply `substantially_uniform_load_acknowledged=True` and `redistribution_applied=False`. |
| `materials` | Supply `fck_nmm2` from 20 to 40 and `fy_nmm2` of 250, 415 or 500. |
| `reinforcement` | Supply positive `positive_bar_diameter_mm`, `positive_bar_spacing_mm`, `negative_bar_diameter_mm`, `negative_bar_spacing_mm`, `distribution_bar_diameter_mm` and `distribution_bar_spacing_mm`. |
| `serviceability_evidence` | Supply positive `reviewed_base_span_depth_limit` and `reviewed_aggregate_modification_factor`, nonempty `serviceability_limit_source_reference` and `qualified_serviceability_acceptance_reference`, and both `serviceability_limit_source_is_approved=True` and `qualified_serviceability_acceptance_acknowledged=True`. These fields record the caller's review basis. |

Run this block after the passing recipe to build the same request from typed groups.

```python
rebuilt = slab.input_continuous_one_way(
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

The scalar Python and HTTP services use the smaller
effective span consistently for actions and the reviewed span-to-depth ratio.
They default `strip_width_mm` to 1,000 mm. HTTP routes
`/api/v1/design/slab/one-way/continuous` and
`/api/v1/design/slab/one-way/continuous/builtin` accept finite JSON numbers and
explicit JSON booleans for approval and domain choices. A capacity failure on
either route returns HTTP 200 with a structured failure in `data`. Invalid
inputs return HTTP 422. The existing scalar Python compatibility functions
raise `ContinuousSlabCapacityExceededError` and expose the diagnostic as
`error.result`.

::: structural_lib.services.slab_api
    options:
      show_root_heading: false
      show_signature_annotations: true
      members:
        - design_continuous_one_way_slab_is456
        - design_continuous_one_way_slab_builtin_is456

- Maintained calculation owner: `structural_lib.services.slab_api.design_continuous_one_way_slab_builtin_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: normalized data + wrapper parity + generated regression
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.33.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
