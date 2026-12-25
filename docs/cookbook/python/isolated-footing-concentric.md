---
owner: Main Agent
status: active
last_updated: 2026-12-19
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Isolated Footing Concentric

Journey: `is456.isolated-footing.concentric/v1`
Request: `concentric-isolated-footing-input/v1`
Result: `family-design-result/v1 + structural-result-envelope/v2`
Errors: `input-issue/v1 + structural-problem/v1`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import isolated_footing

request_json = r"""{
    "actions": {
        "allowable_soil_pressure_kpa": 200.0,
        "factored_axial_load_kn": 1200.0,
        "service_axial_load_kn": 800.0
    },
    "evidence_review": {
        "allowable_soil_pressure_is_externally_approved": true,
        "cover_exposure_basis": "approved severe footing schedule",
        "cover_exposure_basis_is_approved": true,
        "effective_supporting_area_basis": "largest_frustum_1v_2h",
        "effective_supporting_area_is_approved": true,
        "effective_supporting_area_mm2": 640000.0,
        "effective_supporting_area_origin": "provided",
        "qualified_review_required": true
    },
    "geometry_topology": {
        "column_length_mm": 400.0,
        "column_width_mm": 400.0,
        "effective_depth_offset_length_mm": 100.0,
        "effective_depth_offset_width_mm": 100.0,
        "footing_type": "ISOLATED_SQUARE",
        "maximum_overall_thickness_mm": 500.0,
        "minimum_overall_thickness_mm": 500.0,
        "thickness_increment_mm": 50.0
    },
    "identity_source": {
        "allowable_soil_pressure_origin": "verified",
        "allowable_soil_pressure_source_reference": "GEO-REPORT-001",
        "factored_load_combination_id": "ULS-GRAVITY-01",
        "identity": {
            "case_id": "ISO-F0",
            "family_id": "isolated_footing",
            "member_id": "ISO-F0",
            "source_reference": "LIB-PRO-013-F0",
            "story": "F0"
        },
        "service_load_basis": "includes_footing_self_weight_and_overburden",
        "service_load_combination_id": "SLS-GRAVITY-01",
        "service_load_origin": "provided"
    },
    "materials_reinforcement": {
        "available_dowel_development_length_into_column_mm": 1000.0,
        "available_dowel_development_length_into_footing_mm": 1000.0,
        "bottom_bar_end_arrangement": "straight",
        "column_concrete_fck_nmm2": 25.0,
        "column_longitudinal_bar_diameter_mm": 20.0,
        "dowel_bar_type": "deformed",
        "dowel_count": 4,
        "dowel_diameter_mm": 20.0,
        "footing_bottom_bar_type": "deformed",
        "footing_concrete_fck_nmm2": 25.0,
        "lower_bottom_bar_direction": "L",
        "nominal_cover_mm": 50.0,
        "nominal_max_aggregate_size_mm": 20.0,
        "permitted_bottom_bar_diameters_mm": [
            12,
            16,
            20,
            25,
            32
        ],
        "steel_fy_nmm2": 415.0,
        "upper_bottom_bar_direction": "B"
    }
}"""
request = isolated_footing.load_json(request_json)
payload = request.model_dump(mode="json")
result = isolated_footing.design(request)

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
`isolated_footing.load_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `isolated_footing.load`.

## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
invalid_payload['evidence_review']['allowable_soil_pressure_is_externally_approved'] = False

try:
    isolated_footing.load(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

## Review outcomes and bent bars

Start from the copy-paste recipe above. The first variant demonstrates an
evaluated transfer failure alongside a HOLD for unequal effective depths.
The second supplies a reviewed 90-degree bend that fits each bar
individually. The two layers clash at all four corners. Missing dowel
information leaves the dowel check open alongside this failure.

```python
held_depth = json.loads(request_json)
held_depth["geometry_topology"]["effective_depth_offset_width_mm"] = 95.0
held_depth["materials_reinforcement"]["dowel_diameter_mm"] = 10.0
failed = isolated_footing.design(isolated_footing.load(held_depth))
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.failed_checks == ("load_transfer",)
assert failed.calculation.depth_candidates[0].structural_status == "HOLD"

bent = json.loads(request_json)
bent["materials_reinforcement"]["bottom_bar_end_arrangement"] = "bend_90"
held_bend = isolated_footing.design(isolated_footing.load(bent))
assert held_bend.engineering_status.value == "HOLD"

bent["materials_reinforcement"].update(
    bend_internal_radius_mm=24.0,
    extension_after_bend_mm=144.0,
)
bent["evidence_review"].update(
    bend_geometry_source_reference="example-only:reviewed-bend",
    bend_geometry_source_is_approved=True,
)
checked = isolated_footing.design(isolated_footing.load_json(json.dumps(bent)))
assert checked.engineering_status.value == "FAIL"
assert checked.calculation.detailing_status == "FAIL"
assert checked.calculation.detailing.cage.clashing_corners == 4
assert checked.calculation.detailing.cage.end_gap_upper_mm < 0
assert checked.calculation.dowel_path_check.holds == ("DOWEL_PATH_MISSING",)
lower = checked.calculation.detailing.lower
assert lower.end_anchorage.arrangement == "bend_90"
assert lower.total_bar_length_mm > lower.straight_bar_length_mm
```

The bend above belongs to the bottom mat. To try a different dowel layout
with the original straight mat, start again from the saved input. This
synthetic example assumes qualified review of axial compression, contact
laps, restraint, placement and the simultaneous splices.

```python
option = json.loads(request_json)
option["materials_reinforcement"].update(
    mat_transverse_tolerance_mm=0.0,  # Synthetic nominal positions only
    dowel_count=12, dowel_diameter_mm=10.0,
    available_dowel_development_length_into_footing_mm=410.0,
    dowel_path=dict(
        arrangement="straight", stress_basis="compression",
        footing_straight_mm=410.0, column_overlap_mm=950.0,
        column_height_mm=1100.0, column_cover_mm=50.0,
        review_reference="example-only:compression-contact-laps",
    ),
)
trial = isolated_footing.design(isolated_footing.load(option))
assert trial.engineering_status.value == "PASS"
assert trial.calculation.dowel_path_check.mat_clearance_mm == 16.0
print(trial.calculation.depth_candidates[0].bottom_steel_mass_kg)
```

Read `trial.calculation.detailing.cage` alongside `dowel_path_check`.
The outside rows of the default `mat_grid="edge"` have no spare transverse
cover. On a square pad, `mat_grid="equal_cells"` puts the first axis half
a pitch from the edge. Recalculate after changing the grid. Reported
`end_gap_lower_mm` and `end_gap_upper_mm` bracket the nominal surface
gap for raised ends. Intended main crossings are counted separately.

Supply `mat_transverse_tolerance_mm` in mm for independent sideways motion
of each rigid bar. Tied elevations, longitudinal end planes and the dowel
region stay fixed. Omission holds placement. Zero checks nominal positions
only. Positive values test cover, both pitch limits and returns. Shape,
vertical and erection tolerances need separate evidence. Compare costs
only for passing trials and rerun saved requests on this build.

For a 90-degree dowel, supply `arrangement="bend_90"`, the straight leg to
the tangent, `inside_radius_mm`, `tail_mm`, `reviewed_min_radius_mm`,
`reviewed_min_tail_mm` and `bend_reference`. A reduced
`compression_stress_nmm2` needs an explicit design basis. Keep
`stress_basis="full_tension"` for the full tensile development check.
The [path assumptions and scope](../../verification/india-1c-isolated-footing-workflow-evidence.md#f1)
must hold. Recompute saved inputs and check the overall status before
using quantities. A passing example confers no project approval.

## Python API

Typed request groups are exported from `structural_lib.design.is456.isolated_footing` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

::: structural_lib.design.is456.isolated_footing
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

`isolated_footing.input` takes five keyword-only groups as typed models or
mappings. A full saved mapping defaults `schema_version` to
`"concentric-isolated-footing-input/v1"`.

| Group | Fields |
| --- | --- |
| `identity_source` identity | Supply `identity.family_id` and `identity.case_id` (1–80 characters). Its optional `member_id`, `story` and `source_reference` default to `None`. Member and storey allow 1–80 characters and source reference allows 1–240. |
| `identity_source` inputs | Supply `service_load_combination_id`, `factored_load_combination_id` and `allowable_soil_pressure_source_reference`. Set `service_load_basis` to `includes_footing_self_weight_and_overburden`. Set `service_load_origin` and `allowable_soil_pressure_origin` to `provided`, `assumed` or `verified`. An otherwise passing result with an assumed basis retains a HOLD. |
| `geometry_topology` | Supply `footing_type` as `ISOLATED_SQUARE` or `ISOLATED_RECTANGULAR`. Supply positive `column_length_mm`, `column_width_mm`, `thickness_increment_mm`, `effective_depth_offset_length_mm` and `effective_depth_offset_width_mm`. Supply `minimum_overall_thickness_mm` and `maximum_overall_thickness_mm` at least 150 mm, with maximum at least minimum. Subtract each offset from the overall thickness to get effective depth. Unequal analysis depths are held. |
| `actions` | Supply positive `service_axial_load_kn` and `factored_axial_load_kn` for the declared combinations, and `allowable_soil_pressure_kpa` for bearing. The service load sizes the plan and the factored load governs structural checks. The caller supplies allowable pressure consistent with its load basis. |
| `materials_reinforcement` transfer | Supply `footing_concrete_fck_nmm2` from 15 to 40, positive `column_concrete_fck_nmm2` and `steel_fy_nmm2`, positive integer `dowel_count`, and positive `dowel_diameter_mm` and `column_longitudinal_bar_diameter_mm`. Supply the available lengths `available_dowel_development_length_into_footing_mm` and `available_dowel_development_length_into_column_mm`, and `dowel_bar_type` as `deformed` or `plain`. |
| `materials_reinforcement.dowel_path` | Supply a reviewed two-row contact lap. Declared lengths cap the available lengths. Omitting the route retains HOLD unless a failure governs. |
| `materials_reinforcement` bottom steel | Supply positive `nominal_cover_mm` and `nominal_max_aggregate_size_mm`, different `lower_bottom_bar_direction` and `upper_bottom_bar_direction` from `L` and `B`, a nonempty `permitted_bottom_bar_diameters_mm` list of integers, and `footing_bottom_bar_type` as `deformed` or `plain`. Supply `bottom_bar_end_arrangement` from `straight`, `bend_90`, `u_hook_180`, `bend_135` or `mechanical`. The last two retain detailing HOLD. For a supported bend or hook, supply positive `bend_internal_radius_mm` and `extension_after_bend_mm`, which default to `None`. |
| `evidence_review` | Supply `allowable_soil_pressure_is_externally_approved=True`, positive `effective_supporting_area_mm2`, `effective_supporting_area_basis="largest_frustum_1v_2h"`, and `effective_supporting_area_origin` from `provided`, `assumed` or `verified`. Supply `effective_supporting_area_is_approved=True`, nonempty `cover_exposure_basis`, `cover_exposure_basis_is_approved=True` and `qualified_review_required=True`. For a supported bend or hook, supply `bend_geometry_source_reference` and `bend_geometry_source_is_approved=True`. Their defaults are `None` and `False`. |

## Compatibility and evidence

The flat request at
`/api/v1/design/footing/isolated/concentric` uses finite JSON numbers,
strict integer bar counts and explicit JSON Boolean review fields. It uses
`service_axial_load_kN`, `factored_axial_load_kN`, `allowable_soil_pressure_kPa`,
`effective_supporting_area_A1_mm2`, `column_L_mm`, `column_B_mm`,
`effective_depth_offset_L_mm` and `effective_depth_offset_B_mm` for the
corresponding grouped fields above. The scalar Python and HTTP interfaces
allow a strength-only request. With the detailing inputs omitted they can
return calculation PASS and aggregate HOLD. Both default `dowel_bar_type`
to `deformed`.

Use the [independent square-footing checks](../../verification/india-1c-isolated-footing-workflow-evidence.md#independent-replay)
for the bearing, flexure, provided-steel shear, punching and transfer examples.

::: structural_lib.services.footing_api
    options:
      show_root_heading: false
      show_signature_annotations: true
      members:
        - ConcentricIsolatedFootingInput
        - design_concentric_isolated_footing_is456

- Maintained calculation owner: `structural_lib.services.footing_api.design_concentric_isolated_footing_is456`
- Result consumer: `to_dict() -> finite JSON + structural-result-envelope/v2`
- Evidence class: independent arithmetic + wrapper parity + generated regression
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

Replay this recipe with a local build of source package version `0.34.0`.
Use the [release guide](../../getting-started/release-status.md) for the public
package. Results require qualified review.
