---
owner: Main Agent
status: active
last_updated: 2027-01-01
doc_type: guide
complexity: intermediate
tags: [python, compatibility, migration]
---

# Python compatibility review

**20 December 2026.** The caller inventory now resolves relative imports.
Sixteen internal references have moved to their verified destinations.
Keep the public imports. [Saved requests](#saved-input-and-result-compatibility)
now round-trip in both directions for the common 0.33.0 cases.
For newer requests see [the 0.35.0 upgrade](#upgrading-from-0340-to-0350).

This review compares the [published 0.33.0 wheel](../getting-started/releases.md#v0330-published-and-verified)
with [source 8f927524](https://github.com/Pravin-surawase/structural_engineering_lib/tree/8f92752430e39690f1b593c3c6323dac6ecf10fc).
Both report 0.33.0. The wheel SHA-256 begins with `a7ff26eb3ab8`.
The source contains later engineering corrections. Keep the distribution
digest or exact source revision alongside the request and result.

## What can be simplified

| Surface | Observed behaviour | Decision |
|---|---|---|
| Package root, service API and legacy API | All 250 declared service exports are the same objects on all three routes in both builds. The current root declares 494 names in total. | Teach one preferred route per task. Keep the aliases. Removing them saves no calculation code. |
| Typed family calls | The family wrappers own grouped inputs, units, evidence, errors and outcome envelopes. Only the beam design function itself was the identical registered owner among 13 operations. | Use the [family cookbook](../cookbook/python/family-facades.md) for new designs. Adapt existing consumers explicitly. |
| Legacy beam design and design with detailing | Flat arguments cannot express every member identity and evidence field. Changing the target to the typed operation requires constructing a different request. | Keep the flat signatures and check preservation of cases, steel, review state and schedules during migration. |
| ETABS helpers | Four older job or force helpers have different return contracts from the evidence-bound snapshot. | Keep the [held import routes](lib-pro-007-p7-compatibility-convergence.md#etabs-compatibility-boundary) separate. Never manufacture missing source identity. |
| Same name, different objects | Twenty exported names map to multiple callable or class identities. Examples include three crack-width functions, two beam geometry types and two support condition types. | Select by input, scope and result. Name equality cannot establish substitutability. |
| Internal implementation | Nine groups of four or more identical body statements span 22 definitions. Their sampled outputs, errors or warnings agreed on 57 comparisons. | Extract shared mechanics selectively. Keep family contracts, exception types and public section classes separate. |

Across all modules, the source has 1,268 explicitly exported function
paths to 642 distinct function objects and 2,302 class paths to 1,179
class objects. These totals include re-exports at multiple levels. They
are broader than the [17 managed surfaces](../reference/api-classification.json).
The [compatibility ledger](../reference/api-compatibility-ledger.json)
also tracks legacy modules, values and internal bindings. Of the function
and class paths marked as delegating in its facade and legacy symbol
records, **668** resolve to the exact proposed callable. Six legacy API
function replacements require adaptation, covering the two beam operations
and four ETABS helpers above. A matching object supports a caller move.
It provides no evidence that outside consumers have stopped using the old path.

## Repair the caller inventory first

The [original scanner](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/scripts/generate_api_classification.py)
compared incomplete relative names with fully qualified modules and skipped
imports with no source module. It also treated any package-root file as a
compatibility shim, including the CLI. The old ledger listed none of the 16
relationships below. Before migration the repaired scanner found and flagged
all 16. Each pair resolved to the same object in source and, separately,
in the published wheel.

| Maintained caller | Migrated references | Destination under the package |
|---|---|---|
| `insights/comparison.py` | `ComplianceCaseResult` | `core.data_types` |
| `insights/constructability.py` | `BeamDetailingResult`, `ComplianceCaseResult` | `codes.is456.beam.detailing`, `core.data_types` |
| `insights/design_suggestions.py` | `BeamDesignOutput`, `CostProfile`, `BeamDetailingResult` | `services.beam_pipeline`, `services.costing`, `codes.is456.beam.detailing` |
| `insights/precheck.py` | `Severity`, `check_deflection_span_depth`, `SupportCondition` | `core.errors`, `codes.is456.beam.serviceability`, `core.data_types` |
| `insights/smart_designer.py` | `BeamDesignOutput`, `CostProfile`, `get_library_version`, `design_beam_is456` | `services.beam_pipeline`, `services.costing`, then the identical flat service exports for the last two |
| `insights/types.py` | `Severity` | `core.errors` |
| `__main__.py` | `UnitsValidationError`, `SCHEMA_VERSION` through the relative pipeline module | `services.beam_pipeline` |

After migration the [caller ledger](../reference/api-compatibility-ledger.json)
records all 14 named imports and both CLI attribute reads at their destinations.
The seven files no longer use the old routes for those references. The scanner
also follows the import targets of compatibility stubs. This adds internal
destinations to the census without changing the public export lists.

Each file and symbol pair has a list of `reference_kinds`. An import may
also appear in a type annotation, direct call or other reference. Module
attribute reads, explicit re-exports and textual mentions are identified
separately. A direct call here means syntax in source. Dynamic dispatch
and consumers outside the repository are beyond this scan.

The [regression checks](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/tests/test_compatibility_convergence.py)
exercise relative levels, module aliases, local bindings, CLI classification
and the migrated references. A separate comparison of Python bytecode
and runtime identities confirmed the original and final destinations.

### What the library needs now

A Python 3.11 replay with only Pydantic 2.13.4 and its required dependencies
available matched the development environment for 22 controls. They covered
the 13 family inputs, two prechecks, beam design, suggestions, the dashboard,
CLI design and detailing, unit errors and the schema fallback. The last two
isolate CLI error and output handling. The comparison recomputed the
build-dependent beam and footing identifiers against both source trees.
Changing imports changed the package digest. Calculation values and decisions
were preserved.

Keep the typed calls, physical reinforcement checks, explicit units and
saved request readers usable on this path. Use ordinary Python to compose
sizing, candidate selection and verification. A generic building controller,
a second set of public function names and a compiled solver can wait.
Rendering and application integrations keep their own dependencies.
If large searches become necessary, first compare grouped evaluations
with full recalculation on current source. Changing link diameter can change
depth. Even a pitch-only edit requires new checks wherever spacing matters.
Recheck connected candidates before accepting a ranking.

### Slab migration boundary

A second inventory issue concerns the continuous and two-way slab routes.
The two built-in service entries named in the migration guide were not
called by the typed examples. The current wrappers use
[`_continuous_section` and `_panel_section`](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/Python/structural_lib/services/_slab_sections.py).
Preserve both legacy services while comparing their actual section inputs,
crossing order, coefficients and service coverage. A documented migration
target need not be a direct runtime delegate.

## Saved input and result compatibility

### Working with source after 0.35.0

Keep the original request before saving through an older writer. For
continuous beams, that writer can expand an omitted torque into an explicit
zero. Recover the original action from the analysis record if the distinction
matters. Do not infer which zeros were assumed.

For legacy `BeamInput`, supply each group once, either nested or flat.
Keep one value per field and use one spelling for an action. If a moment
appears as both `mu_knm=80` and `Mu=600`, reconcile the source first.
Supply torsion, axial force and service checks through a workflow that
supports the actual combination. Do not delete actions to pass validation.

Save the request separately from the checked result. Rebuild batches from
the saved members when the producer, a member or the summary has changed.
Use `to_transport_value` for typed requests and results. Geometry reloads
without computed fields and checked beam exports can now refuse edited
results. [The installed comparison](../planning/engineering-verification.md#f14-saved-input-results)
covers both directions.

### Upgrading from 0.34.0 to 0.35.0

Keep the release, original input, output and drawing revision together.
Recalculate with the target package before using a quantity, report or
ranking. A readable request can give a different decision. A rejected
request needs input corrections before any design decision exists.

| Workflow | What to supply or recheck |
|---|---|
| [Braced wall](../cookbook/python/wall-braced-axial.md) | Flat Python and HTTP callers must specify rotational restraint, reinforcement kind and confirmations for two-direction bracing, lateral resistance, diaphragm transfer and connection capacity. Check the facts against the supports before filling any fields. |
| [Straight stairs](../cookbook/python/staircase-straight-flight.md) | Declare support case, span direction, collinearity, stringers and solid cast-in-place construction for flat calls. Keep grouped v1 values. Check the flight and each landing with its own reinforcement and end details. |
| [Deep beam](../cookbook/python/deep-beam-simply-supported.md) | Supply the positions of the actual tie bars and the geometry and anchorage at both supports. Keep centre height and lever arm distinct. A missing layout can produce HOLD. Impossible packing fails. |
| Beams, columns and slabs | Preserve signs, station and case identities. For a slender axis, supply both signed end moments together, including measured zeros. Recheck the actual cage, links, layers, restraints and service actions. Check the overall status even when an individual section passes. |
| Footings | Supply placement and tolerance information for the assembled mat. Recheck both directions and bar ends. Confirm the reinforcement that continues through each shear cut. |

Beam schedule estimates round cuts upwards to the next 10 mm increment.
A 3,814 mm estimate becomes 3,820 mm. Weights and costs may increase
even when the same bars are used. Multi-leg area alone cannot establish
a cut length for an unspecified link path.

Do not invent favourable values to make a saved request load. Preserve
known failures even where other checks are incomplete. Keep schedules and
exports from older versions for comparison only.

#### Saved inputs checked on the release wheels

We replayed 351 saved requests across 13 families using isolated installs
of [0.34.0](../verification/library-0340-release-artifacts.json) and
[0.35.0](../verification/library-0350-release-artifacts.json). In each
direction, 346 matched a fresh calculation by the receiving version and
the same five invalid inputs were rejected. The saved inputs were
unchanged. These cases cover common requests. They do not cover every
flat Python or HTTP call, or guarantee older readers accept new fields.

Seven overall decisions changed.

| Original evidence | Earlier result | Rechecked result | Control |
|---|---|---|---|
| Five [6 m column details](../planning/engineering-verification.md#f11-slender-column-results) with 365 and 465 mm cross-ties | Three PASS, two HOLD | Five FAIL | Including both 135° returns and the 60 mm tails requires 375.398 and 475.398 mm in these cases. The separate 380 and 480 mm register restored three accepted schedules of 164 pieces and 194.593 kg each. The two unresolved action checks still prevented schedules. |
| Column actions from model-01 against model-02 | HOLD | STALE | The engineering decision remains HOLD. Supply actions from the current revision. |
| Deep beam with no tie layout | PASS | HOLD | With the [worked layout](../cookbook/python/deep-beam-simply-supported.md), the right end passed at 900 mm and failed at 874 mm. |

We also substituted earlier and missing build identities into each of the
346 calculated results. No altered result was eligible for reuse. A
supplied beam can refuse to export the changed result entirely. Recompute
the original request if this happens.

### Upgrading from 0.33.0 to 0.34.0

We installed the published 0.33.0 wheel and the [retained 0.34.0 wheel](../verification/library-0340-release-artifacts.json)
in separate environments. Each version read the other version's saved
requests. In each direction all 13 family requests and 333 of 338 other
requests matched that reader's fresh calculation. Both readers rejected
the same five invalid inputs with the same issue codes and paths.

Two previously passing family examples changed outcome on recalculation.
The combined footing failed with 700 mm available for straight anchorage
and 725 mm required. The isolated footing went on HOLD because the dowel
path was missing. Recheck these details in your own inputs before relying
on a previous PASS. Keep a compatible reader for requests that use new
fields such as supplied bar layouts.

### Development comparison before the version change

The wheel and source in this earlier comparison both reported 0.33.0.
The following comparisons use its actual saved requests, the preceding
source at `8a7cabeb` and the revised writer. Each reader calculated its
own fresh reference. A match means the full normalized result of reading
the other writer's request equals that reference.

| Inputs | Wheel to source | Source to wheel |
|---|---|---|
| 13 base family requests | 13 exact matches | 13 exact matches, including the five previously rejected families |
| 338 additional requests | 333 exact matches and five expected rejections | 333 exact matches and the same five rejections with matching codes and paths |
| Supplied stair landings, flat slab layout, isolated dowels, combined layers and strap rows | The newer reader preserves these five supplied layouts on reload | The wheel rejects all five. Keep the original data and use a compatible reader. |

The old development writer expanded missing reinforcement into 13 null
fields across five families. The same staircase error occurred in one of
the 338 other cases. The revised writer omits absent additions only.
An explicitly saved null stays present, including the combined footing
layer order and the ordinary slab layouts. The six affected files from
the previous writer reload with their explicit nulls intact. Their input
hashes differ from the omitted-field cases. Existing nullable bend data
and all supplied values remain part of the request.

The current family outcomes are nine PASS, two FAIL and two HOLD.
The other cases retain the distribution recorded below. The 52 malformed
family inputs kept the same issue codes and paths. The original joint
inputs still produce HOLD. The wheel exported zeros for missing orthogonal
reactions in those two examples. Preserve those exports separately from
the original requests. They have different identities and both lack
complete evidence. The original combined footing still fails anchorage
at 700 mm available against 725 mm required.

### Read a saved request

Keep the original output, build and input together. Use the family that
owns the request, for example a combined footing in development.

```python
from structural_lib.design import summarize
from structural_lib.design.is456 import combined_footing

def recheck(saved_request_json: str):
    request = combined_footing.load_json(saved_request_json)
    result = combined_footing.design(request)
    view = summarize(result, current_request=request)
    return view, result.to_dict()
```

Store the new result separately. Its envelope identifies the contract,
calculation, input hash, library version and `library_content_identity`
(SHA-256 over package Python and JSON files). A missing or different
build fingerprint makes a previous calculation stale for reuse. This
applies even when the version, case ID and request hash match. The
engineering outcome stays available for historical comparison. All 346
accepted examples became ineligible when given either a missing fingerprint
or the preceding build's fingerprint. The reader still requires the right
request. A fingerprint alone cannot establish that a saved calculation is
correct or that third-party data is trustworthy.

Geometry, force and batch **input** files remain readable. Recompute an
old batch result cache from its inputs. Regenerate design-derived detailing
from a current calculation before producing a schedule. Old unbound result
files remain readable as historical JSON. Reconstructing result objects
from the older keyword lists still fails for 17 constructors. No default
can safely invent the missing checks. The unchanged wheel cannot enforce
the new build checks for its own callers.

### Original review at `8f927524` before the repair

| Evidence | Observed outcome |
|---|---|
| 415 published modules, 460 current modules | All imported in separate interpreters under Python 3.11. All 3,713 names explicitly declared by the released modules remain declared. Current count is 3,750. |
| Other importable names | 32 names outside the declaring modules' export lists disappeared, including incidental imports. No maintained direct references were found for those exact paths. Dynamic and third-party use remains unknown. |
| Signatures | Of 1,796 distinct released callable and class objects behind explicit exports, 1,742 retained the same call shape, 29 gained optional arguments, eight changed defaults or parameter kinds, and 17 result or detail constructors gained required fields. The previous keyword sets fail to bind on those 17. |
| [13 family inputs](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/Python/tests/data/benchmark_vectors/family_review_inputs.json) | Every request saved by the wheel reproduced a fresh current calculation when loaded and rerun. Nine current PASS, two FAIL and two HOLD. All 13 case-identity edits produced STALE. The 52 invalid-input comparisons retained structured codes and paths. |
| Reverse direction | Five current encodings were rejected by the release. Staircase, flat slab and all three footing families emitted new optional fields with null values in the base examples. Eight encodings loaded. The cases with real bar layouts or dowel paths require the newer implementation. |
| 338 further requests across 45 files | Both versions accepted 333 and rejected the same five controls. All accepted inputs reloaded and recalculated within each build. Of these 333 results, 224 matched exactly in normalized JSON and 109 differed while keeping their outcome. |
| Beam geometry, forces, batch inputs and batch results | All four sample cache formats loaded in both directions and matched the corresponding typed data. This establishes readability only. |
| Two saved beam jobs and one detailing document | The job results gained stirrup records. The detailing control retained 100 mm link spacing, nine schedule items and 87.14 kg when passed between versions. |

The 338 requests include continuous and cantilever beams, sections,
detailing, service checks, column interaction, slenderness, circular and
mixed cages, catalogues, slabs and stairs. Their recorded outcomes were
90 PASS, 99 FAIL, 111 HOLD, 26 STALE, seven NOT_EVALUATED and five input
rejections. Duplicate stations, inconsistent flange identity, conflicting
column demand and double magnification remain invalid. These are software
compatibility checks on the same inputs. They do not certify a building.

### Preserve corrections when upgrading

- The isolated footing example moves from PASS to HOLD without an
  evidenced dowel path. The combined footing moves from PASS to FAIL
  with 700 mm available and 725 mm required under its full-stress screen.
  Keep the [physical limits](../verification/footing-system-reference-replay.md#supplied-footing-edits-and-anchorage).
- Both original 0.33.0 joint inputs load, then move from PASS to HOLD.
  The lower column axial cut, orthogonal reaction and direct nodal load
  are missing. Never infer zero. The later complete specimens and the
  saved frame example retain their scoped checks.
- Four supplied-beam controls changed from PASS, PASS, FAIL, PASS to
  FAIL, FAIL, FAIL, PASS. Retain the physical-depth corrections. A
  serialized explicit 100 mm² link area also differs from omitting the
  area in today's flat input constructor. Preserve supplied values.
- Six family examples retained the same result identity across builds
  while the serialized calculation changed. This includes added evidence
  and a change in the reported precision of the torsion rate. A package
  version and an input hash alone cannot distinguish these calculations.

Use the original typed loader, rerun the calculation, then summarize the
live result with the current request. Preserve the old output as historical
evidence. A saved result dictionary has no supported generic conversion
to a fresh design. Avoid rebuilding result classes from old fields.
Do not drop unrecognized fields to make a request load in an older build.

## After 0.35.0

The [F14 installation replay](../planning/engineering-verification.md#f14-installed-results)
compares the published release to local source with the same version
string. Preserve the original request, source files and build identity.
Recalculate before reuse. Read-only comparisons with previous reports
must preserve their original date, scope and limitations.

| If the workflow previously did this | Recovery on the corrected source |
|---|---|
| Passed both a legacy and current name for one load, or repeated a JSON key | Resolve the source value, keep one supported field with explicit units and retry. Preserve the distinction between omission, null and an explicit zero. |
| Stored a geometry display dump | Use `save_geometry` or `beam.model_dump_json(round_trip=True)` for geometry inputs. Recompute the length, vertical flag and effective depth. The display JSON includes derived outputs that the strict input rejects. |
| Passed a saved result or changed a calculated row | Reload the input with the matching family loader. Recalculate, summarise with the current request and check review status. Keep the five invalid controls as errors. |
| Imported independent maxima as one simultaneous load | Return to the signed station records and original case. Use the strict import ledger. Use a suitable concurrent method when other actions are present. Never erase axial force to make a bending-only job load. |
| Relied on old ETABS envelope output | The legacy result appends optional `pu_kn` and `unique_name` fields. Read CSV by header. Zero in an old file cannot prove that axial load was measured. Check the model and original station rows again. |
| Restored a snapshot without the underlying case, row, units or member match | Recreate the capture on the same locked model. Select the intended output first for the legacy pilot. Preserve finished dependencies, source axes and releases. Keep non-additive extrema for separate comparison only. |
| Used a prior workbook, report, drawing or schedule | Reimport the original data and regenerate. Correct ambiguous columns or malformed rows. Keep unavailable ratios blank or null. Use checked station positions when supplied. The single-pitch workflow no longer increases midspan spacing. |

Legacy previews, checked results and office approval have different
scopes. The public wrappers remain supported. Keep prior files for
reproduction and use an isolated 0.35.0 installation to investigate a
difference. A historical PASS cannot override a current failure or HOLD.

## Recommended order

1. Completed the caller migration. Keep the new destinations and the
   existing external routes covered when changing the ledger.
2. Retain the [shortlist and search controls](../planning/engineering-verification.md#f13-optimisation-results)
   alongside the two-way saved checks. Recheck actual reinforcement,
   connections, schedules, quantities and costs before ranking.
3. When those workflows need edits, consolidate the repeated argument resolver in beam and column
   services, then the CLI and job CSV cell formatter. Check keyword spelling,
   warning locations and output bytes. Both argument resolvers still mention a
   past removal version. Reconcile the message with the actual supported policy.
4. Consider the three small groups of repeated slab validators within their
   own exception families. Keep the T and L section types distinct. The
   repeated metadata conversion and ETABS file hashing need no public change.
5. Review public retirement only with a proven replacement, consumer
   transition, rollback and [deprecation decision](../reference/deprecation-policy.md).
   There is no verified public removal in this review.

## Evidence boundary

The inventory inspected 1,383 tracked Python files and notebooks and
screened 878 JSON paths, including two TypeScript configuration files
using non-JSON syntax. Imports, direct references and defined bodies
were examined separately from tests, examples and historical material.
The replay sampled executable contracts. It did not execute every function
or prove absence of callers in external applications. Use the existing
[focused compatibility checks](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/Python/tests/test_compatibility_convergence.py),
[family controls](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/Python/tests/integration/test_family_facade_convergence.py)
and [saved detailing controls](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/Python/tests/regression/test_serialized_design_detailing.py)
when changing a reader or moving a caller.

The G+1 building remains on HOLD. D13D stays paused by owner instruction.
