"""Replay each checked candidate against independent signed equilibrium."""

import json
import math
from copy import deepcopy
from pathlib import Path

import pytest

from structural_lib.design.is456 import beam

REFERENCE = json.loads(
    (
        Path(__file__).resolve().parents[3]
        / "docs/verification/library-029-flow02-beam-catalogue.json"
    ).read_text(encoding="utf-8")
)


def _bottom_strain_fails(key):
    # Force at the limiting plane, independent of the production solver.
    # Compression +, tension -. For a negative residual the equilibrium
    # root is deeper. Top 2Ø20 at 55 mm lies in the constant concrete block.
    x = 520 * 0.0035 / (0.0055 + 500 / 230000)
    fyd = 500 / 1.15

    # Fig 23 linear interpolation for compressed steel and the inner layer.
    def stress(depth):
        eps = abs(0.0035 * (1 - depth / x))
        knots = [
            (f * fyd / 200000 + e, f * fyd)
            for f, e in ((0.90, 0.0003), (0.95, 0.0007), (0.975, 0.001), (1, 0.002))
        ]
        for (a, u), (b, v) in zip(knots, knots[1:], strict=False):
            if a <= eps <= b:
                return u + (v - u) * (eps - a) / (b - a)
        raise AssertionError("outside the tabulated branches for this catalogue")

    outer, inner = (
        int(n) * math.pi * int(dia) ** 2 / 4
        for n, dia in (group.split("x") for group in key.split("/"))
    )
    compression = 0.36 * 30 * 300 * x + 200 * math.pi * (stress(55) - 0.67 * 30 / 1.5)
    return compression < outer * fyd + inner * stress(450)


def test_catalogue_matches_all_independent_candidates():
    request = beam.load_section_catalogue(json.dumps(REFERENCE["request"]))
    result = beam.select_section_catalogue(request)
    expected = REFERENCE["expected"]
    assert result.engineering_status.value == "PASS"
    data = result.calculation
    assert data["enumeration_complete"]
    assert data["selected_id"] == expected["selected_id"]
    assert data["eligible_ids"] == expected["eligible_ids"]
    assert len(data["eligible_ids"]) == 43
    # A centred three-bar row has no middle axis in the four-bar row.
    # Either order, three diameter choices on each row.
    misaligned = {
        key
        for key, row in data["evaluated"].items()
        if "GEOMETRY.ALIGNMENT" in row["issue_codes"]
    }
    assert len(misaligned) == 2 * 3**2
    assert all({part[0] for part in key.split("/")} == {"3", "4"} for key in misaligned)
    # Swapping identical groups between the two layers leaves total area equal.
    # Both feasible choices must follow the option-ID tie-break.
    first, second = "2x16/3x20", "3x20/2x16"
    assert data["evaluated"][first]["rank"][:2] == data["evaluated"][second]["rank"][:2]
    assert data["eligible_ids"].index(first) < data["eligible_ids"].index(second)
    assert data["catalogue_count"] == len(expected["evaluated"]) == 81
    assert sum(map(_bottom_strain_fails, expected["evaluated"])) == 24
    for key, reference in expected["evaluated"].items():
        actual = data["evaluated"][key]
        assert actual["status"] == reference["status"]
        assert actual["bottom_area_mm2"] == pytest.approx(reference["bottom_area_mm2"])
        # The historical fixture called every equilibrium moment a capacity.
        assert actual["equilibrium_moments_knm"] == pytest.approx(
            reference["capacities_knm"], rel=1e-8
        )
        capacities = dict(reference["capacities_knm"])
        if _bottom_strain_fails(key):
            assert "FLEXURE.OVER_REINFORCED" in actual["issue_codes"]
            assert actual["governing_row_id"] == "SAG:SECTION"
            capacities["bottom"] = None
        else:
            assert actual["governing_row_id"] == reference["governing_row_id"]
        assert actual["capacities_knm"] == pytest.approx(capacities, rel=1e-8)
    section = data["selected"]
    assert (
        section["request"]["reinforcement_revision"]
        != request.member.reinforcement_revision
    )
    assert section["ultimate_status"] == "PASS"
    replay = beam.check_section(beam.load_section(section["request"]))
    assert replay.to_dict() == section
    report = beam.render_section_catalogue_html(result)
    assert "2x20/2x16" in report
    assert "FLEXURE.OVER_REINFORCED" in report
    assert result.to_dict()["envelope"]["result_identity"]["input_hash"] in report


@pytest.mark.parametrize(
    ("control", "expected"),
    (
        ("budget", "INCOMPLETE_BUDGET"),
        ("stale", "BLOCKED_MANDATORY_CHECK"),
        ("stiffness", "REANALYSIS_REQUIRED"),
        ("congested", "COMPLETE_INFEASIBLE"),
    ),
)
def test_catalogue_withholds_selection_when_mandatory_check_is_unresolved(
    control, expected
):
    request = deepcopy(REFERENCE["request"])
    if control == "budget":
        request["evaluation_limit"] = 4
    elif control == "stale":
        request["member"]["current_analysis_revision"] = "new-actions"
    elif control == "stiffness":
        request["analysis_basis"] = "reinforcement_dependent_stiffness"
    else:
        for layer in request["layers"]:
            layer["options"] = [
                {
                    "option_id": "congested",
                    "diameter_mm": 25,
                    "x_from_left_mm": [50, 70],
                }
            ]
    result = beam.select_section_catalogue(beam.load_section_catalogue(request))
    assert result.engineering_status.value == (
        "FAIL" if control == "congested" else "HOLD"
    )
    assert result.calculation["terminal_state"] == expected
    assert result.calculation["selected_id"] is None
    assert result.calculation["selected"] is None
    report = beam.render_section_catalogue_html(result)
    assert f"Terminal state <code>{expected}</code>" in report
    assert (
        f"Evidence freshness <code>{result.envelope.freshness_status.value}</code>"
        in (report)
    )
    if control == "stale":
        assert result.envelope.freshness_status.value == "STALE"
    if control == "congested":
        # 25 mm bars spaced at 20 mm physically overlap. No resistance
        # from either direction can enter the candidate comparison.
        candidate = result.calculation["evaluated"]["congested/congested"]
        assert candidate["status"] == "FAIL"
        assert candidate["capacities_knm"] == {}
        assert candidate["governing_row_id"] is None


def test_aliases_share_solves_only_within_one_catalogue(monkeypatch):
    from structural_lib.services import beam_continuous

    original = beam_continuous.flexural_capacity
    calls = 0

    def count(*args, **kwargs):
        nonlocal calls
        calls += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(beam_continuous, "flexural_capacity", count)
    raw = deepcopy(REFERENCE["request"])
    for layer in raw["layers"]:
        layer["options"] = [
            dict(layer["options"][i], option_id=f"opt{k}")
            for k, i in enumerate((0, 1, 8) * 3)
        ]

    def search():
        return beam.select_section_catalogue(
            beam.load_section_catalogue(raw)
        ).calculation

    result = search()
    assert calls == 18  # two faces for nine physical layouts
    assert result["selected_id"] == "opt1/opt0"
    assert len(result["eligible_ids"]) == 27 and len(result["evaluated"]) == 81
    left, right = (result["evaluated"][key] for key in ("opt1/opt0", "opt4/opt3"))
    assert left["rank"][-1] != right["rank"][-1]
    assert left["capacities_knm"] == right["capacities_knm"]
    left["capacities_knm"].clear()
    assert right["capacities_knm"]

    raw["member"]["actions"][0]["mu_knm"] = 575
    assert search()["terminal_state"] == "COMPLETE_INFEASIBLE"
    assert calls == 36
    raw["analysis_basis"] = "reinforcement_dependent_stiffness"
    held = search()
    assert (
        held["terminal_state"] == "REANALYSIS_REQUIRED" and held["selected_id"] is None
    )
    assert calls == 54
