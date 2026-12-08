---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: beginner
tags: [beam, shear, flexure, python]
---

# Check supplied reinforcement at a beam section

Run the example from a clone using a virtual environment with Python 3.11 or
newer. The supplied shear operation is available in the current source build.

```bash
python -m pip install ./Python
python Python/examples/beam_section_closure.py
```

The script prints JSON under `shear` and `flexure`. Each result includes its
effective inputs, engineering state, diagnostics and calculation provenance.
[Example source](../../../Python/examples/beam_section_closure.py)

## Direct rectangular flexure calls

Import these operations from `structural_lib.beam`. The concrete stress
block calculation uses actual steel positions. A member check must also evaluate
placement, shear and anchorage at the applicable station.

| Request or function | Arguments |
| --- | --- |
| `FlexuralCapacityRequest` | Provide `profile_id`, `section_kind` as a `SectionKind`, `web_width_mm`, `depth_mm`, `concrete_strength_n_per_mm2`, `steel_yield_strength_n_per_mm2`, `bars` and `tension_face` as a `Face`. `flange_width_mm` and `flange_thickness_mm` default to null and are required for T and L. `axial_force_kn` defaults to 0 and nonzero axial force is outside this flexure profile. `code_data_revision_id` defaults to `is456-wp01-v1`. |
| `BarPosition` | Give `bar_id`, `diameter_mm`, `x_from_left_mm`, `y_from_top_mm` and physical `face` as a `Face`. The optional `layer` defaults to 1. The y coordinate controls effective depth in flexure. |
| `FlexureCheckRequest` | Give `capacity` and at least one of `positive_design_moment_knm` (zero or positive) and `negative_design_moment_knm` (zero or negative). Both moment fields default to null. The requested moment selects `Face.BOTTOM` or `Face.TOP` for that calculation. |
| `flexural_capacity(request)` | Returns an `OperationResult` with section resistance, neutral-axis depths, bar forces and strain. Check `execution`, `applicability`, `engineering` and `diagnostics` before using the outputs. |
| `check_flexure(request)` | Returns an `OperationResult` after comparing the signed demands and applicable steel limits with the physical capacities. Read the checked face and ratio from `outputs["checks"]`. |

The top-tension check below uses the independent rectangular reference from
the [cantilever example](cantilever-beam-check.md). Change the magnitude
beyond the resistance for a valid engineering FAIL. A Boolean demand gives a
rejected-input result with a field path and empty outputs.

```python
from math import isclose
from structural_lib import beam

capacity_request = beam.FlexuralCapacityRequest(
    profile_id="rectangular-top-tension",
    section_kind=beam.SectionKind.RECTANGULAR,
    web_width_mm=300,
    depth_mm=500,
    concrete_strength_n_per_mm2=25,
    steel_yield_strength_n_per_mm2=415,
    bars=(
        beam.BarPosition("T1", 20, 50, 50, beam.Face.TOP),
        beam.BarPosition("T2", 20, 150, 50, beam.Face.TOP),
        beam.BarPosition("T3", 20, 250, 50, beam.Face.TOP),
        beam.BarPosition("B1", 16, 50, 450, beam.Face.BOTTOM),
        beam.BarPosition("B2", 16, 250, 450, beam.Face.BOTTOM),
    ),
    tension_face=beam.Face.TOP,
)
capacity = beam.flexural_capacity(capacity_request)
assert isclose(capacity.outputs["capacity_knm"], 139.34083455851464, abs_tol=1e-7)

checked = beam.check_flexure(
    beam.FlexureCheckRequest(capacity_request, negative_design_moment_knm=-50)
)
assert checked.engineering == "pass"
assert checked.outputs["checks"][0]["tension_face"] == "top"

overloaded = beam.check_flexure(
    beam.FlexureCheckRequest(capacity_request, negative_design_moment_knm=-200)
)
assert overloaded.engineering == "fail"

rejected = beam.check_flexure(
    beam.FlexureCheckRequest(capacity_request, positive_design_moment_knm=True)
)
assert rejected.execution == "rejected_input"
assert rejected.diagnostics[0].field_or_location == "positive_design_moment_knm"
```

## Supply the shear section and reinforcement

Call `beam.supplied_section_shear_capacity` with a
`beam.SuppliedSectionShearRequest`. Set the web width and effective depth in mm,
concrete strength in N/mm² and continuing longitudinal tension steel area
eligible for Table 19 in mm². The concrete strength domain is M15 through M40.
Use the effective depth of the declared tension steel.

`SuppliedSectionShearRequest` requires `profile_id`, `web_width_mm`,
`effective_depth_mm`, `fck_nmm2`, `longitudinal_tension_area_mm2` and
`stirrups`. Set `stirrups=None` to declare the absence of links.
`bent_up_bars` defaults to null. A `SectionShearReinforcement` group supplies
`group_id`, `area_mm2`, `fy_nmm2`, `inclination_deg` and `spacing_mm`.

Use `beam.SectionShearReinforcement` for one stirrup group and optionally one
distinct bent-up group effective at the same section. Supply the total area of
active legs or bars perpendicular to the steel, the steel grade in N/mm² and
the inclination to the beam axis. The calculation caps each steel grade at
415 N/mm². Stirrup inclinations are 90° or 45° with positive spacing measured
along the beam. Bent-up bars may be inclined from 45° through 90°. Supply a
positive spacing for repeated bent-up bars or `spacing_mm=None` for a single
group. Use distinct group IDs and count each effective bar once. A missing
group declares zero provision.

```python
from math import pi
from structural_lib import beam

stirrups = beam.SectionShearReinforcement("S1", 2 * pi * 8**2 / 4, 415, 90, 150)
bent_up = beam.SectionShearReinforcement("B1", 2 * pi * 16**2 / 4, 415, 45, None)
result = beam.supplied_section_shear_capacity(
    beam.SuppliedSectionShearRequest(
        profile_id="web-section",
        web_width_mm=300,
        effective_depth_mm=450,
        fck_nmm2=25,
        longitudinal_tension_area_mm2=1350,
        stirrups=stirrups,
        bent_up_bars=bent_up,
    )
)
print(result.engineering, result.outputs["provided_capacity_kn"])
```

The stirrups contribute 108.890 kN. The single bent-up group contributes
102.663 kN raw and receives full credit. Table 19 contributes 86.400 kN,
bringing the section resistance to 297.953 kN. With these same section
dimensions, Table 20 limits resistance to 418.500 kN.

- The check credits at most the stirrup contribution to bent-up bars. If
  the raw bent-up contribution exceeds half the raw total reinforcement
  contribution, the result carries the limited capacity and
  `SHEAR.BENT_UP_LIMIT` with engineering `fail`.
- Stirrup spacing is limited to `min(0.75d, 300 mm)` for vertical stirrups
  and `min(d, 300 mm)` for 45° stirrups. Only the stirrup group counts
  toward the minimum stirrup area. The profile assumes an ordinary beam
  subject to that minimum.
- `pass` covers the supplied reinforcement checks at the section. Shear
  demand, physical bar placement, anchorage, member detailing, support
  enhancement, seismic checks and torsion require separate evidence.
  Physical-member callers can use the vertical-link operations below.

### Check signed shear against the actual links

`beam.shear_capacity(ShearCapacityRequest)` takes `profile_id`, `axis`,
`resisting_width_mm`, `effective_depth_mm`, `concrete_strength_n_per_mm2`,
`longitudinal_tension_area_mm2` and `link`. The `code_data_revision_id`
defaults to `is456-wp02-v1`. Give `ShearAxis.V2` or `ShearAxis.V3` and a
[typed transverse link](physical-torsion-member.md#check-one-concurrent-station).
Only the legs aligned with the selected local axis contribute. `link=None`
keeps the provided capacity unevaluated.

`beam.check_shear(ShearCheckRequest)` takes `capacities`, with one basis
per local axis, and `demands`. Each `ShearDemand` has a `station_id`,
`axis` and signed `shear_kn`. The magnitude governs the check. The result
keeps the original sign, station identity and the distinct axis capacity.

```python
from dataclasses import replace
from math import isclose
from structural_lib import beam

link = beam.TransverseLink("S1", 8, 2, 4, 110, 415, True, 200, 300)
v2 = beam.ShearCapacityRequest("web", beam.ShearAxis.V2, 300, 350, 25, 600, link)
v3 = replace(v2, axis=beam.ShearAxis.V3)
area_v2 = beam.shear_capacity(v2).outputs["link_area_mm2"]
area_v3 = beam.shear_capacity(v3).outputs["link_area_mm2"]
assert isclose(area_v3, 2 * area_v2)

demand = beam.ShearDemand("near-support", beam.ShearAxis.V2, -50.0)
result = beam.check_shear(beam.ShearCheckRequest((v2, v3), (demand,)))
assert result.outputs["checks"][0]["signed_demand_kn"] == -50.0
```

## Read the sagging flexure branch

The example also calls `beam.flexural_capacity` with a 300 × 475 mm web,
800 mm wide flange, M25 concrete and Fe415 bars at 405 and 440 mm from the
top compression face. Changing only the flange thickness gives these cases.

| Flange thickness (mm) | Neutral axis (mm) | Moment resistance (kN·m) | Compression block |
|---:|---:|---:|---|
| 150 | 72.746082 | 208.028494 | Entirely within the flange |
| 50 | 96.214262 | 207.338948 | Web plus reduced flange block |
| 30 | 131.489552 | 201.893934 | Web plus full flange block |

Beyond the flange depth the operation uses the Annex G-2.3 cutoff at
`Df / xu = 0.43`. The full flange block applies at and below that ratio.
Results in the web use method `is456-flexural-capacity-flanged-web-v1`.
When the rounded block change leaves a gap in possible equilibrium
forces, the result returns `FLEXURE.FLANGE_FORCE_GAP`, applicability
`not_applicable` and engineering `not_evaluated` with empty outputs.

## Replay the independent references

```bash
python docs/verification/check_library_027_beam_section_reference.py
```

The fixture records per-component shear targets, combined resistance and
limits, the two web branches, and the flange force gap. In an isolated
rcdesign 0.4.18 replay, its vertical, inclined, single bent-up and repeated
bent-up components were 108.836, 153.917, 102.611 and 615.668 kN. The
corresponding StructLib targets are 108.890, 153.994, 102.663 and 615.976 kN
because this operation uses `0.87 fy` and rcdesign uses `fy / 1.15`.
These four numbers compare raw components before application of group
and concrete limits. [Frozen targets](../../verification/library-027-beam-section-closure.json)
· [Pinned rcdesign reinforcement source](https://github.com/satish-annigeri/rcdesign/blob/ec8fe94b71dc02b07f7d83d12d3a4ddb511dd360/src/rcdesign/is456/rebar.py)
