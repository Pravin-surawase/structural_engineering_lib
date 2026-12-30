---
owner: Main Agent
status: active
last_updated: 2026-12-30
doc_type: guide
complexity: advanced
tags: [beam, flexure, shear, multilayer, is456]
---

# Check a signed beam section

Use `beam.load_section` and `beam.check_section` with concurrent action rows
at one physical section. Supply the actual longitudinal bar coordinates,
face and layer, the web dimensions and the vertical links. For a monolithic
flange, supply both overhangs, the flange thickness and the zero-moment
distance used for the effective-width check.

### Current source after 0.34.0

The [supplied beam example](../../../Python/examples/supplied_beam_workflow.py)
keeps the link centreline radius in the saved section. Supply
`link_centreline_radius_mm` to check the inside bend against every bar.
The clear radius is the centreline radius less half the link diameter.
Use that same centreline radius in `StraightBeam.measure`. If a different
radius is needed, rebuild and recheck the section. Older inputs without
this field retain the rectangular envelope. Check `link_conflicts` when
adding loops to a legacy takeoff. A measured trial can still fail strength.

The link pitch must be at least the link diameter. When web depth exceeds
750 mm this top and bottom inventory cannot verify side steel, so a
passing calculation still has an open check. Modified results require a
fresh check before export. See [F11](../../planning/engineering-verification.md#f11-supplied-beam-results).

## Run the worked example

Copy the [script](../../../Python/examples/signed_beam_section_check.py)
and [reference](../../verification/library-029-beam03-beam04-sections.json)
into a working directory. Install the StructLib 0.35.0 wheel built from the
same source revision as this guide in a clean environment. The fixture name
records the original qualification. Confirm the package and its location
with `python -m structural_lib install-preflight`.

```bash
python signed_beam_section_check.py --reference library-029-beam03-beam04-sections.json \
  --case l --output-dir l-section
python signed_beam_section_check.py --reference library-029-beam03-beam04-sections.json \
  --case multilayer --output-dir layered-section
python signed_beam_section_check.py --reference library-029-beam03-beam04-sections.json \
  --case stale --output-dir section-hold
```

The example script reads the selected case from `--reference`, which defaults
to the repository fixture. The default `--case` is `l`. Use `--input` for an
independent request file. A fresh `--output-dir` adds `result.json` and
`report.html` to the JSON printed on stdout. Invalid requests exit 2.
Evaluated results, including engineering FAIL and HOLD, exit 0 and carry
their disposition in the result.

## Request fields shared by station checks

The signed section, continuous beam and cantilever use mm for geometry, kN
for shear, kN·m for bending and torsion, and N/mm² for material strengths.

| Field | Contract |
| --- | --- |
| `schema_version` | The section defaults to `is456-beam-section-check/v1`. The continuous and cantilever guides give their own defaults. |
| Identity and evidence | `member_id`, `analysis_revision`, `current_analysis_revision`, `reinforcement_revision` and `source_reference` are required. A mismatch of analysis revisions returns stale evidence and retains the rows. |
| Section and materials | `width_mm` 150–1500, `depth_mm` 200–2000, `fck_nmm2` 20–40, and `fy_nmm2` 415 or 500. All are required. Supply the web width when using a flange. |
| Cover and links | `clear_cover_mm` 20–75, positive `aggregate_size_mm` up to 40, `link_diameter_mm` 6–16, positive `link_spacing_mm` up to 600, and `link_fy_nmm2` 250, 415 or 500. The component checks apply the actual design spacing limit and use two vertical legs. |
| `bars` | 4–40 bars with at least two per face and unique `bar_id`. Give each bar's `face` (`top` or `bottom`), `diameter_mm` 8–40, `x_from_left_mm` and `y_from_top_mm`. In the signed section, `layer` defaults to 1. Use layer numbers 1–4 in sequence from the outside inward on each face. |
| `stations` | Up to 300 entries, each with a unique `station_id`, `x_mm` from 0 to 30,000 and a `side` of `LEFT`, `RIGHT` or `CONTINUOUS`. Use one `CONTINUOUS` station for the section check. |
| `combinations` | 1–100 entries with a unique `combination_id`, a `kind` of `ULS`, `SLS` or `SUSTAINED_SLS`, and 1–300 distinct `required_station_ids`. |
| `actions` | Up to 10,000 actual rows with distinct `row_id` and `combination_id`/`station_id` pairs. Give signed `mu_knm` and `vu_kn` from the same row. On the simple V1 section, omitted `tu_knm` assumes zero for the scoped M/V check. Explicit null is invalid. Nonzero torsion leaves interaction on HOLD. A known bending or shear failure survives. |
| `flange` | Optional for the signed section. Omit it or pass null for a rectangle. A flange needs `kind` (`t_beam` or `l_beam`), `thickness_mm` below the full depth, `left_overhang_mm`, `right_overhang_mm`, positive `zero_moment_distance_mm`, and `monolithic=True`. Use two positive overhangs for T and one positive overhang for L. |
| `straight_bars` | Omit or pass null for a signed section. The continuous and cantilever workflows use this field for member anchorage. |

## Preserving torque evidence

In source after 0.35.0, inspect `action.supplied_torsion_knm` on the typed
request. It returns `None` for omission, even though the compatibility
value `action.tu_knm` is zero. The result row records `torsion_basis` as
`assumed_zero` or `supplied`. Use the validated request's ordinary JSON
for replay. Dropping defaults can lose a supplied zero. Layered requests
that require torque still need an explicit value.

Earlier exports may already contain a defaulted zero. Confirm it against
the source analysis before claiming a complete action set. A successful
M/V check alone cannot establish torsional adequacy.

## Python calls and results

| Function | Argument and return |
| --- | --- |
| `beam.load_section(value)` | Accepts a mapping, JSON text, UTF-8 bytes, or a `BeamSectionCheckRequestV1`. Returns the validated request, or raises `InputContractError` with issue codes and paths. |
| `beam.check_section(request)` | Takes a validated request and returns `BeamSectionCheckResultV1` with the signed rows, physical bars, resistance by face and governing row IDs. A different request type raises `TypeError`. |
| `beam.render_section_html(result)` | Takes that result and returns HTML with the exact input identity, statuses and revisions. A different result type raises `TypeError`. |

## Read the checked faces and layers

The T and L specimens have a 300 mm web and a 550 mm depth. For sagging the
effective flange widths are 1000 mm and 600 mm, respectively. The independent
sagging resistances are 217.134 and 211.863 kN·m. At −150 kN·m, each
specimen has top tension and bottom web compression. The hogging resistance
is 69.228 kN·m, and the hogging row fails. Web shear uses 300 mm in both
directions. The reflected L fixture keeps its distinct flange side and
reproduces the same strengths. T identity with one overhang fails intake.

The 300 × 600 mm M30 multilayer specimen has two bottom 3Ø25 layers at 520 mm
and 450 mm from the top, giving a tension centroid at 485 mm in sagging. The
equilibrium neutral axis is 283.488 mm, beyond the 237.167 mm limiting depth.
The sagging row fails strain. The equilibrium moment exceeds 200 kN·m
but cannot serve as resistance. In source after 0.35.0 this row has
`flexure_pass=False`, an issue in `flexure_issues` and no flexure ratio.
Keep failed rows when selecting the governing combination.
Reducing the bottom bars to Ø20 brings the neutral axis to 178.303 mm and
passes the sagging row. The reversed −200 kN·m row still fails. The
[independent section replay](../../verification/check_library_029_beam_sections_reference.py)
calculates each bar’s strain and net force as well as the concrete resultant.

## Use the Python API

```python
import json
from pathlib import Path

from structural_lib.design.is456 import beam

fixture = json.loads(Path("library-029-beam03-beam04-sections.json").read_text())
request = beam.load_section(fixture["cases"]["l"]["request"])
result = beam.check_section(request)
assert result.effective_flange_width_mm == 600
assert {row.action.row_id: row.section_status for row in result.rows} == {
    "HOG:SECTION": "FAIL",
    "SAG:SECTION": "PASS",
}
report = beam.render_section_html(result)
assert "Overall <strong>FAIL</strong>" in report
assert result.result_envelope.result_identity.input_hash in report
Path("B04-checked-section.html").write_text(report, encoding="utf-8")

stale_request = beam.load_section(fixture["cases"]["stale"]["request"])
stale = beam.check_section(stale_request)
assert stale.result_envelope.overall_status.value == "STALE"
assert stale.result_envelope.calculation_status.value == "NOT_EVALUATED"
assert "Overall <strong>STALE</strong>" in beam.render_section_html(stale)
```

Measure x from the left web edge and y from the section top. Use mm, kN and
kN·m. Number layers outward to inward on each face. The profile covers
web-local bars and monolithic T or L flanges. The report carries section
resistance and checked bar IDs. Member-wide continuity, fabrication schedules,
torsion and serviceability require separate checks.
