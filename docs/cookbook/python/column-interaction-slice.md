---
owner: Main Agent
status: active
last_updated: 2026-11-13
doc_type: guide
complexity: advanced
tags: [column, interaction, section, is456]
---

# Trace a signed column interaction slice

Use `column.load_interaction_slice` and `column.check_interaction_slice` to
trace signed `Mx` and `My` capacities at one supplied axial force. Compression is positive.
The API accepts solid rectangular and circular sections with explicit bar
centres and diameters. It returns each requested direction, the neutral-plane
angle and depth, the signed moments, and axial and transverse residuals.

## Run the worked example

Copy the [script](../../../Python/examples/column_interaction_slice.py) and
[frozen reference](../../verification/library-029-sec02-column-interaction.json)
to a working directory. Run them with the audited source wheel, version
`0.32.1`, and confirm the environment with
`python -m structural_lib install-preflight` before comparing results.

```bash
python column_interaction_slice.py --reference library-029-sec02-column-interaction.json \
  --case rectangle --output-dir rectangle-slice
python column_interaction_slice.py --reference library-029-sec02-column-interaction.json \
  --case circle --output-dir circle-slice
python column_interaction_slice.py --reference library-029-sec02-column-interaction.json \
  --case above_compression_domain --output-dir held-slice
```

The script selects `rectangle` when `--case` is omitted and uses the
repository fixture path when `--reference` is omitted. Pass
`--input request.json` to use a complete request in place of a fixture.
Without `--output-dir` the script prints the JSON result. With a fresh
output directory it also creates `result.json` and `report.html`.

The examples use the COL02 300 × 400 mm rectangle and the COL05 Ø450 mm
circle with eight Ø20 bars at 500 kN compression. The
[independent replay](../../verification/check_library_029_sec02_reference.py)
uses rectangular strip and circular chord integration. Eight directions
include the four signed axes and the four diagonals. With 16 requested points,
the eight common directions retain the same solutions.

## Request fields and defaults

`column.load_interaction_slice(value)` accepts a complete mapping, JSON text
or bytes, or a validated `ColumnInteractionInputV1`. Pass that typed request
to `column.check_interaction_slice(request)`. Use `result.to_dict()` for JSON
and `column.render_interaction_slice_html(result)` for the report.

| Field | Admitted input |
|---|---|
| `schema_version` | Defaults to `"column-interaction-input/v1"`. |
| `identity` | Supply `family_id` and `case_id` (1–80 characters each). Optional `member_id`, `story` and `source_reference` default to `None`. Member and storey allow 1–80 characters and source reference 1–240. |
| `geometry` | For `shape="rectangular"`, supply `b_mm` and `D_mm` from 100 to 2,000. For `shape="circular"`, supply `diameter_mm` from 200 to 2,000. |
| `materials` | Supply `fck_nmm2` from 15 to 80 and `fy_nmm2` from 250 to 550. |
| `bars` | Supply 4–32 bars. Each has a unique `bar_id` (1–80 characters), positive `x_from_left_mm` and `y_from_top_mm`, `diameter_mm` from 1 to 80, and `row` equal to `"outer"` or `"inner"`. Each bar must fit inside the section and clear every other bar. |
| `pu_kn` | Supply signed axial force in kN from −10⁹ to +10⁹. Compression is positive. A force outside the supported section equilibria produces HOLD. |
| `modular_ratio` | Supply the modular ratio from 1 to 30 for the elastic transformed properties. |
| `point_count` | Supply an integer multiple of four from 8 to 64 for the requested signed directions. |

Invalid requests raise `InputContractError` with structured issues.
A valid request can still produce HOLD if equilibrium is unresolved.

Measure coordinates from the left and top of the section bounding box.
The diagram angle advances from positive `Mx` toward positive `My`.
It describes the moment vector. The reported neutral-plane angle describes
the compression direction and can differ from the diagram angle.

The result includes gross area and centroidal inertias. Transformed properties
use the caller’s modular ratio and add the net equivalent area of each bar
after concrete displacement. The inertias and product of inertia refer to the
transformed centroid, with x increasing right and y increasing down.

A section PASS means the requested equilibrium points were resolved. A held
ray stays visible without a substituted capacity. The report and JSON
identify the same input. For active transformed properties under a supplied
rectangular or circular service action row, use the [column service section](column-service-section.md).
Member stability, restraint, and fabrication require their own checks.

The same section API accepts zero axial force and a negative value for
tension. Replay `rectangle_zero_axial`, `circle_zero_axial`,
`rectangle_tension` and `circle_tension` to compare all eight signed
directions. The tension cases use −100 kN. A force beyond the pure-steel
tension limit returns HOLD with the gross and transformed properties
available. [Independent replay](../../verification/check_library_029_sec02_reference.py)
