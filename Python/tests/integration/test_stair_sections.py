"""SC1 synthetic strip. Expected values use the right free body and actual bars."""

import json
import math
from collections import Counter
from itertools import product
from pathlib import Path

import pytest

from structural_lib.design.is456 import staircase

_CASE = (
    Path(__file__).resolve().parents[3] / "docs/verification/stair-sections-input.json"
)


def _case(thickness=150, pitch=150):
    q = json.loads(_CASE.read_text())
    q["geometry_topology"]["landing_thickness_mm"] = thickness
    m = q["materials_reinforcement"]
    m["main_bar_spacing_mm"] = pitch
    for end in ("lower_landing", "upper_landing"):
        m[end].update(effective_depth_mm=thickness - 26, main_bar_spacing_mm=pitch)
    return q


def _run(q):
    request = staircase.load_json(json.dumps(q))
    return staircase.design(request)


def test_audit_replay_with_and_without_declared_continuity():
    # Original 144 requests and separate drawings with 20 mm clear cover and
    # 650 mm net development. Neither assumes any bars from a missing input.
    original = Counter()
    detailed = Counter()
    layouts = [
        (750, 2160, 1500),
        (900, 2160, 1350),
        (1200, 2160, 1050),
        (750, 2430, 1200),
    ]
    for t, p, (lower_mm, w, u) in product(
        range(125, 251, 25), (100, 120, 125, 150, 175, 200), layouts
    ):
        q = _case(t, p)
        q["geometry_topology"].update(
            lower_landing_effective_length_mm=lower_mm,
            going_mm=w,
            upper_landing_effective_length_mm=u,
        )
        result = _run(q)
        detailed[result.engineering_status.value] += 1
        sections = result.calculation.design
        regions = result.calculation.actions.segments
        # Independent right reaction from the three original resultant loads.
        span_m = (lower_mm + w + u) / 1000
        a, b, c = lower_mm / 1000, w / 1000, u / 1000
        psi = 1.5 * (0.025 * t + 6)
        flight = 1.5 * (6.25 * math.hypot(160, 270) / 270 + 8)
        r = (
            0.25 * psi * a * a + flight * b * (a + b / 2) + psi * c * (span_m - c / 2)
        ) / span_m
        steel = math.pi * 36000 / p
        force = 0.87 * 415 * steel
        xu = force / 7200
        d = t - 26
        for row in (sections.lower_landing, sections.upper_landing):
            assert row is not None
            assert row.provided_neutral_axis_mm == pytest.approx(xu)
            if xu > d * 0.0035 / (0.0055 + 415 / 230000):
                assert row.provided_capacity_knm_per_m is None
                assert row.section_status.value == "FAIL"
            else:
                assert row.provided_capacity_knm_per_m == pytest.approx(
                    force * (d - 0.42 * xu) / 1e6
                )
        assert regions[2].start_moment_knm_per_m == pytest.approx(
            r * c - psi * c**2 / 2
        )
        assert regions[2].start_shear_kn_per_m == pytest.approx(psi * c - r)
        for left, right in zip(regions[:2], regions[1:], strict=True):
            assert left.end_moment_knm_per_m == right.start_moment_knm_per_m
            assert left.end_shear_kn_per_m == right.start_shear_kn_per_m
        del (
            q["materials_reinforcement"]["lower_landing"],
            q["materials_reinforcement"]["upper_landing"],
        )
        saved = _run(q)
        original[saved.engineering_status.value] += 1
        assert saved.calculation.actions == result.calculation.actions
        if saved.engineering_status.value == "FAIL":
            assert result.engineering_status.value == "FAIL"
    assert original == {"HOLD": 104, "FAIL": 40}
    assert detailed == {"PASS": 16, "HOLD": 48, "FAIL": 80}


@pytest.mark.parametrize(
    ("t", "pitch", "demand", "strength", "status"),
    [
        (150, 150, 42.341775, 29.433050, "FAIL"),
        (150, 100, 42.341775, 40.90741, "FAIL"),
        (225, 150, 44.56415, 49.84995, "HOLD"),
        (250, 150, 45.30494, 56.65558, "PASS"),
    ],
)
def test_changed_landing_load_and_physical_section(t, pitch, demand, strength, status):
    result = _run(_case(t, pitch))
    d = result.calculation.design
    assert d.upper_landing.factored_moment_knm_per_m == pytest.approx(demand, abs=1e-5)
    assert d.upper_landing.provided_capacity_knm_per_m == pytest.approx(
        strength, abs=1e-5
    )
    assert result.engineering_status.value == status
    assert d.actual_span_to_depth_ratio == pytest.approx(4410 / (t - 26))
    assert not d.complete_engineering_design_approved
    if t == 150:
        assert d.factored_moment_knm_per_m == pytest.approx(48.846348)
        assert d.upper_landing.shear.tau_v_n_per_mm2 == pytest.approx(0.31610161)
        assert d.factored_shear_kn_per_m == pytest.approx(32.199433)
        assert d.upper_landing.factored_shear_kn_per_m == pytest.approx(39.1966)


def test_mirrored_shares_and_interior_landing_extreme():
    q = _case()
    q["geometry_topology"].update(
        lower_landing_effective_length_mm=1500, upper_landing_effective_length_mm=750
    )
    q["actions"].update(lower_landing_load_share=1, upper_landing_load_share=0.5)
    d = _run(q).calculation.design
    assert d.lower_landing.factored_moment_knm_per_m == pytest.approx(42.341775)
    assert d.lower_landing.section_status.value == "FAIL"
    assert d.upper_landing.section_status.value == "PASS"
    q = _case()
    q["geometry_topology"]["upper_landing_effective_length_mm"] = 5500
    r = _run(q).calculation
    assert r.actions.maximum_moment_location_mm == pytest.approx(3955.864166)
    assert r.design.upper_landing.factored_moment_knm_per_m == pytest.approx(145.075072)
    assert r.design.factored_moment_knm_per_m == pytest.approx(137.076426)


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"continuous_with_flight": False}, "HOLD"),
        ({"main_bar_spacing_mm": 140}, "HOLD"),
        ({"available_development_length_mm": None}, "HOLD"),
        ({"available_development_length_mm": 564.140625}, "PASS"),
        ({"available_development_length_mm": 564.140624}, "FAIL"),
        ({"effective_depth_mm": 246}, "FAIL"),
        ({"distribution_bar_spacing_mm": 301}, "FAIL"),
    ],
)
def test_local_bar_and_end_development_evidence(change, status):
    q = _case(250)
    q["materials_reinforcement"]["lower_landing"].update(change)
    r = _run(q)
    assert r.engineering_status.value == status
    assert r.calculation.design.is_strength_and_detailing_satisfied is (
        status == "PASS"
    )


def test_strength_failure_governs_even_with_one_missing_landing():
    q = _case()
    del q["materials_reinforcement"]["lower_landing"]
    q["geometry_topology"].update(
        going_mm=540,
        lower_landing_effective_length_mm=300,
        upper_landing_effective_length_mm=300,
    )
    q["actions"].update(upper_landing_superimposed_service_load_kn_per_m2=270)
    result = _run(q)
    d = result.calculation.design
    assert d.review_reasons
    assert result.engineering_status.value == "FAIL"
    assert [c.check_id for c in d.governing_checks if not c.passed] == [
        "upper_landing.INDIA-2C-SHEAR-01"
    ]
