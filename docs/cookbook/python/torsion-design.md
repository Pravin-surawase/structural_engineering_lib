---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Torsion Design

Journey: `is456.torsion.design/v1`
Request: `torsion-design-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import torsion

request_json = r"""{
    "actions": {
        "mu_knm": 150.0,
        "tu_knm": 10.0,
        "vu_kn": 75.0
    },
    "geometry": {
        "D_mm": 500.0,
        "b_mm": 300.0,
        "clear_cover_mm": 25.0,
        "corner_bar_centres_b1_mm": 214.0,
        "corner_bar_centres_d1_mm": 414.0,
        "d_mm": 457.0,
        "d_opposite_mm": 457.0
    },
    "identity": {
        "case_id": "TOR-F0",
        "family_id": "torsion",
        "member_id": "TOR-F0",
        "source_reference": "LIB-PRO-013-F0",
        "story": "F0"
    },
    "materials": {
        "fck_nmm2": 25.0,
        "fy_nmm2": 500.0
    },
    "reinforcement": {
        "stirrup_diameter_mm": 8.0,
        "tension_steel_percent": 1.0
    }
}"""
request = torsion.load_json(request_json)
payload = request.model_dump(mode="json")
result = torsion.design(request)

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
`torsion.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `torsion.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['actions']['tu_knm'] = '10'

try:
    torsion.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Python API

Typed request groups are exported from `structural_lib.design.is456.torsion` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.torsion
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
        - input
        - load
        - load_json
        - design

`torsion.input(*, identity, geometry, actions, materials, reinforcement)`
takes all five groups. The request defaults to
`schema_version="torsion-design-input/v1"`. Use the same groups in
`torsion.load` or serialize them for `torsion.load_json`.

| Group | Fields |
| --- | --- |
| `identity` | Supply `family_id` and `case_id`. The `member_id`, `story` and `source_reference` fields default to null. |
| `geometry` | Supply `b_mm`, `D_mm`, `d_mm`, `clear_cover_mm`, `corner_bar_centres_b1_mm`, `corner_bar_centres_d1_mm` and `d_opposite_mm`. The effective depths must fit the concrete section, and the corner centres must fit within the closed stirrup core. |
| `actions` | Supply nonnegative factored `mu_knm`, `tu_knm` and `vu_kn`. Use the [signed station check](physical-torsion-member.md#check-one-concurrent-station) to check a concurrent row against actual bars and links. |
| `materials` | Supply `fck_nmm2` from 15 to 40 and `fy_nmm2` from 250 to 500. `fy_transverse_nmm2` is optional and defaults to null. Omission uses the longitudinal grade for the transverse steel. |
| `reinforcement` | Supply positive `stirrup_diameter_mm` and `tension_steel_percent` from 0.15 to 3.0 for the required-reinforcement calculation. |

## Compatibility and evidence

- Maintained calculation owner: `structural_lib.codes.is456.beam.torsion.design_torsion`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.32.1`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
