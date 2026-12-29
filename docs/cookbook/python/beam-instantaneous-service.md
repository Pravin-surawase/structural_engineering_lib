---
owner: Main Agent
status: active
last_updated: 2026-12-29
doc_type: guide
complexity: advanced
tags: [beam, serviceability, deflection, cracking, is456]
---

# Check instantaneous beam deflection and flexural cracking

Use `beam.load_instantaneous_service` and `beam.check_instantaneous_service`
with one current service load case. The input includes the physical section,
bar positions, member and reinforcement revisions, and explicit deflection
and crack limits.

On the current source after 0.34.0, use a service combination ID distinct
from the declared ULS combinations. A single section must lie on the
declared span. The declared link bends must enclose the bars. Supply
centroid stress in the lower-level check. Plane sections give the stress
at the outer tensile layer for the Annex F applicability check. An
out-of-range stress leaves crack width on HOLD even if deflection already
fails. An uncracked station has no calculated crack width. The HTML and
`summarize` outputs retain the checked values and their limits.
Recalculate from the saved request when the input, result or build changes.

## Run the worked example

Install the wheel built from the matching 0.35.0 source candidate. Copy the
[example script](../../../Python/examples/beam_instantaneous_service.py)
and the [frozen cases](../../verification/library-029-serv01-beam-service.json).

```bash
python beam_instantaneous_service.py --reference library-029-serv01-beam-service.json \
  --case two_span --output-dir two-span
python beam_instantaneous_service.py --reference library-029-serv01-beam-service.json \
  --case multilayer --output-dir multilayer
python beam_instantaneous_service.py --reference library-029-serv01-beam-service.json \
  --case two_span_tight_limit --output-dir limit-exceeded
python beam_instantaneous_service.py --reference library-029-serv01-beam-service.json \
  --case missing_service_load --output-dir service-held
```

```python
import json
from pathlib import Path

from structural_lib.design.is456 import beam

cases = json.loads(Path("library-029-serv01-beam-service.json").read_text())["cases"]
request = beam.load_instantaneous_service(cases["two_span"]["request"])
result = beam.check_instantaneous_service(request)
assert result.engineering_status.value == "PASS"
assert result.calculation["long_term_status"] == "HOLD"

stale = beam.load_instantaneous_service(cases["stale_reinforcement"]["request"])
held = beam.check_instantaneous_service(stale)
assert held.envelope.overall_status.value == "STALE"
assert held.calculation["instantaneous"] is None
report = beam.render_instantaneous_service_html(held)
assert "Freshness STALE" in report
```

## Request and output reference

| Operation | Arguments and return |
| --- | --- |
| `beam.load_instantaneous_service(value)` | Accepts a mapping, JSON text, UTF-8 bytes or `BeamInstantaneousServiceInputV1`. Returns the validated input or raises `InputContractError`. |
| `beam.check_instantaneous_service(request)` | Takes the typed input and returns its result envelope, beam-line deflection and signed station checks when evaluated. |
| `beam.render_instantaneous_service_html(result)` | Takes the checked result and returns an HTML string with result status, freshness, qualified review and the recorded input hash. |

| Input | Contract |
| --- | --- |
| `schema_version` | Defaults to `is456-beam-instantaneous-service-input/v1`. |
| `identity` and `member` | Required. Give the family and case identities and a `member_id` matching the nested `member`. Identity `story` and `source_reference` default to null. Supply the rectangular [signed section](signed-beam-section-check.md) or [two-span member](continuous-beam-check.md) with current analysis and actual bar revisions. |
| `span_mm` | Required, 1,000–15,000 mm. Supply the span length for the section or the common centre-to-centre span for equal spans. The simply supported profile requires at least four section depths. |
| `service_load` | Defaults to null and holds evaluation. Give `combination_id`, `analysis_revision`, `reinforcement_revision`, `source_reference`, `uniform_load_kn_per_m` (0–1,000) and `midpoint_load_kn` (0–2,000). Each span receives the same UDL and midpoint load. Supply zero for an absent load component. |
| `exposure` | Required. Use `mild`, `moderate`, `severe`, `very_severe` or `extreme`. |
| `instantaneous_deflection_limit_mm` and `crack_width_limit_mm` | Each defaults to null and holds evaluation. Supply positive limits. The crack limit must be at most 0.3 mm and meet the exposure ceiling. |

Use `--input` for a complete request JSON or `--reference` and `--case`
for a fixture. The example defaults to the shipped reference path and
`two_span`. Give a fresh `--output-dir` to write JSON and HTML. The example
prints result JSON and returns exit code 2 for malformed request input.

The two-span case uses two equal 4 m spans, mirrored longitudinal steel
depths, 11.25 kN/m uniform load per span and a 70 kN point load at
each midspan. The support-centre moment is −75 kN·m and the midpoint
moment is +55 kN·m. The resolved maximum instantaneous displacement is
1.7727 mm. The crack checks use the actual top and bottom bars at the
hogging and sagging moment extrema. For the 3 m simply supported
multilayer example, 106.667 kN/m produces a 120 kN·m midpoint moment and
1.5476 mm instantaneous displacement.

The [independent replay](../../verification/check_library_029_serv01_reference.py)
uses the elastic force method and integrates moment divided by stiffness.
The library uses the beam-line stiffness solver and a constant fully
cracked stiffness computed from all actual bar layers. It records the
cracking moment and uses the unmodified elastic tension-surface strain in
the Annex F width expression. The check uses each face’s edges and outer bar-gap midpoints. It requires
equal outer bar diameters and each inner bar to sit behind an outer bar of
equal or greater diameter.
The input's exposure class bounds the supplied crack limit.

The service load case provides the UDL and midpoint point load directly.
The accompanying section or member request supplies geometry and its
revision. The instantaneous check keeps its own calculation identity and
reports separate from the supplied-action strength checks.

A missing load case or limit, a stale revision, or geometry outside the
profile gives HOLD. A calculated limit exceedance gives FAIL. Long-term
deflection stays HOLD in this instantaneous check. A [finite-age service history](beam-finite-service-history.md)
accepts prescribed material and load history for a simply supported gravity beam. The profile excludes torsional and shear cracking, unequal
continuous spans and flanged sections.

## Check serviceability from supplied calculations

The lower-level `structural_lib.beam` operations take one typed request.
Their operation result exposes `execution`, `engineering`, `outputs` and
`diagnostics`. Numeric inputs must be finite real values. A Boolean cannot
stand for a dimension, factor or result. Invalid numeric input returns
`rejected_input` with the affected field and no result value.

| Operation | Required inputs and options |
| --- | --- |
| `deflection_limit(DeflectionLimitRequest(...))` | Give `profile_id`, `span_mm`, and `criterion` of `DeflectionCriterion.TOTAL_FINAL` or `AFTER_FINISHES`. `selected_source` defaults to `LimitSource.CODE`. If using `PROJECT` or `SUPPLIED`, set only its matching limit field, `project_limit_mm` or `supplied_limit_mm`. Both default to null. The selected limit can be stricter than the code ceiling. |
| `crack_width_limit(CrackWidthLimitRequest(...))` | Give `profile_id`, a typed `ExposureClass`, and a Boolean `cracking_harmful`. The same source and optional override fields apply. The exposure and harm classification set the ceiling. |
| `check_deflection(DeflectionCheckRequest(...))` | Give `profile_id` and a `DeflectionMethod`. The `screening`, `calculated`, `total_limit` and `after_finishes_limit` fields default to null. For `SPAN_DEPTH_SCREENING`, provide only `screening`. For `CALCULATED_COMPONENTS`, provide `calculated` and both matching-span limits with distinct criteria. |
| `check_crack_width(CrackWidthCheckRequest(...))` | Give `profile_id`, `member_id`, `station_id`, `service_action_row_id`, `reinforcement_revision_id`, `section_width_mm`, `section_depth_mm`, `neutral_axis_depth_from_compression_face_mm`, `tension_face`, `bars`, `surface_point_x_from_left_mm`, `service_steel_stress_n_per_mm2`, `steel_yield_strength_n_per_mm2`, `steel_modulus_n_per_mm2`, `mean_strain_at_tension_surface` and `limit`. Use the physical `Face` enum and actual `BarPosition` values. An explicit null strain holds evaluation. |

The four requests default `code_data_revision_id` to `is456-wp04-v1`.
`DeflectionScreeningBasis` requires `effective_span_mm`, `effective_depth_mm`,
typed `support_condition`, the `tension_steel_modification_factor`,
`compression_steel_modification_factor`, `flanged_section_modification_factor`,
and the `span_support_reference` and `modification_factors_reference`.
It returns a span/depth ratio check. The figure factors come from the
supplied evidence.

For `CalculatedDeflectionBasis`, supply the `service_action_snapshot_id`,
`total_service_action_row_ids`, `sustained_service_action_row_ids`,
`analysis_result_id`, `reinforcement_revision_id`, `effective_span_mm`,
`instantaneous_total_deflection_mm`, `instantaneous_sustained_deflection_mm`,
`creep_multiplier`, `shrinkage_deflection_mm`, `finish_installation_age_days`,
`deflection_at_finish_installation_mm`, `age_at_loading_days`,
`assessment_age_days`, `sustained_duration_days`, `relative_humidity_percent`,
`notional_size_mm`, `stiffness_method`, `cracking_method`, `creep_method` and
`shrinkage_method`. Nullable age, environment and method fields require
evidence for evaluation.

```python
from structural_lib.beam import DeflectionCriterion, DeflectionLimitRequest, deflection_limit

request = DeflectionLimitRequest("service-example", 6000, DeflectionCriterion.TOTAL_FINAL)
result = deflection_limit(request)
assert result.engineering.value == "pass"
assert result.outputs["limit_mm"] == 24
```
