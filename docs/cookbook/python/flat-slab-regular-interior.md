---
owner: Main Agent
status: active
last_updated: 2026-12-19
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Flat Slab Regular Interior

Journey: `is456.flat-slab.regular-interior/v1`
Request: `regular-interior-flat-slab-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import flat_slab

request_json = r"""{
    "actions": {
        "factored_support_reaction_kn": 702.0,
        "factored_uniform_load_kn_per_m2": 19.5,
        "identical_full_loading_on_represented_panels": true,
        "load_combination_approved": true,
        "patterned_loading_required": false,
        "self_weight_included": true,
        "service_dead_load_kn_per_m2": 9.0,
        "service_live_load_kn_per_m2": 4.0,
        "unbalanced_or_lateral_moment_transfer_present": false
    },
    "evidence_review": {
        "all_bottom_bars_continuous": true,
        "centred_concentric_reaction": true,
        "detailing_basis_reference": "FLAT-F0-DETAILING",
        "full_critical_perimeter_available": true,
        "no_punching_reinforcement_provided": true,
        "punching_basis_reference": "FLAT-F0-PUNCHING",
        "qualified_review_required": true,
        "serviceability_acceptance_acknowledged": true,
        "serviceability_acceptance_reference": "FLAT-F0-SERVICEABILITY",
        "splices_present": false,
        "straight_bars_only": true,
        "support_reaction_basis_reference": "FLAT-F0-REACTION"
    },
    "geometry_topology": {
        "all_spans_equal_x": true,
        "all_spans_equal_y": true,
        "analysis_method": "direct_design",
        "centre_to_centre_span_x_mm": 6000.0,
        "centre_to_centre_span_y_mm": 6000.0,
        "column_head_present": false,
        "column_width_x_mm": 500.0,
        "column_width_y_mm": 500.0,
        "columns_offset_from_grid": false,
        "conservative_effective_depth_mm": 260.0,
        "continuous_span_count_x": 3,
        "continuous_span_count_y": 3,
        "drop_present": false,
        "marginal_beam_or_wall_present": false,
        "openings_present": false,
        "overall_depth_mm": 300.0,
        "panel_location": "interior",
        "solid_slab": true
    },
    "identity_source": {
        "geometry_basis_reference": "FLAT-F0-GEOMETRY",
        "identity": {
            "case_id": "FLAT-F0",
            "family_id": "flat_slab",
            "member_id": "FLAT-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        },
        "load_basis_reference": "FLAT-F0-LOAD",
        "material_basis_reference": "FLAT-F0-MATERIAL"
    },
    "materials_reinforcement": {
        "concrete_grade_nmm2": 30,
        "steel_grade_nmm2": 500,
        "uncoated_deformed_bars": true,
        "x": {
            "column_strip_negative_bars": {
                "diameter_mm": 12.0,
                "spacing_mm": 160.0
            },
            "column_strip_positive_bars": {
                "diameter_mm": 10.0,
                "spacing_mm": 200.0
            },
            "middle_strip_negative_bars": {
                "diameter_mm": 10.0,
                "spacing_mm": 200.0
            },
            "middle_strip_positive_bars": {
                "diameter_mm": 10.0,
                "spacing_mm": 200.0
            },
            "support_top_extension_from_face_mm": 1650.0
        },
        "y": {
            "column_strip_negative_bars": {
                "diameter_mm": 12.0,
                "spacing_mm": 160.0
            },
            "column_strip_positive_bars": {
                "diameter_mm": 10.0,
                "spacing_mm": 200.0
            },
            "middle_strip_negative_bars": {
                "diameter_mm": 10.0,
                "spacing_mm": 200.0
            },
            "middle_strip_positive_bars": {
                "diameter_mm": 10.0,
                "spacing_mm": 200.0
            },
            "support_top_extension_from_face_mm": 1650.0
        }
    }
}"""
request = flat_slab.load_json(request_json)
payload = request.model_dump(mode="json")
result = flat_slab.design(request)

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
`flat_slab.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `flat_slab.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['geometry_topology']['openings_present'] = True

try:
    flat_slab.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Python API

Typed request groups are exported from `structural_lib.design.is456.flat_slab` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.flat_slab
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
        - input
        - load
        - load_json
        - design

### Request groups and defaults

`flat_slab.input` takes five keyword-only groups as typed models or mappings.
Saved mappings default `schema_version` to `"regular-interior-flat-slab-input/v1"`.

| Group | Fields |
| --- | --- |
| `identity_source` | Supply `identity.family_id` and `identity.case_id` (1–80 characters). Its optional `member_id`, `story` and `source_reference` default to `None`. Also supply nonempty `geometry_basis_reference`, `material_basis_reference` and `load_basis_reference`. |
| `geometry_topology` dimensions | Supply `centre_to_centre_span_x_mm`, `centre_to_centre_span_y_mm`, `column_width_x_mm`, `column_width_y_mm`, `overall_depth_mm` and `conservative_effective_depth_mm`. Both spans must be equal and both support widths must be equal. Overall depth is at least 125 mm and the effective depth is below it. |
| `geometry_topology` scope | Supply `continuous_span_count_x` and `continuous_span_count_y` as integers of at least three, `analysis_method="direct_design"` and `panel_location="interior"`. Set `all_spans_equal_x`, `all_spans_equal_y` and `solid_slab` true. Set `columns_offset_from_grid`, `drop_present`, `column_head_present`, `marginal_beam_or_wall_present` and `openings_present` false. |
| `actions` | Supply positive `service_dead_load_kn_per_m2`, `service_live_load_kn_per_m2`, `factored_uniform_load_kn_per_m2` and `factored_support_reaction_kn`. Set `self_weight_included`, `identical_full_loading_on_represented_panels` and `load_combination_approved` true. Set `patterned_loading_required` and `unbalanced_or_lateral_moment_transfer_present` false. |
| `materials_reinforcement` | Supply `concrete_grade_nmm2` from the listed M20–M60 grades in steps of 5, `steel_grade_nmm2` of 415 or 500, and `uncoated_deformed_bars=True`. Supply both `x` and `y` groups. |
| Optional `materials_reinforcement.bar_layout` | Supply `top_clear_cover_mm` and `bottom_clear_cover_mm` and set `top_outer_direction` and `bottom_outer_direction` to `"x"` or `"y"`. To include the opposite bottom row at supports, supply a reviewed `bottom_development_and_restraint_reference` covering all continuous bottom bars. |
| Each direction | Supply `column_strip_negative_bars`, `column_strip_positive_bars`, `middle_strip_negative_bars` and `middle_strip_positive_bars`, each with positive `diameter_mm` and `spacing_mm`. Also supply positive `support_top_extension_from_face_mm`. |
| `evidence_review` | Set `straight_bars_only`, `all_bottom_bars_continuous`, `serviceability_acceptance_acknowledged`, `centred_concentric_reaction`, `full_critical_perimeter_available`, `no_punching_reinforcement_provided` and `qualified_review_required` true. Set `splices_present` false. Supply nonempty `detailing_basis_reference`, `serviceability_acceptance_reference`, `support_reaction_basis_reference` and `punching_basis_reference`. |

## Compatibility and evidence

The REST route at
`/api/v1/design/flat-slab/regular-interior` takes flat-slab geometry,
materials, actions and review evidence as validated JSON. Send dimensions,
loads and reactions as finite numbers, span counts as integers, and review
choices as booleans. Send `bar_layout` at the top level for HTTP.
Omitting the layout checks periodic tension steel at the declared depth.
With a layout, the outer bars sit at clear cover and the inner bars clear
the largest crossing bar on that face. The shallower of the reviewed depth
and the applicable physical depths governs span/depth and punching.

### Check a supplied layout

The optional example continues the recipe above. The reference stands for a
synthetic assumption about the whole bottom mat. A project needs its own review.

```python
q = json.loads(request_json)
q["materials_reinforcement"]["bar_layout"] = {
    "top_clear_cover_mm": 20, "bottom_clear_cover_mm": 20,
    "top_outer_direction": "x", "bottom_outer_direction": "y",
    "bottom_development_and_restraint_reference": "EXAMPLE-BOTTOM-MAT",
}
checked = flat_slab.design(flat_slab.load(q))
region = checked.calculation.reinforcement.x.column_strip_negative
actual = region.provided_check.supplied_flexure
print(region.status, actual.tension_face, actual.effective_depth_mm)
print(actual.strain_passed, actual.resistance_knm_per_m)
```

Check the aggregate status before using any region. An unresolved bottom
review or top bars reaching midspan hold a positioned check. Established
failures govern. See [FS1 decisions and limits](../../verification/india-2-flat-family-acceptance-evidence.md#fs1).
Recompute saved requests. The sizing neutral axis describes demand. The
supplied flexure result reports actual equilibrium per metre. A failed
strain check withholds resistance. Punching and reviewed span/depth can
fail separately.
See the [HAND-01 arithmetic and replay](../../verification/india-2-flat-family-acceptance-evidence.md#independent-benchmark-replay).

- Maintained calculation owner: `structural_lib.services.flat_slab_api.design_regular_interior_flat_slab_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: normalized data + independent arithmetic + wrapper parity
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.33.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
