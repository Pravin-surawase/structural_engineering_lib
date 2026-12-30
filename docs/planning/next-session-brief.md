# Next Session Briefing

## Current boundary

| State | Evidence and scope |
|---|---|
| **Current** | [StructLib 0.35.0 is published and verified](../getting-started/releases.md#v0350-published-and-verified) · [Release PR](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1256) · [Public install verification](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.35.0/public-install-verification.json) |
| **Source** | [F11 · Combined footings](engineering-verification.md#f11-combined-footing-results) and isolated footings corrected after 0.35.0. Recompute inputs before comparing costs. |
| **Next** | [F11 · Member decisions](engineering-verification.md#start-here) across calculations, workflows and consumers. D13D stays paused. The synthetic building remains on HOLD. |
| **Dependency follow-up** | The [Pillow decision](../verification/library-0350-pillow-risk.json) covers the exact lock and four profiles for 0.35.0 only and expires on 5 January 2027 at 00:00 UTC. When a fix appears or the evidence changes, prepare 0.35.1 for a compatible fix or a new release for broader changes. Repeat affected installations, both audits and release checks. No daily automation. |
| **First-use evidence** | The [0.32.0 exercises](../guides/first-use-trial.md) were rehearsed. Independent trials are unscheduled and four outcomes remain unrecorded. |
| **Merged after the 0.32.0 freeze** | [#1145](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1145) aligns tested FastAPI dependencies with the audited versions. [#1146](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1146) verifies named ETABS worksheets and invalid inputs from both 0.32.0 archives. [#1147](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1147) confines the floor workbench to local single-operator use by default and provides a status-only summary. [#1148](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1148) refuses empty HTML and JSON reports. [#1149](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1149) verifies existing draft assets before recovery uploads. |
| **Public guides** | [#1150](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1150) pinned five floor downloads to `v0.32.0` and verified them with their companion files. [#1151](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1151) repaired the first-use beam link and replayed the public exercises. |
| **Draft review** | [Workbench #1129](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1129) passed the PR Gate at `f8b8e679` and conflicts with current `main`. Physical-device, manual screen-reader, and deployed-host checks are pending. The older [planning draft #1019](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1019) overlaps the Task Board and this brief. Reconcile both documents against the current queue if that draft resumes. |
| **Real-floor ETABS comparison** | The pilot waits for authorized Windows and ETABS access and an office Excel review of the same model and export revision. Agree on signs, units, stations and tolerances for the comparison. Saved exports and synthetic fixtures support offline checks. PROJECT01/02 keep their matched project evidence requirements in the [beam and column programme](beam-column-programme-delivery.md). |

## Next work

**Continue [F11 · Member decisions](engineering-verification.md#f11-one-meaning-for-each-member-decision).**
Read the [responsibility boundaries](../architecture/unified-architecture-v1.md#where-engineering-decisions-belong)
and use [one review per engineering decision](engineering-verification.md#one-review-per-engineering-decision).
The [remaining programme](engineering-verification.md#remaining-work-through-f14)
ends at F14. Keep one package and the current release baseline.

1. **Next session.** Start with the [evidence needed for each answer](../architecture/unified-architecture-v1.md#how-evidence-supports-a-stronger-answer).
   Map the [shared decision](../architecture/unified-architecture-v1.md#shared-decisions-to-trace-first)
   to its authoritative function, competing implementations and consumers.
   Follow one signed member decision from intake to
   equilibrium, engineering eligibility, governing selection and delivery.
   Start with `beam/flexure.py`, the `beam_continuous` contract and service,
   `design/is456/beam.py`, `services/design_summary.py` and actual callers.
   Read the contributing files fully. Freeze independent expected outcomes
   before edits. [Two reproduced gaps](engineering-verification.md#why-revisit-the-decision-path-now)
   concern diagnostic resistance and lost action presence. Resolve the
   common meaning and compatibility before changing a field. Keep valid
   overloads, incomplete checks and concurrent failures distinguishable.
   Compare the direct result, composed workflow, saved request and HTML.
2. **Finish F11 across families.** Apply the same reasoning to the actual
   reinforcement and revisions. Preserve [supplied beam controls](https://github.com/Pravin-surawase/structural_engineering_lib/blob/b9a7d63b212eb287add672eca7bf4b613a1df83b/Python/tests/integration/test_supplied_beam_workflow.py).
   Continue strap footings (ST1 and ST2), revisit SL01 for fit and challenge
   shared rules with columns, slabs and footings. Pull forward affected
   output checks. Use the [family studies](engineering-verification.md#review-sequence)
   for regression. Recheck affected controls, including adverse results and
   held cases. Keep original requests separate from revised layouts and
   [F09 histories](engineering-verification.md#what-changes-the-decision).
3. **Carry the decision forward.** F12 reconciles load ownership, concurrent
   actions and physical continuity. F13 verifies the actual candidate before
   ranking it. F14 verifies consumers, saved inputs, upgrades and installation.
   Do not reopen unaffected phases or begin a general rewrite.

The [register](../verification/python-file-review.csv) has 208 first reads
pending at `b9a7d63b`, 29 initially assigned to F11. Check changed files
against their recorded revision and evidence. Update touched rows, the
decision record and the next dependency at closeout. D13D remains paused.
G+1 stays on HOLD.

The saved shortlist was checked on [0.34.0](pre-release-checklist.md#0340-prepared-candidate).
The [seismic correction](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1234)
is in later source. Keep the [upgrade guidance](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)
with comparisons across builds.

**D13D is on HOLD and has not started.** Eight engineering reviews of
the D13C baseline at `f4523b8d` changed the order of work. See the
[calculations and limits](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#engineering-review-after-d13c).
Keep the original inputs, outputs and failing controls for comparison.

1. **SE8A implemented in source.** The [physical stirrup checks](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se8a--one-stirrup-selection-for-shear-and-torsion)
   give 125 mm for the original Ø8 combined case and 150 mm for the Ø6
   zero-torque case. Reject unavailable pitches. Recheck affected older
   outputs and preserve the SE8 service failures. No release is implied.
2. **SE8B implemented in source.** [Beam verification](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se8b--one-layout-for-every-beam-case)
   covers every supplied M/V pair, reuse of saved calculations, section
   depth, required service checks, crack limits and stress applicability.
   Recalculate affected outputs. A sizing result for one case cannot
   authorize the whole schedule.
3. **SE8C implemented in source.** [Cracked-section equilibrium](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se8c--signed-cracked-section-equilibrium)
   reconciles the 12 balanced and 13 three-template stops. Independent
   integration checks P and both moments for each of the 432 R2 trials.
   Recompute affected results. Keep material failures, crack width,
   deflection and simultaneous action decisions separate.
4. **SE9 implemented in source.** [Column and joint evidence](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se9--column-and-joint-equilibrium)
   separates nodal and uniform weight, physical length and effective
   length, and opposed-face steel from the actual perimeter. Regular
   joints require both cuts, both beam planes and direct loads.
5. **SE9A implemented in source.** [Connected roof screens](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se9a--connected-roof-joint-screens)
   recover 36 flags from 12 roof planes. The fixed-size Ø12 trial clears
   the R2 comparison. A negative slab strip restores three flagged
   planes. R2 reverses one vector. The seismic basis remains on HOLD.
   **SE9B implemented in source.** [Joint routes](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#se9b--joint-routes-and-column-terminations)
   retain all 108 local rejections. A2's nominal 25.05 mm loses its
   margin under placement. Link corners and column terminations clash.
   Both reopened D13C options now fail. Before selection, coordinate a
   new cage, credible anchorage and erection sequence. Reanalyse any
   stiffness or load change. Keep joint shear and service holds visible.
6. **ST1 implemented in source.** [Signed strap regions](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/docs/verification/footing-system-reference-replay.md#st1--both-tension-faces)
   check each tension face and both shear limits at a change of sign.
   Recompute older decisions. The placed comparison cannot override the
   conservative single-row decision. **ST2 implemented in source.**
   [Supplied row centres](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/docs/verification/footing-system-reference-replay.md#st2--strap-row-placement)
   determine bending and regional shear depths. With no positions,
   preserve the declared-depth calculation and reject impossible geometry.
   [SC1](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/docs/verification/wall-staircase-reference-replay.md#sc1--landing-sections)
   checks the flight and both landing sections. Missing end evidence holds.
   [S1 supplied slab flexure](../verification/is456-slab-evidence.md#supplied-strip)
   checks every active ordinary strip on its own depth and signed moment.
   Replay older saved requests. Keep the 4 m P1/P3 final-deflection failures.
7. [CF1 combined footings](../verification/footing-system-reference-replay.md#cf1)
   checks signed longitudinal regions and supplied transverse reinforcement.
   Of 168 original passes, 28 fail at the declared depth, including the
   24 that fail with either of the two alternative layer orders.
   [FS1 flat slabs](../verification/india-2-flat-family-acceptance-evidence.md#fs1)
   now checks the actual eight strip regions. Of the 63 original passes, 21
   fail at the declared depth. The favourable crossed layout reproduces all
   15 audit failures. Treat earlier saved results as stale.
8. [F1 dowel paths and F2 selection](../verification/india-1c-isolated-footing-workflow-evidence.md#f1)
   share one correction. Five declarations now retain two holds and three
   failures. Keep the reviewed synthetic alternatives separate. All 136 trial
   mats are feasible, including 41 previously rejected at screening. Another
   136 Ø16-only trials verify count changes. In the eight ranges, 585 mm is
   a lower search bound. Retain actual mass and clearance with each result.
   Neither audit changes the B2 alternatives. Review the plan after every
   session and combine compatible changes into one PR.
9. [Developer interface](../getting-started/python-quickstart.md#check-supplied-bars-in-the-development-source)
   now distinguishes calculated area, supplied steel, engineering disposition
   and eligibility. Preserve native evidence, separate member and connected
   scope, explicit required rows and stale-input checks. Recompute saved inputs.
10. [Composition and selection](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/Python/examples/README.md#beam-composition-and-selection)
    now measures one through arrangement per line. All three layouts retain
    144 straight failures each. Screened span estimates and connected cost
    selection are separate. Keep the 300 proposals and original IDs.
11. [Supplied beam edits](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/Python/examples/README.md#supplied-beams-and-link-edits)
    now follow actual layers through strength, service and measured cost.
    At fixed centres recheck cover and corners. Preserve the 404 kN shear
    failure at 434 mm, the original Ø20 teaching selection and incomplete
    comparisons when pricing comes from a different arrangement.
    [Supplied slabs](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/Python/examples/README.md#supplied-slabs-and-crossing-order)
    resolve both faces from one schedule in single and action-set checks.
    Keep the S1 and FS1 originals separate from the placement variants.
    The 117 mm support row fails strain even when the 134 mm span passes.
    [Supplied footings](https://github.com/Pravin-surawase/structural_engineering_lib/blob/df137c1ddfbd48d28790983ff86039567c3affe8/Python/examples/README.md#supplied-footings-and-depth-comparisons)
    now rebuild uniform CF1 rows or preserve explicit drawings. Keep F0
    as a 700/725 mm anchorage failure. Recompute F1 paths and every F2
    trial before ranking eligible concrete and mat costs under one basis.
    [Python compatibility review](../migration/python-compatibility-review.md)
    covered all release modules. Retain the same 250 exports on all three
    API paths. The ledger tracks relative imports and module attributes.
    The 16 internal references moved to verified owners. The 22 controls
    also ran with only Pydantic and its dependencies.
    [Saved input checks](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)
    matched all 13 base families and 333 further accepted requests in both
    directions against the 0.33.0 wheel. The same five invalid controls
    were rejected. Recheck older results from inputs. Keep explicit nulls,
    real layouts and the producing build. Never discard unsupported data.
    **Installed replay complete.** All 22 saved requests reproduced on
    0.34.0. None of the three connected layouts qualified. Retain the
    service limits, costs and rejection reasons with the actual proposal.
    Defer new public aliases, unrelated helper cleanup and compiled search.
12. Keep R1 F2 as a zero-torque reference. Reconcile the contact and
   restraint assumptions with the accepted frame before any R2 extension.
   Resume D13D only on an explicit owner restart.

### Evidence through D13C

Keep the [D04 published controls](../verification/g1-d04/results/summary.json)
and [trial column](../verification/g1-d04/inputs/trial-c1.json) as the
historical baseline. D05 separates the longitudinal section from the tie
schedule. The 1.954010 strength failure survives a spacing failure and
missing ties. A passing section with missing ties still holds the member.
The historical 0.33.0 wheel does not include this change.

The [paired ETABS fixture](https://github.com/Pravin-surawase/structural_engineering_lib/blob/v0.33.0/Python/examples/floor_review/etabs-paired/packet.json)
supplies no C1 design. D06 checks a separate C1 trial against the original
signed rows and an independently supplied current model and analysis basis.
The original review preserves B2 FAIL and C1 intake only. The trial gives
0.297932 and 0.320590 at 500 mm. Keep the member on HOLD.

D07 reconciles 24 ends and 144 signed components against the
[separate G+1 reference](../verification/g1-d03/basis.json).
Run the [column consumer](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/g1_reference/column_actions.py)
and [opposite-end check](../verification/check_g1_d07_reference.py).
Use the joint-on-element convention for these global forces. Keep both
L1-B2 sides separate from each other and from the paired ETABS trial.
The column and building remain on HOLD.

D08 traces [four L1 panels and two spans](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d08-slab-loads-and-beam-actions).
The [independent checker](../verification/check_g1_d08_reference.py) compares
all 36 signed cuts with D03. The beam end actions already include the net
beam and strip loads. Never add reactions to the global solution again.
P2 fails strip flexure. The four-edge slab and both spans remain on HOLD.
All twelve case/span pairs carry axial tension.

D09 checks [both B2 legs](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d09-b2-column-stack)
against the [signed references](../verification/check_g1_d09_reference.py).
The original C1 bar centres with the D04 trial hoop fail the selected cover
and enclosure checks. C2 is a separate trial with changed centres, links
and assumed braced lengths. Both legs remain on HOLD. Recheck any new cage
against the joint instead of carrying over the earlier collision result.

D10 reconciles [six incident ends](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d10-l1-b2-interior-joint)
with the [independent joint comparison](../verification/check_g1_d10_reference.py).
J1 retains eight clashes with either column trial. J2 clears the selected
paths with less beam steel. The rectangular joint remains on HOLD.

D11 checks [the B0-B2 reaction](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d11-b0-b2-foundation-transfer)
against the [independent pressure comparison](../verification/check_g1_d11_reference.py).
Only S0/U0 qualify for the fixed-pad concentric handoff. S± and U± need
biaxial contact. The trial service limit does not establish soil approval.

[D12A–C](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d12-fixed-pad-and-connected-trace)
retain both directional checks. Y governs U0 one-way shear. The U±
loaded sides reverse. The [independent calculation](../verification/check_g1_d12_reference.py)
checks the original and reversed demands. The complete trace preserves
earlier findings. Removing the upper B2 leg blocks the trace.

[D12D](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d12d-b2-column-to-footing-connection)
checks a synthetic unspliced C2 extension under applied compression.
The 370 mm extension satisfies that demand only. Both the original
straight dowel trial and the full-stress requirement remain failures.
[Independent checks](../verification/check_g1_d12d_reference.py)
reconcile the cut moments including the horizontal couple. Uniform basal
traction is an assumption. A missing path withholds lateral results.

[D12E](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d12e-synthetic-b2-connection-resistance)
preserves the full-stress F1 failure. The larger F2 alternative passes the
ordinary synthetic connection checks under six signed cases and a reduced
permanent sliding pair. Separate joint and soil assumptions, upper and side
reinforcement, the linked cage and elastic drifts are explicit. The
foundation and building remain on HOLD.

[D13](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d13-floor-roof-and-stair-load-paths)
reconciles all 77 original inventory entries under R1 and a separate R2.
R2 adds a roof slot, two walls, parapets, an external straight stair and
ten support destinations. Fourteen negative controls include a missing
lower seat, duplicated gravity and a swap with no change in total load.
R2 gives all nine frame bases nonzero Mz. Keep the R1 pad check separate.
The revised foundations need a qualified torsion-resisting load path
or a justified change to the support model followed by fresh analysis.
Keep actual shear resistance, restraint, confinement and soil evidence open.

[D13A](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d13a-automatic-bottom-grid-selection)
checks the actual steel that fits inside cover before ranking. The original
R1 F2 catalogues reproduce two eligible options in 24 and five in 104.
Ø20 at 215 and 220 mm both use 14 bars each way. The smaller pitch is the
deterministic representative. Both save 30% of bottom-grid volume only.
Full reviews agree with the independent targets. A separate load probe
exposes a false X flexure pass when credit was based on pitch alone.
Missing evidence, a stale source, clashes, short embedment and no feasible
alternative all withhold selection. The revised R2 frame remains separate.

[D13B](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d13b-concurrent-actions-on-both-l1-x-2-spans)
checks 36 signed cuts per revision on both L1-X-2 spans with each of two
through cages. Independent strip integration checks service stresses and
fixed-P biaxial resistance. Keep both shear components and torque in one
row. The exterior straight development trials fail for both cages. R2
also lacks side bars under the explicit torsion-detailing assumption.

[D13C](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md#d13c-connected-beam-and-slab-trials)
rechecks both exterior returns and the B3/J3 through cage. The synthetic
500 kN row restraint and 2 mm minimum nominal tie gap still require
physical evidence. Both A1 options retain unresolved four-edge action,
long-term service, joint transfer and coupled beam resistance. Keep
P2, J1 and C1 failures. No connected alternative is eligible.

### Deferred D13D restart

Retain the [R2 model](../verification/g1-d13/inputs.json) and
[signed actions](../verification/g1-d13/actions.json) as a frozen benchmark.
On restart, bind B0-B2 to F-B2 and R2-UNIT-B2 for S0, S±, U0 and U±.
Keep Fx, Fy, Fz in kN and Mx, My, Mz in kN·m together at one origin. Freeze
independent translation, vertical-axis torque, friction, contact and
failure cases before expanding the foundation method. Verify combined
horizontal force and torque against the same contact pressures. Keep
the R1 F2 replay separate. Then extend qualified methods across the
inventory, including the external seat. Preserve unsupported cases.

Build on existing beam and column candidate searches. Keep the four code
layers. Use seven workflow stages from inputs through initial design, code
checks, actual bars, connected checks, ranking and independent replay.
Recheck local reinforcement, then connected members. Changes to mass,
stiffness, load path or restraints require new analysis. Keep user-supplied
checks and generated options reproducible with the same verifiers. Defer
presentation work while keeping physical detailing in scope.

**D14** checks perimeter, lateral, stability and service conditions.
**D15** runs whole-building design and optimisation. It keeps the original G1-A failures, targets a separate complete
passing G1-B and verifies incomplete G1-C. **D16** reproduces all three
from an installed package with developer examples and supported reports,
quantities and drawings. From **D17** expand the reference collection by
capability, preserving independent comparisons and failure cases. The
planned examples do not establish current coverage.

For this G+1 programme, review completed evidence and the next dependency
before and after every session. Update the roadmap and this brief when
scope or order changes. Preserve original failures, holds and references.

Use the public package and tagged samples for onboarding. The
[CLI walkthrough](https://github.com/Pravin-surawase/structural_engineering_lib#run-a-cli-pipeline)
covers the five-beam design, detailing, bar schedule, DXF and HTML reports.
The [floor quickstart](../getting-started/python-quickstart.md#review-one-floor-from-pypi)
covers prepared CSV and Excel inputs. The installed checks also rejected a
workbook formula.

1. The published 0.35.0 package description starts with installation and
   an executable beam example. The rendered PyPI page and the clean
   installation were checked after publication.
2. The public [first-use rehearsal](../guides/first-use-trial.md) produced a
   146.7 kg beam schedule and identified the missing moment in the blocked
   floor input.
3. The source demo labels the synthetic paired sample and explains skipped
   members in the result rows. The stale-section and intake-only cases
   retain distinct reason codes.

Separate engineering proposals still need benchmark evidence. Consider
Dream Park F3 for a fixed-plan check with two directional effective depths.
Follow with positioned slab steel and column cages with multiple hoops.
Establish the Fe500 torsion grade basis before changing sizing or checking.

The [task board](../TASKS.md#up-next) holds the queue. Use the
[canonical Git workflow](../git-automation/git-workflow-single-source.md)
when resuming an existing branch or starting a separate task.

## Next package verification

[0.35.0 is published and verified](../getting-started/releases.md#v0350-published-and-verified).
TestPyPI, PyPI and GitHub delivered identical archives. A clean installation
reported 0.35.0. All 466 package files matched the reviewed source. The public
wheel reproduced the 770 mm² beam example, nine column cases and the deep
beam PASS, FAIL and HOLD controls. The public CLI checks covered the five-beam
outputs and matched both floor members across the CSV and Excel inputs.

For the next version, qualify its own retained archives, preserve separate
staging and production decisions, and verify public delivery again.

## Latest Handoff (auto)

<!-- HANDOFF:START -->
- Date: 2026-12-30
- [F05](engineering-verification.md#f05-results) verified placed depths in beams, S1, CF1 and FS1. Preserve 43 eligible beam layouts out of 81 and the 15 F04 area rejections.
- [F06](engineering-verification.md#f06-results) rejected 68 clashing layouts and held 34 nominally clear controls without a movement allowance. Retain both connected studies and the verified alternatives. Keep the original loads and placements.
- [F07](engineering-verification.md#f07-results) followed bond, physical paths, lap restraints and schedules. Preserve the 370 mm full-stress failure and the 1,000 mm synthetic control.
- [F08](engineering-verification.md#f08-results) corrected signed transfer, link checks and final physical cuts. Preserve 159 combined and 72 fixed-pad reversals and the D12 punching controls.
- [F09](engineering-verification.md#f09-results) checked 50 strip cases. Keep the 24 staged failures, four creep holds and both Y-span flags in each alternative.
- [F10](engineering-verification.md#f10-results) replayed SE9, CL01 and CL02. Retain both principal axes and use actual link and spiral geometry. D13D stays paused.
- [F11 four-corner](engineering-verification.md#f11-four-corner-results) checked supplied cage geometry, strength and bound reports.
- [F11 supplied beams](engineering-verification.md#f11-supplied-beam-results) checked two beam lines, 24 saved trials and 48 reports. Preserve immediate service limits and independent strength failures.
- [F11 rectangular columns](engineering-verification.md#f11-rectangular-column-results) checked both short workflows. Preserve the 80 controls, 14 paired decisions, six missing-hoop checks, 16 alternate input checks and separate D1/D2 cuts.
- [F11 slender rectangles](engineering-verification.md#f11-slender-column-results) checked 83 action, station, lap and output cases plus six caller checks. Preserve stale diagnostics, the interior overload and both minimum eccentricities.
- [F11 circular columns](engineering-verification.md#f11-circular-column-results) checked all 40 archived cases and 111 controls. Preserve four eligible schedules, the independent lap and shear failures and the need for actual spiral anchorage.
- [F11 supplied slabs](engineering-verification.md#f11-supplied-slab-results) checked 136 controls, 216 S1 inputs, 63 FS1 schedules in five arrangements and 50 P1/P3 histories. Preserve concurrent failures, the physical strip width and reviewed service evidence.
- [F11 braced walls](engineering-verification.md#f11-braced-wall-results) matched 555 cases across Python, JSON and HTTP. Retain 121 WA01 passes and 275 failures, 2,736 kN equality and the 2,232 kN control without rotation credit. Verify project restraint, cover and aggregate separately.
- [F11 stairs](engineering-verification.md#f11-staircase-results) matched 3,334 cases per route. Preserve the SC1 upper landing failure, 864 SC02 passes and 2,016 failures, end anchorage controls and the long-span hold.

- [F11 deep beams](engineering-verification.md#f11-deep-beam-results) matched 4,576 cases per route. Preserve all 61 flags, 1,652 failures and 548 holds in DB01. Only 236 separate synthetic drawings passed. Bearing and nodal checks stay external.
- The B2 planar hook trial fails. Preserve the D13C straight-leg result only within its scope. Both connected options and the building remain on HOLD.
<!-- HANDOFF:END -->

## Merged development work — qualified serializer integration

The owner selected this update after publication. The lab handoff is
`structlib-coding-lab/docs/pending-single-pass-integration.md`; its historical
LIB-LAB-003 base is `4eebc897f084e71165061c9d17ce89a867dadafa`. Its patch
changes only `beam/semantics.py` to traverse declared dataclass fields once.
The old measurements are historical. Fresh C1 `498d5c32` / C2 `0a3e57d9`
installed-wheel evidence matches 16 workflows, 633 result records, 230 exports
and 525 canonical outcomes. All 494 selected tests pass per wheel; the broader
Python suite passes 9018 tests (four skipped/six deselected). Three rounds of ten
alternating pairs reduce median ordinary/T workflow time by 28.23%/13.53% and
export time by 44.16%/29.08%, for these local selected paths only.

Pinned formatting successor `969a4904` changes one line wrap only. Whole-module
AST and executable-code equivalence pass, as do all 43 final-source WP01/WP06
checks. Measured wheels remain identified as C2, separate from that successor.
The [qualification record](../verification/library-serializer-optimization.json)
includes exact identities, test/measurement boundaries and all 30 timing pairs.

[PR #1066](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1066)
merged the source update. The 0.28.0 release includes it with the later
performance work listed in the changelog.

## Station evidence repair

[PR #1086](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1086)
repaired `LIB-MEMBER-EVIDENCE-001` in 0.29.2. The published 0.30.0 wheel still
rejects relabelled, missing-source and mismatched station evidence and accepts
a genuine two-station batch. The serializer work and its measurements retain
their original scope.

## Evidence and sequencing

The [release ledger](../getting-started/releases.md#v0270-published-and-verified),
[public verification receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.27.0/public-install-verification.json),
[artifact record](../verification/library-0270-release-artifacts.json), and
[plan](library-usability-improvement.md#post-release-serializer-optimization)
retain the source/artifact and scope boundaries. The 9a78/5c79 pairs remain
rejected baselines; the invalidated 423 intermediate is not deliverable.

[PR #1064](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1064)
merged the bounded 0.29.0 cases. The [0.30.0 plan](beam-column-programme-delivery.md)
tracks the remaining cases. Solver and native-host tracks retain their own plans.

## Required Reading

For Python work, start with the [API chooser](../reference/api-levels.md),
[executable examples](https://github.com/Pravin-surawase/structural_engineering_lib/tree/main/Python/examples), and
[completed usability scope](library-usability-improvement.md).
For installed Excel/ETABS work, use the
[WP10 plan](xll-product/wp10-etabs-read-adapter.md),
[PF11 blueprint](https://github.com/Pravin-surawase/structural_engineering_lib/tree/main/docs/planning/xll-product/library-definition/pf11), and
[current XLL plan](xll-product/current-plan.md).
All deliveries follow the [canonical Git workflow](../git-automation/git-workflow-single-source.md).
