---
owner: Main Agent
status: active
last_updated: 2026-12-30
doc_type: reference
---

# Combined and strap footing reference replay

These example inputs exercise the bounded IS 456 workflows. Their source and
review references identify fictional verification fixtures. Use the matching
source build or an isolated installation of its wheel.

## Run the examples

From the checkout root, use the worktree-bound Python interpreter. With a wheel
installation, use the installed environment's interpreter and copies of the
two scripts and fixture JSON files.

```bash
for family in combined strap; do
    fixture="docs/verification/india-2-foundation-${family}-acceptance-nonfrozen-replay.json"
    ./scripts/python_runtime.sh Python/examples/footing_system_reference.py "$family" "$fixture" > "$family-replay.json"
    ./scripts/python_runtime.sh docs/verification/check_footing_system_hand_references.py "$family-replay.json"
    ./scripts/python_runtime.sh Python/examples/footing_system_reference.py "$family" "$fixture" --case bearing-fail
    ./scripts/python_runtime.sh Python/examples/footing_system_reference.py "$family" "$fixture" --case scope-refusal
done
```

The baseline returns `PASS` with qualified review required. The bearing
variant lowers the allowable pressure to 100 kN/m² and returns a completed
`FAIL`. The scope-refusal variant removes the carrier cancellation approval
for combined footings or the transfer verification for strap footings.
It returns the contract error as `rejection` with no calculation result.

## Symmetric combined footing

The 7.2 m × 3.0 m footing carries two identical 900 kN service loads and
25 kN/m² distributed carrier pressure. The gross service pressure is
108.333 kN/m². Factoring the actions by 1.5 gives 162.5 kN/m² gross and
125 kN/m² net. Canceling the approved carrier for structural actions leaves
375 kN/m upward across the footing width. The left free body gives −675 kN·m
at mid-length and +187.5 kN·m at the outer column faces. Each square punching
perimeter is 5,600 mm, with 1,105 kN demand after subtracting the net reaction
inside the perimeter. The transfer minimum is 1,800 mm² per column and the
six 20 mm dowels supply about 1,885 mm².

[Typed API and all request fields](../cookbook/python/combined-footing-symmetric.md) ·
[Detailed arithmetic and original scope evidence](india-2-foundation-combined-family-acceptance-evidence.md)

<a id="cf1"></a>
## CF1 · Supplied combined footing reinforcement

**Source correction, 19 December 2026.** Recompute old requests.
[Run the finite-row example](../cookbook/python/combined-footing-symmetric.md#check-supplied-rows-in-source).
The original supported geometry, load symmetry and uniform net pressure
still apply. This calculation does not resolve horizontal forces, torsion,
soil response or the paused D13D connection.

### Supplied footing edits and anchorage

The 6 m **F0** combined case differs from the 7.2 m reference above.
From each exterior column face only 1000 − 500/2 − 50 = 700 mm fits.
Under the full-stress straight-bar screen the required length is
16 × 0.87 × 500 / (4 × 1.6 × 1.5) = 725 mm. The original declaration
of 800 mm overstated the physical length. Preserve that request as FAIL.
IS 456:2000 Cl. 34.2.4.3 and 26.2.1 govern the section and development
check. No credit is taken for a reduced stress or a return.

For each full-length row credit the lesser of the declaration and the run
to the covered end from the checked plane. Use mid-length for inter-column
top steel and the column face for transverse bars. Combined compression
dowels are bounded by D minus cover into the footing. This is an upper
bound. The column-side length is supplied. Paths, mat clearance and laps
remain outside combined scope. The concentric isolated workflow checks
the explicit path and uses the bend arc for mass and the applicable
development credit for anchorage.

[Run the comparison](../../Python/examples/README.md#supplied-footings-and-depth-comparisons).
For CF1 case 80 the counted transverse row at d = 450 mm fails strain.
The touching X-outer and Y-outer alternatives give 474 and 490 mm
respectively and pass. These are distinct drawings. Keep the original
failures. A transverse resistance per metre still has one physical count
over all 6 m. Use 7850 kg/m³ with actual centreline lengths.

### Checks added in source after 0.35.0

See the [F11 controls](../planning/engineering-verification.md#f11-combined-footing-results).
Read the service pressure, four longitudinal cuts, transverse cut for
a one-metre strip and both punching perimeters from `summarize(result).checks`.
For the transverse row measure the full count only once. A supporting
area that cannot fit the pad fails transfer at both columns. Thickness
above 1,000 mm needs evidence for the missing top transverse row.
Retain that HOLD even if another check fails. Neither outcome can be priced.
Rerun from the original input whenever the build or drawing changes.

### Which layout is being checked?

- With the original approved pitch and common effective depth, the result
  checks periodic steel only. Each depth must fit under the cover and bar
  stack. If neither crossing order can attain it the result fails. If
  just one can, require the schedule and return HOLD unless another
  check already fails. A periodic PASS cannot establish installed positions.
- For touching bottom steel at cover, specify `bottom_outer_layer` alone
  with the usual diameter and maximum pitch for each row. Count one more
  bar than the ceiling of covered centre distance divided by maximum pitch.
  Move the inner row inward by the full outer diameter.
- Alternatively supply all three actual counts and effective depths for finite uniform
  rows. Partial input is outside the contract. Use the top and bottom
  longitudinal counts over footing width B. Distribute transverse bars
  over length L. End-bar centres are a cover plus one radius from each
  edge. Actual pitch is (distribution width − 2 cover − diameter) / (n − 1).
  Check the actual clear gap, diameter, pitch limit and submitted maximum.
  Use n × bar area across B for longitudinal bending and n × bar area ×
  1000 / L for the transverse metre. No rounding up of a supplied count.
- Measure d from the opposite compression face. In a top-down coordinate
  system the top longitudinal centre is at D − d(top), the bottom
  longitudinal centre at d(X), and the transverse centre at d(Y).
  Check opposite-face separation, cover, the common lower bound and
  the gap between the two crossing bar surfaces. The finite schedule
  may place bars deeper than the common value. Keep forces, service
  pressure, supports and reinforcement evidence on the same revision.
- Use the signed midpoint and column-face actions for the corresponding
  longitudinal face. Positive means bottom tension. The transverse
  cantilever uses bottom steel. Each active section balances its supplied
  tension force against concrete compression, without credit for opposite
  steel. Inactive top steel retains its detailing checks. Both slabs and
  footings use the [same rectangular equilibrium](is456-slab-evidence.md#supplied-strip).
  The sizing limit remains distinct from actual resistance.
- Recompute the one-way cuts and Table 19 percentages with the local
  depth and supplied tension steel. Use the nearer cut and lesser area
  if the candidate inner cuts straddle a reversal. A cut outside an
  unloaded projection stops at its free edge. The bounded punching
  model uses the shallower bottom depth for both the square perimeter
  and stress denominator. This is a conservative modelling choice.
  Keep the two punching checks, carrier cancellation, bearing and
  transfer calculations independent.

The method follows the [IS 456 footing provisions](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=78)
and [flexural strain assumptions](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=82).
Only the represented straight, uniform layers are checked. Site placement,
anchorage paths, dowel clashes, restraint, durability, settlement and
professional approval require separate evidence.

### Independent controls

The [executable matrix](../../Python/tests/integration/test_combined_footing_supplied.py)
covers two 500 mm square columns at 1.1 and 4.9 m on a 6 × 2.6 m footing,
D = 550 mm, approved d = 450 mm, 50 mm cover and Fe500. Vary the load per
column over 600, 675, 750 and 825 kN, concrete over M25 and M30, transverse
diameter over 12, 16 and 20 mm, pitch over 50, 55, 60, 65, 75, 100 and
125 mm. These 168 synthetic layouts all passed before CF1.

| Model | Pass | Fail |
|---|---:|---:|
| Original periodic area, declared d | 140 | 28 |
| Finite rows with transverse d held at 450 mm | 140 | 28 |
| Finite rows with longitudinal steel outermost | 144 | 24 |
| Finite rows with transverse steel outermost | 144 | 24 |

Use a right-hand free body for the eleven stations. For P per column
and x in metres the moment is P[(6 − x)²/6 − max(1.1 − x, 0) − max(4.9 − x, 0)].
The net pressure is 2P/15.6 kPa. The matching carrier cancels for strength
but remains in gross bearing. The transverse moment per metre is net
pressure × 1.05² / 2. The independent calculation solves the piecewise
steel law in strain space. Check equilibrium before rounding. All 2,016
sections met residual bounds of 0.00001 N and 0.0000001 kN·m over the
represented width. Those bounds apply to numerical replay.

For P = 675 kN, M30, Ø20 at a maximum pitch of 60 mm and 99 transverse
bars, the transverse action is 47.704 kN·m/m. The limiting tensile strain
is 0.00417391.

| Transverse d, mm | Tensile strain | Usable resistance, kN·m/m |
|---:|---:|---:|
| 450 | 0.00406666 | Withheld |
| 474 | 0.00444995 | 870.746 |
| 490 | 0.00471830 | 906.806 |

The 24 previously flagged cases fail on all four models. The four
M30/Ø20/60 cases change only with a different layer position. A passing
alternative cannot replace the original request. The 672 results are
sensitivity trials, with no inference about defect prevalence in buildings.

## Property-line strap footing

Taking moments about the exterior pad centroid and summing vertical forces
gives 1,452 kN and 1,936 kN net service reactions. They give 200 kN/m² net
and 220 kN/m² gross on both pads after adding each carrier. The clear strap
governs at the exterior face with −1,220.111 kN·m and 316.604 kN absolute
shear for the factored case. The compressive stress block requires about
3,376 mm² of top steel and seven 25 mm bars provide about 3,436 mm². The shear
comparison uses M30 Table 19 interpolation and limits the vertical links to
415 N/mm². The two footing slabs and the transfer regions rely on supplied
verification.

[Typed API and all request fields](../cookbook/python/strap-footing-property-line.md) ·
[Detailed arithmetic and original scope evidence](india-2-foundation-strap-family-acceptance-evidence.md)

The companion checker imports only the Python standard library. It derives
the recorded quantities from the example input and compares them against the
result. Its scope is these two geometries, their declared actions and the
quantities the script compares. Each engineering result retains qualified
review, and the reference gives no construction approval.

### Reading a strap result after 0.35.0

The original [hand check](india-2-foundation-strap-g0-scope-evidence.md)
uses 0.87 fy and a rounded neutral-axis limit. Keep it to reproduce the
published version. Run the checker from the same revision as the example.
The current 500 × 950 mm calculation at d = 850 mm gives 2,790.169 mm²
required and 960.921 kN·m resistance. The hand figures were 2,788.774 mm²
and 961.337 kN·m. Both clear 916.6875 kN·m. Near a limit the difference
can change the outcome.

Within `result.calculation.strength.flexure`, keep `governing_tension_face`
for the absolute peak and `controlling_face` for the supplied row decision.
Read `top_supplied_flexure` and `bottom_supplied_flexure` separately.
They expose equilibrium, strain, force residual and the moment check.
A missing resistance, ratio or moment verdict means the comparison is
unavailable. Never substitute the equilibrium moment. For a valid overloaded
section the resistance remains numerical and the utilization exceeds one.
The Python summary reports signed demands, each depth, separate failures
and open checks. The HTTP response carries the same strength evidence.

Measure available straight length from each clear-span face. Each run must
develop its own bar diameter and fit before the far edge cover. This screen
uses at least [50 mm for footings](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m11l28.pdf#page=19)
and the supplied nominal cover if greater. Establish actual pad cover, bar
paths, punching, bearing and transfer separately. See the
[F11 evidence](../planning/engineering-verification.md#f11-strap-footing-results).

## ST1 · Both tension faces

Run `./scripts/python_runtime.sh Python/examples/strap_signed_regions.py` with
the matching development source. The [fixed input](strap-signed-input.json)
is synthetic. It uses the [IISc rigid strap idealisation](https://archive.nptel.ac.in/content/storage2/courses/105108069/mod03/lec03.pdf#page=8)
and adds a downward line load over the clear length. The strap receives
no soil reaction. Positive bending puts the bottom in tension. No applied
load reverses.

The 9 m clear length starts 2.4 m from the property edge. Factored net
pad reactions are 900 and 1,200 kN, column compression is 774.642857
and 1,136.357143 kN, and the line load is 21 kN/m. For s in metres
from the exterior pad face, the left and right cuts give the same kN·m.

```text
M(s) = -198.160714286 + 125.357142857 s - 10.5 s²
     = (1200 - 1136.357142857) (9 - s + 1.25) - 10.5 (9 - s)²
```

| Station | Local s (m) | Global x (mm) | M (kN·m) | V (kN) |
|---|---:|---:|---:|---:|
| Exterior face | 0 | 2400 | −198.161 | +125.357 |
| Change of sign | 1.875350 | 4275.350 | 0 | +85.975 |
| Bottom peak | 5.969388 | 8369.388 | +175.992 | 0 |
| Interior face | 9 | 11400 | +79.554 | −63.643 |

For this loading, shear is linear between the two faces. Evaluate each
side of a moment reversal using its own continuous tension row, including
the one-sided shear limits at the common boundary. With zero demand on
one face, keep its minimum steel, fit and anchorage checks and leave its
moment station empty. An infeasible demand on one face does not erase
the other calculation. A point load inside the clear strap would require
a new load model.

**Declared-depth decision.** For the 350 × 600 mm M30, Fe500 strap, use
the approved 500 mm effective depth. Under [IS 456:2000 §38.1 and Annex G](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l6.pdf#page=8),
use the lever arm d − 0.42 xu. Balance 0.36 fck b xu against the
[design stress](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m4l8.pdf#page=8)
times the supplied area. For eligible single rows this stress reaches
fy/1.15. Check [minimum tension strain](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l4.pdf#page=13)
of 0.002 + fy/(1.15 Es), with Es = 200,000 N/mm².
The separate minimum is 0.85 bd/fy. Top demand needs 1,010.12 mm²
and five Ø20 provide 1,570.80. Bottom demand needs 885.29 mm².
Check supplied capacity, strain domain, spacing, cover, both anchorage ends
and the geometric depth upper bound separately. An impossible supplied
depth fails and its nominal calculated capacity cannot be used.

**Positioned comparison.** The 50 mm cover and Ø10 links give assumed
row depths of 70 and 532 mm from the top. Include two Ø8 side bars at
each of 175 and 425 mm. This comparison assumes full development and
zero axial force. Solve axial equilibrium at 0.0035 edge strain with
the design stress-strain curves, deducting displaced concrete. Independent
section targets use a separate bracketed solve and moments about the
compression edge. The calculation uses full-precision coordinates. Rounded
hand values are shown to 0.01 kN·m. The automated capacity comparison
uses 0.0000001 kN·m for the same constitutive model.

| Bottom row | Strap bottom capacity (kN·m) | Positioned bottom (kN·m) | Positioned top (kN·m) | Strap result |
|---|---:|---:|---:|---|
| 2 Ø16 | 84.02 | 111.62 | 333.41 | FAIL |
| 3 Ø16 | 123.49 | 152.18 | 337.41 | FAIL |
| 4 Ø16 | 161.25 | 192.66 | 340.26 | FAIL |
| 5 Ø16 | 197.32 | 232.99 | 342.20 | PASS within scope |

An independent upper bound assigns every bar full design tension and
drops opposing compression moments. With two bottom bars, Σ(0.87 fy Ai yi)
about the top edge gives only 167.13 kN·m. With four bottom bars the
positioned result benefits from the different depths and additional
rows. The strap workflow gives no credit for that unverified contribution.

**Shear control.** The separate 1.6 m clear test uses 189 kN/m, a 624 mm
exterior column coordinate, a 440 × 600 mm strap at d = 525 mm, five
Ø25 above, two Ø16 below and two Ø10 link legs at 300 mm. Both flexural
checks pass. Under [Table 19 and §40.4](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=86)
the exterior 246.07 kN clears 254.60 kN. Just inside the bottom tension
region at global x = 2788.758 mm, 172.59 kN exceeds 170.69 kN. A lower
shear can govern. Changing only the link spacing to 250 mm clears this
bounded strength case. Link design strength is capped at 415 N/mm².

The 264-case synthetic replay changed 20 of 129 earlier passes. Eleven
fail the assumed positioned comparison as well, including two above the
favourable upper bound. Nine more fail the single-row workflow alone.
These figures describe the test set. No service deflection, cracking,
pad transfer, full bar placement or construction approval follows.

## ST2 · Strap row placement

The [worked example](../../Python/examples/strap_signed_regions.py) now
compares three calculations for the same signed demands. Run it from the
checkout root with the repository Python launcher. The public Python
entry is `structural_lib.design.is456.strap_footing.design`. The HTTP
operation is `POST /api/v1/design/strap-footing/property-line`.

### What the caller supplies

Under `materials_reinforcement` in the family request or
`footing.reinforcement` in HTTP, supply all three row centres together.
Use mm from the top concrete surface for **every** ordinate. For the
synthetic 9 m case add the following fields to the existing schedule.

```json
{
  "top_row_from_top_mm": 70,
  "bottom_row_from_top_mm": 532,
  "first_side_row_from_top_mm": 175
}
```

- Supply one continuous, equally spaced row across the inside of each
  horizontal link leg. Each side has the same count, diameter, first
  ordinate and centre pitch. A 250 mm pitch places the second pair at 425 mm.
  The section screen assumes straight link legs. Link bends, erection
  tolerance, multiple layers per face and staggered layouts are outside scope.
- Keep `strap_effective_depth_mm` as the approved common design depth.
  With a drawing, each actual depth must meet or exceed that value and
  fit inside the link. The calculation uses the supplied positions,
  including where the approved depth is smaller. An incompatible depth
  fails. Partial coordinates and inverted primary rows are rejected.
- Without a drawing, `placement.rows_supplied` is false. The calculation
  uses the declared depth on each face, checks necessary dimensional bounds
  and leaves the unknown position-dependent gaps empty. The original
  G0 schedule gives a maximum pitch. Check the stated stack, the least
  space needed by all rows and whether the side rows can span the web
  within both end limits. Supply a drawing for exact gaps. A PASS in this
  mode does not establish actual bar placement. Values for impossible
  geometry are diagnostic only. Recalculate from the inputs whenever
  the drawing, member, materials, loads or evidence changes.

### Independent comparisons

Measure each effective depth from the compression edge to the centroid
of its primary tension row under [IS 456 §23.0](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=49).
For top tension use D − y_top. For bottom tension use y_bottom. The
corresponding geometric ceiling is D − cover − link diameter − half the
row diameter. The declared value, ceiling and actual centroid have
different roles. The section is 350 × 600 mm at M30, Fe500.

| Model | Top d (mm) | Bottom d (mm) | Top capacity (kN·m) | Bottom capacity (kN·m) | Four Ø16 below |
|---|---:|---:|---:|---:|---|
| Approved common depth | 500 | 500 | 289.65 | 161.25 | FAIL |
| Supplied primary rows | 530 | 532 | 310.14 | 172.44 | FAIL |
| Equilibrated all-bar comparison | Multiple | Multiple | 340.26 | 192.66 | Clears pure bending only |

The demand magnitudes are 198.16 above and 175.99 kN·m below. The drawn
bottom row needs 822.26 mm² and has 804.25 mm². Five Ø16 bars raise
primary-row resistance to 211.30 kN·m. The all-bar comparison assumes full
development and cannot override either strap decision. Across the 264
ST1 inputs, 109 clear the declared model and 124 clear the separate
synthetic drawings. Three of the nine earlier conservative rejections
clear with the specified primary rows. Six still require additional
resistance in the bounded model.

The independent calculator sums bar area moments, solves the rectangular
stress block by bracketing equilibrium, and interpolates concrete shear
resistance from the regional tension percentage. For each face compare
the minimum steel 0.85 bd/fy, limiting moment, required steel, neutral
axis, strain domain and actual capacity. The singular minimum and limit
summaries follow the absolute peak. For each signed shear interval use
the same d for stress, percentage, concrete resistance, link resistance
and maximum pitch. The axial development length follows bar diameter,
design stress and bond stress. It stays independent of d and must be
available at both ends. See [IS 456 §§26.2–26.5](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=59)
and [Table 19 and §40.4](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=86).

- **875 mm overall.** With 50 mm cover, Ø10 links and Ø25 above, the
  ceiling is 802.5 mm. Four Ø12 bars at 250 mm pitch occupy 762 mm
  inside only 755 mm. Even after changing the side pitch to 180 mm
  and placing the top row at 72.5 mm, 900.09 kN·m falls below 916.69 kN·m.
- **890 mm overall.** Keep d_declared = 800 mm and y_bottom = 822 mm.
  At y_top = 74.5 and 75.0 mm the six Ø25 bars provide 916.742014 and
  916.101744 kN·m. The latter fails against 916.6875 kN·m. The common
  upper bound is unchanged. At 74.7 mm, 916.486 kN·m also fails, although
  the hand stress approximation clears it. This boundary test demonstrates sensitivity
  to placement. It is unsuitable as a construction tolerance allowance.
- **Clearance.** Check projected vertical gaps against the larger
  adjacent diameter, 15 mm and two thirds of aggregate size. For the
  9 m example a first side ordinate of 104 mm gives 20 mm clear above.
  At 103.99 mm it fails. For required side steel the pitch limit is
  the lesser of 300 mm and web thickness. As a conservative layout check
  include the end intervals to the main rows when their centres are known.
- **Shear.** The earlier reversal example at the actual 532 mm bottom
  depth still fails by 0.05919 kN. The Fe500 control at D = 800 mm has
  only 680 mm available for the 762 mm side stack. Using 165 mm side
  pitch at y = 150, 315, 480 and 645 mm isolates the original grade
  comparison at d = 700 mm on both faces.

The numerical replay uses absolute tolerances of 10⁻⁷ mm, mm², kN and
kN·m, and 10⁻⁹ in stress (N/mm²) and percentage points. Compare rounded
hand values at their displayed precision. Passing the synthetic checks
does not approve a foundation, its connections or a building.
