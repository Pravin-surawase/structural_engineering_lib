---
owner: Maintainers
status: active
last_updated: 2026-12-25
doc_type: reference
---

# WP08 beam candidate ranking and optimization

WP08 adds deterministic search orchestration to the reusable library without
moving beam design formulas into an optimizer. AO05 ranks supplied candidate
evidence. AO21 first expands a finite physical domain and then applies AO05.
Both operations are pure, portable, and independent of Excel and ETABS.

## Operations

| Catalogue | Semantic ID | Python | .NET |
|---|---|---|---|
| AO05 | `structural.candidate.rank/v1` | `structural_lib.beam_optimization.rank_candidates` | `StructuralEngineering.Optimization.CandidateRankingOperations.Rank` |
| AO21 | `structural.beam.optimize/v1` | `structural_lib.beam_optimization.optimize_beam` | `StructuralEngineering.Optimization.BeamOptimizationOperations.Optimize` |

`CandidateRankingContext` binds one project basis, profile, member, topology,
action revision, design scope, baseline analysis revision, and reference AO17
member result. The reference result freezes the expected leaf set. Each
candidate AO17 result must reproduce that set exactly; an application cannot
submit a shorter list to hide flexure, shear, torsion, serviceability,
anchorage, lap/curtailment, seismic, or arrangement evidence.

`DiscreteCandidateDomain` contains these required axes:

- one or more section choices: width, overall depth, concrete strength, and
  any declared model-impact categories;
- one or more longitudinal choices: top and bottom count, diameter, layers,
  and steel grade;
- one or more transverse choices: link diameter, grade, legs, and spacing;
- an explicit maximum candidate count, baseline section, revision identities,
  source references, and limitations.

AO21 expands the Cartesian product only when it fits the declared bound and
the portable hard ceiling of 100,000 candidates. A
candidate ID includes the domain revision and choice IDs. Its separate physical
definition ID includes only physical values. In Python method v3, differently
labelled choices of the same layout can share evidence only when neither
declares additional changes. A change of load or support still needs its own
evaluation. Retain the duplicate reason and traverse by ascending candidate ID.
Regenerate older evaluations before reuse.

## Evaluation evidence

`CandidateEvaluation` carries immutable result bindings and typed outputs from:

- AO17 member design, with `reinforcement_revision_id` equal to the candidate
  ID;
- AO04 quantities, with `detail_revision_id` equal to the candidate ID;
- AO20 cost when cost is an objective, bound to the exact quantity result;
- a candidate-specific analysis snapshot when coupled reanalysis is required.

Every binding records operation ID, result ID, normalized input ID,
calculation ID, all result states, and a canonical typed-output payload ID.
Changing a typed output while retaining its old binding makes the candidate
incomplete.

A required applicable leaf qualifies only when its execution is completed,
applicability is applicable, engineering is pass, completeness is complete for
scope, freshness is current, and the AO17 qualification agrees. A failed leaf
is an engineering exclusion. Missing, partial, stale, unevaluated, or required
`not_applicable` evidence is incomplete. `not_applicable` qualifies only when
the frozen profile expected that state and its completed evidence reports
engineering `not_evaluated`.

## Analysis coupling

Each candidate retains one coupling class:

| Class | Trigger |
|---|---|
| `fixed_action` | actual bars, detailing, bar paths, BBS, rates/cost, or report options |
| `reanalysis_required` | section property, material/stiffness, release, offset, self-weight/mass, load, combination, support, mesh, or analysis-setting change |
| `unresolved` | unknown model impact or insufficient mapping |

In `fixed_actions` mode, every evaluation uses the baseline analysis revision.
A section-changing candidate may be ranked, but the output scope remains
`finite_domain_fixed_actions_common_force_assumption`.

In `coupled_reanalysis` mode, a candidate with model-changing inputs needs a
versioned policy that requires an owned model copy and fresh candidate-specific
analysis evidence. The evidence binds the baseline revision, candidate
physical definition, new analysis revision, snapshot result, payload,
completion, and freshness. WP08 does not mutate ETABS; a later host supplies
that evidence.

## Objectives and claims

An objective profile supplies an ordered, unique list chosen from cost, steel
mass, section depth, embodied carbon, concrete volume, formwork area,
congestion, and utilization reserve. Cost, steel, concrete, and formwork values
come from the bound WP07 outputs. Carbon and congestion need their own value and
basis identity. Tie breakers are ordered explicitly; candidate ID is always
appended as the final deterministic tie.

For cost ranking, price every rankable candidate in the same currency
using a common dated rate profile, revision, geography, cost scope, and
unit rates. Use one overhead and tax policy in that rate revision. The
ranker orders the original decimal totals. Mixed currencies produce
`OBJECTIVE.COST_CURRENCY_MISMATCH`, and conflicting declared pricing
bases produce `OBJECTIVE.COST_BASIS_MISMATCH`. The affected cost ranking
returns `evidence_incomplete` with no selected candidate. The original
estimate values, currency units, and result identities remain in the
evaluation ledger. Steel-mass ranking uses the quantity results alone.

Python binds prices to the measured quantity result and its actual payload.
Use one overlap policy for concrete volume, one measurement rule for
formwork, and a common basis per carbon or congestion objective.
Incomparable evidence leaves the selection incomplete. Recheck the
[bounded search controls](../../planning/engineering-verification.md#f13-optimisation-results)
when changing measurement rules or rates.

`evaluation_budget` counts candidate evaluations rather than elapsed time.
Supplied evaluations must be the canonical prefix of unique physical,
resolved-coupling candidates. The caller records whether the prefix ended by
completion, budget, or cancellation.

| Terminal state | Meaning | Allowed claim |
|---|---|---|
| `complete_enumeration` | every unique candidate has complete evidence and at least one passes | selected candidate and finite-domain optimum |
| `no_feasible_candidate` | every unique candidate has complete evidence and all fail engineering | finite-domain infeasibility |
| `budget_exhausted_incomplete` | evaluation budget stopped a proper prefix | best evaluated candidate only |
| `cancelled_incomplete` | caller cancelled a prefix | best evaluated candidate only |
| `evidence_incomplete` | any required evidence or coupling classification is unresolved | provisional complete-evidence candidates only |

Every generated candidate appears in the domain. Every evaluated, failed,
incomplete, unevaluated, or physical-duplicate candidate appears in the
evaluation/exclusion ledger with identities and reason codes. Partial search
never sets `selected_candidate_id`, `optimality_claimed`, or
`infeasible_claimed`.

The exact wire records and cross-language fixtures are in
`contracts/structural-engineering/schemas/wp08.schema.json` and
`contracts/structural-engineering/conformance/wp08-vectors.json`.

## Project candidate search projections

`search_beam_candidates_v1(request, /, *, criteria, catalogue,
source_results=(), service_action_rows=())` in
`structural_lib.services.beam_candidate_search` evaluates a bounded
project candidate domain. The public functions are also available from
`structural_lib`.

| Operation or input | Required arguments | Optional arguments and defaults |
| --- | --- | --- |
| `build_beam_candidate_search_domain_v1` | Positional `draft`, keyword-only `criteria` and `catalogue` | None. Candidate IDs and hashes are unique, and the returned domain is ordered by candidate SHA-256. |
| `BeamCandidateSearchDomainDraftV1` | `domain_id`, `criteria_sha256`, `catalogue_sha256`, `candidates`, `source_references`, `limitations` | `traversal_order="CANDIDATE_SHA256_ASC"`, `permitted_pruning_rules=("NONE",)`. |
| `BeamCandidateSearchRequestV1` | `search_id`, a sealed `domain`, `maximum_generated_candidates`, `maximum_evaluated_candidates` | `schema_version="beam-candidate-search-request/v1"`. The criteria can reduce the two request bounds. |
| `search_beam_candidates_v1` | Positional `request`, keyword-only `criteria` and `catalogue` | `source_results=()`, `service_action_rows=()`. Supply current source results and sealed service rows when the domain requires them. |

The finite optimum and complete Pareto front apply to alternatives
sharing one sealed signed action row, strength scenario, strength
action basis and schedule span. A complete domain with different
comparison bases returns `BLOCKED_COMPARISON_BASIS` when all mandatory
checks have determinate results. The direct evaluations retain their
own PASS or FAIL dispositions. A domain with unresolved mandatory
checks returns `BLOCKED_MANDATORY_CHECK`. Provisional shortlists contain
only passing candidates sharing a common comparison basis. Mixed
passing bases leave the cost and Pareto projections empty.

Inspect `budget.terminal_state` before using `cost_ranked` or
`pareto_front`. The `direct` ledger includes failed and held checks with
their evaluation IDs. When a section shear failure prevents a utilization
calculation, its `maximum_utilization` is `None` (`null` in JSON).
The direct ledger retains the failure even when the ranked sets are empty.
The field is also unavailable without admissible physical flexure.
Rank utilization using the larger of the physical moment and shear ratios.
Sizing area ratios do not measure the resistance of the supplied cage.

### Seal the project inputs

| Builder | Arguments | Bound result |
| --- | --- | --- |
| `build_project_beam_criteria_v1(draft, /)` | Criteria draft stating reviewed status, signed strength and service scenarios, effect limits, mandatory checks, objectives, tie breaks, stop policy, references and limitations. | `ProjectBeamCriteriaV1` with its criteria hash. The draft defaults to `code_standard="IS456"`, `reviewed_by=None`, `service_scenarios=()`, `hidden_fallbacks_allowed=False`, `candidate_inspection_started_at_utc=None`. |
| `build_beam_existing_property_v1(draft, /)` | Property draft with section dimensions in mm, material names and grades in N/mm², modifiers, auto-select state and source. | `BeamExistingPropertyV1` with its property hash. Draft `rebar_type` defaults to `"BEAM"`. |
| `build_project_beam_candidate_catalogue_v1(draft, /, *, criteria)` | Catalogue draft with exact criteria hash, properties, bar stock, one cost basis, references and declaration data. | `ProjectBeamCandidateCatalogueV1` with its catalogue hash. Draft `reviewed_by` and `candidate_generation_started_at_utc` default to `None`. |
| `build_beam_member_reinforcement_schedule_v1(draft, /, *, criteria, catalogue)` | Schedule draft with member, span in mm, exact property, ordered link zones and one full-span layer on each face. | `BeamMemberReinforcementScheduleV1` with its schedule hash. Curtailment, mixed diameters within a face and multilayer support flags default to `False`. |

When `serviceability_mandatory` is true, put `"SERVICEABILITY"` in
`mandatory_checks` and supply the declared service scenarios. A
mandatory serviceability check always requires those scenarios.
The declaration timestamp must precede candidate inspection or generation.

### Bind supplemental evidence to an exact candidate

Every project candidate must pass physical flexure, steel limits, fit,
shear and the applicable supplemental checks before ranking. A calculated
sizing pair is a reference. When the actual section passes with less
tension steel, the full-span continuity check must carry all that steel.
Externally required areas on the standalone detailing route remain binding.
A single-row evaluation cannot establish a multi-scenario strength decision.
Rebuild the catalogue, schedule and evidence when the cost revision changes. The supplied request references the
sealed candidate. The `FLEXURE` check records the action row and its digest,
property and schedule digests, request hash and capacity ID. Its signed
moment follows the declared physical face. The original signed M3 stays on
the source row. A failed section stays in `evaluations` and `direct` for
diagnosis. Only passes can enter `cost_ranked` and `pareto_front`. These
lists confer no approval. Maximum utilization includes the physical moment
ratio when available. A low ratio alone cannot establish a passing section.

`evaluate_beam_candidate_v2(candidate, /, *, criteria, catalogue,
source_results=(), service_action_rows=())` uses the sealed candidate,
project criteria and exact catalogue. The two optional tuples carry
the original `OperationResult` objects and sealed `BeamActionRowV1`
service rows. Pass the same keyword arguments to
`search_beam_candidates_v1` for a domain. The evidence's
`source_references` hold the original result IDs.

Call `beam_candidate_check_profile_id(candidate, /, *, check,
scenario_id=None, service_action_rows=())` before running a source
check and use its return value as that check's `profile_id`. The
profile binds the exact candidate basis without the supplemental
references that will be added after calculation.

| Check | Profile arguments and original source |
| --- | --- |
| `TORSION` | Use the candidate's `strength_scenario_id` and omit service rows. Declare its `strength_action_basis` as `static_concurrent` or `staged_step`; the optional candidate field defaults to `None` and torsion evidence then remains on HOLD. Supply `check_torsion` for the same basis and signed strength row. Set `source_identity` to the row SHA-256. Its actual single-layer bar positions and closed-link dimensions must match the candidate's uniform row layout, active link zone and section. |
| `SERVICEABILITY` | Use each declared service scenario ID and its sealed service rows. Supply `check_deflection` with calculated components for those rows and use the schedule SHA-256 as its reinforcement revision. If the project scope dispositions mark `crack_width` as `MANDATORY`, also supply a current `check_crack_width` result for each service row. |
| `LAP` | Omit the scenario and service rows. The current candidate scope accepts the checked full-span continuity case from `check_laps_and_curtailment`. Use the signed row SHA-256 as the demand revision, the schedule SHA-256 as the reinforcement revision, and the same nominal straight-bar layout. |

Each `BeamCandidateCheckEvidenceV2` entry declares its check, status,
scenario IDs, source references and basis. Scenario IDs default to `()`
for the full-span source. An entry with missing or mismatched results
returns `HOLD`. A checked project designation and a passing result
from another candidate are insufficient to qualify the case.

Run the current source build or matching installed wheel against the
[recorded synthetic example](../../verification/library-032-beam-candidate-source-evidence.json).
Both archived layouts now fail. The action at 500 mm sees 100 mm links.
The middle zone specifies two Ø8 Fe250 legs at 200 mm in a 300 mm web.
The minimum link rule limits that pitch to 182.21 mm, even at zero shear
demand. The old torsion method and borrowed references also leave checks
open. Neither alternative ranks. The distinct 150 mm control with current
evidence uses 41 links and passes the declared single-row scope.
These costs model full-length bars and closed perimeters. Fabrication,
connected anchorage and complete member acceptance need separate evidence.

```bash
./scripts/python_runtime.sh Python/examples/beam_candidate_evidence_workflow.py
```

Use `--fixture path/to/beam-candidate-source-evidence.json` to run a
copied example outside the repository.

## Run a real Python caller

Install the current source build and run the maintained example:

```bash
python3 -m pip install -e ./Python
python3 Python/examples/candidate_ranking_workflow.py
```

Keep [candidate_ranking_workflow.py](../../../Python/examples/candidate_ranking_workflow.py)
and [physical_member_workflow.py](../../../Python/examples/physical_member_workflow.py)
together. The first expands three arrangements and maps each definition to the
second's actual geometry/flexure checks, member aggregation, resolved paths,
BBS and quantities. No pass result or measured mass is fabricated. The mapper
rejects domain edits it cannot calculate faithfully.

Each arrangement has four equal-diameter longitudinal bars and 40 resolved
8 mm closed centreline link paths. The 12 mm alternative fails flexure despite
using less steel. The passing 20 mm alternative is lighter than the passing
25 mm alternative, so it is selected. Two-result budget and stale-member
journeys remain partial and claim no optimum. Both AO05 and AO21 produce the
same ranking from the complete evidence.

The example also prices the passing alternatives with the same INR rate
profile. The cost ranking selects the 20 mm option. Repricing one passing
option in a separately declared USD quotation produces
`mixed_currency: evidence_incomplete` and no optimum. These rates are
synthetic teaching inputs.

This is a fixed-action teaching profile containing geometry, positive flexure
and ordinary-frame seismic applicability. It does not qualify shear,
serviceability, anchorage, durability, hooks, or complete building design.
Its bounded optimum is a software/caller demonstration within that exact
profile. Production integrations retain their approved full reference profile
and calculate every required leaf.

Use the current-source binding helper after calculating a candidate:

```python
from structural_lib.beam_optimization import bind_candidate_evaluation

evaluation = bind_candidate_evaluation(
    candidate_id=candidate.candidate_id,
    analysis_revision_id=baseline_analysis_revision_id,
    member_result=actual_member_result,
    quantity_result=actual_quantity_result,
    cost_result=actual_cost_result,  # omit when cost is not required
)
```

It restores the public typed records and copies exact result bindings. It does
not turn failed or partial evidence into a passing candidate. An input-rejected
operation without its named output raises `KeyError`; preserve its diagnostics
and resolve the intake failure. A mismatched output type raises `ValueError`.
The lower-level `candidate_result_binding(result, payload)` accepts only an
unchanged named output of that result; a modified or unrelated payload raises
`ValueError` instead of attaching the original calculation identity to new data.

Recover the full result with
`result.output_as("optimization", BeamOptimizationOutput)` and inspect
`output.ranking.terminal_state`, `selected_candidate_id`, `exclusions`, and
`optimality_claimed`. A successful function return alone is not a successful
or complete search. These helpers require the current source build and have
not been published as a new package release.
