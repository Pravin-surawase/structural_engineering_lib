# SPDX-License-Identifier: MIT
"""Host-free validation and deterministic replay of analysis snapshots."""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import math
import struct
import zlib
from collections.abc import Iterable, Mapping
from enum import StrEnum
from graphlib import CycleError, TopologicalSorter
from typing import Any, Literal

from pydantic import ValidationError

from structural_lib.core.analysis_snapshot import (
    ActionBasis,
    AnalysisCaseStatus,
    AnalysisSnapshotV1,
    CallEffect,
    CallStage,
    CombinationKind,
    EtabsImportRequestV1,
    EtabsSnapshotResultV1,
    LoadCaseKind,
    RawModelRecordKind,
    RawModelRecordV1,
    ResultSelectionKind,
    RowDisposition,
    SnapshotAxisV1,
    SnapshotDiagnosticV1,
    SnapshotMaterialV1,
    SnapshotMemberV1,
    SnapshotOperationState,
    SnapshotPointV1,
    SnapshotProvenanceV1,
    SnapshotStationV1,
)

CANONICALIZATION_VERSION = "pf4-canonical-json-v1"
MAXIMUM_SNAPSHOT_BYTES = 25_000_000
SNAPSHOT_TRANSPORT_SCHEMA = "structural.analysis_snapshot_gzip/v1"
SNAPSHOT_TRANSPORT_HEADER = b"STRUCTSNAP-GZIP-1\n"
SNAPSHOT_ROWS_TRANSPORT_HEADER = b"STRUCTSNAP-ROWS-1\n"
MAXIMUM_TRANSPORT_BYTES = 64 * 1024 * 1024
MAXIMUM_EXPANDED_SNAPSHOT_BYTES = 256 * 1024 * 1024
# WP10 source units from the ETABS normalizer and shared conformance vectors,
# together with the canonical units for already-normalized source quantities.
_SOURCE_UNIT_FACTORS = (
    ("length", "length_to_mm", {"m": 1000.0, "mm": 1.0}),
    ("force", "force_to_kn", {"N": 0.001, "kN": 1.0}),
    ("moment", "moment_to_knm", {"N.m": 0.001, "kNm": 1.0}),
    ("stress", "stress_to_n_per_mm2", {"kN/m2": 0.001, "MPa": 1.0, "N/mm2": 1.0}),
    ("mass_density", "mass_density_to_kg_per_m3", {"kN*s2/m4": 1000.0, "kg/m3": 1.0}),
)
# Frozen rows-1 wire columns. Containers and all raw source evidence remain objects;
# only these repeated leaf records replace property names with positional columns.
_PACKED_ACTION_COLUMNS = (
    "action_basis",
    "analysis_element_id",
    "force_unit",
    "m2_knm",
    "m3_knm",
    "member_id",
    "moment_unit",
    "object_id",
    "output_case_name",
    "p_kn",
    "provenance",
    "row_id",
    "selection_id",
    "source_row_id",
    "station_id",
    "step_number",
    "step_type",
    "t_knm",
    "v2_kn",
    "v3_kn",
)
_PACKED_STATION_COLUMNS = (
    "analysis_element_id",
    "element_station_mm",
    "evidence_reference",
    "member_id",
    "normalized_ratio",
    "object_id",
    "object_station_mm",
    "physical_station_mm",
    "side",
    "station_id",
)
_PACKED_DISPOSITION_COLUMNS = (
    "approval_reference",
    "canonical_id",
    "diagnostic_codes",
    "disposition",
    "reason_code",
    "record_kind",
    "source_record_id",
)
_PACKED_RAW_FORCE_COLUMNS = (
    "analysis_element_id",
    "element_station",
    "m2",
    "m3",
    "object_id",
    "object_station",
    "output_case_name",
    "p",
    "source_row_id",
    "source_row_index",
    "step_number",
    "step_type",
    "t",
    "v2",
    "v3",
)
_PACKED_PROVENANCE_COLUMNS = (
    "call_id",
    "concurrency_basis",
    "evidence_reference",
    "getter_method",
    "signature_authority_sha256",
    "source_row_index",
)
_PROVENANCE = SnapshotProvenanceV1(
    source_references=(
        "PF4 engineering semantic model",
        "PF8 portable analysis snapshot contract",
        "WP10-01 shared conformance fixture",
    ),
    limitations=(
        "Offline validation proves portable evidence integrity, not live ETABS compatibility.",
        "Snapshot acceptance is not structural analysis validation or engineering approval.",
    ),
)


class _DuplicateKeyError(ValueError):
    pass


def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise _DuplicateKeyError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    raise ValueError(f"non-finite JSON number: {value}")


def _plain(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return _plain(value.model_dump(mode="json"))
    if isinstance(value, StrEnum):
        return value.value
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [_plain(item) for item in value]
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("canonical snapshot numbers must be finite")
        if value == 0:
            return 0
        if value.is_integer() and abs(value) <= 9_007_199_254_740_991:
            return int(value)
    return value


def canonical_snapshot_json_bytes(value: Any) -> bytes:
    """Return compact PF4 canonical JSON for a portable snapshot value."""

    return json.dumps(
        _plain(value),
        ensure_ascii=False,
        allow_nan=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")


def _sha256(value: Any) -> str:
    return hashlib.sha256(canonical_snapshot_json_bytes(value)).hexdigest()


def _hash_basis(value: Any, *excluded: str) -> dict[str, Any]:
    payload = dict(_plain(value))
    for key in excluded:
        payload.pop(key, None)
    return payload


def call_record_sha256(record: Any) -> str:
    return _sha256(_hash_basis(record, "record_sha256"))


def call_ledger_sha256(ledger: Any) -> str:
    return _sha256(_hash_basis(ledger, "ledger_sha256"))


def raw_capture_sha256(capture: Any) -> str:
    return _sha256(_hash_basis(capture, "raw_capture_id", "raw_capture_sha256"))


def analysis_snapshot_sha256(snapshot: AnalysisSnapshotV1) -> str:
    return _sha256(_hash_basis(snapshot, "snapshot_id", "snapshot_sha256"))


def analysis_action_row_id(row: Any) -> str:
    digest = _sha256(_hash_basis(row, "row_id"))
    return f"analysis_action_row_id:{CANONICALIZATION_VERSION}:{digest}"


def canonical_analysis_snapshot_json(snapshot: AnalysisSnapshotV1) -> str:
    """Serialize a validated snapshot deterministically, including identities."""

    return canonical_snapshot_json_bytes(snapshot).decode("utf-8")


def parse_etabs_import_request_json(payload: str | bytes) -> EtabsImportRequestV1:
    """Parse one strict portable AO16 request without contacting a host."""

    text = _checked_json_text(payload)
    _decode_json(text)
    return EtabsImportRequestV1.model_validate_json(text)


def _checked_json_text(payload: str | bytes) -> str:
    if isinstance(payload, bytes):
        if len(payload) > MAXIMUM_SNAPSHOT_BYTES:
            raise ValueError("snapshot JSON exceeds the portable size limit")
        return payload.decode("utf-8")
    encoded = payload.encode("utf-8")
    if len(encoded) > MAXIMUM_SNAPSHOT_BYTES:
        raise ValueError("snapshot JSON exceeds the portable size limit")
    return payload


def _decode_json(text: str) -> dict[str, Any]:
    value = json.loads(
        text,
        object_pairs_hook=_reject_duplicate_keys,
        parse_constant=_reject_constant,
    )
    if not isinstance(value, dict):
        raise ValueError("snapshot JSON root must be an object")
    return value


def _diagnostic(
    code: str, path: str, message: str, remediation: str
) -> SnapshotDiagnosticV1:
    return SnapshotDiagnosticV1(
        code=code,
        severity="error",
        field_or_location=path,
        message=message,
        remediation=remediation,
    )


def _result(
    *,
    state: SnapshotOperationState,
    execution: Literal[
        "completed", "rejected_input", "not_run", "software_error", "cancelled"
    ],
    completeness: Literal["complete_for_scope", "partial"],
    freshness: Literal["current", "stale", "unbound"],
    diagnostic: SnapshotDiagnosticV1 | None,
    snapshot: AnalysisSnapshotV1 | None = None,
    provenance: SnapshotProvenanceV1 = _PROVENANCE,
) -> EtabsSnapshotResultV1:
    return EtabsSnapshotResultV1(
        operation_state=state,
        execution=execution,
        applicability="applicable" if snapshot is not None else "unknown",
        engineering="not_evaluated",
        completeness=completeness,
        freshness=freshness,
        approval="unreviewed",
        request_id=None,
        snapshot=snapshot,
        diagnostics=() if diagnostic is None else (diagnostic,),
        provenance=provenance,
    )


def _rejected(
    code: str, path: str, message: str, remediation: str
) -> EtabsSnapshotResultV1:
    return _result(
        state=SnapshotOperationState.PREFLIGHT_REJECTED,
        execution="rejected_input",
        completeness="partial",
        freshness="unbound",
        diagnostic=_diagnostic(code, path, message, remediation),
    )


def _blocked(
    code: str,
    path: str,
    message: str,
    remediation: str,
    *,
    freshness: Literal["current", "stale", "unbound"] = "current",
) -> EtabsSnapshotResultV1:
    return _result(
        state=SnapshotOperationState.FENCED,
        execution="completed",
        completeness="partial",
        freshness=freshness,
        diagnostic=_diagnostic(code, path, message, remediation),
    )


def _uncertain(
    code: str, path: str, message: str, remediation: str
) -> EtabsSnapshotResultV1:
    return _result(
        state=SnapshotOperationState.TRANSACTION_UNCERTAIN,
        execution="not_run",
        completeness="partial",
        freshness="unbound",
        diagnostic=_diagnostic(code, path, message, remediation),
    )


def parse_analysis_snapshot_json(payload: str | bytes) -> EtabsSnapshotResultV1:
    """Strictly decode and validate a captured snapshot with no host access."""

    try:
        text = _checked_json_text(payload)
        _decode_json(text)
        snapshot = AnalysisSnapshotV1.model_validate_json(text)
    except (UnicodeDecodeError, ValueError, ValidationError) as exc:
        return _rejected(
            "INPUT.SCHEMA",
            "$",
            f"The portable snapshot does not match the strict version-1 schema: {exc}",
            "Correct the required fields, enum tokens, value types, and unknown fields.",
        )
    return validate_analysis_snapshot(snapshot)


def parse_analysis_snapshot_transport(payload: bytes) -> EtabsSnapshotResultV1:
    """Replay the versioned gzip transport with bounded expansion and unchanged v1 validation.

    These are transport admission ceilings; they do not assert PF9 performance.
    The legacy uncompressed JSON input limit remains unchanged.
    """
    try:
        compact = payload.startswith(SNAPSHOT_ROWS_TRANSPORT_HEADER)
        if len(payload) > MAXIMUM_TRANSPORT_BYTES or not (
            compact or payload.startswith(SNAPSHOT_TRANSPORT_HEADER)
        ):
            raise ValueError("unsupported or oversized snapshot transport")
        with gzip.GzipFile(
            fileobj=io.BytesIO(payload[len(SNAPSHOT_TRANSPORT_HEADER) :])
        ) as reader:
            expanded = reader.read(MAXIMUM_EXPANDED_SNAPSHOT_BYTES + 1)
        if len(expanded) > MAXIMUM_EXPANDED_SNAPSHOT_BYTES:
            raise ValueError("expanded snapshot exceeds its bounded byte limit")
        crc, size = struct.unpack("<II", payload[-8:])
        if crc != zlib.crc32(expanded) or size != len(expanded):
            raise ValueError(
                "snapshot requires one complete gzip member with its matching footer"
            )
        text = expanded.decode("utf-8")
        document = _decode_json(text)
        if compact:
            _expand_snapshot_rows(document)
            # Strict JSON-mode validation preserves the original enum/type rules.
            # The bounded wire payload is decoded into the identical logical v1 records.
            text = json.dumps(
                document, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            )
        del document, expanded
        snapshot = AnalysisSnapshotV1.model_validate_json(text)
        if len(snapshot.members) > 1000 or len(snapshot.action_rows) > 100_000:
            raise ValueError(
                "snapshot exceeds the transport member or action-row limit"
            )
    except (
        OSError,
        EOFError,
        UnicodeDecodeError,
        ValueError,
        ValidationError,
        zlib.error,
    ) as exc:
        return _rejected(
            "INPUT.SCHEMA",
            "$",
            f"The compressed snapshot does not match its bounded v1 schema: {exc}",
            "Restore a complete supported snapshot within the transport limits.",
        )
    return validate_analysis_snapshot(snapshot)


def _expand_snapshot_rows(document: dict[str, Any]) -> None:
    def row(value: Any, columns: tuple[str, ...]) -> dict[str, Any]:
        if not isinstance(value, list) or len(value) != len(columns):
            raise ValueError(
                f"a rows-1 record requires exactly {len(columns)} positional columns"
            )
        return dict(zip(columns, value, strict=True))

    def collection(
        container: Any, name: str, columns: tuple[str, ...]
    ) -> list[dict[str, Any]]:
        if not isinstance(container, dict) or not isinstance(container.get(name), list):
            raise ValueError(f"rows-1 requires a complete {name} array")
        result = [row(value, columns) for value in container[name]]
        container[name] = result
        return result

    actions = collection(document, "action_rows", _PACKED_ACTION_COLUMNS)
    for action in actions:
        action["provenance"] = row(action["provenance"], _PACKED_PROVENANCE_COLUMNS)
    collection(document, "stations", _PACKED_STATION_COLUMNS)
    collection(document.get("row_ledger"), "rows", _PACKED_DISPOSITION_COLUMNS)
    collection(document.get("raw_capture"), "force_rows", _PACKED_RAW_FORCE_COLUMNS)


def _ids(values: Iterable[Any], attribute: str) -> list[str]:
    return [str(getattr(value, attribute)) for value in values]


def _unique_ordered(values: Iterable[Any], attribute: str) -> bool:
    ids = _ids(values, attribute)
    return len(ids) == len(set(ids)) and ids == sorted(ids)


def _vector(value: Any) -> tuple[float, float, float]:
    return (value.x, value.y, value.z)


def _dot(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


def _cross(
    a: tuple[float, float, float], b: tuple[float, float, float]
) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _valid_axes(axis: Any, tolerance: float = 1e-9) -> bool:
    vectors = (_vector(axis.e1), _vector(axis.e2), _vector(axis.e3))
    if any(abs(_dot(item, item) - 1) > tolerance for item in vectors):
        return False
    if any(
        abs(_dot(vectors[i], vectors[j])) > tolerance
        for i in range(3)
        for j in range(i + 1, 3)
    ):
        return False
    if any(
        abs(a - b) > tolerance
        for a, b in zip(_cross(vectors[0], vectors[1]), vectors[2], strict=True)
    ):
        return False
    rows = (
        axis.source_to_common.row_1,
        axis.source_to_common.row_2,
        axis.source_to_common.row_3,
    )
    if any(abs(_dot(item, item) - 1) > tolerance for item in rows):
        return False
    if any(
        abs(_dot(rows[i], rows[j])) > tolerance
        for i in range(3)
        for j in range(i + 1, 3)
    ):
        return False
    return all(
        abs(a - b) <= tolerance
        for a, b in zip(_cross(rows[0], rows[1]), rows[2], strict=True)
    )


def _validate_ledger(snapshot: AnalysisSnapshotV1) -> EtabsSnapshotResultV1 | None:
    ledger = snapshot.raw_capture.call_ledger
    records = ledger.records
    if (
        ledger.operation_id != snapshot.source_identity.acquisition_id
        or ledger.operation_id != snapshot.raw_capture.acquisition_id
    ):
        return _uncertain(
            "ETABS.LEDGER_UNFINALIZED",
            "raw_capture.call_ledger.operation_id",
            "The call ledger is not bound to the acquisition.",
            "Retain the exact acquisition identity in every call record and ledger.",
        )
    if ledger.record_count != len(records) or tuple(
        record.sequence for record in records
    ) != tuple(range(1, len(records) + 1)):
        return _uncertain(
            "ETABS.LEDGER_UNFINALIZED",
            "raw_capture.call_ledger.records",
            "The call ledger is truncated or has a sequence gap.",
            "Retain every started and returned record in sequence.",
        )
    previous: str | None = None
    pending: str | None = None
    for record in records:
        if (
            record.operation_id != ledger.operation_id
            or record.effect is not CallEffect.GETTER
        ):
            return _uncertain(
                "ETABS.LEDGER_UNFINALIZED",
                "raw_capture.call_ledger.records",
                "The call ledger contains an unbound or non-getter call.",
                "Capture getter-only calls under the same operation identity.",
            )
        if record.previous_record_sha256 != previous:
            return _uncertain(
                "ETABS.LEDGER_UNFINALIZED",
                "raw_capture.call_ledger.records",
                "The call-ledger chain is discontinuous.",
                "Preserve the previous record hash for every call stage.",
            )
        if record.stage is CallStage.STARTED:
            if pending is not None:
                return _uncertain(
                    "ETABS.LEDGER_UNFINALIZED",
                    "raw_capture.call_ledger.records",
                    "A second call started before the first returned.",
                    "Close each getter record before starting the next call.",
                )
            pending = record.call_id
        elif pending != record.call_id or record.return_code != 0:
            return _uncertain(
                "ETABS.LEDGER_UNFINALIZED",
                "raw_capture.call_ledger.records",
                "A getter did not return successfully against its started call.",
                "Retain the exact paired successful getter result.",
            )
        else:
            pending = None
        previous = record.record_sha256
    if pending is not None or ledger.head_record_sha256 != previous:
        return _uncertain(
            "ETABS.LEDGER_UNFINALIZED",
            "raw_capture.call_ledger",
            "The call ledger has an unmatched start or incorrect head.",
            "Finalize the durable getter ledger before normalization.",
        )
    for record in records:
        if call_record_sha256(record) != record.record_sha256:
            return _uncertain(
                "ETABS.LEDGER_INVALID",
                "raw_capture.call_ledger.records",
                "A call-record digest does not match its canonical payload.",
                "Reject or recapture the tampered call ledger.",
            )
    if call_ledger_sha256(ledger) != ledger.ledger_sha256:
        return _uncertain(
            "ETABS.LEDGER_INVALID",
            "raw_capture.call_ledger.ledger_sha256",
            "The call-ledger digest does not match its canonical payload.",
            "Reject or recapture the tampered call ledger.",
        )
    return None


def _validate_source(snapshot: AnalysisSnapshotV1) -> EtabsSnapshotResultV1 | None:
    source = snapshot.source_identity
    raw = snapshot.raw_capture
    for name in (
        "acquisition_id",
        "model_revision_id",
        "analysis_revision_id",
        "result_epoch_id",
    ):
        if getattr(source, name) != getattr(raw, name):
            return _blocked(
                "ETABS.IDENTITY_DRIFT",
                f"source_identity.{name}",
                "Source and raw-capture identities disagree.",
                "Reacquire one internally consistent source artifact.",
                freshness="unbound",
            )
    if (
        source.raw_capture_id != raw.raw_capture_id
        or source.raw_capture_sha256 != raw.raw_capture_sha256
    ):
        return _blocked(
            "ETABS.IDENTITY_DRIFT",
            "source_identity.raw_capture_id",
            "The snapshot does not bind its embedded raw capture.",
            "Bind the exact raw artifact id and digest.",
            freshness="unbound",
        )
    freshness = snapshot.freshness
    if freshness.state != "current" or any(
        getattr(freshness, name) != getattr(source, name)
        for name in ("model_revision_id", "analysis_revision_id", "result_epoch_id")
    ):
        return _blocked(
            "ETABS.RESULT_EPOCH_INVALID",
            "freshness",
            "The normalized snapshot is stale or bound to another analysis/result epoch.",
            "Acquire current completed results and rebuild the snapshot.",
            freshness="unbound" if freshness.state == "unbound" else "stale",
        )
    if snapshot.metadata.analysis_status is not AnalysisCaseStatus.FINISHED:
        return _blocked(
            "ETABS.RESULT_EPOCH_INVALID",
            "metadata.analysis_status",
            "The source analysis is not recorded as finished.",
            "Select a completed result epoch before acquisition.",
        )
    selection_ids = _ids(snapshot.result_selections, "selection_id")
    if freshness.selection_ids != tuple(selection_ids):
        return _blocked(
            "ETABS.SELECTION_UNPROVED",
            "freshness.selection_ids",
            "Freshness does not bind the complete selected-result set.",
            "Retain the ordered selected-result identities.",
        )
    if any(not item.selected_for_output for item in snapshot.result_selections):
        return _blocked(
            "ETABS.SELECTION_UNPROVED",
            "result_selections",
            "A declared result source was not selected for output.",
            "Stop before force acquisition when selection is absent.",
        )
    if any(
        item.result_epoch_id != source.result_epoch_id
        for item in snapshot.result_selections
    ):
        return _blocked(
            "ETABS.RESULT_EPOCH_INVALID",
            "result_selections",
            "A selected result belongs to another result epoch.",
            "Reacquire selections and results under one epoch.",
            freshness="stale",
        )
    return None


def _validate_units_axes(snapshot: AnalysisSnapshotV1) -> EtabsSnapshotResultV1 | None:
    units = snapshot.units
    if units.original_source_units != snapshot.raw_capture.source_units:
        return _blocked(
            "UNITS.INVALID",
            "units.original_source_units",
            "Snapshot and raw-capture source units differ.",
            "Record source units once and apply the declared conversion once.",
        )
    if (
        _sha256(units.original_source_units)
        != snapshot.normalization.source_units_sha256
    ):
        return _blocked(
            "UNITS.INVALID",
            "normalization.source_units_sha256",
            "The normalization record does not bind the source units.",
            "Hash the exact original unit record before conversion.",
        )
    for quantity, factor_field, factors in _SOURCE_UNIT_FACTORS:
        source_unit = getattr(units.original_source_units, quantity)
        expected = factors.get(source_unit)
        if expected is None:
            return _blocked(
                "UNITS.INVALID",
                f"units.original_source_units.{quantity}",
                f"Unsupported source {quantity} unit {source_unit!r}.",
                "Use a supported source-unit label.",
            )
        actual = getattr(units.conversion_to_canonical, factor_field)
        if actual != expected:
            return _blocked(
                "UNITS.INVALID",
                f"units.conversion_to_canonical.{factor_field}",
                f"Source unit {source_unit!r} requires factor {expected:g}; got {actual:g}.",
                "Rebuild the snapshot using the declared source units.",
            )
    if not all(_valid_axes(axis) for axis in snapshot.axes):
        return _blocked(
            "AXIS.UNRESOLVED",
            "axes",
            "An axis or source-to-common transform is not orthonormal and right-handed.",
            "Resolve axes and physical faces from retained geometry evidence.",
        )
    return None


def _raw_fields(record: RawModelRecordV1) -> dict[str, Any]:
    data = record.fields.get("data", record.fields)
    return data if isinstance(data, dict) else {}


def _raw_number(value: Any) -> float:
    if type(value) in (int, float):
        try:
            return float(value)
        except OverflowError:
            pass
    return math.nan


def _matches_raw(
    fields: dict[str, Any],
    identities: tuple[tuple[str, str], ...],
    measurements: tuple[tuple[str, float | None, float], ...],
) -> bool:
    return all(fields.get(key) == expected for key, expected in identities) and all(
        expected is not None
        and math.isclose(
            _raw_number(fields.get(key)) * factor, expected, rel_tol=1e-12, abs_tol=1e-9
        )
        for key, expected, factor in measurements
    )


def _validate_model_facts(
    snapshot: AnalysisSnapshotV1, raw_by_id: dict[str, RawModelRecordV1]
) -> EtabsSnapshotResultV1 | None:
    conversion = snapshot.units.conversion_to_canonical
    length = conversion.length_to_mm
    sources = {item.material_id: item.source_name for item in snapshot.materials}
    for kind, items in (
        (RawModelRecordKind.POINT, snapshot.points),
        (RawModelRecordKind.MATERIAL, snapshot.materials),
        (RawModelRecordKind.SECTION, snapshot.sections),
        (RawModelRecordKind.MEMBER, snapshot.axes),
    ):
        for item in items:
            raw = raw_by_id[item.evidence_reference]
            data = _raw_fields(raw)
            structured = "data" in raw.fields
            if raw.record_kind is not kind or not data:
                matches = False
            elif isinstance(item, SnapshotAxisV1):
                matches = True
            else:
                identities: tuple[tuple[str, str], ...] = (("name", item.source_name),)
                measurements: tuple[tuple[str, float | None, float], ...]
                if isinstance(item, SnapshotPointV1):
                    if structured:
                        identities += (("id", item.point_id), ("story", item.story_id))
                    measurements = tuple(
                        (
                            key if structured else f"{key}_m",
                            value,
                            length if structured else 1000.0,
                        )
                        for key, value in zip(
                            ("x", "y", "z"),
                            (item.x_mm, item.y_mm, item.z_mm),
                            strict=True,
                        )
                    )
                elif isinstance(item, SnapshotMaterialV1):
                    if structured:
                        identities += (("id", item.material_id),)
                        measurements = (
                            (
                                "elastic_modulus",
                                item.elastic_modulus_n_per_mm2,
                                conversion.stress_to_n_per_mm2,
                            ),
                            ("poisson_ratio", item.poisson_ratio, 1.0),
                            (
                                "mass_density",
                                item.mass_density_kg_per_m3,
                                conversion.mass_density_to_kg_per_m3,
                            ),
                        )
                    else:
                        measurements = (
                            (
                                "elastic_modulus_mpa",
                                item.elastic_modulus_n_per_mm2,
                                1.0,
                            ),
                        )
                elif structured:
                    identities += (
                        ("id", item.section_id),
                        ("material_id", item.material_id),
                    )
                    measurements = (
                        ("width", item.width_mm, length),
                        ("depth", item.depth_mm, length),
                        ("area", item.area_mm2, length**2),
                        ("torsion", item.torsional_constant_mm4, length**4),
                        ("inertia2", item.inertia_2_mm4, length**4),
                        ("inertia3", item.inertia_3_mm4, length**4),
                    )
                else:
                    identities += (("material", sources.get(item.material_id, "")),)
                    measurements = (
                        (
                            ("width_m", item.width_mm, 1000.0),
                            ("depth_m", item.depth_mm, 1000.0),
                        )
                        if item.width_mm is not None
                        else ()
                    )
                matches = _matches_raw(data, identities, measurements)
            if not matches:
                return _blocked(
                    "ETABS.MAPPING_UNRESOLVED",
                    f"raw_capture.model_records[{item.evidence_reference}]",
                    "A normalized model fact does not match the retained record kind or values.",
                    "Retain the supported raw model fields and normalize each value from that record.",
                )
    return None


def _station_matches_source(
    station: SnapshotStationV1,
    member: SnapshotMemberV1,
    points: dict[str, SnapshotPointV1],
    raw_station: RawModelRecordV1,
    raw_member: RawModelRecordV1,
    length_factor: float,
) -> bool:
    i, j = points[member.point_i_id], points[member.point_j_id]
    length = math.dist((i.x_mm, i.y_mm, i.z_mm), (j.x_mm, j.y_mm, j.z_mm))
    distance = station.object_station_mm
    tolerance_mm = 1e-8 * length_factor
    if (
        not math.isfinite(length)
        or length <= 0
        or not member.offsets.end_i_mm - tolerance_mm
        <= distance
        <= length - member.offsets.end_j_mm + tolerance_mm
        or not math.isclose(
            station.physical_station_mm, distance, rel_tol=0, abs_tol=tolerance_mm
        )
        or not math.isclose(
            station.normalized_ratio, distance / length, rel_tol=0, abs_tol=1e-12
        )
        or raw_station.record_kind is not RawModelRecordKind.STATION
    ):
        return False
    data = _raw_fields(raw_station)
    if "data" not in raw_station.fields:
        return station.element_station_mm <= length + tolerance_mm and _matches_raw(
            data,
            (("object", station.object_id), ("element", station.analysis_element_id)),
            (
                ("object_station_m", distance, 1000.0),
                ("element_station_m", station.element_station_mm, 1000.0),
            ),
        )

    if not _matches_raw(
        data,
        (
            ("id", station.station_id),
            ("member_id", station.member_id),
            ("object_id", station.object_id),
            ("element_id", station.analysis_element_id),
        ),
        (
            ("object_station", distance, length_factor),
            ("element_station", station.element_station_mm, length_factor),
        ),
    ):
        return False

    member_fields = _raw_fields(raw_member)
    elements = member_fields.get("elements")
    if not isinstance(elements, list):
        return False
    element = next(
        (
            item
            for item in elements
            if isinstance(item, dict) and item.get("id") == station.analysis_element_id
        ),
        {},
    )
    start = _raw_number(element.get("relative_i"))
    end = _raw_number(element.get("relative_j"))
    return (
        0 <= start < end <= 1
        and _matches_raw(
            member_fields,
            (("id", member.member_id), ("object_id", member.object_id)),
            (
                ("end_offset_i", member.offsets.end_i_mm, length_factor),
                ("end_offset_j", member.offsets.end_j_mm, length_factor),
            ),
        )
        and station.element_station_mm <= (end - start) * length + tolerance_mm
        and math.isclose(
            start * length + station.element_station_mm,
            distance,
            rel_tol=0,
            abs_tol=tolerance_mm,
        )
    )


def _validate_mapping(snapshot: AnalysisSnapshotV1) -> EtabsSnapshotResultV1 | None:
    ordered = (
        (snapshot.axes, "axis_id"),
        (snapshot.points, "point_id"),
        (snapshot.materials, "material_id"),
        (snapshot.sections, "section_id"),
        (snapshot.members, "member_id"),
        (snapshot.load_cases, "case_id"),
        (snapshot.load_combinations, "combination_id"),
        (snapshot.result_selections, "selection_id"),
        (snapshot.stations, "station_id"),
        (snapshot.action_rows, "row_id"),
    )
    if any(not _unique_ordered(values, key) for values, key in ordered):
        return _blocked(
            "SNAPSHOT.ORDER_INVALID",
            "$",
            "Portable arrays must have unique identities in deterministic order.",
            "Sort each identity-bearing collection before serialization.",
        )
    raw_model = snapshot.raw_capture.model_records
    if [record.source_record_id for record in raw_model] != sorted(
        record.source_record_id for record in raw_model
    ):
        return _blocked(
            "SNAPSHOT.ORDER_INVALID",
            "raw_capture.model_records",
            "Raw model records are not deterministically ordered.",
            "Sort raw model records by source_record_id.",
        )
    raw_forces = snapshot.raw_capture.force_rows
    if [(row.source_row_index, row.source_row_id) for row in raw_forces] != sorted(
        (row.source_row_index, row.source_row_id) for row in raw_forces
    ):
        return _blocked(
            "SNAPSHOT.ORDER_INVALID",
            "raw_capture.force_rows",
            "Raw force rows are not in source order.",
            "Preserve source-row ordinal then identity order.",
        )
    required_kinds = set(RawModelRecordKind)
    if not snapshot.load_combinations:
        required_kinds.remove(RawModelRecordKind.LOAD_COMBINATION)
    if {record.record_kind for record in raw_model} != required_kinds:
        return _blocked(
            "ETABS.MAPPING_UNRESOLVED",
            "raw_capture.model_records",
            "The raw capture omits a required model-fact record kind.",
            "Capture metadata, geometry, assignments, cases, combinations, selections, and stations.",
        )
    raw_by_id = {record.source_record_id: record for record in raw_model}
    evidence_values = [snapshot.metadata.evidence_reference]
    for values in (
        snapshot.axes,
        snapshot.points,
        snapshot.materials,
        snapshot.sections,
        snapshot.members,
        snapshot.load_cases,
        snapshot.load_combinations,
        snapshot.result_selections,
        snapshot.stations,
    ):
        evidence_values.extend(item.evidence_reference for item in values)
    if any(value not in raw_by_id for value in evidence_values):
        return _blocked(
            "ETABS.MAPPING_UNRESOLVED",
            "$",
            "A normalized model fact lacks a retained raw-record reference.",
            "Bind every normalized fact to one raw model record.",
        )
    model_issue = _validate_model_facts(snapshot, raw_by_id)
    if model_issue is not None:
        return model_issue
    axes = {item.axis_id: item for item in snapshot.axes}
    points = {item.point_id: item for item in snapshot.points}
    materials = {item.material_id: item for item in snapshot.materials}
    sections = {item.section_id: item for item in snapshot.sections}
    members = {item.member_id: item for item in snapshot.members}
    cases = {item.case_id: item for item in snapshot.load_cases}
    combinations = {item.combination_id: item for item in snapshot.load_combinations}
    selections = {item.selection_id: item for item in snapshot.result_selections}
    stations = {item.station_id: item for item in snapshot.stations}
    for section in snapshot.sections:
        if section.material_id not in materials:
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "sections.material_id",
                "A section material assignment is unresolved.",
                "Retain the assigned material in the same snapshot.",
            )
    for member in snapshot.members:
        if (
            member.point_i_id not in points
            or member.point_j_id not in points
            or member.point_i_id == member.point_j_id
            or member.section_id not in sections
            or member.axis_id not in axes
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "members",
                "A member geometry, section, or axis reference is unresolved.",
                "Retain complete member connectivity and assignments.",
            )
    for combination in snapshot.load_combinations:
        for factor in combination.factors:
            source = (
                cases
                if factor.source_kind is ResultSelectionKind.LOAD_CASE
                else combinations
            )
            if factor.source_id not in source:
                return _blocked(
                    "ETABS.MAPPING_UNRESOLVED",
                    "load_combinations.factors",
                    "A combination factor source is unresolved.",
                    "Retain every referenced case or combination.",
                )
    dependencies = {
        combo.combination_id: tuple(
            factor.source_id
            for factor in combo.factors
            if factor.source_kind is ResultSelectionKind.LOAD_COMBINATION
        )
        for combo in snapshot.load_combinations
    }
    try:
        TopologicalSorter(dependencies).prepare()
    except CycleError:
        return _blocked(
            "ETABS.COMBINATION_CYCLE",
            "load_combinations.factors",
            "A combination depends on itself directly or through other combinations.",
            "Retain an acyclic combination dependency graph.",
        )
    for selection in snapshot.result_selections:
        raw_selection = raw_by_id[selection.evidence_reference]
        data = _raw_fields(raw_selection)
        identities: tuple[tuple[str, str], ...] = (
            ("name", selection.source_name),
            ("kind", selection.kind.value),
        )
        if "data" in raw_selection.fields:
            identities += (
                ("id", selection.selection_id),
                ("source_id", selection.source_id),
            )
        if (
            raw_selection.record_kind is not RawModelRecordKind.RESULT_SELECTION
            or data.get("selected") is not True
            or not _matches_raw(data, identities, ())
        ):
            return _blocked(
                "ETABS.SELECTION_UNPROVED",
                f"result_selections[{selection.selection_id}]",
                "The selected result conflicts with its retained source selection.",
                "Retain the matching selected case or combination from the source capture.",
            )
        source = (
            cases if selection.kind is ResultSelectionKind.LOAD_CASE else combinations
        )
        if selection.source_id not in source:
            return _blocked(
                "ETABS.SELECTION_UNPROVED",
                "result_selections.source_id",
                "A selected case/combination definition is missing.",
                "Retain the selected result definition.",
            )
    for station in snapshot.stations:
        mapped_member = members.get(station.member_id)
        if (
            mapped_member is None
            or station.object_id != mapped_member.object_id
            or station.analysis_element_id not in mapped_member.analysis_element_ids
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "stations",
                "A station's physical/object/element mapping is unresolved.",
                "Resolve all three station identities from retained topology evidence.",
            )
    call_records = snapshot.raw_capture.call_ledger.records
    returned = {
        item.call_id: item for item in call_records if item.stage is CallStage.RETURNED
    }
    raw_rows = {item.source_row_id: item for item in raw_forces}
    conversion = snapshot.units.conversion_to_canonical
    for row in snapshot.action_rows:
        mapped_station = stations.get(row.station_id)
        mapped_selection = selections.get(row.selection_id)
        raw = raw_rows.get(row.source_row_id)
        call = returned.get(row.provenance.call_id)
        if (
            mapped_station is None
            or mapped_selection is None
            or raw is None
            or call is None
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "action_rows",
                "An action row lacks station, selection, raw-row, or getter evidence.",
                "Retain the complete provenance chain for each force row.",
            )
        if (row.member_id, row.object_id, row.analysis_element_id) != (
            mapped_station.member_id,
            mapped_station.object_id,
            mapped_station.analysis_element_id,
        ) or row.action_basis is not mapped_selection.action_basis:
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "action_rows",
                "An action row conflicts with its station or selection mapping.",
                "Normalize from one mapped source row without rewriting identity.",
            )
        raw_identity = (
            raw.object_id,
            raw.analysis_element_id,
            raw.output_case_name,
            raw.step_type,
            raw.step_number,
        )
        normalized_identity = (
            row.object_id,
            row.analysis_element_id,
            row.output_case_name,
            row.step_type,
            row.step_number,
        )
        if (
            raw_identity != normalized_identity
            or row.output_case_name != mapped_selection.source_name
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "action_rows",
                "An action row changes its source object, case, or step identity.",
                "Retain object, element, output case, step type, and step number from one source row.",
            )
        if (
            row.provenance.signature_authority_sha256 != call.signature_authority_sha256
            or row.provenance.source_row_index != raw.source_row_index
            or row.provenance.getter_method != call.method
            or row.provenance.evidence_reference != raw.source_row_id
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "action_rows.provenance",
                "Force provenance conflicts with the raw getter evidence.",
                "Bind the exact returned getter call and source-row ordinal.",
            )
        expected_stations = (
            raw.object_station * conversion.length_to_mm,
            raw.element_station * conversion.length_to_mm,
        )
        actual_stations = (
            mapped_station.object_station_mm,
            mapped_station.element_station_mm,
        )
        if any(
            abs(left - right) > 1e-12
            for left, right in zip(expected_stations, actual_stations, strict=True)
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                "stations",
                "A normalized station conflicts with the retained source row.",
                "Convert object and element station from the same source row exactly once.",
            )
        expected = (
            raw.p * conversion.force_to_kn,
            raw.v2 * conversion.force_to_kn,
            raw.v3 * conversion.force_to_kn,
            raw.t * conversion.moment_to_knm,
            raw.m2 * conversion.moment_to_knm,
            raw.m3 * conversion.moment_to_knm,
        )
        actual = (row.p_kn, row.v2_kn, row.v3_kn, row.t_knm, row.m2_knm, row.m3_knm)
        if any(
            abs(left - right) > 1e-12
            for left, right in zip(expected, actual, strict=True)
        ):
            return _blocked(
                "UNITS.INVALID",
                "action_rows",
                "A normalized force component does not match the one-time source conversion.",
                "Normalize all six signed components from the same raw row.",
            )
        if analysis_action_row_id(row) != row.row_id:
            return _blocked(
                "SNAPSHOT.HASH_MISMATCH",
                "action_rows.row_id",
                "An action-row identity does not match its canonical payload.",
                "Regenerate the row identity from the complete same-row payload.",
            )
    for station in snapshot.stations:
        member = members[station.member_id]
        if not _station_matches_source(
            station,
            member,
            points,
            raw_by_id[station.evidence_reference],
            raw_by_id[member.evidence_reference],
            conversion.length_to_mm,
        ):
            return _blocked(
                "STATION.UNRESOLVED",
                f"stations[{station.station_id}]",
                "The normalized station conflicts with the raw coordinates or member topology.",
                "Retain object and element stations, relative positions and end offsets from the member source.",
            )
    return None


def _validate_row_ledger(snapshot: AnalysisSnapshotV1) -> EtabsSnapshotResultV1 | None:
    ledger = snapshot.row_ledger
    if ledger.blocked_count or any(
        row.disposition is RowDisposition.BLOCKED for row in ledger.rows
    ):
        return _blocked(
            "ETABS.ROW_BLOCKED",
            "row_ledger",
            "At least one required source row is blocked.",
            "Resolve or explicitly approve the row before creating a complete snapshot.",
        )
    source_ids = [
        item.source_record_id for item in snapshot.raw_capture.model_records
    ] + [item.source_row_id for item in snapshot.raw_capture.force_rows]
    ledger_ids = [item.source_record_id for item in ledger.rows]
    if (
        len(source_ids) != len(set(source_ids))
        or len(ledger_ids) != len(set(ledger_ids))
        or set(ledger_ids) != set(source_ids)
    ):
        return _blocked(
            "ETABS.ROW_ACCOUNTING",
            "row_ledger.rows",
            "The row ledger does not account for every raw record exactly once.",
            "Reconcile raw and disposition identities without omission or duplication.",
        )
    action_source_ids = [item.source_row_id for item in snapshot.action_rows]
    if len(action_source_ids) != len(set(action_source_ids)):
        return _blocked(
            "ETABS.ROW_ACCOUNTING",
            "action_rows.source_row_id",
            "More than one canonical action row is bound to the same raw force row.",
            "Bind every raw force row to at most one canonical action row.",
        )
    action_by_source = {
        item.source_row_id: item.row_id for item in snapshot.action_rows
    }
    model_bindings: dict[tuple[RawModelRecordKind, str], list[str]] = {}

    def bind(
        record_kind: RawModelRecordKind,
        evidence_reference: str,
        canonical_id: str,
    ) -> None:
        model_bindings.setdefault((record_kind, evidence_reference), []).append(
            canonical_id
        )

    bind(
        RawModelRecordKind.MODEL_METADATA,
        snapshot.metadata.evidence_reference,
        snapshot.metadata.project_id,
    )
    for point in snapshot.points:
        bind(RawModelRecordKind.POINT, point.evidence_reference, point.point_id)
    for material in snapshot.materials:
        bind(
            RawModelRecordKind.MATERIAL,
            material.evidence_reference,
            material.material_id,
        )
    for section in snapshot.sections:
        bind(RawModelRecordKind.SECTION, section.evidence_reference, section.section_id)
    for member in snapshot.members:
        bind(RawModelRecordKind.MEMBER, member.evidence_reference, member.member_id)
    for case in snapshot.load_cases:
        bind(RawModelRecordKind.LOAD_CASE, case.evidence_reference, case.case_id)
    for combination in snapshot.load_combinations:
        bind(
            RawModelRecordKind.LOAD_COMBINATION,
            combination.evidence_reference,
            combination.combination_id,
        )
    for selection in snapshot.result_selections:
        bind(
            RawModelRecordKind.RESULT_SELECTION,
            selection.evidence_reference,
            selection.selection_id,
        )
    for station in snapshot.stations:
        bind(RawModelRecordKind.STATION, station.evidence_reference, station.station_id)
    expected_model_rows: dict[str, tuple[str, str]] = {}
    for raw in snapshot.raw_capture.model_records:
        matches = model_bindings.get((raw.record_kind, raw.source_record_id), [])
        if len(matches) != 1:
            return _blocked(
                "ETABS.ROW_ACCOUNTING",
                "row_ledger.rows",
                "A raw model row is not bound to exactly one canonical model fact.",
                "Bind each raw model row to one fact of the matching record kind.",
            )
        expected_model_rows[raw.source_record_id] = (
            raw.record_kind.value,
            matches[0],
        )
    for disposition in ledger.rows:
        if disposition.source_record_id in expected_model_rows:
            expected_kind, expected_id = expected_model_rows[
                disposition.source_record_id
            ]
            if (
                disposition.record_kind != expected_kind
                or disposition.disposition is not RowDisposition.ACCEPTED
                or disposition.canonical_id != expected_id
            ):
                return _blocked(
                    "ETABS.ROW_ACCOUNTING",
                    "row_ledger.rows",
                    "An accepted model row is not bound to its canonical kind and identity.",
                    "Bind each accepted raw model row to its matching canonical model fact.",
                )
        elif disposition.source_record_id in action_by_source:
            if (
                disposition.record_kind != "force_row"
                or disposition.disposition is not RowDisposition.ACCEPTED
                or disposition.canonical_id
                != action_by_source[disposition.source_record_id]
            ):
                return _blocked(
                    "ETABS.ROW_ACCOUNTING",
                    "row_ledger.rows",
                    "An accepted action row is not bound to its canonical identity.",
                    "Bind each accepted raw force row to its action-row identity.",
                )
        elif (
            disposition.record_kind != "force_row"
            or disposition.disposition is not RowDisposition.APPROVED_EXCLUSION
        ):
            return _blocked(
                "ETABS.ROW_ACCOUNTING",
                "row_ledger.rows",
                "An accepted raw force row has no canonical action row.",
                "Normalize or explicitly exclude every force row.",
            )
    return None


def _source_demands_match(
    snapshot: AnalysisSnapshotV1, raw: dict[str, RawModelRecordV1]
) -> bool:
    """Check selection definitions and the closure of each selected static case."""
    cases = {case.case_id: case for case in snapshot.load_cases}
    combos = {combo.combination_id: combo for combo in snapshot.load_combinations}
    sources: Mapping[str, Any]
    for case in cases.values():
        record = raw[case.evidence_reference]
        fields = _raw_fields(record)
        structured = "data" in record.fields
        if (
            fields.get("name") != case.source_name
            or fields.get("kind" if structured else "type") != case.case_kind.value
            or fields.get("status") != case.status.value
            or (structured and fields.get("id") != case.case_id)
        ):
            return False
    for combo in combos.values():
        record = raw[combo.evidence_reference]
        fields = _raw_fields(record)
        structured = "data" in record.fields
        if (
            fields.get("name") != combo.source_name
            or fields.get("kind" if structured else "type")
            != combo.combination_kind.value
        ):
            return False
        if structured:
            if fields.get(
                "id"
            ) != combo.combination_id or canonical_snapshot_json_bytes(
                fields.get("factors")
            ) != canonical_snapshot_json_bytes(
                combo.factors
            ):
                return False
        else:
            # The original portable vector has a single literal factor*name.
            # Never evaluate an expression from a source file.
            formula = fields.get("factors")
            if not isinstance(formula, str) or len(combo.factors) != 1:
                return False
            factor = combo.factors[0]
            sources = (
                cases if factor.source_kind is ResultSelectionKind.LOAD_CASE else combos
            )
            multiplier, _, name = formula.partition("*")
            try:
                scale = float(multiplier)
            except ValueError:
                return False
            if (
                scale != factor.scale_factor
                or name != sources[factor.source_id].source_name
            ):
                return False

    visited: set[tuple[ResultSelectionKind, str, bool]] = set()
    for selection in snapshot.result_selections:
        sources = cases if selection.kind is ResultSelectionKind.LOAD_CASE else combos
        if sources[selection.source_id].source_name != selection.source_name:
            return False
        concurrent = selection.action_basis is ActionBasis.STATIC_CONCURRENT
        pending = [(selection.kind, selection.source_id, concurrent)]
        while pending:
            key = pending.pop()
            if key in visited:
                continue
            visited.add(key)
            kind, identifier, static = key
            if kind is ResultSelectionKind.LOAD_CASE:
                case = cases[identifier]
                record = raw[case.evidence_reference]
                if (
                    static
                    and "data" in record.fields
                    and _raw_fields(record).get("initial_case") not in ("", "None")
                ):
                    return False
                if case.status is not AnalysisCaseStatus.FINISHED or (
                    static and case.case_kind is not LoadCaseKind.LINEAR_STATIC
                ):
                    return False
            else:
                combo = combos[identifier]
                if static and combo.combination_kind is not CombinationKind.LINEAR_ADD:
                    return False
                pending.extend(
                    (f.source_kind, f.source_id, static) for f in combo.factors
                )
    return True


def _source_member_matches(
    member: SnapshotMemberV1,
    axis: SnapshotAxisV1,
    record: RawModelRecordV1,
    points: dict[str, SnapshotPointV1],
    section_name: str,
) -> bool:
    data = _raw_fields(record)
    i, j = points[member.point_i_id], points[member.point_j_id]
    delta = (j.x_mm - i.x_mm, j.y_mm - i.y_mm, j.z_mm - i.z_mm)
    length = math.hypot(*delta)
    if (
        not 0 < length < math.inf
        or data.get("label") != member.source_label
        or axis.evidence_reference != member.evidence_reference
        or any(
            abs(d / length - component) > 1e-8
            for d, component in zip(delta, _vector(axis.e1), strict=True)
        )
        or abs(abs(axis.e2.z) - 1) > 1e-8
        or (axis.e2.z > 0) != (axis.physical_top_face == "positive_local_2")
    ):
        return False
    if "data" not in record.fields:
        # The compact WP10 fixture records the angle, but has no element matrices.
        return (
            data.get("object") == member.object_id
            and data.get("section") == section_name
            and _raw_number(data.get("axis_rotation_deg")) == 0
            and axis.e2.z > 0
        )
    if (
        data.get("story") != member.story_id
        or data.get("point_i_id") != member.point_i_id
        or data.get("point_j_id") != member.point_j_id
        or data.get("section_id") != member.section_id
        or data.get("auto_select_list_id") != member.auto_select_list_id
        or data.get("automatic_offsets") is not member.offsets.automatic
        or data.get("rigid_zone_factor") != member.offsets.rigid_zone_factor
        or data.get("modifiers") != list(member.modifiers.model_dump().values())
        or data.get("releases_i") != list(member.releases.end_i.model_dump().values())
        or data.get("releases_j") != list(member.releases.end_j.model_dump().values())
    ):
        return False
    # WP10-04 horizontal frames use matrix columns as local axes in global coordinates.
    left = _cross((0.0, 0.0, 1.0), _vector(axis.e1))
    if (_dot(left, _vector(axis.e3)) > 0) != (
        axis.physical_left_face == "positive_local_3"
    ):
        return False
    matrix = axis.source_to_common
    values = (*matrix.row_1, *matrix.row_2, *matrix.row_3)
    expected = (
        axis.e1.x,
        axis.e2.x,
        axis.e3.x,
        axis.e1.y,
        axis.e2.y,
        axis.e3.y,
        axis.e1.z,
        axis.e2.z,
        axis.e3.z,
    )
    if any(abs(a - b) > 1e-8 for a, b in zip(values, expected, strict=True)):
        return False
    elements = data.get("elements")
    if not isinstance(elements, list) or not all(isinstance(e, dict) for e in elements):
        return False
    if sorted(str(e.get("id")) for e in elements) != sorted(
        member.analysis_element_ids
    ):
        return False
    end = 0.0
    for element in sorted(elements, key=lambda e: _raw_number(e.get("relative_i"))):
        start = _raw_number(element.get("relative_i"))
        if not math.isclose(end, start, rel_tol=0, abs_tol=1e-8):
            return False
        end = _raw_number(element.get("relative_j"))
        transform = element.get("local_to_global")
        if (
            not 0 <= start < end <= 1
            or element.get("object_id") != member.object_id
            or not isinstance(transform, list)
            or len(transform) != 9
            or not all(
                math.isclose(_raw_number(a), b, rel_tol=0, abs_tol=1e-8)
                for a, b in zip(transform, values, strict=True)
            )
        ):
            return False
    return math.isclose(end, 1, rel_tol=0, abs_tol=1e-8)


def _capture_projection_matches(
    snapshot: AnalysisSnapshotV1, metadata: RawModelRecordV1
) -> bool:
    """Reconcile normalized forces with the retained getter, when present."""
    fields = _raw_fields(metadata)
    model = snapshot.metadata
    if fields.get("analysis_status") != model.analysis_status.value:
        return False
    if "data" not in metadata.fields:
        return (
            fields.get("name") == model.model_name
            and fields.get("locked") is model.model_locked
        )
    context, projection = fields.get("context"), fields.get("projection")
    if not isinstance(context, dict) or not isinstance(projection, dict):
        return False
    if (
        context.get("model_name") != model.model_name
        or context.get("project_id") != model.project_id
        or fields.get("model_locked") is not model.model_locked
    ):
        return False
    source = snapshot.source_identity.model_dump(mode="json")
    if any(
        context.get(key) != source[key]
        for key in (
            "adapter_build_id",
            "source_version",
            "model_file_sha256",
            "process_identity",
            "runtime_fingerprint",
        )
    ):
        return False
    materials = context.get("material_classifications")
    if not isinstance(materials, dict) or not all(
        isinstance(materials.get(m.source_name), dict)
        and materials[m.source_name].get("material_kind") == m.material_kind
        for m in snapshot.materials
    ):
        return False
    evidence = projection.get("getter_evidence")
    if not isinstance(evidence, list):
        return False
    getters: dict[str, list[Any]] = {}
    for getter in evidence:
        if not isinstance(getter, dict):
            return False
        if getter.get("operation") != "Results.FrameForce":
            continue
        call_id, columns = getter.get("call_id"), getter.get("outputs")
        if (
            not isinstance(call_id, str)
            or call_id in getters
            or getter.get("csi_return_code") != 0
            or not isinstance(columns, list)
            or len(columns) != 14
            or type(columns[0]) is not int
            or any(not isinstance(c, list) or len(c) != columns[0] for c in columns[1:])
        ):
            return False
        getters[call_id] = columns
    visited: set[tuple[str, int]] = set()
    raw = {r.source_row_id: r for r in snapshot.raw_capture.force_rows}
    for action in snapshot.action_rows:
        row = raw[action.source_row_id]
        key = (action.provenance.call_id, row.source_row_index)
        columns = getters.get(key[0])
        if (
            columns is None
            or key in visited
            or key[1] >= columns[0]
            or action.action_basis is not ActionBasis.STATIC_CONCURRENT
            or row.step_type != "Single Value"
            or row.step_number is not None
        ):
            return False
        visited.add(key)
        if [c[key[1]] for c in columns[1:]] != [
            row.object_id,
            row.object_station,
            row.analysis_element_id,
            row.element_station,
            row.output_case_name,
            row.step_type,
            0,
            row.p,
            row.v2,
            row.v3,
            row.t,
            row.m2,
            row.m3,
        ]:
            return False
    return True


def _validate_retained_source(
    snapshot: AnalysisSnapshotV1,
) -> EtabsSnapshotResultV1 | None:
    raw = {
        record.source_record_id: record for record in snapshot.raw_capture.model_records
    }
    if not _source_demands_match(snapshot, raw):
        return _blocked(
            "ETABS.SELECTION_UNPROVED",
            "result_selections",
            "Selection, dependency, factor or analysis status conflicts with the retained load source.",
            "Restore the original completed case or combination with its dependencies.",
        )
    points = {p.point_id: p for p in snapshot.points}
    axes = {a.axis_id: a for a in snapshot.axes}
    sections = {s.section_id: s.source_name for s in snapshot.sections}
    for member in snapshot.members:
        if not _source_member_matches(
            member,
            axes[member.axis_id],
            raw[member.evidence_reference],
            points,
            sections[member.section_id],
        ):
            return _blocked(
                "ETABS.MAPPING_UNRESOLVED",
                f"members[{member.member_id}]",
                "Member, assignments or local axes disagree with source evidence.",
                "Restore connectivity, releases and physical faces from the retained member.",
            )
    if not _capture_projection_matches(
        snapshot, raw[snapshot.metadata.evidence_reference]
    ):
        return _blocked(
            "ETABS.MAPPING_UNRESOLVED",
            "raw_capture.model_records",
            "The model or force projection differs from its retained acquisition.",
            "Rebuild from the original getter evidence for this project.",
        )
    return None


def validate_analysis_snapshot(snapshot: AnalysisSnapshotV1) -> EtabsSnapshotResultV1:
    """Validate cross-record invariants and return no partial accepted payload."""

    for validator in (
        _validate_ledger,
        _validate_source,
        _validate_row_ledger,
        _validate_units_axes,
        _validate_mapping,
    ):
        result = validator(snapshot)
        if result is not None:
            return result
    raw_sha = raw_capture_sha256(snapshot.raw_capture)
    expected_raw_id = f"raw_capture_id:{CANONICALIZATION_VERSION}:{raw_sha}"
    if (
        snapshot.raw_capture.raw_capture_sha256 != raw_sha
        or snapshot.raw_capture.raw_capture_id != expected_raw_id
    ):
        return _rejected(
            "RAW_CAPTURE.HASH_MISMATCH",
            "raw_capture",
            "The raw-capture identity or digest does not match its canonical bytes.",
            "Reject the artifact and recapture or restore the exact bytes.",
        )
    snapshot_sha = analysis_snapshot_sha256(snapshot)
    expected_snapshot_id = (
        f"analysis_snapshot_id:{CANONICALIZATION_VERSION}:{snapshot_sha}"
    )
    if (
        snapshot.snapshot_sha256 != snapshot_sha
        or snapshot.snapshot_id != expected_snapshot_id
    ):
        return _rejected(
            "SNAPSHOT.HASH_MISMATCH",
            "snapshot_sha256",
            "The snapshot identity or digest does not match its canonical hash basis.",
            "Reject the payload and replay from the intact raw capture.",
        )
    source_issue = _validate_retained_source(snapshot)
    if source_issue is not None:
        return source_issue
    if snapshot.diagnostics:
        return _blocked(
            "SNAPSHOT.DIAGNOSTIC_BLOCK",
            "diagnostics",
            "An accepted snapshot cannot retain unresolved diagnostics.",
            "Resolve every diagnostic before accepting the snapshot.",
        )
    return _result(
        state=SnapshotOperationState.COMPLETED,
        execution="completed",
        completeness="complete_for_scope",
        freshness="current",
        diagnostic=None,
        snapshot=snapshot,
        provenance=snapshot.provenance,
    )


__all__ = [
    "analysis_action_row_id",
    "analysis_snapshot_sha256",
    "call_ledger_sha256",
    "call_record_sha256",
    "canonical_analysis_snapshot_json",
    "canonical_snapshot_json_bytes",
    "parse_analysis_snapshot_json",
    "parse_etabs_import_request_json",
    "raw_capture_sha256",
    "validate_analysis_snapshot",
]
