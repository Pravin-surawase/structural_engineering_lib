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
