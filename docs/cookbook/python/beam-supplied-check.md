---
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
    r"""{
    "actions": {
        "mu_knm": 150.0,
        "primary_tension_face": "BOTTOM",
        "vu_kn": 60.0
    },
    "correlation_id": "DOC-B1-ULS-1",
    "identity": {
        "case_id": "ULS-1",
        "member_id": "B1",
        "story": "L1"
    },
    "materials": {
        "fck_nmm2": 25.0,
        "fy_nmm2": 500.0,
        "fy_transverse_nmm2": 415.0
    },
    "reinforcement": {
        "bar_type": "deformed",
        "clear_cover_mm": 40.0,
        "compression_or_hanger": {
            "bars_per_layer": [
                2
            ],
            "diameter_mm": 12.0
        },
        "has_standard_bend_at_end": true,
        "has_standard_bend_at_start": true,
        "source_reference": "reviewed schedule B1-R1",
        "stirrup_diameter_mm": 8.0,
        "stirrup_legs": 2,
        "stirrup_spacing_mm": 150.0,
        "tension": {
            "bars_per_layer": [
                4
            ],
            "diameter_mm": 20.0
        }
    },
    "schema_version": "beam-supplied-check/v2",
    "section": {
        "D_mm": 500.0,
        "b_mm": 300.0,
        "effective_depth_basis": {
            "clear_cover_mm": 40.0,
            "stirrup_diameter_mm": 8.0,
            "tension_bar_diameter_mm": 20.0
        }
    },
    "selection": {
        "effective_depth_tolerance_mm": 1.0,
        "maximum_bars_per_layer": 8,
        "maximum_layers": 2,
        "nominal_max_aggregate_size_mm": 20.0,
        "objective": "min_area",
        "permitted_diameters_mm": [
            12.0,
            16.0,
            20.0,
            25.0
        ],
        "source_reference": "reviewed project bar catalogue P1"
    },
    "source_provenance": "reviewed supplied reinforcement schedule",
    "support": {
        "end_width_mm": 2000.0,
        "source_reference": "reviewed supports C1 and C2",
        "start_width_mm": 2000.0
    }
}"""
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

mixed = beam.check_supplied(beam.load_supplied_check({**larger, "support": None}))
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
