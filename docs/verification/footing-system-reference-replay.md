---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: verification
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

## Property-line strap footing

Taking moments about the exterior pad centroid and summing vertical forces
gives 1,452 kN and 1,936 kN net service reactions. They give 200 kN/m² net
and 220 kN/m² gross on both pads after adding each carrier. The clear strap
governs at the exterior face with −1,220.111 kN·m and 316.604 kN absolute
shear for the factored case. The compressive stress block requires about
3,374 mm² of top steel and seven 25 mm bars provide about 3,436 mm². The shear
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
balance 0.36 fck b xu against 0.87 fy As and use the lever arm d − 0.42 xu.
The separate minimum is 0.85 bd/fy. Top demand needs 1,009.62 mm²
and five Ø20 provide 1,570.80. Bottom demand needs 884.84 mm².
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
| 2 Ø16 | 84.06 | 111.62 | 333.41 | FAIL |
| 3 Ø16 | 123.54 | 152.18 | 337.41 | FAIL |
| 4 Ø16 | 161.32 | 192.66 | 340.26 | FAIL |
| 5 Ø16 | 197.41 | 232.99 | 342.20 | PASS within scope |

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
