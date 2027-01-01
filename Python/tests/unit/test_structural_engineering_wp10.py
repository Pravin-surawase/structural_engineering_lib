"""WP10-01 host-free analysis-snapshot contract and parity fixtures."""

from __future__ import annotations

import ast
import copy
import gzip
import hashlib
import json
from pathlib import Path

import pytest

from structural_lib.analysis_snapshot import (
    analysis_action_row_id,
    analysis_snapshot_sha256,
    canonical_analysis_snapshot_json,
    canonical_snapshot_json_bytes,
    parse_analysis_snapshot_json,
    parse_analysis_snapshot_transport,
    parse_etabs_import_request_json,
    raw_capture_sha256,
)
from structural_lib.services.analysis_snapshot import CANONICALIZATION_VERSION

ROOT = Path(__file__).resolve().parents[3]
FIXTURE_PATH = (
    ROOT / "contracts" / "structural-engineering" / "conformance" / "wp10-vectors.json"
)
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_compressed_snapshot_replays_identity_and_rejects_bad_evidence() -> None:
    payload = canonical_snapshot_json_bytes(FIXTURE["valid_snapshot"])
    header = b"STRUCTSNAP-GZIP-1\n"
    encoded = header + gzip.compress(payload, mtime=0)
    result = parse_analysis_snapshot_transport(encoded)
    assert result.snapshot is not None, result.diagnostics
    assert canonical_snapshot_json_bytes(result.snapshot) == payload
    corrupt = bytearray(encoded)
    corrupt[-8] ^= 1
    duplicate = header + gzip.compress(
        b'{"schema_version":"duplicate",' + payload[1:], mtime=0
    )
    for bad in (bytes(corrupt), duplicate, b"bad-header", encoded[:-5]):
        rejected = parse_analysis_snapshot_transport(bad)
        assert rejected.snapshot is None
        assert rejected.diagnostics[0].code == "INPUT.SCHEMA"


def _compact_rows(value: dict) -> dict:
    document = copy.deepcopy(value)
    for action in document["action_rows"]:
        action["provenance"] = [
            value for _, value in sorted(action["provenance"].items())
        ]
    for container, name in (
        (document, "action_rows"),
        (document, "stations"),
        (document["row_ledger"], "rows"),
        (document["raw_capture"], "force_rows"),
    ):
        container[name] = [
            [value for _, value in sorted(row.items())] for row in container[name]
        ]
    return document


def _compact_transport(value: dict) -> bytes:
    return b"STRUCTSNAP-ROWS-1\n" + gzip.compress(json.dumps(value).encode(), mtime=0)


def test_compact_rows_replay_identity_and_reject_wrong_arity_or_type() -> None:
    document = _compact_rows(FIXTURE["valid_snapshot"])
    encoded = _compact_transport(document)
    result = parse_analysis_snapshot_transport(encoded)
    assert result.snapshot is not None, result.diagnostics
    assert canonical_snapshot_json_bytes(
        result.snapshot
    ) == canonical_snapshot_json_bytes(FIXTURE["valid_snapshot"])
    wrong_arity = copy.deepcopy(document)
    wrong_arity["action_rows"][0].append("extra")
    wrong_type = copy.deepcopy(document)
    wrong_type["action_rows"][0][9] = True
    for bad in (
        encoded[:-4],
        _compact_transport(wrong_arity),
        _compact_transport(wrong_type),
    ):
        rejected = parse_analysis_snapshot_transport(bad)
        assert rejected.snapshot is None
        assert rejected.diagnostics[0].code == "INPUT.SCHEMA"


def test_wp10_04_emitted_snapshot_matches_dotnet_and_independent_dimensions() -> None:
    fixture = json.loads(
        FIXTURE_PATH.with_name("wp10-normalization-vectors.json").read_text(
            encoding="utf-8"
        )
    )
    result = parse_analysis_snapshot_json(json.dumps(fixture["valid_snapshot"]))
    assert result.snapshot is not None, result.diagnostics
    snapshot = result.snapshot
    assert snapshot.snapshot_id == fixture["expected"]["snapshot_id"]
    assert snapshot.raw_capture.raw_capture_id == fixture["expected"]["raw_capture_id"]
    canonical = canonical_analysis_snapshot_json(snapshot).encode("utf-8")
    assert (
        hashlib.sha256(canonical).hexdigest()
        == fixture["expected"]["canonical_json_sha256"]
    )
    assert len(snapshot.action_rows) == 3
    assert snapshot.row_ledger.accepted_count == 15
    assert snapshot.row_ledger.blocked_count == 0
    assert snapshot.materials[0].elastic_modulus_n_per_mm2 == 30000
    assert snapshot.materials[0].mass_density_kg_per_m3 == 2400
    assert snapshot.sections[0].width_mm == 200
    assert snapshot.sections[0].depth_mm == 400
    assert snapshot.sections[0].area_mm2 == 80000
    assert all(
        record.recorded_at_utc.endswith("Z")
        for record in snapshot.raw_capture.call_ledger.records
    )


def _snapshot_payload(document: dict) -> bytes:
    digest = analysis_snapshot_sha256(document)
    document["snapshot_sha256"] = digest
    document["snapshot_id"] = (
        f"analysis_snapshot_id:{CANONICALIZATION_VERSION}:{digest}"
    )
    return canonical_snapshot_json_bytes(document)


@pytest.mark.parametrize(
    ("fixture_name", "field", "value"),
    [
        ("wp10-vectors.json", "selected", False),
        ("wp10-vectors.json", "name", "another combination"),
        ("wp10-normalization-vectors.json", "selected", False),
        ("wp10-normalization-vectors.json", "source_id", "combo:another"),
    ],
)
def test_portable_replay_requires_matching_raw_result_selection(
    fixture_name: str, field: str, value: bool | str
) -> None:
    document = json.loads(FIXTURE_PATH.with_name(fixture_name).read_bytes())[
        "valid_snapshot"
    ]
    raw = document["raw_capture"]
    selection = next(
        record
        for record in raw["model_records"]
        if record["record_kind"] == "result_selection"
    )
    fields = selection["fields"]
    fields.get("data", fields)[field] = value
    digest = raw_capture_sha256(raw)
    for record in (raw, document["source_identity"]):
        record["raw_capture_sha256"] = digest
        record["raw_capture_id"] = f"raw_capture_id:{CANONICALIZATION_VERSION}:{digest}"

    payload = _snapshot_payload(document)
    for result in (
        parse_analysis_snapshot_json(payload),
        parse_analysis_snapshot_transport(
            b"STRUCTSNAP-GZIP-1\n" + gzip.compress(payload, mtime=0)
        ),
        parse_analysis_snapshot_transport(_compact_transport(_compact_rows(document))),
    ):
        assert result.snapshot is None
        assert result.operation_state == "fenced"
        assert result.diagnostics[0].code == "ETABS.SELECTION_UNPROVED"


@pytest.mark.parametrize(
    ("force", "moment", "factor_field"),
    [(1000, 1000, "force_to_kn"), (1000, 1, "force_to_kn"), (1, 1000, "moment_to_knm")],
)
def test_wp10_rejects_scaled_actions_when_factors_disagree_with_source_units(
    force: int, moment: int, factor_field: str
) -> None:
    fixture = json.loads(
        FIXTURE_PATH.with_name("wp10-normalization-vectors.json").read_bytes()
    )
    document = fixture["valid_snapshot"]
    factors = document["units"]["conversion_to_canonical"]
    factors["force_to_kn"] *= force
    factors["moment_to_knm"] *= moment
    new_ids = {}
    for row in document["action_rows"]:
        for field in ("p_kn", "v2_kn", "v3_kn"):
            row[field] *= force
        for field in ("t_knm", "m2_knm", "m3_knm"):
            row[field] *= moment
        row["row_id"] = analysis_action_row_id(row)
        new_ids[row["source_row_id"]] = row["row_id"]
    document["action_rows"].sort(key=lambda row: row["row_id"])
    for row in document["row_ledger"]["rows"]:
        if row["source_record_id"] in new_ids:
            row["canonical_id"] = new_ids[row["source_record_id"]]

    payload = _snapshot_payload(document)
    for result in (
        parse_analysis_snapshot_json(payload),
        parse_analysis_snapshot_transport(
            b"STRUCTSNAP-GZIP-1\n" + gzip.compress(payload, mtime=0)
        ),
        parse_analysis_snapshot_transport(_compact_transport(_compact_rows(document))),
    ):
        assert result.snapshot is None
        (issue,) = result.diagnostics
        assert issue.code == "UNITS.INVALID"
        assert (
            issue.field_or_location == f"units.conversion_to_canonical.{factor_field}"
        )


def test_wp10_rejects_unknown_source_unit_with_consistent_identity() -> None:
    document = copy.deepcopy(FIXTURE["valid_snapshot"])
    source = document["units"]["original_source_units"]
    source["force"] = "unknown force unit"
    raw = document["raw_capture"]
    raw["source_units"] = source
    raw_digest = raw_capture_sha256(raw)
    raw["raw_capture_sha256"] = raw_digest
    raw["raw_capture_id"] = f"raw_capture_id:{CANONICALIZATION_VERSION}:{raw_digest}"
    document["source_identity"]["raw_capture_sha256"] = raw_digest
    document["source_identity"]["raw_capture_id"] = raw["raw_capture_id"]
    document["normalization"]["source_units_sha256"] = hashlib.sha256(
        canonical_snapshot_json_bytes(source)
    ).hexdigest()
    result = parse_analysis_snapshot_json(_snapshot_payload(document))
    assert result.snapshot is None
    (issue,) = result.diagnostics
    assert issue.code == "UNITS.INVALID"
    assert issue.field_or_location == "units.original_source_units.force"


def _mutate(document: dict[str, object], mutations: list[dict[str, object]]) -> None:
    for mutation in mutations:
        parts = str(mutation["path"]).lstrip("/").split("/")
        target: object = document
        for part in parts[:-1]:
            target = target[int(part)] if isinstance(target, list) else target[part]
        leaf = parts[-1]
        if mutation["operation"] == "remove":
            if isinstance(target, list):
                target.pop(int(leaf))
            else:
                del target[leaf]
        elif isinstance(target, list):
            target[int(leaf)] = mutation["value"]
        else:
            target[leaf] = mutation["value"]


def test_request_contract_retains_explicit_scope_and_optional_evidence() -> None:
    request = parse_etabs_import_request_json(json.dumps(FIXTURE["valid_request"]))

    assert request.operation_semantic_id == "etabs.beam_snapshot.import/v1"
    assert request.scope.members.member_ids == ("member-b1",)
    assert request.scope.result_selection_ids == ("selection-uls",)
    assert request.source_expectation.process_identity.value is not None
    assert request.source_expectation.model_file_sha256.value is not None


def test_request_contract_rejects_invalid_sha_and_empty_explicit_scope() -> None:
    invalid_sha = copy.deepcopy(FIXTURE["valid_request"])
    invalid_sha["source_expectation"]["model_file_sha256"]["value"] = "bad"
    empty_explicit = copy.deepcopy(FIXTURE["valid_request"])
    empty_explicit["scope"]["members"]["member_ids"] = []

    with pytest.raises(ValueError):
        parse_etabs_import_request_json(json.dumps(invalid_sha))
    with pytest.raises(ValueError):
        parse_etabs_import_request_json(json.dumps(empty_explicit))


def test_valid_snapshot_is_complete_current_and_canonically_stable() -> None:
    expected = FIXTURE["expected"]
    result = parse_analysis_snapshot_json(json.dumps(FIXTURE["valid_snapshot"]))

    assert result.operation_state.value == expected["states"]["operation_state"]
    assert result.execution == expected["states"]["execution"]
    assert result.applicability == expected["states"]["applicability"]
    assert result.engineering == expected["states"]["engineering"]
    assert result.completeness == expected["states"]["completeness"]
    assert result.freshness == expected["states"]["freshness"]
    assert result.approval == expected["states"]["approval"]
    assert result.snapshot is not None
    assert result.snapshot.snapshot_id == expected["snapshot_id"]
    assert result.snapshot.raw_capture.raw_capture_id == expected["raw_capture_id"]

    canonical = canonical_analysis_snapshot_json(result.snapshot).encode("utf-8")
    assert len(canonical) == expected["canonical_json_byte_count"]
    assert hashlib.sha256(canonical).hexdigest() == expected["canonical_json_sha256"]
    replay = parse_analysis_snapshot_json(canonical)
    assert replay.snapshot == result.snapshot


@pytest.mark.parametrize("kind", ["duplicate_key", "non_finite"])
def test_invalid_json_transport_is_rejected(kind: str) -> None:
    payload = json.dumps(FIXTURE["valid_snapshot"], separators=(",", ":"))
    if kind == "duplicate_key":
        payload = '{"schema_version":"duplicate",' + payload[1:]
    else:
        payload = payload.replace('"p":-12000', '"p":NaN', 1)

    result = parse_analysis_snapshot_json(payload)

    assert result.operation_state.value == "preflight_rejected"
    assert result.execution == "rejected_input"
    assert result.diagnostics[0].code == "INPUT.SCHEMA"


def test_canonical_json_normalizes_negative_zero_and_preserves_unicode() -> None:
    assert (
        canonical_snapshot_json_bytes(
            {
                "negative_zero": -0.0,
                "model": "Bâtiment मराठी\u2028\u2029",
                "control": '"\\\b\f\n\r\t\u0001',
            }
        )
        == (
            r'{"control":"\"\\\b\f\n\r\t\u0001","model":"'
            + "Bâtiment मराठी\u2028\u2029"
            + r'","negative_zero":0}'
        ).encode()
    )


@pytest.mark.parametrize(
    "vector",
    FIXTURE["invalid_vectors"],
    ids=[item["id"] for item in FIXTURE["invalid_vectors"]],
)
def test_invalid_snapshot_vectors_fail_closed(vector: dict[str, object]) -> None:
    document = copy.deepcopy(FIXTURE["valid_snapshot"])
    _mutate(document, vector["mutations"])

    result = parse_analysis_snapshot_json(json.dumps(document))

    assert result.snapshot is None
    assert result.operation_state.value == vector["expected"]["operation_state"]
    assert result.execution == vector["expected"]["execution"]
    assert result.diagnostics[0].code == vector["expected"]["diagnostic"]


def test_python_contract_modules_have_only_host_free_imports() -> None:
    forbidden_roots = {"comtypes", "pythoncom", "win32com", "xlwings"}
    paths = (
        ROOT / "Python" / "structural_lib" / "core" / "analysis_snapshot.py",
        ROOT / "Python" / "structural_lib" / "services" / "analysis_snapshot.py",
        ROOT / "Python" / "structural_lib" / "analysis_snapshot.py",
    )
    imported_roots: set[str] = set()
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported_roots.update(name.name.split(".")[0] for name in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported_roots.add(node.module.split(".")[0])

    assert imported_roots.isdisjoint(forbidden_roots)


@pytest.mark.parametrize(
    ("collection", "field", "value"),
    (
        ("points", "x_mm", 700),
        ("materials", "elastic_modulus_n_per_mm2", 12345),
        ("sections", "width_mm", 950),
        ("axes", "evidence_reference", "raw-material-c30"),
    ),
)
def test_normalized_model_facts_require_matching_raw_evidence(
    collection: str,
    field: str,
    value: int | str,
) -> None:
    document = copy.deepcopy(FIXTURE["valid_snapshot"])
    document[collection][0][field] = value
    payload = _snapshot_payload(document)
    for result in (
        parse_analysis_snapshot_json(payload),
        parse_analysis_snapshot_transport(
            b"STRUCTSNAP-GZIP-1\n" + gzip.compress(payload, mtime=0)
        ),
        parse_analysis_snapshot_transport(_compact_transport(_compact_rows(document))),
    ):
        assert result.snapshot is None
        assert result.diagnostics[0].code == "ETABS.MAPPING_UNRESOLVED"


@pytest.mark.parametrize(
    ("field", "value"), [("physical_station_mm", 7000), ("normalized_ratio", 0.9)]
)
def test_portable_stations_remain_within_the_member_and_match_the_ratio(
    field: str, value: float
) -> None:
    document = copy.deepcopy(FIXTURE["valid_snapshot"])
    document["stations"][0][field] = value
    result = parse_analysis_snapshot_json(_snapshot_payload(document))
    assert result.snapshot is None
    assert result.diagnostics[0].code == "STATION.UNRESOLVED"


@pytest.mark.parametrize("nested", (False, True))
def test_portable_combinations_reject_cycles_with_matching_source_factors(
    nested: bool,
) -> None:
    document = json.loads(
        FIXTURE_PATH.with_name("wp10-normalization-vectors.json").read_bytes()
    )["valid_snapshot"]
    combo = document["load_combinations"][0]
    combo_id = combo["combination_id"]
    raw = document["raw_capture"]
    record = next(
        item
        for item in raw["model_records"]
        if item["source_record_id"] == combo["evidence_reference"]
    )
    target = combo_id
    if nested:
        target = "zz-combo"
        reference = "zz-raw-combination"
        document["load_combinations"].append(
            combo | {"combination_id": target, "evidence_reference": reference}
        )
        raw["model_records"].append(
            record
            | {
                "source_record_id": reference,
                "fields": {"data": record["fields"]["data"] | {"id": target}},
            }
        )
        ledger = document["row_ledger"]
        disposition = next(
            row
            for row in ledger["rows"]
            if row["source_record_id"] == combo["evidence_reference"]
        )
        ledger["rows"].append(
            disposition | {"source_record_id": reference, "canonical_id": target}
        )
        ledger["source_row_count"] += 1
        ledger["accepted_count"] += 1
    factor = {
        "ordinal": 0,
        "scale_factor": 1,
        "source_id": target,
        "source_kind": "load_combination",
    }
    combo["factors"] = [factor]
    record["fields"]["data"]["factors"] = [factor]
    if nested:
        other = document["load_combinations"][-1]
        other_record = raw["model_records"][-1]
        back_edge = factor | {"source_id": combo_id}
        other["factors"] = [back_edge]
        other_record["fields"]["data"]["factors"] = [back_edge]
    result = parse_analysis_snapshot_json(_snapshot_payload(document))
    assert result.snapshot is None
    assert result.diagnostics[0].code == "ETABS.COMBINATION_CYCLE"


def test_raw_model_and_force_rows_cannot_share_one_disposition() -> None:
    document = copy.deepcopy(FIXTURE["valid_snapshot"])
    raw_row = document["raw_capture"]["force_rows"][0]
    former = raw_row["source_row_id"]
    raw_row["source_row_id"] = "raw-metadata"
    ledger = document["row_ledger"]
    ledger["rows"] = [
        row for row in ledger["rows"] if row["source_record_id"] != former
    ]
    ledger["source_row_count"] -= 1
    ledger["accepted_count"] -= 1
    result = parse_analysis_snapshot_json(_snapshot_payload(document))
    assert result.snapshot is None
    assert result.diagnostics[0].code == "ETABS.ROW_ACCOUNTING"


@pytest.mark.parametrize(
    "source", ["wp10-vectors.json", "wp10-normalization-vectors.json"]
)
@pytest.mark.parametrize(
    ("path", "change"),
    [
        ("/freshness/state", "stale"),
        ("/freshness/state", "unbound"),
        ("/members/0/source_label", "other"),
        ("/axes/0/physical_top_face", "negative_local_2"),
        ("/load_combinations/0/factors/0/scale_factor", -1.5),
        ("/load_cases/0/status", "not_finished"),
        ("/load_combinations/0/combination_kind", "envelope"),
    ],
)
def test_portable_artifact_identity_does_not_replace_its_source_evidence(
    source, path, change
):
    original = json.loads(FIXTURE_PATH.with_name(source).read_bytes())["valid_snapshot"]
    document = copy.deepcopy(original)
    _mutate(document, [{"operation": "replace", "path": path, "value": change}])
    for decoder, content in (
        (parse_analysis_snapshot_json, _snapshot_payload(document)),
        (
            parse_analysis_snapshot_transport,
            _compact_transport(_compact_rows(document)),
        ),
        (
            parse_analysis_snapshot_transport,
            b"STRUCTSNAP-GZIP-1\n"
            + gzip.compress(_snapshot_payload(document), mtime=0),
        ),
    ):
        result = decoder(content)
        assert result.snapshot is None and result.operation_state == "fenced"
        assert result.diagnostics[0].code != "SNAPSHOT.HASH_MISMATCH"
        if path == "/freshness/state":
            assert result.freshness == change
    assert (
        parse_analysis_snapshot_json(_snapshot_payload(original)).snapshot is not None
    )


@pytest.mark.parametrize("edit", ["matrix", "release", "getter", "material"])
def test_normalized_source_and_physical_assignments_must_agree(edit):
    document = json.loads(
        FIXTURE_PATH.with_name("wp10-normalization-vectors.json").read_bytes()
    )["valid_snapshot"]
    raw = document["raw_capture"]
    if edit == "matrix":
        # A proper rotation, but for a different frame.
        document["axes"][0]["source_to_common"] = {
            "row_1": [1, 0, 0],
            "row_2": [0, 1, 0],
            "row_3": [0, 0, 1],
        }
    elif edit == "release":
        document["members"][0]["releases"]["end_j"]["r2"] = False
    elif edit == "material":
        document["materials"][0]["material_kind"] = "steel"
    else:
        meta = next(
            r["fields"]["data"]
            for r in raw["model_records"]
            if r["record_kind"] == "model_metadata"
        )
        getter = next(
            g
            for g in meta["projection"]["getter_evidence"]
            if g["operation"] == "Results.FrameForce"
        )
        getter["outputs"][-1][1] = 9  # M3 was -9 kNm
        digest = raw_capture_sha256(raw)
        for record in (raw, document["source_identity"]):
            record.update(
                raw_capture_id=f"raw_capture_id:{CANONICALIZATION_VERSION}:{digest}",
                raw_capture_sha256=digest,
            )
    result = parse_analysis_snapshot_json(_snapshot_payload(document))
    assert result.snapshot is None
    assert result.diagnostics[0].code == "ETABS.MAPPING_UNRESOLVED"


def test_previously_excluded_force_cannot_be_accepted_as_a_point():
    document = copy.deepcopy(FIXTURE["valid_snapshot"])
    ledger = document["row_ledger"]
    excluded = next(
        row for row in ledger["rows"] if row["disposition"] == "approved_exclusion"
    )
    excluded.update(
        record_kind="point",
        canonical_id="unknown",
        disposition="accepted",
        reason_code=None,
        approval_reference=None,
    )
    ledger["approved_exclusion_count"] -= 1
    ledger["accepted_count"] += 1
    result = parse_analysis_snapshot_json(_snapshot_payload(document))
    assert (
        result.snapshot is None and result.diagnostics[0].code == "ETABS.ROW_ACCOUNTING"
    )
