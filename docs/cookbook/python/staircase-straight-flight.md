---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Staircase Straight Flight

Journey: `is456.staircase.straight-flight/v1`
Request: `straight-flight-staircase-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import staircase

request_json = r"""{
    "actions": {
        "concrete_unit_weight_kn_per_m3": 25.0,
        "flight_superimposed_service_load_kn_per_m2": 6.0,
        "lower_landing_load_share": 0.5,
        "lower_landing_superimposed_service_load_kn_per_m2": 6.0,
        "ultimate_load_factor": 1.5,
        "upper_landing_load_share": 1.0,
        "upper_landing_superimposed_service_load_kn_per_m2": 6.0
    },
    "evidence_review": {
        "qualified_review_required": true
    },
    "geometry_topology": {
        "flight_width_mm": 1500.0,
        "going_mm": 2700.0,
        "has_stringer_beams": false,
        "is_cast_in_situ_solid": true,
        "landing_thickness_mm": 200.0,
        "landings_collinear": true,
        "lower_landing_effective_length_mm": 750.0,
        "riser_mm": 160.0,
        "span_direction": "longitudinal",
        "support_case": "landings_span_with_flight",
        "tread_mm": 270.0,
        "upper_landing_effective_length_mm": 1650.0,
        "waist_thickness_mm": 250.0
    },
    "identity_source": {
        "identity": {
            "case_id": "STAIR-F0",
            "family_id": "stair",
            "member_id": "STAIR-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        },
        "load_basis_reference": "NPTEL-M9L20-EX9.1"
    },
    "materials_reinforcement": {
        "distribution_bar_diameter_mm": 8.0,
        "distribution_bar_spacing_mm": 160.0,
        "effective_depth_mm": 224.0,
        "fck_nmm2": 20.0,
        "fy_nmm2": 415.0,
        "main_bar_diameter_mm": 12.0,
        "main_bar_spacing_mm": 120.0
    }
}"""
request = staircase.load_json(request_json)
payload = request.model_dump(mode="json")
result = staircase.design(request)

print(result.intake_status)
print(result.calculation_status)
print(result.engineering_status)  # expected: HOLD
print(json.dumps(result.to_dict(), allow_nan=False, sort_keys=True))
```

`PASS`, `FAIL`, and `HOLD` are engineering/review outcomes for valid intake.
They are not interchangeable with `InputContractError`.

The JSON loader accepts text or UTF-8 bytes (including a byte-order mark),
rejects duplicate fields and non-finite numbers, and preserves field issue
paths. For a saved request, use
`staircase.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `staircase.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry_topology']['has_stringer_beams'] = True

try:
    staircase.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Compare serviceability HOLD, a shorter span and inadequate steel

The flight meets the represented strength checks. Missing landing schedules
and a basic span-to-depth ratio above 20 leave the member on HOLD. Shortening
one landing alone still leaves the schedules unknown. For a synthetic passing
control, specify 250 mm landings and continuous bars with a declared 650 mm
minimum usable anchorage at each end. Weak flight steel still fails on the
original geometry even when landing information is missing.

```python
from math import isclose

assert result.engineering_status.value == "HOLD"
assert result.calculation.status.value == "REVIEW_REQUIRED"
assert isclose(result.calculation.actions.maximum_factored_moment_knm_per_m, 68.049, abs_tol=1e-5)
shorter = json.loads(request_json)
shorter["geometry_topology"]["upper_landing_effective_length_mm"] = 550.0
assert staircase.design(staircase.load(shorter)).engineering_status.value == "HOLD"
shorter["geometry_topology"]["landing_thickness_mm"] = 250.0
for end in ("lower_landing", "upper_landing"):
    shorter["materials_reinforcement"][end] = {
        "effective_depth_mm": 224.0,
        "main_bar_diameter_mm": 12.0, "main_bar_spacing_mm": 120.0,
        "distribution_bar_diameter_mm": 8.0, "distribution_bar_spacing_mm": 160.0,
        "continuous_with_flight": True, "available_development_length_mm": 650.0,
    }
checked = staircase.design(staircase.load(shorter))
assert checked.engineering_status.value == "PASS"
assert checked.calculation.qualified_review_required

# Keep the same cover but move flight main steel behind the 8 mm row.
mat = shorter["materials_reinforcement"]
mat.update(effective_depth_mm=None, clear_cover_mm=20.0,
           main_bars_outer=False, maximum_aggregate_size_mm=20.0)
placed = staircase.design(staircase.load(shorter)).calculation.design
assert placed.effective_depth_mm == 216.0
assert isclose(placed.actual_span_to_depth_ratio, 4000.0 / 216.0)

under_reinforced = json.loads(request_json)
under_reinforced["materials_reinforcement"]["main_bar_spacing_mm"] = 250.0
failed = staircase.design(staircase.load(under_reinforced))
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert not failed.calculation.design.is_strength_and_detailing_satisfied
assert failed.calculation.design.actual_span_to_depth_ratio > 20.0
```

## Python API

Typed request groups are exported from `structural_lib.design.is456.staircase` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.staircase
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

`staircase.input` takes five required keyword-only groups. Each group accepts
the typed model or a mapping. Use `load` or `load_json` to read the complete
request, including the optional `schema_version`. Review flags with a
single allowed value still require explicit caller input. The current model
schema supplies the types, unit labels, allowed values and defaults below.
The calculation owner also checks compatibility among those fields.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'straight-flight-staircase-input/v1'` | `'straight-flight-staircase-input/v1'` |
| `identity_source.identity.family_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.case_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.member_id` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.story` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.source_reference` | string (minimum length 1, maximum length 240) or `None` | `None` |
| `identity_source.load_basis_reference` | string (minimum length 1) | Required |
| `geometry_topology.lower_landing_effective_length_mm` | number (> 0), mm | Required |
| `geometry_topology.going_mm` | number (> 0), mm | Required |
| `geometry_topology.upper_landing_effective_length_mm` | number (> 0), mm | Required |
| `geometry_topology.flight_width_mm` | number (> 0), mm | Required |
| `geometry_topology.riser_mm` | number (> 0), mm | Required |
| `geometry_topology.tread_mm` | number (> 0), mm | Required |
| `geometry_topology.waist_thickness_mm` | number (> 0), mm | Required |
| `geometry_topology.landing_thickness_mm` | number (> 0), mm | Required |
| `geometry_topology.support_case` | `'landings_span_with_flight'` | Required |
| `geometry_topology.span_direction` | `'longitudinal'` | Required |
| `geometry_topology.landings_collinear` | `True` | Required |
| `geometry_topology.has_stringer_beams` | `False` | Required |
| `geometry_topology.is_cast_in_situ_solid` | `True` | Required |
| `actions.lower_landing_superimposed_service_load_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.flight_superimposed_service_load_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.upper_landing_superimposed_service_load_kn_per_m2` | number (≥ 0), kN/m2 | Required |
| `actions.lower_landing_load_share` | number (> 0, ≤ 1), dimensionless | Required |
| `actions.upper_landing_load_share` | number (> 0, ≤ 1), dimensionless | Required |
| `actions.concrete_unit_weight_kn_per_m3` | number (> 0), dimensionless | Required |
| `actions.ultimate_load_factor` | number (> 0), dimensionless | Required |
| `materials_reinforcement.maximum_aggregate_size_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.effective_depth_mm` | number (> 0), mm or `None` | Required |
| `materials_reinforcement.clear_cover_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.main_bars_outer` | boolean or `None` | `None` |
| `materials_reinforcement.fck_nmm2` | number (≥ 20, ≤ 40), N/mm2 | Required |
| `materials_reinforcement.fy_nmm2` | `250`, `415`, `500`, N/mm2 | Required |
| `materials_reinforcement.main_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.main_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.distribution_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.distribution_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.lower_landing.anchorage_beyond_support_mm` | number (≥ 0), mm or `None` | `None` |
| `materials_reinforcement.lower_landing.effective_depth_mm` | number (> 0), mm or `None` | Required |
| `materials_reinforcement.lower_landing.clear_cover_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.lower_landing.main_bars_outer` | boolean or `None` | `None` |
| `materials_reinforcement.lower_landing.main_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.lower_landing.main_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.lower_landing.distribution_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.lower_landing.distribution_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.lower_landing.continuous_with_flight` | boolean or `None` | `None` |
| `materials_reinforcement.lower_landing.available_development_length_mm` | number (≥ 0), mm or `None` | `None` |
| `materials_reinforcement.upper_landing.anchorage_beyond_support_mm` | number (≥ 0), mm or `None` | `None` |
| `materials_reinforcement.upper_landing.effective_depth_mm` | number (> 0), mm or `None` | Required |
| `materials_reinforcement.upper_landing.clear_cover_mm` | number (> 0), mm or `None` | `None` |
| `materials_reinforcement.upper_landing.main_bars_outer` | boolean or `None` | `None` |
| `materials_reinforcement.upper_landing.main_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.upper_landing.main_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.upper_landing.distribution_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.upper_landing.distribution_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.upper_landing.continuous_with_flight` | boolean or `None` | `None` |
| `materials_reinforcement.upper_landing.available_development_length_mm` | number (≥ 0), mm or `None` | `None` |
| `evidence_review.qualified_review_required` | `True` | Required |

Run this block after the copy-paste recipe to rebuild the same request.

```python
rebuilt = staircase.input(
    identity_source=request.identity_source,
    geometry_topology=request.geometry_topology,
    actions=request.actions,
    materials_reinforcement=request.materials_reinforcement,
    evidence_review=request.evidence_review,
)
assert rebuilt == request
```

## Compatibility and evidence

Submit a flat request at `/api/v1/design/staircase/straight-flight`
with `case_id`, `load_basis_reference` and the other fields without their
Python group names. The flat and scalar service names for the material
grades are `fck_n_per_mm2` and `fy_n_per_mm2`. Every entry point requires
`support_case="landings_span_with_flight"`, `span_direction="longitudinal"`,
`landings_collinear=True`, `has_stringer_beams=False` and
`is_cast_in_situ_solid=True`. Older flat calls that omitted any of these fields must
confirm them before resubmitting.

Supply landing and going lengths along the horizontal projection, waist
thickness normal to the soffit, local bar data and one common load
factor. The calculation adds concrete self-weight to each caller-supplied
superimposed service load. Each landing share multiplies that landing's full
service load before factoring. Actions include full-width reactions in kN
and design moments and shear per metre. Inspect `actions.segments` for the
signed cuts. Scalar design quantities describe the flight. Inspect
`design.lower_landing` and `design.upper_landing` for each landing and
`design.status` for the entire span. Send the two landing objects directly on
the HTTP request. The grouped Python request puts them in
`materials_reinforcement`. A supplied length is the least net development
available across the required cuts at that end. Confirm matching continuous
bars explicitly. Changed bars require separate transfer review.

For each region give `clear_cover_mm` from the soffit and `main_bars_outer`
together for two touching rows. Set `effective_depth_mm` to `None` (JSON
`null`) to derive it. A conflicting depth is rejected. Depth alone retains
the outer-main assumption. Use local centre pitches. Provide the common
`maximum_aggregate_size_mm` for the aggregate check. The ordinary gap
screen also applies conservatively to the distribution row. Verify project
exposure, spacing datum and tolerances on the drawings.

Compare `main_reinforcement_required_mm2_per_m` with actual steel. The
`ast_required_mm2_per_m` field retains the rounded textbook convention.
At each landing compare `minimum_anchorage_beyond_support_mm` with the
separately usable `anchorage_beyond_support_mm` beyond the support centre.
If positive credit is needed, absent evidence holds and a shortfall fails.
The basic span/depth screen uses the shallowest section and reduces the
limit above 10 m. Bar paths, transfer at changes in slope, direct deflection,
crack width and alternate supports require separate checks.

The HTTP route accepts finite JSON numbers and exact booleans. It returns
`data.status="REVIEW_REQUIRED"` for the example above. The grouped facade
expresses that outcome as engineering `HOLD`. Both return `FAIL` for valid
strength or detailing inadequacy. Unsupported topology and invalid fields
return HTTP 422.

See the [worked independent comparisons](../../verification/wall-staircase-reference-replay.md#straight-flight-staircase).

- Maintained calculation owner: `structural_lib.services.staircase_api.design_straight_flight_staircase_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.35.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
