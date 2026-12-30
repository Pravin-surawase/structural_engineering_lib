#!/usr/bin/env python3
"""Generate or check the public family cookbook and API references."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import inspect
import json
import runpy
import sys
import tomllib
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib.utils import REPO_ROOT

PYTHON_ROOT = REPO_ROOT / "Python"
COOKBOOK_ROOT = REPO_ROOT / "docs/cookbook/python"
REFERENCE_PATH = REPO_ROOT / "docs/reference/family-facade-contracts.md"
INDEX_PATH = COOKBOOK_ROOT / "family-facades.md"
PROJECT_VERSION = str(
    tomllib.loads((PYTHON_ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
        "project"
    ]["version"]
)


def _recipe_specs() -> tuple[Any, ...]:
    namespace = runpy.run_path(
        str(REPO_ROOT / "scripts/verify_lib_pro_013_f0_family_artifact.py")
    )
    return namespace["recipe_specs"]()


def _request_type(path: str) -> type[Any]:
    module_name, _, name = path.rpartition(".")
    return getattr(importlib.import_module(module_name), name)


def _schema_hash(schema: Mapping[str, Any]) -> str:
    payload = json.dumps(schema, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode()).hexdigest()


def _title(journey_id: str) -> str:
    words = (
        journey_id.removeprefix("is456.")
        .removesuffix("/v1")
        .replace(".", " ")
        .replace("-", " ")
        .split()
    )
    return " ".join(word.upper() if word == "is456" else word.title() for word in words)


def _python_assignment(path: tuple[str, ...], value: Any) -> str:
    target = "invalid_payload" + "".join(f"[{part!r}]" for part in path)
    return f"{target} = {value!r}"


_CONTINUOUS_SLAB_RERUN = """## Rerun affected 0.31.0 results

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

"""


def _continuous_slab_width_example() -> str:
    evidence = REPO_ROOT / "docs/verification/library-0311-s1-continuous-slab.json"
    frozen = json.loads(evidence.read_text(encoding="utf-8"))
    case = next(
        case
        for case in frozen["built_in"]["cases"]
        if case["id"] == "SLAB-01-DEFICIENT"
    )
    widths = tuple(case["widths_mm"])
    updates = []
    for group, fields in case["request_overrides"].items():
        arguments = "".join(
            f"    {name}={value!r},\n" for name, value in fields.items()
        )
        updates.append(f'challenge["{group}"].update(\n{arguments})')
    update_code = "\n".join(updates)
    expected = case["expected_at_each_width"]
    required = expected["positive_governing_steel_mm2_per_m"]
    provided = expected["positive_provided_steel_mm2_per_m"]
    status = expected["engineering_status"]
    output = "\n".join(
        f"{width} mm: {status}, {required:.3f} required, {provided:.3f} provided (mm²/m)"
        for width in widths
    )
    positive_moment = expected["positive_moment_knm_per_m"]
    negative_moment = expected["negative_moment_knm_per_m"]
    shear = expected["shear_kn_per_m"]
    return f"""## Corrected strip-width example

Run this block after the passing recipe above, using source that includes the
0.31.1 correction. The modified loads, section and positive bars produce a
steel shortfall.

```python
challenge = json.loads(request_json)
{update_code}

for width_mm in {widths}:
    challenge["geometry"]["strip_width_mm"] = width_mm
    request = slab.load_continuous_one_way_json(json.dumps(challenge))
    checked = slab.design_continuous_one_way(request)
    steel = checked.calculation.positive_reinforcement
    print(
        f"{{width_mm}} mm: {{checked.engineering_status.value}}, "
        f"{{steel.governing_required_mm2_per_m:.3f}} required, "
        f"{{steel.provided_mm2_per_m:.3f}} provided (mm²/m)"
    )
```

The corrected calculation prints the following output.

```text
{output}
```

At every width the positive moment is {positive_moment:g} kN·m/m, the negative moment
magnitude is {negative_moment:.2f} kN·m/m and the end shear is {shear:g} kN/m.
Use the 1,000 mm recipe above as the passing control. A completed `FAIL`
means the input was evaluated and a check failed. See the
[frozen slab cases](../../verification/library-0311-s1-continuous-slab.json).

"""


def _one_way_slab_input_groups(*, continuous: bool) -> str:
    constructor = "input_continuous_one_way" if continuous else "input_one_way"
    schema = (
        "continuous-one-way-slab-input/v1" if continuous else "one-way-slab-input/v1"
    )
    geometry = (
        " Supply integer `number_of_spans` at least 3, "
        "`maximum_span_variation_percent` from 0 through 15, "
        "and `uniform_cross_section_acknowledged=True`."
        if continuous
        else ""
    )
    actions = (
        "Supply nonnegative `factored_dead_and_fixed_imposed_load_kn_per_m2` and "
        "`factored_nonfixed_imposed_load_kn_per_m2` with a positive sum. "
        "Choose `positive_location` from `end_span_positive`, `interior_span_positive`; "
        "`negative_location` from `next_to_end_support_negative`, `other_interior_support_negative`; "
        "and `shear_location` from `end_support`, `next_to_end_support_outer`, "
        "`next_to_end_support_inner`, `other_interior_support`. "
        "Supply `substantially_uniform_load_acknowledged=True` and "
        "`redistribution_applied=False`."
        if continuous
        else "Supply positive `factored_area_load_kn_per_m2` for one already-factored UDL."
    )
    reinforcement = (
        "`positive_bar_diameter_mm`, `positive_bar_spacing_mm`, "
        "`negative_bar_diameter_mm`, `negative_bar_spacing_mm`,"
        if continuous
        else "`main_bar_diameter_mm`, `main_bar_spacing_mm`,"
    )
    return f"""### Request groups and defaults

`slab.{constructor}` takes six required keyword-only groups as typed models
or mappings. The full mapping's optional `schema_version` defaults to
`"{schema}"`.

| Group | Fields |
| --- | --- |
| `identity` | Supply nonempty `family_id` and `case_id` up to 80 characters. Optional `member_id` and `story` allow up to 80 characters, and `source_reference` allows up to 240. All three default to `None`. |
| `geometry` | Supply positive `short_effective_span_mm`, `long_effective_span_mm`, `thickness_mm`, `effective_depth_mm` and `strip_width_mm`. Use the actual effective spans and depth below the thickness. The larger span must exceed twice the smaller span.{geometry} |
| `actions` | {actions} |
| `materials` | Supply `fck_nmm2` from 20 to 40 and `fy_nmm2` of 250, 415 or 500. |
| `reinforcement` | Supply positive {reinforcement} `distribution_bar_diameter_mm` and `distribution_bar_spacing_mm`. |
| `serviceability_evidence` | Supply positive `reviewed_base_span_depth_limit` and `reviewed_aggregate_modification_factor`, nonempty `serviceability_limit_source_reference` and `qualified_serviceability_acceptance_reference`, and both `serviceability_limit_source_is_approved=True` and `qualified_serviceability_acceptance_acknowledged=True`. These fields record the caller's review basis. |

Run this block after the passing recipe to build the same request from typed groups.

```python
rebuilt = slab.{constructor}(
    identity=request.identity,
    geometry=request.geometry,
    actions=request.actions,
    materials=request.materials,
    reinforcement=request.reinforcement,
    serviceability_evidence=request.serviceability_evidence,
)
assert rebuilt == request
```

"""


_TWO_WAY_SLAB_INPUT_GROUPS = """### Request groups and defaults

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

"""


_FLAT_SLAB_INPUT_GROUPS = """### Request groups and defaults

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

"""


_ISOLATED_FOOTING_INPUT_GROUPS = """### Request groups and defaults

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

"""


def _page(workflow: Any, recipe: Any) -> str:
    alias = workflow.module.rsplit(".", 1)[-1]
    payload = json.dumps(recipe.payload, indent=4, sort_keys=True, allow_nan=False)
    members = list(
        dict.fromkeys(workflow.constructor.split("/") + workflow.operation.split("/"))
    )
    related_workflow = ""
    if workflow.journey_id == "is456.column.supplied-steel-check/v1":
        members.extend(
            (
                "load_layered_section",
                "layered_section_response",
                "load_interaction_slice",
                "check_interaction_slice",
                "render_interaction_slice_html",
                "load_four_corner_member",
                "check_four_corner_member",
                "render_four_corner_member_html",
                "load_tied_rectangular_member",
                "check_tied_rectangular_member",
                "render_tied_rectangular_member_html",
                "load_positioned_rectangular_member",
                "check_positioned_rectangular_member",
                "render_positioned_rectangular_member_html",
                "load_slender_rectangular_member",
                "check_slender_rectangular_member",
                "render_slender_rectangular_member_html",
                "render_slender_rectangular_member_svg",
                "load_circular_member",
                "check_circular_member",
                "render_circular_member_html",
                "render_circular_member_svg",
                "load_column_catalogue",
                "select_column_from_catalogue",
                "render_column_catalogue_html",
                "render_column_catalogue_svg",
                "load_column_member_detailing",
                "check_column_member_detailing",
                "render_column_member_detailing_html",
                "render_column_member_detailing_svg",
                "render_column_member_bbs_csv",
            )
        )
        related_workflow = (
            "For prescribed neutral-axis depth with depth-wise bar groups, use the "
            "[layered section guide](layered-column-section.md). For physical bar centres "
            "and signed moments at one axial force, use the "
            "[interaction slice guide](column-interaction-slice.md).\n\n"
            "For four equal physical corner bars and actual closed ties, use the "
            "[four-corner member guide](column-four-corner-member-check.md).\n\n"
            "For eight equal bars or either orientation of a six-bar cage, use the "
            "[tied rectangular column guide](column-four-corner-member-check.md#six-and-eight-bar-tied-rectangles).\n\n"
            "For larger or asymmetric mixed-diameter cages with aligned links, see the "
            "[positioned rectangular column guide](column-four-corner-member-check.md#positioned-mixed-bar-rectangles).\n\n"
            "For axis-specific restraint and slenderness using those actual cages, see the "
            "[slender rectangular column guide](column-four-corner-member-check.md#slender-rectangular-columns-with-actual-bars).\n\n"
            "For short circular cages with closed rings or spirals, see the "
            "[circular column guide](circular-column-member-check.md).\n\n"
            "To select a short eight-bar rectangle from approved sizes, bars and ties, see the "
            "[column catalogue guide](column-catalogue-selection.md).\n\n"
            "For supplied column shear, tie zones, end development and schedules, see the "
            "[column member detailing guide](column-member-detailing.md).\n\n"
        )
    engineering_failure = ""
    beam_input_api = ""
    beam_strength_example = ""
    if workflow.journey_id == "is456.beam.design/v1":
        members = tuple(name for name in members if name != "input")
        beam_strength_example = _beam_strength_example()
        beam_input_api = """::: structural_lib.design.is456.beam.input
    options:
      docstring_style: google
      show_source: false

"""
        engineering_failure = """## Engineering `FAIL` example
```python
failed_payload = dict(payload)
failed_payload["actions"] = dict(payload["actions"], mu_knm=2000.0)
failed = beam.design(beam.load(failed_payload))
assert failed.engineering_status.value == "FAIL"
assert failed.to_dict()["envelope"]["overall_status"] == "FAIL"
```

This is valid intake and a completed calculation. It must not be represented as
an exception, HTTP failure, or professional acceptance.

"""
    api_members = "\n".join(f"        - {name}" for name in members)
    last_updated = "2026-08-28"
    input_groups = ""
    if workflow.journey_id == "is456.beam.design/v1":
        last_updated = "2026-12-18"
        input_groups = _beam_input_groups()
    elif workflow.journey_id == "is456.column.supplied-steel-check/v1":
        last_updated = "2026-12-08"
        input_groups = """### Supplied-steel request fields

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

"""
    elif workflow.journey_id == "is456.torsion.design/v1":
        last_updated = "2026-12-08"
        input_groups = """`torsion.input(*, identity, geometry, actions, materials, reinforcement)`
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

"""
    rerun_note = ""
    corrected_example = ""
    transport_notes = ""
    replay_guidance = (
        f"Replay this recipe with a local build of source package version `{PROJECT_VERSION}`.\n"
        "Use the [release guide](../../getting-started/release-status.md) for the public\n"
        "package. Results require qualified review."
    )
    if workflow.journey_id == "is456.slab.one-way/v1":
        last_updated = "2026-12-08"
        input_groups = _one_way_slab_input_groups(continuous=False)
        transport_notes = """The scalar Python service and the HTTP routes at
`/api/v1/design/slab/one-way` and `/api/v1/design/slab/one-way/complete`
default `strip_width_mm` to 1,000 mm. The grouped Python request requires it.
The flexure-and-bars route accepts fck 20–80 N/mm². The complete workflow
includes the shear table and accepts fck 20–40 N/mm².
The completed check uses the smaller span for flexure, shear and
the reviewed span-to-depth comparison. Send HTTP quantities as finite JSON
numbers and approval choices as JSON booleans.

For the bounded direct deflection and crack checks, see the
[direct slab service guide](slab-direct-service.md).

::: structural_lib.services.slab_api
    options:
      show_root_heading: false
      show_signature_annotations: true
      members:
        - design_one_way_slab_is456
        - design_complete_one_way_slab_is456

"""
    elif workflow.journey_id == "is456.slab.continuous-one-way/v1":
        last_updated = "2026-12-08"
        input_groups = _one_way_slab_input_groups(continuous=True)
        rerun_note = _CONTINUOUS_SLAB_RERUN
        corrected_example = _continuous_slab_width_example()
        engineering_failure = """## Flexural capacity failure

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

"""
        transport_notes = """The scalar Python and HTTP services use the smaller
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

"""
    elif workflow.journey_id == "is456.slab.two-way/v1":
        last_updated = "2026-12-08"
        input_groups = _TWO_WAY_SLAB_INPUT_GROUPS
        engineering_failure = """## Compare restrained and free-to-lift corners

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

"""
        transport_notes = """The scalar panel functions and their HTTP routes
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

"""
    elif workflow.journey_id == "is456.flat-slab.regular-interior/v1":
        last_updated = "2026-12-19"
        input_groups = _FLAT_SLAB_INPUT_GROUPS
        transport_notes = """The REST route at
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

"""
    elif workflow.journey_id == "is456.isolated-footing.concentric/v1":
        last_updated = "2026-12-19"
        input_groups = _ISOLATED_FOOTING_INPUT_GROUPS
        engineering_failure = """## Review outcomes and bent bars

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

"""
        transport_notes = """The flat request at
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

"""
    elif workflow.journey_id in (
        "is456.combined-footing.symmetric/v1",
        "is456.strap-footing.property-line/v1",
    ):
        last_updated = "2026-12-08"
        input_groups = _five_group_input_reference(
            workflow.request_type,
            alias,
            notes=_FOOTING_SYSTEM_INPUT_NOTES,
        )
        engineering_failure = f"""## Gross bearing failure

Starting from the original example, reduce the allowable gross service bearing
pressure to 100 kN/m². The supplied geometry, loading and review basis are
otherwise identical.

```python
bearing_payload = json.loads(request_json)
bearing_payload["actions"]["allowable_gross_bearing_pressure_kn_per_m2"] = 100.0
failed = {alias}.design({alias}.load(bearing_payload))
assert failed.intake_status.value == "VALID"
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.qualified_review_required
```

"""
        transport_notes = _FOOTING_SYSTEM_TRANSPORT[alias]
    elif workflow.journey_id in (
        "is456.wall.braced-axial/v1",
        "is456.staircase.straight-flight/v1",
    ):
        last_updated = "2026-12-08"
        input_groups = _five_group_input_reference(workflow.request_type, alias)
        engineering_failure = _WALL_STAIRCASE_EXAMPLES[alias]
        transport_notes = _WALL_STAIRCASE_TRANSPORT[alias]
    elif workflow.journey_id == "is456.deep-beam.simply-supported/v1":
        last_updated = "2026-12-30"
        input_groups = _five_group_input_reference(workflow.request_type, alias)
        engineering_failure = _DEEP_BEAM_EXAMPLES
        transport_notes = _DEEP_BEAM_TRANSPORT
    if workflow.journey_id == "is456.combined-footing.symmetric/v1":
        last_updated = "2026-12-20"
        related_workflow += """## Check supplied rows in source

Recompute earlier requests with the corrected source. Published 0.33.0
predates CF1. The original example checks periodic steel at the approved
common depth. It fails the full-stress straight anchorage check. Only
700 mm fit beyond the outer column face after cover, below 725 mm
required. The 800 mm declaration cannot increase that length.

For uniform straight rows at cover, set the outer bottom direction. Each
pitch is a maximum. The two bottom rows touch at crossings. The example
below retains the original anchorage failure after resolving the rows.

```python
placed = json.loads(request_json)
placed["materials_reinforcement"]["bottom_outer_layer"] = "longitudinal"
pad = combined_footing.measure(combined_footing.load(placed))
strength = pad.result.calculation.strength
strip = strength.transverse_flexure
assert strength.placement.bottom_outer_layer == "longitudinal"
assert strip.layout_width_mm == 6000 and strip.design_width_mm == 1000
assert strip.supplied_flexure.strain_passed
assert not strength.bottom_longitudinal_flexure.anchorage_is_safe
assert pad.result.engineering_status.value == "FAIL" and pad.cost is None
```

For a different drawing supply all three counts and their effective
depths from the compression face instead. Do not combine these inputs.
A periodic result without counts has no measured steel or price.
[Compare CF1 and F2](../../getting-started/python-quickstart.md#measure-a-footing-and-compare-depths).

A failed strain check withholds usable resistance. Read the overall
decision and the separate pressure, shear, punching and transfer checks.
The [CF1 comparison](../../verification/footing-system-reference-replay.md#cf1)
explains conditional depths, signed regions and the 168 earlier requests.
HTTP callers put the same six fields in `footing.reinforcement`.

"""
    if workflow.journey_id.startswith("is456.slab."):
        last_updated = "2026-12-19"
        if workflow.journey_id == "is456.slab.one-way/v1":
            related_workflow += """## Supplied strip in source

Use a matching source build for this check. Recompute saved inputs from
older builds. The published 0.33.0 package predates the correction.

```python
from structural_lib.design.is456 import slab

for pitch in (100, 125):
    checked = slab.check_strip(
        bars=slab.ProvidedSlabBars(diameter_mm=12, spacing_mm=pitch),
        thickness_mm=150, clear_cover_mm=20,
        fck_n_per_mm2=20, fy_n_per_mm2=500,
        moment_knm_per_m=9.8,
    )
    print(pitch, checked.strain_passed, checked.resistance_knm_per_m)
```

Ø12 at 100 mm fails the tensile strain check. Its usable resistance is
`None`. At 125 mm it clears that check with 39.75 kN·m/m resistance.
This is singly reinforced bending only. Supply the actual tension layer,
measuring effective depth from the compression face. Alternatively, give
clear distance to that layer from the tension face, including any crossing
bars. A positive signed moment selects the bottom layer and a negative
moment selects the top. Check the relevant minimum steel, spacing,
support, anchorage, shear and service conditions separately.

The family result retains `supplied_flexure` on the active bar check.
The [worked comparison](../../verification/is456-slab-evidence.md#supplied-strip)
explains equilibrium, force rounding and limits.

"""
        else:
            related_workflow += """## Supplied reinforcement in source

Recompute older requests. Inspect `supplied_flexure` on each active moment
region for the actual tensile strain and usable resistance. Use the matching
face and directional depth. Nominal distribution and zero-moment checks
remain separate. See the [single-strip example](slab-one-way.md#supplied-strip-in-source)
and [numerical evidence](../../verification/is456-slab-evidence.md#supplied-strip).

"""
    return f'''---
owner: Main Agent
status: active
last_updated: {last_updated}
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# {_title(workflow.journey_id)}

Journey: `{workflow.journey_id}`
Request: `{workflow.request_contract}`
Result: `{workflow.result_contract}`
Errors: `{workflow.error_contract}`

This recipe constructs caller-supplied data and delegates to the maintained
calculation owner. It does not infer loads, geometry, topology, soil data,
evidence, review inputs, or professional acceptance.

{rerun_note}## Copy-paste recipe

```python
import json

from structural_lib.design.is456 import {alias}

request_json = r"""{payload}"""
request = {alias}.{recipe.loader}_json(request_json)
payload = request.model_dump(mode="json")
result = {alias}.{recipe.operation}(request)

print(result.intake_status)
print(result.calculation_status)
print(result.engineering_status)  # expected: {recipe.expected_engineering_status}
print(json.dumps(result.to_dict(), allow_nan=False, sort_keys=True))
```

`PASS`, `FAIL`, and `HOLD` are engineering/review outcomes for valid intake.
They are not interchangeable with `InputContractError`.

The JSON loader accepts text or UTF-8 bytes (including a byte-order mark),
rejects duplicate fields and non-finite numbers, and preserves field issue
paths. For a saved request, use
`{alias}.{recipe.loader}_json(Path("request.json").read_bytes())` after importing
`Path` from `pathlib`. Existing Python mappings use `{alias}.{recipe.loader}`.

{corrected_example}## Rejected-input example

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
{_python_assignment(recipe.invalid_path, recipe.invalid_value)}

try:
    {alias}.{recipe.loader}(invalid_payload)
except InputContractError as error:
    print([issue.to_dict() for issue in error.issues])
```

{engineering_failure}{beam_strength_example}{related_workflow}## Python API

Typed request groups are exported from `{workflow.module}` alongside the
operations below. Mapping inputs remain supported for JSON/HTTP callers.
This reference follows the current source; JSON loaders, newly added builders,
and group imports require its matching build rather than an older published wheel.

{beam_input_api}::: {workflow.module}
    options:
      docstring_style: numpy
      show_root_heading: false
      show_signature_annotations: true
      members:
{api_members}

{input_groups}## Compatibility and evidence

{transport_notes}- Maintained calculation owner: `{workflow.compatibility_owner}`
- Result consumer: `{workflow.consumer_contract}`
- Evidence class: {workflow.evidence_class}
- Exact signatures, units, enums, field decisions, and status guidance:
  [family facade contracts](../../reference/family-facade-contracts.md)

{replay_guidance}
'''


def _index(workflows: tuple[Any, ...], recipes: dict[str, Any]) -> str:
    rows = "\n".join(
        f"| `{workflow.journey_id}` | [{_title(workflow.journey_id)}]({Path(workflow.cookbook_path).name}) | "
        f"`{recipes[workflow.journey_id].expected_engineering_status}` |"
        for workflow in workflows
    )
    return f"""---
owner: Main Agent
status: active
last_updated: 2026-08-28
doc_type: guide
complexity: intermediate
tags: [canonical-api, family-facades, lib-pro-012-r0]
---

# Canonical IS 456 Family Facades

These 13 copy-paste journeys are generated from the frozen facade registry and
the exact-wheel recipe owner. Every page uses strict grouped intake, the common
structured error boundary, the maintained calculation owner, and finite JSON
result consumption.

| Journey | Recipe | Valid recipe outcome |
|---|---|---|
{rows}

The non-PASS recipes intentionally exercise engineering and review outcomes.
Intake errors raise `InputContractError`.

In the development source, use [one summary for all 13 recipes](../../getting-started/python-quickstart.md#check-supplied-bars-in-the-development-source).
The source example also shows how to size one section, check existing bars,
keep governing rows and rerun a saved request.

For IS 13920, use the [ductile joint and frame-cut guide](ductile-interior-joint.md).

See [family facade contracts](../../reference/family-facade-contracts.md) for
generated signatures, schema identities, units, enums, structured issues, and
status guidance. Replay all pages against an exact wheel with:

```bash
./scripts/python_runtime.sh scripts/verify_lib_pro_012_r0_external_preview.py --wheel dist/structural_lib_is456-*.whl
```

The source package version is `{PROJECT_VERSION}`. Use the
[release guide](../../getting-started/release-status.md) for the public package.
Results require qualified review.
"""


def _resolve(node: Mapping[str, Any], root: Mapping[str, Any]) -> Mapping[str, Any]:
    current = node
    if "$ref" in current:
        value: Any = root
        for part in str(current["$ref"])[2:].split("/"):
            value = value[part]
        if isinstance(value, Mapping):
            return _resolve(value, root)
    alternatives = current.get("anyOf")
    if isinstance(alternatives, list):
        non_null = [
            item
            for item in alternatives
            if isinstance(item, Mapping) and item.get("type") != "null"
        ]
        if len(non_null) == 1:
            return _resolve(non_null[0], root)
    return current


_FOOTING_SYSTEM_TRANSPORT = {
    "combined_footing": """The nested HTTP request at
`/api/v1/design/combined-footing/symmetric` takes `case_id`, `footing`,
and `qualified_review_required=true`. Within `footing`, supply
`analysis.geometry`, `analysis.actions`, `material`, `reinforcement` and
`transfer`. Reference strings belong to the group they qualify. Use the
[complete transport fixture](../../verification/india-2-foundation-combined-acceptance-nonfrozen-replay.json).

The bearing check uses gross service pressure, including the distributed
carrier. The factored structural actions use net pressure after removing the
matching factored carrier. Use a common service-to-factored ratio for column
actions and carrier pressure. Column positions are measured from the left
edge. The two centered square columns must be identical, with equal end
projections and room for separate critical perimeters. Negative longitudinal
moment is top tension and positive moment is bottom tension. This workflow
checks both column punching perimeters and both bearing and dowel transfers.

""",
    "strap_footing": """The nested HTTP request at
`/api/v1/design/strap-footing/property-line` takes `case_id`, `footing`,
and `qualified_review_required=true`. Within `footing`, supply
`analysis.geometry`, `analysis.actions`, `analysis.approvals`, `material`
and `reinforcement`. Use the
[complete transport fixture](../../verification/india-2-foundation-strap-acceptance-nonfrozen-replay.json).

Measure x from the exterior property line. Supply compatible service and
factored actions with a common factor. The reviewed equal-uniform-net-pressure
model requires a positive calculated reaction on each pad. The service gross
bearing pressure on each pad includes its own carrier pressure. The clear-strap
actions use net pad reactions, column loads and the clear-span line load. The
strap is isolated from soil. The returned strength checks cover the clear
strap. Supply independent verification of both footing slabs, column and
strap transfers, footing reinforcement and anchorage, supporting areas and
construction clearances.

Inspect `actions.factored_clear_strap.regions` within the strength result.
Positive bending requires bottom steel and negative bending requires top
steel. Each region carries signed peaks and global x coordinates in mm.
The absolute peak is a summary. Check both face demands and the full
`shear_checks` sequence. The `shear` summary retains the limiting region,
which can differ from the largest absolute shear.

For the actual single-row section, supply all three bar-centre ordinates
in the reinforcement group. Measure `top_row_from_top_mm`,
`bottom_row_from_top_mm` and `first_side_row_from_top_mm` down from the
top surface. The side rows on both webs continue at the supplied pitch.
The approved common depth must fit both rows. Inspect `strength.placement`
and the regional shear depths. Omitting all three retains the common-depth
calculation with dimensional bounds only. No side or opposite steel is
credited in bending. Recompute saved inputs after any schedule change.
See [placement checks](../../verification/footing-system-reference-replay.md#st2--strap-row-placement).
See [signed strap regions](../../verification/footing-system-reference-replay.md#st1--both-tension-faces).

""",
}


def _request_field_rows(
    node: Mapping[str, Any],
    root: Mapping[str, Any],
    units: Mapping[str, str | None],
    prefix: str = "",
) -> list[str]:
    current = _resolve(node, root)
    required = current.get("required", [])
    bounds = {
        "exclusiveMinimum": ">",
        "minimum": "≥",
        "exclusiveMaximum": "<",
        "maximum": "≤",
        "minLength": "minimum length",
        "maxLength": "maximum length",
    }
    rows = []
    for name, child in current["properties"].items():
        path = f"{prefix}.{name}" if prefix else name
        field = _resolve(child, root)
        if "properties" in field:
            rows.extend(_request_field_rows(child, root, units, path))
            continue
        choices = field.get("enum", [field["const"]] if "const" in field else [])
        accepted = ", ".join(f"`{value!r}`" for value in choices)
        if not accepted:
            accepted = field["type"]
        limits = [
            f"{label} {field[key]}" for key, label in bounds.items() if key in field
        ]
        if limits:
            accepted += " (" + ", ".join(limits) + ")"
        unit = units.get(path)
        if unit:
            accepted += f", {unit}"
        if any(item.get("type") == "null" for item in child.get("anyOf", [])):
            accepted += " or `None`"
        default = "Required" if name in required else f"`{child['default']!r}`"
        rows.append(f"| `{path}` | {accepted} | {default} |")
    return rows


_FOOTING_SYSTEM_INPUT_NOTES = """HTTP input uses finite JSON numbers, integer bar counts and explicit
booleans. A checked bearing failure returns HTTP 200 with `data.status="FAIL"`.
Invalid types, missing review evidence or an unsupported configuration
return HTTP 422.

See the [independent worked examples](../../verification/footing-system-reference-replay.md)
for pressure, equilibrium, strength and scope-refusal replay commands.

"""


def _five_group_input_reference(
    request_path: str, alias: str, *, notes: str = ""
) -> str:
    request_type = _request_type(request_path)
    schema = request_type.model_json_schema(mode="validation")
    units = {contract.path: contract.unit for contract in request_type.field_contracts}
    rows = "\n".join(_request_field_rows(schema, schema, units))
    return f"""### Request fields and defaults

`{alias}.input` takes five required keyword-only groups. Each group accepts
the typed model or a mapping. Use `load` or `load_json` to read the complete
request, including the optional `schema_version`. Review flags with a
single allowed value still require explicit caller input. The current model
schema supplies the types, unit labels, allowed values and defaults below.
The calculation owner also checks compatibility among those fields.

| Field | Accepted values | If omitted |
| --- | --- | --- |
{rows}

Run this block after the copy-paste recipe to rebuild the same request.

```python
rebuilt = {alias}.input(
    identity_source=request.identity_source,
    geometry_topology=request.geometry_topology,
    actions=request.actions,
    materials_reinforcement=request.materials_reinforcement,
    evidence_review=request.evidence_review,
)
assert rebuilt == request
```

{notes}"""


_WALL_STAIRCASE_EXAMPLES = {
    "wall": """## Check the benchmark and increase the axial load

The 150 mm wall in the recipe has an effective height of 2,250 mm and
a full-wall capacity of 2,736 kN. Raising only the factored load to 3,000 kN
produces a completed axial failure.

```python
from math import isclose

assert result.engineering_status.value == "PASS"
assert isclose(result.calculation.axial.total_axial_capacity_kn, 2736.0)
assert isclose(result.calculation.axial.axial_demand_kn_per_m, 500.0)
overload = json.loads(request_json)
overload["actions"]["factored_axial_load_kn"] = 3000.0
failed = wall.design(wall.load(overload))
assert failed.calculation_status.value == "COMPLETED"
assert failed.engineering_status.value == "FAIL"
assert failed.calculation.axial.status.value == "FAIL"
assert failed.calculation.qualified_review_required
```

For a synthetic grid, 10 mm horizontal bars at 20 mm centres provide
ample area but leave only 10 mm between rows. Inspect both checks.

```python
tight = json.loads(request_json)
tight["materials_reinforcement"].update(
    nominal_cover_mm=25, maximum_aggregate_size_mm=20, horizontal_bar_spacing_mm=20
)
grid = wall.design(wall.load(tight)).calculation.reinforcement
assert grid.horizontal.area_status.value == "PASS"
assert grid.horizontal.clear_spacing_mm == 10
assert grid.horizontal.minimum_clear_spacing_mm == 15
assert grid.status.value == "FAIL"
```

""",
    "staircase": """## Compare serviceability HOLD, a shorter span and inadequate steel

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

""",
}


_WALL_STAIRCASE_TRANSPORT = {
    "wall": """Submit a flat request at `/api/v1/design/wall/braced-axial`. Use
`case_id` in place of the grouped identity and include the bracing, action
and reinforcement reference strings. Flat HTTP and Python callers that
relied on defaults must now provide `rotation_restraint`, `reinforcement_kind`
and all four bracing confirmations, as in the grouped request. Verify the
two-direction bracing system, lateral resistance, diaphragm transfer and
support connection capacity separately. The last check includes the static
reaction and the 2.5% vertical-load minimum. The library takes the evidence
as supplied.

Use `restrained_both_ends` for rotational restraint at both ends of both
spans. Use `floors_restrained_only` or `intersecting_walls_restrained_only`
when only that pair qualifies, or `not_restrained_both_ends` for neither.
Both lateral support systems must exist. Each qualifying pair earns a 0.75
factor on its own dimension. The smaller effective dimension governs and
its ratio to thickness must be at most 30. Supply total factored vertical
compression in kN and actual resultant eccentricity magnitude in mm, strictly
inside the section. The minimum eccentricity is 5% of thickness.

Use one ordinary grid with the two perpendicular bar layers touching. Supply
`nominal_cover_mm` (common to both faces) and `maximum_aggregate_size_mm`
together. Omitting both retains the minimum geometric screen, with project
cover and aggregate results unknown. `grid_status` describes the section
envelope. Use `reinforcement.status` for both rows, clear gaps, pitch, area
and enclosure. Reduced ratios for deformed bars and welded wire fabric require
diameters up to 16 mm. Above 1% vertical steel the enclosure screen fails
unless the caller verifies `vertical_steel_not_required_for_compression=True`.
No steel credit enters axial resistance. Exposure, tolerances, global load
path, shear, applied moments, openings, two grids and seismic detailing
require separate checks.

The HTTP route accepts finite JSON numbers and exact booleans. Valid
inadequacy returns HTTP 200 with `data.status="FAIL"`. Unsupported geometry,
unconfirmed prerequisites or invalid fields return HTTP 422.

See the [worked independent comparisons](../../verification/wall-staircase-reference-replay.md#braced-wall).

""",
    "staircase": """Submit a flat request at `/api/v1/design/staircase/straight-flight`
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

""",
}


_DEEP_BEAM_EXAMPLES = """## Check the hand example and the support evidence boundary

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

assert result.engineering_status.value == "HOLD"
assert not result.calculation.shear_deemed_satisfied_within_clause_29_scope
assert isclose(checked.geometry.effective_span_mm, span)
assert isclose(checked.geometry.effective_span_to_depth_ratio, span / depth)
assert isclose(checked.geometry.lever_arm_mm, lever_arm)
assert isclose(checked.placement.permitted_zone_depth_mm, 0.25 * depth - 0.05 * span)
assert isclose(checked.positive_tie.required_force_kn, 900e3 / lever_arm)
assert isclose(checked.positive_tie.hand_required_area_mm2, 900e6 / (steel_stress * lever_arm))
assert isclose(checked.positive_tie.required_area_mm2, 900e6 * 1.15 / (500 * lever_arm))
assert isclose(checked.positive_tie.provided_area_mm2, pi * 22**2)
assert isclose(checked.anchorage.required_embedment_mm, 0.8 * development_length)
assert isclose(checked.vertical_side_face.required_area_mm2_per_m, 0.0012 * 300 * 1000)
assert isclose(checked.horizontal_side_face.required_area_mm2_per_m, 0.0020 * 300 * 1000)
assert isclose(checked.vertical_side_face.provided_area_mm2_per_m, 2 * pi * 10**2 / 4 * 1000 / 300)
assert isclose(checked.horizontal_side_face.provided_area_mm2_per_m, 2 * pi * 10**2 / 4 * 1000 / 250)
assert checked.external_bearing_nodal_prerequisite_satisfied
assert result.calculation.qualified_review_required
```

The original request omits the bar layout. It stays on `HOLD` unless a
known failure governs. The area for equilibrium uses Fe500 divided by
1.15. The rounded 0.87 factor remains visible for the hand comparison
and for full-stress development. Neither area proves that the bars fit.

### Add the actual tie and both end dimensions

The separate synthetic example below has four uncoated straight bars and
two aligned rows. Each centre is `[x, y]` in mm from the left side of the
section and upwards from the bottom tension face. Count and largest y
must match the schedule. The check keeps the entire bar within the band.
Use the applicable project cover. The screen checks the mild minimum and
bar diameter, with each side grid reserved as two crossed layers. For a
single grid this profile reserves the left side. Alternative arrangements,
exposure requirements and construction tolerances need separate review.

```python
placed = json.loads(request_json)
layout = placed["materials_reinforcement"]["tie_layout"] = {
    "bar_centres_mm": [[85, 60], [215, 60], [85, 250], [215, 250]],
    "nominal_cover_mm": 25, "maximum_aggregate_size_mm": 20,
    "left_support_width_mm": 200, "right_support_width_mm": 200,
    "left_end_distance_mm": 900, "right_end_distance_mm": 900,
}
drawn = deep_beam.design(deep_beam.load(placed))
assert drawn.engineering_status.value == "PASS"
assert drawn.calculation.reinforcement.positive_tie.effective_depth_mm == 1845
assert drawn.calculation.reinforcement.anchorage.right_available_mm == 875
layout["right_end_distance_mm"] = 874
too_short = deep_beam.design(deep_beam.load(placed))
assert too_short.engineering_status.value == "FAIL"
assert too_short.calculation.reinforcement.anchorage.right_available_mm == 849
```

Measure end distances and net bar lengths from the inner support faces.
The centred bearing widths must reconcile both spans. Here each 900 mm
end distance includes a synthetic 700 mm projection beyond its bearing.
The example tests a given moment and does not analyse the projection or
its weight. Both 850 mm straight lengths must fit after cover and each
must develop at least 797.5 mm. No credit is taken for returns or hooks.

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

"""


_DEEP_BEAM_TRANSPORT = """Submit a flat request at
`/api/v1/design/deep-beam/simply-supported` with `case_id` and the geometry,
actions, reinforcement and evidence fields shown above. The flat interface
accepts the same optional `tie_layout` at the top level. An otherwise adequate
request without that evidence returns HTTP 200 with `data.status="HOLD"`. The
grouped request also requires `evidence_review.qualified_review_required=True`.
Submit finite JSON numbers, integer main-bar and face-grid counts and exact
booleans. A completed inadequate check returns HTTP 200 with
`data.status="FAIL"`. Invalid fields, unsupported topology or missing
prerequisites return HTTP 422.

Use the lesser of the centre-to-centre span and 1.15 times the clear span.
An effective-span-to-overall-depth ratio of 2 is outside this route. Use one
side-face grid through 200 mm web width and two above 200 mm. The embedment
values measure the straight bar lengths beyond each inner support face. The workflow
checks the supplied positive tie, placement, continuity, both embedments
and side-face reinforcement. Supply a qualified external bearing and nodal
zone reference. The returned Clause 29 shear flag denotes satisfaction
within this bounded route. Support reactions, concrete bearing, strut and
nodal capacity, and general shear or strut-and-tie design require separate
verification.

See the [frozen worked example and arithmetic](../../verification/india-2-deep-g0-scope-evidence.md#independent-benchmark-contract).

"""


def _enum_rows(
    node: Mapping[str, Any], root: Mapping[str, Any], prefix: str = ""
) -> list[tuple[str, str]]:
    current = _resolve(node, root)
    properties = current.get("properties")
    if isinstance(properties, Mapping) and properties:
        rows: list[tuple[str, str]] = []
        for name, child in properties.items():
            if isinstance(child, Mapping):
                path = f"{prefix}.{name}" if prefix else str(name)
                rows.extend(_enum_rows(child, root, path))
        return rows
    values = current.get("enum")
    if values is None and "const" in current:
        values = [current["const"]]
    if values is None and current.get("type") == "boolean":
        values = [False, True]
    if values is None:
        return []
    return [(prefix, ", ".join(f"`{value}`" for value in values))]


def _contract_field_value(field: Mapping[str, Any]) -> str:
    if "$ref" in field:
        return f"`{field['$ref'].rsplit('/', 1)[-1]}`"
    if "anyOf" in field:
        return " or ".join(_contract_field_value(item) for item in field["anyOf"])
    if "const" in field:
        return f"`{field['const']!r}`"
    if "enum" in field:
        return ", ".join(f"`{item!r}`" for item in field["enum"])
    kind = field["type"]
    if kind == "object":
        key_schema = {"type": "string", **field.get("propertyNames", {})}
        values = field.get("additionalProperties")
        if values is None:
            pattern, values = next(iter(field["patternProperties"].items()))
            key_schema["pattern"] = pattern
        kind = f"mapping from {_contract_field_value(key_schema)} to {_contract_field_value(values)}"
    elif kind == "array":
        if "prefixItems" in field:
            items = [_contract_field_value(item) for item in field["prefixItems"]]
            kind = (
                f"array of {items[0]}"
                if len(set(items)) == 1
                else "array of " + ", then ".join(items)
            )
        else:
            kind = f"array of {_contract_field_value(field['items'])}"
    elif kind == "null":
        return "`None`"
    bounds = {
        "exclusiveMinimum": "> {}",
        "minimum": "≥ {}",
        "exclusiveMaximum": "< {}",
        "maximum": "≤ {}",
        "minLength": "length ≥ {}",
        "maxLength": "length ≤ {}",
        "minItems": "at least {} entries",
        "maxItems": "at most {} entries",
        "maxProperties": "at most {} keys",
    }
    limits = [label.format(field[key]) for key, label in bounds.items() if key in field]
    if field.get("pattern") == r"\S":
        limits.append("contains non-whitespace")
    return f"{kind} ({', '.join(limits)})" if limits else kind


def _ductile_reference() -> str:
    from structural_lib.services.contracts import ductile_frame, ductile_joint

    root = ductile_frame.DuctileFrameRequestV1
    schema = root.model_json_schema(mode="validation")
    definitions = {root.__name__: schema, **schema["$defs"]}
    sections = []
    for name, definition in definitions.items():
        model = getattr(ductile_frame, name, None) or getattr(ductile_joint, name)
        rows = []
        for field_name, field in definition["properties"].items():
            info = model.model_fields[field_name]
            default = (
                "Required"
                if info.is_required()
                else f"`{info.get_default(call_default_factory=True)!r}`"
            )
            value = _contract_field_value(field)
            rows.append(f"| `{field_name}` | {value} | {default} |")
        sections.append(
            f"## `{name}`\n\n{definition['description']}\n\n"
            "| Field | Accepted values | If omitted |\n| --- | --- | --- |\n"
            + "\n".join(rows)
        )
    body = "\n\n".join(sections)
    return f"""---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [is13920, joint, ductile-frame, field-contracts]
---

# IS 13920 joint and frame request fields

Source package version `{PROJECT_VERSION}`. The tables come from the strict
request models used by `joint.load_joint` and `frame.load_frame`. A type
name in a table identifies a nested request model on this page. Numeric
units are given by the field suffix. The cross-field rules also check the
permitted geometry, action combinations, cage and source revisions.

The defaults are for Python requests. For JSON, use `null` for `None`,
`true` for `True` and `false` for `False`. A required field that accepts
`None` must be present even when its value is null. Omitting evidence
that defaults to `None` can leave the calculation held.

In development after 0.33.0 every combination requires an independent lower
column cut, the perpendicular beam reaction and any direct nodal load in kN.
State zero explicitly for a known absent contribution. A missing term or
unbalanced row blocks joint strength. Never add a member weight already
included in a cut.

[Python functions, supported profiles and runnable examples](../cookbook/python/ductile-interior-joint.md)

{body}
"""


def _json_contract_tables(*models: type[Any]) -> str:
    definitions = {}
    for model in models:
        schema = model.model_json_schema(mode="validation")
        definitions[model.__name__] = schema
        definitions.update(schema.get("$defs", {}))
    sections = []
    enum_rows = []
    for name, definition in definitions.items():
        if "enum" in definition:
            enum_rows.append(f"| `{name}` | {_contract_field_value(definition)} |")
            continue
        rows = []
        required = definition.get("required", ())
        for field_name, field in definition["properties"].items():
            if field_name in required:
                default = "Required"
            else:
                default = "`" + json.dumps(field["default"], sort_keys=True) + "`"
            rows.append(
                f"| `{field_name}` | {_contract_field_value(field)} | {default} |"
            )
        description = definition.get("description")
        sections.append(
            f"## `{name}`\n\n"
            + (f"{description}\n\n" if description else "")
            + "| Field | Accepted values | If omitted (JSON) |\n| --- | --- | --- |\n"
            + "\n".join(rows)
        )
    if enum_rows:
        sections.append(
            "## Enumerations\n\n| Type | Accepted values |\n| --- | --- |\n"
            + "\n".join(enum_rows)
        )
    return "\n\n".join(sections)


def _gravity_reference() -> str:
    from structural_lib.core.gravity_workflow import GravityWorkflowRequestV1
    from structural_lib.services.gravity_builder import (
        RectangularGravityWorkflowBuilderInputV1,
    )

    body = _json_contract_tables(
        GravityWorkflowRequestV1, RectangularGravityWorkflowBuilderInputV1
    )
    return f"""---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [is456, building-gravity, field-contracts]
---

# Building Gravity V1 request fields

Source package version `{PROJECT_VERSION}`. The tables follow the validation
schema used by the Python, CLI and HTTP requests. Values ending in `_mm`,
`_nmm2`, `_kn`, `_kn_m2`, `_kn_m3` and `_kpa` use the indicated SI units.
Counts require integers. Quantities accept finite integer or decimal numbers.
Approval flags require actual Boolean values. Use `null`, `true` and `false`
on JSON surfaces for `None`, `True` and `False` in Python.

Hash fields accept 64 lowercase hexadecimal digits. Where a field is a
model entity ID, use a leading letter or digit followed by letters, digits,
underscores, periods, colons or hyphens. The workflow also validates source
references, topology, action destinations, hash binding and component
prerequisites across fields.

[Functions, runnable examples and cross-field rules](../cookbook/python/building-gravity-v1.md)

{body}
"""


def _etabs_floor_reference() -> str:
    from structural_lib.core.models import DesignDefaults
    from structural_lib.services.etabs_snapshot import ETABSArchivedTableInputV1
    from structural_lib.services.floor_etabs import _PairedPacket, _SnapshotPacket

    body = _json_contract_tables(
        _SnapshotPacket, _PairedPacket, ETABSArchivedTableInputV1, DesignDefaults
    )
    return f"""---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [etabs, floor-review, field-contracts]
---

# ETABS floor review input fields

Source package version `{PROJECT_VERSION}`. Use `_SnapshotPacket` for the
`etabs-snapshot` manifest and `_PairedPacket` for `etabs-paired`. The names
identify nested validation schemas in this reference. The manifest file uses
JSON. Optional values show their exact JSON defaults.

Every digest is a 64-character lowercase hexadecimal SHA-256. Artifact file
paths are relative to the manifest directory. A supplied `worksheet` is the
exact sheet name for a literal XLSX projection. Check capture IDs, model
identity, analysis revision and section/stiffness/connectivity revision
against the same-run export. Coordinate vectors and required stations are in
mm in the manifest. The vector entries in `e1`, `e2` and `e3` are
dimensionless. The native table headers and units row determine the source
units. The local floor manifest for paired engineering review uses the metric
22.7.0 profile. The direct paired intake also supports the 21.0.0 profile
described in its guide.

The `ETABSArchivedTableInputV1` and `DesignDefaults` tables also cover the
direct snapshot builder arguments. Pass the archive inputs only when you
want to attach exported ancillary evidence. The Python builder defaults its
archive and exclusion sequences to empty tuples. The JSON snapshot manifest
requires that the caller explicitly list its approved exclusions.

[Run the floor profiles](../guides/review-one-floor.md) ·
[Build and verify a snapshot](../guides/etabs-exported-snapshot-v1.md) ·
[Use the paired force intake](../cookbook/python/etabs-paired-forces.md)

{body}
"""


def _reference(workflows: tuple[Any, ...]) -> str:
    from structural_lib.services.contracts.common import (
        INPUT_ISSUE_CODES_V1,
        ValidationDimension,
        schema_leaf_paths,
    )

    signature_rows: list[str] = []
    enum_sections: list[str] = []
    unit_counts: Counter[str] = Counter()
    total_fields = 0
    for workflow in workflows:
        module = importlib.import_module(workflow.module)
        request_type = _request_type(workflow.request_type)
        schema = request_type.model_json_schema(mode="validation")
        leaf_paths = schema_leaf_paths(request_type)
        total_fields += len(leaf_paths)
        for contract in request_type.field_contracts:
            if contract.unit is not None:
                unit_counts[contract.unit] += 1
        constructor_names = workflow.constructor.split("/")
        operation_names = workflow.operation.split("/")
        constructor_signatures = "<br>".join(
            f"`{name}{inspect.signature(getattr(module, name))}`".replace("|", "\\|")
            for name in constructor_names
        )
        operation_signatures = "<br>".join(
            f"`{name}{inspect.signature(getattr(module, name))}`".replace("|", "\\|")
            for name in operation_names
        )
        signature_rows.append(
            f"| `{workflow.journey_id}` | {constructor_signatures} | "
            f"{operation_signatures} | `{len(leaf_paths)}` | `{_schema_hash(schema)}` |"
        )
        enums = _enum_rows(schema, schema)
        if enums:
            enum_sections.append(
                f"### `{workflow.journey_id}`\n\n"
                + "\n".join(f"- `{path}`: {values}" for path, values in enums)
            )

    units = "\n".join(
        f"| `{unit}` | {count} |" for unit, count in sorted(unit_counts.items())
    )
    dimensions = "\n".join(
        f"- `{dimension.value}`" for dimension in ValidationDimension
    )
    issues = "\n".join(f"- `{code}`" for code in INPUT_ISSUE_CODES_V1)
    return f"""---
owner: Main Agent
status: active
last_updated: 2026-08-28
doc_type: reference
complexity: advanced
tags: [canonical-api, field-contracts, lib-pro-012-r0]
---

# Family Facade Contracts

This file is generated from the live 13-journey registry and strict request
models. It covers {total_fields} advertised request-field leaves. The full JSON
schemas and per-field decisions are in `api-classification.json`.

## Exact signatures and schema identities

| Journey | Constructor | Operation | Fields | Schema SHA-256 |
|---|---|---|---:|---|
{chr(10).join(signature_rows)}

## Validation dimensions

Every advertised field has a decision in the generated classification. A
dimension absent from a route is recorded there as `not_applicable`, never
`UNPROVEN`. The classification also distinguishes a strict request-model
cross-field validator from an explicit delegation to the maintained owner;
generated metadata is not promoted into independent arithmetic evidence.

{dimensions}

## Units

Units are read from field contracts; `dimensionless` is an explicit quantity
decision rather than a hidden conversion.

| Unit | Field contracts |
|---|---:|
{units}

## Enum and topology values

{chr(10).join(enum_sections)}

## Structured input issues

Invalid intake raises `InputContractError`. Each issue uses `input-issue/v1`;
transport projection uses `structural-problem/v1`.

{issues}

## Result and review status

- `intake_status`: `VALID` only after strict construction.
- `calculation_status`: `COMPLETED` only after the maintained owner returns.
- `engineering_status`: `PASS`, `FAIL`, or `HOLD`; this is not intake validity.
- `review_status`: remains `QUALIFIED_REVIEW_REQUIRED` for every recipe.
- Result consumption is finite JSON through `to_dict()` and
  `structural-result-envelope/v2`.

No calculation or review status is professional approval, engineering-use
approval, construction-use approval, or Windows application acceptance. The
`v{PROJECT_VERSION}` software-release status is tracked separately in the release ledger.
"""


def _beam_documentation_namespace() -> dict[str, Any]:
    return runpy.run_path(
        str(REPO_ROOT / "scripts/verify_lib_pro_012_r0_external_preview.py")
    )


def _beam_supplied_page(namespace: Mapping[str, Any]) -> str:
    payload = namespace["_beam_supplied_documentation_payload"]()
    payload["actions"]["mu_knm"] = 150.0
    payload["support"].update(start_width_mm=2000.0, end_width_mm=2000.0)
    serialized = json.dumps(payload, indent=4, sort_keys=True, allow_nan=False)
    return f'''---
owner: Main Agent
status: active
last_updated: 2026-12-30
doc_type: guide
complexity: advanced
tags: [beam, supplied-reinforcement, canonical-api, lib-pro-015-d1]
---

# Supplied Beam Reinforcement Check V2

Request: `beam-supplied-check/v2`<br>
Result: `beam-supplied-check-result/v2`<br>
Errors: `input-issue/v1`, `structural-problem/v1`, and
`beam-supplied-check-error/v2`

The check consumes exact longitudinal layers, stirrup diameter/legs/spacing,
effective depth, materials, factored actions, selection constraints, support
basis, source references, identity, tension face, and correlation identity.

On the current source after 0.34.0, adjacent stirrups cannot overlap. The
caller must supply a pitch at least as large as the diameter. A rectangular
web deeper than 750 mm needs a separate side reinforcement check. A missing
check holds the complete decision even if a known failure appears under
`result_envelope.engineering_status`. Save the input and recalculate after
a change. The exported result is bound to its checked bars and actions.

## Python calls and request fields

| Function | Argument | Returns |
| --- | --- | --- |
| `beam.load_supplied_check(value)` | `value` is a decoded mapping or a `BeamSuppliedCheckRequestV2`. | Validated request. |
| `beam.load_supplied_check_json(value)` | `value` is JSON text or UTF-8 bytes. | The same validated request, with duplicate keys rejected. |
| `beam.check_supplied(request)` | `request` is the validated V2 request. | `BeamSuppliedCheckResultV2`, including the matching correlation ID, submitted inputs, depth, longitudinal and shear results, and overall envelope. |

| Request field | Required inputs and defaults |
| --- | --- |
| `schema_version`, `correlation_id` | The schema defaults to `beam-supplied-check/v2`. Supply a correlation ID of 1–120 characters. |
| `identity` | Supply `member_id`, `story` and `case_id`, each 1–80 characters. |
| `section` | Supply `b_mm` and `D_mm` and exactly one of `d_mm` or `effective_depth_basis`. The alternative depth fields each default to null. Width is at most 2000 mm, overall depth at most 3000 mm and `D_mm / b_mm` at most 6. |
| `section.effective_depth_basis` | For a single tension layer, supply `clear_cover_mm`, `stirrup_diameter_mm` and `tension_bar_diameter_mm` matching the bars. For a centroid basis, supply `centroid_cover_mm` measured from the tension face. The result checks effective depth against the submitted bar centroid within the selected tolerance. |
| `materials` | Supply `fck_nmm2` (20–40), `fy_nmm2` (250–500) and `fy_transverse_nmm2` (250–500). Stresses are in N/mm². |
| `actions` | Supply nonnegative factored magnitudes `mu_knm` and `vu_kn` and declare `primary_tension_face` as `BOTTOM` or `TOP`. Assign `reinforcement.tension` to that face and the other group to the opposite face. Top-tension anchorage remains on `HOLD` and requires signed support evidence. |
| `reinforcement` | Supply `clear_cover_mm`, `tension`, `compression_or_hanger`, `stirrup_diameter_mm` (6–16), `stirrup_legs` (2–6), `stirrup_spacing_mm` (at least the stirrup diameter and at most 300 mm), `bar_type` (`deformed` or `plain`), both Boolean standard-bend flags `has_standard_bend_at_start` and `has_standard_bend_at_end`, and `source_reference`. |
| `reinforcement.tension`, `reinforcement.compression_or_hanger` | For each group, give `diameter_mm` (positive, at most 40), and `bars_per_layer` ordered inward from its face with at least two bars per layer. `vertical_center_spacings_mm` defaults to an empty sequence. Supply one positive spacing for each adjacent pair of layers. |
| `selection` | Supply strictly increasing `permitted_diameters_mm`, `maximum_layers` (1–4), `maximum_bars_per_layer` (2–20), positive `nominal_max_aggregate_size_mm`, nonnegative `effective_depth_tolerance_mm`, `objective` (`min_area`, `min_bar_count`, or `max_spacing`), and `source_reference`. The supplied bars must satisfy these selection limits. |
| `support` | Defaults to null, which gives `HOLD` for missing anchorage evidence. A supplied basis has positive `start_width_mm` and `end_width_mm` with a `source_reference`. |
| `source_provenance` | Optional overall source note, up to 240 characters. Defaults to null. |

The supplied-check HTTP route is `POST /api/v1/design/beam/check`. The
WebSocket message type is `check_beam` with the same request under `params`.
Invalid requests raise `InputContractError` in Python or return the transport
error. An engineering `FAIL` or `HOLD` is a returned calculation outcome.

Each longitudinal group must meet the calculated required area and stay within
`0.04 * b_mm * D_mm`. Inspect `longitudinal.checks.tension_area` and
`compression_area` for `required_mm2`, `provided_mm2`, `maximum_mm2`,
`is_within_maximum` and `is_adequate`. Extra bars can therefore cause `FAIL` even
when they exceed the required strength area. If the section cannot develop
a valid flexural demand for the submitted compression depth, the result
contains the flexure issue and sets `flexural_demand_evaluated` to false.
Read the supplied areas from the reinforcement groups in this branch. The
legacy numeric demand fields carry zero placeholders for the unevaluated areas.

Read `result.longitudinal.checks["physical_flexure"]` for the physical
section decision. The check uses every bar's depth from its declared face,
including the opposite group. It shares the equilibrium calculation, steel
limits and moment check with signed sections. The signed moment is negative
for top tension. Layer depths alone cannot establish horizontal bar positions
or cage fit.

In source after 0.35.0, `FLEXURE.OVER_REINFORCED` retains
`equilibrium_moment_knm` and the measured and minimum tensile strains.
The strain criterion fails. Read `capacity_knm`, `moment_pass` and
`utilization` as unavailable (Python `None`, JSON `null`). An ordinary
moment overload retains the resistance and ratio with `moment_pass=False`.
Check the criterion and issues before using any ratio. Recompute older
requests because 0.35.0 could return a low ratio for a strain failure.

Keep both status fields in automation. If support evidence is missing,
`result.status` stays `HOLD`. A known failure still gives
`result.result_envelope.engineering_status.value == "FAIL"`. Inspect the
issues and the individual checks before reusing any result. A physical check
that cannot run reports `HOLD` with its execution and applicability states.

`shear.provided_stirrup_capacity_kn` is the raw contribution from the
submitted vertical links. `shear.total_capacity_kn` caps the sum of the
concrete and link contributions at the Table 20 concrete section limit.
If the section shear exceeds that limit or the tension percentage lies
outside Table 19, concrete and total capacities, required link force,
spacing limit, link verdicts and utilization are null. The result still
reports the supplied links and the decisive issue.

Support acceptance uses unrounded development length. The M40-and-above bond
value is used by the shared anchorage helpers for M40 and higher grades. The
canonical V2 beam request still admits M20–M40 only; this correction does not
expand that domain. Zero shear is
accepted and still requires the same conservative support anchorage check.

The bend flags declare a standard bend; this route does not reconstruct its
shape or fit. Its support-width screen takes no M1/V enhancement. Serviceability
is separate: `beam.check`/`beam.design` accept `BeamServiceabilityChecksV1` with
the caller's service-analysis, section and reinforcement references. A supplied
reinforcement PASS does not include deflection or crack-width qualification.

See the [function review](../../planning/library-usability-improvement.md#function-review-lib-deep-review-002)
for source checks, numerical examples and the remaining physical-member scope.

## Valid `PASS`

At 150 kN·m the sizing calculation balances the concrete force against
steel at 500/1.15 MPa. This gives 906.199 mm². Rounding the steel stress
to 0.87 × 500 MPa gives 905.746 mm² in a hand calculation. The supplied
four Ø20 bars and two opposite Ø12 bars have their own equilibrium axis.

```python
import json
from math import isclose, sqrt

from structural_lib.design.is456 import beam

payload = json.loads(
    r"""{serialized}"""
)
request = beam.load_supplied_check(payload)
result = beam.check_supplied(request)
assert result.status == "PASS"
physical = result.longitudinal.checks["physical_flexure"]
assert physical["status"] == "PASS"
assert isclose(physical["equilibrium_neutral_axis_depth_mm"], 170.038224, abs_tol=1e-6)
assert result.effective_depth_resolution["d_mm"] == 442.0
force_per_mm = 0.36 * 25 * 300
sizing_axis_mm = (442 - sqrt(442**2 - 4 * 0.42 * 150e6 / force_per_mm)) / (2 * 0.42)
expected_mm2 = force_per_mm * sizing_axis_mm / (500 / 1.15)
assert isclose(
    result.longitudinal.checks["tension_area"]["required_mm2"],
    expected_mm2,
    abs_tol=1e-6,
)
assert isclose(result.shear.total_capacity_kn, 189.87612810734998, abs_tol=1e-6)
```

## Rejected input

```python
import copy

from structural_lib.core.errors import InputContractError

invalid_payload = copy.deepcopy(payload)
del invalid_payload["section"]["effective_depth_basis"]

try:
    beam.load_supplied_check(invalid_payload)
except InputContractError as error:
    issue = error.issues[0]
    assert issue.code == "CROSS_FIELD_CONTRACT_INVALID"
    assert issue.path == "section"
else:
    raise AssertionError("Missing effective depth must be rejected")
```

## Engineering `FAIL`

```python
larger = copy.deepcopy(payload)
larger["reinforcement"]["tension"]["diameter_mm"] = 25.0
larger["section"]["effective_depth_basis"]["tension_bar_diameter_mm"] = 25.0
over = beam.check_supplied(beam.load_supplied_check(larger))
assert over.longitudinal.checks["tension_area"]["is_adequate"]
assert over.status == over.longitudinal.checks["physical_flexure"]["status"] == "FAIL"
assert any(i.code == "FLEXURE.OVER_REINFORCED" for i in over.result_envelope.issues)

failed_payload = copy.deepcopy(payload)
failed_payload["actions"]["vu_kn"] = 200.0
failed_payload["reinforcement"]["stirrup_spacing_mm"] = 300.0
failed = beam.check_supplied(beam.load_supplied_check(failed_payload))
assert failed.status == "FAIL"
assert failed.shear.spacing_is_adequate is False

overloaded = copy.deepcopy(payload)
overloaded["actions"]["vu_kn"] = 450.0
section_failure = beam.check_supplied(beam.load_supplied_check(overloaded))
assert section_failure.status == "FAIL"
assert section_failure.shear.total_capacity_kn is None
assert section_failure.shear.spacing_is_adequate is None

few_bars = copy.deepcopy(payload)
few_bars["reinforcement"]["tension"]["bars_per_layer"] = [2]
insufficient = beam.check_supplied(beam.load_supplied_check(few_bars))
assert insufficient.status == "FAIL"
assert any(
    issue.code == "BEAM_TENSION_REINFORCEMENT_AREA_INSUFFICIENT"
    for issue in insufficient.result_envelope.issues
)

deep_bars = copy.deepcopy(payload)
deep_bars["actions"]["mu_knm"] = 220.0
deep_bars["reinforcement"]["compression_or_hanger"].update(
    bars_per_layer=[2, 2], vertical_center_spacings_mm=[334.0]
)
infeasible = beam.check_supplied(beam.load_supplied_check(deep_bars))
assert infeasible.status == "FAIL"
assert infeasible.longitudinal.checks["flexural_demand_evaluated"] is False
assert any(issue.code == "E_FLEXURE_004" for issue in infeasible.result_envelope.issues)
```

## Engineering `HOLD`

```python
held_payload = copy.deepcopy(payload)
held_payload["support"] = None
held = beam.check_supplied(beam.load_supplied_check(held_payload))
assert held.status == "HOLD"
assert held.result_envelope.overall_status.value == "HOLD"

mixed = beam.check_supplied(beam.load_supplied_check({{**larger, "support": None}}))
assert mixed.status == "HOLD"
assert mixed.result_envelope.engineering_status.value == "FAIL"
assert mixed.longitudinal.checks["physical_flexure"]["status"] == "FAIL"

top_payload = copy.deepcopy(payload)
top_payload["actions"]["primary_tension_face"] = "TOP"
top = beam.check_supplied(beam.load_supplied_check(top_payload))
assert top.status == "HOLD"
assert top.longitudinal.checks["start_anchorage"] is None
assert any(
    issue.code == "BEAM_TOP_TENSION_ANCHORAGE_NOT_EVALUATED"
    for issue in top.result_envelope.issues
)
```

`HOLD` is never an adequate Boolean. REST and WebSocket project the same result
dictionary and preserve `correlation_id`. See the
[V1 migration](../../migration/beam-supplied-check-v2.md) and
[beam facade reference](../../reference/beam-facade.md).

These examples use the updated source checkout. The published `0.32.1`
wheel predates the physical check. Rerun saved supplied checks that lack
`physical_flexure` with a verified build before relying on those results.
Results require qualified review.
'''


def _beam_strength_example() -> str:
    example = (PYTHON_ROOT / "examples/rectangular_beam_strength.py").read_text(
        encoding="utf-8"
    )
    return f"""## Rectangular strength benchmarks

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
{example.rstrip()}
```

[IIT Kharagpur flexure derivation](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf) ·
[IIT Kharagpur shear equations and concrete tables](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m6l13.pdf) ·
[Expert flexure and shear reference](../../reference/api.md#rectangular-strength-inputs)

"""


def _beam_input_groups() -> str:
    return """## Beam input groups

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

"""


def _beam_reference() -> str:
    module = importlib.import_module("structural_lib.design.is456.beam")
    operations = (
        "input",
        "load",
        "design",
        "check",
        "detail",
        "design_and_detail",
        "bbs",
        "load_supplied_check",
        "check_supplied",
        "load_continuous",
        "check_continuous",
        "render_continuous_html",
        "load_continuous_detailing",
        "check_continuous_detailing",
        "recheck_continuous_bar_edit",
        "render_continuous_detailing_html",
        "render_continuous_detailing_svg",
        "render_continuous_detailing_bbs_csv",
        "load_instantaneous_service",
        "check_instantaneous_service",
        "render_instantaneous_service_html",
        "load_finite_service_history",
        "check_finite_service_history",
        "render_finite_service_history_html",
        "load_cantilever",
        "check_cantilever",
        "render_cantilever_html",
        "load_section",
        "check_section",
        "render_section_html",
    )
    rows: list[str] = []
    sections: list[str] = []
    for name in operations:
        value = getattr(module, name)
        signature = inspect.signature(value)
        table_signature = str(signature).replace("|", "\\|")
        summary = (inspect.getdoc(value) or "").splitlines()[0]
        rows.append(
            f"| `{name}` | `structural_lib.design.is456.beam.{name}{table_signature}` | "
            f"{summary} |"
        )
        description = inspect.getdoc(value)
        if name == "input":
            description = (
                "[Read the argument reference and run the examples]"
                "(../cookbook/python/beam-design.md#structural_lib.design.is456.beam.input)."
            )
        elif "continuous_detailing" in name or name == "recheck_continuous_bar_edit":
            description = (
                "[Read the argument reference and run the detailing examples]"
                "(../cookbook/python/beam-continuous-detailing.md#request-and-output-reference)."
            )
        elif "instantaneous_service" in name:
            description = (
                "[Read the argument reference and run the service examples]"
                "(../cookbook/python/beam-instantaneous-service.md#request-and-output-reference)."
            )
        elif "finite_service_history" in name:
            description = (
                "[Read the argument reference and run the history examples]"
                "(../cookbook/python/beam-finite-service-history.md#request-and-output-reference)."
            )
        sections.append(
            f"### `{name}`\n\n```python\n{name}{signature}\n```\n\n{description}"
        )
    return f"""---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
complexity: advanced
tags: [beam, canonical-api, exact-signatures, lib-pro-015-d1]
---

# Canonical IS 456 Beam Facade

Recommended import: `from structural_lib.design.is456 import beam`<br>
Classification: pre-1.0 canonical workflow facade<br>
Introduced contract family: `beam-design-input/v1`; supplied check added as
`beam-supplied-check/v2`<br>
Source package version: `{PROJECT_VERSION}`

## Operations

| Operation | Exact live signature | Purpose |
|---|---|---|
{chr(10).join(rows)}

## Request, result, and error contracts

| Journey | Request | Result | Intake/calculation errors |
|---|---|---|---|
| Required design/detailing | `BeamDesignInputV1` | `BeamDesignResultV1`, `BeamDetailingResultV1`, `BeamDesignAndDetailResultV1`, `BeamBBSResultV1` | `InputContractError` / `input-issue/v1`; calculation errors remain distinct |
| Two-span supplied actions | `BeamContinuousCheckRequestV1` | `BeamContinuousCheckResultV1` and a bound HTML report | `InputContractError` / `input-issue/v1` |
| Two-span detailed cage | `BeamContinuousDetailingInputV1` with optional physical geometry | Revision-bound calculation, HTML and eligible SVG and BBS | `InputContractError` / `input-issue/v1`; geometry and action evidence can hold checked outputs |
| Cantilever supplied actions | `BeamCantileverCheckRequestV1` | `BeamCantileverCheckResultV1` and a bound HTML report | `InputContractError` / `input-issue/v1` |
| Signed section and multilayer steel | `BeamSectionCheckRequestV1` | `BeamSectionCheckResultV1` and a bound HTML report | `InputContractError` / `input-issue/v1` |
| Supplied reinforcement | `BeamSuppliedCheckRequestV2` | `BeamSuppliedCheckResultV2` with `PASS`/`FAIL`/`HOLD` | Same Python issue boundary; REST 422 problem; WebSocket terminal `ERROR` |

The typed request schemas own field type, unit-suffixed name, domain,
optionality, defaults, identity/provenance, and cross-field validation. The
machine-readable schemas and per-field decisions are in
[`api-classification.json`](api-classification.json). Supplied-check HTTP fields
are also in `/openapi.json`; WebSocket uses the checked-in
[V2 exchange schema](beam-supplied-check-websocket-v2.schema.json).

## Examples and migration

- [Beam input parameters and design examples](../cookbook/python/beam-design.md#python-api)
- [Supplied check valid, invalid, `FAIL`, and `HOLD`](../cookbook/python/beam-supplied-check.md)
- [Two-span continuous beam, concurrent rows and review report](../cookbook/python/continuous-beam-check.md)
- [Two-span layer, flange, haunch and checked detailing outputs](../cookbook/python/beam-continuous-detailing.md)
- [Instantaneous deflection and actual-bar crack checks](../cookbook/python/beam-instantaneous-service.md)
- [Finite-age deflection and crack history](../cookbook/python/beam-finite-service-history.md)
- [Cantilever fixed-face checks and support evidence](../cookbook/python/cantilever-beam-check.md)
- [Signed beam-section request and checked faces](../cookbook/python/signed-beam-section-check.md)
- [Direct supplied-section flexure and shear operations](../cookbook/python/beam-section-closure.md)
- [Flat V1 supplied-check migration](../migration/beam-supplied-check-v2.md)
- REST: `POST /api/v2/design/beam` and retained path
  `POST /api/v1/design/beam/check`

## Limitations and review boundary

The facade does not generate project loads, infer reinforcement/source facts,
expand supported topology, or provide professional acceptance. Result intake,
calculation, engineering, freshness, and qualified-review axes remain separate.
Calculation provenance remains with the maintained IS 456 owners named by each
result; facade functions contain no independent formula.

## Operation docstrings

{chr(10).join(sections)}
"""


def build_outputs() -> dict[Path, str]:
    sys.path.insert(0, str(PYTHON_ROOT))
    from structural_lib.services.family_facade_registry import (
        FAMILY_FACADE_WORKFLOWS,
    )

    workflows = tuple(FAMILY_FACADE_WORKFLOWS)
    recipes = {recipe.journey_id: recipe for recipe in _recipe_specs()}
    journey_ids = {workflow.journey_id for workflow in workflows}
    if set(recipes) != journey_ids:
        raise RuntimeError(
            "Facade registry and exact-wheel recipes have different journey ids."
        )
    outputs = {
        Path(workflow.cookbook_path): _page(workflow, recipes[workflow.journey_id])
        for workflow in workflows
    }
    outputs[INDEX_PATH.relative_to(REPO_ROOT)] = _index(workflows, recipes)
    outputs[REFERENCE_PATH.relative_to(REPO_ROOT)] = _reference(workflows)
    beam_namespace = _beam_documentation_namespace()
    outputs[Path("docs/cookbook/python/beam-supplied-check.md")] = _beam_supplied_page(
        beam_namespace
    )
    outputs[Path("docs/reference/beam-facade.md")] = _beam_reference()
    outputs[Path("docs/reference/ductile-workflow-contracts.md")] = _ductile_reference()
    outputs[Path("docs/reference/building-gravity-v1-fields.md")] = _gravity_reference()
    outputs[Path("docs/reference/etabs-floor-fields.md")] = _etabs_floor_reference()
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    outputs = build_outputs()
    stale: list[str] = []
    for relative, content in outputs.items():
        path = REPO_ROOT / relative
        if args.check:
            if not path.is_file() or path.read_text(encoding="utf-8") != content:
                stale.append(relative.as_posix())
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    if stale:
        print("Stale family facade documentation:")
        for path in stale:
            print(f"- {path}")
        return 1
    if args.check:
        print(f"Family facade documentation is current ({len(outputs)} files).")
    else:
        print(f"Generated family facade documentation ({len(outputs)} files).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
