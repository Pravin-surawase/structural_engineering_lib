---
task: E1-EXCEL-ROUTINE-WORKBENCH
title: Excel Routine Workbench V1
status: active
owner: Main Agent
created: 2026-08-18
last_updated: 2026-08-18
doc_type: spec
---

# Excel Routine Workbench V1

## Outcome

Excel Routine Workbench V1 is one bounded, macro-free rectangular-beam workflow. Excel supplies typed cells and presents review evidence; all structural arithmetic runs through the existing `design_beam_is456` service and retains `canonical-beam-result/v1` plus `structural-result-envelope/v2` unchanged.

The software surface is available. Installed Windows Excel evidence remains `TO_VERIFY_WINDOWS`, so Gate G3 and any installed-Excel product claim remain held.

## Architecture and trust boundary

| Layer | Responsibility | Explicit non-responsibility |
|---|---|---|
| Core | Frozen workbook, selection, mapping, ledger, passport, retained-evidence, freshness, and definition models | Excel I/O and IS 456 arithmetic |
| Service | Strict header mapping, typed-cell intake, row reconciliation, canonical beam calls, passports, hashes, freshness, and deterministic review bundle | Office UI and duplicate beam math |
| FastAPI/CLI | Versioned transport for definition, preview, run, and freshness | Status reinterpretation |
| Workbook/task pane | Exact named-table read, mapping review, stale blocking, structured result writes, and local HTTPS transport | VBA, UDF calculation, ETABS access, or professional approval |

The workbook contains labels, tables, validations, conditional formatting, and sample inputs. It contains no structural-design formulas or VBA project. Unknown columns remain visible as excluded metadata. Populated known held-scope columns block calculation with a canonical `HOLD`; they never become an implicit supported input.

## Exact artifact and installed identity

The single workbook is package data at:

`Python/structural_lib/data/excel/outputs/e1-excel-routine-workbench/structural-lib-rectangular-beam-workbench-v1.xlsx`

Its sibling `workbook-manifest.json` freezes the file SHA-256, byte size, template/contract identity, visual review, trust mode, and Windows-evidence state. `get_excel_workbench_definition_v1`, `excel-v1 definition`, and `GET /api/v1/excel-workbench/v1/definition` read the installed resources and fail if the workbook bytes disagree with the manifest.

The workbook contract fixes:

- template `structural-lib-rectangular-beam-workbench` version `1.0`;
- worksheet/table `Beam_Workbench / tbl_Beam_Workbench_V1`;
- output sheets `Mapping_Preview`, `Row_Ledger`, `Results`, and `Passports`;
- unit system `IS456` and trust mode `MACRO_FREE_OFFICE_JS`;
- torsion and serviceability modes `DISABLED_E1`.

The packaged input table uses the distinct display headers `D (mm)` for overall
depth and `Effective d (mm)` for explicit effective depth. Table-column names
must remain unique under case-insensitive comparison because desktop Excel
repairs case-only collisions before opening the workbook.

## Selected-table intake

The task pane reads the table header and data-body values as typed by Excel. It records workbook instance ID, template and table identity, first source row, locale, decimal convention, Excel calculation mode, unit system, and trust mode.

Required mapped fields are `row_id`, `beam_id`, `case_id`, `mu_knm`, `vu_kn`, `b_mm`, `D_mm`, `depth_basis_mode`, `d_mm`, `clear_cover_mm`, `stirrup_dia_mm`, `tension_bar_dia_mm`, `d_dash_mm`, `asv_mm2`, `fck_nmm2`, `fy_nmm2`, and `shear_basis_mode`.

Safety rules:

- numeric text is not converted to a number;
- required blanks, booleans, non-finite values, non-positive dimensions/materials, duplicate row IDs, and row-width mismatches are blocked;
- `EXPLICIT_D` requires `d_mm` and `d_dash_mm` and rejects a competing derived-depth basis;
- `DERIVED_FROM_BARS` requires clear cover plus stirrup and tension-bar diameters and rejects explicit depths;
- `AUTO_FROM_FLEXURE` is the only E1 shear-basis token;
- every source row becomes exactly one `ACCEPTED`, `BLOCKED`, or `EXCLUDED` ledger row.

The invariant is:

`source_rows = accepted_rows + blocked_rows + excluded_rows`

A row with valid intake and a calculation error counts as blocked. Its
envelope retains `VALID` intake, `ERROR` calculation and `HOLD` engineering
status. It retains the normalized input while the result and passport are
absent. Row, beam and case IDs allow up to 128 characters after trimming.
An overlong ID blocks its own row and the raw cell remains in the ledger.

## Review, passports, and freshness

Preview produces the exact canonical mapping and a deterministic mapping hash. Run is disabled until that mapping is reviewed. The task pane also compares the current selected-table snapshot to the previewed snapshot immediately before calculation.

Each accepted row receives a calculation passport binding row, normalized input, calculation identity, canonical result, library version/content identity, workbook selection, and reviewed mapping. Complete ledgers, results, and passports persist in workbook tables.

Office document settings retain only the workbook instance ID, stale flag, and a four-hash freshness record: bundle, source table, mapping, and library content. Any edit on `Beam_Workbench` immediately clears mapping approval and marks retained evidence stale. The freshness endpoint recomputes the source/mapping/engine identities and returns `CURRENT` or `STALE` with explicit reasons.

## User surfaces

### Run the selected-table contract from Python

For StructLib 0.32.1 and the `excel-workbook-contract/v1` schema, save the
following as `workbook-table.json` in an empty directory. The two synthetic
rows use the same geometry. The first provides numeric actions, while the
second deliberately supplies the moment as text so the ledger records a
blocked row. The first source row is Excel row 5.

```json
{
  "selection": {
    "workbook_instance_id": "E1-DOCS",
    "first_data_row_number": 5,
    "locale": "en-IN",
    "calculation_mode": "AUTOMATIC"
  },
  "headers": [
    "Row ID", "Beam ID", "Case ID", "Mu (kN·m)", "Vu (kN)",
    "b (mm)", "D (mm)", "Depth Basis", "Effective d (mm)",
    "Clear Cover (mm)", "Stirrup Dia (mm)", "Tension Bar Dia (mm)",
    "d' (mm)", "Asv (mm²)", "fck (N/mm²)", "fy (N/mm²)", "Shear Basis"
  ],
  "rows": [
    ["R1", "B1", "ULS-1", 150, 100, 300, 500, "DERIVED_FROM_BARS",
      null, 40, 8, 18, null, 100, 25, 500, "AUTO_FROM_FLEXURE"],
    ["R2", "B2", "ULS-1", "150", 100, 300, 500, "DERIVED_FROM_BARS",
      null, 40, 8, 18, null, 100, 25, 500, "AUTO_FROM_FLEXURE"]
  ]
}
```

```bash
python -m structural_lib excel-v1 definition
python -m structural_lib excel-v1 preview workbook-table.json -o mapping.json
```

Open `mapping.json`, confirm the field-to-column mapping, and copy its
`mapping_hash` into the run command.

```bash
python -m structural_lib excel-v1 run workbook-table.json --mapping-hash HASH -o results.json
python -m structural_lib excel-v1 run workbook-table.json --mapping-hash HASH --format markdown
```

| CLI argument | Use | Default |
|---|---|---|
| `definition`, `preview`, `run` | Choose contract details, mapping, or calculation | Required |
| `input` | JSON selected-table snapshot for preview and run | Omit for definition |
| `--mapping-hash` | Exact 64-character reviewed preview SHA-256 | Required for run |
| `--format` | JSON for all phases, or a Markdown summary for run | `json` |
| `-o`, `--output` | Destination path | Standard output |

The example records one accepted row with `PASS` and a passport. The second
row has overall status `BLOCKED`, engineering status `HOLD`, and issue
`E_EXCEL_NUMBER_REQUIRED`. A successful command exit means it produced the
ledger. Read the counts and each row outcome before using the result.

The Python service also builds and verifies the complete review bundle:

```python
from pathlib import Path

from structural_lib.core.excel_workbook import (
    ExcelFreshnessRequestV1,
    ExcelReviewBundleExportRequestV1,
    ExcelWorkbookPreviewRequestV1,
    ExcelWorkbookRunRequestV1,
)
from structural_lib.services.excel_workbench import (
    build_excel_mapping_preview_v1,
    build_excel_review_bundle_v1,
    check_excel_workbook_freshness_v1,
    retain_excel_workbook_evidence_v1,
    run_excel_workbook_v1,
    serialize_excel_review_bundle_v1,
)

request = ExcelWorkbookPreviewRequestV1.model_validate_json(
    Path("workbook-table.json").read_text(encoding="utf-8")
)
preview = build_excel_mapping_preview_v1(request)
assert not preview.is_blocked
# The mapping for this synthetic fixture has been reviewed.
run = run_excel_workbook_v1(ExcelWorkbookRunRequestV1(
    selection=request.selection,
    headers=request.headers,
    rows=request.rows,
    confirmed_mapping_hash=preview.mapping_hash,
))
evidence = retain_excel_workbook_evidence_v1(run)
freshness = check_excel_workbook_freshness_v1(ExcelFreshnessRequestV1(
    previous_evidence=evidence, current_request=request,
))
assert freshness.freshness_status == "CURRENT"
bundle = build_excel_review_bundle_v1(ExcelReviewBundleExportRequestV1(
    current_request=request,
    previous_evidence=evidence,
    confirmed_mapping_hash=preview.mapping_hash,
))
Path("review-bundle.json").write_bytes(serialize_excel_review_bundle_v1(bundle))
```

The four required selection fields are the workbook ID, first data row
(minimum 2), locale, and calculation mode (`AUTOMATIC`, `MANUAL`, or
`AUTOMATIC_EXCEPT_TABLES`). The schema fields default to V1, worksheet and
table identity default to the names above, and the request defaults to
template version `1.0`, decimal separator `.`, units `IS456`, and
`MACRO_FREE_OFFICE_JS` trust mode. Supply `null` for unused cells such as
effective depth in derived mode. The service accepts up to 128 headers and
10,000 rows. Review export refuses stale source or a mismatched result hash.

### REST routes

- `GET /api/v1/excel-workbench/v1/definition`
- `POST /api/v1/excel-workbench/v1/mapping-preview`
- `POST /api/v1/excel-workbench/v1/run`
- `POST /api/v1/excel-workbench/v1/freshness`
- `POST /api/v1/excel-workbench/v1/review-bundle`

The Office add-in manifest points to `https://localhost:3000/taskpane.html`. The local Node transport serves only an explicit static-file allowlist and proxies same-origin `/api/` requests to FastAPI on `127.0.0.1:8000`. Certificate and key paths are explicit environment inputs; no secret or certificate is stored in the repository. Microsoft requires an HTTPS `SourceLocation` for Office add-ins: <https://learn.microsoft.com/en-us/javascript/api/manifest/sourcelocation>.

## Capability truth and held scope

Software capability is `AVAILABLE`; installed Windows evidence is not inferred from imports, macOS, Open XML, Node tests, or hosted CI. The required Windows 11 x64 and Microsoft 365 Excel x64 journey remains the separate G3 cell defined in the execution plan.

E1 does not implement or claim:

- torsion, serviceability, flanged beams, or non-beam components;
- ETABS file import, live ETABS, analysis, or write-back;
- optimization, nightly work, release publication, or professional approval;
- VBA/macros or legacy mixed string/number UDF status.

All outputs remain `qualified_review_required=true` until the separate qualified engineering review is completed.

## Verification authority

The exact focused commands, artifact receipt, frozen vectors, issue/root-cause record, and current external hold are maintained in [E1 evidence](../verification/e1-excel-routine-workbench-v1-evidence.md). Open XML and browser-independent tests prove the software contract but do not prove installed Excel.
