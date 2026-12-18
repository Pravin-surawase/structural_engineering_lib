---
owner: Main Agent
status: active
last_updated: 2026-12-18
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Beam Design

Journey: `is456.beam.design/v1`
Request: `beam-design-input/v1`
Result: `beam-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import beam

request_json = r"""{
    "actions": {
        "mu_knm": 150.0,
        "tu_knm": 0.0,
        "vu_kn": 75.0
    },
    "calculation_basis": {
        "asv_mm2": 100.53096491487338,
        "d_dash_mm": 43.0
    },
    "identity": {
        "case_id": "B-F0",
        "member_id": "B-F0",
        "story": "F0"
    },
    "materials": {
        "fck_nmm2": 25.0,
        "fy_nmm2": 500.0
    },
    "section": {
        "D_mm": 500.0,
        "b_mm": 300.0,
        "d_mm": 457.0,
        "span_mm": 5000.0
    },
    "source_provenance": "LIB-PRO-013-F0"
}"""
request = beam.load_json(request_json)
payload = request.model_dump(mode="json")
result = beam.design(request)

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
`beam.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `beam.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['actions']['mu_knm'] = -1.0

try:
    beam.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Engineering `FAIL` example
```python
failed_payload = dict(payload)
failed_payload["actions"] = dict(payload["actions"], mu_knm=2000.0)
failed = beam.design(beam.load(failed_payload))
assert failed.engineering_status.value == "FAIL"
assert failed.to_dict()["envelope"]["overall_status"] == "FAIL"
```

This is valid intake and a completed calculation. It must not be represented as
an exception, HTTP failure, or professional acceptance.

## Rectangular strength benchmarks

Run the following example using this guide's matching source build or wheel.
It compares the facade with independently calculated values for one singly
reinforced and one doubly reinforced case. Both are synthetic checks at a
single section with prescribed factored actions and a stated shear-steel
basis. The failure controls apply excessive shear, put the compression bar
centroid at the limiting neutral axis, and supply an area that gives a steel
percentage outside Table 19. The last case has no evaluated shear utilization.

In the singly reinforced case the required tension steel is about
683.22 mm² and the shear contribution required from vertical reinforcement is
13.60 kN. Read `result.calculation.flexure` and `result.calculation.shear`
for the intermediate values. The reported shear utilization is the nominal
shear stress divided by the Table 20 stress limit. The shear check status and
issue codes also account for other limits, including required link spacing.
The example covers required reinforcement and retains the qualified-review
requirement.

```python
"""Replay two synthetic IS 456 strength benchmarks and three failure controls."""

from math import isclose

from structural_lib.design.is456 import beam


def main() -> None:
    """Compare the public beam facade with independently calculated targets."""
    inputs = {
        "member_id": "B-S03",
        "story": "L1",
        "case_id": "ULS",
        "span_mm": None,
        "b_mm": 300,
        "D_mm": 500,
        "d_mm": 450,
        "d_dash_mm": 43,
        "fck_nmm2": 25,
        "fy_nmm2": 500,
        "fy_transverse_nmm2": 415,
        "mu_knm": 120,
        "vu_kn": 100,
        "asv_mm2": 100,
        "pt_percent": 1.0,
    }
    single = beam.design(beam.input(**inputs))
    assert single.engineering_status.value == "PASS"
    assert single.qualified_review_required
    assert isclose(single.calculation.flexure.Ast_required, 683.2176592509274)
    assert isclose(single.calculation.flexure.xu, 110.0739562126494)
    assert isclose(single.calculation.shear.tau_v, 0.7407407407407407)
    assert isclose(single.calculation.shear.tau_c, 0.64)
    assert isclose(single.calculation.shear.Vus, 13.6)

    double_inputs = dict(inputs, case_id="ULS-D", mu_knm=250, d_dash_mm=150)
    double = beam.design(beam.input(**double_inputs))
    assert double.engineering_status.value == "PASS"
    assert isclose(double.calculation.flexure.Ast_required, 1645.6380536398467)
    assert isclose(double.calculation.flexure.Asc_required, 850.3015316572981)

    high_shear = beam.check(beam.input(**dict(inputs, vu_kn=450)))
    assert high_shear.engineering_status.value == "FAIL"
    assert [error.code for error in high_shear.calculation.shear.errors] == [
        "E_SHEAR_001",
    ]

    bad_compression_depth = beam.check(beam.input(**dict(double_inputs, d_dash_mm=207)))
    assert bad_compression_depth.engineering_status.value == "FAIL"
    assert [
        error.code for error in bad_compression_depth.calculation.flexure.errors
    ] == [
        "E_FLEXURE_004",
    ]

    outside_table = beam.check(
        beam.input(**dict(inputs, pt_percent=None, ast_mm2_for_shear=4100))
    )
    assert outside_table.engineering_status.value == "FAIL"
    assert outside_table.calculation.shear.errors[0].code == "E_SHEAR_006"
    assert outside_table.to_dict()["calculation"]["utilizations"]["shear"] is None

    print("Both benchmark calculations and all three failure controls matched.")


if __name__ == "__main__":
    main()
```

[IIT Kharagpur flexure derivation](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf) ·
[IIT Kharagpur shear equations and concrete tables](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m6l13.pdf) ·
[Expert flexure and shear reference](../../reference/api.md#rectangular-strength-inputs)

## Python API

Typed request groups are exported from `structural_lib.design.is456.beam` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.beam.input
    options:
      docstring_style: google
      show_source: false

::: structural_lib.design.is456.beam
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
        - load
        - load_json
        - design

## Beam input groups

### Single-layer depth

`beam.EffectiveDepthBasisRequestV1` takes three positive values in mm:
`clear_cover_mm` to the outside of the stirrup, `stirrup_diameter_mm`, and
`tension_bar_diameter_mm`. The depth is the overall depth less the sum of
clear cover, stirrup diameter and half the tension bar diameter.

### Centroid-cover depth

`beam.CentroidCoverDepthRequestV1` takes positive `centroid_cover_mm` from
the tension face to the longitudinal-steel centroid. The depth is the overall
depth less the centroid cover. With detailing, this cover must agree with the
selected single-layer bar geometry.

### Detailing options

| Field in `beam.BeamDetailingOptionsV1` | Intake rule |
|---|---|
| `standard` | `IS456` or `IS13920` |
| `clear_cover_mm` | Positive and less than overall depth |
| `tension_bar_diameter_mm`, `compression_bar_diameter_mm` | One of 8, 10, 12, 16, 20, 25, 32 mm |
| `side_face_bar_diameter_mm` | Same permitted diameters. Defaults to `None`. |
| `nominal_top_steel_ratio` | Positive ratio at most 1 |
| `stirrup_diameter_mm` | 6 to 16 mm inclusive |
| `stirrup_legs` | Integer from 2 to 6. Positive torsion requires 2. |
| `stirrup_spacing_support_mm`, `stirrup_spacing_mid_mm` | Positive spacing in mm. Design checks determine adequacy. |

### Checking the selected bars and issuing quantities

The development candidate checks the selected top and bottom bars after
sizing. Inspect `result.design.is_ok` for sizing and `result.is_ok` for the
combined result. `result.detailing.physical_flexure` records the face, signed
demand, equilibrium and limiting neutral axes, resistance and calculation
identity in each zone. The same member action applies to all three drafting
zones. A torsion check also uses the opposite equivalent action when required.
A missing check can leave the result on HOLD alongside a recorded failure.
Changing a verified layout requires a fresh design and detailing run.

The zone schedule and DXF can describe one closed two-legged hoop per
station. Three or more legs may contribute to the shear check, but the count
alone leaves the inner paths, hooks and lengths unknown. These outputs raise
`InputContractError` with `STIRRUP_PATH_REQUIRED`. Keep the design leg count
and use explicitly resolved transverse paths and placement zones for the
[physical schedule](../../library/reference/wp07-construction-calculation-package.md).
Candidate search withholds dependent quantities and cost as JSON `null`
when link geometry is missing. Keep those values unknown in downstream tools.

**Rechecking saved work.** The published 0.32.1 package reproduced both
discrepancies. Earlier versions have not been assessed here. Rerun generated
rectangular beam layouts from the original actions and materials, including
any saved report, ranking or gravity calculation that depends on the same
reinforcement. Check each failure or HOLD before reusing its outputs.
Reconcile multi-leg schedules, drawings and totals against explicit link
geometry. A historical PASS or a reprinted schedule cannot establish that
the installed reinforcement is adequate. Qualified review remains required.

### Serviceability evidence

Use the complete `beam.BeamServiceabilityChecksV1` example above. Its
`basis` binds a service case, station, tension face and source references to
the section. `deflection` requires the effective span, support condition and
supported span/depth modification factors. `crack_width` requires the
exposure limit and the supplied service strain and geometry for Annex F.
The [field decisions and request schemas](../../reference/api-classification.json)
give the typed details under `family_facade_workflows`. A strength-only input
without this group carries no evaluated serviceability result.

## Compatibility and evidence

- Maintained calculation owner: `structural_lib.services.canonical_beam.design`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity + generated regression
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.32.1`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
