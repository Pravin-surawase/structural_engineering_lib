---
owner: Main Agent
status: active
last_updated: 2026-11-29
doc_type: guide
complexity: beginner
tags: [onboarding, trials, floor, cli]
---

# Try StructLib for the first time

Allow about 15 minutes. Start with a new folder and Python 3.11 or newer.
Record the time when you start installing and when you see your first result.

## Run the beam example

Install the [verified public package](../getting-started/release-status.md).
Save the code from the [v0.32.0 beam-to-bar-bending-schedule example](https://github.com/Pravin-surawase/structural_engineering_lib/blob/v0.32.0/README.md#need-the-shortest-beam-to-bbs-path)
as `beam-example.py` and run it with the interpreter you used for the install.
The synthetic example prints a summary for `B1@GF` and a schedule weight of
`146.7 kg`. Save the output and say which calculations you think the example
demonstrated. The example is for software evaluation and qualified review.

## Try two floor inputs

Follow the [floor quickstart](../getting-started/python-quickstart.md#review-one-floor-from-pypi)
to preview and review the prepared workbook. Compare the two preview rows with
the two scoped beam check results. Record where you found each member's status.

Save the following synthetic invalid input as `prepared-blocked.csv`. Its
moment cell is empty.

```csv
beam_id,story,b_mm,D_mm,tension_bar_diameter_mm,span_mm,cover_mm,fck_nmm2,fy_nmm2,mu_knm,vu_kn,stirrup_diameter_mm,stirrup_spacing_mm
B-101,Level 01,300,500,20,6000,40,25,500,,120,8,150
```

```bash
python -m structural_lib floor-review review prepared-blocked.csv --profile prepared-csv -o review-blocked.json
```

Open `review-blocked.json` and record which field the command asks you to fix.
Each review uses a new output filename.

## Share your result

Report which example you tried, the time to your first result, and the first
step that was confusing or failed. Mention what output you would keep for a
review and include the relevant diagnostic and versions if available.
[Share first-use feedback](https://github.com/Pravin-surawase/structural_engineering_lib/issues/new?template=first_use.yml)

## Observe four independent trials

Start with three structural engineers and one automation developer. Share the
same instructions with each person and record their unaided outcome before
offering help. Ask anyone who finishes the beam example to try the floor inputs.

| Trial | OS and versions | First result and time | First blocker | Checks the participant could explain | Second input and preferred output |
| --- | --- | --- | --- | --- | --- |
| 1 | | | | | |
| 2 | | | | | |
| 3 | | | | | |
| 4 | | | | | |

Look for two unaided first runs and one repeat with a second input. Use the
floor feedback to choose what belongs in a readable review summary. For a
separate office pilot, compare a permitted anonymized ETABS export with that
office's same-revision Excel review. Record preparation and review time, the
source rows selected, and how each discrepancy was resolved.
