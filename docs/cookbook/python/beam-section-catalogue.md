---
owner: Main Agent
status: active
last_updated: 2026-12-25
doc_type: guide
complexity: advanced
tags: [beam, reinforcement, catalogue, is456]
---

# Select bottom bars from a finite beam section catalogue

Use `beam.load_section_catalogue` and `beam.select_section_catalogue` for a
solid rectangular section with two bottom bar layers at fixed depths.
The request carries the same signed actions and fixed top bars for every
candidate. Each layer option supplies an ID, diameter and explicit
bar centres.

Copy the [example script](../../../Python/examples/beam_section_catalogue.py)
and [frozen case](../../verification/library-029-flow02-beam-catalogue.json)
into a working folder with this reference's matching source build or wheel.

```bash
python beam_section_catalogue.py --reference library-029-flow02-beam-catalogue.json \
  --output-dir checked-catalogue
```

`--reference` reads the `request` from the frozen wrapper. Its default is
the fixture in the source checkout. Use `--input` for a standalone request
JSON file. Omitting `--output-dir` prints JSON. A fresh output directory adds
`result.json` and `report.html`. The script returns exit 2 for a contract error.
Inspect the result status for completed `PASS`, `FAIL` and `HOLD` outcomes.

## Python calls and request fields

| Function | Argument and result |
| --- | --- |
| `beam.load_section_catalogue(value)` | Accepts a mapping, JSON text or UTF-8 bytes, or a validated `BeamSectionCatalogueInputV1`. Raises `InputContractError` for invalid input. |
| `beam.select_section_catalogue(request)` | Accepts the validated request. Returns a versioned result with checked candidates, eligible order and the selected section when one can be reported. |
| `beam.render_section_catalogue_html(result)` | Accepts the catalogue result and returns HTML. A different result type or workflow raises `TypeError`. |

| Request field | Required inputs and defaults |
| --- | --- |
| `schema_version` | Defaults to `is456-beam-section-catalogue-input/v1`. |
| `identity` | Give `family_id` and `case_id`. Give `member_id` matching the section member. `story` and `source_reference` default to null. |
| `member` | Supply the full signed rectangular section request, including its physical bars and declared action rows. Its two bottom layers set the candidate layer depths. Top reinforcement and the section data remain fixed throughout enumeration. See the [signed section guide](beam-section-closure.md). |
| `layers` | Exactly two entries with `layer` equal to 1 and 2. Each takes 1–12 `options`, each with a unique slash-free `option_id`, `diameter_mm` (8–40), and `x_from_left_mm` with 2–12 increasing positive centres within the width. The largest combination and fixed top bars may total at most 40 bars. |
| `evaluation_limit` | Required integer from 1 to 144. A smaller budget limits the number of checked combinations. |
| `analysis_basis` | Required. Use `fixed_supplied_actions` for caller-supplied actions independent of the bar choice or `reinforcement_dependent_stiffness` when selection requires rerunning analysis. |

The example replays all 81 combinations of 2, 3 or 4 bars and diameters
16, 20 or 25 mm per bottom layer. The 43 feasible candidates are
ordered by increasing bottom steel area, then bar count and option ID.
The three-bar row has a centre bar at 150 mm. The four-bar row has
interior axes at 118.33 and 181.67 mm. These rows fail the vertical
alignment check in either order. A calculated moment resistance alone
cannot qualify those layouts. Older builds admitted ten of them.
The selected layout has 2Ø20 in the outer bottom layer and 2Ø16 in the
inner bottom layer. The [independent replay](../../verification/check_library_029_flow02_reference.py)
checks both signed flexural branches and shear. The original BEAM04
hogging overload has its own fixture. This example uses −95 kN·m
hogging to exercise the fixed top cage across the catalogue.

The result retains every candidate’s status, governing supplied row,
capacity, steel provision and issues. The selected section retains its
actual bars and a new content-derived reinforcement revision. Read
`calculation.selected_id` and `calculation.selected` from a PASS result.
The HTML report uses the same input hash, terminal state and freshness as the
JSON. The following example compares the complete candidate with a budget
limited to four checks.

```python
import json
from pathlib import Path

from structural_lib.design.is456 import beam

reference = json.loads(
    Path("library-029-flow02-beam-catalogue.json").read_text(encoding="utf-8")
)
payload = reference["request"]
result = beam.select_section_catalogue(beam.load_section_catalogue(payload))
assert result.engineering_status.value == "PASS"
assert result.calculation["evaluated_count"] == 81
assert result.calculation["selected_id"] == "2x20/2x16"

limited = beam.load_section_catalogue({**payload, "evaluation_limit": 4})
held = beam.select_section_catalogue(limited)
assert held.engineering_status.value == "HOLD"
assert held.calculation["selected_id"] is None
assert "INCOMPLETE_BUDGET" in beam.render_section_catalogue_html(held)
```

An exhausted budget or stale analysis produces HOLD. A complete catalogue
with no feasible candidate gives FAIL. Set the analysis basis to
`reinforcement_dependent_stiffness` when changing the bars requires a
fresh analysis. Selection then remains HOLD pending that evidence.
The selection covers one section and the declared action rows.
Member-wide detailing and fabrication outputs require their own checks.
