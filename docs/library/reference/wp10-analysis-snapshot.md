---
owner: Maintainers
status: active
last_updated: 2026-12-19
doc_type: reference
---

# WP10 portable analysis snapshot and offline normalization

WP10-01 freezes AO16, `etabs.beam_snapshot.import/v1`, as a reusable offline
contract. It defines what a later getter-only adapter must supply, and what
ordinary Python and .NET callers can validate and replay without ETABS, Excel,
COM, or CSI assemblies.

The [Python replay example](../../../Python/examples/analysis_snapshot_replay.py)
validates captured JSON, returns typed rejection diagnostics and checks a
canonical round-trip. Install the current source build and run
`python3 Python/examples/analysis_snapshot_replay.py snapshot.json`.
Omit the path to use the repository's synthetic conformance fixture. This
example reads caller-supplied bytes; it does not acquire or normalize live
ETABS data. An accepted snapshot retains engineering `not_evaluated`.

## Public operations

| Language | Request parsing | Snapshot replay |
|---|---|---|
| Python | `structural_lib.analysis_snapshot.parse_etabs_import_request_json` | `structural_lib.analysis_snapshot.parse_analysis_snapshot_json` |
| .NET | `AnalysisSnapshotCodec.ParseImportRequest` | `AnalysisSnapshotCodec.ParseAndValidate` |

### Python arguments and return values

Import these functions from `structural_lib.analysis_snapshot`. Every
argument below is required and may be passed by position or by name. Parsers
consume the supplied content. Read a file into bytes before passing its contents
to a parser.

| Operation | Argument | Return or error |
|---|---|---|
| `parse_etabs_import_request_json(payload)` | `payload: str \| bytes`, a strict UTF-8 JSON object | `EtabsImportRequestV1`. Invalid UTF-8, duplicate keys, invalid JSON or a schema mismatch raise `ValueError` or a subclass such as Pydantic's `ValidationError`. |
| `parse_analysis_snapshot_json(payload)` | `payload: str \| bytes`, a strict plain snapshot JSON object | `EtabsSnapshotResultV1`. Malformed input reports `INPUT.SCHEMA` and `rejected_input`. |
| `parse_analysis_snapshot_transport(payload)` | `payload: bytes`, a versioned gzip snapshot | `EtabsSnapshotResultV1`. Invalid encoding or a transport limit violation reports `INPUT.SCHEMA`. |
| `validate_analysis_snapshot(snapshot)` | `snapshot: AnalysisSnapshotV1`, an already constructed model | `EtabsSnapshotResultV1` after verifying the ledger, source identities, units, mapping and canonical digests. |
| `canonical_snapshot_json_bytes(value)` | `value`, a portable model or JSON-compatible value | Compact UTF-8 `bytes`. Unsupported types raise `TypeError`. A non-finite number raises `ValueError`. |
| `canonical_analysis_snapshot_json(snapshot)` | `snapshot: AnalysisSnapshotV1` | Canonical snapshot `str` with the stored identity fields included. |
| `call_record_sha256(record)` | `record`, a call-record model or mapping | Lowercase SHA-256, omitting `record_sha256`. |
| `call_ledger_sha256(ledger)` | `ledger`, a call-ledger model or mapping | Lowercase SHA-256, omitting `ledger_sha256`. |
| `raw_capture_sha256(capture)` | `capture`, a raw-capture model or mapping | Lowercase SHA-256, omitting `raw_capture_id` and `raw_capture_sha256`. |
| `analysis_snapshot_sha256(snapshot)` | `snapshot: AnalysisSnapshotV1` | Lowercase SHA-256, omitting `snapshot_id` and `snapshot_sha256`. |
| `analysis_action_row_id(row)` | `row`, an action-row model or mapping | `analysis_action_row_id:pf4-canonical-json-v1:<sha256>`, omitting `row_id` from the digest input. |

The canonical serializers and identity helpers operate on supplied values. Use
a parser or `validate_analysis_snapshot` to verify a complete snapshot. Open
the result's `snapshot` only when it is present, and inspect `diagnostics` on
a rejected or fenced result.

Plain request and snapshot JSON are limited to 25,000,000 UTF-8 bytes. The
transport reader accepts the header `STRUCTSNAP-GZIP-1\n` for compressed
snapshot JSON or `STRUCTSNAP-ROWS-1\n` for the same schema with fixed-order
packed rows. The gzip footer checksum and size must match the expanded payload.
The transport ceilings are 64 MiB on the wire, 256 MiB expanded, 1,000 members
and 100,000 action rows.

### Replay the maintained Python fixture

Run the following from the repository root in an environment with StructLib
installed. The request names an explicit scope. Plain and compressed replay
return the same captured action row and canonical snapshot ID. A malformed
payload returns a typed rejection.

```python
import gzip
import json
from pathlib import Path

from structural_lib.analysis_snapshot import (
    canonical_analysis_snapshot_json,
    parse_analysis_snapshot_json,
    parse_analysis_snapshot_transport,
    parse_etabs_import_request_json,
    validate_analysis_snapshot,
)

fixture = json.loads(
    Path("contracts/structural-engineering/conformance/wp10-vectors.json")
    .read_text(encoding="utf-8")
)
request = parse_etabs_import_request_json(json.dumps(fixture["valid_request"]))
assert request.scope.members.member_ids == ("member-b1",)

plain = parse_analysis_snapshot_json(json.dumps(fixture["valid_snapshot"]))
snapshot = plain.snapshot
assert snapshot is not None
assert len(snapshot.action_rows) == 1
assert plain.engineering == "not_evaluated"
assert validate_analysis_snapshot(snapshot).snapshot == snapshot

canonical = canonical_analysis_snapshot_json(snapshot).encode("utf-8")
compressed = b"STRUCTSNAP-GZIP-1\n" + gzip.compress(canonical, mtime=0)
assert parse_analysis_snapshot_transport(compressed).snapshot == snapshot
assert snapshot.snapshot_id == fixture["expected"]["snapshot_id"]

bad = parse_analysis_snapshot_json(b"{")
assert bad.snapshot is None
assert bad.diagnostics[0].code == "INPUT.SCHEMA"
print(snapshot.snapshot_id, bad.diagnostics[0].code)
```

## .NET offline normalization

WP10-04 adds the production offline normalization route:

```csharp
// Bytes are supplied by the caller; neither operation attaches to a host.
var options = new EtabsNormalizationOptions(
    projectId, adapterBuildId, sourceEvidenceReference, materialClassifications);
EtabsSnapshotResult result = EtabsCaptureProjector.Normalize(
    capturedBytes, expectedFileSha256, options);
// result.Snapshot is supplied only after complete normalization and validation.
```

The optional ETABS assembly owns durable vendor decoding.
`EtabsCaptureProjector.Project` returns the complete hash-bound portable raw
projection or throws on invalid acquisition evidence. Raw projection alone
does not establish snapshot acceptance. `AnalysisSnapshotNormalizer.Normalize`
accepts that raw projection in the pure Analysis assembly and returns a typed
all-or-nothing result. The same raw input and context reproduce the same output;
neither operation consults an application, filesystem or current clock.

Supply a material-name mapping to `SnapshotMaterialClassification` with an
explicit kind and evidence reference. Classification is separate from captured
elastic properties and does not establish concrete or reinforcement strength.

The current `wp10-offline-horizontal-frame/v1` policy uses m/kN/kNm/kN/m2/
kN*s2/m4 source units, horizontal geometry, row-major local-to-global matrices,
global +Z as top, and left as viewed from I toward J. It proves the selected
linear-static dependency closure before accepting `Single Value` rows with
portable null steps. All six signed force components remain from one source row.
The portable readers verify that every conversion factor matches its source
unit label before accepting any action rows. They support the current ETABS
unit labels above, canonical labels and the shared conformance vector's
`N`, `N.m` and `MPa` labels. Unknown units and contradictory factors return
`UNITS.INVALID` in plain JSON, gzip and compact-row replay.
Physical stations originate at object I, even when the first available result
is inside an end offset; element station origins remain independent.

Raw metadata contains a complete projection manifest and original acquisition
evidence. Every getter is bound to its ledger ID, ordinal, arguments, return,
outputs, timing, signature and destination record. Catalogue/story/pattern
facts remain metadata evidence; all captured case/combination definitions are
retained. No exclusion approval is invented. Raw member data retains insertion
cardinal point and stiffness-transform state; raw section data retains section
modifiers separately from canonical object modifiers. Consumers must honor
that reference line and those assignments: the normalizer performs no centroid
relocation. Mirroring, nonzero joint offsets or springs, transformed stiffness
and unresolved axes/topology are blocked by this policy.

The original durable ledger stays intact in acquisition evidence. A portable
ledger represents the same instants with UTC `Z` and its own recomputed chain.
Portable numbers use PF4/Python shortest-roundtrip scientific spelling with
lowercase `e`; the existing durable-artifact v1 serializer retains its original
numeric spelling so old captures still validate. Snapshot revision and epoch
IDs are deterministic evidence-derived identities. `current` means internally
consistent at capture, without asserting current live-model freshness.

The language-neutral manifest is
`contracts/structural-engineering/operations/wp10.json`; the strict JSON Schema
is `contracts/structural-engineering/schemas/wp10.schema.json`; and both
implementations consume
`contracts/structural-engineering/conformance/wp10-vectors.json`.

## Request and optional evidence

An import request names the expected source/version/model revision, project,
members, selected result sources, result kinds, stations, required provenance,
request identity, and UTC deadline. Member and station scope use tagged modes:
an empty array means all only with `all_beams` or `all_available`; `explicit`
requires at least one identity.

Process identity and model-file SHA-256 are explicit optional evidence records.
`supplied` carries a non-empty value and no reason. `not_requested`,
`unavailable`, and `not_applicable` carry no value and a non-empty reason. A
missing JSON key never silently acquires one of those meanings.

A normalized result selection must cite a corresponding raw selection record.
Both readers check the recorded kind, name and explicit boolean selection.
Structured records also bind the selection ID and source case or combination
ID. Contradictory selection evidence returns `ETABS.SELECTION_UNPROVED` and
withholds the snapshot.

## Raw evidence and normalized snapshot

The embedded raw capture retains:

- acquisition, model, analysis, and result-epoch identities;
- the original length, force, moment, stress, and mass-density units;
- ordered raw records for metadata, points, materials, sections, members, load
  cases, load combinations, result selections, and stations;
- every force row in source order, including object and element stations,
  case/combination, step type/number, and signed P/V2/V3/T/M2/M3 values;
- a chained started/returned ledger for getter calls, including method,
  signature authority, argument digest, return code, raw shape, and UTC time.

The normalized snapshot uses mm, kN, kNm, N/mm², and kg/m³ and retains the
original unit record plus positive one-time conversion factors. It includes
right-handed member axes, the source-to-common transform, physical top/left
faces, point geometry, material and section properties, section assignment
kind, auto-select identity when applicable, modifiers, offsets, releases,
analysis elements, load definitions, selections, and stations in physical,
object, and element coordinates.

Each action row is one concurrent source row; components are never assembled
from unrelated maxima. It binds the member/object/element, station, selected
case or combination, step, action basis, six converted signed components,
getter signature/call, source-row ordinal, concurrency basis, and raw evidence.

Every raw model record and force row appears exactly once in the disposition
ledger as `accepted`, `approved_exclusion`, or `blocked`. Accepted rows bind a
canonical identity. An approved exclusion requires a reason and approval
reference. Any blocked row prevents snapshot acceptance.

## Determinism and result states

Identity-bearing arrays are unique and sorted; force rows retain source ordinal
order. Canonicalization is PF4 compact UTF-8 JSON: object keys sort
lexicographically, arrays preserve declared order, enum values are strings,
numbers are finite, negative zero serializes as `0`, integer-valued floats
serialize as integers, and non-ASCII text remains unescaped UTF-8. The
record, call-ledger, raw-capture, action-row, and snapshot hashes exclude only
their own derived identity/digest fields.

String canonicalization escapes JSON quotation marks, reverse solidus, and
U+0000–U+001F controls only. Other valid Unicode scalar values, including
U+2028 and U+2029, remain literal UTF-8 in both runtimes.

Successful replay reports `completed`, `applicable`, `not_evaluated`,
`complete_for_scope`, `current`, and `unreviewed`. Schema or hash failure is
`rejected_input` and `unbound`. Unresolved units, axes, mapping, selection,
result epoch, or row disposition is a completed acquisition fenced as partial
and current. An incomplete or discontinuous getter ledger is
`transaction_uncertain`, `not_run`, partial, and unbound. Non-success results
never expose a snapshot.

## Boundary

Offline replay proves the integrity and internal consistency of the supplied
portable artifact. It does not prove compatibility with an installed ETABS
version, repeat a structural analysis, mutate a model, validate the vendor's
analysis method, optimize a beam, approve engineering, import a workbook, or
issue a report. Those responsibilities remain with later explicitly gated
packets and existing design/report operations.


### Portable model and station evidence

The readers check the retained record kind and the normalized point,
material and section values against the source fields, using the declared
conversion for structured records. The older flattened records supply
coordinates in metres, modulus in MPa and section dimensions in metres.
Where those records omit a property, the reader checks the recorded subset.
Station distance and ratio must agree with the member reference line.
The structured capture also binds station coordinates to its raw element
extent and end offsets. Combination dependencies must be acyclic. Raw model
and force IDs share one disposition namespace and each ID must be unique.
