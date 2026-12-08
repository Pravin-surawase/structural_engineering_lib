---
owner: Main Agent
status: active
last_updated: 2026-11-18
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

## Compatibility and evidence

The scalar built-in and supplied-coefficient services use the smaller of the
supplied effective spans for actions and the reviewed span-to-depth comparison.
Send loads, coefficients, dimensions and reviewed limits to the HTTP endpoints
as finite JSON numbers.

- Maintained calculation owner: `structural_lib.services.slab_api.design_continuous_one_way_slab_builtin_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: normalized data + wrapper parity + generated regression
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Use the [Current Release page](../../getting-started/release-status.md) to
check public package availability. The strip-width example above was checked
on source with the correction. Results require qualified review.
