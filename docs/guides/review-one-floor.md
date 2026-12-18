---
owner: Main Agent
status: active
last_updated: 2026-12-18
doc_type: guide
complexity: intermediate
tags: [local, floor, etabs, review]
---

# Review one floor locally

Use the local `floor-review` command to create a portable JSON package for one
story's geometry, signed actions, source provenance, scoped calculation results,
and exceptions. Every package carries `QUALIFIED_REVIEW_REQUIRED` and `UNREVIEWED` even when
the scoped calculation passes.

Start with the [PyPI quickstart and tagged samples](../getting-started/python-quickstart.md#review-one-floor-from-pypi).
The installed command runs from a project folder. The local demo and the
repository-relative commands below use a source checkout.

```bash
./scripts/python_runtime.sh -m structural_lib floor-review \
  {preview,review} <file> --profile <profile> [--share-summary] [-o <new.json>]
```

`preview` reports the accepted local intake without calculation. `review` runs
only the calculation scope admitted by its profile. With `-o`, the command
creates a new JSON file exclusively; without it, it writes JSON to standard
output. A non-accepted intake exits nonzero.

## Read the result states separately

`intake_status: ACCEPTED` and exit code 0 mean the input passed the named
profile's intake checks. Read `engineering_statuses` for the outcomes of the
checks that actually ran and to count unevaluated members. The command emits
`review_status: QUALIFIED_REVIEW_REQUIRED` and
`engineering_approval: UNREVIEWED`. Qualified approval is a separate step.

For example, this synthetic paired export is accepted and produces one
passing beam check, one failing beam check and one unevaluated column:

```bash
./scripts/python_runtime.sh -m structural_lib floor-review review \
  Python/examples/floor_review/etabs-paired/packet.json \
  --profile etabs-paired --share-summary
```

```json
{
  "schema_version": "floor-review-share-summary/v1",
  "mode": "review",
  "intake_status": "ACCEPTED",
  "engineering_statuses": {"FAIL": 1, "NOT_EVALUATED": 1, "PASS": 1},
  "review_status": "QUALIFIED_REVIEW_REQUIRED",
  "engineering_approval": "UNREVIEWED"
}
```

The `etabs-snapshot` profile is preview-only. Its admitted members stay
`NOT_EVALUATED` even when the command uses `review`.

## Keep full packets private

A full packet can contain project and member identifiers, source paths and
table contents, values, and diagnostics. Keep it with the local audit files in
a private folder. The CLI creates output files with owner-only permissions
on POSIX. On Windows and for browser downloads, choose a private destination
folder with access restricted to the operator. Full JSON sent to standard
output follows the permissions of any shell redirection.

In the published 0.33.0 CLI, use `--share-summary` to write the intake
status, mode, aggregate engineering-status counts, and review and approval
states. A blocked intake remains `BLOCKED` and a preview retains
`NOT_EVALUATED`. The default export writes the private full packet.

```bash
./scripts/python_runtime.sh -m structural_lib floor-review review \
  Python/examples/floor_review/prepared.csv --profile prepared-csv \
  --share-summary -o /tmp/floor-review-share-summary.json
```

## Open the local demo

From the source checkout, start the demo in your browser:

```bash
./scripts/python_runtime.sh Python/examples/floor_review/demo.py --open
```

On Windows, use the Python environment with the local StructLib candidate installed:

```powershell
& 'C:\path\to\venv\Scripts\python.exe' -E Python/examples/floor_review/demo.py --open
```

Use **Open synthetic sample** to see a scoped two-beam check. Add a prepared
CSV, Excel or JSON file for a supported check. A raw table preview can show
headers, units and signed rows. The synthetic paired ETABS fixture shows
source-row reconciliation and scoped checks. Use an authorized real export
with its revision-bound manifest for a separate validation run. Excel inputs
require the `xlsx` extra in the demo environment.

Select an EDB to see the Windows export steps. The original stays closed
and ETABS opens only the authorized, already-analyzed copy. The browser
uses the EDB filename for those instructions. Use the exported tables as the
demo input. The browser and processing stay on the computer running the
demo. Choose **Download shareable summary** for status counts. Use
**Download full packet (private)** for the complete local review.
The summary counts passed, failed, held, and not evaluated members. A held
member entered the review but could not be cleared with the available
evidence. A member shown as not evaluated has no engineering outcome from
the selected check.

## Start with a prepared beam file

The prepared profile is for an engineer-supplied, single-story list of already
selected factored `mu_knm` and `vu_kn` actions. It does not claim an ETABS case,
combination, station, or analysis result. Download the [CSV template](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/examples/floor_review/prepared.csv),
[Excel template](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/examples/floor_review/prepared.xlsx), or
[JSON template](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/examples/floor_review/prepared.json)
from the `v0.33.0` release.

```bash
./scripts/python_runtime.sh -m structural_lib floor-review preview \
  Python/examples/floor_review/prepared.csv --profile prepared-csv
./scripts/python_runtime.sh -m structural_lib floor-review review \
  Python/examples/floor_review/prepared.json --profile prepared-json \
  -o /tmp/prepared-floor-review.json
./scripts/python_runtime.sh -m structural_lib floor-review preview \
  Python/examples/floor_review/prepared.xlsx --profile prepared-xlsx
```

The `.xlsx` template requires a worksheet named `Beams`, literal values only,
and exactly this header row in this order:

```text
beam_id, story, b_mm, D_mm, tension_bar_diameter_mm, span_mm, cover_mm,
fck_nmm2, fy_nmm2, mu_knm, vu_kn, stirrup_diameter_mm, stirrup_spacing_mm
```

The prepared CSV uses the Generic adapter. The JSON template uses
`cli-beam-design-input/v1` with a `beams` array. Empty, multiple
story, missing-unit/value, formula, error-cell, extra-column, or incompatible
office-sheet inputs are blocked with a source location. Map an office-specific
sheet explicitly to this template before importing; do not rename or guess its
columns. `.xlsx` needs the optional local `[xlsx]` dependency.

Prepared `review` sizes rectangular sections using signed factored actions
and evaluates the proposed two-leg link pitch. The result records the supplied
pitch, the exact calculated limit and the practical pitch selected from the
design grid. The supplied pitch is checked against the calculated limit.
The displayed source actions
retain their signs. The sizing input uses action magnitudes and selects top
tension for negative moment and bottom tension for positive moment. The
profile uses the same longitudinal centroid distance from each face, derived
as `D - d`, and the supplied steel grade as the sizing material basis.
Use this profile when those settings describe the intended design. An
existing cage requires the actual section inputs in the paired review.

## ETABS export profiles

ETABS remains the licensed Windows analysis environment. The local package
never parses an `.edb`, unlocks a model, changes result selection, runs
analysis/design, or writes back. Capture the EDB name/hash and exact ETABS
release on Windows, then export the selected data and transfer only the
manifest packet and its listed artifacts.

1. On Windows, confirm the saved model, analysis revision, units, and exact
   case and combination selection. Record a capture ID and the
   section/stiffness/connectivity revision before exporting.
2. Export the required tables from the same run through ETABS **Display →
   Show Tables**. Keep the native title, header, units, all components, and
   original signs for the paired profile. Export E2K from ETABS for the
   snapshot profile.
3. Copy the matching example manifest and substitute the recorded facts.
   Record the model identity and inspect each artifact's SHA-256 before
   transfer. In PowerShell, use `Get-FileHash -Algorithm SHA256 <path>`.
   Keep each artifact next to or under the manifest directory. The CLI
   verifies the supplied artifact hashes against local bytes and checks the
   declared capture identities. The operator supplies the evidence linking
   those exported files to the saved model and analysis.
4. Run `preview` and inspect the row dispositions before running `review`.
   Preserve the complete packet and review JSON for audit.

### Strict exported snapshot

Use `etabs-snapshot` for the established export-first packet: an E2K identity
artifact, `Connectivity - Frame` CSV, `Element Forces - Frames` CSV, declared
units, local-axis mapping, selected result identity, source hashes, and exact
non-beam exclusion approvals. It requires `UniqueName` and exhaustively
disposes every source row; any blocked or ambiguous row blocks the packet.

```bash
./scripts/python_runtime.sh -m structural_lib floor-review preview \
  Python/tests/fixtures/etabs/p5_trial_export/floor-packet.json \
  --profile etabs-snapshot
```

The [snapshot manifest](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/tests/fixtures/etabs/p5_trial_export/floor-packet.json)
uses the distinct two-component envelope basis. It is
preview only: no section review is performed from this snapshot.

Save the manifest, [frame connectivity CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/tests/fixtures/etabs/p5_trial_export/connectivity-frame.csv),
[frame forces CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/tests/fixtures/etabs/p5_trial_export/element-forces-frames.csv),
and [E2K model](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/tests/fixtures/etabs/p5_trial_export/trial-hall-model.e2k)
in the same folder with their original filenames.

See [ETABS Exported Snapshot V1](etabs-exported-snapshot-v1.md) for its full
export contract and row-accounting boundary.

### Paired native beam and column actions

Use `etabs-paired` for the narrower native ETABS 22.7.0 Element Forces profile.
The [paired manifest](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/examples/floor_review/etabs-paired/packet.json)
binds separate beam and column tables to one model hash, analysis
revision, section/stiffness/connectivity revision, capture ID, I/J orientation,
right-handed local axes, member/object/element binding, declared stations, and
exact combinations.

Save the manifest, [beam forces CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/examples/floor_review/etabs-paired/beam-forces.csv),
and [column forces CSV](https://raw.githubusercontent.com/Pravin-surawase/structural_engineering_lib/v0.33.0/Python/examples/floor_review/etabs-paired/column-forces.csv)
in the same folder with their original filenames.

```bash
./scripts/python_runtime.sh -m structural_lib floor-review preview \
  Python/examples/floor_review/etabs-paired/packet.json --profile etabs-paired
./scripts/python_runtime.sh -m structural_lib floor-review review \
  Python/examples/floor_review/etabs-paired/packet.json --profile etabs-paired \
  -o /tmp/etabs-paired-floor-review.json
```

Native preview preserves all six signed ETABS components (`P`, `V2`, `V3`, `T`,
`M2`, `M3`) at their source combination and station. It includes columns and
service combinations as intake evidence only. The scoped beam review admits
only horizontal beams with local 2 up, ultimate static Linear Add rows, and
zero `P`, `V3`, `T`, and `M2`; it evaluates signed `M3` and `V2` against the
declared rectangular section, actual bar layers, and two-leg links tied to the
same analysis revision. Declare physical sections in the object I→J station
basis and use that same declared reinforcement at each requested station of
the member. Only the listed sections and combinations are checked. Service
and column rows remain visible for review. A station or action outside the
admitted member check is held or unevaluated.

The local demo shows the signed M3 and V2, load combination, station and source
row together for the governing beam record. The status cell explains why a
member was held or left unevaluated. The downloaded JSON preserves the
reason code, full result, and review status.

The sign and local-axis meaning must be reviewed against the ETABS model and
the [CSI ETABS Analysis Reference Manual](https://docs.csiamerica.com/manuals/etabs/Analysis%20Reference.pdf).
The paired API details and its frozen synthetic replay are in
[Reconcile paired ETABS beam and column actions](../cookbook/python/etabs-paired-forces.md).

### ETABS Excel table export

A bounded `.xlsx` table projection is allowed only when the packet names the
exact worksheet. It reads literal cells, rejects formula and error cells, and
projects the worksheet to the same UTF-8 CSV contract while recording both the
original workbook hash and projected CSV hash. Set the artifact's `file` to
the workbook, `worksheet` to the exact sheet, and `sha256` to the workbook's
digest. Keep identifiers with leading zeroes as text. Numeric cells use their
stored values. The projection preserves interior blank lines and the downstream
table contract determines whether those lines are admissible.

The wheel and sdist qualification profiles replay the named beam and column
worksheets from the synthetic paired fixture. They compare each projection
with its frozen CSV and require formula, error and multiline cells and a
missing worksheet to block evaluation.

## Python and CLI options

| Entry point | Arguments and defaults |
| --- | --- |
| `floor-review {preview,review} input --profile PROFILE` | Both positionals and the profile are required. Profiles are `prepared-csv`, `prepared-xlsx`, `prepared-json`, `etabs-snapshot` and `etabs-paired`. `--share-summary` defaults to off. `-o` or `--output` creates a new file. Omit it to write to stdout. |
| `floor_review.review_floor_v1(path, *, profile, evaluate=False)` | A path and one profile are required. Set `evaluate=True` for a review. |
| `floor_review.summarize_floor_review_v1(package)` | Pass the full package returned by the same review. The summary returns the mode, intake state, engineering status counts and review disposition. |
| `floor_etabs.load_etabs_floor_v1(path, *, profile)` | A JSON manifest path and either `etabs-snapshot` or `etabs-paired`. Returns the captured-file intake and its evidence. |
| `floor_etabs_excel.project_etabs_worksheet_v1(path, *, worksheet)` | An XLSX path and explicit worksheet name. Returns the UTF-8 CSV bytes of the selected literal sheet. |

Use the modules under `structural_lib.services`. To replay the published
paired fixture, save its manifest and two tables together, then run this code
from their directory.

```python
from structural_lib.services.floor_review import (
    review_floor_v1,
    summarize_floor_review_v1,
)

preview = review_floor_v1("packet.json", profile="etabs-paired")
assert preview["intake_status"] == "ACCEPTED"
assert preview["summary"]["engineering_statuses"] == {"NOT_EVALUATED": 3}

review = review_floor_v1("packet.json", profile="etabs-paired", evaluate=True)
assert review["summary"]["engineering_statuses"] == {
    "PASS": 1, "FAIL": 1, "NOT_EVALUATED": 1,
}
summary = summarize_floor_review_v1(review)
assert summary["engineering_statuses"] == review["summary"]["engineering_statuses"]
```

[All ETABS manifest fields and defaults](../reference/etabs-floor-fields.md)

## Check a supplied column separately

**Development source only.** The published 0.33.0 package still stops at
column intake. The example below uses the [paired fixture and trial design](https://github.com/Pravin-surawase/structural_engineering_lib/tree/main/Python/examples/floor_review/etabs-paired)
from the development checkout. Run it from the repository root.

```python
from pathlib import Path
from structural_lib.services.floor_column import review_paired_column_v1

folder = Path("Python/examples/floor_review/etabs-paired")
review = review_paired_column_v1(
    folder / "packet.json",
    member_id="L2/C1",
    current_basis={
        "model_id": "SYNTHETIC-L2-GRAVITY",
        "model_sha256": "a" * 64,
        "analysis_revision": "L2-RUN-014",
        "section_stiffness_connectivity_revision": "L2-MODEL-010",
    },
    design_path=folder / "c1-trial.json",
)
column = review["column"]
assert column["binding_status"] == "BOUND"
assert column["max_strength_ratio"]["load_case_id"] == "ULS-G2"
assert column["member_status"] == "HOLD"
assert review["floor"]["summary"]["engineering_statuses"] == {
    "PASS": 1, "FAIL": 1, "NOT_EVALUATED": 1,
}
```

Obtain the intended story/member and current basis from the current model
record independently. Copying them from an old export defeats the freshness
check. The four example values above are synthetic. The library cannot
inspect a live model or authenticate a design author.

1. Preview the paired packet. Confirm the story, object, analysis element,
   axes, capture and every required combination and station against the design.
2. Use the `paired-column-design/v1` example to supply one uniform braced
   rectangular section. Declare the design revision, source, scope, steel,
   ties and any service inputs. The trial belongs only to the example.
3. Pin the manifest SHA-256 and basis in `binding`. For **every** selected
   `signed_actions` row record its `row_id`, `load_case_id`, `object_station_mm`
   and `design_use`. Review these again after a change. Never refresh the
   identifiers automatically just to clear a mismatch. Each row ID covers
   the source line, both stations and all six simultaneous signed components.
   The design cannot supply forces.
4. Read `binding_status` before using any results. A mismatch returns
   `BLOCKED` with issues and no column results. Each bound row preserves its
   source alongside its calculation, or a HOLD with the source line in
   `column["issues"]`. The result identity includes the design file hash.
   Keep the full package with the design and signed source for review.

This profile requires a full-height vertical column with local +1 up (+Z),
+2 right (+X) and +3 at the top of the section (+Y). With the
[CSI frame signs](https://docs.csiamerica.com/help-files/csibridge/Output_Conventions/Frame_Element_Internal_Forces_Output_Conventions.htm),
compression in kN is `-P_N / 1000`. Moments in kN·m are `M2_Nmm / 1e6` and
`-M3_Nmm / 1e6`. The existing short-column check applies IS 456:2000
Cl. 25.4 and 39.6 to each ultimate row. The elastic service check uses
the same bars and supplied moduli. Its equilibrium result gives no
independent service acceptance.

The two C1 ratios are 0.297932 and 0.320590. The second case governs at
450 kN even though the first has 500 kN. `max_strength_ratio` covers only
available ratios. Check the individual results and `checks_status` for
failures and unresolved checks. A known failure controls the supplied
member status. Otherwise it stays on HOLD because shear, torsion, other
stations and member-wide detailing remain outside this check. The original
floor still reports B2 FAIL and C1 `COLUMN_INTAKE_ONLY`.

## Support and qualification matrix

| Source/profile | Local behavior | Evidence status | Disposition |
|---|---|---|---|
| Prepared CSV/JSON | Preview and rectangular beam sizing review | Implemented local fixture | Supported prepared inputs only |
| Prepared XLSX `Beams` template | Literal worksheet intake | Implemented local fixture; optional dependency | Supported only with exact sheet/header contract |
| ETABS snapshot CSV/E2K packet | Traceable preview and canonical beam requests | Synthetic P5 fixture | Preview only for the provided envelope basis |
| ETABS paired native tables | Signed six-component intake; restricted ULS M3/V2 beam section review | Synthetic fixture replay on the installed [0.33.0 wheel and source archive](../getting-started/releases.md#v0330-published-and-verified) | Synthetic fixture qualified. Authorized real-export verification remains open. |
| ETABS table `.xlsx` projection | Explicit worksheet to CSV boundary | Synthetic equivalence and refusal checks in wheel and sdist qualification | Requires manifest hash and worksheet declaration |
| ETABS `.edb` | Retained in ETABS only | Historical W2C installed 23.3.1 read-only evidence | Not a local parser; current runtime/model verification required |
| Legacy CSV adapters | Existing compatibility import | Maintained separately | No snapshot identity or complete row-accounting claim |

The [historical Windows W2C receipt](../verification/etabs-excel-beam-w2c-installed-acceptance-transactional-evidence.json)
is limited to its exact ETABS 23.3.1 copied
model and approved read-only scope. It does not qualify the new 22.7.0 paired
fixture profile. Conversely, the paired fixture does not establish an installed
ETABS bridge or a real-export result.

## Review package and limitations

Every package declares its profile, mode, review boundary, source artifact
identity, member geometry, station/combination rows where admitted, evaluation
state, and exception summary. Preserve that JSON with the exact input revision
for reviewer traceability. `NOT_EVALUATED` means no engineering calculation was
made; `HOLD` means a known scope or evidence condition prevents the requested
calculation; `FAIL` and `PASS` are only emitted inside the stated calculation
scope.

BBS and 3D reinforcement remain held pending verified identity between the
checked physical bar paths and the schedule at the same input revision.
Workbench and FastAPI compatibility importers still use the shared CSV
intake. The local workflow emits versioned JSON for a later UI or report.

## Reproduce the fixture evidence

```bash
./scripts/python_runtime.sh -m pytest \
  Python/tests/integration/test_floor_review.py \
  Python/tests/unit/test_floor_prepared.py \
  Python/tests/unit/test_floor_etabs_excel.py \
  Python/tests/unit/test_etabs_snapshot.py \
  Python/tests/integration/test_etabs_paired_forces.py -q
```

The prepared fixtures contain the same two beams and produce the same sizing
results across CSV, XLSX and JSON with different file hashes and row locations.
In the native paired fixture, L2/B1 passes the scoped section checks. L2/B2
fails hogging flexure at 200 mm in `ULS-G1`, with concurrent M3 of −238 kN·m
and V2 of +128 kN. The governing row points to beam-table line 13 and its
source artifact digest. L2/C1 remains intake-only with all six components
retained. The review command writes the full example review package.
