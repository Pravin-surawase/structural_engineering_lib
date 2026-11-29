"""Pytest evidence plugin and planner for four-job Weekly Verification.

Each shard collects the current suite with pytest's normal selection rules.
Prior timings only determine where each selected test runs.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from collections import defaultdict
from pathlib import Path
from time import perf_counter
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    import pytest

SCHEMA = "structlib-weekly-python-shards/v1"
SHARD_COUNT = 4
TIMING_WEIGHTS = Path(__file__).with_name("weekly_python_timings.json")
# The first serial trial measured 21 minutes in this file alone. Its cases
# can repeat the read-only module fixture on isolated runners.
T_BEAM_MEMBER_TEST = "tests/integration/test_t_beam_member.py"


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical(value).encode()).hexdigest()


def _read_json(path: Path) -> dict[str, Any]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Expected JSON object: {path}")
    return data


def _file_for_nodeid(nodeid: str) -> str:
    return nodeid.split("::", 1)[0]


def _shard_group(nodeid: str) -> str:
    filename = _file_for_nodeid(nodeid)
    return nodeid if filename == T_BEAM_MEMBER_TEST else filename


def _inventory(items: list[pytest.Item]) -> list[dict[str, str]]:
    return [
        {"nodeid": item.nodeid, "file": _file_for_nodeid(item.nodeid)} for item in items
    ]


def _inventory_nodeids(inventory: object) -> list[str]:
    if not isinstance(inventory, list):
        raise ValueError("inventory must be a list")
    nodeids: list[str] = []
    for entry in inventory:
        if not isinstance(entry, dict) or not isinstance(entry.get("nodeid"), str):
            raise ValueError("inventory entry is missing nodeid")
        nodeids.append(entry["nodeid"])
    if len(nodeids) != len(set(nodeids)):
        raise ValueError("inventory contains duplicate node IDs")
    return nodeids


def _outcome(report: pytest.TestReport) -> dict[str, Any]:
    value: dict[str, Any] = {"outcome": report.outcome}
    if hasattr(report, "wasxfail"):
        value["wasxfail"] = str(report.wasxfail)
    return value


class WeeklyShardEvidence:
    """Capture a serial baseline or select a planned post-filter shard."""

    def __init__(self, report_path: Path, plan_path: Path | None, shard: int | None):
        self.report_path = report_path
        self.plan_path = plan_path
        self.shard = shard
        self.collected: list[dict[str, str]] = []
        self.selected: list[dict[str, str]] = []
        self.results: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
        self.started = perf_counter()
        self.selection_error: str | None = None

    def pytest_collection_modifyitems(
        self, config: pytest.Config, items: list[pytest.Item]
    ) -> None:
        self.collected = _inventory(items)
        self.selected = list(self.collected)
        if self.shard is None:
            return
        try:
            commit = os.environ.get("GITHUB_SHA", "")
            plan = (
                _read_json(self.plan_path)
                if self.plan_path
                else _weighted_plan(self.collected, commit)
            )
            if plan.get("schema_version") != SCHEMA:
                raise ValueError("plan schema_version is invalid")
            if plan.get("commit") != commit:
                raise ValueError("plan commit does not match GITHUB_SHA")
            expected = plan.get("baseline_inventory")
            if expected != self.collected:
                raise ValueError(
                    "plan baseline inventory does not match post-filter collection"
                )
            shards = plan.get("shards")
            selected_groups = (
                shards.get(str(self.shard)) if isinstance(shards, dict) else None
            )
            if not isinstance(selected_groups, list) or not all(
                isinstance(value, str) for value in selected_groups
            ):
                raise ValueError(f"plan has no valid shard {self.shard}")
            group_set = set(selected_groups)
            selected_items = [
                item for item in items if _shard_group(item.nodeid) in group_set
            ]
            deselected = [
                item for item in items if _shard_group(item.nodeid) not in group_set
            ]
            items[:] = selected_items
            if deselected:
                config.hook.pytest_deselected(items=deselected)
            self.selected = _inventory(selected_items)
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            import pytest

            self.selection_error = str(exc)
            raise pytest.UsageError(f"weekly shard plan error: {exc}") from exc

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        self.results[report.nodeid][report.when] = {
            **_outcome(report),
            "duration_seconds": report.duration,
        }

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        selected_nodeids = [entry["nodeid"] for entry in self.selected]
        phases = {nodeid: self.results.get(nodeid, {}) for nodeid in selected_nodeids}
        duration_totals = {
            phase: sum(
                result.get(phase, {}).get("duration_seconds", 0.0)
                for result in phases.values()
            )
            for phase in ("setup", "call", "teardown")
        }
        payload = {
            "schema_version": SCHEMA,
            "commit": os.environ.get("GITHUB_SHA"),
            "shard": self.shard,
            "collected_inventory": self.collected,
            "selected_inventory": self.selected,
            "collection_digest": _digest(self.collected),
            "selected_digest": _digest(self.selected),
            "phase_results": phases,
            "duration_totals_seconds": duration_totals,
            "test_duration_seconds": sum(duration_totals.values()),
            "wall_duration_seconds": perf_counter() - self.started,
            "pytest_exit": int(exitstatus),
            "selection_error": self.selection_error,
        }
        self.report_path.parent.mkdir(parents=True, exist_ok=True)
        self.report_path.write_text(
            json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )


WeeklyShardEvidence.pytest_collection_modifyitems.pytest_impl = {"trylast": True}


def pytest_configure(config: pytest.Config) -> None:
    import pytest

    raw_report = os.environ.get("STRUCTLIB_WEEKLY_REPORT")
    if not raw_report:
        return
    raw_plan = os.environ.get("STRUCTLIB_WEEKLY_PLAN")
    raw_shard = os.environ.get("STRUCTLIB_WEEKLY_SHARD")
    if raw_plan and not raw_shard:
        raise pytest.UsageError("STRUCTLIB_WEEKLY_PLAN requires STRUCTLIB_WEEKLY_SHARD")
    shard: int | None = None
    if raw_shard:
        try:
            shard = int(raw_shard)
        except ValueError as exc:
            raise pytest.UsageError("STRUCTLIB_WEEKLY_SHARD must be 1..4") from exc
        if shard not in range(1, SHARD_COUNT + 1):
            raise pytest.UsageError("STRUCTLIB_WEEKLY_SHARD must be 1..4")
    config.pluginmanager.register(
        WeeklyShardEvidence(
            Path(raw_report), Path(raw_plan) if raw_plan else None, shard
        ),
        "structlib-weekly-python-shards",
    )


def _validate_baseline(
    baseline: dict[str, Any], commit: str
) -> tuple[list[dict[str, str]], dict[str, float]]:
    if baseline.get("schema_version") != SCHEMA:
        raise ValueError("baseline schema_version is invalid")
    if baseline.get("commit") != commit:
        raise ValueError("baseline commit does not match")
    if baseline.get("shard") is not None or baseline.get("pytest_exit") != 0:
        raise ValueError("baseline must be a passing serial report")
    inventory = baseline.get("selected_inventory")
    nodeids = _inventory_nodeids(inventory)
    if baseline.get("collected_inventory") != inventory:
        raise ValueError("baseline must retain the full serial collection")
    phases = baseline.get("phase_results")
    if not isinstance(phases, dict) or set(phases) != set(nodeids):
        raise ValueError("baseline has missing phase results")
    durations: dict[str, float] = defaultdict(float)
    for nodeid in nodeids:
        node_phases = phases[nodeid]
        if not isinstance(node_phases, dict) or not node_phases:
            raise ValueError(f"baseline has no phase result for {nodeid}")
        if not {"setup", "teardown"} <= set(node_phases):
            raise ValueError(
                f"baseline has incomplete setup/teardown phases for {nodeid}"
            )
        if (
            node_phases["setup"].get("outcome") == "passed"
            and "call" not in node_phases
        ):
            raise ValueError(f"baseline has no call phase after setup for {nodeid}")
        for phase in node_phases.values():
            if not isinstance(phase, dict) or not isinstance(
                phase.get("duration_seconds"), (int, float)
            ):
                raise ValueError(f"baseline has invalid duration for {nodeid}")
            durations[_shard_group(nodeid)] += float(phase["duration_seconds"])
    return list(inventory), durations


def _assign_groups(
    inventory: list[dict[str, str]], durations: dict[str, float], commit: str
) -> dict[str, Any]:
    buckets: list[list[str]] = [[] for _ in range(SHARD_COUNT)]
    totals = [0.0] * SHARD_COUNT
    for group in sorted(durations, key=lambda value: (-durations[value], value)):
        index = min(range(SHARD_COUNT), key=lambda value: (totals[value], value))
        buckets[index].append(group)
        totals[index] += durations[group]
    return {
        "schema_version": SCHEMA,
        "commit": commit,
        "baseline_inventory": inventory,
        "baseline_digest": _digest(inventory),
        "shards": {
            str(index + 1): sorted(bucket) for index, bucket in enumerate(buckets)
        },
        "estimated_duration_seconds": {
            str(index + 1): totals[index] for index in range(SHARD_COUNT)
        },
    }


def _weighted_plan(inventory: list[dict[str, str]], commit: str) -> dict[str, Any]:
    weights = _read_json(TIMING_WEIGHTS)
    estimated: dict[str, float] = defaultdict(float)
    for nodeid in _inventory_nodeids(inventory):
        estimated[_shard_group(nodeid)] += weights["unmeasured_test_seconds"]
    durations = {
        group: weights["group_elapsed_seconds"].get(group, estimate)
        for group, estimate in estimated.items()
    }
    return _assign_groups(inventory, durations, commit)


def make_plan(baseline_path: Path, out_path: Path, commit: str) -> dict[str, Any]:
    inventory, durations = _validate_baseline(_read_json(baseline_path), commit)
    plan = _assign_groups(inventory, durations, commit)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(plan, sort_keys=True, indent=2) + "\n", encoding="utf-8"
    )
    return plan


def _read_shard_reports(shards_dir: Path) -> dict[int, dict[str, Any]]:
    found: dict[int, dict[str, Any]] = {}
    for path in shards_dir.rglob("pytest-*.json"):
        suffix = path.stem.removeprefix("pytest-")
        if suffix in {"1", "2", "3", "4"}:
            number = int(suffix)
            if number in found:
                raise ValueError(f"duplicate shard report pytest-{number}.json")
            found[number] = _read_json(path)
    if set(found) != set(range(1, SHARD_COUNT + 1)):
        raise ValueError("expected exactly pytest-1.json through pytest-4.json")
    return found


def _check_shards(
    reports: dict[int, dict[str, Any]],
    plan: dict[str, Any],
    baseline_phases: dict[str, Any] | None = None,
) -> dict[str, Any]:
    expected_nodeids = _inventory_nodeids(plan["baseline_inventory"])
    selected: list[str] = []
    shard_wall: dict[str, float] = {}
    for number, report in sorted(reports.items()):
        if (
            report.get("schema_version") != SCHEMA
            or report.get("commit") != plan["commit"]
        ):
            raise ValueError(f"shard {number} schema or commit does not match")
        if report.get("shard") != number or report.get("pytest_exit") != 0:
            raise ValueError(f"shard {number} did not pass")
        if report.get("collected_inventory") != plan["baseline_inventory"]:
            raise ValueError(f"shard {number} collected a different test inventory")
        nodeids = _inventory_nodeids(report.get("selected_inventory"))
        planned_groups = set(plan["shards"][str(number)])
        if nodeids != [
            nodeid
            for nodeid in expected_nodeids
            if _shard_group(nodeid) in planned_groups
        ]:
            raise ValueError(f"shard {number} selection differs from its plan")
        selected.extend(nodeids)
        phases = report.get("phase_results")
        if not isinstance(phases, dict) or set(phases) != set(nodeids):
            raise ValueError(f"shard {number} has missing phase results")
        for nodeid in nodeids:
            actual_phases = phases[nodeid]
            if not {"setup", "teardown"} <= set(actual_phases):
                raise ValueError(
                    f"shard {number} has incomplete setup/teardown phases for {nodeid}"
                )
            if (
                actual_phases["setup"].get("outcome") == "passed"
                and "call" not in actual_phases
            ):
                raise ValueError(
                    f"shard {number} has no call phase after setup for {nodeid}"
                )
            if baseline_phases is None:
                continue
            expected_phases = baseline_phases[nodeid]
            if set(actual_phases) != set(expected_phases):
                raise ValueError(f"shard {number} phase coverage differs for {nodeid}")
            for phase in expected_phases:
                expected = {
                    key: value
                    for key, value in expected_phases[phase].items()
                    if key != "duration_seconds"
                }
                actual = {
                    key: value
                    for key, value in actual_phases[phase].items()
                    if key != "duration_seconds"
                }
                if actual != expected:
                    raise ValueError(
                        f"shard {number} outcome differs for {nodeid} {phase}"
                    )
        shard_wall[str(number)] = float(report.get("wall_duration_seconds", 0.0))
    if len(selected) != len(set(selected)) or set(selected) != set(expected_nodeids):
        raise ValueError("shards are not an exact disjoint exhaustive selection")
    return {
        "status": "PASS",
        "commit": plan["commit"],
        "selected_test_count": len(expected_nodeids),
        "shard_test_counts": {
            str(number): len(report["selected_inventory"])
            for number, report in sorted(reports.items())
        },
        "shard_wall_duration_seconds": shard_wall,
        "max_shard_wall_duration_seconds": max(shard_wall.values()),
        **({"outcome_parity": "PASS"} if baseline_phases is not None else {}),
        "selection_parity": "PASS",
    }


def compare(
    baseline_path: Path, plan_path: Path, shards_dir: Path, commit: str
) -> dict[str, Any]:
    baseline = _read_json(baseline_path)
    inventory, _ = _validate_baseline(baseline, commit)
    plan = _read_json(plan_path)
    if plan.get("schema_version") != SCHEMA or plan.get("commit") != commit:
        raise ValueError("plan schema or commit does not match")
    if plan.get("baseline_inventory") != inventory:
        raise ValueError("plan baseline inventory does not match")
    return _check_shards(
        _read_shard_reports(shards_dir), plan, baseline["phase_results"]
    )


def audit(shards_dir: Path, commit: str) -> dict[str, Any]:
    reports = _read_shard_reports(shards_dir)
    plan = _weighted_plan(reports[1]["collected_inventory"], commit)
    return _check_shards(reports, plan)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    for command in ("plan", "compare", "audit"):
        sub = subparsers.add_parser(command)
        sub.add_argument("--commit", required=True)
        if command != "audit":
            sub.add_argument("--baseline", required=True, type=Path)
        if command != "plan":
            sub.add_argument("--shards-dir", required=True, type=Path)
    plan_parser = subparsers.choices["plan"]
    plan_parser.add_argument("--out", required=True, type=Path)
    compare_parser = subparsers.choices["compare"]
    compare_parser.add_argument("--plan", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == "plan":
            plan = make_plan(args.baseline, args.out, args.commit)
            result = {
                "status": "PASS",
                "commit": args.commit,
                "out": str(args.out),
                "shard_group_counts": {
                    number: len(groups) for number, groups in plan["shards"].items()
                },
                "estimated_duration_seconds": plan["estimated_duration_seconds"],
            }
        elif args.command == "compare":
            result = compare(args.baseline, args.plan, args.shards_dir, args.commit)
        else:
            result = audit(args.shards_dir, args.commit)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(json.dumps({"status": "FAIL", "error": str(exc)}, sort_keys=True))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
