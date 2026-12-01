# Next Session Briefing

## Current boundary

| State | Evidence and scope |
|---|---|
| **Current** | [StructLib 0.32.0 is published and verified](../getting-started/releases.md#v0320-published-and-verified). TestPyPI downloads matched before [#1140](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1140) merged. PyPI and GitHub retained the same bytes, and a fresh PyPI install imported 0.32.0. [Install and upgrade guidance](../getting-started/release-status.md) |
| **Next** | [Qualify the prepared 0.32.1 wheel and source archive](#next-package-verification). The corrective release carries synthetic floor evidence. |
| **First-use evidence** | The [0.32.0 exercises](../guides/first-use-trial.md) were rehearsed. Independent trials are unscheduled and four outcomes remain unrecorded. |
| **Merged after the release freeze** | [#1145](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1145) aligns tested FastAPI dependencies with the audited versions. [#1146](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1146) verifies named ETABS worksheets and invalid inputs from both 0.32.0 archives. [#1147](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1147) confines the floor workbench to local single-operator use by default and provides a status-only summary. [#1148](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1148) refuses empty HTML and JSON reports. [#1149](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1149) verifies existing draft assets before recovery uploads. |
| **Public guides** | [#1150](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1150) pinned five floor downloads to `v0.32.0` and verified them with their companion files. [#1151](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1151) repaired the first-use beam link and replayed the public exercises. |
| **Draft review** | [Workbench #1129](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1129) passed the PR Gate at `f8b8e679` and conflicts with current `main`. Physical-device, manual screen-reader, and deployed-host checks are pending. The older [planning draft #1019](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1019) overlaps the Task Board and this brief. Reconcile both documents against the current queue if that draft resumes. |
| **Real-floor ETABS comparison** | The pilot waits for authorized Windows and ETABS access and an office Excel review of the same model and export revision. Agree on signs, units, stations and tolerances for the comparison. Saved exports and synthetic fixtures support offline checks. PROJECT01/02 keep their matched project evidence requirements in the [beam and column programme](beam-column-programme-delivery.md). |

## Next work

Start users on the verified 0.32.0 package and the tagged samples. In a clean
macOS Python 3.11 environment, the [CLI walkthrough](https://github.com/Pravin-surawase/structural_engineering_lib#run-a-cli-pipeline)
processed five beams and produced detailing JSON, a bar bending schedule,
DXF, and HTML. The [floor quickstart](../getting-started/python-quickstart.md#review-one-floor-from-pypi)
replayed the prepared CSV and Excel checks and rejected a workbook formula.

1. The source package description now starts with an executable install and
   a beam example. Its wheel preflight checks the description. The live
   PyPI 0.32.0 page retains the description from its original archives.
2. The public [first-use rehearsal](../guides/first-use-trial.md) produced a
   146.7 kg beam schedule and identified the missing moment in the blocked
   floor input.
3. The source demo labels the synthetic paired sample and explains skipped
   members in the result rows. The stale-section and intake-only cases
   retain distinct reason codes.

The next engineering additions need their own benchmark evidence. Start with
Dream Park F3 for a fixed-plan check with two directional effective depths.
Follow with positioned slab steel and column cages with multiple hoops.
Establish the Fe500 torsion grade basis before changing sizing or checking.

The [task board](../TASKS.md#up-next) holds the queue. Use the
[canonical Git workflow](../git-automation/git-workflow-single-source.md)
when resuming an existing branch or starting a separate task.

## Next package verification

Freeze the 0.32.1 wheel and source archive and rehearse restoration of both
archives, receipts and replay inputs from an independent copy. Qualify both
archives with named ETABS worksheet controls, the package description and CLI
example, empty-report refusal, distinct beam report links, DXF purpose and
section callouts, and status-only floor sharing. Retain the draft recovery
checks, release matrix, PR
Gate and four core Weekly Verification jobs with the 85% combined branch
coverage gate. Publication and tagging require separate owner authorization.
The selected archives must match the TestPyPI and public downloads. Check the
published package description and replay a fresh public install.

The generated session-log entry below records earlier work.

## Latest Handoff (auto)

<!-- HANDOFF:START -->
- Date: 2026-11-08
- Focus: Reconcile the published 0.27 release/session records and qualify the lab's single-pass serializer on a fresh current base.
- Completed: Verified prior publication receipts and refreshed current install/status, append-only release ledger, artifact record, task board and handoff.; Inspected the latest lab handoff and R01-A1/A2/A3 evidence. BBS L01 is already released; historical serializer timing was superseded by fresh current-base evidence.; Replayed R01-A3 on the published wheel and recorded the deliberately relabelled S1-only/S2 evidence contract gap as a separate compatibility/design follow-up. No normal qualified-member journey failure or scope-contract repair is claimed.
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
