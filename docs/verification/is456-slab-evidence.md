# IS 456 Solid Slab Source and Benchmark Ledger

**Type:** Verification
**Audience:** Developers and engineering reviewers
**Status:** Internal implementation evidence; qualified review required
**Importance:** Critical
**Created:** 2026-08-10
**Last Updated:** 2026-12-29

## Source lock

| ID | Identity | Permitted implementation use | State |
|---|---|---|---|
| `SLAB-SRC-IS456-A5` | Controlled IS 456:2000 copy through Amendment 5, SHA-256 `964e270593392a0dea28b8c7c9ff1e0e730bbea912f8a903e8a86c7bb34d9264` | Owner-authorized implementation and public distribution of required formulas, normalized tables, limits, figure-derived values, lookup and interpolation; protected prose/images excluded | Implementation and approved-scope normalized-data distribution authorized |
| `SLAB-SRC-IS456-A6` | Amendment 6, June 2024, SHA-256 `4fc24999d133d6197088d6998da4ac4020f08bfd24c7bbcf9c24e8aa1a388881` | Amendment-impact review | Controlled copy; no slab change identified by the existing evidence record |
| `SLAB-SRC-NPTEL-18` | IIT Kharagpur/NPTEL, Module 8 Lesson 18, One-way Slabs | Public secondary explanation and benchmark B02 | Accepted as independent educational evidence, not primary-code approval |
| `SLAB-SRC-NPTEL-19` | IIT Kharagpur/NPTEL, Module 8 Lesson 19, Two-way Slabs | Public secondary explanation and benchmark B04 | Accepted as independent educational evidence, not primary-code approval |

The private corpus manifest declares `private_only=true`,
`public_distribution_allowed=false`, and `review_state=UNREVIEWED_SOURCE_CORPUS`.
Those flags apply to the protected source corpus itself, which remains private;
they do not describe the separately authorized normalized code data. The owner
authorized implementation on 2026-08-10 and confirmed source/licensing
permission for public distribution of approved-scope normalized data on
2026-08-11. The canonical decision is
[`is456-public-distribution-permission.json`](is456-public-distribution-permission.json),
and the release path validates it fail closed. Agents must not report this gate
as pending or request it again unless the owner explicitly changes the decision.
Runtime results retain table, case, aspect-ratio, interpolation, and amendment
provenance; external coefficient carriers remain available.

## Clause and behavior map

| Calculation behavior | Primary reference area | Public corroboration | Runtime policy |
|---|---|---|---|
| One-way/two-way classification | Cl. 24.1 and 24.3 | Lesson 18 pp. 5-6 | Ratio is computed from explicit effective spans; no support is inferred |
| Continuous one-way coefficient domain | Cl. 22.5 | Lesson 18 p. 7 | At least three spans, uniform section/load acknowledgement, span variation no more than 15 percent, and no redistribution |
| Slab reinforcement minimum, diameter and spacing | Cl. 26.5.2.1, 26.5.2.2, 26.3.3 | Lesson 18 pp. 8-11 | Deterministic provided-bar checks |
| Two-way middle/edge strips | Annex D | Lesson 19 pp. 4-5 | Middle strip 3/4; two edge strips 1/8 each |
| Restrained-corner torsion | Annex D, D-1.8 to D-1.10 | Lesson 19 pp. 7-8 | Full, half, none, or free-to-lift disposition from physical adjacent edges |
| One-way slab shear | Cl. 40.1, 40.2.1.1; Tables 19 and 20 | Lesson 18 pp. 6 and 15 | Existing packaged Table 19/20 lookup plus slab-depth factor; no automatic stirrup design |
| Span/depth serviceability | Cl. 23.2.1 and Cl. 24.1 | Lessons 18-19 | Explicit support or reviewed limit carrier; direct deflection remains held |

## Accepted benchmark ledger

| ID | Inputs | Expected values | Tolerance |
|---|---|---|---|
| `SLAB-B01` | Simply supported one-way: `Lx=3 m`, `wu=10 kN/m2`, one-metre strip, `d=125 mm`, M20/Fe415 | `Mu=11.25 kN m/m`, `Ast=260.7266304 mm2/m` | moment `1e-12`; steel `1e-7 mm2` |
| `SLAB-B02` | Continuous one-way Lesson 18 Problem 8.1: `L=3 m`, `D=140 mm`, `d=115 mm`, M20/Fe415, `wu=14.25 kN/m` with reviewed external coefficients `1/12`, `1/10`, `0.4` | positive `10.6875`, negative `12.825 kN m/m`; shear `17.1 kN/m`; lesson steel `270.615` and `328.34 mm2/m`; canonical 0.36/0.42 stress-block steel `270.835` and `328.665 mm2/m`; `tau_v about 0.148 N/mm2` | actions `1e-12`; canonical steel `0.001 mm2`; lesson comparison `0.35 mm2`; shear stress `0.001 N/mm2` |
| `SLAB-B03` | Interior two-way compatibility route: `Lx=4 m`, `Ly=6 m`, `wu=10 kN/m2`, external `alpha_x=.08`, `alpha_y=.06` | `Mx=12.8`, `My=9.6 kN m/m` | `1e-12` |
| `SLAB-B04` | Restrained two-way Lesson 19 Problem 8.2: `Lx=4 m`, `Ly=6 m`, `wu=15.5 kN/m2`, two adjacent discontinuous edges, reviewed coefficients `0.075/.056/.047/.035` | negative `Mx/My=18.6/11.656`, positive `13.888/8.68 kN m/m`; shear `31 kN/m`; corner zone `800 mm` | actions `0.01 kN m/m`; shear `1e-12`; zone `1e-12 mm` |

## Holds and claim ceiling

- Built-in coefficient data and interpolation are authorized implementation and
  public-distribution scope within approved features. Protected source prose,
  page images, and unrelated standard content remain excluded.
- Unequal-span or unequal-load continuous analysis beyond the accepted
  coefficient-method domain is unsupported; no elastic envelope is inferred.
- Direct deflection remains held until a slab-specific route validates explicit
  service actions and combinations, load duration, reinforcement positions,
  cracking/effective inertia, creep and shrinkage against independent slab
  benchmarks. Crack width likewise requires validated explicit bar geometry,
  cover, neutral-axis depth, exposure limit, and service steel stress or strain.
- Each public route consumes one caller-selected factored UDL or one declared
  coefficient-method action basis. Built-in coefficient resolution does not
  generate project load combinations, patterns, concentrated/opening effects,
  or an envelope.
- Ordinary one-way concrete shear is checked for the beam/wall-supported UDL
  domain. A capacity failure requires increased depth or separate engineering;
  automatic slab shear reinforcement design remains held.
- Punching shear is not applicable to the supported beam/wall-supported UDL
  solid-panel routes. Column-supported and flat-slab punching is a separate held
  extension.
- Passing software tests demonstrates arithmetic and contract behavior only.
  Construction use requires project-specific checks and qualified structural-
  engineering approval.

## Implementation verification — 2026-08-10

- Focused slab, semantic-contract and FastAPI checks passed as a 121-test set.
- The complete repository suites passed: 5,532 Python tests with 3 skipped and
  6 deselected, 388 FastAPI tests, and 241 React tests.
- `./run.sh frontend check` passed lint, all React tests, TypeScript and the
  production build; `./run.sh check --quick` passed 10/10 and the integrated
  repository gate passed 30/30.
- Live Chromium verification loaded `/workbench/slabs` without an error overlay
  or captured console errors. The built-in continuous sample returned
  `10.688/12.825 kN m/m` with Table 12/13 provenance; editing its span made the
  result stale and disabled passport export. The oriented B04 two-way sample
  returned `18.600/13.888/11.656/8.680 kN m/m` with exact Table 26 provenance.
- This evidence supports the bounded software behavior only. The normalized-data
  public-distribution permission gate passed on 2026-08-11; each release still
  requires separate owner authorization, and project use still requires
  qualified structural-engineering review.

## IS456-SLAB-001A closeout evidence — 2026-08-10

- Complete simply supported one-way service and FastAPI results retain the B01
  arithmetic while reporting `complete_workflow_checks_composed`; their nested
  limitations no longer claim that detailing, serviceability, or shear are
  pending. The original compatibility flexure function retains
  `flexure_only_pending_p8`.
- External and built-in two-way workflows retain B04/Table 26 provenance and
  ordinary checks without the contradictory built-in-coefficient hold. The
  Table 27 free-corner workflow returns zero negative coefficients and no
  restrained-corner torsion; an all-edge-continuous restrained panel resolves
  Table 26 case 1.
- The React workbench covers B02 action-location selection, the B04 coefficient/
  strip/torsion review surface, Table 27 free-corner topology, another restrained
  topology, ordinary shear and explicit punching boundaries, and an inadequate/
  review-required result. Stale input still disables passport export.
- Focused slab/capability semantics passed; focused slab FastAPI transport passed
  5 tests with 12 deselected; focused React passed 5 tests. Frontend lint, all
  244 React tests, TypeScript, and the production build passed. The quick gate
  passed 10/10.
- The initial full repository gate passed 29/30; its sole failure was traced to
  the two beam return-annotation changes introduced by slab-lineage commit
  `7bb1512f`. After the explicitly authorized surgical restoration to the
  origin/main module-qualified annotations, the narrow manifest check and final
  full repository gate passed 30/30 without editing the generated manifest.
- These are software and interface results only. Approved-scope normalized-data
  distribution permission passed on 2026-08-11. Per-release owner authorization
  and qualified structural-engineering review remain separate gates.

<a id="supplied-strip"></a>
## S1 · Supplied reinforcement in ordinary slabs

**Source correction, 19 December 2026.** Recompute previous results from
their original inputs. Start with [a single strip](../cookbook/python/slab-one-way.md#supplied-strip-in-source).
A required area and a limiting moment describe sizing. After sizing, resolve
the actual steel on the tension face of each active region. Use one metre
for local force and resistance, retaining original physical strip totals
where required. In declared-depth mode the caller gives one depth per
direction for both faces. The [placed workflow](../getting-started/python-quickstart.md#change-a-slab-layout)
instead resolves the centroid for each face and direction from clear cover,
bar diameter and crossing order. Both modes exclude compression steel.

1. Separate nominal distribution, edge and zero-moment checks from bending.
   Apply signed demand to simple midspan, each continuous region and each
   active X/Y support and span. Preserve independent spacing, shear, corner
   coverage and service outcomes. The direct service route has no ULS action.
2. For a supplied periodic layer, solve force equilibrium using the
   [IS 456 flexural assumptions and stress block](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=82)
   with the [steel law](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=83).
   Keep the existing rounded `0.87 fy` for sizing. Use `fy / 1.15` and
   `Es = 200,000 N/mm²` for the actual steel response and limiting strain.
   Compare the equilibrium tensile strain with `0.002 + fy / (1.15 Es)`.
   On failure retain the equilibrium diagnostic and withhold resistance.
3. Keep the signed governing rows in `slab.check_action_set`. The
   `section_flexure` ratio is the sizing limit. The additional
   `supplied_strain` and `supplied_resistance` checks belong to each
   supplied layout. A failed strain check remains FAIL with the unavailable
   resistance reported separately. An unrelated HOLD must preserve that failure.

### Supplied slab placement

The [continuous example](../../Python/examples/supplied_slab_workflow.py)
reproduces a support failure hidden by reusing the bottom depth. For the
160 mm slab, the bottom is at 134 mm. At 25 mm top cover the 12 mm support
bar lies at 129 mm if outermost or 117 mm behind a 12 mm distribution row.
At 125 mm pitch the area remains 904.779 mm²/m. Moving it inward changes the
equilibrium steel stress from 434.783 to 433.217 N/mm². Its strain falls
from 0.004764 to 0.004022, below the Fe500 threshold of 0.004174.
The 36.898 kN·m/m equilibrium moment is diagnostic only.

* Use signed per-metre cuts. Width scales physical totals once. For solid
  slabs the span/depth screen uses the bottom main depth or the smaller bottom
  panel depth. Across declared and placed layouts the shear screen uses
  the minimum depth and minimum steel area over active rows, including
  negative support cuts. These separate bounds may occur at different
  positions. See the [F11 shear threshold](../planning/engineering-verification.md#f11-supplied-slab-results).
* Check the span inventory before using Table 12 or 13. Only a run with
  at least four spans has an interior support away from both end spans.
  Use the same short effective span in strength and the service screen.
  Preserve active axes when attaching external coefficients. Retain signed
  cuts, bar checks, shear and the reviewed limit even if sizing exceeds
  the singly reinforced limit. Mark missing service evidence separately.
* Replay the 216 original S1 inputs separately. In the placement study
  apply two orders to every schedule. Continuous variants copy the main
  schedule to the top and use a 12 mm distribution layer. The two-way
  companions use a 3.5 m square interior panel with both signs active.
  Compare each cut to a closed-form steel-segment solution. For each of
  63 FS1 schedules, also reverse the top and bottom orders independently
  and solve equilibrium over the physical strip including displaced concrete.
  Verify all eight regions and retain the opposite-steel evidence boundary.
* [Solid slab tests](../../Python/tests/integration/test_slab_supplied_flexure.py)
  and [flat slab tests](../../Python/tests/integration/test_flat_slab_supplied.py)
  pin the numerical controls, invalid layouts and saved-request behavior.
  Positive space between opposing mats establishes fit only. Bar gaps,
  support details and construction acceptance require separate evidence.

### Independent comparison

The solver balances forces by varying neutral-axis depth. The reference
instead eliminates depth, then solves one quadratic per linear steel segment.
For stress `m ε + c` and concrete strain `εc = 0.0035` the equation is
`(m ε + c)(ε + εc) = 0.36 fck b d εc / As`. Retain the root in the active
strain interval and take moments separately about the compression face.
The reference does not assume yielding after crossing the strain limit.

For M20, Fe500, 150 mm thickness, 124 mm depth and 9.8 kN·m/m, the
limiting strain is 0.00417391 and the limiting neutral axis is 56.555 mm.

| Bars | Area mm²/m | Neutral axis mm | Strain | Equilibrium kN·m/m | Usable resistance kN·m/m |
|---|---:|---:|---:|---:|---:|
| Ø12 at 100 mm | 1130.973 | 66.255 | 0.00305044 | 45.878 | Withheld |
| Ø12 at 125 mm | 904.779 | 54.636 | 0.00444342 | 39.752 | 39.752 |

The [executable cases](../../Python/tests/integration/test_slab_supplied_flexure.py)
cover 216 synthetic requests using three slab routes, M20/25/30, Fe415/500,
Ø10/12/16 and four pitches. Each route changes 13 of 72 prior passes to
FAIL and retains 59. Force and moment residuals are checked in software
before rounding. The [multiple-action controls](../../Python/tests/integration/test_slab_supplied_actions.py)
also exercise negative supports, both directions and missing rows.

For the conditional P1 and P3 simply supported Y strips, 33 and 40 Ø10
bars over 5 m give 25.802 and 30.665 kN·m/m respectively at 125 mm depth.
The 4 m ULS strip demand of 24 kN·m/m clears local flexure. Final movement
of 19.770 and 18.248 mm still exceeds 16 mm under the retained SE6 history.
These results do not qualify a panel, building or connection. Flat slabs
and combined footings require their own layer evidence. D13D remains on hold.
