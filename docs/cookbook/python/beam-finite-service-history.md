---
owner: Main Agent
status: active
last_updated: 2026-11-13
doc_type: guide
complexity: advanced
tags: [beam, serviceability, creep, shrinkage, is456]
---

# Check a finite-age beam service history

Use `beam.load_finite_service_history` and `beam.check_finite_service_history`
for a simply supported rectangular beam under a sustained gravity UDL and
an additional transient UDL at assessment. Supply the actual bar layers,
both current service cases, and cumulative creep and shrinkage inputs for
the finish and assessment dates.

```bash
python beam_finite_service_history.py --reference library-029-serv02-beam-history.json \
  --case multilayer_history --output-dir history
python beam_finite_service_history.py --reference library-029-serv02-beam-history.json \
  --case missing_sustained --output-dir held-history
```

Use the [example script](../../../Python/examples/beam_finite_service_history.py)
and the [frozen cases](../../verification/library-029-serv02-beam-history.json)
with the wheel built from the matching 0.32.1 source candidate. For application code, pass a complete
request to the loader and send the checked result to
`beam.render_finite_service_history_html`. The HTML and JSON carry the same
input hash and retain qualified review status.

## Request and output reference

| Operation | Arguments and return |
| --- | --- |
| `beam.load_finite_service_history(value)` | Accepts a mapping, JSON text, UTF-8 bytes or `BeamServiceHistoryInputV1`. Returns the validated input or raises `InputContractError`. |
| `beam.check_finite_service_history(request)` | Takes the typed input and returns bound instantaneous and history evidence. Check the result envelope before using numerical outputs. |
| `beam.render_finite_service_history_html(result)` | Returns the report for the checked finite history, including engineering, calculation, freshness and qualified-review states. |

The input uses the [instantaneous member and load fields](beam-instantaneous-service.md#request-and-output-reference)
with `schema_version` defaulting to `is456-beam-finite-service-history-input/v1`.
The `service_load` is the total at assessment and must be a separate case
from the sustained load.

| Additional field | Contract |
| --- | --- |
| `history` | Defaults to null and holds history evaluation. Give `sustained_load` with the service-load fields. It also defaults to null. Supply `loading_age_days`, `at_finishes`, `at_assessment`, `relative_humidity_percent` (greater than 0 to 100), `notional_size_mm` (greater than 0 to 3,000), `finish_added_load_kn_per_m` (zero for the supported profile), `source_reference` and `bending_basis` of `downward_gravity`. Both load cases need zero midpoint load for the bounded history. |
| Age stages | Each stage supplies `age_days` (greater than 0 to 36,500), `creep_coefficient` (0–10) and `shrinkage_strain` (0–0.003, dimensionless). Loading, finishes and assessment must be ordered. Enter nondecreasing cumulative material values. |
| `unequal_span_basis` | Defaults to null for simply supported or equal-span cases. For the unequal-span case supply `axial_restraint="free"`, `shrinkage_profile="uniform_through_section"` and `source_reference`. Restraint or nonuniform shrinkage holds this profile. |

The example accepts `--input` for a complete JSON request or `--reference`
and `--case` for a frozen fixture. Its defaults use the reference path and
`multilayer_history`. Supply a fresh `--output-dir` for JSON and HTML.

```python
import json
from pathlib import Path
from structural_lib.design.is456 import beam

cases = json.loads(Path("library-029-serv02-beam-history.json").read_text())["cases"]
complete = beam.load_finite_service_history(cases["multilayer_history"]["request"])
result = beam.check_finite_service_history(complete)
assert result.engineering_status.value == "PASS"
assert "Qualified review required" in beam.render_finite_service_history_html(result)

incomplete = beam.load_finite_service_history(cases["missing_sustained"]["request"])
held = beam.check_finite_service_history(incomplete)
assert held.engineering_status.value == "HOLD"
assert held.calculation["history"] is None
```

The 3 m example applies 64 kN/m on day 28. The finish measurement is day 90,
with zero added finish load. At day 365 the total load is 106.667 kN/m,
including the transient share. The sample assumes cumulative creep
coefficients 0.6 and 1.2, and shrinkage strains 0.00010 and 0.00022 for
the two dates. Use project-specific finite-age evidence for these inputs.
The humidity and notional size fields record the context of that evidence.

The calculation recomputes the neutral axis and inertia at each effective
concrete modulus with all actual bar layers. It uses the actual tension
steel centroid and both face areas in the Annex C-3 shrinkage expression.
The [independent replay](../../verification/check_library_029_serv02_reference.py)
gives 1.20189 mm on day 90 and 2.09958 mm on day 365. The resulting
after-finishes deflection is 0.89769 mm. The calculated flexural crack
width at assessment is 0.16474 mm using the sustained and transient strain
planes, with zero tension-stiffening credit.

The history treats shrinkage through the Annex C deflection component.
The crack width covers flexural strain. The profile holds reverse bending,
added finish loads and histories outside the declared basis. It requires separate checks for torsional and shear cracking.

## Replay an equal two-span history

```bash
./scripts/python_runtime.sh Python/examples/beam_finite_service_history.py \
  --reference docs/verification/library-029-serv02-beam-history.json \
  --case continuous_history --output-dir output/continuous-history
```

Both 4 m spans have the same UDL and mirrored top and bottom bars. The
sustained and assessment loads are 20 and 32 kN/m per span. Uniform
shrinkage has zero flexural curvature on this symmetric section. The
finish and assessment deflections are 0.92172 and 1.48461 mm, with the
maximum at 1686.14 mm from the outer support. The increase after finishes
is 0.56289 mm. The support hogging crack is 0.14198 mm. The sagging station
is below the cracking threshold. The report retains each face and its
station. A stale sustained reinforcement revision holds the history.

## Replay an unequal two-span history

```bash
./scripts/python_runtime.sh Python/examples/beam_finite_service_history.py \
  --reference docs/verification/library-030-serv02-unequal-span.json \
  --case unequal_history --output-dir output/unequal-service-history
```

Use a prismatic rectangular section with a mirrored continuous cage.
Take both span lengths from the support centrelines and set `span_mm`
to the longer span. Supply a current signed row at every declared
station for the total and sustained cases. Include the two sides and
faces of the interior support, both span sagging peaks and each
deflection extremum. Each load case applies one uniform downward
load to both spans. The `unequal_span_basis` declares free axial
shortening and uniform through-depth shrinkage.

The 4 m and 5 m example has a 250 × 550 mm section with three Ø20
bars per face. Both spans carry 20 kN/m sustained and 32 kN/m at
assessment. The 5 m span governs at 4.647 mm after 365 days, with a
1.762 mm increase after finishes. The 4 m span has an upward
extremum of 0.170 mm near the interior support. The interior support
governs flexural crack width at 0.2081 mm. The report checks the
limits against each span length and identifies the governing stations.

The 0.20 mm crack-limit control fails at the interior support.
Missing history, stale reinforcement or a missing signed sustained
row hold the history. The method uses one cracked stiffness per age
throughout the prismatic member and gives zero flexural shrinkage
curvature for the prescribed symmetric, axially free case.
[Independent unequal-span replay](../../verification/check_library_030_serv02_unequal_span_reference.py)
