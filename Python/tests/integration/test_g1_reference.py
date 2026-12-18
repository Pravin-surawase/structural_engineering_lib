"""Keep the synthetic G+1 inventory independent of any calculated results."""

import json
import runpy
from collections import Counter
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[2] / "examples/g1_reference"
build_inventory = runpy.run_path(str(EXAMPLE / "inventory.py"))["build_inventory"]


@pytest.fixture
def reference():
    return json.loads((EXAMPLE / "reference.json").read_text(encoding="utf-8"))


def test_every_expected_object_retains_its_checks_before_analysis(reference):
    report = build_inventory(reference)
    assert (report["reference_id"], report["revision"]) == ("SYNTHETIC-G1", 1)
    assert (report["evidence"], report["status"], report["engineering"]) == (
        "SYNTHETIC",
        "HOLD",
        "NOT_EVALUATED",
    )
    assert all(value is None for value in report["external_evidence"].values())
    assert report["counts"] == {
        "spans": 24,
        "columns": 18,
        "gross_panels": 8,
        "intersections": 18,
        "base_positions": 9,
    }
    assert len(report["node_xyz_mm"]) == 27
    assert len(report["members"]) == 77
    expected = {
        "spans": "actions flexure shear interaction service anchorage detailing",
        "columns": "stability interaction shear service detailing",
        "gross_panels": "geometry flexure shear service detailing transfer",
        "intersections": "ends shear strength detailing",
        "base_positions": "reaction mapping transfer",
    }
    common = {"source", "basis", "loads", "uls", "sls", "lateral", "review", "bars"}
    for member, item in report["members"].items():
        assert item["checks"] == {
            f"{member}/{code}": "UNRESOLVED"
            for code in expected[item["family"]].split()
        }
        assert common <= set(item["missing_inputs"]) <= report["missing_inputs"].keys()
    assert report["member_checks"] == 405


def test_first_trace_retains_both_directions_storeys_and_physical_faces(reference):
    report = build_inventory(reference)
    members = report["members"]
    trace = report["first_trace"]
    panel = members[trace["panel"]]
    assert (panel["x_mm"], panel["y_mm"]) == (5000, 4000)
    left, right = trace["line"]
    assert left in panel["boundary"]
    assert members[left]["line"] == members[right]["line"] == "L1-X-2"
    assert members[left]["face_stations_mm"] == [225, 4775]
    assert members["L1-Y-B-12"]["face_stations_mm"] == [250, 3750]
    upper, lower = trace["segments"]
    assert report["node_xyz_mm"]["RF-B2"] == [5000, 4000, 6400]
    assert members[trace["intersection"]]["incident_ends"] == {
        left: "j",
        right: "i",
        "L1-Y-B-12": "j",
        "L1-Y-B-23": "i",
        upper: "i",
        lower: "j",
    }
    assert members["RF-B2"]["incident_ends"] == {
        "RF-X-2-AB": "j",
        "RF-X-2-BC": "i",
        "RF-Y-B-12": "j",
        "RF-Y-B-23": "i",
        upper: "j",
    }
    assert members[trace["base_position"]]["column"] == lower
    lines = Counter(item["line"] for item in members.values() if "line" in item)
    assert len(lines) == 12 and set(lines.values()) == {2}
    stacks = Counter(item["stack"] for item in members.values() if "stack" in item)
    assert len(stacks) == 9 and set(stacks.values()) == {2}


def test_unknown_scope_cannot_disappear_or_turn_into_nine_footings(reference):
    report = build_inventory(reference)
    for item in report["members"].values():
        if item["family"] == "base_positions":
            assert item["foundation_unit_ids"] is None
            assert {"base", "foundation"} <= set(item["missing_inputs"])
    scopes = report["open_scope_checks"]
    assert set(scopes) == {"foundations", "stairs", "other_members", "building"}
    assert report["scope_checks"] == 8
    assert all(set(s["checks"].values()) == {"UNRESOLVED"} for s in scopes.values())
    assert set(report["exclusions"]) == {"ground_slab", "project_comparison"}
    for exclusion in report["exclusions"].values():
        assert exclusion["reason"] and exclusion["review_basis"]


@pytest.mark.parametrize(
    ("family", "key", "wrong"),
    [
        ("spans", "ends", ["L1-B1", "L1-A1"]),
        ("columns", "ends", ["B0-A1", "L1-A2"]),
        (
            "gross_panels",
            "boundary",
            ["L1-X-1-AB", "L1-Y-A-12", "L1-X-2-BC", "L1-Y-B-12"],
        ),
        (
            "intersections",
            "incident",
            ["L1-X-1-AB", "L1-Y-A-12", "C-A1-B0-L1", "C-B1-L1-RF"],
        ),
        ("base_positions", "at", "B0-B2"),
        ("spans", "id", "L1-X-2-AB"),
    ],
)
def test_matching_totals_do_not_hide_changed_connections(reference, family, key, wrong):
    reference["grid"][family][0][key] = wrong
    with pytest.raises(ValueError, match="mismatch"):
        build_inventory(reference)


def test_missing_span_and_disconnected_trace_are_rejected(reference):
    span = reference["grid"]["spans"].pop()
    with pytest.raises(ValueError, match="spans inventory"):
        build_inventory(reference)
    reference["grid"]["spans"].append(span)
    reference["grid"]["first_trace"]["base_position"] = "F-A1"
    with pytest.raises(ValueError, match="First trace"):
        build_inventory(reference)


def test_independent_evidence_requires_a_separate_record(reference):
    reference["external_evidence"]["analysis_id"] = "UNRELATED"
    with pytest.raises(ValueError, match="synthetic"):
        build_inventory(reference)
