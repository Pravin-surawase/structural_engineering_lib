# Task Board

> **Single source of truth for active work.** Keep it short and current.

**Updated 2027-01-01.** [0.35.0 is published and verified](getting-started/releases.md#v0350-published-and-verified).
F11 now covers [four-corner columns](planning/engineering-verification.md#f11-four-corner-results),
[supplied beams](planning/engineering-verification.md#f11-supplied-beam-results) and
[tied and positioned rectangles](planning/engineering-verification.md#f11-rectangular-column-results) in source.
[Slender rectangles](planning/engineering-verification.md#f11-slender-column-results) checked.
[Circular columns](planning/engineering-verification.md#f11-circular-column-results) checked.
[Supplied slabs](planning/engineering-verification.md#f11-supplied-slab-results) checked.
[Braced walls](planning/engineering-verification.md#f11-braced-wall-results) checked.
[Straight-flight stairs](planning/engineering-verification.md#f11-staircase-results) checked.
[Deep beams](planning/engineering-verification.md#f11-deep-beam-results) checked.
[Isolated footings](planning/engineering-verification.md#f11-isolated-footing-results) corrected in source after 0.35.0.
[Combined footings](planning/engineering-verification.md#f11-combined-footing-results) checked across all 168 CF1 inputs.
[Shared decisions](planning/engineering-verification.md#f11-shared-decision-results) checked across signed beams and slab cuts.
[ST1 and ST2 strap footings](planning/engineering-verification.md#f11-strap-footing-results) checked together across 613 evaluations.
[SL01 placement](planning/engineering-verification.md#f11-slab-placement-results) checked on 180 schedules.
[F11 member decisions](planning/engineering-verification.md#f11-member-decision-results) checked. [F12 load transfer](planning/engineering-verification.md#f12-load-transfer-results) checked. [L1-B2](planning/engineering-verification.md#f12-joint-continuity-results) checked. [F13 optimisation](planning/engineering-verification.md#f13-optimisation-results) checked. [F14 saved inputs](planning/engineering-verification.md#f14-saved-input-results) and [outputs](planning/engineering-verification.md#f14-output-results) checked. [Adapters and local installations](planning/engineering-verification.md#f14-installed-results) checked.
See the [review sequence through F14](planning/engineering-verification.md#remaining-work-through-f14).
D13D remains paused. The building stays on HOLD. [Session 5](cookbook/python/column-four-corner-member-check.md#reading-simultaneous-strength-and-restraint-results)
preserves column strength failures alongside tie issues.
[Session 6](guides/review-one-floor.md#check-a-supplied-column-separately)
binds a separate column design to its verified paired source rows.
[Session 7](planning/next-session-brief.md#next-work) reconciles both ends
of both synthetic B2 column segments across six concurrent cases.
[Session 8](planning/next-session-brief.md#next-work) reconciles the four L1
panels and all twelve floor beams, including 36 signed cuts on the two-span line.
[Session 9](planning/next-session-brief.md#next-work) checks both B2 legs and
keeps the failed C1 trial separate from the conditional C2 cage.
[Session 10](planning/next-session-brief.md#next-work) verifies six-end
equilibrium at L1-B2 and compares four straight reinforcement trials.
[Session 11](planning/next-session-brief.md#next-work) traces the B0-B2
reaction and separates fixed-pad contact from structural design.
[Session 12](planning/next-session-brief.md#next-work) checks both footing axes,
reversed pressures and the first connected trace. The straight dowel trial fails.
[Session 12D](planning/next-session-brief.md#next-work) checks a continuous
C2 bar trial and reconciles the punching cut under assumed basal shear.
[Session 12E](planning/next-session-brief.md#next-work) separates joint and
ground resistance, checks full development and retains the failing F1 detail.
F2 passes the ordinary synthetic connection checks only.
[Session 13](planning/next-session-brief.md#next-work) reconciles both floor
and roof schedules and verifies the two external stair bearings in R2.
Every revised frame base now carries torsion. [Session 13A](planning/next-session-brief.md#next-work)
verifies five R1 F2 grids and retains both equal minimum volumes. The fixed
pad credits only steel that fits. [Session 13B](planning/next-session-brief.md#next-work)
checks both L1-X-2 spans under six simultaneous actions. [Session 13C](planning/next-session-brief.md#next-work)
checks the revised returns, side bars and two connected alternatives.
**D13D is on HOLD at the owner's request.** The
[structural review](planning/next-session-brief.md#next-work) found B2
hook clashes and span-dependent slab service failures. SE5 showed how
continuity and moving supports redistribute the same 640 kN floor load.
SE6 found that earlier partitions can fail even when a later finish passes.
SE7 confirmed both YT clashes. A shifted cage also conflicts with the
slab and the 100 mm hoop schedule. SE8 verified signed B2 transfer.
SE8A reconciles physical link area, grade and spacing in source.
SE8B checks the proposed layout against every concurrent beam case,
replays saved designs, and binds service evidence to the evaluated section.
SE8C restores signed equilibrium for both 216-row R2 service studies.
SE9 reconciles two column-weight models, checks physical lengths and signed
end pairs, and requires independent column cuts for regular joint strength.
Recompute older results with the matching model and physical cage.
SE9A checks connected roof and L1 schedules. The six probes leave
seismic coverage on HOLD. SE9B rejects the tested routes at both levels
and carries the B2 hook failures through D13C. ST1 checks both signed strap
regions and their reinforcement. ST2 reconciles supplied row positions,
depths, fit and dependent resistance. SC1 checks each flight and landing section.
[S1 supplied slab steel](verification/is456-slab-evidence.md#supplied-strip) checks
the actual tension layer for each active moment. Recompute earlier results.
[CF1 combined footing rows](verification/footing-system-reference-replay.md#cf1)
checks actual counts, crossed layers, signed moments and strain. All 24 prior
flags fail. Four other cases fail at the declared depth.
[FS1 flat slab strips](verification/india-2-flat-family-acceptance-evidence.md#fs1)
checks the top and bottom layers on both axes. All 15 flags persist and six
more fail at the declared depth.
[F1 and F2](verification/india-1c-isolated-footing-workflow-evidence.md#f1)
retain two dowel holds and three failures on the five declarations.
All 136 original trial mats can be detailed. The reviewed synthetic path is
separate. The [developer guide](getting-started/python-quickstart.md#check-supplied-bars-in-the-development-source)
covers direct sizing, checking supplied steel and reading scoped outcomes.
[Composition and selection](../Python/examples/README.md#beam-composition-and-selection)
now traces 24 beams to schedules and dated prices. The three 100-proposal
screens retain 23, 29 and 74. No connected option qualifies.
The [supplied beam example](../Python/examples/README.md#supplied-beams-and-link-edits)
checks placed depths, rounded links and measured cost. The
[supplied slab example](../Python/examples/README.md#supplied-slabs-and-crossing-order)
checks crossing order and distinct support and span depths. Preserve the
S1 and FS1 controls. The [supplied footing example](../Python/examples/README.md#supplied-footings-and-depth-comparisons)
uses physical CF1 rows, distinguishes F1 paths and prices each eligible
F2 trial from its own mat. Keep the original 700/725 mm F0 failure.
The [Python compatibility review](migration/python-compatibility-review.md)
retains all public names. The repaired scanner tracks the 14 imports
and two CLI attributes at their new destinations. The [saved-input replay](migration/python-compatibility-review.md#saved-input-and-result-compatibility)
matched 13 families and 333 additional requests in both directions, with
five expected rejections. Old results need recalculation. All 22 saved
trials reproduced on 0.34.0. None of three connected layouts qualified.
[PR #1234](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1234)
corrected BM01, JT01 and RP01 after publication. The
[engineering review](planning/engineering-verification.md#one-review-per-engineering-decision)
now follows one decision from evidence to downstream use during each full read.
Keep ST1, ST2, SL01, F11, F12 connection failures and F13 search decisions as regression controls.
D13D stays paused.
The synthetic building remains on HOLD. See the [next work](planning/next-session-brief.md#next-work).
Start with the [CLI walkthrough](https://github.com/Pravin-surawase/structural_engineering_lib#run-a-cli-pipeline)
or the [floor quickstart](getting-started/python-quickstart.md#review-one-floor-from-pypi).
See [Up Next](#up-next) for the next-package checks and onboarding status.

---

## Rules (read first)
- **WIP = 2** (max 2 active tasks at once)
- **Done = tests pass + docs updated + scanner passes**
- **Archive rule:** Move completed items to [tasks-history.md](_archive/tasks-history.md) after 20+ items
- **Streamlit is retired** — React is the only active UI. Do not restore its runtime, dependencies, hooks, or feature work; legacy files are reference-only until removal.

---

## Current Library Programme

Use [Current Release](#current-release) for public package status and
[Up Next](#up-next) for the Mac maintenance queue. The
[session brief](planning/next-session-brief.md) records the open draft reviews
and the installed ETABS access constraint.

### Earlier programme milestones

| ID | Task | Priority | Status | Exit condition |
|---|---|---|---|---|
| LIB-S0-S1 | Preserve finite FAIL/HOLD results and faithful smart input composition | P0 | Done: [PR #1032](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1032), main a3ea3f0d | [Source/evidence](verification/library-s0-s1-20261029.json); hosted checks and reviewed/merged tree identity on PR |
| LIB-S2 | Repair first-use inputs, pins, guidance and PDF/drawing outputs | P1 | Done: [PR #1034](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1034), main afe785be | [Local evidence](verification/library-s2-20261029.json); required checks, exact-head reviews and matching merge tree on PR |
| LIB-MAINT-20261029 | Reconcile operational handoff and investigate scheduled dependency/verification failures | P1 | Done: PR #1035 merged at ec3f2307 | [Selected maintenance packet](planning/library-usability-improvement.md#post-s2-maintenance--29-october-2026); confirmed causes repaired, affected evidence and required hosted checks |
| LIB-S3-20261029 | Complete public signatures, input/schema semantics, defaults and cross-caller compatibility | P1 | Done: PR #1038 merged at 7e19a23b | [S3 scope and gate](planning/library-usability-improvement.md#delivery-milestones-dependencies-and-completion-evidence); declared population reconciled, local evidence passed; PR owns final integration |
| LIB-S4-20261029 | Verify engineering accuracy and physical/output fidelity | P1 | Done: PR #1039 merged at a39e02b2 | [S4 scope and evidence](planning/library-usability-improvement.md#s4-engineering-and-outputs--29-october-2026); independent numerical/output acceptance and reviewed integration |
| LIB-S5-20261029 | Qualify exact 0.26.0 wheel/sdist, isolated installs/extras and installed engineering/exports | P1 | Done: [PR #1040 integrated](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1040) | [S5 evidence](verification/library-s5-20261029.json);16 profiles,17 examples,106 metrics, final preflight; publication remains S6 |
| LIB-S6-20261029 | Release retained qualified v0.26.0 through TestPyPI, exact tag, PyPI and GitHub Release | P1 | Done. Published and verified | [Publication receipt](getting-started/releases.md#v0260-published-and-verified) |
| LIB-0261 | Carry merged consumer fixes into 0.27.0 | P1 | Source fixes merged in PR #1045. No standalone release | [LIB-8](https://pravinsurawase.atlassian.net/browse/LIB-8) verifies the fixes in Goal 5 |
| LIB-027 | Deliver the selected beam and column release | P1 | Done: 0.27.0 published and verified; all 18 profiles/451 tests per archive, public hashes and clean PyPI install pass. | [Publication receipt](getting-started/releases.md#v0270-published-and-verified) |
| LIB-028 | Qualify the slab and footing candidate through S5 | P1 | Done. 0.28.0 was published and verified. | [Publication receipt](getting-started/releases.md#v0280-published-and-verified) · [S0–S5 plan](planning/library-usability-improvement.md#structlib-0280-candidate-preparation) |

The dated qualification and installed-host records below retain their own
evidence and HOLDs. Each milestone PR owns its review, check and merge status.
The release ledger and assets record publication and public file identities.

## Python Library Improvement — earlier delivery and qualification records

| ID | Task | Priority | Status | Exit condition |
|---|---|---|---|---|
| PY-LIB-IMPROVE-001 | Reliable design → detailing → BBS/report/DXF across public Python and serialized CLI paths | P0 | Done: PR #1002 merged at d0722155 | Required hosted run 36261661398 passed; reviewed and merged trees match. [Acceptance](planning/python-library-workflow-improvement-plan.md) |
| PY-LIB-IMPROVE-002 | Preserve imported depth and compact milestone delivery | P0 | Done: six commits merged in PR #1003 at e900c9b1 | Required run 36265467619 passed; merged tree matches review. Imported depth and compact defaults verified. [Acceptance](planning/python-library-workflow-improvement-plan.md#milestone-2--preserve-imported-effective-depth) |
| COMPACT-CLOSEOUT-001 | Close owner-expanded milestones without fictitious CI runs | P1 | Done: PR #1004 | Superseded pre-PR pushes retain history without a nonexistent verdict. Routine delivery was then simplified in #1005. [Acceptance](planning/python-library-workflow-improvement-plan.md#follow-up--close-owner-expanded-milestones) |
| ROUTINE-DELIVERY | Remove routine delivery bookkeeping | P1 | Done: PR #1005 | Cohesive commits, affected verification and one PR; detailed audits are opt-in. [Workflow](git-automation/git-workflow-single-source.md#routine-integration) |
| LIB-USABILITY | Improve existing implementation, typed APIs and executable caller workflows | P0 | Done: PRs #1006–#1010 | Current-source installation, family/transport/physical/candidate journeys and measured startup improvement. [Evidence](planning/library-usability-improvement.md#completion-and-boundaries) |
| LIB-DEEP-REVIEW-001 | Read beam function bodies, compare APIs/numerics and repair shear-basis composition | P0 | Done: PR #1012 | [Function-by-function evidence and remaining scope](planning/library-usability-improvement.md#function-review-lib-deep-review-001); exact final checks in the packet PR |
| LIB-DEEP-REVIEW-002 | Review supplied bars, source bond/anchorage and bounded serviceability | P0 | Done: PR #1013 | [Function reads, source benchmarks and corrections](planning/library-usability-improvement.md#function-review-lib-deep-review-002); final verification in the packet PR |
| LIB-DEEP-REVIEW-003 | Correct physical group limits, cross-face gaps and rounded-link enclosure | P0 | Done: PR #1014 | [Exact function reads, reproducers and independent comparison](planning/library-usability-improvement.md#function-review-lib-deep-review-003); final verification in the packet PR |
| LIB-MEMBER-WORKFLOW-001 | Complete one representative public beam workflow through checked reinforcement, BBS and report | P0 | Implemented: [PR #1016](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1016) owns hosted closeout | [19 required checks, 39 physical bars, independent calculations, installed-wheel replay and 1.240 s full-process median](planning/library-usability-improvement.md#lib-member-workflow-001-frozen-acceptance-case) |
| LIB-MEMBER-WORKFLOW-002 | Complete a multilayer beam with per-bar strain/stress equilibrium | P0 | Implemented; milestone PR owns final hosted closeout | [Frozen plan and acceptance](planning/multilayer-member-workflow.md): shared independent vectors, 27 required checks, 43 bars, BBS/report and installed-wheel replay |
| LIB-SUPPORTED-CORRECTNESS | Correct supported column, flange, material and bounded SLS paths | P0 | Done: [PR #1020](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1020) merged at 32576ae0 | Required and broad hosted checks passed; [accepted scope and remaining qualifications](verification/library-supported-scope-completion.md) |
| IS456-SLAB-AMENDMENTS | Map issued A3-6 instructions and correct the two demonstrated supported-slab limits | P0 | Done: [PR #1022](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1022) merged at 617cec06 | Independently reviewed tree matches merge; required/broad checks passed; [corrections and retained HOLDs](verification/slab-issued-amendment-corrections.md) |
| IS456-A1-A2-RECONCILIATION | Reconcile ordered A1-2 instructions against maintained callers without rewriting A3-6 history | P0 | Local documentation checkpoint accepted; publication coordinated with parent | 42 blocks, all 38 callers, 1,596 independently reviewed dispositions, six affected checks PASS and exact source/current-owner identities; [current packet](verification/is456-amendment-impact.md#amendment-1-2-current-source-packet--1-october-2026); full six-amendment qualification remains HOLD |
| IS456-STAIR-SPACING | Correct the source-confirmed distribution-spacing false pass in the maintained longitudinal waist-slab case | P0 | Independently accepted local software repair; full component/repository validation passed | A3 300 mm scalar ceiling, inclusive/depth boundaries and canonical/HTTP failure propagation; [current follow-up](verification/is456-amendment-impact.md#current-staircase-spacing-follow-up--1-october-2026); physical spacing datum and drawing qualification remain HOLD |
| IS456-BEARING-CURRENT | Reconcile the actual concrete-strength bearing owner against all existing A3-6 instruction blocks | P0 | Independently accepted local documentation checkpoint; affected checks passed | 95 current dispositions/173 existing locators; original matrices and advanced/preview scope preserved; [current operation follow-up](verification/is456-amendment-impact.md#current-concrete-bearing-operation-follow-up--1-october-2026); physical material/grade/exposure and engineering qualification remain HOLD |
| LIB-TEST-RUNNER-EXIT | Preserve failed component/precondition outcomes through aggregate test dispatch and usage recording | P0 | Independently accepted local repair; 28 focused cases and API rerun passed | Deterministic full-entry-point success/failure regressions; first nonzero aggregate status and no runtime after a failed test precondition; [dispatcher behavior](../scripts/README.md#preferred-entry-points); original failing logs retained |
| IS456-ISO-SHEAR-CURRENT | Trace the exact isolated-footing one-way maximum-shear applicability and current accepted-demand bound | P0 | Independently reviewed local documentation; eight affected checks passed and source HOLD preserved | Three selected callers, exact issued-source/caller evidence, preserved historical values and affected documentation checks; [current follow-up](verification/is456-amendment-impact.md#current-isolated-footing-one-way-shear-follow-up--1-october-2026); no formula change or qualification promotion |
| IS456-ISO-BAR-ROLES-CURRENT | Trace the intended main/secondary roles of completed isolated-footing L/B bottom-bar schedules | P0 | Independently reviewed bounded intended-model correspondence; eight affected checks passed and physical/source HOLDs preserved | Two maintained callers; exact base/A2/A3 relationships, four observations/eight schedules, preserved historical values and explicit Table19 interpretation question; [current role follow-up](verification/is456-amendment-impact.md#current-isolated-footing-selected-bar-role-follow-up--1-october-2026); no formula change or physical acceptance |

**Historical owner resume — 1 October:** bounded Library work was authorized overnight
through 2 October 2026 03:30 UTC. The selected qualification is ordered
Amendment 1-2 source/caller mapping
against the existing [source inventory](verification/is456-official-source-inventory.json)
and [impact matrix](verification/is456-amendment-impact.md). Finish a dated,
independently reviewed local verdict and recovery evidence. A demonstrated
defect may receive a separate bounded correction with regression tests and
independent verification; broader changes need evidence and a separate scope.
Coordinate publication with the parent. Material/coating/manufacturer eligibility,
above-M60 substantiation, remaining interpretations and real installed
Windows/ETABS/Excel/XLL evidence retain their HOLDs. The bounded SLS profile
does not qualify finite creep history or general Level B/C serviceability.

The replacement solver retains its own coordinator and main-product priority;
Project_Manager V1 retains priority on the shared Mac. Draft
[PR #1019](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1019)
is an unaccepted proposal. It does not select a subsequent package release.

## Maintenance Recovery Dashboard

> Maintenance baseline comes before feature work. Preserve the inherited April worktree before cleanup.
> Consolidated evidence: [maintenance recovery audit](audit/maintenance-recovery-audit-2026-08-07.md).

| ID | Task | Priority | Status | Exit condition |
|----|------|----------|--------|----------------|
| MAINT-001 | Preserve April worktree and recover the Mac Mini development baseline | P0 | ✅ DONE | GitHub/SSH, Python/Node, Colima/Docker, and release preflight pass; PR #676 required checks are green |
| MAINT-002 | Repair nightly QA and stale import E2E response-envelope assertions | P0 | ✅ DONE | Nightly command is valid; import/sample/dual/batch scripts pass against the live API |
| MAINT-003 | Rebuild dependency and security baseline | P0 | ✅ DONE | Reproducible environment plan exists; npm/Python high-risk findings are upgraded or explicitly accepted |
| MAINT-004 | Make `run.sh check` the canonical truth source and repair stale indexes/scanners | P1 | ✅ DONE | Canonical check, audit, health, API manifest, schemas, hooks, and registries agree |
| MAINT-005 | Restore frontend confidence and define the v0.21.7 finish line | P1 | ✅ DONE | Live import→design→3D→dashboard→export flow and byte-level artifacts pass; v0.21.7 preflight is ready |
| MAINT-006 | Enforce low-token Codex operation | P1 | ✅ DONE | User-selected parent model is preserved; Terra-first advisory routing, bounded worker packets, two-subagent cap, and quick-gate check pass |
| MAINT-007 | Refresh onboarding, agents, tools, and usage telemetry | P1 | ✅ DONE | Terminal-only PR status, current bootstrap/counts, complete 14-skill discovery, honest usage checkpoints, and focused regressions pass |
| MAINT-008 | Compact CI, maintenance controls, and agent entry paths | P0 | ✅ DONE | Four-lane workflow, truthful `PR Gate`, native Codex Git/GitHub lifecycle, and retired unsafe wrappers are merged |
| LIB-PRO-001 | Remediate the historical professional library audit without repeating completed maintenance | P0 | ⏸ SUPERSEDED | T0 and R1-R8 remain historical evidence; later direct public-route replay reopened the release hold under LIB-PRO-003, so this row is not a current professional-readiness claim |

### Maintenance evidence captured 2026-08-07

- Git object database and transferred sample data are intact; local and remote `main` both point to `fa854e0f`.
- Inherited worktree: 73 modified tracked files plus 47 untracked files before session startup; 70 Python diffs are AST-equivalent formatting changes.
- Final release preflight: 5,159 Python tests passed, 3 skipped, 6 deselected; 336 FastAPI and 146 React tests pass. A clean built-wheel environment independently passes 5,120 tests, 41 skips, 6 deselections, and packaged CLI workflows.
- Repository release gates were green before PR #676 was safely merged. GitHub CLI/SSH, Colima, and Docker are recovered. React's 17.74% statement coverage remains an accepted stabilization risk outside this maintenance scope.
- Canonical validation is 28/28 checks, 22/22 audit readiness, 100/100 health, and 96% parity. Feedback is 22/23 resolved; only the existing tester-output recurrence watch remains open.
- MAINT-005 checkpoint `6f119132`: direct tests now cover 60/60 routes; parity is 96%. The live 153-beam import → auto-design → 3D editor → dashboard path passes with no new browser warnings.
- Runtime/product repairs from the browser sweep: the launcher selects Node 24 from `.nvmrc` and kills listeners only; canonical compliance utilization replaces misleading `Mu/Mu_lim`; imported spans are rounded; dashboard and BOQ steel totals agree.
- MAINT-005 export actions remain validated. ADOPT-001 Packet F later bound the tracked 153-beam dataset and actual geometry to a reproducible BOQ record: 1,928.49 kg steel and 48.7319 m³ concrete. The older 2,663.4 kg / 114.8 m³ checkpoint is superseded because it was not dataset- or calculation-identity-bound; see `docs/verification/bundled-sample-boq-evidence.md`.
- Release automation now selects `.nvmrc` Node 24, evaluates reclaimable macOS memory, and installs wheel `[dev]` dependencies for isolated verification. `./run.sh release preflight 0.21.7` reports READY TO RELEASE with zero warnings.
- GitHub CLI API and SSH auth now pass end to end. Colima's stale transferred-disk lock was released only after Lima confirmed the VM was stopped; the existing VZ disk was preserved and Docker is healthy.
- Docker release preflight passes with 5,158 Python tests, 8 skips, 6 deselections, and a Node 24 React production build. That evidence was merged through PR #676.
- Low-token policy checkpoint `6e8e4a31` defaults Codex to Terra/medium, disables Fast mode, caps subagents at two, replaces full-history handoffs, and adds a ninth canonical quick check.
- Authenticated analytics showed 1,858 turns in the one-month view: 1,065 GPT-5.5, 635 Sol, 96 Luna, 43 Terra, and 19 older models. On 2026-08-10 the user confirmed Luna is unavailable; the checked-in picker now starts on Terra and approval-gates Sol.
- MAINT-007 removed the default `gh pr view --web` side effect from `./run.sh pr status`; browser opening now requires `--web`. Session checkpoints record model, reasoning, elapsed time, parent/subagent counts, optional dashboard values, verification, and Git state without estimating tokens or cost.
- MAINT-007 closeout: 32 focused regressions, Ruff/Black, quick 9/9, full 29/29, audit 22/22, and health 100/100 pass; folder indexes and the 282-document global index are current.
- PR #676 was safely squash-merged and synchronized; clean MAINT-008 baseline commit is `755ac9fb`.
- MAINT-008 skills lane: all 14 skills have valid frontmatter and current commands, `skill_tiers.json` is the single catalog, registry routing/counts validate, the four-layer architecture checker is green, missing API discovery fails closed, release verification selects exact artifacts, and evolution proposals stop below 15 collected sessions.
- PR #689 was safely squash-merged at `b611f6b3`; Packet A PR #690 was merged at
  `ce3a2c5b`, and ruleset `11390214` now requires its passing `PR Gate`.
- Packet B maps the 13 superseded workflow signals, removes those files, and
  retains `fast-checks.yml`, weekly/manual `nightly.yml`, corrected `publish.yml`,
  and `deploy-docs.yml`. No release or publication was run.

### Recovery progress

- Recovery checkpoint `b28ee4e3` is pushed on `task/MAINT-001`.
- Python editable metadata/module version repaired to v0.21.6; Node 24.19.0 installed keg-only and React passes 139 tests, lint, and build on it.
- Quick canonical gate is 8/8 green; import validation resolves all 3,248 scanned imports.
- MAINT-001 is complete. Commit `242ba8ce` removed the empty-link inputs, replaced the crawler-blocked pricing URL, and pinned Ruff 0.15.8 across active install surfaces; all PR #676 checks pass.
- MAINT-002 validation: 18/18 live import E2E checks, 153/153 sample beams, and 1,056/1,056 internal documentation links pass.
- MAINT-003 validation: a clean Python 3.11 environment has zero known vulnerabilities; npm dropped from 13 findings to one documented RSC-only advisory. The later final gates pass 5,159 Python, 336 FastAPI, and 146 React tests.

---

## Current Release

**StructLib 0.35.0** is the current public package. The
[current release guide](getting-started/release-status.md) has the exact install
pin and rerun guidance for beams, footings and slabs. The
[publication ledger](getting-started/releases.md#v0350-published-and-verified)
records the matching wheel and source archive hashes and clean PyPI install.

See the [session brief](planning/next-session-brief.md#current-boundary) for
the next onboarding and practitioner work. The
[product vision](planning/democratization-vision.md) and
[architecture roadmap](architecture/unified-architecture-v1.md) retain the
longer-term direction.

### Release Roadmap

Historical milestone labels are retained below. Use the release ledger for
publication state.

| Version | Focus | Status | Key Deliverables |
|---------|-------|--------|------------------|
| **v0.19.1** | AI Tools + UX | ✅ DONE | Dashboard insights, code checks, ExportPanel, rebar suggestions |
| **v0.20** | V3 Foundation | ✅ Released (v0.20.0) | Batch design React UI, compliance checker, cost optimizer, 86 API tests |
| **v0.21** | React UX + Library Expansion | ✅ Released (v0.21.0) | Editor-centric UX, BeamDetailPanel, FloatingDock, PDF export, load calc, BOQ, torsion |
| **v0.21.4** | Stabilization | ✅ Released (v0.21.4) | CostProfile fix, float sanitization, footing API, bearing check, torsion shim |
| **v0.21.5** | Test Coverage & Regression Prevention | ✅ DONE | Golden vectors (42+), contract tests (18), 99% branch coverage |
| **v0.21.6** | API Quality & Introspection | ✅ Released | check_code(), show_versions(), OpenAPI freeze, limitation docs |
| **v0.21.7** | Security Hardening | ✅ READY FOR RELEASE | Input validation, error sanitization, packaging gates, CI hardening |
| **v0.21.8** | Performance & Property Testing | 📋 PLANNED | Benchmarks, Hypothesis, performance baselines |
| **v0.22.0** | Stabilization Release | 📋 PLANNED | API naming convention (Batch 3), provenance, SP:16 verification |
| **v0.23** | Bounded IS 456 slabs + footing completion | ✅ ALPHA RELEASED | Case-qualified development preview; professional review remains a final stable/engineering-use gate |
| **v0.24** | Multi-Code Infrastructure and bounded IS 456 external preview | ✅ NORMAL SOFTWARE RELEASED | `v0.24.0` contains accepted S0/B0/F0/R0 and the cumulative audit; normal distribution does not claim stable API, complete IS 456, or professional approval |
| **v0.25.0** | LIB-2 intent/readiness and LIB-5 delivery | Released | [Published bounded scope](getting-started/releases.md); not an ACI release |
| Unassigned future version (former v0.25 proposal) | ACI 318-19 Beam | Proposed; not selected by current quality work | ACI beam flexure + shear and independent evidence need a separately selected scope/version |
| **v1.0** | Production Multi-Code | 📋 PLANNED | IS 456 complete, ACI 318 beam+column, EC2 beam, API stability guarantee |

### React migration status

| Feature | React | API Ready | Priority |
|---------|-------|-----------|----------|
| Single beam design | ✅ | ✅ | Done |
| CSV import (40+ cols) | ✅ | ✅ | Done |
| 3D visualization | ✅ R3F | ✅ | Done |
| Export (BBS/DXF/Report) | ✅ | ✅ | Done |
| Dashboard insights | ✅ | ✅ | Done |
| Rebar suggestions | ✅ | ✅ | Done |
| **Batch design UI** | ✅ | ✅ streaming.py | Done |
| **Compliance checker** | ✅ DesignView panel | ✅ insights.py | Done |
| **Cost optimizer** | ✅ DesignView rebar | ✅ canonical flexure/shear/cost service | P1 PR #853 — real fields/decisive inputs implemented; hosted FastAPI repair rerun pending |
| **AI Assistant** | -- | Partial | ⏸ Deferred |
| Learning center | -- | -- | 🟢 Low |

### v0.21 Remaining Items (Library Expansion)

| # | Task ID | Feature | Status |
|---|---------|---------|--------|
| 7 | TASK-520 | Report/3D Test Coverage | ✅ DONE (71 new tests) |
| 8 | TASK-521 | Beam Rationalization | 📋 [→ v0.22.0] |

> v0.21 React UX Overhaul (TASK-522–528, all ✅) and Library Expansion items 1–6 (TASK-514–519, all ✅) archived to [tasks-history.md](_archive/tasks-history.md).
> Detailed specs: [next-phase-improvements-plan.md](planning/next-phase-improvements-plan.md) Part 2.

---

## Active

| ID | Task | Owner | Status |
|---|---|---|---|

The [current brief](planning/next-session-brief.md) identifies the next
maintenance packet and open draft reviews. The dated notes below retain
earlier lanes and installed-host evidence boundaries.

**Historical development device — 26 September:** the owner was working on the Mac.
Mac main was synchronized to GitHub `6b71d7cf` before
`MAINT-MAC-2026-09-26`. Continue from the merged maintenance head on a fresh
task branch. Preserve the Windows checkout/edit and all older worktrees;
GitHub remains the shared history and each task branch has one writer device.

**26 September ETABS access note:** the
[offline plan](planning/xll-product/etabs-design-workflow.md#temporary-etabs-access-hold--2026-09-26)
recorded a hold on fresh captures and installed force/station qualification.
It retained preparation of physical member/support intent and ULS/SLS roles
against saved evidence. Use the [current brief](planning/next-session-brief.md#current-boundary)
for the latest access state.

`LIB-QUALITY-INTEGRATION-001` merged in [PR #997](https://github.com/Pravin-surawase/structural_engineering_lib/pull/997)
at `b3ceb2c9` after required hosted run `35429312577` passed. Its accepted batch,
generated-depth and shear-schedule fixes and both original histories are
preserved by this topology integration. The [acceptance](verification/library-quality-integration-acceptance.json)
retains its own cumulative Python/FastAPI/repository evidence boundary.

`ETABS-API-GUIDE` implements the owner's new first step: a version-bound
catalogue of all installed ETABS interface methods, matching help topics,
object navigation/defaults and reusable workflow recipes. Every agent uses
`./run.sh etabs-api` through the existing API discovery skill and
[integration guide](guides/etabs-api-integration.md). The catalogue is metadata;
new installed operations still need scoped qualification.

`ETABS-API-READINESS` completes the [API knowledge handoff plan](guides/etabs-api-integration.md#completion-plan-and-current-knowledge-boundary)
with a complete interface coverage map, procedures linked to source,
tests and evidence, project setup checks and step/blocker update rules. Its
[acceptance](verification/etabs-api-readiness-acceptance.json) keeps every-method
discovery separate from live qualification; frozen delivery verdicts are external.

`BEAM-PROVISIONAL-REVIEW` is complete in PR #995: persistent assumptions,
separate core/provisional review, automatic Excel refresh and R01–R12 installed
acceptance. This implements the owner policy and shared-input needs recorded by
the earlier `BEAM-NEXT-WORK-PLAN`, `BEAM-ASSUME-AND-CONTINUE` and
`BEAM-DATA-REQUIREMENTS` packets; their historical scopes remain unchanged.

`BEAM-C0A-SOURCE` is complete in #996. `BEAM-C0A-TOPOLOGY` is complete in
[PR #998](https://github.com/Pravin-surawase/structural_engineering_lib/pull/998)
at `9c75e568`, with required hosted run `35433982136` successful:
[step plan](planning/xll-product/etabs-design-workflow.md#active-implementation-beam-c0a-topology--2026-09-19)
and [receipt](verification/beam-c0a-topology-receipt.json). Independent source and
geometry replay retains 20 requested members: 12 clear reference lengths, three
noncollinear meshes and five incomplete endpoint envelopes. Combined source
sampling covers all 25 stories and 13 sections. Use the searchable `topology`
recipe; physical support behavior and member purpose remain project decisions.
Next: offline preparation of ledger-bound physical intent and ULS/SLS roles.
Native-unit force/station installed qualification waits for ETABS access.
C0c and independent corpus gates remain open; PF9 stays deferred to project end.

`ETABS-BOUNDED-ACQUISITION` implements lightweight Excel connection through a
separate model-overview contract, explicit source-bound detailed loading,
and requested-object force reads with caller row budgets. The
[data-flow and acceptance record](planning/xll-product/etabs-design-workflow.md#bounded-acquisition-and-excel-data-flow--2026-09-10)
explains external snapshot storage, in-memory review and explicit member-sheet
writes. The current 100,000-row/1,000-member/64 MiB envelope remains unchanged.
Native units and selected-load semantics remain the next C0a work; this packet
does not extend beam-design support. Exact delivery facts remain external.

`ETABS-API-LIFECYCLE-MAP` adds repeatable full-interface discovery and an
[API lifecycle and efficiency map](planning/xll-product/etabs-design-workflow.md#api-lifecycle-and-efficiency--2026-09-10).
Static inspection accounts for 1,343 installed methods; it does not qualify
their behavior. The acquisition packet implements the first C0a connection
boundary; workload planning remains. D/E later promotes the existing owned-copy harness operations into
typed open/save/run/design/exit services. Current-model operations remain
unchanged; delivery/check facts are recorded externally.

`BEAM-SECOND-MODEL-INVENTORY` implements bounded read-only discovery and records
a second building's inventory and twenty-frame definition sample. The
[observations and next work](planning/xll-product/etabs-design-workflow.md#second-model-observations-and-revised-next-work--2026-09-10)
add native N-mm units, response-spectrum scope, releases, modeling-aid
classification and malformed display-selection evidence to C0a acceptance.
No force extraction or additional beam-design support is qualified.

`BEAM-MODEL-COVERAGE-PLAN` (PR #985) extends the plan beyond the retained
153-beam building. The
[coverage matrix and packet gates](planning/xll-product/etabs-design-workflow.md#model-coverage-and-future-issues--2026-09-10)
own twenty model/issue classes, independent corpus/holdout acceptance and
future-issue intake. WP10/WP11 A/B and static API discovery are merged through
PR #984. Next implementation: C0a source/topology and model intake, C0b core
review, then C0c named engineering subprofiles. Planning content is complete;
its exact delivery state is external. Broader design support remains unqualified.

`LIB-PRO-012-S0-P0-SAFETY-CLOSURE` and its required post-merge repair are
accepted. Repair PR #878 reviewed candidate
`1485da58297379a65882be7e4be8a23d6d86117d` and merge
`49c2fe4553e923a7433ca0a5fa28ea364956ae30` share exact tree
`704190f7322b8c29bc4a85036d7ade54d355f306`; hosted run 33088194292 passed all
required changed-path checks. The current exact-wheel A0 replay confirms that
unused `rebar_layers`, unsafe BBS/DXF span fallback, coercion, and extra fields
remain fail-closed without changing valid beam, torsion, BBS, or engineering
`FAIL` outcomes. The public `0.24.0a1` artifacts predate S0 and remain a
separate held artifact identity.

`LIB-PRO-013` owns the whole-library renewal audit. Its
[master plan](planning/lib-pro-013-whole-library-renewal-audit-plan.md) defines
the truth freeze, audit-of-audits, external-user/API, engineering-evidence,
application, package/dependency, test, Git/CI/release, agent/skill/automation,
efficiency, retention, and peer-comparison lanes. The consolidated
[A0 audit](verification/lib-pro-013-a0-renewal-audit.md) completes the initial
read-only universe through C2 at exact source `49c2fe45...` / tree
`704190f...`: all 42 Section 7 domains are owned and disposed, 16 deduplicated
findings are routed, and no new current-source P0 was reproduced. The plan and
audit were read-only at that snapshot. A0 PR #879 subsequently merged as
`db6905c3` with exact final-candidate/merge tree `ee28473e`. The
[owner sequencing decision](verification/lib-pro-013-owner-sequencing-decision.json)
now authorizes B0, then F0 and R0 after their dependency gates. The derivative
[A0 execution plan](planning/lib-pro-013-a0-execution-plan.md) groups the
15–24 engineer-day audit into four evidence passes inside one read-only
session, branch, candidate, PR, and hosted cycle. Professional review is not an
intermediate programme gate. The newer owner decision keeps one practicing-
engineer review deferred until the owner declares the intended library
complete; R0 integration alone does not trigger that review.

`LIB-PRO-012` remains the remediation specification and scope authority. S0
closes the mapped beam/detailing/BBS, torsion, column, typed-input, identity,
and existing REST v1 safety boundary. A0 routes common/canonical/downstream
contract convergence to B0, family construction/facade convergence to F0, and
documentation/generated/package/cumulative artifact/evidence closure to R0.
Packets C-E are integrated through B0 candidate `96d7cc93...` and merge
`44ef7bc4...`, with exact shared tree `12a6f683...`; PR #880 and hosted run
`33100194911` passed every required changed-path check. The strict canonical
Python beam contract is frozen, exact v1/v2 parity passes, named downstream
consumers fail closed without partial artifacts, the final focused selection
passes 451 cases, the post-hook invalidated-path replay passes 416 cases, and
the source-free B0 wheel `25eacdd7...a803942f` passes the 29-case UAT with 15
registered CLI commands. F0 Packets F1-F3 are accepted through PR #882 at
merge `59ef74c0ad44da6c313a2ca943c7362158230f38`, tree
`295c7a61d6781a749796e015e58a1fc38b4fc20f`: 13 frozen facade route/contract classes have strict grouped
construction, common typed result/error semantics, generated schemas and
compatibility ownership, and valid/invalid exact-wheel recipes. The 143-case
focused owner/golden/publication selection and the exact wheel
`797dfd9a...d73f78f` pass without changing the accepted B0 owners. The
immutable candidate passed its hosted cycle and merged unchanged. The separate
Windows source-lane rebind receipt is integrated through PR #883 at merge
`879d32ca...`, tree `c7ebc826...`. R0 Packets G-I are accepted through PR #884
at merge `b1ba36e3...`, tree `81854f06...`:
13 generated cookbook journeys, 28 advertised Python/CLI entries, zero unowned
promoted request fields, 7,165 broad Python and 526 FastAPI tests, and the
source-free wheel `53e0485b...c39d4` pass. The immutable candidate passed its
hosted cycle and merged unchanged. Exact `v0.24.0` was subsequently published
as the normal software release; this does not retroactively make release an
F0/R0 gate, and the single engineer review remains deferred until the owner
declares the intended library complete. Shared
validation, facade, result, manifest, generated API, documentation, task, and
session owners remain single-writer surfaces.

`LIB-PRO-014-POST-R0-CUMULATIVE-AUDIT` audited the exact 30-commit, 244-file
delta from public tag `v0.24.0a1` (`71b70652...`) through accepted R0 merge
`b1ba36e3...`. The engineering/facade replay found no calculation-owner,
golden-outcome, supported-family, or contract defect. Two main-process control
defects were confirmed and repaired at their roots: stale/masked API inventory
counts, and a full-stack launcher that bypassed the worktree-aware Python
runtime. The changed Python selection passes 1,050 tests, changed FastAPI
selection passes 200, React passes lint/283 tests/build, all 13 family journeys
  and 18 canonical beam checks pass, and the real browser/default-beam/BBS route
  plus full-stack start/stop journey pass. PR #885 merged unchanged at
  `e7956f78...`, tree `78494828...` after required hosted checks passed. The
  audit's Alpha-version recommendation was superseded by the owner's later
  exact `v0.24.0` normal-software-release decision.

`RELEASE-0240-STABLE-SOFTWARE` is the active single-writer release task. It
separates a normal final package version from stable-API, professional,
engineering-use, and construction-use claims; retains the Beta maturity label;
and records broader library development plus one cumulative practicing-engineer
review as still in progress. Local wheel `64343a33...40d1` and sdist
`32fb86a0...322c` pass Twine, clean import, CLI, 29/29 exact-wheel UAT cases,
28 advertised entries, and 13 family-facade entries. Immutable candidate,
hosted checks, exact authorization, TestPyPI, unchanged merge, tag, publication,
and public verification remain.

The [LIB-PRO-013 Windows evidence lane readiness receipt](verification/lib-pro-013-windows-evidence-lane-readiness.json)
records `READY_FOR_FUTURE_WINDOWS_EVIDENCE_SETUP_ONLY` at exact B0 merge
`44ef7bc4...`. The task-owned
[F0 rebind receipt](verification/lib-pro-013-windows-f0-rebind-evidence.json)
is integrated through PR #883 at merge `879d32ca...` and proves the separate
linked Windows worktree and repository-local Python source binding at accepted
F0 merge `59ef74c0...`, tree `295c7a61...`. It ran no R0, Excel, ETABS,
workbook, model, calculation, or engineering acceptance. R0 did not open or
mutate that protected future application-evidence lane.

The owner removed the fixed documentation-count limit. `check_docs.py` now
reports the active count only as an informational inventory; canonical topic
ownership, duplicate search, append-first updates, metadata, lifecycle, index,
and link checks remain enforced. The deprecated `--budget` spelling is a
non-failing compatibility alias for `--inventory`.

`MAINT-0136` is locally complete through its exact authorized cleanup boundary.
Phase 1 PR #874 merged at reviewed head `37b36785`; Phase 2A removed the exact
30-cache manifest, Phase 2B-R proved the owner-only Google Drive recovery
package, Phase 2B-W retired exactly 63 worktrees without force, and Phase 2C
removed exactly four local and two matching remote branches. The consolidated
successor preserves every frozen commit and is reconciled with merged
`origin/main` without rewriting history. No Phase 2D was defined and no further
branch, worktree, archive, tag, Codex-ref, protected-source, or alias deletion
is authorized by this closeout. Hosted publication and merge of the immutable
consolidated candidate are the external completion gate.

`RELEASE-SMOOTH-001` is the active release-control task. It converts the
`v0.24.0a1` delays into a single-candidate next-release flow: fail-fast final
metadata validation, one bounded post-review packet, clean candidate citation
state, no broad pre-mutation suite, and public identity-only verification with a
bounded propagation retry. It does not select, authorize, tag, or publish a new
version. The focused local release-control batch is green after one exact stale-
expectation repair, and the one quick gate passed 10/10. Only impact-mapped PR
checks remain. Stable/engineering-use wording, INDIA-4 qualified review,
professional approval, later scope, and cleanup remain separate held decisions.

`INDIA-3-IS13920-M0` merged through PR #869 at `b85d514e` with exact
candidate/merged tree `8a45afa4`. Beam, rectangular-column, and directional
joint contracts are accepted only as bounded source-aligned software. The
[status clarification](verification/lib-pro-009-is13920-status-semantics.json)
records replay `PASS` separately from beam `NOT_EVALUATED`, the bounded column
benchmark `PASS`, and the represented joint check `FAIL`. Every family retains
`qualified_review_required=true`; IS 13920 wall/foundation, IS 875/1893,
INDIA-4 review, release, and professional use remain held.

`LIB-PRO-006` merged through PR #851 at `2d6df18e`. It confirms the practical
10 m x 4 m audit arithmetic and fail-closed footing-detailing `HOLD`, adds a
maintained runnable example and explicit builder, exports the workflow from the
package root, promotes one deterministic governing reason, and separates
component/composed-workflow discoverability from tool eligibility.

`LIB-PRO-007-G0` merged through PR #852 at `a6d47a85` and freezes the successor
product boundary before any additional engineering scope. P1 repairs the
outcome-changing cost optimizer; P2-P4 close
the selected beam-bar, footing-anchorage, and explicit-action gravity gaps; P5
freezes one hash-bound ETABS exported-data snapshot; P6 proves identical
Python/REST/React/Excel results; P7 converges compatibility only after canonical
destinations work. It does not require every library helper to become an HTTP
route and does not authorize a broad legacy deletion.

`LIB-PRO-007-P1` merged through PR #853 at `9119cadc`. It applies exact material grades, effective-depth basis,
section grid, utilization threshold, unit rates, factored shear, and supplied
stirrup area. It rejects infeasible shear and unsupported objectives, derives
all response engineering fields from the stable result, and preserves the
explicit boundary that stirrup mass is not part of the current cost quantity.
PR #853's first hosted run exposed and repaired one integration defect:
an infeasible optional smart-cost search now preserves the canonical beam
`FAIL`, returns no cost advice, and publishes an explicit warning. All required
hosted checks passed on the repair head before the unchanged tree was merged.

`LIB-PRO-007-P2` merged through PR #854 at `e4d86d13` with exact
candidate/merged tree `305d2165`. It adds an explicit bar-selection and
source-referenced supplied-bar basis, corrects clear-spacing truth and boundary
rounding, and proves calculated-demand `HOLD`, inadequate supply `FAIL`, and
complete bounded `PASS`. The maintained open-hall example recommends bars but
remains `HOLD` because no project bar schedule is supplied.

`LIB-PRO-007-P3` merged through PR #855 at `0ea3e2d4` with exact
candidate/merged tree `d3e3e9a3`. It fixes the shared standard U-hook anchorage
value, adds an exact unrounded straight-plus-bend/hook evaluator, and extends
the isolated-footing package, gravity, and REST contracts with explicit
approved geometry. Supported straight, 90-degree bend, and U-hook vectors
reach decisive `PASS` or `FAIL`; missing or unsupported arrangements remain
`HOLD`.

`LIB-PRO-007-P4` merged through PR #856 at hosted commit `426d401b` with exact
merged tree `a5b01272`. It accepts only
caller-assigned full-span wall/beam line, beam point, and supported slab-area
actions with unique source identity, reference, case, units, destination, and
basis. Each action receives source/destination ledger entries and exact
reconciliation; no IS 875 generation, lateral action, or destination inference
is added.

`LIB-PRO-007-P5` merged through PR #857 at hosted commit `6d533b6f` with exact
merged tree `d3bbaeb2`. It converges separate lossless ETABS geometry/force CSVs, EDB/E2K
identity, selected-table archive hashes, units, local axes, one exact result
selection, stable ETABS `UniqueName` member IDs, and exhaustive `ACCEPTED` /
`APPROVED_EXCLUSION` / `BLOCKED` source-row dispositions into one deterministic
snapshot. Only an accepted snapshot emits existing canonical beam requests.
Manual table export remains valid when the trial API is unavailable. Live
At P5 closeout, live ETABS control, EDB parsing, analysis changes,
save/write-back, P6/P7, INDIA-3 engineering, release, and professional approval
remained held.

`LIB-PRO-007-P6` merged through PR #858 at hosted commit `6cb47221` with
reviewed candidate `9647fedd` and exact candidate/merged tree `d2b3efa3`. It
repairs the project-batch loss of a derived effective-depth
basis, then proves both P5 fixture beams preserve normalized input identity,
canonical result identity, governing status, and issues across Python, REST,
React, and Excel. React now rejects envelope/evidence identity disagreement and
stales retained results when imported source metadata changes. The maintained
gravity example preserves its workflow-result hash, governing `HOLD`, and issue
identity through Python, REST, and React. No transport receives a structural
formula; Excel is not expanded into a gravity calculator.

`LIB-PRO-007-P7` merged through PR #859 at hosted commit `823b3989`, with
reviewed candidate `c9589815` and exact candidate/merged tree `e5b1e9ee`. Its
deterministic ledger reconciles all 620 live root/service/legacy
facade projections, records exact canonical object or namespace-symbol owners,
and accounts for maintained callers with no ambiguous route. Maintained source,
scripts, examples, and current documentation use canonical owners or the
deliberately supported package-root facade. The four older ETABS helpers remain
`HELD_COMPATIBILITY` and cannot be described as accepted P5 snapshots. No
public export/signature/file is removed, no retirement candidate is activated,
and no second structural calculation path was found.

`LIB-PRO-007-M0` merged through PR #860 at hosted `3e979687`, from reviewed
candidate `eb92db48`, with exact candidate/merged tree `f673e604`. The
cumulative Python suite passed 6,934 tests, FastAPI passed 491, React passed 283
plus lint/build, architecture/import/parity were green, and exact wheel
`0a42d90e…347ca` passed source-free tests, transport identity, CLI flows, and
all 29 negative-UAT cases. The production website loaded catalogue 1.3.0,
recalculated quick beam with a changed calculation identity, and ran the
maintained zero-residual gravity example with truthful `HOLD 6 / PASS 5`.
Frozen quick/full/hooks, session end, and all required hosted checks passed
before the unchanged candidate tree merged.

`MAINT-0134` assigns cross-agent policy to `AGENTS.md`, composes Claude
through `@AGENTS.md`, keeps a concise standalone Copilot baseline, retires
legacy executable routing, requires exact scoped-rule projection parity, and
validates session/runtime/governance semantics. PR #850 is merged at the exact
`69c09cc7` base used for LIB-PRO-006.

`MAINT-0133B-PACKET-A` merged through PR #848 at `f24c3904`. The owner then
selected `INDIA-3-G0` and authorized use of additional local IS-code PDFs under
the existing non-distribution boundary. The durable tracked source boundary
merged through PR #849 at `40aa5864`, and the ignored private library remains
preserved. The older candidate `9c976b1f` is retained but not cherry-picked:
its shared session/task handoff files predate M0 and its base omits the later
product packets. INDIA-3-G0 now runs on fresh branch
`codex/india-3-g0-truth-audit` from exact hosted `3e979687`.

INDIA-2 remains administratively complete within its recorded accepted/held
boundary. The reproduced public-route safety packet and M0 are integrated.
INDIA-3-G0 merged through PR #863 at `c0e34235`: beam, column, and joint each
require a separate repair packet. `INDIA-3-SOURCE-META-R1` merged through PR
#864 at `20b60a04` and corrected only ignored private catalogue metadata while
retaining all 25 documents, 27 aliases, 732 cached pages, six IS 13920
documents, and four standalone amendment copies. `INDIA-3-JOINT-R1` corrects
only the code-namespace SCWB contract and direct tests; it adds no service,
route, React/Excel surface, support promotion, package version, release, or
professional approval.

`LIB-PRO-008` merged through PR #862 at `3bcc3422`: torsion and WebSocket
checking fail closed on invalid or missing engineering inputs; compatibility
scanning uses the Git-maintained source set, the 1,502-caller ledger is current,
and documentation CI owns its freshness; single-loop stirrup geometry rejects
unsupported multi-leg output. Its reviewed and merged trees are equal.

`LIB-PRO-003-A` was accepted and exact-tree merged through PR #832 at
`e7698a63b86d2db6db2f3970871122af1ce562f6`; Packet B was accepted and
exact-tree merged through PR #833 at
`e19b757ccb9922061369a236501f037ec20503ab`; Packet C was accepted and
exact-tree merged through PR #834 at
`027554457c58303f435dc4a9940dc683def22895`. `LIB-PRO-002-G0` was
independently accepted and merged through PR #812 at
`55104e11257937b0a42fb06f931a70b8484cef39`. Packet A was independently
accepted and merged through PR #814 at
`3986935ecb473c1f9d56dec44aeb4218d9192f84`; Packets B-G merged through PR #815
at `fe4ab025419b834c6d0f840e9492c0604ae74201`. Packets I-J are software-
complete. Alpha `v0.23.1a2` was published from tag target `09861d3d` on
2026-08-17; its public wheel is SHA-256 `279b8270…43a9`. Later Gravity/E1
merges are not part of that immutable artifact and require a new version before
any future package publication.

The separately accepted integrated component/gravity program completed A1,
A2, B1, and B2 through PRs #822-#825. Building Gravity Workflow V1 is merged at
`c127e4b2`. E1 then passed its real installed-desktop-Excel journey at exact
candidate `ede01ef4`, including no-recovery open, lossless row reconciliation,
deterministic pane export, stale gating, save/reopen freshness, and clean host
closeout. Cumulative PR #830 merged as `b720119e`; its merged tree exactly
matches the accepted candidate tree. ETABS file/live work and all
write-back/nightly work remain outside E1.

## Up Next

| ID | Task | Agent | Est | Priority | Status |
|----|------|-------|-----|----------|--------|
| F11 | [Member decisions](planning/engineering-verification.md#f11-one-meaning-for-each-member-decision) | Python library | Direct and composed decisions | P0 | [Source exit](planning/engineering-verification.md#f11-member-decision-results) checked across the affected routes. All 106 first reads recorded. |
| F12 | [Connected design](planning/engineering-verification.md#f12-one-consistent-model-across-members) | Python library | Consistent physical model | P0 | [Source exit](planning/engineering-verification.md#f12-joint-continuity-results) checked. All 48 first reads recorded. D13D stays paused. |
| F13 | [Design and selection](planning/engineering-verification.md#f13-verification-before-selection) | Python library | Eligible candidates | P0 | [Candidate checks](planning/engineering-verification.md#f13-candidate-results), [optimisation and reuse](planning/engineering-verification.md#f13-optimisation-results) verified for the stated domains. |
| F14 | [Delivery and regression](planning/engineering-verification.md#f14-one-answer-across-supported-interfaces) | Python library | Compatibility and use | P0 | [Local checks complete](planning/engineering-verification.md#f14-installed-results). Live Windows ETABS and office comparison pending. Release needs separate authorisation. |
| F10 | [Columns](planning/engineering-verification.md#f10-results) | Python library | SE9 and CL01/CL02 | P0 | Verified in source. Preserve both principal minima, 92 C2 disagreements and the independent link checks. |
| F09 | [Serviceability](planning/engineering-verification.md#f09-results) | Python library | P1 and P3 histories | P0 | Verified in source. Preserve the four creep holds and 24 staged failures. |
| F08 | [Shear and torsion](planning/engineering-verification.md#f08-results) | Python library | Physical links and cuts | P0 | Verified in source. Replayed SE8A, 3,390 footing trials, punching and the D12 controls. |
| F07 | [Development and bond](planning/engineering-verification.md#f07-results) | Python library | Anchors and laps | P0 | Verified in source. Rechecked F1–F2, D12D/E, beam and column cases and F06. |
| F06 | [Whole-cage clearances](planning/engineering-verification.md#f06-results) | Python library | Physical paths | P0 | Verified in source. 68 clashing originals, 34 contact controls, 228 additional trials, SE7 and SE9B. |
| F05 | [Verify bar positions and depths](planning/engineering-verification.md#f05-results) | Python library | Placed geometry | P0 | Verified in source for beams, S1, CF1 and FS1. Keep actual layouts and both layer orders. |
| F04 | [Reconcile sizing and supplied resistance](planning/engineering-verification.md#f04-results) | Python library | Rectangular and flanged flexure | P0 | Verified in source. Preserve all 15 area rejections and recheck actual bars. |
| F03 | [Verify section equilibrium](planning/engineering-verification.md#f03-results) | Python library | Force and moment review | P0 | Verified in source. Retain the nominal ceiling, same-load biaxial checks and flange gap. |
| F02 | [Verify the material laws](planning/engineering-verification.md#f02-results) | Python library | Material review | P0 | Verified in source. See F10 for the helix geometry review. |
| F01 | [Trace the rectangular section basis](planning/engineering-verification.md#f01-results) | Python library | Section review | P0 | Verified in source. Retain 1,980 sizing controls and all failures for F04. |
| APP-01 | Batch interruption and polling repair | Mac maintenance | Completed | P1 | ✅ Merged in [#1135](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1135). |
| SETUP-01 / SETUP-02 / DOC-02 | Partial extras, spaced interpreter paths, and dependency guidance | Mac maintenance | Completed | P1 | ✅ Merged in [#1136](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1136). |
| RELEASE-READY-032 | Excel setup, installed floor quickstart, footing rerun guidance, supplied reinforcement safeguards and floor result traceability | Release integration | Completed | P1 | [#1139 merged](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1139) after #1137 and #1138. [Scope and sequence](planning/next-session-brief.md#next-work) |
| FLOOR-REVIEW-032 | Qualify prepared CSV/XLSX and synthetic paired floor review on the retained 0.32.0 archives | Release qualification | Completed | P1 | Both installed profiles passed. The public wheel also replayed prepared CSV review, Excel preview/review, and formula rejection. [Publication ledger](getting-started/releases.md#v0320-published-and-verified) |
| PKG-ONBOARDING-032 | Verify the package landing page and executable first example | Package maintenance | Completed | P1 | The published 0.32.1 PyPI description shows the first beam example. A clean install using the released wheel passed that example. [Publication ledger](getting-started/releases.md#v0321-published-and-verified) |
| POST-032-VERIFICATION | Align the tested and audited FastAPI dependencies and qualify named ETABS worksheets | Release verification | Completed | P1 | [#1145](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1145) aligns dependency resolution. [#1146](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1146) exercised the named worksheets and invalid inputs from both 0.32.0 archives. |
| FLOOR-DEMO-EXPLAIN | Explain skipped members and support a local floor review | Floor demo | Completed in source | P1 | The synthetic demo shows member reasons. [#1147](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1147) adds a single-operator local workbench and a status-only summary. |
| POST-032-PACKAGE-FIXES | Refuse empty design reports and verify retained draft release assets before recovery | Release verification | Completed | P1 | The exact 0.32.1 installed replay verified the HTML and JSON refusal from [#1148](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1148). [#1149](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1149) added the draft asset check. The 0.32.1 release recorded offline recovery and matching public downloads. [Publication ledger](getting-started/releases.md#v0321-published-and-verified) |
| FLOOR-REVIEW-TRIAL | First-use evidence for the beam and prepared-floor exercises | Practitioner review | Unscheduled | P1 | [#1150](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1150) verified the pinned floor downloads. [#1151](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1151) repaired the beam link and rehearsed the exercises. The [exercise guide](guides/first-use-trial.md) is available. Four independent outcomes remain unrecorded. |
| FLOOR-REVIEW-PILOT | Compare an authorized native ETABS export with a same-revision office Excel review | Installed-host review | Waiting for access | P1 | The [real-floor comparison](planning/next-session-brief.md#current-boundary) requires Windows and ETABS access, a matched model/export/Excel revision, and agreed stations, signs, units and tolerances. |
| NEXT-PACKAGE-GATE | Qualify and publish the frozen 0.32.1 wheel and sdist | Release verification | Completed | P1 | Recovery, installed profiles, corrective replays and public downloads passed. [Publication ledger](getting-started/releases.md#v0321-published-and-verified) |

### Earlier delivery and installed-host queue records

| ID | Task | Agent | Est | Priority | Status |
|----|------|-------|-----|----------|--------|
| ETABS-EXCEL-BEAM-W2-BASELINE | Freeze and implement the complete read-only beam/model topology, result-provenance, and independent-frame-analysis feasibility contract before any optimization or write-back | Main Agent | one local contract packet plus separate Windows acceptance | P1 | ✅ COMPLETE — PR #898 merged exact reviewed candidate `57f53d48...` as `f1873e7b...`, tree `bb20ba0c...`. Direct/REST/all seven Excel tables and 3,626,096 canonical bytes reconcile baseline `d4c28586...` with 3,502 stations while model identity/lock/units/selection remain exact. `HELD_NOT_SUPPORTED`, no-analysis/no-model-mutation, and professional-review holds remain. |
| ETABS-W3-MASTER-PLAN-AUDIT | Freeze the dependency-ordered W3 data, audit, surrogate, optimization, ETABS-reanalysis, Excel and professional-evidence programme plus the guarded next-machine handoff | Main Agent | one planning/audit packet | P1 | ✅ ACCEPTED — PR #900 merged as `69399777b3ccdf9eb678ec567ab8a5c616959132`, tree `cc1f6528abce3c3a4532d8ad3c1a7b3dc852c71a`; owner authorized the bounded W3 campaign |
| ETABS-EXCEL-BEAM-W3A-DEMAND-CONTRACT | Freeze versioned availability, load-pattern/case/combination, analysis-status/result-selection, same-row beam-action, scenario, envelope, governing-reference, paging and canonical-hash contracts before design expansion | Main Agent | one read-only contract packet; installed getter evidence separate | P1 | ✅ ACCEPTED — PR #901 merged unchanged as `b7351bb5...`, tree `b895008b...`; 34 focused W3A/W2 tests plus local and hosted gates passed; no ETABS/Excel/COM/design/solver/optimizer activity |
| ETABS-EXCEL-BEAM-W3B-INSTALLED-GETTER-SIGNATURES | Audit the accepted W3A getter candidates against installed ETABS 23.3.1 assembly/type-library/generated-wrapper identities without creating COM or opening ETABS/Excel | bounded Windows evidence owner | one static evidence packet after accepted/merged W3A | P1 | ✅ ACCEPTED — PR #902 merged unchanged as `94c058f10...`, tree `a9337705...`; all 15 installed signatures are proved against ETABS 23.3.1.4563/comtypes 1.4.16 with no COM/SapModel call; W3C must use `GetTypeOAPI_1` and block nonblank linear-static initial cases |
| ETABS-EXCEL-BEAM-W3C-CATALOGUE-ADAPTER | Decode only W3B-proved getter shapes into one complete deterministic W3A catalogue while retaining every operation verdict/source identity | Main Agent | one transport-neutral implementation packet after accepted/merged W3B | P1 | ✅ ACCEPTED — PR #903 merged unchanged as `a44bf0c8...`, tree `fb6976c3...`; 24 focused tests plus local/hosted gates passed with no COM, ETABS, Excel, REST, analysis, selection or model mutation |
| ETABS-EXCEL-BEAM-W3D-LIVE-CATALOGUE | Extract one complete live read-only catalogue and linked same-row demand snapshot, reconciling direct/REST hashes with unchanged model, lock, units and selection | bounded Windows evidence owner | one live acceptance after merged W3C, plus evidence-backed narrow repairs for proved installed sentinels | P1 | ✅ ACCEPTED — R1/R2 merged through PRs #904/#905; final W3D PR #906 merged as `d0cc95bf...`, tree `56acf7ea...`. The complete catalogue (`d44e6b89...`) and demand snapshot (`7c1a4e21...`) reconcile direct/REST exactly with unchanged model, lock, units, statuses and selection; all local and hosted checks passed. |
| ETABS-W3-PARETO-SHEAR-REPAIR | Repair the public Pareto optimizer so nonzero shear participates in feasibility/utilization and unknown objectives fail closed | Main Agent | separate candidate after W3D | P1 | ✅ ACCEPTED — PR #907 merged unchanged as `f67c2406...`, tree `d253b003...`; focused 28 Python/FastAPI and 6 React tests, docs 8/8, quick 10/10, normal hooks and every required hosted check passed. Shear changes feasibility/Pareto membership; all scope holds remain. |
| ETABS-EXCEL-BEAM-W3E-AUDIT | Bind strict caller-owned material/detailing/applicability bases to accepted demand and evaluate every signed station through canonical beam checks | Main Agent | one L1 packet after W3D and W3R | P1 | ✅ ACCEPTED — PR #908 merged corrected candidate `07b696df...` as `06285155...`, tree `98dc2abe...`; 53 focused tests and required local/hosted gates passed. Required serviceability BLOCKED propagates; optional unavailable stays visible. No installed reinforcement/serviceability approval. |
| ETABS-EXCEL-BEAM-W3F-FOUNDATION | Freeze model/topology/displacement/reaction contracts, prove installed getter signatures, normalize and accept separately bounded read-only evidence | Main Agent / Windows evidence | L1 then L2/L3, before W3G/H | P1 | 🟢 READ-ONLY ACCEPTED WITH HOLDS — PR #913/#914 accepted 40 getters and exact state preservation. Spring/diaphragm calibration remains blocked; no live repeat is needed for W3G. |
| ETABS-W3G-BEAM-LINE | Pure bounded beam-line solver and independent numerical references | Main Agent / sole Windows writer | W3F predecessor accepted; W3H remains separate | P1 | ✅ ACCEPTED — PR #915 merged as `3a21b626153dcfdb18873b51250f15b02e90328e`, tree `586d3f84ac09848fc48db8161bb2a455835d563e`; 62 focused tests and required hosted checks passed. No installed application access or calibration claim. |
| WORKFLOW-READINESS-CROSS-DEVICE | Repair portable startup, exact-byte validation overhead and shared terminal/gate guidance before W3H | Main Agent / sole Windows writer | bounded maintenance before next engineering packet | P1 | ACCEPTED — PR #916 merge `31fb89c23cd86137f3e20d3ea22aa1d5963a265a`, tree `7a5eac9ee6312fed3b1a6250d6ccaffb690bce31`; originating usage closed. Mac sync and cold speedup remain unproved. |
| ETABS-W3H-CALIBRATION | Exact model-specific beam-line reference comparison | Main Agent / one writer per packet | W3D/F/G accepted; project mapping/context/criteria required for L5 | P1 | L1 comparator accepted through #917; authored benchmarks accepted through #921. Actual-building L5 HELD. Saved mapping #929 and stopped diagnostics #931-#933 do not establish calibration. Correct zero-argument table call also returned CSI 1, disproving the placeholder theory and closing equivalent table API retries for this model/host. Continue saved-source reconciliation, suitability, proved direct getters and only named bounded export gaps. |
| ETABS-W3-WHOLE-PLAN-AUDIT | Audit all W3 dependencies, repeated issues and elapsed evidence; research installed/current CSI API and export alternatives; replace stale sequencing | Main Agent / sole Windows writer | documentation and saved/static evidence only, after #933 | P1 | ACCEPTED — PR #934 merge `f5e425ced924546d1f67d07f17841d0b83bfb68c`; whole-W3 source-first reset. Bounded reconciliation now follows below; no application or engineering acceptance. |
| ETABS-W3-SAVED-BASIS | Reconcile saved input definitions and loads; three candidate matrices; executable audit/criteria gap plan | Main Agent / sole Windows writer | accepted #934; saved bytes only | P1 | ACCEPTED in PR #935 as `349502d3`; saved investigation complete. 225 frame joins, five-case lineage, three NOT_COMPARABLE_AS_IS lines; cover/steel-basis hazards and W3E next packet specified. Actual-building H/I/K/L held. See `docs/planning/etabs-w3-saved-basis-and-criteria.md`. |
| ETABS-W3E-ROOT-CAUSE-FIXES | Correct traced reinforcement defects and preserve material/cover source meaning through real consumers | Main Agent / sole Windows writer | accepted #935; offline software | P1 | ACCEPTED: PR #936 merge `773d9673`, tree `f7d72d3c`; 716 Python, 101 FastAPI, 52 Node, types/architecture/quick/hooks/hosted gates. See `docs/planning/etabs-w3-reinforcement-root-causes.md`. |
| ETABS-W3E-SERVICEABILITY | Strict bounded span/depth and supplied Annex F checks through canonical Python/REST and W3 audit | Main Agent / sole Windows writer | accepted #936; offline software | P1 | ACCEPTED — PR #937 merge `690b2dad`, tree `9166afd6`; strict bounded serviceability and row-bound audit evidence integrated. Direct/long-term methods and actual-building evidence remain held. See `docs/planning/etabs-w3-serviceability.md`. |
| ETABS-W3E-TORSION-DETAILING | Consume verified torsion demands through source-correct longitudinal distribution, closed-stirrup limits and BBS | Main Agent / sole Windows writer | accepted #937/#938; offline software | P1 | ✅ ACCEPTED — PR #939 merged as `07d7c902`, tree `14c6cec1`; 221 focused Python, 68 API, configured types/architecture/docs/OpenAPI/client parity, quick, hooks and required hosted jobs passed. Supported b<=450 mm single-layer rectangular route; wider/multilayer/coupled cases fail closed. No ETABS/model call or project acceptance. |
| ETABS-W3E-SAVED-CANDIDATE-CONSUMPTION | Apply accepted strength/detail/BBS owners to the three saved candidate lines, repair signed-face loss, and freeze aggregate feasibility/hold evidence | Main Agent / sole Windows writer | accepted #939; saved bytes and offline software only | P1 | ✅ ACCEPTED — PR #940 merged as `c5357131`; 107/107 rows independently pass authored 75 mm and computed 75/100/125 mm strength/detailing/BBS feasibility after explicit TOP/BOTTOM projection. Legacy d'=40 blocks 107/107; frozen 150/200 spacing blocks detailing 107/107. Project service/applicability and W3H support/mesh/transfer gates remain held. |
| ETABS-W3-PROJECT-CRITERIA-RECOVERY | Audit current COM/session/optimizer owners and legacy VBA beam/column workflows; define the smallest PID-safe adapter, common candidate evaluator, ETABS design snapshot and owned-copy W3K/L transaction | Main Agent / sole Windows writer | accepted #940; static source/help audit only; separate from LIB-PRO-015 beam capability review | P1 | ✅ ACCEPTED — PR #941 merged as `5aad93b8`; the audit/plan records P0/P1/P2 functions, acceptance gates and effort ranges. No ETABS, COM, Excel, export, analysis/design or model operation occurred. |
| W3-BEAM-SIX-PHASE-MASTER-PLAN | Freeze one human-facing goal and six sequential phases from trusted ETABS acquisition through owned-copy reanalysis and convergence | Main Agent / sole writer | accepted A1/C1 PR #952 and owner phase decision | P0 | 🔄 ACTIVE — [master plan](planning/beam-design-optimization-master-plan.md) owns the phase order, outputs and exit gates. Phase 1 is the only active phase; later-phase code remains retained but cannot advance the programme. |
| W3-BEAM-INTEGRATED-PLAN | Reconcile the merged W3 PID-safe plan with current public beam depth/check defects and freeze one dependency-aware execution sequence | Main Agent / read-only parallel reviewers, sole writer | merged #941 and current `origin/main` | P0 | ✅ ACCEPTED — PR #942 merged as `35ea6b89`; no application/model operation. The long-term amendment below supersedes only future execution order. |
| W3-BEAM-LONG-TERM-PLAN-AMENDMENT | Audit runtime, public API/data, evaluator/search, solver, acquisition and owned-copy risks; update every maintained plan owner | Main Agent / three read-only subagents, sole writer | accepted PR #942 | P0 | ✅ ACCEPTED — PR #943 merged as `3b0d689d`; no ETABS, COM, Excel, export, solver, analysis/design or model call. |
| ETABS-LIVE-G0-ROUTE-GATE | Disable live routes by default and enforce loopback, HTTP/WebSocket auth and operation classification before any COM construction/attach | Main Agent / sole Windows writer | accepted preflight PR #944 | P0 | ✅ ACCEPTED — PR #945 reviewed candidate `aa87fdd03d6728031bf4547f63d835e255a6a98e` and merged as `f7da72bdf837a38e4c07ef6d7a21fb9267804ad5` with exact tree equality; required hosted checks passed. Default live paths remain absent and denied traffic creates no COM side effect. |
| LIB-BEAM-S0-CHECK-TRUTH | Remove hidden effective-depth assumptions and make REST/WebSocket supplied-beam V2 semantics consume supported fields or fail/hold explicitly | Main Agent / sole Windows writer | accepted G0 PR #945 | P0 | ✅ ACCEPTED — PR #946 merged as `f2a5c6f1`, tree `d96a58ed`; shared strict V2 Python/REST/WebSocket semantics, clients, migration evidence and exact-wheel replay passed. The successor audit repaired transverse-grade propagation and strict React result decoding before A0. |
| LIB-PRO-015-D0-D1-BEAM | Add exact-wheel documentation obligations and complete the beam facade reference/examples without changing calculation outcomes | Main Agent / sole Windows writer | BEAM-S0 semantic freeze inside the same milestone | P1 | ✅ ACCEPTED — PR #946 merged as `f2a5c6f1`, tree `d96a58ed`; all nine beam facade operations have generated complete reference/cookbook coverage and valid/invalid/FAIL/HOLD exact-wheel examples. Column documentation remains outside this beam-only slice. |
| ETABS-W3-A0-OFFLINE-SESSION-GUARD | Freeze exact process/runtime/target, getter-only attachment, OS lease/STA broker, model/result freshness and crash-durable evidence through fakes | Main Agent / same Windows worktree lane | accepted BEAM-S0 head for single-writer ordering | P0 | ✅ ACCEPTED — PR #947 merged as `16be0db`; OS-only discovery, runtime/session/checkpoint/freshness/epoch/capability contracts, getter-only state capture, fenced lease, supervised broker, raw-before-decode ledger and atomic evidence verifier pass offline failure injection. No COM/application call; installed attachment remains A1. |
| ETABS-W3-A1-INSTALLED-READONLY-ACCEPTANCE | Prove PID/start-time selected getter-only attachment, runtime/model identity and state/file preservation | bounded Windows ETABS evidence owner | accepted A0 plus separate authorization | P0 | ✅ ACCEPTED — PR #952 merged as `c29a468a`; exact PID/process/runtime/model attachment completed through the supervised getter-only broker. Pre/post state-content hashes are equal, restoration is `VERIFIED_EQUAL`, the model remained locked and its saved bytes were unchanged. The raw model-bearing evidence remains outside Git; non-proprietary proof is in `etabs-w3-a1-c1-installed-evidence.json`. |
| ETABS-W3-B0-CANONICAL-PILOT | Delegate the legacy live pilot to the canonical signed row-bound beam audit | Main Agent / sole writer | A0; installed run unnecessary | P0 | ✅ ACCEPTED — PR #947 merged as `16be0db`; the compatibility adapter delegates same-row signed actions to `beam_audit.py`, maps positive/negative M3 to explicit physical faces and returns typed `HOLD` when provenance is absent. Legacy transport remains disabled/deprecated pending A1. |
| ETABS-W3-B1A-PROJECT-CRITERIA-CATALOGUE | Freeze declared-before-generation project criteria, permitted existing ETABS beam properties, stock, schedule, scenarios, objectives and digests | Main Agent / sole writer | BEAM-S0, B0 and W3A demand contracts | P0 | ✅ ACCEPTED — PR #947 merged as `16be0db`; canonical criteria, permitted existing-property catalogue and bounded reinforcement schedule contracts bind chronology, separate grades, stock, costs, scenarios/objectives and digests. Actual project instance remains held; authored fixtures cannot become project evidence. |
| ETABS-W3-B1B-CANDIDATE-EVALUATOR | Make one signed, layer-aware supplied-beam evaluation the feasibility owner | Main Agent / sole writer | accepted B1A | P0 | ✅ COMPLETE — PR #950 merged at `742719dd`; the accepted batch binds a sealed signed row and exact schedule, recomputes layer-centroid depth, delegates strength/detailing to the maintained supplied-beam owner, independently recomputes quantities/cost, and maps missing mandatory evidence or authored fixtures to `HOLD`. |
| ETABS-W3-B2-OPTIMIZER-CONVERGENCE | Route direct/cost/Pareto through B1B with complete deterministic search semantics | Main Agent / sole writer | accepted B1B | P0 | ✅ COMPLETE — PR #950 merged at `742719dd`; hash-ordered finite traversal retains unchanged B1B evaluation identities across direct/cost/Pareto projections. Budget exhaustion and mandatory-check blocks remain provisional; infeasibility requires complete failed enumeration. |
| ETABS-W3-C0-OFFLINE-ACQUISITION-CONTRACT | Freeze matched-design/export contracts and generic bounded fixtures without claiming an ETABS SQLite schema | Main Agent / sole writer | A0 | P1 | ✅ ACCEPTED — PR #947 merged as `16be0db`; matched concrete-design basis and create-new export manifest bind target/runtime/model/result epoch, requested comparison rows, bounds, hashes and equal pre/post state. Generic fixtures prove zero ETABS/UI/SQLite-parser call; actual schema remains C1/C2. |
| ETABS-W3-C1-INSTALLED-DESIGN-EXPORT-INVENTORY | Acquire one target/runtime/result-epoch design basis, create-new export and actual schema inventory | bounded Windows ETABS evidence owner | A1/C0 plus separate authorization | P1 | ✅ ACCEPTED — PR #952 merged as `c29a468a`; one bounded in-memory concrete-design call, create-new UI SQLite export and getter-only cross-check completed without analysis/save/unlock/input/exit operations. Integrity is `ok`; 160 tables/62,133 rows, 10/10 requested tables and 80/80 fields resolve. The IS 456 beam summary has 3,502 rows, matching 3,502 API result items across 153/153 beams. Comparison values remain `HOLD` under the blocked result epoch. |
| ETABS-W3-C2-OFFLINE-EXACT-SCHEMA-PARSER | Implement the allowlisted parser and diagnostic comparison against C1's exact accepted schema | Main Agent / sole writer | accepted C1 artifact | P1 | 🔄 NEXT — PR #952 accepted the exact schema. Implement offline with zero ETABS/UI call and preserve the result-epoch `HOLD`; current exported values may not be interpreted as fresh comparison truth. |
| MAINT-COMMIT-GATE-CONSOLIDATION | Move complete candidate assurance to one batched PR while reducing ordinary commits to mutation-safety guards | Main Agent / maintenance lane | accepted offline-foundations PR #947; no overlap with installed ETABS evidence | P1 | ✅ ACCEPTED — PR #949 merged as `e6c684a5`, tree-equal to candidate `255d544f`; all 34 former hook capabilities have hosted/guard/retirement ownership, ordinary commits run exactly three mutation-safety hooks, comprehensive assurance runs once on the PR, and the duplicate main-push validation run is removed. |
| ETABS-W3-H0-ROUTE-DECISION | Choose `SURROGATE_ASSISTED`, `ETABS_FIRST` or terminal `HOLD` for the actual building | Main Agent / engineering evidence owner | B2, C2 and accepted criteria/catalogue instance | P0 | 📋 PLANNED — no new solver physics; baseline agreement cannot validate candidate stiffness range. |
| ETABS-W3-I-SCREENING | Produce the complete deterministic criteria-compliant shortlist under the H0 route | Main Agent / sole writer | B2/H0 | P0 | 📋 PLANNED — `SCREENED_ONLY`, no held mandatory checks and no changed-model feasibility claim. |
| ETABS-W3-K0-OFFLINE-TRANSACTION-KERNEL | Prove dry-run existing-beam-property changes, durable stages, result epoch and non-replaying recovery through fakes | Main Agent / sole writer | A0 and accepted W3I | P0 | 📋 PLANNED — columns/new property definitions unsupported; no COM/application call. |
| ETABS-W3-K1-INSTALLED-OWNED-COPY | Apply one exact candidate in an owned ETABS process/new local copy and rebuild fresh whole-model evidence | bounded Windows ETABS evidence owner | K0 plus separate mutation authorization | P0 | 📋 PLANNED — original/attached session unchanged; exact readback, safeguards and uninterrupted result epoch. |
| ETABS-W3-L-BOUNDED-ITERATION | Run finite clean-copy candidate cycles and independently repeat the accepted final candidate | Main Agent / Windows evidence owner | accepted K machinery and one complete K1 | P0 | 📋 PLANNED — freeze attempt/analysis/retry budgets; terminate with accepted repeat or explicit no-solution/budget/external/safety outcome. |
| LIB-PRO-015-MERGE-HOOK | Repair the existing resolved-merge exception in both pre-commit Git guards | Main Agent | one bounded repair before audit rebind | P1 | ✅ ACCEPTED — PR #911 merged `17494b53...`, tree `9b89431b...`; 120 focused tests, all local/hosted gates and 7,350 broad Python tests pass. Ordinary and unrelated stale-ref holds remain; old audit states are preserved. |
| LIB-PRO-015-PROFESSIONAL-API-AUDIT-PLAN | Audit Python signatures, reference/example quality, OpenAPI, ETABS wrapper documentation and compatible product renewal | Main Agent | plan only; D0 first after separate acceptance | P1 | 🟡 PLAN FROZEN — [renewal plan](planning/lib-pro-015-professional-api-and-documentation-renewal-plan.md) and reproducible evidence bound to PR #911 main: 117 root functions, 41 facade projections, 97 HTTP operations. No API implementation or release authorized; normal candidate/hosted gates remain. |
| LIB-PRO-013-F0 | Converge F1-F3 family construction/facades and exact-wheel recipes on the accepted B0 foundation | @structural-math | 16–26 engineer-days | P1 | ✅ COMPLETE ON MERGE — PR #882 merged unchanged as `59ef74c0...`, tree `295c7a61...`; Windows/professional/release claims remain held |
| LIB-PRO-013-WINDOWS-REBIND | Bind the protected Windows source lane to accepted F0 before R0 uses it | bounded Windows evidence owner | evidence gate | P1 | ✅ COMPLETE — PR #883 merged at `879d32ca...`; exact F0 Git/Python source binding proved; no application evidence was run |
| LIB-PRO-012-R0 | Close external-preview documentation, generated gates, cumulative artifact/evidence, and owner-decision package | Main Agent | final programme cycle | P1 | ✅ COMPLETE — PR #884 merged as `b1ba36e3...`, tree `81854f06...`; release, Windows application evidence, and professional claims remain held |
| LIB-PRO-014-POST-R0-CUMULATIVE-AUDIT | Audit the public-tag-to-R0 programme, repair confirmed misses, and establish the next-tag posture | Main Agent | one bounded audit cycle | P1 | ✅ COMPLETE — PR #885 merged as `e7956f78...`; no engineering defect reproduced; API inventory and linked-worktree launcher root causes repaired |
| RELEASE-0240-STABLE-SOFTWARE | Publish the audited supported scope as normal `v0.24.0` while preserving Beta/in-progress claim boundaries | Main Agent | one release cycle | P1 | ✅ RELEASED — PR #886 merged as `e66de6ef...`; tag, PyPI, non-prerelease GitHub Release, public hashes, and isolated install verified |
| SPARK-001-G0 | Reassess the stale Spark work-program proposal before any implementation | repository owner | review gate | P2 | ⏸ OWNER REVIEW — the 2026-08-11 model/preview assumptions and bulk wave require refresh or rejection |

## Backlog

The version roadmap and historical backlog remain below. The canonical
[Indian-code completion plan](planning/indian-code-completion-plan.md) defines
INDIA-0 through INDIA-4, and the dedicated
[INDIA-2 execution plan](_archive/planning/india-2-remaining-is456-elements-plan.md)
defines the remaining family packets. INDIA-0 and INDIA-1 are complete. The
historical INDIA-2A-D packets form the completed `INDIA-2-STAIR` family. Bounded
wall, deep-beam, flat-slab/punching, combined-footing, and strap-footing
families are accepted, and umbrella INDIA-2 is complete within that bounded
scope after final cumulative closeout. Pile-cap G0 is complete as HOLD:
the repository lacks both a controlled IS 2911 companion source and an accepted
structural two-pile-cap benchmark, so no calculation implementation was
authorized. Raft G0 is also complete as HOLD: the repository lacks a controlled
IS 2950 source and an accepted structural raft benchmark, so no calculation
implementation was authorized. Clause 38.2 truth hygiene closed
with exact beam stress-block arithmetic and controlled Clause 38.1/Annex G
provenance. Exact post-INDIA-2 cleanup is complete for frozen candidate set
`POST-INDIA2-2499DF4ADE0DF704`: 58 worktrees, 64 local branches, and 71 remote
branches were removed; every non-candidate lane remains retained or held.
The v0.23.1a2 Alpha is published; Gravity and E1 are later `main` work and are
not part of that immutable artifact.
UIX-001 P0-P15 is accepted: the revision-safe workbench, authoritative
3D inspection, versioned capability catalogue, curated renderer, bounded
development workflow, generated beam manifest, canonical routes, and integrated
live acceptance are complete. INDIA-4 cumulative qualified review and separate
owner authorization remain required before stable-release or engineering-use
approval.

## Recently Done

| ID | Task | Agent | Status |
|----|------|-------|--------|
| LIB-0311 | Correct the continuous one-way slab per-metre calculation and publish 0.31.1 | Mac integration | Published and verified. [Release ledger](getting-started/releases.md#v0311-published-and-verified) |
| FOOT-01 | Apply the gross-section footing minimum steel area | Mac integration | [#1133 merged](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1133) at `1ebae50f` after the 0.31.1 publication. |
| FLOW04 / FLOOR-REVIEW | Admit bounded ETABS 21.0 pair intake and add local floor review | Mac integration | [#1117](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1117) and [#1131](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1131) merged after saved-export and synthetic-fixture replay. |
| LIB-DOC-GUIDES | Add the element workflow and contributor maintenance guides | Mac integration | [#1127](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1127) and [#1128](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1128) merged after replaying public 0.31.1 examples. |
| LIB-SEMANTICS-OPT-001 | Integrate the qualified single-pass serializer | MAIN / Mac | [#1066](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1066) merged and shipped in [0.28.0](getting-started/releases.md#v0280-published-and-verified). [Qualification](verification/library-serializer-optimization.json) |
| LIB-MEMBER-EVIDENCE-001 | Require source coverage for each claimed station | MAIN / Mac | [#1086](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1086) repaired the R01-A3 relabelling case in [0.29.2](getting-started/releases.md#v0292-published-and-verified). The regression preserves genuine two-station input. |
| MAINT-MAC-2026-09-26 | Synchronize the Mac, preserve device-local work, repair default HTTP inventory and publish the retained Colima setup note | governance | COMPLETE ON MERGE — focused inventory/OpenAPI, docs/session/health, immutable candidate and required hosted checks gate this packet; dependency upgrades and installed ETABS work remain separate. |
| WP10-05-PREP | Verify the next Excel-import plan against source and installed evidence | MAIN | PLANNED — [executable card](planning/xll-product/wp10-etabs-read-adapter.md#wp10-05-preparation-review-and-executable-plan--2026-09-05) covers byte-safe storage, freshness, transaction and real Excel gates; production handoff and multi-member prerequisites precede final qualification. No implementation started. |
| WP10-04 | Normalize the retained ETABS capture offline with complete evidence and row conservation | MAIN | IMPLEMENTED — [receipt](verification/wp10-04-normalization-evidence.json); 97 model records and 13 actions, Python/.NET parity, no live application work. Delivery/merge facts belong to the task ledger and PR. WP10-05 is next. |
| XLL-PLAN-HANDOFF | Preserve the supplied XLL architecture, corrected phase plan, completed research and portable Mac/Windows learning handoff | MAIN | DOCUMENTATION CANDIDATE PREPARED — [shared entry point](planning/xll-product/README.md); local audit and hosted closeout are subsequent observations; no XLL lesson, engineering or release acceptance claimed |
| INDIA-3-IS13920-M0 | Cumulatively accept the repaired bounded IS 13920 source, benchmark, unsafe-case, cross-surface, capability, package, and qualified-review boundary | Main Agent | ✅ LOCAL COMPLETE — 7,024 broad Python and 498 FastAPI cases pass after one cumulative metadata/test repair; exact source-free wheel and 29-case UAT pass; quick/full/hooks/immutable candidate/hosted checks/unchanged merge/tree equality remain required; no successor packet started |
| INDIA-3-COLUMN-R1 | Repair the G0-bounded IS 13920 column applicability, actual/provided confinement, amended formulas, result meaning, and cross-surface clause contract | Main Agent | ✅ COMPLETE ON UNCHANGED GREEN MERGE — PR #868 merged at `306e2a46`, tree `cbe0f8d9`; `INDIA-3-IS13920-M0` started only afterward |
| INDIA-3-BEAM-R1 | Repair the G0-bounded IS 13920 beam amendment, geometry, finite-intake, result-meaning, and cross-surface clause contract | Main Agent | ✅ COMPLETE ON UNCHANGED GREEN MERGE — PR #867 merged at `cfe29f89`, tree `a0a095e0`; `INDIA-3-COLUMN-R1` started only afterward |
| INDIA-3-JOINT-R1 | Repair the G0-bounded IS 13920 joint SCWB factor, directional/axial basis, applicability, and supported topology contract | Main Agent | ✅ COMPLETE ON UNCHANGED GREEN MERGE — focused 29-case contract evidence passes; no API/product surface or support/release/approval promotion; `INDIA-3-BEAM-R1` not started |
| INDIA-3-SOURCE-META-R1 | Correct private IS 13920 document-kind and page-renderability metadata while preserving every source and alias | Main Agent | ✅ COMPLETE ON UNCHANGED GREEN MERGE — private archive verifies; no formula, runtime, support, release, or approval scope changed; `INDIA-3-JOINT-R1` not started |
| INDIA-3-G0 | Audit the current IS 13920 beam/column/joint surface and freeze one bounded companion-code acceptance sequence | Main Agent | ✅ COMPLETE ON MERGE — source chain resolved; all three current families are `REPAIR_PACKET_REQUIRED`; no formula or support promotion occurred |
| LIB-PRO-008 | Close confirmed torsion, WebSocket, compatibility/CI, and stirrup-geometry safety gaps before resuming INDIA-3-G0 | Main Agent | ✅ COMPLETE ON MERGE — focused behavior and compatibility evidence pass; quick/full/hooks and hosted checks remain immutable-candidate prerequisites |
| MAINT-0133 | Froze the exact read-only cleanup inventory, two-operation future batch, four unresolved holds, and zero deletion candidates | Main Agent + governance | ✅ DONE — PR #847 merged at `417a1659`; candidate and merged trees equal `0b3076d0`; quick 10/10, full 31/31, and hosted checks pass |
| MAINT-0132 | Added shared task-bound elapsed time, compact preflight-only orientation, automatic verification-step timing, and exact external integration closeout | Main Agent + governance | ✅ DONE — PR #846 merged at `60e95bbe`; candidate and merged trees equal `292c562d`; focused, quick 10/10, full 31/31, and hosted 9/9 pass |
| MAINT-0131 | Repaired preparation exit semantics, helper impact routing, safe-file executable compatibility, and mandatory closeout fields | Main Agent + governance | ✅ DONE — PR #845 merged at `d4e5b122`; candidate and merged trees equal `94bd3164`; focused 235, quick 10/10, full 31/31, and hosted 9/9 pass |
| MAINT-0130 | Replaced split move/delete/migration safety with one fail-closed transactional safe-file system and retired age-only archival | Main Agent + governance | ✅ DONE — PR #844 merged at `58ecc149`; bulk cleanup remains separately classified and authorized |
| MAINT-012D | Consolidated true duplicate scanners, archived obsolete compatibility paths, migrated live callers, and preserved distinct safety evidence | Main Agent + governance | ✅ COMPLETE ON MERGE — frozen candidate requires broad Python, quick/full, normal hooks, and all applicable hosted checks; PR facts remain external |
| MAINT-012C | Unified local/hosted impact scheduling and exact content-addressed PASS reuse under one strict seven-domain verification manifest | Main Agent + governance | ✅ DONE — PR #842 merged at `84f3cbe6`; unknown paths fail closed and ordinary hooks reuse only exact matching evidence |
| MAINT-012B | Replaced 141 generated index artifacts with a strict context manifest and bounded live summaries | Main Agent + governance | ✅ DONE — PR #841 merged at `646660e3`; generic index topology and regeneration were retired |
| MAINT-012A | Established the strict canonical operation registry, complete permissions, structured commands, CLI, and deterministic legacy projection | Main Agent + governance | ✅ DONE — PR #840 merged at `efd21917`; index architecture was explicitly deferred to MAINT-012B |
| MAINT-011 | Repaired staged/all-file hook parity, JSONC/Bandit dispositions, developer readiness, and audit/session truth | Main Agent + ops + governance | ✅ COMPLETE ON MERGE — 15 root-cause dispositions implemented; all-file byte cleanliness, focused/quick/full/local hooks, and required hosted checks are merge prerequisites |
| LIB-PRO-005 | Closed confirmed WebSocket, BOQ, lower-level scalar, PMM packaging, root-export, React-status, and evidence-truth defects without hiding the wider audit hold | backend + api + frontend + ops | ✅ DONE — PR #837 merged at `3f61bd93`; every required check passed and remaining 361 UNPROVEN parameters stay explicit |
| LIB-PRO-004 | Repaired six lower-level boundaries and replaced misleading validation/function-quality diagnostics with evidence-bearing results | reviewer + backend + governance | ✅ DONE — integrated through PR #836 at exact merge `f1a9937c`; diagnostic truthfully retained 370 UNPROVEN parameters and required a successor route-safety packet |
| LIB-PRO-003-D | Made Excel CI and readiness audits decisive and synchronized release/route-count/documentation truth | ops + governance | ✅ DONE — integrated through PR #835 at exact merge `640c7839`; readiness remains truthful PARTIAL/exit 2 and release HOLD |
| E1-EXCEL-ROUTINE-WORKBENCH | Delivered the macro-free selected-table Excel workbench, deterministic review bundle, workbook-open repair, and installed Excel acceptance | Main Agent | ✅ COMPLETE — `G3_PASS`; cumulative PR #830 merged as `b720119e` with exact candidate/merged tree `bcc7fcf1`; no ETABS or professional-approval claim |
| ETABS-EXCEL-PILOT-W1 | Accept the bounded installed Windows Excel + ETABS read-only beam pilot against one exact copied, analyzed model | Main Agent | ✅ SOFTWARE ACCEPTANCE PASS — direct and installed Excel one-/five-beam responses reconcile exactly after bounded COM/identity repairs; copied model identity and units preserved; no analysis, write-back, optimization, or professional approval |
| RELEASE-0231A2 | Published the exact v0.23.1a2 Alpha artifact | Main Agent + ops | ✅ RELEASED — tag target `09861d3d`; PyPI/GitHub wheel SHA-256 `279b8270…43a9`; later main changes require a new version |
| B2-GRAVITY-WORKFLOW-V1 | Bound the B1 ledger to canonical components, calculation book, CLI, REST, and review UI | Main Agent | ✅ COMPLETE — PR #825 merged at `c127e4b2`; focused, broad, full, hosted, and exact-head gates pass |
| B1-GRAVITY-MODEL-LOAD-LEDGER | Froze the deterministic building model, load actions, and reconciled ledger | Main Agent | ✅ COMPLETE — PR #824 merged at `cb49234f` |
| A2-LOSSLESS-INTAKE-CALCULATION | Closed lossless intake, effective-depth, load, and ETABS file-adapter root causes | Main Agent | ✅ COMPLETE — PR #823 merged at `32daa013` |
| A1-CANONICAL-TRUTH-TRANSPORT | Froze the canonical result, runtime identity, and maintained transport contract | Main Agent | ✅ COMPLETE — PR #822 merged at `a0458e19` |
| LIB-PRO-002-I | Converged the advertised `design` CLI on lossless/strict intake and expanded exact-wheel negative UAT | backend + tester + release | ✅ SOFTWARE COMPLETE — merged through PR #819; strict whole-project blocking, retained downstream compatibility, and 29-case/12-command UAT contracts pass |
| LIB-PRO-002-J | Bound hosted full suites to the selected interpreter and converged release/closeout signals | ops + tester + release | ✅ SOFTWARE COMPLETE — mode-accurate release verdicts, content-stable indexes, and read-only closeout are merged through PR #820 |
| MAINT-010-POST-INDIA2 | Refreshed generated truth, compacted session/task history without loss, archived superseded plans, completed review-only evolution, and removed cross-worktree timestamp and hidden-local-artifact index drift | Main Agent + governance | ✅ COMPLETE ON MERGE — deterministic affected-folder indexes, weekly read-only audit, immutable closeout freeze, health, audit, parity, focused governance, quick/full, hosted, and exact-tree gates recorded |
| INDIA-2-CLOSEOUT | Reconciled the complete accepted/held evidence index, final truth, and cumulative validation without adding behavior | Main Agent + reviewer | ✅ COMPLETE ON MERGE — six bounded families accepted; pile-cap and raft remain `HELD / NOT_IMPLEMENTED`; broad Python and full 30/30 gate pass |
| INDIA-2-FOUNDATION-RAFT-G0 | Audited one regular rectangular rigid-raft candidate, the conventional-method boundary, controlled-source inventory, and structural benchmark readiness | Main Agent + structural engineer | ⏸ HOLD — PR #805 merged as `d2885215`; no controlled IS 2950 source or accepted replayable structural benchmark; no calculation files created |
| INDIA-2-FOUNDATION-PILE-CAP-G0 | Audited the frozen centred axial two-pile candidate, source inventory, structural-model boundary, and benchmark readiness | Main Agent + structural engineer | ⏸ HOLD — PR #804 merged as `def0b493`; no controlled IS 2911 companion source or accepted replayable structural benchmark; no calculation files created |
| INDIA-2-TRUTH-HYGIENE-38-2 | Rebound live beam-flexure provenance to controlled Clause 38.1/Annex G identities and replaced the false-safe rounded inverse with shared exact equilibrium | Main Agent + structural engineer | ✅ COMPLETE — PR #803 merged as `1139e9ea`; 190 focused tests pass and the supported discriminator changes false PASS to `E_FLEXURE_003` |
| DOC-FRONTMATTER-CONTRACT | Made JSON frontmatter validation fail on invalid records, added direct valid/invalid report regressions, and repaired exactly eight invalid lifecycle/type records | Main Agent + doc-master | ✅ COMPLETE ON MERGE — live JSON/text modes pass with zero invalid and 60 permitted legacy records unchanged |
| GIT-001-P8-RECONCILIATION | Verified GIT-7E adoption, corrected transition-versus-closeout receipt semantics, reconciled current ledgers, and refreshed preservation holds | Main Agent + ops | ✅ COMPLETE ON MERGE — primary/e54a retained; Excel and all other pre-existing lanes remain `UNKNOWN/HOLD`; no cleanup performed |
| GIT-001 | Researched and implemented the evidence-backed Git operating model through adoption closeout | Main Agent + repository owner | ✅ COMPLETE ON MERGE — Phases 0-8 close with fail-closed maintenance/reactivation rules and preserved unknown lanes |
| INDIA-2-FOUNDATION-STRAP | Implemented, published, and focused-accepted one bounded property-line two-footing equal-pressure no-soil-contact strap workflow | Main Agent + structural engineer | ✅ DONE — G0/A-D integrated; frozen and non-frozen benchmarks, exact-head audit, focused gates, and hosted checks pass; qualified review and excluded systems remain held |
| INDIA-2-FOUNDATION-STRAP-D | Published the strict nested FastAPI transport, exact OpenAPI contract, capability/semantic truth, and deterministic manifest promotion | Main Agent + API developer | ✅ COMPLETE — one bounded workflow is supported at 13/21 truth and all 81 routes have direct tests; family acceptance is separately complete |
| INDIA-2-FOUNDATION-STRAP-C | Published the typed property-line strap Python composition, immutable provenance/result/status types, mapping builder, canonical exports, executable benchmark, and public docs | Main Agent + backend | ✅ COMPLETE — public Python PASS/FAIL/fail-closed/provenance tests pass; capability remains held until D |
| INDIA-2-FOUNDATION-STRAP-B | Implemented exact stress-block flexure, minimum/provided and side-face steel, Table 19/20 shear and vertical stirrups, spacing, cover, anchorage, and composed disposition | Main Agent + structural math | ✅ COMPLETE — frozen PASS, valid FAIL, exact-helper regression, and fail-closed boundaries pass; public composition/publication remain held |
| INDIA-2-FOUNDATION-STRAP-A | Implemented typed strap geometry/action/approval contracts, equal-pressure/common-factor eligibility, reactions, bearing, clear-strap actions, and equilibrium | Main Agent + structural math | ✅ COMPLETE — frozen benchmark, source-equation reduction, valid bearing failure, and fail-closed boundaries pass; strength/publication remain held |
| INDIA-2-FOUNDATION-STRAP-G0 | Froze one property-line two-footing system with equal uniform pressure, an explicit no-soil-contact strap model, independent benchmark, and externally verified footing-slab prerequisites | Main Agent + structural engineer | ✅ GO — activated the now-complete A-D and focused-acceptance chain; capability stayed held until D |
| INDIA-2-FOUNDATION-COMBINED | Implemented, published, and focused-accepted one bounded symmetric equal-load two-column rigid rectangular combined-footing workflow | Main Agent + structural engineer | ✅ DONE — G0/A-D integrated; 84 family tests, 339 focused public-contract tests, frozen and non-frozen benchmarks, exact-head audit, and hosted checks pass; qualified review and excluded systems remain held |
| INDIA-2-FOUNDATION-COMBINED-D | Published strict nested FastAPI transport, exact OpenAPI drift, capability/semantic truth, and deterministic manifest promotion | Main Agent + API developer | ✅ COMPLETE — one bounded workflow is supported at 12/21 truth and all 80 routes have direct tests; integration receipt remains live-closeout evidence |
| INDIA-2-FOUNDATION-COMBINED-C | Published one typed Python composition with immutable provenance/result/status types, canonical exports, executable benchmark, public API docs, and retained held truth | Main Agent + backend | ✅ COMPLETE — 7 direct C and 78 combined A/B/C tests pass; capability remains held until D |
| INDIA-2-FOUNDATION-COMBINED-B | Implemented flexure/minimum/provided steel, spacing/cover/anchorage, concrete one-way/punching shear, bearing/dowels, and composed disposition | Main Agent + structural math | ✅ COMPLETE — 28 direct tests and immutable independent source-candidate audit pass; capability remains held until C/D |
| INDIA-2-FOUNDATION-COMBINED-A | Implemented typed eligibility, gross/net pressure, resultant equilibrium, longitudinal critical sections, and transverse actions | Main Agent + structural math | ✅ COMPLETE — frozen benchmark and additional symmetric equilibrium cases pass; strength and public capability remain held |
| INDIA-2-FOUNDATION-COMBINED-G0 | Froze one symmetric equal-load two-column rigid rectangular footing under caller-approved uniform pressure with a pre-implementation benchmark | Main Agent + structural engineer | ✅ GO — COMBINED-A-D activated; general/asymmetric soil interaction and public capability remain held |

## Archive

Completed historical tasks live in [tasks-history.md](_archive/tasks-history.md)
(`docs/_archive/tasks-history.md`).

## Completed (Archived)

> All completed items below have been archived. See [tasks-history.md](_archive/tasks-history.md) for full details.

| Section | Items | Summary |
|---------|-------|---------|
| Architecture Doc Enhancement | 1 ✅ | unified-architecture-v1.md enhanced 413→1108 lines, 8 new sections, 9-agent review (library-expert, security, structural-engineer, reviewer, frontend, api-developer, innovator, tester, governance) |
| v0.21.2 Packaging Fixes | TASK-PKG-1–6 ✅ | Wheel content, package discovery, CI tests |
| v0.21.2 External Audit | EA-1–23 ✅ | 23 audit findings fixed (test infra, imports, API, security, frontend, docs) |
| v0.21.5 Stabilization | 8 items ✅ | CostProfile, sanitize_float, footing wiring, bearing pressure |
| Recent Fixes | 21 items ✅ | Response envelope, CI, audit P0–P2, column math, git hardening, variable naming |
| Audit P1 Batch 1 | 4 items ✅ | clause_cli, FlexureResult limits, streaming 404, Three.js cleanup |
| External Audit Remediation | 8 items ✅ | ETABS units/batch/geometry, SmartDesigner CLI, .j2 packaging, README fixes, bbs import path |

---

## External Audit Remediation — v0.21.6 ✅ DONE

**Theme:** Fix 8 external audit findings across ETABS import, SmartDesigner CLI, packaging, and documentation.
**Completed:** 2026-04-07

| ID | Finding | Priority | Status |
|----|---------|----------|--------|
| EXT-P1-1 | ETABS job generator uses `"SI-mm"` units → fixed to `"IS456"` | P1 | ✅ DONE |
| EXT-P1-2 | ETABS batch groups by `beam_id` only → fixed to `(story, beam_id)` to prevent cross-story collision | P1 | ✅ DONE |
| EXT-P1-3 | Geometry merge keys by `label` only → fixed to `(story, label)` with fallback to prevent overwrite | P1 | ✅ DONE |
| EXT-P1-4 | SmartDesigner CLI uses wrong function → fixed to `design_single_beam()` returning `BeamDesignOutput` | P1 | ✅ DONE |
| EXT-P1-5 | Report `.j2` templates missing from wheel → added to `pyproject.toml` package-data | P1 | ✅ DONE |
| EXT-P2-1 | README batch example uses non-existent `parse_file()` → fixed to `load_combined()` | P2 | ✅ DONE |
| EXT-P2-2 | `bbs.py` imports from deprecated shim → fixed to canonical `codes/is456/beam/detailing` | P2 | ✅ DONE |
| EXT-P3-1 | README version `0.21.3` → updated to `0.21.5` | P3 | ✅ DONE |
| EA-6 | Internal `ductile` import triggering deprecation warnings — fixed in `is456/__init__.py` | P2 | ✅ DONE |
| AUDIT-RPT | Wire reports `_generate_fallback_html` instead of raising `ImportError` | P2 | ✅ DONE |
| AUDIT-PIN | Update README git pin from `v0.21.3` to `v0.21.5` | P3 | ✅ DONE |
| AUDIT-SMOKE | Add 9 wheel smoke tests (`TestWheelSmokeTests`, `TestREADMESnippets`) | P2 | ✅ DONE |

---

## v0.21.5 — Test Coverage & Regression Prevention ✅ DONE

**Theme:** Golden vector baselines and contract tests. No future change can silently break existing calculations.
**Completed:** 2026-04-06
**Quality Gate:** `pytest -m golden` passes with 0 failures, branch coverage 99% on `codes/is456/` ✅

| ID | Task | Owner | Status |
|----|------|-------|--------|
| TASK-720 | Golden vector baselines for all IS 456 functions (`@pytest.mark.golden`) — 42+ tests (9 beam + 20 column + 13 footing) | @tester | ✅ DONE |
| TASK-721 | Contract tests for API surface stability (`@pytest.mark.contract`) — 18 contract tests | @tester | ✅ DONE |
| TASK-520 | Report & 3D visualization test coverage — 71 new tests | @tester | ✅ DONE |
| TASK-722 | conftest.py golden_vectors fixture with SP:16 values | @tester | ✅ DONE |
| TASK-723 | CI gate: `pytest -m golden` in GitHub Actions python-tests.yml | @ops | ✅ DONE |
| — | 90%+ branch coverage on `codes/is456/` — 99% achieved | @tester | ✅ DONE |
| — | Add `@clause("34.1")` to `size_footing()` | @structural-math | ✅ DONE |

## v0.21.6 — API Quality & Introspection ✅ DONE

**Theme:** Self-describing, self-validating library
**Completed:** 2026-04-06
**Quality Gate:** check_code("IS456") returns report, OpenAPI drift check in CI ✅

| ID | Task | Owner | Status |
|----|------|-------|--------|
| TASK-724 | Implement `check_code("IS456")` — validates code implementation contract | @backend | ✅ DONE |
| TASK-725 | Implement `show_versions()` — library + dependency info | @backend | ✅ DONE |
| TASK-726 | API surface freeze: OpenAPI baseline diff in CI | @ops | ✅ DONE |
| TASK-727 | Function limitation docs — what each function does NOT do | @doc-master | ✅ DONE |

## v0.21.6 Pre-Release Audit (2026-04-07)

**Theme:** Comprehensive 14-agent audit before PyPI release
**Overall Score:** A+ (9.0/10)
**Audit Report:** [comprehensive-library-audit-2026-04-04.md](audit/comprehensive-library-audit-2026-04-04.md)

### Release Blockers — NONE ✅

No critical or high-severity findings blocking this release.

### Version Fixes Required Before Tag

| Item | File | Fix | Status |
|------|------|-----|--------|
| CHANGELOG heading | CHANGELOG.md | `[Unreleased]` → `[0.21.6] — 2026-04-07` | 📋 |
| CHANGELOG link | CHANGELOG.md bottom | Add `[0.21.6]` compare link | 📋 |
| API docs version | docs/reference/api.md | `0.21.5` → `0.21.6` | 📋 |
| Python README git pin | Python/README.md | `@v0.21.5` → `@v0.21.6` | 📋 |
| Git-automation version | docs/git-automation/README.md | `0.21.5` → `0.21.6` | 📋 |

### Known Issues — Accepted Deferrals

These findings are documented in the comprehensive audit and planned for future releases. They are NOT release-blocking because they represent planned improvements, not regressions.

| ID | Finding | Severity | Deferred To | Reason for Deferral |
|----|---------|----------|-------------|---------------------|
| FE-NEW-01 | Three.js memory leak — no dispose() on unmount | CRITICAL | v0.22.0 | Requires R3F architecture change; no crash in normal usage, affects only rapid route switching |
| UX-01 | d_mm > D_mm accepted silently (impossible geometry) | ~~CRITICAL~~ | ✅ FIXED | _validate_plausibility in common_api.py now raises ValueError |
| UX-02 | Column returns dict, beam returns dataclass | CRITICAL | v0.22.0 | Breaking API change — requires major version or deprecation cycle |
| ARCH-NEW-12 | services/api.py god module (3610 lines) | HIGH | v0.22.0 | Structural refactor, no functional impact |
| S-NEW-01 | ImportError messages leak internal paths (22 instances) | HIGH | v0.21.7 | Security hardening release |
| H-01 | WebSocket connections lack rate limiting | HIGH | v0.21.7 | Security hardening release |
| M-04 | create_dev_token() importable in production | MEDIUM | v0.21.7 | No auth enabled by default, defense-in-depth improvement |
| M-05 | No per-endpoint scope checking | MEDIUM | v0.21.7 | Auth disabled by default, planned for security release |
| T-NEW-01 | MagicMock in 2 test files (TE-3 violation) | HIGH | v0.22.0 | Test quality, not production code |
| IS-NEW-01 | 4 footing functions lack @clause decorators | HIGH | v0.22.0 | Traceability enhancement, not math error |
| IS-NEW-02 | 17 serviceability functions lack @clause | HIGH | v0.22.0 | Traceability enhancement, not math error |

### Audit Highlights

- **Test Infrastructure:** 5003/5003 tests passing, 99% branch coverage on IS 456 code, 42+ golden vectors, 18 contract tests
- **Security:** 0 CVEs, Docker hardened (non-root, cap_drop ALL), JWT production safeguard, rate limiting on REST endpoints
- **Agent Infrastructure:** 16/16 agents, 14/14 skills, 16/16 prompts, all cross-references valid
- **Architecture:** 4-layer boundary intact, 108 API exports, consistent parameter naming with unit suffixes
- **IS 456 Compliance:** All formulas verified correct, 42 clauses + 8 IS 13920 covered, A+ compliance score
- **Packaging:** pyproject.toml v0.21.6, .j2 templates in wheel, all 19 modules have __init__.py
- **CI/CD:** 18 workflows, CodeQL + pip-audit + OpenSSF Scorecard, golden gate in CI

### Infrastructure Issues (non-blocking)

| Issue | Location | Impact | Fix Plan |
|-------|----------|--------|----------|
| skill_count=10 in registry metadata | agents/agent_registry.json | Cosmetic — actual count is 14 | Update _meta.skill_count |
| session_summary.py referenced but doesn't exist | CLAUDE.md, terminal-rules | Use `session.py summary` instead | Update 4 doc references |
| 3 architecture import violations in FastAPI | main.py, design.py, geometry.py | Non-functional, code works | Refactor in v0.22.0 |

## v0.21.6 Post-Audit: Online Research & Root Cause Analysis

**Source:** Online best practices (OWASP 2025, PyPI Trusted Publishers, PEP 740 attestations, IStructE software validation guidance) + External Audit EA-1 through EA-23 root cause patterns.

### NEW Issues Found (from online research)

These were NOT caught by the 14-agent audit. They come from comparing our setup against 2025 industry best practices.

| ID | Category | Issue | Severity | Target | How Found |
|----|----------|-------|----------|--------|-----------|
| OL-01 | Supply Chain | No `check-wheel-contents` validation in CI — malformed metadata can ship to PyPI | HIGH | v0.21.7 | PyPI packaging best practices |
| OL-02 | Supply Chain | No `twine check` in CI — README rendering errors discovered only post-publish | MEDIUM | v0.21.7 | PyPI publishing guide |
| OL-03 | Supply Chain | No SLSA provenance attestation — OWASP 2025 A03 (Supply Chain Failures) | HIGH | v0.22.0 | OWASP Top 10:2025 A03 |
| OL-04 | Supply Chain | No artifact signing (sigstore) — PEP 740 digital attestations now standard | MEDIUM | v0.22.0 | PyPI attestations blog (Nov 2024) |
| OL-05 | Docker | Base image `python:3.11-slim` not pinned to digest — reproducibility risk | MEDIUM | v0.21.7 | Container security best practices |
| OL-06 | Docker | No multi-stage build — dev tools included in production image (~1GB) | LOW | v0.22.0 | Docker security hardening guide |
| OL-07 | Docker | No retained container-image CVE scan in the compact workflow set | LOW | v0.21.7 | OWASP A03 + A06. Reintroduce only if outcome-changing, using a pinned action |
| OL-08 | Security | OWASP 2025 A10 "Mishandling of Exceptional Conditions" — 2-4 HTTP-exposed ImportError leaks (38 total catch sites, all properly sanitized via sanitize_error()) | LOW | v0.21.7 | OWASP Top 10:2025 (NEW category) |
| OL-09 | Security | No security logging / alerting — OWASP 2025 A09 has no implementation | MEDIUM | v0.22.0 | OWASP Top 10:2025 A09 |
| OL-10 | Packaging | No TestPyPI dry-run before production release | LOW | v0.21.7 | PyPI publishing workflow guide. TestPyPI job exists but only on workflow_dispatch, not mandatory gate |
| OL-11 | Packaging | No sdist contents verification (only wheel checked) | LOW | v0.22.0 | Python packaging best practices |
| OL-12 | Packaging | Optional dependency groups untested (`.[dxf]`, `.[report]`) | LOW | v0.21.7 | pip install variations |
| OL-13 | Licensing | No license compliance scan — BSD dependency chain could break GPL | LOW | v0.22.0 | FOSSA / pip-licenses |
| OL-14 | Struct Eng | No consolidated verification methodology doc — V&V infrastructure exists (42+ golden vectors, verification-checklist.md, validation-pack.md) but fragmented across 6+ files | MEDIUM | v0.22.0 | IStructE software validation guidance |
| OL-15 | Struct Eng | MERGED into TASK-735 — services/audit.py already provides basic audit trail; CalculationProvenance extends it | LOW | v0.22.0 | Building standards guidance on computer programs |
| OL-16 | API | No OpenAPI drift check in publish workflow — API clients break silently | MEDIUM | v0.21.7 | API versioning best practices |

### Additional Findings from 4-Agent Review (2026-04-07)

| ID | Finding | Severity | Source | Target |
|----|---------|----------|--------|--------|
| AR-01 | Trivy action@master unpinned (supply chain risk) | LOW | @security | v0.21.7 |
| AR-02 | Auth default-off even when JWT_SECRET_KEY is set in production | MEDIUM | @security | v0.21.7 |
| AR-03 | requirements.txt uses floor versions; Dockerfile installs unpinned deps | LOW | @security | v0.21.7 |
| AR-04 | Documentation drift — code fixes ahead of task board (e.g., UX-01 already fixed) | MEDIUM | @library-expert | Ongoing |
| AR-05 | No deprecation policy for 46 backward-compat stubs | LOW | @library-expert | v1.0 |
| AR-06 | Import time ~3-5s — ezdxf/pydantic eager loading in __init__.py | MEDIUM | @library-expert | v0.22.0 |
| AR-07 | Negative Mu silently abs-valued — no hogging/sagging guidance | MEDIUM | @library-expert | v0.21.7 |
| AR-08 | Column API not exported from structural_lib.__init__.py | HIGH | @library-expert | v0.21.7 |
| AR-09 | show_versions() reports stale version (0.21.1) from source install | LOW | @library-expert | v0.21.7 |

### Missing Root Cause Patterns (from @library-expert)

| # | Pattern | Severity | Description |
|---|---------|----------|-------------|
| 7 | Documentation Drift | MEDIUM | Code moves faster than docs; version strings, task statuses, verification checklist version all lag behind code |
| 8 | API Stability / No Deprecation Policy | LOW (HIGH at v1.0) | 46 backward-compat stubs with no formal removal timeline |
| 9 | Import Performance | MEDIUM | Cold start ~3-5s due to eager imports of ezdxf, pydantic, all stubs |

### External Audit Root Cause Analysis (EA-1 through EA-23)

We analyzed WHY each external audit finding was missed. Six patterns emerge:

| Pattern | Findings | Root Cause | Prevention Measure | Status |
|---------|----------|-----------|-------------------|--------|
| **Repo ≠ Installed** | EA-1, EA-6, EA-8, EA-9 | Tests only run in dev environment, never tested installed wheel | `@repo_only` marker, wheel smoke tests in CI | ✅ Fixed |
| **Dev-centric defaults** | EA-2, EA-10, EA-11, EA-16 | Config optimized for developer experience, not production safety | `.env.example`, auth-on-by-default in prod, lazy imports | ✅ Fixed |
| **Undocumented API ergonomics** | EA-3, EA-5, EA-12, EA-13 | API grew incrementally without UX design review | API levels doc, build_detailing_input() factory, e2e examples | ✅ Fixed |
| **Mixed API patterns** | EA-4, EA-14 | Features added fast without consistency enforcement | to_dict() added, task-oriented README | ✅ Fixed |
| **Security in exception messages** | EA-17, EA-18, EA-20 | Error messages treated as debug output, CORS hardcoded | sanitize_error() utility, Settings-based CORS, RateLimitMiddleware | ✅ Fixed |
| **Incomplete IS 456 coverage** | EA-21, EA-22, EA-23 | Code added without a namespaced capability/traceability contract | INDIA-0 generated manifest separates supported scope, held scope, decorator registration, and qualified review | ✅ Reclassified; remaining work is explicit |

### Are We Protected Against Recurrence?

| Prevention | Implemented? | Gap? |
|------------|-------------|------|
| Wheel smoke test in CI | ✅ Yes — weekly/manual clean-wheel verification | No gap |
| Clean import test | ✅ Yes — TestImportSilence, TestImportStrictWarnings | No gap |
| API stability test (105 functions) | ✅ Yes — TestAPIStability | No gap |
| E2E pipeline test | ✅ Yes — test_full_pipeline_e2e.py (8 tests) | No gap |
| RateLimitMiddleware on all endpoints | ✅ Yes — global middleware | No gap |
| sanitize_error() for all routers | ⚠️ Partial — 2-4 HTTP-exposed ImportError leaks (38 total catch sites properly sanitized) | OL-08 above |
| Indian-code traceability | ⚠️ Explicit — INDIA-0 reports namespaced `REGISTERED`, `METADATA_ONLY`, and `REGISTRATION_ONLY` records separately from capability support; registration is not implementation evidence | Generated `indian-code-capability-coverage.json`; follow-on traceability packets only when they change supported workflow evidence |
| Cross-field input validation | ✅ Yes — _validate_plausibility in common_api.py raises ValueError for d>D | ✅ Fixed (was UX-01) |
| TestPyPI before prod publish | ❌ No — publish goes direct to PyPI | OL-10 above |
| OWASP 2025 A03 (Supply Chain) | ⚠️ Partial — Trusted Publishers ✅, but no attestations/provenance | OL-03, OL-04 |
| OWASP 2025 A09 (Logging) | ❌ No — no security event logging | OL-09 |
| OWASP 2025 A10 (Exceptions) | ⚠️ Partial — sanitize_error exists but not applied everywhere | OL-08 |
| Structural eng verification methodology | ⚠️ Partial — V&V infrastructure exists (42+ golden vectors, verification-checklist.md, validation-pack.md) but fragmented across 6+ files | OL-14 |
| Container security scanning | ❌ Not retained in the compact workflow set | OL-07 above |

## v0.21.7 — Security Hardening (In Progress)

**Theme:** Input validation, error sanitization, packaging gates, CI hardening
**Target:** 2-3 sessions after v0.21.6
**Quality Gate:** `audit_input_validation.py` reports 0 unresolved findings. `pip-audit` clean.

| ID | Task | Owner | Status |
|----|------|-------|--------|
| TASK-728 | JSON body size limit middleware (1MB default) | @api-developer | 📋 |
| TASK-729 | Cross-field plausibility guards (14 model validators) | @api-developer | ✅ DONE |
| TASK-730 | Input validation audit (16 gaps found + fixed, 49 tests) | @security | ✅ DONE |
| TASK-731 | Dependency CVE scanning in CI (`pip-audit`) | @ops | 📋 |
| — | WebSocket message rate limit (5 msg/s per session) | @api-developer | 📋 |
| — | Computation timeout (prevent pathological inputs) | @api-developer | 📋 |
| TASK-790 | `check-wheel-contents` + `twine check` in publish workflow (OL-01, OL-02) | @ops | 📋 |
| TASK-791 | TestPyPI dry-run step before production PyPI publish (OL-10) | @ops | 📋 |
| TASK-792 | Decide whether container-image scanning is outcome-changing; if retained, add a pinned scanner to weekly verification (OL-07) | @ops | 📋 |
| TASK-793 | Optional dependency group tests: `.[dxf]`, `.[report]` (OL-12) | @tester | 📋 |
| TASK-794 | Docker base image digest pinning (OL-05) | @ops | 📋 |
| TASK-795 | OpenAPI drift check in publish workflow (OL-16) | @ops | 📋 |
| TASK-796 | Fix ImportError path leaks (sanitize_error_string + 4 router fixes, 15 tests) | @api-developer | ✅ DONE |
| TASK-802 | Export column API to __init__.py (already exported — 6 contract test assertions fixed) | @backend | ✅ DONE |
| TASK-803 | Document negative Mu abs-value behavior + add hogging guidance (AR-07) | @doc-master + @structural-math | 📋 |
| TASK-804 | Auto-enable auth or log CRITICAL when JWT_SECRET_KEY set but AUTH_ENABLED=false (AR-02) | @api-developer | 📋 |
| TASK-CI-FIX | Fix 5 daily CI failures on main (Windows timing, SBOM CLI, Scorecard perms, OpenAPI drift, Nightly QA) | @ops/@backend | ✅ DONE (PR #550) |

**Recommended action order (4-agent consensus):**
1. TASK-729 + TASK-730 (Input Safety — cross-field + validation audit)
2. TASK-802 (Column API export — HIGH user impact)
3. TASK-796 (ImportError leaks — 2-4 actual HTTP-exposed)
4. TASK-790 + TASK-791 + TASK-793 (Packaging gates)
5. TASK-795 (OpenAPI drift in publish)
6. TASK-794 (Docker digest pin)
7. TASK-728 (JSON body size limit)

## v0.21.8 — Performance & Property Testing

**Theme:** Performance baselines and property-based invariants
**Target:** 2-3 sessions after v0.21.7
**Quality Gate:** All benchmarks baselined. Hypothesis tests pass 10,000 examples.

| ID | Task | Owner | Status |
|----|------|-------|--------|
| TASK-732 | pytest-benchmark integration for hot-path functions | @tester | 📋 |
| TASK-733 | Property-based testing with Hypothesis (flexure/shear/column) | @tester | 📋 |
| TASK-734 | Performance regression baselines in CI (>20% slowdown blocks merge) | @ops | 📋 |
| — | Benchmark results stored in `Python/test_stats.json` | @tester | 📋 |

## Batch 3: API Naming Convention (v0.22.0)

**Theme:** Standardize parameter naming across L3 (services) API — `fck`→`fck_nmm2`, `fy`→`fy_nmm2`
**Ref:** Issue 15, architecture doc §10.5

| ID | Task | Owner | Status |
|----|------|-------|--------|
| TASK-740 | Standardize column_api.py param names (fck→fck_nmm2, fy→fy_nmm2) — 10 functions | @backend | ✅ |
| TASK-741 | Standardize beam_api.py outliers (check_beam_ductility, check_anchorage) — 2 functions | @backend | ✅ |
| TASK-742 | Update FastAPI column router + Pydantic models for new param names | @api-developer | ✅ |
| TASK-743 | Add deprecation warning tests for old param names | @tester | ✅ |
| TASK-744 | Document two-tier naming convention in architecture doc | @doc-master | ✅ |
| TASK-745 | Decide stable vs experimental API tiers (Issue 16 — defer to v0.23+) | @library-expert | 📋 |
| TASK-746 | Consolidate `_resolve_deprecated_param` from beam_api.py + column_api.py into common_api.py | @backend | 📋 [P4] |
| TASK-747 | Add direct unit tests for `_resolve_deprecated_param` TypeVar helper | @tester | 📋 [P4] |

---

## v0.22.0 — Stabilization Release

**Theme:** Production-quality release with full provenance and CI gates
**Target:** After all v0.21.x complete
**Quality Gate:** All v0.21.x quality gates pass simultaneously. SP:16 verification ±0.1%. Release preflight clean.

| ID | Task | Owner | Status |
|----|------|-------|--------|
| TASK-735 | CalculationProvenance foundation (`core/provenance.py`) — see arch doc §11 | @backend | 📋 |
| TASK-736 | SP:16 full verification | @structural-engineer | 📋 |
| TASK-797 | SLSA provenance + PEP 740 digital attestations (OL-03, OL-04) | @ops | 📋 |
| TASK-798 | Security event logging framework — OWASP 2025 A09 (OL-09) | @security (define) + @api-developer (implement) | 📋 |
| TASK-799 | Multi-stage Dockerfile (builder→runtime, reduce image to ~400MB) (OL-06) | @ops | 📋 |
| TASK-800 | Independent verification methodology doc — IStructE guidance (OL-14) | @structural-engineer | 📋 |
| — | ~~TASK-761~~ Calculation audit trail — MERGED into TASK-735 (CalculationProvenance); services/audit.py already provides basic audit trail | — | ✅ Merged |
| TASK-801 | License compliance scan with pip-licenses (OL-13) | @security | 📋 |
| TASK-521 | Beam rationalization | @backend | 📋 [CARRIED OVER] |
| TASK-643 | SP:16 chart verification completion | @structural-engineer | 📋 [CARRIED OVER] |
| — | Deprecate old architecture docs | @doc-master | 📋 |
| — | Full CI/CD pipeline with all quality gates active | @ops | 📋 |
| — | Release checklist automation | @ops | 📋 |

## Library Expansion — Multi-Code, Multi-Element

> **v5.0:** Multi-code (IS 456 + ACI 318 + EC2), multi-element expansion. Every function goes through a 9-step quality pipeline.
> See [library-expansion-blueprint-v5.md](planning/library-expansion-blueprint-v5.md) for full plan.
> Use `/function-quality-pipeline` skill for every new function.

### Completed Phases (Summary)

| Phase | Scope | Tasks | Status |
|-------|-------|-------|--------|
| Phase 0 | Quality Infrastructure | TASK-600–610 (11/11) | ✅ Done |
| Phase 1 | Foundation Cleanup | TASK-611–625 (15/15) | ✅ Done |
| Phase 1.5 | IS 456 Beam Restructure | TASK-700–712 (13/13) | ✅ Done |
| Phase 2 | Column Design | TASK-630–646 (14/14) | ✅ Done |
| Phase 3 | Bounded isolated-footing core | TASK-650–656 (bounded scope) | ✅ Done |
| Variable Naming | IS 456 convention migration | TASK-660 (1/1) | ✅ Done |
| Agent Evolver | Self-evolving agent system | TASK-800.P3–P11 | ✅ Done (P12 burn-in) |
| Agent Infrastructure | claw-code adaptation | TASK-850–872 (23/23) | ✅ Done |
| Git Hardening | Git workflow automation | TASK-900–913 (13/14) | ✅ 13/14 |

> Full details for all completed phases: [tasks-history.md](_archive/tasks-history.md)

### Phase 3: Bounded Footing Design (Reconciled)

| ID | Task | Function | IS 456 Clause | Status |
|----|------|----------|---------------|--------|
| TASK-655 | Bounded bearing/dowel load transfer | `check_isolated_footing_load_transfer` | Cl 34.4 / load transfer | ✅ DONE |
| TASK-656 | Bounded footing FastAPI consumer | `POST /api/v1/design/footing/load-transfer` | — | ✅ DONE |

> The bounded isolated-footing milestone is complete. Combined, strap, raft,
> pile-cap, settlement, and lateral-stability design remain explicitly outside
> this milestone.

---

## v0.23 — IS 456 Slabs & Footing Completion

**Ref:** Architecture doc §20.6

### Bounded Footing Status

| ID | Task | Function | IS 456 Clause | Status |
|----|------|----------|---------------|--------|
| TASK-655 | Bearing/dowel load transfer | `check_isolated_footing_load_transfer` | Cl 34.4 / load transfer | ✅ DONE |
| TASK-656 | Footing FastAPI consumer | `POST /api/v1/design/footing/load-transfer` | — | ✅ DONE |
| — | Combined footing design | — | — | ⏸ OUT OF SCOPE |
| — | Literal footing clause coverage target | — | — | ⏸ NOT A MILESTONE GATE |

### One-Way Slab Design (IS 456 Cl 24.1–24.2)

| ID | Task | Function | IS 456 Clause | Status |
|----|------|----------|---------------|--------|
| TASK-737 | Bounded one-way slab design umbrella | — | Cl 24.1–24.2 | ✅ DONE |
| TASK-750 | Slab types + errors | `SolidRectangularSlabGeometry`, result records | — | ✅ DONE |
| TASK-751 | Slab classification | `classify_solid_rectangular_slab()` | ly/lx ratio | ✅ DONE |
| TASK-752 | Bounded continuous one-way coefficient lookup | `design_continuous_one_way_slab_builtin_is456()` | Table 12/13 | ✅ DONE FOR DECLARED DOMAIN |
| TASK-753 | Simply supported one-way design | `design_one_way_slab_is456()` | Cl 24.1–24.2 | ✅ DONE |
| TASK-754 | Bounded slab detailing/serviceability | `check_one_way_slab_detailing()` | Cl 26.5 | ✅ DONE |

### Two-Way Slab Design (IS 456 Cl 24.3, Annex D)

| ID | Task | Function | IS 456 Clause | Status |
|----|------|----------|---------------|--------|
| TASK-738 | Bounded external-coefficient two-way flexure | — | Cl 24.3, Annex D | ✅ DONE |
| TASK-760 | Built-in normalized moment-coefficient lookup/interpolation | `design_two_way_slab_panel_builtin_is456()` | Table 26 | ✅ DONE FOR DECLARED DOMAIN |
| TASK-761 | Built-in simply-supported/free-corner coefficient route | `design_two_way_slab_panel_builtin_is456()` | Table 27 | ✅ DONE FOR DECLARED DOMAIN |
| TASK-762 | Interior-panel bounded flexure | `design_two_way_slab_is456()` | Annex D-1 | ✅ DONE |
| TASK-763 | Bounded corner-torsion reinforcement disposition | complete two-way panel workflows | Annex D | ✅ DONE FOR DECLARED DOMAIN |
| TASK-764 | Middle/edge strip distribution | complete two-way panel workflows | Annex D | ✅ DONE FOR DECLARED DOMAIN |
| — | Flat slab with drop panels | — | IS 456 Cl 31 | ⏸ OUT OF SCOPE |

### Punching Shear (Shared — Slab + Footing)

| ID | Task | Function | IS 456 Clause | Status |
|----|------|----------|---------------|--------|
| TASK-770 | Generic shared punching-shear framework | — | Cl 31.6 | ⏸ OUT OF SCOPE; footing-specific check exists |

### Slab FastAPI + React

| ID | Task | Status |
|----|------|--------|
| TASK-780 | Bounded slab Python facade wiring | ✅ DONE |
| TASK-781 | One-way slab FastAPI consumer | ✅ DONE FOR BOUNDED SCOPE |
| TASK-782 | Revision-safe slab React workbench and review surface | ✅ DONE FOR DECLARED DOMAIN |

### Additional v0.23 Deliverables (from architecture doc §20.6)

| ID | Task | Owner | Status |
|----|------|-------|--------|
| — | Truthful batch streaming/progress behavior (§13.2) | @backend | ✅ DONE |
| — | Expanded future error hierarchy (§13.3) | @backend | ⏸ OUT OF SCOPE |
| — | Property-based testing expansion to all modules (§14.1) | @tester | ⏸ OUT OF SCOPE |
| — | Additional performance expansion (§14.2) | @tester | ⏸ OUT OF SCOPE |

---

## v0.24 — Multi-Code Infrastructure

**Ref:** Architecture doc §20.7 + [library-expansion-blueprint-v5.md](planning/library-expansion-blueprint-v5.md) Phase 2

> Future roadmap only. None of these tasks may start during C0-C4 of the
> bounded IS 456 milestone without a separate owner scope change.

| ID | Task | Description | Owner | Status |
|----|------|-------------|-------|--------|
| TASK-739 | CodeRegistry thread-safe locking | Make CodeRegistry safe for concurrent use | @backend | 📋 |
| TASK-740 | DesignEnvelope wrapper | Multi-code result wrapper (§5.3) | @backend | 📋 |
| TASK-741 | core/units.py | Unit conversion at boundary (in→mm, psi→MPa) | @backend | 📋 |
| TASK-800-INFRA-1 | Activate CodeRegistry | `services/api.py` uses `CodeRegistry.get()` for dispatch | @backend | 📋 |
| TASK-800-INFRA-2 | IS456Code implements ABCs | FlexureDesigner, ShearDesigner, ColumnDesigner | @backend | 📋 |
| TASK-800-INFRA-3 | Code-specific input dataclasses | IS456BeamInput, ACI318BeamInput, EC2BeamInput | @backend | 📋 |
| — | Code Amendment Tracking metadata (§11.2) | @structural-math | 📋 |
| — | National annex support infrastructure | @backend | 📋 |
| — | Entry-point plugin discovery for third-party codes (§16.7) | @backend | 📋 |
| — | Auto-generated client SDKs (Python + TypeScript, §13.1) | @api-developer | 📋 |
| — | API v2 routes: `/api/v2/{code}/design/beam` | @api-developer | 📋 |
| TASK-800-INFRA-6 | Namespace clauses.json v2 | Add code field to clause entries | @backend | 📋 |
| TASK-800-INFRA-7 | Code discovery API | `list_codes()`, `get_capabilities()` | @backend | 📋 |
| TASK-800-INFRA-8 | FastAPI v2 routes | `/api/v2/{code}/design/beam` | @api-developer | 📋 |
| TASK-800-INFRA-9 | Feature flags for experimental codes | EXPERIMENTAL_CODES config | @ops | 📋 |

---

## v0.25 — ACI 318-19 Beam

This is the historical version allocation for a proposed ACI feature. The
actual v0.25.0 release delivered bounded IS 456 LIB-2/LIB-5 work; ACI scope and
its future release number remain unselected by the current quality programme.

**Ref:** Architecture doc §20.8 + [library-expansion-blueprint-v5.md](planning/library-expansion-blueprint-v5.md) Phase 3

| ID | Task | Description | Owner | Status |
|----|------|-------------|-------|--------|
| TASK-742 | ACI 318-19 beam flexure | `codes/aci318/beam_flexure.py` | @structural-math | 📋 |
| TASK-743 | ACI 318-19 beam shear | `codes/aci318/beam_shear.py` | @structural-math | 📋 |
| — | PCA Notes (12th Ed.) benchmarks ±0.1% | @tester | 📋 |
| — | `@register_code("ACI318")` activation | @backend | 📋 |
| — | ACI318 FastAPI endpoints | @api-developer | 📋 |

### v0.26–v0.28 (Future)

| Version | Code | Elements | Benchmark Source |
|---------|------|----------|-----------------|
| v0.26 | ACI 318-19 | Column + Slab | PCA Notes |
| v0.27 | EC2 | Beam (flexure + shear) | Concrete Centre ±0.1% |
| v0.28 | EC2 | Column + Slab | Concrete Centre |

---

## v1.0 — Production Multi-Code Release

**Ref:** Architecture doc §20.9

| ID | Task | Owner | Status |
|----|------|-------|--------|
| — | INDIA-4 acceptance for the explicitly declared supported Indian RC subset; no whole-standard-complete claim | @structural-math + qualified structural engineer | 📋 |
| — | ACI 318 beam + column | @structural-math | 📋 |
| — | EC2 beam (basic) | @structural-math | 📋 |
| — | CalculationProvenance on all results (§11) | @backend | 📋 |
| — | Export integrity/watermarking (§11.3) | @backend | 📋 |
| — | Full OWASP compliance (§12) | @security | 📋 |
| — | API stability guarantee (no breaking changes without major version) | @backend | 📋 |
| — | Complete documentation coverage | @doc-master | 📋 |
| — | Performance benchmarks all met (§14.2) | @tester | 📋 |
| — | RBAC / scope enforcement (§3.5) | @api-developer | 📋 |
| — | Design audit trail middleware (§11.1) | @api-developer | 📋 |

### Post-v1.0 Research (from architecture doc §20.10)

| Item | Description | Status |
|------|-------------|--------|
| WASM compilation path | Layer 2 pure math → Pyodide/Rust for client-side calc | 🔲 Research |
| msgspec serialization | Benchmark vs frozen dataclass for batch perf | 🔲 Research |
| structuralcodes integration | Material models as optional backend | 🔲 Research |
| IS 16700 (tall buildings) | Wind/seismic response spectra | 🔲 Research |
| IS 1893 integration | Seismic load generation | 🔲 Research |

---

## Backlog

| ID | Task | Priority | Notes |
|----|------|----------|-------|
| TASK-513 | React: AI assistant port | ⏸ Deferred | Deferred — needs LLM API design, not in v0.22 scope |
| TASK-908 | bats-core tests for git scripts | 🟢 Low | Deferred — requires bats-core install |
| API-5 | OpenAPI examples on Pydantic models | 🟢 Low | Moved from v0.22 — non-blocking |
| OPS-3 | Python dependency lock file | 🟢 Low | Moved from v0.22 — non-blocking |
| DOC-4 | Footing section in api.md | 🟢 Low | Moved from v0.22 — non-blocking |
| DOC-5 | Clause-to-function mapping | 🟢 Low | Moved from v0.22 — non-blocking |
| — | E2E integration test (React against live FastAPI) | 🟡 Medium | Target v0.21.6+ |
| — | Wire BuildingEditor Cost tab (placeholder → real data) | 🟢 Low | Use `/optimization/cost-rates` |
| — | 28 unit conversion warnings | 🟢 Low | Informational, not bugs. Self-documenting via `_nmm`/`_knm` var names. |
| — | 287 legacy import warnings (Streamlit) | 🟢 Low | Won't fix — will go away when Streamlit is deprecated |
| — | IS 456 extended elements (Wall Cl 32, Staircase Cl 33, Deep beam Cl 29) | 🟢 Low | Post v1.0 |
| — | Companion codes (IS 875, IS 1893, ASCE 7, EN 1990/1991) | 🟢 Low | Post v1.0 |

---

## Archive

Sessions 32–73 and legacy TASK items have been completed. See [docs/_archive/tasks-history.md](_archive/tasks-history.md) for details.

Key milestones from archived sessions:
- **Session 73** (Jan 24): FastAPI skeleton (20 routes, 31 tests), WebSocket endpoint, `discover_api_signatures.py`
- **Session 66** (Jan 24): V3 automation foundation, 143 scripts audited, API latency validated
- **Session 65** (Jan 23): Agent effectiveness research, `docs-canonical.json`, `automation-map.json`
- **Session 63** (Jan 23): Rebar consolidation, scanner fixes, TASK-350/351/352 resolved
- **Sessions 32–62c** (Jan 22): Rebar editor, DXF export, cost optimizer, section geometry

---

**Session logs:** See [SESSION_LOG.md](SESSION_LOG.md) for detailed history.
**Task history:** See [_archive/tasks-history.md](_archive/tasks-history.md)
