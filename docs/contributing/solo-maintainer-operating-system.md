---
owner: Main Agent
status: active
last_updated: 2026-12-21
doc_type: guide
complexity: intermediate
tags: [maintenance, triage, continuity]
---

# Solo maintainer guide

**Type:** Guide
**Audience:** Maintainers
**Status:** Active
**Importance:** High
**Created:** 2026-01-09
**Last Updated:** 2026-12-21

Use the [task board](../TASKS.md#up-next) for priority and the
[engineering roadmap](../planning/engineering-verification.md) for the
next dependency. Keep one primary task per maintainer. Combine related
changes when they share the same acceptance decision. The
[maintenance playbook](../governance/maintenance-playbook.md) owns the
session commands and recurring reviews.

## Triage by impact

Capture the smallest permitted input, operation, version, observed and
expected behaviour, consequence and evidence link. Keep private reports
on the [appropriate reporting route](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/SECURITY.md). Investigate a
credible high-impact report even if the reporter cannot share the model.

| Priority for incoming problems | Typical effect | First decision |
|---|---|---|
| P0 | Plausible incorrect acceptance, incorrect instructions for fabrication, loss of a governing case, or unusable supported installation | Assess immediately. Isolate the affected claim and interrupt dependent work if necessary. Keep the original evidence. |
| P1 | Wrong rejection, material regression, confusing migration or blocked supported workflow with a safe alternative | Schedule by consequence and number of affected callers. Record the alternative and its limits. |
| P2 | Local simplification or convenience with no demonstrated decision change | Combine with the next relevant change or leave it alone. |

A reported discrepancy is a hypothesis until reproduced or established
by other evidence. Record the impact separately from confidence. Reclassify
when evidence changes. Safety or security concerns follow the appropriate
reporting route regardless of queue labels.

## Who decides

| Responsibility | Decision and evidence |
|---|---|
| Product owner | Identify the user and supported outcome. Set scope, priorities, explicit deferrals and release authorization. |
| Implementer | Trace the cause and callers, supply a focused repair and preserve original inputs, rejected cases and before/after results. |
| Engineering reviewer | Challenge applicability, units, idealisations, uncertainty and independent targets. State which conclusions remain unverified. |
| Software reviewer and release maintainer | Check the observable contract, migrations, distribution evidence, release notes and recovery instructions against the actual artifact. |
| Qualified project professional | Decide project-specific suitability with the actual model, materials, constraints and applicable requirements. |

One person can perform several activities. Record whether evidence came from
an independent calculation, another reviewer, an installed replay or a
self-review. A second run by the author supplies reproducibility evidence.
It cannot satisfy a required independent review. Do not invent signatories.
Release review and authorization follow the [release checklist](../planning/pre-release-checklist.md).

## When a released result may be wrong

1. **Bound the claim.** Freeze the original request, package origin, version,
   result, units and assumptions. Limit reliance on the suspect outcome while
   its scope is uncertain. Preserve known failures and distinguish missing
   evidence from a confirmed defect.
2. **Identify exposure.** Reproduce on affected and comparison builds. Record
   the earliest and latest versions actually checked and any unknown range.
   Trace the shared function to public APIs, saved results, automatic selection,
   schedules, quantities and reports. Record the condition that selects affected
   cases. Do not extrapolate the incidence from a synthetic grid.
3. **Contain and correct.** Keep dependent acceptance on HOLD where the
   evidence is unresolved. Preserve unaffected workflows. Prove the root cause
   with independent expected values. Check the original failure, a neighbouring
   valid input and a caller that should be unaffected.
4. **Plan recovery.** State which requests to rerun, which downstream artifacts
   to replace, and which old outputs to retain for audit. Reverting source
   cannot recall a distributed package or a report. Recommend an earlier build
   only if it has been verified for the affected scope.
5. **Verify and communicate.** Record the corrected source and the first
   verified distributed version separately. Prepare a concise advisory giving
   the affected versions, trigger, consequence, temporary restriction, rerun
   steps and remaining uncertainty. Use approved channels and release authority.
   Link the regression and any recurrence record once.

**Example drill.** Suppose the service used the original link diameter after a
user changed it. Determine whether the centroid, effective depth or the check
result changed. Trace the edited layout to selection, schedules and cost. Reopen
the original request on each build, compare a layout with no edit and record
which outputs require regeneration. This is a hypothetical exercise.

## Keep the work maintainable

- **At intake**, state the user outcome, affected contract, owner, independent
  comparison and finish condition. For work spanning sessions record the next
  decision and the assumption most likely to invalidate it.
- **During maintenance**, review unresolved consequential risks, repeated
  defects, unverified support claims and slow or unreliable checks. Compare
  counts over the same scope and period. Include the denominator and an
  example. Prioritise an incorrect verdict over a coverage percentage.
- **For technical debt**, keep the smallest actionable description of the
  consequence, caller, workaround, responsible role and trigger to revisit.
  Examples include a third duplicate formula with inconsistent assumptions
  or a compatibility wrapper blocking a corrected result. A long file alone
  does not justify a rewrite.
- **For continuity**, have a fresh reader reproduce one success, one rejection
  and one incomplete case from a clean install using only the published
  instructions. Check that they can trace the release, retrieve the permitted
  evidence and explain what to rerun. Keep an authorized recovery route for
  repository and publishing access outside the repository. Never place
  credentials in handoffs.
- **Before ending support**, check [maintained callers and saved inputs](../migration/python-compatibility-review.md),
  preserve a migration example and follow the [deprecation policy](../reference/deprecation-policy.md).
  Old results stay attached to their original build. Cross-language claims
  need equivalent inputs and demonstrated behaviour on each named host.

A useful handoff states what changed for a caller, how it was checked,
what remains uncertain and the next decision. Reuse the PR and update the
living roadmap where the sequence changes. Do not maintain a second backlog.
