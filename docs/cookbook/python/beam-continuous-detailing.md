---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: guide
complexity: advanced
tags: [beam, detailing, anchorage, bbs, is456]
---

# Schedule continuous bars across two beam spans

Use `beam.load_continuous_detailing` and `beam.check_continuous_detailing`
with a two-span member, current supplied actions, continuous straight bars
and a link placement grid. The link input declares
its ordinary two-hook path and a fabrication source reference.

Run the [worked example](../../../Python/examples/beam_continuous_detailing.py)
with the [frozen cases](../../verification/library-029-beam05-member-detailing.json).
Use a clean environment with the StructLib 0.32.1 wheel built from the same
source as this guide. Check the package version and location with
`python -m structural_lib install-preflight`.

```bash
python beam_continuous_detailing.py --reference library-029-beam05-member-detailing.json \
  --case continuous --output-dir continuous
python beam_continuous_detailing.py --reference library-029-beam05-member-detailing.json \
  --case short_anchor --output-dir short-anchor
python beam_continuous_detailing.py --reference library-029-beam05-member-detailing.json \
  --case missing_link --output-dir missing-link
```

The continuous BEAM01 cage has six Ø20 longitudinal bars, each 8,436 mm
long, and 28 Ø8 links spaced at 300 mm. Each link has two physical hook
tails in separated planes. The resolved cut length is 1,582.175 mm per
link. The [independent replay](../../verification/check_library_029_beam05_reference.py)
derives these lengths from straight segments and tangent bend corrections.
The total theoretical steel mass is 142.307 kg at 7,850 kg/m³.

The checked action rows drive strength and anchorage. Physical bar path,
link enclosure, hook tails and placement must also pass before BBS and
SVG are available. The report, drawing and BBS use the same input hash,
and the schedule identifies its resolved path result. The short-anchor
case gives FAIL and the missing link detail gives HOLD. Both still produce
an HTML review report.

## Request and output reference

| Operation | Arguments and return |
| --- | --- |
| `beam.load_continuous_detailing(value)` | A mapping, JSON text, UTF-8 bytes or `BeamContinuousDetailingInputV1` returns the validated request. Invalid input raises `InputContractError`. |
| `beam.check_continuous_detailing(request)` | Takes that validated request and returns a result bound to its member, analysis and reinforcement revisions. Read `envelope`, `calculation` and `issues` before using an output. |
| `beam.recheck_continuous_bar_edit(current, previous, edit, *, analysis_basis)` | Takes a current request, its last checked result, and a `BeamBarEditV1`. Use `fixed_supplied_actions` or `reinforcement_dependent_stiffness`. The edit returns an edited input with a new reinforcement revision and an updated or held result. |
| `beam.render_continuous_detailing_html(result, *, current=None)` | Returns HTML, including diagnostics for FAIL and HOLD. With `current=None` the renderer uses the result's own freshness status. Give `current` when exporting from an editable session to compare it with the input bound to the result. |
| `beam.render_continuous_detailing_svg(result, *, current=None)` | Returns an SVG only when the checked paths and BBS are eligible. Matching `current` binds the drawing to the editable request. A stale or held result returns `None`. |
| `beam.render_continuous_detailing_bbs_csv(result, *, current=None)` | Returns CSV for the same eligible result. The CSV retains member input and resolved path identities. Stale or held results return `None`. |

The request schema defaults to `is456-beam-continuous-detailing-input/v1`.
Dimensions and placement tolerances use mm unless a field specifies other units.

| Request field | Contract |
| --- | --- |
| `identity` | Required `family_id` and `case_id`. Give `member_id` matching the nested member. `story` and `source_reference` default to null. |
| `member` | Required ordinary continuous or layered continuous request with current actions and actual bar coordinates. See the [shared station fields](signed-beam-section-check.md#request-fields-shared-by-station-checks). The layered request uses the `is456-layered-continuous-beam-check/v1` schema, accepts an optional `flange` and requires `tu_knm` on every action row. |
| `link_detail`, `stock_length_mm` | The link detail defaults to null. For a checked drawing and BBS supply `first_station_mm`, `last_station_mm`, `internal_bend_radius_mm`, `hook_vertex_leg_mm`, `hook_plane_offset_mm`, and `source_reference`. Its optional `restraint_link` takes `left_centre_x_mm`, `right_centre_x_mm` and `station_offset_mm`. Stock length is required and must be greater than 0 and at most 18,000 mm. |
| `cutoff`, `lap` | Both default to null. A cutoff has `bar_id`, `theoretical_station_id` and `termination_station_id`. A lap has `bar_id`, `partner_bar_id`, `partner_x_from_left_mm`, `start_station_id`, `middle_station_id`, `end_station_id` and `placement_reference`. |
| `placement_envelope`, `link_zones` | Default to `"not_requested"`. See the [placement-tolerance](#check-the-declared-placement-envelope) and [varied-link](#check-varied-link-pitches-in-a-rectangular-cage) examples for the supported combinations. |
| `haunch`, `physical_flange`, `layered_cage` | Each defaults to `"not_requested"`. Submit the physical model for the selected profile. The following examples give the required geometry, evidence and held outcomes for each. |

The example's `--reference` defaults to the repository fixture and
`--case` to `continuous`. Use `--input` for a complete request JSON and a
fresh `--output-dir` for artifacts. Without an output directory only JSON is
printed. Add `--edit-bar` with `--edit-diameter-mm` to recheck a bar. Set
`--edit-centre-mm` to move its lateral centre or omit it to keep the original
centre. `--stiffness-dependent` makes that edit hold until analysis is refreshed.

This example uses the original rectangular schema and its review elevation.
The route also accepts prismatic web cages with actual layers and optional
monolithic flanges. Serviceability is a separate calculation.

## Detail an L beam with two bottom layers

Run the same example against the [flanged and multilayer references](../../verification/library-029-beam05-flanged-detailing.json).

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-029-beam05-flanged-detailing.json \
  --case l_multilayer --output-dir output/beam05-l-multilayer
```

Keep the outer detailing schema and set `member.schema_version` to
`is456-layered-continuous-beam-check/v1`. Use `member.width_mm` for the
web and measure bar centres from the web's left edge and the section top.
Number each face's layers from the outside inward. Supply the physical
overhangs, flange thickness and distance between zero-moment points
through `member.flange`. Omit `flange` for a rectangular multilayer
member. Declare both spans, both sides of the internal centreline and all
four support faces in every ULS combination. Supply one concurrent
`mu_knm`, `vu_kn`, `tu_knm` row for each station and combination.

The example uses a 300 × 600 mm web with a 300 mm right overhang and a
120 mm flange thickness. Two 4 m spans carry factored uniform loads of
24 and 32 kN/m in U1 and U2. For U2, three-moment equilibrium gives an
internal centreline moment of −64.0 kN·m, retained as diagnostic evidence.
The internal support faces see −52.36 kN·m and shears of −75.2 and
+75.2 kN. The sagging peak is +36.0 kN·m. Sagging resistance is
361.204 kN·m with a 600 mm effective flange. Hogging resistance is
156.420 kN·m with web-only compression. Both shear checks use the
300 mm web.

The two outer support faces provide 960 mm of straight development for
the Ø20 bars. Full-tension development requires 906.250 mm in M30 with
Fe500 bars. The checker also applies the positive-bar simple-support
criterion using web-only resistance and the concurrent support shear.
Internal support development follows the continuous bar into the
adjoining span. [IS 456 clauses 23.1.2 and 26.2](https://wriddodoti.gov.np/uploads/blog/20230331071217_IS-456-with-all-ammendments.pdf)

The cross-section shows two Ø20 top bars and two layers of three Ø20
bottom bars. The schedule assigns a separate mark to each layer. All
eight straight cuts are 8,920 mm. The 41 Ø8 links at 200 mm have a
1,698.171 mm cut length each. The schedule totals 203.457 kg. The
report, elevation, section and BBS share the input and path identities.
[Independent replay](../../verification/check_library_029_beam05_flanged_reference.py)

Use `--case t_beam`, `l_reflected` or `rect_multilayer` for the other
passing layouts. `short_anchor` and `congested` give FAIL.
`missing_combination_face`, `missing_link`, `torsion`, `stale`
and `cutoff` give HOLD. Each failing or held result still writes
`result.json` and `report.html`. The example writes `member.svg` and
`bbs.csv` only when the checked schedule is eligible.

This profile assumes uninterrupted bars, uniform ordinary web links and
a prismatic section up to 750 mm deep. Supply zero torsion only where
the source analysis establishes that the scope is appropriate. Flange
slab steel, joint reinforcement, flanged laps, varying
sections, serviceability and fabrication approval need their own checks.

## Check one bottom bar cutoff

Use the same loader and checker with a `cutoff` record. Name the bar, a
conservative station where the remaining bottom bars can carry the supplied
demands, and the physical termination station. Supply both stations for
every declared ULS combination. This slice admits one straight bottom bar
ending within the first clear span, with at least two bottom bars continuing
through both spans.

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-029-beam05-cutoff.json \
  --case cutoff --output-dir output/beam05-cutoff
```

The worked bar `bottom-3` terminates at 3500 mm. The remaining two Ø20
bottom bars provide 628.319 mm². The 900 mm extension exceeds both the
500 mm geometric requirement and 805.915 mm full-stress straight
development. The 70 kN maximum supplied termination shear is below the
85.111 kN limit from two-thirds of the reduced shear resistance. The
actual shortened cut is 3718 mm, so it receives a distinct BBS mark.
The report, SVG and CSV use the same checked path. [Independent replay](../../verification/check_library_029_beam05_cutoff_reference.py)

The reduced cage is checked at supplied ULS stations from the declared
theoretical cutoff onward, including affected support anchors. The example
includes a 100 mm development deficit, a termination shear failure and
missing ULS rows. Each withholds the drawing and schedule. Full action
coverage between supplied stations, points of inflection, other cutoff
and other cutoff directions need separate evidence.

## Check a cutoff in a layered rectangular, T or L beam

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-layered-cutoff.json \
  --case rect_multilayer --output-dir output/beam05-layered-cutoff
```

Use the same cutoff fields with the layered member schema. Curtail one
straight outer-layer bottom bar in the first clear span. Keep at least two
outer-layer bottom bars and the remaining layers continuous. Declare zero
torsion and supply the concurrent rows at both cutoff stations in every ULS
combination.

In the rectangular case, `B1-3` ends at 3500 mm, giving 1000 mm of straight
extension against 906.250 mm of required development. The continuing
bottom bars provide 1570.796 mm² across both layers. The maximum supplied
termination shear is 64 kN and the reduced section permits 113.881 kN
under the two-thirds check. The shortened bar has a 3960 mm BBS cut. The
seven other longitudinal bars have 8920 mm cuts, and the 41 uniform Ø8
links retain their 1698.171 mm cut length.

The report carries the action and reinforcement revisions and signed
checks for the continuing cage. The drawing shows the elevation and
sections before and immediately after the end of the bar. The SVG and
BBS carry the same input and path identities. The `short_development`
control fails with a 100 mm deficit. `missing_action` and `stale_action`
hold. All three withhold the drawing and BBS.

The independent references also cover `t_multilayer`, `l_multilayer`
and `l_multilayer_reflected`. The T and reflected L cases use the
published flange geometries with multilayer web cages. For these cases,
the flange contributes to sagging resistance and shear uses the web.
[Independent cutoff replay](../../verification/check_library_030_beam05_cutoff_reference.py)

## Edit a checked bar and recheck the schedule

Use `beam.recheck_continuous_bar_edit(current, previous, edit, analysis_basis=...)`
with a `beam.BeamBarEditV1`. For an analysis whose supplied actions are fixed
independently of the reinforcement, replay the cutoff example with:

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-029-beam05-cutoff.json --case cutoff \
  --edit-bar bottom-3 --edit-diameter-mm 16 --output-dir output/beam03-edit
```

The new revision carries a Ø16 bar cut to 3718 mm. The total theoretical
mass changes to 127.371 kg. The congestion control places that bar at
175 mm from the left face, leaving a 7 mm clear gap against a 25 mm
minimum. It fails and withholds drawing and BBS. A changed stiffness basis
or a previous result from different current inputs returns HOLD. [Independent replay](../../verification/check_library_029_flow03_beam_reference.py)

In an editable session, pass the active request as `current=` to the
HTML, SVG and CSV renderers. They compare the input identity before
issuing the checked artifacts. To export the edited result, pass
`current=edited_result.request` after adopting the edited request as
the active input.

## Check one separated bottom bar lap

The lap check measures usable overlap from the intersection of the
declared splice interval and the actual participating bar paths. A bar
that starts late or ends early can reduce the checked lap length. Provide
the physical path extents and the concurrent action rows used for the
splice zone.

The direct lap and curtailment API requires the full current `bars` inventory
and a `lap_bar_runs` entry for every original run. Set `run_id` to the stable
original bar identity and `bar_ids` to its one continuous path or its two
lapped paths. Include every supplied path exactly once. The two physical
pieces of a lap contribute one run to the `spliced_run_count`. The result
reports that count, the active same-role run count, the station and the
highest computed percentage for each lap under `simultaneous_splicing`.

The checker counts simultaneous overlaps over the full physical paths
inside the checked region and treats centres less
than 1.3 times the larger required lap length apart as unstaggered. A
`stagger_group` label records the schedule grouping. The 50% cap applies
to both the computed percentage and the caller's declared
`percentage_spliced_at_section`. Missing run evidence gives
`engineering="not_evaluated"` and `EVIDENCE.REQUIRED`. This profile
covers one equal-diameter, unbundled lap pair per spliced run, and excludes
mixed lap and coupler schedules. The continuous-detailing workflow
supplies the current run inventory for its single separated lap.
[IS 456 Clauses 26.2.5 and 26.2.5.1](https://lib.sairam.edu.in/wp-content/uploads/sites/18/2024/11/is-code-book-for-civil-engineering.pdf#page=58)

```bash
./scripts/python_runtime.sh Python/examples/beam_checks_workflow.py
```

Read `continuity.simultaneous_splicing` in the example's JSON summary.
It reports one spliced run out of two active bottom runs, exactly 50%.

Set `lap` with the original and partner IDs, the partner's transverse
centre and the start, interior and end stations of the overlap. Retain
the placement reference and every declared ULS combination at those
stations. The same checker verifies the downstream partner layout, both
pieces inside the checked closed links, spacing to all nearby bars and
the signed splice-zone moment limit. It credits one bar at a time in
strength checks. The BBS carries both physical pieces and the splice
result identity.

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-029-beam05-lap.json \
  --case lap --output-dir output/beam05-lap
```

The 900 mm overlap between 2600 and 3500 mm exceeds the 805.915 mm
flexural-tension requirement. The two Ø20 pieces are 3718 and 5618 mm
long, and the minimum clear spacing to the partner is 28 mm. A short
overlap and a congested partner fail. Omitting the interior U2 row holds
the result. [Independent replay](../../verification/check_library_029_beam05_lap_reference.py)

This profile covers a single straight separated lap at the bottom of a
rectangular beam with ordinary links. Contact or bundled laps, other
directions, multiple groups, and simultaneous laps and cutoffs need
separate acceptance cases. [IS 456 clauses 26.2.5 and 26.3](https://wriddodoti.gov.np/uploads/blog/20230331071217_IS-456-with-all-ammendments.pdf)

### Direct lap and curtailment arguments

`beam.check_laps_and_curtailment(request, *, source_results=())` takes one
`beam.LapCurtailmentCheckRequest` and returns an `OperationResult`. Supply
the original anchorage and shear `OperationResult` records in the
keyword-only `source_results` tuple when checking a cutoff.
Pass the project-specific station actions, path dimensions and revision
identities explicitly.

| Request fields | Meaning |
| --- | --- |
| `profile_id`, `member_id`, `physical_span_id` | Required project or check-profile identity, member and span. |
| `demand_revision_id`, `reinforcement_revision_id` | Required identities for the supplied actions and actual reinforcement revision. |
| `member_start_x_mm`, `member_end_x_mm`, `effective_depth_mm` | Ordered member station range and positive effective depth, in mm. |
| `concrete_grade_n_per_mm2`, `steel_yield_strength_n_per_mm2`, `bar_surface` | Material strengths and a `BarSurface` value. |
| `bars`, `demands` | Actual `LongitudinalBarPath` records and current `StationSteelDemand` records. Use mm, mm² and N in the nested fields. |
| `splices`, `curtailments` | Required tuples of `SpliceDetail` and `CurtailmentDetail`, respectively. Pass an empty tuple for a schedule with no records of that type. |
| `prohibited_splice_zones` | Defaults to `()`. Supply each exclusion as a `StationZone(zone_id, start_x_mm, end_x_mm)`. |
| `code_data_revision_id` | Defaults to `"is456-amd6-wp05-v1"`. |
| `lap_bar_runs` | Defaults to `()` for no-lap requests. Required when `splices` contains a lap. Each `LapBarRun(run_id, bar_ids)` binds one original bar to the physical paths in `bars`. |

`SpliceDetail` requires `splice_id`, `kind`, `bar_ids`, `start_x_mm`,
`end_x_mm`, `stress_state`, `direct_tension`,
`percentage_spliced_at_section` and `stagger_group`. Use a
`SpliceKind` and a `StressState` value. Set `direct_tension=True`
for axial tension and `False` for flexural tension or compression.
`coupler_qualification_reference` and `installation_reference` both
default to `None`. A coupler-only check requires both references.

`CurtailmentDetail` requires the cutoff and bar IDs, the theoretical
station and actual endpoint in mm, a direction, the demand station ID,
the required extension in mm, continuing bar IDs, qualifying anchorage
and shear-cutoff references, and the `extra_links_required` Boolean.
`extra_links_check` defaults to `None`. A cutoff with
`extra_links_required=True` remains partial pending verification of the
excess link area, pitch and extent. The direct route evaluates the ordinary
two-thirds shear criterion in Clause 26.2.3.2(a).
[IS 456 Clauses 26.2.3.1 and 26.2.3.2](https://www.cracindia.in/admin/uploads/IS-456.pdf#page=57)

The two spliced pieces, one independent continuing bottom bar and the
top paths form the inventory in this runnable teaching example.
[Python example source](../../../Python/examples/beam_checks_workflow.py)

### Run a direct cutoff with bound checks

Use a straight `AnchoragePath` at the theoretical cutoff station. Set its
`critical_section_id` to the cutoff ID and bind its original result to the
member and reinforcement revision. Use a separate `StationSteelDemand` at
the physical termination station. Its demand and capacity are in N,
and its required continuing steel area is in mm².

Build `ShearCheckRequest(capacities, demands, cutoff_scope=None)` with one
V2 capacity and one demand for this use. Its optional `cutoff_scope`
records the member, span, demand revision, reinforcement revision, cutoff,
bar, station ID and coordinate, and action row. The shear basis uses the
continuing reinforcement at that station. Use kN for `ShearDemand.shear_kn`.
Copy source IDs and states with `QualifiedCheckReference.from_result` and
pass both original results. An unrelated station or revision gives
`CURTAILMENT.SOURCE_UNBOUND` and `engineering="not_evaluated"`.

```python
from structural_lib import beam

profile = "ordinary-cutoff"
member, span = "B1", "span-1"
analysis, reinforcement = "ULS-r1", "bars-r1"
cutoff_id, station_id, action_id = "CUT-1", "at-5000", "ULS-5000"
direction = beam.AnchorageDirection.INCREASING_X
face = beam.ReinforcementRole.BOTTOM_LONGITUDINAL
fy, fck, depth = 415, 20, 450
surface = beam.BarSurface.DEFORMED
bars = (
    beam.LongitudinalBarPath("C", "C", face, 20, 1, 60, 450, 0, 5000, 0.87 * fy),
    beam.LongitudinalBarPath("R1", "R1", face, 20, 1, 150, 450, 0, 6000, 0.87 * fy),
    beam.LongitudinalBarPath("R2", "R2", face, 20, 1, 240, 450, 0, 6000, 0.87 * fy),
)
development = beam.DevelopmentLengthRequest(
    profile, 20, 0.87 * fy, fy, fck, surface, beam.StressState.TENSION,
)
anchor_path = beam.AnchoragePath(
    bar_id="C",
    critical_section_id=cutoff_id,
    location=beam.AnchorageLocation.DISCONTINUITY,
    direction=direction,
    path_start_x_mm=0,
    path_end_x_mm=5000,
    critical_section_x_mm=4000,
    support_id=None,
    support_near_face_x_mm=None,
    support_centre_x_mm=None,
    bends=(),
    bend_schedule_reference=None,
    development=development,
)
anchorage = beam.check_anchorage(
    beam.AnchorageCheckRequest(profile, member, reinforcement, (anchor_path,))
)
axis = beam.ShearAxis.V2
links = beam.TransverseLink("L8", 8, 2, 2, 200, 415, True, 240, 390)
capacity_input = beam.ShearCapacityRequest(
    profile, axis, 300, depth, fck, sum(bar.area_mm2 for bar in bars[1:]), links,
)
scope = beam.CutoffShearScope(
    member, span, analysis, reinforcement, cutoff_id, "C", station_id, 5000, action_id,
)
shear = beam.check_shear(
    beam.ShearCheckRequest(
        (capacity_input,), (beam.ShearDemand(station_id, axis, 60),), cutoff_scope=scope,
    )
)
capacity_n = shear.outputs["checks"][0]["capacity_kn"] * 1000
station = beam.StationSteelDemand(station_id, 5000, face, 600, 60_000, capacity_n, action_id)
cutoff = beam.CurtailmentDetail(
    cutoff_id, "C", 4000, 5000, direction, station_id, 600, ("R1", "R2"),
    beam.QualifiedCheckReference.from_result(anchorage),
    beam.QualifiedCheckReference.from_result(shear),
    extra_links_required=False,
)
request = beam.LapCurtailmentCheckRequest(
    profile, member, span, analysis, reinforcement, 0, 6000, depth, fck, fy,
    surface, bars, (station,), (), (cutoff,),
)
result = beam.check_laps_and_curtailment(request, source_results=(anchorage, shear))
assert result.engineering == "pass"
assert result.outputs["curtailment_checks"][0]["actual_extension_mm"] == 1000

unbound = beam.check_laps_and_curtailment(request, source_results=(anchorage,))
assert unbound.engineering == "not_evaluated"
assert unbound.diagnostics[0].code == "CURTAILMENT.SOURCE_UNBOUND"
```

## Check a separated lap in the multilayer rectangle

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-rectangular-lap-placement-reference.json \
  --case rectangular_lap --output-dir output/beam05-layered-lap
```

Use the same lap fields with the layered rectangular schema. Keep the lap
within the first clear span, with sagging moment in each supplied overlap
row. Both pieces are Ø20 in the outer bottom layer, with at least two bar
diameters of clear concrete cover. The inner bottom bars stay in line
over uninterrupted outer bars, as required by IS 456 clause 26.3.2(c).

The specimen keeps the original 300 × 600 mm rectangular section, spans
and actions. Four continuous corner bars are seated inside the exterior
closed links. One fully nested link restrains the two additional top bars
and the separated pieces of the intermediate bottom bar `B1-2`. Both
inner bottom bars align with the continuous exterior bars. The two Ø8
link grids use 200 mm nominal pitch and a 60 mm offset.

The nominal 1,300 mm lap runs from 1,550 to 2,850 mm. The declared limits
leave at least 1,280 mm of overlap and 950 mm of straight support
development against 906.25 mm required. The lowest adverse capacities
are 300.106 kN·m in sagging, 260.327 kN·m in hogging and 186.351 kN in
shear. The report records the signed rows and placement checks.
The drawing shows the three lap sections and both link grids in elevation.
The 92-piece BBS totals 249.352 kg.

Short overlap, congestion and bend interference fail. Missing actions,
stale analysis, lost bend restraint and missing placement evidence hold.
Each control withholds the checked drawing and BBS. The original
`layered_lap` remains a separate numerical control for unverified
compression restraint.
[Independent replay](../../verification/check_library_030_beam05_rectangular_lap_placement_reference.py)
[IS 456 clauses 26.2.5 and 26.3.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf)

## Check a separated Ø20 lap in the right-flanged L and symmetric T beams

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-flanged-lap-restraint-reference.json \
  --case l_lap --output-dir output/beam05-l-lap
```

Both cases use a 300 × 600 mm web and have zero torsion in the supplied U1
and U2 actions. The effective sagging flange width is 600 mm for the L
beam and 1,000 mm for the T beam. Hogging, shear and positive support
anchorage use the web. The lap provides 1,300 mm where 906.25 mm is
required. The L-beam lap check is governed by `U2:LAP-START` at 35.960 kN·m
against 163.513 kN·m.

Use four continuous Ø20 bars at the exterior link bends. A narrower
closed link seats the intermediate lap bars and two continuous top bars.
Both Ø8 grids use 200 mm pitch. The narrower grid is offset 50 mm and has
32 mm clear to the nearest exterior link. The two tie marks and each
physical lap piece appear in the drawing and BBS. The schedule has 92
pieces totaling 251.261 kg.

Replay `t_control` for the symmetric T case. Short overlap and congestion
fail. Missing actions and stale analysis hold. The original T and L
fixtures retain their numerical checks and hold for unverified
compression restraint. Each control supplies a diagnostic report and
withholds the checked drawing and BBS.
[Independent replay](../../verification/check_library_030_beam05_flanged_lap_restraint_reference.py)

The example checks nominal bar and link geometry, clearances, hooks and
placement grids. A project detail also needs its placement tolerances,
cover blocks, layer spacers, cage installation sequence and concrete
access checked. Apply ductile hook and confinement details under the
separate seismic basis when applicable.
[CPWD Specifications 2009, §5.3.3](https://cpwd.gov.in/Publication/speci_vol1.pdf)

### Check the declared placement envelope

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-lap-placement-reference.json \
  --case l_lap --output-dir output/beam05-l-lap-placement
```

The revised L and T cages use four continuous corner bars and one
fully nested closed link. Both Ø8 link grids are nominally at 200 mm
pitch and the nested links are offset by 60 mm. The request carries
the project placement limits as `placement_envelope`. The L review
checks all eight combinations of adverse bar row depths and uses only
the exterior links for strength. Its lowest signed flexural capacities
are 311.491 kN·m in sagging and 260.327 kN·m in hogging. Minimum link
cover is 34.5 mm and the minimum lap is 1,280 mm.

The envelope records `source_reference`, the bar axis and end
tolerances, cage location and link station tolerances, internal bend
radius, hook-plane and hook-leg tolerances, plus longitudinal and link
diameter allowances. It also gives `required_cover_mm` and the
`concrete_placement_access_diameter_mm`. All dimensions are in mm.
The request default `"not_requested"` selects the nominal workflow.

The report records the clearances, placement basis and adverse
capacities. The drawing and BBS retain the nominal geometry, including
the two link schedules of 41 pieces each. The full BBS totals 92 pieces
and 249.352 kg. Check flange and support obstructions with the actual
project details. A declared cage tolerance supports this review route.
An explicit null holds the requested placement check for missing
evidence. The bend interference case fails and the lost restraint case
holds. All three controls withhold the checked drawing and BBS.
[Independent placement replay](../../verification/check_library_030_beam05_lap_placement_reference.py)

### Check an ordinary top lap near the interior support

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-support-top-lap-reference.json \
  --case support_top_lap --output-dir output/beam05-support-top-lap
```

The Ø16 top pieces overlap from 3,020 to 3,780 mm on the first-span
side of support B. After bar-end tolerances the minimum lap is
740 mm against 725 mm required. The left and right support faces have
4,600 and 1,120 mm of straight development on the partner in their
respective support directions. Supply signed rows at both expanded
lap endpoints and at the inflections in each span. Two continuous top
corner bars provide the required extension past both inflections.

The exterior and fully nested links remain in place through the sagging
regions, where the top pieces can be credited in compression. The
review report records the placement check and governing rows. The
drawing uses the checked top bar paths and the BBS totals 92 pieces
and 239.426 kg. This case uses ordinary detailing. Ductile beam
lap locations and actual support obstructions need separate checks.
[Independent top lap replay](../../verification/check_library_030_beam05_support_top_lap_reference.py)

## Check varied link pitches in a rectangular cage

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-varied-links.json \
  --case dense_required --output-dir output/beam05-varied-links
```

Set `link_zones` to a list of `BeamLinkZoneV1` records with `zone_id`,
`start_station_mm`, `end_station_mm`, `spacing_mm`, `include_start`, and
`include_end`. The default `"not_requested"` uses the uniform link
workflow. Match the first and last zone stations to
`link_detail.first_station_mm` and `link_detail.last_station_mm`.
Each shared boundary has one physical link in the BBS. Its signed actions
are checked using both adjacent pitches.

This route covers ordinary prismatic rectangles with four uninterrupted
corner bars, a depth up to 750 mm, and a single ordinary link shape.
Use the separate profiles for laps, cutoffs, nested restraint links,
layered cages, haunches or flanges. The ordinary rectangular example uses
four uninterrupted Ø20 corner bars and one fabricated Ø8 closed link
shape. It places the link at 2,000 mm in the left zone and the link at
6,000 mm in the middle zone.

In the concentrated-load case, U2 reaches 219.368 kN shear at the
interior support face. The 100 mm links provide 266.150 kN resistance
there. The uniform 250 mm control provides 145.936 kN and fails under
the same load. The drawing shows the pitch changes and one resolved
section. The BBS has one link mark with 57 pieces at 1,598.230 mm each.
The individual zone counts are 9, 40 and 8. Including four continuous
bars, the total theoretical mass is 123.939 kg.

The checked schedule requires the complete placement grid and signed
rows at every declared member station for each ULS combination.
Overpitch, conflicting ownership and excessive shear
fail. Missing zone evidence, missing transition actions and stale
actions hold. The supplied cage and support fit use nominal dimensions.
[Independent varied-link replay](../../verification/check_library_030_beam05_varied_links_reference.py)

## Check a beam with a variable-depth haunch

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-haunch.json \
  --case haunch --output-dir output/beam05-variable-depth
```

Supply the flat-top concrete outline, the nominal bottom-bar bend
vertices and centreline bend radii, the individual link heights and
marks, and the links assigned to each bend in `haunch`. The 250 mm
wide example deepens from 500 to 600 mm around the interior support.
Top corner bars remain straight. The two bottom bars follow 1:6
ramps with four rounded bends. The checked section uses the resolved
bar ordinate and a signed shear correction at each slope.

| `haunch` field | Required contents |
| --- | --- |
| `outline` | 2–30 ordered points, each with `station_mm` and `depth_mm`. |
| `bottom_bar_path` | 2–30 ordered bar nodes, each with `node_id`, `station_mm`, `y_mm`, and optional `radius_mm` (null by default). Give the centreline bend radius at each interior turn. |
| `links` | 1–300 individual links with a unique `station_mm`, `bottom_axis_mm`, `bar_mark`, and `purpose` of `shear` or `bend`. |
| `bend_restraint` | Defaults to null and holds the supported check if omitted. Supply `node_id` and `link_stations_mm` for each bend, with up to two dedicated link stations per node. |
| Construction and source | Give `minimum_cover_mm` greater than 0 and at most 100, `maximum_seat_gap_mm` from 0 to 2, and the `source_reference`. |

Use four uninterrupted corner bars and the ordinary closed-link detail. Bind
the shared straight-bar extents to the supporting member and supply the
regular shear grid as well as the dedicated bend links.

At 3,300 mm the U2 shear is −60.026 kN. The slope correction reduces
the absolute design shear by 8.012 kN. Two dedicated links per bend
provide 36.297 kN per side against a 22.543 kN demand for each bottom
bar. The 200 mm regular link grid carries the shear check. The
additional links are reserved for the bend forces.

The drawing shows actual bar bends, link stations and the cage
sections. The schedule includes 49 links, two straight bars with
8,920 mm cuts and two bent bars with 8,936.101 mm cuts. It totals
53 pieces and 115.119 kg. The bounded nominal cage retains 32 mm
link cover and a 32 mm axial opening. Check the project tolerances
and actual support obstructions before using the detail on site.

Clashing link geometry, insufficient dedicated bend restraint and
excessive corrected shear fail. Omitted transition actions, missing
bend evidence and stale actions hold. Each control withholds the
checked drawing and BBS.
[Independent haunch replay](../../verification/check_library_030_beam05_haunch_reference.py)

Use the same fixture copied beside your script to inspect both the passing
detail and a held request in Python.

```python
import json
from pathlib import Path
from structural_lib.design.is456 import beam

cases = json.loads(Path("library-030-beam05-haunch.json").read_text())["cases"]
request = beam.load_continuous_detailing(cases["haunch"]["request"])
result = beam.check_continuous_detailing(request)
assert result.engineering_status.value == "PASS"
assert beam.render_continuous_detailing_svg(result, current=request)
assert beam.render_continuous_detailing_bbs_csv(result, current=request)

incomplete = beam.load_continuous_detailing(cases["missing_bend_evidence"]["request"])
held = beam.check_continuous_detailing(incomplete)
assert held.engineering_status.value == "HOLD"
assert any(issue.code == "BEAM.HAUNCH_BASIS_HELD" for issue in held.issues)
assert beam.render_continuous_detailing_bbs_csv(held, current=incomplete) is None
```

## Check an ordinary T beam with physical flange reinforcement

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-physical-flange.json \
  --case physical_flange --output-dir output/beam05-physical-flange
```

The two 4 m beam spans receive concurrent signed actions from uniform
loads. A perpendicular two-span strip supplies its slab reaction to
each declared beam combination. Two Ø16 bars extend outside the web
within a 400 mm hogging distribution width. Their shallow closed links
have overlapping hooks in separate planes. The web keeps its four seated corner bars and
separate shear links. Stagger the web links, flange links and slab main
bars on the grids shown in the support plan.

| `physical_flange` field | Required contents |
| --- | --- |
| Revisions | Give `geometry_revision`, `analysis_revision` and `reinforcement_revision`. The analysis and reinforcement revisions must match the member, and the strip geometry revision must match this physical flange. |
| `flange_bars` | Two straight outboard bars, each with `bar_id`, `mark`, `face="top"`, `x_from_left_mm`, `y_from_top_mm`, `diameter_mm`, `start_mm` and `end_mm`. |
| `flange_links` | Give `mark`, `first_station_mm`, `last_station_mm`, `spacing_mm`, `left_axis_mm`, `right_axis_mm`, `top_axis_mm`, `bottom_axis_mm`, `diameter_mm`, `internal_bend_radius_mm` and `hook_vertex_leg_mm`. `closing_hook_vertex_leg_mm` and `hook_plane_offset_mm` default to null. The supported physical closure needs both hooks in separate planes. |
| `placement` | Give `maximum_assembly_translation_per_axis_mm`, `minimum_compaction_access_mm`, `web_cover_mm`, `flange_link_cover_mm` and `slab_cover_mm`. |
| `slab_strip` | Declare null when the evidence is unavailable, leading to HOLD. A complete strip needs `geometry_revision`, three `transverse_support_x_mm` coordinates and widths in `transverse_support_widths_mm`, two `transverse_edge_x_mm` coordinates, `width_between_stations_mm`, `main` and `distribution` reinforcement, and the current `combinations`. |
| `slab_strip.main` | Give its slab `owner`, `top_axis_mm`, `bottom_axis_mm`, strictly increasing `stations_mm`, two `x_ends_mm` and `diameter_mm`. |
| `slab_strip.distribution` | Give its `owner`, `top_axis_mm`, `bottom_axis_mm`, strictly increasing `x_axes_mm`, two `end_stations_mm` and `diameter_mm`. |
| `slab_strip.combinations` | Defaults to null and holds the check without current action proof. For each ULS combination give `combination_id`, `beam_udl_kn_per_m`, `slab_udl_kn_per_m2` and `other_beam_line_load_kn_per_m`. |

The example adapts the compact frozen fixture to the public request. To pass
a standalone request through `--input`, use the canonical nested fields above.

U2:B1 governs with −128.00 kN·m and −160.00 kN. The adverse hogging
and web shear capacities are 166.83 kN·m and 185.05 kN. The two
outboard bars are checked for straight support development and
extension past both zero-moment stations. The slab strip has its own
signed moment, shear, spacing and development checks.

The drawing reports the 47.0 × 41.3 mm clear local opening after the
declared placement allowance. The schedule carries 118 beam pieces and
142 slab pieces under nine marks and totals 458.957 kg. The report,
sections, elevation and schedule share the checked geometry. Confirm
actual joint steel and field obstructions for a construction detail.

The clash, open flange link and short flange development cases fail. Missing slab
actions and stale strip geometry hold. Each withholds the checked
drawing and schedule.
[Independent T-flange replay](../../verification/check_library_030_beam05_physical_flange_reference.py)

## Check a cutoff in the second span of a layered rectangle

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-span2-cutoff-reference.json \
  --case span2_cutoff --output-dir output/beam05-span2-cutoff
```

Choose two continuous stations within the second clear span, with the
physical termination closer to the interior support than the theoretical
station. The reference checks development from 5,500 mm toward decreasing
x. The Ø20 cutoff bar runs from 4,500 to 8,460 mm and its 1,000 mm extension
meets the 906.25 mm requirement. The reduced cage is checked from the
theoretical station toward the left. At the termination, `U2:CUT-END`
gives +64 kN shear against the 113.881 kN reduced-section limit.

The elevation marks 4,500 mm. The two sections show the bar at the
theoretical station and the continuing cage just left of the termination.
The BBS uses the checked 3,960 mm cut. The short-development FAIL and
the missing-action and stale-analysis HOLD controls withhold the drawing
and BBS. [Independent replay](../../verification/check_library_030_beam05_span2_cutoff_reference.py)

## Check a separated lap in the second span of a layered rectangle

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-span2-lap-reference.json \
  --case span2_lap --output-dir output/beam05-span2-lap
```

Supply the three overlap stations by increasing x within the second clear
span. Lap-I extends from the lower overlap coordinate to the right end.
Lap-J reaches from the left end to the upper overlap coordinate. The
reference checks the partner layout toward the left support and checks
each layout separately within the overlap.

The 5,150–6,450 mm overlap exceeds the 906.25 mm development requirement.
`U2:LAP-END` governs the lap at 35.960 kN·m against the 148.426 kN·m
limit. The elevation marks both piece ends, and the sections show the
partner alone to the left, both pieces in the overlap and the original
piece alone to the right. The BBS includes the distinct 3,310 and
6,910 mm cuts.

Short overlap and congestion fail. Missing actions and stale analysis
hold. These four controls keep diagnostics and withhold the checked
drawing and BBS. [Independent replay](../../verification/check_library_030_beam05_span2_lap_reference.py)

### Check the compression-bar restraint

Use the revised specimen to obtain checked artifacts for this lap.

```bash
./scripts/python_runtime.sh Python/examples/beam_continuous_detailing.py \
  --reference docs/verification/library-030-beam05-span2-lap-restraint-reference.json \
  --case restrained_span2_lap --output-dir output/beam05-span2-lap-restrained
```

The 230 × 600 mm web keeps four continuous Ø20 bars seated at the
ordinary closed link bends. Each compression layout has a single
intermediate Ø16 bar within 75 mm of the neighbouring corner bars.
Both lap pieces are present together in the sagging interval. The
overlap clearances are checked on the physical section, and the
restraint check uses the signed compression layouts and verified
link geometry. The BBS has 49 pieces and weighs 172.035 kg.

The original right-span cage remains a numerical control. Its report
shows the lap calculation and holds the checked drawing and BBS because
the credited compression bars lack verified restraint. The same check
applies to the original layered rectangular, T-beam and L-beam lap
replays. [IS 456 clauses 26.5.1.2 and 26.5.3.2](https://law.resource.org/pub/in/bis/S03/is.456.2000.pdf) ·
[Independent restraint replay](../../verification/check_library_030_beam05_span2_lap_restraint_reference.py)

## Edit a two-layer cage with declared placement limits

The B05 companion keeps the admitted bottom-bar inventory and seats four
continuous outer bars in the rounded hoop. One open cross-tie restrains
the vertically aligned outer middle bars. The checked example changes
one inner bottom bar from Ø16 to Ø20. The check uses the new bar area
and positions through the signed actions, placement limits and
instantaneous service response.

Supply the `layered_cage` group when loading the continuous detailing
request. It carries the placement dimensions and tolerances, the physical
cross-tie and the current unfactored service load. Call
`recheck_continuous_bar_edit` using the checked base and the applicable
analysis basis. Render using the returned edited request.

`BeamBarEditV1` requires the existing `bar_id` and a `diameter_mm` from
8 through 40. `x_from_left_mm` defaults to null, which keeps the supplied
original centre. Give `analysis_basis="reinforcement_dependent_stiffness"`
when the bar change requires analysis refresh.

| `layered_cage` field | Required contents for the checked edit |
| --- | --- |
| `placement` | Defaults to null and holds the placement check. Give `source_reference`, `form_opening_width_mm`, `form_opening_height_mm`, `required_cover_mm`, and `consolidation_access_diameter_mm`. Give `bar_axis_tolerance_mm`, `bar_end_tolerance_mm`, `cage_location_tolerance_mm`, `link_bound_tolerance_mm`, `link_station_tolerance_mm`, `bend_radius_tolerance_mm`, `bar_diameter_allowance_mm`, `link_diameter_allowance_mm`, `closed_hook_plane_offset_tolerance_mm`, `cross_tie_hook_tail_tolerance_mm` and `cross_tie_maximum_hook_angle_deg`. |
| `cross_tie` | Defaults to null. Where restraint is needed, supply the pair of `restrained_bar_ids`, `diameter_mm`, `station_offset_mm`, `internal_bend_radius_mm`, `hook_angle_deg=135`, `hook_tail_mm`, `straight_leg_side` (`left` or `right`), and `source_reference`. |
| `service` | Defaults to null. Provide `uniform_load_kn_per_m`, `analysis_revision` and `source_reference` for the bounded unfactored service rerun. |

```bash
./scripts/python_runtime.sh Python/examples/beam_layered_cage_edit.py \
  --reference docs/verification/library-030-flow03-two-layer-edit.json \
  --case edited --output-dir output/flow03-layered-edit
```

The checked edit retains a 63 mm consolidation opening against the
declared 40 mm requirement. Its 90-piece schedule contains eight
longitudinal bars, 41 closed hoops and 41 open cross-ties. The member
drawing projects the cross-tie shape onto the section and marks the
separate tie stations on the elevation.

Use `empty_corner`, `congested`, `short_form_opening` or
`missing_cross_tie` to replay the placement failures. The
`stale_analysis`, `stiffness_dependent` and `missing_placement`
cases return HOLD. All seven cases emit a diagnostic report and
withhold the checked drawing and BBS.
[Frozen FLOW03 reference](../../verification/library-030-flow03-two-layer-edit.json)
