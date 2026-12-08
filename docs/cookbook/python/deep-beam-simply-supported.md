---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Deep Beam Simply Supported

Journey: `is456.deep-beam.simply-supported/v1`
Request: `simply-supported-deep-beam-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import deep_beam

request_json = r"""{
    "actions": {
        "action_basis_reference": "DEEP-F0-ACTIONS",
        "factored_positive_moment_knm": 900.0
    },
    "evidence_review": {
        "bearing_nodal_zone_reference": "DEEP-F0-BEARING",
        "bearing_nodal_zone_verified": true,
        "qualified_review_required": true,
        "reinforcement_basis_reference": "DEEP-F0-REINFORCEMENT"
    },
    "geometry_topology": {
        "beam_width_mm": 300.0,
        "centre_to_centre_span_mm": 3000.0,
        "clear_span_mm": 2800.0,
        "dapped_ends_present": false,
        "hanging_action_required": false,
        "openings_present": false,
        "overall_depth_mm": 2000.0,
        "solid_rectangular_section": true,
        "support_type": "simply_supported",
        "top_loaded": true
    },
    "identity_source": {
        "geometry_basis_reference": "DEEP-F0-GEOMETRY",
        "identity": {
            "case_id": "DEEP-F0",
            "family_id": "deep_beam",
            "member_id": "DEEP-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        }
    },
    "materials_reinforcement": {
        "concrete_grade_nmm2": 30,
        "face_grid_count": 2,
        "furthest_main_bar_from_tension_face_mm": 250.0,
        "horizontal_side_bar_diameter_mm": 10.0,
        "horizontal_side_bar_spacing_mm": 250.0,
        "left_support_embedment_mm": 850.0,
        "main_bar_count": 4,
        "main_bar_diameter_mm": 22.0,
        "main_bar_splices_present": false,
        "main_bars_bundled": false,
        "main_bars_continuous_between_supports": true,
        "right_support_embedment_mm": 850.0,
        "steel_grade_nmm2": 500,
        "vertical_side_bar_diameter_mm": 10.0,
        "vertical_side_bar_spacing_mm": 300.0
    }
}"""
request = deep_beam.load_json(request_json)
payload = request.model_dump(mode="json")
result = deep_beam.design(request)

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
`deep_beam.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `deep_beam.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry_topology']['openings_present'] = True

try:
    deep_beam.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Check the hand example and the support evidence boundary

Run these checks after the copy-paste recipe. The hand benchmark uses a
3,000 mm effective span, 2,000 mm overall depth, M30 concrete and Fe500
reinforcement. Check forces in N and lengths in mm when deriving the tie area
from the supplied 900 kN·m moment.

```python
from math import isclose, pi

checked = result.calculation.reinforcement
span = min(3000.0, 1.15 * 2800.0)
depth = 2000.0
lever_arm = 0.2 * (span + 2 * depth)
steel_stress = 0.87 * 500
bond_stress = 1.5 * 1.6  # M30 plain-bar tension basis, adjusted for deformed bars
development_length = 22 * steel_stress / (4 * bond_stress)

assert result.engineering_status.value == "PASS"
assert isclose(checked.geometry.effective_span_mm, span)
assert isclose(checked.geometry.effective_span_to_depth_ratio, span / depth)
assert isclose(checked.geometry.lever_arm_mm, lever_arm)
assert isclose(checked.placement.permitted_zone_depth_mm, 0.25 * depth - 0.05 * span)
assert isclose(checked.positive_tie.required_area_mm2, 900e6 / (steel_stress * lever_arm))
assert isclose(checked.positive_tie.provided_area_mm2, pi * 22**2)
assert isclose(checked.anchorage.required_embedment_mm, 0.8 * development_length)
assert isclose(checked.vertical_side_face.required_area_mm2_per_m, 0.0012 * 300 * 1000)
assert isclose(checked.horizontal_side_face.required_area_mm2_per_m, 0.0020 * 300 * 1000)
assert isclose(checked.vertical_side_face.provided_area_mm2_per_m, 2 * pi * 10**2 / 4 * 1000 / 300)
assert isclose(checked.horizontal_side_face.provided_area_mm2_per_m, 2 * pi * 10**2 / 4 * 1000 / 250)
assert checked.external_bearing_nodal_prerequisite_satisfied
assert result.calculation.qualified_review_required
```

Reducing the right embedment to 790 mm triggers an anchorage failure. A
request without external nodal verification is refused separately.

```python
from structural_lib.core.errors import InputContractError

short_anchorage = json.loads(request_json)
short_anchorage["materials_reinforcement"]["right_support_embedment_mm"] = 790.0
failed = deep_beam.design(deep_beam.load(short_anchorage))
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.reinforcement.anchorage.left_status.value == "PASS"
assert failed.calculation.reinforcement.anchorage.right_status.value == "FAIL"
assert not failed.calculation.shear_deemed_satisfied_within_clause_29_scope

unverified = json.loads(request_json)
unverified["evidence_review"]["bearing_nodal_zone_verified"] = False
try:
    deep_beam.load(unverified)
except InputContractError as error:
    assert any("bearing_nodal_zone_verified" in issue.message for issue in error.issues)
else:
    raise AssertionError("Expected rejection of unverified bearing and nodal zones")
```

## Python API

Typed request groups are exported from `structural_lib.design.is456.deep_beam` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.deep_beam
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

`deep_beam.input` takes five required keyword-only groups. Each group accepts
the typed model or a mapping. Use `load` or `load_json` to read the complete
request, including the optional `schema_version`. Review flags with a
single allowed value still require explicit caller input. The current model
schema supplies the types, unit labels, allowed values and defaults below.
The calculation owner also checks compatibility among those fields.

| Field | Accepted values | If omitted |
| --- | --- | --- |
| `schema_version` | `'simply-supported-deep-beam-input/v1'` | `'simply-supported-deep-beam-input/v1'` |
| `identity_source.identity.family_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.case_id` | string (minimum length 1, maximum length 80) | Required |
| `identity_source.identity.member_id` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.story` | string (minimum length 1, maximum length 80) or `None` | `None` |
| `identity_source.identity.source_reference` | string (minimum length 1, maximum length 240) or `None` | `None` |
| `identity_source.geometry_basis_reference` | string (minimum length 1) | Required |
| `geometry_topology.centre_to_centre_span_mm` | number (> 0), mm | Required |
| `geometry_topology.clear_span_mm` | number (> 0), mm | Required |
| `geometry_topology.overall_depth_mm` | number (> 0), mm | Required |
| `geometry_topology.beam_width_mm` | number (> 0), mm | Required |
| `geometry_topology.support_type` | `'simply_supported'` | Required |
| `geometry_topology.solid_rectangular_section` | `True` | Required |
| `geometry_topology.openings_present` | `False` | Required |
| `geometry_topology.dapped_ends_present` | `False` | Required |
| `geometry_topology.top_loaded` | `True` | Required |
| `geometry_topology.hanging_action_required` | `False` | Required |
| `actions.factored_positive_moment_knm` | number (> 0), kN.m | Required |
| `actions.action_basis_reference` | string (minimum length 1) | Required |
| `materials_reinforcement.concrete_grade_nmm2` | `20`, `25`, `30`, `35`, `40`, `45`, `50`, `55`, `60`, N/mm2 | Required |
| `materials_reinforcement.steel_grade_nmm2` | `415`, `500`, N/mm2 | Required |
| `materials_reinforcement.main_bar_count` | integer (> 0), dimensionless | Required |
| `materials_reinforcement.main_bar_diameter_mm` | number (> 0), mm | Required |
| `materials_reinforcement.furthest_main_bar_from_tension_face_mm` | number (> 0), mm | Required |
| `materials_reinforcement.main_bars_continuous_between_supports` | boolean | Required |
| `materials_reinforcement.main_bars_bundled` | `False` | Required |
| `materials_reinforcement.main_bar_splices_present` | `False` | Required |
| `materials_reinforcement.left_support_embedment_mm` | number (≥ 0), mm | Required |
| `materials_reinforcement.right_support_embedment_mm` | number (≥ 0), mm | Required |
| `materials_reinforcement.face_grid_count` | `1`, `2`, dimensionless | Required |
| `materials_reinforcement.vertical_side_bar_diameter_mm` | number (> 0, ≤ 16), mm | Required |
| `materials_reinforcement.vertical_side_bar_spacing_mm` | number (> 0), mm | Required |
| `materials_reinforcement.horizontal_side_bar_diameter_mm` | number (> 0, ≤ 16), mm | Required |
| `materials_reinforcement.horizontal_side_bar_spacing_mm` | number (> 0), mm | Required |
| `evidence_review.bearing_nodal_zone_verified` | `True` | Required |
| `evidence_review.bearing_nodal_zone_reference` | string (minimum length 1) | Required |
| `evidence_review.reinforcement_basis_reference` | string (minimum length 1) | Required |
| `evidence_review.qualified_review_required` | `True` | Required |

Run this block after the copy-paste recipe to rebuild the same request.

```python
rebuilt = deep_beam.input(
    identity_source=request.identity_source,
    geometry_topology=request.geometry_topology,
    actions=request.actions,
    materials_reinforcement=request.materials_reinforcement,
    evidence_review=request.evidence_review,
)
assert rebuilt == request
```

## Compatibility and evidence

Submit a flat request at
`/api/v1/design/deep-beam/simply-supported` with `case_id` and the geometry,
actions, reinforcement and evidence fields shown above. The flat interface
requires every request field. It emits qualified review in the result. The
grouped request also requires `evidence_review.qualified_review_required=True`.
Submit finite JSON numbers, integer main-bar and face-grid counts and exact
booleans. A completed inadequate check returns HTTP 200 with
`data.status="FAIL"`. Invalid fields, unsupported topology or missing
prerequisites return HTTP 422.

Use the lesser of the centre-to-centre span and 1.15 times the clear span.
An effective-span-to-overall-depth ratio of 2 is outside this route. Use one
side-face grid through 200 mm web width and two above 200 mm. The embedment
values measure the available length beyond each support face. The workflow
checks the supplied positive tie, placement, continuity, both embedments
and side-face reinforcement. Supply a qualified external bearing and nodal
zone reference. The returned Clause 29 shear flag denotes satisfaction
within this bounded route. Support reactions, concrete bearing, strut and
nodal capacity, and general shear or strut-and-tie design require separate
verification.

See the [frozen worked example and arithmetic](../../verification/india-2-deep-g0-scope-evidence.md#independent-benchmark-contract).

- Maintained calculation owner: `structural_lib.services.deep_beam_api.design_simply_supported_deep_beam_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.32.1`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
