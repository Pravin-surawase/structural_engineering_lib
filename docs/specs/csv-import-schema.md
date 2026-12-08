---
owner: Main Agent
status: active
last_updated: 2026-12-08
doc_type: spec
complexity: intermediate
tags: []
---

# CSV Import Schema Specification

**Type:** Specification
**Audience:** Developers, Users
**Status:** Active
**Importance:** High
**Created:** 2026-01-20
**Last Updated:** 2026-12-08
**Related Tasks:** TASK-CSV-01, TASK-CSV-02, TASK-3D-002

---

## Overview

This document defines the strict CSV schemas for importing beam data and geometry
from structural analysis software into `structural_engineering_lib`. ETABS CSV
support is read-only and beam-scoped; it does not establish global-model,
load-basis, analysis-validity, or professional-review approval.

**Scope:**
- ETABS beam force exports (beam_forces.csv)
- ETABS frame geometry exports (frames_geometry.csv) — **NEW in Session 39**
- SAFE beam force exports
- Generic/custom CSV format

**Goals:**
- Import 1000+ beams efficiently
- Support real 3D building visualization
- Support multiple analysis software formats
- Clear validation and error reporting

---

## Supported Formats

### 1. ETABS Format (Primary)

ETABS exports beam forces via: Display → Show Tables → Element Forces - Beams

#### Required Columns

| Column | Aliases | Description | Units |
|--------|---------|-------------|-------|
| `Story` | Level, Floor | Floor/level name | Text |
| `Label` | Frame, Element, Beam, Name | Beam identifier | Text |
| `Output Case` | Load Case/Combo, Load Case, LoadCase, Combo, Case | Load combination | Text |
| `Station` | Distance, Location, Loc | Source location along the beam | Declared source length unit |
| `M3` | Moment, M, Mu, MomentY, Myy | Signed bending moment about local 3 axis | kN·m |
| `V2` | Shear, V, Vu, ShearY, Vyy | Signed shear force in local 2 plane | kN |

Within one raw ETABS force artifact, each member and exact output case must
have one row per finite numeric station in the declared source coordinate
basis. `2` and `2.0` identify the same station; distinct numeric stations are
not merged by a tolerance. Every colliding row is blocked before envelope
reduction, with its original station token, signed actions and row identity
retained in the lossless ledger. Element, step and station-side qualifiers
require a separately supported profile.

Geometry and force rows must match the exact trimmed label and story pair.
Public IDs retain the legacy underscore spelling, but that spelling alone
cannot bind different pairs such as `(A_B, C)` and `(A, B_C)`.
This two-component profile does not admit `T`, `V3` or `M2` action columns.
Strict intake rejects those unsupported calculation columns instead of
retaining them as ignorable metadata or projecting their actions away.

#### Optional Columns

| Column | Aliases | Description | Units | Default |
|--------|---------|-------------|-------|---------|
| `Unique Name` | UniqueName, Unique, GUID | Internal ID | Text | "" |
| `P` | Axial, N, Pu, AxialForce | Signed axial force when supplied | kN | Not supplied / `0` in beam-only output |

#### Example ETABS CSV

```csv
Story,Label,Output Case,Station,M3,V2,P
Story1,B1,1.5(DL+LL),0,0,-125.5,0
Story1,B1,1.5(DL+LL),2500,180.2,0,0
Story1,B1,1.5(DL+LL),5000,0,125.5,0
Story1,B2,1.5(DL+LL),0,0,-98.3,0
Story1,B2,1.5(DL+LL),3000,145.6,0,0
```

---

### 1b. ETABS Frames Geometry Format (NEW)

ETABS exports frame geometry via the VBA export tool (`frames_geometry.csv`).
This file supports read-only member geometry and visualization. It is not a
gravity-analysis model.

#### Required Columns

| Column | Description | Units | Example |
|--------|-------------|-------|---------|
| `Label` | User-friendly label | Text | "B1", "C2" |
| `Story` | Floor/level name | Text | "Story1", "Ground" |
| `SectionName` | Section identifier | Text | "B230X450M20" |
| `Point1X` | X coordinate of start | m | 0.0 |
| `Point1Y` | Y coordinate of start | m | 0.0 |
| `Point1Z` | Z coordinate of start | m | 3.0 |
| `Point2X` | X coordinate of end | m | 4.5 |
| `Point2Y` | Y coordinate of end | m | 0.0 |
| `Point2Z` | Z coordinate of end | m | 3.0 |

#### Optional Columns

| Column | Description | Units | Default |
|--------|-------------|-------|---------|
| `UniqueName` | Internal ETABS ID; required by the P5 canonical snapshot | Text | Empty for compatibility import only |
| `FrameType` | Element type; non-beams are deliberately excluded | Text | Beam |
| `Point1Name` | Node at start | Text | Empty |
| `Point2Name` | Node at end | Text | Empty |
| `Angle` | Rotation angle | degrees | 0.0 |
| `CardinalPoint` | Insertion point | 1-11 | 10 |

`SectionName` must contain explicit RC dimensions such as `B300X500`, or the
caller must provide an explicit section map. Unknown names never become a
default `300 x 500` section.

#### Example Frames Geometry CSV

```csv
UniqueName,Label,Story,FrameType,SectionName,Point1Name,Point2Name,Point1X,Point1Y,Point1Z,Point2X,Point2Y,Point2Z,Angle,CardinalPoint
B1,B1,Story1,Beam,RB300x500,1,2,0.0,0.0,3.0,4.5,0.0,3.0,0.0,10
B2,B2,Story1,Beam,RB300x500,2,3,4.5,0.0,3.0,9.0,0.0,3.0,0.0,10
C1,C1,Story1,Column,RC300x300,4,5,0.0,0.0,0.0,0.0,0.0,3.0,90.0,10
```

#### Python API for Geometry

```python
from structural_lib.services.etabs_import import (
    load_frames_geometry,
    merge_forces_and_geometry,
    normalize_etabs_forces,
)

# Load geometry
frames = load_frames_geometry("frames_geometry.csv")
print(f"Loaded {len(frames)} frames")

# Filter by type
beams = [f for f in frames if f.frame_type == "Beam"]
columns = [f for f in frames if f.frame_type == "Column"]

# Access properties
for beam in beams[:5]:
    print(f"{beam.label}: {beam.length_m:.2f} m at Z={beam.point1_z} m")

# Merge with forces for visualization
envelopes = [
    env for env in normalize_etabs_forces("beam_forces.csv")
    if env.case_id == "1.5(DL+LL)"
]
merged = merge_forces_and_geometry(envelopes, frames)
```

---

### 2. SAFE Format

SAFE exports slab strip forces similarly to ETABS.
For strict paired intake, provide the same strip and story in both files.
Geometry requires the two endpoint XY coordinates in metres, width and depth
in mm. Supply both Z endpoints in metres for non-planar geometry. If both Z
columns are omitted, the represented strip lies in the XY plane.

#### Column Mapping

| SAFE Column | Internal Mapping | Description |
|-------------|------------------|-------------|
| `Strip` | beam_id | Strip/band identifier |
| `SpanName` | beam_id (alternate) | Span name |
| `M22` | m3 | Moment about 2 axis |
| `V23` | v2 | Shear in 23 plane |
| `Position` | station | Location along strip |

#### Example SAFE paired CSV

```csv
Strip,Story,StartX,StartY,EndX,EndY,Width,Depth
Strip1-A,Slab,0,0,3,0,1000,200
```

```csv
Strip,Story,LoadCombo,Position,M22,V23
Strip1-A,Slab,1.5DL+1.5LL,0,0,-85.2
Strip1-A,Slab,1.5DL+1.5LL,1500,120.5,0
Strip1-A,Slab,1.5DL+1.5LL,3000,0,85.2
```

Use either station forces with a case and station or source extrema
`Mu_max` and `Vu_max`. A supplied load combination is retained. An extrema
file without a combination uses the label `Envelope`.

### STAAD.Pro paired CSV

Provide a geometry table with `Member,X1,Y1,X2,Y2,Width,Depth` and an
actions table with `Member,LC,Dist,My,Fy`. Endpoints are in metres, section
dimensions in mm, moments in kN·m and shears in kN. The same planar rule
applies when both Z endpoint columns are absent. For precomputed extrema,
supply `Fy_max` and either `My_max` or `My_min` (or both). When both moment
extrema are supplied, the larger absolute value governs. The ledger keeps the
original signed quantities. Files using a different length or force basis
need conversion before intake.

---

### 3. Generic Format (Recommended for New Projects)

Simplified format for custom data or manual entry.

#### Required Columns

| Column | Description | Units | Example |
|--------|-------------|-------|---------|
| `beam_id` | Unique beam identifier | Text | "B1", "GF-B1" |
| `mu_knm` | Design moment (factored) | kN·m | 180.5 |
| `vu_kn` | Design shear (factored) | kN | 125.0 |

#### Required calculation columns for strict import

| Column | Description | Units |
|--------|-------------|-------|
| `b_mm` / `b (mm)` | Beam width | mm |
| `D_mm` / `D (mm)` | Total depth | mm |
| `fck_nmm2` / `fck` | Concrete strength | N/mm² |
| `fy_nmm2` / `fy` | Steel yield strength | N/mm² |
| `cover_mm` / `Cover (mm)` | Explicit clear cover basis | mm |
| `span_mm` / `Span (mm)` | Explicit positive member span; `Span_m` / `Span (m)` accept metres | mm after normalization |

Strict single/paired imports require a finite positive span. Missing or blank
spans cannot create a calculable batch with guessed member geometry. Metre
aliases retain their raw values and normalize the ledger's `span_mm` to mm.
The direct low-level `GenericCSVAdapter` retains its legacy 5 m visualization
placeholder when span is absent; that placeholder is not source geometry and
must not be used for geometry-dependent design or checked exports. Malformed
supplied spans reject instead of silently becoming 5 m.

`story`, exposure, support, and notes may be retained when present.
If a load-case column is omitted, the generic batch labels the force record
`Design`. A supplied load-case column requires a nonblank name in each row.
Paired files match the beam ID and story pair even when different pairs
would spell the same underscore-joined display ID.
Optional explicit effective depth is a calculation input: `d_mm`, `d (mm)`, `d`,
`eff_d`, `effective_depth_mm` and `Effective Depth` map to `SectionProperties.d_mm`.
Its `effective_depth_mm` property uses that value when supplied; otherwise it
retains the section's existing cover/bar derivation. Explicit depth must be
finite, positive and less than the overall depth. Invalid geometry rejects the
generic import with source-row context; the lossless service exposes no partial
accepted batch.

Exact aliases distinguish `D_mm`/`d_mm`, `D (mm)`/`d (mm)` and `D`/`d`. A lone
overall-depth column never becomes effective depth through case-insensitive
matching. Repeated headers and multiple aliases for the same field remain
errors. Surrounding whitespace is ignored for matching, and the ledger retains
the original header text. Keep unambiguous column names when changing
capitalization.

The file, text and dual-file API previews expose supplied `d_mm`, and the React
workspace preserves it through save/restore into project-beam design. Saved
cover/stirrup/main-bar inputs also survive restoration when depth is derived.
Changing one of these depth inputs invalidates an existing workspace result.
Older workspaces remain readable, but a previously discarded source depth must
be recovered by importing the original CSV again. An explicit analysis depth
does not validate a reinforcement arrangement; existing detailing checks apply.

#### Example Generic CSV

```csv
beam_id,story,mu_knm,vu_kn,span_mm,b_mm,D_mm,fck_nmm2,fy_nmm2,cover_mm
B1,GF,180.5,125.0,5000,300,500,25,500,40
B2,GF,145.2,98.3,4500,300,450,25,500,40
B3,FF,210.8,140.5,6000,350,600,30,500,45
B4,FF,165.0,110.2,5500,300,550,25,500,40
```

---

## Envelope Processing

For raw ETABS station data, the library selects moment and shear extrema
independently and preserves their provenance:

```python
# Per beam, compute:
mu_max = max(abs(m3) for all stations)
vu_max = max(abs(v2) for all stations)
```

Each result also retains the signed governing value, its station, and the
concurrent companion action at that station. The basis is recorded as
`independent_absolute_extrema_with_concurrent_values`. A source-precomputed VBA
envelope is labelled `source_precomputed_extrema_provenance_unavailable`; it is
not represented as though station provenance existed. Raw row values remain in
the lossless import ledger.

## Canonical ETABS exported snapshot

Bare CSV acceptance is not the P5 product boundary. The canonical exported-file
path additionally binds the project/export/EDB identity, ETABS version, E2K and
table hashes, exact units, local-axis mapping, selected case/combination or
source-envelope identity, stable `UniqueName` member mapping, exhaustive P5 row
dispositions, exclusions, ambiguities, and snapshot SHA-256. Only an accepted
snapshot emits existing `ProjectBeamDesignInputV1` requests.

See [ETABS Exported Snapshot V1](../guides/etabs-exported-snapshot-v1.md) for the
trial-compatible acquisition matrix and the manual-export fallback.

---

## Validation Rules

### File Validation

1. **Encoding:** Use UTF-8 or UTF-8 with BOM. Invalid bytes or malformed CSV quoting block with an issue at the affected source artifact.
2. **Header required:** the first row must contain recognized headers.
3. **Data required:** header-only inputs block.
4. **Conservation:** every parsed data record is accepted or blocked and appears in the ledger. `source_row_number` is the one-based starting line in the file. A quoted cell spanning lines retains its line breaks. When the parser cannot establish record boundaries, the blocked ledger preserves the source artifact hash and the parse issue.
5. **Artifact identity:** SHA-256 covers the captured input bytes, including any BOM and line endings. Adapter selection, ledger construction and calculation input extraction use those same captured files.

### Data Validation

| Rule | Severity | Message |
|------|----------|---------|
| Required columns missing | Error | "Required column 'M3' not found" |
| Empty beam_id | Error | "Row 5: Empty beam identifier" |
| Non-numeric force value | Error | "Row 10: Invalid moment value '---'" |
| Non-finite number (`NaN`, `inf`) | Error | Row is blocked; no calculation batch is exposed |
| Unknown section dimensions | Error | Explicit section map or parseable source name required |
| Duplicate source record identity | Error | Every duplicate row is ledgered and blocked |
| Unmatched geometry/force member | Error | Batch is blocked |

### Value Ranges (Warnings)

| Field | Typical Range | Flag If |
|-------|---------------|---------|
| mu_knm | 10 - 1000 | < 1 or > 2000 |
| vu_kn | 5 - 500 | < 1 or > 1000 |
| span_mm | 1000 - 12000 | < 500 or > 20000 |
| b_mm | 150 - 600 | < 100 or > 1000 |
| D_mm | 200 - 900 | < 150 or > 1500 |

---

## API Usage

### Python API

Use `structural_lib.services.imports` for the strict CSV intake functions.

| Call | Arguments and defaults | Result |
| --- | --- | --- |
| `parse_single_csv_lossless` | `combined_csv` path. Keyword-only `format_hint=None`, `defaults=None`, `artifact_name=None`. | `LosslessImportResultV1` for one source. |
| `parse_dual_csv_lossless` | `geometry_csv` and `forces_csv` paths. Keyword-only `format_hint=None`, `defaults=None`, `geometry_artifact_name=None`, `forces_artifact_name=None`. | `LosslessImportResultV1` for paired sources. |
| `build_import_design_defaults` | Required keyword arguments `fck_mpa`, `fy_mpa`, `cover_mm`, `stirrup_dia_mm`. | Explicit project material, cover and stirrup basis. |
| `parse_dual_csv` | `geometry_csv` and `forces_csv` paths. Keyword-only `format_hint=None`, `defaults=None`. | Compatibility return `(batch, warnings)`, or `LosslessImportBlockedError` with the typed `result`. |
| `merge_geometry_forces` | `geometry_list` and `forces_list` iterables. | Matched pairs in geometry order. Duplicate canonical IDs raise `ValueError`. |
| `validate_import` | `batch` with canonical beam and force records. | Validation report with unmatched counts and errors. |

`format_hint` accepts `auto`, `generic`, `etabs`, `safe`, or `staad`.
`None` and `auto` both require one uniquely detected format. For example,
select `generic` for a known generic schedule when shared header names make
auto detection ambiguous. Generic rows carry their required material and
cover values. Other profiles require explicit `defaults`. Artifact names
default to the input filenames and affect display metadata only.

```python
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from structural_lib.services.imports import (
    parse_dual_csv_lossless,
    parse_single_csv_lossless,
    validate_import,
)

with TemporaryDirectory() as folder:
    combined = Path(folder) / "beams.csv"
    source = (
        b"beam_id,b_mm,D_mm, d_mm ,Span (m),fck,fy,cover_mm,mu_knm,vu_kn,Load Case\n"
        b"B1,300,500,410,6,30,500,40,-150,-80,ULS\n"
    )
    combined.write_bytes(source)
    single = parse_single_csv_lossless(combined, format_hint="generic")
    assert single.status.value == "ACCEPTED"
    assert single.ledger.geometry_artifact.sha256 == sha256(source).hexdigest()
    assert single.batch is not None
    beam = single.batch.beams[0]
    force = single.batch.forces[0]
    assert (beam.section.d_mm, beam.length_m) == (410, 6)
    assert (force.load_case, force.mu_knm, force.vu_kn) == ("ULS", 150, 80)

    geometry = Path(folder) / "geometry.csv"
    actions = Path(folder) / "actions.csv"
    geometry.write_text(
        "beam_id,b_mm,D_mm,d_mm,span_mm,fck,fy,cover_mm\n"
        "B1,300,500,410,6000,30,500,40\n",
        encoding="utf-8",
    )
    actions.write_text(
        "beam_id,mu_knm,vu_kn,Load Case\nB1,-150,-80,ULS\n", encoding="utf-8"
    )
    paired = parse_dual_csv_lossless(geometry, actions, format_hint="generic")
    assert paired.batch is not None
    assert validate_import(paired.batch).ok
    assert paired.batch.beams == single.batch.beams
    assert paired.batch.forces == single.batch.forces

    actions.write_text(
        "beam_id,mu_knm,vu_kn,Load Case\nB1,150,NaN,ULS\n", encoding="utf-8"
    )
    blocked = parse_dual_csv_lossless(geometry, actions, format_hint="generic")
    assert blocked.batch is None
    assert blocked.issues[0].path == "forces.rows[2].vu_kn"
```

For an ETABS pair with explicit project material values, use the named adapter.

```python
from structural_lib.core.models import DesignDefaults
from structural_lib.services.imports import (
    parse_dual_csv_lossless,
)

result = parse_dual_csv_lossless(
    "frames_geometry.csv",
    "beam_forces.csv",
    format_hint="etabs",
    defaults=DesignDefaults(fck_mpa=25, fy_mpa=500, cover_mm=40),
)

if result.batch is None:
    for issue in result.issues:
        print(issue.code, issue.path, issue.message)
    raise SystemExit("ETABS import blocked")

assert result.ledger.totals.source_rows == (
    result.ledger.totals.accepted_rows + result.ledger.totals.blocked_rows
)
```

### API and workbench

`GET /api/v1/import/formats` lists the recognized profiles and a runnable
generic example. `POST /api/v1/import/csv` accepts multipart `file`.
`POST /api/v1/import/dual-csv` accepts multipart `geometry_file` and
`forces_file`. Both require `fck_mpa`, `fy_mpa`, `cover_mm`,
`stirrup_diameter_mm`, and `tension_bar_diameter_mm` as positive form
numbers. Use a whole-number stirrup diameter. Query `format_hint` defaults
to `auto`. The deprecated `/api/v1/import/csv/text` takes `csv_text` and
the same numeric fields in the query. Its source is the UTF-8 encoding of
that text.

Successful responses include normalized beam records and a source ledger.
Blocked input returns HTTP 422 with `error.details.issues` and its ledger.
The workbench shows the first actionable issue and its source path. Its
material settings also apply to the resulting project beams.

### Prepared Excel workbooks

Use the `xlsx` package extra for prepared-floor intake. The supported
`load_prepared_floor_v1(path, *, source_format)` values are `csv`, `xlsx`,
and `json`, with a matching file extension. The workbook must contain the
exact prepared `Beams` worksheet headers. Its accepted records retain the
original workbook hash, worksheet name and worksheet row. Formulas, Excel
errors and undeclared columns block with source details. The named
`project_etabs_worksheet_v1(path, *, worksheet)` adapter projects literal
Excel cells to CSV for ETABS table intake. The paired ETABS snapshot and
floor review apply their own acceptance checks.

[Run the prepared CSV and XLSX examples](../guides/review-one-floor.md) ·
[ETABS snapshot requirements](../guides/etabs-exported-snapshot-v1.md)

---

## Performance Targets

| Metric | Target | Measured |
|--------|--------|----------|
| Load 1000 beams | < 1 second | TBD |
| Validate 50MB file | < 5 seconds | TBD |
| Memory per 1000 beams | < 50 MB | TBD |

---

## References

- [ETABS Import Module](../../Python/structural_lib/services/etabs_import.py)
- [8-Week Development Plan](../_archive/planning-completed-2026-03/8-week-development-plan.md)
- [API Documentation](../reference/api.md)
- ETABS User Manual: Table Export Format
- SAFE User Manual: Strip/Band Force Export

---

## Changelog

| Date | Version | Change |
|------|---------|--------|
| 2026-08-17 | 1.2 | Froze lossless ETABS/section/envelope and strict generic-input contracts |
| 2026-01-21 | 1.1 | Added frames_geometry.csv schema for 3D visualization |
| 2026-01-20 | 1.0 | Initial schema definition |
