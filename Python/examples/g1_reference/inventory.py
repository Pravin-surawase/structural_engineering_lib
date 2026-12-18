"""Expand the one synthetic G+1 proposal into its pre-calculation checklist."""

from __future__ import annotations

import json
from itertools import pairwise, product
from pathlib import Path

REFERENCE = Path(__file__).with_name("reference.json")
X, Y, LEVELS = "ABC", "123", ("B0", "L1", "RF")
PROPOSAL_FIELDS = {
    "spans": ("ends",),
    "columns": ("ends",),
    "gross_panels": ("corners", "boundary"),
    "intersections": ("location", "roof", "incident"),
    "base_positions": ("at",),
}


def _geometry(trial: dict) -> tuple[dict, dict]:
    """Derive the expected connections from adjacent grid lines, independently of the proposal rows."""
    x, y, z = trial["x_mm"], trial["y_mm"], trial["z_mm"]
    for labels, coords in ((X, x), (Y, y), (LEVELS, z)):
        if set(coords) != set(labels) or any(
            coords[a] >= coords[b] for a, b in pairwise(labels)
        ):
            raise ValueError(f"Expected increasing coordinates in mm for {labels}")

    nodes = {
        f"{level}-{a}{b}": [x[a], y[b], z[level]]
        for level, a, b in product(LEVELS, X, Y)
    }
    expected: dict[str, dict] = {family: {} for family in PROPOSAL_FIELDS}
    incident: dict[str, dict] = {node: {} for node in nodes}

    def frame(family, member, i, j, **details):
        expected[family][member] = {"ends": [i, j], **details}
        incident[i][member] = "i"
        incident[j][member] = "j"

    for a, b in product(X, Y):
        point = a + b
        for lower, upper in pairwise(LEVELS):
            frame(
                "columns",
                f"C-{point}-{lower}-{upper}",
                f"{lower}-{point}",
                f"{upper}-{point}",
                stack=point,
                height_mm=z[upper] - z[lower],
            )
        expected["base_positions"][f"F-{point}"] = {
            "at": f"B0-{point}",
            "column": f"C-{point}-B0-L1",
            "foundation_unit_ids": None,
        }

    for level in LEVELS[1:]:
        for axis, lines, along, coords in (("X", Y, X, x), ("Y", X, Y, y)):
            half_support = trial["column"][f"{axis}_mm"] / 2
            for line in lines:
                line_id = f"{level}-{axis}-{line}"
                for a, b in pairwise(along):
                    i, j = (a + line, b + line) if axis == "X" else (line + a, line + b)
                    length = coords[b] - coords[a]
                    if not 0 < 2 * half_support < length:
                        raise ValueError(f"Invalid support faces on {line_id}")
                    frame(
                        "spans",
                        f"{line_id}-{a}{b}",
                        f"{level}-{i}",
                        f"{level}-{j}",
                        line=line_id,
                        axis=axis,
                        span_mm=length,
                        face_stations_mm=[half_support, length - half_support],
                    )

        for (a, b), (c, d) in product(pairwise(X), pairwise(Y)):
            expected["gross_panels"][f"{level}-P-{a}{c}"] = {
                "corners": [f"{level}-{p}" for p in (a + c, b + c, b + d, a + d)],
                "boundary": [
                    f"{level}-X-{c}-{a}{b}",
                    f"{level}-Y-{a}-{c}{d}",
                    f"{level}-X-{d}-{a}{b}",
                    f"{level}-Y-{b}-{c}{d}",
                ],
                "x_mm": x[b] - x[a],
                "y_mm": y[d] - y[c],
            }

        for a, b in product(X, Y):
            node = f"{level}-{a}{b}"
            edges = (a in "AC") + (b in "13")
            expected["intersections"][node] = {
                "location": ("interior", "edge", "corner")[edges],
                "roof": level == "RF",
                "incident": sorted(incident[node]),
                "incident_ends": incident[node],
            }
    return nodes, expected


def _reconcile(grid: dict, nodes: dict, expected: dict) -> None:
    """Match every source object once. Direction and panel boundary order matter."""
    if sorted(grid["nodes"]) != sorted(nodes):
        raise ValueError("Node inventory mismatch")
    for family, keys in PROPOSAL_FIELDS.items():
        if sorted(row["id"] for row in grid[family]) != sorted(expected[family]):
            raise ValueError(f"{family} inventory mismatch")
        for row in grid[family]:
            member = row["id"]
            for key in keys:
                actual = sorted(row[key]) if key == "incident" else row[key]
                if actual != expected[family][member][key]:
                    raise ValueError(f"{member} {key} mismatch")

    trace = grid["first_trace"]
    if (
        trace["panel"],
        trace["line"],
        trace["intersection"],
        trace["segments"],
        trace["base_position"],
    ) != (
        "L1-P-A1",
        ["L1-X-2-AB", "L1-X-2-BC"],
        "L1-B2",
        ["C-B2-L1-RF", "C-B2-B0-L1"],
        "F-B2",
    ):
        raise ValueError("First trace changed from the proposed B2 connection")


def build_inventory(reference: dict) -> dict:
    """List outstanding work only. No analysis results or verdicts are accepted."""
    if reference["evidence"] != "SYNTHETIC" or any(
        value is not None for value in reference["external_evidence"].values()
    ):
        raise ValueError("This inventory is only for the unanalysed synthetic proposal")
    nodes, expected = _geometry(reference["trial"])
    _reconcile(reference["grid"], nodes, expected)

    def checklist(identity, requirements):
        missing = reference["common_inputs"] + requirements["inputs"]
        checks = requirements["checks"]
        if not checks or not set(missing) <= reference["missing_inputs"].keys():
            raise ValueError(f"Incomplete requirements for {identity}")
        return {
            "missing_inputs": missing,
            "checks": {f"{identity}/{code}": "UNRESOLVED" for code in checks},
        }

    members = {
        member: {
            "family": family,
            **geometry,
            **checklist(member, reference["requirements"][family]),
        }
        for family, objects in expected.items()
        for member, geometry in objects.items()
    }
    scopes = {
        name: checklist(f"scope/{name}", requirements)
        for name, requirements in reference["open_scopes"].items()
    }
    return {
        "reference_id": reference["reference_id"],
        "revision": reference["revision"],
        "evidence": reference["evidence"],
        "status": "HOLD",
        "engineering": "NOT_EVALUATED",
        "counts": {family: len(objects) for family, objects in expected.items()},
        "member_checks": sum(len(m["checks"]) for m in members.values()),
        "scope_checks": sum(len(s["checks"]) for s in scopes.values()),
        "node_xyz_mm": nodes,
        "members": members,
        "open_scope_checks": scopes,
        "first_trace": reference["grid"]["first_trace"],
        "source": reference["source"],
        "trial": reference["trial"],
        "external_evidence": reference["external_evidence"],
        "action_basis": reference["action_basis"],
        "missing_inputs": reference["missing_inputs"],
        "requirements": reference["requirements"],
        "open_scopes": reference["open_scopes"],
        "exclusions": reference["exclusions"],
    }


if __name__ == "__main__":
    print(
        json.dumps(
            build_inventory(json.loads(REFERENCE.read_text(encoding="utf-8"))), indent=2
        )
    )
