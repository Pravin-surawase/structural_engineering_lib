---
owner: Main Agent
status: active
last_updated: 2026-03-30
doc_type: reference
complexity: intermediate
tags: []
---

# BBS + DXF Contract (v1.x)

**Type:** Specification
**Audience:** Developers
**Status:** Production Ready
**Importance:** Medium
**Created:** 2025-01-01
**Last Updated:** 2026-03-29

---

This document defines the stable contracts for Bar Bending Schedule (BBS) and
DXF outputs. It is beam-only (IS 456) and is intended for integrators who need
predictable outputs across releases.

## 1) Bar Mark Identity (Project-Unique)

Each BBS line item has a `bar_mark` that is unique across the project and is
used in DXF callouts.

**Format (v1.x target):**
```
<beam_id>-<loc>-<zone>-D<dia>-<seq>
```

**Tokens:**
- `beam_id`: normalized to uppercase, spaces -> "-", non-alnum stripped.
- `loc`: `B` (bottom), `T` (top), `S` (stirrup).
- `zone`: `S` (start), `M` (mid), `E` (end), `F` (full length).
- `dia`: integer diameter in mm (e.g., `D16`).
- `seq`: 2-digit sequence number assigned deterministically.

**Deterministic assignment:**
For each `beam_id`, sort line items by:
`loc`, `zone`, `diameter_mm`, `shape_code`, `cut_length_mm`,
then assign `seq` starting at `01`. This keeps marks stable even when other
beams are added.

**Example:**
```
B1-B-S-D16-01
B1-B-M-D16-02
B1-S-S-D8-01
```

## 2) BBS Line Item Schema (CSV)

Columns are stable and ordered as follows:

```
bar_mark,member_id,location,zone,shape_code,diameter_mm,no_of_bars,
cut_length_mm,total_length_mm,unit_weight_kg,total_weight_kg,remarks
```

**Units:**
- Lengths: mm
- Weights: kg

**Rounding rules (v1.x target):**
- `cut_length_mm`: round to nearest 10 mm.
- `total_length_mm`: `no_of_bars * cut_length_mm` (mm).
- `unit_weight_kg`: round to 0.01 kg.
- `total_weight_kg`: computed from total length, round to 0.01 kg.
- Summary totals: round to 0.01 kg after summing.

## 3) DXF Contract

**DXF version:** R2010 (AC1024)
**Units:** mm
**Views:** elevation + section (if enabled)

**Required layers (minimum):**
- `BEAM_OUTLINE`
- `REBAR_MAIN`
- `REBAR_STIRRUP`
- `DIMENSIONS`
- `TEXT`
- `CENTERLINE`

**Required text content:**
- Beam ID + Story (title or header).
- Bar marks for top/bottom/stirrups.
- Zone labels for start/mid/end where applicable.

**Callout format (minimum):**
```
<bar_mark>  (and zone, if not already encoded)
```

## 4) Consistency Rules

- Every `bar_mark` in BBS must appear in DXF callouts for the same beam.
- Every DXF callout mark must exist in the BBS for that beam.
- Ordering of callouts is deterministic (no random shuffling).
- Repeated CSV marks must agree on member, shape, cut length, bar quantity and
  total length wherever these fields are supplied. Replaying the same row is
  allowed. Conflicting definitions stop the comparison.

The optional `dxf` extra is required. Run the comparison on files from the same
detailing revision. The check verifies callout identity. Assess CAD path
geometry and scheduled quantities against the bound detailing separately.

```bash
python -m pip install "structural-lib-is456[dxf]"
python -m structural_lib mark-diff --bbs schedule.csv --dxf drawings.dxf \
    --format json -o mark-comparison.json
```

`--bbs` and `--dxf` are required paths. `--format` accepts `text` (the default)
or `json`. `-o` / `--output` writes the selected format to a file and defaults
to standard output. Exit status 0 means the mark sets match. A mismatch
returns 2. An unreadable, invalid or ambiguous file returns 1.

## 5) Change Policy

Breaking changes to this contract require:
- A `schema_version` bump (where applicable).
- A migration note in CHANGELOG/RELEASES.
- Backward-compatibility guidance for consumers.
