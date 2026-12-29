---
owner: Main Agent
status: active
last_updated: 2026-12-29
doc_type: reference
task: INDIA-2-FLAT-ACCEPTANCE
---

# INDIA-2-FLAT Focused Family Acceptance Evidence

## Acceptance decision

**ACCEPT** the implemented flat-slab family within its written boundary. The
exact integrated G0/A-E starting head was
`b04d80653484a8dc43e8ff73936d8171e4b65d40`. The supported public route remains
one equal-span square interior solid panel in a minimum three-by-three
orthogonal column grid under identical uniform gravity loading, using the
direct design method and one centred square interior-column concrete-only
punching check.

This receipt adds no calculation or product scope. Unequal or rectangular
panels, fewer than three continuous spans, exterior panels, edge/corner or
offset columns, drops, heads, marginal beams or walls, openings, patterned or
nonuniform loading, concentrated actions, unbalanced moment transfer,
punching-reinforcement design, equivalent-frame or FEM analysis, direct
deflection, crack width, automatic sizing, prestress, seismic/progressive-
collapse design, fire, React, and release remain held. Qualified engineering
review remains mandatory and complete engineering approval remains false.

<a id="fs1"></a>
## FS1 · Supplied reinforcement in eight regions

The earlier workflow checked sizing, area and detailing. It never solved
equilibrium for the steel supplied in each strip. Recompute saved requests.
The following comparisons use the source implementation and synthetic inputs.
The historical receipt below remains specific to its original version.

### Frozen comparison

All 63 inputs passed at `b8be8bd6`. The square panels span 5.0, 5.5 or
5.8 m between 500 mm square columns, with 300 mm overall depth, M30,
Fe500, 19.5 kN/m² factored gravity and 250 mm reviewed effective depth.
Only the X column-strip support bars vary. Cross 12, 16 and 20 mm bars
with pitches of 50, 60, 75, 80, 100, 120 and 150 mm. Other bars and
extensions follow the [family recipe](../cookbook/python/flat-slab-regular-interior.md).
The compared developed layouts assume 20 mm clear cover on each face,
continuous bottom bars and a synthetic development and restraint review.

| Basis for the same 63 panels | PASS | FAIL | HOLD |
|---|---:|---:|---:|
| Original request, declared depth and periodic tension layer | 42 | 21 | 0 |
| X outer on each face, missing bottom review | 0 | 15 | 48 |
| X outer on each face, reviewed bottom mat | 48 | 15 | 0 |
| Y outer on each face, reviewed bottom mat | 45 | 18 | 0 |
| Schedule and axes exchanged together, reviewed | 48 | 15 | 0 |

The 15 original flags persist for 16/50 and 20/50, 60, 75 and 80 at
all three spans. Even taking the opposite steel at full yield and ignoring
concrete displacement cannot meet the strain limit. The original 250 mm
single-layer check also rejects 16/60 and 20/100. With X outer the
16/60 row has d = 272 mm, d′ = 25 mm and x = 120.365 mm against
124.057 mm (rounded). With Y outer its d falls to 260 mm, d′ rises to
35 mm and x = 120.435 mm exceeds the 118.58 mm limit. Changing the
reviewed inputs changes the section. Never replace a failing original
with the result for an alternative.

### Independent basis and scope

- IS 456 Cl. 31.1.1, 31.4 and 31.5.5 give the two half widths, the
  applicable clear span and strip shares. Check support and span demand
  separately. In each axis the positive total less the signed negative
  total is the static moment. The two column half strips together are L/2
  and the middle strip takes the remainder. Divide each signed moment by
  its own width in metres for the periodic check. Finite bar counts,
  edge offsets and anchorage design require additional information.
- The external reference solved in tensile strain by safeguarded secants
  across each full width. Production bisects neutral axis depth per metre.
  With e positive in tension at the main steel, x = 0.0035 d/(0.0035 + e).
  Balance concrete 0.36 fck b x plus the opposite net force with the actual
  tension force. Use signed compatibility at d′ and subtract only displaced
  compression concrete. Take moments about both the compression face and
  tension row. Apply Cl. 38.1(f), Figures 21–23 and Annex G with unrounded
  design steel stress. The separate sizing screen retains 0.87 fy.
  [Source standard](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf).
- The [regression matrix](../../Python/tests/integration/test_flat_slab_supplied.py)
  retains independent depths and both equilibrium checks. The external
  reference compared 2,520 strip evaluations across five scenarios with
  absolute tolerances of 1e-7 mm and kN m, 1e-11 strain and 1e-5 N for
  force closure. Those tolerances measure numerical agreement for the
  same idealisation. They do not describe construction accuracy.
- A positioned support uses only its same-strip bottom row with a review
  reference. Continuity alone is insufficient. Top bars reaching midspan
  need a separate development and overlap check. Unresolved interaction
  holds unless an independent check fails. With no layout only the
  declared single-layer calculation is available. A strain failure has
  no usable resistance. Sizing beyond the singly reinforced boundary fails
  this bounded method and has no required area. Preserve separate extension,
  detailing, reviewed span/depth and punching results. Direct deflection,
  cracking and full engineering acceptance remain outside this route.

The [F11 source replay](../planning/engineering-verification.md#f11-supplied-slab-results)
also checks the top extension from the face in mm and both span/depth
axes. For the no-drop basic limit use 26 × 0.9, with a further factor
of 10,000/L for spans L above 10,000 mm. Keep the separate punching
decision when the 11 m service control fails. Recompute serialized inputs
on the selected build.

## Public clause and source evidence

The Python and REST results expose IS 456:2000 Clauses 23.2, 26.3, and
31.1-31.7; normalized Figure 16 length rules; standard and amendment source
IDs; explicit mm, kN, kN m, kN/m2, and N/mm2 units; the accepted case;
retained cases; and benchmark `INDIA-2-FLAT-HAND-01`. Approved-scope formulas,
limits, case identifiers, and provenance are public repository content.
Controlled source PDFs, page images, and copied clause prose are not repository
artifacts.

## Independent benchmark replay

The frozen benchmark was recomputed independently of the flat-slab kernel and
compared with the public workflow. Governing clear span `5500 mm`, total static
moment `442.40625 kN m`, column-strip negative steel
`1993.0759957303314 mm2`, reviewed span/depth utilization
`0.9861932938856016`, tributary reaction `702 kN`, punching shear
`690.7368 kN`, and concrete-only punching utilization
`0.6382120901359107` match within the frozen replay tolerance. The aggregate
result is `PASS`, qualified review is true, and complete engineering approval
is false.

The standard-library [HAND-01 checker](check_flat_slab_hand_01.py) recomputes
the static moments, required steel and minimums, span/depth comparisons,
reaction and critical-section punching quantities. Run it against the
maintained public replay from the repository root.

```bash
replay_file=$(mktemp /tmp/structlib-hand-01.XXXXXX)
./scripts/python_runtime.sh Python/examples/slab_installed_controls_reference.py \
  --case flat-regular-pass > "$replay_file"
./scripts/python_runtime.sh docs/verification/check_flat_slab_hand_01.py \
  --replay "$replay_file"
```

Focused tests also prove valid inadequate reinforcement, detailing,
span/depth, or punching returns typed `FAIL`, while unsupported topology,
material/load/action, geometry, review-evidence, reaction-integrity, non-finite,
and missing-evidence cases fail closed without a design disposition.

## Acceptance finding and truth correction

No calculation, workflow, transport, capability declaration, or manifest
mismatch remained after focused audit. The audit found that the maintained
semantic validator traversed only one typed dataclass level and therefore could
not verify FLAT-E's truthful two-level canonical request paths. It also found
stale planning: the dedicated and parent plans, task board, and next-session
brief still described FLAT-E as a candidate or FLAT-G0 as next after FLAT-E
had entered `main` through PR #785.

The semantic root cause was a one-level-only test helper, not a false public
field declaration. The helper now follows typed dataclass fields recursively,
with cycle protection, so it verifies `request.panel.geometry`, the nested
gravity-load action, and all other declared paths against the actual public
types. The planning root cause was incomplete reconciliation after FLAT-E
integration. This receipt binds acceptance to the exact integrated main base,
promotes no new capability, adds itself to the flat-slab evidence chain, and
moves the next action to decision-only `INDIA-2-FOUNDATION-COMBINED-G0`.

## Focused acceptance gates

- 214 flat-slab kernel, public workflow, FastAPI, capability, manifest,
  semantic, clause-data, traceability, and API-manifest tests passed.
- Independent hand arithmetic matched every frozen benchmark quantity and the
  public `PASS`/qualified-review/false-approval disposition.
- Architecture validation found 0 violations across 186 files and import
  validation found 0 broken imports across 623 Python files.
- API documentation, compatibility, exact OpenAPI snapshot, and schema
  snapshot checks passed for the unchanged 79-endpoint public surface.
- The deterministic manifest is current at 11 supported and 10 held families;
  all 79 endpoints have direct tests and actionable cross-layer parity is
  100 percent.
- All 1,216 internal links, touched folder indexes, the token-efficiency check,
  and the quick repository gate pass.
- Required hosted PR checks must pass on the unchanged reviewed head before
  this acceptance receipt can enter `main`.

The broad Python suite and 30-check repository gate remain deferred until all
intended INDIA-2 families are integrated, unless an outcome-changing
repository-wide issue appears earlier. The next packet is
`INDIA-2-FOUNDATION-COMBINED-G0`; it is decision-only until its own source,
analysis model, supported geometry/action boundary, benchmark, units, and
exclusions return GO.
