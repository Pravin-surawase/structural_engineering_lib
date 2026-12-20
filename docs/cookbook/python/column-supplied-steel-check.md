---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Column Supplied Steel Check

Journey: `is456.column.supplied-steel-check/v1`
Request: `column-supplied-steel-check-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import column

request_json = r"""{
    "actions": {
        "m1x_signed_knm": 120.0,
        "m1y_signed_knm": 0.0,
        "m2x_signed_knm": 120.0,
        "m2y_signed_knm": 0.0,
        "mux_knm": 120.0,
        "muy_knm": 0.0,
        "pu_kn": 800.0
    },
    "geometry": {
        "D_mm": 450.0,
        "b_mm": 300.0,
        "braced": true,
        "end_condition": "FIXED_FIXED",
        "minimum_eccentricity_length_mm": 3000.0,
        "unsupported_length_mm": 3000.0
    },
    "identity": {
        "case_id": "COL-F0",
        "family_id": "column",
        "member_id": "COL-F0",
        "source_reference": "LIB-PRO-013-F0",
        "story": "F0"
    },
    "materials": {
        "fck_nmm2": 25.0,
        "fy_nmm2": 415.0
    },
    "reinforcement": {
        "reinforcement_centroid_depth_mm": 50.0,
        "supplied_steel_area_mm2": 2400.0
    }
}"""
request = column.load_json(request_json)
payload = request.model_dump(mode="json")
result = column.design(request)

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
`column.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `column.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry']['braced'] = 1

try:
    column.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

For prescribed neutral-axis depth with depth-wise bar groups, use the [layered section guide](layered-column-section.md). For physical bar centres and signed moments at one axial force, use the [interaction slice guide](column-interaction-slice.md).

For four equal physical corner bars and actual closed ties, use the [four-corner member guide](column-four-corner-member-check.md).

For eight equal bars or either orientation of a six-bar cage, use the [tied rectangular column guide](column-four-corner-member-check.md#six-and-eight-bar-tied-rectangles).

For larger or asymmetric mixed-diameter cages with aligned links, see the [positioned rectangular column guide](column-four-corner-member-check.md#positioned-mixed-bar-rectangles).

For axis-specific restraint and slenderness using those actual cages, see the [slender rectangular column guide](column-four-corner-member-check.md#slender-rectangular-columns-with-actual-bars).

For short circular cages with closed rings or spirals, see the [circular column guide](circular-column-member-check.md).

To select a short eight-bar rectangle from approved sizes, bars and ties, see the [column catalogue guide](column-catalogue-selection.md).

For supplied column shear, tie zones, end development and schedules, see the [column member detailing guide](column-member-detailing.md).

## Python API

Typed request groups are exported from `structural_lib.design.is456.column` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.column
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
        - input
        - load
        - load_json
        - design
        - check
        - load_layered_section
        - layered_section_response
        - load_interaction_slice
        - check_interaction_slice
        - render_interaction_slice_html
        - load_four_corner_member
        - check_four_corner_member
        - render_four_corner_member_html
        - load_tied_rectangular_member
        - check_tied_rectangular_member
        - render_tied_rectangular_member_html
        - load_positioned_rectangular_member
        - check_positioned_rectangular_member
        - render_positioned_rectangular_member_html
        - load_slender_rectangular_member
        - check_slender_rectangular_member
        - render_slender_rectangular_member_html
        - render_slender_rectangular_member_svg
        - load_circular_member
        - check_circular_member
        - render_circular_member_html
        - render_circular_member_svg
        - load_column_catalogue
        - select_column_from_catalogue
        - render_column_catalogue_html
        - render_column_catalogue_svg
        - load_column_member_detailing
        - check_column_member_detailing
        - render_column_member_detailing_html
        - render_column_member_detailing_svg
        - render_column_member_bbs_csv

### Supplied-steel request fields

`column.input(identity=..., geometry=..., actions=..., materials=...,
reinforcement=...)` takes these five required keyword-only groups. Use typed
models or mappings. `column.load` accepts the full mapping or a validated
request. The full mapping's `schema_version` defaults to
`"column-supplied-steel-check-input/v1"`.

| Group | Fields |
| --- | --- |
| `identity` | Supply `family_id` and `case_id`, each 1–80 characters. `member_id`, `story` and `source_reference` default to `None`. The member and storey allow 1–80 characters and source reference 1–240. |
| `geometry` | Supply positive `b_mm` and `D_mm` up to 2,000 mm, `unsupported_length_mm` for effective-length calculation and `minimum_eccentricity_length_mm` for the eccentricity check. Enter the same physical unsupported length in both fields. An effective length here is invalid. |
| `geometry` support fields | Supply Boolean `braced` and one `end_condition` of `FIXED_FIXED`, `FIXED_HINGED`, `FIXED_FIXED_SWAY`, `FIXED_FREE`, `HINGED_HINGED`, `FIXED_PARTIAL` or `HINGED_PARTIAL`. |
| `actions` | Supply non-negative `pu_kn` in kN and `mux_knm`, `muy_knm` in kN·m. Also supply signed `m1x_signed_knm`, `m2x_signed_knm`, `m1y_signed_knm` and `m2y_signed_knm` in kN·m. Short checks evaluate the applied pair and each signed end pair at the same compression. Keep the components at each station together. On the slender route, the end moments on each axis must cover its declared demand. |
| `materials` | Supply `fck_nmm2` from 15 to 80 and `fy_nmm2` from 250 to 550. |
| `reinforcement` | Supply `supplied_steel_area_mm2` from 0.8–4.0% of gross area. Supply a positive `reinforcement_centroid_depth_mm` below half the least section dimension. |

The supplied-area screen assumes two opposed faces. In current source,
inspect `calculation["checks"]["basis"]` for the scope and governing short
station. A physical length violation gives FAIL before capacity with null
design moments. Check the actual bar coordinates, restraint and cage for
each concurrent case before selecting reinforcement. Regenerate older results.

Run this example after the copy-paste recipe above to rebuild the same request
from typed groups and call its `column.check` entry point.

```python
rebuilt = column.input(
    identity=request.identity,
    geometry=request.geometry,
    actions=request.actions,
    materials=request.materials,
    reinforcement=request.reinforcement,
)
assert rebuilt == request
assert column.check(rebuilt).engineering_status == result.engineering_status
```

## Compatibility and evidence

- Maintained calculation owner: `structural_lib.services.column_api.design_column_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity + generated regression
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.34.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
