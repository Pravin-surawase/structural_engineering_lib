"""Qualify the public floor-review CLI in an installed distribution."""

from __future__ import annotations

import csv
import hashlib
import json
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

FIXTURES = Path("Python/examples/floor_review")
PAIRED = FIXTURES / "etabs-paired"
ETABS_WORKSHEETS = {
    "beam_table": "Element Forces - Beams",
    "column_table": "Element Forces - Columns",
}


def input_paths(repo: Path) -> tuple[Path, ...]:
    return (
        Path(__file__),
        repo / FIXTURES / "prepared.csv",
        repo / FIXTURES / "prepared.xlsx",
        repo / PAIRED / "packet.json",
        repo / PAIRED / "beam-forces.csv",
        repo / PAIRED / "column-forces.csv",
    )


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _verify_prepared(
    csv: dict, workbook: dict, csv_path: Path, xlsx_path: Path
) -> None:
    csv_hash, xlsx_hash = _sha256(csv_path), _sha256(xlsx_path)
    for package, digest in ((csv, csv_hash), (workbook, xlsx_hash)):
        if (
            len(package["members"]) != 2
            or package["summary"]["engineering_statuses"] != {"PASS": 2}
            or [artifact["sha256"] for artifact in package["artifacts"]] != [digest]
        ):
            raise AssertionError("Prepared floor results or artifact identity changed")

    for row, (csv_beam, sheet_beam) in enumerate(
        zip(csv["members"], workbook["members"], strict=True), start=2
    ):
        if (
            csv_beam["canonical_input"] != sheet_beam["canonical_input"]
            or csv_beam["signed_actions"] != sheet_beam["signed_actions"]
            or csv_beam["evaluation"]["result"]["calculation"]
            != sheet_beam["evaluation"]["result"]["calculation"]
            or csv_beam["evaluation"]["engineering_status"] != "PASS"
            or sheet_beam["evaluation"]["engineering_status"] != "PASS"
        ):
            raise AssertionError(f"Prepared CSV/XLSX checks differ at row {row}")
        for format_name, member, digest in (
            ("csv", csv_beam, csv_hash),
            ("xlsx", sheet_beam, xlsx_hash),
        ):
            source = member["source_identity"]
            if (
                source["input_artifact_sha256"] != digest
                or source["source_row_number"] != row
            ):
                raise AssertionError(
                    f"Prepared {format_name} provenance differs at row {row}"
                )
        if (
            sheet_beam["source_identity"]["source_format"] != "xlsx"
            or sheet_beam["source_identity"]["worksheet"] != "Beams"
            or sheet_beam["source_identity"]["worksheet_row_number"] != row
        ):
            raise AssertionError(f"Prepared workbook lost its worksheet or row {row}")


def _verify_paired(package: dict, source: Path) -> None:
    expected = {"L2/B1": "PASS", "L2/B2": "FAIL", "L2/C1": "NOT_EVALUATED"}
    members = {
        member["member_id"]: member["evaluation"] for member in package["members"]
    }
    if (
        len(package["members"]) != len(expected)
        or {member: item["engineering_status"] for member, item in members.items()}
        != expected
        or package["summary"]["engineering_statuses"]
        != {"PASS": 1, "FAIL": 1, "NOT_EVALUATED": 1}
        or members["L2/C1"]["reason"] != "COLUMN_INTAKE_ONLY"
    ):
        raise AssertionError("Paired ETABS fixture dispositions changed")
    expected_hashes = {
        name: _sha256(source.parent / name)
        for name in ("packet.json", "beam-forces.csv", "column-forces.csv")
    }
    governing = members["L2/B2"]["governing"]["hogging"]
    if (
        {artifact["file"]: artifact["sha256"] for artifact in package["artifacts"]}
        != expected_hashes
        or governing["combination"] != "ULS-G1"
        or governing["station_mm"] != 200
        or governing["m3_nmm"] != -238_000_000
        or governing["v2_n"] != 128_000
        or governing["source_row_id"] != f"beam:{expected_hashes['beam-forces.csv']}:13"
    ):
        raise AssertionError(
            "Paired ETABS fixture governing actions or provenance changed"
        )


def _verify_named_etabs(
    package: dict, baseline: dict, packet_path: Path, workbook_path: Path
) -> None:
    if (
        package["members"] != baseline["members"]
        or package["summary"] != baseline["summary"]
    ):
        raise AssertionError("Named ETABS worksheets changed the paired CSV results")

    artifacts = {artifact["role"]: artifact for artifact in package["artifacts"]}
    csv_artifacts = {artifact["role"]: artifact for artifact in baseline["artifacts"]}
    if (
        len(package["artifacts"]) != 3
        or artifacts.keys() != {"manifest", *ETABS_WORKSHEETS}
        or artifacts["manifest"]["file"] != packet_path.name
        or artifacts["manifest"]["sha256"] != _sha256(packet_path)
    ):
        raise AssertionError("Named ETABS packet identity changed")

    workbook_hash = _sha256(workbook_path)
    for role, worksheet in ETABS_WORKSHEETS.items():
        sheet = artifacts[role]
        csv_table = csv_artifacts[role]
        if (
            sheet["file"] != workbook_path.name
            or sheet["sha256"] != workbook_hash
            or sheet["declared_sha256"] != workbook_hash
            or sheet["worksheet"] != worksheet
            or sheet["projection_sha256"] != csv_table["sha256"]
            or sheet["table_text"] != csv_table["table_text"]
        ):
            raise AssertionError(f"{role}: worksheet projection or identity changed")


def _qualify_named_etabs(
    run: Callable[..., dict], source: Path, output: Path, baseline: dict
) -> dict[str, dict[str, str]]:
    from openpyxl import Workbook, load_workbook

    csv_packet = json.loads(source.read_text(encoding="utf-8"))
    inputs: dict[str, dict[str, str]] = {}

    def record(path: Path) -> str:
        digest = _sha256(path)
        inputs[path.name] = {"path": str(path), "sha256": digest}
        return digest

    def write_packet(
        case: str, workbook_path: Path, *, column_sheet: str | None = None
    ) -> Path:
        packet = dict(csv_packet)
        workbook_hash = record(workbook_path)
        for role, worksheet in ETABS_WORKSHEETS.items():
            packet[role] = dict(
                csv_packet[role],
                file=workbook_path.name,
                sha256=workbook_hash,
                worksheet=(
                    column_sheet
                    if role == "column_table" and column_sheet
                    else worksheet
                ),
            )
        path = output / f"{case}-packet.json"
        path.write_text(json.dumps(packet, indent=2) + "\n", encoding="utf-8")
        record(path)
        return path

    case = "etabs-named-worksheets"
    workbook_path = output / f"{case}.xlsx"
    workbook = Workbook()
    try:
        workbook.active.title = "Notes"
        workbook.active.append(["Use the worksheets named in the packet."])
        for role, worksheet in ETABS_WORKSHEETS.items():
            sheet = workbook.create_sheet(worksheet)
            with (source.parent / csv_packet[role]["file"]).open(
                encoding="utf-8", newline=""
            ) as table:
                for row in csv.reader(table):
                    sheet.append(row)
        workbook.save(workbook_path)
    finally:
        workbook.close()

    packet_path = write_packet(case, workbook_path)
    projected = run(case, "review", packet_path, "etabs-paired")
    _verify_named_etabs(projected, baseline, packet_path, workbook_path)

    def verify_refusal(case: str, path: Path, role: str, *diagnostics: str) -> None:
        blocked = run(case, "review", path, "etabs-paired", blocked=True)
        issues = blocked["issues"]
        if (
            blocked["members"]
            or blocked["summary"]["engineering_statuses"]
            or "paired_intake" in blocked["provenance"]
            or len(issues) != 1
            or issues[0]["code"] != "FLOOR.WORKSHEET_PROJECTION_BLOCKED"
            or issues[0]["path"] != role
            or any(text not in issues[0]["message"] for text in diagnostics)
        ):
            raise AssertionError(f"{case}: invalid worksheet did not block evaluation")

    for case, role, coordinate, value, message in (
        ("etabs-formula", "beam_table", "I4", "=1+1", "Formula cells"),
        ("etabs-error-cell", "column_table", "H4", "#DIV/0!", "Error cells"),
        (
            "etabs-multiline-cell",
            "beam_table",
            "I4",
            "first\nsecond",
            "Unsupported ETABS cell",
        ),
    ):
        rejected_workbook = output / f"{case}.xlsx"
        worksheet = ETABS_WORKSHEETS[role]
        invalid = load_workbook(workbook_path)
        try:
            invalid[worksheet][coordinate] = value
            invalid.save(rejected_workbook)
        finally:
            invalid.close()
        path = write_packet(case, rejected_workbook)
        verify_refusal(case, path, role, message, f"{worksheet}!{coordinate}")

    case = "etabs-missing-worksheet"
    missing_sheet = "Missing ETABS table"
    path = write_packet(case, workbook_path, column_sheet=missing_sheet)
    verify_refusal(
        case, path, "column_table", f"Worksheet {missing_sheet!r} was not found"
    )
    return inputs


def qualify(config: dict[str, Any]) -> dict[str, Any]:
    from openpyxl import load_workbook

    repo = Path(config["repo"])
    output = Path(config["output"])
    files = {}

    def run(
        case: str, phase: str, path: Path, profile: str, *, blocked: bool = False
    ) -> dict:
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "structural_lib",
                "floor-review",
                phase,
                str(path),
                "--profile",
                profile,
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
        report = output / f"{case}.json"
        report.write_text(result.stdout, encoding="utf-8")
        expected_exit = 2 if blocked else 0
        if result.returncode != expected_exit:
            raise AssertionError(
                f"{case}: expected exit {expected_exit}, got {result.returncode}. "
                f"{result.stderr[-2000:]} See {report}"
            )
        package = json.loads(result.stdout)
        if (
            package["schema_version"] != "local-floor-review/v1"
            or package["library_version"] != config["version"]
            or package["profile"] != profile
            or package["mode"] != phase
            or package["intake_status"] != ("BLOCKED" if blocked else "ACCEPTED")
            or package["review_status"] != "QUALIFIED_REVIEW_REQUIRED"
            or package["engineering_approval"] != "UNREVIEWED"
        ):
            raise AssertionError(
                f"{case}: floor-review identity or review status changed"
            )
        files[case] = {"path": str(report), "sha256": _sha256(report)}
        return package

    csv_path = repo / FIXTURES / "prepared.csv"
    xlsx_path = repo / FIXTURES / "prepared.xlsx"
    csv = run("prepared-csv", "review", csv_path, "prepared-csv")
    workbook = run("prepared-xlsx", "review", xlsx_path, "prepared-xlsx")
    _verify_prepared(csv, workbook, csv_path, xlsx_path)
    preview = run("workbook-preview", "preview", xlsx_path, "prepared-xlsx")
    if preview["summary"]["engineering_statuses"] != {"NOT_EVALUATED": 2} or [
        member["evaluation"]["engineering_status"] for member in preview["members"]
    ] != ["NOT_EVALUATED", "NOT_EVALUATED"]:
        raise AssertionError(
            "Prepared workbook preview must leave both beams unevaluated"
        )

    formula_path = output / "prepared-formula.xlsx"
    formula_workbook = load_workbook(xlsx_path)
    try:
        formula_workbook["Beams"]["J2"] = "=0-180"
        formula_workbook.save(formula_path)
    finally:
        formula_workbook.close()
    blocked = run(
        "workbook-formula", "review", formula_path, "prepared-xlsx", blocked=True
    )
    if blocked["members"] or {issue["code"] for issue in blocked["issues"]} != {
        "PREPARED_FLOOR_FORMULA_NOT_ALLOWED"
    }:
        raise AssertionError(
            "Prepared workbook formula did not block engineering evaluation"
        )

    packet_path = repo / PAIRED / "packet.json"
    paired = run("paired-etabs", "review", packet_path, "etabs-paired")
    _verify_paired(paired, packet_path)
    named_etabs_inputs = _qualify_named_etabs(run, packet_path, output, paired)
    return {
        "files": files,
        "formula_input": {"path": str(formula_path), "sha256": _sha256(formula_path)},
        "named_etabs_inputs": named_etabs_inputs,
        "etabs_evidence": "SYNTHETIC_FIXTURE",
    }
