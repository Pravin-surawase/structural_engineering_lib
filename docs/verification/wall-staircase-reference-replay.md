---
owner: Main Agent
status: active
last_updated: 2026-12-29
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

Amendment 1 to IS 456:2000 confirms the squared effective-height term
in clause 32.2.5. Use this checker only for the original benchmark with
both pairs rotationally restrained. Its total resistance is 2,736 kN.
For mixed support conditions, adjacent load limits and actual grid
clearances see the [F11 wall controls](../planning/engineering-verification.md#f11-braced-wall-results).
Project bracing, cover, aggregate and construction still need evidence.

[Typed API, fields and overload example](../cookbook/python/wall-braced-axial.md) ·
[Frozen HAND-01 arithmetic](india-2-wall-g0-scope-evidence.md#independent-benchmark-contract)

## Straight-flight staircase

The horizontal span is 5.10 m, with a 2.70 m going between the two effective
landing segments. For the 1.50 m width, the 0.5 and 1.0 landing load shares
produce 8.25 and 16.50 kN/m² factored loading. The factored flight load is
22.897 kN/m². The independent right-hand free body gives lower and upper
reactions of 69.755 and 73.099 kN. The positive maximum moment is
68.049 kN·m/m at 2.511 m from the lower support, within the flight.

The hand stress block gives 921.196 mm²/m using 0.87 fy. Equilibrium at
fy/1.15 requires 921.657 mm²/m, compared with
942.478 mm²/m supplied by Ø12 at 120 mm. The basic L/d screening ratio is
22.768 against 20. The owner reports `REVIEW_REQUIRED` and the facade
surfaces `HOLD`. The example verifies a horizontal action model and
one-metre flight checks. Removing each landing load from its support
reaction gives the flight end shears. The higher magnitude divided by
224 mm gives 0.180 N/mm². The support envelope belongs to the landings.
The example lacks both landing schedules and direct deflection evidence.

[Typed API, fields and PASS, HOLD and FAIL examples](../cookbook/python/staircase-straight-flight.md) ·
[Scope and publication evidence](india-2d-staircase-publication-evidence.md) ·
[IIT Kharagpur NPTEL Example 9.1](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m9l20.pdf#page=14)

## SC1 · Landing sections

The [synthetic request](stair-sections-input.json) models one simply
supported longitudinal strip with two collinear landings. It uses the
horizontal projection and a waist normal to the soffit under
[IS 456:2000, 33.1–33.3](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=76).
The prescribed landing shares of 0.5 and 1 apply to the total local
service load. The other half of the lower load belongs outside this strip.
[IIT Kharagpur's worked example](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m9l20.pdf#page=18)
also checks landing reinforcement separately. Its support layout and
detailing cannot be inferred for this synthetic case.

Run from the repository root using the current source.

```python
from pathlib import Path
from structural_lib.design.is456 import staircase

request = staircase.load_json(Path("docs/verification/stair-sections-input.json").read_bytes())
result = staircase.design(request)
design = result.calculation.design
for section in (design.lower_landing, design, design.upper_landing):
    print(section.segment, section.factored_moment_knm_per_m,
          section.provided_capacity_knm_per_m, section.section_status)
assert result.engineering_status.value == "FAIL"
```

For 0.75 + 2.16 + 1.50 m, factored pressures are 7.3125, 22.897469
and 14.625 kN/m². A right cut at the upper junction gives
39.196600 × 1.5 − 14.625 × 1.5² / 2 = 42.341775 kN·m/m.
At 100 mm into the landing, the same calculation with 1.4 m gives
40.542740 kN·m/m. These values use a metre strip. Multiply by 1.5
only for the full-width actions. The flight peaks at 48.846348 kN·m/m.

| Synthetic section or alternative | d (mm) | Demand (kN·m/m) | Supplied capacity (kN·m/m) | Result |
|---|---:|---:|---:|---|
| 250 mm flight, Ø12 at 150 mm | 224 | 48.846 | 56.629 | Flight passes |
| 150 mm upper landing, same bars | 124 | 42.342 | 29.421 | Fails |
| 150 mm upper landing, Ø12 at 100 mm throughout | 124 | 42.342 | 40.892 | Fails |
| 225 mm landings, Ø12 at 150 mm | 199 | 44.564 | 49.827 | Strength clears, span/depth 22.16 needs review |
| 250 mm landings, Ø12 at 150 mm | 224 | 45.305 | 56.629 | Limited checks pass |

The [stress-block calculation](https://archive.nptel.ac.in/content/storage2/courses/105105104/pdf/m3l6.pdf#page=8)
uses actual steel area and limits the neutral axis by both the grade ratio
and the unrounded strain condition. Excess strain demand withholds resistance.
Each section checks its own [slab steel and diameter](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=61),
pitch and [vertical shear envelope](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=86).
For the [tension development screen](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf#page=55),
the example declares matching continuous bars and 650 mm usable at each
end against 564.140625 mm required for Ø12 Fe415 in M20. The length is
the minimum available from relevant cuts through that junction and at
the outer support. Never infer this length from the span. The model
assumes plain Fe250 or deformed Fe415/500. A shorter length fails this
full-stress screen. Missing data, discontinuity or changed main bars
require review even if local capacities suffice. Any known failure governs.

For the historical 144 inputs, 40 failures remain and 104 lack landing
evidence. Separate continuous-bar schedules at 20 mm clear cover give
80 failures, 48 holds and 16 limited passes. Use 0.001 kN·m/m when
reading the rounded table. The numerical regression uses unrounded inputs.
Run `./scripts/python_runtime.sh -m pytest Python/tests/integration/test_stair_sections.py`.

At each simple support the supplementary 26.2.3.3(c) screen uses
max(0, Ld − 1000 M1 / |V|) in mm for M1 in kN·m/m and V in kN/m.
M1 comes from the continuing landing bars and V from the same end.
Credit beyond the centre requires separate evidence. In the 1.14 m
short-span controls the loaded lower and upper seats in separate tests
require 117.079 and 114.945 mm respectively, despite 820 mm of net length.

## SC02 · Bar fit and decision boundaries

The archived grid varies main and distribution diameters, both pitches
and implied main cover on the same 4 m span. Replaying it requires explicit
longitudinal, collinear, cast-in-place solid construction with both landings
spanning with the flight and no stringers. The test controls share one
two-row schedule across all three sections. Of 2,108 earlier passes, 992
lack even minimum cover and 252 more miss the conservative clear gap for
the distribution row. Of the original 772 rejected or failed cases, 90
had overlapping bars that raised an exception. All 772 now report failure.
The revised grid has 864 limited passes and 2,016 failures.

Use a 20 mm mild-exposure floor reduced to 15 mm for main bars up to
12 mm, always respecting each bar diameter. Check both faces. Compare
pitch less diameter with the larger of the bar diameter and declared
aggregate size plus 5 mm. Applying this gap to the transverse bars is a
conservative library screen. With no aggregate input only the necessary
geometric bounds are checked. Clear cover and layer order define the actual
depth, or the depth-only screen assumes the favourable outer main layer.

The full span divided by the shallowest available depth is a conservative
screen. For 10.8 m at 555 mm the ratio 19.459 exceeds 20 × 10/10.8. A missing depth prevents a serviceability pass. Details of bends,
anchorage geometry, cover compliance, local force transfer, inclined axial
effects, cracking and direct deflection still require separate review.
No engineering approval or additional support topology is implied.
