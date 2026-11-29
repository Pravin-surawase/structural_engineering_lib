# Next Session Briefing

## Current boundary

| State | Evidence and scope |
|---|---|
| **Current** | [StructLib 0.32.0 is published and verified](../getting-started/releases.md#v0320-published-and-verified). TestPyPI downloads matched before [#1140](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1140) merged. PyPI and GitHub retained the same bytes, and a fresh PyPI install imported 0.32.0. [Install and upgrade guidance](../getting-started/release-status.md) |
| **Next** | Fix the literal install placeholder in the next package landing text and run the [first-use trial](#next-work) on 0.32.0. |
| **Merged development work** | [Gross-section footing minimum steel #1133](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1133), [bounded ETABS 21.0 pair intake #1117](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1117), [local floor review #1131](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1131), [upload demo #1132](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1132), [APP-01 #1135](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1135), and [SETUP-01/02 plus DOC-02 #1136](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1136) are merged. [Element guide #1127](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1127) and [contributor guide #1128](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1128) were verified using the public wheel. |
| **Draft review** | [Workbench #1129](https://github.com/Pravin-surawase/structural_engineering_lib/pull/1129) passed the PR Gate at `f8b8e679`. Physical-device, manual screen-reader, and deployed-host checks remain open. |
| **ETABS** | Access was unavailable on 24 November. Use saved exports and synthetic fixtures for offline checks. Installed Windows qualification and fresh model captures wait for access. Real-floor acceptance and PROJECT01/02 require the matched project evidence defined in the [beam and column programme](beam-column-programme-delivery.md). |

## Next work

Start users on the verified 0.32.0 package and the tagged samples. In a clean
macOS Python 3.11 environment, the [CLI walkthrough](../../README.md#run-a-cli-pipeline)
processed five beams and produced detailing JSON, a bar bending schedule,
DXF, and HTML. The [floor quickstart](../getting-started/python-quickstart.md#review-one-floor-from-pypi)
replayed the prepared CSV and Excel checks and rejected a workbook formula.

1. Update the next package's PyPI landing text. The public 0.32.0 description
   still contains a literal `==VERSION` install command. Put a copyable
   install and first example near the top. Check the published README pin
   and the next built wheel's description against their intended versions.
2. Run the beam example with three structural engineers and one automation
   developer. Record unaided completion, time to first result, the first
   blocker, and which checks they can explain. Use the prepared workbook
   and an intentionally blocked example for the second run.
3. In the floor demo, label the synthetic sample before it runs and show
   a plain-language reason beside each unevaluated member. Distinguish
   prepared inputs, synthetic paired ETABS fixtures, and a separately
   authorized real export. Ask reviewers which summary they would keep
   and compare a permitted export with the same-revision office Excel
   review before expanding the floor outputs.

The next engineering additions need their own benchmark evidence. Start with
Dream Park F3 for a fixed-plan check with two directional effective depths.
Follow with positioned slab steel and column cages with multiple hoops.
Establish the Fe500 torsion grade basis before changing sizing or checking.

The [task board](../TASKS.md#up-next) holds the queue. Use the
[canonical Git workflow](../git-automation/git-workflow-single-source.md)
when resuming an existing branch or starting a separate task.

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
