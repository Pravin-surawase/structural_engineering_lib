"""Unit evidence for the Weekly Python shard planner and comparator."""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
shards = importlib.import_module("scripts._lib.weekly_python_shards")
pytestmark = pytest.mark.repo_only


def _report(*, shard, inventory, phases, commit="abc", exit_code=0):
    return {
        "schema_version": shards.SCHEMA,
        "commit": commit,
        "shard": shard,
        "collected_inventory": inventory,
        "selected_inventory": inventory if shard is None else [],
        "phase_results": phases,
        "pytest_exit": exit_code,
        "wall_duration_seconds": 1.0,
    }


def _phase(outcome="passed", duration=1.0):
    return {
        "setup": {"outcome": "passed", "duration_seconds": 0.1},
        "call": {"outcome": outcome, "duration_seconds": duration},
        "teardown": {"outcome": "passed", "duration_seconds": 0.1},
    }


@pytest.mark.parametrize("mode", ["comparison", "standard"])
def test_weekly_checks_every_selected_test(tmp_path: Path, mode: str):
    inventory = [
        {"nodeid": "tests/test_a.py::test_one", "file": "tests/test_a.py"},
        {"nodeid": "tests/test_a.py::test_two", "file": "tests/test_a.py"},
        {"nodeid": "tests/test_b.py::test_one", "file": "tests/test_b.py"},
        {"nodeid": "tests/test_c.py::test_one", "file": "tests/test_c.py"},
        {"nodeid": "tests/test_d.py::test_one", "file": "tests/test_d.py"},
    ]
    phases = {
        inventory[0]["nodeid"]: _phase(duration=5.0),
        inventory[1]["nodeid"]: _phase(duration=4.0),
        inventory[2]["nodeid"]: _phase(duration=3.0),
        inventory[3]["nodeid"]: _phase(duration=2.0),
        inventory[4]["nodeid"]: _phase(duration=1.0),
    }
    baseline = _report(shard=None, inventory=inventory, phases=phases)
    baseline_path = tmp_path / "pytest.json"
    baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
    plan_path = tmp_path / "plan.json"

    if mode == "comparison":
        plan = shards.make_plan(baseline_path, plan_path, "abc")
    else:
        # These synthetic paths do not exist in the checked-in timing data.
        plan = shards._weighted_plan(inventory, "abc")
    assert plan["shards"]["1"] == ["tests/test_a.py"]
    assert set().union(*map(set, plan["shards"].values())) == {
        entry["file"] for entry in inventory
    }

    reports = tmp_path / "reports"
    for number, files in plan["shards"].items():
        selected = [entry for entry in inventory if entry["file"] in files]
        report = _report(
            shard=int(number),
            inventory=inventory,
            phases={entry["nodeid"]: phases[entry["nodeid"]] for entry in selected},
        )
        report["selected_inventory"] = selected
        target = reports / f"run-{number}" / f"pytest-{number}.json"
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps(report), encoding="utf-8")

    if mode == "comparison":
        result = shards.compare(baseline_path, plan_path, reports, "abc")
        assert result["outcome_parity"] == "PASS"
    else:
        result = shards.audit(reports, "abc")
    assert result["status"] == "PASS"
    assert result["selected_test_count"] == len(inventory)
    assert result["selection_parity"] == "PASS"


def test_plan_rejects_failed_or_incomplete_serial_baseline(tmp_path: Path):
    inventory = [{"nodeid": "tests/test_a.py::test_one", "file": "tests/test_a.py"}]
    bad = _report(shard=None, inventory=inventory, phases={}, exit_code=1)
    path = tmp_path / "pytest.json"
    path.write_text(json.dumps(bad), encoding="utf-8")
    try:
        shards.make_plan(path, tmp_path / "plan.json", "abc")
    except ValueError as exc:
        assert "passing serial" in str(exc)
    else:
        raise AssertionError("failed baseline was accepted")


def test_plan_distributes_t_beam_cases_and_retains_other_file_groups(tmp_path: Path):
    t_beam_file = shards.T_BEAM_MEMBER_TEST
    other_file = "tests/test_other.py"
    inventory = [
        {"nodeid": f"{t_beam_file}::test_case[{number}]", "file": t_beam_file}
        for number in range(4)
    ] + [
        {"nodeid": f"{other_file}::test_case[{number}]", "file": other_file}
        for number in range(2)
    ]
    phases = {
        entry["nodeid"]: _phase(duration=5.0 if entry["file"] == t_beam_file else 1.0)
        for entry in inventory
    }
    baseline = _report(shard=None, inventory=inventory, phases=phases)
    baseline_path = tmp_path / "pytest.json"
    baseline_path.write_text(json.dumps(baseline), encoding="utf-8")
    plan = shards.make_plan(baseline_path, tmp_path / "plan.json", "abc")

    t_beam_nodes = {entry["nodeid"] for entry in inventory[:4]}
    assigned_groups = list(map(set, plan["shards"].values()))
    assert all(len(groups & t_beam_nodes) == 1 for groups in assigned_groups)
    assert sum(other_file in groups for groups in assigned_groups) == 1
