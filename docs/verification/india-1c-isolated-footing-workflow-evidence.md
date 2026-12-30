---
owner: Main Agent
status: active
last_updated: 2026-12-30
doc_type: reference
task: INDIA-1C
---

# INDIA-1C Composed Isolated-Footing Workflow Evidence

INDIA-1C publishes the existing bounded concentric isolated-footing composition
through `structural_lib.services.api` and the package root. F1 and F2 extend
the source workflow. [F06](../planning/engineering-verification.md#f06-results)
adds assembled mat checks. The benchmarks below specify zero transverse
movement for nominal geometry. Omission holds placement. Use a reviewed
movement allowance for the actual layout. Recompute saved inputs before using any earlier PASS.

## Source changes after 0.35.0

The [F11 review](../planning/engineering-verification.md#f11-isolated-footing-results)
reproduced the original declarations and alternatives. Keep the same saved
request format. Recompute each requested thickness before selecting a mat.
The declared supporting area must fit that thickness and plan. The column
bars paired with the dowels must also carry the excess. Missing evidence
for the other face above 1 m or an interior punching perimeter that reaches
an edge prevents acceptance. The [strength and selection controls](../../Python/tests/test_footing_layout_search.py)
also retain the governing physical cut when the preliminary screen passed.
Only a current overall PASS is eligible for a cost comparison.

## Supported outcome

`design_concentric_isolated_footing_is456(request)` composes the maintained
service-load sizing, factored flexure, one-way shear, punching shear, load-
transfer, and provided-bar detailing functions. It reports deterministic depth
candidates and fail-closed calculation, detailing, and aggregate statuses.

The request carries distinct service and factored load-combination identities.
Its service axial load must already include footing self-weight and overburden.
Allowable soil pressure and the effective supporting area are explicitly
approved external inputs with retained source and basis fields. Results retain
clause/source provenance and require qualified engineering review.

## Accepted public benchmark

The focused public-contract test fixes a 400 mm square column on a 2000 mm by
2000 mm M25/Fe415 footing under 800 kN service and 1200 kN factored concentric
axial load, with an approved allowable soil pressure of 200 kPa. At the fixed
500 mm overall thickness, the common analysis depth is 400 mm.

- Both governing flexural moments are 192.0 kNm.
- [F08](../planning/engineering-verification.md#f08-results) checks 444 and
  432 mm physical depths. Neither row continues d beyond the cut. The B
  cut governs at 220.8 kN with 0.88122605 utilization. The old 0.95648558
  used the analysis depth and full provided steel.
- Punching utilization is 0.63 and the load-transfer area is 1256.6371 mm².
- Calculation and bottom detailing pass. The aggregate remains on HOLD
  for the missing dowel path. The full record survives JSON serialization.

<a id="f1"></a>
## F1 · Physical dowel paths

The scalar Cl. 34.4 receipt checks area, bar count, diameter, force and the
two declared lengths. Its `geometry_checked` is false. The composed result
checks the path inside each trial pad. Read `dowel_path_check` and aggregate
`status` even if the load transfer and bottom mat both pass.

All five M25 controls have 800 mm² minimum steel. At full tensile stress the
bond is 2.24 N/mm² and the required length is 361.05φ / (4 × 2.24). The
straight upper bound before mat clearance is 500 − 50 = 450 mm. The synthetic
alternative uses full compression, 410 mm straight into the footing, 950 mm
overlap in an 1100 mm column, 50 mm column cover and 13 Ø12 bars on each mat
axis. The 410 mm leg leaves 16 mm above the bars. The Ø20 leg also needs
20 mm clearance. The compression bond is 2.80 N/mm².

| Dowels | Area mm² | Cap mm | Tensile development mm | Declaration alone | Reviewed compression |
|---|---:|---:|---:|---|---|
| 4 Ø20 | 1256.64 | 1000 | 805.92 | HOLD | FAIL |
| 4 Ø20 | 1256.64 | 450 | 805.92 | FAIL | FAIL |
| 8 Ø12 | 904.78 | 410 | 483.55 | FAIL | PASS |
| 10 Ø10 | 785.40 | 410 | 402.96 | FAIL | FAIL |
| 12 Ø10 | 942.48 | 410 | 402.96 | HOLD | PASS |

Assume two equal rows along L. Each dowel touches its matching longitudinal
bar on the inside. Bends return outward along B. No threading through the mat
is assumed. Check centreline radius, outside cover, tail fit, row clearance,
both development lengths and the smaller-bar lap separately. A reviewed
90-degree bend can contribute 8φ in tension. In compression only its axial
projection contributes. Count neither arc length nor horizontal tail twice.
For example, a 325 mm leg and a 40 mm inside radius on a Ø10 bar give a
370 mm projection and 405 mm tensile anchorage before any declared cap.
Treat full tension as a conservative length and direct-lap check on the
concentric case. Uplift and moment transfer are outside scope.

The review reference identifies caller evidence for applicable force and
stress, column cage, splice location, simultaneous laps, splitting,
restraint, confinement, placement tolerances and interaction with other
reinforcement. The bend reference supplies the applicable shape schedule,
minimum inside radius and tail. The software cannot authenticate these
references. Compression stress may be reduced only with a reviewed basis
and sufficient excess-force capacity. The lap still uses the full design
stress. Missing evidence holds the result. Established failures govern.
See IS 456:2000 [development and bends](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=56),
[splices](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=58)
and [transfer](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=79).

<a id="f2"></a>
## F2 · Search before rejection

For each thickness check flexure and punching, then size both layers
using the flexural, gross minimum, spacing and shear bounds. Check actual
steel strain and resistance at the bar centres, end anchorage, and physical
shear in each direction. Only qualifying steel continuing beyond the physical
cut earns increased [Table 19](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=86)
strength. The common design depth retains the nominal supplied percentage
and the original required-steel screen. The larger of the two physical
utilizations governs the final shear result. The screening utilization alone cannot
reject a depth. Prefer a mat that clears the dowels, then minimum total area
with deterministic ties. Continue after a clash. A retained trial on a
nonpassing result provides diagnostics only.

The [executable regressions](../../Python/tests/test_footing_layout_search.py)
cover 3 m square pads, a 450 mm square column and M25/Fe415. Service
pressures are 120, 130, 140, 145, 150, 155, 160 and 165 kPa. The uniform
factored pressure is 1.5 times service. Search 585 through 665 mm in
5 mm steps with d = D − 80 mm and 50 mm cover. Repeat with Ø16 alone.
All 136 original and 136 restricted trials have a feasible bottom mat.
The declarations alone remain HOLD. Add a reviewed synthetic compression
path with 12 Ø12, 440 mm straight and 570 mm overlap. All eight ranges
then reach the lower bound. At 150 kPa, 11 Ø20 each way change shear
utilization from 1.042678 screening to 0.995351 at 585 mm.
The straight bottom bars weigh 157.34 kg versus 133.88 kg for the earlier
615 mm option. Mass uses complete per-bar lengths at 7850 kg/m³ and excludes
dowels, chairs and waste. A shallow solution need not have the lowest cost.

## Independent replay

The [standard-library checker](check_isolated_footing_hand_reference.py)
compares 30 quantities in each of the accepted baseline and gross-minimum-steel
cases. It uses the declared service and factored loads separately, computes
the gross minimum steel and provided Ø12 area, then applies the M25
lower row because the straight bars fall short beyond the cuts.
The rectangular central-band case checks 20 additional quantities, including
plan dimensions, the short-direction steel split, and the provided bar areas
in the centre and outer bands. It takes the selected analysis depth of
570 mm for punching. The physical 592 mm L cut governs one-way shear.

```bash
footing_replay=$(mktemp /tmp/structlib-isolated-footing.XXXXXX)
for case in baseline gross-minimum-steel rectangle-central-band; do
  ./scripts/python_runtime.sh Python/examples/isolated_footing_reference.py \
    --case "$case" > "$footing_replay"
  ./scripts/python_runtime.sh docs/verification/check_isolated_footing_hand_reference.py \
    --case "$case" --replay "$footing_replay"
done
```

## Retained boundaries

Eccentric, partial-contact, and moment-transfer cases remain held, as do
combined, strap, raft and pile foundations. Settlement, soil-structure
interaction, lateral/sliding/uplift/global-overturning checks, edge/corner
punching, and stepped, sloped or arbitrary geometry are not claimed.

This packet receives focused tests, benchmark proof, architecture/import checks,
the quick repository gate, and required hosted PR checks. The broad Python suite
and full repository gate are intentionally deferred until INDIA-1A through
INDIA-1D are integrated, unless an earlier repository-wide outcome risk appears.
