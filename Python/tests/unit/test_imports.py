# SPDX-License-Identifier: MIT
# Copyright (c) 2024-2026 Pravin Surawase
"""Tests for structural_lib.imports helpers."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path

import pytest

from structural_lib.core.models import BeamBatchInput, BeamForces, DesignDefaults
from structural_lib.services.adapters import GenericCSVAdapter, ManualInputAdapter
from structural_lib.services.import_ledger import (
    ImportFieldAction,
    ImportIssueCode,
    ImportStatus,
)
from structural_lib.services.imports import (
    LosslessImportBlockedError,
    merge_geometry_forces,
    parse_dual_csv,
    parse_dual_csv_lossless,
    parse_single_csv_lossless,
    validate_import,
)


def _write_csv(path: Path, text: str) -> None:
    path.write_text(text.strip() + "\n", encoding="utf-8")


def test_batch_joins_reject_ambiguous_force_and_geometry_rows() -> None:
    beam = ManualInputAdapter.geometry_from_dict(
        {
            "id": "B1",
            "point1": {"x": 0, "y": 0, "z": 0},
            "point2": {"x": 5, "y": 0, "z": 0},
        }
    )
    governing = BeamForces(id=beam.id, load_case="ULS-GOV", mu_knm=150, vu_kn=100)
    lower = BeamForces(id=beam.id, load_case="ULS-LOW", mu_knm=60, vu_kn=100)
    duplicate_geometry = beam.model_copy(
        update={"label": "second geometry", "story": "10"}
    )
    for beams, forces, kind in (
        ([beam], [governing, lower], "force"),
        ([beam], [lower, governing], "force"),
        ([beam], [governing, governing], "force"),
        ([beam, duplicate_geometry], [governing], "geometry"),
    ):
        batch = BeamBatchInput(beams=beams, forces=forces)
        diagnostic = f"Duplicate {kind} member ID {beam.id!r} in rows 1 and 2"
        with pytest.raises(ValueError, match=diagnostic):
            batch.get_merged_data()
        with pytest.raises(ValueError, match=diagnostic):
            merge_geometry_forces(iter(beams), iter(forces))
        report = validate_import(batch)
        assert not report.ok
        assert report.details["matched"] == 0
        assert len(report.errors) == 1 and diagnostic in report.errors[0]

    other = beam.model_copy(update={"id": "B1_L2", "story": "L2"})
    other_force = lower.model_copy(update={"id": other.id})
    batch = BeamBatchInput(beams=[beam, other], forces=[other_force, governing])
    expected = [(beam, governing), (other, other_force)]
    assert batch.get_merged_data() == expected
    assert merge_geometry_forces(iter(batch.beams), iter(batch.forces)) == expected
    assert validate_import(batch).ok

    unmatched = BeamBatchInput(beams=[beam], forces=[other_force])
    assert unmatched.get_merged_data() == []
    assert not validate_import(unmatched).ok


def test_parse_dual_csv_generic(tmp_path: Path) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"

    _write_csv(
        geometry_csv,
        """
BeamID,b (mm),D (mm),Span (mm),fck,fy,Cover (mm)
B1,300,500,5000,25,500,40
B2,300,450,4500,25,500,40
""",
    )

    _write_csv(
        forces_csv,
        """
BeamID,Mu (kN-m),Vu (kN),Load Case
B1,150,80,1.5(DL+LL)
B2,120,60,1.5(DL+LL)
""",
    )

    batch, warnings = parse_dual_csv(geometry_csv, forces_csv, format_hint="generic")

    assert len(batch.beams) == 2
    assert len(batch.forces) == 2
    assert warnings.warnings == []

    report = validate_import(batch)
    assert report.ok is True
    assert report.details.get("matched") == 2


def test_single_csv_lossless_accounts_each_physical_row_once(tmp_path: Path) -> None:
    combined = tmp_path / "combined.csv"
    _write_csv(
        combined,
        (
            "BeamID,b (mm),D (mm),Span (mm),fck,fy,Cover (mm),"
            "Mu (kN-m),Vu (kN),Notes\n"
            "B1,300,500,5000,25,500,40,150,80,primary\n"
            "B2,300,450,4500,25,500,40,120,60,secondary"
        ),
    )

    result = parse_single_csv_lossless(combined, format_hint="generic")

    assert result.status is ImportStatus.ACCEPTED
    assert result.batch is not None
    assert (
        result.ledger.geometry_artifact.sha256 == result.ledger.forces_artifact.sha256
    )
    assert result.ledger.totals.source_rows == 2
    assert result.ledger.totals.accepted_rows == 2
    assert len(result.ledger.rows) == 2
    assert all(row.artifact_role == "combined" for row in result.ledger.rows)


def test_csv_preserves_source_headers_and_start_lines(tmp_path: Path) -> None:
    combined = tmp_path / "combined.csv"
    source = (
        b"beam_id,b_mm,D_mm, d_mm ,Span (m),fck,fy, cover_mm ,mu_knm,vu_kn,Load Case,Notes\r\n"
        b'B1,300,500,410,6,30,500,60,-150,-80,ULS,"two\r\nlines"\r\n'
        b"B2,300,500,420,6,30,500,55,120,70,ULS,note\r\n"
    )
    combined.write_bytes(source)

    result = parse_single_csv_lossless(combined, format_hint="generic")

    assert result.status is ImportStatus.ACCEPTED
    assert result.batch is not None
    beam, force = result.batch.beams[0], result.batch.forces[0]
    assert (beam.section.d_mm, beam.section.cover_mm, beam.length_m) == (410, 60, 6)
    assert (force.load_case, force.mu_knm, force.vu_kn) == ("ULS", 150, 80)
    assert result.ledger.geometry_artifact.sha256 == sha256(source).hexdigest()
    assert [row.source_row_number for row in result.ledger.rows] == [2, 4]
    first_fields = {field.raw_header: field for field in result.ledger.rows[0].fields}
    assert first_fields[" d_mm "].parsed_value == 410
    assert first_fields[" cover_mm "].parsed_value == 60
    assert first_fields["Span (m)"].parsed_value == 6000
    assert first_fields["mu_knm"].parsed_value == -150
    assert first_fields["vu_kn"].parsed_value == -80
    assert first_fields["Notes"].raw_value == "two\r\nlines"


@pytest.mark.parametrize(
    ("force_row", "expected_code"),
    [
        ("A,B_C,150,80,ULS", ImportIssueCode.SOURCE_ID_MISMATCH),
        ("A_B,C,150,80,", ImportIssueCode.MISSING_VALUE),
    ],
)
def test_generic_dual_import_binds_the_actual_member_and_load_case(
    tmp_path: Path, force_row: str, expected_code: ImportIssueCode
) -> None:
    geometry = tmp_path / "geometry.csv"
    forces = tmp_path / "forces.csv"
    _write_csv(
        geometry,
        "beam_id,story,b_mm,D_mm,span_mm,fck,fy,cover_mm\nA_B,C,300,500,6000,30,500,40",
    )
    _write_csv(forces, f"beam_id,story,mu_knm,vu_kn,Load Case\n{force_row}")

    result = parse_dual_csv_lossless(geometry, forces, format_hint="generic")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    (issue,) = result.issues
    assert issue.code is expected_code
    assert (issue.artifact_role, issue.source_row_number) == ("forces", 2)


def test_invalid_csv_framing_blocks_before_losing_a_beam(tmp_path: Path) -> None:
    combined = tmp_path / "combined.csv"
    source = (
        b"beam_id,b_mm,D_mm,span_mm,fck,fy,cover_mm,mu_knm,vu_kn,Notes\r\n"
        b'B1,300,500,6000,25,500,40,150,80,"unclosed\r\n'
        b"B2,300,500,6000,25,500,40,120,70,note\r\n"
    )
    combined.write_bytes(source)

    result = parse_single_csv_lossless(combined, format_hint="generic")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    (issue,) = result.issues
    assert (issue.code, issue.path) == (
        ImportIssueCode.ADAPTER_PARSE_ERROR,
        "combined.source",
    )
    assert "starting at line 2" in issue.message
    assert result.ledger.geometry_artifact.sha256 == sha256(source).hexdigest()


@pytest.mark.parametrize("paired", [False, True])
def test_adapter_and_ledger_read_the_same_captured_csv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, paired: bool
) -> None:
    source_path = tmp_path / "beams.csv"
    forces_path = tmp_path / "forces.csv"
    if paired:
        original = (
            b"beam_id,b_mm,D_mm,span_mm,fck,fy,cover_mm\nB1,300,500,6000,25,500,40\n"
        )
        forces_path.write_bytes(b"beam_id,mu_knm,vu_kn\nB1,150,80\n")
    else:
        original = (
            b"beam_id,b_mm,D_mm,span_mm,fck,fy,cover_mm,mu_knm,vu_kn\n"
            b"B1,300,500,6000,25,500,40,150,80\n"
        )
    source_path.write_bytes(original)
    load_geometry = GenericCSVAdapter.load_geometry

    def replace_source_then_read(adapter, source, defaults):
        source_path.write_bytes(original.replace(b"B1,300", b"B1,350"))
        return load_geometry(adapter, source, defaults)

    monkeypatch.setattr(GenericCSVAdapter, "load_geometry", replace_source_then_read)
    if paired:
        result = parse_dual_csv_lossless(
            source_path, forces_path, format_hint="generic"
        )
    else:
        result = parse_single_csv_lossless(source_path, format_hint="generic")

    assert result.status is ImportStatus.ACCEPTED
    assert result.batch is not None
    assert (result.batch.beams[0].section.width_mm, result.batch.forces[0].mu_knm) == (
        300,
        150,
    )
    assert result.ledger.geometry_artifact.name == "beams.csv"
    assert result.ledger.geometry_artifact.sha256 == sha256(original).hexdigest()


def test_single_csv_lossless_blocks_malformed_action_without_zero(
    tmp_path: Path,
) -> None:
    combined = tmp_path / "combined.csv"
    _write_csv(
        combined,
        (
            "BeamID,b (mm),D (mm),fck,fy,Cover (mm),Mu (kN-m),Vu (kN)\n"
            "B1,300,500,25,500,40,not-a-number,80"
        ),
    )

    result = parse_single_csv_lossless(combined, format_hint="generic")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert result.ledger.totals.source_rows == 1
    assert result.ledger.totals.blocked_rows == 1
    assert ImportIssueCode.MALFORMED_NUMBER in {issue.code for issue in result.issues}


def test_parse_dual_csv_unmatched_warns(tmp_path: Path) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"

    _write_csv(
        geometry_csv,
        """
BeamID,b (mm),D (mm),Span (mm),fck,fy,Cover (mm)
B1,300,500,5000,25,500,40
B2,300,450,4500,25,500,40
""",
    )

    _write_csv(
        forces_csv,
        """
BeamID,Mu (kN-m),Vu (kN)
B1,150,80
""",
    )

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="generic")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert result.ledger.totals.unmatched_geometry == 1
    assert ImportIssueCode.UNMATCHED_GEOMETRY in {issue.code for issue in result.issues}

    with pytest.raises(LosslessImportBlockedError):
        parse_dual_csv(geometry_csv, forces_csv, format_hint="generic")


def test_lossless_import_accounts_every_row_and_field(tmp_path: Path) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        """
BeamID,b (mm),D (mm),Span (mm),fck,fy,Cover (mm),Notes
B1,300,500,5000,25,500,40,primary
B2,300,450,4500,25,500,40,secondary
""",
    )
    _write_csv(
        forces_csv,
        """
BeamID,Mu (kN-m),Vu (kN),Load Case
B1,150,80,1.5(DL+LL)
B2,120,60,1.5(DL+LL)
""",
    )

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="generic")

    assert result.status is ImportStatus.ACCEPTED
    assert result.batch is not None
    assert result.ledger.totals.source_rows == 4
    assert result.ledger.totals.accepted_rows == 4
    assert result.ledger.totals.blocked_rows == 0
    assert all(len(row.fields) > 0 for row in result.ledger.rows)
    notes = [
        field
        for row in result.ledger.rows
        for field in row.fields
        if field.raw_header == "Notes"
    ]
    assert notes and notes[0].action is ImportFieldAction.METADATA_ONLY


@pytest.mark.parametrize("bad_value", ["not-a-number", "NaN", "inf", "-inf"])
def test_malformed_or_non_finite_force_blocks_without_zero_substitution(
    tmp_path: Path, bad_value: str
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        "BeamID,b (mm),D (mm),fck,fy,Cover (mm),Span (mm)\nB1,300,500,25,500,40,5000",
    )
    _write_csv(
        forces_csv,
        f"BeamID,Mu (kN-m),Vu (kN)\nB1,{bad_value},80",
    )

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="generic")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert result.ledger.totals.source_rows == 2
    assert result.ledger.totals.accepted_rows == 1
    assert result.ledger.totals.blocked_rows == 1
    expected = (
        ImportIssueCode.MALFORMED_NUMBER
        if bad_value == "not-a-number"
        else ImportIssueCode.NON_FINITE_NUMBER
    )
    assert expected in {issue.code for issue in result.issues}


def test_unknown_calculation_header_blocks_but_reports_field(tmp_path: Path) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        (
            "BeamID,b (mm),D (mm),fck,fy,Cover (mm),Mystery Depth\n"
            "B1,300,500,25,500,40,450"
        ),
    )
    _write_csv(
        forces_csv,
        "BeamID,Mu (kN-m),Vu (kN)\nB1,150,80",
    )

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="generic")

    assert result.status is ImportStatus.BLOCKED
    assert ImportIssueCode.UNKNOWN_CALCULATION_HEADER in {
        issue.code for issue in result.issues
    }
    mystery = next(
        field
        for row in result.ledger.rows
        for field in row.fields
        if field.raw_header == "Mystery Depth"
    )
    assert mystery.action is ImportFieldAction.REJECTED


def test_duplicate_member_identity_blocks_every_duplicate(tmp_path: Path) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        (
            "BeamID,b (mm),D (mm),fck,fy,Cover (mm)\n"
            "B1,300,500,25,500,40\nB1,350,550,25,500,40"
        ),
    )
    _write_csv(
        forces_csv,
        "BeamID,Mu (kN-m),Vu (kN)\nB1,150,80",
    )

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="generic")

    duplicate_rows = [
        row
        for row in result.ledger.rows
        if ImportIssueCode.DUPLICATE_RECORD_ID in row.issue_codes
    ]
    assert result.status is ImportStatus.BLOCKED
    assert len(duplicate_rows) == 2
    assert all(row.status is ImportStatus.BLOCKED for row in duplicate_rows)


def test_auto_detection_blocks_when_multiple_adapters_match(tmp_path: Path) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    combined = "Story,Label,b (mm),D (mm),Mu (kN-m),Vu (kN)\nL1,B1,300,500,150,80"
    _write_csv(geometry_csv, combined)
    _write_csv(forces_csv, combined)

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="auto")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert len(result.ledger.adapter_selection.candidates) > 1
    assert ImportIssueCode.AMBIGUOUS_FORMAT in {issue.code for issue in result.issues}


@pytest.mark.parametrize(
    ("format_hint", "geometry", "forces"),
    [
        (
            "safe",
            (
                "Strip,Story,StartX,StartY,EndX,EndY,Width,Depth,fck,fy\n"
                "S1,Slab,0,0,5,0,1000,200,30,500"
            ),
            ("Strip,Story,LoadCombo,Position,M22,V23\nS1,Slab,1.5DL+1.5LL,0,120,80"),
        ),
        (
            "staad",
            ("Member,X1,Y1,X2,Y2,Width,Depth,fck,fy\nB1,0,0,5,0,300,500,30,500"),
            "Member,LC,Dist,My,Fy\nB1,101,0,120,80",
        ),
    ],
)
def test_explicit_safe_and_staad_adapters_remain_lossless(
    tmp_path: Path,
    format_hint: str,
    geometry: str,
    forces: str,
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(geometry_csv, geometry)
    _write_csv(forces_csv, forces)

    result = parse_dual_csv_lossless(
        geometry_csv,
        forces_csv,
        format_hint=format_hint,
        defaults=DesignDefaults(fck_mpa=30, fy_mpa=500, cover_mm=40, stirrup_dia_mm=12),
    )

    assert result.status is ImportStatus.ACCEPTED
    assert result.batch is not None
    assert result.ledger.adapter_selection.reason == "explicit"
    assert result.ledger.totals.source_rows == 2
    assert result.ledger.totals.accepted_rows == 2
    assert result.ledger.totals.matched_records == 1
    assert result.batch.beams[0].section.stirrup_dia_mm == 12


@pytest.mark.parametrize(
    ("format_hint", "geometry_header", "geometry_row", "force_header", "force_row"),
    [
        ("safe", "Strip,Story", "S1,Slab", "Strip,Story,Mu_max", "S1,Slab,120"),
        ("staad", "Member", "B1", "Member,LC,My_max", "B1,101,120"),
    ],
)
def test_safe_and_staad_refuse_placeholder_geometry_and_missing_shear(
    tmp_path: Path,
    format_hint: str,
    geometry_header: str,
    geometry_row: str,
    force_header: str,
    force_row: str,
) -> None:
    geometry = tmp_path / "geometry.csv"
    forces = tmp_path / "forces.csv"
    _write_csv(geometry, f"{geometry_header}\n{geometry_row}")
    _write_csv(forces, f"{force_header}\n{force_row}")

    result = parse_dual_csv_lossless(
        geometry,
        forces,
        format_hint=format_hint,
        defaults=DesignDefaults(fck_mpa=30, fy_mpa=500, cover_mm=40),
    )

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    paths = {issue.path for issue in result.issues}
    assert {"geometry.headers.width_mm", "geometry.headers.depth_mm"} <= paths
    assert {"geometry.headers.point1_x", "geometry.headers.point2_y"} <= paths
    assert "forces.headers.vu_max" in paths


def test_staad_envelope_uses_the_governing_source_extremum(tmp_path: Path) -> None:
    geometry = tmp_path / "geometry.csv"
    forces = tmp_path / "forces.csv"
    _write_csv(geometry, "Member,X1,Y1,X2,Y2,Width,Depth\nB1,0,0,5,0,300,500")
    _write_csv(forces, "Member,LC,My_max,My_min,Fy_max\nB1,101,120,-250,-80")

    result = parse_dual_csv_lossless(
        geometry,
        forces,
        format_hint="staad",
        defaults=DesignDefaults(fck_mpa=30, fy_mpa=500, cover_mm=40),
    )

    assert result.status is ImportStatus.ACCEPTED
    assert result.batch is not None
    (force,) = result.batch.forces
    assert (force.load_case, force.mu_knm, force.vu_kn) == ("101", 250, 80)


def test_non_generic_adapter_blocks_without_explicit_project_defaults(
    tmp_path: Path,
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        (
            "Strip,Story,StartX,StartY,EndX,EndY,Width,Depth,fck,fy\n"
            "S1,Slab,0,0,5,0,1000,200,30,500"
        ),
    )
    _write_csv(
        forces_csv,
        "Strip,Story,LoadCombo,Position,M22,V23\nS1,Slab,1.5DL+1.5LL,0,120,80",
    )

    result = parse_dual_csv_lossless(geometry_csv, forces_csv, format_hint="safe")

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert ImportIssueCode.MISSING_PROJECT_DEFAULTS in {
        issue.code for issue in result.issues
    }


@pytest.mark.parametrize(
    ("geometry_id", "force_ids", "blocked"),
    [
        ("101", ("101", " 101 "), False),
        ("101", ("", ""), False),
        ("", ("101", "101"), False),
        ("101", ("101", "202"), True),
    ],
)
def test_etabs_lossless_import_checks_explicit_ids_on_each_force_row(
    tmp_path: Path,
    geometry_id: str,
    force_ids: tuple[str, str],
    blocked: bool,
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        "Story,Label,UniqueName,ObjType,AnalSect,XI,YI,ZI,XJ,YJ,ZJ\n"
        f"Ground,B1,{geometry_id},Beam,B300X500,0,0,0,5,0,0",
    )
    _write_csv(
        forces_csv,
        "Story,Label,Unique Name,Output Case,Station,M3,V2\n"
        f"Ground,B1,{force_ids[0]},ULS,0,100,50\n"
        f"Ground,B1,{force_ids[1]},ULS,1,80,40",
    )

    result = parse_dual_csv_lossless(
        geometry_csv,
        forces_csv,
        format_hint="etabs",
        defaults=DesignDefaults(fck_mpa=25, fy_mpa=500, cover_mm=40),
    )

    assert result.ledger.totals.source_rows == 3
    if blocked:
        assert result.status is ImportStatus.BLOCKED
        assert result.batch is None
        assert result.ledger.totals.blocked_rows == 1
        assert result.ledger.totals.matched_records == 0
        (issue,) = result.issues
        assert issue.code is ImportIssueCode.SOURCE_ID_MISMATCH
        assert issue.path == "forces.rows[3].unique_name"
        assert result.ledger.rows[-1].issue_codes == (issue.code,)
    else:
        assert result.status is ImportStatus.ACCEPTED
        assert result.batch is not None
        (force,) = result.batch.forces
        assert force.station_count == 2
        assert force.mu_knm == 100


def test_etabs_lossless_import_ledgers_malformed_force_without_substitution(
    tmp_path: Path,
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        (
            "Story,Label,ObjType,AnalSect,XI,YI,ZI,XJ,YJ,ZJ\n"
            "Ground,B1,Beam,B300X500,0,0,0,5,0,0"
        ),
    )
    _write_csv(
        forces_csv,
        ("Story,Label,Output Case,Station,M3,V2\nGround,B1,ULS,0,not-a-number,50"),
    )

    result = parse_dual_csv_lossless(
        geometry_csv,
        forces_csv,
        format_hint="etabs",
        defaults=DesignDefaults(fck_mpa=25, fy_mpa=500, cover_mm=40),
    )

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert result.ledger.totals.source_rows == 2
    assert result.ledger.totals.accepted_rows == 1
    assert result.ledger.totals.blocked_rows == 1
    assert ImportIssueCode.MALFORMED_NUMBER in {issue.code for issue in result.issues}


def test_etabs_lossless_import_blocks_unknown_section_dimensions(
    tmp_path: Path,
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        (
            "Story,Label,ObjType,AnalSect,XI,YI,ZI,XJ,YJ,ZJ\n"
            "Ground,B1,Beam,UNKNOWN_SECTION,0,0,0,5,0,0"
        ),
    )
    _write_csv(
        forces_csv,
        "Story,Label,Output Case,Station,M3,V2\nGround,B1,ULS,0,120,50",
    )

    result = parse_dual_csv_lossless(
        geometry_csv,
        forces_csv,
        format_hint="etabs",
        defaults=DesignDefaults(fck_mpa=25, fy_mpa=500, cover_mm=40),
    )

    assert result.status is ImportStatus.BLOCKED
    assert result.batch is None
    assert ImportIssueCode.ADAPTER_PARSE_ERROR in {
        issue.code for issue in result.issues
    }


def test_etabs_lossless_ledger_requires_case_station_and_section_identity(
    tmp_path: Path,
) -> None:
    geometry_csv = tmp_path / "geometry.csv"
    forces_csv = tmp_path / "forces.csv"
    _write_csv(
        geometry_csv,
        "Story,Label,XI,YI,ZI,XJ,YJ,ZJ\nGround,B1,0,0,0,5,0,0",
    )
    _write_csv(
        forces_csv,
        "Story,Label,M3,V2\nGround,B1,120,50",
    )

    result = parse_dual_csv_lossless(
        geometry_csv,
        forces_csv,
        format_hint="etabs",
        defaults=DesignDefaults(fck_mpa=25, fy_mpa=500, cover_mm=40),
    )

    assert result.status is ImportStatus.BLOCKED
    missing_paths = {
        issue.path
        for issue in result.issues
        if issue.code is ImportIssueCode.MISSING_REQUIRED_HEADER
    }
    assert "geometry.headers.section_name" in missing_paths
    assert "forces.headers.case_id" in missing_paths
    assert "forces.headers.station" in missing_paths
