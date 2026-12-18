---
owner: Main Agent
status: active
last_updated: 2026-11-07
doc_type: guide
complexity: intermediate
tags: [beam, member, bbs, python]
---

# Run the single-layer and multilayer beam member examples

Use the same Python driver for both worked cases. It runs the required
member checks, resolves the actual reinforcement paths, and writes
`calculation.json`, `bbs.csv`, and `report.html`.
[Download complete_member_workflow.py](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/complete_member_workflow.py)

Both cases use a 300 × 500 mm M25/Fe415 rectangular section, a 5 m
centre-to-centre span, two 400 mm bearings, and two-leg Ø8 links at
150 mm. The examples keep the ULS and SLS load cases separate.

| Case | Longitudinal reinforcement | ULS / SLS load (N/mm) | Required checks | Physical bars | Scheduled steel |
|---|---|---:|---:|---:|---:|
| Single-layer | 2Ø20 bottom, 2Ø12 top | 12 / 8 | 19 | 39 | 56.952 kg |
| Multilayer | Bottom 2Ø25 at each of two depths, top 2Ø16 and 2Ø12 in separate layers | 36 / 24 | 27 | 43 | 129.915 kg |

Use Python 3.11 or newer in a virtual environment with a build that
contains the member workflow. To install from the repository and run both
cases from its root:

```bash
python -m pip install ./Python
python -m structural_lib install-preflight
python -I Python/examples/complete_member_workflow.py --case single-layer --output-dir beam-single
python -I Python/examples/complete_member_workflow.py --case multilayer --output-dir beam-multi
```

For an installed candidate wheel, copy the driver into a working directory
and use that environment's interpreter. The base install produces the
three files shown here. Use a distinct output directory per run to keep
each case's files together.

## Read the three outputs together

- Open `report.html` to see the engineering state, required checks, ULS
  per-bar resistance, and grouped schedule. SLS uses a cracked-section
  basis and a span/depth screen. The screen reports a ratio.
- Use `calculation.json` to inspect input provenance, the complete check
  set, physical path segments, and the retained calculation package.
- Use `bbs.csv` for one row per physical bar path. Each row carries the
  issue state, path and BBS result IDs, centreline length, and cut length.
  The HTML groups those paths by bar mark.

Both normal cases report member engineering `pass` and package
`issue_ready`. The result separately records professional approval as
`false`. The reconciliation checks that each required check is bound to
its actual result, that the topology and reinforcement revisions agree,
and that the schedule covers every path exactly once. It compares the
visible HTML tables and embedded package to the JSON and checks the
CSV identities, lengths, and scheduled mass.
[Replay receipt](../../verification/library-027-member-replay.json)

## Resolve reinforcement paths

`beam.resolve_bar_paths(request)` takes a `BarPathRequest` and returns an
`OperationResult` with a `reinforcement_schedule` when geometry resolves.
Each physical bar gets a unique ID. Several bars can share a mark when
their geometry and material agree. The schedule retains path and detail
revisions for reuse in the BBS and member report.

| Request group | Fields |
| --- | --- |
| `BarPathRequest` | Supply `profile_id`, `project_basis_id`, `criteria_revision_id`, `member_id`, `physical_span_id`, `topology_revision_id`, `detail_revision_id`, `coordinate_system`, `member_start_x_mm`, `member_end_x_mm`, `section_width_mm`, `section_depth_mm`, `paths` and `stock_lengths_mm`. `geometry_tolerance_mm` defaults to `1e-6`. |
| `MemberLocalCoordinateSystem` | Give a `datum_id` and declare `station_axis="member_station_x"`, `section_horizontal_axis="section_x_from_left"` and `section_vertical_axis="section_y_from_top"`. |
| `BarPathSeed` | Give `bar_id`, `bar_mark`, a typed `BarPathRole`, integer `layer`, `diameter_mm`, `steel_grade_n_per_mm2` and ordered `nodes`. `closed` defaults to `False`, `bundle_size` to 1, and `anchorage_requirement_ids` and `splice_ids` to empty tuples. |
| `PathNode` and `PathPoint` | Each node takes `node_id` and a point with `station_x_mm`, `section_x_from_left_mm` and `section_y_from_top_mm`. `bend_radius_mm` and `bend_kind` default to null. At a direction change, give a positive centreline radius and a typed `BendKind`. |

Use the matching 0.33.0 source-built wheel for this example.

```python
from dataclasses import replace
from structural_lib import beam

axes = beam.MemberLocalCoordinateSystem(
    "B1-axes", "member_station_x", "section_x_from_left", "section_y_from_top"
)
bar = beam.BarPathSeed(
    "B1-L1", "B20", beam.BarPathRole.BOTTOM_LONGITUDINAL, 1, 20, 415,
    (
        beam.PathNode("start", beam.PathPoint(100, 50, 450)),
        beam.PathNode("end", beam.PathPoint(1100, 50, 450)),
    ),
)
request = beam.BarPathRequest(
    "member-path-demo", "project-basis", "criteria-r1",
    "B1", "span-1", "topology-r1", "detail-r1",
    axes, 0, 5000, 300, 500, (bar,), (3000, 6000),
)
checked = beam.resolve_bar_paths(request)
assert checked.engineering.value == "pass"
assert checked.outputs["reinforcement_schedule"]["paths"][0][
    "developed_centreline_length_mm"
] == 1000

invalid = replace(request, paths=(replace(bar, diameter_mm=True),))
rejected = beam.resolve_bar_paths(invalid)
assert rejected.execution.value == "rejected_input"
assert rejected.diagnostics[0].field_or_location == "paths[0].diameter_mm"
```

### Check development length

`beam.development_length(request)` takes a `DevelopmentLengthRequest`.
Supply `profile_id`, `bar_diameter_mm`, `bar_stress_n_per_mm2`,
`steel_yield_strength_n_per_mm2`, `concrete_grade_n_per_mm2`,
`bar_surface` and `stress_state`. Use `BarSurface` and `StressState` enum
members. `bundle_size` defaults to 1, and `code_data_revision_id` defaults
to `is456-amd6-wp05-v1`. The result gives
`required_development_length_mm` for the supplied material and stress.
`beam.check_anchorage` compares this requirement with the actual path.

```python
from math import isclose
from structural_lib import beam

request = beam.DevelopmentLengthRequest(
    "member-path-demo", 20, 0.87 * 415, 415, 20,
    beam.BarSurface.DEFORMED, beam.StressState.TENSION,
)
result = beam.development_length(request)
assert result.engineering.value == "pass"
assert isclose(result.outputs["required_development_length_mm"], 940.234375)
```

`beam.check_anchorage(AnchorageCheckRequest)` takes `profile_id`,
`member_id`, `reinforcement_revision_id` and `paths`. Its
`code_data_revision_id` has the same default as the development request.
Each `AnchoragePath` takes the following evidence.

| Check basis | Fields |
| --- | --- |
| Bar and section | `bar_id`, `critical_section_id`, typed `location` and `direction`, `path_start_x_mm`, `path_end_x_mm` and `critical_section_x_mm` |
| Support geometry | `support_id`, `support_near_face_x_mm` and `support_centre_x_mm`. Give the actual near face and the direction into the support for support anchorage. |
| Development and bends | `development`, `bends` and `bend_schedule_reference`. An `AnchorageBend` takes `bend_id` and `angle_degrees`. Supply an empty bend tuple and null reference for a straight detail. |
| Simple support | `simple_support_evidence` defaults to null. Where required, give `moment_resistance_nmm`, `support_shear_n` and the concurrent `action_row_ids`. |

[Run the straight anchorage and cutoff example](beam-continuous-detailing.md#run-a-direct-cutoff-with-bound-checks).

### Read development lengths and schedule allowances

The compatibility detailing result uses the largest selected longitudinal
diameter, including torsion side bars. For the 16 mm deformed bar below,
IS 456 Clause 26.2.1.1 gives a tension bond stress of 2.24 N/mm² in M25
concrete. The compression bond stress is 1.25 times that value. At the
same steel stress, the exact compression requirement is 621.43 mm and
`ld_compression` rounds it up to 622 mm.

The legacy bar bending schedule allows for tension on both faces. It also
retains any larger caller-supplied allowance for ordinary top bars. Use
the explicit stress-state check and resolved bar path for member-specific
anchorage evidence.

```python
from structural_lib import detail_beam_is456
from structural_lib.services.bbs import generate_bbs_from_detailing

detail = detail_beam_is456(
    units="IS456", beam_id="B1", story="S1", b_mm=300, D_mm=500,
    span_mm=6000, cover_mm=25, fck_nmm2=25, fy_nmm2=500,
    ast_start_mm2=800, ast_mid_mm2=600, ast_end_mm2=800,
    primary_tension_face="TOP",
)
assert detail.ld_tension == 777
assert detail.ld_compression == 622
top_start = next(
    row for row in generate_bbs_from_detailing(detail)
    if row.location == "top" and row.zone == "start"
)
assert top_start.cut_length_mm == 3880
```

### Check the cage at a section

`beam.check_reinforcement_arrangement(request)` takes a
`ReinforcementArrangementCheckRequest` and returns an `OperationResult`.
Supply the bar sections and cages that are present at the named station.
The result includes checks for cover, rounded cage enclosure, steel
spacing, obstacles, and the declared placement opening.

Obstacle checks use the link's steel centreline. The bend centreline radius is
the internal bend radius plus half the link diameter. The results list the
tangent straights as `link_segment` with indices 1–4 (top, right, bottom, left)
and the bends as `link_bend` with indices 5–8 (top-left clockwise). The
centreline must clear the obstacle radius, the steel radius and the required
clearance.

| Request fields | Meaning |
| --- | --- |
| `profile_id`, `member_id`, `station_id`, `reinforcement_revision_id` | Identify the check, section and current bar revision. |
| `section_width_mm`, `section_depth_mm`, `nominal_cover_mm`, `maximum_aggregate_size_mm` | Give the section geometry and construction dimensions in mm. |
| `bars` | Give the `LongitudinalBarPath` records active at the station. Each has an ID, mark, role, diameter, layer, X/Y centre, start/end station and design stress. Coordinates use mm and stress uses N/mm². `bundle_size` defaults to 1. The enclosure model uses each supplied bar's diameter and centre. |
| `links` | Give `LinkCage` records with ID, diameter, four centreline coordinates, internal bend radius and Boolean closure. |
| `required_roles`, `vertical_alignment_tolerance_mm` | Include the top and bottom roles and give the coordinate tolerance used for clearance checks. |
| `obstacles` | Defaults to `()`. Each `CircularObstacle` has an ID, X/Y centre, diameter and required clearance in mm. |
| `placement_opening`, `require_placement_plan` | Default to `None` and `False`. A provided `PlacementOpening` has an ID, clear width and height in mm, and a sequence reference. Set the flag when those details are required to qualify the check. |
| `code_data_revision_id` | Defaults to `"is456-amd6-wp05-v1"`. |

```python
from dataclasses import replace
from structural_lib import beam

top = beam.ReinforcementRole.TOP_LONGITUDINAL
bottom = beam.ReinforcementRole.BOTTOM_LONGITUDINAL
bars = tuple(
    beam.LongitudinalBarPath(name, name, role, 16, 1, x, y, 0, 6000, 360)
    for name, role, x, y in (
        ("T1", top, 60, 60), ("T2", top, 240, 60),
        ("B1", bottom, 60, 440), ("B2", bottom, 240, 440),
    )
)
cage = beam.LinkCage("L1", 8, 29, 271, 29, 471, 16, closed=True)
request = beam.ReinforcementArrangementCheckRequest(
    "arrangement-example", "beam-1", "midspan", "bars-r1", 300, 500, 25, 20,
    bars, (cage,), (top, bottom), 1,
    placement_opening=beam.PlacementOpening("opening-1", 260, 460, "sequence-r1"),
    require_placement_plan=True,
)
result = beam.check_reinforcement_arrangement(request)
assert result.engineering == "pass"
assert result.outputs["link_checks"][0]["surface_covers_mm"]["left"] == 25

sleeve = beam.CircularObstacle("sleeve-1", 39, 39, 10, 0)
clash = beam.check_reinforcement_arrangement(replace(request, obstacles=(sleeve,)))
assert clash.engineering == "fail"
assert any(
    item["reinforcement_kind"] == "link_bend" and not item["passed"]
    for item in clash.outputs["obstacle_checks"]
)
clear = replace(sleeve, x_from_left_mm=27, y_from_top_mm=27)
assert beam.check_reinforcement_arrangement(
    replace(request, obstacles=(clear,))
).engineering == "pass"

missing_sequence = replace(request, placement_opening=None)
assert beam.check_reinforcement_arrangement(missing_sequence).engineering == "not_evaluated"
```

## Reproduce the admission and failure controls

Run the replay verifier with an installed package and an unused output
directory. It runs both examples, checks the files, and writes the controls
alongside the positive runs. Its JSON summary includes the hashes of the
reconciled outputs.

```bash
python -I docs/verification/replay_library_027_members.py \
  --example Python/examples/complete_member_workflow.py \
  --output-dir beam-member-replay
```

The supplied-beam V2 diagnostic holds the other inputs fixed for each
change. It records its outcomes as JSON.

| Control | Changed input | Observed result |
|---|---|---|
| Missing support width | Omit the support group | `HOLD` with `BEAM_SUPPORT_WIDTH_BASIS_NOT_SUPPLIED` |
| Conflicting depth | Supply 440 mm instead of the 442 mm depth derived from the bars, links, and cover | `FAIL` with `BEAM_SUPPLIED_EFFECTIVE_DEPTH_MISMATCH` |
| Insufficient reinforcement | Reduce four Ø20 bars to two at the same 150 kN·m demand | `FAIL` with `BEAM_TENSION_REINFORCEMENT_AREA_INSUFFICIENT`. Provided 628.319 mm², required 905.746 mm² |

The verifier also raises ULS demand to 40 N/mm for the single-layer case
and 100 N/mm for the multilayer case while preserving their respective
SLS inputs. Both existing bar layouts fail flexure under that demand. Their
calculation JSON, CSV and HTML all retain the package's `draft` state. The
multilayer HTML shows the actual overload used for the draft.
[Supplied-beam API guide](beam-supplied-check.md)
· [Multilayer reference](../../planning/multilayer-member-workflow.md)
