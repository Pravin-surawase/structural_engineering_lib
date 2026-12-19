---
owner: Main Agent
status: active
last_updated: 2026-12-19
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Slab Two Way

Journey: `is456.slab.two-way/v1`
Request: `two-way-slab-input/v1`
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
        "factored_area_load_kn_per_m2": 15.5
    },
    "geometry": {
        "corner_lift_condition": "restrained",
        "d_x_mm": 135.0,
        "d_y_mm": 125.0,
        "thickness_mm": 160.0,
        "x_effective_span_mm": 4000.0,
        "x_max_edge": "continuous",
        "x_min_edge": "discontinuous",
        "y_effective_span_mm": 6000.0,
        "y_max_edge": "continuous",
        "y_min_edge": "discontinuous"
    },
    "identity": {
        "case_id": "SLAB-TW-F0",
        "family_id": "solid_slab",
        "member_id": "SLAB-TW-F0",
        "source_reference": "LIB-PRO-013-F0",
        "story": "F0"
    },
    "materials": {
        "fck_nmm2": 20.0,
        "fy_nmm2": 415.0
    },
    "reinforcement": {
        "edge_strip_bar_diameter_mm": 8.0,
        "edge_strip_bar_spacing_mm": 250.0,
        "torsion_bar_diameter_mm": 8.0,
        "torsion_bar_spacing_mm": 200.0,
        "x_negative_bar_diameter_mm": 10.0,
        "x_negative_bar_spacing_mm": 200.0,
        "x_positive_bar_diameter_mm": 10.0,
        "x_positive_bar_spacing_mm": 200.0,
        "y_negative_bar_diameter_mm": 8.0,
        "y_negative_bar_spacing_mm": 200.0,
        "y_positive_bar_diameter_mm": 8.0,
        "y_positive_bar_spacing_mm": 200.0
    },
    "serviceability_evidence": {
        "qualified_serviceability_acceptance_acknowledged": true,
        "qualified_serviceability_acceptance_reference": "review:F0",
        "reviewed_aggregate_modification_factor": 1.0,
        "reviewed_base_span_depth_limit": 30.0,
        "serviceability_limit_source_is_approved": true,
        "serviceability_limit_source_reference": "reviewed-limit:F0"
    }
}"""
request = slab.load_two_way_json(request_json)
payload = request.model_dump(mode="json")
result = slab.design_two_way(request)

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
`slab.load_two_way_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `slab.load_two_way`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry']['corner_lift_condition'] = 'invented'

try:
    slab.load_two_way(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Compare restrained and free-to-lift corners

Start from the copy-paste recipe above. Supply adequate nominal
bars and a reviewed limit to isolate the effect of the support condition.
Restrained corners with torsion detailing retain a physical coverage `HOLD`.
The free-to-lift panel uses Table 27 and has no corner torsion requirement.

```python
restrained_payload = json.loads(request_json)
restrained_payload["geometry"].update(
    x_effective_span_mm=4000.0, y_effective_span_mm=6000.0,
    thickness_mm=160.0, d_x_mm=135.0, d_y_mm=125.0,
    x_min_edge="discontinuous", x_max_edge="continuous",
    y_min_edge="discontinuous", y_max_edge="continuous",
    corner_lift_condition="restrained",
)
restrained_payload["actions"]["factored_area_load_kn_per_m2"] = 10.0
restrained_payload["serviceability_evidence"].update(
    reviewed_base_span_depth_limit=30.0,
    reviewed_aggregate_modification_factor=1.2,
)
for name in restrained_payload["reinforcement"]:
    restrained_payload["reinforcement"][name] = (
        12.0 if name.endswith("_diameter_mm") else 150.0
    )
restrained = slab.design_two_way(slab.load_two_way(restrained_payload))
assert restrained.engineering_status.value == "HOLD"
assert any(
    corner.physical_coverage_status == "HOLD"
    for corner in restrained.calculation.panel.corner_torsion
)

free_payload = json.loads(json.dumps(restrained_payload))
free_payload["geometry"].update(
    x_max_edge="discontinuous", y_max_edge="discontinuous",
    corner_lift_condition="free_to_lift",
)
free = slab.design_two_way(slab.load_two_way(free_payload))
assert free.engineering_status.value == "PASS"
panel = free.calculation.panel
assert panel.input.coefficients.table_id == "IS456_TABLE_27"
assert abs(panel.x_positive.factored_moment_knm_per_m - 16.64) < 1e-10
assert abs(panel.y_positive.factored_moment_knm_per_m - 7.36) < 1e-10
assert all(
    corner.physical_coverage_status == "NOT_APPLICABLE"
    for corner in panel.corner_torsion
)
```

The exact ratio is 1.5. The Table 27 positive coefficients are 0.104 and
0.046. Multiplying each by the 10 kN/m² load and the square of the 4 m short
span gives 16.64 and 7.36 kN·m/m. The typed result still requires qualified
review.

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
        - input_two_way
        - load_two_way
        - load_two_way_json
        - design_two_way

### Request groups and defaults

`slab.input_two_way` takes six keyword-only groups as typed models or mappings.
Saved mappings default `schema_version` to `"two-way-slab-input/v1"`.

| Group | Fields |
| --- | --- |
| `identity` | Supply `family_id` and `case_id` (1–80 characters). The optional `member_id`, `story` and `source_reference` default to `None`. Member and storey allow 1–80 characters and source reference allows 1–240. |
| `geometry` | Supply positive `x_effective_span_mm`, `y_effective_span_mm`, `thickness_mm`, `d_x_mm` and `d_y_mm`. X is the short axis, Y the long axis, and both effective depths must be less than the overall thickness. The supported complete panel has `1 ≤ Ly/Lx ≤ 2`. |
| `geometry` supports | Set `x_min_edge`, `x_max_edge`, `y_min_edge` and `y_max_edge` to `continuous` or `discontinuous`. Supply `corner_lift_condition` as `restrained` (Table 26) or `free_to_lift` with all four edges discontinuous (Table 27). |
| `actions` | Supply positive `factored_area_load_kn_per_m2` for the selected factored UDL. |
| `materials` | Supply `fck_nmm2` from 20 to 40 and `fy_nmm2` of 250, 415 or 500. |
| `reinforcement` | Supply positive diameter and spacing in mm for `x_positive_bar_diameter_mm`, `x_positive_bar_spacing_mm`, `x_negative_bar_diameter_mm`, `x_negative_bar_spacing_mm`, `y_positive_bar_diameter_mm`, `y_positive_bar_spacing_mm`, `y_negative_bar_diameter_mm`, `y_negative_bar_spacing_mm`, `edge_strip_bar_diameter_mm`, `edge_strip_bar_spacing_mm`, `torsion_bar_diameter_mm` and `torsion_bar_spacing_mm`. Torsion quantities describe each required layer. |
| `serviceability_evidence` | Supply positive `reviewed_base_span_depth_limit` and `reviewed_aggregate_modification_factor`, nonempty `serviceability_limit_source_reference` and `qualified_serviceability_acceptance_reference`, and both review booleans `serviceability_limit_source_is_approved=True` and `qualified_serviceability_acceptance_acknowledged=True`. |

## Compatibility and evidence

The scalar panel functions and their HTTP routes
at `/api/v1/design/slab/two-way/panel` and
`/api/v1/design/slab/two-way/panel/builtin` accept the same oriented geometry
and bar inputs. The external route also requires a matching topology kind,
four coefficient magnitudes and explicit coefficient review evidence. HTTP
quantities are finite JSON numbers and approval choices are JSON booleans.
In a capacity failure the governing region is the one with the highest
demand-to-capacity ratio. Its moment and capacity use a one-metre strip.

::: structural_lib.services.slab_api
    options:
      show_root_heading: false
      show_signature_annotations: true
      members:
        - design_two_way_slab_panel_is456
        - design_two_way_slab_panel_builtin_is456
        - design_two_way_slab_is456

- Maintained calculation owner: `structural_lib.services.slab_api.design_two_way_slab_panel_builtin_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: normalized data + wrapper parity + generated regression
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.33.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
