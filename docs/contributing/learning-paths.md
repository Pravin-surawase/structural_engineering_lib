---
owner: Main Agent
status: active
last_updated: 2026-12-21
doc_type: guide
complexity: intermediate
tags: [learning, Python, review]
---

# Learning paths for contributors

**Type:** Guide
**Audience:** Developers
**Status:** Active
**Importance:** High
**Created:** 2026-01-08
**Last Updated:** 2026-12-21

Learn one skill while working on an actual library decision. The evidence
in the last column can come from a normal review or PR. These are practice
exercises, with no extra course, score or certification required.

## Choose a starting point

- **First contribution.** Set up the [development environment](development-guide.md).
  Reproduce a documented public example, confirm the loaded package path
  and explain an unsuccessful result. Trace the smallest change through a
  focused test and a reviewed diff. Follow the [Git workflow](../git-automation/git-workflow-single-source.md).
- **Calculation review.** Follow the [first session](../planning/engineering-verification.md#first-session),
  [architecture](../architecture/unified-architecture-v1.md#current-python-architecture)
  and [quality guidance](repo-professionalism.md#quality-by-consequence).
  Start with the smallest path that can change a user's decision.
- **API or distribution change.** Check [stability](../reference/api-stability.md),
  [migration evidence](../migration/python-compatibility-review.md) and the
  [maintainer guide](solo-maintainer-operating-system.md). For a release,
  use the [release checklist](../planning/pre-release-checklist.md). Excel
  and ETABS work needs the appropriate installed-host evidence.

## Software skills through the engineering sequence

| When | Practice | Demonstrate it on StructLib |
|---|---|---|
| F01 | Requirements, domain modelling and technical writing | Describe a single user's decision, units, exclusions, defaults and recovery for bad input. Explain how success of a calculation differs from strength acceptance. |
| F01 | Python packages, typing and debugging | Locate the actual imported object. Follow relative imports, module attributes, re-exports and typed validation. Show the call chain from a public request to the result, including early returns. |
| F01–F04 | Numerical methods and scientific computing | Check dimensions, conditioning, cancellation, convergence and residuals. Compare an independent hand or high-precision answer with a solver result. Explain any difference at the precision of the reference. |
| F02–F04 | Test design and failure diagnosis | Choose partitions and values on either side of a limit. Use a physical invariant such as equilibrium about a second origin. Reconcile an unexpected result before updating a fixture. |
| F04–F07 | Refactoring and computational geometry | Separate a pure calculation from orchestration. Where applicable, independently rebuild bar centroids or surface distances. Show which outputs must change after a diameter or layer edit. |
| F08–F12 | Data modelling, versioning and integration | Trace one signed action with its axes, member, case and model revision. Demonstrate that mixing revisions or substituting a different case cannot yield a verified assembly. |
| F13 | Algorithms, profiling and optimisation | Start with exhaustive enumeration on a bounded set. Measure calls, time and peak memory. Compare feasible identities and rankings, including ties and a no-solution case. |
| F14 and any public change | API design, serialization and compatibility | Exercise a maintained caller and a saved request. Check errors, units, missing values and migration on old and new builds. Trace failure and HOLD through one exported report. |
| Distribution work | Packaging, CI and dependency management | Explain which checks actually ran. Install the exact distribution in isolation, confirm imports come from it, run the documented example and describe how to recover from a bad release. |
| Every phase | Git, review, documentation and stewardship | Inspect the diff, identify affected users, explain a trade-off and leave enough evidence for a fresh reader to reproduce the decision without access to the original chat. |

## First practical exercise

Start at `Python/structural_lib/core/validation.py` and follow a rectangular
section into a public call. Read all participating files in full.

1. Draw the actual dependency path, including the wrappers that only forward
   the request. Identify which code owns units and each physical decision.
2. Reproduce the [hand comparison](../planning/engineering-verification.md#one-worked-example).
   Explain why the raw proposal and the supplied bars at a fixed depth can
   lead to different decisions. Identify which physical checks are still open.
3. Select a failing case and an input with missing evidence. Predict what
   the caller should see, then compare with the observed outcome.
4. Explain to another maintainer what to keep, simplify or correct. If the
   function is already clear and correct, record the protected behaviour
   and move to the next unresolved dependency.

Record only the relevant evidence in the [file register and linked review](../planning/engineering-verification.md#maintaining-the-record).
Reading a file, validating an equation and proving a public workflow are
three different achievements.
