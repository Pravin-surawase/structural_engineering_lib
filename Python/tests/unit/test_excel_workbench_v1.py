"""Focused safety and parity vectors for Excel Routine Workbench V1."""

from __future__ import annotations

import json

import pytest

from structural_lib.__main__ import main
from structural_lib.core.excel_workbook import (
    ExcelFreshnessRequestV1,
    ExcelReviewBundleExportRequestV1,
    ExcelWorkbookPreviewRequestV1,
    ExcelWorkbookRunRequestV1,
    ExcelWorkbookSelectionV1,
)
from structural_lib.services.batch import design_project_beams_v1
from structural_lib.services.beam_api import design_beam_is456
from structural_lib.services.excel_workbench import (
    ExcelReviewBundleConflictError,
    build_excel_mapping_preview_v1,
    build_excel_review_bundle_v1,
    check_excel_workbook_freshness_v1,
    get_excel_workbench_definition_v1,
    render_excel_review_bundle_markdown_v1,
    retain_excel_workbook_evidence_v1,
    run_excel_workbook_v1,
    serialize_excel_review_bundle_v1,
)
from structural_lib.services.project_beam import (
    EffectiveDepthBasisV1,
    ProjectBeamDesignInputV1,
)
from structural_lib.services.serialization import to_transport_value

HEADERS = (
    "Row ID",
    "Beam ID",
    "Case ID",
    "Mu (kN·m)",
    "Vu (kN)",
    "b (mm)",
    "D (mm)",
    "Depth Basis",
    "Effective d (mm)",
    "Clear Cover (mm)",
    "Stirrup Dia (mm)",
    "Tension Bar Dia (mm)",
    "d' (mm)",
    "Asv (mm²)",
    "fck (N/mm²)",
    "fy (N/mm²)",
    "Shear Basis",
)


def _selection() -> ExcelWorkbookSelectionV1:
    return ExcelWorkbookSelectionV1(
        workbook_instance_id="WORKBOOK-001",
        first_data_row_number=2,
        locale="en-IN",
        calculation_mode="AUTOMATIC",
    )


def _derived_row(
    *, row_id: str = "R1", beam_id: str = "B1", vu_kn: float = 100.0
) -> tuple[object, ...]:
    return (
        row_id,
        beam_id,
        "ULS-1",
        150.0,
        vu_kn,
        300.0,
        500.0,
        "DERIVED_FROM_BARS",
        None,
        40.0,
        8.0,
        18.0,
        None,
        100.0,
        25.0,
        500.0,
        "AUTO_FROM_FLEXURE",
    )


def _explicit_row(*, row_id: str = "R2", beam_id: str = "B2") -> tuple[object, ...]:
    return (
        row_id,
        beam_id,
        "ULS-2",
        150.0,
        420.0,
        300.0,
        500.0,
        "EXPLICIT_D",
        443.0,
        None,
        8.0,
        None,
        57.0,
        100.0,
        25.0,
        500.0,
        "AUTO_FROM_FLEXURE",
    )


def _preview_request(
    rows: tuple[tuple[object, ...], ...], headers: tuple[str, ...] = HEADERS
) -> ExcelWorkbookPreviewRequestV1:
    return ExcelWorkbookPreviewRequestV1(
        selection=_selection(),
        headers=headers,
        rows=rows,
    )


def _run_request(
    rows: tuple[tuple[object, ...], ...], headers: tuple[str, ...] = HEADERS
) -> ExcelWorkbookRunRequestV1:
    preview_request = _preview_request(rows, headers)
    preview = build_excel_mapping_preview_v1(preview_request)
    return ExcelWorkbookRunRequestV1(
        selection=preview_request.selection,
        headers=headers,
        rows=rows,
        confirmed_mapping_hash=preview.mapping_hash,
    )


def _export_request(
    rows: tuple[tuple[object, ...], ...],
) -> ExcelReviewBundleExportRequestV1:
    current = _preview_request(rows)
    preview = build_excel_mapping_preview_v1(current)
    result = run_excel_workbook_v1(_run_request(rows))
    return ExcelReviewBundleExportRequestV1(
        current_request=current,
        previous_evidence=retain_excel_workbook_evidence_v1(result),
        confirmed_mapping_hash=preview.mapping_hash,
    )


def test_mapping_preview_is_explicit_and_hash_bound() -> None:
    request = _preview_request((_derived_row(),))
    preview = build_excel_mapping_preview_v1(request)

    assert preview.is_blocked is False
    assert len(preview.mapped_fields) == len(HEADERS)
    assert preview.excluded_headers == ()
    assert len(preview.mapping_hash) == 64
    assert {item.canonical_field for item in preview.mapped_fields} == {
        "row_id",
        "beam_id",
        "case_id",
        "mu_knm",
        "vu_kn",
        "b_mm",
        "D_mm",
        "depth_basis_mode",
        "d_mm",
        "clear_cover_mm",
        "stirrup_dia_mm",
        "tension_bar_dia_mm",
        "d_dash_mm",
        "asv_mm2",
        "fck_nmm2",
        "fy_nmm2",
        "shear_basis_mode",
    }


def test_mapping_preview_blocks_missing_and_duplicate_fields() -> None:
    headers = tuple(item for item in HEADERS if item != "Beam ID") + ("Row ID",)
    preview = build_excel_mapping_preview_v1(
        _preview_request((_derived_row(),), headers)
    )

    assert preview.is_blocked is True
    assert {item.code for item in preview.issues} >= {
        "E_EXCEL_HEADER_DUPLICATE",
        "E_EXCEL_MAPPING_DUPLICATE",
        "E_EXCEL_MAPPING_REQUIRED",
    }


def test_run_reconciles_every_source_row_without_defaults_or_drops() -> None:
    invalid = list(_derived_row(row_id="R3", beam_id="B3"))
    invalid[5] = "300"
    rows = (
        _derived_row(),
        _explicit_row(),
        tuple(invalid),
        tuple(None for _ in HEADERS),
    )
    result = run_excel_workbook_v1(_run_request(rows))

    assert result.counts.model_dump() == {
        "source_rows": 4,
        "accepted_rows": 2,
        "blocked_rows": 1,
        "excluded_rows": 1,
    }
    assert [item.disposition.value for item in result.row_ledger] == [
        "ACCEPTED",
        "ACCEPTED",
        "BLOCKED",
        "EXCLUDED",
    ]
    assert result.row_ledger[2].result_envelope["overall_status"] == "BLOCKED"
    assert result.row_ledger[3].issues[0].code == "I_EXCEL_BLANK_SOURCE_ROW"


def test_excel_result_matches_direct_canonical_beam_pass_and_fail() -> None:
    result = run_excel_workbook_v1(_run_request((_derived_row(), _explicit_row())))
    basis = EffectiveDepthBasisV1(
        clear_cover_mm=40.0,
        stirrup_diameter_mm=8.0,
        tension_bar_diameter_mm=18.0,
    )
    direct_pass = to_transport_value(
        design_beam_is456(
            units="IS456",
            case_id="ULS-1",
            mu_knm=150.0,
            vu_kn=100.0,
            b_mm=300.0,
            D_mm=500.0,
            d_mm=None,
            effective_depth_basis=basis,
            fck_nmm2=25.0,
            fy_nmm2=500.0,
            asv_mm2=100.0,
            stirrup_dia_mm=8.0,
        )
    )
    direct_fail = to_transport_value(
        design_beam_is456(
            units="IS456",
            case_id="ULS-2",
            mu_knm=150.0,
            vu_kn=420.0,
            b_mm=300.0,
            D_mm=500.0,
            d_mm=443.0,
            d_dash_mm=57.0,
            fck_nmm2=25.0,
            fy_nmm2=500.0,
            asv_mm2=100.0,
            stirrup_dia_mm=8.0,
        )
    )

    assert result.row_ledger[0].result == direct_pass
    assert result.row_ledger[1].result == direct_fail
    assert result.row_ledger[0].result_envelope["overall_status"] == "PASS"
    assert result.row_ledger[1].result_envelope["overall_status"] == "FAIL"


def test_p5_snapshot_request_has_identical_excel_identity_and_snapshot_freshness() -> (
    None
):
    snapshot_sha256 = "a82d927d347108f56aa3fcdd559c1aa45ba8d87673cb3feec61a03d5eadbf4f8"
    member_id = "etabs:P5-TRIAL-HALL:101"
    basis = EffectiveDepthBasisV1(
        clear_cover_mm=40.0,
        stirrup_diameter_mm=8.0,
        tension_bar_diameter_mm=20.0,
    )
    requests = (
        ProjectBeamDesignInputV1(
            schema_version="project-beam-design/v1",
            member_id=member_id,
            b_mm=300.0,
            D_mm=500.0,
            mu_knm=150.0,
            vu_kn=75.0,
            fck_nmm2=25.0,
            fy_nmm2=500.0,
            effective_depth_basis=basis,
            source_metadata={"snapshot_sha256": snapshot_sha256},
        ),
        ProjectBeamDesignInputV1(
            schema_version="project-beam-design/v1",
            member_id="etabs:P5-TRIAL-HALL:102",
            b_mm=300.0,
            D_mm=550.0,
            mu_knm=130.0,
            vu_kn=65.0,
            fck_nmm2=25.0,
            fy_nmm2=500.0,
            effective_depth_basis=basis,
            source_metadata={"snapshot_sha256": snapshot_sha256},
        ),
    )
    project_members = tuple(
        member.to_dict() for member in design_project_beams_v1(requests).members
    )
    parity_headers = HEADERS + ("Source Snapshot SHA-256",)
    parity_rows = (
        (
            "P5-R1",
            member_id,
            member_id,
            150.0,
            75.0,
            300.0,
            500.0,
            "DERIVED_FROM_BARS",
            None,
            40.0,
            8.0,
            20.0,
            None,
            100.0,
            25.0,
            500.0,
            "AUTO_FROM_FLEXURE",
            snapshot_sha256,
        ),
        (
            "P5-R2",
            "etabs:P5-TRIAL-HALL:102",
            "etabs:P5-TRIAL-HALL:102",
            130.0,
            65.0,
            300.0,
            550.0,
            "DERIVED_FROM_BARS",
            None,
            40.0,
            8.0,
            20.0,
            None,
            100.0,
            25.0,
            500.0,
            "AUTO_FROM_FLEXURE",
            snapshot_sha256,
        ),
    )
    preview_request = _preview_request(parity_rows, parity_headers)
    preview = build_excel_mapping_preview_v1(preview_request)
    excel_result = run_excel_workbook_v1(
        ExcelWorkbookRunRequestV1(
            selection=preview_request.selection,
            headers=parity_headers,
            rows=parity_rows,
            confirmed_mapping_hash=preview.mapping_hash,
        )
    )

    assert preview.excluded_headers == ("Source Snapshot SHA-256",)
    assert excel_result.counts.accepted_rows == 2
    for project_member, excel_member in zip(
        project_members, excel_result.row_ledger, strict=True
    ):
        assert excel_member.normalized_input is not None
        assert excel_member.passport is not None
        assert (
            project_member["overall_status"]
            == excel_member.result_envelope["overall_status"]
        )
        assert project_member["issues"] == [
            item.model_dump() for item in excel_member.issues
        ]
        assert (
            project_member["result_envelope"]["result_identity"]
            == excel_member.result_envelope["result_identity"]
        )
        assert (
            project_member["result_envelope"]["result_identity"]["input_hash"]
            == excel_member.passport.normalized_input_hash
        )

    retained = retain_excel_workbook_evidence_v1(excel_result)
    edited_rows = (parity_rows[0][:-1] + ("b" * 64,), parity_rows[1])
    edited_preview = _preview_request(edited_rows, parity_headers)
    stale = check_excel_workbook_freshness_v1(
        ExcelFreshnessRequestV1(
            previous_evidence=retained,
            current_request=edited_preview,
        )
    )
    assert stale.freshness_status == "STALE"
    assert stale.reasons == ("SOURCE_TABLE_CHANGED",)
    with pytest.raises(ExcelReviewBundleConflictError, match="stale"):
        build_excel_review_bundle_v1(
            ExcelReviewBundleExportRequestV1(
                current_request=edited_preview,
                previous_evidence=retained,
                confirmed_mapping_hash=preview.mapping_hash,
            )
        )


def test_mapping_must_be_reviewed_again_after_header_change() -> None:
    request = _run_request((_derived_row(),))
    changed = request.model_copy(
        update={"headers": HEADERS[:-1] + ("Shear Basis Renamed",)}
    )

    try:
        run_excel_workbook_v1(changed)
    except ValueError as exc:
        assert "mapping preview is blocked" in str(exc)
    else:  # pragma: no cover - assertion guard
        raise AssertionError("Changed mapping unexpectedly calculated")


def test_duplicate_row_ids_block_every_duplicate() -> None:
    result = run_excel_workbook_v1(
        _run_request((_derived_row(), _explicit_row(row_id="R1")))
    )

    assert result.counts.blocked_rows == 2
    assert all(
        "E_EXCEL_ROW_ID_DUPLICATE" in {issue.code for issue in item.issues}
        for item in result.row_ledger
    )


@pytest.mark.parametrize(
    "header", ["Torsion", "Torsion (kNm)", "Tu (kN·m)", "  TU ( kN - m )  "]
)
def test_populated_held_scope_column_is_visible_and_blocked(header: str) -> None:
    headers = HEADERS + (header,)
    result = run_excel_workbook_v1(_run_request((_derived_row() + (5.0,),), headers))

    assert result.counts.blocked_rows == 1
    assert result.mapping.excluded_headers == (header.strip(),)
    (row,) = result.row_ledger
    assert row.issues[0].code == "E_EXCEL_UNSUPPORTED_E1_SCOPE"
    assert header.strip() in row.issues[0].message
    assert row.result_envelope["overall_status"] == "HOLD"
    assert row.passport is None


@pytest.mark.parametrize(
    ("header", "value"),
    [("Torsion (kNm)", None), ("Notes", "Check torsion separately")],
)
def test_blank_held_column_and_notes_preserve_calculation(
    header: str, value: object
) -> None:
    original = run_excel_workbook_v1(_run_request((_derived_row(),)))
    extra = run_excel_workbook_v1(
        _run_request((_derived_row() + (value,),), HEADERS + (header,))
    )
    (base,) = original.row_ledger
    (row,) = extra.row_ledger
    assert row.passport is not None and base.passport is not None
    assert row.passport.calculation_identity == base.passport.calculation_identity


def test_freshness_changes_immediately_after_input_edit() -> None:
    original_request = _preview_request((_derived_row(),))
    result = run_excel_workbook_v1(_run_request(original_request.rows))
    retained = retain_excel_workbook_evidence_v1(result)
    current = check_excel_workbook_freshness_v1(
        ExcelFreshnessRequestV1(
            previous_evidence=retained,
            current_request=original_request,
        )
    )
    edited = list(_derived_row())
    edited[3] = 151.0
    stale = check_excel_workbook_freshness_v1(
        ExcelFreshnessRequestV1(
            previous_evidence=retained,
            current_request=_preview_request((tuple(edited),)),
        )
    )

    assert current.freshness_status == "CURRENT"
    assert current.reasons == ()
    assert stale.freshness_status == "STALE"
    assert stale.reasons == ("SOURCE_TABLE_CHANGED",)


def test_run_and_review_bundle_are_deterministic() -> None:
    request = _run_request((_derived_row(), _explicit_row()))
    first = run_excel_workbook_v1(request)
    second = run_excel_workbook_v1(request)

    assert first == second
    assert first.bundle_hash == second.bundle_hash
    assert first.row_ledger[0].passport == second.row_ledger[0].passport
    assert first.bundle_hash in render_excel_review_bundle_markdown_v1(first)


def test_complete_review_bundle_and_file_bytes_are_deterministic() -> None:
    request = _export_request((_derived_row(), _explicit_row()))

    first = build_excel_review_bundle_v1(request)
    second = build_excel_review_bundle_v1(request)
    first_bytes = serialize_excel_review_bundle_v1(first)
    second_bytes = serialize_excel_review_bundle_v1(second)
    decoded = json.loads(first_bytes)

    assert first == second
    assert first_bytes == second_bytes
    assert first_bytes.endswith(b"\n")
    assert len(first.review_bundle_hash) == 64
    assert first.freshness_check.freshness_status == "CURRENT"
    assert first.result.bundle_hash == request.previous_evidence.bundle_hash
    assert decoded["export_disposition"] == "EVIDENCE_FOR_QUALIFIED_REVIEW"
    assert decoded["result"]["mapping"]["mapped_fields"]
    assert len(decoded["result"]["row_ledger"]) == 2
    assert decoded["result"]["row_ledger"][0]["result"] is not None
    assert decoded["result"]["row_ledger"][0]["passport"] is not None
    assert decoded["result"]["qualified_review_required"] is True
    assert decoded["result"]["review_state"] == "NOT_REVIEWED"


def test_review_bundle_fails_closed_for_stale_source_and_result_identity() -> None:
    request = _export_request((_derived_row(),))
    edited = list(_derived_row())
    edited[3] = 151.0
    stale_request = request.model_copy(
        update={"current_request": _preview_request((tuple(edited),))}
    )
    mismatched_result = request.model_copy(
        update={
            "previous_evidence": request.previous_evidence.model_copy(
                update={"bundle_hash": "f" * 64}
            )
        }
    )

    with pytest.raises(ExcelReviewBundleConflictError, match="SOURCE_TABLE_CHANGED"):
        build_excel_review_bundle_v1(stale_request)
    with pytest.raises(ExcelReviewBundleConflictError, match="Regenerated result"):
        build_excel_review_bundle_v1(mismatched_result)


def test_review_bundle_rejects_unconfirmed_blocked_and_engine_mismatch(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = _export_request((_derived_row(),))
    unconfirmed = request.model_copy(update={"confirmed_mapping_hash": "0" * 64})
    blocked_current = _preview_request(
        (_derived_row(),),
        tuple(item for item in HEADERS if item != "Beam ID"),
    )
    blocked = request.model_copy(update={"current_request": blocked_current})

    with pytest.raises(ValueError, match="confirmed_mapping_hash"):
        build_excel_review_bundle_v1(unconfirmed)
    with pytest.raises(ValueError, match="mapping preview is blocked"):
        build_excel_review_bundle_v1(blocked)

    monkeypatch.setattr(
        "structural_lib.services.excel_workbench.get_library_content_identity",
        lambda: "f" * 64,
    )
    with pytest.raises(ExcelReviewBundleConflictError, match="ENGINE_CHANGED"):
        build_excel_review_bundle_v1(request)


def test_definition_does_not_claim_real_windows_excel_evidence() -> None:
    definition = get_excel_workbench_definition_v1()

    assert definition.software_capability == "AVAILABLE"
    assert definition.installed_windows_excel_evidence == "TO_VERIFY_WINDOWS"
    assert definition.workbook_artifact_name.endswith("-v1.xlsx")
    assert len(definition.workbook_artifact_sha256) == 64
    assert definition.workbook_artifact_size_bytes > 0
    assert definition.library_version
    assert len(definition.library_content_identity) == 64
    assert definition.canonical_function == "design_beam_is456"
    assert "ETABS acquisition or write-back" in definition.held_scopes


def test_cli_requires_preview_hash_and_matches_python_result(tmp_path) -> None:
    definition_path = tmp_path / "definition.json"
    assert main(["excel-v1", "definition", "-o", str(definition_path)]) == 0
    definition = json.loads(definition_path.read_text(encoding="utf-8"))
    assert definition["installed_windows_excel_evidence"] == "TO_VERIFY_WINDOWS"
    assert len(definition["workbook_artifact_sha256"]) == 64

    preview_request = _preview_request((_derived_row(),))
    input_path = tmp_path / "excel-request.json"
    preview_path = tmp_path / "preview.json"
    result_path = tmp_path / "result.json"
    input_path.write_text(preview_request.model_dump_json(indent=2), encoding="utf-8")

    assert main(["excel-v1", "preview", str(input_path), "-o", str(preview_path)]) == 0
    preview = json.loads(preview_path.read_text(encoding="utf-8"))
    assert preview["is_blocked"] is False
    assert (
        main(
            [
                "excel-v1",
                "run",
                str(input_path),
                "--mapping-hash",
                preview["mapping_hash"],
                "-o",
                str(result_path),
            ]
        )
        == 0
    )
    cli_result = json.loads(result_path.read_text(encoding="utf-8"))
    python_result = run_excel_workbook_v1(_run_request(preview_request.rows))
    assert cli_result == python_result.model_dump(mode="json")


def test_calculation_error_is_blocked_and_visible_beside_a_valid_workbook_row():
    bad = list(_explicit_row())
    bad[HEADERS.index("Effective d (mm)")] = 501
    result = run_excel_workbook_v1(_run_request((_derived_row(), tuple(bad))))
    valid, failed = result.row_ledger
    assert result.counts.model_dump() == {
        "source_rows": 2,
        "accepted_rows": 1,
        "blocked_rows": 1,
        "excluded_rows": 0,
    }
    assert valid.result is not None and valid.passport is not None
    assert failed.disposition == "BLOCKED"
    assert failed.normalized_input is not None
    assert failed.result is failed.passport is None
    assert failed.result_envelope["intake_status"] == "VALID"
    assert failed.result_envelope["calculation_status"] == "ERROR"
    assert failed.result_envelope["engineering_status"] == "HOLD"
    markdown = render_excel_review_bundle_markdown_v1(result)
    assert "- Calculation errors among blocked rows: 1" in markdown


@pytest.mark.parametrize(
    ("header", "field"),
    [("Row ID", "row_id"), ("Beam ID", "beam_id"), ("Case ID", "case_id")],
)
def test_overlong_identifier_blocks_only_its_workbook_row(header, field):
    row = list(_explicit_row())
    index = HEADERS.index(header)
    row[index] = " " + "X" * 128 + " "
    valid_and_boundary = run_excel_workbook_v1(
        _run_request((_derived_row(), tuple(row)))
    )
    assert valid_and_boundary.counts.accepted_rows == 2

    row[index] = " " + "X" * 129 + " "
    result = run_excel_workbook_v1(_run_request((_derived_row(), tuple(row))))
    valid, blocked = result.row_ledger
    assert valid.passport is not None and blocked.passport is None
    assert blocked.disposition == "BLOCKED" and blocked.raw_values[index] == row[index]
    assert any(
        issue.code == "E_EXCEL_IDENTIFIER_TOO_LONG" and issue.path.endswith(f".{field}")
        for issue in blocked.issues
    )


@pytest.mark.parametrize(
    "header", ["T (kNm)", "Axial (kN)", "P", "M2", "pu_kn", "M3_kNm", "deflection_mm"]
)
def test_excel_excluded_actions_cannot_receive_a_pass(header):
    result = run_excel_workbook_v1(
        _run_request((_derived_row() + (25.0,),), HEADERS + (header,))
    )
    (row,) = result.row_ledger
    assert row.result_envelope["overall_status"] == "HOLD"
    assert row.result is row.passport is None


def test_excel_retention_and_rendering_recheck_the_bound_result():
    request = _export_request((_derived_row(),))
    bad = request.previous_evidence.model_copy(update={"bundle_hash": "f" * 64})
    check = check_excel_workbook_freshness_v1(
        ExcelFreshnessRequestV1(
            previous_evidence=bad, current_request=request.current_request
        )
    )
    assert check.freshness_status == "STALE" and check.reasons == ("RESULT_CHANGED",)
    bundle = build_excel_review_bundle_v1(request)
    bundle.result.row_ledger[0].result_envelope["overall_status"] = "FAIL"
    with pytest.raises(ExcelReviewBundleConflictError):
        retain_excel_workbook_evidence_v1(bundle.result)
    with pytest.raises(ExcelReviewBundleConflictError):
        render_excel_review_bundle_markdown_v1(bundle.result)
    with pytest.raises(ExcelReviewBundleConflictError):
        serialize_excel_review_bundle_v1(bundle)
