---
owner: Main Agent
status: active
last_updated: 2026-12-21
doc_type: guide
complexity: intermediate
tags: [architecture, quality, maintenance]
---

# Professional practice for a calculation library

**Type:** Guide
**Audience:** Developers
**Status:** Active
**Importance:** High
**Created:** 2026-01-08
**Last Updated:** 2026-12-21

A new maintainer should be able to answer three questions about a result.
What was calculated? Which evidence supports that decision? If the decision
changes, which users and saved outputs need another check?

Start with [one public workflow](../planning/engineering-verification.md#first-session).
Use the parts below that apply to the decision. Keep the answer in the
existing example, PR or review record. A separate form per function would
obscure the important decisions.

## Starting a library or adding a capability

| Decide early | Smallest useful evidence | Revisit when |
|---|---|---|
| Who will use it and what they may conclude | A short runnable call, its exact result scope, one exclusion and a realistic failure | Promoting an expert helper into a supported workflow |
| Which requirements govern | One source and edition, applicable assumptions, units, signs, accepted domain and the engineer responsible for project inputs | A standard, amendment, load convention or interpretation changes |
| Where each decision belongs | Trace one input to its public outcome using the [four layers](../architecture/unified-architecture-v1.md#current-python-architecture). Identify the formula owner and the caller deciding eligibility | Another family or adapter repeats a calculation |
| Which interfaces are promises | Typed inputs, explicit defaults, result and error meanings, documented import path, example and [compatibility class](../reference/api-stability.md#machine-readable-classification) | Changing a signature, default, unit, status, schema or numerical meaning |
| What distinguishes correct from plausible | Freeze an independent target, uncertainty or rounding basis, pass and fail cases and a missing-input control | A physical model, solver or library dependency changes |
| How to distribute and maintain it | Project license, permitted source material, minimal package requirements, a clean-install example, support contact and an owner for corrections | Adding a dependency, data table, supported environment or delivery channel |

In StructLib the [supported-scope evidence](../verification/library-supported-scope-completion.md),
[API classification](../reference/api-stability.md) and
[Python workflow plan](../planning/python-library-workflow-improvement-plan.md)
already cover much of this. Check the actual operation before expanding a
claim. Keep released behaviour, later source work and research separate.

## Quality by consequence

| Change | What to demonstrate | What would stop this change |
|---|---|---|
| Internal simplification | Replay matched inputs through old and new implementations. Compare values, exceptions, diagnostics and public decisions. Inspect downstream callers | A changed verdict, lost explanation or unexplained numerical difference |
| Formula, input domain or physical model | Derive expected answers independently. Test boundary neighbours, invalid input, a known failure and a relevant physical invariant. Trace the first divergent intermediate value | Unresolved applicability, no justified tolerance, unbalanced forces or a false pass |
| Public or saved contract | Replay maintained calls and saved requests in the supported directions. Explain any intentional correction and show a migration example | A silent change of units, failure semantics or reuse of a result from another build |
| Performance or optimisation | Compare time and peak memory on identical workloads. Preserve the feasible set, ranking under the declared tie rule, IDs and exclusions | Faster selection loses an eligible option, resurrects a failed one or hides an empty result |
| Dependency or distribution | Identify runtime, optional, development and research requirements. Check installation, imports and an affected example in the environments claimed | A required dependency is undeclared, a core workflow now needs an optional tool, or the installed result differs without explanation |

A regression fixture protects behaviour. An independently derived value tests
the calculation. A comparison with a second tool is meaningful only after
matching assumptions, axes, units and applicability. Agreement on a single
example cannot validate an entire method. Keep hand precision, numerical
tolerance and a design limit distinct. Do not round a failing result into a
pass. The [worked comparison](../planning/engineering-verification.md#one-worked-example)
shows why these distinctions matter.

## A practical design review

For F01 the smallest useful question is whether a caller can mistake a
required area for proof that the supplied bars work. Follow the actual route
to one consumer and record the answer even if the current code is correct.

1. **Understand the contract.** Identify the caller's observable decision,
   inputs and missing evidence. Name the single owner for each physical rule.
2. **Read in full.** Include imports, adapters, default branches, fallbacks and
   all return paths. Trace direct and relative imports, exported aliases,
   attribute access and persisted names. A successful import says nothing
   about whether the dependency points in the right direction.
3. **Compare alternatives.** Keep a clear, correct function. Share a smaller
   calculation only when assumptions, dimensions and failure behaviour agree.
   Split unrelated responsibilities when a real caller needs them separately.
   Retain a wrapper while a supported caller depends on it.
4. **Prove the outcome.** Record the original failure or protected behaviour,
   independent result, candidate result and downstream effect. A successful
   solve can coexist with failed strength or unresolved placement.
5. **Explain the change to users.** A recommended public operation needs
   a copyable example, documented units and exclusions, and a failed or
   incomplete result with a recovery action. Re-run the example on the
   artifact about which the claim is made.

Use an [architecture decision record](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/docs/adr/README.md) for lasting choices
such as a new dependency, numerical convention or public contract. State
the alternatives, evidence, trade-off and condition for reconsideration.
Routine fixes fit in the PR. Prefer one reviewed formula and small adapters
over a parallel API, framework or rewrite.

## Support and longevity

- **Support window.** Compare [package metadata](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/pyproject.toml)
  with the environments actually exercised. Record the oldest claimed
  combination, normal development environment and latest tested combination
  separately. Mark unexercised combinations unknown. Review the minimum before
  increasing it and document the migration. The [minimal dependency replay](../migration/python-compatibility-review.md#what-the-library-needs-now)
  covers a specific set of calls.
- **Dependencies and data.** Before adoption check purpose, maintenance,
  transitive cost, license, distribution rights, security updates and an exit
  path. Keep optional rendering, host integration and reference solvers outside
  the default calculation path when possible. Preserve upstream data identity,
  permitted provenance and reviewed amendments.
- **Reproducibility.** Keep the exact request, source or artifact identity,
  dependency versions, reference method, expected values and comparison rules
  together. Retain failing controls. Distinguish build identity from numerical
  equality. Preserve previous results and recompute from inputs after a change.
- **Privacy and diagnostics.** Prefer small synthetic reproducers. Report the
  affected field, unit, operation, version and reason. Keep proprietary models,
  personal data, credentials and protected pages out of shared fixtures,
  logs and issues. Use [private security reporting](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/SECURITY.md) when
  appropriate. A library caller should control logging and external I/O.
- **Maintenance and succession.** Use the [maintainer guide](solo-maintainer-operating-system.md)
  for prioritisation, continuity and correction of released results. The
  [maintenance playbook](../governance/maintenance-playbook.md) owns recurring
  checks. Learn the relevant [software skills](learning-paths.md) during the work.

## Further reading

The [IEEE Computer Society SWEBOK topics](https://www.computer.org/education/bodies-of-knowledge/software-engineering/topics)
help identify gaps across development and maintenance. [NASA's model and
simulation standard](https://standards.nasa.gov/standard/nasa/nasa-std-7009)
is a useful reference for specifying intended use and acceptance evidence.
Use [PEP 387](https://peps.python.org/pep-0387/) to reason about observable
compatibility, [Scientific Python SPEC 0](https://scientific-python.org/specs/spec-0000/)
when considering dependency lifetimes, and the
[NIST Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final)
for handling risks throughout development. These inform the review. StructLib
retains its own support, versioning and release rules. No certification or
external compliance claim follows.
