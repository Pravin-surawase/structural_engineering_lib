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

Use the matching 0.32.1 source-built wheel for this example.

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
