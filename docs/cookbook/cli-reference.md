---
owner: Main Agent
status: active
last_updated: 2026-12-20
doc_type: reference
complexity: intermediate
tags: []
---

# CLI Reference

Complete command-line reference for `structural_lib`.

## Installation

```bash
python -m pip install "structural-lib-is456==0.35.0"
# For DXF support:
python -m pip install "structural-lib-is456[dxf]==0.35.0"
```

## Quick Start

The command forms below require the named input files; they are reference
templates, not a single sequential script. For complete copy/paste inputs and
required/optional steps, use the [Python quickstart](../getting-started/python-quickstart.md).

```bash
# Discover supported and held workflows as canonical JSON
python -m structural_lib capabilities --json

# Design beams from CSV
python -m structural_lib design input.csv -o results.json

# Generate bar bending schedule
python -m structural_lib bbs results.json -o schedule.csv

# Generate DXF drawings
python -m structural_lib dxf results.json -o drawings.dxf

# Run complete job
python -m structural_lib job job.json -o ./output/

# Validate inputs/results
python -m structural_lib validate job.json

# Generate detailing JSON
python -m structural_lib detail results.json -o detailing.json

# Generate critical set table
python -m structural_lib critical ./output --top 10 --format=csv -o critical.csv

# Generate report
python -m structural_lib report ./output --format=html -o report.html

# Compare BBS and DXF marks
python -m structural_lib mark-diff --bbs schedule.csv --dxf drawings.dxf
```

---

## Commands

### `install-preflight` — Check the selected installation

```bash
python -m structural_lib install-preflight
python -m structural_lib install-preflight --json
```

Both forms report the interpreter, package version and origin, detected
optional dependencies and the repair command. `--json` also exposes runtime
identity and the review requirement for programmatic checks. The command
reports local capabilities without importing each optional backend.

### `capabilities` — Supported/held contract

Show the canonical machine-readable IS 456 capability and semantic contract.
It includes the code edition, supported workflows, held cases, units, field
domains, status limitations, and qualified-review requirement.

```bash
python -m structural_lib capabilities
python -m structural_lib capabilities --json
```

The JSON form is the same document returned by
`structural_lib.get_supported_is456_capability_document()` and
`GET /api/v1/library/capabilities`.

### `beam-v1` — Run one typed beam request

Create `request.json` from the [worked beam facade example](python/beam.md).
Save its `request` using `Path("request.json").write_text(request.model_dump_json(), encoding="utf-8")`
after importing `Path` from `pathlib`.

```bash
python -m structural_lib beam-v1 request.json --mode design
python -m structural_lib beam-v1 request.json --mode design-and-detail -o detailing-v1.json
python -m structural_lib beam-v1 request.json --mode bbs -o bbs-v1.json
```

`input` is a `BeamDesignInputV1` JSON file. `--mode` defaults to `design`.
`design-and-detail` and `bbs` require the request's detailing group. BBS
also requires an accepted result. `-o` / `--output` defaults to stdout;
otherwise it writes JSON to the selected path. A contract rejection returns 2
with a JSON problem on stderr. Read the returned result envelope for its
intake, calculation, engineering and freshness dispositions.

### `gravity-v1` — Create or run a gravity workflow request

```bash
python -m structural_lib gravity-v1 example -o gravity-request.json
python -m structural_lib gravity-v1 gravity-request.json -o gravity-result.json
python -m structural_lib gravity-v1 gravity-request.json --format markdown -o gravity-review.md
```

Use `example` to emit a complete maintained request, or supply a
`GravityWorkflowRequestV1` JSON file. `--format` defaults to `json`;
`markdown` renders the calculation book for a run. `-o` / `--output` defaults
to stdout. In JSON, read `workflow_result.result_envelope.overall_status`
and its review evidence even when the command exits 0. See the
[gravity workflow](python/building-gravity-v1.md) for the inputs and limits.

### `excel-v1` — Discover, preview or run a captured Excel table

Choose `definition`, `preview` or `run`. The latter two require a selected-table
JSON file. Review the returned mapping before passing its `mapping_hash` to
`run` with `--mapping-hash`. `--format` defaults to `json`. The `run` phase
also accepts `markdown` for a review bundle. `-o` / `--output` writes to a
file. Otherwise the command writes to stdout. Inspect the row dispositions
and calculation passports in the result. See the
[Excel Workbench specification](../specs/excel-routine-workbench-v1.md).

Save this synthetic captured table as `workbook-table.json`.

```json
{
  "selection": {
    "workbook_instance_id": "CLI-EXAMPLE",
    "first_data_row_number": 2,
    "locale": "en-IN",
    "calculation_mode": "AUTOMATIC"
  },
  "headers": [
    "Row ID", "Beam ID", "Case ID", "Mu (kN·m)", "Vu (kN)", "b (mm)", "D (mm)",
    "Depth Basis", "Effective d (mm)", "Clear Cover (mm)", "Stirrup Dia (mm)",
    "Tension Bar Dia (mm)", "d' (mm)", "Asv (mm²)", "fck (N/mm²)", "fy (N/mm²)",
    "Shear Basis"
  ],
  "rows": [
    ["1", "B1", "ULS-1", 150, 100, 300, 500, "DERIVED_FROM_BARS", null,
     40, 8, 18, null, 100, 25, 500, "AUTO_FROM_FLEXURE"]
  ]
}
```

```bash
python -m structural_lib excel-v1 definition -o workbook-definition.json
python -m structural_lib excel-v1 preview workbook-table.json -o mapping-preview.json
# After reviewing mapping-preview.json:
mapping_hash=$(python -c 'import json; print(json.load(open("mapping-preview.json", encoding="utf-8"))["mapping_hash"])')
python -m structural_lib excel-v1 run workbook-table.json --mapping-hash "$mapping_hash" -o workbook-review.json
```

The example uses a shell variable on macOS or Linux. In PowerShell, assign
the hash with `$mapping_hash = (Get-Content mapping-preview.json -Raw | ConvertFrom-Json).mapping_hash`.

### `floor-review` — Preview or review one floor

From a source checkout using the selected installation, run:

```bash
python -m structural_lib floor-review preview Python/examples/floor_review/prepared.json --profile prepared-json
python -m structural_lib floor-review review Python/examples/floor_review/prepared.json --profile prepared-json --share-summary -o floor-summary.json
```

The positional arguments are `preview` or `review` and the input file.
`--profile` is required and accepts `prepared-csv`, `prepared-xlsx`,
`prepared-json`, `etabs-snapshot` or `etabs-paired`. The workbook profile
requires the `xlsx` extra. `--share-summary` emits the aggregate review
instead of row-level evidence. With `-o` / `--output`, choose a new path;
the command refuses to overwrite an existing file. Omit it for stdout.
Exit 0 means intake was accepted. Read the returned engineering statuses and
review state before using the outputs. See the [one-floor guide](../guides/review-one-floor.md).

### `design` — Beam Design

Run IS 456 beam design calculations from CSV or JSON input.

```bash
python -m structural_lib design <input> [-o <output>] [--input-format generic] \
    [--deflection] [--support-condition simply_supported] [--summary [path]] \
    [--crack-width-params params.json] [--insights]
```

| Argument | Required | Description |
|----------|----------|-------------|
| `input` | Yes | Input CSV or JSON file with beam parameters |
| `--input-format` | No | Adapter for CSV. Accepts `generic` (default), `auto`, `etabs`, `safe`, or `staad` |
| `-o, --output` | No | Output JSON file (prints to stdout if omitted) |
| `--deflection` | No | Run Level A deflection check (span/depth) |
| `--support-condition` | No | Level A deflection support condition. Accepts `simply_supported` (default), `continuous`, or `cantilever` |
| `--summary [path]` | No | Write compact CSV summary (optional path) |
| `--crack-width-params` | No | JSON file with crack width parameters (applies to all beams) |
| `--insights` | No | With `-o`, write adjacent `<output_stem>_insights.json` advisory output using the output suffix |

**Outputs:**
- `results.json` (JSON) when `-o/--output` is provided.
- JSON to stdout when `-o/--output` is omitted.
- `design_summary.csv` when `--summary` is used.
- Use separate paths for the inputs, design JSON, CSV summary and advisory
  insights. Reused paths are rejected before writing.

**Input CSV format:**

```csv
BeamID,Story,b,D,eff_d,Span,Cover,fck,fy,Mu,Vu,Stirrup_Dia,Stirrup_Spacing
B1,Story1,300,500,444,4000,40,25,500,150,100,8,150
B2,Story1,300,450,400,3000,40,25,500,100,80,8,175
```

| Column | Unit | Description |
|--------|------|-------------|
| `BeamID` | — | Unique beam identifier |
| `Story` | — | Story/level name |
| `b` | mm | Beam width |
| `D` | mm | Overall depth |
| `eff_d` | mm | Explicit effective depth |
| `Span` | mm | Clear span |
| `Cover` | mm | Clear cover |
| `fck` | N/mm² | Concrete grade |
| `fy` | N/mm² | Steel grade |
| `Mu` | kN·m | Factored moment |
| `Vu` | kN | Factored shear |
| `Stirrup_Dia` | mm | Stirrup diameter |
| `Stirrup_Spacing` | mm | Same pitch at both ends and midspan |

Notes:
- `Ast_req`, `Asc_req`, and `Status` are outputs, not accepted design inputs.
- Replace `eff_d` with `tension_bar_diameter_mm` only to derive effective depth
  from explicit `D`, cover, stirrup diameter, and tension-bar diameter.
- Any invalid or unaccounted row/field blocks the whole file before calculation.

**Examples.** Download the [tagged sample CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.35.0/Python/examples/sample_beam_design.csv)
into your project directory. Commands naming other JSON, CSV or parameter files
use your own inputs. In Windows PowerShell, use `curl.exe` to download the sample.

```bash
curl --fail --location --output sample_beam_design.csv https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.35.0/Python/examples/sample_beam_design.csv

# Design from CSV, output to file
python -m structural_lib design sample_beam_design.csv -o results.json

# Design with Level A deflection check
python -m structural_lib design sample_beam_design.csv -o results.json --deflection

# Design with summary CSV (default name)
python -m structural_lib design sample_beam_design.csv -o results.json --summary

# Design with crack width params (JSON)
python -m structural_lib design sample_beam_design.csv -o results.json \
  --crack-width-params crack_width_params.json

# Design from CSV, print to stdout
python -m structural_lib design beams.csv

# Design from JSON input
python -m structural_lib design beams.json -o results.json
```

**Output JSON structure:**

```json
{
  "schema_version": 1,
  "code": "IS456",
  "units": "IS456",
  "beams": [
    {
      "beam_id": "B1",
      "story": "Story1",
      "geometry": {
        "b_mm": 300,
        "D_mm": 500,
        "d_mm": 450,
        "span_mm": 4000,
        "cover_mm": 40,
        "d_dash_mm": 50
      },
      "materials": {"fck_nmm2": 25, "fy_nmm2": 500},
      "loads": {"case_id": "Story1_B1", "mu_knm": 150, "vu_kn": 100},
      "flexure": {
        "ast_required_mm2": 942.5,
        "asc_required_mm2": 0,
        "xu_mm": 115.2,
        "xu_max_mm": 207.0,
        "mu_lim_knm": 185.5,
        "xu_d_ratio": 0.26,
        "section_type": "UNDER_REINFORCED",
        "is_safe": true,
        "utilization": 0.72,
        "remarks": ""
      },
      "shear": {
        "tau_v_nmm2": 0.74,
        "tau_c_nmm2": 0.62,
        "tau_c_max_nmm2": 2.8,
        "vus_kn": 45.0,
        "sv_required_mm": 150,
        "is_safe": true,
        "utilization": 0.65,
        "remarks": ""
      },
      "serviceability": {
        "deflection_status": "ok",
        "deflection_ok": true,
        "deflection_remarks": "",
        "deflection_utilization": 0.6,
        "crack_width_status": "not_run",
        "crack_width_ok": null,
        "crack_width_remarks": "",
        "crack_width_utilization": null
      },
      "detailing": {
        "bottom_bars": [{"count": 3, "diameter": 16, "callout": "3-16φ"}],
        "top_bars": [{"count": 2, "diameter": 12, "callout": "2-12φ"}],
        "stirrups": [{"diameter": 8, "spacing": 150, "callout": "2L-8φ@150"}],
        "ld_tension_mm": 752,
        "lap_length_mm": 564
      },
      "is_ok": true,
      "governing_utilization": 0.72,
      "governing_check": "flexure",
      "remarks": ""
    }
  ],
  "summary": {"total_beams": 1, "passed": 1, "failed": 0}
}
```

Notes:
- Serviceability checks run only when parameters are provided. Use `--deflection` to enable Level A deflection checks.
- Crack width requires explicit inputs and is not computed by default in the CLI.
- `--crack-width-params` expects a JSON object with keys like `acr_mm`, `cmin_mm`, `h_mm`, `x_mm`,
  and either `epsilon_m` or `fs_service_nmm2`.

`section_type` values: UNDER_REINFORCED, BALANCED, OVER_REINFORCED.

---

### `smart` — Analyze a retained beam result

```bash
python -m structural_lib smart results.json --format json -o smart.json
```

Supply the complete current pipeline output
from `design`, either its `beams` envelope or one standalone beam result.
Smart analysis retains the nested member identity, geometry, materials, actions,
detailing, original calculation inputs, depth receipt and result envelope.
It analyzes the first beam in a multi-beam envelope, as before. Abbreviated
illustrative JSON above is not a complete replay artifact: retain the actual
producer's `design_inputs`, depth and status metadata.

Incomplete, unsupported, contradictory or stale serialized results fail before
analysis; they do not receive default geometry/materials. Flat input requires **b_mm**, **D_mm**, **d_mm**, **cover_mm**, **fck_nmm2**,
**fy_nmm2**, **mu_knm**, **vu_kn** and **span_mm** (or **--span**).
Optional fields are **units**, **beam_id**, **story**, **case_id**, **d_dash_mm**,
**asv_mm2** and **stirrup_dia_mm**. Repeated JSON keys are rejected.
Summary CSV preserves the overall decision and leaves unavailable ratios blank. A valid engineering FAIL remains a result.
Unavailable utilization fields serialize as `null` with per-path
`unavailable_utilizations` code/reason records. When sensitivity cannot evaluate
a finite baseline or perturbed ratio, the dashboard records its unavailable
reason in `metadata.unavailable_analyses.sensitivity` rather than NaN values.
The `input` path is required. `--span` sets the span in mm for the dashboard
analysis; by default it uses the supplied span. `--format` defaults to
`text` and also accepts `json`. Use `-o` / `--output` to save the result
to a file or omit it for stdout. The switches `--no-cost`, `--no-suggestions`,
`--no-sensitivity`, and `--no-constructability` suppress the named analyses.
`--verbose` includes diagnostic detail on failure.

---

### `bbs` — Bar Bending Schedule

Generate bar bending schedule from design results.

```bash
python -m structural_lib bbs <input> [-o <output>]
```

| Argument | Required | Description |
|----------|----------|-------------|
| `input` | Yes | Design results JSON (output from `design` command) |
| `-o, --output` | No | Output CSV or JSON file (prints CSV to stdout if omitted) |

**Outputs:**
- CSV when `-o` uses any suffix other than `.json`.
- `bbs.json` (JSON) when `-o` ends with `.json`.
- CSV to stdout when `-o/--output` is omitted.

**Examples:**

```bash
# Generate CSV schedule
python -m structural_lib bbs results.json -o bbs.csv

# Generate JSON schedule
python -m structural_lib bbs results.json -o bbs.json

# Print to stdout
python -m structural_lib bbs results.json
```

**Output CSV columns:**

| Column | Description |
|--------|-------------|
| `bar_mark` | Unique bar identifier (for example, `B1-B-S-D16-01`) |
| `member_id` | Beam identifier |
| `location` | Position in member (top, bottom, stirrup) |
| `zone` | Span zone (start, mid, end) |
| `shape_code` | IS 2502 / SP 34 shape code |
| `diameter_mm` | Bar diameter |
| `no_of_bars` | Number of bars |
| `cut_length_mm` | Cutting length per bar |
| `total_length_mm` | Total length (count × cut length) |
| `unit_weight_kg` | Weight per bar |
| `total_weight_kg` | Total weight |
| `remarks` | Additional notes |

---

### `detail` — Generate review detailing

```bash
python -m structural_lib detail results.json -o detailing.json
```

Pass the retained `design` results JSON. The output contains each member's
review detailing and units. `-o` / `--output` defaults to stdout.
The command rejects source results that cannot produce accepted detailing.

### `dxf` — DXF Drawings

Generate review-only DXF reinforcement drawings from design results. The
drawing shows its review purpose and approval status with or without a title
block.

> **Note:** Requires `ezdxf` library. Install with: `pip install ezdxf`

```bash
python -m structural_lib dxf <input> -o <output> [--title-block] [--title "Sheet Title"]
```

| Argument | Required | Description |
|----------|----------|-------------|
| `input` | Yes | Design results JSON |
| `-o, --output` | **Yes** | Output DXF file path |
| `--title-block` | No | Draw a deliverable border + title block |
| `--title` | No | Title text. Supplying it also enables the title block |
| `--sheet-margin` | No | Sheet margin in mm (default: 200) |
| `--title-block-width` | No | Title block width in mm (default: 900) |
| `--title-block-height` | No | Title block height in mm (default: 250) |

**Outputs:**
- DXF file written to the path provided by `-o/--output` (R2010/AC1024).

**Examples:**

```bash
# Single beam drawing
python -m structural_lib dxf results.json -o beam_detail.dxf

# Single beam drawing with title block
python -m structural_lib dxf results.json -o beam_detail.dxf --title-block --title "Beam Detail"

# Multiple beams (auto-layout in grid)
python -m structural_lib dxf all_beams.json -o drawings.dxf
```

**Output features:**

- Cross-section view with bars
- Longitudinal elevation with stirrups
- Bar callouts and dimensions
- Optional deliverable border + title block (includes version line)

**DXF to PNG/PDF (optional):**

This helper is supplied by a source checkout, not the installed wheel. From
the checkout root, with its selected source-bound environment and optional
render dependencies available, generate a high-contrast modelspace preview:

```bash
# Install render dependencies
./scripts/python_runtime.sh -m pip install "structural-lib-is456[dxf,render]==0.35.0"

# Render to PNG or PDF
./scripts/python_runtime.sh scripts/dxf_render.py drawings.dxf -o drawings.png
./scripts/python_runtime.sh scripts/dxf_render.py drawings.dxf -o drawings.pdf --dpi 200
```
This preview preserves modelspace extents. Choose the intended paper size and
scale in the separate CAD delivery workflow; preview software checks do not
qualify a fabrication sheet.

- Multi-beam grid layout (when multiple beams)
- Optional deliverable border + title block (use `--title-block`)
- DXF R2010 format (AC1024, compatible with most CAD software)

---

### `job` — Run multiple load cases for one beam

Run the beam checks for a JSON job specification and retain the input, parsed
geometry and cases, and the resulting checks in JSON and CSV. Exit 0 confirms
that the job ran. Use the result's `is_ok` and case dispositions to review it.

```bash
python -m structural_lib job <input> -o <output_dir>
```

| Argument | Required | Description |
|----------|----------|-------------|
| `input` | Yes | Job specification JSON file |
| `-o, --output` | **Yes** | Output directory for all results |

**Outputs:**
- Output directory with deterministic structure:
  - `inputs/job.json`
  - `parsed/beam.json`
  - `parsed/cases.json`
  - `design/design_results.json`
  - `design/compliance_summary.csv`

**Job JSON format:**

```json
{
  "schema_version": 1,
  "job_id": "project_001",
  "code": "IS456",
  "units": "IS456",
  "beam": {
    "b_mm": 300.0,
    "D_mm": 500.0,
    "d_mm": 450.0,
    "d_dash_mm": 50.0,
    "fck_nmm2": 25.0,
    "fy_nmm2": 500.0,
    "asv_mm2": 100.0
  },
  "cases": [
    {"case_id": "DL+LL", "mu_knm": 80.0, "vu_kn": 60.0},
    {"case_id": "1.5(DL+LL)", "mu_knm": 120.0, "vu_kn": 90.0},
    {"case_id": "EQ-X", "mu_knm": 160.0, "vu_kn": 120.0}
  ]
}
```

| Field | Unit | Description |
|-------|------|-------------|
| `job_id` | — | Unique job identifier |
| `schema_version` | — | Required version `1` |
| `code` | — | Design code (`IS456`) |
| `units` | — | Required unit system. Use `IS456` for mm, N/mm², kN, and kN·m |
| `beam.b_mm` | mm | Beam width |
| `beam.D_mm` | mm | Overall depth |
| `beam.d_mm` | mm | Effective depth |
| `beam.d_dash_mm` | mm | Compression steel depth, defaults to 50 |
| `beam.fck_nmm2` | N/mm² | Concrete grade |
| `beam.fy_nmm2` | N/mm² | Steel grade |
| `beam.asv_mm2` | mm² | Total shear reinforcement area across legs, defaults to 100 |
| `beam.pt_percent` | % | Optional tension steel percentage override, defaults to calculation basis |
| `beam.deflection_defaults` | — | Optional default Level A deflection input for cases in the job |
| `beam.crack_width_defaults` | — | Optional default crack-width input for cases in the job |
| `cases[].case_id` | — | Load case name |
| `cases[].mu_knm` | kN·m | Factored moment |
| `cases[].vu_kn` | kN | Factored shear |

**Examples:**

```bash
# Run job with all outputs
python -m structural_lib job Python/examples/sample_job_report.json -o output/

# Results in output/:
#   - inputs/job.json
#   - parsed/beam.json
#   - parsed/cases.json
#   - design/design_results.json
#   - design/compliance_summary.csv
```

**Output directory contents:**

| File | Description |
|------|-------------|
| `design/design_results.json` | Complete design results with all cases |
| `design/compliance_summary.csv` | Tabular summary for spreadsheet import |

The JSON retains a `job.job_input_id` for the saved request. A rejected
calculation rerun preserves the previous run's input and output.

### `report` — Export a job report or a batch report

```bash
python -m structural_lib report output/ --format html -o job-report.html
python -m structural_lib report results.json --format json -o batch-report.json
python -m structural_lib report results.json --format html --batch-threshold 1 -o reports/
```

The positional source is a job output directory or retained multi-beam results
JSON. `--format` defaults to `json` and also accepts `html`. The destination
`-o` / `--output` defaults to stdout. A batch HTML report with at least
`--batch-threshold` beams (default 80) requires a destination for the index
and member pages. For a job directory, `--job` and `--results` accept
explicit paths. They default to `inputs/job.json` and
`design/design_results.json` under that directory. The reports reject a
different input when the saved result carries its input identity. Older
artifacts without that identity can only be checked using their available
metadata.

### `critical` — List governing load cases

```bash
python -m structural_lib critical output/ --top 1
python -m structural_lib critical output/ --format html -o critical.html
```

Pass a job output directory. `--top` limits the number of cases when positive;
omit it for all cases. `--format` defaults to `csv` and also accepts
`html`. `-o` / `--output` defaults to stdout. `--job` and `--results`
take the same overrides as `report`. Unavailable ratios retain their review
reason and are shown before numeric ranks.

### `validate` — Check a file contract

```bash
python -m structural_lib validate Python/examples/sample_job_report.json --type job
python -m structural_lib validate results.json --type results --format json -o validation.json
```

Pass the source file. `--type` accepts `auto` (default), `job` or
`results`. `--format` defaults to `text` and also accepts `json`.
`-o` / `--output` defaults to stdout. Exit 0 means the file satisfied
the checked schema and fields. Engineering dispositions remain in the result
and carry their own status. A failed file validation returns 2.

### `mark-diff` — Compare BBS and DXF callouts

```bash
python -m structural_lib mark-diff --bbs schedule.csv --dxf drawings.dxf --format json
```

`--bbs` and `--dxf` are required paths. Install the `dxf` extra.
`--format` accepts `text` (default) or `json`. `-o` / `--output` defaults
to stdout. Matching mark sets return 0, a readable mismatch returns 2, and
an invalid or ambiguous file returns 1. See the
[BBS/DXF contract](../reference/bbs-dxf-contract.md).

---

## Workflow Examples

### Example 1: Full Design Pipeline

```bash
# Step 1: Design beams from CSV
python -m structural_lib design project_beams.csv -o design_results.json

# Step 2: Generate bar bending schedule
python -m structural_lib bbs design_results.json -o bbs.csv

# Step 3: Generate DXF drawings
python -m structural_lib dxf design_results.json -o drawings.dxf
```

### Example 2: Quick Single-Beam Check

```bash
# Create minimal CSV
echo "BeamID,Story,b,D,eff_d,Span,Cover,fck,fy,Mu,Vu,Stirrup_Dia,Stirrup_Spacing
B1,GF,300,500,442,5000,40,25,500,180,100,8,150" > beam.csv

# Run design and view output
python -m structural_lib design beam.csv
```

### Example 3: Batch Processing

```bash
# Process multiple projects
for project in project_a project_b project_c; do
  python -m structural_lib design ${project}/beams.csv -o ${project}/results.json
  python -m structural_lib bbs ${project}/results.json -o ${project}/bbs.csv
done
```

---

## Additional installed commands

The job module exposes the same file runner and the advisory cost and
suggestion commands.

```bash
python -m structural_lib.services.job_cli run --job Python/examples/sample_job_report.json --out legacy-job/
python -m structural_lib.services.job_cli optimize --span 5000 --mu 120 --vu 80 -o optimal.json
```

`run` requires both paths. `optimize` requires span (mm), moment (kN·m) and
shear (kN). Its `--cover` defaults to 40 mm and `--units` to `IS456`.
Both `optimize` and [`suggest`](../reference/insights-api.md#cli-integration)
write a structured result when `-o` / `--output` is supplied.

```bash
python -m structural_lib.cli.clause_cli --stats
python -m structural_lib.cli.clause_cli --report --json
```

The clause tool accepts `-c` / `--clause` for a reference, `-s` /
`--search` for a keyword, `-g` / `--category` for a category, `-r` /
`--report` for traceability, or `--stats` for a count. `--json` applies
to the report. Output goes to stdout.

## Help

Get help for any command:

```bash
# Main help
python -m structural_lib --help

# Command-specific help
python -m structural_lib design --help
python -m structural_lib bbs --help
python -m structural_lib dxf --help
python -m structural_lib job --help
```

---

## Exit Codes

| Code | Meaning |
|------|---------|
| 0 | Command completed. Review any engineering dispositions in its output |
| 1 | Command error, such as an unusable input file or unsupported request |
| 2 | CLI usage error, or a documented operation rejection such as a `beam-v1` input-contract issue, failed `validate`, mark mismatch, or refused floor intake |

---

## Related

- [Python Quickstart](../getting-started/python-quickstart.md) — Getting started with Python API
- [API Reference](../reference/api.md) — Programmatic API documentation
- [Job Schema](../specs/v0.9-job-schema.md) — Full job specification schema
