---
owner: Main Agent
status: active
last_updated: 2026-12-20
doc_type: guide
complexity: intermediate
tags: [python, compatibility, migration]
---

# Python compatibility review

**Decision for 20 December 2026.** Keep the public imports. First correct the
caller inventory, then migrate the verified internal imports. Keep old
requests readable and recalculate results before use. No API retirement or
release is scheduled.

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

The scanner in [generate_api_classification.py](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/scripts/generate_api_classification.py)
checks an imported module name against known full names. Relative imports
need the enclosing package and the import level. In the module-less form,
the name following `import` can itself be a module. The current ledger
missed all the following source-to-symbol relationships.

| Maintained caller | Current references to migrate | Destination under the package |
|---|---|---|
| `insights/comparison.py` | `ComplianceCaseResult` | `core.data_types` |
| `insights/constructability.py` | `BeamDetailingResult`, `ComplianceCaseResult` | `codes.is456.beam.detailing`, `core.data_types` |
| `insights/design_suggestions.py` | `BeamDesignOutput`, `CostProfile`, `BeamDetailingResult` | `services.beam_pipeline`, `services.costing`, `codes.is456.beam.detailing` |
| `insights/precheck.py` | `Severity`, `check_deflection_span_depth`, `SupportCondition` | `core.errors`, `codes.is456.beam.serviceability`, `core.data_types` |
| `insights/smart_designer.py` | `BeamDesignOutput`, `CostProfile`, `get_library_version`, `design_beam_is456` | `services.beam_pipeline`, `services.costing`, then the identical flat service exports for the last two |
| `insights/types.py` | `Severity` | `core.errors` |
| `__main__.py` | `UnitsValidationError`, `SCHEMA_VERSION` through the relative pipeline module | `services.beam_pipeline` |

Verify the 14 named imports and two CLI attribute uses **before** moving
callers. All 16 target objects matched in the current interpreter. Then
check the CLI schema and unit errors, prechecks, suggestions, representative
designs and generated ledger after migration. Do not count an import,
a type annotation, a module re-export and a runtime call as equivalent.

A second inventory issue concerns the continuous and two-way slab routes.
The two built-in service entries named in the migration guide were not
called by the typed examples. The current wrappers use
[`_continuous_section` and `_panel_section`](https://github.com/Pravin-surawase/structural_engineering_lib/blob/8f92752430e39690f1b593c3c6323dac6ecf10fc/Python/structural_lib/services/_slab_sections.py).
Preserve both legacy services while comparing their actual section inputs,
crossing order, coefficients and service coverage. A documented migration
target need not be a direct runtime delegate.

## Saved input and result compatibility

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

## Recommended order

1. Fix relative imports and module attributes in the ledger. Migrate the
   verified internal callers and keep both old and new import routes covered.
2. Define the saved-input reader and writer compatibility matrix. Distinguish
   newly absent optional data from explicit values. Record the producing
   build in saved evidence. Compare exact results and failures by family.
3. Consolidate the repeated deprecated-argument resolver in beam and column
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
