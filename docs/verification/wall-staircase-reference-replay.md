---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: reference
---

# Braced wall and straight-flight staircase reference replay

Run the first Python block in each linked cookbook page with the matching
StructLib build. It prints three status lines followed by one JSON line.
Save that JSON line to its own file and run the companion checker.

```bash
./scripts/python_runtime.sh docs/verification/check_wall_staircase_hand_references.py wall-result.json
./scripts/python_runtime.sh docs/verification/check_wall_staircase_hand_references.py staircase-result.json
```

The checker uses the Python standard library. It reads the echoed inputs
and derives the checked quantities independently of StructLib. With an
installed wheel, use that environment's interpreter and a copy of the checker.

## Braced wall

The example supplies 2,000 kN of factored vertical compression on a
4 m long, 150 mm thick M20 wall. With rotation restrained at both ends, the
smaller of the vertical and horizontal restraint contributions gives
2,250 mm effective height. The minimum design eccentricity is 7.5 mm.
The frozen benchmark evaluates the additional eccentricity as
`150 × ((2250 / 150) / 50)² = 13.5 mm`, which gives 114 mm of effective
compression thickness and 684 kN/m capacity. Demand is 500 kN/m.
The supplied Ø8 at 250 mm vertical and Ø10 at 250 mm horizontal bars give
201.062 mm²/m and 314.159 mm²/m against minima of 180 and 300 mm²/m.

The benchmark uses a dimensionally consistent squared effective-height
term for the slenderness eccentricity. Consult the controlled IS 456 source
and the documented benchmark convention for clause review. The example
assumes the caller has already reviewed the stated bracing conditions.

[Typed API, fields and overload example](../cookbook/python/wall-braced-axial.md) ·
[Frozen HAND-01 arithmetic](india-2-wall-g0-scope-evidence.md#independent-benchmark-contract)

## Straight-flight staircase

The horizontal span is 5.10 m, with a 2.70 m going between the two effective
landing segments. For the 1.50 m width, the 0.5 and 1.0 landing load shares
produce 8.25 and 16.50 kN/m² factored loading. The factored flight load is
22.897 kN/m². The independent right-hand free body gives lower and upper
reactions of 69.755 and 73.099 kN. The positive maximum moment is
68.049 kN·m/m at 2.511 m from the lower support, within the flight.

The stress block gives 921.196 mm²/m required main steel, compared with
942.478 mm²/m supplied by Ø12 at 120 mm. The basic L/d screening ratio is
22.768 against 20. The owner reports `REVIEW_REQUIRED` and the facade
surfaces `HOLD`. The example verifies a horizontal action model and
one-metre strength checks. It leaves landing reinforcement layout,
development length, and direct serviceability review outside the calculation.

[Typed API, fields and PASS, HOLD and FAIL examples](../cookbook/python/staircase-straight-flight.md) ·
[Scope and publication evidence](india-2d-staircase-publication-evidence.md) ·
[IIT Kharagpur NPTEL Example 9.1](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m9l20.pdf#page=14)
