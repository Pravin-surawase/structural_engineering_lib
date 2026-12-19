---
owner: Maintainers
status: active
last_updated: 2026-12-19
doc_type: log
---

# Delivery System Redesign

**Frozen:** 2026-09-04
**Scope:** repository delivery controls only; no WP10 product feature work

## Audited evidence

The authoritative ignored Git-common usage ledger and the merged histories of
[PR #964](https://github.com/Pravin-surawase/structural_engineering_lib/pull/964)
and [PR #965](https://github.com/Pravin-surawase/structural_engineering_lib/pull/965)
show the delivery pattern below.

| Packet | Elapsed | Candidates | Audit rejections | Repairs | Focused retries | Integrity runs | Session-end runs | Hosted runs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| WP09 standalone | 396.381 min | 7 | 2 | 14 | 14 | historical | historical | 2 |
| WP09 postmortem controls | 65.235 min | 2 | 0 | 1 | 1 | repeated | repeated | 2 |
| WP10-01 | 86.37 min | 4 | 2 | 2 | 3 | 5 | 6 | 1 |

Historical phase allocations were caller-supplied. Elapsed time, candidate Git
objects, and integration trees were mechanically validated. PR #964 merged
three commits after ten successful checks; PR #965 merged four commits after
one applicable hosted run. Neither PR recorded an independent GitHub review.

## Causal model

1. Oversized or late cross-runtime packets widened the invalidation radius.
2. Candidate and review ceilings existed only in prose, so commands could not
   stop repeated candidate, integrity, or closeout cycles.
3. Mutation-capable integrity hooks and live-state receipts changed bytes or
   identities after the supposed freeze.
4. Whole-tree/solution formatters and shell-specific command shapes produced
   unrelated churn and delayed failures.
5. Local and hosted formatting/integrity boundaries were not equivalent.
6. Manually entered closeout counters described waste after the fact but could
   not prevent it.

## Frozen disposition

| Decision | Controls |
|---|---|
| Keep | branch protection, required hosted checks, `git_state.py`, impact routing, permission/routing registries, release authorization, historical receipt validation |
| Update | session admission/closeout, preflight, usage accounting, changed-path formatting, hosted formatting, governing instructions/skills |
| Merge | six manual mutation-capable hygiene fixers into the read-only `verification.py integrity` owner |
| Narrow | Git receipts to real device/worktree/installed-artifact/authority transitions |
| Remove | `session end --fix`, hidden end telemetry, per-commit quick-gate ritual, whole-solution formatting, raw operation-count assertions |
| Add | persisted delivery transitions and one idempotent pre-push guard |

## Executable lifecycle

```text
INTAKE → BOUNDED_UNITS → CONTENT_FROZEN → FORMATTED
       → FOCUSED_VERIFIED → PREPARED → CANDIDATE
       → AUDIT_ACCEPTED → INTEGRITY_VERIFIED → FINAL_CLOSED
       → PUSHED → HOSTED_PASSED → MERGED → usage CLOSEOUT

first rejection:  CANDIDATE → REPAIR → ... → REPAIRED_CANDIDATE
second rejection: REPAIRED_CANDIDATE → REPLAN
integrity failure: AUDIT_ACCEPTED → REPAIR (or REPLAN after the repair candidate)
hosted failure: PUSHED --HOSTED_REJECTED(run-id)→ REPAIR (or REPLAN after the repair candidate)
REPLAN → BOUNDED_UNITS only after the acceptance digest changes
```

The ignored Git-common ledger stores transitions, so the guard survives process
boundaries without changing the candidate. `FINAL_CLOSED` is recorded once per
candidate head by pre-push after read-only `session end`; a repeated push of the
same head reuses that transition. Hosted failures and successes are recorded by
exact run ID after push.

## Acceptance contract

| Requirement | Machine check |
|---|---|
| Safe intake on clean synchronized `main` | preflight admits `HOLD_MAIN_INTAKE_ONLY`; `BOUNDED_UNITS` still requires a feature branch |
| No post-freeze formatter spill | `verification.py format` selects changed source paths and compares all other repository bytes before/after |
| Immutable integrity boundary | consolidated manual integrity owner performs read-only syntax/whitespace/line-ending/conflict checks |
| Documented conflict literals | fenced Markdown examples are ignored, while the same markers outside a fence and markers in executable text fail |
| One independent decision | audit transition is bound to the latest exact candidate head and evidence |
| Initial plus one repair candidate | audit or integrity rejection uses the same repair allowance; a third candidate in one design revision is rejected |
| Second rejection forces design change | `REPLAN` cannot advance until an acceptance-file digest changes |
| Derived states cannot bypass guards | `REPAIR`, `REPAIRED_CANDIDATE`, `REPLAN`, and `FINAL_CLOSED` reject direct requests and are emitted only by their guarded commands |
| One final closeout per pushed candidate | idempotent pre-push transition counts one `FINAL_CLOSED` state for each distinct published head |
| One hosted verdict per pushed candidate | a failed exact run records `HOSTED_REJECTED` before repair; a candidate cannot receive two verdicts |
| Bounded instruction owner | strict composition tests require `AGENTS.md` to remain at or below 24,000 bytes; local warnings are not acceptance evidence |
| Merged content is reviewed content | merge commit must be reachable from `origin/main` and its tree must equal the accepted candidate tree |
| Exact efficiency report | phases and counters derive from transition timestamps, timed commands, and Git objects; caller-entered counters are rejected for managed tasks |

The target operating envelope is one candidate, zero repair batches, one
integrity run, one final closeout, one hosted run, and less than ten percent of
elapsed time in the writer-rework phase. An essential failure may use the one
repair candidate and therefore records another integrity, closeout, and hosted
attempt for that new head; the target is diagnostic, not permission to hide a
defect or its failed attempt.

## Closeout recovery and early-check parity — 2026-09-05

The owner authorized this general control-plane repair while the original
`WP10-04-PREP` task was at `INTEGRITY_VERIFIED`. Its first candidate passed
integrity, but pre-push rejected a completed-items heading that `session check`
had accepted. The guard provided no recovery transition; aggregate usage also
assumed every successful integrity run belonged to a pushed candidate.

The repair retains the original task, base and candidate history. It adds no
WP10-specific behavior and does not implement product normalization. The narrow
bootstrap is to add and test the missing command, then use it to record the
already-observed closeout rejection before preparing the replacement candidate.
No ledger is edited directly and no hook is skipped.

| Acceptance | Required proof |
| --- | --- |
| One completed-items interpretation | Handoff, early session check and final closeout consume the same parser for `**Completed:**`, `### Completed` and `### Summary`; missing/placeholder outcomes fail early and wrapped real outcomes survive handoff. |
| Failed closeout is recoverable | Pre-push still returns failure, records a head-bound rejection and enters the shared one-repair allowance; failure on the repaired candidate enters digest-gated `REPLAN`. |
| Existing stuck tasks can recover | Explicit `CLOSEOUT_REJECTED` requires `INTEGRITY_VERIFIED`, exact current candidate head and evidence. It cannot mark a candidate closed/pushed or reset history. |
| Accounting follows candidates | An unpublished rejected candidate retains its integrity run and rejection count. Each pushed candidate must still have exactly one successful integrity check and final closeout in its own candidate window. Extra checks or a missing replacement check cannot be hidden by aggregate totals. |
| Existing behavior remains intact | Repeated successful push guard stays idempotent; wrong-head rejection fails without mutation; ordinary audit/integrity/hosted ceilings and exact merge-tree checks remain enforced. |

Bounded writes: `scripts/session.py`, its existing
`Python/tests/test_session_automation.py`, this authority, the canonical Git
workflow, the session-management skill, and the existing task-owned log,
recurrence index and handoff. Update the short `AGENTS.md` lifecycle sentence
only to reference the new rejection event. No new scheduler, agent, Git wrapper,
generic formatter, product change, or installed application work is needed.

After all intended writes, use the original task base
`31974b34d6bfc589d506648cd73ac5431b095638` for impact and formatting. Run the
affected session-automation tests, skill validation and session check. The
named cumulative gate for this shared delivery-control repair is one full
`./run.sh check` plus `./run.sh control validate`; rely on the authoritative
impact plan and one hosted PR cycle for the remaining assurance. This does not
introduce a broad Python product-suite requirement for documentation/control
changes. Repeat only affected evidence if a real failure changes the candidate.
