# Engineering verification of the Python library

**Type:** Research
**Audience:** Developers
**Status:** Active
**Importance:** High
**Created:** 2026-12-21
**Last Updated:** 2027-01-01

## Start here

**[F14 · Delivery and regression](#f14-installed-results) completes the source and local installation review.**
See [saved inputs](#f14-saved-input-results), [outputs](#f14-output-results)
and [file coverage](#file-coverage-and-retention). Live Windows ETABS and
office workbook verification remain open.
F13 source checks cover [candidate eligibility](#f13-candidate-results)
and [optimisation and repeated work](#f13-optimisation-results).
Preserve the [F11 member decisions](#f11-member-decision-results),
[F12 load path](#f12-load-transfer-results) and [L1-B2 failures](#f12-joint-continuity-results).

- [Review sequence and exit criteria](#remaining-work-through-f14)
- [What to check in each full read](#one-review-per-engineering-decision)
- [Responsibility boundaries](../architecture/unified-architecture-v1.md#where-engineering-decisions-belong)
  and [file register](../verification/python-file-review.csv)

Use [0.35.0](../getting-started/releases.md#v0350-published-and-verified)
as the published baseline for the next review. It includes the seismic
beam and joint updates, F01–F10 and F11 through deep beams.
Retain [0.34.0](../getting-started/releases.md#v0340-published-and-verified)
for earlier comparisons. Recalculate from saved requests on each build.
**G+1 remains on HOLD. D13D stays paused until the owner restarts it.**

Use this page for the engineering sequence and review decisions, the
[task board](../TASKS.md#up-next) for the queue and the
[session brief](next-session-brief.md#next-work) for detailed historical
evidence. The implementation unit is a calculation and its affected callers.
The inventory tracks reading coverage. A file count cannot establish
engineering correctness.

## Remaining work through F14

**The product goal is a library an engineer can use at three scales.**
Calculate one property with minimal input, verify a supplied member,
or automate a connected design using the same rules. Adding information
should unlock stronger conclusions without forcing the engineer to
re-enter the structure. A revision should reveal exactly which conclusions
have to be checked again.

**The unit of progress is an engineering decision that survives its entire
workflow.** Start where one mistake can change many designs. For each
decision find the owner, independent implementations, public entry points
and consumers. Keep one authority for equivalent rules. Resolve conflicting
assumptions before sharing code. The file register measures reading
coverage separately.

Keep the qualified calculations, specialist methods, failure cases and
supported entry points. Improve how those parts work together. Use
[one calculation library, working services and thin adapters](../architecture/unified-architecture-v1.md#where-engineering-decisions-belong).
Prove each change with a live consumer while the relevant files are open.
A wholesale rewrite, global cache, general analysis engine or mandatory
project model would introduce more dependencies before we know which
ones can be removed.

| Phase | Main risk | What must be demonstrated |
|---|---|---|
| [F11 · Member decisions](#f11-one-meaning-for-each-member-decision) | A correct calculation can support an incorrect claim. | One decision survives from input to the direct call, workflow and consumer. Demonstrate it across different member families. |
| [F12 · Connected design](#f12-one-consistent-model-across-members) | Locally valid checks may refer to different physical states. | Trace a load and a bar across interfaces on one revision. A mismatch, omission or duplicate cannot silently qualify. |
| [F13 · Design and selection](#f13-verification-before-selection) | A search may reward an infeasible or stale design. | Verify each proposed layout before ranking. Reproduce exhaustive decisions and measure repeated work. |
| [F14 · Delivery](#f14-one-answer-across-supported-interfaces) | A correct decision may be lost during upgrade, export or installation. | Establish parity and intentional differences across supported interfaces, saved requests and the installed artifact. |

### F11. One meaning for each member decision

Start with the [information required for each answer](../architecture/unified-architecture-v1.md#how-evidence-supports-a-stronger-answer).
Compare what the direct calculation, automated workflow and final user
actually receive. Correct the first point at which their meanings diverge.

The [first comparison](#f11-shared-decision-results) covers steps 1–3 for
the signed flexure path and paired slab cuts. The [member review](#f11-member-decision-results)
applied step 4. Preserve these controls when connecting members in F12.

1. **Separate the response from permission to use it.** Trace the physical
   input, method, equilibrium, criterion, governing selection and output.
   Start at `beam/flexure.py`, `services/beam_continuous.py`,
   `services/design_summary.py` and the corresponding contracts, facades
   and consumers. Establish what can be used as resistance, a design
   ratio, a diagnostic or an estimate. Preserve the specific cause, limit
   and failed location alongside open checks. Fix the producing decision
   and the affected projections together. A failed criterion cannot
   disappear because another valid ratio is larger.
2. **Make evidence requirements depend on the question.** Work from
   simple properties through sizing, supplied section and complete
   member checks. For each operation state the minimum inputs, valid
   derivations, declared assumptions and missing information that would
   change the answer. Preserve omission, explicit zero, excluded actions
   and adjusted demands before defaults or serialization erase them.
   Decide compatibility for existing saved inputs before tightening intake.
   A partial answer can remain useful within its own scope.
3. **Bind the calculation to the actual structure.** Carry the physical
   identity, geometry and reinforcement revision through every dependent
   check. Distinguish nominal area, ideal layers, positioned bars and
   developed paths. Determine which bars can be credited for each purpose.
   Rebuild affected depths, strength, serviceability and detailing after a
   change. Preserve unaffected decisions. A sizing area alone cannot
   establish fitness of a supplied arrangement.
4. **Test the architecture against other families.** Preserve SL01
   from the [slab benchmarks](../verification/is456-slab-evidence.md#accepted-benchmark-ledger).
   Preserve the reference actions. Trace actual bar centres, cover,
   clear gaps and layer order into depths, effective width, strain,
   shear and serviceability. Keep ST1 and ST2 as controls for two
   signed faces, placement and anchorage. Retain the CF1 flagged cases,
   shear boundaries, both punching perimeters, F1–F2 and F06 cage controls.
   Use the existing column interaction, slab support,
   [isolated](#f11-isolated-footing-results) and
   [combined footing](#f11-combined-footing-results) controls to challenge
   shared assumptions. Select by dependency instead of rerunning every
   family after each edit.

**Exit.** A scalar operation is usable on its own. A supplied member
returns the same scoped decisions through direct and composed routes.
Invalid input, numerical failure, unsupported method, missing evidence,
criterion failure, stale data and professional approval remain distinct.
Prove that an independent failure survives incomplete coverage. Show
which rules were shared, which stayed specialised and why. Defer broad
API replacement until more than one family demonstrates the benefit.

### F12. One consistent model across members

1. **Own every action once.** Connect source analysis to the design cut.
   Reconcile units, sign, local axes, moment origin, member, station side,
   combination, step, limit state and revision. Retain raw and adjusted
   values and the transformation between them. Account for self-weight,
   transferred loads and reactions exactly once. Separate demand coverage
   from concurrency. A collection of component maxima cannot stand in for
   a simultaneous vector.
2. **Prove the physical interface.** Follow one load path through slab,
   beam, joint, column and an in-scope support. Balance the six signed
   components at a common origin. Check continuity, termination, restraint,
   anchorage and clashes against the same reinforcement. Retain BM01,
   JT01 and RP01. Exercise a missing support, duplicate contribution,
   reversed end, incompatible revision and insufficient development.
   Do not execute D13D or infer a foundation connection from a reaction.
3. **Handle incomplete models explicitly.** State what a supplied demand
   establishes. For an upper-limit criterion a verified violating state
   establishes failure. A justified upper bound covering all required states
   may establish compliance. A loose bound exceeding the limit leaves the
   question open. Identify the missing row or fact that would resolve it.
   Keep new bounding methods in research until independently qualified.

**Exit.** Reconcile the physical model and load ownership for the selected
scope. Rerun after an analysis or detailing revision. The same unaffected
checks remain reproducible, affected results lose eligibility, and a
missing interface keeps the connected claim open.

### F13. Verification before selection

1. **Close the design loop.** Size, propose a constructible arrangement,
   recompute using actual reinforcement, check all required actions,
   detailing, serviceability and connections, then assess eligibility.
   Drive schedules, quantities and applicable costs from the verified
   candidate. Preserve reasons for rejection, unresolved requirements
   and the difference between exploratory quantities and an issuable design.
2. **Prove search decisions.** Compare three 100-option studies and 22 saved
   requests against bounded exhaustive evaluation. Retain ties, rejected
   alternatives, no eligible answer, price changes, altered layouts and
   stale inputs. Revisit the historical 270 valid pairs lost when a sizing
   answer was imposed as a unique solution. Require evidence for pruning.
3. **Remove repeated work safely.** First measure a representative batch.
   Reuse a response within a run only when its mathematical inputs, active
   steel, assumptions, method and numerical policy match exactly. Keep
   each row, revision, demand comparison, failure and evidence identity.
   Test repeated and unique inputs plus edits that must invalidate reuse.
   Load history, axial force or demand-dependent stiffness can change the
   response. Compare elapsed time, peak memory and solver calls separately.

**Exit.** Direct, grouped and exhaustive runs agree on eligibility,
governing cases, ties, schedule basis and price for the same evidence.
Explain every intentional correction. Faster execution cannot compensate
for a lost case or an unsupported acceptance.

### F14. One answer across supported interfaces

1. **Trace the public promise.** Use the [compatibility review](../migration/python-compatibility-review.md)
   and existing caller ledger. Cover supported direct and batch Python,
   saved input, HTTP, report, drawing, schedule and integration routes
   appropriate to each claim. Verify scope, governing reason, units,
   evidence identity, missing information, exceptions and recovery.
   Consumers must neither reconstruct an engineering decision nor
   turn unavailable values into zero.
2. **Demonstrate upgrade and recovery.** Compare a clean published
   installation and candidate artifact on identical requests. Revisit
   the 13 families and 338 saved controls. Test old-to-new and supported
   return paths, including explicit nulls, defaults and rejected requests.
   Recompute from inputs. Check base installation and affected optional
   profiles independently. Keep external application checks open where
   the actual application or matched revision is unavailable.
3. **Decide what can be retired.** Account for every tracked library file,
   including wrappers, optional boundaries, generated surfaces and paths
   missed by the architecture scan. Before removal, prove caller and
   saved-format coverage, document the migration and retain a recovery
   path. Review evidence for the direct API, rule ownership and the cost
   of compatibility. Retain a working wrapper when its users still need it.

**Exit.** Publish the reviewed scope, independently supported decisions,
known limitations, deliberate behaviour changes and unresolved risks in
the existing evidence records. Keep source verification, installed
verification, release authorisation and engineering sign-off separate.
F14 ends this review. It does not authorise publication or restart D13D.

### F14 saved input results

**Reference before edits.** The archived 0.35.0 input set has SHA-256
`91d234c16f61927255c591286ca6568b9c7dba2b9326194ddc70e87763e5fe51`.
Map the 338 controls to 45 reference files by path and case, then add the
13 family requests. Freeze the input digests, expected dispositions, issue
paths and family metrics separately from the installed code (reference
`8ec30311de70ffea9f0c9c6a9fca5d0d5268fefb56f33387a0e89eb275cf6c8c`).
Use the tolerance on each independent metric, 110 at the release and 113
now, including [revised strap checks](#f11-strap-footing-results).
The other controls check earlier studies and preservation of decisions.
This exercise does not provide a second structural derivation for every case.

**Reproduction.** Use separate base environments outside the source tree.
Check package origin, installed requirements and content independently.
The published wheel (`3e513b15…`) reproduced every archived record. The
first local wheel (`f5cb8617…`, content `b59a0762…`) has the same version
string. Never use that string alone to identify reusable results.

| Overall decision | 0.35.0 | Saved input correction |
|---|---:|---:|
| PASS | 95 | 95 |
| FAIL | 106 | 106 |
| HOLD | 111 | 110 |
| STALE | 27 | 28 |
| NOT_EVALUATED | 7 | 7 |
| Request rejected | 5 | 5 |

- V100 has different analysis and current revisions. F13 now shows STALE
  over its existing engineering HOLD. Neither build selects it.
- V009, V018, V024, V062 and V072 remain rejected at the same issue codes
  and paths for duplicate stations, flange inconsistency, contradictory
  moments or double magnification. Correct the input before calculation.
- Recalculate from each writer on the other installation. All 346 requests
  saved locally reproduced the published reader's own results. In reverse,
  300 matched exactly. In 46 cases the old writer materialised zero torque
  where the original omitted it. Keep the explicit zero and its distinct
  identity. Repeating with that saved input reproduced the whole result.
- Keep the seven original D1 column requests V160–166. The revised D2 cuts
  are different inputs. Both builds also matched the D2 references. The
  six flange records V233–238 reproduce their archived inputs exactly
  through the physical flange example converter.

**Where information was lost.** Reconstructing only status axes discarded
issues on 248 results. Generic dataclass export bypassed 21 checked beam
projections, including torsion provenance and the check against edited rows.
It also exported derived geometry that the input reader rejects. Use each
owner's input or result representation. Preserve failure, review and
serviceability evidence. Refuse ambiguous loads and bind the project
members and summary to the full calculated data. Changing required steel
to zero or replacing a governing row could previously leave a visible PASS.

Across the 346 calculations, substituting the previous build or removing
its identity made summaries ineligible. Direct results, summaries, JSON,
applicable checked exports and restored status envelopes agreed on the
candidate. [Recovery steps](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)
and the delivery round-trip tests cover the corrections. Retain wrappers
for existing consumers. No publication or project approval.

### F14 output results

**Trace the decision to the last consumer.** A summary counted a held,
failed, pending and stale beam as four passes because steel area was
present. The same four now give zero passes, one failure and three
unresolved rows. Carry the decision, governing failure, issue paths and
unavailable ratios into each supported output. A section result alone
cannot establish overall acceptance. Preserve missing ratios as blank
CSV cells or JSON nulls with reasons. Do not substitute zero or 9999.

- Across the saved set, exercise 802 applicable output requests. Check
  325 HTML results and one template, 264 diagram attempts and 212 schedule
  attempts. Of 137 returned diagrams, 53 are explicitly labelled diagnostics
  for non-passing cases. The 35 eligible schedules contain 272 lines.
  Independently recompute mass from lengths, diameters and density.
  Rejected review previously still allowed 14 column schedules. Check
  current results, the request and review before generating issue outputs.
  Reject edited evidence for joints, frame cuts and beam detailing.
  A partial dossier or a conflicting review cannot establish approval.
- For the five-beam [starter](../cookbook/cli-reference.md) use the supplied
  pitch in all zones. The old implicit midspan multiplier of 1.33 omitted
  22 links. The zone estimates give 49, 37, 64, 53 and 90 pieces including
  longitudinal bars, 877.64 kg from the scheduled cut lengths. Regenerate
  schedules from input. For explicit stations, measure the reopened DXF.
  Match 11, 24 and 11 links and all five marks per beam, including two
  beams in one sheet. Keep estimated locations distinct from checked ones.
- Map 13 family examples and two other directly compatible saved controls
  through the local ASGI app. All 4,189 shared values matched within
  declared precision. All 15 duplicate-key submissions and 15 unexpected
  fields returned 422. Resubmitting valid input returned 200 for each.
  Only the beam v2 route here carries the full canonical response. Legacy
  flat routes expose subsets and cannot restore missing identity. Retain
  the original request and checked result. Do not convert unsupported
  saved cases into invented HTTP requests.

These checks cover software delivery. Reopening a file in a parser does
not qualify a drawing for construction. See the [final installation](#f14-installed-results).

### F14 installed results

**Recompute across the two actual packages.** On Python 3.11 the final
local wheel SHA-256 is
`93d833bd2dcd35713c06a0f44c9808ef37cbd29c04f971718e4432ccc0214cfe`.
Its Python and JSON identity is
`ac4fdb99f188fd6cbeb28a68e86c48bd55771acaa66bca86b1bcde5518de9d29`.
It still reports 0.35.0. This is a local verification artifact.
The public release is unchanged.

- Repeated the [saved controls](#f14-saved-input-results) and both writer
  directions on the final installation. The 338 alone give 87 PASS, 104
  FAIL, 107 HOLD, 28 STALE, seven NOT_EVALUATED and five rejected requests.
  The 13 family requests add eight PASS, two FAIL and three HOLD. V100 is
  the only change of overall disposition since publication. The 21 checked
  projection differences still reproduce on the old reader with either
  writer. The new reader has none. Do not reuse the old outputs.
- Repeated all 802 applicable [output requests](#f14-output-results)
  including the 272 schedule lines. Repeated the 15 ASGI comparisons with
  the candidate package loaded ahead of the source tree. The HTTP app
  itself runs from source. These are scope-specific paths. Most stored
  section and detailing requests have no equivalent HTTP contract.
- Exercised 29 installation controls in the base environment and in each
  separate `report`, `xlsx`, `validation`, `dxf`, `render`, `pdf` and `pmm`
  environment. Ran the CLI design, detailing and schedule commands,
  plus DXF where installed. Additional probes covered three HTML templates
  and stale results, literal worksheet projection and formula rejection,
  schema validation, PNG and PDF creation, and the four-bar layout.
  This is a functional sample of the relevant extras. Release-wide
  dependency and security qualification remains separate.

**Repair the transfer of actions.** The CSV readers collapsed extrema
independently and could lose the case, axial force or a companion action.
One reducer now retains signed extrema and their companions. With moment and shear
pairs (−140 kNm, +35 kN) at station 1 and (+50 kNm, −80 kN) at station 4,
the largest magnitudes are 140 and 80. Never treat that pair as one
station. The 27 CSV and 12 legacy controls check generic, ETABS, SAFE
and STAAD imports, a 215 kN axial extremum, conflicting dimensions,
duplicate stations, unsupported actions and correction after rejection.
The strict workflow refuses ambiguous records. A bending-only job or HTTP
preview refuses a nonzero axial action. Keep permissive standalone previews
and the legacy geometry filter separate from the checked import ledger.

**Verify the evidence behind a snapshot.** A valid document digest could
coexist with different source rows, local axes, releases, case status or
combination factors. Reconcile the retained getter, member, case, row
ledger and normalized values after validating the digests. Preserve stale
or unbound status on a blocked import. Check the two WP10 reference
snapshots and 17 contradictions in JSON and both compressed formats.
All four original rows retain all six signed actions. For example, the
first becomes (−12, 45, −3) kN and (4, −5, 125) kNm. Thirteen contradictions
previously completed and four others incorrectly reported current data.
The compact legacy factor accepts a single literal multiplier and name.
Use the structured format for multiple terms.

**Check acquisition and demand separately.** In offline W2 and W3 controls
preserve eight station rows from two members and two selections. Check the
model lock, [present units](https://docs.csiamerica.com/help-files/etabs-api-2016/html/cff40d28-9b1a-7f00-cfb9-0386da2464cc.htm),
restoration, active selection, payload, counts and dispositions. Check
completion of every nested case. For this concurrent beam route require
additive combinations throughout. Non-additive combinations can support
independent comparison only. See [CSI combination types](https://docs.csiamerica.com/help-files/etabs-api-2016/html/9b7b8b57-402c-cb56-0579-0f4939f1f19e.htm)
and the [analysis reference](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf#page=374).
Twelve incorrect acceptances now fail and three positive controls remain.
The [source receipt](../verification/etabs-w3-demand-sources.json)
preserves the boundary of the prior Windows evidence. A signed joint
readback alone does not establish concurrent design demand.

**Check the workbook boundary.** Twenty controls cover unknown action
columns, harmless notes, edited evidence, CSV row loss and detailing.
Bind the retained replay to the original bundle again at export. Keep
the stated 444 mm effective depth and 150 mm pitch throughout the
example. A legacy schedule is a review preview. Failures and unresolved
statuses cannot be issued. A requested drawing needs its dependency.

**Still open.** Repeat against an authorised Windows ETABS installation
and the same model, result revision and office workbook before claiming
application parity. Check the actual axes, units, stations, source
selection and restoration. No live application or engineering approval
is inferred from offline doubles, archived vectors or file parsing.
G+1 remains on HOLD and D13D remains paused.

### File coverage and retention

Across three batches, 65 + 21 + 26 first reads and 14 + 12 + 1 rereads
closed the 112-file queue at `4f7dafd4`. All 465 tracked Python paths in
the [register](../verification/python-file-review.csv) have full reads.
The last batch covers 23,977 lines and 555 definitions at `3837efcf`.
The [layer checker](../architecture/unified-architecture-v1.md) covers
323 of the files. The 140 outside its roots and two explicit exclusions
also have full reads. Retain separate import and ownership checks.

Compare each file with the Git blob at its recorded `read_at`, preserving
the actual pre-edit review base. Of 79 changes present at entry, 12
owners were fully reread and 67 map to earlier F11–F13 corrections.
Of the final 465, 361 match the last full read. The other 104 comprise
those 67 earlier changes and 37 changed paths across the three F14
batches, counting the beam result owner once. Review the intervening
diff and linked decision when reusing a study. The register distinguishes historical
reads and subsequent corrections from full reads of unchanged files.

The local wheel contains 457 of those modules and nine data, template
and typing files, byte-identical to source. The source README, two
migration fixtures, two other-code placeholders and four research files
are intentionally outside the wheel. Both base installs loaded the same
456 modules and 3,751 declared names. The optional P-M-M module required
its extra on both. All 250 service API names resolve identically through
the package root and compatibility module within each installation.
Retain public paths, generated surfaces and wrappers. Consolidate
equivalent work internally. No external caller migration or safe public
removal has been demonstrated. See [upgrade and recovery](../migration/python-compatibility-review.md#after-0350).

## Earlier work and outstanding evidence

The original **S** numbers describe subjects. **D** numbers record how
development proceeded. **SE** was the structural review after D13C. Earlier
**F1** and **F2** refer to footing work. **F01–F14** below are the new
review phases. Preserve the original identifiers in old evidence.

| Work | What to keep | What remains open or must continue to fail |
|---|---|---|
| S00–S03, D01 | The 0.32.1 baseline, physical bar check, consistent consumer decisions and clean installs. See [beam decision](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1183) and [physical verification](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1185). | Preserve the four-bar diameter change that invalidated the original strength verdict. Keep signed faces and strain checks. |
| S04–S06, D02–D03 | [Gravity and supports](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1184), [building inventory](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1186) and [independent references](../verification/g1-d03/basis.json). Two models covered 3,348 components. | The two halls remain on HOLD. Preserve simultaneous failure and missing evidence, support changes and the original P2 failure. |
| 0.33.0, D04–D06 | [Integrated release](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1188) included the Python, spreadsheet and native audit work. Retain [installed column controls](../verification/g1-d04/results/summary.json) and paired member, revision and force checks. | The C1 trial is separate from the imported floor. A failed longitudinal check survives failed or missing ties. |
| D07–D10 | [Signed end actions](next-session-brief.md#evidence-through-d13c), slab-to-beam load ownership, two B2 segments and six incident ends at L1-B2. | Preserve the sign, axis, station and concurrent case on both sides. Force balance and straight-leg continuity alone cannot establish cage fit. |
| D11–D12E | [Base method](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1197), [two footing axes](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1198), [continuous bars](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1199) and [synthetic resistance](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1200). | Keep the straight anchorage failure. The R1 F2 case depends on its declared contact, sliding, joint, restraint and development assumptions. It cannot qualify R2. |
| D13–D13C | [R2 inventory](../verification/g1-d13/inputs.json), [signed actions](../verification/g1-d13/actions.json), stair bearings, five F2 grids, concurrent two-span checks, returns and side-bar alternatives. | Keep both tied minimum-volume grids, original 410 mm anchorage failures and connected HOLD cases. Revised base actions include torsion. |
| SE1–SE8 | [Engineering review](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1205), [support alternatives](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1206), [deflections](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1207), [clashes](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1208) and [signed torque](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1209). | Preserve the 4 m P1/P3 final deflection failures, separate post-finish checks and the failed B2 hook placements. Keep the alternative support model separate. |
| SE8A–C | [Stirrups](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1210), [multiple cases and saved results](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1211) and [cracked sections](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1212). | Retain actual link grade, legs, pitch and depth. Check all 432 R2 trials against force and both moment residuals. Solver convergence cannot override service failures. |
| SE9, SE9A–B | [Column actions](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1213), [roof checks](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1214) and [connected paths](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1215). | Keep self-weight, restraint, effective length, biaxial and applicability controls. The 36 roof flags span nine locations. Preserve rejected paths and missing placement evidence. |
| ST1–2, SC1, maintenance | [Both strap faces](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1216), [placed depths](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1217), [local stair sections](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1218) and [maintenance](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1219). | Keep opposite moments, actual row depths and separate landing thickness. Recompute downstream checks after a placement change. |
| S1, CF1, FS1, F1–F2 | [Slab layers](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1220), [combined footings](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1221), [flat slabs](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1222) and [isolated footings](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1223). | Keep the 168 combined and 63 flat-slab trials, five dowel controls and F0 shortfall of 700 versus 725 mm. Local end fit leaves whole-mat interference unresolved. |
| Developer interface, composition and supplied workflows | [Family interface](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1224), [24 beams and three searches](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1225), [beam](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1226), [slab](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1227) and [footing](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1228) edits. | Preserve the distinction between a proposal, supplied verification, a scoped measurement and an eligible selection. Keep a valid empty selection. |
| Python compatibility and saved inputs | [Compatibility review](../migration/python-compatibility-review.md), [16 migrated references](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1230) and [saved inputs](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1231). | Retain 13 families, 333 additional accepted requests and five rejected controls. Check relative imports, attributes, aliases, explicit nulls and build identity before removing an API. |
| 0.34.0 and saved shortlist | [Published release](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1232) and [install receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.34.0/public-install-verification.json). The three searches retained 23, 29 and 74 proposals. All 22 saved requests reproduced. | The additional cage comparison left 11 immediate service passes at 0.30 mm and two at 0.20 mm. Long-term evidence remains incomplete. None of three connected layouts qualified. |
| BM01, JT01, RP01 | [Seismic decisions in source](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1234) and [regression cases](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/tests/integration/test_seismic_beam_decisions.py). The source retained 50 of 180 schedule estimates and 89 of 270 joint passes. All 36 ordinary reports warned. | Preserve the 96/97 mm boundary, Ø6 exclusion, 560 × 900 mm failure and all earlier failures. Project applicability, capacity actions and connected anchorage still require evidence. |

### Other programmes

Keep the [original library plan](is456-library-first-master-plan.md),
[slab plan](is456-solid-slabs-master-plan.md),
[Python workflow plan](python-library-workflow-improvement-plan.md),
[beam and column qualification](beam-column-programme-delivery.md) and
[usability research](library-usability-improvement.md) as their own records.
The older [50-day proposal](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1019) was a conditional
forecast. Reconcile its old queue against the current brief before reuse.
The [ETABS optimisation programme](beam-design-optimization-master-plan.md)
and [XLL work](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/docs/planning/xll-product/README.md) retain their own installation and
evidence requirements. The Python review does not qualify them.

### Parked building sequence

Keep [the exact D13D restart instructions](next-session-brief.md#deferred-d13d-restart).
The six signed reactions at B0-B2, common origin, simultaneous shear,
torsion and contact need a separate independent reference. Never inherit
R1 resistance from a different load path. D14 covers perimeter, lateral
actions, stability and service. D15 assembles G1-A with original failures,
a separate proposed G1-B and deliberately incomplete G1-C. D16 repeats them
from an installed package. D17 onward adds buildings by capability. None
of these steps starts automatically at the end of this review.

## What the first full reads showed

The baseline is [the package at e2378554](https://github.com/Pravin-surawase/structural_engineering_lib/tree/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib).
It contains 461 tracked Python files, including 133 under `codes/`.
A syntax scan counted 3,647 named definitions including methods, nested
functions and async definitions. The earlier audit counted a different
revision and included FastAPI. Comparisons between those totals do not
measure progress.

The pilot read all 3,404 lines of 20 files containing 66 definitions.
The register records each file and its scope. This includes compatibility
exports and files containing only constants. Numerical comparisons below
cover specific calculations. No whole module has engineering sign-off.

### Ownership and simplification

Paths here are relative to `Python/structural_lib/`.

| Read together | Consequence for the next review |
|---|---|
| `core/constants.py`, `core/numerics.py`, `codes/is456/common/constants.py`, `codes/is456/__init__.py` | Separate mathematical constants, code coefficients, user choices and tolerances. Trace equality at boundaries. A rounded design coefficient can be deliberate. Check the reason before combining two numbers. |
| `core/materials.py`, `codes/is456/materials.py`, `codes/is456/section_materials.py` | The core material factory already chooses code-specific defaults. The public stress wrapper validates and delegates. Preserve constructor and override behaviour. First check whether moving a default changes an actual call. |
| `codes/is456/_validation.py`, `codes/is456/common/validation.py` and their callers | A finite real in a supported range, a positive scalar and a typed input error serve different purposes. Preserve the public response when sharing a predicate. F01 traced these paths through `core/validation.py`. |
| `common/reinforcement.py` and `common/stress_blocks.py` under IS 456 | The latter hosts a rectangular sizing root, force helpers and two earlier steel approximations. Search found no direct maintained package calls to the bilinear or five-point helpers. Retain compatibility until dynamic, external and saved usage is addressed. Avoid a new material abstraction. |
| [Section laws](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/codes/is456/section_materials.py) and [supplied layers](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/codes/is456/common/supplied_flexure.py) | Nine package modules import the signed steel function, including column and joint calculations. Four import the layer checker directly. A steel-law change has a larger impact than changing one beam proposal. |
| [Required reinforcement](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/codes/is456/beam/flexure.py) and [per-bar capacity](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/beam/flexure.py) | Sizing uses a limiting state. A physical check resolves each bar from the active compression face. A centroid can reproduce a single layer but need not preserve extreme strain for multiple layers. Keep the two responsibilities explicit. |
| Package roots, `materials.py`, `constants.py`, `flexure.py` and the old IS 456 flexure path | Preserve the small import shims and deprecation behaviour. Review calculations at their owners. Check the [compatibility evidence](../migration/python-compatibility-review.md) before changing an export. |

**Where to simplify first.** Trace the repeated limiting-moment and steel-area
calculations through singly and doubly reinforced sizing. Compare the
treated width at the flange transition and the area limits in both sizing
and supplied paths. Retain separate flange and web branches until the
assumptions and residuals agree. The layer solver and the per-bar solver use
different convergence logic. Try sharing a proven force calculation first.
Avoid replacing them both with one generic solver without a demonstrated
advantage. F01 shared only the equivalent area rules. The [F04 results](#f04-results) record the subsequent force and width decisions.

### One worked example

The revised load in [IIT Kharagpur Lesson 6, section 3.6.4.10](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l6.pdf#page=11)
gives a useful hand-to-software comparison. Use b = 250 mm, D = 500 mm,
d = 450 mm, M20, Fe415 and a factored moment of 121.5 kN·m. Keep the
stated centroid fixed. The following are separate questions.

| Calculation | Result | Interpretation |
|---|---:|---|
| Compact equation in the lesson | 895.84 mm² | Reproduces the printed answer at its displayed precision. |
| Rectangular force and lever arm with the retained block coefficients | 899.185524 mm² | Independent decimal calculation and the F01–F03 sizing convention agree. |
| Same continuous sizing area rechecked by the signed material law | 121.451565 kN·m | Slightly below the demand. Regenerate a proposal before declaring a verified resistance. |
| F04 sizing rechecked at the same depth | 899.635116 mm² and 121.500000 kN·m | Uses the stress plateau and the governing failure strain. |
| 2Ø20 plus 2Ø14 at that depth | 936.194611 mm² and 125.397509 kN·m | Passes the idealised bending comparison. Fit, detailing, shear, anchorage and service remain separate. |

To reproduce the distinction, solve the smaller root of
`M = 0.87 fy A (d − k fy A / (fck b))` in N·mm. The compact equation uses
`k = 1`. Eliminating the neutral axis from the retained block gives
`k = 0.42 × 0.87 / 0.36 = 1.015`. A separate supplied check uses the
signed material curve, whose plateau is `fy / 1.15`. The area difference
has a mathematical explanation. Rounding every bar area up by one unit
does not settle the governing strain or establish a buildable cage.

### Rectangular study

For the source baseline, 685 steel and 405 concrete stress samples matched
the independent interpolation and concrete expressions within
6 × 10⁻¹⁴ N/mm². These references share the declared material assumptions.
They establish arithmetic agreement within this sample, leaving selection
of the applicable curve and code basis to the engineering review.

The following study reproduces the archived input grid. Use the Cartesian
product of these values. Reuse the archived demand when comparing revisions
so the target cannot move with a changed implementation.

- (b, D, d) in mm of (230, 400, 350), (250, 500, 450), (300, 500, 450),
  (300, 600, 540) and (400, 750, 680).
- Opposite row depth 40, 50 or 65 mm. Concrete strength 20, 25, 30 or 40
  and steel strength 250, 415 or 500 N/mm².
- Fractions 0, 0.05, 0.2, 0.5, 0.9, 0.99, 0.995, 1, 1.01, 1.2 and 1.5
  of the original limiting moment. At baseline obtain it in kN·m from
  `0.36 fck b x (d − 0.42 x) / 10⁶` using x/d of 0.53, 0.48 and 0.46
  for those three grades respectively.

For each raw result of `design_doubly_reinforced`, take the returned
tension and opposite areas without converting them to whole bars.
Independently solve axial equilibrium with steel stresses interpolated
from strain and subtract displaced concrete. Sum moments about the
compression face. Check area, minimum tensile strain, the retained
tabular limit and demand in that order. Retain all component results even
when reporting a first reason. Compare the same layer positions through
`check_supplied_layer` in its supported domain.

| First result | Requests | Distinct section and demand combinations |
|---|---:|---:|
| Outside area limits and already rejected | 15 | 15 |
| Sizing accepted, strain shortfall | 540 | 420 |
| Sizing accepted, strain met, moment shortfall | 990 | 440 |
| Passed this comparison | 435 | 145 |
| Total | 1,980 | 1,020 |

The last column ignores the specified opposite depth **only when the
opposite steel area is zero**. Do not interpret the grid as 1,980
independent real beams. All 1,980 original sizing outputs reproduced.
Moment shortfalls in the 990 rows range from 0.010054 to 0.458778 kN·m.
The section checker and the independent calculation agreed on strain and
every applicable moment decision. Maximum absolute differences were
3.59 × 10⁻¹⁰ mm in neutral-axis depth and 3.73 × 10⁻¹⁰ kN·m in moment.
The largest absolute residual was below 2.07 × 10⁻⁶ N. Reducing solver
tolerance will not reconcile the two sizing conventions.

The earlier experiment on 1,965 proposals within the area limit retained
681 after rounding alone and 1,965 after experimental rebalancing.
Those prototype figures are historical. The F01 comparison reran the
original proposals only. [F04](#f04-results) compares both versions. A rebalanced numeric area still needs an available
arrangement, a physical recheck and the applicable member checks.

### Reference hierarchy

1. Record the actual edition, clauses, amendments and supported material
   family. Start with the [BIS catalogue](https://standards.bis.gov.in/website/standard-details?encryptedId=eyJpdiI6IjdlRW95NVoyRkJHZzQ0NWxPbDUxalE9PSIsInZhbHVlIjoiZ25wYXpScGZUMGwwOVg3YjgyQi9IZz09IiwibWFjIjoiYmRiNzc1ZDRlYTU1NWRkNjk0YTkyMmI1ZTllODA5Y2ZmMGFmNTIxZTlkYWZkMzA2NTcxOGY3NjYyNTk4ZjgyMiIsInRhZyI6IiJ9)
   and the [project source inventory](../verification/is456-official-source-inventory.json).
   Full amendment qualification remains open. For this pilot the code paths
   cite IS 456:2000 clauses 26.5, 36.4.2 and 38.1, Figures 21–23 and Annex G.
2. Reconstruct the physics independently. [Lesson 4](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf),
   [Lesson 5](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l5.pdf)
   and [Lesson 8](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m4l8.pdf)
   cover equilibrium, resistance and doubly reinforced sections. Separate
   printed precision from a change of model. Use clause identifiers and
   derived checks. Keep source scans and copyrighted prose out of the tree.
3. Use an implementation with independent equations and inputs. The pilot
   reference used NumPy interpolation and [Brent's method](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.brentq.html)
   with a sign-changing bracket, while the production layer calculation
   bisects the equilibrium residual. Check forces and moments separately.
   The existing [decimal reference](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/tests/data/benchmark_vectors/generate_material_profile_reference.py)
   is another starting point. Avoid importing production helpers to set
   reference answers.
4. Treat [concreteproperties](https://concrete-properties.readthedocs.io/en/stable/user_guide/analysis.html)
   as a possible independent section comparator. Match stress laws, axes,
   grade, reductions, displaced concrete and the point about which moments
   are taken first. Its general bending calculation is code agnostic. No
   comparison with this package was executed here. The distinction between
   code verification and solution accuracy also follows the useful review
   practice in [NASA's modelling guidance](https://standards.nasa.gov/sites/default/files/standards/NASA/B/1/NASA-STD-7009B-Final-3-5-2024.pdf#page=67).
   It imposes no additional structural design requirements.

## Professional practice during the review

Work through one real calculation at a time. For each change record the
decision that matters to a user, its owner, the strongest reason it might be
wrong and the evidence that would resolve it. Use the same PR or linked
review for both engineering and software evidence. These questions fit
inside F01–F14 and add no preliminary phase.

| When | Engineering and software question | Evidence in the existing work |
|---|---|---|
| F01 | Can a new developer reproduce the public decision and point to its owner? | Trace one typed call, one rejection and one incomplete input. Record the actual package, imports, units and the public meaning of the result. |
| F02–F04 | Does a proposed simplification preserve the model and numerical decision? | Derive independent targets first. Include force and moment residuals, strain boundaries and the effect of precision. Separate intentional corrections from refactoring. |
| F05–F07 | Which derived values become stale after a geometry edit? | Change one diameter, layer or path. Follow the actual dependencies through depth, check results and outputs. Preserve a failed original and an unaffected control. |
| F08–F12 | Can the same evidence travel safely between functions and models? | Trace a concurrent case, source revision and convention. Try a mismatched case or revision. Confirm that a consumer preserves failure or missing evidence. |
| F13 | Is a faster or simpler search equivalent where equivalence is promised? | Compare with bounded exhaustive results. Retain option identities, reasons, ties, price basis and an empty outcome. Measure time and memory on the same workload. |
| F14 and every affected public change | Can an existing user upgrade, reproduce and recover? | Check supported saved inputs, errors, exports and runnable examples. Identify which historical outputs to regenerate. Reserve installed and release claims for the matching artifacts. |

### One review per engineering decision

Choose a consequential decision, trace one direct caller and one real
consumer, and read the contributing files fully, line by line. Include
imports, defaults, branches, unsupported cases, exceptions, fallbacks and
serialization. Group functions that answer the same question. Keep a
single record for that decision in the existing PR or linked review.
Use the [architecture boundaries](../architecture/unified-architecture-v1.md#where-engineering-decisions-belong)
to decide where a correction belongs.

| During that read | Question to settle | What to do if it changes the outcome |
|---|---|---|
| Scope and inputs | What can a developer establish with the least information? Which facts were supplied, inferred, assumed, revised or lost? | Remove irrelevant requirements from the small operation. Preserve provenance and ask for the smallest missing input at the point that needs it. |
| Mechanics and method | What physical behaviour, equilibrium, compatibility and material model support the rule? Where does it stop applying? | Resolve units, axes, signs, editions, domains and numerical limits at the owner. Rebuild independent expectations before editing. |
| Physical state | Do all dependent checks see the same eligible reinforcement, load state and revision? | Trace a changed fact into every affected decision and an unaffected control. Fix stale reuse or invalid credit where it originates. |
| Decisions and downstream use | What can each number establish? Can a failure, assumption or unverified case get lost in selection, measurement, saving or reporting? | Preserve the precise cause, applicable limit, evidence and permitted use. Exercise the public outcome with a deliberately wrong or incomplete case. |
| Architecture and cost | Where are rules duplicated, facts re-entered, structures needlessly converted, dependencies loaded or calculations repeated? | Compare a narrower operation or shared calculation with the live workflow. Keep specialised behaviour. Measure the improvement and retain compatibility. |

**Challenge the result independently.** Freeze inputs, expected decisions,
tolerances, applicability and a failure that a plausible mistake would
miss. Use an independent derivation or matched external evidence under
the [reference hierarchy](#reference-hierarchy). Check printed precision
separately from numerical residuals and the exact acceptance boundary.
For high-consequence changes, verify that a controlled wrong sign, bar
set, depth, revision or other relevant fault actually breaks the public
decision in a disposable comparison. Reserve unseen cases for blind
comparison. Reused examples are regressions. Record shared assumptions
and seek separate engineering judgement for contested interpretations.
Compare like with like. Classify a mismatch in source geometry, conventions
or method separately from a failed calculation. Use controlled synthetic
cases to isolate causes. Report how many independent cases were comparable,
inconclusive or outside scope before claiming broader coverage.

**Act on the cause in the same review.** Classify each material finding
as protected behaviour, a confirmed defect, an unresolved assumption or
outside scope. Correct the responsible rule and affected callers together.
Keep, simplify, share, split or retire code only when the comparison
supports it. Record the affected use and the evidence needed to resume
an unresolved decision. Keep unrelated cleanup outside the change.

**Measure progress by supported decisions.** In the same evidence record
give the requested scope, owner and revision, independent target, original
and corrected behaviour, next consumer and remaining uncertainty. Count
unsupported acceptances, lost failures or holds, stale reuse and unexplained
changes against the number of decisions checked. Where simplification
is proposed, compare required inputs, manual transformations, independent
rule owners, dependency load and actual runtime as applicable. Track
file coverage separately. Avoid a second ledger or one form per function.

**Decide when to expand.** A known false acceptance, lost failure or
unexplained change blocks the affected use. Preserve the remaining useful
results and name the missing evidence. Expand a shared design only when
two families can use it without losing their distinct rules. Repeat a
full read when its decision changes, reuse the recorded evidence when
the code and assumptions still match, and group callers of the same
rule in one change.

### Why revisit the decision path now

The [supplied beam study](#f11-supplied-beam-results) remains valid for
its stated checks. A new software replay on the published wheel and
`b9a7d63b` found two different ways a consumer can lose engineering meaning.

- In the [public workflow](https://github.com/Pravin-surawase/structural_engineering_lib/blob/b9a7d63b212eb287add672eca7bf4b613a1df83b/Python/examples/supplied_beam_workflow.py)
  keep the 8 mm links and 16 mm radius, change the four bottom bars from
  12 to 28 mm and recheck both rows. The larger row fails strain but its
  equilibrium moment still appears as resistance in HTML and its ratio
  is available to callers. Overall FAIL is correct. Preserve a usable
  resistance and ratio on an ordinary demand overload. Withhold both
  when the resistance itself is inadmissible, including on an inactive
  face. Keep the numerical response available for diagnosis.
- On the original section, omit `tu_knm` in the first row before
  `load_section`, then compare explicit zero and nonzero torque.
  Omission and zero yield identical ordinary JSON and input hashes
  even though intake can tell them apart. Preserve documented legacy
  behaviour while designing an explicit evidence boundary. A missing
  component cannot establish measured zero.

The [shared decision results](#f11-shared-decision-results) record the
source corrections, affected consumers and older saved-input limitation.

### How to prioritise the next improvement

1. Correct unsupported acceptance, hidden failure, duplicate loading or
   stale reuse at the responsible owner before expanding that workflow.
2. Remove accidental coupling and duplicated rules when the change has
   a demonstrated benefit. Keep a clear specialised implementation
   when assumptions differ. Defer speculative cleanup and acceleration.
3. Compare the original and revised decision on the same evidence.
   Preserve deliberate corrections made after the published baseline.
   State what could invalidate the result and when to revisit it.

The [architecture check](../architecture/unified-architecture-v1.md#what-the-architecture-checks-establish)
omits some calculation and public paths. Inspect real callers throughout
the review. Use the [professional guide](../contributing/repo-professionalism.md)
and [software exercises](../contributing/learning-paths.md#software-skills-through-the-engineering-sequence)
for design and practice. Use the [maintainer guide](../contributing/solo-maintainer-operating-system.md)
for ownership, support and recovery. Reuse the [API renewal work](lib-pro-015-professional-api-and-documentation-renewal-plan.md)
when changing a caller. Check the current [API classification](../reference/api-stability.md)
before using earlier proposals.

## Review sequence

Follow a dependency through to a caller before moving on. The phases
organise topics, so an F02 helper and its F11 caller can be inspected in
one session. Avoid a long pause while every unrelated support file is read.
Keep other member and building cases as regression evidence.

| Phase | Start with | Evidence needed to move forward |
|---|---|---|
| F01 · Units, contracts and conventions | One signed rectangular section from inputs to result | Identify the owners of units, sign, width, effective depth, grade, rounding, unsupported cases and missing evidence. Trace the same request through the public and lower-level paths. |
| F02 · Materials | Steel and concrete curves, elastic properties and grade limits | Check both signs, knots and neighbouring values, plateaux, caller-selected profiles and disallowed inputs. Separate rounded force coefficients from the signed response. |
| F03 · Equilibrium | Stress blocks, resultants and the opposite layer | Recover forces and moments about two origins. Include zero steel on the opposite face, a row crossing the neutral axis, displaced concrete and a non-equilibrating case. |
| F04 · Flexure | Required areas, supplied layers, physical bars, rectangular then flanged sections | Reconcile the 1,980-row baseline, strain boundaries, minimum and maximum areas, opposite signs, flange transitions and rejected proposals. Confirm how the public decision changes. |
| F05 · Placed geometry | Bar area, centroids, layer order, cover and actual depths | Rebuild positions independently. Reverse layer order and change link diameter. Compare depth, extreme strain and dependent bending and shear for beam, S1, CF1 and FS1. |
| F06 · Whole cages | Finite straight segments, arcs, return tails, surface gaps and tolerances | Run the [102 footing controls](#footing-controls), then the SE7 and SE9B connected examples. Preserve intended contact. Demonstrate a non-clashing bent alternative before generalising. |
| F07 · Development and bond | Bends, hooks, laps, confinement and dowels | Trace straight segments, credited bends and physical extensions without double counting. Recheck F1–F2 and the D12D/E synthetic controls, including the original failure. |
| F08 · Shear and torsion | Table limits, actual links, cuts in both axes, punching | [F08 results](#f08-results) retain SE8A. Check eligibility from each cut. The 113 combined transverse and 72 fixed reversals recurred, plus 46 combined exterior-only failures. |
| F09 · Service | Cracking, creep, shrinkage and support movement | [F09 results](#f09-results) retain 24 staged failures and four sustained-load holds. Preserve both Y-span exceedances in all three seven-panel alternatives. |
| F10 · Columns | Axial and biaxial response, unsupported/effective lengths and confinement | [F10 results](#f10-results) keep 92 unsafe substitutions visible. Retain the separate weak-axis check, 1,055 rectangular trials and 3,300 matched spiral cases. |
| F11 · Members | Beam, column, slab, wall, stair, deep beam and all footing families | [Four-corner column](#f11-four-corner-results), [supplied beam](#f11-supplied-beam-results) and [tied and positioned rectangles](#f11-rectangular-column-results) checked. [Slender rectangular members](#f11-slender-column-results) checked. [Circular columns](#f11-circular-column-results) checked. [Supplied slabs](#f11-supplied-slab-results) checked. [Braced walls](#f11-braced-wall-results) checked. [Straight-flight stairs](#f11-staircase-results) checked. [Deep beams](#f11-deep-beam-results) checked. [Isolated footings](#f11-isolated-footing-results) checked in source. [Combined footings](#f11-combined-footing-results) checked in source. [Shared decisions](#f11-shared-decision-results) checked for signed beams and slab cuts. [Strap footings](#f11-strap-footing-results) checked for ST1 and ST2. Preserve WA01, ST1/2, SC1, SC02, S1, CF1 and FS1 controls. [SL01 fit](#f11-slab-placement-results) checked. [Member decisions](#f11-member-decision-results) verified through the affected entry points and consumers. |
| [F12 · Connections](#f12-one-consistent-model-across-members) | Interfaces, load ownership, joint cuts, compatibility and assembly | Reconcile all six components at one origin and one revision. Retain BM01/JT01/RP01 controls. No D13D execution under this phase. |
| [F13 · Sizing and selection](#f13-verification-before-selection) | Candidate generation, actual verification, quantities and price | Reproduce the exhaustive results and prove any pruning or reuse. |
| [F14 · Outputs and regression](#f14-one-answer-across-supported-interfaces) | Reports, schedules, APIs, saved inputs and installed packages | Compare the same layout, decisions, scope and build identity on clean installations. |

### Footing controls

The [F06 results](#f06-results) cover these controls. At the historical baseline,
[Footing detailing](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/codes/is456/footing/detailing.py)
checked local end fit and excluded bar-to-bar collision modelling.
The [takeoff](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/services/footing_takeoff.py) covers a
limited material scope. Neither establishes a collision-free cage.

The previous screen used 17 thicknesses from 585 through 665 mm in 5 mm
steps, both L/B layer orders and three end shapes. The bent trials used
80 mm internal radius and 200 mm extension. It reported 34 right-angle and
34 U-hook corner intrusions alongside 34 straight contact controls.
The [independent replay](#f06-results) reproduced those failures.

Rebuild the full centreline and steel envelope, including all corners,
adjacent bars and the dowel region. Check segment ends, arc interiors and
return tips. Compare nominal surface distance, required clearance and
placement reserve separately. Declare which movements are shared and
which are independent. Use the actual project tolerance when supplied.
Unknown tolerance or unresolved geometric bounds leave the relevant check
on HOLD. A proven overlap remains a failure. Never infer that every bent
arrangement clashes from this symmetric sample.

Read [joint paths](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/structural_lib/codes/is13920/joint_paths.py) and
its geometry dependencies first. Test reuse of distances and error bounds.
Keep intended crossing contact and required clearances local to the
appropriate member. Regenerate depth, strength, anchorage, takeoff and
eligibility if a bar moves. Preserve the original failed layout separately.

## F01 results

**Scope and revision.** On 24 December 2026 the baseline `8b8e1ec7` had the
same Python package tree as `e2378554`. The [register](../verification/python-file-review.csv)
records 46 full readings through the changes at `ad1e7bf4`. Decisions cover
the named functions on this path. Other functions and the remaining 415
files retain their own review scope. The installation comparator was the
published 0.34.0 wheel (`f61eb26f…`). The edited source was loaded from
`Python/structural_lib` on Python 3.11.15.

### What to call and what the result means

| Responsibility | F01 decision |
|---|---|
| Validate | Keep `core.validation.validate_materials` as the common range check. Reject nonfinite and nonpositive dimensions and boolean inputs. General rectangular flexure uses fck 15–80 and fy 250–550 N/mm². A positive value outside that profile now yields no resistance. Scalar helpers raise, design returns errors and per-bar evaluation reports unsupported. The station contract remains narrower at fck 20–40 and Fe415 or Fe500. These are software ranges. Project eligibility needs a separate check. |
| Size | `calculate_ast_required` returns an area in mm² or its historical −1 above the singly reinforced limit. `design_singly_reinforced` and `design_doubly_reinforced` use the magnitude of the factored moment. Keep the smaller quadratic root and the sizing convention. `summarize` labels a successful sizing calculation CALCULATED, with no selection eligibility. |
| Apply the beam limits | Merge the private area helper into the existing `common.reinforcement` functions. Use 0.85bd/fy for tension minimum and 0.04bD separately for each group. The [IIT Kharagpur reinforcement summary](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m6l16.pdf#page=9) identifies the two clauses. Retain the existing flange area conventions pending F04. Report the correct group, including compression alone. |
| Check a layer | `check_supplied_layer` checks balance, strain and moment for one width and a declared d in mm. The caller owns placement, development and area limits. Keep the signed opposite-row force. Resolve moment equality at the solver's relative precision of 10⁻¹². A failed strain check withholds usable resistance. |
| Check actual bars | `beam.flexural_capacity` solves equilibrium at zero axial load. Use `beam.check_flexure` for the demand and group limits. Positive kN·m puts the bottom face in tension, negative the top. Supply zero explicitly. Omit an unrequested direction with `None`. Keep physical x, y positions separate from depth-only layers, which require their own spacing check. |
| Decide and reuse | `design.is456.beam.load_section` → `check_section` → `design.summarize` or `render_section_html` retains the concurrent ULS row, shear, signed moment, face and actual depth. The supplied V2 route takes a magnitude plus an explicit face. Its reinforcement evaluator now distinguishes a real failure from missing support or compression evidence. Incomplete evidence prevents qualification. A stale or unbound failure cannot qualify as a current member check. |

### Evidence and remaining work

Run `./scripts/python_runtime.sh -m pytest Python/tests/integration/test_rectangular_flexure_contract.py`
from the repository root. The test fixes the [Lesson 6 inputs](#one-worked-example)
and adds two Ø12 bars at 50 mm from the top to the four-bar control at
450 mm. It reconstructs signed forces and sums moments about the compression
edge independently of the solver’s tension-centroid origin. The reference
used Brent equilibrium with independently interpolated steel and displaced
concrete. Positive force denotes compression. Coordinates are measured from
the active compression edge, and N·mm are divided by 10⁶ for kN·m.

| Demand | Neutral axis, mm | Resistance, kN·m | Reference force residual, N | Difference between moment origins, kN·m | Section |
|---|---:|---:|---:|---:|---|
| +121.5 | 146.245245 | 132.130649 | 0 | −2.84 × 10⁻¹⁴ | PASS |
| −121.5 | 49.443793 | 35.252466 | +4.55 × 10⁻¹¹ | +2.84 × 10⁻¹⁴ | FAIL |

In reverse bending the near row at 50 mm falls just outside the compression
zone and carries tension. The top group also falls below minimum area.
The public result and HTML retained the negative failure. The same request
ran both ways between the installed wheel and source with the same input
hash and row decisions. Each build marked the other build's saved envelope
STALE. Recalculate from the request after upgrading.

- **Invalid reinforcement.** Two Ø20 bars resisted 90.037450 kN·m against
  110. Counting one twice had produced 126.059163 kN·m and a false pass.
  The capacity owner now rejects repeated identities, intersecting bars
  and bars extending beyond the rectangle. The catalogue keeps an
  impossible layout in its evidence without a fabricated resistance.
  Hogging with actual outboard flange bars retains its T or L shape.
- **Missing evidence.** With +140 and −50 kN·m and only the four bottom
  bars, the old rejection discarded the positive failure. Retain FAIL and
  PARTIAL in either order. A passing direction alone with another required
  direction unresolved remains unevaluated. Bind member failures to the
  current operation, revision and converged depth. Unsupported torsion stays held.
- **Boundary and recovery.** The exact four-bar limit was rejected by
  3.8 × 10⁻¹² kN·m of numerical error. Equality now passes. A demand
  10⁻⁶ kN·m higher fails. Test limiting strain at equality and ±10⁻⁷
  relative area for Fe250, Fe415 and Fe500. At +500 kN·m and d′ = 150 mm,
  Ast = 4403.378443 and Asc = 5805.224226 mm². The 5000 mm² cap fails
  on Asc. The error previously blamed Ast.
- **Reproduction.** The [rectangular study](#rectangular-study) reproduced
  all 1,980 raw proposals and independent decisions, including 15 area
  rejections. The 1,090 stress samples and all residual bounds held.
  Sizing still leaves 540 strain and 990 moment shortfalls on the ideal
  layers. Preserve the original failed proposals for F04. Do not promote
  them to verified sections or change the stress law to make them pass.

The 1,073 focused tests included the signed station, physical flange,
gravity, catalogue, optimiser and shared slab and footing callers.
This scope gives no connected member, serviceability or construction
approval. The 102 whole-cage cases wait for F06. D13D stays paused.

## F02 results

On 24 December 2026 the baseline `9f80a688` had the F01 Python tree.
The [register](../verification/python-file-review.csv) traces 39 participating
files through `758af7e8`, including 23 additional full readings. The total
is 69 of 461. The decisions below cover the material paths in those files.

### Which strain to use

| Quantity | Decision and effect |
|---|---|
| Elastic component at characteristic strength | `Steel.strain_at_yield` returns fy/Es. At 200 GPa Fe250 changed from 0.00325 to 0.00125 and Fe500 from 0.0045 to 0.0025. Callers that used this as total proof strain must distinguish the plastic offset. The generic factory honours supplied moduli, including 195 GPa. IS 456 section laws use 200 GPa. |
| First design plateau | `steel_plateau_strain` reads the last point of the same curve as `section_steel_stress`. The definite-yield model reaches fy/1.15 at fy/(1.15 Es). For the proof-stress model the six fractions of design strength are 0.80, 0.85, 0.90, 0.95, 0.975 and 1.0. Add plastic strains 0, 0.0001, 0.0003, 0.0007, 0.001 and 0.002 respectively to each elastic component. Compression is positive. |
| Flexural limit at failure | `minimum_flexural_tension_strain` uses the magnitude 0.002 + fy/(1.15 Es) for both models. The supplied layer, actual bars, joint and PROJECT03 checks share it. The slender-column balance load retains its distinct 0.002 tensile strain. |
| Concrete | `section_concrete_stress` returns zero in tension and a parabola reaching (0.67/1.5) fck at 0.002, then a plateau. The solver owns admissibility of the strain plane. Check Ec = 5000√fck and flexural strength = 0.7√fck in MPa separately. |

See [IIT Kharagpur Lesson 2](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m1l2.pdf#page=5),
[Lesson 4](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf#page=13),
[IS 456 Figs. 21 and 23 and Cl. 38.1](https://nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf#page=70)
and the [reference profile](https://github.com/Pravin-surawase/structural_engineering_lib/blob/758af7e81c50e3b5a07962552a1111387d4f4fbc/Python/tests/data/benchmark_vectors/material_profile_reference.json).
These representative curves assume the specified material behaviour.
The strict half-MPa nominal grade bands are software conventions. Preserve
the 0.36/0.42 block and the original 0.87fy and `get_xu_max_d` rules
for hand comparisons. [F04](#f04-results) updates full sizing.
Neither historical steel approximation supplies the signed response.

### Independent checks and changed decisions

- Freeze 56-digit Decimal targets before changing the laws. Compare 999
  signed steel and 189 concrete samples on two paths each, with strain
  offsets of ±10⁻¹⁰ at transitions. Use 23 steel strengths and seven
  concrete strengths. Include the exact splits at 250.5, 414.5, 415.5,
  499.5 and 500.5 MPa and both neighbours at ±10⁻⁶ MPa. Maximum absolute
  errors were 5.69 × 10⁻¹⁴ MPa in steel, 7.11 × 10⁻¹⁵ MPa in concrete and
  7.28 × 10⁻¹² MPa in Ec, within 10⁻¹⁰ MPa. Strains and xu/d agreed within
  10⁻¹⁴.
- For an M25 section 300 × 500 mm with 1,500 mm² at each of z = 50 and
  450 mm, set x = 450 × 0.0035 / (0.0035 + plateau strain). Integrate
  concrete on either side of 3x/7 by Simpson's rule to x. Add net bar
  stress after subtracting displaced concrete. Use lever arm 250 − z mm.
  The column balance point had used a different Fe250 test from the
  stress law. At the synthetic 250.25 MPa probe the old 631.583608 kN
  and 224.825175 kN·m became 914.202381 kN and 227.018497 kN·m.
  Two balance points changed. All 23 now match within 10⁻⁶ kN and
  10⁻⁷ kN·m. Sampled curve arrays and pure-axis intercepts were identical.
- All 90 invalid calls now raise controlled errors. NaN strain previously
  produced positive 360.87 MPa at Fe415 or zero in concrete. Six
  out-of-domain uniaxial calls returned a safe result. Check fck 15–80
  and fy 250–550 MPa before column capacity. Six HTTP strength schemas
  now join the two already limited to 550. Separate detailing limits
  remain unchanged. Unknown factory codes raise an error. Numeric steel
  grades no longer acquire a conflicting default label in saved bars.
- Above M60, [Amendment 4, Table 2 Note 2](https://lib.sairam.edu.in/wp-content/uploads/sites/18/2024/11/IS-456-RCC-Code-book.pdf#page=113)
  calls for evidence for the design parameters. The numerical screens
  retain the warning. The four-corner example passed at 60 MPa and held
  at 60.000001 and 80 MPa without evidence. A 500 kN·m failure still
  governed in JSON and HTML.
- The standalone helix previously credited the full steel grade. Share
  the 415 MPa ceiling for the minimum ratio with the physical cage
  ([Cl. 39.4.1](https://www.upsc.gov.in/uploads/2026/07/civil-engineering-paper-i-3-1.pdf#page=9)).
  For M30, 500 mm diameter, 410 mm core input and an 8 mm helix at
  45 mm pitch, 0.0108977 provided falls below 0.0126792 required.
  At Fe500 and Fe550 a 1,000 kN input now stays at 1,000 kN. The
  35 mm control retains 1,050 kN. All 12 grade/pitch decisions also
  agreed using 418 mm outside diameter and actual turn length.
  F10/CL02 still owns diameter conventions, pitch and full detailing
  ([IIT Lesson 22](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l22.pdf#page=8)).

### Reproduction and limits

Run the [material regression cases](https://github.com/Pravin-surawase/structural_engineering_lib/blob/758af7e81c50e3b5a07962552a1111387d4f4fbc/Python/tests/integration/test_material_law_contract.py)
from the repository root. The local F02 evidence bundle contains
`freeze.py`, `targets.json` (SHA-256 `e9fcdc1b2d0a5779fabc190aacac037dfdb167aa28f4891fda6cd0e5a71feb34`),
separately frozen caller controls and `replay.sh` for the larger comparison.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/integration/test_material_law_contract.py Python/tests/integration/test_material_profile_equilibrium.py Python/tests/test_column_helical.py Python/tests/integration/test_four_corner_column_member.py
./scripts/python_runtime.sh -m pytest -q fastapi_app/tests/test_column_review_response.py
```

The wider run passed 3,166 Python and 140 FastAPI tests. The F01 worked
example, 1,090 stress checks and 1,980 original proposals reproduced.
The 435 matches and 15 area, 540 strain and 990 moment discrepancies
are unchanged. Saved F01 and 0.34.0 requests gave the same positive
PASS and negative FAIL, overall FAIL. Both previous results were stale.
Recompute from the input on upgrade.

Median times in µs over two paired runs of three repeats on Python 3.11.15
were 63.16 → 77.93 for the M25/Fe415 interaction curve, 37.56 → 39.70
for supplied layers and 0.719 → 0.313 for a direct steel call. The new
validation adds cost on the section paths. Reuse only immutable steel
knots for up to 32 grades. No capacity result is cached.

## F03 results

The consequential errors were in finding the section capacity for the
requested forces. The independently integrated stress blocks and signed
opposite rows agreed within the declared tolerances. This review covers
the rectangular paths below, including the two equal-face column model.
It does not qualify a general three-dimensional interaction surface.

### Decisions and counterexamples

- **A false pass under compression.** For 300 × 500 mm, M25/Fe415 and
  1,500 mm² at 50 and 450 mm, both checks accepted 2,400 kN at zero
  moment. The uniaxial search substituted a point at 2,591.85 kN and
  11.79 kN·m when the plotted segments missed the load direction.
  The biaxial routine could report zero utilization when both moment
  demands and capacities were zero. Both now fail above the existing
  envelope ceiling of 2,304.15 kN. The biaxial result has an unavailable
  ratio with a reason. The same defect appeared at 0.1 kN above the
  ceiling on every one of the 22 deliberately selected sections.
- **An unconservative interpolation.** At 5,192.604 kN on a 400 × 450 mm
  M60/Fe250 rectangle with 7,200 mm² at 75 mm from the faces, the
  independent X and Y capacities are 158.783388 and 139.697716 kN·m.
  Both the X-only and the 60/40 contributions to the interaction sum
  passed at 1.00001 times their boundary moments. Both now fail.
- **A false rejection.** At 500 kN on the 400 mm square with M25/Fe415,
  3,200 mm² and 50 mm centroid cover, the independent resistance is
  240.881081851 kN·m. Retain the old 240.873362172 kN·m request as a
  pass and 240.883490662 kN·m as a failure. Both display 1.0000.
- **A saved physical member.** Four Ø20 bars at 60 mm from each face
  in the 300 × 400 mm M25/Fe415 example give a ceiling of 1,536.841564 kN.
  At 20 mm minimum eccentricity the former 1,546.94 kN estimate accepted
  both ±1 kN controls. The new X check gives 1,536.84 kN with 30.74 kN·m.
  The saved requests retain their identities. The higher load fails in
  the checked result and HTML. Both previous results are stale.

### Model and calculation

Take compression positive. Measure z from the active compression edge in
mm. Include gross concrete once, then each developed row as
`As × (fs − fc at z)` in N. Concrete contributes zero in tension.
Use `M(a) = Σ F(a − z)` in N·mm and translate by adding `(b − a)Σ F`
to obtain M(b). Divide by 10⁶ for kN·m. With zero axial force the moment
is independent of the origin. See [IS 456:2000, Cl. 38.1 and Fig. 21](https://nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf#page=70)
and [IIT Kharagpur Lesson 24](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l24.pdf#page=8).

1. Keep the rounded 0.36/0.42 compression block for the supplied
   rectangular beam and slab checks. In the column integrate the
   Fig. 21 curve with the Cl. 39.1 strain plane. For x ≤ D the latter
   gives `(0.67/1.5) × (17/21) fck b x` at `99x/238`. For x > D split at
   3D/7. Retain [the signed F02 steel law](#f02-results). Removing the
   unrelated 10⁻⁶ mm cutoff restores both tensile rows at small positive x.
2. For the 300 × 500 mm example at zero axial force, x = 75.148467488 mm.
   Gross compression of 203,795.487 N plus net forces of +337,508.861
   and −541,304.348 N recovers zero. The near row displaces 9.249399 MPa
   of concrete. The resistance is 220.341022 kN·m about either origin.
   Old estimates at 10, 50 and 200 intervals were 212.256945, 219.963628
   and 220.321426. Plot samples are retained for display only.
3. For fixed axial load solve N = P separately on each axis. On a load
   ray solve N Mu = M Pu with consistent units. Bisect x/(D+x) across
   the full positive-depth domain. Stop at the first governing limit.
   An unresolved solve raises a calculation error. At zero load report
   the two separate intercepts. Preserve any required minimum eccentricity.
4. Apply the existing conservative design ceiling
   `P0 = (0.4 fck Ac + 0.67 fy As)/1000` kN to both checks. When it governs
   a ray, retain the concurrent moment at P0. The raw strain response
   remains accessible above that limit. Using the [Cl. 39.3 axial formula
   alone](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l22.pdf#page=5)
   still requires its short-column and minimum-eccentricity conditions.
   Keep Puz with 0.45/0.75 for the [Cl. 39.6 exponent](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l26.pdf#page=8).
   The ceiling is the library's design policy. Applicability to actual
   restraints, bar layouts and member actions remains for F10.

### Reproduction and limits

Against `e31acac9`, freeze the response before production edits. Use
52-digit Decimal arithmetic for two-point Gauss integration on each
polynomial interval, invert the steel plastic offsets independently and
use Brent's method for depth. Cross-check the repository's polynomial
and adaptive-quadrature reference. The 64 pairs of bending capacities
agreed within 10⁻¹² kN·m. A rounded hand chart is useful for scale.
Software comparisons require unrounded equilibrium.

| Comparison | Result |
|---|---|
| 52 prescribed planes, 156 layers, two origins | Maximum force difference 1.87 × 10⁻⁹ N. Top and centroid moment differences below 7 × 10⁻¹³ kN·m. A prescribed response retains member status NOT_EVALUATED. |
| 64 supplied layouts, 128 mirrored bar checks and 27 slab strips | Force residual below 8 × 10⁻⁷ N. Opposite steel can be absent, tensile, unstressed or compressive. Moving 400 mm² through 49, 50 and 51 mm gave +1,795.588, 0 and −1,813.760 N in the separate crossing test. |
| Impossible flange transition | At 44.0114829244 mm flange thickness the residual jumps from −143.893 to +143.972 N. Keep the calculation inapplicable and withhold resistance. |
| 22 sections, 286 fixed loads, 176 rays, five steel strengths | Both axes and all rays agreed within 10⁻⁴ N and 10⁻⁶ kN·m. At 0.99999 times boundary moments the old charts rejected 189/286 uniaxial and 559/572 biaxial controls. All lower, equal and 1.00001 controls now agree. These concentrated tests do not estimate prevalence. |

The dimensionless decision allowance of 10⁻¹² covers solver round-off.
The axial ceiling uses the unrounded load. Compare rounded outputs only
within half the display increment plus floating-point noise. The F03
bundle contains `reference.py`, `targets.json` (SHA-256
`1ca80f8fb575daaea03d8ec58b12003aed27a50e3bdeb3ea8f6510e9663128cd`),
before and after observations and `replay.sh`. Run the maintained subset
from the repository root.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/integration/test_section_equilibrium.py Python/tests/codes/is456/column/test_strain_compatibility.py Python/tests/integration/test_four_corner_column_member.py
./scripts/python_runtime.sh -m pytest -q fastapi_app/tests/test_column_review_response.py
```

All 6,362 comparisons in the frozen study matched after correction.
The affected runs covered 2,414 distinct Python and 140 HTTP tests
including the targeted report rerun. The old legacy report test had
expected an edited verified layout to render with its original success
flag. Preserve rejection of that stale export and explicit FAIL for
rejected drafts and older invalid records. No report logic changed.

The F01 worked example, 1,090 material rows and all 1,980 proposals
reproduced. F02 retained all 23 sampled curves and nominal ceilings,
1,188 stress controls, 90 rejected inputs and 12 helix decisions. The
zero-force intercepts changed intentionally. The 0.34.0, F01 and F02
saved beam requests still give positive PASS and negative FAIL with
overall FAIL. Recompute from saved inputs on upgrade.

For one M25/Fe415 section on CPython 3.11.15, median times over three
local repeats in µs were 350 → 80 uniaxial, 192 → 146 biaxial and
86 → 160 for the default plot including the new zero-force solve.
These timings describe this machine and case only. No strength result
is cached. F04 owns sizing and flanged transitions. F06 retains all
102 cage cases. G+1 is on HOLD and D13D stays paused.

## F04 results

**25 December 2026.** At `81af0cff` the [original study](#rectangular-study)
reproduced all 1,980 proposals. The same demands, grades and layer positions
at `2dd6ab2e` now give 1,965 feasible area proposals and 15 rejections.
All 1,980 decisions match the independent calculation. These are synthetic
requests with ideal, developed layers in pure bending. They include 1,020
distinct baseline combinations after removing unused opposite depths.
The [file register](../verification/python-file-review.csv) records all ten
F04 files and eight contributing files. Five new full reads take the
library total to 80 of 461. This counts readings only.

| Original first result | Requests | Single layer | Needs opposite steel | Rejected for area |
|---|---:|---:|---:|---:|
| Adequate | 435 | 435 | 0 | 0 |
| Moment shortfall | 990 | 825 | 165 | 0 |
| Strain shortfall | 540 | 0 | 540 | 0 |
| Area exceeded | 15 | 0 | 0 | 15 |
| **Total** | **1,980** | **1,260** | **705** | **15** |

### From sizing to a supplied decision

1. Keep `calculate_ast_required`, `calculate_mu_lim` and
   `calculate_mu_lim_flanged` as formula-level comparisons. The hand
   coefficient 0.87 slightly overstates the force available at fy/1.15.
   Separately, rounded limiting depths can put the steel below the
   [failure strain](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf#page=13).
   For Fe500 at d = 450 mm, 207 mm becomes 205.240793 mm. A single
   layer cannot automatically carry the original limiting demand.
2. `design_singly_reinforced`, `design_doubly_reinforced` and
   `design_flanged_beam` now use one sizing calculation. Take the lesser
   of the tabulated depth and `0.0035d / (0.0055 + fy/230000)`.
   Invert the concrete moment below that limit and balance the steel
   at fy/1.15. Recompute the axis when minimum steel controls.
   Above the limit, require a usable opposite row at d′. Use the extra
   moment divided by d − d′ for the couple force, then divide by
   [steel stress less displaced concrete](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m4l8.pdf#page=6)
   evaluated at the same axis. A singly-only request fails here.
3. Use mm, N/mm², N and N·mm internally. Keep `check_supplied_layer`
   as a separate force solve. `beam.flexural_capacity` uses the actual
   bars and extreme tension depth. `beam.check_flexure` retains the
   sign and active face. The V2 supplied request uses a magnitude
   with a named face. No change to the signed stress law or the
   permitted strain and moment comparisons was needed.
4. Use the web for the beam minimum 0.85bwd/fy, percentage and separate
   0.04bwD area screens, including when compression stays within the
   flange. This is the conservative width convention of the maintained
   physical check. Distinguish it from the compression block width.
   See the [reinforcement limits](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m6l16.pdf#page=9).
   Recheck shear at the resulting percentage and retain unavailable
   Table 19 checks. Footing estimates and Excel formula callers remain
   separate. Live VBA parity was outside this review.

### Independent targets and failure controls

- Freeze the archived demand CSV (SHA-256
  `43f57552a32feb7cc6d7f1324c6a0ef1b2fa014b571ad9af145aecef627d3a1a`).
  The F04 bundle contains `reference04.py` and `targets.json` (SHA-256
  `a5ff987129c1454e77e9878191e7e9aed6648804f58ddac8b6dc8db64769c7ed`).
  The independent calculation solves for the moment with Brent's method,
  then solves axial equilibrium using interpolated signed stresses.
  Sum moments about the compression edge as a second check. Reversing
  the ideal section preserves the magnitude result. Worst absolute
  differences were 3.64 × 10⁻¹² mm² in area, 2.57 × 10⁻¹⁰ mm in depth,
  3.25 × 10⁻¹⁰ kN·m in moment and 2.78 × 10⁻¹⁴ in strain. Peak absolute
  force residuals were 1.50 × 10⁻⁶ N for the layer solver and
  1.87 × 10⁻⁹ N for the reference. The 15 area failures still fail
  even though their ideal forces balance.
- The [worked example](#one-worked-example) now requires 899.635116 mm²
  and recovers 121.500000 kN·m. The original 899.185524 mm² still
  gives 121.451565 kN·m. The specified four bars still give 125.397509 kN·m
  at the stated depth. Keep the printed hand answer at its own precision.
- At ±201 kN·m in a 300 × 500 mm M25/Fe500 section with d = 450 mm,
  4Ø20 fails moment at 199.428331 kN·m. Increasing to 3Ø25 fails
  strain despite an equilibrium moment of 220.938352 kN·m. Adding 2Ø16
  opposite at 50 mm passes this flexural check at 243.983217 kN·m.
  Mirror the coordinates as well as the sign. At 70 kN·m the separate
  450 × 350 mm example needs 603.469982 mm² at d = 294 mm. With 2Ø12
  opposite, 3Ø16 gives 69.948555 kN·m. The regenerated schedule uses
  4Ø16 in all three zones and gives 90.732355 kN·m.
- Keep [flange transitions](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m5l11.pdf#page=5)
  explicit. Check the G-2.2 ceiling against G-2.3 equilibrium.
  Of 100 prescribed states, 12 exceed the web area screen. Two
  genuine gaps still fail. At x = Df a tiny bias toward the web
  can select a longer lever arm even when the flange balances force.
  Reconcile equality only within eight floating-point increments of
  the force at that edge. In 219 four-bar cases at and either side
  of the edge, a demand 0.0001 kN·m above resistance produced 30 false
  passes before correction and zero afterwards. The largest earlier
  overstatement was 1.892307 kN·m.
- An auxiliary generator had retained the previous loop's grade.
  Rebuild all 16 supplemental targets with their own grades and compare with
  separate interpolation. Preserve all 1,090 original material checks
  and 6,362 F03 comparisons. The shared stress law is unchanged.

### Downstream decisions and reproduction

`optimize_pareto_front` now uses the sizing limit for its warning.
The duplicate minimum-percentage check excluded 24 of 336 minimum
rows through rounding. All 336 now survive that control. Recheck
the actual proposed bars for spacing, strain, resistance and shear.
For the 200, 155 and 70 kN·m searches, 23, 30 and 75 of the first
100 proposals respectively survive. The cheapest choices and fronts
are unchanged. The five complete grids matched 1,394 independent
predictions for sizing, selected rows, flexure, spacing and warnings.
These searches screen fixed actions and omit service and connections.

Reloading saved 0.34.0 and F01–F03 section inputs preserved positive
PASS, negative FAIL and overall FAIL. Earlier result identities are
stale. The candidate example now regenerates the lap evidence with
570.092940 mm². The previous 569.808036 mm² and evidence borrowed
by another candidate both leave that check on HOLD.

Run the durable comparisons from the repository root. The F04
evidence bundle adds the original and revised rows, hashes, search
controls and a `replay.sh` entry point.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/integration/test_flexure_sizing_equilibrium.py Python/tests/integration/test_flanged_branch_equilibrium.py Python/tests/integration/test_material_profile_equilibrium.py
./scripts/python_runtime.sh -m pytest -q Python/tests/regression/test_generated_beam_physical_acceptance.py Python/tests/test_multi_objective_optimizer.py Python/tests/integration/test_candidate_ranking_example.py
```

[F05](#f05-results) checks true positions, layer order and dependent depths. The
102 whole-cage cases remain for F06. No release, project approval
or change to the D13D and G+1 holds follows from these results.

## F05 results

**25 December 2026.** Compared `dbf48d1a` with `4e597c59`. The
[file register](../verification/python-file-review.csv) records all 19
F05 files and 15 contributing files read in full. The 24 new reads bring
the total to 104 of 461. Numerical verification covers the named beam,
S1, CF1 and FS1 paths below. The other models and the UI preview were
read to establish scope. Their independent design checks remain separate.

### What changed a decision

| Path | Reproduced problem | Decision and owner |
|---|---|---|
| Supplied beams | Applying the horizontal spacing rule vertically rejected 216 valid clear gaps in 324 requests. | `services/beam_reinforcement.py` checks the correct direction for each group and across the section. 84 bottom cases now pass. 84 top cases retain HOLD for anchorage. The other 48 still fail strength or strain. |
| Beam coordinates | Shifting the inner pair 25 mm inward left ample clearance. All 72 shifted controls still passed. | `beam/reinforcement.py` and `beam/detailing.py` check distinct vertical axes per face. All 72 now fail. Computable resistance cannot override a failed layout. |
| [Beam catalogue](../cookbook/python/beam-section-catalogue.md) | The original reference compared strength but admitted incompatible three-bar and four-bar grids. | Compare axis sets independently on the unchanged 81 layouts. Of 18 misaligned, eight already failed. Eligibility falls from 53 to 43. The same two Ø20 plus two Ø16 option leads. FLOW03 changes only its parent evidence hash. |
| S1 | The simply supported route discarded the second centroid. The continuous route could relax the cap when the distribution bars were outermost. | Carry both rows through `services/_slab_sections.py` and check distribution pitch against the shallower depth. Keep primary depth for flexure, shear and span/depth. Preserve the existing declared-depth API. |
| CF1 | Dividing 5,888 mm by a pitch calculated from 55 gaps gave 55.00000000000001. Rounding up added one bar in both orders. | `combined_footing/placement.py` checks the installed pitch before adding a gap. At equality 56 bars provide 1,055.575132 mm²/m. Removing the spurious Ø12 × 2,500 mm reduces the takeoff by 2.219535 kg and the example cost by INR 177.56 at INR 80/kg. The next smaller floating-point pitch still needs 57. |
| FS1 | No mismatch found in the checked orders or strip depths. | Retain the strip-specific depths, development holds and conservative service and punching limits. Add a mixed-diameter regression. |

### Independent checks

Use the compression face as datum for each sign. For a row of `n`
bars, `A = n π φ² / 4` and group depth is `Σ(A z) / ΣA`. Use the
outer tension steel centre for the limiting strain. Sum each layer's
force at its own depth, deduct the displaced concrete where compressed
and solve zero axial force independently. Take moments about the
compressed edge. Use the area centroid again for reinforcement ratio
and shear. This follows the separate depth and strain conventions in
IS 456:2000, clauses 23.0 and 38.1(f).

For ordinary parallel bars, [clause 26.3.2](https://www.nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf#page=54)
gives horizontal and vertical clear limits of `max(φ, aggregate + 5)`
and `max(φ, 15, 2 × aggregate / 3)` mm using the larger diameter.
No vibrator reduction or bundles. The count input assumes aligned
subsets of the fullest row and reports the shortest horizontal pitch.
Only actual coordinates establish alignment. Detailed checks retain
their declared placement tolerance. A 1e−9 mm arithmetic allowance
is separate from any construction allowance. The general-purpose
horizontal drafting check retains its traditional 25 mm floor.

- **Beams.** 165 layouts mirrored to 330 signed sections. Vary Ø12,
  Ø16 and Ø20 bars, Ø8, Ø12 and Ø16 links, row populations and
  20 or 40 mm aggregate. Compare just below, at and just above
  the vertical limit. Check horizontal equality with 10 mm aggregate
  and both neighbours. For a 300 × 500 mm M25 Fe500 section with
  40 mm clear cover, Ø8 two-legged Fe415 links at 150 mm and two
  opposite Ø12 bars, two pairs of Ø20 at 442 and 402 mm give
  `d = 422` mm, `x = 170.038224` mm, extreme strain 0.00559795,
  193.066164 kN·m and 182.876567 kN. Three Ø20 at 442 and two Ø16
  at 404 instead give `d = 430.635514` mm and 208.645436 kN·m.
  Mirror the bars with the action. The original three-bar failure and
  four-bar pass at 70 kN·m remain. Replay the supplied-beam study's
  374 checks through service, schedule, cost and stale results.
- **S1.** In the 80 mm example with 20 mm cover, the touching Ø8
  layers give 56 and 48 mm. Limit distribution pitch to 240 mm.
  A 260 mm pitch previously passed the 280 mm screen with main
  bars outermost. Two of eight additional decisions change. Taking
  the lesser of the depths for this screen is a conservative library
  choice under the [amended slab spacing limits](../verification/is456-slab-evidence.md).
  Replay 216 original cases, 36 signed cases and 432 placed variants.
  Keep the existing negative support strain failures 77, 90 and 113.
- **CF1.** Enumerate admissible counts at the exact pitch and both
  neighbours in both orders. With longitudinal steel outside,
  longitudinal and transverse depths are 492 and 478 mm. With
  transverse steel outside they are 480 and 494 mm. Check the
  shallower depth for punching. Replaying 168 cases in four modes
  gives 672 designs through Python and HTTP. Declared and counted
  each give 140 PASS and 28 FAIL. Each placed order gives 144 PASS
  and 24 FAIL. Compare 2,016 flexural regions and independently
  measure 504 schedules at two rates.
- **FS1.** All 63 archived cases in five modes. Declared depth gives
  42 PASS and 21 FAIL. Verified X outer gives 48 PASS and 15 FAIL.
  Y outer gives 45 PASS and 18 FAIL. Swapping the axes restores
  48 and 15. Without development evidence the 48 passes stay on HOLD.
  Also check 126 mixed orders and 16 extra layouts with eight strip
  checks each. For 42/45 mm top/bottom cover, top X and bottom Y
  outermost and a Ø16 bottom Y middle strip, bottom X governs service
  at 234 mm. Top Y governs punching at 240 mm, giving a 2,960 mm
  perimeter and 476.8218 kN. Reusing one depth would change the result.

### Reproduction and limits

The F05 evidence bundle preserves the six source archives, their member
hashes, the pre-edit targets (`targets05.json`, SHA-256
`b2dbfcea2e04174d4adbe83f490b0b76aedec1d4652b599b84f3061bf34b998c`),
the original catalogue and both sets of observations. From the repository
root use `bash /path/to/F05/replay.sh`. The separate reference uses
a bracketed force root, the archived steel curve and independent
Table 19 interpolation. All 9,962 additional comparisons agree. These
include multiple fields per layout. Absolute tolerances are 1e−8 for
depths in mm, areas in mm² and actions in kN or kN·m, 1e−10 for strain
and 1e−5 N for force balance. Maximum beam imbalance was 2.33e−10 N.
Counts and decisions are exact. The values above are rounded for
reading only. All 1,980 F04 proposals match, including 15 rejections.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/unit/test_beam_supplied_check_v2.py Python/tests/unit/test_structural_engineering_wp05.py
./scripts/python_runtime.sh -m pytest -q Python/tests/integration/test_beam_section_catalogue.py Python/tests/integration/test_beam_layered_cage_edit_reference.py Python/tests/integration/test_slab_supplied_flexure.py Python/tests/integration/test_supplied_footing_workflow.py Python/tests/integration/test_flat_slab_supplied.py
```

Recalculate saved requests on the selected build. A section check cannot
establish fabrication fit or site placement. The [102 whole-cage controls](#footing-controls)
remain for F06. No release or project approval. D13D stays paused and
G+1 remains on HOLD.

## F06 results

**26 December 2026.** The source baseline `a3bdfd9e` accepted all 102
saved requests. The individual bends developed enough length and fit
the concrete envelope. Both directions used the same corner space.
A reviewed shape alone cannot establish the fit of the assembled mat.

The [file register](../verification/python-file-review.csv) traces 26
complete file reads through implementation `48265afe`. Three other files
routed to F06 were byte-identical to earlier reads of the two beam
detailing modules and circular column cage. Their earlier scopes stand.
The register covers 463 tracked Python library files, including two new
geometry files. The 128 full reads record specific decisions. They do
not qualify the other calculations in those files.

| Original R80/E200 study | Independent nominal result | Public outcome without a movement allowance |
|---|---|---|
| 34 right-angle trials | Uprights share an axis. Overlap equals the diameter, 12, 16 or 20 mm. | 34 FAIL |
| 34 U-hook trials | Continuous-curve intrusion 11.704, 15.486 or 19.214 mm. | 34 FAIL |
| 34 straight controls | 17,840 intended tied crossings at zero surface gap. | 34 HOLD for placement, all nominal checks pass |

All **272** affected corners were reproduced. The square F2 grid uses
a 3,000 mm pad, 450 mm column, 50 mm cover, M25, Fe415, 20 mm aggregate
and both layer orders at each of 17 depths from 585 to 665 mm. R80 is
an inside radius in mm and E200 is a straight extension in mm. Retain the
originals in the F06 evidence bundle. No movement budget was in those inputs.

### Independent checks and limits

- Regenerate the F2 integer schedules and freeze targets before source changes.
  `reference.py` uses finite line projections and continuous circle
  minimisation. The repository test independently bisects the symmetric
  U-hook station. For equal diameter φ and centreline radius R, minimise
  `2R²(1−cos θ)² + (2R sin θ−φ)²`, then subtract φ from its square root.
  Curved and straight pairs include tips and intermediate stations.
- The two orthogonal axes in a symmetric mat reflect into the near quadrant.
  Parallel rows have identical profiles. Their least centre separation is
  the transverse pitch. Count each band boundary once. Compare tangent-to-tip
  runs, surface gaps, parallel clear spacing, maximum pitch, covered edges
  and the two-row dowel envelope separately. The straight dowel tip lies
  440 mm below the pad top. At 585 mm two Ø20 layers leave 55 mm to the
  continuous mat envelope. No weaving through the grid is assumed.
- The shared finite-segment calculation in `core/_bar_geometry.py`
  preserves the joint path callers. In `footing/cage.py` every 3° chord
  contributes at most `R × (1 − cos 1.5°)` to the distance error.
  All nominal minima were inside their brackets within 0.000001 mm.
  The widest bracket in these trials was 0.124 mm rounded up. A negative
  upper bound proves intrusion. Unresolved bounds and unapproved return
  contact hold. Tied main crossings are intentional. The returned pair
  locates the upper-bound witness, ordered lower then upper, counted from
  the nearest edge.
- The movement model holds elevations, longitudinal end planes and the
  dowel region fixed. Each bar can move independently sideways by ±t mm.
  Parallel pitch varies by up to 2t. A perpendicular pair can lose at most
  √2t of gap. Use separate checks for overlapping parallel uprights.
  The raised-end projection must clear the complete dowel region or hold
  for more evidence. The dowel path check still owns the vertical floor,
  leg, bend, lap and missing evidence. A known failure governs.
- The basis is [IS 456:2000, 26.3.2, 26.4, 34.3.1 and Table 19](https://www.nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf).
  The transverse movement allowance is an explicit trial input. A cover
  allowance alone cannot specify relative movement at a crossing.
  The initial straight F2 shear comparison disagreed on bent layouts.
  Retain the original reference and separate continuation calculation.
  For example, Ø12 at D = 625 mm gives d = 569 mm. The tangent is
  1,133 mm from the column face, short of 2d = 1,138 mm. At that
  physical cut the uncredited M25 comparison gives 0.962669 utilisation.
  Across both orders 64 bent layer checks lost the increase. The common
  analysis-depth supplied-area comparison remains a separate calculation.

### Selection, evidence and handoff

`detail_isolated_footing_bottom_steel` checks the assembled candidate
before ranking. A U return starts at its tangent. Preserve local
anchorage evidence even when the assembled cage fails. Direct Python,
saved family requests, gravity components and HTTP carry the same placement
inputs. Recompute after changing the grid, shape, diameter or allowance.
A diagnostic schedule can retain quantities. Only eligible results get
a price. Recheck old requests before relying on any saved PASS.

- The 204 explicit variations replayed the 102 layouts at zero and
  ±2 mm. All 34 straight layouts pass at zero. Their outer transverse
  cover falls to 48 mm at the adverse 2 mm position. The 68 bent layouts
  fail in both sets. Zero describes nominal geometry only.
- Another 24 square half-pitch trials kept the end planes unchanged.
  At D = 585 mm, eleven Ø20 per layer, R40/E200 and ±2 mm, a 90° bend
  has a 13.091 mm nominal minimum. The continuous adverse result is
  11.521 mm and the conservative bound exceeds 10.245 mm. Pitch is
  272.727 mm. The two layers weigh 181.054 kg. The same grid with R80
  produces 1.316 mm intrusion against a straight run. R40 U returns
  touch and stay on HOLD. At ±14 mm the maximum pitch exceeds 300 mm.
  The 24 outcomes were 4 PASS, 16 FAIL and 4 HOLD.
- At D = 590 mm the equal-cell Ø16-only option clashes. With R40/E200,
  ±2 mm and the full schedule, 17 Ø16 below and 11 Ø20 above give
  532 and 514 mm depths and 64 mm to the dowel tips. Verify resistance,
  anchorage and mass using those rows. This is a bounded alternative,
  with no change to the original inputs.
- Replayed the F1–F2 reference at explicit nominal positions through
  Python, saved requests and HTTP (25,805 comparisons), supplied footing
  quantities and prices (41,244 comparisons), the 1,980 F04 proposals
  and 81 F05 options (43 eligible). SE7 retained 10 and 6 mm intrusions
  and the 105 mm blocked interval. Both SE9B connected inputs matched
  their archives. Independent comparisons covered 343,935 pairs and
  1,206 groups over 108 node trials, with 96 blocked insertions.

Run the durable regressions from the repository root.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/test_footing_layout_search.py Python/tests/integration/test_supplied_footing_workflow.py Python/tests/unit/test_gravity_workflow_v1.py fastapi_app/tests/test_footing.py
```

The external F06 bundle retains the originals, initial mismatch, frozen
geometry and supplemental shear references, comparisons and replay commands.
These are synthetic source checks. They provide no installation sequence,
shape scatter, vertical tolerance, bond approval or site acceptance.
F07 must revisit development and confinement independently. G+1 stays on
HOLD. D13D remains paused. No release.

## F07 results

F07 follows force transfer through the actual bar
and the consumer of its length. A printed allowance, a physical cut and
equivalent anchorage answer different questions. Recompute saved requests
and regenerate schedules, quantities and prices on the chosen build.

The [file register](../verification/python-file-review.csv) records 21
complete reads from `81dcc8a0` through `93945833` and `8ee0d443`. All
nine original F07 files are included. There are now 464 tracked Python
library files and 143 complete reads across the project. Each decision
covers only the recorded topic.

- `development_length`, `check_anchorage`, `check_laps_and_curtailment`
  and `check_seismic_detailing` now share bond data with the scalar
  route in `codes/is456/beam/detailing.py` through `common/bond.py`.
  Follow the result into `create_beam_detailing` and
  `generate_bbs_from_detailing`. Older anchorage results cannot qualify
  new cutoffs.
- `check_nested_lap_placement` and `check_support_lap_continuity` retain
  physical link and station checks. `check_column_member_detailing` and
  the circular and mixed contact checks retain the individual transfer
  sections and enclosure requirements.
- `check_isolated_footing_load_transfer`, `check_dowel_path` and
  `detail_isolated_footing_bottom_steel` distinguish bearing, physical
  development and mat fit. `review_pad_connection_v1` and
  `apply_resistance` keep the B2 continuation separate from lapped dowels.

### Independent checks

- Freeze F1–F2, both D12 reviews and their targets before changing source.
  Use steel force divided by transferable force per mm of bonded perimeter,
  with N, mm and N/mm² throughout. The independent decimal calculation
  used six concretes, seven diameters, three steel grades, three surfaces,
  two stress states and four bundle sizes. There were 3,024 combinations
  and 6,984 comparisons including the applicable scalar lengths and laps.
  Compare lengths to 1e-9 mm absolute plus 1e-12 relative. Decide against
  unrounded values. Include equality and ±1e-10 mm controls.
- Before repair, 11 short straight tension laps missed the 200 mm minimum.
  Recovering the plain M30 value by division made 20 exact whole-millimetre
  lengths round up again. Separately, 17 of 22 targeted controls disagreed
  with expectations. These include conservative errors and withheld
  evidence as well as false passes. All matched after correction.
- A separate exact check of the first repair found 76 last-bit differences
  among 374 quarter-millimetre bundle values. In the circular COL07 case,
  a 725 mm compression length with 110% allowance rejected an exact
  797.5 mm overlap. Use the tabulated bond in kPa and integer percentages
  in `bond_length_mm` and `compression_contact_lap_mm`. Keep the bar
  stress unrounded. All 3,024 lengths now match the nearest float to the
  rational result, including 1,065 exactly representable values. All 12
  additional circular controls match. Moving the start from 1,172.5 mm
  to the next higher float with the upper end fixed at 1,970 mm fails
  and withholds both drawing and schedule. Check end distances on both
  sides of the lap and the 75 mm ring pitch independently.
- In the Ø20 M20 Fe415 example, 361.05 N/mm² and 1.92 N/mm² give
  940.234375 mm. The compatibility display can still show 940. The zone
  estimate carries 941 mm and rounds the complete 5,482 mm middle cut
  up to 5,490 mm. A resolved fabrication schedule requires the actual
  centreline, radius and tail. No bend credit is added to a physical cut.
- The original 370 mm B2 continuation exceeds the largest calculated
  compression demand of 101.7102 mm, but fails the independent full-stress
  check. The tension and compression requirements are 970.9821 and
  776.7857 mm. D12E's 1,000 mm F2 continuation passes with its supplied
  synthetic assumptions. Preserve F1, short embed, missing zone, weak
  restraint and interference controls. No lap occurs in this continuation.
- D12D matched 314 connection and 36 geometric comparisons. D12E matched
  193 comparisons across the 13 synthetic outcomes. Independent OpenSees
  checks covered 36 signed cut components and 72 steel comparisons.
  The 127 OpenSees and PyNite comparisons preserved the permanent reaction
  and both drifts. Maximum residual was below 3e-13 in reported units for
  this last group. The archived rounded inputs and numeric tolerances stand.
  Across both archived reviews only development lengths changed, by
  less than 1.2e-13 mm. No decision changed.
- Replayed the nine BEAM05 and six COL07 reference programs covering
  62 beam and 66 column controls. Compare the actual overlap, both transfer
  sections, bracket links, tails, stagger, allowed pitch, moment sign,
  placement bounds and the schedule. Missing evidence stays incomplete.
  Retain the [F06 controls](#f06-results), including the 102 originals,
  204 movement trials, 24 alternatives, F1–F2 and supplied workflows.
  Preserve the 1,980 F04 and 81 F05 checks. F1–F2 gave 25,805 matches
  across Python, recomputed saved requests and HTTP. F06 retained 68
  nominal clashes and 34 incomplete straight controls. At a support
  station of 4,800 mm, exact Ld/3 passes. The adjacent representable
  endpoint just below it fails and the one just above passes.

### Changes and limits

- [IS 456:2000 with Amendment 3](https://nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf),
  26.2.1–5, 26.5.3 and 34.4, and [BIS Amendment 6](https://services.bis.gov.in/tmp/CED19013804_03062024_1.pdf#page=3)
  govern the bond and splice checks. [NPTEL Lesson 15](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m6l15.pdf#page=6)
  supplies a separate force-balance comparison. Compression uses 1.25
  times the bond stress. The shared table starts at M20. The scalar
  compatibility route uses the lower row for intermediate grades. The
  explicit profile still requires a supported grade.
- An ordinary lap requires **both** diameters at most 32 mm. The smaller
  diameter governs the footing lap length. Retain the distinct 34.4.4
  exclusion and the unspliced controls. A reduced compression stress must
  still transfer the excess force. The 1.10 allowance for the column
  contact-pair profile modifies development before the 24φ minimum.
  Use the same requirement in the check, detail and member summary.
- Tension bend credit is limited to 16φ per path. Compression needs
  axial projection. The dowel path models the tangent, centre radius,
  actual arc and tail fit separately. A generic angle cannot supply
  a missing projection. A measured shortage survives incomplete evidence.
  At a simple support check full tension, physical extension and M1/V
  plus anchorage beyond centre. The width screen takes zero moment credit
  and at most half the support width. A bend must reach the centre to
  earn credit on the bounded path. Vertical fit still needs a real detail.
- Check each steel demand against active original runs, counting one
  transfer through two pieces. The ordinary path uses the visible top
  and left faces and adjacent laps. Verify other cover faces, casting
  orientation, link seating and congestion in the enclosing arrangement.
  Direct tension member confinement needs separate evidence. Under
  [IS 13920:2016 §6.2.6.1](https://nfrlyconstruction.org/uploads/File/Codes/17072023-29_147_IS_13920-2016_DUCTILE_DETAILING_OF_RC_STRUCTURES.pdf_504314034.pdf#page=7)
  the generic seismic context can detect short laps and inadequate
  links. Without physical run and yielding-zone evidence it cannot
  qualify a seismic lap.

Reproduce the focused engineering checks from the repository root.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/unit/test_structural_engineering_wp05.py Python/tests/unit/test_detailing.py Python/tests/test_footing_layout_search.py Python/tests/integration/test_{pad_connection,pad_resistance,bbs}.py Python/tests/integration/*{lap,splice}*.py
./scripts/python_runtime.sh docs/verification/check_library_030_beam05_support_top_lap_reference.py
./scripts/python_runtime.sh docs/verification/check_library_030_col07_mixed_splice_reference.py
```

F07 is a source verification. No site or fabrication approval, release,
helix decision, new soil assumption or extension to the torsional revision.
**G+1 stays on HOLD. D13D remains paused.**

## F08 results

The starting source was `f9c1e0f2`. All 15 F08 files and 13 supporting
library files were read in full. [The register](../verification/python-file-review.csv)
now has 163 complete reads across 464 library files. The readings cover the
recorded decisions. The two FastAPI combined-footing files and the package
probe were also checked. See source `3a2be9f3` and probe `b1fe1caa`.

The pre-edit worksheets used the original SE8A grid, the earlier shear
audit, the D12 records and separate signed link controls. The local F08
evidence bundle retains inputs, no-library calculations, before and after
comparisons and the pre-edit manifest (SHA-256 prefix `07a906ceb4af`).
Controls use N, mm and N/mm² internally, with explicit conversion from kN
and kNm. Thresholds use unrounded values. Agreement tolerances govern
comparisons against a reference, never a construction allowance.

### Shear and torsion at the actual section

Use [IS 456 including amendments](https://nfrlyconstruction.org/uploads/File/Codes/17072023-23_147_IS-456-with-all-ammendments.pdf_504314034.pdf#page=74)
Tables 19 and 20, 26.5.1.5–7, 40 and 41 with
[BIS Amendment 6](https://services.bis.gov.in/tmp/CED19013804_03062024_1.pdf#page=3).
The [IIT Kharagpur worked lesson](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l29.pdf#page=7)
is a separate hand check. Retain the longitudinal torsion requirements
when checking the links.

- All 78 Table 19 knots, 72 midpoints, 65 intermediate-grade controls,
  12 derived end rows and 11 Table 20 knots and midpoints matched.
  The scalar lookup rejects out-of-range inputs. Derived percentages
  use the end rows. Twenty-one additional controls straddled concrete,
  crushing, slab and punching limits. Ordinary solid slab depth factors
  and the half-Table-20 ceiling stay specific to that check.
- The station check capped the grade of the direct torsion terms at
  415 MPa and could treat additional legs as closed hoop steel.
  At nonzero torque, check one proved perimeter hoop with two active
  legs in each direction. Use the actual transverse grade for
  `(|T|/b1 + |V|/2.5)/(0.87 fy d1)` in mm²/mm, with corner-bar
  dimensions b1 and d1 and concurrent actions in N mm and N. Separately
  check equivalent shear, crushing, minimum steel and the 415 MPa cap
  on ordinary shear steel. Hoop centreline dimensions govern the
  additional pitch bound. Zero torque removes the torsion terms and
  spacing restriction. A maximum below 75 mm has no catalogue selection.
- On a 300 × 400 mm section with d = 350 mm, 200 × 300 mm corner
  dimensions and Ø8 links, compare both signs of 15 kNm against
  −60, 60 and 150 kN for Fe250, Fe415 and Fe500 over six pitches.
  Of 108 controls, 24 rates disagreed before correction, including
  12 false transverse rejections. All now agree. An unproven four-leg
  hoop cannot pass this torsion route. An incomplete companion axis
  retains a proved shear failure. An over-limit pitch remains a failure.
- At each end of the supported single span, reversing V2 now fails
  equilibrium. Wrong span or nonzero unresolved V3 cannot qualify.
  All six previously passed. Left and right upward reactions bind to
  +V2 and −V2 respectively with opposite torque signs. Verify action
  identity before using the snapshot. This transfer model cannot
  resolve arbitrary concurrent actions.
- SE8A checked 1,680 requests and another 288 grade and leg variants.
  Rebuild d from cover and both diameters, solve equilibrium, enumerate
  75–300 mm pitches in 25 mm steps and check link area and capacity.
  Compare Python, reports, HTTP and the scalar checks. The original
  rounded hand sizing retained 1,439. The current F04 steel plateau
  and strain limit already changed two pitches and rejected 14 more
  flexural cases before F08. Both sides of F08 retained 1,425,
  rejected 227 without a pitch and kept 28 other failures. The extra
  set retained 229 and rejected 59. Largest capacity difference was
  1.14 × 10⁻¹³ kN. Keep physical schedule and joint binding tests.

### Directional footing cuts and punching

For soil-supported pads take the one-way section d from the face per
34.2.4.1(a). Count a continuous row only when it runs another d past
that section. The Table 19 support exception needs an at-support section
and the relevant 26.2.2 and 26.2.3 detailing evidence. None of these
offset cuts meets that location condition. Keep a full-credit calculation
for comparison only. The scalar APIs require eligible steel as input.

Previously the combined and fixed routes used all provided steel. The
isolated route checked the actual bars, then replaced that evidence with
a common-depth result. Use covered straight ends or first bend tangents.
Cap the declared exterior run by physical space. Keep through rows at the
inner cuts in the supported continuous layout. Distinguish provided
percentage, credited percentage and the table row. Zero credit uses
the lowest row, without inventing reinforcement. Retain both physical
axes and publish the governing one. The common depth still supplies
the isolated screening and direct punching basis.

| Synthetic study | Earlier pass | Retained | Newly failed | Already failed |
|---|---:|---:|---:|---:|
| 2,160 combined | 1,246 | 1,087 | 159 | 914 |
| 1,230 fixed | 959 | 887 | 72 | 271 |

- Combined had 44 transverse-only, 69 transverse and exterior, and 46
  additional exterior-only failures. The original 113 counted transverse
  reversals only. Both inner cuts retained credit throughout. The fixed
  series had 71 failures in both directions and one in X alone. Each axis
  retained credit on 420 trials. All comparisons matched to 2.28 × 10⁻¹³
  or better in the reported units. These counts apply to the synthetic
  grids only.
- Reproduce the combined grid with a 4,800 × 2,400 mm M30 pad, two
  500 mm square columns at quarter points and 50 mm cover. Use 550,
  575 and 600 mm thickness, transverse Ø12/16/20 at 100/125/150/175 mm,
  both mesh orders and 1,200–1,925 kN per column in 25 kN steps.
  Keep the Fe500 longitudinal rows at Ø16/175 bottom and Ø16/140
  top, declared runs of 800 mm longitudinal and 1,000 mm transverse,
  and service load equal to the factored load divided by 1.5.
  At 550 mm with Ø16 longitudinal outermost and Ø16 at 125 transverse,
  d = 476 mm across the pad. The remaining 424 mm is short. At 1,800 kN
  the stress 0.31119 exceeds 0.29 N/mm². Full credit gave 0.41846.
  The exterior longitudinal cuts also fail. At 1,500 kN both pass.
  The fixed grid uses 2,400 mm square M25, a 450 × 500 mm column,
  Ø12 at 120, 50 mm cover, 450–650 mm depth in 5 mm steps and the
  same force range.
- Integrate net pressure outside the d/2 perimeter per 31.6 and 34.2.4.
  Check perimeter, force, stress and aspect ratio. All 4,320 combined
  perimeters passed and one fixed pad at 450 mm and 1,925 kN failed
  as before. Combined uses the shallower placed depth and fixed uses
  mean mesh depth. Keep incomplete perimeters out of the direct check.
  D12 also tests the pressure-plane contribution to eccentric punching.
  Neither that contribution nor a concentric pass settles connection
  moments, horizontal actions or base torque.
- On the [isolated reference](../verification/india-1c-isolated-footing-workflow-evidence.md),
  444/432 mm replace 400 mm for final one-way shear. B governs at
  220.8 kN and 0.881226 utilization. The rectangle governs in L.
  The three hand checks matched 80 quantities. The package probe
  rejects the old result. Recompute saved requests on the chosen build.
- Preserve the 102 original cage decisions and 228 additional F06
  controls. Recheck 60 F1 and 272 F2 trials and eight ranges with
  explicitly declared nominal placement. Compare all 168 CF1 inputs
  in four modes with saved and HTTP replays. The placed orders still
  reject the original 24 in each order. The 104 D13A options retained
  the five qualifying meshes and the 20@215 winner tied with 20@220
  across 3,433 comparisons. The D12 checks retained 96 structural,
  36 gravity and transfer and 90 connected comparisons. D12D/E
  solver checks retained the failure and HOLD controls.

Run the focused checks from the repository root.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/unit/test_{shear,torsion,structural_engineering_wp02}.py Python/tests/integration/test_{torsion_corner_geometry,physical_torsion_member,combined_footing_supplied,connected_pad,pad_candidate_search}.py Python/tests/test_footing_{api,layout_search}.py
./scripts/python_runtime.sh Python/examples/g1_reference/pad_search.py | ./scripts/python_runtime.sh docs/verification/check_g1_d13a_reference.py /dev/stdin
```

This is source evidence for the stated configurations. The separate
maximum-shear classification review remains open. No release or professional
approval. **G+1 remains on HOLD. D13D stays paused.**

## F09 results

Source `bf68071a` follows `565ba9ec`. All 19 files assigned to F09 were read
in full, including the compatibility paths, material assumptions and
failure exits. The [register](../verification/python-file-review.csv) now
records 182 full reads across 464 files. Calculations below are bounded to
the tested routes. F07 anchorage and F08 shear decisions still apply.

### Evidence fixed before editing

The SE6 worksheets, history and independent numerical solution reproduced
their original files byte for byte. The local F09 evidence archive retains
the inputs, scripts, before and after responses and pre-edit manifest
(SHA-256 prefix `b8090330791b`). The [SE6 case description](../../Python/examples/README.md#se6--staged-slab-deflection)
and [executable cases](../../Python/tests/integration/test_staged_slab_deflection.py)
give the geometry, loading, movements and expected values.

- Use one metre of the simply supported Y strip with positive sag downward.
  For P1 and P3 the centred periodic rows have 33 and 40 Ø10 bars over
  5,000 mm. Use d = 125 mm, D = 150 mm, M25, Es = 200,000 N/mm² and
  Ec = 25,000 N/mm². The strip example adds Fe415 and Ø8 transverse bars
  at 250 mm as synthetic inputs for the separate mild-exposure width check.
  Retain physical row coordinates and scale the area once to the metre.
- Use [IS 456 §§6.2, 23.2 and Annexes C and F](https://www.cracindia.in/admin/uploads/IS-456.pdf).
  A 5 kPa sustained load and 3 kPa assessment transient give 5 and 8 N/mm.
  This split is a trial. R2 supplies a combined pressure. Calculate the
  uniform-load moment from qL²/8 in N·mm. Reconcile the signed export
  before use. At 13.125 kN·m/m use gross inertia. Above it use the bounded
  effective inertia for deflection. For crack widths use fully cracked
  elastic strain, actual bar gaps and no tension-stiffening reduction.
- A separate calculation solved the zero axial resultant by quadrature
  and root finding. It integrated rigidity and solved 16 beam elements per
  span with imposed seat displacements and shrinkage curvature. The largest
  displacement difference from the analytical fields was below 4 × 10⁻¹¹ mm.
  Bounds were 2 × 10⁻⁶ mm for finite elements, 0.02 mm for the peak location,
  10⁻⁷ mm for the worksheet and 10⁻⁹ relative for section properties.
  Decisions use unrounded results. The [IIT Kharagpur worked example](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m7l17.pdf#page=10)
  gave 21.11544 mm using its published T-beam inertias against 21.116 mm
  printed, within 0.01 mm. That comparison covers the components only.

### What changes the decision

| Strip and span in mm | Immediate | Creep | Shrinkage | Final | After early / late installation |
|---|---:|---:|---:|---:|---:|
| P1 · 4,000 | 14.122 | 3.793 | 1.855 | 19.770 | 17.399 / 13.826 |
| P3 · 4,000 | 12.413 | 3.793 | 2.042 | 18.248 | 15.877 / 12.172 |
| P1 · 3,825 | 10.752 | 3.171 | 1.696 | 15.619 | 13.637 / 10.547 |
| P3 · 3,825 | 9.507 | 3.171 | 1.867 | 14.546 | 12.564 / 9.354 |

Values are mm with fixed seats, loading at 28 days, creep coefficient
1.6 and shrinkage strain 0.0003. Report immediate displacement separately.
Use L/250 for final displacement and min(L/350, 20 mm) after each sensitive
installation. The late trial stipulates 60% creep and 70% shrinkage by
day 365. These fractions require evidence for an actual project.

- **Stiffness.** A rounded action inside the reconciliation tolerance
  could choose the wrong branch at cracking. On the 4 m P3 strip just
  above the threshold this produced 3.111 mm instead of 8.181 mm.
  Use the reconciled UDL throughout. The 4 m P1 change is 11.752 mm
  from the difference of the two first-load responses. Applying 3 kPa
  alone would give 1.422 mm. Its assessment width of 0.200202 mm exceeds
  a supplied 0.20 mm limit even though the rounded display reads 0.200.
- **Time.** The 12 loading-age controls gave 3 final passes and 9 failures.
  The 12 sustained-load controls gave 1 pass, 7 failures and 4 holds at
  stresses above fck/3. The final-only and direct routes now share the
  same stress check. Recalculate sustained deflection with Ec/(1 + θ)
  and subtract its instantaneous value. For the split load add 3.75 kPa
  at 28 days and 1.25 kPa at 365 days once. Each increment has its own
  modulus. Split loading is limited to uncracked permanent states.
- **History.** Of 26 histories, 24 fail. Only short P3 with late
  attachment or split loading passes. The day-28 partition still fails
  with day-365 finishes. Prescribed seat movements of 0 and 2 mm take
  its final peak from 14.546 mm relative to the chord to 15.560 mm
  at 1,968.496 mm from the left support. The limit is 15.300 mm.
  Subtract the full fields first. The post-finish peak is 10.168 mm
  at 1,981.368 mm. Midspan and the difference of peak values are both
  wrong for this comparison. The R2 seat trial uses gross beam motion
  without supporting beam creep.
- **Failure retention.** Four −2 mm reversals previously became zero,
  giving short P3 a false pass. The scalar check keeps the signed change
  and leaves recovery unresolved. Missing installation evidence also
  preserves any independent final failure. A beam with 1.548 mm against
  a supplied 0.1 mm immediate limit now retains FAIL alongside missing
  history in JSON and HTML. All 14 saved slab and beam inputs retained
  their identity and decision. Rebuild results when changing builds.

### Separate load distribution study

The saved-shortlist trial redistributed seven intact panels while keeping
the opening panel on strips. Reintegrating the strain plane and sampling
the perimeter every 0.25 mm matched 1,680 of 1,683 service rows to within
1.6 × 10⁻¹¹ mm. Three RF-Y-C-23 rows lacked a usable tension point.
Preserve those as unavailable. Each of the three layouts crosses the
0.20 mm research threshold on **both** L1-Y-B spans in the alternative.

| Layout | B-12 original / alternative, mm | B-23 original / alternative, mm |
|---|---:|---:|
| Fixed | 0.079 / 0.234 | 0.080 / 0.218 |
| Standard | 0.075 / 0.221 | 0.075 / 0.206 |
| Expanded | 0.095 / 0.283 | 0.097 / 0.264 |

The earlier SE8C polygon study independently retains two exceedances
and four unavailable widths in 216 cuts. Keep both studies distinct
from R2. These widths are research indicators. Support continuity, load
ownership, cracking history, reinforcement at negative moments and
compatible two-way response need engineering review before selecting a
floor model. Four continuous-seat controls confirm moment redistribution.
The simple strip does not qualify them. No unloading law is assumed.
**G+1 remains on HOLD. D13D stays paused.** No release or physical acceptance.

Run the [direct slab workflow](../cookbook/python/slab-direct-service.md)
and the focused regression from the repository root.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/integration/test_{staged_slab_deflection,slab_direct_service_reference,sls_annexc_equilibrium,beam_finite_service_history,beam_unequal_service_history}.py Python/tests/unit/test_structural_engineering_wp04.py
```

## F10 results

Source `8a28955f` follows `ea7f20a3`. The review covered all 17 assigned
files and ten supporting library files in full, including the earlier
F02 and F03 changes, plus the HTTP model. The [register](../verification/python-file-review.csv)
now records 192 of 464 files read. The beam stability and wall axial
helpers have separate scopes. Reading them here leaves their member
checks for F11.

### Axial load and signed interaction

The independent SE9 frame and strip calculations regenerated the original
targets byte for byte. The F10 evidence bundle keeps those originals,
the pre-edit expectations and both runs. The seven column replay outputs
matched across the change. The connected roof study was outside this replay.

- The four models cover R1 and R2, six load cases and two alternative
  assignments of column weight. All 864 column cuts and 432 transfers
  balanced. Under R2 U0, the lower B2 column carries 538.364673 kN at
  the top and 565.364673 kN at the base with member weight. Applying
  27 kN at the upper node gives 565.364673 kN at both ends. Count it
  once. Missing, duplicate, reversed and stale inputs were rejected.
- Table 28 restraint factors were checked in 14 controls. Check both
  effective-length ratios against 12. For a 300 mm side, 3,599 mm is
  short and 3,600 mm is slender. Retain the 45 general and 32 free-end
  length controls, 66 conflicting lengths and 124 eccentricity cases.
  The short uniaxial routine previously returned safe even with a slender
  weak axis. It now preserves the section ratio and refuses that verdict.
  Nonfinite lengths can no longer produce a zero additional moment.
- The 300 × 450 mm fixed column has 3,200 mm unsupported length,
  2,080 mm effective length and 21.4/20 mm minimum eccentricities.
  At 1,880 kN and 5/40 kNm the two-face screen fails at 1.034953.
  For M25, Fe415 and 2,400 mm² steel its nominal axial ceiling is
  1,993.32 kN. The 2,238.75 kN interaction reference load has a
  different purpose. The nominal formula alone cannot clear bending.
- The 288 signed end controls preserve 208 previously hidden failures.
  In a new 7,200 mm case, filling one missing end with a positive
  magnitude made the decision depend on the sign of the other end.
  Supply complete pairs including zeros. Equal and opposite 70 kNm end
  pairs give 113.27 and 71.27 kNm design magnitudes respectively.
  The high-level screen still assumes equal ends if both are omitted.
  The long calculation shares the per-plane additions and reduction
  with the standalone function. Pure bending remains available.

The original four-decimal reference of 0.7631 used interpolation. Direct
quadrature and a root at the requested axial force give 0.76248099,
displayed as 0.7625. Recompute the independent two-face solutions before
comparing the earlier F03 change. Three historical decisions moved in
1,260 C2 comparisons, raising the count of idealised passes with a
failing physical contour from 89 to **92**. None qualifies the placed
section. At 500 kN and 140/140 kNm the radial ratio of 0.903098 passes
but the Cl. 39.6 contour of 1.091381 fails. Keep both.

For 432 placed sections, the independent force residual stayed below
1e-7 kN, both moment residuals below 5e-13 kNm and the transverse error
below 1e-8 kNm. Compare capacities within 2e-5 kNm and placed ratios
within 1e-6. Use unrounded decisions. The 108 R2 ultimate cuts still
carry torsion. No full member or connected building approval follows.

The [four-corner member](../cookbook/python/column-four-corner-member-check.md#result-and-report)
previously checked only the selected axis. For four Ø20 bars in
300 × 400 mm at 60 mm inset to bar centres, 1,500 kN gives a minimum
30 kNm separately about each axis. Available X and Y moments at that
load are 37.99 and 26.65 kNm. The second check now fails the member
and report. Use the signed biaxial path for concurrent applied moments.

### Rectangular confinement and circular spirals

**CL01.** IS 13920:2016 with amendments, 7.4.2 and 7.6.1. Of 1,055
checks, 30 oversized panels previously passed, including the 420 and
920 mm controls. None now passes. Using the link axis for the core
instead of the outside area changed 53 area decisions in 351 paired
trials. In the synthetic split layouts 186 passed with the outside core.
For a 320 × 420 mm core with Ø8 legs centred on both midlines, the
largest outside panel is 214 mm. At 40 mm spacing the required 45.30 mm²
fits one 50.27 mm² bar. At 45 mm the required 50.97 mm² fails.

The caller supplies a referenced arrangement of engaged, equal-diameter
legs. Check both panel directions, link diameter, the full outside area,
one bar area, spacing, length and both area expressions. A panel over
300 mm fails even with extra steel. Missing layout or engagement evidence
holds an otherwise passing result. Preserve known failures. The project
retains its conservative spacing screen. Actual hook engagement,
longitudinal detailing and seismic applicability require separate evidence.

**CL02.** IS 456:2000, 26.5.3.2(d) and 39.4.1. The scalar check had used
one diameter for two physical surfaces. Keep `D_core_mm` at the spiral
centreline. Add one bar diameter for the outside core and use the sloping
turn length for steel volume. Both callers now use one calculation.
For Ø450, 40 mm cover, M30 and an Ø8 Fe500 spiral the axis is 362 mm
and the outside core is 370 mm. Credit at most 415 N/mm². At 45 mm pitch
1.182394% falls below 1.247028%. At 40 mm, 1.329975% clears it.

All 3,300 matched cases agreed with independently calculated volumes and
pitch limits. The starting scalar routine missed 303 eligible trials.
Now 2,124 clear this screen with no disagreements. Six of 450 groups have
no pitch on the tested grid. Keep the 15 separate physical controls.
A conditional 1.05 multiplier requires the short axial scope and verified
cage at member level, including cover, contact and both end turns.
Bending receives no increase.

### Upgrade and replay

Check saved diameter conventions before reloading requests. Convert an
inside diameter to centreline by adding one bar diameter. For an outside
diameter subtract one. Supply the [link arrangement](../reference/api.md#check_column_ductility_is13920)
to obtain a positive rectangular decision. Rebuild saved results and
reports. The Python and HTTP examples use the same geometry.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/integration/test_{column_equilibrium,four_corner_column_member,circular_column_member}.py Python/tests/codes/is13920/test_column.py Python/tests/test_column_helical.py fastapi_app/tests/test_maintenance_route_coverage.py
```

**G+1 remains on HOLD. D13D stays paused.** This is source verification
of bounded synthetic cases. No release or physical acceptance.

## F11 four-corner results

Source `568615ce` follows `e59d1b3b`. The first F11 review followed the
[supplied request](../cookbook/python/column-four-corner-member-check.md)
through actual bar coordinates, local restraint, both principal checks,
saved JSON, the example summary and HTML. The [register](../verification/python-file-review.csv)
covers 27 full library reads for this path, eight first reads, 200 of
464 total. Other member workflows remain open.

**Independent calculation.** For the 300 × 400 mm M25/Fe415 example,
four Ø20 bars provide 1,256.637 mm². Cover 40, tie Ø8, bar radius 10
and gap 2 give a centre distance of 60 mm from each adjacent face.
Effective length is 1,950 mm. The unsupported 3,000 mm sets a 20 mm
minimum on each axis. The supported input is compression plus one
principal moment magnitude. Apply the other minimum separately.

| Compression | Minimum per axis | Resistance X at that compression | Resistance Y at that compression | Verdict with 5 kN·m on X |
|---|---|---|---|---|
| 1,450 kN | 29 kN·m | 45.21084 kN·m | 31.99651 kN·m | PASS |
| 1,500 kN | 30 kN·m | 37.98516 kN·m | 26.65002 kN·m | FAIL on Y |

The [standalone section integral](../verification/check_library_027_references.py)
uses piecewise Simpson integration and four bar forces net of displaced
concrete. Separate neutral-axis roots hold either axial force or
eccentricity constant. Use N ÷ 1,000 and N·mm ÷ 1,000,000. The second
root is capped by the model's nominal axial ceiling. At 20 mm the Y
intersection is 1,473.606105 kN. Loads just 0.00001 kN either side
display unity yet give opposite decisions. At 1,474 kN an Ø6 tie places
centres at 58 mm and Y passes at 1,475.481258 kN. Ø8 moves them to 60 mm
and Y fails. Changing the link must rebuild the section.

For 76 saved cases covering rotation, tie and longitudinal diameter,
cover, length, grade and demand boundaries, all 152 axis decisions agreed.
The largest force or moment equation residual was below 2 × 10⁻¹² kN
or kN·m. Compare displayed capacities within 0.00500001 kN or kN·m and
ratios within 0.000050001. Decide on the unrounded checks. Retain the
[F10](#f10-results) 1,260 C2 comparisons and all 92 unsafe substitutions
of an idealised section for placed steel.

**What changed.** Twelve of 25 geometry, material and incomplete-input
controls had incorrect member decisions. Two copied requests bypassed
validation and three altered results still produced reports. All 30
controls now agree with the expected outcomes.

- Apply IS 456:2000 Cl. 6.1.2 Table 5 and Cl. 25.1–25.4. Reject sub-M20
  concrete for this RC profile and withhold column capacity for pedestals.
  More severe exposure can require a higher grade.
- Keep enclosure and lateral support separate. For a 16 mm inner radius,
  tangency starts at a gap of (16 − 10)(1 − 1/√2) mm. The shared 0–2 mm
  range is a library restraint assumption. A 50 mm gap fails despite
  enclosure. Check link mandrel, hook, pitch and adjacent levels under
  the ordinary tie profile and Cl. 26.2.2.4(b), 26.5.3.1–2.
- Use the layout's physical fit decision. Missing ties leave the centroid
  unknown. Keep independently known steel, cover and axial ceiling
  failures. Report both axes, strength and restraint separately.
- Revalidate copied inputs. Bind the request, calculation and decision
  to the report. Recompute from the original input after edits or builds.

Reproduce the [permanent controls](../../Python/tests/integration/test_four_corner_column_member.py)
and original reference from the repository root.

```bash
./scripts/python_runtime.sh docs/verification/check_library_027_four_corner_reference.py
./scripts/python_runtime.sh -m pytest Python/tests/integration/test_{four_corner,tied_rectangular}_column_member.py -q
```

This checks a local supplied cage. It gives no simultaneous biaxial,
seismic, splice, joint or building approval. **G+1 remains on HOLD.
D13D stays paused.**

## F11 supplied beam results

Source `2f44917e` follows `99327ed2`. The [register](../verification/python-file-review.csv)
covers 33 existing files read in full and one new shared result check.
Nine first reads and the added check bring coverage to 210 of 465.
This is a source comparison after 0.34.0. Rebuild from saved inputs.

### Trace the demand

The line solver takes N, mm and N/mm. A downward load is negative.
For a 6 m simply supported beam carrying 14 kN/m plus 12 kN at 1,825 mm,
statics gives 50.35 and 45.65 kN upward. Left and right shear at the load
are +24.8 and +12.8 kN. In the second interval, V = 38,350 − 14x in N.
The maximum is 74.425804 kN·m at 2,739.285714 mm. Four equal intervals
alone gave 73.95. With two equal 6 m spans under the UDL alone the
interior support has −63 kN·m and shear −52.5 and +52.5 kN. The two
positive peaks are 35.4375 kN·m at 2,250 and 9,750 mm. Sampling alone
gave 31.5. Keep shear roots and the side of each discontinuity.

The [signed section](../cookbook/python/signed-beam-section-check.md)
reads concurrent rows in kN and kN·m. The V2 check takes magnitudes
and a physical tension face. Neither derives these inputs from the line.
`beam/member.py` qualifies supplied evidence separately. Do not combine
independent component envelopes into a concurrent row.

### Change one physical detail

The [example](../../Python/examples/supplied_beam_workflow.py) uses a
300 × 550 mm M25/Fe500 rectangle, cover 34 mm, top 3Ø16, bottom 4Ø12
and two Fe415 legs at 150 mm. At x = 1,200 mm, the synthetic ULS rows
are (+91.2091777363, +60, 0) and (−80, −50, 0) for M, V, T. A separate
6 m simply supported service trial uses 14 kN/m. These loads do not
establish a common project history.

| Link and centreline radius | Bottom / top d (mm) | Sagging / hogging resistance (kN·m) | Bottom / top shear limit (kN) | Immediate movement (mm) | Crack (mm) | Scheduled steel (kg) | ULS / immediate |
|---|---|---|---|---|---|---|---|
| Ø8, 16 mm | 502 / 500 | 92.91026 / 122.14846 | 179.63522 / 186.85468 | 13.62355 | 0.298289 | 71.31761 | PASS / PASS |
| Ø16, 32 mm | 494 / 492 | 91.11360 / 119.34947 | 459.42 / 457.56 | 14.15594 | 0.386750 | 132.36318 | FAIL / FAIL |

The larger link moves the bars inwards. Reduced depth loses positive
moment capacity. Moving the outside bars to the new bend tangents
increases the critical surface distance from 66.250 to 86.801 mm.
Deflection still passes 24 mm. Crack width exceeds 0.30 mm.

**Independent checks.** Before editing, solve zero axial force separately
for each compression face with [net bar forces](../verification/check_library_027_references.py)
and the rounded IS 456 block. Compare moment about middepth. Use Table 19
at the actual face percentage, two legs, the 415 MPa shear cap and Table
20. For service use the fully cracked section, n = 8, net compression
steel factor 7, no tension stiffening and elastic superposition of the
UDL and midspan point load. Limit stress at the outer tensile layer.
The [Annex F](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=108) two-layer control gives 360.499 MPa at the centroid but 410 MPa at
the outside against 400 MPa. Withhold crack width while retaining any
independent deflection failure.

Six link diameters from 6 through 16 mm in 2 mm steps, radii 2ϕ and
2ϕ + 3 mm and service pairs (14 kN/m, 0 kN) and (9 kN/m, 13 kN)
give 24 saved trials. All 1,320 comparisons agreed, including 48 V2
face checks and legacy replay. Twenty trials passed the two ULS rows
and seven passed instantaneous service. Compare force within 10⁻⁴ N,
depth and moment within 10⁻⁶ mm and kN·m, and service movement and
width within 10⁻⁷ mm. The tests straddle each unrounded limit.

**Quantities.** Forty loops start at 75 mm. For radius r and link
diameter ϕ, each length is 2(850 − 4(34 + ϕ/2)) + (2π − 8)r mm.
Use seven straight bars 6 m long and 7,850 kg/m³. With 12 m stock and
3 mm kerf per cut, the two purchased masses are 123.11022 and
194.13535 kg. Price scheduled steel at ₹50 or ₹72/kg, 0.99 m³ concrete
at ₹6,000/m³ and 8.4 m² formwork at ₹400/m². Totals are ₹12,865.88 /
₹14,434.87 and ₹15,918.16 / ₹18,830.15 respectively. Preserve failed
alternatives. Decimal pitch 123.4 mm through 1,555.8 mm from 75 mm
gives 13 placements. Binary division previously lost the last one.

**Decision boundaries.** Retain a declared radius through saved JSON,
rounded fit, service and measurement. Old inputs retain their rectangular
envelope. Reject overlaps and revalidate typed edits. Missing side-face
evidence above 750 mm web depth holds the member check. A torsion demand
leaves interaction open while a decisive M or V failure stays visible.
Refuse a shared ULS/service load identifier or a station beyond the
service span. Bind summaries and reports to checked inputs and results.
Reject pitches below link diameter in stock, each schedule zone, supplied
checks and measurement. Contact alone does not establish working clearance.
If the supplied result changes or belongs to another request, hold its
candidate and omit untrusted ratios from ranking. Retain independently
failed composition checks.

Reproduce the [load checks](../../Python/tests/unit/test_structural_engineering_wp03.py),
[V2 checks](../../Python/tests/unit/test_beam_supplied_check_v2.py)
and [workflow](../../Python/tests/integration/test_supplied_beam_workflow.py)
from the repository root.

```bash
./scripts/python_runtime.sh Python/examples/supplied_beam_workflow.py
./scripts/python_runtime.sh -m pytest Python/tests/unit/test_{structural_engineering_wp03,beam_supplied_check_v2}.py Python/tests/integration/test_supplied_beam_workflow.py -q
```

This exercise excludes long-term response, torsion interaction, joint
transfer, lap and hook lengths, fabrication and project approval.
**D13D stays paused. G+1 remains on HOLD.**

## F11 rectangular column results

Source `9aa0f1d0` and `70911744` follow `671013e3`. The [register](../verification/python-file-review.csv)
records 41 full library reads, including six first reads. Coverage is
216 of 465 files. Reading the floor, stack and catalogue callers leaves
their connection and selection reviews in F12 and F13. These source changes follow 0.34.0. Rebuild from saved
requests before interpreting any earlier verdict, drawing or schedule.

### Compare the two supplied cages

Use compression positive, Mx positive for top compression and My positive
for left compression. Keep one factored row and station together.
The [tied check](../cookbook/python/column-four-corner-member-check.md#six-and-eight-bar-tied-rectangles)
uses the six or eight equal bars specified by the layout. The
[positioned check](../cookbook/python/column-four-corner-member-check.md#positioned-mixed-bar-rectangles)
uses 9–32 explicit centres. Each requires the applicable braced end
condition, Table 28 effective length above three times the lesser side
and both effective ratios below 12. Use the unsupported length in both
minimum eccentricities. Below M20 fails. Above M60 requires additional
evidence. Keep a known failure when other evidence is missing.

Hold the section at 450 × 550 mm, M30/Fe500, fixed both ends, 3,000 mm
unsupported, 1,950 mm effective, station 1,500 mm, 40 mm nominal cover
and Ø10 hoop at 150 mm. Compare eight Ø20 bars at 62 mm centres from
the faces with the COL03 cage of four Ø20 corners and eight Ø16 bars.
The tied links share the 12 mm inside bend of the hoop. The positioned
hoop uses 16 mm and the open links 10 mm. Each has its own restraint
check. Both cages pass those checks. At 800 kN the separate minimum
eccentricities are 24.333 and 21 mm.

| Mx / My (kN·m) | Tied governing ratio | Positioned governing ratio |
|---|---:|---:|
| +75 / −45 | 0.372393 | 0.357145 |
| −75 / −45 | 0.372393 | 0.343556 |
| +75 / +45 | 0.372393 | 0.356955 |
| −75 / +45 | 0.372393 | 0.343367 |
| 0 / 0 | 0.059995 | 0.059207 |
| +210 / −139 | 1.089126 | 1.045820 |
| +250 / −172 | 1.319876 | 1.268015 |

All 14 decisions agreed. Equal bars give equal reflected capacities.
The mixed bars break that symmetry. At (+75, −45) moving I2 from y = 425
to 345 mm changes the ratio to 0.361411. Increasing I2 alone to Ø20 at
its original position gives 0.350870. Removing X1 leaves each ratio
unchanged and holds restraint. Retain independent strength and restraint
in both the station result and [member report](../cookbook/python/column-member-detailing.md).

### Independent checks and limits

Freeze targets before correcting the implementation. For the
[COL02 layouts](../verification/check_library_029_col02_reference.py)
integrate the partial concrete block, deduct displaced concrete at every
bar, solve axial equilibrium by bisection and check the Cl. 39.6 contour.
At Pu = 500 kN and My = +35 kN·m, the 300 × 400 mm M25/Fe415 specimens
cross the negative Mx limit at magnitudes 106.349054, 98.754464 and
88.066332 kN·m for eight bars, omitted left/right and omitted top/bottom
respectively. Check ±0.001 kN·m around each unrounded limit.

For [COL03](../verification/check_library_029_col03_reference.py) use
independent concrete strips, signed net bar forces, and roots for both
axial force and transverse moment. Check four signed principal rays
and the demand direction. Refine the angular search from 32 to 64
samples. Compare the contour, demand direction and two adverse minima.
For 15 loads and layouts the 75 capacities agreed within 7 × 10⁻⁹ kN·m.
Maximum force and transverse moment residuals were below 10⁻⁷ kN
and 10⁻⁸ kN·m. Use absolute tolerances 10⁻⁵ kN or kN·m and 10⁻⁷
in ratio for software. Allow half the last displayed digit for rounded
hand results. Decide with unrounded quantities.

The [shifted section](../verification/check_library_029_col07_splice_reference.py)
needs the same equilibrium solver. At Pu = 500 kN the old eight-bar side
splice gave 102.737946 kN·m about Y while leaving 0.112743 kN·m about X.
Zero X gives 102.717093. The [corner shift](../verification/check_library_029_col07_corner_reference.py)
gives 102.716623. Both fail a pure 102.73 kN·m demand. The six-bar side
splice gives 102.666278 and fails 102.69. In the overlap check both
layouts separately. Above it use only the displaced partners.

### What reaches a schedule

- Check the actual bar pair controlling the clear spacing deficit. Without
  a hoop, retain bar diameter, spacing, specified cover and space for at
  least the minimum tie diameter. With 40 mm cover and Ø20 bars, a surface
  45.99 mm from the face already fails. At 46 mm the missing hoop still
  holds the check. All six placement controls agreed after four corrections.
- Separate hoop levels even without open links. Require the ordinary
  mandrel and the project radius. For the coplanar 135° X1 ends the signed
  tip gap in mm is 330 + √2 × (15 − tail) − 10. A 250 mm tail crosses.
  Check ±0.001 mm about contact. Working clearance, tolerances, closure
  fabrication and erection sequence still need project evidence.
- Use the adverse area centroid of the two opposing outer rows for
  [mixed shear](../verification/check_library_029_col07_mixed_reference.py).
  This is a declared modelling assumption. Use the lowest Table 19 row,
  the axial factor and two closed hoop legs with the shear yield cap.
  Credit neither inner bars nor cross-ties. At 160 mm pitch X loses
  capacity from 220.551070 to 219.694228 kN. At 100 mm pitch Y changes
  from 362.510738 to 361.608521 kN. Separate −220 and +362 kN rows
  both fail. Check ±0.0001 kN at each limit. Outside the admitted
  shared-hoop interaction, an established component overload still fails.
- The [6 m control](../verification/check_library_029_col07_slender_reference.py)
  reused cuts from a 48 mm tail with 60 mm tails. Both straight spans
  require two 135° arcs at 16 mm centreline radius and two tails.
  D1 cuts of 365 and 465 mm fail against 375.398 and 475.398 mm.
  D2 uses 380 and 480 mm. Only D2 qualifies the worked schedule of
  164 pieces and 194.593 kg. All eight original D1 requests failed
  cut length. The revised register restored three PASS, two FAIL
  and three HOLD decisions. Closed hoop cut screening is a lower
  bound. Keep the fabrication reference and revision mandatory.

The general [braced member](../cookbook/python/column-four-corner-member-check.md#slender-rectangular-columns-with-actual-bars)
also accepts two short axes. Repeat the paired +75/−45 case with equal
end moments, no transverse load and explicit 1,950 mm lengths. Both
ratios agree with the table. When both effective lengths are at or
below three times the smaller side, hold the pedestal case. Reuse the
grade check and input and report binding on this route too. Twelve
of 16 additional comparisons disagreed before that change. All 16 now
agree and all 22 COL04 reference cases replay. The [slender review](#f11-slender-column-results) continues through critical stations.

The initial 80 controls had 33 disagreements, including copied inputs
and stale or altered reports. All 80 now agree. Revalidate typed inputs,
bind the request and calculation before rendering, and withhold the
schedule on FAIL, HOLD or STALE. Preserve the 76 four-corner cases
and 152 axis decisions, including the 1,474 kN reversal. All 1,260 C2
comparisons retained the 92 unsafe substitutions. These counts describe
synthetic controls only. The unreviewed building remains on HOLD and
D13D stays paused.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/integration/test_{tied_rectangular_column_member,positioned_rectangular_column_member,column_member_detailing,column_contact_splice,column_mixed_contact_splice}.py -q
./scripts/python_runtime.sh docs/verification/check_library_029_col07_splice_reference.py
./scripts/python_runtime.sh docs/verification/check_library_029_col07_mixed_reference.py
```

## F11 slender column results

Starting at `2812b4d5`, read 21 complete library files again for COL04,
the COL07 continuous and contact-lap paths and the B2 trial caller.
[Register](../verification/python-file-review.csv) entries identify the
files. The source correction is `7653a777`. These changes follow the
published 0.34.0 package. Reload signed requests on the new build.

### When the ends pass and the interior fails

The [6 m example](../cookbook/python/column-member-detailing.md) has a
300 × 400 mm section, M25 concrete, eight Fe415 bars of 20 mm diameter
with 60 mm centre offsets and 500 kN compression. For a synthetic,
pin-ended member with constant gross stiffness, solve
`M'' + P M/(EI) = 0` in each plane. Use N and mm, E = 25,000 MPa and
the appropriate gross inertia. With `q = sqrt(P/EI)`, the independent
check is `[Ma sin(q(L-z)) + Mb sin(qz)] / sin(qL)`. A centred difference
solution on 1,024 and 2,048 intervals with extrapolation agreed within
0.0000001 kN·m. This example tests coverage. Actual cracked stiffness,
frame stability and local deflection evidence remain with the analysis.

| Supplied action pair at each end (kN·m) | Interior z (mm) | Interior pair (kN·m) | Section utilization |
|---|---:|---|---|
| (−50, +30) at both ends | 3,000 | (−52.950656, +33.272128) | 0.626566 |
| (−80, +48) at both ends | 3,000 | (−84.721049, +53.235404) | 0.949063 at each end, 1.032508 here |
| (0, +99) then (0, +98) | 2,929.6875 | (0, +109.249603) | 1.067489 at the sampled peak |

Removing MID from both the required and supplied lists in the second
case formerly allowed a PASS and a 164-piece schedule. An empty interior
inventory can no longer qualify a slender axis. Require both ends and
at least one declared and supplied interior location. This software
check cannot prove the caller found all critical sections. The third
case shows why a fixed midpoint rule would be inadequate.

Match current rows by station, combination, force and signed moments.
A known overload controls even if another station is absent. Partial
success remains HOLD. Stale actions cannot establish a current failure
or qualify a schedule. Preserve STALE on the nested result. Apply no
further local addition to supplied second-order actions.

### Lengths, actual steel and transfer

- Check [IS 456:2000](https://www.cracindia.in/admin/uploads/IS-456.pdf)
  clauses 25, 26, 39.6–39.7, 40 and Annex E alongside
  [IIT Kharagpur Lesson 27](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l27.pdf#page=12).
  Limit this prismatic non-sway model to effective lengths between half
  and all of each unsupported interval. Account for stated full-span
  releases. Retain supplied lengths and HOLD conflicts. The ideal bounds
  do not establish fixity or replace the recommended values.
- With 6 m unsupported, effective X/Y lengths 3,900/6,000 mm give ratios
  9.75/20 and independent minimum eccentricities 25.333/22 mm. For
  first-order (−60, +25) and (−30, −25) kN·m without transverse member
  load, the minor-axis initial 10 plus 30 kN·m gives equivalent bounds
  (−60, ±40), utilization 0.737937. Keep these separate from physical
  stations. An unconfirmed load profile permits only an end screen.
- Use independent strip integration of concrete and displaced steel with
  signed uniaxial capacities, interaction and a separate demand ray.
  At 1,800 kN and zero applied moments, Y minimum demand is 39.6 kN·m.
  The original and shifted layouts give ratios 1.073301 and 1.079560.
  The old station summaries showed zero. At 500 kN and +102.73 kN·m
  about Y, moving the contact partners changes 0.999923 to 1.000134.
  Keep that upper failure even if the lower inventory is incomplete.
- Use the physical grid, including the widest interval and the local
  restraint at each cut. For two 8 mm Fe415 legs at 120 mm the separate
  X/Y limits are 114.353410/147.210664 kN. Check 0.0001 kN either side.
  Simultaneous components remain on HOLD without an applicable method.
  A component exceeding both legs still fails. The B2 trial with a
  211.679149 kN X limit retains HOLD at 125 kN and fails at 250 kN
  without assigning a combined capacity.
- Keep the original D1 cuts of 365/465 mm failed against lower bounds
  375.398/475.398 mm. D2 at 380/480 mm with 52 levels gives 164 pieces,
  169.760 m and 194.593 kg. The S1 lap provides 720 mm against 709.205 mm
  and gives 166 pieces, 174.407 m and 199.410 kg. These are nominal
  schedules requiring qualified review. Withhold them on FAIL, HOLD or
  STALE. Preserve revision and governing station on diagnostic reports.

### Replay and remaining work

The local frozen comparison contains 22 COL04, nine COL07, seven S1,
six signed first-order and 39 targeted controls. There were 24 mismatches,
including seven false passes and five hidden failures. All 83 now agree
(31 PASS, 27 HOLD, 21 FAIL and four rejected inputs). Three of six
additional stack checks changed and all six agree. Use full precision at
decisions. Compare new integrated force and moment targets to 0.00001 kN
and kN·m, utilization and shear to 0.0000001 and 0.0000001 kN respectively.
Allow half the last digit for hand-rounded displays. Replay the checked-in
controls from the repository root.

```bash
./scripts/python_runtime.sh docs/verification/check_library_029_col04_reference.py
./scripts/python_runtime.sh docs/verification/check_library_029_col07_slender_reference.py
./scripts/python_runtime.sh docs/verification/check_library_030_col07_slender_lap_reference.py
./scripts/python_runtime.sh -m pytest Python/tests/integration/test_{slender_rectangular_column_member,column_slender_contact_splice,column_stack}.py -q
```

Keep these controls alongside the [circular cases](#f11-circular-column-results).
Connection acceptance remains separate. G+1 stays on HOLD and D13D remains paused.

## F11 circular column results

Starting at `79757531`, read 20 complete library files and traced the
two public workflows from saved input to status, report and schedule.
The [register](../verification/python-file-review.csv) now records 217 of
465 files read in full. Source `732cfd57` follows the 0.34.0 release.
Recompute saved requests. The changes do not qualify an installed package.

### What changed the decisions

- `load_circular_member`, `load_circular_column_detailing` and the check
  functions now validate copied nested values, including bracing, station
  uniqueness and the two credited ring legs. Bind section artifacts to
  the original input, build, calculation and decision. Altering a bar
  coordinate or reported utilization invalidates the output.
- `check_circular_member` applies the shared column scope. M15 formerly
  passed a section check and raised a bond error in detailing. Both
  return FAIL with no unsupported development value. Above M60 requires
  evidence. Use effective length for the short column interval
  `3 < le/D < 12`, unsupported length for minimum eccentricity. Check
  hinged, fixed–hinged and fixed ends at both limits and 0.01 mm to
  either side in effective length.
- `check_bar_spacing` separates the clear chord between neighbours
  from the outer peripheral interval. `create_column_detailing` allows
  for the ring inside the cover. Six Ø25 bars in a Ø575 member with
  40 mm cover and Ø10 rings have 200 mm clear but 301.069 mm on the
  periphery. They fail. Ø570 gives 298.451 mm on the periphery.
  Count-only restraint remains HOLD. Cancel π/4 when comparing circular
  steel fractions. Four exact 0.8% or 4% boundary cases now pass within
  this profile. Check ±0.001 mm in diameter.
- `check_circular_column_detailing` checks the physical grid, closure cut,
  actions, development, lap geometry and transfer on their own evidence.
  A stale analysis supplies no current strength or shear. A 780 mm lap
  still fails against 797.5 mm when MID, the action source or the current
  cut register is absent. Preserve STALE separately. The two exact end
  cuts of the supported contact lap are the only exemptions from the
  ring grid. A 30 mm interior cut before the first 75 mm ring stays held.
- Apply both declared centre offset bounds to the outermost turns and
  rings. The 75 mm ring offset cannot satisfy a 76 mm minimum. The
  67.5 mm spiral offset cannot satisfy 68 mm. Both previously qualified
  schedules, as did a copied duplicate station. Withhold drawings and
  BBS on FAIL, HOLD or STALE. Section-only projections remain diagnostic.

### Independent circular example

Check [IS 456:2000](https://www.cracindia.in/admin/uploads/IS-456.pdf)
clauses 6, 25, 26, 38–40 and [IIT Kharagpur Lesson 22](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m10l22.pdf).
Treat end offsets, the closure register, shear geometry and the
supported 4% ceiling as explicit profile or project inputs.

The [Ø450 section](../cookbook/python/circular-column-member-check.md)
has M30 concrete, eight Fe500 Ø20 bars at radius 165 mm and a Ø10 ring
or spiral. The clear chord is 106.285533 mm. The periphery interval is
176.714587 mm. Rebuild coordinates from angle, including rotations.
Integrate circular concrete chords analytically and add each signed steel
force net of displaced concrete. At 650 kN, +70 and +40 kN·m the signed
demand ray gives 183.315 kN·m. The interaction contour governs at
0.581179 against 0.439804 on the direct ray. The spiral adds no bending
credit. The largest axial and off-axis moment residuals across 289
comparisons were below 0.0000001 kN and 0.00000001 kN·m respectively.

At 2,800 kN in short axial compression, the tied limit is 2,720.305 kN.
Only a qualifying anchored spiral raises it to 2,856.320 kN. Its volume
ratio is 0.013788 against 0.012470 with strength capped at 415 MPa.
Missing end pitch leaves that demand on HOLD with factor 1.00.
Overlapping turns fail. For diameter D and pitch p, minimise the sum of
the squared chord and squared rise from half to one full turn. A lower
bound alone could reject physically separate turns. An independent
grid and interval search agreed within 0.000000001 mm in 40 additional
comparisons. These numerical limits do not establish site tolerances.

With supplied depth 0.8D and area capped at 0.8Ag, two Ø10 legs at
150 mm give 51.978006 kN from concrete plus 136.112643 kN from steel.
Check ±0.0001 kN around the resistance for both axes and Fe250, Fe415
and Fe500. At −120 kN the specimen passes. A −210 kN component fails
even with an orthogonal action or stale cut register. Two components
within their individual bounds remain HOLD without an interaction
method. No sharing or resultant rule has been assumed.

### Transfer, schedules and replay

For the [CL1 contact pair](../cookbook/python/column-circular-member-detailing.md#one-checked-circular-compression-contact-lap)
check the lower, overlap and upper sections with 8, 9 and 8 physical
bars. Use only eight for each strength check. The upper layout governs
at MID and B with utilization 0.202402. Minimum gross compression is
0.585902 MPa. Unrelated bars clear by 87.576 mm and the declared
closure sector clears by 27.705 mm. The pair overlaps 840 mm against
1.10 × 725 = 797.5 mm. Each straight projection needs 906.25 mm.
Reducing the concrete grade to M20 raises that to 1,132.8125 mm.

| Member case | Independent quantity basis | Pieces | Length (m) | Mass (kg) |
|---|---|---:|---:|---:|
| Tied and single-plane shear, each | Eight 5 m bars, twenty 1,180 mm rings | 28 | 63.600 | 113.196 |
| Spiral | Eight 5 m bars, one Ø360 centreline with 47 turns at 60 mm and three end turns at 15 mm | 9 | 96.623716 | 133.557 |
| Contact lap | Seven 5 m bars, 2,970 and 2,870 mm partners, 26 rings | 35 | 71.520 | 119.633 |

Compare each mark at 7,850 kg/m³, the projected centres, station grids,
revision and input identity. Six example exports matched direct calls.
The 22 COL05, six continuous, eight lap and four shear cases retain
11 PASS, 16 FAIL and 13 HOLD engineering outcomes. One HOLD is STALE
overall. Only four of 18 detailing cases issue schedules.

The local frozen targets (SHA-256 `50b6991ed545a50d4c492a6013692d34f99cc33aa16db37efc97d303bb7353fc`)
also include 111 targeted controls. Before correction 46 disagreed,
including 18 known failures hidden by HOLD. All now agree, including
ten rejected inputs or altered outputs. Keep full precision for decisions.
For the new comparisons use 10⁻⁵ kN or kN·m, 10⁻⁷ utilization and
10⁻⁶ mm or kg. Allow half the last displayed digit for rounded values.
Replay the repository references and regression tests from the root.

```bash
./scripts/python_runtime.sh docs/verification/check_library_029_col05_reference.py
./scripts/python_runtime.sh docs/verification/check_library_029_col07_circular_reference.py
./scripts/python_runtime.sh docs/verification/check_library_030_col07_circular_lap_reference.py
./scripts/python_runtime.sh docs/verification/check_library_030_col07_circular_shear_reference.py
./scripts/python_runtime.sh -m pytest -q Python/tests/integration/test_circular_column_*.py Python/tests/codes/is456/column/test_detailing.py
```

The ordinary model still needs independent project evidence for actual
restraint, closure, load completeness, seismic detailing and construction.
Keep G+1 on HOLD and D13D paused. See the supplied slab results below.

## F11 supplied slab results

Read 33 library files in full from `67ea2a31` and followed both FastAPI
model and router files through serialization. The
[register](../verification/python-file-review.csv) now records 233 of
465 library files read, with 47 of the 106 F11 entries still queued.
Source `bace3f45` follows release 0.34.0. Reload the original request
and recompute. A changed load, reordered layer or substituted calculation
invalidates the earlier result.

### What changes the slab decision

- Use the supplied effective spans. In the continuous example, both input
  orders of 3,000 and 7,500 mm now use 3,000 mm throughout. With 135 mm
  effective depth the service ratio is 22.222. One route formerly used
  55.556 and failed. The two-way panel requires X to be short. Preserve
  the ratio of 2 on the two-way side for this four-edge domain.
- Bind Tables 12 and 13 to the fixed and movable components and support
  inventory. A run of three spans has no interior support other than the
  two next to the ends. With factored loads 7.5 and 2.5 kN/m², B02 gives
  +7.875 and −9.250 kN·m/m and 12.375 kN/m at the end. Bind Tables 26
  and 27 to actual edge pairs, corner restraint and span ratio. External
  values remain caller reviewed. Negative coefficients must agree with
  the continuous axes. A matching topology name alone can hide an axis swap.
- Calculate the concurrent demands before sizing. A 4 × 6 m B04 control
  under 100 kN/m² retains X −120 and +89.6, Y −75.2 and +56 kN·m/m, and
  200 kN/m shear. All four sections exceed the sizing limit. Keep their
  supplied bar checks and omit unavailable required areas. The original
  returned one moment, no shear and a service HOLD even with a reviewed
  failing limit. Select the governing overload by demand divided by
  resistance. In the unequal depth control Y governs despite the larger X
  moment. Preserve signed per-metre values separately from total strip
  demand. At 1,250 mm width, −112.75 kN·m/m gives −140.9375 kN·m.
- Check the steel actually supplied on each face. Reject overlapping
  rows including auxiliary bars. In the synthetic 800 × 1,200 mm M20
  panel, h = 150 mm, d = 125 mm, Ø8 at 275 mm on top and Ø8 at 80 mm
  below, the declared-depth route used the bottom area alone. At
  125 kN/m² the 0.400 N/mm² demand passed against 0.625. It fails
  against 1.30 × 0.28 = 0.364 N/mm². Both depth routes pass at 113.749
  and 113.750 kN/m² and fail at 113.751. The shear screen uses the
  minimum depth and minimum area across active tension rows separately.
  These bounds may come from different cuts. They do not establish the
  actual reaction distribution or steel development at a support.
- Reduce library-owned basic span/depth limits above 10 m. The 11 m
  no-drop flat panel has L/d = 22.917. The limit falls from 23.4 to
  26 × 0.9 × 10/11 = 21.273 and the panel fails even though punching
  passes. Keep externally reviewed aggregate limits intact. Report both
  axes and the failed extension at 1,349 mm against 1,350 mm. Compare
  in mm before rounding.
- Validate copied inputs too. A duplicate row could overwrite a higher
  load. Reject conflicting depth bases and stale coefficient records.
  Retain known failures alongside missing service evidence or incomplete
  load coverage. Both continuous HTTP routes now carry strip width,
  individual cuts, shear demand and check, and reviewed service on overload.

### Independent controls and retained evidence

Freeze targets separately from production using IS 456:2000 clauses 22.5,
23.2.1, 24, 26, 31, 38 and 40, Annex D and the
[worked slab cases](../verification/is456-slab-evidence.md).
Calculate each load contribution separately. Enumerate all physical edge
pairs before looking up coefficients. Compare exact decisions and use
1e−8 absolute tolerance in the reported engineering units for new numerical
controls. Rounded hand examples are explanatory. The 136 controls yielded
41 differences on the starting build and zero on the corrected source.
Several controls exercise the same defect. They include 32 three- and
four-span selections, 16 restrained layouts at each of three ratios and
three free-corner controls.

| Independent replay | Outcome within the stated model |
|---|---|
| S1 originals and signed cuts | 216 requests, 59 PASS and 13 FAIL in each of three families. All four local P1/P3 cuts pass. Across 36 signed cuts retain 12 strain failures and four resistance failures. |
| [FS1](../verification/india-2-flat-family-acceptance-evidence.md) | 63 schedules × five arrangements, 2,520 regions and 52,599 comparisons. Declared depth gives 21 failures, X outside 15, Y outside 18, swapped 15. All 15 original flags persist. Without verified bottom evidence retain 15 FAIL and 48 HOLD. Replayed all 315 HTTP requests. |
| Placement and saved requests | 432 ordinary and 126 mixed flat variants, 2,016 cuts, 25,463 comparisons. JSON reloads and 288 single versus action-set comparisons agree. The separate F05 slab replay matched 920 quantities. |
| [F09 histories](#f09-results) | All 50 P1/P3 histories reproduced. At 4 m final displacement is 19.770 and 18.248 mm against 16 mm. At 3,825 mm the sensitivity gives 15.619 and 14.546 mm against 15.300 mm. Keep the assumed seats and construction timing explicit. |
| SL06 and flat HAND-01 | Two rows and five controls for each of B02 and B04. All 45 independent flat reference quantities matched. |

Use the [signed action checks](../../Python/tests/integration/test_slab_supplied_actions.py),
[strip checks](../../Python/tests/integration/test_slab_supplied_flexure.py)
and [flat checks](../../Python/tests/integration/test_flat_slab_supplied.py).
For the original placement comparison retain absolute tolerances of
1e−10 in strain, 1e−7 mm in neutral axis, 1e−6 N/mm² in stress, 1e−5 N
in force closure and 1e−7 kN·m or kN·m/m in resistance.

```bash
./scripts/python_runtime.sh docs/verification/check_library_030_sl06_reference.py
./scripts/python_runtime.sh -m pytest -q Python/tests/codes/is456/slab Python/tests/integration/test_slab_supplied_*.py Python/tests/integration/test_flat_slab_supplied.py
./scripts/python_runtime.sh -m pytest -q fastapi_app/tests/test_library_core.py
```

These coefficient and strip checks assume the declared supports, spans
and loads. Require project evidence for actual continuity, corner hold-down,
bar clearance, anchorage, reactions and service histories. A span/depth
screen alone cannot establish displacement or cracking. Preserve SL01
placement follow-up. G+1 remains on HOLD. D13D stays paused. See the
braced wall results below.

## F11 braced wall results

Read 13 library files in full from `be42eecf` and both HTTP wall files.
The [register](../verification/python-file-review.csv) now records 237 of
465 library files read. Of 106 F11 entries, 44 still await a first read.
Engineering changes are in `b2eddfb8`, outside the published 0.34.0 build.
Recompute from the request. The [recipe](../cookbook/python/wall-braced-axial.md)
shows the input migration and a failing grid.

### Support and load checks

- Use the IS 456:2000 controlled source through Amendment 6, clauses
  32.2.1–5 and 32.5. Amendment 1 confirms the squared effective height
  in 32.2.5. For each pair of supports use 0.75 of the dimension if both
  restrain rotation, otherwise 1.0. Take the lesser of the floor and
  intersecting-wall contributions. Both lateral support systems must
  exist in this workflow. A mixed restraint gives credit only to its
  own dimension. Reject effective height over 30 thicknesses.
- Flat Python and HTTP used to assume both pairs fixed, all four
  confirmations true and the lower reinforcement ratios. Supply these
  choices explicitly on both routes. Keep the original grouped v1 request.
  Verify the actual bracing in both directions, system resistance,
  diaphragm transfer and connections outside the function. Check
  connections for the static reaction and the 2.5% vertical load minimum.
- Derive transverse eccentricity from the applied loads and bearings.
  For a discontinuous bearing consider the one-third position from the
  span face, for continuous support the centre, and for loads from above
  the concentric contribution. Supply the resultant magnitude. The
  calculation takes at least 0.05t. A resultant on or beyond a face
  cannot be carried by a finite compression zone alone. Reject that
  case within this method even if the arithmetic gives a positive area.
- For [HAND-01](../verification/wall-staircase-reference-replay.md#braced-wall),
  H = 2,250 mm and t = 150 mm give e = 7.5 mm and H²/(2500t) = 13.5 mm.
  Compression thickness is 150 − 1.2 × 7.5 − 2 × 13.5 = 114 mm.
  At M20 the resistance is 684 N/mm or 684 kN/m. The 4 m wall carries
  2,000 kN against 2,736 kN. Without rotational credit H = 3,000 mm,
  resistance drops to 2,232 kN and the 2,500 kN control fails.
  Calculate in decimal units before comparing total kN. The previous
  binary product rejected the exact 2,736 kN boundary. Keep the next
  representable load above capacity failing. There is no axial steel credit.

### WA01 physical reinforcement

Reconstruct the 396 original trials using four thicknesses, three heights,
eleven horizontal pitches and three eccentricities. Make the archived
implicit bracing and deformed-bar assumptions explicit to isolate the
effect of placement. Check the area in each repeating cell against its
own gross area. For Ø10 horizontal bars the missing check was the clear
gap between parallel rows, even when area and maximum pitch passed.
Under the ordinary unbundled grid assumption the minimum vertical gap
here is 15 mm. These are synthetic controls.

| Pitch in mm | Clear gap in mm | Earlier passes now failing |
|---:|---:|---:|
| 8 | −2 | 29 |
| 10 | 0 | 29 |
| 15 | 5 | 29 |
| 20 | 10 | 29 |
| 25 | 15 | 0 |

All 159 historical failures persist. Of 237 historical passes, 121 still
pass and 116 fail. The 29 original overlap flags are included. Seven
additional overlaps already failed another check. Summaries now retain
each failing direction, thickness, aggregate, cover, enclosure and axial
check. Revalidate copied inputs before design and bind the saved calculation
to the request and build. A substituted failing calculation previously
left a positive decision and now reads STALE.

Use 5.3.3, 26.3.2, 26.4 and Table 16 for a nominal screen. Vertical bars
are separated horizontally and horizontal bars vertically. Check two
touching orthogonal layers plus the common cover at each face. For a
100 mm wall with Ø8 and Ø10, 41 mm nominal cover just fits and 41.01 mm
does not. Supply maximum aggregate size with cover. Without both, only
necessary bounds are checked and the two project checks stay unknown.
The section envelope alone cannot clear either bar direction. Above 1%
vertical steel require confirmation that this steel is unnecessary for
compression or fail the enclosure screen. This route does not design ties.

### Reproduce the wall checks

A separate standard-library calculation froze the available and required
concrete area, bar cell areas, clearances and decisions before edits.
All 555 cases matched through direct Python, grouped JSON and HTTP. They
include WA01, HAND-01, 16 support, 18 intake, 50 axial, 38 steel and 36
placement controls. Compare decisions exactly, numeric values to 1e−8
absolute in their stated units and ratios to 1e−12. The separate printed
benchmark uses 1e−6. The local study is `structlib-f11-wall` with frozen
targets SHA-256 `189b42aba768a23956898f3860c3abdfb8c811a8d55add80d9a32e5d1d9be970`.
The repository keeps the full WA01 reconstruction and boundary regressions.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/codes/is456/wall Python/tests/integration/test_wall_publication.py Python/tests/integration/test_family_facade_convergence.py
./scripts/python_runtime.sh -m pytest -q fastapi_app/tests/test_wall.py
```

The independent arithmetic is a software comparison by the same reviewer.
Project restraint, material classification, cover for exposure and fire,
tolerances, vibrator access, anchorage, openings and load combinations
still require evidence. Keep horizontal action, combined flexure, wall
shear, seismic detailing and two grids outside this result. G+1 stays
on HOLD and D13D stays paused. See the stair results below.

## F11 staircase results

The straight-flight review follows `ae3f4861`. Engineering changes are in
`4d0280fd`, outside 0.34.0. Read 22 complete library files along this
route and both staircase HTTP files. The [register](../verification/python-file-review.csv)
now records 244 of 465 files read and 39 of 106 F11 entries still
queued. The [recipe](../cookbook/python/staircase-straight-flight.md)
and [worked checks](../verification/wall-staircase-reference-replay.md#straight-flight-staircase)
cover the input change and the distinction between local and overall status.

### Support and load ownership

- Use IS 456:2000 through Amendment 6, 33.1(c), 33.2 and 33.3. Only
  one simply supported solid longitudinal flight with two collinear,
  co-spanning landings is represented. The outer beam or wall centres
  define the horizontal span. Neither change of slope is a support.
  Flat Python and HTTP silently supplied five favourable assumptions.
  Now give support case, span direction, collinearity, stringer presence
  and cast-in-place solid construction explicitly, as in grouped v1.
  Confirm these for old flat requests before replaying them. The SC02
  archive used the prior defaults, made explicit for numerical comparison.
- Keep the projected loading and separate landing sections. Waist load
  scales with slope, step load uses half the riser height and each
  landing gets its own assigned share of all local service loads once.
  The separate building route requires both seats and full ownership.
  Check full-width kN separately from kN/m and kN·m/m. Sum resultants
  about the opposite support and cut from the right at both junctions,
  end points and interior zero shear. Expose the service pressures and
  force and moment closure. The [IIT Kharagpur example](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m9l20.pdf#page=15)
  compares the 5.10 m strip with 69.755 and 73.099 kN reactions and
  68.049 kN·m/m peak. Missing landing steel and a 22.768 basic ratio
  retain HOLD. No load share or bearing condition carries into G+1.

### Decisions on the supplied bars

- SC1 retains 104 holds and 40 failures without landing schedules.
  With the separate 144 declared schedules, 16 pass the limited checks,
  48 stay held and 80 fail. A 250 mm flight resists 56.629 against
  48.846 kN·m/m. At its 150 mm upper landing, 29.421 falls short of
  42.342. Recheck self-weight as well as strength when changing thickness.
- SC02 varied five bar and cover inputs in 2,880 trials. The previous
  face check could accept inadequate cover, and transverse pitch escaped
  the clear-gap check. Among 2,108 earlier passes, 992 had cover below
  the main diameter, 224 of those also missed the gap, and 252 more
  missed only the gap. Now 864 pass and 2,016 fail. Keep every earlier
  failure. Compute nominal area independently of fit so the 90 overlapping
  schedules return a diagnostic failure over HTTP instead of a server error.
- Two touching rows per section. Derive depth from cover and bar order,
  reject a conflicting depth and use the same centroid for strength,
  shear, spacing and serviceability. The depth-only path assumes outer
  main bars. Moving Ø12 behind Ø8 at 20 mm cover changes d from 224 to
  216 mm. Check both faces and the local gap under 5.3.3, 26.3, 26.4,
  Table 16 and 26.5.2 including Amendment 3. The distribution row uses
  the ordinary main-bar gap conservatively. Omitted aggregate gives only
  necessary geometric checks. Confirm exposure and actual spacing datum.
- Under 38.1 keep the 0.87 fy textbook area separate from the actual
  requirement. Solve the supplied section with the common material law,
  strain and grade limits. The example needs 921.196 versus 921.657 mm²/m
  respectively. A diagnostic 69.451 kN·m/m exceeds 69.437 resistance
  despite clearing the hand estimate. No credit beyond the strain limit.
  Under 40.1–2 check each local shear using that region's bars and depth.
- Under 26.2.1 retain the least usable length at each end. For Ø12
  deformed Fe415 in M20, 564.140625 mm just clears full development.
  Check 26.2.3.3(c) independently at each support. Use local landing
  capacity and end reaction without enhancement. Extra usable length
  beyond the centre needs separate evidence. With 820 mm net length,
  two short synthetic controls still need 117.079 or 114.945 mm beyond
  centre. Missing credit holds and inadequate credit fails. Changed
  main runs require separate transfer evidence.
- Apply 23.2.1 over the entire span with the shallowest known section.
  At 10.8 m and d = 555 mm the actual ratio 19.459 exceeds 18.519.
  Hold if the basic screen fails or landing evidence is missing. A
  known physical failure still governs. Direct deflection, crack width,
  bends, actual paths, joint transfer, axial effects, tolerances and
  project combinations remain separate. No professional approval.

### Reproduce the stair checks

Revalidate nested copies before calculation and bind the summary to
the actual output. An unmodelled point load can no longer vanish from
a copied input. A substituted calculation returns STALE. Recompute from
saved inputs on the chosen build. The local `structlib-f11-stairs`
study froze independent standard-library results before code changes
(targets SHA-256 `d3dce5bba58fb5af29d5ecbcd99bf3110ae827ddc2373c123f98e00dc93b608e`).
It used a right-hand free body and solved force balance analytically
on each material interval. Direct Python, saved JSON and HTTP each
matched 3,334 cases including 166 extra benchmarks and controls.
Each route returned 941 limited passes, 2,187 failures, 176 holds and
30 rejected inputs. The same reviewer derived the comparison.

Require exact decisions. Compare dimensions, actions and stresses to
1e−7 in mm, kN, kN·m, per-metre units and N/mm², areas to 1e−6 mm²/m,
strains and basic ratios to 1e−10 and force imbalance below 1e−5 N/m.
Use 0.03 kN, 0.05 kN·m and 10 mm for the printed example only.
The repository retains both full grids and the hand checker.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/codes/is456/staircase Python/tests/integration/test_stair_sections.py Python/tests/integration/test_staircase_publication.py Python/tests/integration/test_family_facade_convergence.py
./scripts/python_runtime.sh -m pytest -q fastapi_app/tests/test_staircase.py fastapi_app/tests/test_building_gravity.py
```

See the [deep beam results](#f11-deep-beam-results) for the next review.

## F11 deep beam results

The review started on `db2d4225`. The changes in `c9d3e59f` follow the
published 0.34.0 package. The [register](../verification/python-file-review.csv)
records 16 complete library files along this path, eight for the first time.
Both HTTP files were also read in full. The total is now 252 of 465 files,
with 32 of 106 F11 entries still queued. The [worked recipe](../cookbook/python/deep-beam-simply-supported.md)
shows how to update a saved request without changing its action.

### Reconstruct the original decisions

DB01 varied web width (225, 250, 300, 350 mm), diameter (20, 22, 25, 28,
32 mm), count (4 through 14) and maximum bar centre height (30, 35, 40,
45, 50, 55, 60, 75, 100, 250 mm). All other quantities follow
[HAND-01](../verification/india-2-deep-g0-scope-evidence.md#independent-benchmark-contract)
with 1,600 mm net embedment each side and a 200 mm horizontal grid pitch.
The archived `z_mm` is height above the tension face, distinct from the
lever arm. Do not assign bar positions or end projections to these inputs.

| Original inputs | Count | Earlier result | Current result |
|---|---:|---|---|
| Insufficient steel | 40 | FAIL | FAIL |
| Impossible even at zero cover and zero required gap | 61 | PASS | FAIL |
| Additional failures of ordinary aligned packing | 1,551 | PASS | FAIL |
| No impossibility shown by that screen, centres and ends missing | 548 | PASS | HOLD |

The old placement check compared only the highest centre with the band.
It returned PASS on all 2,200 layouts. The original independent witness
checks the disk area and the minimum horizontal separation of consecutive
centres sorted by x. With diameter φ, cover c and maximum centre height h,
the vertical separation cannot exceed h − c − φ/2. With zero clear gap
the required width is at least 2c + φ plus (count − 1) times the square
root of max(0, φ² − (h − c − φ/2)²), if a centre can fit at all. This
reproduced all 61 flags at zero cover and 765 at diameter cover, including
those 61. For DB01-0311, thirteen Ø25 bars in 225 mm with h = 30 mm
need over 239 mm even with no cover or gap.

For an incomplete request count the maximum ordinary aligned slots with
minimum cover and clear gaps, even before reserving the face grids.
Check the whole bar within the tension band. A necessary condition can
establish failure. It cannot establish a pass. Failure takes priority
over a missing drawing and neither state permits the Clause 29 shear flag.

### Support, force and end checks

- Apply IS 456:2000 through Amendment 6, 29.1–29.3.4, 26.2.1,
  26.3.2, 26.4, 26.5.1.1, 36.4.2.1 and the Amendment 3 correction
  to 32.5. Preserve the caller's positive factored moment, external
  bearing and nodal confirmation and simple top-loaded solid member.
  Reject an exact span/depth of two, including the former roundoff pass
  with clear span 2,600 mm, centres 4,000 mm and depth 1,495 mm. Check
  both lever branches and reconcile each centred support with the spans.
- Eighteen synthetic top-load controls used equilibrium at both ends
  and sections cut from either side of the peak. Only the resulting
  moment enters the software. For a separate 1,200 kN force at 0.75 m
  and 100 kN/m over 3 m, reactions are 1,050 and 450 kN. Both cuts
  give 759.375 kN·m at the force.
- HAND-01 gives 900 kN·m / 1.4 m = 642.857143 kN. At Fe500 / 1.15
  this requires 1,478.571429 mm². Retain 1,477.832512 mm² from 0.87 fy
  as a hand comparison. Four Ø22 bars give 1,520.530844 mm², 661.100367 kN
  and 925.540514 kN·m. The rounded method would pass 925.8 kN·m.
  Check steel limits separately using the placed centroid for minimum
  steel or a lower bound if only the highest centre is known.
- For uncoated deformed bars in M30 concrete at full 0.87 fy, bond stress is
  2.4 N/mm². Verify 0.8 × 996.875 = 797.5 mm beyond each inner face
  independently. For 850 mm net length and 25 mm cover, 875 mm to the
  concrete end fits and 874.999 mm fails. Never infer end distance
  from support width. Test both grades, M20–M60, each side and continuity.
- Supply `tie_layout` for a bounded pass. Check every centre, aligned
  rows, cover, aggregate, the side grids, pitch, minimum clear distances
  and usable straight ends. In the separate 2,200 drawing trials use
  cover max(25 mm, φ), 20 mm aggregate, two 200 mm bearings and 1,650 mm
  from each inner face to the end. These long projections are synthetic.
  Fit the widest centred row, then distribute bars in aligned rows up
  to h. Keep every trial. **236 passed and 1,964 failed** that specific
  arrangement. The screen reserves both crossed side layers on each
  reinforced face. It does not rule out special placement methods.
- Preserve omission and explicit null in v1 saved inputs. Revalidate
  copied fields so an unsupported hanging load cannot disappear.
  Replacing a calculation now yields STALE in the summary. Recalculate
  legacy requests. Do not carry forward earlier pass reports.

### Independent replay and limits

The independent 45-digit decimal calculation and geometry checks were
frozen before edits (targets SHA-256
`160e7fab9942232e6452ca0ec09207641ef3b1ef9be02d976c5ef99dea258b68`).
The same reviewer wrote the comparison and implementation. Direct Python,
grouped saved JSON and HTTP each matched 4,576 decisions and their
applicable numerical checks. This includes 176 controls beyond the two
grids. Each route gave 320 bounded passes, 3,676 failures, 549 holds
and 31 rejected inputs. Require exact status, 1e−11 for span/depth
and 1e−7 absolute for unrounded mm, mm², mm²/m, kN, kN·m and N/mm².
Allow 1e−6 for printed arithmetic only.

```bash
./scripts/python_runtime.sh -m pytest -q Python/tests/codes/is456/deep_beam Python/tests/integration/test_deep_beam_publication.py Python/tests/integration/test_family_facade_convergence.py fastapi_app/tests/test_deep_beam.py
```

The external check of statics does not turn this member calculation into
a support, bearing, strut or nodal capacity design. Review the load path,
project exposure, tolerances, construction sequence and any non-straight
anchorage separately. No project approval or release follows. The next
review covers [isolated footings and F1–F2](#f11-isolated-footing-results).

## F11 isolated footing results

**30 December 2026 · Source correction after 0.35.0.** The published
[0.35.0 wheel](https://pypi.org/project/structural-lib-is456/0.35.0/#files)
(SHA-256 `3e513b150a1e1e81b611c19f24c452ddd4393dbb41fa808eb923df8eb8013a6a`)
was installed separately with the installation and tools checked against
[the release inventory](../verification/library-0350-dependencies.json).
At `60e58617` the only Python changes after the tag were in two example
files. Since `e2378554`, F06–F08 had already changed cage fit, bond and
physical shear. Read all 30 contributing library files in the
[register](../verification/python-file-review.csv) and both footing HTTP
files in full at that starting revision. Reviewed the changes in
`8f12cdb4` against it. Total coverage is 254 of 465 library files.
31 of 106 F11 entries still await a first read.

### What the independent checks established

- Preserve the [F1 and F2 fixtures](../verification/india-1c-isolated-footing-workflow-evidence.md).
  Recreated the frozen results for five declarations × twelve path conditions,
  eight pressures × seventeen depths × two bar sets and eight depth searches.
  F1 gave 45 FAIL, six HOLD and nine PASS. The five original declarations
  still give three FAIL and two HOLD. For all 272 F2 rows a missing dowel
  route holds the design. With the corresponding synthetic reviewed route
  and zero nominal movement they pass. All eight searches first qualify at
  585 mm. At 165 kPa the mat uses 38 Ø12 each way. The required-steel
  screen gives 1.096946. The supplied bars give 0.999641 for sizing at
  the common depth. The 529 and 517 mm physical cuts give 0.941230 and
  0.970019, so the B cut governs the final one-way shear check.
  The placement assumption only applies to those tests.
- Across the 544 F2 takeoffs per build, 272 reviewed synthetic paths
  qualified for comparison and 272 missing paths remained unpriced.
  Independently checked concrete volume and scheduled bottom steel at
  4,000 INR/m³ and 80 INR/kg. At 165 kPa and 585 mm, 5.265 m³ and
  195.674 kg give 36,713.94 INR. The 10.760 kg of dowels are reported
  separately. These are test rates and partial material costs.
- Per build, 620 inputs through Python, saved JSON recalculation and the
  HTTP adapter gave 25,805 matching comparisons. The installed lane used
  the released library with the repository HTTP consumer. All 330
  [F06 controls](#f06-results) agreed, including the 34 failed bends,
  34 failed hooks and 34 held straights with no placement allowance.
  The three hand benchmarks matched 30, 30 and 20 quantities at their
  recorded precision.
- New targets generated independently with 48-digit decimal arithmetic
  (SHA-256 `02d86fe2a1daedba05478eb6713af78d938260a7d789fc3f94124022259996fc`)
  included 20 strip and perimeter cases. Integrate uniform net reaction
  outside each column face for moment and beyond each physical cut for
  shear. Sum the strips outside the punching perimeter independently.
  Rotate the rectangle, test a 900 × 300 mm loaded area with shape factor
  5/6 and probe flexure and punching at ±0.001 kN from the limits.
  Both builds matched. Numerical comparisons use 10⁻⁹ relative or absolute
  tolerance. Status, counts and decisions at limits must agree exactly.
  Use the [NPTEL footing examples](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l28.pdf)
  for section conventions. Keep rounded hand values separate from software limits.

### Where the public decision changed

The original cases missed six incorrect passes in 27 new end-to-end
controls. Three become FAIL and three HOLD. Another five controls exposed
a false failure, two selection changes and two incorrect strength labels.
All 27 now match. Nine additional input and receipt controls agree.
Saved requests and HTTP calculations reproduced the extra cases, including
six further probes around the physical punching boundary.

| Decision | Independent control and correction |
|---|---|
| Service plan | Use the supplied gross service load including weight and cover soil. Compare areas on the 50 mm grid in decimal input units. 492 kN on 4 m² equals 123 kPa and passes. At 128 kPa, 414.72 kN needs 1,800 mm and another 0.000001 kN needs 1,850. Preserve a square after column fit. The separate sizing function honours both signs of a 0.0005 kN·m moment. |
| Flexure and shear | Keep the face moments and strain checks on placed bars. For the 2 m pad at 1,200 kN each face moment is 192 kN·m. For the 1,362 kN control the 444 and 432 mm cuts give 0.941426 and 1.000192. Neither row continues another d. The common-depth screen passed. Retain the failed pair, fail calculation and show the governing direction even when the overall design already failed. At 1,361 kN both pass. |
| Punching | Keep the conservative common depth for demand when bounded by the actual layers. Confirm the full interior perimeter still fits at the shallower physical depth. With width 2,000 mm and column width 1,100 mm, d = 900 mm reaches the edge. At overall thickness 964.999 mm the perimeter fits. At 965 mm or above, HOLD for a different perimeter method. |
| Supporting area | For the submitted concentric 1V:2H spread, limit the increase of each side to the least of 4D and the two plan differences. Check every thickness. A 450 mm square on a 3 m pad at D = 585 mm can contain 7,784,100 mm². One more mm² fails. The 8,000,000 mm² case first fits at D = 595 mm on the 5 mm grid. Never increase or replace an approved input. |
| Contact laps | Check the receiving column bars as well as the dowels. With four Ø25 dowels paired one-to-one to four Ø22 Fe415 bars, the receiving bound is 548.988 kN. At 1,300 kN the 250 mm square column leaves 596.875 kN excess, so FAIL. At 1,240 kN it passes. For Ø12 at 361.05 N/mm² and compression bond 2.8 N/mm² the development length is 386.839286 mm rounded for display. Check both sides at the unrounded value and ±0.001 mm. |
| Scope and reporting | Above 1,000 mm thickness the bottom mat cannot establish the 360 mm²/m minimum in each direction at both faces. HOLD for top steel and preserve any known failure. Restrict direct mat checks to supported grades through M40. Revalidate copied actions and paths. Reject mismatched transfer grades for detailing. Report soil pressure, area, both cuts, punching and lap checks. Only a current PASS can qualify for a cost comparison. |

See [IS 456:2000 §§34.4–34.5.2](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=79)
for the transfer and face requirements. The containment test is a geometric
upper bound on the declared basis. Approval of the support geometry, restraint,
same-grade lap distribution, soil, settlement and construction conditions
remain external. A scalar transfer alone cannot establish anchorage.
Recalculate saved requests with the corrected code before reusing any
schedule, quantity or cost. The published 0.35.0 files remain unchanged.

Run from the repository root, including the [boundary tests](../../Python/tests/test_footing_layout_search.py).

```bash
./scripts/python_runtime.sh -m pytest Python/tests/test_footing*.py Python/tests/regression/test_golden_vectors_footing.py Python/tests/integration/test_supplied_footing_workflow.py Python/tests/integration/test_footing_composed_publication.py Python/tests/integration/test_design_summary.py
./scripts/python_runtime.sh -m pytest fastapi_app/tests/test_footing.py fastapi_app/tests/test_library_core.py
```

The [combined footing review](#f11-combined-footing-results) retains F1–F2.
Keep G+1 on HOLD and D13D paused. This review covers concentric isolated
pads. The signed B2 connection and torsional reactions remain separate.

## F11 combined footing results

**Recalculate from the request.** The previously flagged 24 CF1 inputs
already failed the strain check in [0.35.0](../getting-started/releases.md#v0350-published-and-verified).
The source corrections cover equilibrium at decision limits, bearing
geometry, missing reinforcement and copied inputs. The published wheel
is unchanged. This is a synthetic check of two identical square columns
with equal concentric compression, a rigid rectangular footing and
approved uniform soil pressure. G+1 stays on HOLD. D13D stays paused.

Read 16 library files at `8ebe1168` and both HTTP files in full. The
[register](../verification/python-file-review.csv) now covers 257 of
465 library files, with 29 of 106 F11 entries awaiting a first read.
The installed 0.35.0 wheel had SHA-256
`3e513b150a1e1e81b611c19f24c452ddd4393dbb41fa808eb923df8eb8013a6a`.
All 466 installed package files matched. HTTP used the repository router
against each library. Reload each saved input on the selected build.

### Independent CF1 checks

Regenerate the 168 [original inputs](../verification/footing-system-reference-replay.md#cf1)
from four factored loads per column (600, 675, 750, 825 kN), M25 and
M30, Fe500 transverse diameters 12, 16, 20 mm and spacings 50, 55, 60,
65, 75, 100, 125 mm. Keep the 6.0 × 2.6 × 0.55 m drawing, 500 mm square
columns 1.1 m from each end, 50 mm cover, Ø16 at 140 and 175 mm for
top and bottom longitudinal bars respectively. This differs from the
[original 6 m hand case](../verification/india-2-foundation-combined-b-strength-evidence.md#current-interpretation)
with a 700 mm anchorage limit and the separate 7.2 m passing example.

| CF1 drawing | PASS | FAIL | Among the 24 flagged | Eligible for scoped costs |
|---|---:|---:|---|---:|
| Approved periodic steel, d = 450 mm | 140 | 28 | All fail | 0 |
| Finite counts, transverse d = 450 mm | 140 | 28 | All fail | 140 |
| Bottom longitudinal row outside | 144 | 24 | All fail | 144 |
| Bottom transverse row outside | 144 | 24 | All fail | 144 |

- The frozen independent file `expected.json` has SHA-256
  `546fbfb73544e093645a93102237a52dc7fffb3fb285180a1bdabfcb9ae3211c`.
  It uses a right-hand free body at 11 stations and a separate
  strain-compatible solution. Recompute the net structural pressure
  as 2P/15.6 after cancellation. Check −0.4P kN·m at the centre,
  +P × 0.85²/6 kN·m outside and (P/7.8) × 1.05²/2 kN·m/m transversely.
  At both square perimeters use the smaller bottom depth and subtract
  the net pressure within the square of side 500 + d in mm.
- Retain the archived expectations and apply [F08](#f08-results) separately.
  The available 800 mm exterior run is shorter than 2d. Use zero credited
  steel there and the first Table 19 strength of 0.29 N/mm². The inner
  rows continue and 1,000 mm is sufficient transversely in this grid.
  See the [amendment review](../verification/is456-amendment-impact.md)
  for the soil shear plane and the [IIT Kharagpur footing example](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l29.pdf)
  for the calculation sequence.
- Each build matched 94,648 comparisons, 2,016 section equilibria and
  672 HTTP decisions. Check force residuals to 0.00001 N, moments to
  0.0000001 kN·m, depths to 0.0000001 mm and strain to 0.0000000001.
  These are software comparison tolerances. Decide before rounding.
  For M30 Ø20 at 60 mm the counted 450 mm row gives 0.004067 against
  0.004174 required. The 474 and 490 mm alternatives give 0.004450
  and 0.004718. Only these four load cases change with placement.
  The remaining 24 fail even at the most favourable depth.
- Compare 336 automatic layouts to the same explicit rows. Check the
  counted 5,900 and 2,500 mm bar lengths, 7,850 kg/m³ steel density
  and 8.58 m³ concrete. Only 428 of 672 checks allow a material cost.
  This excludes dowels, labour and wastage.
- The separate 2,160 F08 drawings retain 1,087 PASS and 1,073 FAIL.
  Check all 10,800 shear planes including 232 failures on each outer
  side and 228 transverse failures. All 4,320 punching checks pass in
  this grid, so separate failure controls are essential.

### What changed after publication

Freeze 81 additional controls before editing. The local
`structlib-f11-combined-footings` evidence includes both reference
generators, the published and source records and replay instructions.
Seventeen controls exposed differences, including 14 changed decisions.

| Cause | Correction and decisive control |
|---|---|
| Rounding the carrier and left-body reactions separately | Preserve decimal load equilibrium through the cut. At P = 1,566 kN on each 2.7 × 2.4 m half, d = 500 mm and a 600 mm shear strip give 0.29 N/mm² on both sides. Eight asymmetric decisions at equality disappear. Six change the overall outcome. The 421.2 kN service load at a 79 kPa limit also passes. Check ±0.001 kN. |
| Approval could override impossible supporting geometry | Bound the 1V to 2H spread by the nearest edge, width and thickness at each column, sharing the isolated footing rule. Reject excess area even when bearing enhancement is capped. Exercise the 2,200, 2,000 and 2,700 mm square limits and ±1 mm². |
| Three rows treated as complete above 1,000 mm | Preserve HOLD for the missing transverse top row, including alongside a known dowel FAIL. Withhold price. Check 999, 1,000 and 1,001 mm. |
| Typed copies silently discarded unsupported data during serialization | Validate nested inputs before calculation and before accepting a bound result. Added moments, column offsets and unknown bars cause input errors or stale summaries. No price survives. |
| Summary omitted pressure and numerical shear checks | Expose service pressure, four longitudinal cuts, one transverse metre, both punching perimeters and both transfer checks. For d = 500 mm, M25 and a 1 m square inside 6 m² per column, punching demand is 5P/6. Compare both sides of P = 3,000 kN with 2,500 kN resistance. Refuse incomplete or intersecting perimeters. |

The [transfer and reinforcement rules](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=79)
give necessary checks. Containment alone cannot establish an approved
spread, actual restraint, lap fit, soil behaviour or site suitability.
Keep those decisions with the reviewing engineer.

Run the [CF1 controls](../../Python/tests/integration/test_combined_footing_supplied.py)
and [hand replay](../verification/footing-system-reference-replay.md#symmetric-combined-footing)
from the repository root.

```bash
./scripts/python_runtime.sh -m pytest Python/tests/codes/is456/combined_footing Python/tests/integration/test_combined_footing*.py Python/tests/integration/test_supplied_footing_workflow.py Python/tests/integration/test_family_facade_convergence.py
./scripts/python_runtime.sh -m pytest fastapi_app/tests/test_combined_footing.py fastapi_app/tests/test_library_core.py
```

Keep both faces and recheck dependent results when reviewing ST1 and ST2.
Follow the [current sequence](#remaining-work-through-f14).

## F11 shared decision results

**Source after 0.35.0.** The published wheel and `44eaac36` reproduced both
[initial failures](#why-revisit-the-decision-path-now). The question was
whether a caller may use a computed moment as resistance and what actions
that conclusion covers. See the [decision owners](../architecture/unified-architecture-v1.md#shared-flexural-decisions-in-python)
and the [signed row migration](../cookbook/python/signed-beam-section-check.md#preserving-torque-evidence).

**What failed.** Four bottom Ø28 bars in the 300 × 550 mm example gave
394.136313 kN·m at equilibrium. Extreme tensile strain was 0.00264287
against 0.00417391 required. The row already failed, yet callers could
divide the 91.209178 kN·m demand by that moment and report 0.231. Selection
could prefer a passing face and a missing link zone could hide the known
failure. Separately, a default collapsed missing torsion and supplied zero
to the same saved request and fingerprint.

**Correction.** Physical bars and ideal layers now use one strain decision
and one moment comparison. Keep their distinct force solvers. A failed
strain test retains the equilibrium moment, axis, strain, limit and cause
without a usable resistance, moment verdict or ratio. An ordinary overload
retains all three. Beam checks preserve the active face and failing row.
When a failed strain criterion has no ratio, governing selection uses
absolute demand then row ID within those failures. Independent shear,
missing evidence and held interaction survive. The other face can still
be useful. Catalogues, floor review, detailing, HTML and optimisation
consume that distinction. A computed equilibrium alone cannot establish
placement or development.

A simple V1 action with omitted torque keeps the zero assumption for
the scoped M/V check. Typed JSON preserves absence, the input identity
differs from supplied zero and the row labels the basis. Explicit null
remains invalid. Layered inputs still require torque. Nonzero torque
leaves this method's interaction open. Recover evidence from the original
analysis for old exports that may have filled in zero.

**Independent comparison.** Freeze geometry, signed actions, expected
outcomes and independent numerical targets before editing. For rectangular
sections, solve axial equilibrium with a separate Brent root, interpolated
steel stresses, displaced concrete and the 0.36/0.42 concrete block.
Check force within 0.00001 N and moments about both faces within
0.00000001 kN·m. Check the extreme bar against IS 456:2000 38.1(f)
([IIT Kharagpur, Lesson 8](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m4l8.pdf#page=11)).
Compare unrounded values. The common rules allow relative numerical
equality of 3 × 10⁻¹² in strain and 10⁻¹² in moment. These tolerances
cover numerical convergence only. Both calculations share the specified
material model. This is independent arithmetic on synthetic inputs.

| Evidence | Result |
|---|---|
| Paired beam and slab cuts | 8 steel arrangements × 2 signs × 3 demand levels gave 48 matched decisions. Six area probes straddled and met the limiting strain for Fe415 and Fe500. |
| Multilayer square section | Five signed trials and a mixed combination set kept the failed top face (524.192889 kN·m diagnostic), valid bottom resistance (307.561347 kN·m), 600 kN·m overload and concurrent interaction hold distinct. |
| F04 and supplied beam | All 1,980 sizing proposals reproduced, including 15 area rejections. Maximum moment difference 3.25 × 10⁻¹⁰ kN·m or less. All 1,320 comparisons on 24 beam trials, 48 HTML reports and 19 controls matched. |
| CF1 | 168 cases × 4 representations gave 672 matching Python and 672 HTTP replays, including all 24 placed failures in each layer order. The 81 limit probes and 2,160 shear trials retained their decisions. |
| Catalogue and search | 162 independently checked face moments across 81 layouts. All 24 inadmissible faces now govern their rejected layout. Same 43 eligible layouts and selection. Three 100-option searches retained 23, 30 and 75 eligible candidates. All 300 moments matched. Sixteen rejected trials lost unusable ratios, with rankings and fronts unchanged. |
| Saved inputs | 13 families and 338 additional cases across the wheel and source in each direction. Same 95 PASS, 106 FAIL, 111 HOLD, 27 STALE, 7 unevaluated and 5 rejections. Source preserved explicit zeros in 46 older representations. All 1,038 missing or foreign build checks blocked reuse. |

Reproduce the decisive comparisons from the repository root with
`./scripts/python_runtime.sh -m pytest Python/tests/integration/test_f11_shared_decisions.py Python/tests/integration/test_signed_beam_section_check.py Python/tests/integration/test_beam_section_catalogue.py`.
The wider archived replays above are separate studies. Existing column,
stair and footing controls guard their own decisions. The bar and layer
comparison does not validate column interaction or connected design.
Python, the affected HTTP and WebSocket responses and maintained clients
are in scope. Other runtimes and a new package release remain separate.

**Follow-through.** See [ST1 and ST2](#f11-strap-footing-results). Keep the
independent failure when a different check is open. D13D stays paused.
G+1 remains on HOLD.

## F11 strap footing results

**ST1 and ST2 together.** The published 0.35.0 wheel and `963fdfd1`
agreed on the starting outcomes. Read 25 library files in full at that
revision (9,573 lines, 213 definitions), the HTTP model and route, the
signed and transport examples and the focused tests. Follow the
[register](../verification/python-file-review.csv) for exact paths.
The [replay guide](../verification/footing-system-reference-replay.md#reading-a-strap-result-after-0350)
records the method, examples and changes to result interpretation.

### From loads to the actual rows

- **Keep the free body.** In `analyze_property_line_strap_footing` retain
  the two rigid rectangular pads, equal net pressure, gross service bearing
  with the approved carrier and a clear strap isolated from the soil.
  Use one concurrent vertical load pattern. Column moments, lateral
  actions and contact under the strap are outside it. Independently solve
  pressure from total load and area and check both reactions by moments.
  Cut from the right, substitute the zero-shear point, solve the signed
  quadratic for reversals and verify against left cuts at both load levels.
  Preserve the single-sign cases and a zero tangent at the boundary.
- **Resolve placement once.** `resolve_placement` uses D − y above and y
  below, measured from the top. Without coordinates retain only the approved
  common-depth calculation and necessary fit bounds. Check the minimum
  space for all rows together. For a required web the side rows and two
  end intervals must cover at least 2d − D. At D = 950, d = 850, four
  rows at 40 mm and two 300 mm end intervals cover at most 720 of 750 mm.
  At 50 mm the bound is met. Exact positioning still requires a drawing.
- **Use one section rule.** `_check_flexure` now calls
  `check_supplied_layer` for each row with its own signed demand. The
  former private capacity function assumed 0.87 fy even outside the
  admissible strain range. Size from the same concrete block using fy/1.15.
  Check actual force equilibrium and strain before assigning resistance.
  Keep the equilibrium value for diagnosis after a strain or placement
  failure. Preserve numerical overload ratios where resistance is valid.
  Give no bending credit to opposite or side bars. Continue to check
  minimum steel on the inactive face, horizontal fit and both ends.
- **Retain the other decisions.** Use the local tension row on each
  side of a reversal for `_check_shear`. Retain the Table 19 interpolation,
  Table 20 ceiling, 415 N/mm² link cap and depth-dependent spacing.
  Keep numerical shear diagnostics separate from a usable layout.
  Check the declared straight development against both the required length
  and the covered pad length. A 25 mm bar at M30/Fe500 needs 1132.8125 mm.
  With 50 mm cover a pad 1182.8 mm long is too short.
- **Report the same decision.** The absolute peak previously determined
  the summary even when the smaller load failed. Keep the peak separately.
  Prioritise a failed row and then compare usable moment ratios. Preserve
  signed demand, depth, strain, spacing, end checks and regional shear.
  Revalidate copied groups before conversion and bind the result to the
  request, build, calculation and decision. An undeclared horizontal action
  on a copied request is rejected. Substituting a failed calculation into a
  passing result makes the artifact stale. Recalculate saved inputs.

### Independent controls and outcomes

Freeze the original load and geometry data separately from alternative
drawings. The independent solver used bracketed force equilibrium,
piecewise steel interpolation, moments about both edges and a second
bracketed solve for sizing. Use 1e−6 absolute tolerance in the displayed
engineering units, 1e−10 in strain, 1e−5 N for force closure and exact
decisions. The retained family benchmark also uses Decimal bisection.
Hand rounding is a comparison only.

| Cases | Evidence in the supported model |
|---|---|
| ST1 · 264 schedules at each of two depth bases | Six spans, eleven exterior positions and two through five Ø16 bottom bars. 109 declared and 124 drawn passes. Peak and controlling faces differed in 52 cases per basis. At 9 m the demands are −198.160714 and +175.991983 kN·m. Four drawn bars give 172.440311 below. Five give 211.304862. Keep the all-bar comparison separate. |
| ST2 · 19 heights at each of three depth bases | Six passes with entered d = 850 mm, thirteen with the derived top bound and thirteen on separate positioned drawings. D = 875 mm permits at most 802.5 mm above. The drawn row resists 900.095 against 916.6875 kN·m even after correcting the declared depth. |
| 28 additional controls | Six strain and moment false passes, two overclaimed straight runs and one impossible web interval were accepted before the fix. At D = 890 mm, y = 74.5 mm passes and 74.7 mm fails. Check Fe415 and Fe500 at both sides of the strain limit and exactly on it. Preserve the lower regional shear failure and its revised link schedule. |
| 613 evaluations | All original and revised outcomes matched after correction, including 337 failures. Compare the direct check, family design, saved request, summary and HTTP payload. The independent arithmetic shares the stated assumptions. It provides no project approval. |

**Pad boundary.** The strap workflow requires external pad and transfer
evidence. A separate synthetic check assumed M30 pads, effective depth
600 mm, 500 mm square columns and no unbalanced column moments. Across
66 distinct ST1 geometries, 120 closed internal perimeters fit. In 12
exterior cases the perimeter reaches or crosses an edge. Do not apply the
internal formula there. With the [internal d/2 perimeter](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l28.pdf#page=21)
at the 9 m example, subtract 150 × 1.1² kN of upward reaction. The two
nominal stresses are 0.224675 and 0.361688 N/mm². No pad depth, punching
pass, bar path, soil condition or connection design is inferred for
another request. Deflection, cracking and construction approval remain
outside the strap result.

Reproduce the grid and decisive boundaries from the checkout with
`./scripts/python_runtime.sh -m pytest Python/tests/codes/is456/strap_footing Python/tests/integration/test_strap_regions.py Python/tests/integration/test_strap_footing_publication.py Python/tests/integration/test_family_engineering_reference.py fastapi_app/tests/test_strap_footing.py`.

## F11 slab placement results

**SL01.** On both 0.35.0 and `156b8738`, checking maximum pitch and
rejecting overlap still allowed 90 of 180 synthetic layouts to pass with
insufficient clearance. A separate P8 implementation and flat, continuous
and panel consumers needed the same decision. The detailing owner now
compares clear spacing, available cover and the projected gap between
opposite parallel rows. Consumers retain dimensions and failures alongside
held corner coverage, development or service evidence. Keep the local
flexural response separate. It cannot certify a layout.

**Reproduce.** Freeze the [B01 and B03 ledger](../verification/is456-slab-evidence.md#accepted-benchmark-ledger)
and original SL01 inputs first. Use M20, Fe415 and a 1 m strip. At
10 kN/m² the simply supported 3 m strip gives 11.25 kN·m/m and
15 kN/m. Solving the concrete resultant and lever arm by decimal
bisection gives 260.726630425 mm²/m for sizing at d = 125 mm.
The actual Ø10 at 250 mm gives 314.159265359 mm²/m and 13.421563690
kN·m/m using fy/1.15. B03 uses the separately reviewed 0.08 and 0.06
coefficients on the 4 m short span, giving 12.8 and 9.6 kN·m/m.
Compare moments within 1e-12 kN·m/m and sizing within 1e-7 mm²/m.
Classify before display rounding.

For the 150 mm B01 slab use d of 125, 130, 135, 136, 140 or 144 mm.
Cross Ø8, Ø10 or Ø12 distribution bars with pitches of 6, 8, 10, 15,
20, 25, 35, 150, 250 or 300 mm. Reject the 36 overlaps. Of 144 valid
inputs, 96 fail and 48 pass the bounded checks. The previous six area
failures remain. Main cover is 150 − d − 5 mm. Compare pitch less diameter
against diameter for separate rows. Use both face centroids for a placed
pair. Two 20 mm covers and four Ø8 layers in 80 mm leave only 8 mm
between parallel inner rows against 15 mm. Orthogonal crossings can touch.
The top reversal control changes the parallel gap from 91 to 79 mm
without moving the bottom steel. Test either side of each boundary.

**Scope.** Use the ordinary separate-bar assumptions of
[IS 456:2000, 26.3.2 and 26.4.1](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=58).
Applying the diameter floor also to secondary bars is a conservative
library screen. No relaxation for groups or special compaction. The
periodic models do not supply aggregate size, edge offsets, exposure,
fire or installation tolerance evidence. Check these separately. A
declared reference depth does not locate an orthogonal row. No full
cage, slab or project approval follows.

**Controls.** Run
`./scripts/python_runtime.sh -m pytest Python/tests/integration/test_slab_supplied_flexure.py Python/tests/integration/test_slab_supplied_actions.py Python/tests/integration/test_flat_slab_supplied.py fastapi_app/tests/test_flat_slab.py`.
Replay S1 (216 plus four local strips and 36 signed cuts), FS1
(63 × five arrangements, 2,520 regions including the 15 flags in
each arrangement), 432 ordinary and 126 mixed flat variants, 288
action comparisons, 920 F05 comparisons and the 136 prior F11 controls.
These overlap. Compare the original inputs, saved requests and HTTP
output. Recalculate on upgrade. Current source has changed since 0.35.0.

**Follow-up.** The member review below retains these controls.

## F11 member decision results

**Scope.** The two closing batches start at `156b8738` for SL01 and
`868adde9` for member entry points. The second review covered the last
22 F11 files, the job runner from F14 and nine rereads, 25,015 lines at
that base. The [register](../verification/python-file-review.csv) records
the inspected revisions. Keep one code owner for the calculation and
one checked result through selection, summaries and affected consumers.

### Where the answer changed

1. **Which case governs?** The original report failed overall yet named
   a passing 190 kN·m, 20 kN sizing case at 0.942464. It compared web
   stress alone with the web limit, hiding the failed link selection in
   the 40 kN·m, 200 kN row. Rank actual failures first. When there is no
   feasible pitch, include the required steel rate and geometric limit at
   the closest supported pitch. This is a lower bound on the shortfall.
   The scalar sizing report does not establish installed capacity.
2. **What was actually checked?** A multi-case row could lose an override
   for link area or steel percentage. A batch could drop 90 kN·m torsion
   or a lower transverse grade. Keep a common section in the report and
   reject unused row properties, invalid magnitudes and unsupported batch
   actions. Use a separate supported design with the actual properties.
   Preserve zero, required checks, service defaults and named cases.
3. **Whose evidence is it?** A single signed audit row could use a zero
   face for nonzero moment, or calculate a different service limit. Bind
   the row to the station, face and typed service evidence and share the
   full audit's result projection. At 0.168449 mm calculated crack width
   the fixture passes its 0.2 mm limit and fails 0.1 mm. Conflicting
   evidence blocks evaluation. A 2,000 kN·m overload without a valid
   derived shear ratio retains the flexure failure and an unavailable
   ratio. An unrelated numerical error still stops calculation.
4. **Is it the original decision?** An unchanged request could carry a
   different calculation, edited physical checks or a schedule altered to
   971 bars. Validate copied inputs before projection. Bind the checked
   calculation and decision to request, workflow and build. Rebind only
   after a verified producer operation, including station and bar edits.
   A stale result loses eligibility. Restore and drafting from saved
   beams also replay loads, calculation identity, checks and review status.
   An explicit review rejection stops reuse while preserving the recorded
   engineering finding. An integrity comparison is not proof of authorship
   or qualified approval.

### Independent limits and regression evidence

Freeze a 300 × 500 mm rectangle with d = 450 mm, M25, Fe500, 0.5%
tension steel. From [IS 456:2000 Tables 19 and 20 and Cl 40.4](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=86)
use 0.49 and 3.1 N/mm² for this case. Concrete supplies 66.15 kN
and the web limit is 418.5 kN. For two vertical legs use area πφ²/2
and add 0.87 min(fy, 415) Asv d / (1000 s) kN up to that web limit.
The catalogue starts at 75 mm. Ø6 links at that pitch give 188.651379 kN
total. For 200 kN the required pitch is at most 68.641042 mm. The link
rate ratio is 1.0926407614 against a web ratio of 0.4778972521.
Use unrounded decimal targets, then compare both sides and equality
at ±0.00001 kN for three diameters (6, 8, 10 mm) and three grades
(250, 415, 500 N/mm²). All 27 decisions agree. Reverse the rows and
check Python, persisted JSON, CSV and the HTTP governor.

| Route | Evidence at the F11 exit | Remaining limit |
|---|---|---|
| Scalar and supplied | [48 paired signed slab and beam checks](#f11-shared-decision-results), [SL01](#f11-slab-placement-results) and the placement studies above | Local resistance, strain, cover, fit and service coverage are distinct. Further interfaces require the same actual bars. |
| Supplied and composed beams | [24 trials](#f11-supplied-beam-results), 1,320 comparisons, 48 reports and 19 controls. Seven pass strength and immediate service, 13 pass strength alone and four fail both. The unchanged generated case gives nine schedule items, 46 bars and 146.29 kg. | No inference of full service history or connection adequacy. Fixed-action edits require a new checked schedule. Stiffness-dependent edits require new actions. |
| Column consumers | Six signed interaction slices and eight service sections retain their reference decisions, including one elastic range HOLD. All 14 altered calculations lost eligibility and report access. | Section equilibrium cannot establish whole-member or detailing acceptance. |
| Selection | 43 of 81 layouts retained. Three 100-option studies retain 23, 30 and 75. Withhold invalid resistance for 24 layout faces and 16 search options. | Count only the declared alternatives. F13 still owns connected eligibility, prices and optimisation. |
| Saved inputs | Replayed 13 family examples and 338 controls both ways against 0.35.0. The old reader matched 351. The source reader matched 305 directly and retained 46 older explicit zero torsions. Both include five expected refusals. | Recalculate on the receiving build. Recover the analysis where a historic export may have inserted a zero. Never infer a missing action from one. |

**Reproduce from the repository root.** Use the [saved input protocol](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)
and the linked studies for their full matrices. For the decision controls run

```sh
./scripts/python_runtime.sh -m pytest -q \
  Python/tests/integration/test_f11_member_decisions.py \
  Python/tests/integration/test_f11_shared_decisions.py \
  Python/tests/integration/test_canonical_beam_facade.py \
  Python/tests/integration/test_beam_continuous_detailing.py \
  Python/tests/integration/test_beam_serviceability.py \
  Python/tests/integration/test_column_interaction_slice.py \
  Python/tests/integration/test_column_service_section.py \
  Python/tests/integration/test_family_engineering_reference.py \
  Python/tests/integration/test_design_summary.py \
  fastapi_app/tests/test_design_compliance.py
```

**Exit to F12.** Keep existing public entry points. Share input integrity,
failure precedence and reuse checks. Keep continuous station physics,
column equilibrium, slab strip rules and footing regions specialised.
The signed compatibility row relies on the caller's axis convention and
context. Full demand coverage requires the complete audit. Start
[F12](#f12-one-consistent-model-across-members) with one load and one bar
on a common revision. D13D stays paused and G+1 stays on HOLD.

## F12 load transfer results

Read 19 library files at `adb87233`, including 15 first reads. The
plane solver uses upward-positive loads and sagging-positive diagrams.
It cannot supply the spatial frame. Both supplied-frame paths now use
one cut transformation for P, V2, V3, T, M2 and M3. Member end actions
are joint on member. Both beam directions use local 2 up, local 3
along 1 cross 2 and negative M3 in sagging. Integrate only the applied
load between the end and the station. Keep each case, step and side.

**Independent evidence.** The [D03](../verification/g1-d03/solvers.py)
and [D13](../verification/g1-d13/solvers.py) models reproduced 3,348
components per revision. OpenSees and PyNite agreed within 6.5e-13 kN
or kNm. Their common assumptions include gross elastic stiffness,
fixed bases, rigid centreline joints and no diaphragm. The
[opposite-end calculation](../verification/check_g1_d13_reference.py)
compares 9,790 values and 14 negative controls with absolute 1e-7 plus
relative 1e-9 in the stated units. IDs, signs and dispositions have
separate checks.

- L1-P-A1 at U0 gives 8 × 1.5 × 4 × 5 = 240 kN. Each X edge takes
  120 kN and the Y edges take zero strip load. Each L1-X-2 span has
  two strips plus net beam weight, giving 52.5 kN/m. At R2 L1-B2 the
  two X and two Y beams contribute 274.370575 and 15.249437 kN.
  With 248.744661 kN above and 27 kN nodal weight, the lower column
  takes 565.364673 kN. Uniform column weight instead changes the
  end difference. Never add both.
- To isolate one panel, apply an extra 1 kPa to L1-P-A1. Compare an
  isolated solve with the difference of two complete solves. The
  [558 frozen changes](../verification/g1-d13/panel-increment.json)
  agree within 5.1e-12 including rounding. At service, AB gains
  2 kN/m and BC gains none, yet BC's B2 vertical end changes by
  0.212669 kN. The F-B2 reaction increases by 5.110667 kN of the
  total 20 kN. Exercise all six selectors, both B2 faces and both
  column ends. Reject the old analysis paired with new loading.
- Both 0.35.0 and the starting source reconciled a duplicated panel
  with each copy at half pressure, a wrong floor and a repeated roof
  node. Guard the physical edges, elevations and destination identities
  separately from equilibrium and export hashes.
- In the separate one-storey Gravity V1 example, deleting B1 dead-load
  transfers from a saved ledger retained a balanced flag and 115.5 kN
  column action while reducing the service moment from 271.875 to
  75 kNm. Copied inputs now revalidate. Action generation compares
  the complete transfer. The book checks current actions, destinations,
  applicable components and their aggregate. A stale summary cannot
  issue a current pass. This model uses gross rectangular member
  weights and does not establish an as-built volume.

Run both optional solver scripts above with the D03 dependencies.
Ordinary tests use the frozen increment without solver dependencies.
Run `./scripts/python_runtime.sh -m pytest Python/tests/integration/test_building_loads.py Python/tests/integration/test_slab_beam_line.py Python/tests/unit/test_gravity_workflow_v1.py`.
These are software and statics checks on supplied synthetic cases.
External load completeness, strength, restraints and whole-building
acceptance remain open. G+1 stays on HOLD. D13D remains paused.

## F12 joint continuity results

**Source exit.** All 48 files initially routed to F12 have full reads.
This second batch covered 31 files at `7c41a733`, including the last
16 F12 first reads and one F13 consumer. The
[load transfer](#f12-load-transfer-results) and both joint reviews
now share the same signed frame cuts. The joint calculation may retain
a balanced demand and a failed trial together. G+1 stays on HOLD.
D13D remains paused. This work makes no foundation design decision.

### From a section cut to the node

Use [D03 R1](../verification/g1-d03/actions.json) and
[D13 R2](../verification/g1-d13/actions.json) separately. The original
export is joint on member, global XYZ at the node. Reverse all six
components for the free body of the joint. Apply gravity and any
lateral action at that node exactly once. For a beam face, first undo
the local axes and section side. Translate forces and moments to the
node, including the signed first moment of just the load between face
and node. See the [moment transfer rule](https://engineeringstatics.org/statically-equivalent-systems.html).
At a column end use the upper-piece convention. A missing or inconsistent
cut blocks the result. The original frame residual has the opposite
sense to the new joint residual.

- For S0, S±, U0 and U±, start independently at the incident node.
  Apply the short piece's load and resolve at the face. At L1-B2,
  [5000, 4000, 3200] mm, the two revisions give 72 incident ends
  or 432 components. The largest absolute cut or recovered end
  difference was below 3.1e-10 kN or kNm. At the node and after
  translation to the building origin, all 144 balance components
  differed from zero by less than 1.1e-9. Use an absolute 1e-7
  comparison on these rounded source rows. Keep concurrent rows
  separate from the envelope and the zero-axial sensitivity.
- R2 U0 at the AB j end has Fz = 137.402399 kN and My =
  118.818905 kNm on the element. The 225 mm piece carries 11.8125 kN.
  V2 at the face is −125.589899 kN and M3 is +89.232271 kNm.
  The applied column weight is 27 kN downward. The torque release
  [sensitivity](../verification/check_g1_d13c_torsion.py) redistributes
  actions in all six cases. It does not justify discarding small torque.
- The stair patch on L1-X-1-AB starts at 1,900 and ends at 3,100 mm.
  Standalone and connected beam reviews now check both discontinuities
  like the frame review. That two-span trial gains 12 rows across the
  six cases. U0 V2 is +61.072877 and −69.982464 kN respectively.
  L1-X-2 still has 36 beam rows per revision.

### One reinforcement arrangement

Published 0.35.0 and the starting source accepted a reissued joint with
36 kN instead of 18 kN unfactored weight or a Y face moved 100 mm.
They checked identities without reconciling every declared interface.
Now both joint consumers use the frame's physical offsets. The six-end
trial also binds the load, selected stack, sides and schedule to that frame.
Damaging any face component or station blocks the trace even when the
original nodal equations balance.

- Trace 12 X, eight Y and eight vertical paths. X1-2 maps by position
  and diameter to top-2 in both spans. Its centre is 34 mm left of
  the centreline and 50 mm below the top. Its nominal length is
  11,975.947 mm including each bend once. L1 maps to left-1 and
  measures 10,370 mm. Follow each mark to the same section stress
  index, both support checks and the B2 clearance evidence.
- In the conservative full-stress trial, the 16 mm bar needs
  776.785714 mm at each exterior end. Straight portions give
  92 + 700 − 10 = 782 mm without arc credit. A 694 mm tail fails
  and 695 mm passes that check. The 8 mm side bar has 400 mm against
  388.392857 mm. The 494.759444 kN reaction per main row uses the
  synthetic 500 kN restraint. Missing restraint stays unresolved.
- The Y tie restrains C7 and C2. At 64 and 430 mm the 24 mm offset
  puts the hooks at 88 and 454 mm. Each diagonal tail reaches
  |X| = 34 mm at |Y| = 178.627 mm, within the actual Y bars at
  depths 90 and 460 mm. Subtracting the 12 mm combined radii gives
  −10 and −6 mm for either hand. A 2 mm straight-leg gap cannot
  clear these bends. All 12 connected alternatives fail, including
  both reopened trials. No alternative qualifies.
- A single-diameter assumption, literal tie names and unconditional
  cutting calculations previously erased unrelated results. Mixed
  crossing diameters and renamed ties now follow the actual geometry.
  A missing schedule leaves continuity open. A confirmed termination
  disproves it even with the opposite schedule absent. A short C2
  return remains a failure in either case. A missing exterior fixture
  or link detail leaves its own check open and preserves the B2
  collision. No combined cut length is supplied for a missing end,
  broken path or impossible bend.

### Reproduction and limits

Run `./scripts/python_runtime.sh -m pytest Python/tests/integration/test_{building_loads,concurrent_beams,interior_joint,connected_beams,connected_joints,seismic_beam_decisions}.py`.
The D13C comparator still checks 2,526 numerical values. Replay of the
archived BM01, JT01 and RP01 sweeps against independent decimal area
and pitch targets retained 50 of 180 beam schedule estimates, 89 of
270 joint passes and 36 of 36 report warnings. Retain the 96/97 mm
boundary, Ø6 rejection and 560 × 900 mm face failure. The
[repository controls](#earlier-work-and-outstanding-evidence)
cover representative cases. The complete sweeps remain external.

These are independent calculations on synthetic assumptions. A
verified collision rejects this arrangement. Absence of a collision
in a subset of paths cannot establish constructibility. Seismic
applicability, complete action coverage, combined resistance, physical
restraint, closure, placement and assembly remain open. Carry failed
and missing evidence into [F13](#f13-verification-before-selection).

## F13 candidate results

At `6ba48f2e` read 14 source files including eight first reads. Freeze the
0.34.0 trial inputs separately from the proposals generated by current
sizing. Never resolve a saved trial by its numeric index alone.

**Supplied pairs.** The reference uses IS 456:2000 Cl 38.1, Fig 23,
Annex G and Cl 26.5.1. For two developed layers solve axial equilibrium
by Brent interpolation in mm and N. Subtract displaced concrete at the
opposite row's signed strain. Sum moments about the compression face.
Use the smaller of the tabulated and strain-based axis bounds. Check the
minimum and each face maximum independently. See the
[IIT Kharagpur comparison](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m4l8.pdf).
Compare axis and moment within 1e-6 mm and 1e-6 kN·m. Keep the 0.36/0.42
block distinct from direct integration.

- Five sections, M20/25/30/40, Fe250/415/500, five demand levels,
  two to six Ø12/16/20/25 tension bars and two or three Ø12/16/20 opposite
  give 26,640 pairs after width screening. Each demand uses the original
  reference depth D − 50. Recheck with the actual axes 40 + Ø/2 from each
  face. Use 10 kN shear, two Ø8 Fe415 legs at 150 mm and intentionally
  wide supports to isolate flexure.
- **4,585 eligible, 22,055 rejected.** Before correction the section solver
  agreed, yet the supplied workflow rejected 276 of those 4,585. These
  include all 270 lost to the original sizing cutoff. Six additional
  exclusions followed revised sizing. In the 230 × 400 M20 Fe415 case,
  4Ø16 with 2Ø20 opposite provides 804.248 mm² against a sizing proposal
  of 873.760 mm². Resistance is 89.834139 kN·m at x = 79.558026 mm against
  89.403810 kN·m. Raising demand 0.0001 kN·m above resistance fails.
- Use a sizing comparison for information and retain explicit external
  steel demands. The alternative must pass physical equilibrium, strain,
  area limits, spacing, anchorage and shear. Preserve the distinction
  between a failure and an unresolved check. Full-span continuity below
  the seed must carry the entire checked row. The experimental upper
  bounds excluded 21,894 with zero losses here. They remain outside the
  production search.
- A separate 5,184-case exhaustive bar-count comparison found 1,737
  incorrect feasibility, layout or spacing outcomes. Check available
  diameters even at zero demand and require two or more bars in every
  declared row. Within each diameter and layer count, increasing count
  cannot improve area, count or the fullest row's pitch. Balance the
  rows and verify that smallest admissible count. Keep unrounded area.

**Preliminary single-row searches.** Independently generate the complete
width, depth and grade grid. Check actual row equilibrium, spacing,
Table 19 shear, admissible pitch, bar mass and price. Repeatedly remove
the nondominated set to check every rank. Objectives here minimise cost
and longitudinal weight. The grid tries one minimum-area row per admitted
section and grade. It cannot prove an optimum over all layouts.

| Span, M and V in m, kN·m and kN | First 100 retained | Complete proposed rows retained | Front IDs in first 100 at 72 INR/kg | Cheapest at 72 → 120 INR/kg |
|---|---:|---:|---|---|
| 6, 200, 120 | 23 | 155 of 269 | 9, 56 | 9 → 9 |
| 5, 155, 90 | 30 | 115 of 199 | 2, 65 | 2 → 2 |
| 5, 70, 90 | 75 | 277 of 312 | 1, 3, 15, 20, 31, 53 | 1 → 3 |

Twenty-five of 300 proposal positions changed since 0.34.0. Reopen all
22 original supplied requests with their own coordinates and revisions.
The separate two-face calculation and straight-span takeoff reproduced
969 comparisons including link cuts, scheduled mass, 12 m stock, kerf,
offcuts and three prices at currency precision. Eleven passed strength
and immediate service at 0.30 mm. Eleven failed spacing with service held.
Long-term evidence and connections remain open for all 22. Neither of
the equal-price trials 61 and 63 in the third study qualifies.

**Project search.** The [recorded example](../library/reference/wp08-beam-optimization.md#bind-supplemental-evidence-to-an-exact-candidate)
previously ranked a schedule after checking only the station zone.
With Fe250 and two Ø8 legs in a 300 mm web the Cl 26.5.1.6 spacing limit is
0.87 × 250 × 32π / (0.4 × 300) = 182.212 mm.
Both archived options fail at 200 mm. A newly checked 150 mm control
has 41 rather than 36 links. Preserve old method and borrowed evidence
as unresolved. The project route screens minimum link rules across zones.
Demand checks remain local to the signed row. This is no connected design
or fabrication approval. F12 connection failures and G+1 HOLD remain.
D13D stays paused.

Reproduce the maintained controls with
`./scripts/python_runtime.sh -m pytest Python/tests/unit/test_beam_candidate_search.py Python/tests/unit/test_beam_candidate_evaluator.py Python/tests/unit/test_beam_supplied_check_v2.py Python/tests/integration/test_rebar_optimizer.py Python/tests/test_multi_objective_optimizer.py`.

## F13 optimisation results

The second source review starts at `0386cb74`. It covers the remaining
20 F13 files, three additional first reads and 13 rereads. Read the
[candidate comparisons](#f13-candidate-results) with these results.
The research companions, generative and sustainability experiments supply
no verified candidate decisions. No new optimisation engine was introduced.

**Keep the question explicit.** A sizing grid compares required steel at a
declared depth. A supplied section checks the actual bars at that section.
A project selection needs the applicable service, detailing, connection
and quantity evidence for the same revision. Never turn a cheaper estimate
or an exhausted budget into evidence that a building can be issued.

### Exhaustive controls and corrected decisions

- **Sizing and price.** Enumerate the Cartesian product of widths 230, 300,
  400 mm, depths from 300 mm to span/8 at 50 mm steps, M25/30 and Fe500.
  Use the independent quadratic stress block, minimum steel, Table 19
  interpolation, link and maximum shear limits, 25 mm pitch steps and
  longitudinal mass at 7,850 kg/m³. For a 6 m span use 200 kN·m and
  120 kN. For 5 m use (155, 90), (70, 90), (1,000, 90), (0, 0) and
  (90, 200) in the same units. Use D − d of 40 mm and 100.53 mm² links.
  Add one M25 study at 5 m, 120 kN·m and 85 kN with 66 mm and 32π mm².
  Two rates, ₹72 and ₹120/kg, give 582 trials including 376 passing
  preliminary checks. Compare kg within 1e-6, pitch exactly and price
  to ₹0.01. The grid excludes link mass and assumes fixed actions.
- In the 6 m study 37 of 60 pass at either rate. The cheapest changes
  from 230 × 550 M30 at ₹13,068.65 to 230 × 600 M25 at ₹15,317.18.
  All 37 tie under explicit zero rates. At 1,000 kN·m all 42 are
  rejected. Keep every trial and reason even with no displayed runners-up
  or no winner. Python exposes `trials` on the result and infeasibility
  exception. HTTP returns the latter under `error.details.trials`.
  Pareto responses retain all passing rows and rejections.
- **Comparable prices.** The dashboard combined an estimated current
  cost, a different section search and savings against a third baseline.
  On the 66 mm case ₹13,675 versus ₹8,600.17 had been labelled 8.46%.
  Replaying the same actions, grade, deduction, links, span and prices
  gives ₹10,297.82 versus ₹9,048.14, or 12.14%. Edited areas, a different
  build or actions, and unsupported checks cannot support that comparison.
  Missing grade rates and negative prices cannot create a winner. The
  project BOQ requires paired schedules and measured member dimensions.
- **Eligibility before scoring.** Test all 27 triples of passing, failing
  and missing-cost states at three price orders and three prefix lengths.
  Match the independent order, selection and infeasibility decision in
  243 trials. A cheap failure stays out. Preserve verified failures with
  missing prices. Require the same measurement scope for each requested
  objective. A revised restraint requires separate evidence even for an
  identical cage. Reject edited nested payloads and detached takeoffs.
  Python WP08 method v3 requires recalculation. Keep cross-language
  delivery and saved-output migration in F14.
- **Supplied steel and suggestions.** Enumerate 252 width, cover and
  area combinations with 8 mm links, 20 mm aggregate and six bar sizes.
  All 671 returned trials match. The previous shortcut disagreed in
  144 combinations. For 300 × 500 mm, d = 450 mm, M25 Fe500, the
  tension strain limit permits 1,274.545 mm² on the single-row model.
  Four Ø25 supply 1,963.495 mm² and fail. Four Ø16 resist 138.332858 kN·m.
  Check either sign 0.0001 kN·m each side of resistance. Live checks use
  the supplied-layer equilibrium. Missing evidence gives no pass and no
  ratio. Quick Beam has sizing areas only and no longer passes those
  areas as installed bars. Area and spacing offers need a full recheck.
- **Other members.** Replay 245 candidates across ten COL06 catalogues
  and 272 candidate/action pairs against the independent section reference.
  A stale revision blocks even empty and truncated outcomes. Historical
  ordered IDs remain diagnostic. F2 has five conditional alternatives
  among 104, with 3,433 numerical comparisons. Ø20 at 215 and 220 mm tie.
  The chosen 215 mm option saves 30% of bottom mesh mass on that fixed
  synthetic pad. Retain the separate physical connection HOLD.

### Repeated and unique work

Run the same 81-entry FLOW02 catalogue directly and with local grouping.
Replace each nine-option layer by three copies of three options for the
repeated run. Retain all IDs. Measure the median of seven elapsed times
after warm-up and three separate traced Python allocation peaks. Counts
are calls to the face flexure solver. Times are local observations.

| Layouts | Eligible | Calls | Time in ms | Peak traced bytes |
|---|---:|---:|---:|---:|
| 81 distinct | 43 | 162 → 162 | 210.16 → 205.86 | 1,380,029 → 1,386,941 |
| 9 distinct across 81 entries | 27 | 162 → 18 | 199.16 → 24.48 | 1,380,829 → 911,309 |

The two ordered layers share a calculation only when diameters and
coordinates agree within one immutable request. Store the compact
diagnostics, copy nested data and reapply each row's rank. Compare
every evaluated row, governing case, status, eligibility order and
the independently replayed selected section. Retain prefix budgets.
Vary diameter, location, grade, revision, both moment signs, shear and
link pitch. A stale request runs zero solves. Where stiffness depends
on reinforcement, even universal failure under the old forces requires
reanalysis. This corrects the earlier infeasibility claim. No persistent
cache, load-history reuse, new pruning rule or speed guarantee follows.

Run `./scripts/python_runtime.sh -m pytest Python/tests/unit/test_structural_engineering_wp08.py Python/tests/integration/test_{beam_section_catalogue,column_candidate_search,pad_candidate_search,api_cost_optimization,smart_designer,insights_comparison}.py Python/tests/test_{dashboard,boq,multi_objective_optimizer}.py`
from the repository root. Preserve the F11 and F12 failures through
[F14](#f14-one-answer-across-supported-interfaces). G+1 stays on HOLD.
D13D stays paused. This is source evidence only.

## First session

**Use this procedure to reproduce F01.** For current work follow the
[full-file review](#one-review-per-engineering-decision) and adapt the
independent checks below to the selected calculation.
F01 establishes the calculation basis and the smallest justified change.
It does not require rewriting everything in a phase.

1. Record the current commit, package origin and differences from
   `e2378554`. Review the [file register](../verification/python-file-review.csv).
   Read `core/validation.py` and the relevant input and result types fully.
   Follow them into the already mapped constants, material wrappers, signed
   laws, sizing root, supplied layers and per-bar check. Read every line of
   each file under review, including imports, defaults, early exits, fallback
   paths and exports. A search result only identifies the next file.
2. Write down what each function promises, its dimensions, signs, grade
   limits, law, caller responsibilities and authoritative source. Distinguish
   a raw area estimate, a successful calculation, a verified section and a
   connected member. Map at least one direct Python call, one supplied
   layout and one downstream consumer. Look for relative imports, aliases,
   attributes, wrappers and saved requests in the compatibility ledger.
3. Freeze expectations before evaluating a change. Start with the
   [worked example](#one-worked-example) and the [rectangular study](#rectangular-study).
   Include one control on each side of the strain boundary, a reversed face,
   unavailable input, and a rejected area. Report the signed force residual
   in N and independent moment residual in kN·m. In the archived smooth
   section study the comparison bounds were 10⁻⁴ N, 10⁻⁶ mm and
   10⁻⁶ kN·m. Re-establish tolerances from the precision of each new
   reference. Preserve the exact decision at a boundary.
4. Decide **keep, correct, merge, separate, investigate or retire** for
   the affected function. Explain the observed decision and why the
   proposed change improves it. Share calculations only for equivalent
   inputs, assumptions and outputs. Retain public callers and saved inputs.
   Preserve failure even when another check lacks evidence.
5. If a rewrite is justified, derive the smaller function independently.
   Compare original and proposed answers on the identical inputs, including
   every rejected case. Measure time over matched repeated runs before
   claiming a speedup. Keep the clearer implementation if the evidence
   supports it. Avoid a new solver, framework, public alias or dependency
   without an identified need.
6. Exercise the relevant public route as part of the same work. Start with
   [the existing material checks](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/tests/integration/test_material_profile_equilibrium.py)
   and [signed section checks](https://github.com/Pravin-surawase/structural_engineering_lib/blob/e23785541b76ef693584d3beba398ad16f86d5bf/Python/tests/integration/test_signed_beam_section_check.py).
   Select additional tests by actual callers. Batch related changes in one
   reviewed PR. Report unresolved assumptions and the next file.

### Maintaining the record

The [register](../verification/python-file-review.csv) has one row per
tracked `.py` under `Python/structural_lib`. `first_review` is an initial
routing suggestion. Follow real dependencies even when a file spans several
topics. `lines` and `definitions` describe the baseline. `full_text` means
the complete file was read at `read_at`. A blank decision or evidence cell
means no complete engineering disposition has been recorded. Older testing
of the same file remains valid only for its stated scope. The library
inventory excludes FastAPI, UI code, tests and generated clients. Trace
affected consumers whenever an outcome changes.

For each session, update only affected rows and link to a compact review
record with the function names, revision, retained assumptions, independent
targets, actual values and affected routes. Use a mixed decision for files
with different function outcomes. Preserve earlier evidence when an
implementation changes. Mark changed files for re-reading, add new paths
and account for moved or retired files. Check the inventory against
`git ls-files 'Python/structural_lib/*.py'`. The existing caller ledger
remains the compatibility authority. Keep this register free of a second
API catalogue.

At closeout compare the next dependency against what actually happened.
Update the brief when the order, scope or outstanding evidence changes.
Keep a separate record of source verification, installed-package behaviour
and engineering acceptance. Defer helper cleanup and performance experiments
that do not change a verified workflow.
