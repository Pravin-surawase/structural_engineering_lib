---
owner: Main Agent
status: active
last_updated: 2026-10-29
doc_type: guide
complexity: intermediate
tags: []
---

# Python Quickstart (Beginner-Friendly)

**Type:** Guide
**Audience:** Users
**Status:** Beta Maturity / Normal Software Release
**Importance:** High
**Version:** 0.32.1
**Created:** 2025-12-15
**Last Updated:** 2026-10-29

---

This guide shows how to install, run, and verify the Python library with simple, copy/paste steps. No prior packaging experience required.

> **📚 New to this?** See [beginners-guide.md](beginners-guide.md) for comprehensive step-by-step instructions with explanations.

## Fast install (no repo clone)

This is the easiest path for beginners.

From your project folder, use Python 3.11 or later to install the
[verified public package](release-status.md) in a virtual environment.
For an unpublished candidate, follow the retained-wheel or source instructions
in the [examples guide](../../Python/examples/README.md).

**macOS or Linux**

```bash
python3 -m venv .venv
./.venv/bin/python -m pip install "structural-lib-is456==0.32.1"
./.venv/bin/python -m structural_lib install-preflight
```

**Windows Command Prompt or PowerShell**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install "structural-lib-is456==0.32.1"
.\.venv\Scripts\python.exe -m structural_lib install-preflight
```

Preflight reports the interpreter, package version and origin, and installed
extras. Use the same interpreter for the examples. For commands shown with
`python`, use the full environment interpreter path above or
[activate the environment for your shell](https://docs.python.org/3/library/venv.html#how-venvs-work).

The pinned package uses a normal PEP 440 version. The project's development
maturity remains Beta. Use the exact pin for
reproducibility. The release covers audited supported cases; it does not claim
complete IS 456 coverage, professional approval, or construction readiness.
Every result still requires independent review by a qualified structural
engineer.

## Review one floor from PyPI

Use the environment from [Fast install](#fast-install-no-repo-clone).
Install Excel support and check that preflight reports 0.32.1 and
`xlsx: installed`.

```bash
./.venv/bin/python -m pip install "structural-lib-is456[xlsx]==0.32.1"
./.venv/bin/python -m structural_lib install-preflight
```

On Windows:

```powershell
.\.venv\Scripts\python.exe -m pip install "structural-lib-is456[xlsx]==0.32.1"
.\.venv\Scripts\python.exe -m structural_lib install-preflight
```

Download the synthetic [CSV sample](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.32.1/Python/examples/floor_review/prepared.csv)
and [Excel sample](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.32.1/Python/examples/floor_review/prepared.xlsx)
as `prepared.csv` and `prepared.xlsx` in your project directory. Run the
following commands from that directory.

```bash
./.venv/bin/python -m structural_lib floor-review review prepared.csv --profile prepared-csv -o review-csv.json
./.venv/bin/python -m structural_lib floor-review preview prepared.xlsx --profile prepared-xlsx
./.venv/bin/python -m structural_lib floor-review review prepared.xlsx --profile prepared-xlsx -o review-xlsx.json
```

On Windows:

```powershell
.\.venv\Scripts\python.exe -m structural_lib floor-review review prepared.csv --profile prepared-csv -o review-csv.json
.\.venv\Scripts\python.exe -m structural_lib floor-review preview prepared.xlsx --profile prepared-xlsx
.\.venv\Scripts\python.exe -m structural_lib floor-review review prepared.xlsx --profile prepared-xlsx -o review-xlsx.json
```

Each review should report accepted intake and two passing scoped beam checks.
The Excel preview should report two unevaluated members. Both reviews retain
their own file hashes and source rows and require qualified review. Use a new
output filename when repeating a review. See the
[floor-review guide](../guides/review-one-floor.md) for the supported worksheet
and ETABS export profiles.

## Google Colab quick install

```python
%pip install -q "structural-lib-is456[dxf]==0.32.1"
```

Then: `Runtime > Restart runtime` and rerun.

---

## 1) Create a clean workspace (recommended)

Create a project folder and run [Fast install](#fast-install-no-repo-clone)
there. For optional DXF output, install
`structural-lib-is456[dxf]==0.32.1` using the same interpreter.

<a id="2-canonical-beam-design-no-files"></a>

## 2) Canonical beam design

Workflow ID: `is456.beam.design/v1`. Supported case: rectangular IS 456 beam
with caller-supplied factored action magnitudes. The result may be engineering
`PASS` or `FAIL`; invalid intake raises `InputContractError` before a result is
created.

Save this example as `check.py` in the project folder.

```python
from structural_lib.design.is456 import beam

request = beam.input(
    member_id="B1",
    story="GF",
    case_id="ULS-1",
    span_mm=5000,
    b_mm=300,
    D_mm=550,
    d_mm=500,
    fck_nmm2=25,
    fy_nmm2=500,
    mu_knm=150,
    vu_kn=80,
    d_dash_mm=50,
    asv_mm2=100,
)
result = beam.design(request)
print("Engineering status:", result.engineering_status)
print("Ast required (mm²):", round(result.calculation.flexure.Ast_required))
```

```bash
./.venv/bin/python check.py
```

On Windows:

```powershell
.\.venv\Scripts\python.exe check.py
```

The example reports `PASS` and 770 mm² of required tension steel.

For explicit detailing and BBS composition, see the
[canonical beam recipe](../cookbook/python/beam.md).
For all advertised families, use the generated
[13-journey facade cookbook](../cookbook/python/family-facades.md).

### Short compatibility route: beam → detailing → BBS

The canonical facade above is the recommended starting point for new
integrations. For an existing script or a first evaluation, the retained
compatibility facade provides a shorter complete beam journey:

```python
from structural_lib import api

result = api.design_and_detail_beam_is456(
    units="IS456", beam_id="B1", story="GF",
    span_mm=5500, mu_knm=160, vu_kn=85, b_mm=300, D_mm=500,
    d_mm=444,  # 500 - 40 clear cover - 8 link - 16/2 tension bar
)
print(result.summary())
bbs = api.compute_bbs(result)
print(f"BBS weight: {bbs.summary.total_weight_kg:.1f} kg")
```

`design_and_detail_beam_is456()` uses `beam_id`; the lower-level
`design_beam_is456()` service uses `case_id`. Prefer unit-bearing names such as
`fck_nmm2` and `fy_nmm2`. This example fixes the physical basis at 40 mm clear
cover, 8 mm links and a single layer of 16 mm tension bars. The strength depth
must agree with the generated bar centroid. See the [compatibility policy](../reference/api-stability.md)
for retained aliases and supported entrypoints.

## 3) Use the library in a script (optional)

Create a file `example.py` with this content:

```python
from structural_lib.design.is456 import beam

request = beam.input(
    member_id="B1",
    story="GF",
    case_id="ULS-1",
    span_mm=5000,
    b_mm=300,
    D_mm=550,
    d_mm=500,
    fck_nmm2=25,
    fy_nmm2=500,
    mu_knm=150,
    vu_kn=80,
    d_dash_mm=50,
    asv_mm2=100,
    source_provenance="analysis-envelope:ULS-1",
)
result = beam.design(request)

print("Engineering status:", result.engineering_status)
print("Ast required (mm²):", round(result.calculation.flexure.Ast_required))
```

Run it:

```bash
python example.py
```

## 4) No CSV? Generate synthetic inputs (batch + full pipeline)
If you do not have ETABS or CSV inputs, clone the source repository and use its
synthetic generator. Repository examples are intentionally not bundled in the
installed wheel.

```bash
git clone --branch v0.32.1 --single-branch https://github.com/Pravin-surawase/structural_engineering_lib.git
cd structural_engineering_lib
python -m pip install "structural-lib-is456==0.32.1"
python -m structural_lib install-preflight
python Python/examples/full_pipeline_synthetic.py --count 500 --output-dir ./output/demo_500 --skip-dxf
```

Run from the repository root with the virtual environment active. The base
install produces `beams_synthetic_500.csv`, `results.json` and `schedule.csv`.

For DXF output, install the matching optional extra and use a separate output
directory.

```bash
python -m pip install "structural-lib-is456[dxf]==0.32.1"
python -m structural_lib install-preflight
python Python/examples/full_pipeline_synthetic.py --count 500 --output-dir ./output/demo_500_dxf
```

## 5) Use the CLI (CSV -> JSON -> BBS/DXF)

Use the virtual environment from [Fast install](#fast-install-no-repo-clone).
For the `python` commands below, activate the environment or use its interpreter
path from that section.

Save the [0.32.1 sample CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.32.1/Python/examples/sample_beam_design.csv) as `beams.csv` in
your project folder, or copy the complete input below.

```csv
BeamID,Story,b,D,tension_bar_diameter_mm,Span,Cover,fck,fy,Mu,Vu,Stirrup_Dia,Stirrup_Spacing
B1,Story1,300,500,16,4000,40,25,500,150,100,8,150
B2,Story1,300,450,16,3000,40,25,500,100,80,8,175
B3,Story2,350,600,20,5000,40,30,500,250,150,10,125
B4,Story2,300,500,20,4500,40,25,500,180,120,8,150
B5,Ground,400,700,20,6000,50,30,500,400,200,10,100
```

Depth is derived as `D - Cover - Stirrup_Dia - tension_bar_diameter_mm / 2`.
These starter sections fit the generated tension bars in one layer. If your
actual arrangement differs, supply its verified centroid depth and complete
physical reinforcement evidence; do not copy these example depths into another
member or bypass a depth/layout rejection.

The required first run uses only the base package:

```bash
# Design beams from CSV
python -m structural_lib design beams.csv -o results.json

# Generate bar bending schedule
python -m structural_lib bbs results.json -o schedule.csv

# Generate an inspectable HTML report
python -m structural_lib report results.json --format=html -o report.html
```

With the optional `[dxf]` extra installed:

```bash
# Generate DXF drawings (requires ezdxf)
python -m structural_lib dxf results.json -o drawings.dxf --title-block --title "Beam Sheet"
```

For optional serviceability checks, `design --deflection` adds Level A checking.
The `--crack-width-params` option requires a separate, caller-supplied parameter
JSON; it is not part of this first run. The separate job workflow requires a
job specification, such as [sample_job_is456.json](../../Python/examples/sample_job_is456.json),
and is documented in the [CLI reference](../cookbook/cli-reference.md).

- Required CSV input columns are shown above. Use `eff_d` instead of `tension_bar_diameter_mm` only when supplying a verified depth; do not supply both.
- The command blocks the whole file on malformed, missing, non-finite, unknown, duplicate, ambiguous, or mixed-validity records. It never uses `Ast_req`, `Asc_req`, or `Status` as design inputs.
- Outputs:
  - `results.json` — Design results with compliance status.
  - `schedule.csv` — Bar bending schedule per IS 2502.
  - DXF files (if `ezdxf` available).

## 6) Inspect the supported capability contract

```bash
python -m structural_lib capabilities
```

Use this machine-readable output to distinguish supported, bounded, and held
workflows before choosing an API.

## 7) Column Design (IS 456)

```python
from structural_lib.design.is456 import column

request = column.load(
    {
        "identity": {
            "case_id": "COL-1",
            "family_id": "column",
            "member_id": "C1",
            "source_reference": "analysis-envelope:ULS-1",
            "story": "GF",
        },
        "geometry": {
            "D_mm": 450.0,
            "b_mm": 300.0,
            "braced": True,
            "end_condition": "FIXED_FIXED",
            "minimum_eccentricity_length_mm": 3000.0,
            "unsupported_length_mm": 3000.0,
        },
        "actions": {
            "m1x_signed_knm": 120.0,
            "m1y_signed_knm": 0.0,
            "m2x_signed_knm": 120.0,
            "m2y_signed_knm": 0.0,
            "mux_knm": 120.0,
            "muy_knm": 0.0,
            "pu_kn": 800.0,
        },
        "materials": {"fck_nmm2": 25.0, "fy_nmm2": 415.0},
        "reinforcement": {
            "reinforcement_centroid_depth_mm": 50.0,
            "supplied_steel_area_mm2": 2400.0,
        },
    }
)
result = column.design(request)
print("Engineering status:", result.engineering_status)
```

For the supported-case boundary and rejected-input example, see the
[column supplied-steel recipe](../cookbook/python/column-supplied-steel-check.md).

## 8) Packaging notes (contributors only)
- Build a wheel: `cd Python && python3 -m build`.
- Version source of truth: `Python/pyproject.toml`.

## 9) Troubleshooting
- "Module not found": ensure the venv is activated and you installed `structural-lib-is456`.
- DXF generation missing: install `structural-lib-is456[dxf]==0.32.1`.
- Tests failing on path issues: run commands from the repo root.
## 10) Sample Files & Examples

These files live in the source repository, not the wheel. See the
[`Python/examples` guide on
GitHub](https://github.com/Pravin-surawase/structural_engineering_lib/blob/main/Python/examples/README.md)
for prerequisites, outputs, and the recommended order.

- `Python/examples/end_to_end_workflow.py` - installed-package design → detailing → BBS → report
- `Python/examples/simple_examples.py` - seven beam calculation demonstrations
- `Python/examples/full_pipeline_synthetic.py` - generates a strict CSV and runs design → BBS → optional DXF
- `Python/examples/sample_beam_design.csv` - strict five-beam CLI input
- `Python/examples/sample_building_beams.csv` - fixture for `complete_beam_design.py`, not strict CLI input

## 11) Further Reading
- [beginners-guide.md](beginners-guide.md) - Comprehensive tutorial (Python + Excel)
- [colab-workflow.md](colab-workflow.md) - Step-by-step Colab workflow (full pipeline + batch)
- [../reference/api.md](../reference/api.md) - Full API documentation
- [../reference/is456-formulas.md](../reference/is456-formulas.md) - IS 456 code reference
