---
owner: Main Agent
status: active
last_updated: 2026-08-23
doc_type: guide
complexity: intermediate
tags: [etabs, import, evidence, read-only]
---

# ETABS Exported Snapshot V1

## Boundary

The P5 path is export-first and evaluation-only:

`ETABS exported files -> canonical snapshot -> canonical beam request`

ETABS and the EDB remain on the Windows host. The Mac repository consumes only
exported artifacts. This workflow does not unlock a model, start or change
analysis, modify data, save a model, write back, or parse EDB binary content.
Snapshot acceptance does not validate the ETABS model or analysis and does not
establish code compliance, release approval, or qualified engineering review.

## Trial-compatible acquisition matrix

| Checkpoint | Preferred trial path | Valid fallback when the API is unavailable | Retained evidence | Never allowed in P5 |
|---|---|---|---|---|
| Source identity | Record the EDB file name and SHA-256 on Windows; open the EDB only through ETABS | Same manual identity capture | EDB name and hash, project ID, export ID, UTC export time, exact ETABS version | Copying the EDB into a parser, direct binary parsing, unlock, save, or write-back |
| Model definition | Use ETABS export to create E2K without changing the model | Manual E2K export through the ETABS UI | E2K bytes and SHA-256 | Treating E2K as analysis proof or implementing a broad model parser in P5 |
| Geometry table | Read-only selected-table export | Manual `Connectivity - Frame` CSV export | Exact CSV bytes, table identity, headers, row ledger, SHA-256 | Inferring missing sections, units, member identity, or destinations |
| Force table | Read-only selected-table export for one named case, combination, or source envelope | Manual `Element Forces - Frames` CSV export | Exact CSV bytes, result selection, local-axis mapping, units, row ledger, SHA-256 | Running/changing analysis or mixing unnamed cases and envelopes |
| Archive tables | Export selected CSV, XML, or Excel tables | Manual table export in any supported archive format | File name, table name, media type, byte count, SHA-256 | Treating an archived table as calculation input unless the canonical CSV path parses it |
| Transfer and verification | Hash files on Windows before transfer and verify exported bytes on the Mac | Manual copy followed by the same hash verification | EDB hash recorded on Windows; exported-file hashes verified from local bytes | Re-exporting merely to make hashes match or silently substituting a different file |

The trial API is optional. A complete manual ETABS table export is an equally
valid acquisition path because both paths converge on the same exported-file
contract.

The snapshot beam profile accepts bending and shear. A source beam row with
nonzero axial force blocks the snapshot and names its member, case, station
when supplied, and signed force. Zero axial force and the optional omitted
axial column remain valid.

## Required P5 packet

The canonical builder requires:

- project ID, export ID, source EDB name/hash, UTC export time, and ETABS version;
- one E2K model-definition artifact;
- separate geometry and frame-force CSV artifacts;
- explicit `m`, `kN`, `kN-m`, `mm`, and `N/mm2` unit declarations;
- explicit `M3 -> mu_knm` and `V2 -> vu_kn` local-axis mapping evidence;
- one exact load-case, load-combination, or source-envelope identity;
- ETABS `UniqueName` for every accepted beam geometry row;
- exact approvals for every intentional non-beam exclusion; and
- explicit effective-depth detailing diameters matching the import basis.

Additional selected CSV/XML/Excel table exports may be archived. Their bytes
and hashes enter snapshot identity, but they are not parsed as calculation
inputs.

## Row accounting

Every physical row in the two calculation-source CSV files has exactly one
disposition:

- `ACCEPTED` — normalized and mapped to a stable canonical beam member;
- `APPROVED_EXCLUSION` — an exact source row is outside beam scope and carries
  a reason plus approval reference; or
- `BLOCKED` — malformed, ambiguous, unmatched, unapproved, or otherwise unsafe.

Any blocked row or unresolved ambiguity blocks the complete snapshot and
exposes no canonical beam requests. An approval that matches no excluded row
also blocks; approvals cannot be used as broad filters.

## Deterministic identity

The snapshot SHA-256 covers the versioned project/export identity, all source
artifact identities, units, local-axis mapping, result selection, normalization
ledger hash, stable member mapping, exhaustive row dispositions, exclusion
approvals, ambiguity list, and calculation-bearing canonical request payloads.
The hash excludes itself and the request `source_metadata`; emitted requests
then carry the verified snapshot hash and full source-hash map. The verifier
reconstructs the canonical source fields from the snapshot and checks them
against each request. The result's top-level requests and evidence must match
its nested snapshot. Caller annotations outside the canonical fields are
outside the identity proof.

Intake compares the source artifact hashes with the geometry and forces hashes
reported by the lossless import. If a file changes between the two reads, the
result is BLOCKED with `etabs.source_artifact_changed` and the affected role.
Give archived files distinct names so each source hash has its own key.

The maintained entrypoint is
`structural_lib.imports.build_etabs_canonical_snapshot_v1`. It delegates CSV
parsing to `parse_dual_csv_lossless` and emits existing
`ProjectBeamDesignInputV1` objects. `ETABSAdapter` remains its internal parsing
delegate. `normalize_etabs_forces`, `load_etabs_csv`, and
`create_job_from_etabs` remain compatibility helpers and do not establish this
snapshot contract.

## Python API

Import the following functions from `structural_lib.imports`.

| Function | Arguments | Result |
| --- | --- | --- |
| `build_etabs_canonical_snapshot_v1` | Required paths `geometry_csv`, `forces_csv`, `e2k_model_definition`. Required keyword arguments `project_export_identity`, `units`, `local_axis_mapping`, `result_identity`, `defaults`, `beam_request_basis`. Optional `approved_exclusions=()` and `archived_tables=()`. | `ETABSSnapshotBuildResultV1` with typed issues and row accounting. An accepted build includes its immutable snapshot and matching canonical beam requests. |
| `verify_etabs_canonical_snapshot_hash_v1` | One `ETABSCanonicalSnapshotV1` in `snapshot`. | Boolean for the versioned identity and its projected source fields. |

Use a real UTC timestamp in `YYYY-MM-DDTHH:MM:SSZ` form. Supply the EDB
basename from Windows. Supply the exact physical starting line for each
approved exclusion. The selected profile expects metres for coordinates and
stations, kN for force, kN·m for moment, mm for section geometry, and N/mm² for
material stress. Request-basis bar diameters are finite positive numbers in mm.
The request stirrup diameter must match the import basis.

[All snapshot and floor manifest fields](../reference/etabs-floor-fields.md)

Save the [example snapshot packet and its three input files](review-one-floor.md#strict-exported-snapshot)
in one directory. Run this example from that directory with the package
installed. For a transferred packet, use the floor preview to check its
declared artifact SHA-256 values and capture relationships before building
requests from the verified files.

```python
import json
from pathlib import Path

from structural_lib.core.models import DesignDefaults
from structural_lib.imports import (
    ETABSApprovedExclusionV1,
    ETABSBeamRequestBasisV1,
    ETABSExportUnitsV1,
    ETABSLocalAxisMappingV1,
    ETABSProjectExportIdentityV1,
    ETABSResultIdentityV1,
    build_etabs_canonical_snapshot_v1,
    verify_etabs_canonical_snapshot_hash_v1,
)

packet = json.loads(Path("floor-packet.json").read_text(encoding="utf-8"))
result = build_etabs_canonical_snapshot_v1(
    packet["geometry"]["file"],
    packet["forces"]["file"],
    packet["model_definition"]["file"],
    project_export_identity=ETABSProjectExportIdentityV1(**packet["project_export_identity"]),
    units=ETABSExportUnitsV1(**packet["units"]),
    local_axis_mapping=ETABSLocalAxisMappingV1(**packet["local_axis_mapping"]),
    result_identity=ETABSResultIdentityV1(**packet["result_identity"]),
    defaults=DesignDefaults(**packet["defaults"]),
    beam_request_basis=ETABSBeamRequestBasisV1(**packet["beam_request_basis"]),
    approved_exclusions=tuple(
        ETABSApprovedExclusionV1(**row) for row in packet["approved_exclusions"]
    ),
)
assert result.snapshot is not None
assert verify_etabs_canonical_snapshot_hash_v1(result.snapshot)
assert [request.mu_knm for request in result.beam_requests] == [150.0, 130.0]
assert [request.vu_kn for request in result.beam_requests] == [75.0, 65.0]
```

## Deterministic fixture

The synthetic fixture under
`Python/tests/fixtures/etabs/p5_trial_export/` contains an E2K identity artifact,
two selected calculation CSVs, and one XML table catalog. It represents two
beams plus one explicitly approved column exclusion and contains no live model
or protected-code content.
