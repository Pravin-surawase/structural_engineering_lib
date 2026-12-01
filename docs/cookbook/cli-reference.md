---
owner: Main Agent
status: active
last_updated: 2026-10-29
doc_type: reference
complexity: intermediate
tags: []
---

# CLI Reference

Complete command-line reference for `structural_lib`.

## Installation

```bash
python -m pip install "structural-lib-is456==0.32.0"
# For DXF support:
python -m pip install "structural-lib-is456[dxf]==0.32.0"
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

### `design` — Beam Design

Run IS 456 beam design calculations from CSV or JSON input.

```bash
python -m structural_lib design <input> [-o <output>] [--deflection] [--summary [path]] [--crack-width-params params.json]
```

| Argument | Required | Description |
|----------|----------|-------------|
| `input` | Yes | Input CSV or JSON file with beam parameters |
| `-o, --output` | No | Output JSON file (prints to stdout if omitted) |
| `--deflection` | No | Run Level A deflection check (span/depth) |
| `--support-condition` | No | Support condition for deflection check (default: `simply_supported`) |
| `--summary [path]` | No | Write compact CSV summary (optional path) |
| `--crack-width-params` | No | JSON file with crack width parameters (applies to all beams) |

**Outputs:**
- `results.json` (JSON) when `-o/--output` is provided.
- JSON to stdout when `-o/--output` is omitted.
- `design_summary.csv` when `--summary` is used.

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
| `Stirrup_Spacing` | mm | Stirrup spacing |

Notes:
- `Ast_req`, `Asc_req`, and `Status` are outputs, not accepted design inputs.
- Replace `eff_d` with `tension_bar_diameter_mm` only to derive effective depth
  from explicit `D`, cover, stirrup diameter, and tension-bar diameter.
- Any invalid or unaccounted row/field blocks the whole file before calculation.

**Examples.** Download the [tagged sample CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.32.0/Python/examples/sample_beam_design.csv)
into your project directory. Commands naming other JSON, CSV or parameter files
use your own inputs. In Windows PowerShell, use `curl.exe` to download the sample.

```bash
curl --fail --location --output sample_beam_design.csv https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.32.0/Python/examples/sample_beam_design.csv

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

In the S0/S1 development candidate, supply the complete current pipeline output
from `design`, either its `beams` envelope or one standalone beam result.
Smart analysis retains the nested member identity, geometry, materials, actions,
detailing, original calculation inputs, depth receipt and result envelope.
It analyzes the first beam in a multi-beam envelope, as before. Abbreviated
illustrative JSON above is not a complete replay artifact: retain the actual
producer's `design_inputs`, depth and status metadata.

Incomplete, unsupported, contradictory or stale serialized results fail before
analysis; they do not receive default geometry/materials. Raw flat parameter
input retains its existing behavior. A valid engineering FAIL remains a result.
Unavailable utilization fields serialize as `null` with per-path
`unavailable_utilizations` code/reason records. When sensitivity cannot evaluate
a finite baseline or perturbed ratio, the dashboard records its unavailable
reason in `metadata.unavailable_analyses.sensitivity` rather than NaN values.
These changes require the matching development build; the published v0.25.0
artifact is unchanged.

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
- `bbs.csv` (CSV) when `-o` ends with `.csv`.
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
| `bar_mark` | Unique bar identifier (e.g., A1, B2) |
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
| `--title` | No | Optional title text for the title block |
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
./scripts/python_runtime.sh -m pip install "structural-lib-is456[dxf,render]==0.32.0"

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

### `job` — Complete Job

Run a complete job from JSON specification including design, BBS, and optional DXF.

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
| `code` | — | Design code (`IS456`) |
| `beam.b_mm` | mm | Beam width |
| `beam.D_mm` | mm | Overall depth |
| `beam.d_mm` | mm | Effective depth |
| `beam.d_dash_mm` | mm | Compression cover |
| `beam.fck_nmm2` | N/mm² | Concrete grade |
| `beam.fy_nmm2` | N/mm² | Steel grade |
| `beam.asv_mm2` | mm² | Stirrup leg area (2-legged) |
| `cases[].case_id` | — | Load case name |
| `cases[].mu_knm` | kN·m | Factored moment |
| `cases[].vu_kn` | kN | Factored shear |

**Examples:**

```bash
# Run job with all outputs
python -m structural_lib job Python/examples/sample_job_is456.json -o output/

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
| 0 | Success |
| 1 | Error (file not found, invalid input, calculation failure) |
| 2 | CLI usage error (argparse: missing args, invalid flags) |

---

## Related

- [Python Quickstart](../getting-started/python-quickstart.md) — Getting started with Python API
- [API Reference](../reference/api.md) — Programmatic API documentation
- [Job Schema](../specs/v0.9-job-schema.md) — Full job specification schema
