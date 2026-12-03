---
owner: Main Agent
status: active
last_updated: 2026-11-29
doc_type: guide
complexity: beginner
tags: [worked-example, beam, dxf, review]
---

# Review the worked beam

This synthetic IS 456 example follows one supplied reinforcement cage from
calculation through the drawing and bar bending schedule. This example is for
review only and has no professional approval.

[Download the StructLib 0.32.0 review bundle](assets/worked-beam-v0320-review.zip).

Extract the ZIP and open the calculation report in a browser. The report
links to the drawing, schedule and retained calculation data. The drawing
marks the 5,000 mm bearing-centre span separately from the 5,400 mm overall
length and dimensions the 300 × 500 mm section. The section view is enlarged
and its dimension text reports the actual size. Use **Auto Zoom** in LibreCAD
to fit the full drawing in the window.

| File | What to inspect |
| --- | --- |
| `report.html` | Input basis, 19 required checks, and the grouped schedule |
| `drawing-preview.pdf` | Review drawing viewable without a CAD editor |
| `physical-beam.dxf` | Dimensioned view, bar callouts and all 39 physical bar paths |
| `bbs.csv` | One row per physical bar with mark, cut length and bound result IDs |
| `calculation.json` | Inputs, operation results, source identities and review status |
| `SHA256SUMS` | Checksums for the selected bundle contents |

## Reproduce the exact case

Use Python 3.11 or newer and a new virtual environment. Run from the extracted
bundle folder. On macOS or Linux, create and activate the environment with
`python3 -m venv .venv` and `source .venv/bin/activate`. On Windows PowerShell,
use `py -3 -m venv .venv` and `.\.venv\Scripts\Activate.ps1`.

```bash
python -m pip install "structural-lib-is456[dxf]==0.32.0"
python -m structural_lib install-preflight
python -I complete_member_workflow.py --case single-layer --dxf --output-dir replay
python -I worked_beam_review.py replay --output-dir review
```

Preflight should report 0.32.0 and installed DXF support. The single-layer
case reports software PASS, 19 required checks marked qualified, 39 physical
bars and 56.952 kg scheduled steel. Open `review/report.html` to inspect the
reproduced files. Use fresh output directories when repeating the run.

To start with a Python calculation that shows the scoped PASS, FAIL and HOLD
outcomes for supplied reinforcement and actions, run the
[two-span beam check on 0.32.1](../cookbook/python/continuous-beam-check.md).

The calculation driver comes from the [v0.32.0 source tag](https://github.com/Pravin-surawase/structural_engineering_lib/blob/v0.32.0/Python/examples/complete_member_workflow.py).
The review script adds presentation to the exported DXF and HTML and copies
the calculation JSON and CSV unchanged. The download includes a PDF
preview rendered from the review drawing. Each DXF replay writes fresh CAD
timestamps and file IDs.

The software package records its machine export state in the calculation data. Use the
[feature scope and release evidence](../getting-started/release-status.md)
when choosing a case to try. [Share first-use feedback](https://github.com/Pravin-surawase/structural_engineering_lib/issues/new?template=first_use.yml)
