---
owner: Main Agent
status: active
last_updated: 2026-12-20
doc_type: guide
complexity: beginner
tags: [release, installation, external-user]
---

# Current Release

The current published package is **StructLib 0.34.0**. It was published on
20 December 2026. This release checks supplied reinforcement across beams,
slabs and footings and ties saved results to the build that produced them.
The [public install receipt](https://github.com/Pravin-surawase/structural_engineering_lib/releases/download/v0.34.0/public-install-verification.json)
records the artifact hashes and a clean install from PyPI.

- [PyPI package for 0.34.0](https://pypi.org/project/structural-lib-is456/0.34.0/)
- [GitHub release for 0.34.0](https://github.com/Pravin-surawase/structural_engineering_lib/releases/tag/v0.34.0)
- [Release ledger](releases.md)
- [Changelog](https://github.com/Pravin-surawase/structural_engineering_lib/blob/v0.34.0/CHANGELOG.md)

## Install the exact release

StructLib 0.34.0 requires Python 3.11 or newer.

```bash
python3 -m pip install "structural-lib-is456==0.34.0"
python3 -m structural_lib install-preflight
```

The preflight should show:

- `structural_lib: 0.34.0`
- the interpreter you intended to use
- a package origin inside that environment's `site-packages`
- the installed/not-installed state of optional extras.

To review a prepared floor workbook, install the `xlsx` extra and follow
the [floor quickstart](python-quickstart.md#review-one-floor-from-pypi).

## Recheck saved requests

Reload the original inputs with the matching family API and recalculate.
Rebuild schedules, quantities, costs and rankings from the checked result.
In the 0.33.0 compatibility set, two previous passes changed. A combined
footing failed with 700 mm of straight anchorage where 725 mm was required.
An isolated footing had no recorded dowel path and now remains on HOLD.
Read the [migration guide](../migration/python-compatibility-review.md#saved-input-and-result-compatibility)
before reusing a saved design.

## Recheck saved beam results

Version 0.32.1 could return `PASS` for a layout that failed the physical
section check. Rerun [supplied checks](../cookbook/python/beam-supplied-check.md)
and [generated layouts](../cookbook/python/beam-design.md) with the original
actions, materials and bar layers. Refresh dependent rankings, gravity
checks, reports and schedules. Leave quantities on hold when the paths of
multi-leg links are unresolved. Review every failure and hold before reuse.

## Rerun affected continuous slab checks

Rerun 0.31.0 continuous one-way slab checks that used a strip width other than
1,000 mm or whose width you cannot confirm. This applies to built-in and
supplied coefficients. Prioritize results marked `PASS` for narrower strips.
Review the corrected results and refresh any affected reports or exports.
[Slab rerun guide and example](../cookbook/python/slab-continuous-one-way.md#rerun-affected-0310-results)

## When to rerun isolated footing checks

When upgrading to 0.32, rerun saved isolated-footing checks from the earlier
calculation where the minimum directional flexural steel could govern. Include
saved or rejected depth selections that used the preliminary one-way shear
screen. The corrected screen derives its steel percentage after applying the
gross-section minimum area in each direction. Review the revised depth and
reinforcement and refresh affected reports after qualified review.

Also rerun any saved isolated-footing result where the full punching perimeter
touches or crosses a footing edge. The full-interior method now marks that
candidate as held for punching while preserving any independent failure.
Use the result's punching applicability and candidate reasons when reviewing
the saved result.

## Upgrade existing Generic CSV files

Since 0.31.0, strict Generic CSV import requires a finite, positive span for each beam.
Use one of these column headers in the combined CSV or, for a paired import,
in the geometry CSV.

| Units | Accepted headers | Example for a 4.2 m span |
| --- | --- | --- |
| Millimetres | `span_mm`, `Span (mm)` | `4200` |
| Metres | `Span_m`, `Span (m)` | `4.2` |

The import ledger records metre inputs in millimetres. Existing files without
a span column need the actual span for every beam. A missing, blank or invalid
span blocks import. Earlier versions could assume 5 m when the column was absent.

## What “normal release” means

`0.34.0` is a final PEP 440 version. An ordinary
`pip install structural-lib-is456` can select it on a supported Python version.
The package retains Beta maturity: APIs may change before v1.0 and the supported
engineering scope is case-qualified.

The release includes the floor-review CLI and 13 canonical family-facade
journeys. Use the [capability contract](../reference/api-levels.md), the
[family facade cookbook](../cookbook/python/family-facades.md), and the
[evidence crosswalk](../verification/is456-library-first-evidence.md) to confirm
the boundary of a proposed workflow.

## Verification and claim boundary

The release process binds the public wheel and source distribution to the
GitHub release and append-only publication receipt. The exact-wheel acceptance
matrix must cover advertised positive and negative software journeys; consult
the ledger for the selected version's completed evidence.

Publication is not:

- complete IS 456 coverage;
- a stable API guarantee;
- qualified structural-engineering review;
- professional, engineering-use, or construction-use approval;
- Windows Excel or ETABS application acceptance.

Review every project's inputs, assumptions, limitations, status, and outputs
independently with a qualified structural engineer.
